"""Chunk 4 tests: the one-call entrypoint ``run_allocation`` (PRD §3).

Wires strip → best-hospital → solver → routes → reason/summary assembly.
Rulings encoded here (session 2026-11-28):

* **Scenario in, dict out** — ``run_allocation(scenario, config)``: the
  caller hands the loaded :class:`Scenario` with the **raw** graph; closures
  are stripped internally on a copy (KNOWN_ISSUES #12), so the same object
  serves baseline (``closed_roads=[]``) and flood runs — Ch7's seam.
* **Reason enum** (unserved.csv): ``no_route`` when Ch2's None-triple marks
  the pickup unreachable (always, whatever the fleet did), otherwise
  ``capacity_exhausted`` if the pickup received ≥1 vehicle and
  ``insufficient_fleet`` if it received none — a per-pickup, local rule.
* **Summary**: PRD §3's four numbers plus diagnostics (weighted value,
  ``optimal`` flag, fleet size).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import networkx as nx
import pytest

from vehicle_allocation.allocation import UnservedRow, run_allocation
from vehicle_allocation.loaders import load_scenario
from vehicle_allocation.models import ClosedRoad, Demand, Hospital, Pickup, Scenario, Vehicle

ROOT = Path(__file__).resolve().parents[1]
TOY = ROOT / "data" / "toy"


def _bidir(*edges: tuple[str, str, float]) -> nx.DiGraph:
    g = nx.DiGraph()
    for u, v, length in edges:
        g.add_edge(u, v, length=float(length))
        g.add_edge(v, u, length=float(length))
    return g


def _node(g: nx.DiGraph, n: str, lon: float) -> nx.DiGraph:
    g.add_node(n, x=lon, y=17.5)
    return g


def _scenario(**over) -> Scenario:
    """Tiny synthetic town: a-b-c road, hospital on c, straight line east."""
    g = _bidir(("a", "b", 100.0), ("b", "c", 100.0), ("c", "d", 100.0), ("d", "e", 100.0))
    for n, lon in zip("abcde", (78.0, 78.1, 78.2, 78.3, 78.4)):
        _node(g, n, lon)
    base = dict(
        graph=g,
        pickups=[Pickup("p1", "b", "simulated"), Pickup("p2", "c", "simulated")],
        demand=[Demand("p1", 10, "simulated"), Demand("p2", 5, "simulated")],
        vehicles=[Vehicle("v1", "van", 4, "a", 30.0, "manual")],
        hospitals=[Hospital("h1", "d", "source_derived")],
        closed_roads=[],
        reachability=[],
    )
    base.update(over)
    return Scenario(**base)


# --- contract: keys, wiring, immutability -----------------------------------


def test_returns_exactly_the_four_contract_keys():
    result = run_allocation(load_scenario(TOY))
    assert set(result) == {"assignments", "routes", "unserved", "summary"}


def test_one_route_per_assignment_matching_ids():
    result = run_allocation(load_scenario(TOY))
    assert len(result["routes"]) == len(result["assignments"])
    by_vehicle = {a.vehicle_id: a for a in result["assignments"]}
    for r in result["routes"]:
        a = by_vehicle[r.vehicle_id]
        assert (r.pickup_id, r.hospital_id) == (a.pickup_id, a.hospital_id)
        assert r.data_label == a.data_label


def test_the_raw_graph_is_never_mutated():
    scenario = load_scenario(TOY)
    n_arcs = scenario.graph.number_of_edges()
    before = scenario.graph.has_edge("n2", "n5")
    run_allocation(scenario)  # flood run: strips internally on a copy
    assert scenario.graph.number_of_edges() == n_arcs
    assert scenario.graph.has_edge("n2", "n5") is before is True


def test_baseline_and_flood_from_the_same_raw_scenario_differ():
    """Ch7's seam: same object, closures in or out."""
    scenario = load_scenario(TOY)
    baseline = run_allocation(replace(scenario, closed_roads=[]))
    flood = run_allocation(scenario)
    assert baseline["summary"]["served"] != flood["summary"]["served"]
    # raw graph untouched by either run
    assert scenario.graph.has_edge("n2", "n9")


# --- reason enum (unserved.csv) ---------------------------------------------


