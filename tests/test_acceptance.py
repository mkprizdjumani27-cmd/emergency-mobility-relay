"""The PRD §4 acceptance suite — every criterion as a black-box test.

* **Black-box only.** Each criterion runs the public pipeline
  ``load_scenario`` → ``run_allocation`` → ``write_outputs`` and asserts on
  the *emitted files* — the app integrator's actual surface — never on
  intermediate records. (The two relocated synthetic twins build their
  ``Scenario`` in code instead of ``load_scenario``, but still assert on the
  emitted files.)
* **Layer tests overlap on purpose.** Some layer tests (``test_routes``,
  ``test_travel``, ``test_allocation``) also touch a criterion from inside
  their layer; this suite is the file-level proof, not the only check.
* **Isolated run:** ``uv run pytest -m acceptance`` (marker registered in
  ``pyproject.toml``).

PRD §4 → tests::

    §4.1 capacity            test_no_vehicle_carries_more_passengers_than_capacity
                              + test_caps_hold_when_demand_exceeds_the_fleet (synthetic, exact)
    §4.2 closed roads        test_no_assigned_route_uses_a_closed_road
    §4.3 no_route            test_cut_off_pickup_is_unserved_with_no_route_and_never_assigned
    §4.4 insufficient fleet  test_insufficient_fleet_leftover_shows_as_unserved
                              (includes the toy's per-pickup reason split; the
                              synthetic reason cases stay in test_allocation)
    §4.5 capacity edges      test_capacity_edge_cases_on_the_toy
                              + test_capacity_edge_cases_exact_on_a_synthetic_town
    §4.6 baseline vs flood   test_baseline_and_flood_differ_in_specific_ways
    §4.7 labels              test_simulated_inputs_keep_their_label_through_to_the_outputs
    extra                    test_real_graph_full_pipeline — toy + one real-graph smoke

Toy ground truth this suite pins (data/toy, see data/toy/README.md):
baseline serves 77 of 99 (fleet capacity 77 < reachable demand 91), flood
serves 61; ``p3`` is always ``no_route`` (island), ``p2`` flips to
``no_route`` once ``n2–n9`` is closed; ``p1`` demand 40 == ``v1`` capacity
40 is pinned across both modes; ``v4`` (capacity 2) carries ``p5``'s single
person in flood.
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import networkx as nx
import pytest

from support import read_rows, requires_real_graph, TOY
from vehicle_allocation.allocation import run_allocation
from vehicle_allocation.loaders import load_scenario
from vehicle_allocation.models import (
    DATA_LABELS,
    ClosedRoad,
    Demand,
    Hospital,
    Pickup,
    Scenario,
    Vehicle,
)
from vehicle_allocation.outputs import write_outputs
from vehicle_allocation.travel import best_hospitals

pytestmark = pytest.mark.acceptance



# --- helpers -------------------------------------------------------------------




def _summary(out: Path) -> dict:
    return json.loads((out / "summary.json").read_text(encoding="utf-8"))


def _vehicle_caps() -> dict[str, int]:
    """Input-side capacities from vehicles.csv (NOT the capacity column we wrote)."""
    return {r["vehicle_id"]: int(r["capacity"]) for r in read_rows(TOY / "vehicles.csv")}


def _demand_counts() -> dict[str, int]:
    return {r["pickup_id"]: int(r["demand_count"]) for r in read_rows(TOY / "demand_points.csv")}


def _demand_labels() -> dict[str, str]:
    return {r["pickup_id"]: r["data_label"] for r in read_rows(TOY / "demand_points.csv")}


def _closed_pairs() -> set[frozenset]:
    """Closed roads parsed straight from closed_roads.csv — PRD §4.2's named file."""
    with (TOY / "closed_roads.csv").open(newline="", encoding="utf-8") as fh:
        return {frozenset((r["u"], r["v"])) for r in csv.DictReader(fh)}


def _route_hops(out: Path) -> set[frozenset]:
    """Every consecutive node pair of every emitted route, as unordered pairs."""
    hops: set[frozenset] = set()
    for row in read_rows(out / "routes.csv"):
        nodes = row["node_path"].split()
        hops.update(frozenset((u, v)) for u, v in zip(nodes, nodes[1:]))
    return hops


