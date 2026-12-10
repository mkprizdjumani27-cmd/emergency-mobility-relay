"""Integration tests for the Streamlit app (app.py).

They drive the real app headlessly with Streamlit's ``AppTest``: every screen
must render without an exception, the allocation must produce the same
numbers as the vehicle-allocation module, unserved demand must be shown with
its reason, and an incomplete scenario must give a clear message instead of
a crash.

Run: uv run pytest tests/test_app.py -q
"""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from vehicle_allocation import compare_scenario, load_scenario

APP = str(Path(__file__).resolve().parents[1] / "app.py")
TOY = "Toy town (test data)"
HYDERABAD = "Hyderabad, Sindh"
TOY_DIR = Path(__file__).resolve().parents[1] / "data" / "toy"
PAGES = [
    "Overview",
    "1 · Flood Impact & Mobility Map",
    "2 · Vehicle Allocation & Results",
]


def open_app(page: str, dataset: str = TOY) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.sidebar.selectbox[0].set_value(dataset).run()
    at.sidebar.radio[0].set_value(page).run()
    return at


def metric(at: AppTest, label: str) -> str:
    matches = [m.value for m in at.metric if m.label == label]
    assert matches, f"metric {label!r} not shown"
    return matches[0]


@pytest.mark.parametrize("page", PAGES)
def test_every_screen_renders_on_toy_data(page):
    at = open_app(page)
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


@pytest.fixture(scope="module")
def expected():
    return compare_scenario(load_scenario(TOY_DIR))["stats"]


@pytest.fixture(scope="module")
def results_screen():
    at = open_app(PAGES[2])
    at.button[0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_results_match_the_allocation_module(results_screen, expected):
    flood, baseline = expected["flood"], expected["baseline"]
    assert metric(results_screen, "Total Demand (people)") == str(flood["total_demand"])
    assert metric(results_screen, "People Served") == str(flood["served"])
    assert metric(results_screen, "People Unserved") == str(flood["unserved"])
    assert metric(results_screen, "Baseline Served") == str(baseline["served"])


def test_unserved_demand_is_shown_with_reasons(results_screen, expected):
    reasons = expected["flood"]["unserved_by_reason"]
    assert metric(results_screen, "No hospital reachable") == str(reasons["no_route"])
    tables = [df.value for df in results_screen.dataframe]
    unserved = next(t for t in tables if "Reason" in t.columns)
    assert unserved["People unserved"].sum() == expected["flood"]["unserved"]


def test_map_screen_reports_cut_off_pickups(expected):
    at = open_app(PAGES[1])
    newly_cut = expected["flood_vs_baseline"]["newly_no_route"]
    assert metric(at, "Pickups Cut Off") == str(len(newly_cut))
    assert metric(at, "People at Cut-off Pickups") == str(
        expected["flood_vs_baseline"]["people_cut_off"]
    )


def test_incomplete_scenario_shows_a_clear_message():
    """Hyderabad is incomplete until the pickup/demand files arrive: the app
    must list what is missing, not crash. Skipped once the files are in."""
    folder = TOY_DIR.parent / "hyderabad"
    if (folder / "pickup_points.csv").exists() and (folder / "demand_points.csv").exists():
        pytest.skip("Hyderabad scenario is complete")
    at = open_app(PAGES[2], HYDERABAD)
    assert not at.exception, [e.value for e in at.exception]
    assert any("not complete yet" in w.value for w in at.warning)


def test_final_checklist_passes_on_results_screen(results_screen):
    """Team checklist: no vehicle over capacity, no route on a closed road,
    all demand accounted for — each shown as a passed check."""
    passed = [s.value for s in results_screen.success]
    assert any("No vehicle over capacity" in v for v in passed)
    assert any("No route uses a road marked closed" in v for v in passed)
    assert any("All demand accounted for" in v for v in passed)


def test_results_can_be_downloaded(results_screen):
    labels = [b.proto.label for b in results_screen.get("download_button")]
    assert any("All results" in label for label in labels)
    assert any("Unserved demand" in label for label in labels)
