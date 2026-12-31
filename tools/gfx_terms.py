"""The 200 Occult File headers (dat_0833..dat_1032): the English db_title of script/occult.json on each header's own art.

    python -X utf8 tools/gfx_terms.py [dat_0910 ..]

Picture dat_(832 + N) is database entry N (the u16 at byte 2 of its record in OccultFile.dat), NOT the Nth title in
text order. Titles are read at run time: after
a title change, run again. The Japanese title and its kana reading come off (the reading line stays empty); one letter
is red, at the place of the red character in the original. Photo headers are healed by copying patches of the same
photo (nothing is painted flat), their alpha rebuilt from the band's left-to-right ramp."""
import json
import struct
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent))
import extract  # noqa: E402
import gfxkit as kit  # noqa: E402

FONT, SIZE = "OldStandard-Bold.ttf", 28  # one size for all: the widest title is about 415 px of 480
CENTRE, BASELINE = 240, 44
WHITE, RED, DARK = (250, 250, 250), (139, 0, 19), (1, 0, 6)
BAND = 56  # rows of the photo band; the reading stands below it
FIRST = 833
KEEP_TITLE = {1032}  # F.O.A.F.: the art's own Latin lettering is the title; only the reading comes off
WRITING = {910}  # dat_0910: erase red background "Welcome to the world of AIDS." cleanly so "DS." does not poke past the title
PLATE = (361, 27, 409, 43)  # dat_1021: the door plate's lettering in the photo
PLATE_TEXT = {1021: "Kogure"}
MOVED = {1021: 196, 989: 175}  # title centre moved left, so the door plate (1021) and worm art (989) stay clear
HALF = {906: 123, 1004: 134, 1005: 141}  # half widths of Japanese titles wider than the model expects
# Healing where the default (whole-block mask, 9 px patches) leaves seams: (patch size, 0 = smooth fill; width of the
# margin round the strokes, 0 = the whole block)
RECIPE = {873: (13, 0), 906: (9, 9), 910: (0, 0), 945: (9, 9), 955: (9, 9), 1005: (7, 9), 1009: (13, 0), 1019: (0, 9),
          1031: (0, 9)}
ASHTRAY = {962: ((315, 37), (76, 53))}  # ellipse (centre, axes): healed from itself, the table from the table
NO_DARK = {910: 120}  # tiled wall: never copy from darker than this


def titles():
    """picture number -> (Japanese, English), by the database ID of each title's record."""
    rows = [r for r in json.load((extract.ROOT / "script/occult.json").open(encoding="utf-8")) if r["box"] == "db_title"]
    raw = bytes(extract.originals()[2]["OccultFile.dat"])
    found = {FIRST - 1 + struct.unpack_from("<H", raw, int(r["id"].split(":")[1], 16) - 6)[0]: (r["jp"], r["en"])
             for r in rows}
    if sorted(found) != list(range(FIRST, FIRST + 200)):
        raise SystemExit("database IDs do not cover the 200 headers")
    return found


def is_photo(a):
    return a[:BAND, 470:, 3].max() > 0


def classes(jp):
    """How many characters of each width class a Japanese title has."""
    count = np.zeros(5)
    for c in jp:
        name = unicodedata.name(c, "")
        if c.isascii() or unicodedata.east_asian_width(c) == "F":
            count[0] += 1
        elif "SMALL" in name or c in "・【】":
            count[1] += 1
        elif "KATAKANA" in name:
            count[2] += 1
        elif "HIRAGANA" in name:
            count[3] += 1
        else:
            count[4] += 1
    return count


def width_model(pictures, names):
    """Width of the original lettering, fitted on the plain headers (where the alpha shows it exactly)."""
    x, y = [], []
    for n, a in pictures.items():
        if not is_photo(a):
            columns = np.nonzero(((a[:BAND, :, 3] > 200) & (a[:BAND, :, :3].min(-1) > 100)).any(0))[0]
            if len(columns):
                red = np.nonzero(((a[:BAND, :, 0] > 80) & (a[:BAND, :, 1] < 40) & (a[:BAND, :, 3] > 250)).any(0))[0]
                columns = np.concatenate([columns, red])
                x.append(classes(names[n][0]))
                y.append(columns.max() - columns.min() + 1)
    return np.linalg.lstsq(np.array(x), np.array(y, float), rcond=None)[0]