def _routes_by_vehicle(out: Path) -> dict[str, str]:
    return {r["vehicle_id"]: r["node_path"] for r in read_rows(out / "routes.csv")}


def _served_by_pickup(out: Path) -> dict[str, int]:
    served: dict[str, int] = {}
    for row in read_rows(out / "assignments.csv"):
        served[row["pickup_id"]] = served.get(row["pickup_id"], 0) + int(row["passengers"])
    return served


def _unserved_rows(out: Path) -> dict[str, dict]:
    return {r["pickup_id"]: r for r in read_rows(out / "unserved.csv")}


def _assigned_pickups(out: Path) -> set[str]:
    return {r["pickup_id"] for r in read_rows(out / "assignments.csv")}


def _town(vehicles: list[Vehicle], demand: list[Demand]) -> Scenario:
    """Tiny synthetic town: ``s1—pa—h—pb—s2``, hospital ``h1`` at ``h``.

    Vehicles start at ``s1``/``s2`` next to their nearest pickup so every
    pairing is reachable and the travel-time tie-break is deterministic
    (v1 → pa, v2 → pb: drives of 100 m vs 300 m).
    """
    g = nx.DiGraph()
    for u, v in (("s1", "pa"), ("pa", "h"), ("h", "pb"), ("pb", "s2")):
        g.add_edge(u, v, length=100.0)
        g.add_edge(v, u, length=100.0)
    for n, lon in zip(("s1", "pa", "h", "pb", "s2"), (78.0, 78.1, 78.2, 78.3, 78.4)):
        g.add_node(n, x=lon, y=17.5)
    return Scenario(
        graph=g,
        pickups=[Pickup("A", "pa", "simulated"), Pickup("B", "pb", "simulated")],
        demand=demand,
        vehicles=vehicles,
        hospitals=[Hospital("h1", "h", "source_derived")],
        closed_roads=[],
        reachability=[],
    )


@pytest.fixture(scope="module")
def baseline(tmp_path_factory):
    """Toy run with closures ignored (the Ch7 baseline seam)."""
    out = tmp_path_factory.mktemp("acc_baseline")
    result = run_allocation(replace(load_scenario(TOY), closed_roads=[]))
    write_outputs(result, out)
    return SimpleNamespace(result=result, out=out)


@pytest.fixture(scope="module")
def flood(tmp_path_factory):
    """Toy run with closed_roads.csv applied."""
    out = tmp_path_factory.mktemp("acc_flood")
    result = run_allocation(load_scenario(TOY))
    write_outputs(result, out)
    return SimpleNamespace(result=result, out=out)


# --- PRD §4.1: no vehicle carries more passengers than its capacity -----------


def test_no_vehicle_carries_more_passengers_than_capacity(baseline, flood):
    caps = _vehicle_caps()
    demand = _demand_counts()
    for label, fx in (("baseline", baseline), ("flood", flood)):
        out = fx.out
        rows = read_rows(out / "assignments.csv")
        assert rows, f"{label}: toy must actually assign vehicles (vacuous otherwise)"
        seen: set[str] = set()
        served: dict[str, int] = {}
        for row in rows:
            # input-side capacity: a wrong capacity column can't self-certify
            assert int(row["passengers"]) <= caps[row["vehicle_id"]], (
                f"{label}: {row['vehicle_id']} carries {row['passengers']} "
                f"over its capacity {caps[row['vehicle_id']]}"
            )
            assert int(row["capacity"]) == caps[row["vehicle_id"]]
            assert int(row["passengers"]) >= 1, f"{label}: {row['vehicle_id']} assigned but empty"
            assert row["vehicle_id"] not in seen, f"{label}: {row['vehicle_id']} assigned twice (D1)"
            seen.add(row["vehicle_id"])
            served[row["pickup_id"]] = served.get(row["pickup_id"], 0) + int(row["passengers"])
        for pid, count in served.items():
            assert count <= demand[pid], f"{label}: {pid} served {count} > demand {demand[pid]}"


