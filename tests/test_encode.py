import numpy as np
import pytest

from windtiles.encode import decode_png, encode_png, prepare_grid


def test_prepare_grid_rolls_and_pads():
    # 3 lats x 8 lons at "45 deg" spacing: lon 0,45,...,315
    lons = np.arange(0, 360, 45, dtype=float)
    field = np.tile(lons, (3, 1))
    out = prepare_grid(field)
    assert out.shape == (3, 9)
    # column 0 is lon 180 (== -180), last column duplicates it
    assert out[0, 0] == 180.0
    assert out[0, -1] == out[0, 0]
    # ascending through the antimeridian roll: 180,225,...,315,0,45,...
    assert list(out[0, :4]) == [180.0, 225.0, 270.0, 315.0]
    assert out[0, 4] == 0.0


def test_prepare_grid_rejects_bad_shapes():
    with pytest.raises(ValueError):
        prepare_grid(np.zeros(10))
    with pytest.raises(ValueError):
        prepare_grid(np.zeros((3, 7)))


def test_encode_decode_round_trip():
    rng = np.random.default_rng(42)
    u = rng.uniform(-27.3, 31.8, size=(721, 1441))
    v = rng.uniform(-24.1, 18.9, size=(721, 1441))
    image, unscale = encode_png(u, v)
    assert image.size == (1441, 721)
    assert unscale[0] == -unscale[1]  # symmetric shared range
    u2, v2 = decode_png(image, unscale)
    quantum = (unscale[1] - unscale[0]) / 255.0
    assert np.max(np.abs(u2 - u)) <= quantum / 2 + 1e-9
    assert np.max(np.abs(v2 - v)) <= quantum / 2 + 1e-9


def test_encode_orientation_north_up():
    # strong westerlies (u > 0) in the south half only
    u = np.zeros((721, 1441))
    u[500:, :] = 30.0
    v = np.zeros_like(u)
    image, unscale = encode_png(u, v)
    px = np.asarray(image)
    # row 0 = north: R at midpoint (zero wind) ~127/128; south rows brighter
    assert px[0, 0, 0] in (127, 128)
    assert px[700, 0, 0] > 200
