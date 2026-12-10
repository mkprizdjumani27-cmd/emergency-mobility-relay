
import networkx as nx
import pandas as pd
import matplotlib.pyplot as plt

# Load Hyderabad road network
graph = nx.read_graphml(
    "data/hyderabad/hyderabad_drive.graphml"
)

# Load hospital locations
hospitals = pd.read_csv(
    "data/hyderabad/hospitals.csv"
)

# Draw road network
fig, ax = plt.subplots(figsize=(12, 10))

for u, v, data in graph.edges(data=True):
    x1 = float(graph.nodes[u]["x"])
    y1 = float(graph.nodes[u]["y"])
    x2 = float(graph.nodes[v]["x"])
    y2 = float(graph.nodes[v]["y"])

    ax.plot(
        [x1, x2],
        [y1, y2],
        color="gray",
        linewidth=0.25,
        alpha=0.5
    )

# Draw hospitals
ax.scatter(
    hospitals["lon"],
    hospitals["lat"],
    color="red",
    marker="^",
    s=25,
    label="OSM Hospitals",
    zorder=5
)

ax.set_title("Hyderabad, Sindh - Road Network and Hospitals")
ax.set_xlabel("Longitude")
ax.set_ylabel("Latitude")
ax.legend()
ax.set_aspect("equal")
ax.grid(alpha=0.2)

plt.tight_layout()
plt.savefig(
    "data/hyderabad/road_network_preview.png",
    dpi=200
)

print("Map saved successfully!")
print("Road nodes:", graph.number_of_nodes())
print("Road edges:", graph.number_of_edges())
print("Hospitals:", len(hospitals))
