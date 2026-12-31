"""English lettering for the cards, maps, signs, covers, cans, boxes and lists in scene pictures -> gfx/out/props/.

    python -X utf8 tools/gfx_props.py [KEY ..]

Wording is the DS version's (its tools/gfx_props.py); the PSP pictures show more print, which is translated where it
can be read at 1:1. Only the old strokes are masked and filled, so the thing itself stays as drawn.
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.append(str(Path(__file__).resolve().parent))
import gfxkit as kit  # noqa: E402

BOLD, BOOK, SANS = "OldStandard-Bold.ttf", "OldStandard-Regular.ttf", "FiraSans-Medium.ttf"
NARROW, HAND = "FiraSansCondensed-Medium.ttf", "CaveatBrush.ttf"
S = kit.S

WORDS = {
    "letter": ["ALWAYS", "WATCHING", "YOU"],
    "nameplate": "Miyamoto",
    "caution": "CAUTION",
    "prefectures": {"tokyo": "Tokyo", "yamanashi": "Yamanashi", "kanagawa": "Kanagawa", "chiba": "Chiba",
                    "shizuoka": "Shizuoka"},
    "title": ("Welcome to", "TOKOYO ISLAND!"),
    "artroom": "Art Room",
    "dream": ("Dream Diviner", "Mai Miyamoto"),
    "assembly": ("Metropolitan", "Assemblyman", "Atsushi Miyamoto"),
    "press": ("Toto Sports", "Editorial", "Reporter", "Keizo Ochiai", "Cell"),
    "cans": ("Tea", "Black Tea Story", "Vitamin"),
    "list": ("Investigators", "No.", "Name", "Phone Number", "Address", "Tokyo"),
    "people": ["Takafumi Oki", "Sei Maekawa", "Kazushi Nogami", "Yoshiki Miyaoka", "Yuta Wada", "Hinako Misono",
               "Tokuhiro Hasegawa", "Takumi Manabe"],
    "cooling": ("Cooling", "Sheets", "Cools Fast!", "For Fever or Refreshing", "Adult", "12", "Hours"),
    "novel": (("The Long", "Absence of", "the Dead"),
              ("They rise and devour, craving life", "A genius's tale of the restless dead"), "Kakizaki"),
    "crimes": (("The World's", "Most Brutal", "Crimes:"), "– Modern Era –", "Brutal Crimes: Modern Era"),
    "doctor": ("Masazumi", "Aoyama"),
    "storeroom": "Evidence Storeroom",
    "police": ("Metropolitan", "Police"),
    "badge": ("Officer", "Soichiro", "Kogure", "TOKYO"),
    "exit": "EXIT",
}


# ---------------------------------------------------------------- taking the old lettering out

def region(a, area):
    """Booleans of a rect (x0, y0, x1, y1) or a polygon [(x, y), ..]."""
    m = np.zeros(a.shape[:2], np.uint8)
    if isinstance(area, tuple):
        x0, y0, x1, y1 = area
        m[max(y0, 0):y1, max(x0, 0):x1] = 1
    else:
        cv2.fillPoly(m, [np.array(area, np.int32)], 1)
    return m.astype(bool)


def rgb8(a):
    return np.clip(np.rint(a[..., :3]), 0, 255).astype(np.uint8)


def strokes(a, area, kind, t, k):
    """Pixels of area darker ("dark"), lighter ("light") or either ("both") than what is around them by more than t;
    kind may be a function of the int RGB array."""
    rgb = rgb8(a)
    if callable(kind):
        return kind(rgb.astype(int)) & region(a, area)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    box = cv2.getStructuringElement(cv2.MORPH_RECT, (k, k))
    dark = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, box).astype(int) - gray > t
    light = gray.astype(int) - cv2.morphologyEx(gray, cv2.MORPH_OPEN, box) > t
    return {"dark": dark, "light": light, "both": dark | light}[kind] & region(a, area)


def fill(a, mask, radius=3, grain=1.0, seed=1):
    """Inpaint mask and give the filled pixels the grain of their surroundings."""
    if not mask.any():
        return
    rgb = rgb8(a)
    new = cv2.inpaint(rgb, mask.astype(np.uint8), radius, cv2.INPAINT_TELEA).astype(float)
    ring = cv2.dilate(mask.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & ~mask
    rough = rgb.astype(float).mean(-1) - cv2.medianBlur(rgb, 3).astype(float).mean(-1)
    sigma = min(6.0, float(np.median(np.abs(rough[ring]))) * 1.5) if ring.any() else 0
    noise = np.random.default_rng(seed).normal(0, sigma * grain, mask.shape)
    a[mask, :3] = np.clip(new + noise[..., None], 0, 255)[mask]


def wipe(a, area, kind="dark", t=30, k=9, grow=1, radius=3, grain=1.0):
    m = strokes(a, area, kind, t, k)
    if grow:
        m = cv2.dilate(m.astype(np.uint8), np.ones((2 * grow + 1,) * 2, np.uint8)).astype(bool) & region(a, area)
    fill(a, m, radius, grain)


def surface(a, area, clean, degree=2, grain=1.5, seed=1):
    """Repaint a panel (booleans) with a smooth fit through the pixels of it that `clean` accepts."""
    rgb = a[..., :3].copy()
    y, x = np.mgrid[0:a.shape[0], 0:a.shape[1]] / 100
    terms = np.stack([x ** i * y ** (n - i) for n in range(degree + 1) for i in range(n + 1)], -1)
    ok = area & clean(rgb8(a).astype(int))
    use = ok
    for _ in range(4):
        k = np.linalg.lstsq(terms[use], rgb[use], rcond=None)[0]
        miss = np.abs(terms @ k - rgb).sum(2)
        use = ok & (miss < max(18, np.percentile(miss[use], 80)))
    out = terms @ k + np.random.default_rng(seed).normal(0, grain, (*a.shape[:2], 1))
    a[area, :3] = np.clip(out, 0, 255)[area]


def strip(a, rect, grain=2.0, seed=1):
    """Repaint an upright strip: each column runs from its colour just above the strip to its colour just below, so a
    spine's edges and shading run straight through. From a picture edge only the other end is used."""
    x0, y0, x1, y1 = rect
    below = np.median(a[y1:y1 + 3, x0:x1, :3], 0)
    above = np.median(a[y0 - 2:y0, x0:x1, :3], 0) if y0 >= 2 else below
    t = np.linspace(0, 1, y1 - y0)[:, None, None]
    out = above[None] * (1 - t) + below[None] * t
    out += np.random.default_rng(seed).normal(0, grain, (y1 - y0, x1 - x0, 1))
    a[y0:y1, x0:x1, :3] = np.clip(out, 0, 255)


