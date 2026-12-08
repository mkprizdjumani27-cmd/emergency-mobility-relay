"""Shared test paths and helpers (imported by the test modules)."""

from __future__ import annotations

import csv
from pathlib import Path

import networkx as nx
import pytest

ROOT = Path(__file__).resolve().parents[1]
TOY = ROOT / "data" / "toy"
#: Real Hyderabad (Sindh) road graph + hospitals (committed, see its README).
REAL_DIR = ROOT / "data" / "hyderabad"
REAL_GRAPH = REAL_DIR / "hyderabad_drive.graphml"

requires_real_graph = pytest.mark.skipif(
    not REAL_GRAPH.exists(),
    reason="data/hyderabad is missing; restore it or run: uv run --with 'osmnx>=2' scripts/pull_osm.py",
)


def bidir(*edges: tuple[str, str, float]) -> nx.DiGraph:
    """Synthetic road graph where every road exists in both directions."""
    g = nx.DiGraph()
    for u, v, length in edges:
        g.add_edge(u, v, length=float(length))
        g.add_edge(v, u, length=float(length))
    return g


def read_rows(path: Path) -> list[dict]:
    """A written CSV file as a list of dict rows."""
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))
