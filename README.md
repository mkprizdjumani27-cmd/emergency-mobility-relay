# emergency-mobility-relay

Flood-disrupted urban mobility planning and emergency vehicle allocation for Hyderabad, Sindh.

| | |
|---|---|
| Dashboard (live) | <https://emergency-mobility-relay.vercel.app> |
| Streamlit app (live) | <https://emergency-mobility-relay.streamlit.app> |
| Built for | WFEO Hackathon 2027, Challenge 4 |

Emergency Mobility Relay is a planning demonstrator built for the WFEO Hackathon 2027 (Challenge 4). Given a flood scenario, it removes the roads marked closed from the real OpenStreetMap network, checks which pickup points can still reach a hospital, assigns the available local vehicles so the most people reach one, routes each trip around the closures, and reports who cannot be served and why.

It has three parts:

- `vehicle_allocation/`: the Python module (NetworkX road analysis, Google OR-Tools CP-SAT allocation).
- `web/` + `api/`: the dashboard (Next.js, MapLibre) and the FastAPI service it talks to.
- `app.py`: the original Streamlit app.

Both interfaces call the same module, so they always show the same numbers. In the current Hyderabad demonstration the one road marked closed cuts no pickup point off; 20 of 20 vehicles carry 420 of 485 people (86.6%), and 65 are left because the vehicles run out of seats. Demand and fleet are simulated; closures are entered by hand. This is not a dispatch system.

## What changed on 12 Dec 2026

For teammates catching up. Nothing in `vehicle_allocation/`, `app.py` or the existing tests was modified.

- **New dashboard** in `web/` (Next.js, MapLibre): Briefing, 01 Flood impact & map, 02 Vehicle allocation. It draws the modelled road network, pulses the road marked closed, animates each vehicle route, and shows pickup points as blocks that fill with the share of people served.
- **New API** in `api/` (FastAPI): a thin layer over the same module functions the Streamlit app calls. Its dependencies sit in a separate uv group (`web`), so the Streamlit install is unchanged.
- **Hosted on Vercel** as a static site that shows precomputed results (see "Hosted demo" below). The page states this.
- **Tests:** `tests/test_api.py` checks the API against the module. Full suite: 174 passed, 1 skipped.
- **Submission video:** 4:30, 1080p, voice-over and English subtitles, recorded from the new dashboard. It is not stored in this repository.
- **Colour meaning in the dashboard:** indigo is served or a route, red is cut off or closed, yellow is not enough seats.

## Setup

