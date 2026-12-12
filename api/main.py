"""FastAPI server for the web app.

Run from the repository root:

    uv run --group web uvicorn api.main:app --port 8000

The Next.js app in ``web/`` proxies ``/api/*`` here.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response

from api import service
from vehicle_allocation import SchemaError

app = FastAPI(title="Emergency Mobility Relay API", version="1.0")
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

DOWNLOADS = {
    "all.zip": ("application/zip", "results_{id}.zip"),
    "flood/assignments.csv": ("text/csv", "assignments_flood_{id}.csv"),
    "flood/unserved.csv": ("text/csv", "unserved_flood_{id}.csv"),
    "comparison.md": ("text/markdown", "comparison_{id}.md"),
}


def _dataset(dataset_id: str) -> service.Dataset:
    try:
        return service.dataset(dataset_id)
    except KeyError:
        raise HTTPException(404, f"Unknown scenario {dataset_id!r}") from None


def _guard(fn, *args):
    try:
        return fn(*args)
    except service.NotReady as error:
        return JSONResponse(
            {"detail": "This scenario is not complete yet.", "missing": error.missing}, status_code=409
        )
    except SchemaError as error:
        return JSONResponse(
            {"detail": f"Input file problem: {error}. Check the file against docs/SCHEMAS.md."},
            status_code=422,
        )


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [service.describe(ds) for ds in service.DATASETS.values()]


@app.get("/api/scenarios/{dataset_id}/impact")
def impact(dataset_id: str):
    return _guard(service.impact, _dataset(dataset_id))


@app.get("/api/scenarios/{dataset_id}/network")
def network(dataset_id: str):
    return _guard(service.network, _dataset(dataset_id))


@app.get("/api/scenarios/{dataset_id}/allocation")
def allocation_state(dataset_id: str):
    return _guard(service.allocation, _dataset(dataset_id), False)


@app.post("/api/scenarios/{dataset_id}/allocation")
def allocation_start(dataset_id: str):
    return _guard(service.allocation, _dataset(dataset_id), True)


@app.get("/api/scenarios/{dataset_id}/files/{name:path}")
def download(dataset_id: str, name: str):
    ds = _dataset(dataset_id)
    if name not in DOWNLOADS:
        raise HTTPException(404, "Unknown file")
    data = _guard(service.result_file, ds, name)
    if isinstance(data, JSONResponse):
        return data
    if data is None:
        raise HTTPException(409, "Run the allocation first.")
    media, filename = DOWNLOADS[name]
    return Response(
        data,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename.format(id=ds.folder.name)}"'},
    )
