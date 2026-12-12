# Baseline vs flood — vehicle allocation

Same pickups, demand, vehicles and hospitals; the flood run removes 1 closed road(s). Routes are computed avoiding roads marked closed.

| Measure | Baseline | Flood | Change |
|---|---|---|---|
| Total demand | 485 | 485 | 0 |
| People served | 420 | 420 | 0 |
| Share served (%) | 86.6 | 86.6 | 0 |
| People unserved | 65 | 65 | 0 |
| Vulnerable people served | 13 | 13 | 0 |
| Vehicles used | 20 | 20 | 0 |
| Total route length (km) | 67.2 | 67.2 | 0 |
| Mean trip time (min) | 6.3 | 6.3 | 0 |

## Why people are unserved

| Reason | Baseline | Flood |
|---|---|---|
| `capacity_exhausted` | 65 | 65 |
| `insufficient_fleet` | 0 | 0 |
| `no_route` | 0 | 0 |

## Pickups cut off by the closures

No pickup loses its last route to a hospital.

## Per pickup

| Pickup | Demand | Baseline served | Flood served | Flood reason | Label |
|---|---|---|---|---|---|
| S-001 | 64 | 64 | 64 | — | simulated |
| S-004 | 35 | 29 | 29 | capacity_exhausted | simulated |
| S-005 | 32 | 29 | 29 | capacity_exhausted | simulated |
| S-006 | 44 | 40 | 40 | capacity_exhausted | simulated |
| S-011 | 50 | 40 | 40 | capacity_exhausted | simulated |
| S-014 | 71 | 52 | 52 | capacity_exhausted | simulated |
| S-015 | 67 | 65 | 65 | capacity_exhausted | simulated |
| S-018 | 56 | 52 | 52 | capacity_exhausted | simulated |
| S-019 | 33 | 24 | 24 | capacity_exhausted | simulated |
| S-024 | 33 | 25 | 25 | capacity_exhausted | simulated |

## Priority tradeoff (flood run, weighted vs unweighted)

With priority weights and the vulnerable bonus, the flood run serves 420 people (13 vulnerable); without them it serves 420 (13 vulnerable).

- Pickups that gain from prioritising: S-004, S-005
- Pickups left with fewer seats: S-014, S-019

## Data and limitations

- Input data labels: pickups = source_derived; demand = simulated; vehicles = simulated; hospitals = source_derived; closed roads = manual.
- People served is proven optimal in every run: no plan serves more people, and among those plans none has a higher priority value.
- Hospital capacity is not modelled (no data): every hospital is assumed able to receive.
- Each vehicle makes one direct trip to one pickup; no transfer hubs, no repeat trips.
- Routes are computed avoiding roads marked closed; this is not a statement about road conditions elsewhere.
- Travel time assumes one constant speed per vehicle; congestion and water depth are not modelled.
- Vulnerable passengers are assumed to board first at each pickup, so 'vulnerable served' is an upper bound.
- `insufficient_fleet` also covers pickups that no vehicle can reach once roads are closed.
