"""PSP English text insertion, shared by marker and translation builds."""
import re
from pathlib import Path
from struct import pack_into
from tempfile import TemporaryDirectory

import archives
import build
import check_rom
import iso9660
import resident
import story
from paths import ROM
from textfmt import XOR, padded, require, u16, u32

# Unassigned CP932 row 85. Preserve 2-byte stepping, including spaces.
LETTERS = {chr(32+i): bytes([0x85, 64+i+(i >= 63)]) for i in range(95)}


def latin(text):
    return b"".join(LETTERS[c] for c in text)


def inverted(text):
    return latin(text).translate(XOR)


def aliases(members):
    for face in "AB":
        atlas = members[f"Font{face}0.ftx"]
        pixels = bytearray(atlas.data)
        start = 16 + 64*u16(pixels, 12)
        slash = start + 512*(ord("/")-32)
        back = start + 512*(ord("\\")-32)
        flip = bytes((v >> 4) | (v & 15) << 4 for v in range(256))
        for line in range(0, 512, 16):
            row = pixels[slash+line:slash+line+16]
            pixels[back+line:back+line+16] = row[::-1].translate(flip)
        atlas.data = bytes(pixels)
        for ext in ("fnt", "ftd"):
            member = members[f"Font{face}.{ext}"]
            table = bytearray(member.data)
            if ext == "ftd":
                a = 2 + 2*(ord("/")-32)
                b = 2 + 2*(ord("\\")-32)
                table[b:b+2] = table[a:a+2][::-1]
            if ext == "ftd":
                table[2:4] = bytes([10, 10])  # the ASCII space
            if face == "B":
                # The two large kanji pages share A's atlas, indices and bearings.
                first = 2 + 2*(95+7*192+0x9f-64)
                table[first:] = members[f"FontA.{ext}"].data[first:]
            for i, (_, trail) in enumerate(LETTERS.values()):
                dst = 2 + 2*(95 + 4*192 + trail-64)
                table[dst:dst+2] = table[2+i*2:4+i*2]
            member.data = bytes(table)


def pack_resident(members):
    """Use two directory names for each kanji atlas to save resident PSP RAM."""
    shared = {"FontB1.ftx": "FontA1.ftx", "FontB2.ftx": "FontA2.ftx"}
    entries = [archives.NisFile(n, m.timestamp, b"" if n in shared else m.data)
               for n, m in members.items()]
    packed = bytearray(archives.pack_nis(entries))
    slots = {m.name: 16+44*i+32 for i, m in enumerate(entries)}
    for dst, src in shared.items():
        a, b = slots[dst], slots[src]
        packed[a:a+8] = packed[b:b+8]
    for m in archives.unpack_nis(packed):
        require(m.data == members[shared.get(m.name, m.name)].data, m.name)
    print(f"Resident archive {len(packed):,} bytes")
    return packed


def fixed(raw, row, payload, tail=False):
    pos, end = row["start"], int(row["end"], 16)
    require(len(payload) < end-pos, f"{row['id']} needs {len(payload)+1} bytes in {end-pos}")
    if tail:
        end = max(raw.index(0, pos, end)+1, pos+len(payload)+1)
    raw[pos:end] = payload.ljust(end-pos, b"\0")


def system(elf, sfo, rows):
    for row in rows:
        text = row["en"]
        source = row["jp"]
        require(re.findall("%[sd]", source) == re.findall("%[sd]", text), row["id"])
        if row["box"] in ("savedata", "xmb_title"):
            data = text.replace("[lf]", "\n").encode()
            if row["box"] == "xmb_title":
                fixed(sfo, row, data)
                slot = row["start"] - u32(sfo, 12)
                i, = [i for i in range(20, 20+16*u32(sfo, 16), 16) if u32(sfo, i+12) == slot]
                pack_into("<I", sfo, i+4, len(data)+1)
                continue
        else:
            data = b"".join({"%s": b"%s", "[lf]": b"\n"}[part] if part in ("%s", "[lf]")
                            else latin(part) for part in re.split(r"(%s|\[lf\])", text))
        fixed(elf, row, data)


def marked(row, src):
    """A story row of the marker build."""
    if row["box"] in ("choice", "msg"):
        return story.encode_message(row["en"], inverted)
    a, b = row["start"], int(row["end"], 16)
    return story.encode_special(u16(src, a+2), src[a+4:b], row["en"], inverted)


