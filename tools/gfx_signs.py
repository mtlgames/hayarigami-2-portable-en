#!/usr/bin/env python3
"""Draw the signs that stand in the scenery (door plaque, hospital canopy, gate, gravestone, bus stop, theatre front).

    python -X utf8 tools/gfx_signs.py [KEY ..]

Several pictures are one place at different hours, so the ink is always taken from the old lettering itself. The lettering
is set flat and then laid into the sign's four corners (TL, TR, BR, BL of the text as read). Marks no player can read
(ward arrows, notices on a board, the timetable) stay."""
import functools
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent))
import gfxkit as kit  # noqa: E402

GROUP = "signs"
BOLD = "OldStandard-Bold.ttf"
SIGN = "FiraSansCondensed-Medium.ttf"
WORDS = {"plaque": ("Police History", "Compilation Office"), "canopy": ("Kamone University", "Hospital"),
         "ward": ("Wing 2",), "gate": ("Sumino University",), "bus": ("KOKURA", "YAMA"),
         "grave": ("Soga Family Grave",), "theatre": ("Sennenki Theater Company",), "clinic": ("Aoyama Clinic",),
         "barrier": ("SAFETY", "FIRST")}
S = kit.S


def laid(shape, lines, font, size, corners, leading=None, tracking=0):
    """Ink 0..1 of centred lines set in a flat box as wide and high as the corners' sides, then laid into them."""
    q = np.float64(corners)
    w = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
    h = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
    up = 2 * S
    big = (round(h * up), round(w * up))
    cap = kit.cap_height(font, size)
    leading = leading or size
    base = (h - cap - leading * (len(lines) - 1)) / 2 + cap
    flat = np.zeros(big)
    for line in lines:
        wide = kit.measure(line, font, size, tracking)
        squeeze = min(1.0, w / wide)
        assert squeeze > 0.82, (line, wide, w)
        flat = np.maximum(flat, kit.coverage(big, line, font, size * up, (w - wide * squeeze) / 2 * up, base * up,
                                             tracking * up, squeeze=squeeze))
        base += leading
    src = np.float32([[0, 0], [big[1], 0], [big[1], big[0]], [0, big[0]]])
    m = cv2.getPerspectiveTransform(src, np.float32(q * S))
    out = cv2.warpPerspective(flat.astype(np.float32), m, (shape[1] * S, shape[0] * S), flags=cv2.INTER_LINEAR)
    return cv2.resize(out, (shape[1], shape[0]), interpolation=cv2.INTER_AREA).astype(float)


def poly(shape, corners):
    big = np.zeros((shape[0] * S, shape[1] * S), np.uint8)
    cv2.fillPoly(big, [np.int32(np.rint(np.float64(corners) * S))], 255)
    return cv2.resize(big, (shape[1], shape[0]), interpolation=cv2.INTER_AREA) > 127


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def grey(a):
    return a[..., :3].mean(-1)


def wider(mask, n=1):
    return cv2.dilate(mask.astype(np.uint8), np.ones((2 * n + 1,) * 2, np.uint8)) > 0


def ink(a, mask, share):
    """Mean colour of the darkest (share < 0) or lightest part of the masked pixels."""
    spots = a[mask][:, :3]
    order = np.argsort(spots.sum(1))
    count = max(1, int(len(order) * abs(share)))
    return spots[order[:count] if share < 0 else order[-count:]].mean(0)


def flat(a, area, clean):
    """Fill the area with the face's own colour, a plane through its clean pixels, and their grain."""
    ys, xs = np.nonzero(clean)
    base = np.stack([xs, ys, np.ones(len(xs))], 1)
    plane = np.linalg.lstsq(base, a[ys, xs, :3], rcond=None)[0]
    rest = a[ys, xs, :3] - base @ plane
    ys, xs = np.nonzero(area)
    pick = np.random.default_rng(1).integers(0, len(rest), len(ys))
    a[ys, xs, :3] = np.clip(np.stack([xs, ys, np.ones(len(xs))], 1) @ plane + rest[pick], 0, 255)


# ---- the archive's door -------------------------------------------------------------------------------------------
def plaque(key):
    a = kit.open(key)
    size = a.shape[:2]
    face = poly(size, [(301, 500), (425, 501.2), (425, 524), (301, 521.8)])
    level = grey(a)
    mid = np.median(level[face])
    strokes = face & (level < mid - 4)
    black = ink(a, strokes, -0.35)
    flat(a, face, face & ~wider(strokes) & (np.abs(level - mid) < 7))
    mark = laid(size, WORDS["plaque"], BOLD, 11.5, [(299, 499.3), (427, 501.6), (427, 525.6), (299, 523.3)], 11.5)
    kit.paint(a, np.clip(mark * 1.15, 0, 1), black * 0.6)
    kit.save(a, GROUP, key)