def _reasons(result) -> dict[str, UnservedRow]:
    return {u.pickup_id: u for u in result["unserved"]}


def test_no_route_reason_wins_for_unreachable_pickups():
    result = run_allocation(load_scenario(TOY))  # flood run
    reasons = _reasons(result)
    # p3 = island (always), p2 = cut off by the n2-n9 closure (flood only)
    assert reasons["p3"].reason == "no_route"
    assert reasons["p2"].reason == "no_route"
    assert reasons["p3"].unserved_count == 8
    # no_route pickups are never assigned
    assert "p2" not in {a.pickup_id for a in result["assignments"]}
    assert all(u.reason in {"no_route", "insufficient_fleet", "capacity_exhausted"} for u in result["unserved"])


def test_capacity_exhausted_and_insufficient_fleet_in_one_run():
    # p1 (weight 2) beats p2 (weight 1) for the single 4-seat vehicle -> the
    # pickup that got a vehicle is capacity_exhausted, the one that got
    # nothing is insufficient_fleet — the per-pickup rule, side by side.
    s = _scenario(
        pickups=[Pickup("p1", "b", "simulated"), Pickup("p2", "c", "simulated")],
        demand=[Demand("p1", 10, "simulated", priority_weight=2.0), Demand("p2", 5, "simulated")],
        vehicles=[Vehicle("v1", "van", 4, "a", 30.0, "manual")],
    )
    reasons = _reasons(run_allocation(s))
    assert set(reasons) == {"p1", "p2"}
    assert reasons["p1"].reason == "capacity_exhausted"
    assert reasons["p1"].unserved_count == 6  # 10 demand - 4 carried
    assert reasons["p2"].reason == "insufficient_fleet"
    assert reasons["p2"].unserved_count == 5


def test_insufficient_fleet_when_the_pickup_received_no_vehicle():
    # v1 (cap 5) serves one of p1/p5; the other pickup gets 0 vehicles
    s = _scenario(
        pickups=[Pickup("p1", "b", "simulated"), Pickup("p5", "e", "simulated")],
        demand=[Demand("p1", 5, "simulated"), Demand("p5", 5, "simulated")],
        vehicles=[Vehicle("v1", "van", 5, "c", 30.0, "manual")],
        hospitals=[Hospital("h1", "d", "source_derived")],
    )
    result = run_allocation(s)
    reasons = _reasons(result)
    assigned = {a.pickup_id for a in result["assignments"]}
    assert len(assigned) == 1
    short = ({r.pickup_id: r for r in result["unserved"]}).keys()
    assert short  # one pickup was left out entirely
    for pid, row in reasons.items():
        assert row.reason == ("capacity_exhausted" if pid in assigned else "insufficient_fleet")
    # the pickup that got nothing is specifically insufficient_fleet
    unassigned = (set(reasons) - assigned).pop()
    assert reasons[unassigned].reason == "insufficient_fleet"
    assert reasons[unassigned].unserved_count == 5


def test_no_route_reason_beats_the_fleet_interpretation():
    # p9 sits on an isolated node: no vehicle can ever reach it, so it can
    # never be assigned — the reason is still no_route, not insufficient_fleet.
    g = _bidir(("a", "b", 100.0), ("b", "c", 100.0), ("c", "d", 100.0))
    for n, lon in zip("abcd", (78.0, 78.1, 78.2, 78.3)):
        _node(g, n, lon)
    _node(g, "e", 79.0)  # isolated: coordinates but no edges
    s = Scenario(
        graph=g,
        pickups=[Pickup("p1", "b", "simulated"), Pickup("p9", "e", "simulated")],
        demand=[Demand("p1", 5, "simulated"), Demand("p9", 5, "simulated")],
        vehicles=[Vehicle("v1", "van", 5, "a", 30.0, "manual")],
        hospitals=[Hospital("h1", "d", "source_derived")],
        closed_roads=[],
        reachability=[],
    )
    result = run_allocation(s)
    reasons = _reasons(result)
    assert reasons["p9"].reason == "no_route"
    assert "p9" not in {a.pickup_id for a in result["assignments"]}


