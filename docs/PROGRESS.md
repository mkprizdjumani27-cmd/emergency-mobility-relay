# Progress — Vehicle Allocation Module

**Snapshot: 2026-12-01.** What the module must deliver (per the PRD), what is
built and verified today, what is missing, and how much is left.

**TL;DR:** Every core-logic step is built — input handling, hospital
selection, the vehicle-assignment optimizer, route generation, the output
files, and the one-call entrypoint — and as of today the **PRD §4 acceptance
suite** is in place: every acceptance criterion now has a dedicated
black-box test that runs the full pipeline and asserts on the emitted files.
Running one call produces `assignments.csv`, `unserved.csv` (with reasons),
`routes.geojson` + `routes.csv`, and `summary.json`. What remains is the
full real-data run and the baseline-vs-flood report — roughly **a quarter
left**.

---

## The task

Given a flood scenario for central Hyderabad, assign the available vehicles
to pickup points so the most people reach a hospital, and report who cannot
be served and why. Concretely, the module must:

1. For each pickup, compute travel time to every reachable hospital and pick
   the nearest; a pickup with no reachable hospital is marked `no_route`.
2. Assign vehicles to pickups with an optimizer: one trip per vehicle,
   never exceeding capacity or remaining demand, maximizing people served
   (weighted by priority and vulnerable-passenger counts), with travel time
   as a tie-break.
3. Generate the route for each assignment as a node path plus geometry for
   the map.
4. Report unserved demand per pickup with a reason: `no_route`,
   `insufficient_fleet`, or `capacity_exhausted`.
5. Expose everything as **one call** for the app integrator, plus
   CSV/GeoJSON outputs and a summary.
6. Prove it with acceptance tests, run it on the real Hyderabad data, and
   produce baseline-vs-flood comparison numbers for the report.

---

## Built and working (126 automated tests passing)

### Input pipeline — complete

- Reads every input file the PRD specifies: the scenario GraphML,
  `closed_roads.csv`, `pickup_points.csv`, `demand_points.csv`,
  `vehicles.csv`, `hospitals.csv`, `reachability_results.csv` — plus a
  single call that loads a whole scenario directory at once.
- Validates each file against the agreed schema and fails with a precise
  error (file, row, column) on: missing or unknown columns, invalid
  `data_label` values, out-of-range numbers (capacity ≥ 1, speed > 0,
  demand ≥ 0, priority weight > 0), duplicate IDs, node IDs that don't exist
  in the graph, and broken references between files (demand → pickup,
  reachability → pickup/hospital).
- Accepts locations either as graph node IDs or as `lat,lon` coordinates,
  which are resolved to the nearest graph node; the resolution is kept so it
  can be audited.
- Carries `data_label` (`source_derived` / `manual` / `simulated`) on every
  loaded record, so provenance survives through to the outputs.
- Handles the real-OSM quirk where every graph attribute arrives as a
  string (lengths, coordinates, flags) by converting them to native types on
  load — without this, travel time would work on the toy and crash on real
  data.

### Flood-scenario graph handling — complete

- Closed roads are stripped from a **working copy** of the graph, in both
  directions, including all parallel segments of the same road; the
  original graph is never modified.
- The same raw graph serves both modes: **baseline** (closures ignored) and
  **flood** (closures applied) — which is what the baseline-vs-flood
   comparison will need later.
- Graph data problems (missing, negative, or non-numeric road lengths) are
  reported against the offending road, and both modes report them
  identically, so neither mode can pass while the other fails.

### Travel time and best-hospital selection — complete (core-logic step 1)

- For every pickup: shortest-path distance to **every** reachable hospital
  on the scenario graph, with the nearest chosen. Travel time is
  distance ÷ vehicle speed; because each vehicle's speed is uniform across
  the network, "nearest by time" is the same as "nearest by distance" for
  every vehicle — so the choice is made once per pickup and reused.
- The result per pickup carries: chosen hospital, distance, full node path,
  the distances of *all* reachable hospitals, and the pickup's `data_label`.
