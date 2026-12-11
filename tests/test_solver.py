"""Chunk 3 tests: the CP-SAT allocator (PRD §2.2 + §5).

What stays here is solver-layer behaviour: a determinism guard on the toy,
and the fine-grained semantics on synthetic fixtures where every number is
exact. (The toy's PRD §4 criterion assertions moved to
``test_acceptance.py`` in chunk 5 — ruling: every criterion pinned once,
black-box on the emitted files.)

* the §5 objective — ``priority_weight``, and **vulnerable seats counting
  double** (lead decision 2026-11-27: value = weight x passengers + one
  extra x weight per vulnerable passenger, counted first), with the plain
  version available via config;
* D2 — the drive from a vehicle's start to its pickup counts in the **time
  tie-break only**: it can decide between equal-value solutions but is
  never a feasibility filter *and* never the main objective term (an
  unreachable drive is a separate, physical infeasibility);
* the tie-break is strictly lexicographic: extra weighted people always
  beat any time saving.
"""

from __future__ import annotations


import networkx as nx
import pytest

from support import bidir, requires_real_graph, TOY
from vehicle_allocation.loaders import (
    SchemaError,
    load_closed_roads,
    load_demand,
    load_graph,
    load_hospitals,
    load_pickups,
    load_vehicles,
)
from vehicle_allocation.models import Demand, Pickup, Vehicle
from vehicle_allocation.solver import (
    Assignment,
    SolveResult,
    SolverConfig,
    UnservedCount,
    solve_allocation,
)
from vehicle_allocation.travel import PickupTravel, best_hospitals, strip_closed_roads

# --- helpers --------------------------------------------------------------


def _p(pid: str, node: str, label: str = "simulated") -> Pickup:
    return Pickup(pid, node, label)


def _t(pid: str, node: str, dist: float = 500.0, label: str = "simulated") -> PickupTravel:
    """A reachable pickup travel result (PRD §2.1 shape)."""
    return PickupTravel(pid, "h1", dist, (node,), {"h1": dist}, label)


def _no_route(pid: str, label: str = "simulated") -> PickupTravel:
    """Ch2's ``None``-triple — the ``no_route`` marker (KNOWN_ISSUES #15)."""
    return PickupTravel(pid, None, None, None, {}, label)


def _d(
    pid: str,
    count: int,
    label: str = "simulated",
    vulnerable: int = 0,
    weight: float = 1.0,
) -> Demand:
    return Demand(pid, count, label, vulnerable, weight)


def _v(vid: str, node: str, cap: int, speed: float = 30.0, label: str = "manual") -> Vehicle:
    return Vehicle(vid, "van", cap, node, speed, label)


def _solve(graph, pickups, travels, demand, vehicles, **cfg) -> SolveResult:
    return solve_allocation(graph, pickups, travels, demand, vehicles, SolverConfig(**cfg))


# --- toy scenario fixtures --------------------------------------------------


@pytest.fixture(scope="module")
def toy_scenario():
    graph = load_graph(TOY / "toy_town.graphml")
    return {
        "graph": graph,
        "baseline": strip_closed_roads(graph, []),
        "flood": strip_closed_roads(graph, load_closed_roads(TOY / "closed_roads.csv", graph)),
        "pickups": load_pickups(TOY / "pickup_points.csv", graph),
        "demand": load_demand(TOY / "demand_points.csv"),
        "vehicles": load_vehicles(TOY / "vehicles.csv", graph),
        "hospitals": load_hospitals(TOY / "hospitals.csv", graph),
    }


def _served_by_pickup(result: SolveResult) -> dict[str, int]:
    out: dict[str, int] = {}
    for a in result.assignments:
        out[a.pickup_id] = out.get(a.pickup_id, 0) + a.passengers
    return out


def _unserved_by_id(result: SolveResult) -> dict[str, UnservedCount]:
    return {u.pickup_id: u for u in result.unserved}


# --- toy: solver-layer guards ------------------------------------------------


def test_toy_deterministic_across_runs(toy_scenario):
    travels = best_hospitals(
        toy_scenario["baseline"], toy_scenario["pickups"], toy_scenario["hospitals"]
    )
    runs = [
        solve_allocation(
            toy_scenario["baseline"],
            toy_scenario["pickups"],
            travels,
            toy_scenario["demand"],
            toy_scenario["vehicles"],
        )
        for _ in range(2)
    ]
    assert runs[0] == runs[1]


