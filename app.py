"""Emergency Mobility Relay — Streamlit planning demonstrator.

Two agreed screens (team work distribution):
  1. Flood Impact & Mobility Map — roads marked closed, hospitals, pickup
     points coloured by hospital reachability, and the calculated routes.
  2. Vehicle Allocation & Results — baseline vs flood allocation, people
     served, unserved demand with its reason, vulnerable people.

Everything shown is computed live from the selected scenario folder with the
vehicle-allocation module (``compare_scenario``), so both screens always show
the same numbers. This is a planning demonstrator, not an operational
emergency-dispatch system: routes avoid roads marked closed in the model and
require authority verification.

Run from the repository root:  uv run streamlit run app.py
"""

from __future__ import annotations

from pathlib import Path

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from vehicle_allocation import (
    SchemaError,
    best_hospitals,
    compare_scenario,
    load_scenario,
    strip_closed_roads,
    write_comparison,
)


# =====================================================
# 1. CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Emergency Mobility Relay",
    page_icon="🚑",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).resolve().parent

# Scenario folders the app can show. Each must follow docs/SCHEMAS.md.
DATASETS = {
    "Hyderabad, Sindh": BASE_DIR / "data" / "hyderabad",
    "Toy town (test data)": BASE_DIR / "data" / "toy",
}

# Files every scenario folder needs, and who on the team provides them.
REQUIRED_FILES = {
    "pickup_points.csv": "Zahraa Deyaa (pickup-point review)",
    "demand_points.csv": "team (people to move per pickup)",
    "vehicles.csv": "Uzain (fleet, simulated for now)",
    "hospitals.csv": "Muhammad (OpenStreetMap hospitals)",
}
OPTIONAL_FILES = {
    "closed_roads.csv": "Muhammad (manual flood closures)",
}

REASON_TEXT = {
    "no_route": "No hospital reachable in the model",
    "insufficient_fleet": "No vehicle left for this pickup",
    "capacity_exhausted": "Vehicles sent, but not enough seats",
}

LABEL_TEXT = {
    "source_derived": "Source-derived",
    "manual": "Manually entered",
    "simulated": "Simulated",
}

PAGES = [
    "Overview",
    "1 · Flood Impact & Mobility Map",
    "2 · Vehicle Allocation & Results",
]


# =====================================================
# 1b. DATA ACCESS (validation, caching, computation)
# =====================================================

def missing_files(folder: Path) -> list[str]:
    """Return the required inputs that are not yet in ``folder``."""
    missing = [name for name in REQUIRED_FILES if not (folder / name).exists()]
    if not list(folder.glob("*.graphml")):
        missing.insert(0, "road graph (*.graphml)")
    return missing


def folder_stamp(folder: Path) -> tuple:
    """File names + modification times: changes whenever an input changes,
    so the caches below reload instead of showing stale results."""
    return tuple(
        sorted((p.name, p.stat().st_mtime) for p in folder.iterdir() if p.is_file())
    )


@st.cache_resource(show_spinner="Loading scenario files...")
def get_scenario(folder: str, stamp: tuple):
    return load_scenario(folder)


@st.cache_resource(show_spinner="Checking hospital reachability...")
def get_reachability(folder: str, stamp: tuple) -> dict:
    """Per pickup: nearest reachable hospital before and after the closures.

    Cheap (shortest paths only, no optimisation), so screen 1 can show which
    communities lose hospital access without running the allocator.
    """
    scenario = get_scenario(folder, stamp)
    baseline = best_hospitals(scenario.graph, scenario.pickups, scenario.hospitals)
    flooded = best_hospitals(
        strip_closed_roads(scenario.graph, scenario.closed_roads),
        scenario.pickups,
        scenario.hospitals,
    )
    return {
        "baseline": {t.pickup_id: t for t in baseline},
        "flood": {t.pickup_id: t for t in flooded},
    }


@st.cache_resource(show_spinner=False)
def get_comparison(folder: str, stamp: tuple) -> dict:
    """Baseline, flood and unweighted-flood allocations (vehicle module)."""
    return compare_scenario(get_scenario(folder, stamp))


def show_load_error(error: Exception) -> None:
    """Explain input problems in plain words instead of a raw traceback."""
    if isinstance(error, SchemaError):
        st.error(
            f"**Input file problem:** {error}\n\n"
            "Check the file against `docs/SCHEMAS.md` (column names, ids, "
            "`data_label` values) and reload the page."
        )
    else:
        st.error(f"**Could not load or compute this scenario:** {error}")


def label_badges(labels: list[str]) -> str:
    return ", ".join(LABEL_TEXT.get(label, label) for label in labels) or "none"

# =====================================================
# 2. DESIGN SYSTEM
# =====================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
    --navy: #10243A;
    --blue: #1769AA;
    --cyan: #20B8B0;
    --background: #F3F6FA;
    --surface: #FFFFFF;
    --text: #24364B;
    --muted: #718096;
    --border: #E3EAF2;
    --red: #D94B55;
    --green: #179B72;
}

.stApp {
    background: var(--background);
    color: var(--text);
    font-family: 'Inter', sans-serif;
}

.block-container {
    max-width: 1550px;
    padding: 4.5rem 2.5rem 3rem;
}

/* SIDEBAR */

[data-testid="stSidebar"] {
    background: var(--navy);
    border-right: 1px solid #203A55;
}

