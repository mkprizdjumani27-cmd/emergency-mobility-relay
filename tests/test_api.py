"""Tests for the web app's HTTP API (api/).

The API must report the same numbers as the vehicle-allocation module, the
same way tests/test_app.py checks the Streamlit app.

Run: uv run --group web pytest tests/test_api.py -q
(skipped when the optional ``web`` dependency group is not installed)
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402
from vehicle_allocation import compare_scenario, load_scenario  # noqa: E402

TOY_DIR = Path(__file__).resolve().parents[1] / "data" / "toy"
client = TestClient(app)


@pytest.fixture(scope="module")
def expected():
    return compare_scenario(load_scenario(TOY_DIR))["stats"]


@pytest.fixture(scope="module")
def allocation():
    state = client.post("/api/scenarios/toy/allocation").json()
    deadline = time.time() + 120
    while state["status"] == "running" and time.time() < deadline:
        time.sleep(0.2)
        state = client.get("/api/scenarios/toy/allocation").json()
    assert state["status"] == "done", state
    return state["result"]


def test_lists_scenarios():
    ids = {s["id"]: s for s in client.get("/api/scenarios").json()}
    assert {"hyderabad", "toy"} <= set(ids)
    assert ids["toy"]["ready"] is True


def test_unknown_scenario_is_404():
    assert client.get("/api/scenarios/atlantis/impact").status_code == 404


def test_impact_matches_module(expected):
    body = client.get("/api/scenarios/toy/impact").json()
    change = expected["flood_vs_baseline"]
    assert body["totals"]["pickups_cut_off"] == len(change["newly_no_route"])
    assert body["totals"]["people_cut_off"] == change["people_cut_off"]
    cut = {p["id"] for p in body["pickups"] if p["status"] == "cut_off"}
    assert cut == set(change["newly_no_route"])


def test_network_is_geojson():
    body = client.get("/api/scenarios/toy/network").json()
    assert body["type"] == "FeatureCollection"
    assert body["features"]


def test_allocation_matches_module(allocation, expected):
    flood, baseline = expected["flood"], expected["baseline"]
    assert allocation["stats"]["flood"]["served"] == flood["served"]
    assert allocation["stats"]["flood"]["unserved"] == flood["unserved"]
    assert allocation["stats"]["baseline"]["served"] == baseline["served"]
    assert sum(u["unserved_count"] for u in allocation["flood"]["unserved"]) == flood["unserved"]
    assert all(u["reason_text"] for u in allocation["flood"]["unserved"])


def test_checks_pass(allocation):
    assert [c["ok"] for c in allocation["checks"]] == [True, True, True]


def test_downloads(allocation):
    zipped = client.get("/api/scenarios/toy/files/all.zip")
    assert zipped.status_code == 200
    assert zipped.content[:2] == b"PK"
    csv = client.get("/api/scenarios/toy/files/flood/unserved.csv")
    assert csv.status_code == 200
    assert client.get("/api/scenarios/toy/files/secrets.txt").status_code == 404