def rowfill(a, rect, t=14, k=9, seed=1, ref=None):
    """For a ruled table under a band of light: the paper under the strokes is what the rows and columns of the clean
    paper round it predict (a rank-2 completion, so the band and the shade to the right run through), with speckle
    from the same row. ref: (x0, x1) of empty paper in the same rows, to learn the band from."""
    x0, y0, x1, y1 = rect
    m = strokes(a, rect, "dark", t, k)
    m = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & region(a, rect)
    if (~m[y0:y1, x0:x1]).mean() < 0.25:  # a narrow cell that is nearly all strokes: the lighter part is the paper
        cell = a[y0:y1, x0:x1, :3].sum(2)
        m[y0:y1, x0:x1] = cell < np.percentile(cell, 70)
    lo, hi = (min(x0, ref[0]), max(x1, ref[1])) if ref else (x0, x1)
    wide, mask = a[y0:y1, lo:hi, :3].copy(), m[y0:y1, lo:hi]
    paper = np.empty_like(wide)
    for c in range(3):
        v = wide[..., c].copy()
        v[mask] = np.median(v[~mask])
        for _ in range(40):
            u, s, w = np.linalg.svd(v, full_matrices=False)
            low = (u[:, :2] * s[:2]) @ w[:2]
            v[mask] = low[mask]
        paper[..., c] = low
    rng = np.random.default_rng(seed)
    rest = wide - paper
    grain = np.zeros_like(wide)
    for y in range(y1 - y0):
        pool = rest[y][~mask[y]]
        if len(pool):
            grain[y] = pool[rng.integers(0, len(pool), hi - lo)]
    out = np.clip(paper + grain, 0, 255)
    a[y0:y1, lo:hi, :3][mask] = out[mask]


# ---------------------------------------------------------------- lettering

def put(a, string, centre, size, fill_, font=NARROW, angle=0.0, width=0, edge=None, edge_width=1.0, stretch=1.0,
        strength=1.0, weight=0.0, soft=0.0):
    """One line, capitals centred on `centre`, baseline at `angle` degrees clockwise; squeezed to `width` if wider."""
    f = kit.face(font, round(size * S))
    left, top, right, bottom = f.getbbox(string, anchor="ls")
    pad = 4 * S
    pen = Image.new("L", (right - left + 2 * pad, round(size * S * 1.8) + 2 * pad), 0)
    base = pad + round(size * S * 1.25)
    ImageDraw.Draw(pen).text((pad - left, base), string, 255, f, "ls")
    cap = kit.cap_height(font, size) * S
    sx = min(1.0, width * S / (right - left)) if width else 1.0
    r = math.radians(angle)
    u = np.array([math.cos(r), math.sin(r)]) * sx
    v = np.array([-math.sin(r), math.cos(r)]) * stretch
    mid = np.array([pad + (right - left) / 2, base - cap / 2])
    origin = np.array(centre, float) * S - u * mid[0] - v * mid[1]
    matrix = np.float64([[u[0], v[0], origin[0]], [u[1], v[1], origin[1]]])
    h, w = a.shape[:2]
    big = cv2.warpAffine(np.array(pen), matrix, (w * S, h * S), flags=cv2.INTER_LINEAR)
    ink = cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA).astype(float) / 255
    if weight:
        ink = kit.grown(ink, weight)
    ink = kit.blurred(ink, soft)
    solid = a[..., 3] > 0
    if edge is not None:
        kit.paint(a, np.clip(kit.grown(ink, edge_width) * 1.2, 0, 1) * solid * strength, edge)
    kit.paint(a, np.clip(ink * 1.15, 0, 1) * solid * strength, fill_)
    return ink