[data-testid="stSidebar"] * {
    color: #EAF1F8 !important;
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
    color: #AFC3D8 !important;
}

/* Scenario dropdown: dark text on its white box (the rule above
   would otherwise make the selected value white on white). */
[data-testid="stSidebar"] [data-testid="stSelectbox"] input,
[data-testid="stSidebar"] [data-testid="stSelectbox"] button,
[data-testid="stSidebar"] [data-baseweb="select"] * {
    color: #10243A !important;
}

[data-testid="stSidebar"] label {
    font-size: 13px;
    font-weight: 600;
}

[data-testid="stSidebar"] div[role="radiogroup"] {
    gap: 8px;
}

[data-testid="stSidebar"] div[role="radiogroup"] label {
    background: rgba(255,255,255,0.04);
    padding: 11px 13px;
    border-radius: 9px;
    border: 1px solid transparent;
}

[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background: rgba(255,255,255,0.10);
    border-color: rgba(255,255,255,0.12);
}

/* TYPOGRAPHY */

h1, h2, h3 {
    color: var(--navy) !important;
    font-family: 'Inter', sans-serif !important;
}

h1 {
    font-size: 27px !important;
    font-weight: 800 !important;
}

h2 {
    font-size: 21px !important;
    font-weight: 750 !important;
}

h3 {
    font-size: 16px !important;
    font-weight: 700 !important;
}

p {
    line-height: 1.6;
}

small {
    color: var(--muted);
}

/* METRICS */

[data-testid="stMetric"] {
    background: white;
    border: 1px solid var(--border);
    border-radius: 13px;
    padding: 18px 20px;
    box-shadow: 0 3px 12px rgba(16,36,58,0.035);
}

[data-testid="stMetricLabel"] {
    color: var(--muted) !important;
    font-size: 12px !important;
    font-weight: 600 !important;
}

[data-testid="stMetricValue"] {
    color: var(--navy) !important;
    font-size: 27px !important;
    font-weight: 800 !important;
}

/* BUTTONS */

.stButton > button {
    background: var(--blue);
    color: white;
    border: 0;
    border-radius: 8px;
    min-height: 42px;
    padding: 8px 18px;
    font-weight: 700;
}

.stButton > button:hover {
    background: #105487;
    color: white;
    border: 0;
}

/* TABLES */

[data-testid="stDataFrame"] {
    border: 1px solid var(--border);
    border-radius: 11px;
    overflow: hidden;
}

/* PROGRESS */

.stProgress > div > div > div {
    background: var(--cyan);
    border-radius: 20px;
}

/* DIVIDERS */

hr {
    border-color: var(--border);
    margin: 1.5rem 0;
}

/* HEADER */

[data-testid="stHeader"] {
    background: var(--background);
}

/* ALERTS */

[data-testid="stAlert"] {
    border-radius: 10px;
}

/* Hide Streamlit's developer "Deploy" button */
[data-testid="stAppDeployButton"] {
    display: none;
}

/* FOOTER */

footer {
    visibility: hidden;
}
</style>
""", unsafe_allow_html=True)


# =====================================================
# 3. REUSABLE COMPONENTS
# =====================================================

def section_heading(title, subtitle=None):
    st.markdown(
        f"""
        <div style="margin: 12px 0 18px 0;">
            <div style="font-size:21px;font-weight:800;color:#10243A;">
                {title}
            </div>
            <div style="font-size:13px;color:#718096;margin-top:5px;">
                {subtitle or ""}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def page_header(eyebrow, title, description):
    st.markdown(
        f"""
        <div style="margin-bottom:25px;">
            <div style="
                color:#1769AA;
                font-size:11px;
                font-weight:800;
                letter-spacing:1.8px;
                margin-bottom:8px;">
                {eyebrow}
            </div>
            <div style="
                color:#10243A;
                font-size:29px;
                font-weight:800;
                letter-spacing:-0.8px;">
                {title}
            </div>
            <div style="
                color:#718096;
                font-size:14px;
                margin-top:7px;">
                {description}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def info_card(icon, title, description):
    st.markdown(
        f"""
        <div style="
            background:#FFFFFF;
            border:1px solid #E3EAF2;
            border-radius:13px;
            padding:21px;
            min-height:145px;
            box-shadow:0 3px 12px rgba(16,36,58,0.035);">
            <div style="font-size:25px;">{icon}</div>
            <div style="
                color:#10243A;
                font-size:15px;
                font-weight:750;
                margin-top:13px;">
                {title}
            </div>
            <div style="
                color:#718096;
                font-size:12px;
                line-height:1.6;
                margin-top:7px;">
                {description}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )




def key_message(title: str, text: str, tone: str = "alert") -> None:
    """One-sentence conclusion banner, readable in a few seconds."""
    colours = {
        "alert": ("#FDECEE", "#D94B55", "#7A1F27"),
        "ok": ("#E7F6F0", "#179B72", "#0E5A43"),
    }
    background, accent, ink = colours[tone]
    st.markdown(
        f"""
        <div style="
            background:{background};
            border-left:5px solid {accent};
            border-radius:12px;
            padding:18px 22px;
            margin:6px 0 24px 0;">
            <div style="font-size:11px;font-weight:800;letter-spacing:1.6px;
                        color:{accent};">{title}</div>
            <div style="font-size:16px;font-weight:650;color:{ink};
                        margin-top:6px;line-height:1.5;">{text}</div>
        </div>
        """,
        unsafe_allow_html=True
    )


