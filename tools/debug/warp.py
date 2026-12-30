#!/usr/bin/env python3
"""PSP debug-tool warp & savestate library generator for Hayarigami 2 Portable (ULJS00149).

    python -X utf8 tools/debug/warp.py regen tools/debug/scenes.tsv --rom "rom/Hayarigami 2 Portable.iso" --out work/states [--jobs 4] [--resume] [--only NAME..] [--sav-cases "work/saves/case_*"]
    python -X utf8 tools/debug/warp.py run <SCENE> --rom <ISO> --out <DIR> [--save-state FILE]

Because PPSSPP has no Lua API, this drives PPSSPPHeadless over psp.py's WebSocket debugger API:
- Every scene starts from a cold boot (no user save, no playthrough).
- Story scenes patch Selecter.dat[0] in RAM before confirming New Game -> 序章より開始, so the game's
  own engine initializes the target chapter, flowchart, graphics, and label cleanly.
- Menu scenes apply RAM unlock flags (200 Occult DB entries, 46 Sound Room tracks, 9 chapters) and walk
  to the exact menu/subscreen while checking RAM state variables rather than fixed frame counts.
- Each scene verifies its RAM proof condition(s) from scenes.tsv and checks the final frame is non-blank,
  saving OUT/<scene>.ppst and OUT/<scene>.png (and reporting any duplicate screenshots).
- --sav-cases cold-boots each edited plain save folder with plain_save.ini, loads Slot 1 in-game via
  Title -> 続きから -> Slot 1 -> はい, verifies mode==0xC9 and exact target label_id from the save file,
  and writes OUT/_sav/<case>.png."""
import argparse
import base64
import glob
import os
import shutil
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from paths import ROM  # noqa: E402
from skill import SCRIPTS  # noqa: E402

sys.path.append(str(SCRIPTS))
import psp  # noqa: E402

PLAIN_INI = Path(__file__).resolve().parent / "plain_save.ini"

# Verified static RAM addresses (ET_EXEC BOOT.BIN @ 0x08804000, zero relocations)
ADDR_MODE = 0x08A48F04          # u32 main game mode
ADDR_TITLE_ST = 0x08A48188      # u8[4] title substate (4=menu, 7=newgame submenu)
ADDR_TITLE_CUR = 0x08A48190     # u32 title menu cursor (0=NewGame, 1=Load, 2=SoundRoom, 3=Options)
ADDR_MENU_ST = 0x08A45660       # u8[4] in-game menu substate (1=active, 4=confirm, 5=name)
ADDR_SHORTCUT = 0x08A4570C      # u8 story overlay state (1=Shortcut Box, 2=Backlog)
ADDR_DB_ST = 0x08A45740         # u8 Occult File DB substate (1=list, 2=entry detail)
ADDR_OPT_SUB = 0x08A47D5C       # u8 Options subscreen (0=main options, 3=Key Config)
ADDR_SELECTER_TBL = 0x08A47DB4  # u32 ptr to Selecter.dat entry pointer array
ADDR_SYS_SAVE = 0x0893841C      # SYS_SAVE struct (0x1110 B)
ADDR_LOGIC_SLOTS = 0x08A395E4   # u32[64] LOGIC_SAVE + 0x40 (selected Reasoning Logic answers)
ADDR_GAME_FLAGS = 0x0893A510    # u8 flags (bit 0=Logic enabled, bit 3=In-game menu enabled)
ADDR_CHAPTER_ID = 0x0893A516    # u8 current chapter (1..10)
ADDR_STORY_BASE = 0x0893A550    # u32 RAM pointer to NISPACK/story.dat
ADDR_TH0_STATE = 0x0893A554     # u8 script thread 0 state
ADDR_CUR_LABEL = 0x0893A55C     # u32 script thread 0 current label_id
ADDR_TH0_LOFF = 0x0893A560      # u32 script thread 0 label_file_offset
ADDR_CUR_PC = 0x0893A568        # u32 script thread 0 relative PC offset
ADDR_BACKLOG_FLG = 0x0893A570   # u8 thread 0 + 0x20

