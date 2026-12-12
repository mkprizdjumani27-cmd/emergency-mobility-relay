"""Scenario access for the web API: validation, caching and JSON shaping.

Everything here calls the same vehicle-allocation functions the Streamlit app
uses (``load_scenario``, ``best_hospitals``, ``compare_scenario``,
``write_comparison``), so the web app and ``app.py`` always show the same
numbers. Nothing in ``vehicle_allocation`` is changed or re-implemented.
"""

from __future__ import annotations

import io
import tempfile
import threading
import time
import traceback
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from vehicle_allocation import (
    SchemaError,
    best_hospitals,
    compare_scenario,
    load_scenario,
    strip_closed_roads,
    write_comparison,
)
from vehicle_allocation.models import Scenario

BASE_DIR = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Dataset:
    id: str
    name: str
    folder: Path
    blurb: str


DATASETS: dict[str, Dataset] = {
    "hyderabad": Dataset(
        "hyderabad",
        "Hyderabad, Sindh",
        BASE_DIR / "data" / "hyderabad",
        "OpenStreetMap drive network and hospitals; simulated demand and fleet.",
    ),
    "toy": Dataset(
        "toy",
        "Toy town",
        BASE_DIR / "data" / "toy",
        "Synthetic test network used by the test suite.",
    ),
}

REQUIRED_FILES = {
    "pickup_points.csv": "Zahraa Deyaa (pickup-point review)",
    "demand_points.csv": "team (people to move per pickup)",
    "vehicles.csv": "Uzain (fleet, simulated for now)",
    "hospitals.csv": "Muhammad (OpenStreetMap hospitals)",
}

REASON_TEXT = {
    "no_route": "No hospital reachable in the model",
    "insufficient_fleet": "No vehicle left for this pickup",
    "capacity_exhausted": "Vehicles sent, but not enough seats",
}

STATUS_REACHABLE = "reachable"
STATUS_CUT_OFF = "cut_off"
STATUS_NEVER = "never"


class NotReady(Exception):
    """The scenario folder is missing required inputs."""

    def __init__(self, missing: list[dict]):
        super().__init__("scenario is not complete")
        self.missing = missing


# --------------------------------------------------------------------------
# Folder checks
# --------------------------------------------------------------------------

def missing_files(folder: Path) -> list[dict]:
    missing = [
        {"file": name, "owner": owner}
        for name, owner in REQUIRED_FILES.items()
        if not (folder / name).exists()
    ]
    if not list(folder.glob("*.graphml")):
        missing.insert(0, {"file": "road graph (*.graphml)", "owner": "Muhammad (road network)"})
    return missing


def folder_stamp(folder: Path) -> tuple:
    """Changes whenever an input file changes, so caches reload."""
    return tuple(sorted((p.name, p.stat().st_mtime) for p in folder.iterdir() if p.is_file()))


def dataset(dataset_id: str) -> Dataset:
    try:
        return DATASETS[dataset_id]
    except KeyError:
        raise KeyError(dataset_id) from None


def describe(ds: Dataset) -> dict:
    missing = missing_files(ds.folder)
    return {
        "id": ds.id,
        "name": ds.name,
        "blurb": ds.blurb,
        "ready": not missing,
        "missing": missing,
        "folder": str(ds.folder.relative_to(BASE_DIR)),
    }


# --------------------------------------------------------------------------
# Caches (keyed by folder stamp, like the Streamlit app)
# --------------------------------------------------------------------------

_lock = threading.Lock()
_scenarios: dict[tuple, Scenario] = {}
_impact: dict[tuple, dict] = {}
_network: dict[tuple, dict] = {}


def get_scenario(ds: Dataset) -> tuple[Scenario, tuple]:
    missing = missing_files(ds.folder)
    if missing:
        raise NotReady(missing)
    stamp = folder_stamp(ds.folder)
    key = (ds.id, stamp)
    with _lock:
        if key not in _scenarios:
            _scenarios[key] = load_scenario(ds.folder)
        return _scenarios[key], stamp


def _xy(scenario: Scenario, node: str) -> tuple[float, float]:
    data = scenario.graph.nodes[node]
    return round(float(data["x"]), 6), round(float(data["y"]), 6)


def _bounds(scenario: Scenario) -> list[list[float]]:
    xs = [float(d["x"]) for _, d in scenario.graph.nodes(data=True)]
    ys = [float(d["y"]) for _, d in scenario.graph.nodes(data=True)]
    return [[min(xs), min(ys)], [max(xs), max(ys)]]


def _travel(t) -> dict | None:
    if t.hospital_id is None:
        return None
    return {"hospital_id": t.hospital_id, "distance_km": round(t.distance_m / 1000, 2)}


def _labels(rows) -> list[str]:
    return sorted({r.data_label for r in rows})


