# DECISIONS

From PRD §2. All listed pending decisions (D1–D3, D7, D12, D14, D15 and the long-PDF inputs) were approved by the team on 2026-12-08; none are open.

| # | Decision | Proposed default (building to this unless told otherwise) | Status |
|---|---|---|---|
| D1 | One trip per vehicle, or multiple? | **One trip per vehicle** — simplest, matches "single-leg trips, no transfer hubs". Multiple trips = stretch goal. | ✅ approved 2026-12-08 |
| D2 | Does the vehicle's drive from its start point to the pickup count? | **Count it in the time tie-breaker only** — not in feasibility or the objective's main term. | ✅ approved 2026-12-08 |
| D3 | Hospital capacity modeling? | **Not modeled** (no data) — stated as a limitation in the report. | ✅ approved 2026-12-08 |
| D7 | Tie-break: strictly lexicographic (never trade a weighted person for time) or blended small ε into the objective? | **Lexicographic** — PRD §2.2 calls it a "tie-breaker"; a blend could sacrifice a person for minutes. | ✅ approved 2026-12-08 |
| D12 | PRD §1 lists `reachability_results.csv` as an input. Use it at runtime? | **Cross-check only** — the allocator's own NetworkX reachability is authoritative; the file is optional in `load_scenario` and compared in tests. Muhammad's format is still unconfirmed (KNOWN_ISSUES #3/#4). | ✅ approved 2026-12-08 |
| D14 | PRD §5: "show that tradeoff in the results" (weighted vs plain). Where? | **In the Ch7 comparison**: `compare_scenario` adds a `flood_plain` run (`use_priority_weight=False, use_vulnerable_bonus=False`) and reports people served, vulnerable served, and which pickups gain or lose. `run_allocation` itself is unchanged. | ✅ approved 2026-12-08 |
| D15 | A pickup no vehicle can physically reach (vehicles all in other road components) — which `unserved.csv` reason? | **`insufficient_fleet`** under D9's rule (it received no vehicle). Accurate enough for the flood report; a fourth reason would change the PRD §2.4 enum. | ✅ approved 2026-12-08 |

## Scope guardrails (settled in the PRD, no need to re-ask)

- No transfer hubs; direct single-leg trips only (PRD note 2).
- Teammate's hub idea reduced to: priority weight for isolated/urgent zones and vulnerable passengers (PRD §5). Location space/access/flood-safety scoring belongs to Zahraa's pickup-point review.
- Inputs assume the **longer** PDF version (`demand_points.csv` + `vehicles.csv`). ✅ approved 2026-12-08.
- PRD §2.1 "nearest hospital by time" is computed in metres: speed is uniform per vehicle, so the nearest by metres is the nearest by time for every vehicle (KNOWN_ISSUES #14).

## Resolved

| # | Decision | Answer | Status |
|---|---|---|---|
| D5 | PRD §5 objective formula — how do `priority_weight` **and** `vulnerable_count` enter "weighted people served"? (asked 2026-11-27) | **Vulnerable seats count double**: value = `priority_weight` per passenger + one extra `priority_weight` per *vulnerable* passenger, counted first when a pickup is only partially served; bonus configurable, default 1.0 → a vulnerable passenger counts 2× at their pickup's weight | ✅ answered 2026-11-27 |
| D6 | Solver guarantee — prove optimality or cap the time? (asked 2026-11-27) | **12 s total budget** (middle of the proposed 10–15 s), best-found solution acceptable; `optimal=False` flags an unfinished proof. Phase 1 capped at 70% so the time tie-break always gets ≥30% | ✅ answered 2026-11-27 |
| D4 | Which input's `data_label` goes on `assignments.csv`? (asked again at Ch4 — Ch2's records carry only the pickup's label) | **The demand row's label** — the carried passengers are the row's subject; applied to `assignments`, `routes` and `unserved` rows alike. Hospital/vehicle provenance has no column (would need a schema widening) | ✅ answered 2026-11-28 |
| D8 | Ch4: entrypoint shape — how do `demand` + `closed_roads` reach `run_allocation`? (asked 2026-11-28) | **Pass the `Scenario` object**: `run_allocation(scenario, config)`; raw graph in, closures stripped inside on a copy. Baseline run = `replace(scenario, closed_roads=[])` | ✅ answered 2026-11-28 |
| D9 | Ch4: the `insufficient_fleet` vs `capacity_exhausted` split (asked 2026-11-28) | **Per-pickup**: unreachable → `no_route` (always wins); received ≥1 vehicle → `capacity_exhausted`; received none → `insufficient_fleet`. A global fleet-scarcity test was rejected — a row's reason must not depend on other pickups | ✅ answered 2026-11-28 |
| D10 | Ch4: output format details (asked 2026-11-28) | Routes as **both** `routes.geojson` (map) and `routes.csv` (WKT); `unserved.csv` **+ `data_label`** column (SCHEMAS conventions beat PRD §3's 3-column list); summary also written as `summary.json`; `est_travel_min` = full trip (drive + pickup→hospital) | ✅ answered 2026-11-28 |
| D16 | What comes first: total people served, or weighted (priority) people served? (lead, 2026-12-11, after the first real run served 417 weighted vs 420 unweighted) | **Total people served comes first.** The solver is lexicographic in three stages: (1) most people served, (2) among those plans, the highest priority-weighted value (weights + vulnerable bonus, D5), (3) among those, the shortest total trip time (D2, D7). Priority decides *who* gets seats, never how many are used. This narrows PRD §2.2's "weighted by priority". `SolverConfig(people_first=False)` restores the old weighted-first behaviour | ✅ answered 2026-12-11 |
| D11 | Solver search: reproducible single worker, or better plans? (whole-repo review 2026-12-01) | **8 workers + hints** (greedy warm start for phase 1, phase-1 solution for phase 2). Single-worker search left reachable vehicles idle on real-sized instances. Proven-optimal objective values are stable; which equal-valued plan is returned, and any `optimal=False` run, may vary between runs | ✅ answered 2026-12-01 |
| D13 | Study area (whole-repo review 2026-12-01) | **Hyderabad, Sindh, Pakistan** — not Hyderabad, Telangana (the first OSM pull used the Musi river by mistake) | ✅ answered 2026-12-01 |