# --- synthetic: exclusion rules ---------------------------------------------


def test_several_vehicles_share_one_pickup_up_to_its_demand():
    # demand 8, two 5-seat vans: together they carry exactly 8 (5 + 3)
    g = bidir(("a", "b", 100.0))
    result = _solve(
        g, [_p("p1", "b")], [_t("p1", "b")], [_d("p1", 8)],
        [_v("v1", "a", 5), _v("v2", "a", 5)],
    )
    assert sorted(a.passengers for a in result.assignments) == [3, 5]
    assert result.served == 8 and result.unserved == []


def test_vehicle_outside_the_pickups_component_is_never_assigned():
    # D2's "not in feasibility" read: a vehicle that physically cannot reach
    # a pickup (real graph = 38 components, KNOWN_ISSUES #11) is a forbidden
    # pair — distinct from "no time budget".
    g = bidir(("pa", "ha", 500.0))  # pickup/hospital component
    g.add_edge("vlonely", "vlonely", length=10.0)  # isolated component
    result = _solve(
        g,
        [_p("A", "pa")],
        [_t("A", "pa")],
        [_d("A", 5)],
        [_v("v1", "vlonely", 5)],
    )
    assert result.assignments == []
    assert result.vehicles_used == 0
    assert _unserved_by_id(result)["A"].unserved_count == 5


def test_zero_and_missing_demand_rows_attract_no_vehicle():
    # demand 0 and "no demand row at all" both mean nobody to move (SCHEMAS:
    # a pickup need not appear in demand_points.csv).
    g = bidir(("start", "pa", 100.0), ("start", "pb", 100.0), ("start", "pc", 100.0))
    result = _solve(
        g,
        [_p("A", "pa"), _p("B", "pb"), _p("C", "pc")],
        [_t("A", "pa"), _t("B", "pb"), _t("C", "pc")],
        [_d("A", 0), _d("C", 3)],  # B has no demand row
        [_v("v1", "start", 40)],
    )
    assert [a.pickup_id for a in result.assignments] == ["C"]
    assert result.assignments[0].passengers == 3
    # C is fully served, A/B have nothing to serve -> no unserved rows at all
    assert result.unserved == []
    assert result.total_demand == 3
    assert result.served == 3


def test_no_route_pickup_is_excluded_and_counted_unserved():
    g = bidir(("start", "pa", 100.0), ("start", "pb", 100.0))
    result = _solve(
        g,
        [_p("A", "pa"), _p("B", "pb")],
        [_t("A", "pa"), _no_route("B")],  # Ch2 None-triple
        [_d("A", 5), _d("B", 7)],
        [_v("v1", "start", 40)],
    )
    assert [a.pickup_id for a in result.assignments] == ["A"]
    unserved = _unserved_by_id(result)
    assert unserved["B"].unserved_count == 7
    assert "A" not in unserved  # fully served -> no unserved row
    assert result.total_demand == 12


def test_no_vehicles_means_everything_unserved():
    g = bidir(("pa", "ha", 500.0))
    result = _solve(g, [_p("A", "pa")], [_t("A", "pa")], [_d("A", 5)], [])
    assert result.assignments == []
    assert result.served == 0
    assert result.vehicles_used == 0
    assert _unserved_by_id(result)["A"].unserved_count == 5


def test_empty_scenario_returns_an_empty_result():
    result = _solve(nx.DiGraph(), [], [], [], [])
    assert result == SolveResult(
        assignments=[], unserved=[], served=0, total_demand=0,
        vehicles_used=0, weighted_value=0.0, optimal=True, value_optimal=True,
    )


# --- synthetic: the §5 objective ------------------------------------------------


