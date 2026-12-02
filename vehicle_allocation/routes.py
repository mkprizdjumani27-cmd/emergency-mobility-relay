"""Route generation (PRD §2.3): node path + geometry per assignment.

Implements "generate the route for each assignment as the node path plus
geometry for the map" — one :class:`Route` per solver assignment, the **full
trip** vehicle start → pickup → hospital (D2's two legs joined at the
pickup, which appears exactly once: shortest paths never revisit a node).

Design notes:

* **The graph is the stripped scenario graph** — the same one the solver and
  ``best_hospitals`` ran on. Because every arc on it had closed roads removed
  (``strip_closed_roads``), a route built here structurally cannot contain a
  closed road; ``build_routes`` re-checks each hop anyway so a caller who
  passes the raw graph fails loudly instead of emitting a "safe"-looking
  route (PRD §4 / §7).
* **Geometry** is ``(lon, lat)`` pairs (GeoJSON order) from each path
  node's ``x`` / ``y``. Where an edge carries an OSM ``geometry`` WKT
  LineString (osmnx writes one for every simplified, curved street), its
  interior points are spliced in between the two nodes, so the map follows
  the road instead of a straight chord. Nodes without usable coordinates are
  a :class:`SchemaError`, not a silent gap.
* **Distance is recomputed from the emitted path** (sum of edge ``length``s,
  minimum over parallel arcs — the same weight semantics NetworkX used) so
  ``node_path``, ``geometry`` and ``distance_m`` always describe the *same*
  walk; a test pins it equal to the assignment's drive + hospital legs.
* **Determinism:** routes follow assignment order (already sorted by
  ``vehicle_id`` by the solver); shortest-path ties resolve the way
  NetworkX's Dijkstra does, deterministically for a fixed graph.
* ``data_label`` follows the same rule as ``assignments.csv`` (D4: the
  demand row's label — the route exists because of those passengers).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

import networkx as nx

from vehicle_allocation.loaders import SchemaError, index_by
from vehicle_allocation.models import ClosedRoad, DataLabel, Vehicle
from vehicle_allocation.solver import Assignment
from vehicle_allocation.travel import PickupTravel

__all__ = ["Route", "build_routes"]


@dataclass(frozen=True)
class Route:
    """One vehicle's full trip — row of ``routes.csv`` / Feature of
    ``routes.geojson``.

    ``node_path`` runs start → pickup → hospital; ``geometry`` holds the
    ``(lon, lat)`` line through those nodes, plus any curve points the
    graph's edge geometry adds between them.
    """

    vehicle_id: str
    pickup_id: str
    hospital_id: str
    node_path: tuple[str, ...]
    geometry: tuple[tuple[float, float], ...]
    distance_m: float
    data_label: DataLabel


def _coords(graph: nx.Graph, node: str) -> tuple[float, float]:
    """Node ``(lon, lat)`` from its ``x``/``y`` attributes, or raise."""
    data = graph.nodes[node]
    for key in ("x", "y"):
        val = data.get(key)
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            raise SchemaError(
                f"route: node {node!r} has no usable {key!r} coordinate "
                f"(got {val!r}); geometry needs numeric x/y on every path node"
            )
    return (float(data["x"]), float(data["y"]))


def _edge_data(graph: nx.Graph, u: str, v: str) -> dict:
    """Attributes of one hop; the shortest arc on multigraphs (NetworkX's weight rule)."""
    data = graph[u][v]
    if graph.is_multigraph():
        return min(data.values(), key=lambda d: float(d["length"]))
    return data


def _curve_points(edge: dict) -> list[tuple[float, float]]:
    """Interior ``(lon, lat)`` points of an edge's WKT ``LINESTRING``, if any."""
    wkt = edge.get("geometry")
    if not isinstance(wkt, str) or not wkt.startswith("LINESTRING") or "(" not in wkt:
        return []
    body = wkt[wkt.index("(") + 1 : wkt.rindex(")")]
    points = [tuple(float(c) for c in pt.split()[:2]) for pt in body.split(",")]
    return points[1:-1]  # the endpoints are the path nodes themselves


def build_routes(
    graph: nx.Graph,
    assignments: Iterable[Assignment],
    vehicles: Iterable[Vehicle],
    travels: Iterable[PickupTravel],
    closed_roads: Iterable[ClosedRoad] = (),
) -> list[Route]:
    """Build one full-trip route per assignment (PRD §2.3).

    Args:
        graph: scenario graph with **closed roads already stripped** — the
            graph the solver and :func:`vehicle_allocation.travel.best_hospitals`
            ran on (pass the raw graph and closed roads may enter a route).
        assignments: solver assignments; one route each, same order.
        vehicles: all vehicles (for each assignment's start node).
        travels: one :class:`PickupTravel` per pickup — supplies the
            pickup → hospital path.
        closed_roads: rows of ``closed_roads.csv`` — each emitted path is
            checked **edge by edge** against them (PRD §4), so passing the
            raw graph *and* the closures fails loudly instead of emitting a
            route over a closed road.

    Raises:
        SchemaError: unknown/duplicate vehicle id, an assignment without a
            matching travel record, a ``no_route`` travel on an assignment
            (the solver must never produce one, PRD §4), a path node
            without usable coordinates, or a closed road on the path.
    """
    vehicle_by_id = index_by(vehicles, "vehicle_id", "vehicles.csv")
    travel_by_id = index_by(travels, "pickup_id", "travels")
    closed = {frozenset((r.u, r.v)) for r in closed_roads}

    routes: list[Route] = []
    for a in assignments:
        veh = vehicle_by_id.get(a.vehicle_id)
        if veh is None:
            raise SchemaError(f"route: assignment references unknown vehicle {a.vehicle_id!r}")
        travel = travel_by_id.get(a.pickup_id)
        if travel is None:
            raise SchemaError(f"route: no travel record for pickup {a.pickup_id!r}")
        if travel.path is None or travel.hospital_id is None:
            raise SchemaError(
                f"route: assignment for pickup {a.pickup_id!r} is marked "
                f"no_route — an unreachable pickup must never be assigned (PRD §4)"
            )

        # travel.path starts at the pickup's node (best_hospitals' Dijkstra source).
        pickup_node = travel.path[0]
        if pickup_node == veh.start_node:
            drive: list[str] = []
        else:
            try:
                drive = nx.shortest_path(graph, veh.start_node, pickup_node, weight="length")
            except nx.NetworkXNoPath:
                raise SchemaError(
                    f"route: no path from vehicle {a.vehicle_id!r} start "
                    f"{veh.start_node!r} to pickup {a.pickup_id!r} — the vehicle "
                    f"and pickup sit in disconnected components"
                ) from None
        # drive ends at the pickup node, so drop the path's first element there
        node_path = tuple(drive) + tuple(travel.path[1:]) if drive else tuple(travel.path)
        # PRD §4, edge by edge: a closed road must never appear in a route.
        for u, v in zip(node_path, node_path[1:]):
            if frozenset((u, v)) in closed:
                raise SchemaError(
                    f"route: {a.vehicle_id!r} path {u!r}-{v!r} uses a road "
                    f"listed in closed_roads.csv — was the raw graph passed "
                    f"instead of the stripped one?"
                )
        geometry = [_coords(graph, node_path[0])]
        distance = 0.0
        for u, v in zip(node_path, node_path[1:]):
            edge = _edge_data(graph, u, v)
            distance += float(edge["length"])
            geometry += _curve_points(edge)
            geometry.append(_coords(graph, v))
        routes.append(
            Route(
                vehicle_id=a.vehicle_id,
                pickup_id=a.pickup_id,
                hospital_id=a.hospital_id,
                node_path=node_path,
                geometry=tuple(geometry),
                distance_m=distance,
                data_label=a.data_label,
            )
        )
    return routes
