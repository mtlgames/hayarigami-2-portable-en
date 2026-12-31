"""Title menu, New Game choices, chapter cards, class and PASS/FAIL marks, stamps, evaluation cards, gauge digits.
Group `menus` (the topic headlines are tools/gfx_headlines.py).

    python -X utf8 tools/gfx_menus.py [KEY ..]
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent))
import gfx  # noqa: E402
import gfxkit as kit  # noqa: E402

GROUP = "menus"
BRUSH, SERIF, SANS = "CaveatBrush.ttf", "OldStandard-Bold.ttf", "FiraSansCondensed-Medium.ttf"

# --- wording ------------------------------------------------------------------------------------------------------------
# title menu: (text, centre x, centre y of the capitals, size, slope) in the splatter cell of nis_SYS2
TITLE = [  # cell in nis_SYS2, cell of the dark look in dat_0006_s0_t9, words, pools of blood behind them
    ((0, 0, 66, 60), 0, [("New", 25, 20, 29, -0.04), ("Game", 37, 42, 29, -0.04)],
     [(17, 31, 15), (30, 30, 8), (45, 45, 10), (11, 42, 5)]),                                                     # New Game
    ((66, 0, 126, 58), 1, [("Continue", 30, 30, 19, -0.22)],
     [(19, 33, 17), (34, 26, 11), (47, 42, 10)]),                                                    # Continue
    ((131, 193, 206, 256), 2, [("Options", 37.5, 31, 25.5, -0.12)],
     [(20, 35, 17), (48, 27, 16), (38, 45, 9)]),                                                     # Options
    ((129, 130, 193, 188), 3, [("Sound", 29, 19, 25, -0.05), ("Archive", 33, 41, 23, -0.05)],
     [(32, 29, 22), (18, 41, 11), (47, 39, 11)]),                                                    # Sound Archive
]
CONCLUSION = "Conclusion"
CHOICES = ("From the Prologue", "Scenario Select")
CHAPTERS = [
    ["Episode 0: Kokuanten"], ["Episode 1: Precognitive Dream"], ["Episode 2: Spirit Photo"],
    ["Final Episode: Hayarigami"], ["Kagome: Zashiki-warashi"], ["Kogure: The Elevator Ghost"],
    ["Yuuka: The Manufactured", "Urban Legend"], ["Epilogue: The Domyoji Report"], ["Hitomi: Revival"]]
UNREAD = "Unread"
CLASSES = ["S Class", "A Class", "B Class", "C Class", "D Class", "\u2013 Class"]  # dat_0824 on
STAMPS = {"dat_0801": ("REPORT", "ACCEPTED"), "dat_0802": ("REPORT", "REJECTED")}
MARKS = {"dat_0822": "PASS", "dat_0823": "FAIL"}
DONE = "DONE"
TAB = "Overall Rating"
# evaluation cards: (small line, title lines, index of the red letter in the first title line)
CARDS = {
    "dat_0808": ("Episode 0", ["Kokuanten"], None),
    "dat_0809": ("Episode 1", ["Precognitive", "Dream"], None),
    "dat_0810": ("Episode 2", ["Spirit Photo"], None),
    "dat_0811": ("Final Episode", ["Hayarigami"], 4),
    "dat_0812": ("Kogure", ["The Elevator", "Ghost"], None),
    "dat_0813": ("Yuuka", ["The Manufactured", "Urban Legend"], None),
    "dat_0814": ("Kagome", ["Zashiki-warashi"], None),
}
MARK_AT = 236  # the game lays the class mark (dat_0824-0829) over the right of the lower band (starts ~x 246)


def line(a, string, size, x, baseline, font=SERIF, slope=0.0, squeeze=1.0):
    return kit.coverage(a.shape, string, font, size, x, baseline, slope=slope, squeeze=squeeze)


# --- title menu ---------------------------------------------------------------------------------------------------------
ORANGE, CREAM, BLUSH, BLOOD = (218, 108, 48), (248, 232, 214), (222, 172, 160), (120, 0, 0)


def brush(shape, words, dx=0.0, dy=0.0):
    """Ink of the words of one label, shifted by (dx, dy)."""
    ink = np.zeros(shape[:2])
    for string, cx, cy, size, slope in words:
        wide = kit.measure(string, BRUSH, size)
        x = cx - wide / 2 + dx
        baseline = cy + kit.cap_height(BRUSH, size) / 2 - slope * wide / 2 + dy
        ink = np.maximum(ink, kit.coverage(shape, string, BRUSH, size, x, baseline, slope=slope))
    return ink


def splatter(cell, pools):
    """The splatter of a title cell without its lettering: the drops that show beside the letters, as they are, over
    the pools (x, y, radius) that the letters hid, redrawn with a ragged edge."""
    r, g, al = cell[..., 0], cell[..., 1], cell[..., 3]
    letters = ((al > 8) & (g >= 34) & (r > 70)).astype(np.uint8)
    hole = cv2.dilate(letters, np.ones((3, 3), np.uint8))
    big = np.zeros((cell.shape[0] * 4, cell.shape[1] * 4), np.uint8)
    for n, (x, y, radius) in enumerate(pools):
        turn = np.linspace(0, 2 * np.pi, 72, endpoint=False)
        rough = np.random.default_rng(n + int(x * 7 + y)).standard_normal(72)
        rough = np.convolve(np.pad(rough, 2, "wrap"), np.ones(3) / 3, "same")[2:-2]
        far = radius * (1 + 0.16 * rough)
        ring = np.stack([x + far * np.cos(turn), y + far * np.sin(turn)], 1) * 4
        cv2.fillPoly(big, [ring.astype(np.int32)], 255)
    pool = cv2.resize(big, cell.shape[1::-1], interpolation=cv2.INTER_AREA).astype(float) / 255
    out = np.zeros_like(cell)
    kit.paint(out, pool, BLOOD)
    drops = (al > 60) & (hole == 0) & (g < 34) & (r > 45)
    out[drops] = cell[drops]
    return out


def nis_sys2():
    a = kit.open("nis_SYS2")
    for (x0, y0, x1, y1), _, words, pools in TITLE:
        cell = a[y0:y1, x0:x1]
        new = splatter(cell, pools)
        ink = brush(new.shape, words)
        kit.paint(new, kit.blurred(kit.grown(ink, 2.6), 0.6) * 0.9, BLUSH)
        kit.paint(new, kit.grown(ink, 1.7), CREAM)
        kit.paint(new, np.clip(kit.grown(ink, 0.25) * 1.1, 0, 1), ORANGE)
        a[y0:y1, x0:x1] = new
    # the grey Conclusion button (41 x 20)
    face = np.median(a[101:115, 7:9, :3].reshape(-1, 3), 0)
    old = kit.open("nis_SYS2")[100:116, 7:41, :3]
    ink_colour = np.percentile(old.reshape(-1, 3), 97, 0)
    rows = np.median(a[100:116, 6:7, :3], 1)
    a[100:116, 7:41, :3] = rows[:, None, :]
    size = 11
    squeeze = min(1.0, 37 / kit.measure(CONCLUSION, SANS, size))
    wide = kit.measure(CONCLUSION, SANS, size) * squeeze
    ink = line(a, CONCLUSION, size, 23.5 - wide / 2, 112, SANS, squeeze=squeeze)
    kit.paint(a, kit.shifted(ink, 0.7, 0.7) * 0.7, face * 0.4)
    kit.paint(a, np.clip(ink * 1.15, 0, 1), np.maximum(ink_colour, 215))
    return a


def title_shift(sheet, dark, rect, column):
    """Offset of the dark look's lettering against the lit one, both in cell coordinates."""
    x0, y0, x1, y1 = rect
    cell = sheet[y0:y1, x0:x1]
    lit = ((cell[..., 0] > 190) & (cell[..., 1] > 70) & (cell[..., 1] < 140) & (cell[..., 2] < 90) & (cell[..., 3] > 200))
    low = (dark[:, column * 72:column * 72 + 72, 0] >= 8).astype(np.float32)
    pad = 24
    found = cv2.matchTemplate(np.pad(low, pad), lit.astype(np.float32), cv2.TM_CCORR_NORMED)
    _, _, _, (bx, by) = cv2.minMaxLoc(found)
    return bx - pad, by - pad