def half_width(a, jp, model):
    """Half the width of the original lettering, which is centred: the model, checked against the white left end."""
    guess = float(classes(jp) @ model) / 2
    rgb = a[18:52, :, :3]
    white = (rgb.min(-1) > 215) & (np.ptp(rgb, axis=-1) < 14)
    dark = cv2.dilate((rgb.max(-1) < 35).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    columns = np.nonzero((white & dark).sum(0) >= 2)[0]
    near = columns[(columns > CENTRE - guess - 9) & (columns < CENTRE - guess + 9)]
    return CENTRE - near.min() if len(near) else guess


def red_place(a, half):
    """Where along the title (0..1) the red character stands, None without one."""
    x0, x1 = round(CENTRE - half), round(CENTRE + half)
    p = a[18:50, x0:x1]
    red = (p[..., 0] - p[..., 1] > 70) & (p[..., 1] < 30) & (p[..., 2] < 50) & (p[..., 3] > 240)
    columns = np.nonzero(red)[1]
    return float(np.median(columns)) / (x1 - x0) if len(columns) > 12 else None


def lettering(a, half, margin=0):
    """Mask (band rows) over the Japanese title with its edge and shadow. margin: follow the strokes that closely
    instead of covering the whole block."""
    x0, x1 = max(round(CENTRE - half), 0), min(round(CENTRE + half), 479)
    rgb = a[:BAND, :, :3]
    white = rgb.min(-1) > 185
    red = (rgb[..., 0] - rgb[..., 1] > 55) & (rgb[..., 1] < 45)
    dark = cv2.dilate((rgb.max(-1) < 40).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    core = np.zeros(white.shape, np.uint8)
    core[18:50, x0:x1 + 1] = ((white | red) & dark)[18:50, x0:x1 + 1]
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (margin or 11,) * 2)
    mask = cv2.dilate(core, disc)
    mask |= cv2.warpAffine(mask, np.float64([[1, 0, 3], [0, 1, 4]]), (480, BAND), flags=cv2.INTER_NEAREST)
    if not margin:
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (15, 9)))
    return mask > 0


def fill(rgb, hole, patch=9, banned=None):
    """Exemplar inpainting: from the rim inwards, each patch is completed with the best matching whole patch nearby.
    banned: pixels no source patch may hold. patch 0: a smooth fill instead."""
    if not patch:
        return cv2.inpaint(np.clip(rgb, 0, 255).astype(np.uint8), hole.astype(np.uint8), 4, cv2.INPAINT_NS)
    r = patch // 2
    out = cv2.copyMakeBorder(rgb.astype(np.float32), r, r, r, r, cv2.BORDER_REFLECT)
    todo = cv2.copyMakeBorder(hole.astype(np.uint8), r, r, r, r, cv2.BORDER_REFLECT)
    # sources: patches inside the picture that touch nothing of the hole
    spoilt = todo if banned is None else todo | cv2.copyMakeBorder(banned.astype(np.uint8), r, r, r, r,
                                                                   cv2.BORDER_REFLECT)
    usable = cv2.erode(1 - spoilt, np.ones((patch, patch), np.uint8), borderValue=0)[r:-r, r:-r]
    height, width = usable.shape
    usable = usable > 0
    usable[:r], usable[height - r:], usable[:, :r], usable[:, width - r:] = False, False, False, False
    yy, xx = np.mgrid[0:out.shape[0] - patch + 1, 0:out.shape[1] - patch + 1]
    sure = (1 - todo).astype(np.float32)
    inside = np.zeros_like(todo)
    inside[r:-r, r:-r] = 1
    while (todo & inside).any():
        rim = todo & inside & cv2.dilate(1 - todo, np.ones((3, 3), np.uint8))
        confidence = cv2.boxFilter(sure * (1 - todo), -1, (patch, patch))
        y, x = np.unravel_index(np.argmax(np.where(rim > 0, confidence + 1e-6, -1)), rim.shape)
        window = (slice(y - r, y + r + 1), slice(x - r, x + r + 1))
        known = (todo[window] == 0).astype(np.float32)
        score = cv2.matchTemplate(out, out[window].copy(), cv2.TM_SQDIFF, mask=np.dstack([known] * 3))
        score = score / known.sum() + 0.6 * np.hypot((yy - (y - r)) * 3, xx - (x - r))[:score.shape[0], :score.shape[1]]
        score = score[:height, :width]
        score = np.where(usable[:score.shape[0], :score.shape[1]], score[:], np.inf)
        by, bx = np.unravel_index(np.argmin(score), score.shape)
        source = out[by:by + patch, bx:bx + patch]
        new = todo[window] > 0
        out[window][new] = source[new]
        sure[window][new] = confidence[y, x]
        todo[window][new] = 0
    return out[r:-r, r:-r]