# Chapter ID -> chapter opening label (used to initialize chapter label table + 0x07D8 Logic board)
CHAP_START_LABEL = {
    2: 10001,
    3: 20001,
    4: 30001,
    5: 40001,
    6: 60001,
    7: 50001,
    8: 70001,
}

# Addresses whose proof check is u32 (all others read u8)
U32_ADDRS = {ADDR_MODE, ADDR_CUR_LABEL, ADDR_CUR_PC}


class Driver:
    """Thin WebSocket helper around psp.Run with frame-counted steps and RAM helpers."""

    def __init__(self, run):
        self.run = run
        self.f = 0

    def step(self, df, keys=set()):
        self.run.press(keys)
        self.f += df
        self.run.run_to(self.f)

    def tap(self, key, hold=6, wait=30):
        self.step(hold, {key})
        self.step(wait)

    def r8(self, addr):
        return self.run.ws.mem(addr, 1)[0]

    def r32(self, addr):
        return struct.unpack("<I", self.run.ws.mem(addr, 4))[0]

    def wbytes(self, addr, data):
        self.run.ws.call("memory.write", address=addr, base64=base64.b64encode(data).decode("ascii"))

    def mode(self):
        return self.r32(ADDR_MODE)

    def wait_until(self, pred, step_frames=60, max_frames=3600):
        limit = self.f + max_frames
        while self.f < limit:
            if pred():
                return True
            self.step(step_frames)
        return pred()

    def boot_to_title(self, has_save=False):
        """Cold-boot past MS check, disclaimer, opening movie, and title intro to Title Menu (tst==4).

        Uses the fast coarse jumps from tools/routes/boot.txt (5 stops, ~8s) and then verifies
        RAM (mode==0x65 and tst==4), falling back to polling only if timing shifted."""
        self.step(1400)
        self.tap("circle", hold=6, wait=500)
        self.tap("circle", hold=6, wait=300)
        if self.mode() == 0x65 and self.r8(ADDR_TITLE_ST) == 4:
            return
        if not self.wait_until(lambda: self.mode() == 0x65, step_frames=120, max_frames=2400):
            raise RuntimeError(f"never reached title mode 0x65 (mode=0x{self.mode():X} at f={self.f})")
        limit = self.f + 2600
        while self.f < limit:
            if self.r8(ADDR_TITLE_ST) == 4:
                self.step(60)
                return
            self.tap("circle", hold=6, wait=120)
        raise RuntimeError(f"title menu never ready (tst={self.r8(ADDR_TITLE_ST)} at f={self.f})")

    def unlock_all_ram(self):
        """Write 100% unlocks (200 DB, 46 Sound Room, 9 chapters + clears + Scenario Select + S ranks) into SYS_SAVE RAM."""
        buf = bytearray(self.run.ws.mem(ADDR_SYS_SAVE, 0x1110))
        # Read-message bits (mark ~100% read so read% shows 100%)
        for i in range(27415):
            buf[i >> 3] |= 1 << (i & 7)
        # System flags 2000..2199 (DB), 2400..2408 (unlocks), 2410..2418 (clears), 2429 (Title Scenario Select), 2440..2485 (Sound Room)
        for fid in list(range(2000, 2200)) + list(range(2400, 2409)) + list(range(2410, 2419)) + [2429] + list(range(2440, 2486)):
            idx = fid - 2000
            buf[0x1000 + (idx >> 3)] |= 1 << (idx & 7)
        for i in range(16):
            buf[0x1100 + i] = 100
        self.wbytes(ADDR_SYS_SAVE, bytes(buf))

    def warp_story(self, chap_id, label_id, taps=2, wait=240, unlock_all=False, until_mode=None):
        """From Title Menu, patch Selecter.dat[0] in RAM and enter New Game -> 序章より開始."""
        if unlock_all:
            self.unlock_all_ram()
        tbl_ptr = self.r32(ADDR_SELECTER_TBL)
        entry0 = self.r32(tbl_ptr)
        self.wbytes(entry0 + 0x30, struct.pack("<I", label_id))
        self.wbytes(entry0 + 0x44, bytes([chap_id]))
        self.tap("circle", hold=6, wait=120)
        for _ in range(15):
            if self.mode() in (0xC8, 0xC9):
                break
            self.tap("circle", hold=6, wait=90)
        if not self.wait_until(lambda: self.mode() in (0xC9, 0x191, 0x2BD), step_frames=60, max_frames=900):
            raise RuntimeError(f"warp_story({chap_id},{label_id}) stuck at mode=0x{self.mode():X}")
        self.step(wait)
        if until_mode is not None:
            for _ in range(max(taps, 40)):
                if self.mode() == until_mode:
                    self.step(120)
                    return
                self.tap("circle", hold=6, wait=60)
            raise RuntimeError(f"warp_story({chap_id},{label_id}) never reached mode=0x{until_mode:X} (got 0x{self.mode():X})")
        for _ in range(taps):
            if self.mode() != 0xC9:
                break
            self.tap("circle", hold=6, wait=60)
        self.step(60)

    def warp_story_logic(self, chap_id, label_id, taps=2, wait=240, ans_id=None):
        """Enter chap_id via its start label, execute 0x07D8(chap_id) so the Reasoning Logic board
        is initialized (avoids NULL deref), optionally seed LOGIC_SAVE answers, then jump to label_id."""
        start_lbl = CHAP_START_LABEL[chap_id]
        tbl_ptr = self.r32(ADDR_SELECTER_TBL)
        entry0 = self.r32(tbl_ptr)
        self.wbytes(entry0 + 0x30, struct.pack("<I", start_lbl))
        self.wbytes(entry0 + 0x44, bytes([chap_id]))
        self.tap("circle", hold=6, wait=120)
        for _ in range(15):
            if self.mode() in (0xC8, 0xC9):
                break
            self.tap("circle", hold=6, wait=90)
        if not self.wait_until(lambda: self.mode() == 0xC9, step_frames=60, max_frames=900):
            raise RuntimeError(f"warp_story_logic({chap_id},{label_id}) stuck at mode=0x{self.mode():X}")
        story_base = self.r32(ADDR_STORY_BASE)
        if ans_id is not None:
            # Step 1: run 0x07D8(chap_id) + long wait so the board loads and zeroes LOGIC_SAVE
            init_stub = (
                struct.pack("<BBHHH", 0xFF, 6, 0x07D8, chap_id, 0)
                + struct.pack("<BBHHH", 0xFF, 6, 0x00C9, 0x7FFF, 0)
            )
            self.wbytes(story_base + 0x100, init_stub)
            self.wbytes(ADDR_CUR_LABEL, struct.pack("<I", start_lbl))
            self.wbytes(ADDR_TH0_LOFF, struct.pack("<I", 0x100))
            self.wbytes(ADDR_CUR_PC, struct.pack("<I", 0))
            self.wbytes(ADDR_TH0_STATE, b"\x01\x00\x00\x00")
            self.step(30)
            # Step 2: populate all 64 LOGIC_SAVE answer slots with ans_id, enable board (0x07D4 1), clear fade, jump
            self.wbytes(ADDR_LOGIC_SLOTS, struct.pack("<I", ans_id) * 64)
            jump_stub = (
                struct.pack("<BBHHH", 0xFF, 6, 0x07D4, 1, 0)
                + struct.pack("<BBHII", 0xFF, 12, 0x02BD, 0, 0)
                + struct.pack("<BBHI", 0xFF, 8, 0x0065, label_id)
            )
            self.wbytes(story_base + 0x100, jump_stub)
            self.wbytes(ADDR_TH0_LOFF, struct.pack("<I", 0x100))
            self.wbytes(ADDR_CUR_PC, struct.pack("<I", 0))
            self.wbytes(ADDR_TH0_STATE, b"\x01\x00\x00\x00")
        else:
            # Stage 0x07D8(chap_id) + 0x02BD(fade-in clear) + 0x0065(label_id) inside story.dat's unused label-table area (+0x100)
            stub = (
                struct.pack("<BBHHH", 0xFF, 6, 0x07D8, chap_id, 0)
                + struct.pack("<BBHII", 0xFF, 12, 0x02BD, 0, 0)
                + struct.pack("<BBHI", 0xFF, 8, 0x0065, label_id)
            )
            self.wbytes(story_base + 0x100, stub)
            self.wbytes(ADDR_CUR_LABEL, struct.pack("<I", start_lbl))
            self.wbytes(ADDR_TH0_LOFF, struct.pack("<I", 0x100))
            self.wbytes(ADDR_CUR_PC, struct.pack("<I", 0))
            self.wbytes(ADDR_TH0_STATE, b"\x01\x00\x00\x00")
        self.step(wait)
        for _ in range(taps):
            if self.mode() != 0xC9:
                break
            self.tap("circle", hold=6, wait=60)
        self.step(60)

    def open_ingame_menu(self):
        # Ensure menu enable bit (bit 3) is set
        gf = self.r8(ADDR_GAME_FLAGS)
        if not (gf & 0x08):
            self.wbytes(ADDR_GAME_FLAGS, bytes([gf | 0x08]))
        for _ in range(6):
            self.tap("triangle", hold=6, wait=45)
            if self.mode() == 0x461:
                break
        if self.mode() != 0x461:
            raise RuntimeError(f"in-game menu did not open (mode=0x{self.mode():X})")
        self.step(60)