# =====================================================
# 4. SIDEBAR NAVIGATION
# =====================================================

with st.sidebar:

    st.markdown("""
    <div style="padding:15px 5px 28px 5px;">
        <div style="font-size:30px;">🚑</div>
        <div style="
            font-size:17px;
            font-weight:800;
            color:white;
            margin-top:9px;">
            EMERGENCY RELAY
        </div>
        <div style="
            font-size:10px;
            color:#AFC3D8;
            letter-spacing:1.5px;
            margin-top:5px;">
            PLANNING DEMONSTRATOR
        </div>
    </div>
    <div style="
        border-top:1px solid rgba(255,255,255,0.13);
        margin-bottom:22px;">
    </div>
    """, unsafe_allow_html=True)

    st.markdown(
        "<div style='font-size:10px;font-weight:800;"
        "letter-spacing:1.5px;color:#8EA8C1;margin-bottom:10px;'>"
        "MAIN MENU</div>",
        unsafe_allow_html=True
    )

    page = st.radio(
        "Navigation",
        PAGES,
        label_visibility="collapsed"
    )

    st.markdown("<br>", unsafe_allow_html=True)

    dataset_name = st.selectbox("Scenario", list(DATASETS))

    DATA_DIR = DATASETS[dataset_name]
    MISSING = missing_files(DATA_DIR)
    READY = not MISSING

    status_text = (
        "All required inputs present"
        if READY
        else f"{len(MISSING)} input file(s) still missing"
    )

    st.markdown(f"""
    <div style="
        background:rgba(255,255,255,0.07);
        border:1px solid rgba(255,255,255,0.10);
        padding:14px;
        border-radius:10px;
        margin-top:10px;">
        <div style="font-size:10px;color:#AFC3D8;
                    letter-spacing:1px;">
            SELECTED SCENARIO
        </div>
        <div style="font-size:13px;font-weight:700;
                    color:white;margin-top:7px;">
            {dataset_name}
        </div>
        <div style="font-size:11px;color:#AFC3D8;
                    margin-top:5px;">
            {"✅" if READY else "⏳"} {status_text}
        </div>
    </div>
    """, unsafe_allow_html=True)


def stop_if_not_ready() -> None:
    """Explain which inputs are missing (and who provides them), then stop."""
    if READY:
        return
    lines = []
    for name in MISSING:
        owner = REQUIRED_FILES.get(name, "Muhammad (road network)")
        lines.append(f"- `{name}` — {owner}")
    st.warning(
        f"**The {dataset_name} scenario is not complete yet.** "
        f"Missing in `{DATA_DIR.relative_to(BASE_DIR)}/`:\n\n"
        + "\n".join(lines)
        + "\n\nSelect *Toy town* in the sidebar to try the workflow meanwhile."
    )
    st.stop()


def load_current():
    """Load the selected scenario, or show a clear error and stop."""
    stamp = folder_stamp(DATA_DIR)
    try:
        return get_scenario(str(DATA_DIR), stamp), stamp
    except Exception as error:  # noqa: BLE001 — shown to the user
        show_load_error(error)
        st.stop()


def comparison_key(stamp: tuple) -> tuple:
    return (str(DATA_DIR), stamp)


def run_comparison(stamp: tuple) -> dict | None:
    """Run the three allocations once per scenario version (then cached)."""
    try:
        with st.spinner(
            "Optimising vehicle allocation for the baseline and flood "
            "scenarios (can take up to ~40 s on the real network)..."
        ):
            result = get_comparison(str(DATA_DIR), stamp)
    except Exception as error:  # noqa: BLE001
        show_load_error(error)
        return None
    st.session_state.setdefault("computed", set()).add(comparison_key(stamp))
    return result


def computed_comparison(stamp: tuple) -> dict | None:
    """The comparison if it was already run for this scenario version."""
    if comparison_key(stamp) in st.session_state.get("computed", set()):
        return get_comparison(str(DATA_DIR), stamp)
    return None


STATUS_REACHABLE = "Hospital reachable in the model"
STATUS_CUT_OFF = "Cut off by roads marked closed"
STATUS_NEVER = "No hospital reachable (even before flood)"
STATUS_COLOUR = {STATUS_REACHABLE: "green", STATUS_CUT_OFF: "red", STATUS_NEVER: "gray"}


def pickup_statuses(reach: dict, pickups) -> dict[str, str]:
    """Classify each pickup from its hospital reachability before/after."""
    out = {}
    for p in pickups:
        before = reach["baseline"][p.pickup_id].hospital_id is not None
        after = reach["flood"][p.pickup_id].hospital_id is not None
        out[p.pickup_id] = (
            STATUS_REACHABLE if after else STATUS_CUT_OFF if before else STATUS_NEVER
        )
    return out