def heal(a, mask, n):
    """Take the masked lettering out of picture n's photo band."""
    band = a[:BAND]
    clean = band[:14, :, :3]
    flat = (clean.std(0).max(-1) < 3.5)  # columns of the plain grey ramp: one colour from top to bottom
    plain = mask & flat[None, :]
    band[..., :3][plain] = np.broadcast_to(np.median(clean, 0), band[..., :3].shape)[plain]
    rest = mask & ~plain
    patch = RECIPE.get(n, (9, 0))[0]
    if n in ASHTRAY:
        inside = cv2.ellipse(np.zeros(mask.shape, np.uint8), *ASHTRAY[n], 0, 0, 360, 1, -1) > 0
        parts = [(rest & inside, ~inside), (rest & ~inside, inside)]
    else:
        dark = band[..., :3].max(-1) < NO_DARK[n] if n in NO_DARK else None
        parts = [(rest, dark)]
    for part, banned in parts:
        if part.any():
            # the other part of the hole still holds lettering: keep it out of the sources too
            avoid = banned if banned is None else banned | (mask & ~part)
            band[..., :3][part] = fill(band[..., :3], part, patch, avoid)[part]
    # alpha: the column's own, shaped from top to bottom like the columns the lettering never reached (the band's last
    # rows are half clear or empty)
    top = np.median(band[:8, :, 3], 0)
    untouched = ~mask.any(0) & (top > 40)
    shape = np.median(band[:, untouched, 3] / top[untouched], 1)
    band[..., 3][mask] = np.clip(shape[:, None] * top[None, :], 0, 255)[mask]


def write(a, text, place, centre=CENTRE):
    """The title centred: white with a dark edge and a soft shadow, the letter at `place` red."""
    wide = kit.measure(text, FONT, SIZE)
    x = centre - wide / 2
    ink = kit.coverage(a.shape, text, FONT, SIZE, x, BASELINE)
    edge = kit.grown(ink, 1.6)
    kit.paint(a, kit.blurred(kit.shifted(edge, 2, 3), 1.3) * 0.9, DARK)
    kit.paint(a, edge, DARK)
    kit.paint(a, ink, WHITE)
    if place is None:
        return
    face = kit.face(FONT, SIZE * kit.S)
    middle = [(face.getlength(text[:i]) + face.getlength(text[:i + 1])) / 2 / kit.S for i in range(len(text))]
    at = min((i for i, c in enumerate(text) if c.isalnum()), key=lambda i: abs(middle[i] - place * wide))
    letter = kit.coverage(a.shape, text[:at + 1], FONT, SIZE, x, BASELINE)
    if at:
        letter = np.clip(letter - kit.coverage(a.shape, text[:at], FONT, SIZE, x, BASELINE), 0, 1)
        letter = np.where(letter > 0.04, letter, 0)
    kit.paint(a, letter, RED)