def impact(ds: Dataset) -> dict:
    """Screen 1: hospital reachability before/after the closures (no optimiser)."""
    scenario, stamp = get_scenario(ds)
    key = (ds.id, stamp)
    with _lock:
        if key in _impact:
            return _impact[key]
    baseline = {t.pickup_id: t for t in best_hospitals(scenario.graph, scenario.pickups, scenario.hospitals)}
    flooded = {
        t.pickup_id: t
        for t in best_hospitals(
            strip_closed_roads(scenario.graph, scenario.closed_roads),
            scenario.pickups,
            scenario.hospitals,
        )
    }
    demand = {d.pickup_id: d for d in scenario.demand}
    pickups = []
    for p in scenario.pickups:
        before = baseline[p.pickup_id].hospital_id is not None
        after = flooded[p.pickup_id].hospital_id is not None
        status = STATUS_REACHABLE if after else STATUS_CUT_OFF if before else STATUS_NEVER
        d = demand.get(p.pickup_id)
        lon, lat = _xy(scenario, p.node)
        pickups.append(
            {
                "id": p.pickup_id,
                "lon": lon,
                "lat": lat,
                "people": d.demand_count if d else 0,
                "vulnerable": d.vulnerable_count if d else 0,
                "priority": d.priority_weight if d else 1.0,
                "label": p.data_label,
                "status": status,
                "baseline": _travel(baseline[p.pickup_id]),
                "flood": _travel(flooded[p.pickup_id]),
            }
        )
    hospitals = []
    for h in scenario.hospitals:
        lon, lat = _xy(scenario, h.node)
        hospitals.append({"id": h.hospital_id, "lon": lon, "lat": lat, "label": h.data_label})
    seen: set[frozenset] = set()
    closed = []
    for c in scenario.closed_roads:
        pair = frozenset((c.u, c.v))
        if pair in seen:
            continue
        seen.add(pair)
        closed.append(
            {
                "u": c.u,
                "v": c.v,
                "coords": [list(_xy(scenario, c.u)), list(_xy(scenario, c.v))],
                "reason": c.reason,
                "label": c.data_label,
            }
        )
    vehicles = []
    for v in scenario.vehicles:
        lon, lat = _xy(scenario, v.start_node)
        vehicles.append(
            {
                "id": v.vehicle_id,
                "type": v.type,
                "capacity": v.capacity,
                "speed_kmh": v.speed_kmh,
                "label": v.data_label,
                "lon": lon,
                "lat": lat,
            }
        )
    cut = [p for p in pickups if p["status"] == STATUS_CUT_OFF]
    study_area = None
    geo = ds.folder / "study_area.geojson"
    if geo.exists():
        import json

        study_area = json.loads(geo.read_text())
    result = {
        "dataset": describe(ds),
        "bounds": _bounds(scenario),
        "study_area": study_area,
        "pickups": pickups,
        "hospitals": hospitals,
        "closed_roads": closed,
        "vehicles": vehicles,
        "totals": {
            "pickups": len(pickups),
            "hospitals": len(hospitals),
            "closed_roads": len(closed),
            "vehicles": len(vehicles),
            "seats": sum(v.capacity for v in scenario.vehicles),
            "people": sum(d.demand_count for d in scenario.demand),
            "vulnerable": sum(d.vulnerable_count for d in scenario.demand),
            "pickups_cut_off": len(cut),
            "people_cut_off": sum(p["people"] for p in cut),
            "pickups_never": sum(1 for p in pickups if p["status"] == STATUS_NEVER),
        },
        "labels": {
            "pickups": _labels(scenario.pickups),
            "demand": _labels(scenario.demand),
            "vehicles": _labels(scenario.vehicles),
            "hospitals": _labels(scenario.hospitals),
            "closed_roads": _labels(scenario.closed_roads),
        },
    }
    with _lock:
        _impact[key] = result
    return result


def network(ds: Dataset) -> dict:
    """The modelled road network as GeoJSON (one MultiLineString per road class)."""
    scenario, stamp = get_scenario(ds)
    key = (ds.id, stamp)
    with _lock:
        if key in _network:
            return _network[key]
    groups: dict[str, list] = {}
    seen: set[frozenset] = set()
    for u, v, data in scenario.graph.edges(data=True):
        pair = frozenset((u, v))
        if pair in seen or u == v:
            continue
        seen.add(pair)
        hw = data.get("highway", "road")
        if isinstance(hw, list):
            hw = hw[0]
        cls = _road_class(str(hw))
        (ux, uy), (vx, vy) = _xy(scenario, u), _xy(scenario, v)
        groups.setdefault(cls, []).append([[round(ux, 5), round(uy, 5)], [round(vx, 5), round(vy, 5)]])
    result = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"cls": cls}, "geometry": {"type": "MultiLineString", "coordinates": lines}}
            for cls, lines in groups.items()
        ],
    }
    with _lock:
        _network[key] = result
    return result


def _road_class(hw: str) -> str:
    hw = hw.replace("_link", "")
    if hw in ("motorway", "trunk", "primary"):
        return "major"
    if hw in ("secondary", "tertiary"):
        return "mid"
    return "minor"


# --------------------------------------------------------------------------
# Allocation jobs (the optimiser takes ~40 s on the real network)
# --------------------------------------------------------------------------

