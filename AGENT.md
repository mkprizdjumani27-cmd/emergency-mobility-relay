# AGENT.md — read this first in every new session

Context file for AI agents working on this repo. **Goal:** don't drift — pick up exactly where the last session left off.

## What this project is

**Vehicle Allocation Module** for the Emergency Mobility Relay System (WFEO Engineering Hackathon 2027): given a flood scenario, assign available vehicles to pickup points so the most people reach a hospital, and report who can't be served and why.

**Source of truth (read in this order):**

1. `docs/PRD Vehicle Allocation Module.md` — the full requirements. This file is authoritative over anything below.
2. `docs/SCHEMAS.md` — column/ID/`data_label` contract for every input & output file (in use; outputs amended by D10).
3. `docs/DECISIONS.md` — open questions for the lead, each with a proposed default.

## Repo state

Study area: **Hyderabad, Sindh, Pakistan** (D13).

```
docs/                         PRD, SCHEMAS.md, DECISIONS.md, PROGRESS.md (plain-language status for
                              humans), team work-distribution PDFs (long = demand_points + vehicles)
pyproject.toml                networkx, pandas, ortools, pytest — uv-managed (Python 3.12)
data/toy/                     toy scenario: toy_town.graphml + 6 CSVs + README.md (controlled edge cases)
data/hyderabad/               REAL scenario folder (committed): hyderabad_drive.graphml + hospitals.csv
                              (Muhammad) + simulated vehicles.csv; README lists files still to come
scripts/pull_osm.py           build-time OSM pull tool (osmnx is not a runtime dependency)
scripts/make_simulated_vehicles.py  seeded simulated fleet → data/hyderabad/vehicles.csv
scripts/make_simulated_demand.py    seeded simulated demand for every pickup in a scenario folder
vehicle_allocation/
  allocation.py               run_allocation(scenario, config) → {assignments, routes, unserved,
                              summary}; strips closures on a copy, wires travel + solver + routes,
                              attaches the unserved reason (D9)
  compare.py                  compare_scenario(scenario, config) → baseline + flood + flood_plain
                              runs, report stats, per-pickup rows; write_comparison → the three
                              runs' files + comparison.json / comparison_by_pickup.csv / comparison.md
  __main__.py                 CLI: uv run python -m vehicle_allocation <scenario_dir> <out_dir>
  outputs.py                  write_outputs(result, out_dir) → assignments.csv, unserved.csv,
                              routes.csv (WKT), routes.geojson, summary.json; AVOID_NOTE wording rule
  routes.py                   build_routes → full trip start→pickup→hospital: node path + (lon, lat)
                              geometry (follows OSM edge curves); edge-by-edge closed-road guard
  solver.py                   solve_allocation → three-stage lexicographic CP-SAT (people served →
                              priority-weighted value → min trip time, D16), 8 workers + hints (D11)
  models.py                   dataclasses (Vehicle, Pickup, Demand, Hospital, ClosedRoad, Scenario, ...)
  loaders.py                  validating loaders → dataclasses; SchemaError on any contract breach;
                              CSVs read as text (ids verbatim); lat/lon snap ≤ 500 m; load_graph
                              normalizes OSM string-typed attributes (KNOWN_ISSUES #9)
  travel.py                   strip_closed_roads (copy; both arcs incl. parallel; validates lengths),
                              best_hospitals (Dijkstra per pickup → nearest by metres, no_route =
                              None-triple), travel_min(distance_m, speed_kmh)
tests/support.py              shared paths (TOY, REAL_GRAPH), bidir(), read_rows(), requires_real_graph
tests/conftest.py             session fixtures real_graph / real_hospitals (loaded once)
tests/test_*.py               one file per layer + test_acceptance.py (PRD §4, marker `acceptance`).
                              Real-graph tests run on the committed data/hyderabad.
```

Run: `uv sync` once, then `uv run pytest -q` (`uv run pytest -m acceptance` runs the PRD §4 suite alone).

## Chunk plan — build order & status

