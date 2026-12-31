"""Final-image Japanese scan (skill's jp_left.py) with reachability checks on every text-bearing rebuilt file.

    python -X utf8 tools/jp_scan.py

Unpacks build/hayarigami2_portable_en.iso and runs jp_left.py (both default --sjis and --sjis --kanji-runs --min 2) on:
- BOOT.BIN: every reachable NUL-terminated string in merged text POOLS, menu_item and savedata tables (--slots --dbcs,
  so row-0x85 2-byte proportional Latin aliases are walked in 2-byte steps), plus a whole-file default scan with
  docs/jp-known.txt (which documents the monotonic u16 lookup table at 0x7B980..0x7BA20; name-entry kana grids are
  1 char + NUL per cell and kept intentionally for kana input).
- PARAM.SFO: whole file.
- Selecter.dat: all 10 chapter / chapter_short fields (XOR-decoded).
- keyword.dat: all 1,299 pointer slots (433 x 3; excludes the unreferenced duplicate suffix after the last entry,
  tools/resident.py:39-40).
- OccultFile.dat: all 200 indexed article titles and body lines (XOR-decoded; excludes the unindexed dead tail after
  entry 200, tools/resident.py:57-69).
- logic.dat: all reachable logic_topic slots and logic_profile lines (XOR-decoded; excludes topic-0 NUL-leading
  keyword slots and stale bytes past NUL terminators in fixed 46-byte topic slots, tools/resident.py:87-95).
- story.dat: all reachable in-message text runs, ruby/keyword arguments and special text commands (XOR-decoded;
  excludes binary bytecode opcodes and the two unreachable out-of-message strays, tools/story.py:137).

Exits 1 on any reachable Japanese hit."""
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import archives
import build
import resident
import story
import system_text
from paths import BUILD, ROOT
from skill import SKILL
from textfmt import XOR, align, u16, u32

JP_LEFT = Path(SKILL) / "scripts/jp_left.py"
BOOT_KNOWN = ROOT / "docs/jp-known.txt"


def run_jp_left(target, *extra):
    cmd = [sys.executable, "-X", "utf8", str(JP_LEFT), str(target), "--sjis", "--limit", "50", *extra]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return p.returncode, (p.stdout + p.stderr).strip()


def boot_slots(raw):
    """(slot, target) for every non-empty string in merged POOLS, menu_item and savedata."""
    merged = []
    for a, b, _ in sorted(system_text.POOLS):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(b, merged[-1][1])
        else:
            merged.append([a, b])
    slots = []
    for a, b in merged:
        pos = a
        while pos < b:
            if raw[pos] == 0:
                pos += 4
                continue
            end = raw.index(0, pos, b)
            slots.append((pos, pos))
            pos = align(end + 1)
    for pos in range(0x835B4, 0x836A4, 24):
        slots.append((pos, pos))
    for pos in (0x84768, 0x84794, 0x847BC):
        slots.append((pos, pos))
    return slots


def selecter_decoded(raw):
    dec = bytearray(raw)
    slots = []
    for i in range(10):
        a = u32(raw, 4 + 4 * i)
        for off, sz in ((0, 32), (32, 16)):
            end = raw.index(0, a + off, a + off + sz)
            dec[a + off:end] = raw[a + off:end].translate(XOR)
            slots.append((4 + 4 * i, a + off))
    return bytes(dec), slots


def keyword_slots(raw):
    count = u32(raw)
    slots = []
    for row in range(4, 4 + count * 28, 28):
        for ptr in (4, 16, 20):
            slots.append((row + ptr, u32(raw, row + ptr)))
    return slots


def occult_decoded(raw):
    dec = bytearray(raw)
    slots = []
    for i, a in enumerate(resident.directory(raw, 200)):
        end = raw.index(0, a + 8, a + 78)
        dec[a + 8:end] = raw[a + 8:end].translate(XOR)
        slots.append((8 + 8 * i, a + 8))
        count = u16(raw, a + 6)
        pos = a + 92
        for _ in range(count):
            end = raw.index(0, pos)
            dec[pos:end] = raw[pos:end].translate(XOR)
            slots.append((a + 6, pos))
            pos = end + 1
    return bytes(dec), slots


