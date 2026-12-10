"""Write simulated demand for every pickup in a scenario folder.

    uv run scripts/make_simulated_demand.py                 # data/hyderabad
    uv run scripts/make_simulated_demand.py --min 20 --max 60 --seed 7

Reads ``pickup_points.csv`` and writes ``demand_points.csv`` next to it, one
row per pickup. No real demand data exists yet, so every row is labelled
``simulated``: people to move (30 to 80 by default, the range the team approved),
how many of them are vulnerable (up to 15%),
and a priority weight of 1.0, 1.5 or 2.0. Seeded, so the file is
reproducible. Replace it with real figures (same columns) when the team has
them.
"""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

DEFAULT_DIR = Path(__file__).resolve().parents[1] / "data" / "hyderabad"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("scenario_dir", nargs="?", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--min", type=int, default=30, help="fewest people at a pickup")
    parser.add_argument("--max", type=int, default=80, help="most people at a pickup")
    parser.add_argument("--seed", type=int, default=2027)
    args = parser.parse_args()
    if not 0 <= args.min <= args.max:
        parser.error("need 0 <= --min <= --max")

    with (args.scenario_dir / "pickup_points.csv").open(newline="", encoding="utf-8") as fh:
        pickup_ids = [row["pickup_id"] for row in csv.DictReader(fh)]

    rnd = random.Random(args.seed)
    rows = []
    for pickup_id in pickup_ids:
        people = rnd.randint(args.min, args.max)
        vulnerable = rnd.randint(0, round(people * 0.15))
        rows.append((pickup_id, people, vulnerable, rnd.choice([1.0, 1.0, 1.5, 2.0]), "simulated"))

    out = args.scenario_dir / "demand_points.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["pickup_id", "demand_count", "vulnerable_count", "priority_weight", "data_label"]
        )
        writer.writerows(rows)
    print(f"{len(rows)} pickups, {sum(r[1] for r in rows)} people -> {out}")


if __name__ == "__main__":
    main()