def test_priority_weight_trades_people_for_urgency():
    # v1 (cap 4) is far from A, near B; v2 (cap 3) the other way round.
    # A: demand 5, weight 5.0 -> B: demand 5, weight 1.0.
    g = bidir(
        ("s1", "pb", 100.0), ("s2", "pa", 100.0),
        ("s1", "pa", 1000.0), ("s2", "pb", 1000.0),
    )
    pickups = [_p("A", "pa"), _p("B", "pb")]
    travels = [_t("A", "pa"), _t("B", "pb")]
    demand = [_d("A", 5, weight=5.0), _d("B", 5)]
    vehicles = [_v("v1", "s1", 4), _v("v2", "s2", 3)]

    # D16 (default): people first. All 7 seats are used, and the priority
    # weight decides who gets them: the 4-seater goes to urgent A (value 23)
    # although the other pairing has the shorter drives.
    default = _solve(g, pickups, travels, demand, vehicles)
    assert default.served == 7
    assert _served_by_pickup(default) == {"A": 4, "B": 3}
    assert default.weighted_value == pytest.approx(23.0)

    # people_first=False: weighted value alone decides. 5 urgent people (25)
    # beat 7 plain people: A full, B left behind.
    weighted = _solve(g, pickups, travels, demand, vehicles, people_first=False)
    assert _served_by_pickup(weighted) == {"A": 5}
    assert weighted.weighted_value == pytest.approx(25.0)
    assert _unserved_by_id(weighted)["B"].unserved_count == 5

    plain = _solve(g, pickups, travels, demand, vehicles, use_priority_weight=False)
    # Plain version (weight 1): maximise raw people -> 7 served, and the
    # time tie-break picks the composition with the short drives (v2->A,
    # v1->B) rather than the long ones.
    assert plain.served == 7
    assert _served_by_pickup(plain) == {"A": 3, "B": 4}
    assert plain.weighted_value == pytest.approx(7.0)


def test_vulnerable_seats_count_double():
    # Lead decision 2026-11-27: value = weight x passengers + one extra x
    # weight per *vulnerable* passenger (counted first). A=5/5 vulnerable is
    # worth 10 to the solver; B (6 plain, closer to the vehicle) is worth 5.
    g = bidir(("v", "pb", 100.0), ("pb", "pa", 1000.0))
    pickups = [_p("A", "pa"), _p("B", "pb")]
    travels = [_t("A", "pa"), _t("B", "pb")]
    demand = [_d("A", 5, vulnerable=5), _d("B", 6)]
    vehicles = [_v("v1", "v", 5)]

    with_bonus = _solve(g, pickups, travels, demand, vehicles)
    assert _served_by_pickup(with_bonus) == {"A": 5}
    assert with_bonus.weighted_value == pytest.approx(10.0)

    # Bonus off: both are worth 5 people -> the drive-time tie-break sends
    # the (single, faster to B) vehicle to B instead.
    without = _solve(g, pickups, travels, demand, vehicles, use_vulnerable_bonus=False)
    assert _served_by_pickup(without) == {"B": 5}
    assert without.weighted_value == pytest.approx(5.0)


def test_tiny_priority_weight_is_not_starved():
    # priority_weight 0.0001 rounds to 0 at integer scale; the solver must
    # still serve it (a >0 weight can never be worth 0 — KNOWN_ISSUES log).
    g = bidir(("start", "pa", 100.0))
    result = _solve(g, [_p("A", "pa")], [_t("A", "pa")], [_d("A", 5, weight=0.0001)],
                    [_v("v1", "start", 5)])
    assert result.served == 5


# --- synthetic: the time tie-break (D2) -----------------------------------------


def test_drive_to_pickup_counts_in_the_tie_break():
    # Equal value (5 people either way), equal hospital legs: only the
    # drive differs -> the nearer pickup wins. This is D2: the drive is
    # never in the objective's main term, only in the tie-break.
    g = bidir(("v", "pa", 1000.0), ("v", "pb", 100.0))
    result = _solve(
        g,
        [_p("A", "pa"), _p("B", "pb")],
        [_t("A", "pa"), _t("B", "pb")],
        [_d("A", 5), _d("B", 5)],
        [_v("v1", "v", 5)],
    )
    assert [a.pickup_id for a in result.assignments] == ["B"]


def test_hospital_leg_counts_in_the_tie_break():
    # Mirror image: drives equal, pickup->hospital leg differs (B's hospital
    # is far) -> A wins. Both legs of the trip make up the tie-break time.
    g = bidir(("v", "pa", 100.0), ("v", "pb", 100.0))
    result = _solve(
        g,
        [_p("A", "pa"), _p("B", "pb")],
        [_t("A", "pa", dist=500.0), _t("B", "pb", dist=1500.0)],
        [_d("A", 5), _d("B", 5)],
        [_v("v1", "v", 5)],
    )
    assert [a.pickup_id for a in result.assignments] == ["A"]