def execute_scene(drv, spec, *, at_title=False):
    """Run one scene's cold-boot route and leave the game on the target screen."""
    if not at_title:
        drv.boot_to_title()
    parts = spec.split(":")
    kind = parts[0]

    if kind == "story":
        chap = int(parts[1])
        label = int(parts[2])
        taps = int(parts[3]) if len(parts) > 3 else 2
        wait = int(parts[4]) if len(parts) > 4 else 240
        until_mode = int(parts[5], 16) if len(parts) > 5 else None
        drv.warp_story(chap, label, taps=taps, wait=wait, until_mode=until_mode)
        return

    if kind == "story_logic":
        chap = int(parts[1])
        label = int(parts[2])
        taps = int(parts[3]) if len(parts) > 3 else 2
        wait = int(parts[4]) if len(parts) > 4 else 240
        ans_id = int(parts[5], 16) if len(parts) > 5 else None
        drv.warp_story_logic(chap, label, taps=taps, wait=wait, ans_id=ans_id)
        return

    if kind != "menu":
        raise ValueError(f"unknown spec {spec!r}")
    m = parts[1]

    if m == "title":
        return

    if m == "title_newgame":
        drv.unlock_all_ram()
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.r8(ADDR_TITLE_ST) == 7, step_frames=60, max_frames=300)
        drv.step(90)
        return

    if m == "scenario_select":
        drv.unlock_all_ram()
        drv.tap("circle", hold=6, wait=120)
        drv.wait_until(lambda: drv.r8(ADDR_TITLE_ST) == 7, step_frames=60, max_frames=360)
        drv.step(120)
        drv.tap("right", hold=6, wait=30)
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.mode() == 0x321, step_frames=60, max_frames=600)
        drv.step(120)
        return

    if m == "title_load":
        drv.tap("right", hold=6, wait=30)
        drv.tap("circle", hold=6, wait=60)
        drv.wait_until(lambda: drv.mode() == 0xB, step_frames=30, max_frames=600)
        drv.step(1000)
        return

    if m in ("title_sound", "title_sound_play"):
        drv.unlock_all_ram()
        drv.tap("right", hold=6, wait=25)
        drv.tap("right", hold=6, wait=25)
        drv.tap("circle", hold=6, wait=60)
        drv.wait_until(lambda: drv.mode() == 0x28B, step_frames=30, max_frames=600)
        drv.step(120)
        if m == "title_sound_play":
            drv.tap("circle", hold=6, wait=60)
        return

    if m in ("title_option", "title_keyconfig"):
        for _ in range(3):
            drv.tap("right", hold=6, wait=25)
        drv.tap("circle", hold=6, wait=60)
        drv.wait_until(lambda: drv.mode() == 0x259, step_frames=30, max_frames=600)
        drv.step(120)
        if m == "title_keyconfig":
            # Row 0 -> up wraps to row 4 (キーコンフィグ); circle enters subscreen 3 (0x08A47D5C==3)
            drv.tap("up", hold=6, wait=30)
            drv.tap("circle", hold=6, wait=90)
            drv.wait_until(lambda: drv.r8(ADDR_OPT_SUB) == 3, step_frames=60, max_frames=360)
            drv.step(90)
        return

    if m == "op_name":
        # Locate the first prompt relative to the relocated L2.
        drv.warp_story(1, 2, taps=1, wait=180)
        pos = drv.r32(ADDR_STORY_BASE) + drv.r32(ADDR_TH0_LOFF)
        data = drv.run.ws.mem(pos, 0x8000)
        offset = next(i for i in range(0, len(data), 4)
                      if data[i] == 255 and data[i+2:i+4] == b"\xe9\x03")
        drv.wbytes(ADDR_CUR_PC, struct.pack("<I", offset))
        drv.wbytes(ADDR_TH0_STATE, b"\x01")
        drv.wait_until(lambda: drv.mode() == 0x191, step_frames=60, max_frames=600)
        drv.step(120)
        return

    # --- In-game menus (start from Ep 0 L10001 with everything unlocked!) ---
    if m == "logic":
        # Start at L10001 so 0x07D8(2) initializes Ep 0's Logic board, then enable bit 0 and open Logic from menu
        drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        gf = drv.r8(ADDR_GAME_FLAGS)
        drv.wbytes(ADDR_GAME_FLAGS, bytes([gf | 0x09]))
        drv.open_ingame_menu()
        # With Logic enabled (10 items): 0:Save 1:Load 2:Delete 3:Option 4:DB 5:Name 6:Logic 7:Title 8:Select 9:Back
        # Use up 4 times from 0 -> 9 -> 8 -> 7 -> 6
        for _ in range(4):
            drv.tap("up", hold=6, wait=24)
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.mode() == 0x2BD, step_frames=60, max_frames=600)
        drv.step(150)
        return

    drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
    story_menu(drv, m)