| # | Chunk | Status |
|---|-------|--------|
| 0 | Scaffold + spec freeze (git, pyproject, SCHEMAS.md, DECISIONS.md, entrypoint contract) | ✅ done, commit `3a03693` |
| 1 | **Toy dataset + validating loaders** — `data/toy/*` (graphml, closed_roads, pickups, demand, vehicles, hospitals, reachability) + loader that rejects bad columns and preserves `data_label`. Unblocks everything before the real graph arrives | ✅ done, commit `a45993f` |
| 2 | Travel-time + best hospital — strip closed roads, NetworkX time per pickup→hospital, nearest wins, `no_route` if unreachable | ✅ done, commit `6510814` |
| 3 | CP-SAT allocator — one trip/vehicle, capacity + remaining-demand caps, maximize weighted people served, min-time tiebreak; includes PRD §5 `priority_weight`/`vulnerable_count` (default 1.0/0 → plain version) | ✅ done, commits `02f4816` + `83b5de6` |
| 4 | Routes + output layer — node path + geometry, GeoJSON/CSV, `assignments.csv`, `unserved.csv` (3 reasons), summary | ✅ done, commit `a1cde94` |
| 5 | Acceptance test suite — every PRD §4 criterion as pytest | ✅ done, commit `706fc10` |
| 6 | Real-data integration — swap toy for `hyderabad_drive.graphml` + real files; clean call for app integrator | ⬜ |
| 7 | Baseline vs flood + report numbers — same inputs with/without closures, diff, report stats | ✅ done (built before Ch6 — the real numbers are one CLI run away once Ch6's files land) |

Dependencies: 0 → 1 → (2, 3) → 4 → 5 → (6, 7). Chunks 2 and 3 are parallelizable once 1 exists.

**The user greenlights chunks manually — do not start a chunk without being told which one.**

### Session protocol (every session, every chunk)

1. **Kickoff:** user says something like "read AGENT.md, build Chunk N" (or just "next chunk" — resolve N from the status table below).
2. **Build** the chunk with TDD; run `uv run pytest -q` often.
3. **Before calling it done:** run the `code-review` skill against the last commit, fix findings.
4. **Update this file:** flip the chunk's status in the table, append anything learned to KNOWN_ISSUES (including minor quirks — especially wrong assumptions that were proven correct or false). If user-facing status changed, refresh the built/remaining sections of `docs/PROGRESS.md` too.
5. **Commit** the chunk + this file update together, so `git log` = chunk history.

## Non-negotiables (from the PRD — these are where drift happens)

- **No transfer hubs. Direct single-leg trips only.** The teammate's hub idea was reduced to a *priority weight* (PRD §5) — nothing more.
- **One trip per vehicle** (default for D1). Multiple trips = stretch goal only.
- **`data_label` (`source_derived` | `manual` | `simulated`) must propagate from every input through to outputs** — checked in tests.
- **No closed road may ever appear in a route** — check edge-by-edge against `closed_roads.csv`.
- Every output describing avoided roads says **"avoiding roads marked closed"** — never "safe routes".
- Hospital capacity is **not modeled** (no data) — state as a limitation, don't invent it.
- Location space/access/flood-safety scoring belongs to **Zahraa's pickup-point review**, not this module.
- Inputs follow the **longer PDF version**: `demand_points.csv` + `vehicles.csv` both exist.

## Don't re-litigate

`docs/DECISIONS.md` holds every decision. All listed pending decisions (D1–D3, D7, D12, D14, D15 and the long-PDF inputs) were approved by the team on 2026-12-08; the rest were resolved earlier. Build to them, **don't re-ask**.

## Skills workflow

- Implement chunks with TDD where seams exist; run typecheck/single tests often, full suite at the end.
- After each chunk: **run the `code-review` skill** (standards vs. spec) before calling it done, then commit.

## KNOWN_ISSUES

Append-only log. **Log every problem hit during implementation** — env quirks, data mismatches, wrong assumptions, review findings — even after fixing, so the next session doesn't rediscover it.

Format: one row per issue; if unresolved, say what blocks it.

| # | Date | Chunk | Issue | Status / workaround |
|---|------|-------|-------|---------------------|
| 1 | 2026-11-26 | 0 | Git had no global `user.name`/`user.email`; commits use one-off `Uzain <uzain@local>` | Fixed — later commits carry the real identity |
| 2 | 2026-11-26 | 0 | PRD's two source PDFs disagree (short version folds demand into pickup points); PRD assumes longer version | Assumed longer version — ⬜ needs one confirmation with the lead |
| 3 | 2026-11-26 | 0 | `reachability_results.csv` format unknown (Muhammad owns it); assumed per-pair rows | Unconfirmed — allocator's own NetworkX check is authoritative anyway |
| 4 | 2026-11-26 | 1 | Review: `load_reachability` hard-requires `pickup_id,hospital_id,data_label`, but SCHEMAS allows "per-pair **or** per-pickup summary" (Muhammad's file unconfirmed) | Kept strict — file is cross-check only and a strict parse surfaces ID/column mismatches (PRD §7). Revisit in Ch6 when the real file arrives; see `load_reachability` docstring |
| 5 | 2026-11-26 | 1 | Review: `load_closed_roads` didn't validate endpoints; now requires `u`,`v` be graph nodes with an edge between them (either direction) | Fixed. Rows are **unordered** — the actual "block both directions" removal is Ch2's job, not the loader's. A closed row naming a road absent from the graph now raises `SchemaError` (intended) |
| 6 | 2026-11-26 | 1 | Nearest-node resolution is Euclidean on lon/lat degrees (no haversine/CRS) | Fine for the toy's dense grid; revisit in Ch6 if the real graph spans a wide area |
| 7 | 2026-11-26 | 1 | Review suspected `test_pickup_neither_node_nor_latlon_rejected` passed for the wrong reason (rejected as unknown-column) | Proven **false**: the node/lat-lon form check runs *before* `_check_columns`. Test now pins the branch with `match="either"` |
| 8 | 2026-11-26 | 1 | `data/toy/README.md` added to record *why* each pickup is placed where it is (which one demonstrates `no_route`, closure-sensitivity, demand-of-1, etc.) | Not an issue — kept so Chunks 2–5 don't have to reverse-engineer the toy's intent |
| 9 | 2026-11-27 | 1 | **Toy→real attribute-type trap:** OSM graphml (osmnx) round-trips *every* attribute as a string (edge `length` = `'7.2086...'`); the toy's `length` was `int`. Ch2 travel-time arithmetic would pass on the toy and crash on real data | Fixed: `load_graph` now coerces `x`,`y`,`length`,`street_count`,`oneway`,`reversed` to native types (unparseable values left alone, never crash the load). Regression-tested by `test_load_graph_normalizes_string_typed_attributes` |
| 10 | 2026-11-27 | 1 | Real data pulled **ahead of Ch6** per user (lives in Hyderabad; toy diverges "night and day" from reality): `data/musi_corridor/` = Musi river corridor bbox, 18,282 nodes / 47,066 edges (MultiDiGraph, real one-ways) + 128 hospitals (Point+Polygon → `representative_point()`). Written in lat/lon form so the loader's nearest-node resolution is exercised | Regenerate/widen: `uv run --with osmnx scripts/pull_osm.py [--bbox L B R T --out DIR --name BASE]`. **osmnx is a build-time tool only** — deliberately not a runtime dep (loaders read graphml with networkx) |
| 11 | 2026-11-27 | 1 | Real graph has **38 weakly-connected components** (largest 18,202 + tiny pockets of 2–8 nodes) because `pull_osm.py` uses `retain_all=True` (kept deliberately — real disconnected pockets aid `no_route` realism) | If the small fragments prove noisy, re-pull with `retain_all=False` (largest component only); disconnection can then come from `closed_roads` alone |
| 12 | 2026-11-27 | 2 | Ch0 `run_allocation` docstring says the caller passes the graph "closed roads already removed"; Ch2 instead strips at travel time on a copy (Ch7 needs the raw graph for both baseline AND flood runs — a pre-stripped graph can't be un-stripped) | **Resolved in Ch4** (row 26): signature is now `(scenario, config)`, raw graph in, stripping inside — wording fixed with it |
| 13 | 2026-11-27 | 2 | `MultiDiGraph.remove_edge(u, v)` deletes only ONE parallel arc — stripping must enumerate keys or a closed road stays half-open on the real OSM graph (the DiGraph toy hides this) | Fixed + regression-tested: `test_strip_multigraph_removes_every_parallel_arc` |
| 14 | 2026-11-27 | 2 | Best-hospital argmin is **speed-invariant** (time = length ÷ speed; speed uniform per vehicle ⇒ nearest-by-time == nearest-by-metres for every vehicle). Lead-confirmed in grill: travel.py stores metres, `travel_min()` converts per matched vehicle | Settled — Ch3/Ch4 must NOT re-derive this or build a (pickup × vehicle) time matrix |
| 15 | 2026-11-27 | 2 | `no_route` reaches Ch2's record only as the **None-triple** (`hospital_id`/`distance_m`/`path` all `None` — lead-approved record shape); the `reason` token belongs to Ch4's `unserved.csv` enum (`no_route`\|`insufficient_fleet`\|`capacity_exhausted`) | **Done in Ch4** — triple → `reason="no_route"` implemented in `allocation._unserved_rows`; split rule in row 27 |
| 16 | 2026-11-27 | 2 | Review: `PickupTravel` carries only the pickup's `data_label` — hospital/vehicle labels have no path to outputs yet | **Resolved in Ch4** (D4, row 29): the demand row's label rides assignments + routes + unserved |
| 17 | 2026-11-27 | 2 | Reachability cross-check landed **test-only** on the toy (lead decision 2026-11-27); runtime comparison against `reachability_results.csv` still deferred — real file format unconfirmed (see #3/#4) | Test pins baseline pairs == the toy file's 8 rows; revisit the runtime check in Ch6 |
| 18 | 2026-11-27 | 2 | Review: validating only the *stripped* graph let a bad `length` on a closed edge pass in flood mode but fail in baseline — would break Ch7's both-modes diff | Fixed: `strip_closed_roads` validates the input graph before removal; `test_bad_length_on_a_closed_edge_is_still_surfaced` pins both modes |
| 19 | 2026-11-28 | 3 | NetworkX has no `single_source_dijkstra_length` (Ch3 first draft used it) — the dict-returning API is `single_source_dijkstra_path_length` | Fixed in-session; solver does **one Dijkstra per vehicle start node**, not `path_distance` per (vehicle × pickup) pair (V runs instead of V×M on the real graph) |
| 20 | 2026-11-28 | 3 | Priority weights are scaled ×1000 to CP-SAT integers: weights **below 0.001 collapse to 1 unit** (0.0001 == 0.0009, relative priority inverted in that band) | Deliberate — `_weight_units` floors at 1 so a >0 weight can never round to "worth nothing" and starve a pickup. Revisit only if sub-0.001 weights appear |
| 21 | 2026-11-28 | 3 | `Assignment.est_travel_min` = **drive + pickup→hospital leg** (exactly the tie-break time); which legs `assignments.csv` should report is undecided — D2 says the drive counts "in the tie-break only" | **Resolved in Ch4** (row 29): `assignments.csv` reports the full trip; pinned by `test_est_travel_min_is_the_full_trip_at_the_vehicle_speed` |
| 22 | 2026-11-28 | 3 | Lead rulings this session: **vulnerable seats count double** (value = `priority_weight` per passenger + one extra per vulnerable passenger, counted first on partial service; bonus configurable, default 1.0) and **12 s total solver budget** (middle of 10–15 s; phase 1 capped at 70% so the tie-break always gets ≥30%) | Recorded as DECISIONS **D5/D6** (resolved). The *lexicographic* read of PRD's "small tie-breaker" (a weighted person always beats any time saving) is my build-to-assumption, not a lead ruling → open as **D7** |
| 23 | 2026-11-28 | 3 | The 12 s budget has **no runtime test** (a wall-clock timing test would be flaky); stage 2 failing falls back to the stage-1 solution with `optimal=False` | Accepted test gap; revisit in Ch6 if real scenarios start timing out — then add an instance-based budget test |
| 24 | 2026-11-28 | 3 | Wrong assumption (caught by my own test): flood-mode allocations would match baseline on *unaffected* pickups — freeing p2's 22 seats legitimately shifts capacity to p4/p5 | Proven false: only p1 (demand == v1's capacity) is pinned across modes; test asserts that instead of p4/p5 equality |
| 25 | 2026-11-28 | 3 | Review (both axes) on `02f4816`: duplicated bonus/value formula + solver setup → extracted `_bonus_units`/`_value_units`/`_new_solver` (one expression for modelled *and* reported value); PRD §4 capacity edge cases asserted only vacuously on the toy (p5 could pass while unserved) | Fixed in `83b5de6`; exact assertions then in `test_capacity_edge_cases_prd_section4`, now in `test_acceptance.py` (Ch5: §4.5 twin + the toy edge-case test). Also: `use_time_tiebreak` kept (Ch0's `run_allocation` config contract names a tie-breaker knob) and now covered |
| 26 | 2026-11-29 | 4 | Ch0's signature `(graph, pickups, vehicles, hospitals, config)` had **no place for `demand` or `closed_roads`** (#12) — but Ch4 must strip internally and demand drives solver + `unserved.csv`. User ruling: **pass the whole `Scenario`** | Implemented as `run_allocation(scenario, config)`; caller hands the raw graph, stripping happens inside on a copy; baseline = `replace(scenario, closed_roads=[])` (Ch7 seam). Ch0 smoke test updated; PRD §3 says "roughly", so the contract change is in-bounds |
| 27 | 2026-11-29 | 4 | The `unserved.csv` split between `insufficient_fleet` and `capacity_exhausted` was undefined. User ruling: **per-pickup** — unreachable → `no_route` (always wins), pickup received ≥1 vehicle → `capacity_exhausted`, received none → `insufficient_fleet` | Implemented in `allocation._unserved_rows`; a *global* fleet-scarcity reading was rejected (one row's reason must not depend on other pickups). Toy flood run only produces `no_route` rows — the other two are pinned on synthetic fixtures |
| 28 | 2026-11-29 | 4 | PRD §3 lists `unserved.csv` as 3 columns, but SCHEMAS conventions say `data_label` in **every** file (PRD §4: labels must reach outputs); `summary.json` format was also unspecified. User rulings: add the 4th column; emit `summary.json` | `unserved.csv` = `pickup_id,unserved_count,reason,data_label` — SCHEMAS §Outputs amended. `summary.json` carries `data_labels` (distinct labels in the run) since an aggregate has no single label |
| 29 | 2026-11-29 | 4 | User rulings: **`est_travel_min` = full trip** (drive + pickup→hospital, unchanged from the solver); routes emitted as **both** `routes.csv` (WKT geometry) and `routes.geojson`; **D4 → the demand row's label** | D4 flipped to ✅ in DECISIONS. The two route formats are written coordinate-identical (both shortest round-trip floats) so parsing one yields the other — pinned by `test_routes_csv_and_geojson_coordinates_are_identical` |
| 30 | 2026-11-29 | 4 | Review (both axes) before commit: (a) `routes.py` docstring *claimed* an edge-by-edge closed-road check that existed only in tests → implemented a real `closed_roads=` guard (SchemaError on any closed hop, either direction); (b) `_index` duplicated solver↔routes → extracted `loaders.index_by`; (c) `allocation.py` had become entrypoint + serialization → split out `outputs.py`; (d) WKT `%.6f` vs GeoJSON full precision mismatched the "same" geometry → both now round-trip-identical; (e) smoke test swallowed every exception → pinned `AttributeError`; (f) summary had no label → `data_labels` | Fixed pre-commit. **Accepted judgement calls:** test files keep their own 6-line `_bidir` helper (conftest churn not worth it); tests pin the `reason`/wording literals *instead of* importing `REASONS`/`AVOID_NOTE` (importing the impl constant would let drift pass silently); PRD-unrequested extras kept and documented (summary diagnostics, byte-determinism, mkdir, POINT fallback for one-node routes) |
| 31 | 2026-12-01 | 5 | User rulings from the pre-build grill, all now binding for the acceptance suite: (1) **black-box** — run `load_scenario → run_allocation → write_outputs` and assert on the **emitted files**; (2) criteria-specific tests **relocate** into `test_acceptance.py`, layer files keep only layer-specific tests (no criterion pinned twice *across layers*); (3) baseline-vs-flood asserts **specific expected differences**, not just "results differ"; (4) `acceptance` pytest marker registered in `pyproject.toml` (`uv run pytest -m acceptance`); (5) toy coverage **+ one real-graph smoke criterion**, skip-if-absent like the other Musi tests | Implemented: 10 tests in `tests/test_acceptance.py`. Note the suite count moved **129 → 126** — 11 scattered criterion tests were removed from the layer files and replaced by 10 dedicated ones (net −1 by design, not lost coverage: the survivors re-express every assertion at the file boundary) |
| 32 | 2026-12-01 | 5 | Review (both axes) on the uncommitted Ch5 changeset: (a) `test_outputs.py` docstring still claimed `data_label` was pinned there after the label test moved → docstring corrected; (b) fixtures returned bare tuples → `baseline[1]` was opaque → now `SimpleNamespace(.result/.out)`; (c) the same literal pinned twice *inside* acceptance (p2==22 in §4.3+§4.6, p1==40 in §4.5+§4.6, the n2-n5 raw-graph check duplicating `test_the_raw_graph_is_never_mutated`) → deduped so each number has one owning test; (d) the real-graph smoke's *flood* leg could pass vacuously if the closure zeroed the run → added non-vacuity guards (flood rows non-empty, served > 0); (e) the file-boundary enum check (`data_label in DATA_LABELS`) was dropped during the move → restored in §4.7; (f) relocation left dead code → removed `toy_baseline`/`toy_flood` fixtures, `_demand_by_id`, and the now-unused `pytest`/`replace`/`ClosedRoad` imports; (g) stray `):` typo in `test_solver.py`'s docstring | Fixed pre-commit. **Accepted judgement calls:** exact ground-truth pins (77/22/4, 61/38/3, the full unserved map) kept — ruling (3) asked for specific differences and the seeded CP-SAT run is deterministic (`optimal=True`); per-file `_rows`/helper duplication kept per row 30's precedent; §4.1/§4.4/§4.5 each have a toy test **and** a relocated synthetic exact twin — annotated in the acceptance module's criterion→test map rather than deleted |

| 33 | 2026-12-01 | review | **Wrong study area.** `pull_osm.py` pulled the Musi river in Hyderabad, **Telangana, India**; the brief (PDFs, README) is Hyderabad, **Sindh, Pakistan**. User confirmed Sindh | Fixed (D13): bbox `(68.32, 25.34, 68.42, 25.43)` → `data/hyderabad/hyderabad_drive.graphml` = 11,709 nodes / 32,687 edges, **17** weakly-connected components (largest 11,644), 59 hospitals. Toy coords shifted to ~68.36E/25.39N (same shape). Supersedes the numbers in #10/#11 |
| 34 | 2026-12-01 | review | Single-worker seeded CP-SAT stalled far from optimal on real instances: 30 pickups × 20 vehicles left a reachable vehicle idle (316 served vs 320 optimal, never proved even at 60 s); phase 2 had no hint and returned UNKNOWN at 150 × 80, silently dropping the tie-break | Fixed (D11): 8 workers, greedy phase-1 hint, phase-1 solution hints phase 2. 30×20 now proves optimal in ~1 s; 150×80 serves 1517 vs 1218. Guarded by `test_real_graph_30_pickups_20_vehicles_is_solved_to_optimality` (fails on the old solver) |
| 35 | 2026-12-01 | review | `pd.read_csv` type inference turned id `001` into `1` (breaks the same-id-everywhere rule, PRD §7) and read the string `NA` as missing | Fixed: every CSV read as text (`dtype=str, keep_default_na=False, na_values=[""]`); numbers parsed per column. Regression tests in `test_loaders.py` |
| 36 | 2026-12-01 | review | Lat/lon snapped to the nearest node with no distance limit — a swapped `lat,lon` landed silently on a corner node (extends #6) | Fixed: snap > `MAX_SNAP_M` (500 m, haversine) is a `SchemaError` |
| 37 | 2026-12-01 | review | `load_scenario` hard-required `reachability_results.csv` (cross-check only) and `closed_roads.csv`, and silently took the first of several `*.graphml` | Fixed: both CSVs optional (absent closures = baseline); more or fewer than one graphml is a `SchemaError` |
| 38 | 2026-12-01 | review | Routes drew straight chords between nodes; OSM-simplified edges carry a curved `geometry` WKT | Fixed: `build_routes` splices each edge's interior points (shortest parallel arc). Toy has no edge geometry, so toy routes are unchanged |
| 39 | 2026-12-01 | review | Cleanup: shared `tests/support.py` + `conftest.py` (reverses #30's per-file `_bidir` call; real graph now loads once); toy `n2–n5` shortened to 1000 m so the §4.2 flood detour is not a Dijkstra tie (flood v1 pinned to `n1 n4 n5 n6 n7`); dead `path_distance` removed; solver no longer re-checks value ranges the loaders own; `test_smoke` no longer pins an incidental `AttributeError`; `--strict-markers` on | Done. Test counts are no longer written in docs — run `uv run pytest` |
| 40 | 2026-12-06 | 7 | Ch7 built **before** Ch6 (user call: teammates' real pickup/demand files not in yet). `compare_scenario` runs baseline, flood and `flood_plain` (PRD §5 weights + vulnerable bonus off — D14's tradeoff) and `write_comparison` emits the report files; CLI added (`python -m vehicle_allocation`) | Toy numbers pinned in `test_compare.py` (77→61 served, p2 newly `no_route`, 30 people cut off). Dry run on the real Sindh graph with **simulated** pickups/demand/closures (25 pickups, 15 vehicles, 4,338 closed edges): 3 runs in ~10 s. Real report numbers still need Ch6's files — then rerun the CLI |
| 41 | 2026-12-06 | 7 | Counter-intuitive but correct: flood **mean trip time and total route km can drop** vs baseline, because cut-off pickups remove the long trips. Don't "fix" it; the report should read it next to people served | Noted. Also not reported: vehicles stranded by closures (a vehicle that can reach no pickup just shows as unused) — would need a solver-side count |

| 42 | 2026-12-08 | 6 | Muhammad delivered `hyderabad_drive.graphml` + `hospitals.csv`. Checked against my own pull: hospitals byte-identical; graph has the same 11,709 nodes / 32,687 edges (only the order inside some attribute lists differs) | His files are now the committed `data/hyderabad/` (was gitignored): everyone runs identical data and the real-graph tests no longer skip. Costs ~12 MB in git. Simulated fleet added (`vehicles.csv`, 20 vehicles / 420 seats, all `simulated`). Still waiting: `pickup_points.csv` (Zahraa), `demand_points.csv`, `closed_roads.csv` (Muhammad) |
| 43 | 2026-12-08 | 6 | Check run on the real graph with 12 throwaway pickups + the 20 simulated vehicles: baseline and flood hit the 12 s budget without proving optimality (419/484 served) | Not a wrong answer, but if the real scenario does the same, run the CLI with `--time-limit 60` and look into why the proof is slow at this small size |

| 44 | 2026-12-08 | 6 | Root cause of #43: **phase 1 proves the best plan in ~0.2 s; phase 2 (the travel-time tie-break) finds its best quickly but needs 12–25 s to prove it** when many plans tie on weighted people (weights 1 / 1.5 / 2). Tried and rejected, none faster: pinning with `>=`, gcd-reduced objective coefficients, `linearization_level=2`, 16 workers, coarser time scale, `symmetry_level=3` | Not a quality problem — the 12 s and 60 s plans are identical. Fixed the reporting: `SolveResult.value_optimal` / `summary.json` `value_optimal` say "people served is proven optimal" separately from `optimal` (tie-break proven too); the CLI and `comparison.md` word the two cases differently. For report runs use `--time-limit 60` to get both proofs |
| 45 | 2026-12-08 | — | Team approved all listed pending decisions in `docs/DECISIONS.md` (D1–D3, D7, D12, D14, D15, long-PDF inputs) | Statuses flipped to approved; nothing open |

| 46 | 2026-12-11 | 6 | First real run (10 pickups from Zahraa, 485 simulated people, 20 simulated vehicles / 420 seats, 1 closure): the weighted objective served **417** while the unweighted run served **420** — priority weights were costing 3 people. Lead ruling: total people served is the primary objective | Fixed (D16): stage 1 maximises people, stage 2 the weighted value among those plans, stage 3 trip time. Real run now serves 420 in every mode, all proofs done inside the default 12 s. `people_first=False` keeps the old behaviour. `value_optimal` now means "people and priority stages both proven" |
| 47 | 2026-12-11 | 6 | On the real scenario **baseline and flood are identical**: the single Link Road underpass closure is not on any route the plan drives, and no pickup is cut off | Not a bug. For the report to show flood impact, the scenario needs closures that sit on used routes or isolate a pickup — Muhammad/Ayari's call |
| 48 | 2026-12-11 | 6 | Lead reported "a remaining failing solver test"; nothing fails here on `main`. The one machine-dependent assert was `result.optimal` in the 30×20 real-graph test (tie-break proof speed varies by CPU, #44) | Now asserts `value_optimal`. If a test still fails on a teammate's machine, get the test name and output |

| 49 | 2026-12-11 | 6 | The failing test from #48 was `test_people_served_is_proven_even_when_the_tie_break_proof_runs_out_of_time`: on the lead's machine the 3 s budget ran out before a proof stage finished (420 served was still right). Reproduced here on one CPU core (`taskset -c 0`): fails about 1 run in 3 | Test issue, not a solver issue. Rewritten without a tight budget (tie-break off, 120 s cap, ends when proven) and renamed; the real-scenario acceptance test no longer asserts a proof flag. Rule: never assert `optimal` / `value_optimal` under a short time limit |

_(append new rows below; renumber)_
