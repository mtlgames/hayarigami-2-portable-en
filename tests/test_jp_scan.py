"""Final-image Japanese scan (tools/jp_scan.py): catches reachable Japanese left in rebuilt files."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import archives  # noqa: E402
import bootpatch  # noqa: E402
import build  # noqa: E402
import english  # noqa: E402
import insert  # noqa: E402
import jp_scan  # noqa: E402
from paths import ROM  # noqa: E402
from textfmt import XOR, u32  # noqa: E402


def test_jp_scan_catches_reachable_japanese_in_boot_and_banks():
    files = build.unpack_iso(ROM)
    writer = english.BootWriter(files[build.BOOT])
    bootpatch.engine(writer.elf, writer.write)
    boot_rows = json.loads((ROOT / "script/boot.json").read_text(encoding="utf-8"))
    for row in boot_rows:
        row["start"] = int(row["id"].split(":")[1], 16)
    english.boot(writer.elf, boot_rows, writer.write)
    english.grid(writer.elf, writer.write)
    boot = bytes(writer.elf)

    sfo = bytearray(files["/PSP_GAME/PARAM.SFO"])
    sfo_rows = json.loads((ROOT / "script/sfo.json").read_text(encoding="utf-8"))
    for row in sfo_rows:
        row["start"] = int(row["id"].split(":")[1], 16)
    insert.system(bytearray(), sfo, sfo_rows)

    entries = archives.unpack_data(files[build.BOOT], files[build.DATA])
    orig_members = {m.name: m.data for m in archives.unpack_nis(entries[archives.NIS_INDEX])}
    rows = english.banks()

    select = bytearray(orig_members["Selecter.dat"])
    for row in rows["chapter"]:
        insert.fixed(select, row, english.inverted(row["en"]))
    kw = insert.keywords(orig_members["keyword.dat"], {r["start"]: r for r in rows["keyword"]}, english.plain)
    occ = insert.records(orig_members["OccultFile.dat"], rows["occult"], True, english.inverted)
    lg = insert.records(orig_members["logic.dat"], rows["logic"], False, english.inverted)
    # Minimal valid story.dat (header + one empty label + one English message)
    st = b"\x08\0\0\0\0\0\0\0" + b"\xff\x08\x03\x00\x00\x00\x00\x00" + b"Hello!".translate(XOR) + b"\0\0\xff\x04\x04\x00"
    members = {"Selecter.dat": bytes(select), "keyword.dat": kw, "OccultFile.dat": occ, "logic.dat": lg, "story.dat": st}
    assert jp_scan.scan_buffers(boot, bytes(sfo), members) == []

    # Inject a 2-kanji Japanese string into a reachable BOOT.BIN string slot
    bad_boot = bytearray(boot)
    bad_boot[0x763E0:0x763E5] = "怪異".encode("cp932") + b"\0"
    assert any("BOOT.BIN.text" in f for f in jp_scan.scan_buffers(bytes(bad_boot), bytes(sfo), members))

    # Inject a 2-kanji Japanese string into Selecter.dat
    bad_sel = bytearray(members["Selecter.dat"])
    first = u32(bad_sel, 4)
    bad_sel[first:first + 5] = "怪異".encode("cp932").translate(XOR) + b"\0"
    assert any("Selecter.dat" in f for f in jp_scan.scan_buffers(boot, bytes(sfo), {**members, "Selecter.dat": bytes(bad_sel)}))

    # Inject a 2-kanji Japanese string into story.dat message text
    bad_st = b"\x08\0\0\0\0\0\0\0" + b"\xff\x08\x03\x00\x00\x00\x00\x00" + "怪異".encode("cp932").translate(XOR) + b"\xff\x04\x04\x00"
    assert any("story.dat" in f for f in jp_scan.scan_buffers(boot, bytes(sfo), {**members, "story.dat": bad_st}))
