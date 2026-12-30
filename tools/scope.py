"""Does the English image differ from the original only where it should, and hold every redraw? (romdiff.py for this
disc, whose files move and grow.) Exit 1 on a write outside the allowed places or a redraw that is not in the image.

    python -X utf8 tools/scope.py

Disc: only BOOT.BIN, EBOOT.BIN, DATA.DAT, PARAM.SFO and the captioned movie. BOOT.BIN: only its string pools and
tables, the pointers to those strings, the DATA.DAT index, the name entry's alphanumeric page, the code cave and the
instructions of tools/bootpatch.py. DATA.DAT and NISPACK: only the text banks, the fonts and the redrawn pictures."""
import sys

import archives
import bootpatch
import build
import gfx
import movies
import system_text
from paths import BUILD, ROM
from system_text import BASE

TEXT = {"story.dat", "keyword.dat", "OccultFile.dat", "logic.dat", "Selecter.dat"}
FONTS = {f"Font{face}{ext}" for face in "AB" for ext in ("0.ftx", "1.ftx", "2.ftx", ".fnt", ".ftd")}


def allowed_boot(original, patched):
    """The offsets of BOOT.BIN the build may write."""
    spans = [(a, b) for a, b, _ in system_text.POOLS]
    spans += [(0x835B4, 0x836A4), (0x84768, 0x84860), (0x833D0, 0x833D0 + 80*3)]
    spans.append((archives.DATA_TABLE, archives.DATA_TABLE + archives.DATA_COUNT*archives.DATA_RECORD.size))
    spans.append((bootpatch.CODE_CAVE - BASE, bootpatch.CODE_CAVE - BASE + bootpatch.CODE_SIZE))
    spans += [(at - BASE, at - BASE + 4) for at in patched]
    bank = system_text.boot(original)
    entries = [e for e in bank.entries if not e.data and e.box != "savedata"]
    for sites in system_text.references(original, entries).values():
        for site in sites:
            kind, _, where = site.partition(":")
            if kind == "ptr":
                spans.append((int(where, 16), int(where, 16) + 4))
            elif kind in ("pair", "low"):
                spans += [(int(x, 16), int(x, 16) + 2) for x in where.split("/")]
    return {i for a, b in spans for i in range(a, b)}


def changed(old, new):
    return {name for name in old.keys() | new.keys() if old.get(name) != new.get(name)}


def main():
    old, new = build.unpack_iso(ROM), build.unpack_iso(BUILD)
    problems = []

    def expect(where, found, allowed, required=frozenset()):
        problems.extend(f"{where}: {x} changed" for x in sorted(found - allowed, key=str)[:20])
        problems.extend(f"{where}: {x} is not changed" for x in sorted(required - found, key=str)[:20])

    movie = movies.files()
    must = {build.BOOT, build.EBOOT, build.DATA, "/PSP_GAME/PARAM.SFO"} | movie.keys()
    expect("disc", changed(old, new), must, must)
    problems.extend(f"disc: {path} is not the captioned movie" for path, file in movie.items()
                    if new[path] != file.read_bytes())

    a, b = old[build.BOOT], new[build.BOOT]
    if len(a) != len(b):
        problems.append(f"BOOT.BIN: {len(a)} -> {len(b)} bytes")
    bootpatch.PATCHED.clear()
    bootpatch.engine(bytearray(a))
    offsets = {i for i, (x, y) in enumerate(zip(a, b)) if x != y}
    expect("BOOT.BIN offset", offsets, allowed_boot(a, bootpatch.PATCHED))

    pictures = {gfx.container(twin) for key in gfx.redraws() for twin in gfx.twins(key)}
    dat = {int(n[4:]) for n in pictures if n.startswith("dat_")}
    nis = {n[4:] for n in pictures if n.startswith("nis_")}
    before, after = archives.unpack_data(a, old[build.DATA]), archives.unpack_data(b, new[build.DATA])
    expect("DATA.DAT entry", changed(dict(enumerate(before)), dict(enumerate(after))),
           dat | {archives.NIS_INDEX}, dat)

    before = {m.name: m.data for m in archives.unpack_nis(before[archives.NIS_INDEX])}
    after = {m.name: m.data for m in archives.unpack_nis(after[archives.NIS_INDEX])}
    redrawn = {name for name in before if name.rsplit(".", 1)[0] in nis and name.endswith((".txp", ".dat"))}
    if len(redrawn) != len(nis):
        problems.append(f"NISPACK: {len(nis)} redrawn files, {len(redrawn)} found")
    expect("NISPACK", changed(before, after), TEXT | FONTS | redrawn, TEXT | redrawn)

    print(*problems, sep="\n")
    print(f"BOOT.BIN {len(offsets)} bytes, {len(dat)} DATA.DAT and {len(nis)} NISPACK pictures: {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