Needs [uv](https://docs.astral.sh/uv/) (Python 3.12 is pinned in `.python-version`).

```sh
uv sync
uv run pytest -q                 # all tests
uv run pytest -m acceptance      # the PRD §4 acceptance suite only
```

## Run the dashboard (Next.js + FastAPI)

The main interface: three screens (Briefing, 01 Flood impact & map, 02 Vehicle allocation), an interactive MapLibre map of the modelled road network, and the same numbers: the API in `api/` calls the same `vehicle_allocation` functions as `app.py`.

Needs Node 20+ as well as uv. In two terminals, from the repository root:

```sh
uv run --group web uvicorn api.main:app --port 8000   # planning API
cd web && npm install && npm run dev                   # dashboard on http://localhost:3000
```

The dashboard proxies `/api/*` to `http://127.0.0.1:8000` (set `EMR_API_URL` to point elsewhere). The base map comes from OpenFreeMap tiles; without internet the modelled network, closures, hospitals and routes still draw on a plain ground.

API tests: `uv run --group web pytest tests/test_api.py -q` (skipped when the `web` group is not installed).

### Hosted demo (Vercel)

Live at <https://emergency-mobility-relay.vercel.app>.

Vercel hosts the dashboard as a static site; it cannot run the optimiser (OR-Tools and a background job do not fit a serverless function). The hosted demo therefore shows responses precomputed by the same module as soon as it loads, with no "Run allocation" step, and says so on the page.

```sh
uv run --group web python scripts/export_web_snapshot.py   # writes web/public/snapshot/ (commit it)
```

On Vercel: root directory `web`, framework Next.js, environment variable `NEXT_PUBLIC_EMR_STATIC=1`. The current deployment was pushed from a laptop with the Vercel CLI (`cd web && npx vercel deploy --prod --build-env NEXT_PUBLIC_EMR_STATIC=1`); it is not connected to GitHub, so pushing to this repository does not redeploy it. Re-run the export and redeploy whenever a file in `data/` changes. To compute results live, run the API and dashboard locally as above.

## Run the Streamlit app

The original interface, still supported and deployed at <https://emergency-mobility-relay.streamlit.app>. It has two screens: **1 · Flood Impact & Mobility Map** (roads marked closed, hospitals, pickup points coloured by hospital reachability, vehicle routes) and **2 · Vehicle Allocation & Results** (baseline vs flood, unserved demand with its reason, vulnerable people, data sources and limitations).

```sh
uv run streamlit run app.py
```

Without uv: `pip install -r requirements.txt`, then `streamlit run app.py` from the repository root.

Pick the scenario in the sidebar: **Hyderabad, Sindh** (`data/hyderabad/`) or **Toy town** (`data/toy/`, synthetic). If a required input is missing, the app lists which file and who provides it instead of failing. Everything is computed live from the selected folder and cached; it recomputes automatically when a file changes. On the real network the first map load takes about 10 s and the allocation 10 to 40 s depending on the machine (three optimiser runs: baseline, flood, flood without priority weights).

App integration tests: `uv run pytest tests/test_app.py -q`.

This is a planning demonstrator, not an operational emergency-dispatch system: routes avoid roads marked closed in the model and require authority verification.

## Run a scenario

A scenario directory holds one `*.graphml` road graph plus `pickup_points.csv`, `demand_points.csv`, `vehicles.csv` and `hospitals.csv`. `closed_roads.csv` and `reachability_results.csv` are optional. `data/toy/` is a complete example.

```python
from dataclasses import replace
from vehicle_allocation import load_scenario, run_allocation, write_outputs

scenario = load_scenario("data/toy")
write_outputs(run_allocation(scenario), "outputs/flood")                             # with closures
write_outputs(run_allocation(replace(scenario, closed_roads=[])), "outputs/baseline")  # without
```

Each output directory gets `assignments.csv`, `unserved.csv`, `routes.csv`, `routes.geojson` and `summary.json`.

## Baseline-vs-flood report

```sh
uv run python -m vehicle_allocation data/toy outputs/toy
```

This runs the scenario without closures (`baseline/`), with them (`flood/`), and with them but without priority weights (`flood_plain/`). It also writes `comparison.md` (a report section with the headline table, who gets cut off and the priority tradeoff), `comparison_by_pickup.csv` and `comparison.json`.

## Real scenario

`data/hyderabad/` holds the real Hyderabad, Sindh inputs: the road graph, 59 hospitals and a simulated fleet. Its README lists which files are still to come. Once they are in:

```sh
uv run python -m vehicle_allocation data/hyderabad outputs/hyderabad
```

`scripts/pull_osm.py` re-pulls the graph and hospitals from OpenStreetMap if a different area is needed.

## Team

| Name | Role | Background | Country |
|---|---|---|---|
| Muhammad Jumani | Project Lead | CS Engineering, MUET Jamshoro | Pakistan |
| Uzain Ahmed | Technical Lead | Information Technology, SAU Tandojam | Pakistan |
| Zahraa Deyaa Jasip | Team Member | Architecture, Al-Farahidi University | Iraq |
| Casy Rose Mobou Fotso | Team Member | Software Engineer and Data Science Student | Cameroon |
| Mohamed Youssef Ayari | Team Member | Civil Engineer and Urban Planning | Tunisia |

## Docs

- `docs/PRD Vehicle Allocation Module.md` — requirements
- `docs/SCHEMAS.md` — file and column contracts
- `docs/DECISIONS.md` — decisions and open questions
- `docs/PROGRESS.md` — status
- `AGENT.md` — context for AI agents working on the repo
- `PRODUCT.md` — who the product is for, what it does, and what it must always state