def scenario(src, rows, encode=marked):
    """Move labels across edited spans, never across the interior of a row. encode(row, src): its new bytes."""
    slots = {u32(src, p): p for p in range(12, u32(src), 8)}
    targets = iter(sorted(slots))
    target = next(targets, None)
    out = bytearray()
    pos = 0
    for row in rows:
        a, b = row["start"], int(row["end"], 16)
        require(pos <= a < b and not (a % 4 or b % 4), row["id"])
        out += src[pos:a]
        while target is not None and target < b:
            require(pos <= target < a, f"overwritten label {target:x}")
            pack_into("<I", out, slots[target], len(out)-a+target)
            target = next(targets, None)
        out += encode(row, src)
        pos = b
    out += src[pos:]
    while target is not None:
        pack_into("<I", out, slots[target], len(out)-len(src)+target)
        target = next(targets, None)
    for slot in slots.values():
        a = u32(out, slot)
        require(out[a:a+4] == b"\xff\x0c\x01\0" and u32(out, a+4) == u32(src, slot-4),
                f"wrong destination at {slot:x}")
    print(f"Story {len(src):,} -> {len(out):,} bytes, {len(slots)} labels verified")
    return bytes(out)


def keywords(raw, rows, encode=latin):
    out = bytearray(raw[:4+28*u32(raw)])
    last = 0
    for i in range(4, len(out), 28):
        for ptr, length in ((4, 2), (16, 12), (20, 14)):
            a = u32(raw, i+ptr)
            size = u16(raw, i+length)
            last = a + (size//2 + 1)*2
            b = encode(rows[a]["en"]) if a in rows else raw[a:a+size]
            pack_into("<I", out, i+ptr, len(out))
            pack_into("<H", out, i+length, len(b))
            out += b + bytes(2-len(b)%2)
    return bytes(out + raw[last:])


def records(src, rows, db, inverted=inverted):
    """Rebuild DB and logic line blocks, including both levels of logic pointers."""
    raw = bytearray(src)
    starts = resident.directory(raw, 200 if db else 8)
    slots = list(range(8, 8+len(starts)*8, 8))
    if not db:
        for a in starts:
            slots.extend(range(a+16, u32(raw, a+16), 4))
    edits = {}
    for row in rows:
        a = row["start"]
        if "max" in row:
            fixed(raw, row, inverted(row["en"]), tail=not db)
        else:
            lines = row["en"].split("[n]")
            if db:
                require(a-92 in starts, row["id"])
                pack_into("<H", raw, a-86, len(lines))
            else:
                require(len(lines) == u16(raw, a-2), row["id"])
            edits[a] = int(row["end"], 16), padded(b"".join(inverted(s)+b"\0" for s in lines))
    out = bytearray()
    pos = 0
    moved = {}
    for a in sorted(set(edits) | set(slots) | {u32(raw, s) for s in slots}):
        require(pos <= a, "record overlaps pointer")
        out += raw[pos:a]
        moved[a] = len(out)
        pos, replacement = edits.get(a, (a, b""))
        out += replacement
    out += raw[pos:]
    for s in slots:
        pack_into("<I", out, moved[s], moved[u32(raw, s)])
    return bytes(out)


def sign(elf, scratch):
    import pyeboot
    plain, signed, verify = (str(scratch / name) for name in ("boot", "eboot", "verify"))
    Path(plain).write_bytes(elf)
    pyeboot.sign(plain, signed, "1")
    pyeboot.decrypt(signed, verify)
    data = Path(signed).read_bytes()
    require(data.startswith(b"~PSP") and Path(verify).read_bytes() == elf, "signing mismatch")
    return data


def image(banks, output):
    check_rom.check()
    files = build.unpack_iso(ROM)
    elf = bytearray(files[build.BOOT])
    sfo = bytearray(files["/PSP_GAME/PARAM.SFO"])
    entries = archives.unpack_data(elf, files.pop(build.DATA))
    members = {m.name: m for m in archives.unpack_nis(entries[archives.NIS_INDEX])}
    aliases(members)
    system(elf, sfo, banks["boot"] + banks["sfo"])
    select = bytearray(members["Selecter.dat"].data)
    for row in banks["chapter"]:
        fixed(select, row, inverted(row["en"]))
    members["Selecter.dat"].data = select
    for name, bank in (("OccultFile.dat", "occult"), ("logic.dat", "logic")):
        members[name].data = records(members[name].data, banks[bank], bank == "occult")
    kw = members["keyword.dat"]
    kw.data = keywords(kw.data, {r["start"]: r for r in banks["keyword"]})
    st = members["story.dat"]
    st.data = scenario(st.data, banks["story"])
    entries[archives.NIS_INDEX] = pack_resident(members)
    elf, data = archives.pack_data(elf, entries)
    write(output, elf, {build.BOOT: elf, "/PSP_GAME/PARAM.SFO": sfo, build.DATA: data})


def write(output, elf, replaced):
    """The disc with `replaced` files and the signed form of `elf` as EBOOT.BIN."""
    output.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        scratch = Path(temp)
        temp_iso = scratch / output.name
        iso9660.patch(ROM, temp_iso, {**replaced, build.EBOOT: sign(elf, scratch)})
        temp_iso.replace(output)
    print(f"Built {output}")