def dat_0006_s0_t9():
    """Unselected title menu labels (4 cells of 72x72). The game renders this texture with ANM palette 8
    (indices 0=clear, 1..8=black shadow/outline, 9..15=grey-to-bright-white fill), while gfx.py decodes/encodes
    against palette 0. Painting exact palette-0 ramp entries maps each pixel to the exact target index in 0..15."""
    a, sheet = kit.open("dat_0006_s0_t9"), kit.open("nis_SYS2")
    raw = gfx.files()["dat_0006"]
    pal0 = gfx.texture(bytearray(raw), "dat_0006_s0_t9").palette()[:16]  # exact RGBs for indices 0..15
    ink = np.zeros(a.shape[:2])
    for rect, column, words, _ in TITLE:
        dx, dy = title_shift(sheet, a, rect, column)
        one = brush((72, 72), words, dx, dy)
        ink[:, column * 72:column * 72 + 72] = np.maximum(ink[:, column * 72:column * 72 + 72], kit.grown(one, 0.35))
    rim = kit.blurred(kit.grown(ink, 2.0), 0.7)
    # Index 0 = clear background; 1..8 = black outline/shadow ramp; 9..15 = white letter body (15 = solid white)
    idx = np.clip(np.rint(rim * 8.0), 0, 8).astype(int)
    body = ink > 0.08
    idx[body] = np.clip(np.rint(9.0 + np.clip(ink[body] * 1.15, 0, 1) * 6.0), 9, 15).astype(int)
    a[...] = pal0[idx]
    return a


