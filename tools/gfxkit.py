"""Drawing helpers for the graphics-text generators (tools/gfx_*.py). Pictures are RGBA float arrays, 0..255.

    a = kit.open("dat_0430")                               # the original
    kit.clear(a, (0, 0, 420, 28))                          # see-through (labels that float over the scene)
    kit.heal(a, (30, 4, 88, 18), lambda rgb: rgb.min(-1) > 150)         # take lettering off what lies behind it
    kit.text(a, "Options", (12, 4, 170, 34), "OldStandard-Bold.ttf", 28, fill=(230, 230, 220), edge=(20, 10, 8),
             edge_width=2, glow=(255, 120, 40), glow_width=4, align="left")
    kit.save(a, "screens", "dat_0430")                     # gfx/out/screens/dat_0430.png

Lettering is drawn at 4x and scaled down, with real half-transparent edges.
"""
import functools
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.append(str(Path(__file__).resolve().parent))
import gfx  # noqa: E402

FONTS = gfx.ROOT / "fonts"
S = 4  # supersampling


def open(key):  # noqa: A001
    return np.array(gfx.original(key)).astype(float)


def save(a, group, key):
    folder = gfx.ART / group
    folder.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(np.rint(a), 0, 255).astype(np.uint8), "RGBA").save(folder / f"{key}.png")


def clear(a, rect):
    x0, y0, x1, y1 = rect
    a[y0:y1, x0:x1] = 0


def heal(a, rect, ink, grow=1, radius=3):
    """Inpaint the lettering in rect. ink: a function of the rect's RGB (h, w, 3) giving the lettering as booleans, or a
    boolean array of the rect's size. grow: pixels added around it for its soft edge. Alpha stays."""
    x0, y0, x1, y1 = rect
    rgb = np.clip(a[..., :3], 0, 255).astype(np.uint8)
    mask = np.zeros(rgb.shape[:2], np.uint8)
    found = ink(a[y0:y1, x0:x1, :3]) if callable(ink) else ink
    mask[y0:y1, x0:x1] = found
    if grow:
        inside = np.zeros_like(mask)
        inside[y0:y1, x0:x1] = 1
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1,) * 2)) & inside
    new = cv2.inpaint(rgb, mask, radius, cv2.INPAINT_TELEA)
    a[mask > 0, :3] = new[mask > 0]


@functools.cache
def face(font, size):
    return ImageFont.truetype(str(FONTS / font), size)


def measure(string, font, size, tracking=0):
    """Width in pixels of one line; size may be fractional."""
    f = face(font, round(size * S))
    left, _, right, _ = f.getbbox(string, anchor="ls")
    return (right - left) / S + tracking * (len(string) - 1)


def cap_height(font, size):
    return -face(font, round(size * S)).getbbox("H", anchor="ls")[1] / S


def fit_size(strings, font, size, width, least=8):
    """The largest size up to `size` at which every line fits `width`."""
    while size > least and max(measure(s, font, size) for s in strings) > width:
        size -= 0.5
    if max(measure(s, font, size) for s in strings) > width:
        raise ValueError(f"does not fit {width} px at {least}: {strings}")
    return size


def coverage(shape, string, font, size, x, baseline, tracking=0, slope=0.0, squeeze=1.0):
    """Ink 0..1 of one line on a canvas of shape (h, w): left edge of the ink at x, baseline at row `baseline`.
    slope: pixels down per pixel to the right (the line turns with it). squeeze: horizontal scale."""
    h, w = shape[:2]
    f = face(font, round(size * S))
    pen = Image.new("L", (int(measure(string, font, size, tracking) * S) + 8 * S, round(size * S * 2)), 0)
    draw, base = ImageDraw.Draw(pen), round(size * S * 1.4)
    if tracking:
        at = 2.0 * S - f.getbbox(string[0], anchor="ls")[0]
        for i, c in enumerate(string):
            draw.text((at, base), c, 255, f, "ls")
            at += f.getlength(string[i:i + 2]) - f.getlength(string[i + 1:i + 2]) + tracking * S
    else:
        draw.text((2 * S - f.getbbox(string, anchor="ls")[0], base), string, 255, f, "ls")
    turn = np.arctan(slope)
    c, s = np.cos(turn), np.sin(turn)
    # pen point (2 S, base) goes to canvas point (x, baseline)
    m = np.float64([[c * squeeze, -s, 0], [s * squeeze, c, 0]])
    m[:, 2] = np.array([x * S, baseline * S]) - m[:, :2] @ np.array([2 * S, base])
    big = cv2.warpAffine(np.array(pen), m, (w * S, h * S), flags=cv2.INTER_LINEAR)
    return cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA).astype(float) / 255


def grown(ink, radius):
    """The ink widened by `radius` pixels (may be a fraction), soft-edged."""
    if radius <= 0:
        return ink
    h, w = ink.shape
    big = cv2.resize(ink, (w * S, h * S), interpolation=cv2.INTER_LINEAR)
    r = max(1, round(radius * S))
    big = cv2.dilate(big, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2))
    return cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA)


def blurred(ink, radius):
    return cv2.GaussianBlur(ink, (0, 0), radius) if radius > 0 else ink


def shifted(ink, dx, dy):
    return cv2.warpAffine(ink, np.float64([[1, 0, dx], [0, 1, dy]]), ink.shape[::-1])


def paint(a, ink, colour):
    """Lay colour (RGB, or an (h, w, 3) array for shading) over the picture where ink is, alpha included."""
    top = np.clip(ink, 0, 1)[..., None]
    under = a[..., 3:] / 255
    alpha = top + under * (1 - top)
    rgb = np.asarray(colour, float)[..., :3] * top + a[..., :3] * under * (1 - top)
    safe = np.where(alpha > 0, alpha, 1)
    a[..., :3] = np.where(alpha > 0, rgb / safe, a[..., :3])
    a[..., 3:] = alpha * 255


def text(a, string, box, font, size, fill, edge=None, edge_width=1.0, glow=None, glow_width=3.0, glow_strength=1.0,
         shadow=None, shadow_at=(1, 1), align="center", leading=None, tracking=0, shrink=False):
    """Draw lines (split at newline) in box (x0, y0, x1, y1), centred on the capitals from top to bottom. The box
    holds the letters; edge and glow may reach past it. shrink: smaller until it fits instead of an error. Returns the
    ink, for effects of your own."""
    x0, y0, x1, y1 = box
    lines = string.split("\n")
    if shrink:
        size = fit_size(lines, font, size, x1 - x0)
    cap = cap_height(font, size)
    leading = leading or size * 1.1
    baseline = y0 + (y1 - y0 - cap - leading * (len(lines) - 1)) / 2 + cap
    ink = np.zeros(a.shape[:2])
    for line in lines:
        wide = measure(line, font, size, tracking)
        if wide > x1 - x0 + 0.5:
            raise ValueError(f"{line!r} is {wide:.0f} px wide at {size}, the box {x1 - x0}")
        x = {"left": x0, "center": x0 + (x1 - x0 - wide) / 2, "right": x1 - wide}[align]
        ink = np.maximum(ink, coverage(a.shape, line, font, size, x, round(baseline), tracking))
        baseline += leading
    if glow is not None:
        halo = blurred(grown(ink, glow_width / 2), glow_width / 2)
        paint(a, np.clip(halo * glow_strength, 0, 1), glow)
    if shadow is not None:
        paint(a, shifted(grown(ink, edge_width if edge is not None else 0), *shadow_at), shadow)
    if edge is not None:
        paint(a, grown(ink, edge_width), edge)
    paint(a, ink, fill)
    return ink
