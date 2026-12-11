"""Tests for the baseline-vs-flood comparison and report numbers (PRD §6, Days 9–10).

``compare_scenario`` runs one raw scenario three ways — baseline (no
closures), flood, and flood with the PRD §5 priority weights switched off —
and ``write_comparison`` turns that into the report files. Toy numbers pinned
here match ``data/toy/README.md`` and the acceptance suite.
"""

from __future__ import annotations

import json

import pytest

from support import TOY, bidir, read_rows
from vehicle_allocation import compare_scenario, load_scenario, write_comparison
from vehicle_allocation.__main__ import main
from vehicle_allocation.compare import BY_PICKUP_HEADER
from vehicle_allocation.solver import SolverConfig
from vehicle_allocation.models import ClosedRoad, Demand, Hospital, Pickup, Scenario, Vehicle


@pytest.fixture(scope="module")
def toy():
    scenario = load_scenario(TOY)
    return scenario, compare_scenario(scenario)


def _tradeoff_scenario() -> Scenario:
    """v1 (4 seats) sits next to B, v2 (3 seats) next to A; A is urgent (weight 5).

    Both plans serve all 7 seats (people come first, D16). With priority
    weights the bigger vehicle goes to A (A 4, B 3); without them each takes
    its near pickup (A 3, B 4). With ``people_first=False`` both vehicles go
    to A: 5 people, value 25, and B gets nobody.
    """
    g = bidir(
        ("s1", "pb", 100.0), ("s2", "pa", 100.0),
        ("s1", "pa", 1000.0), ("s2", "pb", 1000.0),
        ("pa", "h", 100.0), ("pb", "h", 100.0),
    )
    for i, n in enumerate(("s1", "s2", "pa", "pb", "h")):
        g.add_node(n, x=68.3 + i / 100, y=25.4)
    return Scenario(
        graph=g,
        pickups=[Pickup("A", "pa", "simulated"), Pickup("B", "pb", "simulated")],
        demand=[
            Demand("A", 5, "simulated", vulnerable_count=2, priority_weight=5.0),
            Demand("B", 5, "manual"),
        ],
        vehicles=[
            Vehicle("v1", "van", 4, "s1", 30.0, "manual"),
            Vehicle("v2", "van", 3, "s2", 30.0, "manual"),
        ],
        hospitals=[Hospital("h1", "h", "source_derived")],
        closed_roads=[],
        reachability=[],
    )


# --- baseline vs flood on the toy ---------------------------------------------


def test_toy_headline_numbers_per_mode(toy):
    _, comp = toy
    stats = comp["stats"]
    assert stats["closed_roads"] == 2
    base, flood = stats["baseline"], stats["flood"]
    assert (base["total_demand"], base["served"], base["unserved"], base["vehicles_used"]) == (99, 77, 22, 4)
    assert (flood["total_demand"], flood["served"], flood["unserved"], flood["vehicles_used"]) == (99, 61, 38, 3)
    assert base["served_pct"] == pytest.approx(77.8, abs=0.05)
    assert flood["served_pct"] == pytest.approx(61.6, abs=0.05)
    assert base["vehicles_available"] == flood["vehicles_available"] == 4


def test_toy_flood_impact_is_reported_as_differences(toy):
    _, comp = toy
    impact = comp["stats"]["flood_vs_baseline"]
    assert impact["served"] == -16
    assert impact["unserved"] == 16
    assert impact["vehicles_used"] == -1
    # the n2–n9 closure severs p2 (30 people); p3 is an island in both modes
    assert impact["newly_no_route"] == ["p2"]
    assert impact["people_cut_off"] == 30  # p2's whole demand ...
    assert impact["baseline_served_at_cut_off"] == 22  # ... of which the baseline served 22
    assert impact["newly_unserved"] == ["p2"]