def premultiplied(c):
    """RGBA as the eye weighs it (the encoder's measure): colour times alpha, alpha a little more."""
    return np.concatenate([c[:, :3] * c[:, 3:] / 255, c[:, 3:] * 1.22], 1)


def fit_palette(a, old):
    """Bring the redraw to the 256 colours the texture holds: untouched pixels keep theirs, the changed ones share the
    rest (weighted k-means with the kept colours as fixed centres). The build's encoder is then exact and quick."""
    a = np.clip(np.rint(a), 0, 255)
    a[a[..., 3] == 0] = 0
    changed = (a != old).any(-1) & ~((a[..., 3] == 0) & (old[..., 3] == 0))
    kept = np.unique(old[~changed], axis=0)
    colours, where, counts = np.unique(a[changed], axis=0, return_inverse=True, return_counts=True)
    free = 254 - len(kept)
    if len(colours) <= free:
        return a
    points, fixed = premultiplied(colours), premultiplied(kept)
    free = max(free, 0)
    centres = colours[np.argsort(-counts)[:free]].copy()
    if free:  # start spread out: the colour worst served so far, weighted by how often it stands
        err = ((points[:, None] - fixed[None]) ** 2).sum(-1).min(1) if len(fixed) else np.full(len(points), 1e9)
        for i in range(free):
            pick = int(np.argmax(err * np.sqrt(counts)))
            centres[i] = colours[pick]
            err = np.minimum(err, ((points - points[pick]) ** 2).sum(-1))
    for turn in range(7):
        every = np.concatenate([kept, centres])
        p = premultiplied(every).astype(np.float32)
        q = points.astype(np.float32)
        nearest = ((q * q).sum(1)[:, None] - 2 * q @ p.T + (p * p).sum(1)[None]).argmin(1)
        if turn == 6:
            break
        for i in range(free):
            mine = nearest == len(kept) + i
            if mine.any():
                # average colour weighted by coverage, so half-clear pixels don't drag it
                w, c = counts[mine][:, None], colours[mine]
                alpha = (c[:, 3:] * w).sum(0) / w.sum()
                rgb = (c[:, :3] * c[:, 3:] * w).sum(0) / max((c[:, 3:] * w).sum(), 1)
                centres[i] = np.rint(np.concatenate([rgb, alpha]))
    a[changed] = every[nearest][where.ravel()]
    return a


def draw(n, jp, en, model):
    key = f"dat_{n:04d}"
    a = kit.open(key)
    kit.clear(a, (100, 58, 380, 92))  # the kana reading
    if n not in KEEP_TITLE:
        half = HALF.get(n) or half_width(a, jp, model)
        place = red_place(a, half)
        if is_photo(a):
            mask = lettering(a, half, RECIPE.get(n, (9, 0))[1])
            if n in WRITING:
                rgb = a[:BAND, :, :3].astype(int)
                red = ((rgb[..., 0] - rgb[..., 1] > 14) & (rgb[..., 0] - rgb[..., 2] > 12) & (a[:BAND, :, 3] > 0)).astype(np.uint8)
                mask |= cv2.dilate(red, np.ones((5, 5), np.uint8)) > 0
            heal(a, mask, n)
            if n in PLATE_TEXT:
                kit.heal(a, PLATE, lambda rgb: rgb.max(-1) < 135, grow=1)
                kit.text(a, PLATE_TEXT[n], PLATE, "FiraSansCondensed-Medium.ttf", 13, fill=(45, 40, 38))
        else:
            kit.clear(a, (0, 0, 480, BAND))
        write(a, en, place, MOVED.get(n, CENTRE))
    kit.save(fit_palette(a, kit.open(key)), "terms", key)


def main():
    names = titles()
    pictures = {n: kit.open(f"dat_{n:04d}") for n in names}
    model = width_model(pictures, names)
    wanted = [int(k[4:]) for k in sys.argv[1:]] or sorted(names)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda n: draw(n, *names[n], model), wanted))
    print(f"{len(wanted)} headers -> gfx/out/terms")


if __name__ == "__main__":
    main()
