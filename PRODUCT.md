# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary now: hackathon judges and reviewers** of the 2027 WFEO Hackathon on Sustainable Transport Engineering, watching a 5-minute submission video or opening the app. They need the problem, the mechanism and the key numbers to land within seconds.
- **Intended operator: flood-response planners in Hyderabad, Sindh (Pakistan)**, e.g. provincial disaster-management staff, planning before or during a monsoon flood which communities lose hospital access and how local vehicles could move people to a reachable hospital. They need scanable tables, clear reasons for every unserved person, and exportable results.
- Order of priority (confirmed 2026-12-12): demo first, operator-grade underneath.

## Product Purpose

Emergency Mobility Relay is a planning demonstrator. Given a road network, roads marked closed by flooding, hospitals, pickup points with passenger demand, and a local fleet, it:

1. shows which pickup points lose access to every hospital once the closed roads are removed;
2. allocates available vehicles to direct pickup-to-hospital trips with an optimiser (CP-SAT) that maximises people served first, then priority, then travel time;
3. compares a baseline (no closures) with the flood scenario and reports who stays unserved and why (no route, no vehicle left, not enough seats), including vulnerable people.

Success: a reviewer understands "who loses hospital access when roads flood, and how many can local vehicles still reach" from the first screen, and every number on screen matches the vehicle-allocation module.

## Positioning

Real Hyderabad, Sindh OpenStreetMap road graph and hospitals, with an optimiser that proves (or reports it could not prove) people-served optimality, and that names a reason for every person it cannot serve. Honest about limits: it is not a dispatch system.

## Operating Context

- Streamlit app (`app.py`), run with `uv run streamlit run app.py`; three screens: Overview, 1 · Flood Impact & Mobility Map, 2 · Vehicle Allocation & Results.
- Scenarios are folders (`data/hyderabad/`, `data/toy/`) following `docs/SCHEMAS.md`; results are computed live and cached. First map load ~10 s, allocation ~40 s on the real network.
- Used in a screen-recorded demo and on a laptop.

## Capabilities and Constraints

- Two front ends over the same module. The original Streamlit app (`app.py`, folium) stays as it is. The revamped dashboard is a Next.js app in `web/` (MapLibre, plain CSS tokens, WAAPI motion), backed by a FastAPI service in `api/` (confirmed 2026-12-12: "we are doing this as a web app, don't break anything").
- `tests/test_app.py` drives the app with `AppTest`: page names, sidebar radio + selectbox, metric labels ("Total Demand (people)", "People Served", "People Unserved", "Baseline Served", "No hospital reachable", "Pickups Cut Off", "People at Cut-off Pickups"), `st.success` check messages, dataframes with a "Reason" column, and download button labels must keep working.
- Terminology: "roads marked closed" (never "flooded roads" as fact), "pickup point", "reachable hospital", "unserved", "vulnerable people", "baseline" vs "flood scenario".
- Data labels: every input is source-derived, manually entered or simulated; demand and fleet are currently simulated.

## Brand Commitments

- Name: **Emergency Mobility Relay**.
- Must always state: planning demonstrator, not operational dispatch; routes avoid roads marked closed in the model and require authority verification; Map data © OpenStreetMap contributors (ODbL).

## Evidence on Hand

- Real: Hyderabad OSM drive graph (`data/hyderabad/hyderabad_drive.graphml`), hospitals (`hospitals.csv`), study area, manual closure(s).
- Simulated: demand (30–80 per pickup) and fleet; must be labelled as simulated wherever shown.
- No real users, testimonials, deployments or partner endorsements exist; none may be implied.

## Product Principles

1. The conclusion first: every screen leads with one sentence a reviewer can repeat.
2. Every number traces to the allocation module; the UI never computes its own version.
3. Name the reason: unserved demand is always shown with why.
4. Honest scope: simulated is labelled, limits are visible, nothing implies live dispatch.

## Accessibility & Inclusion

- Status must never rely on colour alone (reachable / cut off / never reachable also carry words or shape).
- Readable in a screen recording at 1080p.
