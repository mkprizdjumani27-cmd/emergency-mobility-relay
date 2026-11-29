"""Chunk 4 tests: the output files (PRD §3 + §4 label/wording criteria).

``write_outputs`` turns a ``run_allocation`` result into ``assignments.csv``,
``unserved.csv``, ``routes.csv``, ``routes.geojson`` and ``summary.json``.
Pinned here: exact headers (SCHEMAS.md), the three-value ``reason`` enum,
``data_label`` surviving into every file, the PRD §7 wording rule
("avoiding roads marked closed", never "safe"), and byte-determinism.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from vehicle_allocation.allocation import run_allocation
from vehicle_allocation.loaders import load_scenario
from vehicle_allocation.outputs import AVOID_NOTE, write_outputs

ROOT = Path(__file__).resolve().parents[1]
TOY = ROOT / "data" / "toy"


@pytest.fixture(scope="module")
def toy_result():
    return run_allocation(load_scenario(TOY))


@pytest.fixture(scope="module")
def toy_files(toy_result, tmp_path_factory):
    out = tmp_path_factory.mktemp("toy_out")
    return write_outputs(toy_result, out), out


def _rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# --- assignments.csv ---------------------------------------------------------


def test_assignments_csv_has_the_exact_schema_header(toy_files):
    paths, out = toy_files
    assert set(paths) == {
        "assignments.csv",
        "unserved.csv",
        "routes.csv",
        "routes.geojson",
        "summary.json",
    }
    with (out / "assignments.csv").open(newline="", encoding="utf-8") as fh:
        header = next(csv.reader(fh))
    assert header == [
        "vehicle_id",
        "pickup_id",
        "hospital_id",
        "passengers",
        "capacity",
        "est_travel_min",
        "data_label",
    ]


def test_assignments_csv_rows_match_the_result(toy_result, toy_files):
    paths, out = toy_files
    rows = _rows(out / "assignments.csv")
    assert len(rows) == len(toy_result["assignments"]) > 0
    for row, a in zip(rows, toy_result["assignments"]):
        assert row["vehicle_id"] == a.vehicle_id
        assert row["passengers"] == str(a.passengers)
        assert row["capacity"] == str(a.capacity)
        assert int(row["passengers"]) <= int(row["capacity"])  # PRD §4 caps
        # est_travel_min is the full trip (drive + pickup->hospital), > 0
        assert float(row["est_travel_min"]) > 0
        assert row["data_label"] == a.data_label


def test_labels_survive_into_both_csv_outputs(toy_result, toy_files):
    paths, out = toy_files
    from vehicle_allocation.models import DATA_LABELS

    demand = {d.pickup_id: d.data_label for d in load_scenario(TOY).demand}
    for row in _rows(out / "assignments.csv"):
        assert row["data_label"] in DATA_LABELS
        assert row["data_label"] == demand[row["pickup_id"]]
    for row in _rows(out / "unserved.csv"):
        assert row["data_label"] == demand[row["pickup_id"]]


# --- unserved.csv ------------------------------------------------------------


def test_unserved_csv_header_and_reason_enum(toy_result, toy_files):
    paths, out = toy_files
    with (out / "unserved.csv").open(newline="", encoding="utf-8") as fh:
        header = next(csv.reader(fh))
    assert header == ["pickup_id", "unserved_count", "reason", "data_label"]
    rows = _rows(out / "unserved.csv")
    assert len(rows) == len(toy_result["unserved"])
    for row in rows:
        assert row["reason"] in {"no_route", "insufficient_fleet", "capacity_exhausted"}
        assert int(row["unserved_count"]) > 0


def test_flood_run_marks_the_cut_off_pickup_no_route_in_the_file(toy_files):
    paths, out = toy_files
    reasons = {r["pickup_id"]: r["reason"] for r in _rows(out / "unserved.csv")}
    assert reasons["p3"] == "no_route"  # island, always
    assert reasons["p2"] == "no_route"  # severed by the n2-n9 closure


def test_file_totals_agree_with_the_summary(toy_result, toy_files):
    paths, out = toy_files
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    unserved_rows = _rows(out / "unserved.csv")
    assert sum(int(r["unserved_count"]) for r in unserved_rows) == summary["unserved"]
    assert sum(int(r["passengers"]) for r in _rows(out / "assignments.csv")) == summary["served"]
    assert summary["total_demand"] == 99
    assert summary["served"] + summary["unserved"] == 99
    assert summary["vehicles_used"] == len(_rows(out / "assignments.csv"))


def test_summary_json_has_the_prd_keys(toy_files):
    paths, out = toy_files
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert set(summary) >= {"total_demand", "served", "unserved", "vehicles_used"}
    assert isinstance(summary["optimal"], bool)


def test_summary_json_records_the_labels_present(toy_files, toy_result):
    """Aggregate file's stand-in for SCHEMAS.md's per-file data_label."""
    paths, out = toy_files
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    expected = {a.data_label for a in toy_result["assignments"]} | {
        u.data_label for u in toy_result["unserved"]
    }
    assert set(summary["data_labels"]) == expected
    assert expected <= {"source_derived", "manual", "simulated"}


def test_est_travel_min_is_the_full_trip_at_the_vehicle_speed(toy_result, toy_files):
    """Ruling 2026-11-28: est_travel_min = drive + pickup->hospital leg."""
    from vehicle_allocation.travel import travel_min

    paths, out = toy_files
    vehicles = {v.vehicle_id: v for v in load_scenario(TOY).vehicles}
    rows = _rows(out / "assignments.csv")
    for row, a in zip(rows, toy_result["assignments"]):
        # the file reports exactly the solver's value (2-dp formatting)
        assert float(row["est_travel_min"]) == pytest.approx(a.est_travel_min, abs=0.01)
        # ...which is the whole trip: both D2 legs at this vehicle's speed
        assert a.est_travel_min == pytest.approx(
            travel_min(
                a.drive_distance_m + a.hospital_distance_m,
                vehicles[a.vehicle_id].speed_kmh,
            )
        )


# --- routes.csv / routes.geojson ---------------------------------------------


def test_routes_csv_geometry_and_wording(toy_files):
    paths, out = toy_files
    rows = _rows(out / "routes.csv")
    assert rows, "toy flood run must emit routes"
    for row in rows:
        nodes = row["node_path"].split(" ")
        assert len(nodes) >= 2
        assert row["geometry"].startswith("LINESTRING (")
        wkt = row["geometry"].removeprefix("LINESTRING (").removesuffix(")")
        assert len(wkt.split(", ")) == len(nodes)  # one coord pair per node
        assert float(row["distance_m"]) > 0
        assert row["note"] == AVOID_NOTE == "avoiding roads marked closed"


def test_routes_geojson_is_a_feature_collection_of_routes(toy_result, toy_files):
    paths, out = toy_files
    doc = json.loads((out / "routes.geojson").read_text(encoding="utf-8"))
    assert doc["type"] == "FeatureCollection"
    assert "avoiding roads marked closed" in doc["description"]
    assert "safe" not in doc["description"].lower()  # PRD §7 wording rule
    assert len(doc["features"]) == len(toy_result["routes"])
    for feature, route in zip(doc["features"], toy_result["routes"]):
        assert feature["type"] == "Feature"
        geom = feature["geometry"]
        assert geom["type"] == "LineString"
        assert len(geom["coordinates"]) == len(route.node_path)
        assert all(len(pos) == 2 for pos in geom["coordinates"])  # [lon, lat]
        props = feature["properties"]
        assert props["vehicle_id"] == route.vehicle_id
        assert props["node_path"] == list(route.node_path)
        assert props["note"] == "avoiding roads marked closed"


def test_geojson_coordinates_come_from_the_graph(toy_result, toy_files):
    paths, out = toy_files
    scenario = load_scenario(TOY)
    graph = scenario.graph
    doc = json.loads((out / "routes.geojson").read_text(encoding="utf-8"))
    for feature in doc["features"]:
        for (lon, lat), node in zip(feature["geometry"]["coordinates"], feature["properties"]["node_path"]):
            assert (lon, lat) == (graph.nodes[node]["x"], graph.nodes[node]["y"])


# --- determinism / hygiene ------------------------------------------------------


def test_writing_twice_produces_byte_identical_files(toy_result, tmp_path):
    first = write_outputs(toy_result, tmp_path / "a")
    second = write_outputs(toy_result, tmp_path / "b")
    for name in first:
        assert first[name].read_bytes() == second[name].read_bytes(), name


def test_empty_result_still_writes_all_five_files_with_headers(tmp_path):
    from vehicle_allocation.models import Scenario

    import networkx as nx

    g = nx.DiGraph()
    g.add_node("a", x=78.0, y=17.5)
    scenario = Scenario(
        graph=g, pickups=[], demand=[], vehicles=[], hospitals=[], closed_roads=[], reachability=[]
    )
    paths = write_outputs(run_allocation(scenario), tmp_path / "empty")
    assert set(paths) == {
        "assignments.csv",
        "unserved.csv",
        "routes.csv",
        "routes.geojson",
        "summary.json",
    }
    assert _rows(paths["assignments.csv"]) == []
    assert _rows(paths["unserved.csv"]) == []
    assert _rows(paths["routes.csv"]) == []
    assert json.loads(paths["routes.geojson"].read_text())["features"] == []
    assert json.loads(paths["summary.json"].read_text())["total_demand"] == 0


def test_output_dir_is_created_when_missing(toy_result, tmp_path):
    nested = tmp_path / "deep" / "nested" / "out"
    paths = write_outputs(toy_result, nested)
    assert all(p.exists() for p in paths.values())


def test_outputs_never_claim_routes_are_safe(toy_result, tmp_path):
    """PRD §7: no output may describe routes as 'safe'."""
    paths = write_outputs(toy_result, tmp_path / "wording")
    for name, path in paths.items():
        text = path.read_text(encoding="utf-8").lower()
        assert "safe" not in text, f"{name} uses forbidden wording"


def test_routes_csv_and_geojson_coordinates_are_identical(toy_files):
    """Both formats describe the same geometry — parsing one gives the other."""
    paths, out = toy_files
    rows = _rows(out / "routes.csv")
    doc = json.loads((out / "routes.geojson").read_text(encoding="utf-8"))
    for row, feature in zip(rows, doc["features"]):
        assert row["geometry"].startswith("LINESTRING (")
        wkt = row["geometry"].removeprefix("LINESTRING (").removesuffix(")")
        parsed = [tuple(float(v) for v in point.split(" ")) for point in wkt.split(", ")]
        assert parsed == [tuple(pos) for pos in feature["geometry"]["coordinates"]]


def test_one_node_route_is_written_as_a_point(tmp_path):
    """Degenerate trip (vehicle starts on the hospital's node) -> POINT/Point:
    LineStrings need >= 2 positions, so the writer must not emit an invalid one.
    """
    import networkx as nx

    from vehicle_allocation.models import Demand, Hospital, Pickup, Scenario, Vehicle

    g = nx.DiGraph()
    g.add_node("b", x=78.4, y=17.3)
    g.add_node("a", x=78.3, y=17.3)
    g.add_edge("a", "b", length=1000.0)
    g.add_edge("b", "a", length=1000.0)
    s = Scenario(
        graph=g,
        pickups=[Pickup("p1", "b", "simulated")],
        demand=[Demand("p1", 3, "simulated")],
        vehicles=[Vehicle("v1", "van", 5, "b", 30.0, "manual")],
        hospitals=[Hospital("h1", "b", "source_derived")],
        closed_roads=[],
        reachability=[],
    )
    result = run_allocation(s)
    assert result["routes"][0].node_path == ("b",)
    paths = write_outputs(result, tmp_path / "point")
    row = _rows(paths["routes.csv"])[0]
    assert row["geometry"].startswith("POINT (")
    geo = json.loads(paths["routes.geojson"].read_text(encoding="utf-8"))["features"][0]
    assert geo["geometry"]["type"] == "Point"
    assert geo["geometry"]["coordinates"] == [78.4, 17.3]
