"""Chunk 4 tests: route generation (PRD §2.3 — node path + geometry).

One route per assignment: the **full trip** vehicle start → pickup → hospital
(D2's legs joined, the pickup node not duplicated at the junction), geometry
as ``(lon, lat)`` pairs straight from the graph's node coordinates, and every
consecutive pair a real edge of the *given* (stripped) graph — so a route can
only exist on roads that are open.

Route distance is recomputed from the emitted path (sum of edge lengths,
min over parallel arcs) and asserted equal to the assignment's
drive + hospital legs, so geometry, path and distance can never drift apart.
"""

from __future__ import annotations


import networkx as nx
import pytest

from support import bidir, TOY
from vehicle_allocation.loaders import (
    SchemaError,
    load_closed_roads,
    load_demand,
    load_graph,
    load_hospitals,
    load_pickups,
    load_vehicles,
)
from vehicle_allocation.models import Vehicle
from vehicle_allocation.routes import Route, build_routes
from vehicle_allocation.solver import Assignment, solve_allocation
from vehicle_allocation.travel import PickupTravel, best_hospitals, strip_closed_roads



def _with_coords(g: nx.DiGraph, node: str, lon: float, lat: float) -> nx.DiGraph:
    g.add_node(node, x=lon, y=lat)
    return g

def _assignment(
    vehicle_id: str = "v1",
    pickup_id: str = "p1",
    hospital_id: str = "h1",
    passengers: int = 5,
    capacity: int = 10,
    drive_m: float = 100.0,
    hosp_m: float = 100.0,
    label: str = "simulated",
) -> Assignment:
    return Assignment(
        vehicle_id=vehicle_id,
        pickup_id=pickup_id,
        hospital_id=hospital_id,
        passengers=passengers,
        capacity=capacity,
        drive_distance_m=drive_m,
        hospital_distance_m=hosp_m,
        est_travel_min=1.0,
        data_label=label,
    )

def _travel(pid: str, node: str, path, dist: float = 100.0, label: str = "simulated"):
    return PickupTravel(pid, "h1", dist, path, {"h1": dist}, label)

def _no_route_travel(pid: str):
    return PickupTravel(pid, None, None, None, {}, "simulated")

# --- toy-based: routes end to end ------------------------------------------

@pytest.fixture(scope="module")
def toy_routes():
    graph = load_graph(TOY / "toy_town.graphml")
    closed = load_closed_roads(TOY / "closed_roads.csv", graph)
    stripped = strip_closed_roads(graph, closed)
    pickups = load_pickups(TOY / "pickup_points.csv", graph)
    hospitals = load_hospitals(TOY / "hospitals.csv", graph)
    vehicles = load_vehicles(TOY / "vehicles.csv", graph)
    travels = best_hospitals(stripped, pickups, hospitals)
    result = solve_allocation(
        stripped, pickups, travels, load_demand(TOY / "demand_points.csv"), vehicles
    )
    return {
        "graph": graph,
        "stripped": stripped,
        "pickups": pickups,
        "hospitals": hospitals,
        "vehicles": vehicles,
        "travels": travels,
        "solve": result,
        "routes": build_routes(stripped, result.assignments, vehicles, travels),
    }

def test_one_route_per_assignment_in_assignment_order(toy_routes):
    routes = toy_routes["routes"]
    solve = toy_routes["solve"]
    assert len(routes) == len(solve.assignments) > 0
    assert [r.vehicle_id for r in routes] == [a.vehicle_id for a in solve.assignments]

def test_route_is_drive_then_hospital_leg_joined_at_the_pickup(toy_routes):
    vehicles = {v.vehicle_id: v for v in toy_routes["vehicles"]}
    pickups = {p.pickup_id: p for p in toy_routes["pickups"]}
    hospitals = {h.hospital_id: h for h in toy_routes["hospitals"]}
    stripped = toy_routes["stripped"]

    for route in toy_routes["routes"]:
        path = route.node_path
        # full trip: starts at the vehicle's node, ends at the chosen hospital
        assert path[0] == vehicles[route.vehicle_id].start_node
        assert path[-1] == hospitals[route.hospital_id].node
        # the pickup joins the two legs exactly once (no duplicated junction)
        assert path.count(pickups[route.pickup_id].node) == 1
        # every consecutive pair is a real edge of the given graph
        for u, v in zip(path, path[1:]):
            assert stripped.has_edge(u, v), f"missing edge ({u}, {v})"

