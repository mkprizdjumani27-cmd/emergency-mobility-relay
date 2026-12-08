"""Write the simulated fleet for the Hyderabad, Sindh scenario.

    uv run scripts/make_simulated_vehicles.py

No real fleet data exists yet, so every row is labelled ``simulated``.
Ambulances start at hospitals; buses, vans and trucks are spread over the
road network. Seeded, so the file is reproducible. Replace the output with
real fleet data (same columns) when the team has it.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

import networkx as nx

from vehicle_allocation import load_graph, load_hospitals

SCENARIO = Path(__file__).resolve().parents[1] / "data" / "hyderabad"
# (type, count, capacity, speed_kmh)
FLEET = (("bus", 6, 40, 30.0), ("van", 6, 12, 40.0), ("truck", 4, 25, 25.0))
AMBULANCES = 4


def main() -> None:
    graph = load_graph(SCENARIO / "hyderabad_drive.graphml")
    hospitals = load_hospitals(SCENARIO / "hospitals.csv", graph)
    rnd = random.Random(2027)
    core = sorted(max(nx.strongly_connected_components(graph), key=len))

    rows = [
        (f"amb_{i:02d}", "ambulance", 2, f"{h.lat},{h.lon}", 50.0)
        for i, h in enumerate(
            rnd.sample(sorted(hospitals, key=lambda h: h.hospital_id), AMBULANCES), 1
        )
    ]
    for kind, count, capacity, speed in FLEET:
        for i, node in enumerate(rnd.sample(core, count), 1):
            data = graph.nodes[node]
            rows.append((f"{kind}_{i:02d}", kind, capacity, f"{data['y']:.6f},{data['x']:.6f}", speed))

    with (SCENARIO / "vehicles.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["vehicle_id", "type", "capacity", "start_node_or_lat_lon", "speed_kmh", "data_label"]
        )
        writer.writerows([*row, "simulated"] for row in rows)
    print(f"{len(rows)} vehicles, {sum(r[2] for r in rows)} seats -> {SCENARIO / 'vehicles.csv'}")


if __name__ == "__main__":
    main()
