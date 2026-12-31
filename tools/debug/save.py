#!/usr/bin/env python3
"""Edit plain PSP saves (EncryptSave = False) for Hayarigami 2 Portable (ULJS00149).

    python -X utf8 tools/debug/save.py BASE_DIR OUT_DIR [options]
    python -X utf8 tools/debug/save.py --make-base [--rom rom/Hayarigami 2 Portable.iso] [--out work/saves/base_plain]
    python -X utf8 tools/debug/save.py BASE_DIR --show

BASE_DIR is a SAVEDATA folder containing ULJS00149SYSTEMDATA and ULJS00149PLAYDATA00 (created with
tools/debug/plain_save.ini). Edits apply to both SYSTEMDATA and PLAYDATA00 so system-level unlocks
(Scenario Select, Occult File DB, Sound Room) and play-slot fields (chapter, label, player name, flags)
stay consistent. Layout documented in tools/debug/save_layout.md."""
import argparse
import base64
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from paths import ROM  # noqa: E402
from skill import SCRIPTS  # noqa: E402

PLAIN_INI = Path(__file__).resolve().parent / "plain_save.ini"

SYS_DIR = "ULJS00149SYSTEMDATA"
PLAY_DIR = "ULJS00149PLAYDATA00"
SYS_SIZE = 0x1480
PLAY_SIZE = 0x2240

OFF_HDR = 0x0000
OFF_SYS = 0x0340
OFF_PLAY = 0x1450

CHAPTER_BY_RANGE = [
    (1, 99, 1, "序章"),
    (10001, 19999, 2, "第零話　黒闇天"),
    (20001, 29999, 3, "第一話　予知夢"),
    (30001, 39999, 4, "第二話　心霊写真"),
    (40001, 49999, 5, "最終話　流行り神"),
    (50001, 59999, 7, "小暮編　エレベーター幽霊"),
    (60001, 69999, 6, "かごめ編　座敷わらし"),
    (70001, 79999, 8, "ゆうか編　作られた都市伝説"),
    (80001, 89999, 9, "終章"),
    (90001, 99999, 10, "人見編　よみがえり"),
]

CHAPTER_BY_RANGE_EN = [
    (1, 99, 1, "Prologue"),
    (10001, 19999, 2, "Episode 0"),
    (20001, 29999, 3, "Episode 1"),
    (30001, 39999, 4, "Episode 2"),
    (40001, 49999, 5, "Final Episode"),
    (50001, 59999, 7, "Kogure"),
    (60001, 69999, 6, "Kagome"),
    (70001, 79999, 8, "Yuuka"),
    (80001, 89999, 9, "Epilogue"),
    (90001, 99999, 10, "Hitomi"),
]


def chapter_for_label(label_id, english=False):
    tbl = CHAPTER_BY_RANGE_EN if english else CHAPTER_BY_RANGE
    for lo, hi, cid, title in tbl:
        if lo <= label_id <= hi:
            return cid, title
    return (2, "Episode 0") if english else (2, "第零話　黒闇天")


def set_sys_flag(buf, flag_id, val):
    assert 2000 <= flag_id < 4000, f"system flag out of range: {flag_id}"
    idx = flag_id - 2000
    off = OFF_SYS + 0x1000 + (idx >> 3)
    bit = 1 << (idx & 7)
    if val:
        buf[off] |= bit
    else:
        buf[off] &= ~bit


def set_story_flag(buf, flag_id, val):
    assert 0 <= flag_id < 2000, f"story flag out of range: {flag_id}"
    off = OFF_PLAY + 0x0002 + (flag_id >> 3)
    bit = 1 << (flag_id & 7)
    if val:
        buf[off] |= bit
    else:
        buf[off] &= ~bit


def write_cstr(buf, off, maxlen, text, enc="cp932"):
    raw = text.encode(enc)[: maxlen - 1]
    buf[off : off + maxlen] = raw + b"\x00" * (maxlen - len(raw))


