"""Menu screens of the `screens` group (gfx/rows.tsv), redrawn in English -> gfx/out/screens/.

    python -X utf8 tools/gfx_screens.py [KEY ..]

The game draws numbers, cursors, brackets, bars and list text over these pictures; the places below leave them free.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent))
import gfxkit as kit  # noqa: E402

BOLD, REGULAR = "OldStandard-Bold.ttf", "OldStandard-Regular.ttf"
WORDS = {
    "dat_0430": ["Total Read", "Select a scenario to play.", "Best Rating", "Read", "Sound Archive", "Main Menu"],
    "dat_0432": ["Options", "Sound:", "Music", "Volume", "Effects", "Volume", "Skip Unread Text:", "On", "Off",
                 "Auto Play Wait:", "sec.", "Button Settings", "OK", "Cancel", "Reset"],
    "dat_0434": "Adjust the brightness\nof your TV until you\ncan see up to here.",
    "dat_0435": ["Button Settings", "OK", "Cancel", "Reset"],
    "dat_0436": ["Sound Archive", "Found", "Title", "How to Unlock"],
    "nis_OFBG0": ["F.O.A.F. File Database", "Found", "View Details", "Back"],
    "nis_sndparts": ["Play", "Pause", "Stop", "Back"],
}


# --- taking the Japanese off -------------------------------------------------------------------------------------------
def ink_of(a, rect):
    """Light neutral lettering in rect: brighter than what lies around it."""
    x0, y0, x1, y1 = rect
    rgb = a[..., :3]
    lum = rgb.mean(-1)
    around = cv2.medianBlur(np.clip(lum, 0, 255).astype(np.uint8), 21).astype(float)
    spread = rgb.max(-1) - rgb.min(-1)
    return ((lum - around > 22) & (lum > 55) & (spread < 55))[y0:y1, x0:x1]


def widened(mask, by):
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * by + 1,) * 2)
    return cv2.dilate(mask.astype(np.uint8), disc) > 0


def line_fill(a, mask):
    """Fill each masked pixel along the direction whose two ends agree best, so that rungs, shelf edges, posts and
    cables run on behind the lettering instead of smearing."""
    img = a[..., :3].copy()
    out = img.copy()
    high, wide = mask.shape
    ways = [(0, 1), (1, 0), (1, 1), (-1, 1), (1, 2), (-1, 2), (2, 1), (-2, 1), (1, 3), (-1, 3), (1, 8), (-1, 8)]
    for y, x in zip(*np.nonzero(mask)):
        total, weight = np.zeros(3), 0.0
        for dy, dx in ways:
            ends = []
            for sign in (1, -1):
                for n in range(1, 80):
                    yy, xx = y + sign * n * dy, x + sign * n * dx
                    if not (0 <= yy < high and 0 <= xx < wide):
                        break
                    if not mask[yy, xx]:
                        ends.append((img[yy, xx], n * np.hypot(dy, dx)))
                        break
            if len(ends) == 2:
                (p, i), (q, j) = ends
                w = 1 / (np.abs(p - q).mean() + 4) ** 3 / (i + j)
                total += w * (p * j + q * i) / (i + j)
                weight += w
        if weight:
            out[y, x] = total / weight
    soft = cv2.medianBlur(np.clip(out, 0, 255).astype(np.uint8), 3)
    out[mask] = (out[mask] + soft[mask]) / 2
    a[..., :3] = out


def take(a, rect, grow=1, donor=None, clear_of=None):
    """Take the lettering in rect off; returns the box its ink had. donor: another picture over the same photograph,
    whose pixels are used wherever it has no drawing of its own (clear_of: a box its large drawing fills)."""
    x0, y0, x1, y1 = rect
    ink = ink_of(a, rect)
    ys, xs = np.nonzero(ink)
    mask = np.zeros(a.shape[:2], bool)
    mask[y0:y1, x0:x1] = ink
    plain, mask = mask, widened(mask, grow)
    for d in (1, 2, 3, 4):  # the drop shadow falls to the lower right
        mask |= widened(np.roll(plain, (d, d), (0, 1)), grow)
    inside = np.zeros_like(mask)
    inside[y0:y1 + 1, x0:x1] = True  # never into the drawing next to the label
    mask &= inside
    if donor is not None:
        differs = np.abs(a[..., :3] - donor[..., :3]).max(-1) > 6
        # trusted where the two pictures agree all around the lettering: no drawing of the donor's own there
        outside = (~mask).astype(np.float32)
        agree = cv2.boxFilter(outside * ~differs, -1, (13, 13), normalize=False)
        around = cv2.boxFilter(outside, -1, (13, 13), normalize=False)
        own = widened(ink_of(donor, (0, 0, a.shape[1], a.shape[0])), 5)
        use = mask & ~own & (agree > 0.85 * np.maximum(around, 1))
        if clear_of:
            use[clear_of[1]:clear_of[3], clear_of[0]:clear_of[2]] = False
        a[use, :3] = donor[use, :3]
        mask &= ~use
    line_fill(a, mask)
    return (x0 + xs.min(), y0 + ys.min(), x0 + xs.max() + 1, y0 + ys.max() + 1)


# --- drawing ----------------------------------------------------------------------------------------------------------
def label(a, string, at, cy, size, fill, align="left", font=BOLD, squeeze=1.0, shade=0.75):
    """One line: `at` is the left edge, right edge or centre; cy the middle of the capitals. A soft dark halo."""
    wide = kit.measure(string, font, size) * squeeze
    x = {"left": at, "right": at - wide, "center": at - wide / 2}[align]
    if x < 0 or x + wide > a.shape[1]:
        raise ValueError(f"{string!r} leaves the picture")
    baseline = round(cy + kit.cap_height(font, size) / 2)
    ink = kit.coverage(a.shape, string, font, size, x, baseline, squeeze=squeeze)
    halo = kit.blurred(kit.grown(ink, 1.5), 1.5)
    kit.paint(a, np.clip(halo * shade, 0, 1), (0, 0, 0))
    kit.paint(a, ink, fill)


def ladder_back(a):
    """The ladder behind the start of the prompt: its rungs run level up to the right-hand rail, which leans from
    x 117 at row 60 to x 121 at row 86."""
    original = kit.open("dat_0430")
    top, foot = 61, 87
    for y in range(top, foot + 1):
        t = (y - top + 1) / (foot - top + 2)
        rail = 117.5 + (y - 60) * 0.15
        left = int(round(rail)) - 3
        for x in range(86, left):
            a[y, x, :3] = original[y, 74 + (x - 74) % 12, :3]
        for i in range(7):  # the rail, between its clean stretches above and below
            a[y, left + i, :3] = (original[top - 1, 114 + i, :3] * (1 - t) + original[foot + 1, 118 + i, :3] * t)


def scenario_select(a):
    total, prompt, best, read, sound, menu = WORDS["dat_0430"]
    b = [take(a, r, grow=2 if r[1] > 240 else 1) for r in
         [(362, 6, 466, 30), (80, 62, 400, 88), (134, 180, 232, 206), (146, 212, 228, 238), (41, 246, 136, 270),
          (359, 246, 475, 270)]]
    ladder_back(a)
    grey = (184, 188, 184)
    label(a, total, b[0][2], 18, 16, grey, "right")
    label(a, prompt, 240, 74.5, 17, grey, "center")
    label(a, best, b[2][2], 193, 17, (200, 200, 192), "right")
    label(a, read, b[3][2], 225, 17, (200, 200, 192), "right")
    label(a, sound, b[4][0], 257, 16, grey)
    label(a, menu, b[5][0], 257, 16, grey)


def options(a):
    (title, sound, music, vol, effects, _, skip, on, off, wait, seconds, keys, ok, cancel,
     reset) = WORDS["dat_0432"]
    rects = [(16, 7, 190, 40), (38, 42, 134, 67), (102, 75, 142, 95), (162, 75, 238, 95), (96, 95, 155, 115),
             (162, 95, 238, 115), (40, 131, 272, 157), (320, 133, 348, 157), (382, 133, 410, 157),
             (40, 166, 290, 192), (355, 167, 387, 192), (40, 201, 180, 227), (108, 246, 152, 269),
             (211, 246, 292, 269), (349, 246, 408, 269)]
    donor = kit.open("dat_0435")
    # the other picture draws a PSP over the middle
    # the headings have a soft dark glow as well as the shadow: take more around them
    b = [take(a, r, grow=6 if i == 0 else 2, donor=donor, clear_of=(104, 34, 378, 238)) for i, r in enumerate(rects)]
    grey = (176, 180, 176)
    label(a, title, b[0][0], 23.5, 25, grey)
    label(a, sound, b[1][0], 55, 17, grey)
    for name, y in ((music, 85), (effects, 105)):
        label(a, name, 156, y, 16, grey, "right")
        label(a, vol, 165, y, 16, grey)
    label(a, skip, b[6][0], 144.5, 17, grey)
    label(a, on, (b[7][0] + b[7][2]) / 2, 144.5, 16, grey, "center")
    label(a, off, (b[8][0] + b[8][2]) / 2, 144.5, 16, grey, "center")
    label(a, wait, b[9][0], 179.5, 17, grey)
    # the game's number ends at x 345: "sec." works for both 1 and 2..4 with clean breathing room after the digit
    centre = (b[10][0] + b[10][2]) / 2 + 2.0
    room = 2 * (centre - 350.0)
    label(a, seconds, centre, 179.5, 16, grey, "center", squeeze=min(1.0, room / kit.measure(seconds, BOLD, 16)))
    label(a, keys, b[11][0], 214, 17, grey)
    for string, box in zip((ok, cancel, reset), b[12:]):
        label(a, string, box[0], 257, 16, grey)


def brightness(a):
    a[36:106, 225:400, :3] = 0
    for i, line in enumerate(WORDS["dat_0434"].split("\n")):
        label(a, line, 233, 51 + 21.5 * i, 16, (240, 244, 240), font=REGULAR, shade=0)


def key_config(a):
    title, ok, cancel, reset = WORDS["dat_0435"]
    donor = kit.open("dat_0432")
    rects = [(138, 2, 342, 35), (101, 245, 150, 269), (211, 245, 292, 269), (349, 245, 408, 269)]
    b = [take(a, r, grow=6 if i == 0 else 2, donor=donor) for i, r in enumerate(rects)]
    label(a, title, (b[0][0] + b[0][2]) / 2, 17.5, 26, (208, 212, 208), "center")
    for string, box in zip((ok, cancel, reset), b[1:]):
        label(a, string, box[0], 257, 16, (160, 164, 160))


def splatter_back(a):
    """The Sound Archive heading stands on a red brush stroke: take the white letters and their shadows off, heal the
    grey around it and paint the stroke through again between its own upper and lower edge."""
    x0, y0, x1, y1 = 26, 3, 159, 41
    rgb = a[y0:y1, x0:x1, :3].copy()
    red = (rgb[..., 0] > 70) & (rgb[..., 1] < 0.35 * rgb[..., 0])
    pure = (rgb[..., 0] > 130) & (rgb[..., 1] < 25)
    white = (rgb.min(-1) > 55) & (rgb[..., 1] > 0.6 * rgb[..., 0])
    white[:2] = False
    letters = widened(white, 1)
    for d in (1, 2, 3):
        letters |= widened(np.roll(white, (d, d), (0, 1)), 1)
    # edges of the stroke, column by column, smoothed over the gaps the letters leave
    tops, ends = np.full(x1 - x0, np.nan), np.full(x1 - x0, np.nan)
    for x in range(x1 - x0):
        rows = np.nonzero(red[:, x])[0]
        if len(rows):
            tops[x], ends[x] = rows.min(), rows.max()

    def smooth(v, pick):
        v = np.array([pick(v[max(i - 7, 0):i + 8]) for i in range(len(v))])
        return np.convolve(np.pad(v, 4, mode="edge"), np.ones(9) / 9, "valid")

    tops, ends = smooth(tops, lambda s: np.nanpercentile(s, 30)), smooth(ends, lambda s: np.nanpercentile(s, 70))
    tone = np.array([np.median(rgb[y][pure[y]], axis=0) if pure[y].sum() > 3 else np.full(3, np.nan)
                     for y in range(y1 - y0)])
    have = np.nonzero(~np.isnan(tone[:, 0]))[0]
    tone = np.stack([np.interp(np.arange(y1 - y0), have, tone[have, c]) for c in range(3)], -1)
    kit.heal(a, (x0, y0, x1, y1), letters | red, grow=0, radius=4)
    row = np.arange(y1 - y0)[:, None]
    cover = np.clip(row - tops[None] + 1, 0, 1) * np.clip(ends[None] - row + 1, 0, 1)
    stroke = a[y0:y1, x0:x1, :3] * (1 - cover[..., None]) + tone[:, None] * cover[..., None]
    part = a[y0:y1, x0:x1, :3]
    part[letters] = stroke[letters]
    part[red & ~letters] = rgb[red & ~letters]


def sound_archive(a):
    title, found, name, how = WORDS["dat_0436"]
    # heading: white with a dark drop shadow over a red splatter
    splatter_back(a)
    take(a, (322, 13, 392, 40))
    for left, right in ((72, 113), (180, 254)):  # the header bar is even from side to side
        t = np.linspace(0, 1, right - left + 1)[None, :, None]
        a[44:60, left:right + 1, :3] = a[44:60, left - 1:left, :3] * (1 - t) + a[44:60, right + 1:right + 2, :3] * t
    # the boundary between the title and the condition column moves from x 130 to 158
    for y in range(43, 217):
        step = np.median(a[y, 130:135, :3], axis=0) - np.median(a[y, 125:130, :3], axis=0)
        if step.mean() > 16:
            a[y, 130:158, :3] = np.clip(a[y, 130:158, :3] - step, 0, 255)
    label(a, title, 33, 19, 21, (216, 218, 216), shade=1.0)
    label(a, found, 386, 26.5, 18, (204, 208, 204), "right")
    label(a, name, (53 + 158) / 2, 51.5, 15, (248, 250, 248), "center", shade=0.6)
    label(a, how, (158 + 305) / 2, 51.5, 15, (248, 250, 248), "center", shade=0.6)


def shelf_title_off(a):
    """The shelf behind the database heading repeats: slats every 10 px, posts every 110 px. Copy clean stretches
    from the right-hand case over the lettering and its glow."""
    clean = a[:37].copy()
    for x in range(24, 397):
        phase = (x - 15) % 110
        if phase < 14:  # a post and its edges: the last post carries no lettering
            src = 455 + (phase - 0) if phase < 11 else 400 + (x % 10)
        else:
            src = 400 + (x - 400) % 10 + 10 * ((x // 10) % 4)
        a[:37, x, :3] = clean[:, src, :3]
    for x, w in ((24, 4), (396, -4)):  # feather the two ends
        for i in range(abs(w)):
            at = x + i if w > 0 else x - i
            t = (i + 1) / (abs(w) + 1)
            a[:37, at, :3] = a[:37, at, :3] * t + clean[:, at, :3] * (1 - t)


def database(a):
    title, found, view, back = WORDS["nis_OFBG0"]
    shelf_title_off(a)
    b = [take(a, (379, 230, 458, 250), grow=2), take(a, (379, 250, 414, 269), grow=2)]
    size = kit.fit_size([title], BOLD, 24, 296)
    ink = kit.coverage(a.shape, title, BOLD, size, 30, round(16 + kit.cap_height(BOLD, size) / 2))
    kit.paint(a, np.clip(kit.blurred(kit.grown(ink, 3), 2.2) * 0.75, 0, 1), (64, 108, 96))
    kit.paint(a, ink, (240, 246, 242))
    label(a, found, 390, 18.5, 16, (232, 236, 232), "right")
    label(a, view, b[0][0], 240, 14, (184, 184, 184))
    label(a, back, b[1][0], 260, 14, (184, 184, 184))


def player_buttons(a):
    """A sprite sheet: every word inside the box of the Japanese it replaces."""
    boxes = [(2, 2, 35, 18), (38, 2, 104, 19), (1, 22, 35, 39), (3, 42, 32, 58)]
    for string, (x0, y0, x1, y1) in zip(WORDS["nis_sndparts"], boxes):
        kit.clear(a, (x0, y0, x1, y1))
        size = 15
        squeeze = min(1.0, (x1 - x0 - 0.5) / kit.measure(string, BOLD, size))
        x = (x0 + x1 - kit.measure(string, BOLD, size) * squeeze) / 2
        base = round((y0 + y1 + kit.cap_height(BOLD, size)) / 2)
        kit.paint(a, kit.coverage(a.shape, string, BOLD, size, x, base, squeeze=squeeze), (136, 136, 136))


DRAW = {"dat_0430": scenario_select, "dat_0432": options, "dat_0434": brightness, "dat_0435": key_config,
        "dat_0436": sound_archive, "nis_OFBG0": database, "nis_sndparts": player_buttons}

if __name__ == "__main__":
    for key in sys.argv[1:] or DRAW:
        picture = kit.open(key)
        DRAW[key](picture)
        kit.save(picture, "screens", key)
        print(key)