# ---------------------------------------------------------------- the stalker's letter

# centre of every ruled box (いつも, 見, て, いる) in reading order, with the width of the original box
BOXES = [(213, 27, 15), (99, 65, 31), (369, 101, 19), (158, 174, 38), (106, 210, 20), (227, 220, 18),
         (392, 224, 19), (275, 264, 31), (7, 317, 17), (208, 349, 39), (155, 385, 19), (276, 394, 18),
         (326, 439, 31), (94, 488, 39), (41, 525, 20), (161, 533, 18), (328, 536, 18), (212, 576, 31)]


def dat_0211(a):
    old = a.copy()
    rng = np.random.default_rng(7)
    angle = 11.0
    for n, (cx, cy, was) in enumerate(BOXES):
        word = WORDS["letter"][n % 3]
        wide = max(kit.measure(word, HAND, 17) + 7, was + 4)
        high = 21
        cx = max(cx, wide / 2 + 1)
        r = math.radians(angle)
        u, v = np.array([math.cos(r), math.sin(r)]), np.array([-math.sin(r), math.cos(r)])
        pts = [np.array([cx, cy]) + u * sx * wide / 2 + v * sy * high / 2
               for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        big = np.zeros((a.shape[0] * S, a.shape[1] * S), np.uint8)
        cv2.fillPoly(big, [(np.array(pts) * S).round().astype(np.int32)], 255)
        paper = cv2.resize(big, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA) / 255
        # the paper's own colour: the brighter pixels round about
        y0, y1, x0, x1 = max(cy - 25, 0), min(cy + 25, a.shape[0]), max(int(cx) - 40, 0), min(int(cx) + 40, 452)
        near = old[y0:y1, x0:x1, :3].reshape(-1, 3)
        light = near.sum(1)
        tone = near[(light > np.percentile(light, 70)) & (light < np.percentile(light, 92))].mean(0)
        shade = tone + rng.normal(0, 7, (*a.shape[:2], 1))
        solid = a[..., 3] > 0
        kit.paint(a, paper * solid, np.clip(shade, 0, 255))
        line = np.zeros_like(big)
        cv2.polylines(line, [(np.array(pts) * S).round().astype(np.int32)], True, 255, round(1.4 * S))
        rule = cv2.resize(line, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA) / 255
        kit.paint(a, rule * solid, (20, 22, 26))
        put(a, word, (cx, cy), 17, (14, 16, 20), font=HAND, angle=angle, weight=0.25)


# ---------------------------------------------------------------- name plate, stickers, rooms

def _nameplate(a):
    # the white band behind the name: each row from its own colour either side of the old characters
    left, right = np.median(a[140:151, 144:147, :3], 1), np.median(a[140:151, 173:176, :3], 1)
    t = np.linspace(0, 1, 26)[None, :, None]
    grain = np.random.default_rng(1).normal(0, 1.5, (11, 26, 1))
    a[140:151, 147:173, :3] = np.clip(left[:, None] * (1 - t) + right[:, None] * t + grain, 0, 255)
    put(a, WORDS["nameplate"], (160, 145.8), 11, (24, 22, 20), font=SANS)


dat_0216 = dat_0217 = _nameplate


def dat_0221(a):
    for head, centre, slope in [((328, 23, 347, 30), (337.6, 26.5), 1.0), ((429, 16, 449, 24), (438.6, 19.3), 2.0)]:
        surface(a, region(a, head), lambda c: (c[..., 1] > 170) & (c[..., 2] > 130), degree=1, grain=2)
        put(a, WORDS["caution"], centre, 7.4, (84, 46, 6), font=NARROW, angle=slope, width=18.5, weight=0.1)


def dat_0519(a):
    paper = region(a, [(0, 55), (60, 51), (73, 75), (0, 81)])
    wipe(a, [(0, 55), (65, 52), (68, 75), (0, 80)], lambda c: (c[..., 2] < 140) & (c.sum(2) > 150) & paper,
         grow=1)
    put(a, WORDS["artroom"], (32, 66.5), 14.5, (150, 100, 40), font=BOLD, angle=-3.5, width=60, stretch=1.15)


def dat_0672(a):
    plate = region(a, [(0, 108), (74, 116), (74, 131), (0, 122)])
    surface(a, plate, lambda c: c.sum(2) > 300, degree=2, grain=3)
    put(a, WORDS["storeroom"], (37.5, 120), 11, (14, 14, 14), angle=6.3, width=71, stretch=1.12)


def dat_0675(a):
    wipe(a, [(244, 68), (268, 62), (270, 80), (250, 90), (245, 86)], "light", t=18, k=9)
    put(a, WORDS["exit"], (258.5, 76), 12.5, (235, 255, 232), font=SANS, angle=-21)


# ---------------------------------------------------------------- maps

BLACK, WHITE = (12, 10, 10), (240, 238, 230)


def _map_ink(rgb):
    """A map label: its black strokes (the roads' edges are bluer), two pixels round them, and the white of its halo a
    little further out."""
    gray = rgb.sum(2) // 3
    spread = rgb.max(2) - rgb.min(2)
    dark = ((gray < 120) & (spread < 36) & (rgb[..., 2] - rgb[..., 0] < 16)).astype(np.uint8)
    near = cv2.dilate(dark, np.ones((5, 5), np.uint8)).astype(bool)
    wider = cv2.dilate(dark, np.ones((9, 9), np.uint8)).astype(bool)
    return near | wider & (gray > 165) & (spread < 40)


def dat_0254(a):
    names = WORDS["prefectures"]
    ground = (200, 196, 180)
    for key, rect, centre in [("tokyo", (172, 4, 197, 15), (185, 9.5)), ("yamanashi", (60, 22, 84, 35), (72, 28.5)),
                              ("kanagawa", (159, 58, 190, 70), (175, 64)), ("chiba", (285, 40, 309, 52), (297, 46.5)),
                              ("shizuoka", (11, 126, 35, 138), (24, 132))]:
        wipe(a, rect, lambda c: c.sum(2) < 300, grow=1, radius=3)
        put(a, names[key], centre, 11, (10, 8, 8), font=BOLD, edge=ground, edge_width=0.9)


ISLAND = [  # words, box of the old label, centre, angle, colour, halo
    ("Tokoyo Island", (64, 123, 119, 134), (91, 128.5), 0, "ink", "sea"),
    ("Tourist Association", None, (91, 139), 0, "ink", "sea"),
    ("Ferry Terminal", (344, 55, 399, 67), (371, 60.5), 0, "ink", "sand"),
    ("Fishing Co-op", (270, 77, 317, 89), (293, 82.5), 0, "ink", "sand"),
    ("Police Box", (268, 108, 302, 120), (285, 114), 0, "ink", "sand"),
    ("Post Office", (319, 132, 359, 142), (338, 136.5), 0, "ink", "sand"),
    ("Junior High School", (366, 164, 397, 173), (407, 166.5), 0, "ink", "sand"),
    ("Elementary School", (335, 171, 367, 181), (352, 178), 0, "ink", "sand"),
    ("Shrine", (96, 175, 142, 186), (119, 180.5), 3, "ink", "sand"),
    ("Lookout", (70, 199, 100, 208), (85, 203), 2, "ink", "sand"),
    ("Lighthouse", (22, 210, 56, 222), (38, 216), 0, "ink", "sea"),
    ("Hiking Trail", (111, 211, 156, 228), (134, 219), 9, "ink", "sea"),
    ("Cape", (327, 212, 353, 222), (340, 217), 0, "ink", "sand"),
]


def _title(a):
    r, g, b = (a[..., i] for i in range(3))
    sea = (b - r > 30) & (g - r > 20) & (g > 100)
    heads = region(a, [(50, 58), (54, 49), (70, 45), (86, 49), (96, 60), (50, 60)])
    heads |= region(a, [(112, 56), (118, 48), (132, 45), (146, 50), (150, 60), (112, 60)])
    area = region(a, [(5, 41), (22, 28), (45, 20), (65, 8), (115, 8), (160, 20), (190, 37), (184, 57), (172, 57),
                      (158, 48), (128, 43), (96, 45), (68, 45), (40, 48), (18, 57), (7, 52)])
    old = (area & ~sea & ~heads).astype(np.uint8)
    old = cv2.dilate(old, np.ones((3, 3), np.uint8)).astype(bool) & area & ~heads
    source = a.copy()
    ys, xs = np.nonzero(old)
    a[ys, xs, :3] = source[ys, 190 + (xs + 3 * (ys // 7)) % 56, :3]  # clean dotted sea to the right
    top, main = WORDS["title"]

    def arch(string, font, size, mid, base, bend, colour, width):
        widths = [kit.face(font, round(size * S)).getlength(c) / S + 0.6 for c in string]
        k = min(1.0, width / sum(widths))
        x = mid - sum(widths) * k / 2
        spots = []
        for c, w in zip(string, widths):
            cx = x + w * k / 2
            spots.append((c, (cx, base + bend * (cx - mid) ** 2), math.degrees(math.atan(2 * bend * (cx - mid)))))
            x += w * k
        for c, centre, angle in spots:  # edges first so no letter's edge covers its neighbour
            if c != " ":
                put(a, c, centre, size, (18, 8, 8), font=font, angle=angle, edge=(18, 8, 8), edge_width=1.8,
                    width=size * k)
        for c, centre, angle in spots:
            if c != " ":
                put(a, c, centre, size, colour, font=font, angle=angle, width=size * k)

    arch(top, BOLD, 13, 92, 13, 0.0016, (252, 252, 252), 90)
    arch(main, BOLD, 20, 96, 32, 0.0019, (232, 52, 8), 174)


def dat_0255(a):
    _title(a)
    dark = lambda c: c.sum(2) < 290  # noqa: E731
    for words, box, *_ in ISLAND:
        if box:
            wipe(a, box, dark, grow=1)
    wipe(a, (0, 176, 12, 188), dark)  # half a label cut off by the edge
    wipe(a, (470, 63, 480, 74), dark)
    red = lambda c: (c[..., 0] - c[..., 1] > 35) & (c[..., 1] < 150)  # noqa: E731
    wipe(a, [(170, 115), (203, 97), (210, 107), (178, 125)], red)                        # boat route
    wipe(a, [(342, 104), (377, 88), (392, 98), (348, 119)], lambda c: c.sum(2) < 390)    # the street's two lines
    wipe(a, [(247, 192), (262, 178), (283, 170), (287, 180), (268, 188), (254, 200)], dark)  # beach
    wipe(a, (278, 234, 309, 249), lambda c: (c[..., 0] < 100) & (c.sum(2) < 400))        # swimming area

    colours = {"ink": (26, 12, 6), "sand": (214, 204, 180), "sea": (170, 216, 216)}
    for words, _, centre, angle, ink, halo in ISLAND:
        put(a, words, centre, 11, colours[ink], angle=angle, edge=colours[halo], edge_width=1.1)
    for words, centre, angle, ink, halo in [
            ("Boat Route", (189, 110), -28, (170, 25, 5), "sea"),
            ("Shopping Street", (372, 104), -18, colours["ink"], "sand"),
            ("Beach", (266, 185), -33, colours["ink"], "sea"),
            ("Swimming Area", (291, 236), -10, (0, 48, 125), "sea")]:
        put(a, words, centre, 11, ink, angle=angle, edge=colours[halo], edge_width=1.1)


def _sea(a, rect, dy):
    """A label lying on open sea: everything in it that is not sea takes the sea dy rows away."""
    r, g = a[..., 0], a[..., 1]
    m = (~((g - r > 45) & (a[..., :3].sum(-1) < 400))).astype(np.uint8)
    m = cv2.dilate(m, np.ones((3, 3), np.uint8)).astype(bool) & region(a, rect)
    ys, xs = np.nonzero(m)
    a[ys, xs, :3] = a[ys + dy, xs, :3].copy()


def dat_0611(a):
    _sea(a, (186, 69, 264, 86), 19)    # ディスティニーランド (including ィ over water)
    _sea(a, (217, 54, 249, 69), -9)    # 東京 above it
    _sea(a, (158, 128, 200, 144), 16)  # 東京湾
    for rect in [(137, 8, 164, 21), (231, 11, 257, 24), (116, 123, 142, 136), (0, 224, 38, 241), (93, 263, 147, 278), (208, 361, 238, 377),
                 (227, 402, 264, 419), (27, 463, 56, 478), (11, 493, 52, 508), (187, 630, 227, 649)]:
        wipe(a, rect, _map_ink, grow=0)
    # Restore road/coastline at (173..186, 69..85) without smearing blur: clone clean coast/road from just above/below
    for y in range(69, 85):
        src_y = 67 - (y - 69) // 3 if y < 77 else 86 + (y - 77) // 3
        a[y, 173:186, :3] = a[src_y, 173:186, :3].copy()
    wipe(a, (0, 0, 64, 15), lambda c: c.sum(2) < 250, grow=1)
    wipe(a, (0, 145, 46, 170), lambda c: c.sum(2) < 260, grow=1)
    names = WORDS["prefectures"]
    put(a, names["tokyo"], (31, 8), 15, (10, 8, 8), font=BOLD, edge=(228, 225, 214), edge_width=1.0)
    put(a, names["kanagawa"], (29, 156), 13.5, (10, 8, 8), font=BOLD, edge=(228, 225, 214), edge_width=1.0, width=58)
    for words, centre in [("Tokyo", (150, 14)), ("Ichikawa", (242, 17)), ("Tokyo", (232, 62)),
                          ("Destinyla...", (232, 76)), ("Yokohama", (123, 129)), ("Tokyo Bay", (178, 136)),
                          ("Sagami Bay", (32, 233)), ("Miura Peninsula", (120, 271)), ("Tateyama", (223, 370)),
                          ("Cape Nojima", (229, 411)), ("Oshima", (39, 470)), ("Mt. Mihara", (33, 501)),
                          ("Tokoyo Island", (207, 639))]:
        put(a, words, centre, 11.5, BLACK, edge=WHITE, edge_width=1.3)


# ---------------------------------------------------------------- cards

def dat_0543(a):
    wipe(a, [(170, 89), (207, 80), (211, 94), (175, 104)], t=14, k=11)  # 夢占い師 (the rule under it stays)
    wipe(a, [(230, 72), (291, 64), (297, 77), (236, 92)], t=14, k=13)   # 宮本舞
    title, name = WORDS["dream"]
    put(a, title, (188, 92), 11, (30, 30, 30), font=BOOK, angle=-12.3, width=58, weight=0.15)
    put(a, name, (264, 75.5), 13, (14, 14, 14), font=BOLD, angle=-12.3, width=84)


def dat_0549(a):
    wipe(a, [(170, 7), (239, 25), (235, 40), (167, 20)], t=18, k=11)     # 都議会議員
    wipe(a, [(215, 63), (300, 87), (292, 114), (207, 86)], t=25, k=15)   # 宮本篤
    first, second, name = WORDS["assembly"]
    put(a, first, (204, 20), 12, (22, 22, 22), font=BOLD, angle=15)
    put(a, second, (200.5, 33), 12, (22, 22, 22), font=BOLD, angle=15)
    put(a, name, (252, 89), 14, (12, 12, 12), font=BOLD, angle=15.5, width=110)


def dat_0614(a):
    firm, editorial, reporter, name, cell = WORDS["press"]
    wipe(a, [(24, 27), (80, 36), (80, 47), (23, 39)], t=25, k=9)    # 東東スポーツ
    rule = np.zeros((a.shape[0] * S, a.shape[1] * S), np.uint8)     # the rule under it, drawn again
    cv2.line(rule, (23 * S, round(39.2 * S)), (82 * S, round(47.4 * S)), 255, S, cv2.LINE_AA)
    kit.paint(a, cv2.resize(rule, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA) / 255, (40, 40, 42))
    wipe(a, (36, 73, 66, 95), t=20, k=9)                            # 編集部 記者
    wipe(a, [(70, 76), (131, 84), (130, 107), (69, 99)], t=20, k=11)  # reading and name
    wipe(a, [(31, 127), (47, 129), (46, 138), (31, 136)], t=12, k=9)  # 携帯
    put(a, firm, (51.5, 34), 11, (10, 10, 10), font=BOLD, angle=8, width=56)
    put(a, editorial, (50, 79.5), 9.5, (48, 48, 48), font=SANS, angle=5.5, width=32)
    put(a, reporter, (49, 89), 9.5, (48, 48, 48), font=SANS, angle=5.5, width=32)
    put(a, name, (101.5, 92), 11.5, (10, 10, 10), font=SANS, angle=6.5, width=64)
    put(a, cell, (39, 133), 7.5, (40, 40, 40), font=NARROW, angle=8)


def dat_0641(a):
    wipe(a, [(62, 230), (68, 228), (112, 252), (106, 264), (60, 243)], "dark", t=25, k=11)
    for string, centre in zip(WORDS["doctor"], [(87, 234), (81, 245)]):
        put(a, string, centre, 11, (10, 10, 14), font=BOLD, angle=23)


def dat_0674(a):
    officer, given, family, tokyo = WORDS["badge"]
    panel = region(a, [(52.5, 74), (101.5, 80), (97.5, 111), (48, 105)])
    surface(a, panel, lambda c: (c.sum(2) > 420) & (c[..., 2] - c[..., 0] < 40), degree=1, grain=2)
    navy = (20, 22, 38)
    put(a, officer, (75.5, 83.5), 10.5, navy, font=BOLD, angle=8)
    put(a, given, (74, 94), 11.5, navy, font=BOLD, angle=8, width=46)
    put(a, family, (72.8, 104.5), 11.5, navy, font=BOLD, angle=8, width=46)
    ribbon = region(a, [(27, 243), (69, 246), (69, 256), (27, 252)])
    surface(a, ribbon, lambda c: (c[..., 0] > 140) & (c[..., 0] - c[..., 2] > 40), degree=1, grain=7)
    put(a, tokyo, (48, 249.5), 9.5, (62, 42, 10), font=BOLD, angle=5)


# ---------------------------------------------------------------- police notebook

def dat_0673(a):
    for rect in [(221, 60, 247, 79), (233, 84, 261, 104), (248, 109, 274, 134)]:
        wipe(a, rect, "light", t=28, k=11)
    gold = (232, 214, 160)
    first, second = WORDS["police"]
    put(a, first, (252, 96), 13, gold, font=BOLD, angle=62, width=82)
    put(a, second, (236, 102), 13, gold, font=BOLD, angle=62)


# ---------------------------------------------------------------- the investigators' list

INK = (12, 10, 10)


def _staff(a, rows, names):
    for k, ((y0, y1), name) in enumerate(zip(rows, names)):
        rowfill(a, (151, y0, 232 if k < 6 else 244, y1), seed=k, ref=(84, 144))  # no further than the old name
        rowfill(a, (443, y0, 480, y1), t=9, seed=k + 20, ref=(410, 436) if k > 7 else None)
        y = (y0 + y1) / 2 + 0.3
        _left(a, name, 155, y, 12)
        _left(a, WORDS["list"][5], 446, y, 11.5)


def _left(a, string, x, y, size, width=0):
    wide = kit.measure(string, NARROW, size)
    if width:
        wide = min(wide, width)
    put(a, string, (x + wide / 2, y), size, INK, width=width, weight=0.22)


def dat_0575(a):
    title, number, name, phone, address, _ = WORDS["list"]
    rowfill(a, (75, 3, 168, 19), t=22, k=11, ref=(20, 70))
    for k, rect in enumerate([(77, 23, 112, 39), (151, 23, 184, 39), (297, 23, 413, 39), (443, 23, 480, 39)]):
        rowfill(a, rect, t=10, seed=40 + k)
    _left(a, title, 79, 12.5, 12)
    for string, x, width in [(number, 79, 0), (name, 155, 0), (phone, 299, 0), (address, 444, 35)]:
        _left(a, string, x, 31.5, 12, width)
    _staff(a, [(42, 57), (60, 75), (78, 93), (96, 111), (114, 129), (132, 147)], WORDS["people"][:6])


def dat_0669(a):
    _staff(a, [(6, 20), (24, 39), (42, 57), (60, 75), (78, 93), (96, 111), (114, 129), (132, 147)], WORDS["people"])


# ---------------------------------------------------------------- cans, box, books

def dat_0573(a):
    tea, black_tea, vitamin = WORDS["cans"]
    for x0, x1 in [(34, 53), (76, 96)]:
        wipe(a, (x0, 45, x1, 82), lambda c: (c.sum(2) < 250), grow=1)
        put(a, tea, ((x0 + x1) / 2, 63), 14, (30, 30, 8), font=BOLD, edge=(196, 214, 170), edge_width=1.0, width=25)
    wipe(a, (111, 49, 153, 63), lambda c: c.sum(2) > 470, grow=1)
    put(a, black_tea, (131.5, 56), 9, (248, 244, 228), font=NARROW, width=40, edge=(112, 92, 58), edge_width=0.8)
    wipe(a, (205, 68, 241, 79), lambda c: (c.sum(2) > 500), grow=1)
    put(a, vitamin, (222.5, 73.5), 10, (250, 248, 240), font=NARROW, edge=(120, 50, 40), edge_width=1.0)


def dat_0612(a):
    cooling, sheets, fast, fever, adult, twelve, hours = WORDS["cooling"]
    # the big title, on the light blue left of the white arc
    title = region(a, [(0, 37), (13, 39), (25, 42), (28, 52), (28, 70), (26, 90), (22, 110), (17, 128), (11, 143),
                       (5, 158), (0, 167)])
    surface(a, title, lambda c: (c[..., 2] - c[..., 0] > 60) & (c[..., 1] > 100) & (c[..., 1] < 185), degree=1,
            grain=2)
    white, deep = (244, 246, 252), (28, 40, 116)
    put(a, cooling, (21.5, 80), 15, white, font=SANS, angle=101, edge=deep, edge_width=1.5)
    put(a, sheets, (10.5, 85), 15, white, font=SANS, angle=101, edge=deep, edge_width=1.5)
    wipe(a, [(95, 48), (113, 52), (87, 182), (67, 178)], lambda c: c[..., 2] > 75, grow=1)  # the yellow band
    put(a, fast, (90.5, 114), 15, (30, 48, 138), font=SANS, angle=101, width=124)
    wipe(a, [(81, 51), (94, 53), (74, 131), (61, 128)], lambda c: c[..., 0] > 135, grow=1)  # small white print
    put(a, fever, (77.5, 91), 8.5, (240, 242, 250), font=NARROW, angle=102, width=80)
    bubble = np.zeros(a.shape[:2], np.uint8)
    cv2.ellipse(bubble, (56, 100), (9, 17), 12, 0, 360, 1, -1)  # 大人用
    surface(a, bubble.astype(bool), lambda c: c.sum(2) > 620, degree=1, grain=1)
    put(a, adult, (56, 100), 11, deep, font=SANS, angle=102, width=30)
    red = region(a, [(40.5, 136.5), (69.5, 142), (62.5, 174), (33.5, 168)])
    surface(a, red, lambda c: (c[..., 0] > 100) & (c[..., 1] < 60), degree=1, grain=2)
    put(a, twelve, (58.5, 156), 17, white, font=SANS, angle=102)
    put(a, hours, (45.5, 154), 11, white, font=SANS, angle=102)


def dat_0578(a):
    """Spine titles, read from top to bottom."""
    for k, (rect, words, centre, size, colour, wide) in enumerate([
            ((2, 0, 13, 74), "Introduction", (7, 37), 9.5, (150, 160, 170), 68),
            ((33, 0, 47, 78), "Secrets of Astrology", (39.5, 39), 9.5, (212, 210, 200), 74),
            ((101, 21, 112, 82), "Fortunes 3", (108.3, 51), 10, (30, 34, 44), 57),
            ((114, 21, 125, 82), "Fortunes 2", (120.5, 51), 10, (30, 34, 44), 57),
            ((127, 21, 138, 82), "Fortunes 1", (134, 51), 10, (30, 34, 44), 57),
            ((262, 0, 283, 80), "Law of Destiny", (273.5, 39.5), 12, (232, 232, 226), 76),
            ((320, 2, 344, 74), "Astrology", (332.5, 37), 16, (30, 28, 28), 66),
            ((360, 0, 380, 70), "Psychology", (370, 34), 10.5, (24, 22, 22), 62),
            ((386, 0, 402, 82), "Psychology Bible 2", (395.3, 40), 9.5, (34, 46, 100), 76),
            ((405, 3, 430, 84), "The Art of Good Luck", (420.5, 42), 11, (232, 232, 236), 76),
            ((439, 0, 455, 94), "Key to the Heart's Door", (446.5, 46), 9.5, (70, 50, 40), 89)]):
        strip(a, rect, seed=k)
        put(a, words, centre, size, colour, font=NARROW, angle=90, width=wide, weight=0.1)
    strip(a, (144, 0, 162, 77), seed=20)
    put(a, "Astrology", (153, 37), 13, (240, 240, 234), font=NARROW, angle=90, width=72, edge=(70, 74, 82),
        edge_width=0.9)
    wipe(a, (243, 0, 255, 82), "both", t=18, k=7)
    put(a, "Road to Success", (249, 41), 9.5, (216, 190, 150), angle=90, width=78, edge=(60, 50, 44),
        edge_width=0.7)
    wipe(a, (469, 0, 480, 105), "light", t=20, k=9)
    put(a, "Divination Encyclopedia", (475, 52), 9.5, (226, 224, 232), angle=90, width=100, edge=(50, 46, 60),
        edge_width=0.7)


def dat_0613(a):
    lines, blurb, author = WORDS["novel"]
    wipe(a, [(311, 0), (333, 0), (316, 73), (295, 68)], lambda c: c.sum(2) < 430, grow=1)
    wipe(a, [(281, 37), (299, 41), (284, 96), (264, 90)], lambda c: c.sum(2) < 430, grow=1)
    for words, centre, wide in zip(lines, [(312, 34), (295, 50), (278, 60)], [62, 64, 56]):
        put(a, words, centre, 13, (38, 28, 28), font=BOOK, angle=106, width=wide, weight=0.2)
    wipe(a, [(156, 66), (288, 108), (283, 123), (152, 83)], "light", t=16, k=7)
    put(a, blurb[0], (221, 88), 8.5, (222, 214, 228), font=NARROW, angle=17.5, width=130)
    put(a, blurb[1], (207, 98.5), 8.5, (222, 214, 228), font=NARROW, angle=17.5, width=130)
    wipe(a, (176, 126, 240, 152), "light", t=22, k=13)
    put(a, author, (212, 146.5), 13, (240, 236, 240), font=BOLD, angle=17.5)


def dat_0636(a):
    cover, era, spine = WORDS["crimes"]
    y, x = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    photo = ((x - 77) / 44) ** 2 + ((y - 96.8) / 42) ** 2 < 1
    band = y > 163 - 0.26 * (x - 17)

    def letters(c):
        gray, red = c.sum(2) // 3, c[..., 0] - c[..., 1]
        return np.where(band, gray < 135, np.where(photo, (gray > 150) | (red > 14), (gray > 60) | (red > 45)))

    def cloth(c):  # title strokes off the photograph, on the red and black cloth
        gray = c.sum(2) // 3
        return ~photo & ~band & (gray > 52)

    old = np.zeros(photo.shape, bool)
    for box in [(69, 41, 90, 60), (76, 58, 97, 79), (83, 79, 102, 96), (87, 95, 110, 114), (95, 115, 118, 136),
                (100, 136, 125, 160), (107, 159, 132, 180), (117, 178, 139, 205), (74, 152, 102, 201),
                (71, 141, 81, 152), (92, 199, 102, 210)]:
        old |= strokes(a, box, letters, 0, 0)
    old |= strokes(a, (66, 40, 92, 56), cloth, 0, 0)
    old = cv2.dilate(old.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    # the photograph and the cloth are filled each from itself, so neither bleeds over the circle's edge
    for part in (photo & ~band, ~photo & ~band, band):
        alone = a.copy()
        fill(alone, old | ~part)
        a[old & part] = alone[old & part]
    pale, brown, dark = (204, 188, 178), (88, 46, 34), (30, 18, 16)
    on_band = band[..., None]
    ink_ = np.where(on_band, np.array(brown, float), np.array(pale, float))
    edge = np.where(on_band, np.array((176, 172, 166), float), np.array(dark, float))
    for words, centre, wide in zip(cover, [(113, 114), (99, 122), (85, 122)], [84, 82, 56]):
        put(a, words, centre, 13.5, ink_, font=BOLD, angle=70, width=wide, edge=edge, edge_width=0.9)
    put(a, era, (86, 183), 10.5, brown, font=BOLD, angle=73, width=58)
    wipe(a, [(0, 119), (9, 117), (34, 206), (24, 209)], "dark", t=14, k=7)
    put(a, spine, (17, 163), 8.5, (58, 50, 48), font=NARROW, angle=73.5, width=92)


DRAW = {name: f for name, f in globals().items() if name.startswith("dat_")}


def main():
    for key in sys.argv[1:] or sorted(DRAW):
        a = kit.open(key)
        DRAW[key](a)
        kit.save(a, "props", key)
        print(key)


if __name__ == "__main__":
    main()
