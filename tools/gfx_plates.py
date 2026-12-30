"""The portraits and place cards of the logic board (group `plates`): the paper name plate under or over each picture.

    python -X utf8 tools/gfx_plates.py [KEY ..]

Wording: the group's rows of gfx/rows.tsv. Every picture has the same 124 x 23 plate at its own place, found by matching
the plate's edges. The Japanese comes off by putting back the paper that other plates show at the same spot."""
import functools
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent))
import gfxkit as kit  # noqa: E402

GROUP = "plates"
ROWS = [line.split("\t") for line in kit.gfx.ROWS.read_text(encoding="utf-8").splitlines()]
WORDS = {r[0]: r[4] for r in ROWS if r[1:2] == [GROUP]}

FONT = "FiraSansCondensed-Medium.ttf"
SIZE = 13.5          # every plate, unless the name is too long for it
WIDE = 102.0         # the widest line on the paper
NARROWEST = 0.93     # longest names: squeezed this far at most, then a smaller size
POSTER_KEY = "dat_0026_id2305"
TITLE, ACTRESS = ("THE ROAD", "TO DEATH"), "Rio Igarashi"  # as gfx/out/writings/ci2405.0.png of the DS version

# relative to the plate's offset (that of the reference picture dat_0022_id10)
REF = "dat_0022_id10"
PLATE = (20, 145, 127, 170)   # template: the paper with its edges
INKED = (21, 149, 124, 168)   # where lettering may be
CENTRE, BASELINE = 73.0, 163


@functools.cache
def original(key):
    return kit.open(key)


def grey(key):
    a = original(key)
    return (a[..., :3].mean(-1) * a[..., 3] / 255).astype(np.float32)


@functools.cache
def offset(key):
    x0, y0, x1, y1 = PLATE
    template = grey(REF)[y0:y1, x0:x1]
    edges = np.zeros_like(template)
    edges[:4] = edges[-5:] = 1
    edges[:, :3] = edges[:, -6:] = 1
    found = cv2.matchTemplate(grey(key), template, cv2.TM_SQDIFF, mask=edges)
    x, y = cv2.minMaxLoc(found)[2]
    return x - x0, y - y0


def paper(key):
    """RGB of the lettering area of this plate, and where its ink is."""
    dx, dy = offset(key)
    x0, y0, x1, y1 = INKED
    rgb = original(key)[y0 + dy:y1 + dy, x0 + dx:x1 + dx, :3]
    light = rgb.mean(-1)
    usual = cv2.medianBlur(light.astype(np.float32), 5)
    usual = np.maximum(usual, np.percentile(light, 60) - 6)
    ink = (light < usual - 14) | (light < np.percentile(light, 60) - 16) | (rgb[..., 0] - rgb[..., 2] > 24)
    ink = cv2.dilate(ink.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    return rgb, ink


@functools.cache
def all_papers():
    keys = list(WORDS)
    both = [paper(k) for k in keys]
    return np.stack([p[0] for p in both]), np.stack([p[1] for p in both])


def clean_paper(key):
    """The lettering area without lettering: inked pixels come from the plates whose paper is most like this one."""
    rgb, ink = paper(key)
    others, inks = all_papers()
    shared = ~inks & ~ink[None]
    difference = others - rgb[None]
    count = np.maximum(shared.sum((1, 2)), 1)
    shift = (difference * shared[..., None]).sum((1, 2)) / count[:, None]
    error = (((difference - shift[:, None, None]) ** 2).mean(-1) * shared).sum((1, 2)) / count
    order = np.argsort(error)
    total, got = np.zeros_like(rgb), np.zeros(ink.shape, int)
    for i in order:
        take = ~inks[i] & (got < 5)
        total[take] += (others[i] - shift[i])[take]
        got += take
    new = rgb.copy()
    fill = ink & (got > 0)
    new[fill] = total[fill] / got[fill][:, None]
    left = (ink & (got == 0)).astype(np.uint8)
    if left.any():
        healed = cv2.inpaint(np.clip(new, 0, 255).astype(np.uint8), left, 3, cv2.INPAINT_TELEA)
        new[left > 0] = healed[left > 0]
    return new, ink


def plate(a, key):
    dx, dy = offset(key)
    x0, y0, x1, y1 = INKED
    rgb, ink = paper(key)
    light = rgb.mean(-1)
    core = ink & (light <= np.percentile(light[ink], 12))
    colour = np.median(rgb[core], axis=0)
    a[y0 + dy:y1 + dy, x0 + dx:x1 + dx, :3] = clean_paper(key)[0]

    name = WORDS[key]
    size = SIZE
    while kit.measure(name, FONT, size) * NARROWEST > WIDE:
        size -= 0.5
    wide = kit.measure(name, FONT, size)
    squeeze = min(1.0, WIDE / wide)
    x = dx + CENTRE - wide * squeeze / 2
    letters = kit.coverage(a.shape, name, FONT, size, x, dy + BASELINE, squeeze=squeeze)
    letters = np.clip(letters * 1.12, 0, 1)  # the weight of the original's strokes
    kit.paint(a, letters, colour)


def poster(a):
    """The play's poster behind its card: the title as outlined letters and the actress under it."""
    h, w = a.shape[:2]
    mask = np.zeros((h, w), np.uint8)
    area = np.array([(30, 66), (60, 63), (143, 60), (144, 91), (118, 96), (117, 109), (37, 109), (30, 103)])
    cv2.fillPoly(mask, [area], 1)
    rgb = np.clip(a[..., :3], 0, 255).astype(np.uint8)
    light = a[..., :3].mean(-1)
    red = a[..., 0] - a[..., 2] > 30
    lettering = (((light > 58) | (red & (light > 45))) & (mask > 0)).astype(np.uint8)
    lettering = cv2.morphologyEx(lettering, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    lettering = cv2.dilate(lettering, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) & mask
    rgb[109:] = rgb[108]  # the card below is bright: it must not bleed into the healed poster
    healed = cv2.inpaint(rgb, lettering, 5, cv2.INPAINT_TELEA).astype(float)
    grain = cv2.GaussianBlur(np.random.default_rng(2305).normal(0, 4.0, (h, w)), (0, 0), 0.6)
    a[..., :3][lettering > 0] = np.clip(healed + grain[..., None], 0, 255)[lettering > 0]

    font = "OldStandard-Bold.ttf"
    size = kit.fit_size(TITLE, font, 20, 106)
    for line, baseline in zip(TITLE, (80, 97)):
        wide = kit.measure(line, font, size)
        # the slope turns the line about its left end, so that end goes down by half the rise
        letters = kit.coverage(a.shape, line, font, size, 87 - wide / 2, baseline + 0.025 * wide, slope=-0.05)
        kit.paint(a, kit.grown(letters, 1.25), (172, 172, 170))
        kit.paint(a, letters, (38, 36, 36))
    wide = kit.measure(ACTRESS, "OldStandard-Bold.ttf", 11)
    letters = kit.coverage(a.shape, ACTRESS, "OldStandard-Bold.ttf", 11, 79 - wide / 2, 108)
    kit.paint(a, letters, (168, 168, 166))


def draw(key):
    a = original(key).copy()
    if key == POSTER_KEY:
        poster(a)  # the plate lies over the poster and is drawn after it
    plate(a, key)
    kit.save(a, GROUP, key)


if __name__ == "__main__":
    keys = sys.argv[1:] or list(WORDS)
    for k in keys:
        draw(k)
    print(f"{len(keys)} pictures drawn")