def test_fully_served_pickups_get_no_row():
    # p2 (demand 3, weight 2) is fully served -> no unserved row; p1 only
    # gets 5 of 10 seats -> a capacity_exhausted row for p1 alone.
    s = _scenario(
        pickups=[Pickup("p1", "b", "simulated"), Pickup("p2", "c", "simulated")],
        demand=[Demand("p1", 8, "simulated"), Demand("p2", 3, "simulated", priority_weight=2.0)],
        vehicles=[
            Vehicle("v1", "van", 5, "a", 30.0, "manual"),
            Vehicle("v2", "van", 5, "b", 30.0, "manual"),
        ],
    )
    reasons = _reasons(run_allocation(s))
    assert set(reasons) == {"p1"}
    assert reasons["p1"].reason == "capacity_exhausted"
    assert reasons["p1"].unserved_count == 3  # 8 - 5 carried


# --- summary ----------------------------------------------------------------


def test_summary_reports_the_prd_numbers():
    scenario = load_scenario(TOY)
    result = run_allocation(scenario)
    s = result["summary"]
    assert set(s) >= {"total_demand", "served", "unserved", "vehicles_used"}
    assert s["total_demand"] == 99
    assert s["served"] + s["unserved"] == 99
    assert s["unserved"] == sum(u.unserved_count for u in result["unserved"])
    assert s["vehicles_used"] == len(result["assignments"])
    assert s["vehicles_available"] == len(scenario.vehicles)
    # diagnostics for D6 / the report
    assert isinstance(s["optimal"], bool)
    assert s["weighted_value"] > 0


def test_summary_served_equals_the_sum_of_assignment_passengers():
    result = run_allocation(load_scenario(TOY))
    assert result["summary"]["served"] == sum(a.passengers for a in result["assignments"])


# --- label propagation (PRD §4) ---------------------------------------------


def test_labels_survive_from_inputs_to_every_layer():
    scenario = load_scenario(TOY)
    demand = {d.pickup_id: d for d in scenario.demand}
    result = run_allocation(scenario)
    for a in result["assignments"]:
        assert a.data_label == demand[a.pickup_id].data_label
    for r in result["routes"]:
        assert r.data_label == demand[r.pickup_id].data_label
    for u in result["unserved"]:
        assert u.data_label == demand[u.pickup_id].data_label


def test_every_data_label_is_a_legal_enum_value():
    from vehicle_allocation.models import DATA_LABELS

    result = run_allocation(load_scenario(TOY))
    for rows in (result["assignments"], result["routes"], result["unserved"]):
        assert all(r.data_label in DATA_LABELS for r in rows)


# --- edge cases --------------------------------------------------------------


def test_empty_scenario_yields_empty_outputs():
    g = _node(_bidir(), "a", 78.0)
    s = Scenario(
        graph=g, pickups=[], demand=[], vehicles=[], hospitals=[], closed_roads=[], reachability=[]
    )
    result = run_allocation(s)
    assert result["assignments"] == []
    assert result["routes"] == []
    assert result["unserved"] == []
    assert result["summary"]["total_demand"] == 0
    assert result["summary"]["served"] == 0
    assert result["summary"]["vehicles_used"] == 0


def test_no_vehicles_means_everything_unserved_as_insufficient_fleet():
    s = _scenario(vehicles=[])
    result = run_allocation(s)
    reasons = _reasons(result)
    assert set(reasons) == {"p1", "p2"}
    assert all(r.reason == "insufficient_fleet" for r in reasons.values())
    assert result["summary"]["vehicles_used"] == 0
    assert result["summary"]["served"] == 0


def test_closed_road_never_appears_in_any_emitted_route():
    """PRD §4's edge-by-edge check against closed_roads.csv, on output routes."""
    scenario = load_scenario(TOY)
    closed = {frozenset((c.u, c.v)) for c in scenario.closed_roads}
    assert closed  # the toy's flood run really has closures to respect
    result = run_allocation(scenario)
    for r in result["routes"]:
        for u, v in zip(r.node_path, r.node_path[1:]):
            assert frozenset((u, v)) not in closed


def test_unserved_row_record_shape():
    result = run_allocation(load_scenario(TOY))
    row = _reasons(result)["p3"]
    assert isinstance(row, UnservedRow)
    assert row.pickup_id == "p3"
    assert row.reason == "no_route"
    assert isinstance(row.unserved_count, int)
    assert row.data_label == "simulated"
