"""movie_captions.py: the opening movie (OP01.PMF) with its captions in English (a library, run by movies.py).

gfx/captions.tsv has one row per stretch of frames with a caption: the Japanese, the English ("|" = new line, "*word*" =
red) and the box of the Japanese letters. In each frame the letters are found inside that box (near white, or red), taken
out with what surrounds them, and the English is set in their place.

kind: disclaimer (white on black, fades), sweep (two phrases whose letters come and go from left to right, timed by COME and
GO), still (stays as it is), card (the zooming "Friend of a Friend" cards, sizes in WIDTH), sub (a subtitle under writing
that stays in the picture), flash (a word larger than the screen that stands for a few frames). Options of flash, after the
kind: ref=N (a frame of the same shot without letters), black (nothing behind), at=x0,y0,x1,y1 (place of the English, if
not the Japanese box), rot (degrees, clockwise), smear=h:N or v:N (motion blur), alpha, soft, look=red (dark strokes, red
rim), thr, grow, all (every pixel brighter than ref counts as a letter). The movie shows its fourth card in English: its own letters are lifted from frame INK_FROM and
used for the three Japanese ones as well."""
import cv2
import numpy as np

import movie_draw as draw
import pmf

MOVIES = ("OP01",)
TSV = draw.ROOT / "gfx/captions.tsv"
TUNE = None
FONT = "OldStandard-Bold.ttf"
FONTS = (FONT,)                 # movies.py hashes the fonts named in tuples
W, H = draw.W, draw.H
BLACK = np.array([draw.BLACK, 128, 128], np.float32)
FPS, SECONDS, SPEED = 30000 / 1001, 1.0, 15         # a subtitle stands at least so long, for at most so many characters a second
WHITE, RED = (233, 128, 128), (80, 92, 238)         # Y, U, V
# sweep: (column of the Japanese, frame) at which half of a letter's light is there, and at which half of it is left
COME = ((92, 513), (121, 524), (149, 539), (175, 549), (203, 559), (257, 580), (286, 593), (314, 607), (340, 619), (371, 628),
        (400, 639))
GO = ((92, 567), (121, 581), (149, 592), (175, 603), (203, 614), (257, 637), (286, 649), (314, 659), (340, 671), (371, 685),
      (400, 698))
HALVES = ((81, 218), (243, 414))                    # the columns of the two Japanese phrases
# card: (frame, width of the caption in px) between which the size runs evenly; a pair of equal frames is a jump
WIDTH = {
    "友達の友達": ((4147, 128), (4150, 142), (4152, 160), (4154, 196), (4156, 218), (4158, 250), (4160, 264), (4178, 349),
              (4179, 455), (4180, 710), (4181, 710)),
    "ともだちのともだち": ((4183, 156), (4184, 284), (4203, 361), (4204, 455), (4205, 738), (4206, 738), (4207, 1480)),
    "トモダチノトモダチ": ((4205, 92), (4206, 92), (4207, 156), (4208, 280), (4227, 353), (4228, 455), (4229, 738),
                  (4230, 1480), (4231, 1480)),
    "Friend of a Friend": ((4228, 112), (4229, 130), (4230, 178), (4231, 178)),
}
SMEAR = {4147: 30, 4148: 28, 4149: 26, 4150: 24, 4151: 22, 4152: 20, 4153: 16, 4154: 13, 4155: 11, 4156: 9, 4157: 6, 4158: 3}
FAINT = {4147: 0.1, 4148: 0.15, 4149: 0.22, 4150: 0.3, 4151: 0.33, 4152: 0.38, 4153: 0.6, 4154: 0.8, 4183: 0.8, 4205: 0.35, 4206: 0.35, 4207: 0.8,
         4228: 0.3, 4229: 0.6}
BEHIND = {4205: 4203, 4206: 4203, 4207: 4208, 4229: 4227, 4230: 4232, 4231: 4232}     # huge letters: the same shot, nearly free
INK_FROM, INK_BOX, INK_WIDTH = 4250, (64, 110, 418, 156), 340    # the English card: frame, box, width of its letters
CENTRE = 241, 133


class Row:
    def __init__(self, cells):
        self.movie, first, last, self.jp, self.en, box, opts = cells
        self.first, self.last = int(first), int(last)
        self.box = box_of(box) if box not in ("", "-") else None
        self.kind, *opts = opts.split()
        self.opt = dict((o + "=").split("=")[:2] for o in opts)
        self.place = box_of(self.opt["at"]) if "at" in self.opt else self.box       # where the English goes


