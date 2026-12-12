# Baseline vs flood — vehicle allocation

Same pickups, demand, vehicles and hospitals; the flood run removes 2 closed road(s). Routes are computed avoiding roads marked closed.

| Measure | Baseline | Flood | Change |
|---|---|---|---|
| Total demand | 99 | 99 | 0 |
| People served | 77 | 61 | -16 |
| Share served (%) | 77.8 | 61.6 | -16.2 |
| People unserved | 22 | 38 | +16 |
| Vulnerable people served | 5 | 6 | +1 |
| Vehicles used | 4 | 3 | -1 |
| Total route length (km) | 17.8 | 9.2 | -8.6 |
| Mean trip time (min) | 7.9 | 6.5 | -1.4 |

## Why people are unserved

| Reason | Baseline | Flood |
|---|---|---|
| `capacity_exhausted` | 13 | 0 |
| `insufficient_fleet` | 1 | 0 |
| `no_route` | 8 | 38 |

## Pickups cut off by the closures

1 pickup(s) lose every route to a hospital (`no_route`): p2. 30 people are waiting there; 22 of them were served in the baseline.

## Per pickup

| Pickup | Demand | Baseline served | Flood served | Flood reason | Label |
|---|---|---|---|---|---|
| p1 | 40 | 40 | 40 | — | simulated |
| p2 | 30 | 22 | 0 | no_route | simulated |
| p3 | 8 | 0 | 0 | no_route | simulated |
| p4 | 20 | 15 | 20 | — | manual |
| p5 | 1 | 0 | 1 | — | manual |

## Priority tradeoff (flood run, weighted vs unweighted)

Priority weights do not change who is served in this scenario.

## Data and limitations

- Input data labels: pickups = simulated; demand = manual, simulated; vehicles = manual, simulated; hospitals = source_derived; closed roads = manual.
- People served is proven optimal in every run: no plan serves more people, and among those plans none has a higher priority value.
- Hospital capacity is not modelled (no data): every hospital is assumed able to receive.
- Each vehicle makes one direct trip to one pickup; no transfer hubs, no repeat trips.
- Routes are computed avoiding roads marked closed; this is not a statement about road conditions elsewhere.
- Travel time assumes one constant speed per vehicle; congestion and water depth are not modelled.
- Vulnerable passengers are assumed to board first at each pickup, so 'vulnerable served' is an upper bound.
- `insufficient_fleet` also covers pickups that no vehicle can reach once roads are closed.
