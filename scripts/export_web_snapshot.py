"""Precompute everything the dashboard needs into web/public/snapshot/.

The hosted demo (Vercel) is a static site: it cannot run the optimiser. This
writes the exact API responses, computed by the same vehicle-allocation
module, so the hosted dashboard shows the same numbers as a local run.

Run from the repository root:  uv run --group web python scripts/export_web_snapshot.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api import service  # noqa: E402

OUT = service.BASE_DIR / "web" / "public" / "snapshot"


def dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":")))


def main() -> None:
    scenarios = []
    for ds in service.DATASETS.values():
        info = service.describe(ds)
        scenarios.append(info)
        if not info["ready"]:
            continue
        dump(OUT / ds.id / "impact.json", service.impact(ds))
        dump(OUT / ds.id / "network.json", service.network(ds))
        state = service.allocation(ds, True)
        while state["status"] == "running":
            time.sleep(0.2)
            state = service.allocation(ds, False)
        if state["status"] != "done":
            raise SystemExit(f"{ds.id}: {state['error']}")
        dump(OUT / ds.id / "allocation.json", state)
        for name in ("all.zip", "flood/assignments.csv", "flood/unserved.csv", "comparison.md"):
            target = OUT / ds.id / "files" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(service.result_file(ds, name))
        print(f"{ds.id}: snapshot written ({state['elapsed_s']} s)")
    dump(OUT / "scenarios.json", scenarios)


if __name__ == "__main__":
    main()
