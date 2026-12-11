"""Baseline-vs-flood comparison and report numbers (PRD §6, Days 9–10).

:func:`compare_scenario` runs one raw :class:`Scenario` three ways:

* ``baseline`` — the same inputs with no closures (``closed_roads=[]``);
* ``flood`` — the scenario as loaded;
* ``flood_plain`` — the flood run with PRD §5's priority weights and
  vulnerable bonus switched off, so the report can show what prioritising
  costs and who it leaves behind (PRD §5 "show that tradeoff", D14).

:func:`write_comparison` writes each run's PRD §3 files into its own
sub-directory, plus ``comparison.json`` (every number below),
``comparison_by_pickup.csv`` and ``comparison.md`` (a ready-to-paste report
section). All three are deterministic for a given comparison.

Vulnerable passengers are "counted first" (D5): a pickup that had ``n``
people served has ``min(vulnerable_count, n)`` vulnerable people served.
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path

from vehicle_allocation.allocation import REASONS, run_allocation
from vehicle_allocation.models import Scenario
from vehicle_allocation.outputs import AVOID_NOTE, write_outputs
from vehicle_allocation.solver import SolverConfig

__all__ = ["BY_PICKUP_HEADER", "LIMITATIONS", "compare_scenario", "write_comparison"]

#: The three runs, in report order.
MODES = ("baseline", "flood", "flood_plain")

#: Exact ``comparison_by_pickup.csv`` header.
BY_PICKUP_HEADER = [
    "pickup_id",
    "demand_count",
    "vulnerable_count",
    "priority_weight",
    "baseline_served",
    "flood_served",
    "flood_reason",
    "flood_plain_served",
    "data_label",
]

#: Stated in every report (PRD §2 decisions, §7 wording).
LIMITATIONS = [
    "Hospital capacity is not modelled (no data): every hospital is assumed able to receive.",
    "Each vehicle makes one direct trip to one pickup; no transfer hubs, no repeat trips.",
    f"Routes are computed {AVOID_NOTE}; this is not a statement about road conditions elsewhere.",
    "Travel time assumes one constant speed per vehicle; congestion and water depth are not modelled.",
    "Vulnerable passengers are assumed to board first at each pickup, so 'vulnerable served' is an upper bound.",
    "`insufficient_fleet` also covers pickups that no vehicle can reach once roads are closed.",
]


def _served_by_pickup(result: dict) -> dict[str, int]:
    served: dict[str, int] = {}
    for a in result["assignments"]:
        served[a.pickup_id] = served.get(a.pickup_id, 0) + a.passengers
    return served


def _mode_stats(result: dict, scenario: Scenario) -> dict:
    """One run's report numbers."""
    summary = result["summary"]
    served = _served_by_pickup(result)
    by_reason = {reason: 0 for reason in sorted(REASONS)}
    for u in result["unserved"]:
        by_reason[u.reason] += u.unserved_count
    times = [a.est_travel_min for a in result["assignments"]]
    total = summary["total_demand"]
    return {
        "total_demand": total,
        "served": summary["served"],
        "unserved": summary["unserved"],
        "served_pct": round(100 * summary["served"] / total, 1) if total else 0.0,
        "vehicles_used": summary["vehicles_used"],
        "vehicles_available": summary["vehicles_available"],
        "vulnerable_served": sum(
            min(d.vulnerable_count, served.get(d.pickup_id, 0)) for d in scenario.demand
        ),
        "vulnerable_total": sum(d.vulnerable_count for d in scenario.demand),
        "unserved_by_reason": by_reason,
        "total_route_km": round(sum(r.distance_m for r in result["routes"]) / 1000, 2),
        "mean_trip_min": round(sum(times) / len(times), 2) if times else 0.0,
        "weighted_value": summary["weighted_value"],
        "optimal": summary["optimal"],
        "value_optimal": summary["value_optimal"],
    }


