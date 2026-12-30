#!/usr/bin/env python3
"""Draw the messages the story shows as pictures (mail screens, writing on doors and walls, clippings, monitors).

    python -X utf8 tools/gfx_writings.py [KEY ..]

Only the old strokes are masked; what stood under them is carried through from the surroundings (on monitors along their
scan lines). Quoted texts use the story's English."""
import functools
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent))
import gfxkit as kit  # noqa: E402
from gfx_signs import laid, poly, wider  # noqa: E402

GROUP = "writings"
SIGN = "FiraSansCondensed-Medium.ttf"
SCREEN = "FiraSans-Medium.ttf"
BOLD = "OldStandard-Bold.ttf"
BRUSH = "CaveatBrush.ttf"

PHONES = {"dat_0594": ["You're next"], "dat_0595": ["I'm coming", "for you"], "dat_0596": ["Be happy"],
          "dat_0597": ["Why did", "you run?"], "dat_0598": ["Coming to", "get you,", "Takako..."],
          "dat_0600": ["I'm right", "here... Come", "and get me,", "quick..."]}
KEYS = ("Back", "Reply")
# blood: text, centre x, centre y of the capitals, width, cap height, slope
DOORS = {"dat_0551": [("YOU'RE", 91, 54, 110, 46, -0.05), ("NEXT", 98, 125, 100, 52, -0.05)],
         "dat_0552": [("DON'T", 90, 28, 92, 29, -0.05), ("STRAY", 97, 68, 98, 29, -0.04),
                      ("FROM THE", 92, 108, 112, 28, -0.05), ("DREAM!", 99, 148, 104, 29, -0.05)]}
WALL = "YOU'RE TOMORROW"
NOTE = [("Come no", 68, 94), ("closer to", 78, 124), ("Mai Miyamoto", 74, 156)]
NEWS = "WOMAN BURNED TO DEATH? BODY F..."
HEADLINE = ("\u201cSTILL NO TRACE", "OF THE CULPRIT")
KICKER = "ANIMAL KILLINGS"
POSTER_TITLE = ("THE ROAD", "TO DEATH")
POSTER_CAST = "Rio Igarashi  by Makoto Ando"
POSTER_HALL = "Sennenki Theater Hall"
POSTER_TAG = ("Dying so as to live:", "a tale of love and sorrow")
SHEET = ["...(Yutaka Shirosaki)", "...September 21", "...Tachikawa, Sumida"]
DEAD = "<Deceased>"
VIDEO = "VIDEO 1"


def grey(a):
    return a[..., :3].mean(-1)


def commit(a, key):
    kit.save(a, GROUP, key)


def grain_heal(a, mask, radius=4, seed=1):
    """Telea through the mask, then grain borrowed from clean pixels nearby."""
    rgb = a[..., :3].astype(np.uint8)
    out = cv2.inpaint(rgb, mask.astype(np.uint8), radius, cv2.INPAINT_TELEA).astype(float)
    fine = rgb.astype(float) - cv2.GaussianBlur(rgb, (0, 0), 1.5)
    clean = ~wider(mask, 2)
    rng = np.random.default_rng(seed)
    left = mask.copy()
    ys, xs = np.nonzero(mask)
    for reach in (8, 14, 22, 32, 48, 70):
        for _ in range(12):
            dy, dx = rng.integers(-reach, reach + 1, 2)
            sy, sx = np.clip(ys + dy, 0, a.shape[0] - 1), np.clip(xs + dx, 0, a.shape[1] - 1)
            take = left[ys, xs] & clean[sy, sx]
            out[ys[take], xs[take]] += fine[sy[take], sx[take]]
            left[ys[take], xs[take]] = False
    a[mask, :3] = np.clip(out, 0, 255)[mask]


# ---- monitors: everything runs along the scan lines ----------------------------------------------------------------
def lines_of(slope):
    """(s0, k): the scan line that starts in row v at the left edge falls by s0 + k * v; a curved screen's k is not 0."""
    return slope if isinstance(slope, tuple) else (slope, 0.0)


def sheared(a, slope):
    """Turn the scan lines level, with room above and below."""
    h, w = a.shape[:2]
    s0, k = lines_of(slope)
    pad = int((abs(s0) + abs(k) * h) * w) + 2
    xs, vs = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(-pad, h + pad, dtype=np.float32))
    ys = (vs * (1 + k * xs) + s0 * xs).astype(np.float32)
    return cv2.remap(a, xs, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), pad


