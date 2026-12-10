# emergency-mobility-relay

Flood-disrupted urban mobility planning and emergency vehicle allocation for Hyderabad, Sindh.

This repo holds the **Vehicle Allocation Module**: given a flood scenario, it assigns vehicles to pickup points so the most people reach a hospital, routes each trip around closed roads, and reports who cannot be served and why.

## Setup

Needs [uv](https://docs.astral.sh/uv/) (Python 3.12 is pinned in `.python-version`).

```sh
uv sync
uv run pytest -q                 # all tests
uv run pytest -m acceptance      # the PRD §4 acceptance suite only
```

## Run the web app

The demonstrator has two screens: **1 · Flood Impact & Mobility Map** (roads marked closed, hospitals, pickup points coloured by hospital reachability, vehicle routes) and **2 · Vehicle Allocation & Results** (baseline vs flood, unserved demand with its reason, vulnerable people, data sources and limitations).

```sh
uv run streamlit run app.py
```

Without uv: `pip install -r requirements.txt`, then `streamlit run app.py` from the repository root.

Pick the scenario in the sidebar: **Hyderabad, Sindh** (`data/hyderabad/`) or **Toy town** (`data/toy/`, synthetic). If a required input is missing, the app lists which file and who provides it instead of failing. Everything is computed live from the selected folder and cached; it recomputes automatically when a file changes. On the real network the first map load takes about 10 s and the allocation about 40 s (three optimiser runs: baseline, flood, flood without priority weights).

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

## Docs

- `docs/PRD Vehicle Allocation Module.md` — requirements
- `docs/SCHEMAS.md` — file and column contracts
- `docs/DECISIONS.md` — decisions and open questions
- `docs/PROGRESS.md` — status
- `AGENT.md` — context for AI agents working on the repo
