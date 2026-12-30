"""PSP textures of the game: decode, redraw files in gfx/out/, re-encode in place (docs/re/graphics.md).

    python -X utf8 tools/gfx.py export KEY ..            original picture -> work/gfx/jp/KEY.png
    python -X utf8 tools/gfx.py check [GROUP ..]         every gfx/out/GROUP/KEY.png: size, encodes, how close it comes
    python -X utf8 tools/gfx.py show KEY .. --out FILE [--zoom 2]     original beside the redraw as the game will hold it
    python -X utf8 tools/gfx.py survey                   every graphics-text row of the survey is redrawn (or kept)
    python -X utf8 tools/gfx.py verify                   all textures decode as in work/recon_gfx and pack back unchanged

KEY: dat_0430 (a DATA.DAT entry), nis_SYS2 (a NISPACK .txp), dat_0006_s0_t9 (ANM: sub-block, texture), dat_0022_id10
(logic pack: id). A redraw is the whole picture as RGBA, same size. Only the 4x4 blocks (DXT) or pixels (palette) that
changed are written, so the rest stays the original's bytes. Textures with identical bytes (the logic packs share theirs)
are all given the redraw.
"""
import argparse
import functools
import hashlib
import struct
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))
import archives  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ISO = ROOT / "work/iso/PSP_GAME"
ART = ROOT / "gfx/out"
KEEP = ROOT / "gfx/keep.tsv"  # key<TAB>reason: Japanese left on purpose
ROWS = ROOT / "gfx/rows.tsv"  # key<TAB>group<TAB>Japanese<TAB>English: the survey, one line per picture
# x0, y0, x1, y1 of what is redrawn in a sheet that holds other sprites as well: check() allows no change outside
AREAS = {"nis_SelecterC": ((0, 36, 128, 224), (78, 0, 128, 32))}        # the class names, "Unread"
DXT1, DXT5, T4, T8 = 0x0000, 0x0002, 0x0010, 0x0100