# --- New Game choices ---------------------------------------------------------------------------------------------------
def choice(key):
    old = kit.open(key)
    a = np.zeros_like(old)
    for string, (x0, x1) in zip(CHOICES, ((0, 192), (192, 384))):
        part = old[:, x0:x1]
        solid = part[part[..., 3] >= 250][:, :3]
        ys, xs = np.nonzero(part[..., 3] >= 200)
        centre = x0 + (xs.min() + xs.max() + 1) / 2
        size = kit.fit_size(CHOICES, SERIF, 18.5, 140)  # one size for both
        wide = kit.measure(string, SERIF, size)
        ink = np.clip(line(a, string, size, centre - wide / 2, 25) * 1.15, 0, 1)
        brightness = np.median(solid.mean(1))
        if brightness > 180:  # chosen: cream in a red-orange glow
            kit.paint(a, np.clip(kit.blurred(kit.grown(ink, 1.8), 1.4) * 1.1, 0, 1), (216, 90, 72))
            kit.paint(a, kit.grown(ink, 0.6) * 0.8, (232, 140, 96))
            kit.paint(a, ink, (249, 244, 232))
        else:
            fill = np.median(solid, 0)
            kit.paint(a, kit.blurred(kit.grown(ink, 0.8), 0.7) * 0.6, fill * 0.85)
            kit.paint(a, ink, fill)
    return a