def test_route_edges_never_include_a_closed_road(toy_routes):
    """PRD §4 edge-by-edge check, on the emitted route paths (flood run)."""
    closed = {frozenset((c.u, c.v)) for c in load_closed_roads(TOY / "closed_roads.csv", toy_routes["graph"])}
    for route in toy_routes["routes"]:
        for u, v in zip(route.node_path, route.node_path[1:]):
            assert frozenset((u, v)) not in closed, f"closed road in route: {u}-{v}"

def test_geometry_is_lon_lat_per_node_from_the_graph(toy_routes):
    graph = toy_routes["stripped"]
    for route in toy_routes["routes"]:
        assert len(route.geometry) == len(route.node_path)
        for node, (lon, lat) in zip(route.node_path, route.geometry):
            assert (lon, lat) == (graph.nodes[node]["x"], graph.nodes[node]["y"])
        # toy sits in Hyderabad, Sindh: lon ~68.36, lat ~25.39 (x = lon, y = lat)
        assert all(68.0 < lon < 69.0 for lon, _ in route.geometry)
        assert all(25.0 < lat < 26.0 for _, lat in route.geometry)

def test_route_distance_matches_the_assignment_legs(toy_routes):
    by_vehicle = {a.vehicle_id: a for a in toy_routes["solve"].assignments}
    for route in toy_routes["routes"]:
        a = by_vehicle[route.vehicle_id]
        assert route.distance_m == pytest.approx(a.drive_distance_m + a.hospital_distance_m)

def test_route_carries_the_demand_rows_data_label(toy_routes):
    demand = {d.pickup_id: d for d in load_demand(TOY / "demand_points.csv")}
    for route in toy_routes["routes"]:
        assert route.data_label == demand[route.pickup_id].data_label

# --- synthetic: seams and failure modes ------------------------------------

def test_route_path_is_the_shortest_detour_around_a_missing_edge():
    # a-b-c straight; a-d-c exists but its first hop is longer: shortest wins
    g = bidir(("a", "b", 100.0), ("b", "c", 100.0), ("a", "d", 300.0), ("d", "c", 100.0))
    for n, lon in (("a", 1.0), ("b", 1.1), ("c", 1.2), ("d", 1.1)):
        _with_coords(g, n, lon, 3.0)
    travels = [_travel("p1", "b", ("b", "c"))]
    vehicles = [Vehicle("v1", "van", 10, "a", 30.0, "manual")]
    routes = build_routes(g, [_assignment()], vehicles, travels)
    assert routes[0].node_path == ("a", "b", "c")
    assert routes[0].distance_m == pytest.approx(200.0)

def test_osm_edge_geometry_is_spliced_between_path_nodes():
    """An OSM edge's curve points (shortest parallel arc) appear between its nodes."""
    g = nx.MultiDiGraph()
    g.add_node("a", x=1.0, y=3.0)
    g.add_node("b", x=1.2, y=3.0)
    g.add_edge("a", "b", length=100.0, geometry="LINESTRING (1.0 3.0, 1.1 3.05, 1.2 3.0)")
    g.add_edge("a", "b", length=900.0, geometry="LINESTRING (1.0 3.0, 1.1 9.9, 1.2 3.0)")
    travels = [_travel("p1", "a", ("a", "b"))]
    vehicles = [Vehicle("v1", "van", 10, "a", 30.0, "manual")]
    (route,) = build_routes(g, [_assignment()], vehicles, travels)
    assert route.geometry == ((1.0, 3.0), (1.1, 3.05), (1.2, 3.0))
    assert route.distance_m == pytest.approx(100.0)