@dataclass
class Job:
    status: str = "idle"  # idle | running | done | error
    started: float = 0.0
    finished: float = 0.0
    error: str | None = None
    comparison: dict | None = None
    payload: dict | None = None
    files: dict[str, bytes] = field(default_factory=dict)


_jobs: dict[tuple, Job] = {}


def job_state(job: Job) -> dict:
    now = time.time()
    return {
        "status": job.status,
        "elapsed_s": round((job.finished or now) - job.started, 1) if job.started else 0,
        "error": job.error,
        "result": job.payload if job.status == "done" else None,
    }


def allocation(ds: Dataset, start: bool) -> dict:
    scenario, stamp = get_scenario(ds)
    key = (ds.id, stamp)
    with _lock:
        job = _jobs.get(key)
        if job is None:
            job = _jobs[key] = Job()
        if start and job.status in ("idle", "error"):
            job.status, job.started, job.finished, job.error = "running", time.time(), 0.0, None
            threading.Thread(target=_run, args=(ds, scenario, job), daemon=True).start()
        return job_state(job)


def _run(ds: Dataset, scenario: Scenario, job: Job) -> None:
    try:
        comparison = compare_scenario(scenario)
        payload = shape_comparison(scenario, comparison)
        files = _result_files(comparison)
        with _lock:
            job.comparison, job.payload, job.files = comparison, payload, files
            job.status, job.finished = "done", time.time()
    except Exception as error:  # noqa: BLE001 - reported to the client
        traceback.print_exc()
        with _lock:
            job.status, job.finished = "error", time.time()
            job.error = (
                f"Input file problem: {error}. Check the file against docs/SCHEMAS.md."
                if isinstance(error, SchemaError)
                else f"Could not compute this scenario: {error}"
            )


def result_file(ds: Dataset, name: str) -> bytes | None:
    _, stamp = get_scenario(ds)
    job = _jobs.get((ds.id, stamp))
    if not job or job.status != "done":
        return None
    return job.files.get(name)


def _result_files(comparison: dict) -> dict[str, bytes]:
    with tempfile.TemporaryDirectory() as tmp:
        write_comparison(comparison, tmp)
        root = Path(tmp)
        files = {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    files["all.zip"] = buffer.getvalue()
    return files


def run_checks(scenario: Scenario, comparison: dict) -> list[dict]:
    """The team's final checklist, verified on the computed results (same as app.py)."""
    closed = {frozenset((c.u, c.v)) for c in scenario.closed_roads}
    over_capacity, on_closed = [], []
    for mode in ("baseline", "flood"):
        for a in comparison[mode]["assignments"]:
            if a.passengers > a.capacity:
                over_capacity.append(f"{a.vehicle_id} ({mode})")
    for r in comparison["flood"]["routes"]:
        path = r.node_path
        if any(frozenset((u, v)) in closed for u, v in zip(path, path[1:])):
            on_closed.append(r.vehicle_id)
    trips = len(comparison["flood"]["assignments"])
    stats = comparison["stats"]["flood"]
    accounted = stats["served"] + stats["unserved"] == stats["total_demand"]
    return [
        {
            "label": "No vehicle over capacity",
            "ok": not over_capacity,
            "detail": "every trip carries at most its vehicle's seats"
            if not over_capacity
            else "over capacity: " + ", ".join(over_capacity),
        },
        {
            "label": "No route uses a road marked closed",
            "ok": not on_closed,
            "detail": f"{trips} flood-scenario route(s) checked"
            if not on_closed
            else "uses a closed road: " + ", ".join(on_closed),
        },
        {
            "label": "All demand accounted for",
            "ok": accounted,
            "detail": f"{stats['served']} served + {stats['unserved']} unserved = {stats['total_demand']} people",
        },
    ]


def _mode(scenario: Scenario, result: dict) -> dict:
    return {
        "assignments": [
            {**asdict(a), "est_travel_min": round(a.est_travel_min, 1)} for a in result["assignments"]
        ],
        "unserved": [
            {**asdict(u), "reason_text": REASON_TEXT.get(u.reason, u.reason)}
            for u in sorted(result["unserved"], key=lambda u: -u.unserved_count)
        ],
        "routes": [
            {
                "vehicle_id": r.vehicle_id,
                "pickup_id": r.pickup_id,
                "hospital_id": r.hospital_id,
                "distance_km": round(r.distance_m / 1000, 2),
                "coords": [[round(x, 6), round(y, 6)] for x, y in r.geometry],
            }
            for r in result["routes"]
            if len(r.geometry) >= 2
        ],
    }


def shape_comparison(scenario: Scenario, comparison: dict) -> dict:
    return {
        "stats": comparison["stats"],
        "pickups": comparison["pickups"],
        "baseline": _mode(scenario, comparison["baseline"]),
        "flood": _mode(scenario, comparison["flood"]),
        "checks": run_checks(scenario, comparison),
        "reason_text": REASON_TEXT,
    }