def test_tiebreak_flag_leaves_equal_value_solutions_to_stage_one():
    # use_time_tiebreak=False skips stage 2: the stage-1 optimum (5 people)
    # still holds, but *which* value-tied pickup gets served is arbitrary —
    # the drive distance is not in the objective (D2), only in the tie-break.
    g = bidir(("v", "pa", 1000.0), ("v", "pb", 100.0))
    result = _solve(
        g,
        [_p("A", "pa"), _p("B", "pb")],
        [_t("A", "pa"), _t("B", "pb")],
        [_d("A", 5), _d("B", 5)],
        [_v("v1", "v", 5)],
        use_time_tiebreak=False,
    )
    assert len(result.assignments) == 1
    assert result.served == 5
    assert result.optimal


def test_est_travel_min_covers_drive_plus_hospital_leg():
    # 1000 m drive + 500 m to hospital at 30 km/h = 1.5 km / 30 km/h = 3 min.
    # (assignments.csv reports this full-trip time, D10.)
    g = bidir(("v", "pa", 1000.0))
    result = _solve(g, [_p("A", "pa")], [_t("A", "pa", dist=500.0)], [_d("A", 5)],
                    [_v("v1", "v", 40)])
    [a] = result.assignments
    assert a.drive_distance_m == pytest.approx(1000.0)
    assert a.hospital_distance_m == pytest.approx(500.0)
    assert a.est_travel_min == pytest.approx(3.0)
    assert a.capacity == 40 and a.hospital_id == "h1"


# --- synthetic: contract guards ----------------------------------------------------


def test_rejects_mismatched_pickup_ids():
    g = bidir(("v", "pa", 100.0))
    with pytest.raises(SchemaError, match="travels"):
        _solve(g, [_p("A", "pa")], [_t("B", "pa")], [_d("A", 1)], [_v("v1", "v", 1)])


def test_rejects_duplicate_ids():
    g = bidir(("v", "pa", 100.0))
    with pytest.raises(SchemaError, match="vehicle_id"):
        _solve(g, [_p("A", "pa")], [_t("A", "pa")], [_d("A", 1)],
               [_v("v1", "v", 1), _v("v1", "v", 1)])
    with pytest.raises(SchemaError, match="pickup_id"):
        _solve(g, [_p("A", "pa"), _p("A", "pa")], [_t("A", "pa")], [_d("A", 1)],
               [_v("v1", "v", 1)])


def test_rejects_nodes_missing_from_the_graph():
    g = bidir(("v", "pa", 100.0))
    with pytest.raises(SchemaError, match="v1"):
        _solve(g, [_p("A", "pa")], [_t("A", "pa")], [_d("A", 1)], [_v("v1", "ghost", 1)])
    with pytest.raises(SchemaError, match="A"):
        _solve(g, [_p("A", "ghost")], [_t("A", "ghost")], [_d("A", 1)], [_v("v1", "v", 1)])


def test_rejects_bad_config_values():
    g = bidir(("v", "pa", 100.0))
    args = (g, [_p("A", "pa")], [_t("A", "pa")], [_d("A", 1)], [_v("v1", "v", 1)])
    with pytest.raises(ValueError, match="time_limit_s"):
        solve_allocation(*args, SolverConfig(time_limit_s=0))
    with pytest.raises(ValueError, match="vulnerable_bonus"):
        solve_allocation(*args, SolverConfig(vulnerable_bonus=-0.5))
    assert SolverConfig().time_limit_s == 12.0  # lead 2026-11-27: middle of 10-15 s


def test_result_types_and_ordering():
    g = bidir(("s1", "pa", 100.0), ("s2", "pb", 100.0))
    result = _solve(
        g,
        [_p("B", "pb"), _p("A", "pa")],  # deliberately shuffled input
        [_t("B", "pb"), _t("A", "pa")],
        [_d("B", 4), _d("A", 4)],
        [_v("v2", "s2", 4), _v("v1", "s1", 4)],
    )
    assert isinstance(result, SolveResult)
    assert all(isinstance(a, Assignment) for a in result.assignments)
    assert all(isinstance(u, UnservedCount) for u in result.unserved)
    assert [a.vehicle_id for a in result.assignments] == sorted(
        a.vehicle_id for a in result.assignments
    )
    assert result.optimal and result.value_optimal


# --- package exports --------------------------------------------------------------


def test_package_root_exports_solver_api():
    import vehicle_allocation as va

    for name in ("Assignment", "SolveResult", "SolverConfig", "UnservedCount", "solve_allocation"):
        assert hasattr(va, name), f"vehicle_allocation.{name} not exported"


# --- real Hyderabad (Sindh) graph ------------------------------------------------


