"""Does the English image differ from the original only where it should, and hold what was meant? (romdiff.py for this
disc, whose files move and grow.) Exit 1 on any other write, or a redraw or title that is not in the image as encoded.

    python -X utf8 tools/scope.py

Disc: only BOOT.BIN, EBOOT.BIN, DATA.DAT, PARAM.SFO and the captioned movie. PARAM.SFO: the title and its length,
exactly as script/sfo.json says. BOOT.BIN: every changed byte has a write of the build's log (build/boot_writes.txt)
that found the original's bytes there, no two writes overlap, and each lies in the string pools and tables, the pointers
to those strings, the DATA.DAT index, the name entry's alphanumeric page, the code cave or an instruction of
tools/bootpatch.py. DATA.DAT and NISPACK: only the text banks, the fonts and the redrawn pictures, and every picture
and its twins byte for byte as tools/gfx.py encodes the redraws."""
import json
import sys

import archives
import bootpatch
import build
import gfx
import insert
import movies
import romdiff
import system_text
from paths import BUILD, ROM, ROOT
from system_text import BASE
from textfmt import u16, u32

SFO = "/PSP_GAME/PARAM.SFO"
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


def boot_problems(original, built, log):
    """log: (offset, original bytes, new bytes, step) of each write."""
    if len(original) != len(built):
        return [f"BOOT.BIN: {len(original)} -> {len(built)} bytes"]
    bootpatch.PATCHED.clear()
    bootpatch.engine(bytearray(original))
    allowed = allowed_boot(original, bootpatch.PATCHED)
    errors, _ = romdiff.check(original, built, [], log)
    errors += [f"0x{at:06X}: {by} writes outside the allowed places" for at, old, _, by in log
               if not allowed.issuperset(range(at, at + len(old)))]
    return [f"BOOT.BIN {error}" for error in errors[:20]]


def sfo_problems(original, built, rows):
    """The title and the length of its field are the only things that change, to exactly the English."""
    rows = [{**row, "start": int(row["id"].split(":")[1], 16)} for row in rows]
    want = bytearray(original)
    insert.system(bytearray(), want, rows)
    allowed = set()
    for row in rows:
        slot = row["start"] - u32(original, 12)
        i, = [i for i in range(20, 20 + 16*u32(original, 16), 16) if u32(original, i + 12) == slot]
        allowed |= set(range(row["start"], int(row["end"], 16))) | set(range(i + 4, i + 8))
    if len(built) != len(original):
        return [f"PARAM.SFO: {len(original)} -> {len(built)} bytes"]
    problems = [f"PARAM.SFO 0x{i:x}: changed outside the title" for i, (a, b) in enumerate(zip(original, built))
                if a != b and i not in allowed]
    return problems[:20] or ([] if built == want else ["PARAM.SFO: the title is not the English of script/sfo.json"])


def picture_problems(built, intended):
    """{container: bytes} of the image and as tools/gfx.py encodes it, twins and unchanged textures included."""
    return [f"{name}: the picture is not the redraw as encoded" for name, data in sorted(intended.items())
            if built.get(name) != data]


def changed(old, new):
    return {name for name in old.keys() | new.keys() if old.get(name) != new.get(name)}


def main():
    old, new = build.unpack_iso(ROM), build.unpack_iso(BUILD)
    problems = []

    def expect(where, found, allowed, required=frozenset()):
        problems.extend(f"{where}: {x} changed" for x in sorted(found - allowed, key=str)[:20])
        problems.extend(f"{where}: {x} is not changed" for x in sorted(required - found, key=str)[:20])

    movie = movies.files()
    must = {build.BOOT, build.EBOOT, build.DATA, SFO} | movie.keys()
    expect("disc", changed(old, new), must, must)
    problems.extend(f"disc: {path} is not the captioned movie" for path, file in movie.items()
                    if new[path] != file.read_bytes())

    a, b = old[build.BOOT], new[build.BOOT]
    log = romdiff.load_writes(str(BUILD.parent / "boot_writes.txt"))
    problems += boot_problems(a, b, log)
    problems += sfo_problems(old[SFO], new[SFO], json.loads((ROOT / "script/sfo.json").read_text(encoding="utf-8")))

    intended = gfx.patched()
    dat = {int(n[4:]) for n in intended if n.startswith("dat_")}
    nis = {n[4:] for n in intended if n.startswith("nis_")}
    before, after = archives.unpack_data(a, old[build.DATA]), archives.unpack_data(b, new[build.DATA])
    expect("DATA.DAT entry", changed(dict(enumerate(before)), dict(enumerate(after))),
           dat | {archives.NIS_INDEX}, dat)
    built = {f"dat_{i:04d}": bytes(after[i]) for i in dat}

    before = {m.name: m.data for m in archives.unpack_nis(before[archives.NIS_INDEX])}
    after = {m.name: m.data for m in archives.unpack_nis(after[archives.NIS_INDEX])}
    redrawn = {name for name in before if name.rsplit(".", 1)[0] in nis and name.endswith((".txp", ".dat"))}
    built |= {f"nis_{name.rsplit('.', 1)[0]}": bytes(after[name]) for name in redrawn}
    expect("NISPACK", changed(before, after), TEXT | FONTS | redrawn, TEXT | redrawn)
    problems += picture_problems(built, intended)

    print(*problems, sep="\n")
    print(f"BOOT.BIN {len(log)} writes, {len(dat)} DATA.DAT and {len(nis)} NISPACK pictures: {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
