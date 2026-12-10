"""CP-SAT allocator: one trip per vehicle, weighted people served.

Implements PRD §2.2 — "maximize people served (weighted by priority), with a
small tie-breaker that minimizes travel time" — and PRD §5's optional
priority columns, between the travel layer and the output layer.

Design decisions:

* **Two-phase lexicographic solve, never an epsilon blend.** Phase 1
  maximizes weighted people served; phase 2 re-solves with that optimum
  pinned and minimises total trip time. A blend could trade one weighted
  person for minutes; "tie-breaker" (PRD §2.2) means a person always wins
  (D7). Time budgets:
  phase 1 gets at most 70% of ``time_limit_s``, phase 2 the remainder
  (carrying phase 1's unused time forward), so the tie-break always has a
  real budget instead of whatever phase 1 happened to leave behind.
  ``time_limit_s`` therefore bounds the *whole* solve (D6: default 12 s).
* **Vulnerable seats count double** (D5). Value of one
  passenger = pickup's ``priority_weight``; each *vulnerable* passenger earns
  one extra ``priority_weight`` (``vulnerable_bonus``, default 1.0 ->
  counts 2x) and is counted first when a pickup is only partially served
  (capped at ``vulnerable_count`` and at passengers served). Weights/bonus
  are integers scaled x1000: a weight below 0.001 still gets 1 unit (a >0
  weight can never round to "worth nothing" — the solver would starve that
  pickup; consequence: weights within 0.001 of each other are
  indistinguishable, KNOWN_ISSUES).
* **D2: the drive from a vehicle's start to its pickup enters the time
  tie-break only** — not feasibility, not the objective's main term. The one
  exception is physical: a vehicle that cannot *reach* the pickup at all
  (disconnected component) forms a forbidden pair.
* **``no_route`` pickups are excluded before the model** (``best_hospitals``' None-triple;
  PRD §4: never assigned) and surface only as unserved rows.
* **Drive distances: one Dijkstra per vehicle**, not one shortest-path call
  per (vehicle x pickup) pair — on the real graph that is V runs instead of
  V x M.
* **Preconditions:** ``graph`` is the scenario graph with closed roads
  *already stripped* — the same graph ``best_hospitals`` ran on — with edge
  ``length``s validated (call :func:`vehicle_allocation.travel.strip_closed_roads`).
  Cross-file contracts (duplicate ids, id-set mismatch, unknown nodes) are
  re-checked here; value ranges (capacity, speed, demand, weight) are the
  loaders' job and are not repeated.
* **Search (D11):** CP-SAT runs with 8 workers. Phase 1 starts from a greedy
  hint (each vehicle to its nearest pickup that still has demand); phase 2
  is hinted with phase 1's solution. Single-worker search stalled far from
  optimal on real-graph instances (30 pickups x 20 vehicles left a reachable
  vehicle idle), so plan quality wins over bit-for-bit reproducibility.
  When the optimum is proven (``optimal=True``) the objective values are
  always the same; which of several equal-valued plans is returned, and any
  time-boxed ``optimal=False`` run, can vary.
* **``Assignment.data_label``** is the **demand** row's label (D4).
* **``est_travel_min``** = drive + pickup->hospital leg at the vehicle's
  speed — exactly the tie-break time (D10).
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import networkx as nx
from ortools.sat.python import cp_model

from vehicle_allocation.loaders import SchemaError, index_by
from vehicle_allocation.models import DataLabel, Demand, Pickup, Vehicle
from vehicle_allocation.travel import PickupTravel, travel_min

__all__ = [
    "Assignment",
    "SolveResult",
    "SolverConfig",
    "UnservedCount",
    "solve_allocation",
]

#: float ``priority_weight`` / ``vulnerable_bonus`` -> integer model units.
_WEIGHT_SCALE = 1000
#: ``weighted_value`` is reported in these units (weight 1.0 x 1 passenger).
_VALUE_SCALE = _WEIGHT_SCALE * 1000
#: minutes -> centi-minutes for the integer time tie-break term.
_TIME_SCALE = 100
#: CP-SAT parallel workers (D11).
_NUM_WORKERS = 8


@dataclass(frozen=True)
class SolverConfig:
    """Allocator configuration (the ``config`` argument of ``run_allocation``).

    The **plain version** of PRD §5 comes from the *inputs*: demand rows
    without the optional columns load as ``priority_weight=1.0`` and
    ``vulnerable_count=0``, so the objective reduces to raw people served
    regardless of these flags. The flags are orthogonal knobs on top —
    ``use_priority_weight=False`` ignores the weight column (every pickup
    counts 1.0) while still honouring the vulnerable bonus, and vice versa.
    ``use_time_tiebreak=False`` drops stage 2 (PRD §2.2 mandates
    the tie-break, so the default is on).
    """

    use_priority_weight: bool = True
    use_vulnerable_bonus: bool = True
    vulnerable_bonus: float = 1.0
    use_time_tiebreak: bool = True
    #: Total CP-SAT budget in seconds for both solve phases (D6).
    time_limit_s: float = 12.0


@dataclass(frozen=True)
class Assignment:
    """One vehicle's single trip (PRD §2.2) — row of ``assignments.csv``.

    ``capacity`` mirrors the input vehicle capacity (schema column);
    distances/``est_travel_min`` cover drive + pickup->hospital legs.
    """

    vehicle_id: str
    pickup_id: str
    hospital_id: str
    passengers: int
    capacity: int
    drive_distance_m: float
    hospital_distance_m: float
    est_travel_min: float
    data_label: DataLabel  # the demand row's label (D4)


@dataclass(frozen=True)
class UnservedCount:
    """Leftover demand per pickup. ``reason`` is added by ``run_allocation`` (D9)."""

    pickup_id: str
    unserved_count: int
    data_label: DataLabel


@dataclass(frozen=True)
class SolveResult:
    """Solver output: assignments + unserved counts + totals.

    ``weighted_value`` is the achieved objective in weight units (the same
    scale the model maximised, divided back out) — reporting/diagnostic.
    ``value_optimal`` is True when stage 1 proved that no plan serves more
    (weighted) people. ``optimal`` is True only when the stage-2 travel-time
    tie-break was proven too; a time limit can leave that proof unfinished
    (the plan is then the best found — on real graphs usually already the
    best, KNOWN_ISSUES #43) while ``value_optimal`` still holds.
    """

    assignments: list[Assignment]
    unserved: list[UnservedCount]
    served: int
    total_demand: int
    vehicles_used: int
    weighted_value: float
    optimal: bool
    value_optimal: bool


@dataclass(frozen=True)
class _Pair:
    """A feasible (vehicle, pickup) pair — the model's binaries."""

    vi: int  # index into ``vehicles``
    pid: str  # pickup id: hospital reachable, demand > 0
    drive_m: float  # vehicle start -> pickup, metres
    minutes: float  # drive + pickup->hospital at this vehicle's speed (D2)


def _check_config(config: SolverConfig) -> None:
    if not config.time_limit_s > 0:
        raise ValueError(f"time_limit_s must be > 0 (got {config.time_limit_s!r})")
    if config.vulnerable_bonus < 0:
        raise ValueError(f"vulnerable_bonus must be >= 0 (got {config.vulnerable_bonus!r})")


def _weight_units(weight: float) -> int:
    """Scaled integer weight; never 0 (a >0 weight would starve the pickup)."""
    return max(1, int(round(weight * _WEIGHT_SCALE)))


def _bonus_units(config: SolverConfig) -> int:
    """Vulnerable-seat bonus in model units (0 when the bonus is off)."""
    if not config.use_vulnerable_bonus:
        return 0
    return int(round(config.vulnerable_bonus * _WEIGHT_SCALE))


def _value_units(
    demand: Demand,
    config: SolverConfig,
    served,
    vulnerable,
    bonus_units: int,
):
    """One pickup's weighted value: ``w x (passengers + bonus x vulnerable)``.

    Deliberately duck-typed over CP-SAT variables (stage-1 objective) *and*
    plain ints (the reported ``weighted_value``): one expression means the
    modelled objective and the reported number can never diverge.
    """
    w = _weight_units(demand.priority_weight) if config.use_priority_weight else _WEIGHT_SCALE
    return w * (_WEIGHT_SCALE * served + bonus_units * vulnerable)


def _new_solver(budget_s: float) -> cp_model.CpSolver:
    """Seeded multi-worker solver (D11, see module docstring)."""
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = budget_s
    solver.parameters.random_seed = 0
    solver.parameters.num_workers = _NUM_WORKERS
    return solver


def _check_inputs(pickups, travels, demand, vehicles, graph) -> tuple[dict, dict, dict]:
    """Validate cross-file contracts; raise :class:`SchemaError` on any breach."""
    pickup_by_id = index_by(pickups, "pickup_id", "pickup_points.csv")
    travel_by_id = index_by(travels, "pickup_id", "travels")
    demand_by_id = index_by(demand, "pickup_id", "demand_points.csv")
    index_by(vehicles, "vehicle_id", "vehicles.csv")

    if set(pickup_by_id) != set(travel_by_id):
        raise SchemaError(
            "travels: pickup ids do not match pickups "
            f"(missing: {sorted(set(pickup_by_id) - set(travel_by_id))}, "
            f"unknown: {sorted(set(travel_by_id) - set(pickup_by_id))})"
        )
    for pid in demand_by_id:
        if pid not in pickup_by_id:
            raise SchemaError(f"demand_points.csv: unknown pickup_id {pid!r}")

    for p in pickups:
        if p.node not in graph:
            raise SchemaError(f"pickup {p.pickup_id!r}: node {p.node!r} is not in the graph")
    for v in vehicles:
        if v.start_node not in graph:
            raise SchemaError(f"vehicle {v.vehicle_id!r}: node {v.start_node!r} is not in the graph")
    return pickup_by_id, travel_by_id, demand_by_id


def _build_pairs(graph, vehicles, pickups_by_pid, travel_by_id, eligible: dict[str, Demand]) -> list[_Pair]:
    """Feasible pairs: drive path exists (D2's physical feasibility)."""
    pairs: list[_Pair] = []
    if not eligible:
        return pairs
    for vi, veh in enumerate(vehicles):
        # One Dijkstra per vehicle, not one per (vehicle x pickup) pair.
        drive = nx.single_source_dijkstra_path_length(graph, veh.start_node, weight="length")
        for pid in eligible:
            node = pickups_by_pid[pid].node
            drive_m = drive.get(node)
            if drive_m is None:
                continue  # disconnected: forbidden pair, never assignable
            travel = travel_by_id[pid]
            minutes = travel_min(float(drive_m) + travel.distance_m, veh.speed_kmh)
            pairs.append(_Pair(vi=vi, pid=pid, drive_m=float(drive_m), minutes=minutes))
    return pairs


def _greedy_hint(pairs: list[_Pair], vehicles: list[Vehicle], eligible: dict[str, Demand]) -> dict[int, int]:
    """Warm start: each vehicle (in input order) takes its nearest pickup with
    demand left, carrying as many as fit. Returns ``{pair index: passengers}``."""
    left = {pid: d.demand_count for pid, d in eligible.items()}
    by_vehicle: dict[int, list[int]] = {}
    for i, pr in enumerate(pairs):
        by_vehicle.setdefault(pr.vi, []).append(i)
    hint: dict[int, int] = {}
    for vi, idxs in sorted(by_vehicle.items()):
        for i in sorted(idxs, key=lambda i: (pairs[i].drive_m, pairs[i].pid)):
            pid = pairs[i].pid
            if left[pid] > 0:
                take = min(vehicles[vi].capacity, left[pid])
                left[pid] -= take
                hint[i] = take
                break
    return hint


def _read_carry(solver: cp_model.CpSolver, carry: dict[int, cp_model.IntVar]) -> dict[int, int]:
    """Vehicle-pickup pairs actually used (``carry >= assign`` keeps idle vehicles idle)."""
    return {i: solver.value(var) for i, var in carry.items() if solver.value(var) > 0}


def solve_allocation(
    graph: nx.Graph,
    pickups: list[Pickup],
    travels: list[PickupTravel],
    demand: list[Demand],
    vehicles: list[Vehicle],
    config: SolverConfig | None = None,
) -> SolveResult:
    """Assign vehicles to pickups so the most (weighted) people reach a hospital.

    Args:
        graph: scenario graph with **closed roads already stripped** — the
            graph :func:`vehicle_allocation.travel.best_hospitals` ran on.
        pickups: pickup points (nodes validated against ``graph``).
        travels: one :class:`PickupTravel` per pickup (PRD §2.1); its
            ``None``-triple marks ``no_route`` and is excluded from the model.
        demand: demand rows (a pickup without a row = nobody to move).
        vehicles: available vehicles, each making at most one trip.
        config: see :class:`SolverConfig` (defaults solve the plain+weighted
            objective with vulnerable seats double-counted, 12 s budget).

    Returns:
        :class:`SolveResult` — assignments (sorted by ``vehicle_id``),
        unserved counts for every pickup left short (sorted by ``pickup_id``,
        no ``reason`` yet: ``run_allocation`` adds it), and totals.

    Raises:
        SchemaError: duplicate ids, id-set mismatch, or unknown node.
            Value ranges (capacity, speed, demand, weight) are not re-checked:
            build inputs with the loaders, which enforce SCHEMAS.md.
        ValueError: invalid :class:`SolverConfig`.
        RuntimeError: CP-SAT found no solution within ``time_limit_s``.
    """
    config = config or SolverConfig()
    _check_config(config)
    pickups = list(pickups)
    travels = list(travels)
    demand = list(demand)
    vehicles = list(vehicles)

    pickup_by_id, travel_by_id, demand_by_id = _check_inputs(
        pickups, travels, demand, vehicles, graph
    )

    # Eligible = reachable hospital (``no_route`` otherwise) AND someone to move.
    eligible: dict[str, Demand] = {
        pid: d
        for pid, d in demand_by_id.items()
        if travel_by_id[pid].hospital_id is not None and d.demand_count > 0
    }

    pairs = _build_pairs(graph, vehicles, pickup_by_id, travel_by_id, eligible)
    bonus_units = _bonus_units(config)
    chosen: dict[int, int] = {}
    optimal = value_optimal = True

    if pairs:
        model = cp_model.CpModel()
        assign: dict[int, cp_model.IntVar] = {}
        carry: dict[int, cp_model.IntVar] = {}
        for i, pr in enumerate(pairs):
            veh = vehicles[pr.vi]
            limit = min(veh.capacity, eligible[pr.pid].demand_count)
            assign[i] = model.new_bool_var(f"assign{i}")
            carry[i] = model.new_int_var(0, limit, f"carry{i}")
            model.add(carry[i] >= assign[i])  # an assigned vehicle always carries someone
            model.add(carry[i] <= limit * assign[i])

        by_vehicle: dict[int, list[int]] = {}
        by_pickup: dict[str, list[int]] = {}
        for i, pr in enumerate(pairs):
            by_vehicle.setdefault(pr.vi, []).append(i)
            by_pickup.setdefault(pr.pid, []).append(i)

        # One trip per vehicle (PRD §2.2).
        for idxs in by_vehicle.values():
            model.add(sum(assign[i] for i in idxs) <= 1)

        served: dict[str, cp_model.IntVar] = {}
        vulnerable: dict[str, cp_model.IntVar] = {}
        for pid in sorted(by_pickup):
            d = eligible[pid]
            served[pid] = model.new_int_var(0, d.demand_count, f"served_{pid}")
            # capacity + remaining-demand caps (PRD §2.2)
            model.add(served[pid] == sum(carry[i] for i in by_pickup[pid]))
            vulnerable[pid] = model.new_int_var(
                0, min(d.vulnerable_count, d.demand_count), f"vuln_{pid}"
            )
            model.add(vulnerable[pid] <= served[pid])  # counted first, capped

        def add_hints(carry_by_pair: dict[int, int]) -> None:
            model.clear_hints()
            per_pickup = {pid: 0 for pid in served}
            for i, pr in enumerate(pairs):
                n = carry_by_pair.get(i, 0)
                model.add_hint(assign[i], 1 if n else 0)
                model.add_hint(carry[i], n)
                per_pickup[pr.pid] += n
            for pid, n in per_pickup.items():
                model.add_hint(served[pid], n)
                model.add_hint(vulnerable[pid], min(eligible[pid].vulnerable_count, n))

        add_hints(_greedy_hint(pairs, vehicles, eligible))

        # Stage 1 objective: weighted people served (value = w x passengers
        # + one extra w per vulnerable passenger), in _VALUE_SCALE units.
        objective = sum(
            _value_units(eligible[pid], config, served[pid], vulnerable[pid], bonus_units)
            for pid in sorted(served)
        )
        model.maximize(objective)

        # Phase 1 may spend at most 70% of the budget so the stage-2
        # tie-break always gets a real share (>= 30%) instead of leftovers.
        started = time.monotonic()
        phase1_budget = config.time_limit_s * 0.7
        solver = _new_solver(phase1_budget)
        status = solver.solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            raise RuntimeError(
                f"CP-SAT found no solution within {phase1_budget:g}s "
                f"(status: {status}); raise SolverConfig.time_limit_s"
            )
        optimal = value_optimal = status == cp_model.OPTIMAL
        best_units = int(round(solver.ObjectiveValue()))
        chosen = _read_carry(solver, carry)

        # Stage 2: pin the stage-1 optimum, minimise total trip time (D2).
        if config.use_time_tiebreak:
            # phase 1's exact solution is feasible for phase 2
            model.clear_hints()
            for var in (*assign.values(), *carry.values(), *served.values(), *vulnerable.values()):
                model.add_hint(var, solver.value(var))
            model.add(objective == best_units)
            model.clear_objective()
            model.minimize(
                sum(
                    int(round(pr.minutes * _TIME_SCALE)) * assign[i]
                    for i, pr in enumerate(pairs)
                )
            )
            remaining = max(0.1, config.time_limit_s - (time.monotonic() - started))
            solver2 = _new_solver(remaining)
            status2 = solver2.solve(model)
            if status2 in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                chosen = _read_carry(solver2, carry)
                optimal = optimal and status2 == cp_model.OPTIMAL
            else:
                optimal = False  # kept the phase-1 solution; time ran out

    # --- extract -----------------------------------------------------------
    served_by_pid: dict[str, int] = {pid: 0 for pid in eligible}
    assignments: list[Assignment] = []
    for i, passengers in chosen.items():
        pr = pairs[i]
        veh = vehicles[pr.vi]
        travel = travel_by_id[pr.pid]
        served_by_pid[pr.pid] += passengers
        assignments.append(
            Assignment(
                vehicle_id=veh.vehicle_id,
                pickup_id=pr.pid,
                hospital_id=travel.hospital_id,
                passengers=passengers,
                capacity=veh.capacity,
                drive_distance_m=pr.drive_m,
                hospital_distance_m=travel.distance_m,
                est_travel_min=pr.minutes,
                data_label=eligible[pr.pid].data_label,  # D4: the demand row's label
            )
        )
    assignments.sort(key=lambda a: a.vehicle_id)

    unserved = [
        UnservedCount(pid, d.demand_count - served_by_pid.get(pid, 0), d.data_label)
        for pid, d in sorted(demand_by_id.items())
        if d.demand_count - served_by_pid.get(pid, 0) > 0
    ]

    weighted = 0
    for pid, s in served_by_pid.items():
        if not s:
            continue
        d = eligible[pid]
        # Same expression as the modelled objective (counted-first vulnerable
        # seats are simply min(vulnerable, served) at this point).
        weighted += _value_units(d, config, s, min(d.vulnerable_count, s), bonus_units)

    return SolveResult(
        assignments=assignments,
        unserved=unserved,
        served=sum(a.passengers for a in assignments),
        total_demand=sum(d.demand_count for d in demand_by_id.values()),
        vehicles_used=len(assignments),
        weighted_value=weighted / _VALUE_SCALE,
        optimal=optimal,
        value_optimal=value_optimal,
    )