def test_caps_hold_when_demand_exceeds_the_fleet(tmp_path):
    """§4.1/§4.4, exact (synthetic fleet of 8+6 vs demand 10+10)."""
    out = tmp_path / "shortfall"
    scenario = _town(
        vehicles=[Vehicle("v1", "van", 8, "s1", 30.0, "manual"),
                  Vehicle("v2", "van", 6, "s2", 30.0, "manual")],
        demand=[Demand("A", 10, "simulated"), Demand("B", 10, "simulated")],
    )
    write_outputs(run_allocation(scenario), out)

    rows = read_rows(out / "assignments.csv")
    assert len(rows) == 2  # one trip per vehicle
    by_vehicle = {r["vehicle_id"]: int(r["passengers"]) for r in rows}
    assert by_vehicle == {"v1": 8, "v2": 6}  # 8 + 6 fleet capacity is all there is
    assert sum(by_vehicle.values()) == 14
    unserved = _unserved_rows(out)
    assert sum(int(r["unserved_count"]) for r in unserved.values()) == 20 - 14
    assert all(r["reason"] == "capacity_exhausted" for r in unserved.values())
    summary = _summary(out)
    assert summary["served"] == 14
    assert summary["served"] + summary["unserved"] == summary["total_demand"] == 20


# --- PRD §4.2: no assigned route uses a closed road ----------------------------


def test_no_assigned_route_uses_a_closed_road(baseline, flood):
    """Edge-by-edge against closed_roads.csv, as the PRD names the file."""
    closed = _closed_pairs()
    assert len(closed) == 2  # the toy's two closures really exist

    # Non-vacuity: baseline ignores closures, and reaching p2 is *only*
    # possible over the closed n2–n9 spur (dead end off n2) — topology, not
    # a tie-break, so baseline provably drives closed roads.
    base_hops = _route_hops(baseline.out)
    assert base_hops & closed, "baseline should drive closed roads (else this check is vacuous)"

    flood_hops = _route_hops(flood.out)
    assert flood_hops, "flood run must emit routes"
    assert not (flood_hops & closed), (
        f"flood routes drive closed roads: {sorted(map(sorted, flood_hops & closed))}"
    )

    # n2–n5 (1000 m) is v1's strict shortest way to p1 at baseline; with it
    # closed, v1 must take the n1–n4–n5 detour (no tie involved).
    def v1_path(out: Path) -> str:
        return next(r["node_path"] for r in read_rows(out / "routes.csv") if r["vehicle_id"] == "v1")

    assert v1_path(baseline.out) == "n1 n2 n5 n6 n7"
    assert v1_path(flood.out) == "n1 n4 n5 n6 n7"


# --- PRD §4.3: no-route pickup shows as unserved, never assigned ---------------


def test_cut_off_pickup_is_unserved_with_no_route_and_never_assigned(baseline, flood):
    demand = _demand_counts()
    f_unserved, f_assigned = _unserved_rows(flood.out), _assigned_pickups(flood.out)
    # flood: p3 island (always) + p2 severed by the n2–n9 closure
    for pid in ("p2", "p3"):
        assert f_unserved[pid]["reason"] == "no_route"
        assert int(f_unserved[pid]["unserved_count"]) == demand[pid]
        assert pid not in f_assigned, f"flood: no_route pickup {pid} was assigned"

    # baseline: the island is still cut off — and p2 *is* reachable (it is
    # assigned; its exact served count is pinned in §4.6), proving the closure
    # is what flips it in flood.
    b_unserved, b_assigned = _unserved_rows(baseline.out), _assigned_pickups(baseline.out)
    assert b_unserved["p3"]["reason"] == "no_route"
    assert "p3" not in b_assigned
    assert "p2" in b_assigned


# --- PRD §4.4: insufficient fleet leaves an unserved leftover ------------------


