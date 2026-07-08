"""Build wind PNG frames + manifest for one model run.

Usage:
    python -m windtiles.build --hours 24 --step 3
    python -m windtiles.build --model gfs --run 2026-07-08T00 --hours 24 --step 3
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from .encode import encode_png, prepare_grid
from .models import MODELS, REPO_ROOT, fetch_uv, find_latest_run

DEFAULT_OUT = REPO_ROOT / "data" / "wind"


def build(model: str, hours: int, step: int, run: datetime | None, out: Path) -> Path:
    cfg = MODELS[model]
    fxxs = list(range(0, hours + 1, step))
    if run is None:
        run = find_latest_run(cfg, max_fxx=fxxs[-1])
        print(f"latest complete {cfg.name} run: {run:%Y-%m-%dT%H}Z")

    out_dir = out / cfg.name
    out_dir.mkdir(parents=True, exist_ok=True)

    # Fetch everything first: one shared unscale range across the run is
    # required because weatherlayers-gl blends image/image2 under a single
    # imageUnscale during temporal interpolation.
    grids = []
    for fxx in fxxs:
        u, v = fetch_uv(cfg, run, fxx)
        grids.append((fxx, prepare_grid(u), prepare_grid(v)))
    bound = float(np.ceil(max(max(np.abs(u).max(), np.abs(v).max()) for _, u, v in grids)))
    unscale = [-bound, bound]
    print(f"run-wide unscale: {unscale}")

    frames = []
    grid_shape = grids[0][1].shape
    for fxx, u, v in grids:
        image, _ = encode_png(u, v, bound=bound)

        name = f"{cfg.name}_{run:%Y%m%d%H}_f{fxx:03d}.png"
        tmp = out_dir / f".{name}.tmp"
        image.save(tmp, format="PNG")
        os.replace(tmp, out_dir / name)

        valid = run.replace(tzinfo=timezone.utc) + timedelta(hours=fxx)
        frames.append(
            {
                "fxx": fxx,
                "validTime": valid.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "url": f"/wind/{cfg.name}/{name}",
            }
        )
        print(f"  f{fxx:03d} -> {name}")

    manifest = {
        "model": cfg.name,
        "run": run.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "grid": {
            "width": grid_shape[1],
            "height": grid_shape[0],
            "bounds": [-180, -90, 180, 90],
        },
        "unscale": unscale,
        "frames": frames,
    }
    tmp = out_dir / ".manifest.json.tmp"
    tmp.write_text(json.dumps(manifest, indent=2))
    manifest_path = out_dir / "manifest.json"
    os.replace(tmp, manifest_path)
    print(f"wrote {manifest_path} ({len(frames)} frames)")
    return manifest_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="gfs", choices=sorted(MODELS))
    parser.add_argument("--hours", type=int, default=168)
    parser.add_argument("--step", type=int, default=6)
    parser.add_argument("--run", help="model run as YYYY-MM-DDTHH (UTC); default latest complete")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    run = datetime.strptime(args.run, "%Y-%m-%dT%H") if args.run else None
    build(args.model, args.hours, args.step, run, args.out)


if __name__ == "__main__":
    main()