def box_of(text):
    return tuple(int(v) for v in text.split(","))


def table(name):
    return [r for r in map(Row, draw.rows(TSV, 7)) if r.movie == name]


def wanted(name, a, b):
    return any(r.first < b and r.last >= a for r in table(name))


def hurried(subs):
    """Problems of subtitles nobody can read in time: rows shorter than SECONDS, faster than SPEED, or two at once."""
    bad, subs = [], sorted(subs, key=lambda r: r.first)
    for r in subs:
        text = r.en.replace("|", " ")
        time = (r.last - r.first + 1) / FPS
        if time < SECONDS or len(text) > SPEED * time:
            bad.append(f"subtitle {r.first}-{r.last}: {len(text)} characters in {time:.2f} s ({len(text) / time:.0f} a second)")
    return bad + [f"subtitles {a.first}-{a.last} and {b.first}-{b.last} overlap" for a, b in zip(subs, subs[1:]) if b.first <= a.last]


def problems(name):
    return hurried([r for r in table(name) if r.kind == "sub"])


# ---- pictures

def region(box, pad=0):
    m = np.zeros((H, W), bool)
    x0, y0, x1, y1 = box
    m[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad] = True
    return m


def chroma(yuv):
    return np.abs(yuv[..., 1] - 128) + np.abs(yuv[..., 2] - 128)


def paint(yuv, ink, colour):
    return yuv * (1 - ink[..., None]) + np.asarray(colour, np.float32) * ink[..., None]


def filled(yuv, mask, grain=True):
    """yuv with the masked pixels filled from around them, with the grain of the picture beside them."""
    if not mask.any():
        return yuv
    fill = cv2.inpaint(yuv.clip(0, 255).astype(np.uint8), mask.astype(np.uint8), 4, cv2.INPAINT_TELEA).astype(np.float32)
    fill = np.where(mask[..., None], cv2.GaussianBlur(fill, (0, 0), 1.5), fill)
    if grain:
        near = (cv2.dilate(mask.astype(np.uint8), draw.ellipse(41)) > 0) & ~mask
        rough = (yuv - cv2.GaussianBlur(yuv, (0, 0), 1.5))[near][:, 0]
        if len(rough) > 50:
            noise = np.random.default_rng(int(mask.sum())).normal(0, min(6.0, float(np.median(np.abs(rough)) * 1.48)), (H, W))
            fill[..., 0] += np.where(mask, noise, 0)
    soft = draw.soften(mask, 1)[..., None]
    return yuv * (1 - soft) + fill * soft


def subtitle(frame, text, base=256):
    lines = text.split("|")
    for i, t in enumerate(lines):
        style = draw.Style(FONT, 17)
        style = draw.Style(FONT, 17, xscale=min(1.0, 460 / style.width(t)))
        ink = draw.shrink(style.text(t, (W - style.width(t)) / 2, base - 20 * (len(lines) - 1 - i)))
        draw.letter(frame, ink, draw.edge(ink, soft=0.8, strength=1.0, grow=2))


def parts(text):
    """[(piece, red?)] of a text with *red* words."""
    return [(p, bool(i % 2)) for i, p in enumerate(text.split("*")) if p]


def line(text, style, left, base):
    """(ink of the white letters, ink of the red ones) of one line."""
    inks = np.zeros((2, H, W), np.float32)
    for piece, red in parts(text):
        inks[int(red)] = np.maximum(inks[int(red)], draw.shrink(style.text(piece, left, base)))
        left += style.width(piece)
    return inks


def light(yuv, inks):
    """White and red letters with the soft glow of the original ones."""
    for ink, colour in zip(inks, (WHITE, RED)):
        yuv = paint(yuv, np.clip(cv2.GaussianBlur(ink, (0, 0), 2.2) * 0.35, 0, 1), colour)
    for ink, colour in zip(inks, (WHITE, RED)):
        yuv = paint(yuv, ink, colour)
    return yuv


# ---- the movie