# --- chapter cards ------------------------------------------------------------------------------------------------------
def chapter(key):
    a = kit.open(key)
    lines = CHAPTERS[int(key[-1])]
    low = np.clip(a[..., :3].min(-1), 0, 255).astype(np.uint8)
    spread = a[..., :3].max(-1) - a[..., :3].min(-1)
    tophat = cv2.morphologyEx(low, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    letters = np.zeros(low.shape, np.uint8)
    letters[13:31] = ((tophat > 38) & (low > 118) & (spread < 60))[13:31]
    mask = cv2.dilate(letters, np.ones((3, 3), np.uint8))
    for dx, dy in ((1, 1), (2, 2), (3, 2)):  # the letters' shadow falls down and to the right
        mask |= np.roll(np.roll(mask, dy, 0), dx, 1) & (low < 110).astype(np.uint8)
    rgb = a[..., :3].astype(np.uint8)
    a[..., :3] = np.where(mask[..., None] > 0, cv2.inpaint(rgb, mask, 3, cv2.INPAINT_TELEA), rgb)
    size = 17
    middles = [22] if len(lines) == 1 else [14.5, 31.5]
    ink = np.zeros(a.shape[:2])
    for string, middle in zip(lines, middles):
        wide = kit.measure(string, SERIF, size)
        if wide > 240:
            raise ValueError(f"{string!r} is {wide:.0f} px")
        baseline = round(middle + kit.cap_height(SERIF, size) / 2)
        ink = np.maximum(ink, line(a, string, size, 127 - wide / 2, baseline))
    solid = a[..., 3].copy()
    rim = kit.grown(ink, 1.0)
    kit.paint(a, np.clip(kit.blurred(kit.shifted(rim, 1.5, 1.5), 1.2) * 1.0, 0, 1), (8, 6, 4))
    kit.paint(a, rim * 0.6, (28, 20, 14))
    kit.paint(a, np.clip(ink * 1.15, 0, 1), (250, 248, 242))
    a[..., 3] = solid
    return a


# --- class marks --------------------------------------------------------------------------------------------------------
def glow_word(a, string, size, x, baseline, halo, fill):
    ink = np.clip(line(a, string, size, x, baseline) * 1.15, 0, 1)
    pale = np.min(halo) > 200  # a white glow round white letters has to stay thin
    kit.paint(a, np.clip(kit.blurred(kit.grown(ink, 1.6), 1.7) * (0.55 if pale else 0.85), 0, 1), halo)
    kit.paint(a, kit.blurred(kit.grown(ink, 0.6), 0.5) * (0.25 if pale else 0.7), halo)
    kit.paint(a, ink, fill)


def class_colours(n):
    old = kit.open(f"dat_{824 + n:04d}")
    al = old[..., 3]
    return np.median(old[(al > 40) & (al < 160)][:, :3], 0), np.median(old[al >= 250][:, :3], 0)


def class_mark(key):
    n = int(key[-4:]) - 824
    a = np.zeros_like(kit.open(key))
    glow_word(a, CLASSES[n], 18.5, 12, 24, *class_colours(n))
    return a


def nis_selecterc():
    a = kit.open("nis_SelecterC")
    old, areas = a.copy(), gfx.AREAS["nis_SelecterC"]
    for rect in areas:
        kit.clear(a, rect)
    for n, (string, middle) in enumerate(zip(CLASSES, (55, 85, 114, 145, 175, 205))):
        al = old[middle - 8:middle + 8, :100, 3]
        part = old[middle - 8:middle + 8, :100, :3]
        halo = np.median(part[(al > 40) & (al < 160)], 0)
        fill = np.median(part[al >= 250], 0)
        glow_word(a, string, 17.5, 7, round(middle + kit.cap_height(SERIF, 17.5) / 2), halo, fill)
    part = old[:32, 78:128]
    al = part[..., 3]
    halo = np.median(part[(al > 40) & (al < 160)][:, :3], 0)
    fill = np.percentile(part[al >= 200][:, :3], 92, 0)  # the letters; the median is their glow
    wide = kit.measure(UNREAD, SERIF, 12)
    glow_word(a, UNREAD, 12, 99 - wide / 2, 18, halo, fill)
    out = old.copy()                # the glow must not run into the sprites beside these two areas
    for x0, y0, x1, y1 in areas:
        out[y0:y1, x0:x1] = a[y0:y1, x0:x1]
    return out


# --- PASS / FAIL --------------------------------------------------------------------------------------------------------
def mark(key):
    a = kit.open(key)
    old = a.copy()
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    cx, cy = 34.0, 34.5 if key == "dat_0822" else 35.0
    inside = np.hypot(xx - cx, yy - cy) < 24.6
    a[inside] = 0
    size = 23.0
    squeeze = 42 / kit.measure(MARKS[key], SERIF, size)
    cap = kit.cap_height(SERIF, size)
    ink = np.clip(line(a, MARKS[key], size, cx - 21, round(cy + cap / 2), squeeze=squeeze) * 1.2, 0, 1)
    ink = kit.grown(ink, 0.3)
    # the original's gradient, row by row, and its pale rim
    face = (old[..., 3] >= 250) & inside
    rows = np.flatnonzero(face.sum(1) >= 4)
    tones = np.array([np.median(old[y][face[y]][:, :3], 0) for y in rows])
    shade = np.zeros(a.shape[:2] + (3,))
    top = round(cy - cap / 2)
    for y in range(a.shape[0]):
        t = np.clip((y - top) / cap, 0, 1)
        shade[y] = tones[int(t * (len(tones) - 1))]
    pale = (232, 228, 176) if key == "dat_0822" else (188, 140, 190)
    kit.paint(a, kit.blurred(kit.grown(ink, 1.3), 0.8) * 0.5, pale)
    kit.paint(a, kit.grown(ink, 0.6) * 0.7, pale)
    kit.paint(a, ink, shade)
    return a


# --- report stamps ------------------------------------------------------------------------------------------------------
def noise(shape, sigma, seed):
    n = cv2.GaussianBlur(np.random.default_rng(seed).standard_normal(shape).astype(np.float32), (0, 0), sigma)
    return n / n.std()


def stamp(key):
    a = kit.open(key)
    ys, xs = np.nonzero(a[..., 3] > 128)
    (cx, cy), (w, h), angle = cv2.minAreaRect(np.stack([xs, ys], 1).astype(np.float32))
    if w < h:
        w, h, angle = h, w, angle + 90
    slope = np.tan(np.radians(angle))
    cos, sin = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(float)
    u = (xx - cx) * cos + (yy - cy) * sin
    v = -(xx - cx) * sin + (yy - cy) * cos
    inked = a[a[..., 3] >= 250][:, :3]
    bright = inked.sum(1) > np.median(inked.sum(1))
    deep, light = np.median(inked[~bright], 0), np.median(inked[bright], 0)
    a[(np.abs(u) < w / 2 - 7.6) & (np.abs(v) < h / 2 - 7.6)] = 0
    # crumbs of strokes that ran into the frame
    _, parts, stats, _ = cv2.connectedComponentsWithStats((a[..., 3] > 40).astype(np.uint8))
    a[np.isin(parts, np.flatnonzero(stats[:, cv2.CC_STAT_AREA] < 40)) & (parts > 0)] = 0
    ink = np.zeros(a.shape[:2])
    size = 26.0
    cap = kit.cap_height(SERIF, size)
    gap = 5.0
    for string, middle, width in zip(STAMPS[key], (-(cap + gap) / 2, (cap + gap) / 2), (150, 194)):
        squeeze = width / kit.measure(string, SERIF, size)
        drop = middle + cap / 2
        left = -width / 2
        x = cx + left * cos - drop * sin
        y = cy + left * sin + drop * cos
        ink = np.maximum(ink, line(a, string, size, x, y, slope=slope, squeeze=squeeze))
    ink = kit.grown(ink, 0.8)
    # worn rubber: blotches of two tones and bare flecks
    tone = np.clip(noise(a.shape[:2], 1.1, 5) * 1.5 + 0.5, 0, 1)[..., None]
    colour = deep + (light - deep) * tone
    wear = np.clip((noise(a.shape[:2], 0.8, 11) + 0.6 * noise(a.shape[:2], 4, 12) + 2.3) * 1.6, 0, 1)
    kit.paint(a, ink * wear, colour)
    return a


# --- the red "done" seal of dat_0000 ------------------------------------------------------------------------------------
def dat_0000():
    a = kit.open("dat_0000")
    old = a[161:185, 0:24]
    red = np.median(old[(old[..., 3] >= 250) & (old[..., 0] > 100) & (old[..., 1] < 80)][:, :3], 0)
    kit.clear(a, (0, 160, 26, 186))
    size = 12.5
    squeeze = min(1.0, 20.5 / kit.measure(DONE, SANS, size))
    wide = kit.measure(DONE, SANS, size) * squeeze
    slope = -0.3
    ink = line(a, DONE, size, 12.5 - wide / 2, 177.5 - slope * wide / 2, SANS, slope=slope, squeeze=squeeze)
    kit.paint(a, kit.grown(ink, 1.3), (64, 8, 8))
    kit.paint(a, np.clip(ink * 1.2, 0, 1), np.minimum(red * 1.15 + (16, 6, 6), 255))
    return a


# --- evaluation cards ---------------------------------------------------------------------------------------------------
STONE = np.array([(205, 193, 189), (189, 176, 170), (180, 166, 162), (164, 148, 146), (132, 116, 114)], float)


def stone(a, ink, seed, red=None):
    """Mottled grey-pink letters with a black edge and drop shadow, like the frame."""
    ink = kit.grown(np.clip(ink * 1.15, 0, 1), 0.3)
    rim = kit.grown(ink, 1.4)
    kit.paint(a, kit.blurred(kit.shifted(rim, 2, 2), 1.0) * 0.85, (0, 0, 0))
    kit.paint(a, rim * 0.96, (0, 0, 0))
    n = noise(a.shape[:2], 0.9, seed) + 0.5 * noise(a.shape[:2], 3, seed + 1)
    colour = STONE[np.digitize(n, (-0.6, 0.2, 0.9, 1.6))]
    if red is not None:
        x0, x1 = red
        part = colour[:, x0:x1]
        colour[:, x0:x1] = np.where(n[:, x0:x1, None] < 0.9, (190, 22, 8), (140, 14, 6)) + part * 0
    kit.paint(a, ink, colour)


def card(key):
    small, title, red = CARDS[key]
    a = kit.open(key)
    # inside the frame lines: the tab, the upper field, the band under the tab, the lower band
    for rect in ((15, 20, 101, 42), (107, 35, 345, 60), (49, 49, 107, 60), (119, 59, 345, 66), (49, 66, 345, 92)):
        kit.clear(a, rect)
    tab_size = kit.fit_size([TAB], SERIF, 13.5, 82)
    wide = kit.measure(TAB, SERIF, tab_size)
    stone(a, line(a, TAB, tab_size, 58 - wide / 2, 36), 1)

    small_size = 15.0
    small_x = 54
    left = small_x + kit.measure(small, SERIF, small_size) + 8
    size = 23.0
    widths = [kit.measure(t, SERIF, size) for t in title]
    seed = int(key[-4:])
    squeeze = 1.0
    if len(title) == 1 and left + widths[0] <= MARK_AT:
        spots = [(left, 87)]
    elif len(title) == 1 and left + widths[0] * 0.70 <= MARK_AT:
        # Condense slightly so Spirit Photo / Hayarigami / Zashiki-warashi sit on the lower row with a clear gap before C Class
        squeeze = (MARK_AT - left) / widths[0]
        spots = [(left, 87)]
    elif len(title) == 1:
        spots = [(116, 56)]  # no room beside the small line: the title takes the upper field
    else:
        size = 21.0
        widths = [kit.measure(t, SERIF, size) for t in title]
        upper = max(116, min(left - 2, 340 - widths[0]))
        spots = [(upper, 56), (min(left + 2, MARK_AT - widths[1]), 87)]
    stone(a, line(a, small, small_size, small_x, 87), seed)
    for i, (string, (x, baseline)) in enumerate(zip(title, spots)):
        letter = None
        if red is not None and i == 0:
            x0 = x + kit.measure(string[:red], SERIF, size) * squeeze
            letter = (round(x0), round(x0 + kit.measure(string[red], SERIF, size) * squeeze) + 1)
        stone(a, line(a, string, size, x, baseline, squeeze=squeeze), seed + 10 * i + 3, letter)
    return a


# --- Courage gauge digits -----------------------------------------------------------------------------------------------
def nis_anm0000_s2_t5():
    old = kit.open("nis_anm0000_s2_t5")
    a = np.zeros_like(old)
    a[:] = (224, 128, 50, 255)
    ink = np.zeros(a.shape[:2])
    for digit in range(8):  # one glyph every 24 px
        size = 27.0
        wide = kit.measure(str(digit), BRUSH, size)
        ink = np.maximum(ink, line(a, str(digit), size, 12 + 24 * digit - wide / 2, 22, BRUSH))
    body = kit.grown(ink, 0.35) > 0.5
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    ring = cv2.dilate(body.astype(np.uint8), k3) > 0
    light = (cv2.dilate(ring.astype(np.uint8), k3) > 0) & ~ring
    a[light] = (230, 184, 107, 255)
    a[ring] = 0
    reds = np.array([(138, 34, 0), (163, 37, 0), (181, 64, 30), (208, 70, 24)], float)
    n = noise((a.shape[0], a.shape[1]), 0.6, 3) + noise(a.shape[:2], 2, 4) * 0.6
    colour = reds[np.digitize(n, (0.2, 0.9, 1.6))]
    a[body, :3] = colour[body]
    a[body, 3] = 255
    return a


DRAW = {"nis_SYS2": nis_sys2, "dat_0006_s0_t9": dat_0006_s0_t9, "nis_SelecterC": nis_selecterc,
        "dat_0000": dat_0000, "nis_anm0000_s2_t5": nis_anm0000_s2_t5}
for _keys, _draw in (([f"dat_{n:04d}" for n in (816, 817, 818)], choice),
                     ([f"nis_Selecter{n}" for n in range(9)], chapter),
                     ([f"dat_{n:04d}" for n in range(824, 830)], class_mark),
                     (MARKS, mark), (STAMPS, stamp), (CARDS, card)):
    for _key in _keys:
        DRAW[_key] = lambda key=_key, draw=_draw: draw(key)


def main():
    keys = sys.argv[1:] or list(DRAW)
    for key in keys:
        kit.save(DRAW[key](), GROUP, key)
    print(len(keys), "pictures")


if __name__ == "__main__":
    main()