def test_insufficient_fleet_leftover_shows_as_unserved(baseline):
    """§4.4, plus the toy's per-pickup reason split (DECISIONS D9).

    The toy-side reason pin moved here; the synthetic precedence cases stay
    in ``test_allocation`` as layer tests.
    """
    out = baseline.out
    caps = _vehicle_caps()
    total_capacity = sum(caps.values())  # 77
    demand = _demand_counts()
    no_route_demand = sum(
        int(r["unserved_count"]) for r in _unserved_rows(out).values() if r["reason"] == "no_route"
    )
    reachable_demand = sum(demand.values()) - no_route_demand  # 99 - 8 = 91
    summary = _summary(out)

    assert total_capacity < reachable_demand, "toy must demonstrate insufficient fleet"
    assert summary["served"] <= total_capacity
    assert summary["served"] < reachable_demand

    fleet_leftover = sum(
        int(r["unserved_count"])
        for r in _unserved_rows(out).values()
        if r["reason"] in {"capacity_exhausted", "insufficient_fleet"}
    )
    assert fleet_leftover == reachable_demand - summary["served"] == 14  # p2:8 p4:5 p5:1
    assert summary["served"] + summary["unserved"] == summary["total_demand"] == 99
    assert sum(int(r["unserved_count"]) for r in _unserved_rows(out).values()) == summary["unserved"]

    # per-pickup reason split (DECISIONS D9) exactly as it lands in the file:
    # p2/p4 got vehicles but ran out, p5 got none, p3 is unreachable.
    unserved = _unserved_rows(out)
    assert {pid: r["reason"] for pid, r in sorted(unserved.items())} == {
        "p2": "capacity_exhausted",
        "p3": "no_route",
        "p4": "capacity_exhausted",
        "p5": "insufficient_fleet",
    }
    assert {pid: int(r["unserved_count"]) for pid, r in sorted(unserved.items())} == {
        "p2": 8,
        "p3": 8,
        "p4": 5,
        "p5": 1,
    }


# --- PRD §4.5: capacity edge cases ----------------------------------------------


def test_capacity_edge_cases_on_the_toy(baseline, flood):
    caps, demand = _vehicle_caps(), _demand_counts()
    b_rows = {r["vehicle_id"]: r for r in read_rows(baseline.out / "assignments.csv")}
    f_rows = {r["vehicle_id"]: r for r in read_rows(flood.out / "assignments.csv")}

    # demand exactly equal to capacity: v1 fills p1 exactly (both modes, pinned)
    assert demand["p1"] == caps["v1"] == 40
    for rows, label in ((b_rows, "baseline"), (f_rows, "flood")):
        assert int(rows["v1"]["passengers"]) == 40 == int(rows["v1"]["capacity"])

    # demand of 1: baseline can't serve it (unserved_count exactly 1, never smudged),
    # flood serves exactly one person
    assert demand["p5"] == 1
    assert int(_unserved_rows(baseline.out)["p5"]["unserved_count"]) == 1
    assert int(f_rows["v4"]["passengers"]) == 1

    # vehicle larger than demand: v4 capacity 2 > demand 1 -> carries 1, never 2
    assert int(f_rows["v4"]["capacity"]) == caps["v4"] == 2
    assert int(f_rows["v4"]["passengers"]) < int(f_rows["v4"]["capacity"])


def test_capacity_edge_cases_exact_on_a_synthetic_town(tmp_path):
    """§4.5 exact on a synthetic town."""
    out = tmp_path / "edge_cases"
    scenario = _town(
        vehicles=[Vehicle("v1", "van", 5, "s1", 30.0, "manual"),
                  Vehicle("v2", "van", 5, "s2", 30.0, "manual")],
        demand=[Demand("A", 5, "simulated"), Demand("B", 1, "simulated")],
    )
    write_outputs(run_allocation(scenario), out)

    assert _served_by_pickup(out) == {"A": 5, "B": 1}
    by_vehicle = {r["vehicle_id"]: int(r["passengers"]) for r in read_rows(out / "assignments.csv")}
    assert by_vehicle["v1"] == 5  # demand exactly == capacity -> exact fill
    assert by_vehicle["v2"] == 1  # demand of 1, vehicle larger than demand -> 1, not more
    assert not _unserved_rows(out)
    assert _summary(out)["served"] == 6


# --- PRD §4.6: baseline vs flood give different results -------------------------


