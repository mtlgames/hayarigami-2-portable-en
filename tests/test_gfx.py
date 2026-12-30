"""The texture codec (tools/gfx.py) on made-up pictures: no game file needed."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402


def lettering(solid):
    """16 blocks: a two-tone stroke on a shaded ground, with see-through pixels when not solid."""
    a = np.zeros((16, 16, 4), np.uint8)
    a[..., :3] = np.linspace(20, 60, 16, dtype=np.uint8)[None, :, None]
    a[..., 3] = 255
    a[5:9, 2:14] = (240, 200, 180, 255)
    if not solid:
        a[:4] = 0
        a[4, :, 3] = 120
    return a


def test_dxt_encodes_close_to_the_picture():
    for kind, solid in ((gfx.DXT1, True), (gfx.DXT5, False)):
        want = lettering(solid)
        raw = bytearray(16 * 16 // 2 * (2 if kind == gfx.DXT5 else 1))
        gfx.Dxt(raw, 0, 16, 16, 16, kind).encode(want)
        got = gfx.Dxt(raw, 0, 16, 16, 16, kind).decode()
        assert np.abs(gfx.on_grey(got) - gfx.on_grey(want)).mean() < 5


def test_dxt_leaves_untouched_blocks_alone():
    rng = np.random.default_rng(1)
    raw = bytearray(rng.integers(0, 256, 256, np.uint8).tobytes())
    before = bytes(raw)
    t = gfx.Dxt(raw, 0, 16, 16, 16, gfx.DXT5)
    want = t.decode()
    t.encode(want)
    assert bytes(raw) == before
    want[0, 0] = (255, 0, 0, 255)
    t.encode(want)
    assert bytes(raw[16:]) == before[16:] and bytes(raw[:16]) != before[:16]


def test_palette_picture_keeps_other_pixels_and_takes_new_colours():
    for swizzle in (0, 1):
        raw = bytearray(256 * 4 + 32 * 16)
        t = gfx.Indexed(raw, 1024, 30, 13, 32, 8, swizzle, 0, 256)
        raw[4:8] = bytes((9, 9, 9, 255))
        want = np.zeros((13, 30, 4), np.uint8)
        want[..., 3] = 255
        want[3:7, 4:20] = (200, 30, 30, 255)
        t.encode(want)
        assert (t.decode() == want).all()


def test_swizzle_goes_back():
    lines = bytes(range(256)) * 2
    assert gfx.swizzled(gfx.swizzled(lines, 32, 16), 32, 16, undo=True) == lines