def logic_decoded(raw):
    dec = bytearray(raw)
    slots = []
    offsets = resident.directory(raw, 8)
    for a, b in zip(offsets, offsets[1:] + [len(raw)]):
        first = u32(raw, a + 16)
        recs = sorted(u32(raw, i) for i in range(a + 16, first, 4))
        for x, y in zip(recs, recs[1:] + [b]):
            count, flag = raw[x + 1], u16(raw, x + 2)
            if count and y - x == 4 + count * 48:
                if raw[x]:
                    for pos in range(x + 6, y, 48):
                        end = raw.index(0, pos, pos + 46)
                        dec[pos:end] = raw[pos:end].translate(XOR)
                        slots.append((x, pos))
            elif y - x >= 36 and flag in (4, 5):
                pos = x + 4
                for _ in range(flag):
                    end = raw.index(0, pos)
                    dec[pos:end] = raw[pos:end].translate(XOR)
                    slots.append((x, pos))
                    pos = end + 1
    return bytes(dec), slots


def story_decoded(raw):
    dec = bytearray(raw)
    ranges = []
    pos = u32(raw)
    in_msg = False
    while pos < len(raw):
        if raw[pos] != 255:
            end = raw.index(255, pos)
            if in_msg:
                raw_len = len(raw[pos:end].rstrip(b"\0"))
                if raw_len:
                    dec[pos:pos + raw_len] = raw[pos:pos + raw_len].translate(XOR)
                    ranges.append((pos, pos + raw_len - 1))
            pos = end
            continue
        length, op = raw[pos + 1], u16(raw, pos + 2)
        end = pos + align(length)
        if op == 3:
            in_msg = True
        elif op == 4:
            in_msg = False
        elif op == 0xD0:
            s0, s1 = pos + 5, pos + length - 1
            if s1 > s0:
                dec[s0:s1] = raw[s0:s1].translate(XOR)
                ranges.append((s0, s1 - 1))
        elif op == 0x7DD:
            s0, s1 = pos + 7, pos + length - 1
            if s1 > s0:
                dec[s0:s1] = raw[s0:s1].translate(XOR)
                ranges.append((s0, s1 - 1))
        elif op in story.SPECIAL:
            head = story.SPECIAL[op][1]
            s0, s1 = pos + 4 + head, pos + length - (1 if op == 0x3E9 else 2)
            if s1 > s0:
                dec[s0:s1] = raw[s0:s1].translate(XOR)
                ranges.append((s0, s1 - 1))
        pos = end
    return bytes(dec), ranges


def scan_buffers(boot, sfo, members):
    """Run jp_left.py across all decoded reachable text buffers. Returns a list of failure descriptions."""
    failures = []
    with TemporaryDirectory() as tmp:
        d = Path(tmp)

        def check(name, data, mode, spec=None, extra_known=None):
            path = d / name
            path.write_bytes(data)
            args = []
            if mode == "slots":
                sf = d / f"{name}.slots"
                sf.write_text("".join(f"{s:x} {t:x}\n" for s, t in spec), encoding="utf-8")
                args += ["--slots", str(sf), "--dbcs"]
            elif mode == "ranges":
                rf = d / f"{name}.ranges"
                rf.write_text("".join(f"{a:x}-{b:x}\n" for a, b in spec), encoding="utf-8")
                args += ["--ranges", str(rf)]
            if extra_known:
                args += ["--known", str(extra_known)]
            modes = [("default", [])] if extra_known else [("default", []), ("kanji-2", ["--kanji-runs", "--min", "2"])]
            for label, flags in modes:
                rc, out = run_jp_left(path, *args, *flags)
                if rc:
                    failures.append(f"{name} ({label}):\n{out}")

        check("BOOT.BIN.text", boot, "slots", boot_slots(boot))
        check("BOOT.BIN", boot, "whole", extra_known=BOOT_KNOWN)
        check("PARAM.SFO", sfo, "whole")

        sel_data, sel_slots = selecter_decoded(members["Selecter.dat"])
        check("Selecter.dat", sel_data, "slots", sel_slots)
        check("keyword.dat", members["keyword.dat"], "slots", keyword_slots(members["keyword.dat"]))

        occ_data, occ_slots = occult_decoded(members["OccultFile.dat"])
        check("OccultFile.dat", occ_data, "slots", occ_slots)

        lg_data, lg_slots = logic_decoded(members["logic.dat"])
        check("logic.dat", lg_data, "slots", lg_slots)

        st_data, st_ranges = story_decoded(members["story.dat"])
        check("story.dat", st_data, "ranges", st_ranges)
    return failures


def main(iso=BUILD):
    files = build.unpack_iso(iso)
    boot = files[build.BOOT]
    sfo = files["/PSP_GAME/PARAM.SFO"]
    entries = archives.unpack_data(boot, files[build.DATA])
    members = {m.name: m.data for m in archives.unpack_nis(entries[archives.NIS_INDEX])}
    failures = scan_buffers(boot, sfo, members)
    if failures:
        print(*failures, sep="\n\n")
        return 1
    print("jp_scan: 0 reachable Japanese runs across BOOT.BIN, PARAM.SFO and 5 NISPACK banks")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