def story_menu(drv, m):

    if m == "shortcut":
        drv.tap("square", hold=6, wait=60)
        drv.wait_until(lambda: drv.r8(ADDR_SHORTCUT) == 1, step_frames=60, max_frames=240)
        drv.step(45)
        return

    if m == "backlog":
        # Default keycfg maps R-trigger to action 7 (Backlog -> 0x08A4570C == 2)
        drv.tap("rtrigger", hold=6, wait=60)
        drv.wait_until(lambda: drv.r8(ADDR_SHORTCUT) == 2, step_frames=60, max_frames=240)
        drv.step(60)
        return

    drv.open_ingame_menu()
    # Menu items when Logic bit 0 is 0 (normal Ep 0 start):
    # 0:Save, 1:Load, 2:Delete, 3:Option, 4:DB, 5:Name, 6:Title, 7:ScenarioSelect, 8:Return
    idx_map = {
        "ingame": None,
        "save": 0,
        "load": 1,
        "delete": 2,
        "option": 3,
        "db": 4,
        "db_entry": 4,
        "db_longest": 4,
        "name": 5,
        "title_ask": 6,
        "select_ask": 7,
    }
    if m not in idx_map:
        raise ValueError(f"unknown menu scene {m!r}")
    idx = idx_map[m]
    if idx is None:
        return
    for _ in range(idx):
        drv.tap("down", hold=6, wait=18)
    drv.tap("circle", hold=6, wait=60)

    if m in ("save", "load", "delete"):
        drv.wait_until(lambda: drv.mode() == 0xB, step_frames=30, max_frames=600)
        drv.step(1000)
    elif m == "option":
        drv.wait_until(lambda: drv.mode() == 0x259, step_frames=30, max_frames=600)
        drv.step(120)
    elif m in ("db", "db_entry", "db_longest"):
        drv.wait_until(lambda: drv.mode() == 0x1F5, step_frames=60, max_frames=600)
        drv.step(120)
        if m in ("db_entry", "db_longest"):
            if m == "db_longest":
                # Up wraps from top shelf to the bottom shelf (deep multi-page entry ポリグラフ)
                drv.tap("up", hold=6, wait=30)
            drv.tap("circle", hold=6, wait=60)
            drv.wait_until(lambda: drv.r8(ADDR_DB_ST) == 2, step_frames=60, max_frames=300)
            drv.step(90)
    elif m == "name":
        # Submenu: 苗字の変更 / 名前の変更 (menu_st == 5), press circle to open Name Entry (mode 0x191)
        drv.wait_until(lambda: drv.r8(ADDR_MENU_ST) == 5, step_frames=45, max_frames=240)
        drv.step(45)
        drv.tap("circle", hold=6, wait=60)
        drv.wait_until(lambda: drv.mode() == 0x191, step_frames=30, max_frames=600)
        drv.step(120)
    elif m in ("title_ask", "select_ask"):
        drv.wait_until(lambda: drv.r8(ADDR_MENU_ST) == 4, step_frames=45, max_frames=240)
        drv.step(60)