def test_toy_unserved_is_broken_down_by_reason(toy):
    _, comp = toy
    base, flood = comp["stats"]["baseline"], comp["stats"]["flood"]
    assert base["unserved_by_reason"]["no_route"] == 8  # p3
    assert flood["unserved_by_reason"]["no_route"] == 38  # p3 + p2
    for mode in (base, flood):
        assert set(mode["unserved_by_reason"]) == {"no_route", "insufficient_fleet", "capacity_exhausted"}
        assert sum(mode["unserved_by_reason"].values()) == mode["unserved"]


def test_toy_route_and_time_totals(toy):
    _, comp = toy
    base, flood = comp["stats"]["baseline"], comp["stats"]["flood"]
    assert (base["total_route_km"], flood["total_route_km"]) == (17.8, 9.2)
    assert (base["mean_trip_min"], flood["mean_trip_min"]) == (7.89, 6.53)


def test_toy_unweighted_flood_run_is_reported_too(toy):
    _, comp = toy
    plain = comp["stats"]["flood_plain"]
    assert (plain["served"], plain["unserved"], plain["vehicles_used"]) == (61, 38, 3)


def test_toy_vulnerable_passengers_are_counted_first(toy):
    _, comp = toy
    base, flood = comp["stats"]["baseline"], comp["stats"]["flood"]
    assert base["vulnerable_total"] == flood["vulnerable_total"] == 9
    # baseline: p1 fully served (5), p5 unserved, p3 island
    assert base["vulnerable_served"] == 5
    # flood: v4 is freed up for p5's one vulnerable passenger
    assert flood["vulnerable_served"] == 6


def test_toy_per_pickup_rows(toy):
    _, comp = toy
    rows = {r["pickup_id"]: r for r in comp["pickups"]}
    assert set(rows) == {"p1", "p2", "p3", "p4", "p5"}
    assert (rows["p2"]["baseline_served"], rows["p2"]["flood_served"], rows["p2"]["flood_reason"]) == (22, 0, "no_route")
    assert (rows["p5"]["baseline_served"], rows["p5"]["flood_served"], rows["p5"]["flood_reason"]) == (0, 1, "")
    assert rows["p1"]["baseline_served"] == rows["p1"]["flood_served"] == 40
    assert rows["p3"]["flood_reason"] == "no_route"
    assert rows["p4"]["data_label"] == "manual" and rows["p1"]["data_label"] == "simulated"


def test_comparison_does_not_mutate_the_scenario(toy):
    scenario, _ = toy
    assert len(scenario.closed_roads) == 2
    assert scenario.graph.has_edge("n2", "n9") and scenario.graph.has_edge("n2", "n5")


def test_stats_record_provenance_and_limitations(toy):
    _, comp = toy
    stats = comp["stats"]
    assert stats["input_labels"] == {
        "pickups": ["simulated"],
        "demand": ["manual", "simulated"],
        "vehicles": ["manual", "simulated"],
        "hospitals": ["source_derived"],
        "closed_roads": ["manual"],
    }
    assert any("Hospital capacity" in s for s in stats["limitations"])