class Painter:
    def __init__(self, name, movie):
        self.movie, self.rows, self.frames = movie, table(name), {}
        self._ink = None

    def load(self, a, b):
        a, b = max(0, a), min(len(pmf.contents(self.movie)[1]), b)
        if any(n not in self.frames for n in range(a, b)):
            for n, f in zip(range(a, b), pmf.decode(self.movie, a, b)):
                self.frames[n] = f.copy()

    def yuv(self, n):
        self.load(n, n + 1)
        return draw.to_yuv(self.frames[n])

    # -- one function a kind: (row, frame number, picture) -> (new picture, pixels touched)

    def disclaimer(self, row, n, yuv):
        area = region(row.box, 6)
        level = np.percentile(yuv[..., 0][area], 99.3)
        alpha = float(np.clip((level - draw.BLACK) / (232 - draw.BLACK), 0, 1))
        old = area & (yuv[..., 0] > draw.BLACK + 1)
        old = cv2.dilate(old.astype(np.uint8), draw.ellipse(5)) > 0
        out = yuv.copy()
        out[old] = BLACK
        lines, size = row.en.split("|"), 18
        while max(draw.Style(FONT, size).width(t) for t in lines) > W - 2 * row.box[0]:
            size -= 1
        style = draw.Style(FONT, size)
        ink = np.zeros((H, W), np.float32)
        for i, t in enumerate(lines):
            ink = np.maximum(ink, draw.shrink(style.text(t, row.box[0], 113 + i * 24)))
        return paint(out, ink * alpha, (235, 128, 128)), old | (ink * alpha > 0.004)

    def letters(self, row, yuv, thr=150):
        y, u, v = yuv[..., 0], yuv[..., 1], yuv[..., 2]
        core = region(row.box, 4) & (((y > thr) & (chroma(yuv) < 34)) | ((v > 168) & (u < 122)))
        return cv2.dilate(core.astype(np.uint8), draw.ellipse(9)) > 0

    def sweep(self, row, n, yuv):
        xs = np.arange(W)
        come, go = (np.interp(xs, *zip(*t)) for t in (COME, GO))
        lit = np.clip((n - come) / 11 + 0.5, 0, 1) * np.clip((go - n) / 11 + 0.5, 0, 1)
        near = (n > come - 12) & (n < go + 12)              # columns whose letters may still glow a little
        area = region(row.box, 5) & near[None, :]
        # letters half lit are too dark for letters(); the picture is dark and soft wherever the caption stands
        bright = (yuv[..., 0] > 62) & (chroma(yuv) < 26) | (yuv[..., 2] > 146)
        still = np.dstack([cv2.medianBlur(yuv[..., k].clip(0, 255).astype(np.uint8), 31) for k in (0, 2)]).astype(np.float32)
        faint = (yuv[..., 0] - still[..., 0] > 9) & (chroma(yuv) < 14) | (yuv[..., 2] - still[..., 1] > 6)
        bright |= faint & (lit < 0.95)[None, :]
        mask = cv2.dilate((area & bright).astype(np.uint8), draw.ellipse(9)) > 0
        out = filled(yuv, mask & region(row.box, 9))
        style = draw.Style(FONT, 27)
        halves = row.en.split("|")
        gap = 26
        while sum(style.width(h.replace("*", "")) for h in halves) + gap > 420:
            style = draw.Style(FONT, style.size - 1)
        left = (W - gap - sum(style.width(h.replace("*", "")) for h in halves)) / 2
        inks = np.zeros((2, H, W), np.float32)
        for half, (jp0, jp1) in zip(halves, HALVES):
            span = style.width(half.replace("*", ""))
            alpha = np.interp(jp0 + (xs - left) / span * (jp1 - jp0), xs, lit).astype(np.float32)
            inks = np.maximum(inks, line(half, style, left, 131 + style.cap / 2) * alpha[None, None, :])
            left += span + gap
        out = light(out, inks)
        return out, np.abs(out - yuv).max(axis=2) > 0.6

    def still(self, row, n, yuv):
        mask = self.letters(row, yuv, 120)
        out = filled(yuv, mask)
        style = draw.Style(FONT, 27)
        x0, y0, _, y1 = row.box
        out = light(out, line(row.en, style, x0, (y0 + y1) / 2 + style.cap / 2))
        return out, np.abs(out - yuv).max(axis=2) > 0.6

    @property
    def ink(self):
        """The movie's own English card, as ink."""
        if self._ink is None:
            x0, y0, x1, y1 = INK_BOX
            y = self.yuv(INK_FROM)[y0:y1, x0:x1, 0]
            self._ink = np.clip((y - 70) / (222 - 70), 0, 1)
        return self._ink

    @staticmethod
    def sizes(n):
        """[(name, width)] of the cards in frame n; the English one is the movie's own from frame 4232 on."""
        if n == 4232:
            return [("Friend of a Friend", 274.0)]
        return [(name, float(np.interp(n, *zip(*steps)))) for name, steps in WIDTH.items() if steps[0][0] <= n <= steps[-1][0]]

    def bare(self, n, yuv):
        """The picture of a card frame without its letters."""
        sizes = self.sizes(n)
        name, biggest = max(sizes, key=lambda s: s[1])
        tall = {"友": 0.105, "と": 0.062, "ト": 0.055, "F": 0.05}[name[0]]
        half_w, half_h = biggest / 2 + 14, biggest * tall + 8 + SMEAR.get(n, 0)
        cx, cy = CENTRE
        area = region((int(max(0, cx - half_w)), int(max(18, cy - half_h)), int(min(W, cx + half_w)), int(min(254, cy + half_h))))
        if SMEAR.get(n, 0) > 7:     # upright streaks: what is left when everything narrow is taken out sideways
            y = yuv.clip(0, 255).astype(np.uint8)
            smooth = np.dstack([cv2.medianBlur(y[..., k], 31) for k in range(3)]).astype(np.float32)
            smooth[..., 0] = np.minimum(smooth[..., 0], yuv[..., 0])
            soft = cv2.GaussianBlur(area.astype(np.float32), (0, 0), 4)[..., None]
            return yuv * (1 - soft) + smooth * soft
        y = yuv[..., 0]
        low = 100 if n in SMEAR else 118
        core = area & (((y > (175 if 4184 <= n <= 4202 else 160)) & (chroma(yuv) < 26)) | ((y > low) & (chroma(yuv) < 14)))
        grow = 13 if n in SMEAR else 9 if biggest < 400 else 19 if biggest < 1000 else 33
        mask = cv2.dilate(core.astype(np.uint8), draw.ellipse(grow)) > 0
        if n not in BEHIND:
            return filled(yuv, mask)
        other = self.yuv(BEHIND[n])
        other = self.bare(BEHIND[n], other)
        free = ~mask & region((0, 20, W, 252))
        other = other + np.median(yuv[free] - other[free], axis=0)
        soft = draw.soften(mask, 3)[..., None]
        return yuv * (1 - soft) + other * soft

    def card(self, row, n, yuv):
        sizes, (cx, cy) = self.sizes(n), CENTRE
        out = self.bare(n, yuv)
        for name, width in sorted(sizes, key=lambda s: s[1]):
            scale = width / INK_WIDTH
            x0, y0, x1, y1 = INK_BOX
            m = np.float32([[scale, 0, cx - (240 - x0) * scale], [0, scale, cy - (132 - y0) * scale]])
            ink = cv2.warpAffine(self.ink, m, (W, H), flags=cv2.INTER_AREA if scale < 0.9 else cv2.INTER_CUBIC).clip(0, 1)
            if n in SMEAR:
                k = SMEAR[n]
                ink = cv2.blur(ink, (1, 2 * k + 1)) * min(2.4, 1 + k / 8)
            alpha = FAINT.get(n, 1.0) if width == min(w for _, w in sizes) or n in SMEAR else 1.0
            out = paint(out, np.clip(ink, 0, 1) * alpha, WHITE)
        return out, np.abs(out - yuv).max(axis=2) > 0.6

    # -- words that flash by, larger than the screen

    def without(self, row, n, yuv):
        """The picture without the letters: from row's ref frame of the same shot where it has one, else filled in."""
        y, area, look = yuv[..., 0], region(row.box, 10) & region((0, 17, W, 255)), row.opt.get("look", "")
        ref = self.yuv(int(row.opt["ref"])) if "ref" in row.opt else None
        if "black" in row.opt:
            return np.where(area[..., None], BLACK, yuv)
        if look == "red":
            core = yuv[..., 2] - (ref[..., 2] if ref is not None else 128) > 9
        else:
            core = ((y > float(row.opt.get("thr", 150))) & (chroma(yuv) < 40)) | ((yuv[..., 2] > 175) & (yuv[..., 1] < 122))
        if ref is not None and ("smear" in row.opt or "all" in row.opt):
            core = core | (y - ref[..., 0] > 7)
        mask = cv2.dilate((area & core).astype(np.uint8), draw.ellipse(int(row.opt.get("grow", 15)))) > 0
        if ref is None:
            return filled(yuv, mask)
        free = ~mask & region((0, 20, W, 252))
        best = None
        for dx in range(-9, 10, 3):
            for dy in range(-6, 7, 3):
                moved = cv2.warpAffine(ref, np.float32([[1, 0, dx], [0, 1, dy]]), (W, H), borderMode=cv2.BORDER_REPLICATE)
                cost = float(np.abs(yuv[..., 0] - moved[..., 0])[free].mean()) + 0.02 * (abs(dx) + abs(dy))
                if best is None or cost < best[0]:
                    best = cost, moved
        moved = best[1]
        # the flash also brightens the picture: carry its contrast over
        a, b = yuv[..., 0][free] - draw.BLACK, moved[..., 0][free] - draw.BLACK
        gain = float(np.clip((a * b).sum() / max((b * b).sum(), 1), 0.6, 2.2))
        moved = np.dstack([(moved[..., 0] - draw.BLACK) * gain + draw.BLACK, (moved[..., 1:] - 128) * gain + 128])
        soft = draw.soften(mask, 4)[..., None]
        return yuv * (1 - soft) + moved.clip(0, 255) * soft

    def word(self, row):
        """(white ink, red ink) of the English, as wide as its place allows, turned by rot degrees (clockwise)."""
        x0, y0, x1, y1 = row.place
        rot, lines = float(row.opt.get("rot", 0)), row.en.split("|")
        size = 100
        styles = lambda s: draw.Style(FONT, s)
        widest = max(styles(size).width(t.replace("*", "")) for t in lines)
        size = int(min(size * (x1 - x0) / widest, (y1 - y0) / len(lines) / 0.86, 120))
        style = styles(size)
        big = np.zeros((2, H, W), np.float32)
        for i, t in enumerate(lines):
            width = style.width(t.replace("*", ""))
            base = H / 2 + (i - (len(lines) - 1) / 2) * size * 0.95 + style.cap / 2
            big = np.maximum(big, line(t, style, (W - width) / 2, base))
        m = cv2.getRotationMatrix2D((W / 2, H / 2), -rot, 1)
        m[:, 2] += (x0 + x1) / 2 - W / 2, (y0 + y1) / 2 - H / 2
        return np.stack([cv2.warpAffine(p, m, (W, H), flags=cv2.INTER_LINEAR) for p in big])

    def flash(self, row, n, yuv):
        out, inks = self.without(row, n, yuv), self.word(row)
        alpha, soft = float(row.opt.get("alpha", 1)), float(row.opt.get("soft", 0.7))
        way, _, reach = row.opt.get("smear", "").partition(":")
        if way:
            k = 2 * int(reach) + 1
            inks = np.stack([np.clip(cv2.blur(p, (k, 1) if way == "h" else (1, k)) * 2.2, 0, 1) for p in inks])
        inks = np.stack([cv2.GaussianBlur(p, (0, 0), soft) for p in inks]) * alpha
        if row.opt.get("look") == "red":        # dark strokes with a glowing red outline
            ink = inks.max(axis=0)
            rim = np.clip(cv2.dilate(ink, draw.ellipse(5)) - cv2.erode(ink, draw.ellipse(3)), 0, 1)
            out = paint(out, np.clip(cv2.GaussianBlur(rim, (0, 0), 5) * 0.8, 0, 1), RED)
            out = paint(out, ink * 0.7, (30, 122, 150))
            out = paint(out, cv2.GaussianBlur(rim, (0, 0), 0.8), RED)
        else:
            out = light(out, inks)
        return out, np.abs(out - yuv).max(axis=2) > 0.6

    def frame(self, n):
        out = self.frames[n].copy()
        active = [r for r in self.rows if r.first <= n <= r.last]
        for r in sorted(active, key=lambda r: r.kind == "sub"):     # subtitles last: a flash would take their letters for its own
            if r.kind == "sub":
                subtitle(out, r.en)
                continue
            new, touched = getattr(self, r.kind)(r, n, draw.to_yuv(out))
            if touched.any():
                draw.put(out, new, touched.astype(np.float32))
        return out

    def frames_of(self, a, b):
        self.load(a, b)
        out = np.stack([self.frame(n) for n in range(a, b)])
        for n in [n for n in self.frames if n < a]:
            del self.frames[n]
        return out