- A pickup cut off from every hospital (an island, or a dead-end severed by
  a closure) is marked `no_route` and can never be assigned.
- Travel time in minutes is derivable on demand for any vehicle speed
  (this is what the eventual `est_travel_min` output column will use).
- Also provides generic origin→destination distance for
  vehicle-start→pickup legs — the optimizer needs it for its time
  tie-break.
- Proven on the toy town **and** end-to-end on the real
  18,282-node / 47,066-edge Musi-corridor drive graph with its 128
  hospitals and 38 disconnected pockets.

### Vehicle assignment optimizer — complete (core-logic step 2)

- An OR-Tools CP-SAT model where each vehicle makes **at most one trip** to
  one pickup, passengers never exceed `min(vehicle capacity, remaining
  demand)`, and every assigned vehicle carries at least one person.
- **Weighted people served:** each pickup's passengers count by its
  `priority_weight`, and **vulnerable passengers count double** at their
  pickup's weight — counted first when a pickup is only partially served
  (lead decision, 2026-11-27). Demand rows without the optional columns
  give the plain people-count version automatically.
- **Travel time only ever breaks ties**, never feasibility or the main
  objective: a second solve pins the stage-1 optimum and minimises total
  trip time (vehicle-start → pickup → hospital, at that vehicle's speed).
  One extra weighted person always beats any time saving.
- A pickup with no reachable hospital never enters the model — it can only
  appear as unserved — and a vehicle that cannot physically reach a pickup
  (the real graph has 38 disconnected pockets) is never assigned to it.
- Deterministic: the same inputs solve to the same result (seeded
  single-worker solver, sorted outputs). A 12 s total budget (lead
  decision) is split so the time tie-break always gets at least 30% of
  it; `optimal=False` flags any run where the optimality proof was cut
  short.
- Proven on the toy (insufficient fleet, exact capacity fills, demand of 1,
  baseline-vs-flood differences, label propagation) and end-to-end on the
  real 18,282-node Musi-corridor graph.

### Route generation — complete (core-logic step 3)

- One route per assignment: the **full trip** vehicle start → pickup →
  hospital, as a node path (the pickup joins the two legs exactly once) plus
  geometry — one `[lon, lat]` pair per node, taken straight from the graph's
  `x`/`y`, so the map draws exactly the nodes the path visits.
- Distances are recomputed from the emitted path, so path, geometry and
  distance always describe the same walk (asserted equal to the assignment's
  two legs).
- A built-in edge-by-edge check against `closed_roads.csv` means a route can
  never be written over a closed road even if someone passes the wrong
  graph — the raw-graph caller gets a precise error instead.
- Proven on the toy (including the detour forced by the closed `n2–n5`
  underpass) and resistant to the real OSM MultiDiGraph's parallel arcs.

### Output files — complete (PRD §3)

- **`assignments.csv`** — the PRD's exact seven columns; `est_travel_min`
  reports the full trip (drive + pickup→hospital) at the vehicle's speed.
- **`unserved.csv`** — `pickup_id, unserved_count, reason, data_label`. The
  solver reports counts; this layer attaches the reason: `no_route`
  (unreachable — always wins), `capacity_exhausted` (the pickup got at
  least one vehicle), or `insufficient_fleet` (it got none).
- **Routes twice** — `routes.geojson` (map-ready FeatureCollection) *and*
  `routes.csv` (WKT geometry + node path), written coordinate-identically.
- **`summary.json`** — total demand, served, unserved, vehicles used, plus
  the weighted value, the optimality flag and the labels present.
- `data_label` survives from every input into every row-level output;
  every road-avoidance description says **"avoiding roads marked closed"**
  (never "safe routes"), and files are byte-identical across reruns.

### One-call entrypoint — complete

- `run_allocation(scenario, config)` takes the loaded scenario (raw graph
  included) and returns `{assignments, routes, unserved, summary}` in one
  call — closures are stripped internally on a working copy, so the same
  object serves both the baseline and flood runs (what the Days 9–10
  comparison will need).
- `write_outputs(result, out_dir)` turns that dict into the five files
  above; computation stays pure, file IO is its own layer.

### Acceptance test suite — complete (PRD §4)

- **Every PRD §4 criterion has a dedicated test** in one place,
  `tests/test_acceptance.py`, each running the public pipeline
  (`load_scenario` → `run_allocation` → `write_outputs`) and asserting on
  the **emitted files** — the exact surface the app integrator consumes:
  - §4.1 capacity: no vehicle ever carries more than its capacity (checked
    against the *input* `vehicles.csv`, so a wrong capacity column can't
    self-certify), one trip per vehicle, no pickup served beyond its demand;
    plus an exact synthetic fleet-shortfall case;
  - §4.2 closed roads: every emitted route checked **edge by edge against
    `closed_roads.csv`** — and non-vacuously: the baseline run provably
    drives closed roads, the flood run never does;
  - §4.3 `no_route`: the island (`p3`) and the closure-severed pickup (`p2`)
    appear in `unserved.csv` with reason `no_route` and are never assigned;
  - §4.4 insufficient fleet: leftover demand beyond fleet capacity shows as
    unserved, with the exact per-pickup reason split;
  - §4.5 capacity edge cases: demand exactly equal to capacity, demand of 1,
    and a vehicle larger than demand — asserted exactly, on the toy and on a
    synthetic town;
  - §4.6 baseline vs flood: specific expected differences (served 77→61,
    vehicles 4→3, `p2` served→`no_route`, `p5` unserved→served), not just
    "results differ";
  - §4.7 labels: every row of every output file carries its demand row's
    `data_label` (not the vehicle's), with both modes covered.
- Plus one **real-graph end-to-end smoke criterion** on the Musi-corridor
  data (skips when that gitignored data is absent).
- Runnable in isolation: `uv run pytest -m acceptance` (marker registered in
  `pyproject.toml`).
- The criterion assertions that previously lived scattered in the layer test
  files were **moved here, not duplicated** — the layer files now keep only
  layer-specific behaviour (solver semantics, reason-assembly edge cases,
  exact file headers, wording rules).

### Test and data foundation — complete

- **Toy dataset:** an 11-node town with deliberately placed edge cases —
  an island pickup (always `no_route`), a closure-sensitive dead-end, demand
  exactly equal to a vehicle's capacity, a demand of 1, a vehicle given as
  `lat,lon`, and a total fleet smaller than total demand (insufficient
  fleet). A README records which case each fixture demonstrates.
- **Real data, pulled ahead of need:** the Musi river corridor drive graph
  (real one-ways) and 128 hospitals, pulled from OpenStreetMap.
- **126 automated tests** covering: schema validation, label propagation,
  closed-road removal (both directions, multigraph-safe), exact travel
  distances, `no_route` marking, baseline-vs-flood difference, a cross-check
  of computed reachability against the known-good reachability file, the
  optimizer's capacity / one-trip-per-vehicle / weighted-objective
  semantics, route paths + geometry + the closed-road guard, the reason
  enum, the exact output-file headers and wording rules, the dedicated
  PRD §4 acceptance suite (10 tests), and the real-graph end-to-end runs
  (travel, solver, and full pipeline).

---

## Not built yet

- **Full real-data run.** The travel, solver and route/output stages run on
  the toy, and the acceptance suite exercises the full pipeline on the real
  graph with synthetic pickup/demand/vehicle records; a complete scenario run
  on the real graph still needs the real pickup/demand/vehicle files (see
  "Waiting on others").
- **Baseline-vs-flood comparison and report numbers** — the entrypoint now
  supports both modes from one raw scenario (the acceptance suite asserts the
  toy diff); the report statistics are scheduled last (Days 9–10).

---

## How much remains

| Area | State |
|---|---|
| Input contracts, validation, loading | **Done** |
| Flood / baseline scenario graph handling | **Done** |
| Travel time + best-hospital selection | **Done** |
| Vehicle assignment optimizer | **Done** (was the largest and hardest piece) |
| Route generation + map geometry | **Done** |
| Output files (assignments / unserved / routes / summary) | **Done** |
| One-call entrypoint for the app | **Done** — `run_allocation(scenario, config)` + `write_outputs` |
| Acceptance tests (PRD §4) | **Done** — one dedicated black-box test per criterion, asserting on the emitted files (`tests/test_acceptance.py`, runnable via `pytest -m acceptance`) |
| Full real-data run | Travel + solver stages proven; full run waiting on teammate files |
| Baseline-vs-flood report numbers | **Not started** (scheduled last; entrypoint already supports both modes) |

**Estimate:** by feature area, everything that produces numbers — inputs,
scenario handling, travel, optimization, routes, outputs, the entrypoint **and
the acceptance suite** — is complete. What remains is verification on real
data and reporting: the real-data run and the comparison report. Roughly **a
quarter of the module left.**

In PRD-schedule terms: the spec, contracts, and toy-data phase (days 1–4) is
finished, all four core-logic steps (travel, assignment, routes, reporting)
are done, and the day-7 acceptance milestone is met. What remains is days
8–10 — the integration run and the baseline-vs-flood comparison.

---

## Waiting on others (not blocking development — the toy scenario covers everything until these arrive)

- **`pickup_points.csv`** for the real scenario — Zahraa's pickup-point
  review.
- **Real `demand_points.csv`** — people to move per pickup for the Musi
  corridor.
- **`reachability_results.csv`** — Muhammad's file; format still
  unconfirmed. The module's own reachability check is authoritative and his
  file is only a cross-check, so this never blocks.
- **Scenario graph** — already in hand (Musi corridor pulled from OSM).

## Open decisions (proposed defaults are active — none of these block work)

| # | Question | Default in use |
|---|---|---|
| D1 | One trip per vehicle, or multiple? | One trip (single-leg, no hubs) |
| D2 | Does the drive from a vehicle's start to its pickup count? | Time tie-break only |
| D3 | Hospital capacity? | Not modeled — stated as a limitation in the report |
| D7 | Tie-break: lexicographic (never trade a weighted person for time) or blended ε? | Lexicographic — my reading of "tie-breaker", not yet a lead ruling |
| — | Short vs. long team-distribution PDF (whether `demand_points.csv` + `vehicles.csv` both exist) | Long version |
| D5, D6 | *Resolved 2026-11-27:* §5 objective formula (vulnerable seats count double) · solver time budget (12 s total, best-found OK) | Answered — see DECISIONS.md "Resolved" |
| D4, D8–D10 | *Resolved 2026-11-28:* `data_label` on outputs = the demand row's label · entrypoint takes the `Scenario` (raw graph, strip inside) · unserved reason split per-pickup · route formats (GeoJSON + CSV), `unserved.csv` + `data_label` column, `summary.json`, `est_travel_min` = full trip | Answered — see DECISIONS.md "Resolved" |

---

## Code map

| Path | Role |
|---|---|
| `vehicle_allocation/models.py` | Typed records for every input row (each carrying `data_label`) |
| `vehicle_allocation/loaders.py` | Validating loaders + the one-call scenario loader + `index_by` |
| `vehicle_allocation/travel.py` | Closed-road stripping, travel time, best-hospital selection |
| `vehicle_allocation/solver.py` | CP-SAT allocator — assignments + unserved counts + totals (Chunk 3) |
| `vehicle_allocation/routes.py` | Route paths + geometry per assignment (Chunk 4) |
| `vehicle_allocation/allocation.py` | One-call entrypoint: strip → travel → solve → routes → reason + summary (Chunk 4) |
| `vehicle_allocation/outputs.py` | `write_outputs` — the five output files (Chunk 4) |
| `data/toy/` | Toy-town scenario with the edge cases listed above |
| `data/musi_corridor/` | Real Hyderabad Musi-corridor graph + 128 hospitals |
| `tests/` | 126 tests: smoke, loaders, travel, solver, routes, allocation, outputs, the PRD §4 acceptance suite (`test_acceptance.py`, `pytest -m acceptance`), real-graph end-to-end |