# --- palette pictures -------------------------------------------------------------------------------------------------
def swizzled(raw, pitch, rows, undo=False):
    """PSP 16x8 byte tiles <-> lines."""
    a = np.frombuffer(bytes(raw), np.uint8)
    if undo:
        return a.reshape(rows // 8, pitch // 16, 8, 16).transpose(0, 2, 1, 3).tobytes()
    return a.reshape(rows // 8, 8, pitch // 16, 16).transpose(0, 2, 1, 3).tobytes()


class Indexed:
    """w x h pixels of 4 or 8 bits at `at`, RGBA32 palette of n colours at `pal`."""

    def __init__(self, raw, at, w, h, stride, bits, swizzle, pal, n, rows=None):
        self.raw, self.at, self.w, self.h, self.bits, self.swizzle = raw, at, w, h, bits, swizzle
        self.pitch, self.pal, self.n = stride * bits // 8, pal, n
        self.rows = rows or ((h + 7) // 8 * 8 if swizzle else h)

    @property
    def span(self):
        return self.at, self.at + self.pitch * self.rows

    def index(self):
        lines = bytes(self.raw[slice(*self.span)])
        if self.swizzle:
            lines = swizzled(lines, self.pitch, self.rows, undo=True)
        a = np.frombuffer(lines, np.uint8).reshape(self.rows, self.pitch)
        if self.bits == 4:
            a = np.stack([a & 15, a >> 4], -1).reshape(self.rows, self.pitch * 2)
        return a.copy()

    def palette(self):
        return np.frombuffer(bytes(self.raw[self.pal:self.pal + 4 * self.n]), np.uint8).reshape(-1, 4).copy()

    def decode(self):
        pal = np.zeros((256, 4), np.uint8)
        own = self.palette()[:256]
        pal[:len(own)] = own
        return pal[self.index()[:self.h, :self.w]]

    def encode(self, want):
        """Changed pixels take the nearest palette colour; colours nothing uses any more are given to the new ones."""
        index, pal, old = self.index(), self.palette()[:1 << self.bits], self.decode()
        view = index[:self.h, :self.w]
        changed = (want != old).any(-1) & ~((want[..., 3] == 0) & (old[..., 3] == 0))
        if not changed.any():
            return
        used = np.zeros(len(pal), bool)
        used[np.unique(np.concatenate([view[~changed], index[self.h:].ravel(), index[:self.h, self.w:].ravel()]))] = True
        colours, counts = np.unique(want[changed], axis=0, return_counts=True)
        for _ in range(int((~used).sum())):  # the worst served colour gets the next free slot
            have = pal[used].astype(int)
            err = distance(colours, have).min(1) * counts if len(have) else counts.astype(float)
            if err.max() == 0:
                break
            slot = int(np.flatnonzero(~used)[0])
            pal[slot], used[slot] = colours[err.argmax()], True
        slots = np.flatnonzero(used)
        view[changed] = slots[distance(want[changed], pal[slots].astype(int)).argmin(1)]
        if self.bits == 4:
            index = index[:, ::2] | index[:, 1::2] << 4
        lines = index.astype(np.uint8).tobytes()
        self.raw[slice(*self.span)] = swizzled(lines, self.pitch, self.rows) if self.swizzle else lines
        self.raw[self.pal:self.pal + 4 * len(pal)] = pal.tobytes()


def distance(a, b):
    """Squared distance of every RGBA in a to every one in b, colours weighed by how solid they are."""
    a, b = a.astype(float), b.astype(float)
    pa, pb = a[:, :3] * a[:, 3:] / 255, b[:, :3] * b[:, 3:] / 255
    return ((pa[:, None] - pb[None]) ** 2).sum(-1) + 1.5 * (a[:, None, 3] - b[None, :, 3]) ** 2


# --- DXT --------------------------------------------------------------------------------------------------------------
class Dxt:
    def __init__(self, raw, at, w, h, stride, kind):
        self.raw, self.at, self.w, self.h, self.kind = raw, at, w, h, kind
        self.across, self.down = (stride + 3) // 4, (h + 3) // 4
        self.size = 16 if kind == DXT5 else 8

    @property
    def span(self):
        return self.at, self.at + self.across * self.down * self.size

    def blocks(self):
        return np.frombuffer(bytes(self.raw[slice(*self.span)]), np.uint8).reshape(-1, self.size).copy()

    def decode(self):
        return self.whole(unpack(self.blocks(), self.kind))[:self.h, :self.w]

    def whole(self, cells):
        return cells.reshape(self.down, self.across, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(
            self.down * 4, self.across * 4, 4)

    def encode(self, want):
        blocks = self.blocks()
        old = unpack(blocks, self.kind)
        full = self.whole(old).copy()
        full[:self.h, :self.w] = want
        new = full.reshape(self.down, 4, self.across, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4)
        differ = (new != old) & ~((new[..., 3:] == 0) & (old[..., 3:] == 0))
        changed = differ.any((1, 2))
        if changed.any():
            blocks[changed] = pack(new[changed], self.kind)
            self.raw[slice(*self.span)] = blocks.tobytes()


def rgb565(c):
    r, g, b = c >> 11 & 31, c >> 5 & 63, c & 31
    return np.stack([r << 3, g << 2, b << 3], -1).astype(int)


def ramp(c0, c1, kind):
    """(n, 4, 4) RGBA of the four colours a block can show."""
    a, b = rgb565(c0), rgb565(c1)
    out = np.full((len(c0), 4, 4), 255, int)
    out[:, 0, :3], out[:, 1, :3] = a, b
    out[:, 2, :3], out[:, 3, :3] = (2 * a + b) // 3, (a + 2 * b) // 3
    if kind == DXT1:
        three = c0 <= c1
        out[three, 2, :3] = (a + b)[three] // 2
        out[three, 3] = 0
    return out


def alphas(a0, a1):
    a0, a1 = a0.astype(int), a1.astype(int)
    eight = np.stack([a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)], -1)
    six = np.stack([a0, a1] + [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [a0 * 0, a0 * 0 + 255], -1)
    return np.where((a0 > a1)[:, None], eight, six)


def unpack(blocks, kind):
    """(n, 16, 4) RGBA. A PSP block: 4 bytes of 2-bit indices, the two colours; DXT5 adds 6 bytes of alpha indices, a0, a1."""
    c = blocks[:, 4:8].copy().view("<u2").astype(int)
    bits = blocks[:, :4].copy().view("<u4")[:, 0]
    index = np.stack([(bits >> 2 * i) & 3 for i in range(16)], -1).astype(int)
    out = np.take_along_axis(ramp(c[:, 0], c[:, 1], kind), index[..., None], 1)
    if kind == DXT5:
        word = sum(blocks[:, 8 + i].astype(np.uint64) << np.uint64(8 * i) for i in range(6))
        ai = np.stack([(word >> np.uint64(3 * i)) & np.uint64(7) for i in range(16)], -1).astype(int)
        out[..., 3] = np.take_along_axis(alphas(blocks[:, 14], blocks[:, 15]), ai, 1)
    return out.astype(np.uint8)


def to565(c):
    r = np.clip(np.rint(c[:, 0] / 8), 0, 31).astype(int)
    g = np.clip(np.rint(c[:, 1] / 4), 0, 63).astype(int)
    b = np.clip(np.rint(c[:, 2] / 8), 0, 31).astype(int)
    return b | g << 5 | r << 11


def pack(cells, kind):
    """Encode (n, 16, 4) RGBA blocks: endpoints on the main axis of the colours, then least squares, keep the best."""
    n, rgb, alpha = len(cells), cells[..., :3].astype(float), cells[..., 3].astype(float)
    clear = alpha < 128 if kind == DXT1 else np.zeros(alpha.shape, bool)
    weight = np.where(clear, 0, 1.0) if kind == DXT1 else alpha / 255 + 1e-3
    total = weight.sum(1)[:, None]
    total[total == 0] = 1
    mean = (rgb * weight[..., None]).sum(1) / total
    off = rgb - mean[:, None]
    cov = np.einsum("nij,nik,ni->njk", off, off, weight)
    axis = np.linalg.eigh(cov)[1][..., -1]
    along = np.einsum("nij,nj->ni", off, axis)
    seen = weight > (0 if kind == DXT1 else 0.02)
    lo = np.where(seen, along, np.inf).min(1)
    hi = np.where(seen, along, -np.inf).max(1)
    lo, hi = np.where(np.isfinite(lo), lo, 0), np.where(np.isfinite(hi), hi, 0)
    tries = [(mean + axis * (lo + s * (hi - lo))[:, None], mean + axis * (hi - s * (hi - lo))[:, None])
             for s in (0, 0.06, 0.15)]
    best = np.full(n, np.inf)
    out = np.zeros((n, 16 if kind == DXT5 else 8), np.uint8)
    holes = clear.any(1)

    def keep(p, q):
        c0, c1 = to565(p), to565(q)
        swap = np.where(holes, c0 > c1, c0 < c1)
        c0, c1 = np.where(swap, c1, c0), np.where(swap, c0, c1)
        colours = ramp(c0, c1, kind)
        err = ((rgb[:, :, None] - colours[:, None, :, :3]) ** 2).sum(-1)
        if kind == DXT1:
            err = np.where((colours[:, None, :, 3] == 0) & ~clear[..., None], np.inf, err)
        index = err.argmin(-1)
        if kind == DXT1:
            index = np.where(clear, 3, index)
        cost = (np.take_along_axis(err, index[..., None], -1)[..., 0] * weight).sum(1)
        better = cost < best
        best[better] = cost[better]
        word = sum(index[:, i].astype(np.uint32) << np.uint32(2 * i) for i in range(16))
        out[better, :4] = word.astype("<u4")[better].view(np.uint8).reshape(-1, 4) if better.any() else out[better, :4]
        ends = np.stack([c0, c1], -1).astype("<u2")
        out[better, 4:8] = ends[better].copy().view(np.uint8).reshape(-1, 4)
        # the share of colour 0 at each pixel, for the least squares step
        share = np.array([1, 0, 2 / 3, 1 / 3])[index]
        share = np.where((holes[:, None]) & (index == 2), 0.5, share)
        return share

    for p, q in tries:
        for _ in range(3):
            t = keep(p, q)
            w = weight
            aa, bb, ab = (w * t * t).sum(1), (w * (1 - t) ** 2).sum(1), (w * t * (1 - t)).sum(1)
            ax = (rgb * (w * t)[..., None]).sum(1)
            bx = (rgb * (w * (1 - t))[..., None]).sum(1)
            det = aa * bb - ab * ab
            good = det > 1e-6
            det = np.where(good, det, 1)[:, None]
            np_, nq = (ax * bb[:, None] - bx * ab[:, None]) / det, (bx * aa[:, None] - ax * ab[:, None]) / det
            p, q = np.where(good[:, None], np_, p), np.where(good[:, None], nq, q)
    if kind == DXT5:
        a0, a1 = alpha.max(1).astype(int), alpha.min(1).astype(int)
        flat = a0 == a1
        index = np.abs(alphas(a0, a1)[:, None] - alpha[..., None]).argmin(-1)
        # clear and solid at once with something between: the other mode has exact 0 and 255
        inner = np.where((alpha > 0) & (alpha < 255), alpha, np.nan)
        some = ~np.isnan(inner).all(1) & (a0 == 255) & (a1 == 0)
        if some.any():
            low = np.nanmin(inner[some], 1).astype(int)
            high = np.nanmax(inner[some], 1).astype(int)
            table = alphas(low, high)
            alt = np.abs(table[:, None] - alpha[some][..., None])
            now = np.abs(alphas(a0, a1)[some][:, None] - alpha[some][..., None])
            win = (alt.min(-1) ** 2).sum(1) < (now.min(-1) ** 2).sum(1)
            rows = np.flatnonzero(some)[win]
            a0[rows], a1[rows], index[rows] = low[win], high[win], alt.argmin(-1)[win]
        index[flat] = 0
        word = sum(index[:, i].astype(np.uint64) << np.uint64(3 * i) for i in range(16))
        out[:, 8:14] = word.astype("<u8").view(np.uint8).reshape(-1, 8)[:, :6]
        out[:, 14], out[:, 15] = a0, a1
    return out


# --- containers -------------------------------------------------------------------------------------------------------
def txp(raw, at=0):
    w, h, _, _, kind, n, count, swizzle, _, stride = struct.unpack_from("<HHBBHHHBBH", raw, at)
    if kind in (DXT1, DXT5):
        return Dxt(raw, at + 16, w, h, stride, kind)
    bits = {T4: 4, T8: 8}[kind]
    rows = (h + 7) // 8 * 8 if swizzle else h
    return Indexed(raw, at + 16 + 4 * n * count, w, h, stride, bits, swizzle, at + 16, n * count, rows)


def anm(raw):
    """{s_t: texture}. Palettes and textures of a sub-block are lists; a texture uses the palette of its own number,
    or the first."""
    out, at = {}, 16
    for s in range(struct.unpack_from("<I", raw)[0]):
        size = struct.unpack_from("<I", raw, at)[0]
        pals, texs = struct.unpack_from("<HH", raw, at + 0x0C)
        offs = struct.unpack_from("<9I", raw, at + 0x18)
        palettes = [struct.unpack_from("<II", raw, at + offs[3] + 8 * i) for i in range(pals)]
        for t in range(texs):
            off, w, h, _, _, stride, bpp, u1, _, swiz = struct.unpack_from("<IHHBBHBBBB", raw, at + offs[4] + 16 * t)
            out[f"s{s}_t{t}"] = (at + off, w, h, stride, bpp, swiz, [(at + p, n) for p, n in palettes], u1)
        at += size
    return out


@functools.cache
def files():
    """{name: bytes}: dat_0000.., nis_NAME of the original disc. Never written to."""
    boot = (ISO / "SYSDIR/BOOT.BIN").read_bytes()
    data = archives.unpack_data(boot, (ISO / "USRDIR/DATA.DAT").read_bytes())
    out = {f"dat_{i:04d}": bytes(data[i]) for i in range(archives.NIS_INDEX) if i <= 1032}
    for f in archives.unpack_nis(bytes(data[archives.NIS_INDEX])):
        if f.name.endswith((".txp", ".dat")) and (f.name.endswith(".txp") or f.name.startswith("anm")):
            out["nis_" + f.name.removesuffix(".txp").removesuffix(".dat")] = bytes(f.data)
    return out


def container(key):
    return "_".join(key.split("_")[:2]) if key.startswith(("dat_", "nis_anm")) else key


def texture(raw, key):
    """The texture `key` in the container `raw` (a bytearray, to encode into)."""
    part = key[len(container(key)) + 1:]
    if not part:
        return txp(raw)
    if part.startswith("id"):
        for i in range(struct.unpack_from("<I", raw, 4)[0]):
            number, off = struct.unpack_from("<II", raw, 8 + 8 * i)
            if number == int(part[2:]):
                return txp(raw, off)
        raise KeyError(key)
    at, w, h, stride, bpp, swizzle, palettes, number = anm(raw)[part]
    pal, n = palettes[number if number < len(palettes) else 0]
    return Indexed(raw, at, w, h, stride, bpp, swizzle, pal, n)


@functools.cache
def pack_ids():
    """{key: hash of its bytes} for all logic-pack textures."""
    out = {}
    for i in range(22, 31):
        raw = files()[f"dat_{i:04d}"]
        entries = sorted((struct.unpack_from("<II", raw, 8 + 8 * k)[::-1] for k in range(struct.unpack_from("<I", raw, 4)[0])))
        ends = [off for off, _ in entries[1:]] + [len(raw)]
        for (off, number), end in zip(entries, ends):
            out[f"dat_{i:04d}_id{number}"] = hashlib.sha1(raw[off:txp(raw, off).span[1]]).hexdigest()
    return out


def twins(key):
    ids = pack_ids()
    return [k for k in ids if ids[k] == ids[key]] if key in ids else [key]


def original(key):
    return Image.fromarray(texture(files()[container(key)], key).decode(), "RGBA")


def encoded(key, picture):
    """(container bytes, the picture as the game will show it)."""
    raw = bytearray(files()[container(key)])
    t = texture(raw, key)
    want = np.array(picture.convert("RGBA"))
    if want.shape[:2] != (t.h, t.w):
        raise ValueError(f"{key}: {picture.size}, the texture is {t.w}x{t.h}")
    t.encode(want)
    return raw, texture(raw, key).decode()


def redraws(groups=()):
    """{key: path} of gfx/out."""
    out = {}
    for path in sorted(ART.glob("*/*.png")):
        if groups and path.parent.name not in groups:
            continue
        if path.stem in out:
            raise ValueError(f"{path.stem} is drawn twice: {out[path.stem]} and {path}")
        out[path.stem] = path
    return out


def patched():
    """{container: new bytes} with every redraw in place, for the build."""
    out = {}
    for key, path in redraws().items():
        want = np.array(Image.open(path).convert("RGBA"))
        for twin in twins(key):
            name = container(twin)
            texture(out.setdefault(name, bytearray(files()[name])), twin).encode(want)
    return {k: bytes(v) for k, v in out.items()}


# --- commands ---------------------------------------------------------------------------------------------------------
def on_grey(a):
    a = a.astype(int)
    return (a[..., :3] * a[..., 3:] + 128 * (255 - a[..., 3:])) // 255


def check(groups):
    bad = 0
    found = redraws(groups)
    for key, path in found.items():
        try:
            picture = Image.open(path).convert("RGBA")
            _, got = encoded(key, picture)
            want, old = np.array(picture), np.array(original(key))
            err = np.abs(on_grey(got) - on_grey(want)).max(-1)
            if (want == old).all():
                raise ValueError("unchanged from the Japanese")
            if key in AREAS:
                other = (want != old).any(-1)
                for x0, y0, x1, y1 in AREAS[key]:
                    other[y0:y1, x0:x1] = False
                if other.any():
                    raise ValueError(f"{other.sum()} pixels changed outside its areas")
            if err.mean() > 6 or (err > 90).mean() > 0.01:
                raise ValueError(f"comes out different: mean {err.mean():.1f}, {(err > 90).sum()} pixels far off")
        except (ValueError, KeyError) as e:
            bad += 1
            print(f"{key}: {e}")
    print(f"{len(found)} redraws, {bad} problems")
    return 1 if bad else 0


def survey():
    """Every picture of gfx/rows.tsv has a redraw, or a reason in gfx/keep.tsv."""
    rows = [line.split("\t") for line in ROWS.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
    keep = {line.split("\t")[0] for line in KEEP.read_text(encoding="utf-8").splitlines() if line.count("\t") == 1}
    have = set(redraws())
    left = [r[0] for r in rows if r[0] not in have and r[0] not in keep]
    print(f"{len(rows)} pictures with Japanese: {sum(r[0] in have for r in rows)} redrawn, "
          f"{sum(r[0] in keep for r in rows)} kept, {len(left)} left")
    print("\n".join(left[:60]))
    return 1 if left else 0


def show(keys, out, zoom):
    tiles, found = [], redraws()
    for key in keys:
        pair = [on_grey(np.array(original(key)))]
        if key in found:
            pair.append(on_grey(encoded(key, Image.open(found[key]))[1]))
        tiles.append(np.concatenate([np.pad(p, ((0, 6), (0, 6), (0, 0)), constant_values=255) for p in pair], 1))
    wide = max(t.shape[1] for t in tiles)
    sheet = np.concatenate([np.pad(t, ((0, 0), (0, wide - t.shape[1]), (0, 0)), constant_values=255) for t in tiles])
    im = Image.fromarray(sheet.astype(np.uint8))
    im.resize((im.width * zoom, im.height * zoom), Image.NEAREST).save(out)
    print(f"{out}: {im.width * zoom}x{im.height * zoom}")
    return 0


def verify():
    """Decode against the survey's pictures; writing a picture back unchanged keeps every byte."""
    folder = ROOT / "work/recon_gfx/all"

    def one(line):
        name, *_, source = line.split("\t")
        key = source.split(",")[0].removesuffix(".txp").replace("nis_anm0000.dat", "nis_anm0000")
        if container(key) not in files() or name.startswith("trp1"):
            return None
        want = np.array(Image.open(folder / name).convert("RGBA"))
        got = np.array(original(key))
        if want.shape != got.shape or np.abs(want.astype(int) - got).max() > 8:
            return f"{key}: decodes differently"
        if bytes(encoded(key, Image.fromarray(got))[0]) != files()[container(key)]:
            return f"{key}: writing it back changes bytes"
        return ""

    files()
    with ThreadPoolExecutor(6) as pool:
        out = [r for r in pool.map(one, (folder / "index.tsv").read_text(encoding="utf-8").splitlines()[1:])
               if r is not None]
    bad = [r for r in out if r]
    print("\n".join(bad))
    print(f"{len(out)} textures, {len(bad)} problems")
    return 1 if bad else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("export", "check", "show", "survey", "verify"))
    p.add_argument("names", nargs="*")
    p.add_argument("--out", default="work/gfx/show.png")
    p.add_argument("--zoom", type=int, default=2)
    a = p.parse_args()
    if a.command == "export":
        folder = ROOT / "work/gfx/jp"
        folder.mkdir(parents=True, exist_ok=True)
        for key in a.names:
            original(key).save(folder / f"{key}.png")
        return 0
    if a.command == "show":
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        return show(a.names, a.out, a.zoom)
    return {"check": lambda: check(a.names), "survey": survey, "verify": verify}[a.command]()


if __name__ == "__main__":
    sys.exit(main())