# ---- the hospital -------------------------------------------------------------------------------------------------
# picture: the corners of its canopy's lettering
NEAR = [(35, 128.5), (134.5, 98.5), (134.5, 125.5), (35, 148)]
CANOPY = {"dat_0057": NEAR, "dat_0058": [(40, 119), (134.5, 90), (134.5, 117), (40, 137)], "dat_0059": NEAR}


def canopy(key):
    a = kit.open(key)
    size = a.shape[:2]
    tl, tr, br, bl = corners = np.float64(CANOPY[key])
    old = poly(size, corners)
    face = poly(size, [tl + (-5, 1.5), tr + (13, -4), br + (13, -5), bl + (-5, 0)])
    level = grey(a)
    light, shade = ink(a, old, 0.16), ink(a, old, -0.2)
    low = np.percentile(level[old], 40)
    flat(a, old, face & (np.abs(level - low) < 7))
    mark = laid(size, WORDS["canopy"], BOLD, 11.5, [tl + (1, 1), tr + (-1, 0.5), br + (-1, -1.5), bl + (1, -2)], 10.5)
    kit.paint(a, kit.shifted(mark, 1, 1), shade)
    kit.paint(a, np.clip(mark * 1.2, 0, 1), light)
    kit.save(a, GROUP, key)


def ward(key):
    a = kit.open(key)
    size = a.shape[:2]
    dx = 0 if key == "dat_0060" else 20.5  # the darker two are framed further right
    dy = 0 if key == "dat_0060" else -3
    board = poly(size, rect(int(370 + dx), 88 + dy - (dy < 0), int(406 + dx) + 2 * (dy < 0), 99 + dy + (dy < 0)))
    level = grey(a)
    mid = np.median(level[board])
    strokes = board & (level < mid - (8 if key == "dat_0060" else 3))
    black = ink(a, strokes, -0.3)
    flat(a, board, board & ~wider(strokes))
    mark = laid(size, WORDS["ward"], BOLD, 11,
                [(x + dx, y + dy) for x, y in [(370, 87.6), (409, 87), (409, 98.4), (370, 99)]])
    kit.paint(a, np.clip(mark * 1.15, 0, 1), black)
    kit.save(a, GROUP, key)


# ---- the university's gate ----------------------------------------------------------------------------------------
def gate(key):
    a = kit.open(key)
    size = a.shape[:2]
    face = poly(size, rect(180, 86, 193, 165))
    level = grey(a)
    mid = np.median(level[face])
    strokes = face & (level > mid + 9)
    light = ink(a, strokes, 0.12)
    flat(a, face, face & ~wider(strokes) & (level < mid + 6))
    mark = laid(size, WORDS["gate"], SIGN, 11.5, [(192.5, 85), (192.5, 165), (180, 165), (180, 85)], tracking=0.25)
    kit.paint(a, np.clip(mark * 1.1, 0, 1), light)
    kit.save(a, GROUP, key)


# ---- the grave ----------------------------------------------------------------------------------------------------
def grave(key):
    a = kit.open(key)
    size = a.shape[:2]
    face = poly(size, rect(357, 93, 375, 202))
    around = poly(size, rect(354, 93, 378, 202))
    level = grey(a)
    mid = np.median(level[around])
    strokes = face & (level < mid - 11)
    black = ink(a, strokes, -0.25)
    flat(a, wider(strokes) & face, around & ~wider(strokes) & (np.abs(level - mid) < 16))
    mark = laid(size, WORDS["grave"], BOLD, 12, [(372, 93), (372, 203), (359, 203), (359, 93)])
    kit.paint(a, kit.shifted(mark, -0.7, 0.3), ink(a, around, 0.12))
    kit.paint(a, np.clip(mark * 1.15, 0, 1), black)
    kit.save(a, GROUP, key)


