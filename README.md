# wind-tile-service

Pipeline + dev server that turns NWP model wind fields (via
[Herbie](https://herbie.readthedocs.io/)) into PNG textures consumable by
[weatherlayers-gl](https://github.com/weatherlayers/weatherlayers-gl)
`ParticleLayer` in the Droplet weather app.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Build wind frames

```bash
# latest complete GFS run, 7 days at 6-hourly steps (the defaults)
.venv/bin/python -m windtiles.build

# a specific run / custom range
.venv/bin/python -m windtiles.build --run 2026-07-08T06 --hours 24 --step 3
```

Outputs `data/wind/{model}/manifest.json` + one RGBA PNG per forecast step
(u in R, v in G, uint8 over the symmetric `unscale` range in the manifest;
1441x721 spanning lon -180..180, lat 90..-90 north-up). Raw GRIB downloads
are cached in `data/grib/` so re-builds reuse local files.

## Serve

```bash
.venv/bin/uvicorn windtiles.server:app --port 8000
```

- `GET /health`
- `GET /wind/gfs/manifest.json` (+ frame PNGs, CORS open)
- `POST /build?model=gfs&hours=24&step=3` — rebuild in the background

The frontend reads the base URL from `NEXT_PUBLIC_WIND_SERVICE_URL`
(defaults to `http://localhost:8000`).

## Adding a model

Add a `ModelConfig` entry in `windtiles/models.py` (Herbie model/product
names + u/v GRIB search regex). Global lat-lon models need nothing else;
projected regional grids need a reproject-to-lat-lon step before
`encode.prepare_grid` and domain `bounds` in the manifest.

## Tests

```bash
.venv/bin/python -m pytest
```