def test_closure_that_cuts_a_pickup_off_from_every_vehicle_is_flagged(tmp_path):
    # A still reaches the hospital, but the only road from the depot to A is
    # closed: D15 labels it insufficient_fleet, so the report must say more.
    g = bidir(("depot", "pa", 100.0), ("pa", "h", 100.0), ("depot", "pb", 100.0), ("pb", "h", 100.0))
    g.remove_edge("pa", "h"), g.remove_edge("h", "pa")
    g.add_edge("pa", "h", length=100.0)  # one-way out of A: vehicles cannot come back in via h
    for i, n in enumerate(("depot", "pa", "pb", "h")):
        g.add_node(n, x=68.3 + i / 100, y=25.4)
    scenario = Scenario(
        graph=g,
        pickups=[Pickup("A", "pa", "source_derived"), Pickup("B", "pb", "source_derived")],
        demand=[Demand("A", 4, "source_derived"), Demand("B", 4, "source_derived")],
        vehicles=[
            Vehicle("v1", "van", 4, "depot", 30.0, "manual"),
            Vehicle("v2", "van", 4, "depot", 30.0, "manual"),
        ],
        hospitals=[Hospital("h1", "h", "source_derived")],
        closed_roads=[ClosedRoad("depot", "pa", "simulated"), ClosedRoad("pa", "depot", "simulated")],
        reachability=[],
    )
    comp = compare_scenario(scenario)
    impact = comp["stats"]["flood_vs_baseline"]
    assert comp["stats"]["closed_roads"] == 1  # (u, v) and (v, u) are one road
    assert impact["newly_no_route"] == []
    assert impact["newly_unserved"] == ["A"]
    assert comp["stats"]["input_labels"]["closed_roads"] == ["simulated"]

    text = write_comparison(comp, tmp_path)["comparison.md"].read_text(encoding="utf-8")
    assert "A (`insufficient_fleet`)" in text
    assert "closed roads = simulated" in text


# --- PRD §5: the priority tradeoff ----------------------------------------------


def test_priority_moves_seats_but_never_costs_people():
    comp = compare_scenario(_tradeoff_scenario())
    stats = comp["stats"]
    assert stats["flood"]["served"] == stats["flood_plain"]["served"] == 7
    trade = stats["priority_tradeoff"]
    assert trade["served"] == 0  # D16: weighting never reduces people served ...
    assert trade["vulnerable_served"] == 0  # (A's two vulnerable ride either way)
    assert trade["gaining"] == ["A"]  # ... it moves a seat to the urgent pickup
    assert trade["losing"] == ["B"]
    rows = {r["pickup_id"]: r for r in comp["pickups"]}
    assert (rows["A"]["flood_served"], rows["A"]["flood_plain_served"]) == (4, 3)
    assert (rows["B"]["flood_served"], rows["B"]["flood_plain_served"]) == (3, 4)


def test_weighted_first_mode_shows_who_is_left_behind():
    comp = compare_scenario(_tradeoff_scenario(), SolverConfig(people_first=False))
    stats = comp["stats"]
    assert (stats["flood"]["served"], stats["flood_plain"]["served"]) == (5, 7)
    trade = stats["priority_tradeoff"]
    assert trade["served"] == -2  # weighting costs two people overall ...
    assert trade["gaining"] == ["A"]  # ... to fully serve the urgent pickup
    assert trade["losing"] == ["B"]
    rows = {r["pickup_id"]: r for r in comp["pickups"]}
    assert (rows["A"]["flood_served"], rows["B"]["flood_served"]) == (5, 0)


def test_report_markdown_spells_out_the_tradeoff(tmp_path):
    comp = compare_scenario(_tradeoff_scenario())
    text = write_comparison(comp, tmp_path)["comparison.md"].read_text(encoding="utf-8")
    assert "serves 7 people (2 vulnerable); without them it serves 7 (2 vulnerable)" in text
    assert "gain from prioritising: A" in text
    assert "fewer seats: B" in text


def test_tradeoff_is_empty_when_weights_change_nothing():
    scenario = _tradeoff_scenario()
    scenario.demand = [Demand("A", 5, "simulated"), Demand("B", 5, "manual")]
    trade = compare_scenario(scenario)["stats"]["priority_tradeoff"]
    assert trade == {"served": 0, "vulnerable_served": 0, "gaining": [], "losing": []}


# --- files -------------------------------------------------------------------------