def build_map(scenario, statuses: dict, demand_by_pickup: dict, routes) -> folium.Map:
    """Study area, hospitals, pickups (coloured by status), routes, closures."""
    nodes = scenario.graph.nodes
    emergency_map = folium.Map(control_scale=True, tiles="OpenStreetMap")

    # STUDY AREA: the extent of the road network used by the model.
    xs = [float(d["x"]) for _, d in scenario.graph.nodes(data=True)]
    ys = [float(d["y"]) for _, d in scenario.graph.nodes(data=True)]
    bounds = [[min(ys), min(xs)], [max(ys), max(xs)]]
    folium.Rectangle(
        bounds,
        color="#1769AA",
        weight=2,
        fill=False,
        dash_array="4, 6",
        tooltip="Study area (extent of the modelled road network)",
    ).add_to(emergency_map)
    emergency_map.fit_bounds(bounds)

    # HOSPITALS
    hospital_layer = folium.FeatureGroup(name="Hospitals")
    for hospital in scenario.hospitals:
        node = nodes[hospital.node]
        folium.Marker(
            location=[node["y"], node["x"]],
            tooltip=f"Hospital {hospital.hospital_id}",
            icon=folium.Icon(color="blue", icon="plus-sign"),
        ).add_to(hospital_layer)
    hospital_layer.add_to(emergency_map)

    # PICKUP POINTS (coloured by hospital reachability)
    pickup_layer = folium.FeatureGroup(name="Pickup Points")
    for pickup in scenario.pickups:
        node = nodes[pickup.node]
        status = statuses[pickup.pickup_id]
        people = demand_by_pickup.get(pickup.pickup_id, 0)
        folium.Marker(
            location=[node["y"], node["x"]],
            tooltip=f"Pickup {pickup.pickup_id}: {people} people — {status}",
            icon=folium.Icon(color=STATUS_COLOUR[status], icon="user"),
        ).add_to(pickup_layer)
    pickup_layer.add_to(emergency_map)

    # VEHICLE ROUTES
    if routes:
        route_layer = folium.FeatureGroup(name="Vehicle Routes")
        for route in routes:
            if len(route.geometry) < 2:
                continue
            folium.PolyLine(
                locations=[[lat, lon] for lon, lat in route.geometry],
                color="#20B8B0",
                weight=5,
                opacity=0.85,
                tooltip=(
                    f"Vehicle {route.vehicle_id}: pickup {route.pickup_id} "
                    f"→ hospital {route.hospital_id} "
                    f"({route.distance_m / 1000:.1f} km, avoids roads marked closed)"
                ),
            ).add_to(route_layer)
        route_layer.add_to(emergency_map)

    # ROADS MARKED CLOSED
    closed_layer = folium.FeatureGroup(name="Roads Marked Closed")
    for road in scenario.closed_roads:
        u, v = nodes[road.u], nodes[road.v]
        folium.PolyLine(
            locations=[[u["y"], u["x"]], [v["y"], v["x"]]],
            color="#D94B55",
            weight=6,
            dash_array="10, 10",
            tooltip=f"Marked closed: {road.u} – {road.v}"
            + (f" ({road.reason})" if road.reason else ""),
        ).add_to(closed_layer)
    closed_layer.add_to(emergency_map)

    folium.LayerControl().add_to(emergency_map)
    return emergency_map


def run_checks(scenario, comparison: dict) -> list[tuple[str, bool, str]]:
    """The team's final checklist, verified on the computed results."""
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
        (
            "No vehicle over capacity",
            not over_capacity,
            "every trip carries at most its vehicle's seats"
            if not over_capacity else "over capacity: " + ", ".join(over_capacity),
        ),
        (
            "No route uses a road marked closed",
            not on_closed,
            f"{trips} flood-scenario route(s) checked"
            if not on_closed else "uses a closed road: " + ", ".join(on_closed),
        ),
        (
            "All demand accounted for",
            accounted,
            f"{stats['served']} served + {stats['unserved']} unserved "
            f"= {stats['total_demand']} people",
        ),
    ]


@st.cache_data(show_spinner=False)
def _result_files(folder: str, stamp: tuple) -> dict[str, bytes]:
    import io
    import tempfile
    import zipfile

    comparison = get_comparison(folder, stamp)
    with tempfile.TemporaryDirectory() as tmp:
        write_comparison(comparison, tmp)
        root = Path(tmp)
        files = {
            p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()
        }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    files["all"] = buffer.getvalue()
    return files


def result_files() -> dict[str, bytes]:
    """Every output file (baseline/, flood/, flood_plain/, comparison.*)."""
    return _result_files(str(DATA_DIR), folder_stamp(DATA_DIR))


# =====================================================
# 5. OVERVIEW PAGE
# =====================================================

