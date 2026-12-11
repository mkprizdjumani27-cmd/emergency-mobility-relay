# Progress — Vehicle Allocation Module

**Snapshot: 2026-12-11.** Plain-language status for the team. Agent-facing
detail (chunk plan, known issues) lives in `AGENT.md`; decisions live in
`docs/DECISIONS.md`.

**TL;DR:** Every core step is built and tested: input loading, hospital
selection, the vehicle-assignment optimizer, routes, output files, the
one-call entrypoint and the PRD §4 acceptance suite. One call produces
`assignments.csv`, `unserved.csv` (with reasons), `routes.geojson` +
`routes.csv` and `summary.json`, and one command produces the
baseline-vs-flood comparison report. What remains is running it on the
team's real pickup and demand files.

## The task

Given a flood scenario for Hyderabad, Sindh, assign the available vehicles
to pickup points so the most people reach a hospital, and report who cannot
be served and why (PRD §2):

1. Per pickup, find the nearest reachable hospital; none reachable → `no_route`.
2. Assign vehicles with an optimizer: one trip per vehicle, within capacity
   and remaining demand. It first maximizes people served, then gives the
   seats to higher-priority pickups and vulnerable passengers, then picks the
   shortest total travel time (D16).
3. Route each assignment as a node path plus map geometry.
4. Report unserved demand per pickup with a reason: `no_route`,
   `insufficient_fleet` or `capacity_exhausted`.
5. Expose it all as one call, plus CSV/GeoJSON outputs and a summary.
6. Prove it with acceptance tests, run it on real Hyderabad data, and produce
   baseline-vs-flood numbers for the report.

## Status

| Area | State |
|---|---|
| Input contracts, validation, loading | **Done** — ids kept verbatim, lat/lon snapped to the road graph (≤ 500 m) |
| Flood / baseline graph handling | **Done** — closures removed on a copy, both directions |
| Travel time + best hospital | **Done** |
| Vehicle assignment optimizer | **Done** — proven optimal on a 30-pickup × 20-vehicle real-graph test |
| Routes + map geometry | **Done** — follows real street curves on OSM data |
| Output files | **Done** |
| One-call entrypoint | **Done** — `run_allocation(scenario, config)` + `write_outputs` |
| Acceptance tests (PRD §4) | **Done** — `uv run pytest -m acceptance` |
| Real Hyderabad, Sindh road graph + hospitals | **Done** — Muhammad's files in `data/hyderabad/` (11,709 nodes, 59 hospitals) |
| Fleet | Simulated for now — 20 vehicles, 420 seats, labelled `simulated` |
| Full real-data run | **Done** — 10 pickups, 485 simulated people, 420 simulated seats: 420 served in baseline and flood, checked by an acceptance test |
| Baseline-vs-flood comparison + report | **Done** — `uv run python -m vehicle_allocation <scenario_dir> <out_dir>` writes both runs, a per-pickup table and `comparison.md`; includes the priority tradeoff (D14) |
| Real report numbers | Run works; baseline and flood are identical because the one closure is on no used route (see below) |

## Waiting on others

- **More closures for the flood scenario.** The single Link Road underpass
  closure changes nothing: no route uses it and no pickup is cut off, so the
  flood run equals the baseline. Closures on used routes, or ones that
  isolate a pickup, are needed for the report to show flood impact.
- **Real demand and fleet figures**, if any exist. Both are simulated today.
- **`reachability_results.csv`** — optional cross-check (D12).

## Decisions

None open. All listed pending decisions were approved by the team on 2026-12-08 (`docs/DECISIONS.md`):
D1 (one trip per vehicle), D2 (drive-to-pickup in tie-break only), D3 (no
hospital capacity), D7 (lexicographic tie-break), D12 (reachability file is a
cross-check), D14 (weighted-vs-plain tradeoff shown in the report), D15
(pickups no vehicle can reach count as `insufficient_fleet`). D16 (people
served comes before priority weights) was added by the lead on 2026-12-11.