def test_baseline_and_flood_differ_in_specific_ways(tmp_path):
    """Ch7's seam: one raw scenario, closures in or out, *specific* differences."""
    scenario = load_scenario(TOY)
    base_out, flood_out = tmp_path / "base", tmp_path / "flood"
    write_outputs(run_allocation(replace(scenario, closed_roads=[])), base_out)
    write_outputs(run_allocation(scenario), flood_out)

    base_sum, flood_sum = _summary(base_out), _summary(flood_out)
    # headline: closures cost 16 served people and one vehicle's work
    assert (base_sum["served"], base_sum["unserved"], base_sum["vehicles_used"]) == (77, 22, 4)
    assert (flood_sum["served"], flood_sum["unserved"], flood_sum["vehicles_used"]) == (61, 38, 3)
    assert base_sum["total_demand"] == flood_sum["total_demand"] == 99

    # p2 flips from served (22) to fully unserved no_route (30)
    assert int(_served_by_pickup(base_out)["p2"]) == 22
    assert "p2" not in _assigned_pickups(flood_out)
    assert _unserved_rows(flood_out)["p2"]["reason"] == "no_route"
    assert int(_unserved_rows(flood_out)["p2"]["unserved_count"]) == 30

    # p1 (demand == v1 capacity) stays pinned at 40 in both modes — that
    # pin lives in §4.5; here only the *changes* matter:
    # p5 flips unserved → served by the freed-up v4
    assert "p5" not in _served_by_pickup(base_out)
    assert int(_served_by_pickup(flood_out)["p5"]) == 1

    # the raw graph is untouched by either run (same object serves both;
    # n2-n5 is already pinned by test_allocation's never-mutated test)
    assert scenario.graph.has_edge("n2", "n9")


# --- PRD §4.7: simulated inputs keep their label through to the outputs --------


def test_simulated_inputs_keep_their_label_through_to_the_outputs(baseline, flood):
    labels = _demand_labels()
    vehicle_labels = {r["vehicle_id"]: r["data_label"] for r in read_rows(TOY / "vehicles.csv")}

    # D4: the row carries the *demand* row's label, not the vehicle's —
    # v1 is manual / p1 simulated, and (flood) v3 is simulated / p4 manual.
    assert vehicle_labels["v1"] == "manual" and labels["p1"] == "simulated"
    assert vehicle_labels["v3"] == "simulated" and labels["p4"] == "manual"

    for label, fx in (("baseline", baseline), ("flood", flood)):
        out = fx.out
        for filename in ("assignments.csv", "unserved.csv", "routes.csv"):
            for row in read_rows(out / filename):
                assert row["data_label"] in DATA_LABELS, (
                    f"{label}/{filename}: {row['pickup_id']} label "
                    f"{row['data_label']!r} is not a legal enum value"
                )
                assert row["data_label"] == labels[row["pickup_id"]], (
                    f"{label}/{filename}: {row['pickup_id']} lost its label "
                    f"(expected {labels[row['pickup_id']]}, got {row['data_label']})"
                )
        by_vehicle = {r["vehicle_id"]: r for r in read_rows(out / "assignments.csv")}
        if label == "baseline":
            assert by_vehicle["v1"]["data_label"] == "simulated"  # vehicle says manual
        else:
            assert by_vehicle["v3"]["data_label"] == "manual"  # vehicle says simulated
        present = {r["data_label"] for r in read_rows(out / "assignments.csv")}
        assert {"simulated", "manual"} <= present, f"{label}: both labels must appear"

    for fx in (baseline, flood):
        assert {"simulated", "manual"} <= set(_summary(fx.out)["data_labels"])


# --- extra (user ruling 2026-12-01): one real-graph smoke criterion ------------


