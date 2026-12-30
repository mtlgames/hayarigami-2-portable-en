"""The English image: script/*.json laid out by tools/fit.py, one byte a letter (docs/re/text-engine.md), the redrawn
pictures and the captioned movie."""
import json
import re
import unicodedata
from struct import pack, pack_into

import archives
import bootpatch
import build
import check_rom
import extract
import fit
import gfx
import insert
import movies
import stage
import story
import system_text
from paths import ROOT
from system_text import BASE
from textfmt import XOR, align, require, u16, u32

LETTERS = 8  # of a surname or given name: the Japanese entry takes 5, "Kazami" has 6
ALONE = 180  # frames a page added to a message that plays by itself stays before it turns
WAITS = re.compile(r"\[(?:w|p|choice)\b|\[pause|\[w\]|\[p\]")


def plain(text):
    return text.encode("cp932")


def inverted(text):
    return plain(text).translate(XOR)


def banks():
    """{bank: rows}, each with "start" and "en" laid out for its box."""
    words = stage.keyword_english()
    keep = {line.split()[0] for line in (ROOT / "script/keep_jp.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")}
    out = {}
    for path in sorted((ROOT / "script").glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["status"] == "data":
                continue
            bank, start = row["id"].split(":")
            row["start"] = int(start, 16)
            if row["id"] in keep:
                row["en"] = "" if bank == "keyword" else row["jp"]
            elif row["en"]:
                row["en"] = fit.fit(row, row["en"], words)
            out.setdefault(bank, []).append(row)
    return out


def page_turn(row, source):
    """What ends a page fit.py added and opens the next: the message's own 0003 command again, so it stays read."""
    at = int(row["msg"], 16)
    head = source[at:at+align(source[at+1])]
    turn = story.command(0xCC, story.LINES["p"])
    if not WAITS.search(row["jp"]):
        turn = story.command(0xC9, pack("<H", ALONE)) + story.command(0xCC, story.LINES["e"])
    return turn + story.command(4) + head


def message(row, source):
    out = bytearray()
    pages = row["en"].split("[np]")
    for number, page in enumerate(pages):
        if number:
            out += page_turn(row, source)
            page = fit.open_sizes("".join(pages[:number])) + page  # the new message starts at the usual size
        out += story.encode_message(page, inverted)
    return bytes(out)


def special(row, source):
    a, b = row["start"], int(row["end"], 16)
    op, args = u16(source, a+2), source[a+4:b]
    if op == 0x3E9:  # the name prompt: its third byte is how many letters the entry takes
        require(args[2] == 5, f"name prompt at {a:x} asks for {args[2]} letters")
        args = args[:2] + bytes([LETTERS]) + args[3:]
    return story.encode_special(op, args, row["en"], inverted)


def credits(src, rows):
    """The staff roll places each line with 057B (x, y, time, slot) after its text (0579: slot, colour, style, size
    step). The x values are for the Japanese widths: a longer English line is moved left until it ends on screen."""
    texts = {r["start"]: r for r in rows if r["box"] == "credit"}
    moved, done = 0, 0
    for start in sorted(texts):
        if start < done:
            continue
        slots, at = {}, start
        while src[at] == 0xFF and u16(src, at + 2) in (0x579, 0x57A, 0x57B):
            op = u16(src, at + 2)
            if op == 0x579:
                step = int.from_bytes(src[at+7:at+8], "little", signed=True)
                slots[src[at+4]] = fit.width(texts[at]["en"], "A", int(75 + 7.5*step))
            elif op == 0x57B:
                x, slot = u16(src, at + 4), u16(src, at + 12)
                if x + slots.get(slot, 0) > 472:
                    pack_into("<H", src, at + 4, max(8, 472 - slots[slot]))
                    moved += 1
            at += align(src[at+1])
        done = at
    return moved


def own_high(elf, high, low):
    """Does the lui at `high` serve only the address built at `low`? The low instruction overwrites its register,
    nothing between reads it, and no branch leads elsewhere with it."""
    register = u32(elf, high) >> 16 & 31
    last = u32(elf, low)
    if last >> 16 & 31 != register or last >> 21 & 31 != register:
        return False
    for at in range(high - 4, low, 4):
        word = u32(elf, at)
        op = word >> 26
        if op == 3 and at == low - 4:
            continue  # a call whose delay slot finishes the address
        if op in (1, 2, 3, 4, 5, 6, 7, 20, 21, 22, 23) or op == 0 and word & 63 in (8, 9):
            return False
        if at > high and (word >> 21 & 31 == register or op in (0, 4, 5) and word >> 16 & 31 == register):
            return False
    return True


def references_to(elf, at, sites, address):
    """Point every reference of the BOOT string at `at` to `address`. False: this address cannot be reached."""
    writes = []
    for site in sites:
        kind, _, where = site.partition(":")
        if kind == "ptr":
            writes.append(("<I", int(where, 16), address))
            continue
        require(kind in ("pair", "low"), f"{at:x}: cannot move a string held by {site}")
        high, low = (int(x, 16) for x in where.split("/")) if kind == "pair" else (None, int(where, 16))
        signed = u32(elf, low) >> 26 == 9  # addiu sign-extends the low half; ori does not
        upper = address + 0x8000 >> 16 if signed else address >> 16
        if upper != (u16(elf, high) if high is not None else (BASE + at + 0x8000) >> 16):
            if high is None or not own_high(elf, high, low):
                return False
            writes.append(("<H", high, upper))
        writes.append(("<H", low, address & 0xFFFF))
    for form, offset, value in writes:
        pack_into(form, elf, offset, value)
    return True


def check_references(elf, at, sites):
    """Every site still holds the address of the string at `at`, before any of them is rewritten."""
    for site in sites:
        kind, _, where = site.partition(":")
        if kind == "ptr":
            require(u32(elf, int(where, 16)) == BASE + at, f"{site} does not point at {at:x}")
        elif kind in ("pair", "low"):
            require(u16(elf, int(where.split("/")[-1], 16)) == BASE + at & 0xFFFF, f"{site} does not hold {at:x}")


def boot(elf, rows):
    """The BOOT.BIN strings: in their slots, else in what shorter strings leave over."""
    bank = system_text.boot(bytes(elf))
    by_start = {r["start"]: r for r in rows}
    entries = [e for e in bank.entries if not e.data and e.box != "savedata"]
    sites = system_text.references(bytes(elf), entries)
    free, homeless = [], []
    for e in entries:
        row = by_start[e.start]
        require(re.findall("%[sd]", row["jp"]) == re.findall("%[sd]", row["en"]), row["id"])
        # a leading [n] is a line of its own already (tools/bootpatch.py, the name's confirmation)
        text = row["en"].removeprefix("[n]").replace("[lf]", "\n").replace("[n]", " ")
        if e.box == "default_name":  # the two-byte letters the name entry types
            data = insert.latin(text)
        else:
            data = plain(text)
        if e.box == "menu_item":  # a 16-byte field of a table
            insert.fixed(elf, row, data)
            continue
        if len(data) < e.end - e.start:
            elf[e.start:e.end] = data.ljust(e.end - e.start, b"\0")
            free.append((e.start + align(len(data) + 1), e.end))
        else:
            homeless.append((e, data))
            free.append((e.start, e.end))
    merged = []
    for a, b in sorted(free):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(b, merged[-1][1])
        elif a < b:
            merged.append([a, b])
    for a, b in merged:
        for e, _ in homeless:
            if a <= e.start < b:
                elf[e.start:e.end] = bytes(e.end - e.start)
    def pinned(site):  # the lui cannot be changed (shared, or unknown): only one 64 KB range is in reach
        kind, _, where = site.partition(":")
        return kind == "low" or kind == "pair" and not own_high(elf, *(int(x, 16) for x in where.split("/")))

    held = {e.start for e, _ in homeless if any(map(pinned, sites[e.start]))}

    def order(pair):  # the pinned ones first, while their range still has room
        return pair[0].start not in held, -len(pair[1])

    for e, data in sorted(homeless, key=order):
        check_references(elf, e.start, sites[e.start])
        size = align(len(data) + 1)
        for gap in sorted((g for g in merged if g[1] - g[0] >= size), key=lambda g: g[1] - g[0]):
            if references_to(elf, e.start, sites[e.start], BASE + gap[0]):
                elf[gap[0]:gap[0]+size] = data.ljust(size, b"\0")
                gap[0] += size
                break
        else:
            raise ValueError(f"{e.box} boot:{e.start:06x}: no room for {size} bytes in BOOT.BIN")
    for row in rows:
        if row["box"] == "savedata":
            insert.fixed(elf, row, row["en"].replace("[lf]", "\n").encode())
    print(f"BOOT.BIN: {len(homeless)} strings moved")


def grid(elf):
    """The name entry's alphanumeric page types the proportional two-byte letters."""
    for at in range(0x833D0, 0x833D0 + 80*3, 3):
        c = unicodedata.normalize("NFKC", bytes(elf[at:at+2]).decode("cp932"))
        if "!" <= c <= "~":
            elf[at:at+2] = insert.LETTERS[c]


def pictures(entries, members):
    for name, data in gfx.patched().items():
        kind, _, rest = name.partition("_")
        if kind == "dat":
            entries[int(rest)] = data
        else:
            member, = [m for m in (rest + ".txp", rest + ".dat") if m in members]
            members[member].data = data


def writes(clean, before, after, by):
    """One line for each run of bytes a step changed: offset, the original disc's bytes there, the new ones, the step
    (the form of tools/romdiff.py --writes; tools/scope.py checks the image against them)."""
    out, at = [], 0
    while at < len(after):
        if before[at] == after[at]:
            at += 1
            continue
        end = at
        while end < len(after) and before[end] != after[end]:
            end += 1
        out.append(f"{at:X} {clean[at:end].hex()} {after[at:end].hex()} {by}\n")
        at = end
    return out


def image(output):
    check_rom.check()
    rows = banks()
    files = build.unpack_iso(extract.ROM)
    source = extract.originals()[2]
    clean, log = files[build.BOOT], []
    elf = bytearray(clean)

    def step(by, run):
        before = bytes(elf)
        run(elf)
        log.extend(writes(clean, before, elf, by))

    sfo = bytearray(files["/PSP_GAME/PARAM.SFO"])
    entries = archives.unpack_data(elf, files.pop(build.DATA))
    members = {m.name: m for m in archives.unpack_nis(entries[archives.NIS_INDEX])}

    pictures(entries, members)
    insert.aliases(members)
    step("engine", bootpatch.engine)
    step("strings", lambda e: boot(e, rows["boot"]))
    step("name-grid", grid)  # after the strings: parsing them reads the Japanese grids
    insert.system(elf, sfo, rows["sfo"])

    select = bytearray(members["Selecter.dat"].data)
    for row in rows["chapter"]:
        insert.fixed(select, row, inverted(row["en"]))
    members["Selecter.dat"].data = select
    for name, bank in (("OccultFile.dat", "occult"), ("logic.dat", "logic")):
        members[name].data = insert.records(members[name].data, rows[bank], bank == "occult", inverted)
    keywords = members["keyword.dat"]
    keywords.data = insert.keywords(keywords.data, {r["start"]: r for r in rows["keyword"]}, plain)
    script = [r for name, bank in rows.items() if name == "story" for r in bank]
    script.sort(key=lambda r: r["start"])
    story_dat = bytearray(source["story.dat"])
    print(f"Credits: {credits(story_dat, script)} lines moved left")
    members["story.dat"].data = insert.scenario(
        bytes(story_dat), script,
        lambda row, src: message(row, src) if row["box"] in ("msg", "choice") else special(row, src))

    entries[archives.NIS_INDEX] = insert.pack_resident(members)
    before = bytes(elf)
    elf, data = archives.pack_data(elf, entries)
    log += writes(clean, before, elf, "data-index")
    output.parent.mkdir(parents=True, exist_ok=True)
    (output.parent / "boot_writes.txt").write_text("".join(log), encoding="utf-8")
    replaced = {build.BOOT: elf, build.DATA: data, "/PSP_GAME/PARAM.SFO": sfo}
    replaced.update({path: movie.read_bytes() for path, movie in movies.files().items()})
    insert.write(output, elf, replaced)