# ---- the bus stop -------------------------------------------------------------------------------------------------
def bus(key):
    a = kit.open(key)
    size = a.shape[:2]
    ys, xs = np.mgrid[0:size[0], 0:size[1]]
    disc = (xs - 283.7) ** 2 + (ys - 68.2) ** 2 < 18.6 ** 2
    band = disc & (ys >= 63) & (ys < 75)
    level = grey(a)
    mid = np.median(level[band])
    black = ink(a, band & (level < mid - 10), -0.3)
    clean = band & (level > mid - 6)
    paper = a[..., :3].copy()
    flat(a, disc, clean)
    top, low = disc & (ys < 58), disc & (ys >= 80)  # the dim caps of the disc, without their small print
    for cap in (top, low):
        a[cap, :3] = a[cap, :3] * 0.3 + np.median(paper[cap], 0) * 0.7
    for string, mid_y in zip(WORDS["bus"], (64.0, 74.2)):
        mark = laid(size, (string,), SIGN, 11, rect(266, mid_y - 6, 302, mid_y + 6))
        kit.paint(a, np.clip(mark * 1.15, 0, 1), black)
    kit.save(a, GROUP, key)


# ---- the theatre --------------------------------------------------------------------------------------------------
def theatre(key):
    a = kit.open(key)
    size = a.shape[:2]
    area = poly(size, [(207, 91), (299, 108), (299, 126), (207, 110.5)])
    level = grey(a)
    mid = np.median(level[area])
    spread = 7 if key == "dat_0227" else 13
    strokes = area & (np.abs(level - mid) > spread)
    light, dark = ink(a, strokes, 0.2), ink(a, strokes, -0.25)
    kit.heal(a, (0, 0, size[1], size[0]), wider(strokes, 2) & wider(area), grow=0, radius=4)
    mark = laid(size, WORDS["theatre"], SIGN, 13, [(185, 91), (322, 114.5), (322, 129), (185, 105.5)], tracking=0.2)
    kit.paint(a, kit.shifted(mark, 1, 1.2), dark)
    kit.paint(a, np.clip(mark * 1.15, 0, 1), light)
    kit.save(a, GROUP, key)


# ---- the clinic ---------------------------------------------------------------------------------------------------
def clinic(key):
    a = kit.open(key)
    size = a.shape[:2]
    area = poly(size, [(93, 88), (171, 68), (171, 82), (93, 101.5)])
    level = grey(a)
    around = poly(size, [(78, 92), (184, 65), (184, 82), (78, 109)])
    mid = np.median(level[around])
    strokes = area & (np.abs(level - mid) > 4)
    light, dark = ink(a, strokes, 0.15), ink(a, strokes, -0.3)
    flat(a, wider(strokes) & area, around & ~wider(strokes) & (np.abs(level - mid) < 9))
    mark = laid(size, WORDS["clinic"], SIGN, 12.5, [(92, 89), (171, 69), (171, 83), (92, 103)], tracking=0.9)
    kit.paint(a, kit.shifted(mark, 0.9, 1), dark * 0.82)
    kit.paint(a, kit.shifted(mark, -0.5, -0.6), light + 18)
    kit.paint(a, mark, light * 0.9)
    kit.save(a, GROUP, key)


# ---- the barrier --------------------------------------------------------------------------------------------------
def barrier(key):
    a = kit.open(key)
    size = a.shape[:2]
    area = poly(size, [(148, 156), (248, 136), (248, 155), (148, 177)])
    cross = poly(size, rect(190, 150, 204, 165))
    level = grey(a)
    strokes = area & ~cross & (a[..., 2] > 90)
    light = ink(a, strokes, 0.4)
    kit.heal(a, (0, 0, size[1], size[0]), wider(strokes) & ~cross, grow=0, radius=4)

    def along(x0, x1):  # the line the sign's lettering runs on
        def y(x):
            return 165.5 - 0.215 * (x - 158.5)
        return [(x0, y(x0) - 7.5), (x1, y(x1) - 7.5), (x1, y(x1) + 7.5), (x0, y(x0) + 7.5)]

    for string, x0, x1 in (("SAFETY", 147, 189), ("FIRST", 207, 248)):
        mark = laid(size, (string,), SIGN, 14.5, along(x0, x1), tracking=0.4)
        kit.paint(a, mark, light)
    kit.save(a, GROUP, key)


DRAW = {"dat_0052": plaque, **dict.fromkeys(CANOPY, canopy), "dat_0060": ward, "dat_0061": ward, "dat_0062": ward,
        "dat_0099": gate, "dat_0100": gate, "dat_0109": bus, "dat_0208": grave, "dat_0225": theatre,
        "dat_0226": theatre, "dat_0227": theatre, "dat_0288": clinic, "dat_0351": barrier}
DRAW = {key: functools.partial(how, key) for key, how in DRAW.items()}


def main():
    for key in sys.argv[1:] or DRAW:
        DRAW[key]()


if __name__ == "__main__":
    main()