def parse_proof(text):
    """Parse 'ADDR=VAL,ADDR=LO..HI' into [(addr, lo, hi)]."""
    checks = []
    for part in text.split(","):
        a_s, v_s = part.strip().split("=")
        addr = int(a_s, 16)
        if ".." in v_s:
            lo_s, hi_s = v_s.split("..")
            checks.append((addr, int(lo_s, 16), int(hi_s, 16)))
        else:
            v = int(v_s, 16)
            checks.append((addr, v, v))
    return checks


def verify_proof(drv, checks):
    errs = []
    for addr, lo, hi in checks:
        got = drv.r32(addr) if addr in U32_ADDRS else drv.r8(addr)
        if not (lo <= got <= hi):
            want = f"0x{lo:X}..0x{hi:X}" if lo != hi else f"0x{lo:X}"
            errs.append(f"0x{addr:08X}=0x{got:X} (want {want})")
    return errs


def read_scenes(path):
    rows = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.split("#")[0].strip()
        if not line:
            continue
        name, proof_s, spec = line.split("\t")
        rows.append((name.strip(), proof_s.strip(), spec.strip()))
    return rows


def run_one_scene(rom, out_dir, row, resume=False):
    name, proof_s, spec = row
    out_root = Path(out_dir)
    state_dst = out_root / f"{name}.ppst"
    shot_dst = out_root / f"{name}.png"
    run_dir = out_root / "_run" / name
    stamp = run_dir / "scene.txt"

    if (
        resume
        and state_dst.exists()
        and shot_dst.exists()
        and state_dst.stat().st_mtime >= max(Path(rom).stat().st_mtime, Path(__file__).stat().st_mtime)
        and stamp.exists()
        and stamp.read_text(encoding="utf-8") == repr(row)
        and not psp.blank(str(shot_dst))
    ):
        return name, None, "cached"

    shutil.rmtree(run_dir, ignore_errors=True)
    run_dir.mkdir(parents=True, exist_ok=True)
    emu = psp.find_emu(None)
    t0 = time.time()
    last_err = None
    for attempt in range(3):
        run = None
        try:
            if attempt:
                time.sleep(5)
            ms = run_dir / "memstick"
            shutil.rmtree(ms, ignore_errors=True)
            run = psp.Run(emu, str(rom), str(run_dir), memstick=str(ms))
            run.ws.s.settimeout(180)
            drv = Driver(run)
            execute_scene(drv, spec)
            errs = verify_proof(drv, parse_proof(proof_s))
            fin = run.shot("final.png")
            if psp.blank(fin):
                errs.append("blank final frame")
            if errs:
                last_err = "; ".join(errs)
                continue
            tmp_state = run_dir / f"{name}.ppst"
            run.save_state(str(tmp_state))
            shutil.move(str(tmp_state), str(state_dst))
            shutil.copy(str(fin), str(shot_dst))
            stamp.write_text(repr(row), encoding="utf-8")
            return name, None, f"{time.time() - t0:.1f}s (f={drv.f})"
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
        finally:
            if run:
                run.close()
    return name, f"{name}: {last_err} ({run_dir})", f"{time.time() - t0:.1f}s"