def apply_common(buf, args):
    if args.unlock_all:
        # 100% read messages (set all 27,415 bits in story.did bitfield)
        for i in range(27415):
            buf[OFF_SYS + (i >> 3)] |= 1 << (i & 7)
        # All 200 Occult File DB entries (2000..2199)
        for fid in range(2000, 2200):
            set_sys_flag(buf, fid, 1)
        # All Scenario Select unlocks (2400..2408) + clears (2410..2418) + Title Scenario Select flag (2429 / 0x97D)
        for fid in range(2400, 2409):
            set_sys_flag(buf, fid, 1)
        for fid in range(2410, 2419):
            set_sys_flag(buf, fid, 1)
        set_sys_flag(buf, 2429, 1)
        # All 46 Sound Room tracks (2440..2485)
        for fid in range(2440, 2486):
            set_sys_flag(buf, fid, 1)
        # S-rank best scores (100) for all 16 chapter score slots
        for i in range(16):
            buf[OFF_SYS + 0x1100 + i] = 100
        buf[0x62] = buf[0x315] = 100
        buf[0x63] = buf[0x316] = 100
    if args.db_count is not None:
        for i in range(200):
            set_sys_flag(buf, 2000 + i, 1 if i < args.db_count else 0)
        pct = min(100, args.db_count * 100 // 200)
        buf[0x63] = buf[0x316] = pct
    if args.sound_count is not None:
        for i in range(46):
            set_sys_flag(buf, 2440 + i, 1 if i < args.sound_count else 0)
    en = getattr(args, "en", False)
    if args.name:
        sur, giv = args.name
        if en and sur.isascii() and giv.isascii():
            write_cstr(buf, 0x12, 26, f"{giv} {sur}")
        else:
            write_cstr(buf, 0x12, 26, f"{sur}\u3000{giv}" if not en else giv)
    if args.label is not None:
        cid, title = chapter_for_label(args.label, english=en)
        if args.chapter is not None:
            cid = args.chapter
        write_cstr(buf, 0x3E, 36, title)
    for item in args.flag:
        fid_s, val_s = item.split("=")
        fid, val = int(fid_s, 0), int(val_s, 0)
        if fid >= 2000:
            set_sys_flag(buf, fid, val)


def compute_play_checksum(buf):
    """Exact LCG-sampled checksum verified from BOOT.BIN 0x0883758C..0x088377BC.

    Uses u32 seed at offset 0x04; runs 33 rounds (s1 = 0..32) of 0x2000 LCG steps
    a3 = (a3 * 0x6D + 0x3FF) & 0xFFFFFFFF over PLAY_SAVE+LOGIC_SAVE (0x1450..0x223F, size 0xDF0),
    summing each sampled byte into u32 at offset 0x08."""
    seed = struct.unpack_from("<I", buf, 0x04)[0]
    region = buf[OFF_PLAY:]
    sz = len(region)
    total = 0
    for s1 in range(33):
        a3 = (seed + s1) & 0xFFFFFFFF
        for _ in range(0x2000):
            a3 = (a3 * 0x6D + 0x3FF) & 0xFFFFFFFF
            total = (total + region[a3 % sz]) & 0xFFFFFFFF
    return total


def fix_play_checksum(buf):
    struct.pack_into("<I", buf, 0x08, compute_play_checksum(buf))


def apply_play(buf, args):
    apply_common(buf, args)
    if args.name:
        sur, giv = args.name
        write_cstr(buf, OFF_PLAY + 0x802, 32, sur)
        write_cstr(buf, OFF_PLAY + 0x822, 32, giv)
    if args.label is not None:
        cid, _ = chapter_for_label(args.label)
        if args.chapter is not None:
            cid = args.chapter
        struct.pack_into("<H", buf, OFF_PLAY + 0x0000, 0x00C9)
        struct.pack_into("<II", buf, OFF_PLAY + 0x0C84, args.label, args.msg_index)
        buf[OFF_PLAY + 0x0C96] = cid
        buf[OFF_PLAY + 0x0C90] |= 0x08  # keep in-game menu enabled
    if args.logic_enable:
        buf[OFF_PLAY + 0x0C90] |= 0x01
    for item in args.flag:
        fid_s, val_s = item.split("=")
        fid, val = int(fid_s, 0), int(val_s, 0)
        if fid < 2000:
            set_story_flag(buf, fid, val)
    for item in args.set_bytes:
        off_s, hx = item.split("=")
        off = int(off_s, 16)
        raw = bytes.fromhex(hx)
        buf[off : off + len(raw)] = raw
    fix_play_checksum(buf)


def show(base_dir):
    base = Path(base_dir)
    for sub, exp in ((SYS_DIR, SYS_SIZE), (PLAY_DIR, PLAY_SIZE)):
        p = base / sub / "DATA.DAT"
        if not p.exists():
            print(f"{sub}: missing")
            continue
        b = p.read_bytes()
        assert len(b) == exp, f"{p}: got {len(b)} bytes (expected {exp}; is EncryptSave = False?)"
        hdr_name = b[0x12:0x3E].split(b"\0")[0].decode("cp932", "replace")
        hdr_chap = b[0x3E:0x62].split(b"\0")[0].decode("cp932", "replace")
        db_n = sum(1 for i in range(200) if b[OFF_SYS + 0x1000 + (i >> 3)] & (1 << (i & 7)))
        snd_n = sum(1 for i in range(46) if b[OFF_SYS + 0x1000 + ((440 + i) >> 3)] & (1 << ((440 + i) & 7)))
        ch_n = sum(1 for i in range(9) if b[OFF_SYS + 0x1000 + ((400 + i) >> 3)] & (1 << ((400 + i) & 7)))
        line = f"{sub}: name={hdr_name!r} chap_hdr={hdr_chap!r} read={b[0x62]}% db={db_n}/200 snd={snd_n}/46 unlocks={ch_n}/9"
        if len(b) == PLAY_SIZE:
            mode = struct.unpack_from("<H", b, OFF_PLAY)[0]
            sur = b[OFF_PLAY + 0x802 : OFF_PLAY + 0x822].split(b"\0")[0].decode("cp932", "replace")
            giv = b[OFF_PLAY + 0x822 : OFF_PLAY + 0x842].split(b"\0")[0].decode("cp932", "replace")
            lbl, msg = struct.unpack_from("<II", b, OFF_PLAY + 0xC84)
            gf = b[OFF_PLAY + 0xC90]
            cid = b[OFF_PLAY + 0xC96]
            line += f" | mode=0x{mode:X} chap={cid} lbl={lbl} msg={msg} gf=0x{gf:02X} player={sur!r}/{giv!r}"
        print(line)


def make_base(rom_path, dest_dir):
    """Cold-boot the ISO with EncryptSave = False, warp to Ep 0, and save cleanly in-game."""
    sys.path.append(str(SCRIPTS))
    import psp

    out = ROOT / "work/qa/_make_base_save"
    ms = out / "memstick"
    shutil.rmtree(ms, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    emu = psp.find_emu(None)
    run = psp.Run(emu, str(rom_path), str(out), memstick=str(ms), extra=[f"--appendconfig={PLAIN_INI.resolve()}"])
    try:
        f = [0]

        def step(df, keys=set()):
            run.press(keys)
            f[0] += df
            run.run_to(f[0])

        def tap(key, hold=6, wait=30):
            step(hold, {key})
            step(wait)

        def r32(addr):
            return struct.unpack("<I", run.ws.mem(addr, 4))[0]

        def wbytes(addr, data):
            run.ws.call("memory.write", address=addr, base64=base64.b64encode(data).decode("ascii"))

        def mode():
            return r32(0x08A48F04)

        step(1400)
        tap("circle", 6, 500)
        tap("circle", 6, 300)
        entry0 = r32(r32(0x08A47DB4))
        wbytes(entry0 + 0x30, struct.pack("<I", 10001))
        wbytes(entry0 + 0x44, bytes([2]))
        tap("circle", 6, 120)
        for _ in range(15):
            if mode() == 0xC9:
                break
            tap("circle", 6, 60)
        step(240)
        for _ in range(4):
            tap("circle", 6, 45)
        for _ in range(5):
            tap("triangle", 6, 60)
            if mode() == 0x461:
                break
        step(60)
        tap("circle", 6, 60)
        while mode() != 0xB and f[0] < 5500:
            step(30)
        step(1000)
        tap("circle", 6, 60)
        tap("left", 6, 30)
        tap("circle", 6, 60)
        saved = None
        for _ in range(12):
            step(120)
            if (ms / "PSP/SAVEDATA" / PLAY_DIR / "DATA.DAT").exists():
                saved = ms / "PSP/SAVEDATA"
                break
        if not saved:
            raise SystemExit("failed to create base save in-game")
        dest = Path(dest_dir)
        shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(saved, dest)
        print(f"created plain base save in {dest}")
    finally:
        run.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="?", help="base SAVEDATA folder")
    ap.add_argument("out", nargs="?", help="output SAVEDATA folder")
    ap.add_argument("--make-base", action="store_true", help="boot the ISO and save a fresh plain base save")
    ap.add_argument("--rom", default=str(ROM), help="ISO path for --make-base")
    ap.add_argument("--label", type=int, help="story.dat label ID for PLAYDATA00")
    ap.add_argument("--chapter", type=int, help="chapter ID (1..10; auto-inferred from --label if omitted)")
    ap.add_argument("--msg-index", type=int, default=1, help="1-based message counter within label (default 1; 0 never matches)")
    ap.add_argument("--name", nargs=2, metavar=("SURNAME", "GIVEN"), help="protagonist surname and given name")
    ap.add_argument("--unlock-all", action="store_true", help="unlock all chapters, 200 DB entries, 46 Sound Room tracks, 100% read")
    ap.add_argument("--db-count", type=int, help="unlock first N Occult File DB entries (0..200)")
    ap.add_argument("--sound-count", type=int, help="unlock first N Sound Room tracks (0..46)")
    ap.add_argument("--logic-enable", action="store_true", help="enable Reasoning Logic in-game menu bit")
    ap.add_argument("--flag", action="append", default=[], help="ID=0|1 (0..1999 story flag, 2000..3999 system flag)")
    ap.add_argument("--set", dest="set_bytes", action="append", default=[], help="HEXOFF=HEXBYTES in PLAYDATA00/DATA.DAT")
    ap.add_argument("--en", action="store_true", help="write English chapter title and given-first name in save header")
    ap.add_argument("--show", action="store_true", help="print decoded save summary")
    a = ap.parse_args(argv)

    if a.make_base:
        dest = a.base or str(ROOT / "work/saves/base_plain")
        make_base(a.rom, dest)
        show(dest)
        return 0
    if not a.base:
        ap.error("BASE_DIR is required unless --make-base is set")
    if a.out:
        src, dst = Path(a.base), Path(a.out)
        if src.resolve() != dst.resolve():
            shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(src, dst)
        sys_p = dst / SYS_DIR / "DATA.DAT"
        play_p = dst / PLAY_DIR / "DATA.DAT"
        sys_b = bytearray(sys_p.read_bytes())
        play_b = bytearray(play_p.read_bytes())
        assert len(sys_b) == SYS_SIZE, f"{sys_p}: bad size {len(sys_b)}"
        assert len(play_b) == PLAY_SIZE, f"{play_p}: bad size {len(play_b)}"
        apply_common(sys_b, a)
        apply_play(play_b, a)
        sys_p.write_bytes(sys_b)
        play_p.write_bytes(play_b)
        if a.show:
            show(dst)
        else:
            print(dst)
    elif a.show:
        show(a.base)
    else:
        ap.error("pass OUT_DIR or --show")
    return 0


if __name__ == "__main__":
    sys.exit(main())
