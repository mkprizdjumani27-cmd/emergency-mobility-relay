"""Emergency Mobility Relay — Vehicle Allocation Module."""

from vehicle_allocation.allocation import UnservedRow, run_allocation
from vehicle_allocation.compare import compare_scenario, write_comparison
from vehicle_allocation.loaders import (
    SchemaError,
    load_closed_roads,
    load_demand,
    load_graph,
    load_hospitals,
    load_pickups,
    load_reachability,
    load_scenario,
    load_vehicles,
)
from vehicle_allocation.outputs import write_outputs
from vehicle_allocation.routes import Route, build_routes
from vehicle_allocation.solver import (
    Assignment,
    SolveResult,
    SolverConfig,
    UnservedCount,
    solve_allocation,
)
from vehicle_allocation.travel import (
    PickupTravel,
    best_hospitals,
    strip_closed_roads,
    travel_min,
)

__all__ = [
    "Assignment",
    "PickupTravel",
    "Route",
    "SchemaError",
    "SolveResult",
    "SolverConfig",
    "UnservedCount",
    "UnservedRow",
    "best_hospitals",
    "build_routes",
    "compare_scenario",
    "load_closed_roads",
    "load_demand",
    "load_graph",
    "load_hospitals",
    "load_pickups",
    "load_reachability",
    "load_scenario",
    "load_vehicles",
    "run_allocation",
    "solve_allocation",
    "strip_closed_roads",
    "travel_min",
    "write_comparison",
    "write_outputs",
]