def test_unknown_vehicle_on_an_assignment_is_rejected():
    g = _with_coords(bidir(("a", "b", 100.0)), "a", 1.0, 2.0)
    _with_coords(g, "b", 1.1, 2.0)

    with pytest.raises(SchemaError, match="vehicle"):
        build_routes(
            g,
            [_assignment(vehicle_id="ghost")],
            [Vehicle("v1", "van", 10, "a", 30.0, "manual")],
            [_travel("p1", "b", ("b",))],
        )

def test_duplicate_vehicle_ids_are_rejected():
    g = _with_coords(bidir(("a", "b", 100.0)), "a", 1.0, 2.0)
    _with_coords(g, "b", 1.1, 2.0)

    dup = Vehicle("v1", "van", 10, "a", 30.0, "manual")
    with pytest.raises(SchemaError, match="duplicate"):
        build_routes(g, [_assignment()], [dup, dup], [_travel("p1", "b", ("b",))])

def test_assignment_pointing_at_a_no_route_pickup_is_rejected():
    """Solver never assigns a ``no_route`` pickup (PRD §4) — if it ever did,
    the route layer must fail loudly rather than emit an empty path."""
    g = _with_coords(bidir(("a", "b", 100.0)), "a", 1.0, 2.0)
    _with_coords(g, "b", 1.1, 2.0)

    vehicle = Vehicle("v1", "van", 10, "a", 30.0, "manual")
    with pytest.raises(SchemaError, match="no_route|path"):
        build_routes(g, [_assignment()], [vehicle], [_no_route_travel("p1")])

def test_assignment_with_unknown_pickup_travel_is_rejected():
    g = _with_coords(bidir(("a", "b", 100.0)), "a", 1.0, 2.0)
    _with_coords(g, "b", 1.1, 2.0)

    vehicle = Vehicle("v1", "van", 10, "a", 30.0, "manual")
    with pytest.raises(SchemaError, match="travel"):
        build_routes(g, [_assignment()], [vehicle], [_travel("other", "b", ("b",))])

def test_node_without_coordinates_is_rejected():
    g = bidir(("a", "b", 100.0))  # no x/y attributes at all

    vehicle = Vehicle("v1", "van", 10, "a", 30.0, "manual")
    with pytest.raises(SchemaError, match="x"):
        build_routes(g, [_assignment()], [vehicle], [_travel("p1", "b", ("a", "b"))])

def test_route_record_is_exported_from_the_package_root():
    import vehicle_allocation

    assert vehicle_allocation.Route is Route
    assert callable(vehicle_allocation.build_routes)
    r = Route("v1", "p1", "h1", ("a", "b"), ((1.0, 2.0), (1.1, 2.0)), 100.0, "simulated")
    assert r.data_label == "simulated"


def test_raw_graph_plus_closed_roads_fails_loudly_on_a_closed_hop():
    """PRD §4's edge-by-edge check runs *inside* the route layer too: a
    caller who passes the raw graph (or forgets to strip) must get a
    SchemaError, never a route over a closed road."""
    from vehicle_allocation.models import ClosedRoad

    g = bidir(("a", "b", 100.0), ("b", "c", 100.0))
    for n, lon in (("a", 1.0), ("b", 1.1), ("c", 1.2)):
        _with_coords(g, n, lon, 3.0)
    vehicles = [Vehicle("v1", "van", 10, "a", 30.0, "manual")]
    travels = [_travel("p1", "b", ("b", "c"))]  # hospital leg uses b-c
    closed = [ClosedRoad("b", "c", "manual")]

    # stripped (or no closures): fine
    assert build_routes(g, [_assignment()], vehicles, travels)
    # raw graph + the closures it still contains: loud failure
    with pytest.raises(SchemaError, match="closed_roads"):
        build_routes(g, [_assignment()], vehicles, travels, closed)
    # ...and the reverse-direction row blocks it as well (unordered rows)
    with pytest.raises(SchemaError, match="closed_roads"):
        build_routes(g, [_assignment()], vehicles, travels, [ClosedRoad("c", "b", "manual")])
