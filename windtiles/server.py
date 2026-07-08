"""Minimal dev server for wind textures.

    uvicorn windtiles.server:app --port 8000 --reload

Serves data/wind/ at /wind (e.g. /wind/gfs/manifest.json) with CORS open
so the Next.js dev server on localhost:3000 can fetch. This static-file
contract is the seam a real tile service (e.g. TiTiler) can replace later.
"""

from __future__ import annotations

from fastapi import BackgroundTasks, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .build import DEFAULT_OUT, build
from .models import MODELS

app = FastAPI(title="wind-tile-service")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    manifests = {m: (DEFAULT_OUT / m / "manifest.json").exists() for m in MODELS}
    return {"status": "ok", "manifests": manifests}


@app.post("/build")
def trigger_build(
    background: BackgroundTasks, model: str = "gfs", hours: int = 168, step: int = 6
) -> dict:
    background.add_task(build, model, hours, step, None, DEFAULT_OUT)
    return {"status": "building", "model": model, "hours": hours, "step": step}


DEFAULT_OUT.mkdir(parents=True, exist_ok=True)
app.mount("/wind", StaticFiles(directory=DEFAULT_OUT), name="wind")
