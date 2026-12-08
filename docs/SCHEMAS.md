# SCHEMAS — Vehicle Allocation Module

**Status: in use** (toy + real loaders enforce it; outputs amended by D10). Circulate changes to the whole team — PRD §7: ID/column mismatches are the top integration risk.
Owner: Uzain. Every rule below applies to *all* files unless noted.

## Conventions (all files)

- **Encoding:** UTF-8, comma-separated, header row required.
- **IDs:** stable string IDs (`pickup_id`, `vehicle_id`, `hospital_id`, node IDs matching the GraphML). No whitespace, no renaming between files — the same ID appears verbatim in every file that references it. Loaders read every cell as text, so `001` stays `001`.
- **`data_label` column: present in every file, one of `source_derived` | `manual` | `simulated`.** Values must survive through to outputs (PRD §4).
- **Missing values:** empty cell = missing. No sentinel values like `-1` or `N/A`.
- **Nodes:** every node reference is a GraphML node id from `hyderabad_drive.graphml` (or the toy graph). Where a file allows `node` **or** `lat,lon`, the loader resolves lat/lon to the nearest graph node and records the resolution. A point more than 500 m from every node is rejected (swapped lat/lon, or outside the graph).

## Input files

### `vehicles.csv` — defined by Uzain (PRD §1)

| column | type | notes |
|---|---|---|
| `vehicle_id` | str | unique |
| `type` | str | e.g. bus, van, boat, ambulance (free text, used only for reporting) |
| `capacity` | int ≥ 1 | max passengers per trip |
| `start_node_or_lat_lon` | str | graph node id, or `lat,lon` |
| `speed_kmh` | float > 0 | used for travel-time estimation |
| `data_label` | enum | see conventions |

### `pickup_points.csv` — reviewed by Zahraa

| column | type | notes |
|---|---|---|
| `pickup_id` | str | unique |
| `node` | str | graph node id (or `lat`/`lon` columns — final form TBD with Zahraa) |
| `data_label` | enum | |

*Pending:* Zahraa owns the space / access / flood-safety scoring columns; those are review notes, **not** allocator inputs (PRD §1 note 2).

### `demand_points.csv`

| column | type | notes |
|---|---|---|
| `pickup_id` | str | FK → `pickup_points.csv` |
| `demand_count` | int ≥ 0 | people to move from this pickup |
| `vulnerable_count` | int ≥ 0, **optional** | elderly/patients/limited-mobility (PRD §5, default 0) |
| `priority_weight` | float > 0, **optional** | isolation/urgency weight (PRD §5, default 1.0) |
| `data_label` | enum | the optional columns will be `manual` or `simulated` |

### `hospitals.csv`

| column | type | notes |
|---|---|---|
| `hospital_id` | str | unique |
| `node` | str | graph node id (or lat/lon) |
| `data_label` | enum | |

### `closed_roads.csv`

Optional — absent means no closures (the baseline run).

| column | type | notes |
|---|---|---|
| `u` | str | GraphML edge endpoint |
| `v` | str | GraphML edge endpoint |
| `data_label` | enum | |

*Open:* confirm with Muhammad whether edges are `(u,v)` directed or unordered, and whether a `reason` column exists (kept if present, ignored by the allocator).

### `reachability_results.csv` — from Muhammad

*Unconfirmed — Muhammad owns this file.* Working assumption: one row per (pickup, hospital) pair that is reachable (`pickup_id,hospital_id,data_label`). **Optional** (D12): the allocator's own NetworkX reachability check (PRD §2.1) is authoritative; this file is only a cross-check.

### Graph: `hyderabad_drive.graphml`

Exactly one `*.graphml` per scenario directory. Hyderabad, Sindh (D13); pulled by `scripts/pull_osm.py`. Closed roads are **removed before** travel-time computation, per PRD §2.1.

## Output files (PRD §3)

*Amended 2026-11-28 (Ch4 rulings) — the PRD lists the first two headers; the
`data_label` column, the route files and `summary.json` are settled here.*

### `assignments.csv`

`vehicle_id, pickup_id, hospital_id, passengers, capacity, est_travel_min, data_label`

- `est_travel_min` = the **full trip** — vehicle start → pickup → hospital at
  that vehicle's speed (the D2 tie-break time), 2 decimal places.
- `data_label` = the **demand row's** label (D4, resolved 2026-11-28).

### `unserved.csv`

`pickup_id, unserved_count, reason, data_label`

- `reason` ∈ `no_route` | `insufficient_fleet` | `capacity_exhausted`.
  Split rule (D9): unreachable → `no_route` (always wins); the pickup received
  ≥1 vehicle → `capacity_exhausted`; received none → `insufficient_fleet`.
- The 4th column extends PRD §3's 3-column list per the conventions above
  ("present in every file"); ruled 2026-11-28.

### Routes — emitted twice (ruling 2026-11-28): `routes.geojson` + `routes.csv`

- **`routes.geojson`** — a `FeatureCollection`, one `LineString` Feature per
  assignment (`Point` for the degenerate one-node trip), coordinates
  `[lon, lat]` from the graph's `x`/`y`, plus the curve points of each OSM edge `geometry` where present; properties: `vehicle_id`,
  `pickup_id`, `hospital_id`, `distance_m`, `node_path`, `data_label`, `note`.
- **`routes.csv`** — `vehicle_id, pickup_id, hospital_id, node_path, distance_m, geometry, data_label, note`
  where `node_path` is space-joined node ids, `geometry` is WKT, and `note`
  carries the mandatory wording.
- Both formats are coordinate-identical (shortest round-trip floats).

### `summary.json`

Flat object: `total_demand`, `served`, `unserved`, `vehicles_used`,
`vehicles_available`, `weighted_value`, `optimal`, `value_optimal`, `data_labels` (the
distinct `data_label` values present in the run — an aggregate has no single
label). The same dict is `run_allocation`'s `summary` return value.

## Comparison files (Chunk 7)

Written by `write_comparison(compare_scenario(scenario), out_dir)` or
`python -m vehicle_allocation <scenario_dir> <out_dir>`:

- `baseline/`, `flood/`, `flood_plain/` — the output files above for each run
  (baseline = no closures; flood_plain = flood without priority weights or the
  vulnerable bonus).
- **`comparison_by_pickup.csv`** — `pickup_id, demand_count, vulnerable_count, priority_weight, baseline_served, flood_served, flood_reason, flood_plain_served, data_label`
  (`flood_reason` is empty when the pickup is fully served; `data_label` is the demand row's).
- **`comparison.json`** — per-run numbers under `baseline` / `flood` /
  `flood_plain` (`total_demand`, `served`, `unserved`, `served_pct`,
  `vehicles_used`, `vehicles_available`, `vulnerable_served`,
  `vulnerable_total`, `unserved_by_reason`, `total_route_km`, `mean_trip_min`,
  `weighted_value`, `optimal`, `value_optimal`), plus `closed_roads`, `flood_vs_baseline`
  (differences, `newly_no_route`, `people_cut_off`,
  `baseline_served_at_cut_off`, `newly_unserved`), `priority_tradeoff`
  (weighted minus plain on the flood graph; `gaining` / `losing` pickups),
  `input_labels` (the `data_label` values present per input file, closures
  included) and `limitations`. `weighted_value` under `flood_plain` uses the
  unweighted objective, so it is not comparable with the other two runs.
- **`comparison.md`** — the same numbers as a report section.

## Wording rule (PRD §7)

Every output describing avoided roads says **"avoiding roads marked closed"** — never "safe routes".