if page == PAGES[0]:

    page_header(
        "PROJECT OVERVIEW",
        "Emergency Mobility Relay",
        "Planning support for flood-disrupted access to hospitals "
        "in Hyderabad, Sindh."
    )

    st.markdown("""
    <div style="
        background:linear-gradient(110deg,#10243A,#1769AA);
        border-radius:16px;
        padding:30px;
        margin-bottom:25px;
        color:white;">
        <div style="
            font-size:11px;
            font-weight:700;
            color:#B9D9F5;
            letter-spacing:2px;">
            FLOOD SCENARIO PLANNING
        </div>
        <div style="
            font-size:25px;
            font-weight:800;
            color:white;
            margin-top:12px;">
            Who loses hospital access when roads flood?
            How many can local vehicles still reach?
        </div>
        <div style="
            color:#D9E9F8;
            font-size:13px;
            margin-top:9px;">
            A planning demonstrator: it compares a baseline and a flood
            scenario and allocates available local vehicles to direct
            pickup-to-hospital trips.
        </div>
    </div>
    """, unsafe_allow_html=True)

    section_heading(
        "How it works",
        "From road closures to vehicle trips, in three steps."
    )

    c1, c2, c3 = st.columns(3)

    with c1:
        info_card(
            "🌊",
            "1. Flood impact",
            "Roads marked closed are removed from the OpenStreetMap "
            "network; each pickup point is checked for a reachable hospital."
        )

    with c2:
        info_card(
            "🚐",
            "2. Vehicle allocation",
            "An optimiser assigns available local vehicles to pickup "
            "points to serve the most people, within seat capacity."
        )

    with c3:
        info_card(
            "📊",
            "3. Results",
            "Baseline vs flood comparison, vulnerable people served, and "
            "unserved demand with the reason for each case."
        )

    st.markdown("<br>", unsafe_allow_html=True)

    section_heading(
        "Scope of this demonstrator",
        "What the results mean, and what they do not."
    )

    left, right = st.columns(2)

    with left:
        st.markdown("""
        <div style="background:white;border:1px solid #E3EAF2;
        border-radius:12px;padding:20px;">
        <div style="font-size:14px;font-weight:750;color:#10243A;
        margin-bottom:12px;">It does</div>
        <div style="font-size:13px;color:#53677E;line-height:2.2;">
        ✓ Show pickup points that lose hospital access<br>
        ✓ Compute direct, single-leg trips avoiding roads marked closed<br>
        ✓ Report unserved demand and why it is unserved
        </div>
        </div>
        """, unsafe_allow_html=True)

    with right:
        st.markdown("""
        <div style="background:white;border:1px solid #E3EAF2;
        border-radius:12px;padding:20px;">
        <div style="font-size:14px;font-weight:750;color:#10243A;
        margin-bottom:12px;">It does not</div>
        <div style="font-size:13px;color:#53677E;line-height:2.2;">
        ✗ Detect floods automatically or track vehicles live<br>
        ✗ Guarantee that a road not marked closed is safe<br>
        ✗ Dispatch vehicles: routes need authority verification
        </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    st.caption(
        "Every input is labelled source-derived, manually entered or "
        "simulated; simulated demand and fleet are not real-world "
        "measurements. Map data © OpenStreetMap contributors (ODbL)."
    )


# =====================================================
# 6. SCREEN 1 — FLOOD IMPACT & MOBILITY MAP
# =====================================================

elif page == PAGES[1]:

    page_header(
        "SCREEN 1",
        "Flood Impact & Mobility Map",
        "Roads marked closed, hospitals, and pickup points that lose "
        "hospital access in the flood scenario."
    )

    stop_if_not_ready()
    scenario, stamp = load_current()

    try:
        reach = get_reachability(str(DATA_DIR), stamp)
    except Exception as error:  # noqa: BLE001
        show_load_error(error)
        st.stop()

    demand_by_pickup = {d.pickup_id: d.demand_count for d in scenario.demand}

    statuses = pickup_statuses(reach, scenario.pickups)
    cut_off = [pid for pid, s in statuses.items() if s == STATUS_CUT_OFF]
    people_cut_off = sum(demand_by_pickup.get(pid, 0) for pid in cut_off)
    closed_count = len({frozenset((c.u, c.v)) for c in scenario.closed_roads})

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Pickup Points", len(scenario.pickups))
    m2.metric("Hospitals", len(scenario.hospitals))
    m3.metric("Roads Marked Closed", closed_count)
    m4.metric("Pickups Cut Off", len(cut_off))
    m5.metric("People at Cut-off Pickups", people_cut_off)

    st.markdown("<br>", unsafe_allow_html=True)

    if cut_off:
        key_message(
            "KEY RESULT · FLOOD IMPACT",
            f"{len(cut_off)} of {len(scenario.pickups)} pickup points "
            f"({people_cut_off} people) lose access to every hospital when "
            f"the {closed_count} road(s) marked closed are removed.",
        )
    else:
        key_message(
            "KEY RESULT · FLOOD IMPACT",
            "No pickup point loses hospital access in this scenario.",
            "ok",
        )

    # Routes come from the allocation run (screen 2), when it exists.
    comparison = computed_comparison(stamp)

    controls_col, button_col = st.columns([3, 1])
    with controls_col:
        if comparison:
            route_mode = st.radio(
                "Routes shown on the map",
                ["Flood scenario", "Baseline (no closures)", "Hide routes"],
                horizontal=True,
            )
        else:
            route_mode = "Hide routes"
            st.info(
                "Vehicle routes appear here after the allocation runs."
            )
    with button_col:
        if not comparison and st.button(
            "▶  Calculate routes", type="primary", width="stretch"
        ):
            comparison = run_comparison(stamp)
            if comparison:
                st.rerun()

    map_col, legend_col = st.columns([4, 1])

    with map_col:

        if comparison and route_mode != "Hide routes":
            mode = "flood" if route_mode == "Flood scenario" else "baseline"
            shown_routes = comparison[mode]["routes"]
        else:
            shown_routes = []

        st_folium(
            build_map(scenario, statuses, demand_by_pickup, shown_routes),
            width=None,
            height=570,
            key=f"emergency_map_{dataset_name}_{route_mode}",
            returned_objects=[],
        )

    with legend_col:

        st.markdown("""
        <div style="background:white;border:1px solid #E3EAF2;
        border-radius:12px;padding:15px;">
            <div style="font-size:14px;font-weight:800;
            color:#10243A;margin-bottom:16px;">
                MAP LEGEND
            </div>
            <div style="font-size:12px;color:#53677E;
            line-height:2.1;">
                <b>Pickup points</b><br>
                🟢 Hospital reachable<br>
                🔴 Cut off by closures<br>
                ⚪ Unreachable before flood<br>
                <b>Map</b><br>
                🔵 Hospitals<br>
                <span style="color:#1769AA;font-weight:800;">┅</span>
                Study area<br>
                <span style="color:#20B8B0;font-weight:800;">━</span>
                Vehicle routes<br>
                <span style="color:#D94B55;font-weight:800;">╍</span>
                Roads marked closed
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        st.markdown(f"""
        <div style="background:white;border:1px solid #E3EAF2;
        border-radius:12px;padding:15px;">
            <div style="font-size:13px;font-weight:800;
            color:#10243A;margin-bottom:10px;">
                DATA SOURCES
            </div>
            <div style="font-size:11px;color:#718096;
            line-height:1.8;">
                Pickups: {label_badges(sorted({p.data_label for p in scenario.pickups}))}<br>
                Hospitals: {label_badges(sorted({h.data_label for h in scenario.hospitals}))}<br>
                Closures: {label_badges(sorted({c.data_label for c in scenario.closed_roads}))}
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.caption(
        "Routes avoid roads marked closed in the model. A road not marked "
        "closed is not necessarily safe; routes require authority "
        "verification. Map data © OpenStreetMap contributors (ODbL)."
    )

    # REACHABILITY TABLE

    section_heading(
        "Hospital access by pickup point",
        "Nearest reachable hospital before and after the closures."
    )

    def km(travel) -> str:
        if travel.hospital_id is None:
            return "none reachable"
        return f"{travel.hospital_id} ({travel.distance_m / 1000:.1f} km)"

    reach_table = pd.DataFrame([
        {
            "Pickup": p.pickup_id,
            "People": demand_by_pickup.get(p.pickup_id, 0),
            "Nearest hospital (baseline)": km(reach["baseline"][p.pickup_id]),
            "Nearest hospital (flood)": km(reach["flood"][p.pickup_id]),
            "Status": statuses[p.pickup_id],
        }
        for p in scenario.pickups
    ])

    st.dataframe(reach_table, width="stretch", hide_index=True)


# =====================================================
# 7. SCREEN 2 — VEHICLE ALLOCATION & RESULTS
# =====================================================

elif page == PAGES[2]:

    page_header(
        "SCREEN 2",
        "Vehicle Allocation & Results",
        "Allocate available local vehicles to direct pickup-to-hospital "
        "trips and compare the baseline with the flood scenario."
    )

    stop_if_not_ready()
    scenario, stamp = load_current()

    comparison = computed_comparison(stamp)

    with st.expander("Input data: vehicles and passenger demand", expanded=False):
        in1, in2 = st.columns(2)
        with in1:
            st.markdown(f"**Vehicles** ({len(scenario.vehicles)} vehicles, "
                        f"{sum(v.capacity for v in scenario.vehicles)} seats)")
            st.dataframe(
                pd.DataFrame([
                    {
                        "Vehicle": v.vehicle_id,
                        "Type": v.type,
                        "Capacity": v.capacity,
                        "Speed (km/h)": v.speed_kmh,
                        "Data": LABEL_TEXT.get(v.data_label, v.data_label),
                    }
                    for v in scenario.vehicles
                ]),
                width="stretch",
                hide_index=True,
            )
        with in2:
            st.markdown(f"**Passenger demand** "
                        f"({sum(d.demand_count for d in scenario.demand)} people)")
            st.dataframe(
                pd.DataFrame([
                    {
                        "Pickup": d.pickup_id,
                        "People": d.demand_count,
                        "Vulnerable": d.vulnerable_count,
                        "Priority weight": d.priority_weight,
                        "Data": LABEL_TEXT.get(d.data_label, d.data_label),
                    }
                    for d in scenario.demand
                ]),
                width="stretch",
                hide_index=True,
            )

    run_col, _ = st.columns([1, 3])
    with run_col:
        run_clicked = st.button(
            "▶  Run Allocation",
            type="primary",
            width="stretch"
        )

    if run_clicked:
        comparison = run_comparison(stamp)
        if comparison:
            st.success("Allocation completed for the baseline and flood scenarios.")

    if comparison is None:

        st.markdown("""
        <div style="
            background:white;
            border:1px solid #E3EAF2;
            border-radius:13px;
            padding:25px;
            margin-top:15px;">
            <div style="font-size:17px;font-weight:800;
            color:#10243A;">
                No allocation results yet
            </div>
            <div style="font-size:13px;color:#718096;
            margin-top:8px;">
                Run the allocation to compute vehicle assignments for
                the baseline and the flood scenario.
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.stop()

    stats = comparison["stats"]
    baseline = stats["baseline"]
    flood = stats["flood"]
    plain = stats["flood_plain"]
    change = stats["flood_vs_baseline"]

    # KEY MESSAGE

    served_change = flood["served"] - baseline["served"]
    sentences = []
    if change["people_cut_off"]:
        sentences.append(
            f"{change['people_cut_off']} people at "
            f"{len(change['newly_no_route'])} pickup point(s) lose access to "
            "every hospital when the roads are marked closed."
        )
    sentences.append(
        f"The available vehicles bring {flood['served']} of "
        f"{flood['total_demand']} people ({flood['served_pct']:.0f}%) to a "
        "reachable hospital"
        + (
            f", {-served_change} fewer than without closures."
            if served_change < 0
            else ", as many as without closures."
            if served_change == 0
            else f", {served_change} more than without closures."
        )
    )
    vulnerable_left = flood["vulnerable_total"] - flood["vulnerable_served"]
    if vulnerable_left > 0:
        sentences.append(f"{vulnerable_left} vulnerable people remain unserved.")
    key_message(
        "KEY RESULT · FLOOD SCENARIO",
        " ".join(sentences),
        "alert" if flood["unserved"] else "ok",
    )

    # GENERAL PERFORMANCE (flood scenario)

    section_heading(
        "Flood scenario: overall result",
        "People the available vehicles can bring to a reachable hospital."
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Demand (people)", flood["total_demand"])
    c2.metric(
        "People Served",
        flood["served"],
        delta=f"{change['served']:+d} vs baseline",
    )
    c3.metric("People Unserved", flood["unserved"])
    c4.metric("Share of Demand Served", f"{flood['served_pct']:.1f}%")

    st.progress(flood["served_pct"] / 100)

    if not (flood["optimal"] and baseline["optimal"]):
        st.caption(
            "Note: the optimiser stopped at its time limit on at least one "
            "run, so the plan shown is the best found, not proven optimal."
        )

    # UNSERVED DEMAND

    st.markdown("<br>", unsafe_allow_html=True)

    section_heading(
        "Unserved demand",
        "Who cannot be served, and why."
    )

    unserved_mode = st.radio(
        "Scenario",
        ["Flood", "Baseline"],
        horizontal=True,
        key="unserved_mode",
    )
    unserved_rows = comparison[unserved_mode.lower()]["unserved"]

    reason_counts = stats[unserved_mode.lower()]["unserved_by_reason"]
    r1, r2, r3 = st.columns(3)
    r1.metric("No hospital reachable", reason_counts.get("no_route", 0))
    r2.metric("No vehicle left", reason_counts.get("insufficient_fleet", 0))
    r3.metric("Not enough seats", reason_counts.get("capacity_exhausted", 0))

    if unserved_rows:
        st.dataframe(
            pd.DataFrame([
                {
                    "Pickup": u.pickup_id,
                    "People unserved": u.unserved_count,
                    "Reason": REASON_TEXT.get(u.reason, u.reason),
                    "Data": LABEL_TEXT.get(u.data_label, u.data_label),
                }
                for u in sorted(
                    unserved_rows, key=lambda u: -u.unserved_count
                )
            ]),
            width="stretch",
            hide_index=True,
        )
    else:
        st.success("All demand is served in this scenario.")

    # VEHICLE ASSIGNMENTS

    st.markdown("<br>", unsafe_allow_html=True)

    section_heading(
        "Vehicle assignments (flood scenario)",
        "One direct trip per vehicle: start → pickup → hospital."
    )

    st.dataframe(
        pd.DataFrame([
            {
                "Vehicle": a.vehicle_id,
                "Pickup": a.pickup_id,
                "Hospital": a.hospital_id,
                "Passengers": a.passengers,
                "Capacity": a.capacity,
                "Travel Time (min)": round(a.est_travel_min, 1),
            }
            for a in comparison["flood"]["assignments"]
        ]),
        width="stretch",
        hide_index=True
    )

    # ROUTE MAP (flood scenario)

    st.markdown("**Direct routes (flood scenario)**")
    try:
        reach = get_reachability(str(DATA_DIR), stamp)
    except Exception as error:  # noqa: BLE001
        show_load_error(error)
        st.stop()
    st_folium(
        build_map(
            scenario,
            pickup_statuses(reach, scenario.pickups),
            {d.pickup_id: d.demand_count for d in scenario.demand},
            comparison["flood"]["routes"],
        ),
        width=None,
        height=450,
        key=f"results_map_{dataset_name}",
        returned_objects=[],
    )
    st.caption(
        "Routes avoid roads marked closed in the model; their real-world "
        "safety has not been verified. Map data © OpenStreetMap contributors (ODbL)."
    )

    # AUTOMATIC CHECKS (team final checklist)

    st.markdown("<br>", unsafe_allow_html=True)

    section_heading(
        "Automatic checks",
        "Verified on every run, for both scenarios."
    )

    for label, ok, detail in run_checks(scenario, comparison):
        (st.success if ok else st.error)(f"{'✅' if ok else '❌'} **{label}** — {detail}")

    # BASELINE VS FLOOD

    st.markdown("<br>", unsafe_allow_html=True)

    section_heading(
        "Baseline vs Flood",
        "Same vehicles and demand, with and without the roads marked closed."
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Baseline Served", baseline["served"])
    c2.metric(
        "Flood Served",
        flood["served"],
        delta=flood["served"] - baseline["served"]
    )
    c3.metric(
        "People at Pickups Cut Off",
        change["people_cut_off"],
        help="Demand at pickup points that had a reachable hospital in "
             "the baseline but none after the closures.",
    )

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("**People Served vs Unserved**")
        st.bar_chart(
            pd.DataFrame({
                "Scenario": ["Baseline", "Flood"],
                "People Served": [baseline["served"], flood["served"]],
                "People Unserved": [baseline["unserved"], flood["unserved"]],
            }),
            x="Scenario",
            y=["People Served", "People Unserved"],
            color=["#1769AA", "#D94B55"],
        )

    with chart_col2:
        st.markdown("**Vehicles Used**")
        st.bar_chart(
            pd.DataFrame({
                "Scenario": ["Baseline", "Flood"],
                "Vehicles": [baseline["vehicles_used"], flood["vehicles_used"]],
            }),
            x="Scenario",
            y="Vehicles",
            color="#1769AA",
        )

    # VULNERABLE PEOPLE

    st.markdown("<br>", unsafe_allow_html=True)

    section_heading(
        "Vulnerable People",
        "Elderly, injured or otherwise vulnerable passengers."
    )

    vulnerable_total = flood["vulnerable_total"]
    vulnerable_served = flood["vulnerable_served"]

    v1, v2, v3 = st.columns(3)
    v1.metric("Total Vulnerable", vulnerable_total)
    v2.metric("Vulnerable Served (flood)", vulnerable_served)
    v3.metric(
        "Vulnerable Unserved (flood)",
        max(vulnerable_total - vulnerable_served, 0)
    )

    vulnerable_rate = (
        vulnerable_served / vulnerable_total if vulnerable_total else 0
    )
    st.progress(min(vulnerable_rate, 1.0))
    st.caption(
        f"{vulnerable_rate * 100:.1f}% of vulnerable people served in the "
        "flood scenario (upper bound: vulnerable passengers are assumed to "
        "board first)."
    )

    # SECONDARY DETAILS (collapsed to keep the screen short)

    st.markdown("<br>", unsafe_allow_html=True)

    with st.expander(
        "Effect of prioritisation (priority weights and vulnerable bonus "
        "vs a plain head count)"
    ):
        t1, t2 = st.columns(2)
        t1.metric(
            "People served",
            flood["served"],
            delta=f"{flood['served'] - plain['served']:+d} vs plain head count",
            delta_color="off",
        )
        t2.metric(
            "Vulnerable served",
            flood["vulnerable_served"],
            delta=(
                f"{flood['vulnerable_served'] - plain['vulnerable_served']:+d} "
                "vs plain head count"
            ),
            delta_color="off",
        )

    pickup_data = pd.DataFrame(comparison["pickups"])

    with st.expander("Details by pickup point"):
        if not pickup_data.empty:
            pickup_data["flood_unserved"] = (
                pickup_data["demand_count"] - pickup_data["flood_served"]
            )
            pickup_data["Flood status"] = pickup_data["flood_reason"].map(
                lambda reason: REASON_TEXT.get(reason, "Fully served")
            )
            pickup_data["Data"] = pickup_data["data_label"].map(
                lambda label: LABEL_TEXT.get(label, label)
            )

            st.dataframe(
                pickup_data[[
                    "pickup_id",
                    "demand_count",
                    "baseline_served",
                    "flood_served",
                    "flood_unserved",
                    "Flood status",
                    "Data",
                ]].rename(columns={
                    "pickup_id": "Pickup",
                    "demand_count": "Demand",
                    "baseline_served": "Served (baseline)",
                    "flood_served": "Served (flood)",
                    "flood_unserved": "Unserved (flood)",
                }),
                width="stretch",
                hide_index=True
            )

            st.markdown("**People Served by Pickup Point**")
            pickup_chart = pickup_data[
                ["pickup_id", "baseline_served", "flood_served"]
            ].set_index("pickup_id")
            pickup_chart.columns = ["Baseline", "Flood"]
            st.bar_chart(pickup_chart, color=["#9DB4CC", "#1769AA"])

    # DOWNLOADS

    st.markdown("<br>", unsafe_allow_html=True)

    section_heading(
        "Download results",
        "The same files as the command-line module (docs/SCHEMAS.md)."
    )

    files = result_files()
    d1, d2, d3 = st.columns(3)
    with d1:
        st.download_button(
            "⬇ All results (zip)",
            data=files["all"],
            file_name=f"results_{DATA_DIR.name}.zip",
            mime="application/zip",
            width="stretch",
        )
    with d2:
        st.download_button(
            "⬇ Assignments (flood, CSV)",
            data=files["flood/assignments.csv"],
            file_name=f"assignments_flood_{DATA_DIR.name}.csv",
            mime="text/csv",
            width="stretch",
        )
    with d3:
        st.download_button(
            "⬇ Unserved demand (flood, CSV)",
            data=files["flood/unserved.csv"],
            file_name=f"unserved_flood_{DATA_DIR.name}.csv",
            mime="text/csv",
            width="stretch",
        )

    # DATA PROVENANCE AND LIMITATIONS

    st.markdown("<br>", unsafe_allow_html=True)

    with st.expander("Data sources and limitations", expanded=True):
        labels = stats["input_labels"]
        st.markdown(
            "\n".join(
                f"- **{name.replace('_', ' ').capitalize()}:** "
                f"{label_badges(values)}"
                for name, values in labels.items()
            )
        )
        if "simulated" in {v for values in labels.values() for v in values}:
            st.warning(
                "Some inputs are simulated: results illustrate the method "
                "and are not real-world measurements."
            )
        st.markdown("**Limitations**")
        st.markdown("\n".join(f"- {item}" for item in stats["limitations"]))


# =====================================================
# 8. FOOTER
# =====================================================

st.markdown("<br><br>", unsafe_allow_html=True)

st.markdown("""
<div style="
    border-top:1px solid #E3EAF2;
    padding-top:16px;
    display:flex;
    justify-content:space-between;
    color:#8A98A9;
    font-size:11px;">
    <span>EMERGENCY MOBILITY RELAY · Planning demonstrator</span>
    <span>Map data © OpenStreetMap contributors (ODbL)</span>
</div>
""", unsafe_allow_html=True)
