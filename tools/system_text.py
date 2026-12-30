"""PSP boot executable and XMB text. Addresses in the inventory are file offsets."""
import re

from textfmt import Bank, Entry, JP, align, decode, require, u16, u32

BASE = 0x08803FAC
# Start, exclusive end of each contiguous pool of 4-aligned C strings.
POOLS = (
    (0x763E0, 0x76414, "name_prompt"),
    (0x76590, 0x7660C, "controls"),
    (0x767F0, 0x76858, "screen"),
    (0x768F8, 0x76918, "new_music"),
    (0x769F4, 0x76A04, "default_name"),
    (0x7DBF0, 0x7DC14, "default_name"),
    (0x7FB8C, 0x7FBB0, "confirm"),
    (0x7FC7C, 0x7FCF4, "scenario_select"),
    (0x7FD04, 0x7FDB8, "save_slot"),
    (0x808D4, 0x809A4, "logic_ui"),
    (0x809E8, 0x809F0, "name_ui"),
    (0x834F0, 0x83510, "name_tab"),
    (0x83520, 0x83564, "name_ui"),
    (0x83564, 0x835B4, "menu_heading"),
    (0x836A4, 0x8371C, "menu_prompt"),
    (0x8395C, 0x839A8, "database_ui"),
    (0x839B0, 0x83A48, "shortcut"),
    (0x83B08, 0x83C00, "coordinates"),
    (0x84868, 0x850C8, "save_dialog"),
    (0x850C8, 0x85208, "sound_title"),
    (0x85208, 0x8548C, "sound_unlock"),
    (0x8548C, 0x854B0, "sound_ui"),
    (0x854B0, 0x8567C, "sound_time"),
)


def keyboard(bank):
    raw = bank.raw

    def grid(a, count):
        end = a + 3*count
        jp = "".join(decode(raw[i:i+2]) for i in range(a, end, 3))
        require(len(jp) == count, f"grid cells at {a:#x}")
        bank.add(Entry(a, end, "grid", jp, data=True), b"".join(JP.encode(c)+b"\0" for c in jp))

    for start, count in ((0x809F0, 90), (0x80B00, 90), (0x80C10, 50), (0x833D0, 80)):
        grid(start, count)
    require(u32(raw, 0x833CC) == 46, "keyboard directory")
    pos = 0x80CAC
    for ptr in range(0x8325C, 0x833CC, 8):
        size, start = u32(raw, ptr)-BASE, u32(raw, ptr+4)-BASE
        n = u32(raw, size)
        require(start == pos and align(start + 3*n) == size, f"grid pointer {ptr:#x}")
        grid(start, n)
        pos = size + 4
    require(pos == 0x8325C, "keyboard lists")


def references(raw, entries):
    """Find literal pointers even if unaligned, plus nearby MIPS address pairs.

    Record the site of the low instruction as a candidate, never an automatic
    relocation. A shared high half or base + index needs a manual patch.
    """
    targets = {e.start: [] for e in entries}
    # Only the data segment contains literal pointer tables. Overlapping
    # unaligned instruction halves frequently look like addresses.
    for m in re.compile(rb"(?=..[\x87\x88]\x08)", re.S).finditer(raw, 0x763E0, 0x8567C):
        at = m.start()
        addr = u32(raw, at)-BASE
        if addr in targets:
            targets[addr].append(f"ptr:{at:06x}")
        elif any(e.start < addr < e.end for e in entries):
            raise ValueError(f"interior BOOT pointer {at:#x} -> {addr:#x}")
    for lo, hi in ((0x54, 0x763E0), (0x8567C, len(raw) & ~3)):
        for at in range(lo, hi, 4):
            inst = u32(raw, at)
            if inst >> 26 != 15 or inst & 0xFFFF not in (0x887, 0x888, 0x889):
                continue
            reg = inst >> 16 & 31
            for site in range(at+4, min(at+68, hi), 4):
                low = u32(raw, site)
                if low >> 21 & 31 != reg or low >> 26 not in (9, 13):
                    continue
                value = low & 65535
                if low >> 26 == 9 and value >= 32768:
                    value -= 65536
                addr = ((inst & 65535) << 16) + value - BASE
                if addr in targets:
                    targets[addr].append(f"pair:{at:06x}/{site:06x}")
                if low >> 16 & 31 == reg:
                    break
    for addr, site in ((0x7FCC0, 0x33C50), (0x8353C, 0x41FBC), (0x83704, 0x44D30)):
        require(u16(raw, site) == (BASE + addr) & 65535, f"low half at {site:#x}")
        targets[addr].append(f"low:{site:06x}")
    for i in range(1, 10):
        targets[0x835B4 + 24*i].append(f"table:0835b4+{24*i}")
    require(all(targets.values()), "BOOT string with no candidate reference")
    return targets


def boot(raw):
    bank = Bank(raw)
    for start, end, box in POOLS:
        pos = start
        while pos < end:
            nxt = align(raw.index(0, pos, end)+1)
            require(nxt <= end and raw[pos], f"bad string at {pos:#x}")
            data = raw[pos:pos+3] == b"\x88\x9f\0" or pos in (0x83558, 0x836CC)
            bank.fixed(pos, nxt, box, xor=False, data=data)
            pos = nxt
        bank.complete(start, end)
    for pos in range(0x835B4, 0x836A4, 24):
        bank.fixed(pos, pos+16, "menu_item", xor=False)
    for pos, end in ((0x84768, 0x84790), (0x84794, 0x847B8), (0x847BC, 0x84860)):
        require(u32(raw, end) == BASE + pos, f"savedata pointer at {end:#x}")
        bank.fixed(pos, end, "savedata", utf8=True)
    keyboard(bank)
    # Independent full executable sweep. The monotonic halfword lookup
    # table near 7B98D also happens to resemble a long sequence of kana.
    names = "|風海|純也".encode("cp932")
    for m in re.finditer(rb"(?:[\x82\x83][\x40-\x7e\x80-\xfc]){2,}" + names, raw):
        require(bank.covered[m.start()] or 0x7B980 <= m.start() < 0x7B9D0,
                f"unaccounted BOOT text at {m.start():#x}")
    return bank


def sfo(raw):
    bank = Bank(raw)
    require(raw[:4] == b"\0PSF", "PARAM.SFO magic")
    for i in range(20, 20 + 16*u32(raw, 16), 16):
        key = u32(raw, 8) + u16(raw, i)
        if raw[key:raw.index(0, key)] == b"TITLE":
            pos = u32(raw, 12) + u32(raw, i+12)
            require(u32(raw, i+8) == 128 and raw.index(0, pos)-pos+1 == u32(raw, i+4),
                    "TITLE length")
            bank.fixed(pos, pos+128, "xmb_title", utf8=True)
    require(len(bank.entries) == 1, "expected one TITLE")
    return bank