def compare_scenario(scenario: Scenario, config: SolverConfig | None = None) -> dict:
    """Run baseline, flood and unweighted-flood allocations and diff them.

    Args:
        scenario: loaded scenario with the **raw** graph and its closures;
            never mutated.
        config: solver configuration for the baseline and flood runs
            (``flood_plain`` uses the same one with the PRD §5 knobs off).

    Returns:
        dict with the three :func:`run_allocation` results (``baseline``,
        ``flood``, ``flood_plain``), ``stats`` (JSON-ready report numbers)
        and ``pickups`` (one dict per demand row, keyed by
        :data:`BY_PICKUP_HEADER`).
    """
    config = config or SolverConfig()
    plain_config = replace(config, use_priority_weight=False, use_vulnerable_bonus=False)
    results = {
        "baseline": run_allocation(replace(scenario, closed_roads=[]), config),
        "flood": run_allocation(scenario, config),
        "flood_plain": run_allocation(scenario, plain_config),
    }
    stats: dict = {mode: _mode_stats(results[mode], scenario) for mode in MODES}
    served = {mode: _served_by_pickup(results[mode]) for mode in MODES}
    reasons = {
        mode: {u.pickup_id: u.reason for u in results[mode]["unserved"]}
        for mode in ("baseline", "flood")
    }

    demand = sorted(scenario.demand, key=lambda d: d.pickup_id)
    pickups = [
        {
            "pickup_id": d.pickup_id,
            "demand_count": d.demand_count,
            "vulnerable_count": d.vulnerable_count,
            "priority_weight": d.priority_weight,
            "baseline_served": served["baseline"].get(d.pickup_id, 0),
            "flood_served": served["flood"].get(d.pickup_id, 0),
            "flood_reason": reasons["flood"].get(d.pickup_id, ""),
            "flood_plain_served": served["flood_plain"].get(d.pickup_id, 0),
            "data_label": d.data_label,
        }
        for d in demand
    ]

    newly_cut = [
        d.pickup_id
        for d in demand
        if reasons["flood"].get(d.pickup_id) == "no_route"
        and reasons["baseline"].get(d.pickup_id) != "no_route"
    ]
    by_id = {p["pickup_id"]: p for p in pickups}
    base, flood, plain = stats["baseline"], stats["flood"], stats["flood_plain"]
    # rows are unordered pairs: (u, v) and (v, u) are the same road
    stats["closed_roads"] = len({frozenset((c.u, c.v)) for c in scenario.closed_roads})
    stats["flood_vs_baseline"] = {
        "served": flood["served"] - base["served"],
        "unserved": flood["unserved"] - base["unserved"],
        "vehicles_used": flood["vehicles_used"] - base["vehicles_used"],
        "vulnerable_served": flood["vulnerable_served"] - base["vulnerable_served"],
        "newly_no_route": newly_cut,
        "people_cut_off": sum(by_id[pid]["demand_count"] for pid in newly_cut),
        "baseline_served_at_cut_off": sum(by_id[pid]["baseline_served"] for pid in newly_cut),
        # served in the baseline, nobody in the flood run — whatever the reason
        "newly_unserved": [
            p["pickup_id"] for p in pickups if p["baseline_served"] > 0 and p["flood_served"] == 0
        ],
    }
    # weighted minus plain, both on the flood graph: what prioritising changes
    stats["priority_tradeoff"] = {
        "served": flood["served"] - plain["served"],
        "vulnerable_served": flood["vulnerable_served"] - plain["vulnerable_served"],
        "gaining": [p["pickup_id"] for p in pickups if p["flood_served"] > p["flood_plain_served"]],
        "losing": [p["pickup_id"] for p in pickups if p["flood_served"] < p["flood_plain_served"]],
    }
    stats["input_labels"] = {
        name: sorted({row.data_label for row in rows})
        for name, rows in (
            ("pickups", scenario.pickups),
            ("demand", scenario.demand),
            ("vehicles", scenario.vehicles),
            ("hospitals", scenario.hospitals),
            ("closed_roads", scenario.closed_roads),
        )
    }
    stats["limitations"] = list(LIMITATIONS)
    return {**results, "stats": stats, "pickups": pickups}


def _row(label: str, base: float, flood: float) -> str:
    """One table row; floats show 1 decimal and the change is taken from the shown values."""
    if isinstance(base, int) and isinstance(flood, int):
        change = flood - base
        return f"| {label} | {base} | {flood} | {f'{change:+d}' if change else '0'} |"
    b, f = round(base, 1), round(flood, 1)
    change = round(f - b, 1)
    return f"| {label} | {b:.1f} | {f:.1f} | {f'{change:+.1f}' if change else '0'} |"


