"""Command line: run a scenario directory and write the comparison report.

    uv run python -m vehicle_allocation data/toy outputs/toy
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

from vehicle_allocation.compare import compare_scenario, write_comparison
from vehicle_allocation.loaders import SchemaError, load_scenario
from vehicle_allocation.solver import SolverConfig


def _positive_seconds(text: str) -> float:
    value = float(text)
    if not (math.isfinite(value) and value > 0):
        raise argparse.ArgumentTypeError(f"must be a number above 0 (got {text})")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m vehicle_allocation",
        description="Run baseline, flood and unweighted-flood allocations for one "
        "scenario directory and write the outputs plus the comparison report.",
    )
    parser.add_argument("scenario_dir", help="directory with the graphml + input CSVs")
    parser.add_argument("out_dir", help="where to write the outputs")
    parser.add_argument(
        "--time-limit", type=_positive_seconds, default=SolverConfig().time_limit_s,
        help="solver budget per run, seconds (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    try:
        scenario = load_scenario(args.scenario_dir)
        Path(args.out_dir).mkdir(parents=True, exist_ok=True)  # fail before solving
        comparison = compare_scenario(scenario, SolverConfig(time_limit_s=args.time_limit))
        paths = write_comparison(comparison, args.out_dir)
    except (SchemaError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    stats = comparison["stats"]
    for mode in ("baseline", "flood", "flood_plain"):
        s = stats[mode]
        print(
            f"{mode:11} served {s['served']}/{s['total_demand']} ({s['served_pct']}%), "
            f"{s['vehicles_used']}/{s['vehicles_available']} vehicles"
            + (
                ""
                if s["optimal"]
                else "  [people served proven optimal; trip times best found]"
                if s["value_optimal"]
                else "  [time limit hit: best found, raise --time-limit]"
            )
        )
    print(f"report: {paths['comparison.md']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