def test_write_comparison_emits_the_runs_and_the_report_files(toy, tmp_path):
    _, comp = toy
    paths = write_comparison(comp, tmp_path)
    for mode in ("baseline", "flood", "flood_plain"):
        assert {p.name for p in (tmp_path / mode).iterdir()} == {
            "assignments.csv", "unserved.csv", "routes.csv", "routes.geojson", "summary.json",
        }
    assert set(paths) == {"comparison.json", "comparison_by_pickup.csv", "comparison.md"}
    assert json.loads(paths["comparison.json"].read_text(encoding="utf-8")) == comp["stats"]

    rows = read_rows(paths["comparison_by_pickup.csv"])
    assert list(rows[0]) == BY_PICKUP_HEADER
    assert [r["pickup_id"] for r in rows] == ["p1", "p2", "p3", "p4", "p5"]
    p2 = rows[1]
    assert (p2["baseline_served"], p2["flood_served"], p2["flood_reason"]) == ("22", "0", "no_route")


def test_report_markdown_states_numbers_wording_and_limits(toy, tmp_path):
    _, comp = toy
    text = write_comparison(comp, tmp_path)["comparison.md"].read_text(encoding="utf-8")
    assert "| People served | 77 | 61 | -16 |" in text
    assert "| Total route length (km) | 17.8 | 9.2 | -8.6 |" in text
    assert "30 people are waiting there; 22 of them were served in the baseline" in text
    assert "p2" in text and "no_route" in text
    assert "avoiding roads marked closed" in text
    assert "safe" not in text.lower()
    assert "Hospital capacity" in text
    assert "demand = manual, simulated" in text  # provenance is stated per input


def test_report_separates_the_two_optimality_claims(toy, tmp_path):
    import copy

    _, comp = toy
    proven = write_comparison(comp, tmp_path / "a")["comparison.md"].read_text(encoding="utf-8")
    assert "People served is proven optimal in every run" in proven
    assert "best found" not in proven

    tie_break_cut = copy.copy(comp)
    tie_break_cut["stats"] = copy.deepcopy(comp["stats"])
    tie_break_cut["stats"]["flood"]["optimal"] = False
    text = write_comparison(tie_break_cut, tmp_path / "b")["comparison.md"].read_text(encoding="utf-8")
    assert "People served is proven optimal in every run" in text
    assert "trip times are the best found" in text

    value_cut = copy.copy(comp)
    value_cut["stats"] = copy.deepcopy(tie_break_cut["stats"])
    value_cut["stats"]["flood"]["value_optimal"] = False
    text = write_comparison(value_cut, tmp_path / "c")["comparison.md"].read_text(encoding="utf-8")
    assert "People served is proven optimal" not in text
    assert "Rerun with a higher --time-limit" in text


def test_writing_twice_is_byte_identical(toy, tmp_path):
    _, comp = toy
    a = write_comparison(comp, tmp_path / "a")
    b = write_comparison(comp, tmp_path / "b")
    for name in a:
        assert a[name].read_bytes() == b[name].read_bytes()


# --- command line ---------------------------------------------------------------------


def test_cli_runs_a_scenario_directory_end_to_end(tmp_path, capsys):
    assert main([str(TOY), str(tmp_path / "out")]) == 0
    stats = json.loads((tmp_path / "out" / "comparison.json").read_text(encoding="utf-8"))
    assert stats["baseline"]["served"] == 77 and stats["flood"]["served"] == 61
    assert "77" in capsys.readouterr().out


def test_cli_reports_a_bad_scenario_without_a_traceback(tmp_path, capsys):
    assert main([str(tmp_path / "nope"), str(tmp_path / "out")]) == 2
    assert "error" in capsys.readouterr().err.lower()


def test_cli_rejects_an_unwritable_out_dir_before_solving(tmp_path, capsys):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert main([str(TOY), str(blocker)]) == 2
    assert "error" in capsys.readouterr().err.lower()


@pytest.mark.parametrize("value", ["0", "-3", "nan"])
def test_cli_rejects_a_non_positive_time_limit(value, tmp_path):
    with pytest.raises(SystemExit) as exc:
        main([str(TOY), str(tmp_path / "out"), f"--time-limit={value}"])
    assert exc.value.code == 2