def _markdown(comparison: dict) -> str:
    """The report section: headline table, flood impact, tradeoff, limits."""
    stats, pickups = comparison["stats"], comparison["pickups"]
    base, flood, plain = stats["baseline"], stats["flood"], stats["flood_plain"]
    diff = stats["flood_vs_baseline"]
    trade = stats["priority_tradeoff"]

    def row(label: str, key: str) -> str:
        return _row(label, base[key], flood[key])

    lines = [
        "# Baseline vs flood — vehicle allocation",
        "",
        f"Same pickups, demand, vehicles and hospitals; the flood run removes "
        f"{stats['closed_roads']} closed road(s). Routes are computed {AVOID_NOTE}.",
        "",
        "| Measure | Baseline | Flood | Change |",
        "|---|---|---|---|",
        row("Total demand", "total_demand"),
        row("People served", "served"),
        row("Share served (%)", "served_pct"),
        row("People unserved", "unserved"),
        row("Vulnerable people served", "vulnerable_served"),
        row("Vehicles used", "vehicles_used"),
        row("Total route length (km)", "total_route_km"),
        row("Mean trip time (min)", "mean_trip_min"),
        "",
        "## Why people are unserved",
        "",
        "| Reason | Baseline | Flood |",
        "|---|---|---|",
    ]
    lines += [
        f"| `{reason}` | {base['unserved_by_reason'][reason]} | {flood['unserved_by_reason'][reason]} |"
        for reason in base["unserved_by_reason"]
    ]
    lines += ["", "## Pickups cut off by the closures", ""]
    if diff["newly_no_route"]:
        lines.append(
            f"{len(diff['newly_no_route'])} pickup(s) lose every route to a hospital "
            f"(`no_route`): {', '.join(diff['newly_no_route'])}. {diff['people_cut_off']} people "
            f"are waiting there; {diff['baseline_served_at_cut_off']} of them were served in the baseline."
        )
    else:
        lines.append("No pickup loses its last route to a hospital.")
    reasons = {p["pickup_id"]: p["flood_reason"] for p in pickups}
    other = [pid for pid in diff["newly_unserved"] if pid not in diff["newly_no_route"]]
    if other:
        lines += [
            "",
            "Served in the baseline but by nobody in the flood run, for another reason: "
            + ", ".join(f"{pid} (`{reasons[pid]}`)" for pid in other)
            + ". This can mean the closures cut the pickup off from every vehicle.",
        ]

    lines += [
        "",
        "## Per pickup",
        "",
        "| Pickup | Demand | Baseline served | Flood served | Flood reason | Label |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {p['pickup_id']} | {p['demand_count']} | {p['baseline_served']} | "
        f"{p['flood_served']} | {p['flood_reason'] or '—'} | {p['data_label']} |"
        for p in pickups
    ]

    lines += ["", "## Priority tradeoff (flood run, weighted vs unweighted)", ""]
    if trade["gaining"] or trade["losing"] or trade["served"]:
        lines += [
            f"With priority weights and the vulnerable bonus, the flood run serves "
            f"{flood['served']} people ({flood['vulnerable_served']} vulnerable); without them it "
            f"serves {plain['served']} ({plain['vulnerable_served']} vulnerable).",
            "",
            f"- Pickups that gain from prioritising: {', '.join(trade['gaining']) or 'none'}",
            f"- Pickups left with fewer seats: {', '.join(trade['losing']) or 'none'}",
        ]
    else:
        lines.append("Priority weights do not change who is served in this scenario.")

    lines += ["", "## Data and limitations", ""]
    lines.append(
        "- Input data labels: "
        + "; ".join(
            f"{name.replace('_', ' ')} = {', '.join(labels) or 'none'}"
            for name, labels in stats["input_labels"].items()
        )
        + "."
    )
    runs = (base, flood, plain)
    if all(r["value_optimal"] for r in runs):
        lines.append(
            "- People served is proven optimal in every run: no plan serves more people, and among "
            "those plans none has a higher priority value."
        )
        if not all(r["optimal"] for r in runs):
            lines.append(
                "- In at least one run the solver time limit ended the search for the shortest total "
                "travel time among those plans; trip times are the best found."
            )
    else:
        lines.append(
            "- At least one run hit the solver time limit before proving that no plan serves more "
            "people; its plan is the best found. Rerun with a higher --time-limit."
        )
    lines += [f"- {text}" for text in stats["limitations"]]
    return "\n".join(lines) + "\n"


def write_comparison(comparison: dict, out_dir: str | Path) -> dict[str, Path]:
    """Write the three runs and the report files for one comparison.

    ``out_dir/{baseline,flood,flood_plain}/`` each get the PRD §3 files;
    ``out_dir`` itself gets ``comparison.json``, ``comparison_by_pickup.csv``
    and ``comparison.md``, whose paths are returned keyed by filename.
    """
    out = Path(out_dir)
    for mode in MODES:
        write_outputs(comparison[mode], out / mode)

    paths = {name: out / name for name in ("comparison.json", "comparison_by_pickup.csv", "comparison.md")}
    paths["comparison.json"].write_text(
        json.dumps(comparison["stats"], indent=2) + "\n", encoding="utf-8"
    )
    with paths["comparison_by_pickup.csv"].open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=BY_PICKUP_HEADER)
        writer.writeheader()
        writer.writerows(comparison["pickups"])
    paths["comparison.md"].write_text(_markdown(comparison), encoding="utf-8")
    return paths