@requires_real_graph
def test_real_graph_solves_end_to_end(real_graph, real_hospitals):
    # Scale + disconnected components: real forbidden pairs (vehicle can't
    # reach the pickup), and OSM string attributes must survive the whole
    # drive-time computation.
    stripped = strip_closed_roads(real_graph, [])
    hospitals = real_hospitals

    step = max(1, len(stripped) // 5)
    sample = sorted(stripped.nodes)[::step][:5]
    pickups = [_p(f"rp{i}", node) for i, node in enumerate(sample)]
    travels = best_hospitals(stripped, pickups, hospitals)
    demand = [_d(f"rp{i}", 10, weight=1.5) for i in range(len(sample))]
    vehicles = [_v(f"rv{i}", sample[(i + 1) % len(sample)], 20, speed=40.0)
                for i in range(3)]

    result = solve_allocation(stripped, pickups, travels, demand, vehicles)

    assert result.optimal
    assert result.served <= 60  # 3 x capacity 20 is all the fleet there is
    assert len(result.assignments) <= 3  # one trip per vehicle
    assert result.total_demand == 50
    assert result.served + sum(u.unserved_count for u in result.unserved) == 50
    demand_by = {d.pickup_id: d.demand_count for d in demand}
    for a in result.assignments:
        assert a.passengers <= 20
        assert a.drive_distance_m >= 0 and a.est_travel_min > 0
    served = _served_by_pickup(result)
    for pid, count in served.items():
        assert count <= demand_by[pid]
        assert not any(t.pickup_id == pid and t.hospital_id is None for t in travels)


@requires_real_graph
def test_real_graph_30_pickups_20_vehicles_is_solved_to_optimality(real_graph, real_hospitals):
    """D11 guard: with demand far above fleet capacity, every vehicle that can
    reach a pickup must be used, and people served must be proven optimal."""
    import random

    stripped = strip_closed_roads(real_graph, [])
    core = sorted(max(nx.strongly_connected_components(stripped), key=len))
    rnd = random.Random(1)
    pickup_nodes = rnd.sample(core, 30)
    pickups = [_p(f"rp{i}", n) for i, n in enumerate(pickup_nodes)]
    travels = best_hospitals(stripped, pickups, real_hospitals)
    demand = [_d(f"rp{i}", 60, vulnerable=rnd.randint(0, 5), weight=rnd.choice([1.0, 2.0]))
              for i in range(30)]
    vehicles = [_v(f"rv{i}", n, rnd.choice([4, 10, 40])) for i, n in enumerate(rnd.sample(core, 20))]

    result = solve_allocation(stripped, pickups, travels, demand, vehicles)

    assert any(t.hospital_id for t in travels)
    # value_optimal, not optimal: how long the travel-time tie-break proof
    # takes depends on the machine (KNOWN_ISSUES #43/#44)
    assert result.value_optimal
    assert result.vehicles_used == 20
    assert result.served == sum(v.capacity for v in vehicles)


@requires_real_graph
def test_people_and_priority_stages_are_proven_on_the_real_fleet(real_graph, real_hospitals):
    """KNOWN_ISSUES #43: the people and priority stages are proven quickly; only
    the travel-time tie-break proof is slow. The tie-break is switched off and
    the budget is generous, so this test does not depend on machine speed (a
    3 s budget failed on a slower computer) and ends as soon as both are proven."""
    import random

    from support import REAL_DIR
    from vehicle_allocation.loaders import load_vehicles

    vehicles = load_vehicles(REAL_DIR / "vehicles.csv", real_graph)
    stripped = strip_closed_roads(real_graph, [])
    rnd = random.Random(1)
    core = sorted(max(nx.strongly_connected_components(real_graph), key=len))
    pickups = [_p(f"pk_{i:02d}", n) for i, n in enumerate(rnd.sample(core, 12), 1)]
    demand = [
        _d(p.pickup_id, rnd.randint(10, 60), vulnerable=rnd.randint(0, 6), weight=rnd.choice([1.0, 1.5, 2.0]))
        for p in pickups
    ]
    travels = best_hospitals(stripped, pickups, real_hospitals)

    result = _solve(
        stripped, pickups, travels, demand, vehicles, time_limit_s=120.0, use_time_tiebreak=False
    )

    assert result.value_optimal and result.optimal
    assert result.served == 420  # every seat used (D16)
    assert result.weighted_value == pytest.approx(574.0)

