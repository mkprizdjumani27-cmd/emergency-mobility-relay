"""The one-call entrypoint (Chunk 4, PRD §3): scenario -> result dict.

:func:`run_allocation` is the single call the app integrator needs: it takes
one loaded :class:`~vehicle_allocation.models.Scenario` (whose ``graph`` is
the **raw** road graph) and returns ``{assignments, routes, unserved,
summary}``. :func:`vehicle_allocation.outputs.write_outputs` turns that dict
into the PRD §3 files — orchestration here, serialization there.

Design notes (session 2026-11-28 rulings):

* **Scenario in, dict out.** The caller never pre-strips: closures are
  removed *inside* on a working copy (Ch2's contract), so the same
  :class:`Scenario` object serves both runs — baseline is
  ``replace(scenario, closed_roads=[])``, flood is the loaded scenario
  (Ch7's baseline-vs-flood seam). This also fixes Ch0's stale docstring that
  claimed the caller passes an already-stripped graph (KNOWN_ISSUES #12).
* **``reason`` enum** (``unserved.csv``, PRD §2.4) is decided here — the
  solver reports counts only (KNOWN_ISSUES #15):

  * ``no_route`` — Ch2's None-triple: no hospital reachable. Always wins;
    such a pickup can never be assigned.
  * ``capacity_exhausted`` — the pickup received ≥1 vehicle but demand
    still exceeded the seats it got.
  * ``insufficient_fleet`` — the pickup received no vehicle at all (the
    fleet's scarcity showed up elsewhere).

  A per-pickup, local rule (ruling 2026-11-28).
* **``data_label``** everywhere follows D4 (resolved 2026-11-28): the
  **demand row's** label — assignments, routes and unserved rows carry the
  same provenance rule, so outputs answer PRD §4's label-propagation
  criterion consistently.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from vehicle_allocation.models import DataLabel, Scenario
from vehicle_allocation.routes import build_routes
from vehicle_allocation.solver import SolveResult, SolverConfig, solve_allocation
from vehicle_allocation.travel import PickupTravel, best_hospitals, strip_closed_roads

__all__ = ["REASONS", "Reason", "UnservedRow", "run_allocation"]

Reason = Literal["no_route", "insufficient_fleet", "capacity_exhausted"]
#: Allowed ``unserved.csv`` ``reason`` values (PRD §2.4).
REASONS: frozenset[str] = frozenset(
    ("no_route", "insufficient_fleet", "capacity_exhausted")
)


@dataclass(frozen=True)
class UnservedRow:
    """One ``unserved.csv`` row: leftover demand + why (PRD §3)."""

    pickup_id: str
    unserved_count: int
    reason: Reason
    data_label: DataLabel


def _unserved_rows(solve: SolveResult, travels: list[PickupTravel]) -> list[UnservedRow]:
    """Attach the reason enum to the solver's per-pickup counts."""
    travel_by_id = {t.pickup_id: t for t in travels}
    assigned = {a.pickup_id for a in solve.assignments}
    rows: list[UnservedRow] = []
    for u in solve.unserved:
        travel = travel_by_id.get(u.pickup_id)
        if travel is None or travel.hospital_id is None:
            reason: Reason = "no_route"
        elif u.pickup_id in assigned:
            reason = "capacity_exhausted"
        else:
            reason = "insufficient_fleet"
        rows.append(
            UnservedRow(
                pickup_id=u.pickup_id,
                unserved_count=u.unserved_count,
                reason=reason,
                data_label=u.data_label,
            )
        )
    return rows


def _summary(solve: SolveResult, scenario: Scenario) -> dict:
    """PRD §3's four numbers + diagnostics (weighted value, D6's flag, fleet).

    ``data_labels`` lists the distinct provenance values in the run — the
    aggregate file's stand-in for SCHEMAS.md's per-file ``data_label``
    column (rows carry theirs individually).
    """
    labels = {a.data_label for a in solve.assignments} | {u.data_label for u in solve.unserved}
    return {
        "total_demand": solve.total_demand,
        "served": solve.served,
        "unserved": solve.total_demand - solve.served,
        "vehicles_used": solve.vehicles_used,
        "vehicles_available": len(scenario.vehicles),
        "weighted_value": solve.weighted_value,
        "optimal": solve.optimal,
        "data_labels": sorted(labels),
    }


def run_allocation(scenario: Scenario, config: SolverConfig | None = None) -> dict:
    """Run vehicle allocation for one scenario — the integrator's one call (PRD §3).

    Args:
        scenario: loaded scenario whose ``graph`` is the **raw** road graph;
            closed roads are stripped internally on a working copy, so the
            same object can run baseline (``closed_roads=[]``) and flood.
        config: allocator configuration (priority weights, tie-break, time
            budget) — :class:`~vehicle_allocation.solver.SolverConfig`;
            defaults solve the plain+weighted objective with a 12 s budget.

    Returns:
        dict with keys ``assignments`` (one trip per vehicle),
        ``routes`` (node path + geometry per assignment),
        ``unserved`` (:class:`UnservedRow` — count *and* reason) and
        ``summary`` (total demand, served, unserved, vehicles used, …).
        Feed it straight to
        :func:`vehicle_allocation.outputs.write_outputs` for the files.
    """
    stripped = strip_closed_roads(scenario.graph, scenario.closed_roads)
    travels = best_hospitals(stripped, scenario.pickups, scenario.hospitals)
    solve = solve_allocation(
        stripped, scenario.pickups, travels, scenario.demand, scenario.vehicles, config
    )
    routes = build_routes(
        stripped, solve.assignments, scenario.vehicles, travels, scenario.closed_roads
    )
    return {
        "assignments": solve.assignments,
        "routes": routes,
        "unserved": _unserved_rows(solve, travels),
        "summary": _summary(solve, scenario),
    }