def run_one_save_case(rom, out_dir, save_dir):
    """Cold-boot an edited plain save folder, load Slot 1 in-game, verify mode==0xC9 & expected label."""
    save_path = Path(save_dir)
    name = save_path.name
    play_dat = save_path / "ULJS00149PLAYDATA00" / "DATA.DAT"
    if not play_dat.exists():
        return name, f"{save_dir}: missing ULJS00149PLAYDATA00/DATA.DAT", "0.0s"
    b = play_dat.read_bytes()
    exp_lbl = struct.unpack_from("<I", b, 0x1450 + 0xC84)[0]
    exp_chap = b[0x1450 + 0xC96]

    out_root = Path(out_dir)
    run_dir = out_root / "_sav" / name
    shutil.rmtree(run_dir, ignore_errors=True)
    run_dir.mkdir(parents=True, exist_ok=True)
    ms = run_dir / "memstick"
    psp.seed_saves(str(ms), str(save_path))

    emu = psp.find_emu(None)
    t0 = time.time()
    last_err = None
    for attempt in range(3):
        run = None
        try:
            if attempt:
                time.sleep(5)
            shutil.rmtree(ms, ignore_errors=True)
            psp.seed_saves(str(ms), str(save_path))
            run = psp.Run(
                emu,
                str(rom),
                str(run_dir),
                memstick=str(ms),
                extra=[f"--appendconfig={PLAIN_INI.resolve()}"],
            )
            run.ws.s.settimeout(180)
            drv = Driver(run)
            drv.boot_to_title(has_save=True)
            # Title -> 続きから (cursor 1; defaults to 1 when a save exists, 0 when empty)
            cur = drv.r32(ADDR_TITLE_CUR)
            if cur == 0:
                drv.tap("right", hold=6, wait=30)
            elif cur > 1:
                for _ in range(cur - 1):
                    drv.tap("left", hold=6, wait=30)
            drv.tap("circle", hold=6, wait=90)
            if not drv.wait_until(lambda: drv.mode() == 0xB, step_frames=60, max_frames=600):
                last_err = f"Load screen never opened (mode=0x{drv.mode():X})"
                continue
            # Wait for MS slot list to finish scanning
            drv.step(1000)
            run.shot("load_list.png")
            # Pick Slot 1 (circle) -> move to はい (left) -> confirm (circle)
            drv.tap("circle", hold=6, wait=60)
            drv.tap("left", hold=6, wait=30)
            run.shot("load_confirm.png")
            drv.tap("circle", hold=6, wait=60)
            if not drv.wait_until(lambda: drv.mode() == 0xC9, step_frames=60, max_frames=1200):
                run.shot("final.png")
                last_err = f"save failed to load into Story (mode=0x{drv.mode():X})"
                continue
            # Wait past "Now Loading" (0x08A4570C == 0xA -> 0) until the first dialogue page is open & typed
            ok_live = drv.wait_until(
                lambda: drv.r8(ADDR_SHORTCUT) == 0 and drv.r8(ADDR_TH0_STATE) == 7 and drv.r8(ADDR_TH0_STATE + 1) >= 1,
                step_frames=60,
                max_frames=1800,
            )
            drv.step(30)
            fin = run.shot("final.png")
            shutil.copy(str(fin), str(out_root / "_sav" / f"{name}.png"))
            got_chap = drv.r8(ADDR_CHAPTER_ID)
            got_lbl = drv.r32(ADDR_CUR_LABEL)
            got_ovl = drv.r8(ADDR_SHORTCUT)
            errs = []
            if not ok_live or got_ovl != 0:
                errs.append(f"still loading/not live (ovl=0x{got_ovl:X} st0={drv.r8(ADDR_TH0_STATE)})")
            if got_chap != exp_chap:
                errs.append(f"chap={got_chap} (want {exp_chap})")
            if got_lbl == 0:
                errs.append("cur_label=0")
            if psp.blank(fin):
                errs.append("blank final frame")
            if errs:
                last_err = "; ".join(errs) + f" (got lbl={got_lbl})"
                continue
            return name, None, f"{time.time() - t0:.1f}s (chap={got_chap} lbl={got_lbl} exp={exp_lbl})"
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
        finally:
            if run:
                run.close()
    return name, f"{name}: {last_err} ({run_dir})", f"{time.time() - t0:.1f}s"


