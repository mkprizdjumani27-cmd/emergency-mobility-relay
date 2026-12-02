"""Session fixtures: the real graph is ~17 MB, so it loads once per test run."""

from __future__ import annotations

import pytest

from support import REAL_DIR, REAL_GRAPH
from vehicle_allocation.loaders import load_graph, load_hospitals


@pytest.fixture(scope="session")
def real_graph():
    """The raw real OSM graph. Shared: tests must never mutate it."""
    return load_graph(REAL_GRAPH)


@pytest.fixture(scope="session")
def real_hospitals(real_graph):
    return load_hospitals(REAL_DIR / "hospitals.csv", real_graph)