@requires_real_graph
def test_real_graph_full_pipeline(tmp_path, real_graph, real_hospitals):
    """Full file-level pipeline on the real Hyderabad graph + closure re-run."""
    graph, hospitals = real_graph, real_hospitals

    # sample candidates, keep only nodes a hospital is reachable from, and
    # start every vehicle *at* its pickup's node so feasible pairs are
    # guaranteed despite disconnected pockets (KNOWN_ISSUES #11)
    step = max(1, len(graph) // 10)
    sample = sorted(graph.nodes)[::step][:10]
    candidates = [Pickup(f"rp{i}", node, "simulated") for i, node in enumerate(sample)]
    travels = best_hospitals(graph, candidates, hospitals)
    reachable = [p for p, t in zip(candidates, travels) if t.hospital_id is not None]
    assert len(reachable) >= 3, "sampled real nodes must reach a hospital"

    pickups = reachable[:4]
    vehicles = [
        Vehicle(f"rv{i}", "van", 20, p.node, 40.0, "manual") for i, p in enumerate(pickups[:3])
    ]
    demand = [Demand(p.pickup_id, 10, "simulated") for p in pickups]
    scenario = Scenario(
        graph=graph,
        pickups=pickups,
        demand=demand,
        vehicles=vehicles,
        hospitals=hospitals,
        closed_roads=[],
        reachability=[],
    )

    out = tmp_path / "base"
    write_outputs(run_allocation(scenario), out)

    rows = read_rows(out / "assignments.csv")
    assert rows, "vehicles start at their pickup's node — assignments can't be empty"
    for row in rows:
        assert int(row["passengers"]) <= int(row["capacity"]) == 20
        assert row["data_label"] == "simulated"  # demand rows are simulated (D4)
    summary = _summary(out)
    assert summary["total_demand"] == 40
    assert summary["served"] + summary["unserved"] == 40
    assert sum(int(r["unserved_count"]) for r in _unserved_rows(out).values()) == summary["unserved"]

    # §4.2 at scale: close the first hop of an emitted route, re-run, assert
    # no flood route drives it (either direction) and the routes change
    base_routes = _routes_by_vehicle(out)
    hop = next(
        (u, v)
        for path in base_routes.values()
        for u, v in zip(path.split(), path.split()[1:])
    )
    closed = frozenset(hop)
    assert closed in _route_hops(out)  # we really closed a driven road

    flood_out = tmp_path / "flood"
    flood_scenario = replace(scenario, closed_roads=[ClosedRoad(hop[0], hop[1], "manual", "smoke")])
    write_outputs(run_allocation(flood_scenario), flood_out)

    # non-vacuity: the closure must cost *rerouting*, not service — other
    # vehicles' pickups stay reachable, so the flood run still assigns
    flood_rows = read_rows(flood_out / "assignments.csv")
    assert flood_rows, "closure must reroute, not zero out the whole run"
    assert not (_route_hops(flood_out) & {closed}), "real-graph route drives the closed road"
    assert _routes_by_vehicle(flood_out) != base_routes, "closure must change the emitted routes"
    assert scenario.graph.has_edge(hop[0], hop[1])  # raw graph never mutated
    flood_sum = _summary(flood_out)
    assert flood_sum["served"] > 0
    assert flood_sum["served"] + flood_sum["unserved"] == flood_sum["total_demand"] == 40


# --- the committed real scenario (data/hyderabad) -------------------------------


@requires_real_graph
def test_real_hyderabad_scenario_meets_the_prd_criteria(tmp_path):
    """The team's real inputs, end to end: capacity (§4.1), closed roads (§4.2),
    and served + unserved adding up to demand (§4.4), in both modes."""
    from support import REAL_DIR
    from vehicle_allocation.solver import SolverConfig

    if not (REAL_DIR / "pickup_points.csv").exists():
        pytest.skip("real scenario inputs are not complete")
    scenario = load_scenario(REAL_DIR)
    closed = {frozenset((r.u, r.v)) for r in scenario.closed_roads}
    capacity = {r["vehicle_id"]: int(r["capacity"]) for r in read_rows(REAL_DIR / "vehicles.csv")}
    demand = {r["pickup_id"]: int(r["demand_count"]) for r in read_rows(REAL_DIR / "demand_points.csv")}
    seats = sum(capacity.values())

    for mode, run in (("baseline", replace(scenario, closed_roads=[])), ("flood", scenario)):
        out = tmp_path / mode
        write_outputs(run_allocation(run, SolverConfig(time_limit_s=6.0)), out)
        rows = read_rows(out / "assignments.csv")
        assert rows, f"{mode}: no assignments"
        assert len({r["vehicle_id"] for r in rows}) == len(rows), f"{mode}: a vehicle has two trips"
        served: dict[str, int] = {}
        for r in rows:
            assert 1 <= int(r["passengers"]) <= capacity[r["vehicle_id"]], f"{mode}: {r}"
            served[r["pickup_id"]] = served.get(r["pickup_id"], 0) + int(r["passengers"])
        unserved = {r["pickup_id"]: int(r["unserved_count"]) for r in read_rows(out / "unserved.csv")}
        for pid, count in demand.items():
            assert served.get(pid, 0) + unserved.get(pid, 0) == count, f"{mode}: {pid}"
        summary = _summary(out)
        assert summary["served"] == sum(served.values()) <= seats
        assert summary["served"] + summary["unserved"] == sum(demand.values())
        assert summary["value_optimal"], f"{mode}: people served not proven optimal"
        if mode == "flood":
            assert not (_route_hops(out) & closed), "flood route drives a closed road"

