"""The output-file layer (Chunk 4, PRD §3): result dict -> CSV / GeoJSON / JSON.

Separated from :mod:`vehicle_allocation.allocation` so the entrypoint stays
pure orchestration and this module changes for exactly one reason: file
format. :func:`write_outputs` performs all IO (mkdir included) and is
deterministic byte-for-byte for a given result, so tests can diff files
across runs.

File contract (SCHEMAS.md, amended 2026-11-28):

* ``assignments.csv`` — PRD §3's exact seven columns; ``est_travel_min`` is
  the **full trip** (vehicle start → pickup → hospital, at the vehicle's
  speed — the D2 tie-break time; ruling 2026-11-28), written to 2 decimals.
* ``unserved.csv`` — PRD §3's three columns **plus ``data_label``** (the
  SCHEMAS "present in every file" convention overrides the PRD's short list;
  ruling 2026-11-28).
* ``routes.csv`` / ``routes.geojson`` — both formats (ruling 2026-11-28),
  coordinate-identical: both use Python's shortest round-trip float
  formatting, so parsing one and printing it yields the other. A degenerate
  one-node route (pickup on the hospital's node) is a ``POINT``/``Point`` —
  WKT/GeoJSON LineStrings require ≥2 positions.
* ``summary.json`` — the summary dict plus ``data_labels``, the distinct
  provenance values present in the run (aggregate rows carry no single
  label).

**Wording (PRD §7):** every road-avoidance description says
**"avoiding roads marked closed"** — never "safe routes" — via
:data:`AVOID_NOTE`.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from vehicle_allocation.models import Scenario  # noqa: F401  (typing only)
from vehicle_allocation.routes import Route

__all__ = [
    "ASSIGNMENTS_HEADER",
    "AVOID_NOTE",
    "ROUTES_HEADER",
    "UNSERVED_HEADER",
    "write_outputs",
]

#: The only road-avoidance phrasing allowed in outputs (PRD §7).
AVOID_NOTE = "avoiding roads marked closed"

#: Exact ``assignments.csv`` header (PRD §3 / SCHEMAS.md).
ASSIGNMENTS_HEADER = [
    "vehicle_id",
    "pickup_id",
    "hospital_id",
    "passengers",
    "capacity",
    "est_travel_min",
    "data_label",
]
#: ``unserved.csv``: PRD §3's three columns + ``data_label`` (SCHEMAS
#: convention; ruling 2026-11-28).
UNSERVED_HEADER = ["pickup_id", "unserved_count", "reason", "data_label"]
ROUTES_HEADER = [
    "vehicle_id",
    "pickup_id",
    "hospital_id",
    "node_path",
    "distance_m",
    "geometry",
    "data_label",
    "note",
]


def _wkt_line(coords: list[tuple[float, float]]) -> str:
    """WKT for the route geometry (shortest round-trip floats, GeoJSON-equal).

    A degenerate one-node route — pickup on the hospital's node — is a
    POINT, because LINESTRING requires at least two positions.
    """
    if len(coords) < 2:
        return f"POINT ({coords[0][0]} {coords[0][1]})"
    return "LINESTRING (" + ", ".join(f"{lon} {lat}" for lon, lat in coords) + ")"


def _geojson_geometry(coords: list[tuple[float, float]]) -> dict:
    """GeoJSON geometry for the route (Point when the whole trip is one node)."""
    if len(coords) < 2:
        return {"type": "Point", "coordinates": [coords[0][0], coords[0][1]]}
    return {"type": "LineString", "coordinates": [[lon, lat] for lon, lat in coords]}


def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)


def write_outputs(result: dict, out_dir: str | Path) -> dict[str, Path]:
    """Write the PRD §3 output files for one :func:`run_allocation` result.

    Emits ``assignments.csv``, ``unserved.csv``, ``routes.csv``,
    ``routes.geojson`` and ``summary.json`` into ``out_dir`` (created if
    needed) and returns their paths keyed by filename. Deterministic: the
    same result writes byte-identical files.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    _write_csv(
        out / "assignments.csv",
        ASSIGNMENTS_HEADER,
        [
            [
                a.vehicle_id,
                a.pickup_id,
                a.hospital_id,
                a.passengers,
                a.capacity,
                f"{a.est_travel_min:.2f}",
                a.data_label,
            ]
            for a in result["assignments"]
        ],
    )
    _write_csv(
        out / "unserved.csv",
        UNSERVED_HEADER,
        [[u.pickup_id, u.unserved_count, u.reason, u.data_label] for u in result["unserved"]],
    )

    routes: list[Route] = result["routes"]
    _write_csv(
        out / "routes.csv",
        ROUTES_HEADER,
        [
            [
                r.vehicle_id,
                r.pickup_id,
                r.hospital_id,
                " ".join(r.node_path),
                f"{r.distance_m:.1f}",
                _wkt_line(list(r.geometry)),
                r.data_label,
                AVOID_NOTE,
            ]
            for r in routes
        ],
    )

    features = [
        {
            "type": "Feature",
            "geometry": _geojson_geometry(list(r.geometry)),
            "properties": {
                "vehicle_id": r.vehicle_id,
                "pickup_id": r.pickup_id,
                "hospital_id": r.hospital_id,
                "distance_m": round(r.distance_m, 1),
                "node_path": list(r.node_path),
                "data_label": r.data_label,
                "note": AVOID_NOTE,
            },
        }
        for r in routes
    ]
    geojson = {
        "type": "FeatureCollection",
        "description": f"Vehicle routes for one allocation run — {AVOID_NOTE}.",
        "features": features,
    }
    (out / "routes.geojson").write_text(json.dumps(geojson, indent=2) + "\n", encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(result["summary"], indent=2) + "\n", encoding="utf-8")

    return {
        "assignments.csv": out / "assignments.csv",
        "unserved.csv": out / "unserved.csv",
        "routes.csv": out / "routes.csv",
        "routes.geojson": out / "routes.geojson",
        "summary.json": out / "summary.json",
    }
