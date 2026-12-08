# Hyderabad, Sindh — real scenario inputs

The scenario folder for the real run. Add the remaining files here, then:

```sh
uv run python -m vehicle_allocation data/hyderabad outputs/hyderabad
```

| File | Status | Source | `data_label` |
|---|---|---|---|
| `hyderabad_drive.graphml` | in | OpenStreetMap drive network, bbox `68.32, 25.34, 68.42, 25.43` (Muhammad; same as `scripts/pull_osm.py`). 11,709 nodes, 32,687 edges. | — |
| `hospitals.csv` | in | 59 OpenStreetMap hospitals (Muhammad) | `source_derived` |
| `vehicles.csv` | in — **simulated** | `scripts/make_simulated_vehicles.py`: 20 vehicles, 420 seats. Replace when real fleet data exists. | `simulated` |
| `pickup_points.csv` | waiting | Zahraa's pickup-point shortlist | |
| `demand_points.csv` | waiting | Simulated until real figures exist: run `uv run scripts/make_simulated_demand.py` once `pickup_points.csv` is in. | `simulated` |
| `closed_roads.csv` | waiting | Muhammad's flood closures | |
| `reachability_results.csv` | optional | Muhammad; cross-check only | |

Column formats: `docs/SCHEMAS.md`. Only the listed columns are accepted;
keep names, notes and scores in separate files.

Map data © OpenStreetMap contributors, available under the Open Database
License (ODbL).
