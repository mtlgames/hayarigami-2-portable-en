"""The write gate (tools/scope.py) refuses what the build did not mean: tampering with each kind of output fails."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bootpatch  # noqa: E402
import build  # noqa: E402
import english  # noqa: E402
import gfx  # noqa: E402
import insert  # noqa: E402
import scope  # noqa: E402
from paths import ROM  # noqa: E402

FILES = build.unpack_iso(ROM)


def test_the_disc_id_cannot_change_with_the_title():
    original = FILES[scope.SFO]
    rows = json.loads((ROOT / "script/sfo.json").read_text(encoding="utf-8"))
    good = bytearray(original)
    insert.system(bytearray(), good, [{**r, "start": int(r["id"].split(":")[1], 16)} for r in rows])
    assert scope.sfo_problems(original, bytes(good), rows) == []
    good[good.index(b"ULJS00149") + 8] = ord("8")
    assert scope.sfo_problems(original, bytes(good), rows)


def test_a_redraw_or_its_twin_left_japanese_is_seen():
    key = "dat_0027_id11"
    name, original = gfx.container(key), gfx.files()[gfx.container(key)]
    intended = bytearray(original)
    want = np.array(Image.open(gfx.redraws()[key]).convert("RGBA"))
    gfx.texture(intended, key).encode(want)
    assert scope.picture_problems({name: bytes(intended)}, {name: bytes(intended)}) == []
    assert scope.picture_problems({name: original}, {name: bytes(intended)})


def test_a_boot_byte_needs_a_logged_write_over_the_originals():
    original = FILES[build.BOOT]
    at = 0x763E0  # the first string pool
    new = bytes([original[at] ^ 1])
    built = original[:at] + new + original[at+1:]
    log = [(at, original[at:at+1], new, "strings")]
    assert scope.boot_problems(original, built, log) == []
    assert scope.boot_problems(original, built, [])  # inside the allowed places, but nothing wrote it
    assert scope.boot_problems(original, built, [(at, new, new, "stale")])
    assert scope.boot_problems(original, built, log + log)
    far = original[:0x100] + bytes([original[0x100] ^ 1]) + original[0x101:]
    assert scope.boot_problems(original, far, [(0x100, original[0x100:0x101], far[0x100:0x101], "astray")])


def test_overwriting_a_patch_inside_one_step_fails_scope():
    original = FILES[build.BOOT]
    writer = english.BootWriter(original)
    bootpatch.engine(writer.elf, writer.write)
    rows = json.loads((ROOT / "script/boot.json").read_text(encoding="utf-8"))
    for row in rows:
        row["start"] = int(row["id"].split(":")[1], 16)
    english.boot(writer.elf, rows, writer.write)
    english.grid(writer.elf, writer.write)
    assert scope.boot_problems(original, bytes(writer.elf), writer.log) == []

    # Overwriting a patched instruction within the same step — even restoring the original bytes — must fail.
    off = 0x401AC  # 0x08844158 (topic size instruction)
    clobbered = english.BootWriter(original)
    bootpatch.engine(clobbered.elf, clobbered.write)
    clobbered.write(off, original[off:off+4], "engine:revert")
    problems = scope.boot_problems(original, bytes(clobbered.elf), clobbered.log)
    assert any("overlaps" in p for p in problems), problems
    assert any("overwritten" in p for p in problems), problems

    # Restoring directly on the buffer without logging also fails against the call-site write log.
    direct = english.BootWriter(original)
    bootpatch.engine(direct.elf, direct.write)
    direct.elf[off:off+4] = original[off:off+4]
    problems = scope.boot_problems(original, bytes(direct.elf), direct.log)
    assert any("overwritten" in p for p in problems), problems