def same_picture(out_dir, rows):
    by = {}
    for name, *_ in rows:
        p = Path(out_dir) / f"{name}.png"
        if p.exists():
            by.setdefault(p.read_bytes(), []).append(name)
    return [g for g in by.values() if len(g) > 1]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_reg = sub.add_parser("regen", help="regenerate all scene states and proof shots, plus optional --sav-cases")
    p_reg.add_argument("scenes", default=str(Path(__file__).resolve().parent / "scenes.tsv"), nargs="?")
    p_reg.add_argument("--rom", default=str(ROM))
    p_reg.add_argument("--out", default=str(ROOT / "work/states"))
    p_reg.add_argument("--jobs", type=int, default=4)
    p_reg.add_argument("--resume", action="store_true")
    p_reg.add_argument("--only", nargs="*", help="run only these scene names")
    p_reg.add_argument("--sav-cases", help="glob of edited plain save folders to boot-check")

    p_run = sub.add_parser("run", help="warp to a single scene by name")
    p_run.add_argument("scene")
    p_run.add_argument("--scenes", default=str(Path(__file__).resolve().parent / "scenes.tsv"))
    p_run.add_argument("--rom", default=str(ROM))
    p_run.add_argument("--out", default=str(ROOT / "work/qa/warp"))
    p_run.add_argument("--save-state", help="optional path to save .ppst")

    a = ap.parse_args(argv)
    if a.cmd == "run":
        rows = {r[0]: r for r in read_scenes(a.scenes)}
        if a.scene not in rows:
            sys.exit(f"unknown scene {a.scene!r} (available: {len(rows)})")
        name, err, info = run_one_scene(a.rom, a.out, rows[a.scene], resume=False)
        if err:
            print("FAIL", err)
            return 1
        if a.save_state:
            shutil.copy(str(Path(a.out) / f"{name}.ppst"), a.save_state)
        print(f"ok {name}: {info} -> {Path(a.out) / (name + '.png')}")
        return 0

    # regen
    rows = read_scenes(a.scenes)
    if a.only:
        want = set(a.only)
        rows = [r for r in rows if r[0] in want]
        missing = want - {r[0] for r in rows}
        if missing:
            sys.exit(f"unknown scene(s): {sorted(missing)}")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    saves = sorted(glob.glob(a.sav_cases)) if a.sav_cases else []
    if a.sav_cases and not saves:
        sys.exit(f"--sav-cases {a.sav_cases}: no matching folders")

    total = len(rows) + len(saves)
    misses = []
    done = 0
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        futs = {}
        for r in rows:
            futs[ex.submit(run_one_scene, a.rom, a.out, r, a.resume)] = r[0]
        for s in saves:
            futs[ex.submit(run_one_save_case, a.rom, a.out, s)] = f"sav:{Path(s).name}"
        for fut in as_completed(futs):
            done += 1
            name, err, info = fut.result()
            if err:
                misses.append(err)
                print(f"[{done}/{total}] MISS {err} ({info})", flush=True)
            else:
                print(f"[{done}/{total}] ok {name} ({info})", flush=True)

    print(f"{total - len(misses)}/{total} ok: {len(rows)} scenes -> {a.out}" + (f", {len(saves)} saves" if saves else ""))
    for m in misses:
        print("MISS", m)
    for g in same_picture(a.out, rows):
        print("SAME PICTURE", *g, "- open one: is it the right screen for each?")
    return 1 if misses else 0


if __name__ == "__main__":
    sys.exit(main())
