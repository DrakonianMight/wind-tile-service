"""NWP model access via Herbie.

All model-specific knowledge lives here so new models (ECMWF open data,
GEFS, regional models) are config entries plus, at most, a reprojection
step. GRIB downloads are cached under data/grib/ in this repo so local
dev reuses files instead of re-downloading.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from herbie import Herbie

REPO_ROOT = Path(__file__).resolve().parent.parent
GRIB_DIR = REPO_ROOT / "data" / "grib"


@dataclass(frozen=True)
class ModelConfig:
    name: str
    herbie_model: str
    product: str
    search: str  # regex over GRIB .idx lines selecting 10 m u/v
    run_interval_hours: int


MODELS: dict[str, ModelConfig] = {
    "gfs": ModelConfig(
        name="gfs",
        herbie_model="gfs",
        product="pgrb2.0p25",
        search=":[UV]GRD:10 m above ground:",
        run_interval_hours=6,
    ),
}


def _herbie(cfg: ModelConfig, run: datetime, fxx: int) -> Herbie:
    return Herbie(
        run.strftime("%Y-%m-%d %H:%M"),
        model=cfg.herbie_model,
        product=cfg.product,
        fxx=fxx,
        save_dir=GRIB_DIR,
        # aws/nomads only: other sources (e.g. rda.ucar.edu) have been seen
        # failing with SSL errors, which would abort the availability probe
        priority=["aws", "nomads"],
        verbose=False,
    )


def find_latest_run(cfg: ModelConfig, max_fxx: int, lookback_runs: int = 8) -> datetime:
    """Latest run whose max_fxx file already exists (i.e. a complete run)."""
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0, tzinfo=None)
    run = now - timedelta(hours=now.hour % cfg.run_interval_hours)
    for _ in range(lookback_runs):
        try:
            if _herbie(cfg, run, max_fxx).grib is not None:
                return run
        except Exception as exc:  # a flaky source counts as "not available"
            print(f"  probe {run:%Y-%m-%dT%H} f{max_fxx:03d} failed: {exc}")
        run -= timedelta(hours=cfg.run_interval_hours)
    raise RuntimeError(
        f"no complete {cfg.name} run with f{max_fxx:03d} found in the last "
        f"{lookback_runs} runs"
    )


def fetch_uv(cfg: ModelConfig, run: datetime, fxx: int) -> tuple[np.ndarray, np.ndarray]:
    """Download (or reuse cached) 10 m u/v for one forecast step.

    Returns grids with latitude north->south and longitude 0..360,
    ready for encode.prepare_grid().
    """
    h = _herbie(cfg, run, fxx)
    if h.grib is None:
        raise FileNotFoundError(f"{cfg.name} {run:%Y-%m-%dT%H} f{fxx:03d} not available")
    ds = h.xarray(cfg.search)
    if isinstance(ds, list):
        raise ValueError(
            f"search {cfg.search!r} matched multiple hypercubes; refine the search"
        )

    lat = ds["latitude"].values
    lon = ds["longitude"].values
    u = ds["u10"].values
    v = ds["v10"].values
    if lat[0] < lat[-1]:  # ensure north first
        u, v = u[::-1], v[::-1]
    if lon[0] > 180:
        raise ValueError(f"expected longitudes starting near 0, got {lon[0]}")
    return np.ascontiguousarray(u), np.ascontiguousarray(v)
