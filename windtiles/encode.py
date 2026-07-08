"""Encode u/v wind grids into WeatherLayers-compatible PNG textures.

Input grid convention (GFS-style global lat-lon):
  shape (lat, lon) = (721, 1440), latitude 90 -> -90 (north first),
  longitude 0 -> 359.75.

Output image convention (what weatherlayers-gl ParticleLayer expects):
  row 0 = north, column 0 = lon -180, width 1441 so the image spans
  exactly -180..+180 (the duplicated first column hides the
  antimeridian seam under linear texture filtering).
  u -> R channel, v -> G channel, uint8 scaled over a shared symmetric
  range returned as `unscale` for the manifest.
"""

from __future__ import annotations

import numpy as np
from PIL import Image


def prepare_grid(field: np.ndarray) -> np.ndarray:
    """Roll longitudes 0..360 -> -180..180 and append a copy of the first
    column so the grid spans exactly -180..+180 (width + 1)."""
    if field.ndim != 2:
        raise ValueError(f"expected 2D (lat, lon) grid, got shape {field.shape}")
    _, width = field.shape
    if width % 2 != 0:
        raise ValueError(f"expected even longitude count, got {width}")
    rolled = np.roll(field, width // 2, axis=1)
    return np.concatenate([rolled, rolled[:, :1]], axis=1)


def encode_png(
    u: np.ndarray, v: np.ndarray, bound: float | None = None
) -> tuple[Image.Image, list[float]]:
    """Encode prepared u/v grids into an RGBA image.

    Uses one symmetric range for both components because weatherlayers-gl
    applies a single imageUnscale [min, max] to all bands. Pass `bound` to
    share one range across all frames of a run (required for temporal
    interpolation, which blends two images under a single imageUnscale).
    """
    if u.shape != v.shape:
        raise ValueError(f"u/v shape mismatch: {u.shape} vs {v.shape}")
    if bound is None:
        bound = float(np.ceil(max(np.abs(u).max(), np.abs(v).max())))
    if bound == 0.0:
        bound = 1.0

    def quantize(x: np.ndarray) -> np.ndarray:
        scaled = (x + bound) / (2.0 * bound) * 255.0
        return np.clip(np.round(scaled), 0, 255).astype(np.uint8)

    height, width = u.shape
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    rgba[..., 0] = quantize(u)
    rgba[..., 1] = quantize(v)
    rgba[..., 3] = 255
    return Image.fromarray(rgba, "RGBA"), [-bound, bound]


def decode_png(image: Image.Image, unscale: list[float]) -> tuple[np.ndarray, np.ndarray]:
    """Inverse of encode_png (used by tests and sanity checks)."""
    rgba = np.asarray(image.convert("RGBA"), dtype=np.float64)
    lo, hi = unscale
    u = rgba[..., 0] / 255.0 * (hi - lo) + lo
    v = rgba[..., 1] / 255.0 * (hi - lo) + lo
    return u, v