def unsheared(level, pad, slope, height):
    s0, k = lines_of(slope)
    xs, ys = np.meshgrid(np.arange(level.shape[1], dtype=np.float32), np.arange(height, dtype=np.float32))
    vs = ((ys - s0 * xs) / (1 + k * xs) + pad).astype(np.float32)
    return cv2.remap(level, xs, vs, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def along(a, mask, slope):
    """Fill the masked pixels from the clean ones on either side of them on the same scan line."""
    rgb = a[..., :3].astype(np.float32)
    level, pad = sheared(rgb, slope)
    holes, _ = sheared(mask.astype(np.float32), slope)
    holes = holes > 0.05
    h, w = holes.shape
    xs = np.arange(w)
    for y in range(h):
        bad = holes[y]
        if not bad.any() or bad.all():
            continue
        for c in range(3):
            level[y, bad, c] = np.interp(xs[bad], xs[~bad], level[y, ~bad, c])
    a[mask, :3] = unsheared(level, pad, slope, a.shape[0])[mask]


def pen(a, area, limit, slope, grow=2):
    """Pixels darker than the rest of their own scan line, inside area."""
    level, pad = sheared(grey(a).astype(np.float32), slope)
    paper = cv2.morphologyEx(level, cv2.MORPH_CLOSE, np.ones((1, 27), np.uint8))
    paper = cv2.blur(paper, (27, 1))
    dark = ((paper - level) > limit).astype(np.float32)
    dark = unsheared(dark, pad, slope, a.shape[0]) > 0.4
    return wider(area & dark, grow) & area


def write(a, x, y, parts, font, size, slope, bold=0.0, alpha=1.0):
    """One line with its baseline starting at (x, y) and falling by slope; parts: (text, colour)."""
    for string, colour in parts:
        ink = kit.coverage(a.shape, string, font, size, x, y, slope=slope)
        lead = len(string) - len(string.lstrip(" "))
        if lead:  # coverage puts the ink's left edge at x
            dx = lead * kit.face(font, round(size * kit.S)).getlength(" ") / kit.S
            ink = kit.shifted(ink, dx, dx * slope)
        ink = np.clip(kit.grown(ink, bold) * 1.1, 0, 1) if bold else np.clip(ink * 1.12, 0, 1)
        kit.paint(a, ink * alpha, colour)
        step = kit.face(font, round(size * kit.S)).getlength(string) / kit.S / np.hypot(1, slope)
        x, y = x + step, y + step * slope


def stripes_on(a, before):
    """Give new lettering the screen's scan lines: modulate the changed pixels by the line pattern of the clean screen."""
    level = grey(before)
    wave = level / np.maximum(cv2.GaussianBlur(level.astype(np.float32), (0, 0), 2.5), 1)
    changed = np.abs(a[..., :3] - before[..., :3]).sum(-1) > 8
    a[changed, :3] = np.clip(a[changed, :3] * (1 + (wave[changed, None] - 1) * 0.5), 0, 255)


# ---- mail screens --------------------------------------------------------------------------------------------------
ORIGIN, ALONG, DOWN = np.array((241.4, 52.0)), np.array((0.957, 0.290)), np.array((-0.290, 0.957))


def uv(u, v):
    return ORIGIN + ALONG * u + DOWN * v


def inpaint(a, mask, radius=4):
    a[mask, :3] = cv2.inpaint(a[..., :3].astype(np.uint8), mask.astype(np.uint8), radius, cv2.INPAINT_TELEA)[mask]


def phone(key):
    a = kit.open(key)
    size = a.shape[:2]
    inside = poly(size, [uv(-1.5, 2.2), uv(73, 2.2), uv(73, 53), uv(-1.5, 53)])
    around = cv2.medianBlur(a[..., :3].astype(np.uint8), 17).astype(float).mean(-1)
    inpaint(a, wider(inside & (around - grey(a) > 5), 1) & inside)
    ink = np.array((62.0, 58, 56))
    slope = ALONG[1] / ALONG[0]
    lines = PHONES[key]
    for n, string in enumerate(lines):
        write(a, *uv(1.5, 12.5 + 11.5 * n), [(string, ink)], SIGN, 12, slope)
    v = max(23.0, 11.5 * len(lines) + 7)
    for u in np.arange(1, 68, 4.2):  # the dashed rule under the message
        kit.paint(a, poly_soft(size, [uv(u, v), uv(u + 2.6, v), uv(u + 2.6, v + 1.1), uv(u, v + 1.1)]) * 0.8, ink)
    write(a, *uv(23, v + 13), [("-END-", ink)], SIGN, 12.5, slope)

    # soft keys: the pale characters go, the blue boxes grow a little inwards to hold English
    blue, pale = np.array((40.0, 80, 100)), np.array((218.0, 215, 195))
    boxes = [[(214.4, 133.8), (237.2, 140.7), (234.4, 150.4), (211.6, 143.5)],
             [(259.0, 148.4), (284.4, 156.2), (281.5, 165.9), (256.1, 158.1)]]
    arrows = poly(size, [(233, 139), (249, 144), (246, 156), (230, 150)]) | \
        poly(size, [(254, 147), (268, 151), (264, 163), (250, 159)])
    paper = arrows & (a[..., 2] - a[..., 0] > -5)  # the blue arrow heads
    grain_heal(a, wider(paper, 1) & arrows)
    for box, label in zip(boxes, KEYS):
        kit.paint(a, poly_soft(size, box), blue)
        mark = laid(size, (label,), SIGN, 11, box)
        kit.paint(a, np.clip(mark * 1.15, 0, 1), pale)
    for tip, back in ((np.array((240.2, 146.5)), 1), (np.array((253.2, 150.4)), -1)):
        head = [tip, tip + ALONG * 4 * back - DOWN * 3.2, tip + ALONG * 4 * back + DOWN * 3.2]
        if back == -1:
            head = [tip + ALONG * 1.5, tip - ALONG * 2.5 - DOWN * 3.2, tip - ALONG * 2.5 + DOWN * 3.2]
        else:
            head = [tip - ALONG * 1.5, tip + ALONG * 2.5 - DOWN * 3.2, tip + ALONG * 2.5 + DOWN * 3.2]
        kit.paint(a, poly_soft(size, head), blue)
    commit(a, key)


def poly_soft(shape, corners):
    big = np.zeros((shape[0] * kit.S, shape[1] * kit.S), np.uint8)
    cv2.fillPoly(big, [np.int32(np.rint(np.float64(corners) * kit.S))], 255)
    return cv2.resize(big, (shape[1], shape[0]), interpolation=cv2.INTER_AREA).astype(float) / 255


# ---- blood on the door ---------------------------------------------------------------------------------------------
def bloody(a):
    red = (a[..., 0] - a[..., 1] > 22) & (a[..., 0] - a[..., 2] > 26)
    red[:, :32] = False  # the door frame is brown of itself
    red[170:, :78] = False  # the knob plate
    return red


@functools.cache
def clean_door():
    """Both pictures are one photo of the door: each takes from the other what its own letters hide."""
    one, two = kit.open("dat_0551"), kit.open("dat_0552")
    first, second = wider(bloody(one), 3), wider(bloody(two), 3)
    door = one.copy()
    door[first & ~second] = two[first & ~second]
    grain_heal(door, first & second, 5)
    return door


def door(key):
    a = kit.open(key)
    gone = wider(bloody(a), 3)
    a[gone] = clean_door()[gone]
    blood = kit.open(key)[bloody(kit.open(key))][:, :3]
    order = np.argsort(blood.sum(1))
    dark, mid = blood[order[:len(order) // 5]].mean(0), blood[order[len(order) // 3:len(order) // 2]].mean(0)
    size = a.shape[:2]
    rng = np.random.default_rng(int(key[4:]))
    ink = np.zeros(size)
    for string, cx, cy, w, h, slope in DOORS[key]:
        font_size = h / kit.cap_height(BRUSH, 100) * 100
        squeeze = w / kit.measure(string, BRUSH, font_size)
        line = kit.coverage(size, string, BRUSH, font_size, cx - w / 2, cy + h / 2 - slope * w / 2, slope=slope,
                            squeeze=squeeze)
        line = kit.grown(line, 0.5)
        ink = np.maximum(ink, line)
        for x in np.linspace(cx - w / 2 + 6, cx + w / 2 - 8, max(3, int(w) // 30)):  # drips
            x = int(x + rng.uniform(-5, 5))
            rows = np.nonzero(line[int(cy - h / 2):int(cy + h * 0.75), x] > 0.6)[0]
            if not len(rows):
                continue
            top = int(cy - h / 2) + rows.max() - 1
            end = top + int(rng.integers(5, 12))
            drip = poly_soft(size, [(x - 0.9, top), (x + 1.1, top), (x + 0.6, end), (x - 0.4, end)])
            yy, xx = np.mgrid[0:size[0], 0:size[1]]
            drop = np.clip(2.0 - np.hypot(xx - x, yy - end), 0, 1)
            ink = np.maximum(ink, np.maximum(drip, drop))
    noise = cv2.resize(rng.random((size[0] // 5 + 2, size[1] // 5 + 2)).astype(np.float32), size[::-1],
                       interpolation=cv2.INTER_CUBIC).clip(0, 1)[..., None]
    fill = mid * noise + dark * (1 - noise)
    rim = ink - cv2.erode(ink.astype(np.float32), np.ones((3, 3), np.uint8))
    fill = fill * (1 - rim[..., None] * 0.35) + dark * rim[..., None] * 0.35
    kit.paint(a, ink * 0.96, fill)
    commit(a, key)


# ---- scratched on a wall -------------------------------------------------------------------------------------------
def wall(key):
    a = kit.open(key)
    size = a.shape[:2]
    g = grey(a).astype(np.float32)
    paper = cv2.blur(cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((45, 45), np.uint8)), (45, 45))
    area = poly(size, [(14, 0), (462, 0), (462, 152), (14, 152)])
    black = np.median(a[area & (paper - g > 80), :3], 0)
    gone = wider(area & (paper - g > 13), 4)
    # the wall anew under the strokes: its shading from the clean pixels, its mottle from the clean band at the top
    rgb = a[..., :3].astype(np.float32)
    smooth = cv2.inpaint(rgb.astype(np.uint8), gone.astype(np.uint8), 12, cv2.INPAINT_NS).astype(np.float32)
    smooth = cv2.GaussianBlur(smooth, (0, 0), 9)
    band = rgb[0:17, 30:450]
    mottle = band - cv2.GaussianBlur(band, (0, 0), 5)
    rng = np.random.default_rng(1)
    texture = np.concatenate([np.roll(mottle, int(rng.integers(len(mottle[0]))), axis=1) for _ in range(10)])
    texture = np.tile(texture, (1, 2, 1))[:size[0], :size[1]]
    soft = cv2.GaussianBlur(gone.astype(np.float32), (0, 0), 2)
    soft = np.maximum(soft, gone)[..., None]
    a[..., :3] = np.clip(rgb * (1 - soft) + (smooth + texture) * soft, 0, 255)
    font_size = 92 / kit.cap_height(BRUSH, 100) * 100
    width = 436
    squeeze = width / kit.measure(WALL, BRUSH, font_size)
    ink = kit.coverage(size, WALL, BRUSH, font_size, 20, 120, slope=0.0, squeeze=squeeze)
    ink = kit.grown(ink, 0.8)
    rng = np.random.default_rng(3005)
    fine = cv2.GaussianBlur(rng.random(size).astype(np.float32), (0, 0), 0.6)
    fine = np.clip((fine - fine.mean()) / fine.std() * 0.22 + 0.9, 0.45, 1)
    kit.paint(a, np.clip(kit.blurred(ink, 1.6) * 0.3, 0, 1), black)
    kit.paint(a, ink * fine, black)
    commit(a, key)


# ---- the note in the torch light -----------------------------------------------------------------------------------
def note(key):
    a = kit.open(key)
    size = a.shape[:2]
    g = grey(a).astype(np.float32)
    paper = cv2.blur(cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)), (7, 7))
    area = poly(size, [(20, 92), (112, 74), (128, 130), (112, 170), (36, 182), (22, 140)])
    black = np.percentile(a[area, :3], 2, axis=0)
    grain_heal(a, wider(area & (paper - g > 22), 2), 4)
    for string, cx, cy in NOTE:
        w = kit.measure(string, BRUSH, 19)
        ink = kit.coverage(size, string, BRUSH, 19, cx - w / 2, cy + 5 + 0.17 * w / 2, slope=-0.17)
        kit.paint(a, np.clip(ink * 1.15, 0, 1), black)
    commit(a, key)


# ---- television caption --------------------------------------------------------------------------------------------
def news(key):
    a = kit.open(key)
    size = a.shape[:2]
    area = poly(size, [(250, 115), (480, 115), (480, 152), (250, 152)])
    logo = poly(size, [(372, 100), (452, 106), (452, 121.5), (372, 116)])
    level = grey(a)
    rgb = a[..., :3]
    bluish = rgb[..., 2] - rgb[..., 0]
    white = area & ~logo & (level > 122) & (np.arange(size[1])[None] > 250)
    letters = white & ~(poly(size, [(370, 100), (480, 100), (480, 118), (370, 117)]) & (bluish < 0))
    text_colour = np.percentile(rgb[letters], 70, axis=0)
    outline = np.median(rgb[wider(letters, 2) & ~wider(letters, 1) & (bluish > 45)], 0)
    mask = wider(letters, 4) & area & ~logo
    strip = poly(size, [(250, 136), (290, 128), (330, 119), (362, 113), (480, 119), (480, 152), (250, 152)])
    blue = np.median(rgb[strip & ~mask & (bluish > 30)], 0)
    column = grey(a)[:, 190:215].astype(np.float32).mean(1)[:, None]
    wave = column - cv2.GaussianBlur(column, (1, 0), 0, sigmaY=3)  # the screen's scan lines, row by row
    suit = mask & ~strip
    # the suit above the strip is drawn down from higher up, along the slant of its folds, whole scan lines at a time
    clean = a.copy()
    for y, x in zip(*np.nonzero(suit)):
        slant = 0.22 if x < 290 else 0.45
        for d in range(10, 60, 5):
            sx = min(size[1] - 1, int(round(x + slant * d)))
            if not mask[y - d, sx]:
                a[y, x, :3] = clean[y - d, sx, :3]
                break
    a[mask & strip, :3] = np.clip(blue + wave[:, :, None] * 0.6 * np.ones(rgb.shape), 0, 255)[mask & strip]
    ink = kit.coverage(size, NEWS, SIGN, kit.fit_size([NEWS], SIGN, 19, 243), 232, 141, slope=0.0)
    kit.paint(a, np.clip(kit.grown(ink, 1.6), 0, 1), outline)
    kit.paint(a, np.clip(ink * 1.1, 0, 1), text_colour)
    commit(a, key)


# ---- newspaper clipping --------------------------------------------------------------------------------------------
def column(top, bottom, high):
    """Corners for a line read from top to bottom, its capitals' tops to the right."""
    top, bottom = np.float64(top), np.float64(bottom)
    d = (bottom - top) / np.linalg.norm(bottom - top)
    up = np.array((d[1], -d[0])) * high / 2
    return [top + up, bottom + up, bottom - up, top - up]


def clipping(key):
    a = kit.open(key)
    size = a.shape[:2]
    level = grey(a)
    block = poly(size, [(276, 0), (312, 0), (338, 134), (299, 139)])
    around = poly(size, [(270, 0), (345, 0), (368, 128), (292, 145)])
    paper = around & (level > np.percentile(level[around], 55))
    black = np.percentile(a[block, :3], 3, axis=0)
    # the headline, and the print beside it where the second line goes
    head = poly(size, [(279, 0), (330, 0), (340, 133), (300, 137)])
    fine = a[..., :3] - cv2.GaussianBlur(a[..., :3].astype(np.float32), (0, 0), 1)
    rest = fine[paper & ~head & (np.abs(fine).max(-1) < 9)]
    inpaint(a, head, 6)
    a[head, :3] = np.clip(a[head, :3] + rest[np.random.default_rng(1).integers(0, len(rest), head.sum())], 0, 255)
    for string, dx in zip(HEADLINE, (7, -8)):
        mark = laid(size, (string,), BOLD, 12.5, column((293 + dx, 1), (316 + dx, 134), 15))
        kit.paint(a, np.clip(mark * 1.15, 0, 1), black)
    box = column((313.5, -3), (331, 92), 15)
    kit.paint(a, poly_soft(size, box), black + 18)
    mark = laid(size, (KICKER,), SIGN, 11.5, column((313.5, -1), (331, 91), 14))
    kit.paint(a, np.clip(mark * 1.1, 0, 1), np.percentile(a[paper, :3], 80, axis=0))
    commit(a, key)


# ---- theatre poster ------------------------------------------------------------------------------------------------
def poster(key):
    a = kit.open(key)
    size = a.shape[:2]
    level = grey(a)
    around = cv2.medianBlur(a[..., :3].astype(np.uint8), 11).astype(float).mean(-1)
    title = poly(size, [(24, 126), (132, 120), (132, 150), (28, 160)])
    white = np.percentile(a[title & (level > 92), :3], 85, axis=0)
    # title, cast line and hall name stand on the dark foot of the poster: taken out whole
    lines = title | poly(size, [(23, 158), (105, 150), (105, 165), (24, 173)]) | \
        poly(size, [(23, 183), (78, 175), (78, 189), (24, 197)])
    inpaint(a, lines, 5)
    for area in (poly(size, [(20, 17), (30, 18), (30, 110), (20, 110)]),
                 poly(size, [(141, 32), (150, 33), (150, 106), (141, 105)])):
        grain_heal(a, wider(area & (level - around > 9), 1) & area, 3)
    dark = np.array((38.0, 36, 36))
    for string, x, y in zip(POSTER_TITLE, (34, 37), (141, 155.5)):
        w = 90
        font_size = 14.5
        squeeze = min(1.0, w / kit.measure(string, BOLD, font_size))
        x = 78 - kit.measure(string, BOLD, font_size) * squeeze / 2
        ink = kit.coverage(size, string, BOLD, font_size, x, y + 3.2 - (x - 34) * 0.07, slope=-0.07, squeeze=squeeze)
        kit.paint(a, np.clip(kit.grown(ink, 1.4), 0, 1), dark)
        kit.paint(a, np.clip(kit.grown(ink, 0.25) * 1.2, 0, 1), white)
    for string, x, y, pt, slope in ((POSTER_CAST, 24, 169, 8.4, -0.085), (POSTER_HALL, 25, 192, 9.2, -0.13)):
        ink = kit.coverage(size, string, SIGN, pt, x, y, slope=slope)
        kit.paint(a, np.clip(ink * 1.2, 0, 1), white * 0.95)
    for tag_x, top, strength in ((24.5, 19, 0.95), (145, 33, 0.7)):
        for string, dx, down in zip(POSTER_TAG, (3.5, -4.5), (0, 3)):
            high = 8.0
            length = kit.measure(string, SIGN, 8.3)
            x = tag_x + dx
            mark = laid(size, (string,), SIGN, 8.3, column((x, top + down), (x + 0.6, top + down + length + 1), high))
            kit.paint(a, np.clip(mark * 1.25 * strength, 0, 1), white)
    commit(a, key)


# ---- spreadsheet ---------------------------------------------------------------------------------------------------
def sheet(key):
    a = kit.open(key)
    size = a.shape[:2]
    slope = 0.004
    words = poly(size, [(0, 94), (168, 99), (168, 175), (0, 170)])
    red = poly(size, [(196, 126), (296, 129), (296, 150), (196, 147)])
    black = np.percentile(a[words, :3], 4, axis=0)
    tint = a[..., 0] - a[..., 1]
    reds = red & (tint > 12)
    scarlet = np.percentile(a[reds, :3], 40, axis=0)
    mask = pen(a, words, 12, slope) | (wider(reds, 3) & red) | pen(a, red, 12, slope)
    along(a, mask, slope)
    before = a.copy()
    for string, y in zip(SHEET, (115, 141.5, 167.5)):
        write(a, 2, y, [(string, black)], SCREEN, 15, 0.025)
    wide = kit.measure(DEAD, SCREEN, 15.5)
    write(a, 246 - wide / 2, 143.5, [(DEAD, scarlet)], SCREEN, 15.5, 0.03)
    stripes_on(a, before)
    commit(a, key)


# ---- the record on the PC ------------------------------------------------------------------------------------------
def record(key):
    a = kit.open(key)
    size = a.shape[:2]
    slope = 0.173
    text_areas = [poly(size, [(112, 0), (200, 0), (325, 40), (325, 88), (108, 35)]),
                  poly(size, [(92, 135), (340, 182), (340, 228), (90, 180)]),
                  poly(size, [(72, 193), (215, 220), (215, 256), (68, 226)]),
                  poly(size, [(72, 253), (480, 328), (480, 378), (68, 295)]),
                  poly(size, [(62, 338), (340, 386), (480, 517), (480, 645), (370, 658), (265, 675), (24, 628),
                              (48, 390)])]
    body = text_areas[4]
    black = np.percentile(a[body, :3], 4, axis=0)
    tint = a[..., 0] - a[..., 1]
    reds = np.zeros(size, bool)
    mask = np.zeros(size, bool)
    for area in text_areas:
        reds |= area & (tint > 14)
        mask |= pen(a, area, 11, slope)
    scarlet = np.percentile(a[reds, :3], 40, axis=0)
    mask |= wider(reds, 2)
    side = poly(size, [(0, 0), (48, 0), (37, 80), (40, 180), (0, 182)])
    mask |= pen(a, side, 8, slope)
    along(a, mask, slope)
    before = a.copy()
    write(a, 150, 15, [("Ruled an accident.", black)], SCREEN, 17, 0.245)
    write(a, 122, 37, [("Investigation closed.", black)], SCREEN, 17, 0.215)
    write(a, 106, 170, [("Yutaka Shirosaki (23)", black)], SCREEN, 23, 0.205, bold=0.45)
    write(a, 84, 218, [("Category: ", black), ("Unnatural death", scarlet)], SCREEN, 17, 0.2)
    write(a, 85, 279, [("Address: Room 202, Mikumo Apartments (Sumida, Tokyo", black)], SCREEN, 17, 0.2)
    body_lines = [
        [("Following a report from the landlady,", black)],
        [("officers of the local station rushed to the scene.", black)],
        [("The body was found inside the room.", black)],
        [("The autopsy ruled the cause of death ", black), ("starvation.", scarlet)],
        [("There was no money in the room, and the stomach", black)],
        [("held what appeared to be ", black), ("newspaper.", scarlet)],
        [("The rent had often been overdue in the past.", black)],
        [("Ruled death by starvation due to poverty.", black)],
        [("Investigation closed.", black)]]
    starts = [(70, 366), (66, 399), (61, 431), (56, 463), (51, 494), (47, 525), (42, 556), (37, 587), (33, 619)]
    for (x, y), parts in zip(starts, body_lines):
        write(a, x, y, parts, SCREEN, 17.5, 0.178)
    for string, x, y in (("Se", 24, 16), ("So", 21, 32)):
        write(a, x, y, [(string, black)], SIGN, 11, 0.22)
    for n, letter in enumerate("TNHMYRW"):
        write(a, 12 - n * 1.5, 49 + n * 15, [(letter, black)], SIGN, 11, 0.22)
    for string, x, y in (("Foreign", 1, 161), ("list", 1, 175)):
        write(a, x, y, [(string, black)], SIGN, 11.5, 0.2)
    stripes_on(a, before)
    commit(a, key)


# ---- web board on a monitor ----------------------------------------------------------------------------------------
# links: x, baseline, slope, text, red
LINKS = [(12, 9, 0.21, "...Shijimi", False), (14, 32, 0.19, "Over Here", False), (12, 63, 0.18, "B Incident", True),
         (2, 100, 0.165, "Don't Look Yet", False), (1, 136, 0.14, "Tonight's Side Dish", False),
         (0, 174, 0.09, "...Piranha", False), (0, 213, 0.07, "...Autopilot", False),
         (0, 248, 0.04, "...Neighbor", False)]
# posts: x, baseline, slope, parts ("|" turns the middle red)
POSTS = [(182, 128.5, 0.168, "15. Chi-mama> Is this a real dead body?"),
         (180, 153, 0.146, "14. FIN> Seriously gross"),
         (178, 176.5, 0.126, "13. Eme> If Dahmer or Chikatilo saw this,"),
         (192, 189.5, 0.11, "they'd be totally turned on"),
         (176, 206, 0.1, "12. Miharu> I'd heard it was gruesome, but this is even worse"),
         (173, 232, 0.066, "11. Yot-chan> Ugh... too gross"),
         (171, 258, 0.038, "10. Eme> |8> |Old news, dude lol")]


def board(key):
    a = kit.open(key)
    size = a.shape[:2]
    slope = (0.215, -0.00065)  # the lines level out towards the foot of the monitor
    links = poly(size, [(0, 0), (112, 0), (112, 40), (100, 130), (95, 180), (90, 260), (0, 260)])
    posts = poly(size, [(179, 112), (240, 122), (478, 176), (478, 236), (340, 250), (396, 253), (396, 270), (170, 267),
                        (180, 140)])
    labels = [poly(size, [(172, 0), (204, 0), (204, 14), (172, 10)]),
              poly(size, [(167, 42), (194, 47), (194, 63), (167, 58)]),
              poly(size, [(201, 62), (232, 68), (232, 80), (201, 74)]),
              poly(size, [(209, 83), (247, 91), (247, 103), (209, 95)]),
              poly(size, [(254, 92), (281, 98), (281, 110), (254, 104)])]
    rgb = a[..., :3]
    blue_px = links & (rgb[..., 2] - rgb[..., 0] > 30)
    red_px = links & (rgb[..., 0] - rgb[..., 1] > 14)
    blue = np.percentile(rgb[blue_px], 35, axis=0)
    red = np.percentile(rgb[red_px], 40, axis=0)
    black = np.percentile(rgb[posts], 3, axis=0)
    mask = pen(a, links, 11, slope) | (wider(blue_px | red_px, 2) & links)
    mask |= pen(a, posts, 8, slope)
    for area in labels:
        mask |= pen(a, area, 7, slope, 1)
    along(a, mask, slope)
    before = a.copy()
    for x, y, fall, string, is_red in LINKS:
        colour = red if is_red else blue
        write(a, x + 1, y, [(string, colour)], SIGN, 13, fall)
        wide = kit.measure(string, SIGN, 13)
        line = poly_soft(size, [(x, y + 2), (x + wide, y + 2 + wide * fall), (x + wide, y + 3.1 + wide * fall),
                                (x, y + 3.1)])
        kit.paint(a, line, colour)
    for x, y, fall, string in POSTS:
        parts = [(part, colour) for part, colour in zip(string.split("|"), (black, red, black))]
        parts = [(p, c) for p, c in parts]
        write(a, x, y, parts, SIGN, 11.5, fall)
    for string, x, y, fall, pt in (("Name", 174, 9, 0.24, 11), ("Body", 169, 55, 0.22, 11),
                                   ("Text color", 196, 70, 0.2, 9.5)):
        write(a, x, y, [(string, black)], SIGN, pt, fall)
    for string, x, y, fall in (("Send", 218, 95, 0.21), ("Reload", 254, 103, 0.2)):
        write(a, x, y, [(string, black)], SIGN, 10.5, fall)
    stripes_on(a, before)
    commit(a, key)


# ---- the video recorder's screen -----------------------------------------------------------------------------------
# strokes on a 9 x 14 grid, as thin and hard-edged as the recorder's own characters
STROKES = {"V": [(0, 0, 0, 3), (0, 3, 4, 13), (4, 13, 8, 3), (8, 3, 8, 0)],
           "I": [(1, 0, 5, 0), (3, 0, 3, 13), (1, 13, 5, 13)],
           "D": [(0, 0, 0, 13), (0, 0, 5, 0), (5, 0, 8, 3), (8, 3, 8, 10), (8, 10, 5, 13), (5, 13, 0, 13)],
           "E": [(0, 0, 0, 13), (0, 0, 7, 0), (0, 6, 6, 6), (0, 13, 7, 13)],
           "O": [(2, 0, 6, 0), (6, 0, 8, 2), (8, 2, 8, 11), (8, 11, 6, 13), (6, 13, 2, 13), (2, 13, 0, 11),
                 (0, 11, 0, 2), (0, 2, 2, 0)],
           "1": [(0, 3, 3, 0), (3, 0, 3, 13), (4, 0, 4, 13)], " ": []}
ADVANCE = {"I": 9, "1": 7, " ": 6, "E": 10}


def video(key):
    a = kit.open(key)
    ink = a[..., 0] == 234
    white = a[ink][0].copy()
    a[ink] = a[0, 0]
    x = 18
    mark = np.zeros(a.shape[:2], np.uint8)
    for char in VIDEO:
        for x0, y0, x1, y1 in STROKES[char]:
            cv2.line(mark, (x + x0, 13 + y0), (x + x1, 13 + y1), 1, 1, cv2.LINE_8)
        x += ADVANCE.get(char, 11)
    a[mark > 0] = white
    commit(a, key)


DRAW = {**dict.fromkeys(PHONES, phone), **dict.fromkeys(DOORS, door), "dat_0677": wall, "dat_0565": note,
        "dat_0676": news, "dat_0559": clipping, "dat_0579": poster, "dat_0173": sheet, "dat_0174": record,
        "dat_0691": board, "dat_0008_s0_t4": video}
DRAW = {key: functools.partial(how, key) for key, how in DRAW.items()}


def main():
    for key in sys.argv[1:] or DRAW:
        DRAW[key]()


if __name__ == "__main__":
    main()
