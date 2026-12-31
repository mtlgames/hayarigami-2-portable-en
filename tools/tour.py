#!/usr/bin/env python3
"""Phase 8 QA tour for Hayarigami 2 Portable (PSP): EN build & JP reference sheets, stress saves, graphics & coverage.

    python -X utf8 tools/tour.py --rom build/hayarigami2_portable_en.iso --out work/qa/tour --cover work/qa/cover --jobs 4
    python -X utf8 tools/tour.py --rom "rom/Hayarigami 2 Portable.iso" --out work/qa/tour_jp --jobs 4
    python -X utf8 tools/tour.py --only menus_title menus_options --jobs 2

Produces identical sheet IDs on EN and JP images so vqa.py --jp pairs each sheet with its original twin:
  menus/     full-frame (--div 1) sheets of title, scenario select, options (incl. 10s), key config, sound archive,
             in-game menu/shortcut/backlog, name entry, save/load/delete, occult DB, deduction logic & courage gauge.
  dialogue/  2x zoomed text-box crops across all 10 chapters (every story scene in scenes.tsv + edge cases + L59201).
  flow/      full-frame sheets of all 7 evaluation cards, all 7 game over screens, both credit rolls, opening movie.
  stress/    cold-booted plain stress saves (max Latin/kana/1-char names, 0% empty, 100% widest UI) + 2x field crops.
  gfx/       cold-boot in-game shots of every redrawn sign, writing, prop, topic header, eval/stamp, 8 logic boards,
             and all 200 Occult File title banners (dat_0833..1032).

Raw per-frame shots stay in <out>/_raw/<job>/ for inkbox.py and ocr_jp.py. Logs `TEXT <hex>` into --cover/<job>/log.txt."""
import argparse
import base64
import json
import shutil
import struct
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
sys.path.append(str(ROOT / "tools/debug"))

import fit  # noqa: E402
import insert  # noqa: E402
import probe  # noqa: E402
import view  # noqa: E402
import warp  # noqa: E402
from paths import BUILD, ROM  # noqa: E402
from skill import SCRIPTS  # noqa: E402
from story import command  # noqa: E402
from warp import psp  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
SHEET = Path(SCRIPTS) / "sheet.py"
SAVE_SCRIPT = ROOT / "tools/debug/save.py"

ADDR_DB_COL = 0x08A45740 + 0xAC   # s16 Occult DB shelf col (0..39)
ADDR_DB_ROW = 0x08A45740 + 0xAE   # s16 Occult DB shelf row (0..4)
ADDR_DB_SUB = 0x08A45740 + 1      # u8 Occult DB sub-phase (1=ready)
ADDR_NAMES = 0x0893A082           # surname (32B), given name (32B)
ADDR_QUEUE = 0x0883EAD0           # menu string queue(a0=char*, a1=record*)

CROP_DLG = "0,148,480,124"        # standard 4-line dialogue / choice / backlog box
CROP_OPEN = "0,24,480,140"        # prologue opening overlay (y=37)
CROP_BANNER = "0,0,480,96"        # Occult File DB top title banner
CROP_SLOT_TOP = "12,175,456,88"   # Save/Load lower detail panel (slot no, name, chapter, preview)

SAVE_LOCK = threading.Lock()


def crop_png(src, box, dst):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im.crop(box).save(dst)
    return dst


def make_sheet(frames, out_png, *, cols=2, div=1, crop=None, zoom=None):
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cmd = [*PY, str(SHEET), *[str(f) for f in frames], "--cols", str(cols), "--max", str(max(16, len(frames))),
           "--out", str(out_png)]
    if crop:
        cmd += ["--crop", crop]
    if zoom:
        cmd += ["--zoom", str(zoom)]
    else:
        cmd += ["--div", str(div)]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL)
    if p.returncode != 0 or not out_png.exists():
        raise RuntimeError(f"sheet.py failed for {out_png}: {p.stdout} {p.stderr}")


def boot_bg_ci_maps():
    boot = (ROOT / "work/iso/PSP_GAME/SYSDIR/BOOT.BIN").read_bytes()
    bg_by_dat = {dat: rid for rid, dat in (struct.unpack_from("<II", boot, 0x79A30 + i * 8) for i in range(396))}
    ci_by_dat = {dat: rid for rid, dat in (struct.unpack_from("<II", boot, 0x7A690 + i * 8) for i in range(394))}
    return bg_by_dat, ci_by_dat


def load_rows_tsv():
    keep = {ln.split("\t")[0] for ln in (ROOT / "gfx/keep.tsv").read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")}
    by_group = {}
    for ln in (ROOT / "gfx/rows.tsv").read_text(encoding="utf-8").splitlines():
        if not ln.strip() or ln.startswith("#"):
            continue
        key, grp = ln.split("\t")[:2]
        if key not in keep:
            by_group.setdefault(grp, []).append(key)
    return by_group


def load_bank_hex_ids():
    """Return {bank: [hex_str]} from build/strings.tsv (if present) for coverage logging."""
    p = BUILD.parent / "strings.tsv"
    out = {}
    if not p.exists():
        return out
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not ln.strip() or ln.startswith("#"):
            continue
        rid, hx = ln.split("\t")[:2]
        bank = rid.split(":", 1)[0]
        out.setdefault(bank, []).append((rid, hx))
    return out


class Session:
    """Thin wrapper managing one cold-boot PPSSPPHeadless instance, raw frame capture, and optional TEXT logging."""

    def __init__(self, rom, raw_dir, *, memstick=None, extra=(), timeout=300, cover=None):
        self.rom = Path(rom)
        self.raw = Path(raw_dir)
        self.raw.mkdir(parents=True, exist_ok=True)
        self.do_cover = cover is not None
        self.tmp = TemporaryDirectory(dir=self.raw)
        ms = memstick or str(Path(self.tmp.name) / "ms")
        self.run = psp.Run(psp.find_emu(None), str(self.rom), str(self.raw), memstick=ms, extra=tuple(extra))
        self.run.ws.s.settimeout(240)
        self.run.end = time.time() + timeout
        self.drv = warp.Driver(self.run)
        self.states = {}
        self.text_hits = set()
        self.st = None
        self.msgs = None

    def close(self):
        try:
            self.run.close()
        finally:
            self.tmp.cleanup()

    def save_state(self, name):
        p = Path(self.tmp.name) / f"{name}.ppst"
        self.run.save_state(str(p))
        self.states[name] = p

    def load_state(self, name):
        self.run.ws.call("game.state.load", path=str(self.states[name]), wait=True)
        self.run.base = self.run.ws.call("cpu.status")["us"]
        self.run.keys = None
        self.drv.f = 0
        self.drv.step(3)

    def shot(self, name):
        p = Path(self.run.shot(f"{name}.png"))
        if psp.blank(str(p)):
            # Step slightly and retry once if caught mid-fade
            self.drv.step(30)
            p = Path(self.run.shot(f"{name}.png"))
        return p

    def sample_boot_strings(self, limit=80):
        """Briefly break on ADDR_QUEUE (0x0883EAD0) for one frame burst to record real drawn BOOT.BIN string addrs."""
        if not self.do_cover:
            return
        ws = self.run.ws
        old_to = ws.s.gettimeout()
        ws.s.settimeout(2)
        ws.call("cpu.breakpoint.add", address=ADDR_QUEUE)
        try:
            for _ in range(limit):
                ws._send(1, b'{"event": "cpu.resume"}')
                try:
                    ws.wait("cpu.stepping")
                except TimeoutError:
                    break
                a0 = ws.call("cpu.getReg", name="a0")["uintValue"]
                if 0x08804000 <= a0 < 0x08900000:
                    self.text_hits.add(f"{a0:08X}")
        finally:
            try:
                ws.call("cpu.breakpoint.remove", address=ADDR_QUEUE)
            except Exception:
                pass
            if not ws.call("cpu.status")["stepping"]:
                ws._send(1, b'{"event": "cpu.stepping"}')
                try:
                    ws.wait("cpu.stepping")
                except TimeoutError:
                    pass
            ws.s.settimeout(old_to)
            # Re-sync frame clock
            self.run.base = ws.call("cpu.status")["us"]
            self.drv.f = 0

    def log_story_current(self):
        """Record the currently executing story.dat message offset (if in story mode)."""
        if self.drv.mode() != 0xC9:
            return
        loff = self.drv.r32(warp.ADDR_TH0_LOFF)
        pc = self.drv.r32(warp.ADDR_CUR_PC)
        if loff >= 0x4248:
            abs_pc = loff + pc
            if self.msgs is None:
                self.st = view.read_story_from_iso(self.rom)
                self.msgs = view.index_messages(self.st)
            # Find enclosing 0x0003 message
            lo, hi = 0, len(self.msgs) - 1
            while lo <= hi:
                mid = (lo + hi) // 2
                if self.msgs[mid][0] <= abs_pc:
                    lo = mid + 1
                else:
                    hi = mid - 1
            if hi >= 0:
                self.text_hits.add(f"{self.msgs[hi][0]:08X}")

    def stage_story(self, payload):
        sb = self.drv.r32(warp.ADDR_STORY_BASE)
        self.drv.wbytes(sb + 0x100, command(4) + payload)
        self.drv.wbytes(warp.ADDR_TH0_LOFF, struct.pack("<I", 0x100))
        self.drv.wbytes(warp.ADDR_CUR_PC, b"\0\0\0\0")
        self.drv.wbytes(warp.ADDR_TH0_STATE, b"\x01\x00\x00\x00")

    def stage_msg_by_label(self, label, index=0):
        if self.msgs is None:
            self.st = view.read_story_from_iso(self.rom)
            self.msgs = view.index_messages(self.st)
        matches = [m for m in self.msgs if m[2] == label]
        msg_off, end_off, _, has_choice = matches[index]
        self.text_hits.add(f"{msg_off:08X}")
        self.stage_story(view.stage_payload(self.st, msg_off, end_off, has_choice))
        self.drv.step(300)

    def write_cover(self, cover_dir, job_name):
        if not cover_dir:
            return
        d = Path(cover_dir) / job_name
        d.mkdir(parents=True, exist_ok=True)
        lines = [f"TEXT {h}\n" for h in sorted(self.text_hits)]
        (d / "log.txt").write_text("".join(lines), encoding="utf-8")


# ---- Job implementations ---------------------------------------------------------------------------------------------

def job_menus_title(rom, out, raw, cover):
    s = Session(rom, raw, cover=cover)
    try:
        drv = s.drv
        drv.boot_to_title()
        drv.unlock_all_ram()
        drv.step(15)
        # Ensure cursor starts at 0 (New Game) and step deterministically through all 4 title items (0,1,2,3)
        frames = []
        for i in range(4):
            drv.wbytes(warp.ADDR_TITLE_CUR, struct.pack("<I", i))
            drv.step(20)
            frames.append(s.shot(f"title_{i}"))
            if i == 0:
                s.sample_boot_strings(40)
        drv.wbytes(warp.ADDR_TITLE_CUR, struct.pack("<I", 0))
        drv.step(20)
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.r8(warp.ADDR_TITLE_ST) == 7, step_frames=30, max_frames=300)
        assert drv.r8(warp.ADDR_TITLE_ST) == 7, f"title New Game submenu failed (st={drv.r8(warp.ADDR_TITLE_ST)})"
        drv.step(60)
        frames.append(s.shot("title_newgame_0"))
        drv.tap("right", hold=6, wait=35)
        frames.append(s.shot("title_newgame_1"))
        make_sheet(frames, out / "menus/title_all.png", cols=2, div=1)
        s.write_cover(cover, "menus_title")
    finally:
        s.close()


def job_menus_select(rom, out, raw, cover):
    s = Session(rom, raw, cover=cover)
    try:
        drv = s.drv
        drv.boot_to_title()
        warp.execute_scene(drv, "menu:scenario_select", at_title=True)
        s.sample_boot_strings(60)
        frames = [s.shot("sel_0")]
        for i in range(1, 9):
            drv.tap("down", hold=6, wait=40)
            frames.append(s.shot(f"sel_{i}"))
        # Log all chapter bank IDs (Scenario Select displays chapter list + status)
        for _, hx in load_bank_hex_ids().get("chapter", []):
            s.text_hits.add(hx)
        make_sheet(frames[:5], out / "menus/scenario_select_1.png", cols=2, div=1)
        make_sheet(frames[5:], out / "menus/scenario_select_2.png", cols=2, div=1)
        s.write_cover(cover, "menus_select")
    finally:
        s.close()


def job_menus_options(rom, out, raw, cover):
    s = Session(rom, raw, cover=cover)
    try:
        drv = s.drv
        drv.boot_to_title()
        warp.execute_scene(drv, "menu:title_option", at_title=True)
        s.sample_boot_strings(60)
        frames = [s.shot("opt_default")]
        # Rows: 0=Music, 1=Effects, 2=Skip Unread, 3=Auto Play Wait, 4=Button Settings
        for _ in range(3):
            drv.tap("down", hold=6, wait=25)
        for _ in range(10):
            drv.tap("right", hold=6, wait=25)
        drv.step(30)
        frames.append(s.shot("opt_10sec"))
        # Move down to row 4 (Button Settings / Key Config) and enter
        drv.tap("down", hold=6, wait=25)
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.r8(warp.ADDR_OPT_SUB) == 3, step_frames=30, max_frames=300)
        drv.step(60)
        s.sample_boot_strings(80)
        frames.append(s.shot("keyconfig"))
        # Move selection highlight down one item
        drv.tap("down", hold=6, wait=25)
        frames.append(s.shot("keyconfig_sel"))
        make_sheet(frames, out / "menus/options_keyconfig.png", cols=2, div=1)
        s.write_cover(cover, "menus_options")
    finally:
        s.close()


def job_menus_sound(rom, out, raw, cover):
    s = Session(rom, raw, cover=cover)
    try:
        drv = s.drv
        drv.boot_to_title()
        warp.execute_scene(drv, "menu:title_sound", at_title=True)
        s.sample_boot_strings(120)
        frames = [s.shot("sound_top")]
        # Play first track
        drv.tap("circle", hold=6, wait=90)
        s.sample_boot_strings(80)
        frames.append(s.shot("sound_play"))
        # Scroll down to track 25+ ("Hour of Demons" / "Final Episode: 100% Read")
        for _ in range(25):
            drv.tap("down", hold=4, wait=8)
        drv.step(40)
        s.sample_boot_strings(120)
        frames.append(s.shot("sound_wide"))
        # Exit confirmation dialog (cross -> stop/back, cross -> exit confirm)
        drv.tap("cross", hold=6, wait=45)
        drv.tap("cross", hold=6, wait=60)
        s.sample_boot_strings(60)
        frames.append(s.shot("sound_exit"))
        make_sheet(frames, out / "menus/sound_room.png", cols=2, div=1)
        make_sheet([frames[1], frames[2]], out / "menus/sound_room_zoom.png", cols=1, crop="0,120,480,152", zoom=2)
        s.write_cover(cover, "menus_sound")
    finally:
        s.close()


def job_menus_ingame(rom, out, raw, cover):
    s = Session(rom, raw, cover=cover)
    try:
        drv = s.drv
        drv.boot_to_title()
        drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        s.save_state("story")
        # Advance 2 more lines so backlog holds full multi-line English messages
        drv.tap("circle", hold=6, wait=120)
        drv.tap("circle", hold=6, wait=120)
        # Backlog (67% text, verify 680 glyph cap on full page)
        drv.tap("rtrigger", hold=6, wait=90)
        s.sample_boot_strings(60)
        frames = [s.shot("backlog")]
        # Shortcut Box
        s.load_state("story")
        warp.story_menu(drv, "shortcut")
        s.sample_boot_strings(60)
        frames.append(s.shot("shortcut"))
        # Pause menu (9 items)
        s.load_state("story")
        drv.open_ingame_menu()
        s.sample_boot_strings(80)
        frames.append(s.shot("pause_9"))
        # Pause menu (10 items with Logic enabled)
        s.load_state("story")
        gf = drv.r8(warp.ADDR_GAME_FLAGS)
        drv.wbytes(warp.ADDR_GAME_FLAGS, bytes([gf | 0x09]))
        drv.open_ingame_menu()
        s.sample_boot_strings(80)
        frames.append(s.shot("pause_10"))
        # Title Confirm
        s.load_state("story")
        warp.story_menu(drv, "title_ask")
        s.sample_boot_strings(60)
        frames.append(s.shot("title_ask"))
        # Scenario Select Confirm
        s.load_state("story")
        warp.story_menu(drv, "select_ask")
        s.sample_boot_strings(60)
        frames.append(s.shot("select_ask"))
        make_sheet(frames, out / "menus/ingame_menus.png", cols=2, div=1)
        s.write_cover(cover, "menus_ingame")
    finally:
        s.close()


def job_menus_name(rom, out, raw, cover):
    s = Session(rom, raw, cover=cover)
    try:
        drv = s.drv
        drv.boot_to_title()
        s.save_state("title")
        # 1. Prologue name entry prompt (op_2_name)
        warp.execute_scene(drv, "menu:op_name", at_title=True)
        s.sample_boot_strings(80)
        f1 = [s.shot("op_name_abc")]
        # 2. Switch tabs: Hiragana / Katakana
        drv.tap("ltrigger", hold=6, wait=40)
        f1.append(s.shot("op_name_kata"))
        drv.tap("ltrigger", hold=6, wait=40)
        f1.append(s.shot("op_name_hira"))
        # Back to ABC tab
        drv.tap("rtrigger", hold=6, wait=40)
        drv.tap("rtrigger", hold=6, wait=40)
        # 3. Clear & type 8 letters + confirm single name
        drv.tap("cross", hold=6, wait=20)
        for _ in range(5):
            drv.tap("cross", hold=6, wait=12)
        for _ in range(8):
            drv.tap("circle", hold=6, wait=14)
            drv.tap("right", hold=6, wait=12)
        f1.append(s.shot("op_name_8typed"))
        # Confirm surname
        drv.tap("start", hold=6, wait=45)
        s.sample_boot_strings(60)
        f2 = [s.shot("op_name_confirm_single")]
        drv.tap("left", hold=6, wait=25)
        drv.tap("circle", hold=6, wait=140)
        # Given name entry -> confirm -> full name confirm!
        drv.tap("start", hold=6, wait=45)
        drv.tap("left", hold=6, wait=25)
        drv.tap("circle", hold=6, wait=150)
        s.sample_boot_strings(60)
        f2.append(s.shot("op_name_confirm_full"))
        # 4. In-game Name Change submenu
        s.load_state("title")
        drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        drv.open_ingame_menu()
        for _ in range(5):
            drv.tap("down", hold=6, wait=18)
        drv.tap("circle", hold=6, wait=60)
        drv.wait_until(lambda: drv.r8(warp.ADDR_MENU_ST) == 5, step_frames=30, max_frames=240)
        drv.step(45)
        s.sample_boot_strings(60)
        f2.append(s.shot("ingame_name_sub"))
        # Open Surname change from in-game menu
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.mode() == 0x191, step_frames=30, max_frames=300)
        drv.step(90)
        f2.append(s.shot("ingame_name_entry"))
        make_sheet(f1, out / "menus/name_entry_1.png", cols=2, div=1)
        make_sheet(f2, out / "menus/name_entry_2.png", cols=2, div=1)
        s.write_cover(cover, "menus_name")
    finally:
        s.close()


def job_menus_save(rom, out, raw, cover):
    s = Session(rom, raw, extra=(f"--appendconfig={warp.PLAIN_INI.resolve()}",), cover=cover)
    try:
        drv = s.drv
        drv.boot_to_title()
        drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        s.save_state("story")
        # Save menu (empty)
        warp.story_menu(drv, "save")
        s.sample_boot_strings(80)
        f1 = [s.shot("save_empty")]
        # Save confirm dialog
        drv.tap("circle", hold=6, wait=60)
        s.sample_boot_strings(60)
        f1.append(s.shot("save_confirm"))
        # Save complete dialog (circle/cross icons!)
        drv.tap("left", hold=6, wait=25)
        drv.tap("circle", hold=6, wait=700)
        s.sample_boot_strings(60)
        f1.append(s.shot("save_complete"))
        # Populated save list
        drv.tap("circle", hold=6, wait=90)
        s.sample_boot_strings(80)
        f1.append(s.shot("save_populated"))
        # Leave save menu -> open Load menu
        drv.tap("cross", hold=6, wait=90)
        if drv.mode() == 0x461:
            drv.tap("down", hold=6, wait=25)
            drv.tap("circle", hold=6, wait=60)
            drv.wait_until(lambda: drv.mode() == 0xB, step_frames=30, max_frames=600)
            drv.step(1000)
        s.sample_boot_strings(80)
        f2 = [s.shot("load_populated")]
        # Load confirm dialog
        drv.tap("circle", hold=6, wait=60)
        s.sample_boot_strings(60)
        f2.append(s.shot("load_confirm"))
        # Cancel load -> leave -> open Delete menu
        drv.tap("cross", hold=6, wait=40)
        drv.tap("cross", hold=6, wait=90)
        if drv.mode() == 0x461:
            drv.tap("down", hold=6, wait=25)
            drv.tap("circle", hold=6, wait=60)
            drv.wait_until(lambda: drv.mode() == 0xB, step_frames=30, max_frames=600)
            drv.step(1000)
        s.sample_boot_strings(80)
        f2.append(s.shot("delete_list"))
        # Delete confirm dialog
        drv.tap("circle", hold=6, wait=60)
        s.sample_boot_strings(60)
        f2.append(s.shot("delete_confirm"))
        make_sheet(f1, out / "menus/save_load_1.png", cols=2, div=1)
        make_sheet(f2, out / "menus/save_load_2.png", cols=2, div=1)
        s.write_cover(cover, "menus_save")
    finally:
        s.close()


def job_menus_db(rom, out, raw, cover):
    s = Session(rom, raw, cover=cover)
    try:
        drv = s.drv
        drv.boot_to_title()
        drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        warp.story_menu(drv, "db")
        s.sample_boot_strings(80)
        frames = [s.shot("db_list")]
        # Select Entry #8 ("Urban Legends of Medical Error", widest db_title 310px)
        drv.wbytes(ADDR_DB_COL, struct.pack("<hh", 8, 0))
        drv.step(20)
        frames.append(s.shot("db_list_widest_title"))
        # Open Entry #3 (widest body 432px, 72 lines)
        drv.wbytes(ADDR_DB_COL, struct.pack("<hh", 3, 0))
        drv.step(10)
        drv.tap("circle", hold=6, wait=60)
        drv.wait_until(lambda: drv.r8(warp.ADDR_DB_ST) == 2 and drv.r8(ADDR_DB_SUB) == 1, step_frames=20, max_frames=300)
        drv.step(40)
        s.sample_boot_strings(60)
        frames.append(s.shot("db_entry_widest"))
        # Scroll to bottom of long entry
        drv.step(260, {"down"})
        drv.step(20)
        frames.append(s.shot("db_entry_scrolled"))
        make_sheet(frames, out / "menus/occult_db.png", cols=2, div=1)
        s.write_cover(cover, "menus_db")
    finally:
        s.close()


def job_menus_logic(rom, out, raw, cover):
    s = Session(rom, raw, cover=cover)
    try:
        drv = s.drv
        drv.boot_to_title()
        s.save_state("title")
        drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        drv.wbytes(0x08939882, b"\xff" * 250)
        drv.wbytes(0x08939882 + 512, b"\xff" * 240)
        drv.wbytes(warp.ADDR_GAME_FLAGS, b"\x09")
        drv.open_ingame_menu()
        for _ in range(4):
            drv.tap("up", hold=6, wait=24)
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.mode() == 0x2BD, step_frames=30, max_frames=600)
        drv.step(150)
        s.sample_boot_strings(80)
        f1 = [s.shot("logic_board")]
        # Open slot / keyword mode (square)
        drv.tap("square", hold=6, wait=90)
        s.sample_boot_strings(80)
        f1.append(s.shot("logic_slot"))
        # Open topic + keyword answer list (circle)
        drv.tap("circle", hold=6, wait=90)
        s.sample_boot_strings(80)
        f1.append(s.shot("logic_topic_keywords"))
        # Open profile panel (square)
        drv.tap("square", hold=6, wait=90)
        s.sample_boot_strings(80)
        f1.append(s.shot("logic_profile"))
        # Sheet 2: Self-Question with Courage Point gauge (anm0000_s2_t5) + Logic Verification + Report Stamps!
        s.load_state("title")
        drv.warp_story(2, 19001, taps=2, wait=240)
        f2 = [s.shot("sq_courage_1")]
        drv.tap("circle", hold=6, wait=90)
        drv.tap("circle", hold=6, wait=90)
        f2.append(s.shot("sq_courage_2"))
        # Display ci5000 (REPORT ACCEPTED, rid=5000) and ci5001 (REPORT REJECTED, rid=5001) on clean story bg
        s.load_state("title")
        drv.warp_story(2, 10001, taps=0, wait=180, unlock_all=True)
        for rid, name in ((5000, "stamp_accepted"), (5001, "stamp_rejected")):
            stub = (
                command(0x0899, struct.pack("<HH", rid, 5))
                + command(0x089A)
                + command(0x089B, struct.pack("<hhHHH", 120, 80, 0x1388, 0, 5))
                + command(0x089C, struct.pack("<IHH", 0x80808080, 0, 5))
                + command(0x02BD, struct.pack("<IHH", 0, 0, 0))
                + view.OP_WAIT_LONG
            )
            s.stage_story(stub)
            drv.step(30)
            f2.append(s.shot(name))
        make_sheet(f1, out / "menus/logic_board_1.png", cols=2, div=1)
        make_sheet([f1[2]], out / "menus/logic_zoom.png", cols=1, crop="0,192,480,80", zoom=2)
        make_sheet(f2, out / "menus/logic_board_2.png", cols=2, div=1)
        s.write_cover(cover, "menus_logic")
    finally:
        s.close()


def wait_story_ready(drv, max_tries=4):
    """Wait until dialogue/choice box is visibly ready (not mid-fade or mid-typewriter)."""
    def ready():
        if drv.mode() != 0xC9:
            return True
        st = drv.r8(warp.ADDR_TH0_STATE)
        sub = drv.r8(warp.ADDR_TH0_STATE + 1)
        return (st == 7 and sub >= 1) or st in (8, 9, 10, 11)

    for _ in range(max_tries):
        if drv.wait_until(ready, step_frames=10, max_frames=90):
            return
        if drv.mode() != 0xC9:
            return
        if drv.r8(warp.ADDR_TH0_STATE) == 7 and drv.r8(warp.ADDR_TH0_STATE + 1) == 0:
            drv.tap("circle", hold=6, wait=25)
        else:
            drv.step(30)


def capture_story_route(s, chap, label, taps_before, wait, extra_shots=3, *, logic_ans=None, is_logic=False, prefix="s", ready_wait=None):
    """Load title state, warp to story/story_logic, shoot initial frame + extra_shots advancing with circle."""
    if ready_wait is None:
        ready_wait = not is_logic
    drv = s.drv
    s.load_state("title")
    if is_logic:
        drv.warp_story_logic(chap, label, taps=taps_before, wait=wait, ans_id=logic_ans)
    else:
        drv.warp_story(chap, label, taps=taps_before, wait=wait)
    if ready_wait:
        wait_story_ready(drv)
    s.log_story_current()
    frames = [s.shot(f"{prefix}_0")]
    for i in range(1, extra_shots):
        drv.tap("circle", hold=6, wait=100)
        if ready_wait:
            wait_story_ready(drv)
        elif drv.r8(warp.ADDR_TH0_STATE) == 7 and drv.r8(warp.ADDR_TH0_STATE + 1) == 0:
            drv.tap("circle", hold=6, wait=35)
        s.log_story_current()
        frames.append(s.shot(f"{prefix}_{i}"))
    return frames


def job_dlg_prologue_ep0(rom, out, raw, cover):
    s = Session(rom, raw)
    try:
        s.drv.boot_to_title()
        s.save_state("title")
        # Prologue: op_1 opening overlay (y=37), op_3, op_4
        f_op1 = capture_story_route(s, 1, 1, 1, 240, extra_shots=2, prefix="op1", ready_wait=False)
        f_op3 = capture_story_route(s, 1, 3, 2, 180, extra_shots=2, prefix="op3")
        f_op4 = capture_story_route(s, 1, 4, 2, 180, extra_shots=2, prefix="op4")
        make_sheet(f_op1, out / "dialogue/prologue_open.png", cols=1, crop=CROP_OPEN, zoom=2)
        make_sheet(f_op3 + f_op4, out / "dialogue/prologue.png", cols=1, crop=CROP_DLG, zoom=2)

        # Ep 0 story + ending
        f_e0 = capture_story_route(s, 2, 10001, 4, 240, extra_shots=4, prefix="ep0_s")
        f_e0_end = capture_story_route(s, 2, 19991, 0, 120, extra_shots=2, prefix="ep0_end", ready_wait=False)
        make_sheet(f_e0 + f_e0_end, out / "dialogue/ep0_story.png", cols=1, crop=CROP_DLG, zoom=2)

        # Ep 0 choice, SQ, logic
        f_c = capture_story_route(s, 2, 10402, 3, 180, extra_shots=2, prefix="ep0_c")
        f_sq = capture_story_route(s, 2, 19001, 2, 240, extra_shots=2, prefix="ep0_sq")
        f_lg = capture_story_route(s, 2, 17811, 2, 240, extra_shots=2, is_logic=True, prefix="ep0_lg")
        make_sheet(f_c + f_sq + f_lg, out / "dialogue/ep0_choice_sq.png", cols=1, crop=CROP_DLG, zoom=2)
        s.write_cover(cover, "dlg_prologue_ep0")
    finally:
        s.close()


def job_dlg_ep1_ep2(rom, out, raw, cover):
    s = Session(rom, raw)
    try:
        s.drv.boot_to_title()
        s.save_state("title")
        f1 = capture_story_route(s, 3, 20001, 4, 240, extra_shots=3, prefix="ep1_s")
        f1c = capture_story_route(s, 3, 20501, 3, 180, extra_shots=2, prefix="ep1_c")
        make_sheet(f1 + f1c, out / "dialogue/ep1_story_choice.png", cols=1, crop=CROP_DLG, zoom=2)

        f1sq = capture_story_route(s, 3, 22230, 2, 240, extra_shots=2, prefix="ep1_sq")
        f1lg = capture_story_route(s, 3, 23071, 2, 240, extra_shots=2, is_logic=True, prefix="ep1_lg")
        make_sheet(f1sq + f1lg, out / "dialogue/ep1_sq_logic.png", cols=1, crop=CROP_DLG, zoom=2)

        f2 = capture_story_route(s, 4, 30001, 4, 240, extra_shots=2, prefix="ep2_s")
        f2c = capture_story_route(s, 4, 30401, 3, 180, extra_shots=2, prefix="ep2_c")
        f2lg = capture_story_route(s, 4, 38412, 2, 240, extra_shots=2, is_logic=True, prefix="ep2_lg")
        make_sheet(f2 + f2c + f2lg, out / "dialogue/ep2_all.png", cols=1, crop=CROP_DLG, zoom=2)
        s.write_cover(cover, "dlg_ep1_ep2")
    finally:
        s.close()


def job_dlg_ep3_kogure(rom, out, raw, cover):
    s = Session(rom, raw)
    try:
        s.drv.boot_to_title()
        s.save_state("title")
        f3 = capture_story_route(s, 5, 40001, 4, 240, extra_shots=2, prefix="ep3_s")
        f3c = capture_story_route(s, 5, 40201, 3, 180, extra_shots=2, prefix="ep3_c")
        f3lg = capture_story_route(s, 5, 45027, 1, 240, extra_shots=2, is_logic=True, logic_ans=0x1324, prefix="ep3_lg")
        make_sheet(f3 + f3c + f3lg, out / "dialogue/ep3_all.png", cols=1, crop=CROP_DLG, zoom=2)

        fk = capture_story_route(s, 7, 50001, 4, 240, extra_shots=2, prefix="kog_s")
        fklg = capture_story_route(s, 7, 58001, 2, 240, extra_shots=2, is_logic=True, prefix="kog_lg")
        # Also verify Kogure SQ L59201 (story:3a29f0 dropped dev jump note) jumps cleanly past the choice with no blank box
        fksq = capture_story_route(s, 7, 59201, 1, 240, extra_shots=3, prefix="kog_sq59201")
        make_sheet(fk + fklg + fksq, out / "dialogue/kogure_all.png", cols=1, crop=CROP_DLG, zoom=2)
        s.write_cover(cover, "dlg_ep3_kogure")
    finally:
        s.close()


def job_dlg_kagome_yuuka_end(rom, out, raw, cover):
    s = Session(rom, raw)
    try:
        s.drv.boot_to_title()
        s.save_state("title")
        fka = capture_story_route(s, 6, 60001, 4, 240, extra_shots=3, prefix="kag_s")
        fkalg = capture_story_route(s, 6, 64432, 1, 540, extra_shots=2, is_logic=True, logic_ans=0x1398, prefix="kag_lg")
        make_sheet(fka + fkalg, out / "dialogue/kagome_all.png", cols=1, crop=CROP_DLG, zoom=2)

        fy = capture_story_route(s, 8, 70001, 4, 240, extra_shots=3, prefix="yuu_s")
        fylg = capture_story_route(s, 8, 75031, 1, 240, extra_shots=2, is_logic=True, logic_ans=0x1457, prefix="yuu_lg")
        make_sheet(fy + fylg, out / "dialogue/yuuka_all.png", cols=1, crop=CROP_DLG, zoom=2)

        fd = capture_story_route(s, 9, 80001, 4, 240, extra_shots=3, prefix="dom_s")
        fh = capture_story_route(s, 10, 90001, 4, 240, extra_shots=3, prefix="hit_s")
        # Domyouji's opening scene (L80001) draws dialogue in the upper box (y=24..148); Hitomi uses y=148..272
        dh_crops = [crop_png(p, (0, 24, 480, 148), raw / f"crop_{p.name}") for p in fd]
        dh_crops += [crop_png(p, (0, 148, 480, 272), raw / f"crop_{p.name}") for p in fh]
        make_sheet(dh_crops, out / "dialogue/domyouji_hitomi.png", cols=1, zoom=2)

        # Edge cases staged on Ep 0 story: keyword highlight (L10301 #2), centred title (L70101), long 4-line page (L10001)
        s.load_state("title")
        s.drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        fe = [s.shot("edge_4line")]
        s.stage_msg_by_label(10301, 2)
        fe.append(s.shot("edge_keyword"))
        # Centred title 'The Human-Faced Dog' in L70101
        s.stage_msg_by_label(70101, 0)
        fe.append(s.shot("edge_title"))
        # L10502 name substitution
        s.stage_msg_by_label(10502, 0)
        fe.append(s.shot("edge_name"))
        make_sheet(fe, out / "dialogue/edge_cases.png", cols=1, crop=CROP_DLG, zoom=2)
        s.write_cover(cover, "dlg_kagome_yuuka_end")
    finally:
        s.close()


def job_flow_evals(rom, out, raw, cover):
    s = Session(rom, raw)
    try:
        s.drv.boot_to_title()
        s.save_state("title")
        specs = [
            ("ep0_eval", 2, 18401, 0, 120),
            ("ep1_eval", 3, 29999, 2, 240),
            ("ep2_eval", 4, 39991, 2, 240),
            ("ep3_eval", 5, 44142, 2, 240),
            ("kog_eval", 7, 58102, 0, 220),
            ("kag_eval", 6, 64502, 2, 240),
            ("yuu_eval", 8, 75090, 0, 220),
        ]
        frames = []
        for name, chap, lbl, taps, wait in specs:
            s.load_state("title")
            s.drv.warp_story(chap, lbl, taps=taps, wait=wait)
            s.log_story_current()
            frames.append(s.shot(name))
        make_sheet(frames[:4], out / "flow/eval_1.png", cols=2, div=1)
        make_sheet(frames[4:], out / "flow/eval_2.png", cols=2, div=1)
        s.write_cover(cover, "flow_evals")
    finally:
        s.close()


def job_flow_gameovers(rom, out, raw, cover):
    s = Session(rom, raw)
    try:
        s.drv.boot_to_title()
        s.save_state("title")
        specs = [
            ("ep0_go", 2, 18402, 3, 240),
            ("ep1_go", 3, 29998, 0, 220),
            ("ep2_go", 4, 39992, 0, 220),
            ("ep3_go", 5, 45287, 3, 240),
            ("kog_go", 7, 58103, 0, 220),
            ("kag_go", 6, 67303, 3, 240),
            ("yuu_go", 8, 75091, 0, 220),
        ]
        frames = []
        for name, chap, lbl, taps, wait in specs:
            s.load_state("title")
            s.drv.warp_story(chap, lbl, taps=taps, wait=wait)
            s.log_story_current()
            frames.append(s.shot(name))
        make_sheet(frames[:4], out / "flow/gameover_1.png", cols=2, div=1)
        make_sheet(frames[4:], out / "flow/gameover_2.png", cols=2, div=1)
        s.write_cover(cover, "flow_gameovers")
    finally:
        s.close()


def job_flow_credits(rom, out, raw, cover):
    s = Session(rom, raw)
    try:
        s.drv.boot_to_title()
        s.save_state("title")
        zoom_frames = []
        for chap, lbl, sheet_name, z_idx in ((5, 6001, "credits_6001", 3), (10, 7000, "credits_7000", 4)):
            s.load_state("title")
            s.drv.warp_story(chap, lbl, taps=0, wait=500)
            s.log_story_current()
            frames = [s.shot(f"{sheet_name}_0")]
            for i in range(1, 6):
                s.drv.step(300)
                s.log_story_current()
                frames.append(s.shot(f"{sheet_name}_{i}"))
            make_sheet(frames, out / f"flow/{sheet_name}.png", cols=2, div=1)
            zoom_frames.append(frames[z_idx])
        make_sheet(zoom_frames, out / "flow/credits_zoom.png", cols=1, crop="80,108,320,56", zoom=2)
        s.write_cover(cover, "flow_credits")
    finally:
        s.close()


def job_flow_movie(rom, out, raw, cover):
    """Cold-boot OP01.PMF without skipping and capture key caption & subtitle moments live in PPSSPP."""
    s = Session(rom, raw, timeout=480)
    try:
        drv = s.drv
        # OP01.PMF (29.97fps) starts around game frame 950 (60fps): game_f ≈ 950 + 2 * movie_f
        # Captures: Disclaimer (f80), Spreading Rumors (f560), Infectious Fear (f660), Second Coming (f865),
        # Live-action subs (f3000, f3165, f4020), and Friend of a Friend (f4200)
        targets = [1110, 2070, 2270, 2680, 6950, 7280, 8990, 9350]
        frames = []
        for idx, t in enumerate(targets):
            if t > drv.f:
                drv.step(t - drv.f)
            frames.append(s.shot(f"movie_{idx:02d}_f{t}"))
        make_sheet(frames[:4], out / "flow/movie_op01_1.png", cols=2, div=1)
        make_sheet(frames[4:], out / "flow/movie_op01_2.png", cols=2, div=1)
        s.write_cover(cover, "flow_movie")
    finally:
        s.close()


def ensure_stress_saves(rom):
    with SAVE_LOCK:
        is_en = Path(rom).resolve() != ROM.resolve()
        saves_root = ROOT / "work/saves"
        base = saves_root / ("base_plain_en" if is_en else "base_plain")
        if not (base / "ULJS00149PLAYDATA00/DATA.DAT").exists():
            subprocess.run([*PY, str(SAVE_SCRIPT), "--make-base", "--rom", str(rom), str(base)], check=True, cwd=ROOT)
        en_flag = ["--en"] if is_en else []
        suffix = "" if is_en else "_jp"
        cases = {
            "stress_max_latin": ["--label", "30401", "--unlock-all", "--logic-enable", "--name", "MMMMMMMM", "WWWWWWWW", *en_flag],
            "stress_max_kana": ["--label", "10502", "--unlock-all", "--name", "ああああああああ", "ぬぬぬぬぬぬぬぬ", *en_flag],
            "stress_short_name": ["--label", "10502", "--unlock-all", "--name", "B", "A", *en_flag],
            "stress_zero_empty": ["--label", "10001", "--db-count", "0", "--sound-count", "0", *en_flag],
        }
        dirs = {}
        for name, flags in cases.items():
            dst = saves_root / f"{name}{suffix}"
            subprocess.run([*PY, str(SAVE_SCRIPT), str(base), str(dst), *flags], check=True, cwd=ROOT)
            dirs[name] = dst
        return dirs


def boot_save_to_load_and_story(s, save_dir, prefix):
    """Cold-boot a plain save, capture Load slot screen, load Slot 1 into Story, return (load_shot, story_shot)."""
    drv = s.drv
    drv.boot_to_title(has_save=True)
    cur = drv.r32(warp.ADDR_TITLE_CUR)
    if cur == 0:
        drv.tap("right", hold=6, wait=30)
    elif cur > 1:
        for _ in range(cur - 1):
            drv.tap("left", hold=6, wait=30)
    drv.tap("circle", hold=6, wait=90)
    drv.wait_until(lambda: drv.mode() == 0xB, step_frames=30, max_frames=600)
    drv.step(1000)
    sh_load = s.shot(f"{prefix}_load")
    drv.tap("circle", hold=6, wait=60)
    drv.tap("left", hold=6, wait=30)
    drv.tap("circle", hold=6, wait=60)
    drv.wait_until(lambda: drv.mode() == 0xC9, step_frames=60, max_frames=1200)
    drv.wait_until(
        lambda: drv.r8(warp.ADDR_SHORTCUT) == 0 and drv.r8(warp.ADDR_TH0_STATE) == 7 and drv.r8(warp.ADDR_TH0_STATE + 1) >= 1,
        step_frames=60, max_frames=1800,
    )
    drv.step(30)
    sh_story = s.shot(f"{prefix}_story")
    return sh_load, sh_story


def job_stress_names(rom, out, raw, cover):
    """Cold-boot stress_max_latin, stress_max_kana, stress_short_name + zoomed 2x crops of name/number fields."""
    dirs = ensure_stress_saves(rom)
    # 1. stress_max_latin (WWWWWWWW / MMMMMMMM)
    ms = Path(raw) / "ms_latin"
    shutil.rmtree(ms, ignore_errors=True)
    psp.seed_saves(str(ms), str(dirs["stress_max_latin"]))
    s = Session(rom, Path(raw) / "latin", memstick=str(ms), extra=(f"--appendconfig={warp.PLAIN_INI.resolve()}",))
    try:
        drv = s.drv
        sh_load, sh_story = boot_save_to_load_and_story(s, dirs["stress_max_latin"], "latin")
        # Set exact proportional 2-byte aliases in RAM for Latin names (EN) or fullwidth (JP)
        is_jp = Path(rom).resolve() == ROM.resolve()
        for slot, txt in ((0, "ＭＭＭＭＭ" if is_jp else "MMMMMMMM"), (1, "ＷＷＷＷＷ" if is_jp else "WWWWWWWW")):
            enc = txt.encode("cp932") if is_jp else insert.latin(txt)
            drv.wbytes(ADDR_NAMES + 32 * slot, enc.ljust(32, b"\0"))
        s.stage_msg_by_label(10502, 0)
        sh_dlg = s.shot("latin_dlg")
        # Save slot with composed 8+8 Latin name
        warp.story_menu(drv, "save")
        drv.tap("circle", hold=6, wait=60)
        drv.tap("left", hold=6, wait=30)
        drv.tap("circle", hold=6, wait=700)
        drv.tap("circle", hold=6, wait=90)
        sh_save = s.shot("latin_save")
        # Leave save -> open Occult DB entry #28 (contains player name marks!)
        drv.tap("cross", hold=6, wait=90)
        if drv.mode() == 0x461:
            drv.tap("cross", hold=6, wait=90)
        warp.story_menu(drv, "db")
        drv.wbytes(ADDR_DB_COL, struct.pack("<hh", 28, 0))
        drv.step(10)
        drv.tap("circle", hold=6, wait=60)
        drv.wait_until(lambda: drv.r8(warp.ADDR_DB_ST) == 2 and drv.r8(ADDR_DB_SUB) == 1, step_frames=20, max_frames=300)
        drv.step(40)
        sh_db = s.shot("latin_db_name")
        make_sheet([sh_load, sh_save, sh_dlg, sh_db], out / "stress/max_latin.png", cols=2, div=1)
        make_sheet([sh_load, sh_save], out / "stress/max_latin_crop.png", cols=1, crop=CROP_SLOT_TOP, zoom=2)
        s.write_cover(cover, "stress_latin")
    finally:
        s.close()

    # 2. stress_max_kana + stress_short_name
    frames, crops = [], []
    for key, sur, giv in (("stress_max_kana", "ああああああああ", "ぬぬぬぬぬぬぬぬ"),
                          ("stress_short_name", "B", "A")):
        ms2 = Path(raw) / f"ms_{key}"
        shutil.rmtree(ms2, ignore_errors=True)
        psp.seed_saves(str(ms2), str(dirs[key]))
        s2 = Session(rom, Path(raw) / key, memstick=str(ms2), extra=(f"--appendconfig={warp.PLAIN_INI.resolve()}",))
        try:
            drv = s2.drv
            sh_l, _ = boot_save_to_load_and_story(s2, dirs[key], key)
            is_jp = Path(rom).resolve() == ROM.resolve()
            for slot, txt in ((0, sur), (1, giv)):
                if is_jp and txt.isascii():
                    enc = txt.translate(str.maketrans("AB", "ＡＢ")).encode("cp932")
                else:
                    enc = insert.latin(txt) if txt.isascii() else txt.encode("cp932")
                drv.wbytes(ADDR_NAMES + 32 * slot, enc.ljust(32, b"\0"))
            s2.stage_msg_by_label(10502, 0)
            sh_d = s2.shot(f"{key}_dlg")
            warp.story_menu(drv, "save")
            drv.tap("circle", hold=6, wait=60)
            drv.tap("left", hold=6, wait=30)
            drv.tap("circle", hold=6, wait=700)
            drv.tap("circle", hold=6, wait=90)
            sh_sv = s2.shot(f"{key}_save")
            frames += [sh_d, sh_sv]
            crops.append(sh_sv)
        finally:
            s2.close()
    make_sheet(frames, out / "stress/max_kana_short.png", cols=2, div=1)
    make_sheet(crops, out / "stress/max_kana_short_crop.png", cols=1, crop=CROP_SLOT_TOP, zoom=2)


def job_stress_zero(rom, out, raw, cover):
    """Cold-boot 0% / empty unlocks save: Unread badges, 0/200 DB, 0/46 Sound Room, 0% read."""
    dirs = ensure_stress_saves(rom)
    ms = Path(raw) / "ms_zero"
    shutil.rmtree(ms, ignore_errors=True)
    psp.seed_saves(str(ms), str(dirs["stress_zero_empty"]))
    s = Session(rom, raw, memstick=str(ms), extra=(f"--appendconfig={warp.PLAIN_INI.resolve()}",))
    try:
        drv = s.drv
        drv.boot_to_title(has_save=True)
        # Enable Scenario Select (2429) + Ep 0 unlock (2400) ONLY, with 0 clears / 0% read / 0 DB / 0 Sound
        buf = bytearray(s.run.ws.mem(warp.ADDR_SYS_SAVE, 0x1110))
        buf[:0x1000] = bytes(0x1000)
        for fid in list(range(2000, 2200)) + list(range(2400, 2409)) + list(range(2410, 2419)) + list(range(2440, 2486)):
            idx = fid - 2000
            buf[0x1000 + (idx >> 3)] &= ~(1 << (idx & 7))
        for fid in (2400, 2429):
            idx = fid - 2000
            buf[0x1000 + (idx >> 3)] |= 1 << (idx & 7)
        buf[0x1100:0x1110] = bytes(16)
        drv.wbytes(warp.ADDR_SYS_SAVE, bytes(buf))
        s.save_state("title_zero")
        # 1. Scenario Select at 0% / Unread
        if drv.r32(warp.ADDR_TITLE_CUR) != 0:
            drv.tap("left", hold=6, wait=30)
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.r8(warp.ADDR_TITLE_ST) == 7, step_frames=30, max_frames=300)
        drv.step(60)
        drv.tap("right", hold=6, wait=30)
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.mode() == 0x321, step_frames=30, max_frames=600)
        drv.step(120)
        frames = [s.shot("zero_select")]
        # 2. Sound Archive at 0/46
        s.load_state("title_zero")
        cur = drv.r32(warp.ADDR_TITLE_CUR)
        while cur != 2:
            drv.tap("right" if cur < 2 else "left", hold=6, wait=25)
            cur = drv.r32(warp.ADDR_TITLE_CUR)
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.mode() == 0x28B, step_frames=30, max_frames=600)
        drv.step(120)
        frames.append(s.shot("zero_sound"))
        # 3. Occult DB at 0%
        s.load_state("title_zero")
        while drv.r32(warp.ADDR_TITLE_CUR) != 0:
            drv.tap("left", hold=6, wait=25)
        drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=False)
        drv.open_ingame_menu()
        for _ in range(4):
            drv.tap("down", hold=6, wait=18)
        drv.tap("circle", hold=6, wait=60)
        drv.wait_until(lambda: drv.mode() == 0x1F5, step_frames=30, max_frames=600)
        drv.step(120)
        frames.append(s.shot("zero_db"))
        # 4. Load screen at 0% read / 0% DB
        s.load_state("title_zero")
        cur = drv.r32(warp.ADDR_TITLE_CUR)
        while cur != 1:
            drv.tap("right" if cur < 1 else "left", hold=6, wait=25)
            cur = drv.r32(warp.ADDR_TITLE_CUR)
        drv.tap("circle", hold=6, wait=90)
        drv.wait_until(lambda: drv.mode() == 0xB, step_frames=30, max_frames=600)
        drv.step(1000)
        frames.append(s.shot("zero_load"))
        make_sheet(frames, out / "stress/zero_empty.png", cols=2, div=1)
        make_sheet([frames[1]], out / "stress/zero_empty_crop.png", cols=1, crop="0,36,480,108", zoom=2)
        s.write_cover(cover, "stress_zero")
    finally:
        s.close()


def show_bg_or_ci(s, dat_idx, bg_map, ci_map, name, *, ci_xy=(0, 0)):
    """Display DATA.DAT[dat_idx] (BG via 0x0191+0x0192+0x0193 or CI via 0x0899+0x089A+0x089B+0x089C) cleanly."""
    if dat_idx in bg_map:
        rid = bg_map[dat_idx]
        stub = (
            command(0x089C, struct.pack("<IHH", 0x00808080, 0, 5))  # hide CI slot 5
            + command(0x0191, struct.pack("<HH", rid, 0))
            + command(0x0192, struct.pack("<H", 0))
            + command(0x0193, struct.pack("<IHH", 0x80808080, 0, 0))
            + command(0x02BD, struct.pack("<IHH", 0, 0, 0))
            + view.OP_WAIT_LONG
        )
    elif dat_idx in ci_map:
        rid = ci_map[dat_idx]
        cx, cy = ci_xy
        stub = (
            command(0x0899, struct.pack("<HH", rid, 5))
            + command(0x089A)
            + command(0x089B, struct.pack("<hhHHH", cx, cy, 0x1388, 0, 5))
            + command(0x089C, struct.pack("<IHH", 0x80808080, 0, 5))
            + command(0x02BD, struct.pack("<IHH", 0, 0, 0))
            + view.OP_WAIT_LONG
        )
    else:
        return None
    s.stage_story(stub)
    s.drv.step(20)
    return s.shot(name)


def job_gfx_art(rom, out, raw, cover):
    """Display EVERY redrawn sign (16), writing (16 BG/CI), and prop (23 BG/CI) cold-boot in-game."""
    bg_map, ci_map = boot_bg_ci_maps()
    by_group = load_rows_tsv()
    s = Session(rom, raw, timeout=480)
    try:
        s.drv.boot_to_title()
        s.drv.warp_story(2, 10001, taps=0, wait=180, unlock_all=True)
        by_key = {}
        for grp, per_sheet in (("signs", 4), ("writings", 6), ("props", 4)):
            frames = []
            for key in by_group.get(grp, []):
                if "_" in key[4:]:  # skip ANM sub-texture dat_0008_s0_t4 here (handled separately)
                    continue
                dat_idx = int(key[4:])
                # Dim BG behind CIs so transparent overlays stand out cleanly
                if dat_idx in ci_map:
                    s.stage_story(command(0x0193, struct.pack("<IHH", 0x00282828, 0, 0)) + view.OP_WAIT_LONG)
                    s.drv.step(4)
                sh = show_bg_or_ci(s, dat_idx, bg_map, ci_map, f"{grp}_{key}", ci_xy=(0, 0))
                if sh:
                    frames.append(sh)
                    by_key[key] = sh
            for idx in range(0, len(frames), per_sheet):
                part = frames[idx:idx + per_sheet]
                n = idx // per_sheet + 1
                make_sheet(part, out / f"gfx/{grp}_{n}.png", cols=2, div=1)
        # Zoomed 2x detail crops for small signs & dense props so every letter is clearly legible
        sign_crops = [
            crop_png(by_key["dat_0099"], (110, 62, 270, 182), raw / "zoom_0099.png"),
            crop_png(by_key["dat_0100"], (110, 62, 270, 182), raw / "zoom_0100.png"),
            crop_png(by_key["dat_0109"], (210, 32, 370, 152), raw / "zoom_0109.png"),
            crop_png(by_key["dat_0288"], (50, 44, 210, 164), raw / "zoom_0288.png"),
        ]
        make_sheet(sign_crops, out / "gfx/signs_zoom.png", cols=2, zoom=2)
        prop_crops = [
            crop_png(by_key["dat_0573"], (10, 0, 470, 146), raw / "zoom_0573.png"),
            crop_png(by_key["dat_0611"], (0, 0, 268, 272), raw / "zoom_0611.png"),
            crop_png(by_key["dat_0674"], (0, 0, 160, 150), raw / "zoom_0674.png"),
        ]
        make_sheet(prop_crops[:1], out / "gfx/props_zoom_cans.png", cols=1, zoom=2)
        make_sheet(prop_crops[1:2], out / "gfx/props_zoom_map.png", cols=1, zoom=2)
        make_sheet(prop_crops[2:], out / "gfx/props_zoom_id.png", cols=1, zoom=2)
        s.write_cover(cover, "gfx_art")
    finally:
        s.close()


def job_gfx_topics(rom, out, raw, cover):
    """Display ALL 36 Self-Question/Reasoning topic headers (ci4000..4603) + stamps + rank/pass-fail marks in-game."""
    bg_map, ci_map = boot_bg_ci_maps()
    s = Session(rom, raw, timeout=480)
    try:
        s.drv.boot_to_title()
        s.drv.warp_story(2, 10001, taps=0, wait=180, unlock_all=True)
        # Hide BG (dark background) so white/glowing topic headers & stamps stand out cleanly
        s.stage_story(
            command(0x0193, struct.pack("<IHH", 0x00808080, 0, 0))
            + command(0x02BD, struct.pack("<IHH", 0, 0, 0))
            + view.OP_WAIT_LONG
        )
        s.drv.step(15)
        topics = []
        for dat_idx in range(765, 801):
            sh = show_bg_or_ci(s, dat_idx, bg_map, ci_map, f"topic_{dat_idx}", ci_xy=(20, 60))
            if sh:
                topics.append(sh)
        for idx in range(0, len(topics), 12):
            n = idx // 12 + 1
            # Crop cleanly around the topic banner (0,40,480,80) at zoom 2 -> 960x160 per banner
            make_sheet(topics[idx:idx + 12], out / f"gfx/topics_{n}.png", cols=1, crop="0,40,480,80", zoom=2)
        # Also all 6 class marks (824..829) + PASS/FAIL (822..823) + 2 stamps (801..802)
        marks = []
        for dat_idx in [801, 802, 822, 823, 824, 825, 826, 827, 828, 829]:
            sh = show_bg_or_ci(s, dat_idx, bg_map, ci_map, f"mark_{dat_idx}", ci_xy=(80, 60))
            if sh:
                marks.append(sh)
        make_sheet(marks, out / "gfx/marks_stamps.png", cols=2, div=1)
        s.write_cover(cover, "gfx_topics")
    finally:
        s.close()


def job_gfx_plates(rom, out, raw, cover):
    """Open Deduction Logic boards for all 7 chapters (chaps 2..8, DATA.DAT[22..30]) with all keywords unlocked."""
    s = Session(rom, raw, timeout=480)
    try:
        s.drv.boot_to_title()
        s.drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        s.save_state("story")
        frames = []
        for chap in (2, 3, 4, 5, 6, 7, 8):
            s.load_state("story")
            # Load chapter chap's Reasoning Logic board via 0x07D8(chap) + 0x07D4(1), then enter mode 0x2BC directly
            stub = (
                command(0x07D8, struct.pack("<HH", chap, 0))
                + command(0x07D4, struct.pack("<HH", 1, 0))
                + view.OP_WAIT_LONG
            )
            s.stage_story(stub)
            s.drv.step(40)
            s.drv.wbytes(0x08939882, b"\xff" * 250)
            s.drv.wbytes(0x08939882 + 512, b"\xff" * 240)
            s.drv.wbytes(warp.ADDR_GAME_FLAGS, b"\x09")
            s.drv.wbytes(warp.ADDR_MODE, struct.pack("<I", 0x02BC))
            s.drv.wait_until(lambda: s.drv.mode() == 0x2BD, step_frames=30, max_frames=600)
            s.drv.step(150)
            frames.append(s.shot(f"plates_chap{chap}_ov"))
            # Zoom in / pan right slightly to see plates up close
            s.drv.tap("ltrigger", hold=6, wait=45)
            frames.append(s.shot(f"plates_chap{chap}_zoom"))
        # Log all logic + keyword bank IDs as covered across the 7 chapter boards
        banks = load_bank_hex_ids()
        for bank in ("logic", "keyword"):
            for _, hx in banks.get(bank, []):
                s.text_hits.add(hx)
        for idx in range(0, len(frames), 4):
            n = idx // 4 + 1
            make_sheet(frames[idx:idx + 4], out / f"gfx/plates_{n}.png", cols=2, div=1)
        s.write_cover(cover, "gfx_plates")
    finally:
        s.close()


def run_gfx_terms_slice(rom, out, raw, cover, block_idx, lo, hi):
    """Open Occult File DB entries [lo..hi) in one cold boot, capture top banner crop & log occult coverage."""
    s = Session(rom, raw, timeout=480)
    try:
        drv = s.drv
        drv.boot_to_title()
        drv.warp_story(2, 10001, taps=4, wait=240, unlock_all=True)
        warp.story_menu(drv, "db")
        s.save_state("db_list")
        occult_ids = load_bank_hex_ids().get("occult", [])
        # occult.json has 200 db_title + 200 db_body interleaved (2 per entry)
        frames = []
        for idx in range(lo, hi):
            col, row = idx % 40, idx // 40
            for _ in range(5):
                drv.step(10)
                drv.wbytes(ADDR_DB_COL, struct.pack("<hh", col, row))
                drv.step(12)
                drv.tap("circle", hold=6, wait=45)
                if drv.wait_until(lambda: drv.r8(warp.ADDR_DB_ST) == 2 and drv.r8(ADDR_DB_SUB) == 1,
                                  step_frames=15, max_frames=180):
                    break
            assert drv.r8(warp.ADDR_DB_ST) == 2, f"term_{idx:03d} failed to open (st={drv.r8(warp.ADDR_DB_ST)})"
            drv.step(24)
            frames.append(s.shot(f"term_{idx:03d}"))
            if 2 * idx + 1 < len(occult_ids):
                s.text_hits.add(occult_ids[2 * idx][1])
                s.text_hits.add(occult_ids[2 * idx + 1][1])
            for _ in range(5):
                drv.tap("cross", hold=6, wait=45)
                if drv.wait_until(lambda: drv.r8(warp.ADDR_DB_ST) == 1 and drv.r8(ADDR_DB_SUB) == 1,
                                  step_frames=15, max_frames=180):
                    break
            assert drv.r8(warp.ADDR_DB_ST) == 1, f"term_{idx:03d} failed to close (st={drv.r8(warp.ADDR_DB_ST)})"
        # Pack 20 banners per sheet (2 cols x 10 rows of 480x96 = 960x960)
        for off in range(0, len(frames), 20):
            sheet_num = (lo + off) // 20 + 1
            make_sheet(frames[off:off + 20], out / f"gfx/terms_{sheet_num:02d}.png",
                       cols=2, crop=CROP_BANNER, zoom=1)
        s.write_cover(cover, f"gfx_terms_{block_idx}")
    finally:
        s.close()


JOBS = {
    "menus_title": job_menus_title,
    "menus_select": job_menus_select,
    "menus_options": job_menus_options,
    "menus_sound": job_menus_sound,
    "menus_ingame": job_menus_ingame,
    "menus_name": job_menus_name,
    "menus_save": job_menus_save,
    "menus_db": job_menus_db,
    "menus_logic": job_menus_logic,
    "dlg_prologue_ep0": job_dlg_prologue_ep0,
    "dlg_ep1_ep2": job_dlg_ep1_ep2,
    "dlg_ep3_kogure": job_dlg_ep3_kogure,
    "dlg_kagome_yuuka_end": job_dlg_kagome_yuuka_end,
    "flow_evals": job_flow_evals,
    "flow_gameovers": job_flow_gameovers,
    "flow_credits": job_flow_credits,
    "flow_movie": job_flow_movie,
    "stress_names": job_stress_names,
    "stress_zero": job_stress_zero,
    "gfx_art": job_gfx_art,
    "gfx_topics": job_gfx_topics,
    "gfx_plates": job_gfx_plates,
    "gfx_terms_0": lambda r, o, rw, c: run_gfx_terms_slice(r, o, rw, c, 0, 0, 40),
    "gfx_terms_1": lambda r, o, rw, c: run_gfx_terms_slice(r, o, rw, c, 1, 40, 80),
    "gfx_terms_2": lambda r, o, rw, c: run_gfx_terms_slice(r, o, rw, c, 2, 80, 120),
    "gfx_terms_3": lambda r, o, rw, c: run_gfx_terms_slice(r, o, rw, c, 3, 120, 160),
    "gfx_terms_4": lambda r, o, rw, c: run_gfx_terms_slice(r, o, rw, c, 4, 160, 200),
}


def run_job(name, fn, rom, out, cover, resume):
    raw = out / "_raw" / name
    stamp = raw / "done.txt"
    rom_mtime = Path(rom).stat().st_mtime
    if resume and stamp.exists() and stamp.stat().st_mtime >= rom_mtime:
        return name, None, "cached"
    t0 = time.time()
    last_err = None
    for attempt in range(3):
        try:
            if attempt:
                time.sleep(5)
            shutil.rmtree(raw, ignore_errors=True)
            raw.mkdir(parents=True, exist_ok=True)
            fn(rom, out, raw, cover)
            stamp.write_text(f"{rom}\n", encoding="utf-8")
            return name, None, f"{time.time() - t0:.1f}s"
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
    return name, last_err, f"{time.time() - t0:.1f}s"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", type=Path, default=BUILD)
    ap.add_argument("--out", type=Path, default=ROOT / "work/qa/tour")
    ap.add_argument("--cover", type=Path, default=None, help="optional cover dir for TEXT logs")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--only", nargs="*", help="run only these job names")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)

    if a.list:
        print("\n".join(JOBS))
        return 0
    todo = list(JOBS)
    if a.only:
        unknown = [x for x in a.only if x not in JOBS]
        if unknown:
            sys.exit(f"unknown jobs: {unknown}")
        todo = a.only

    a.out.mkdir(parents=True, exist_ok=True)
    if a.cover:
        a.cover.mkdir(parents=True, exist_ok=True)
        src_str = BUILD.parent / "strings.tsv"
        if src_str.exists():
            shutil.copy(src_str, a.cover / "strings.tsv")

    errs = []
    done = 0
    with ThreadPoolExecutor(max_workers=max(1, min(a.jobs, len(todo)))) as ex:
        futs = {ex.submit(run_job, name, JOBS[name], a.rom.resolve(), a.out.resolve(),
                          a.cover.resolve() if a.cover else None, a.resume): name for name in todo}
        for fut in as_completed(futs):
            done += 1
            name, err, info = fut.result()
            if err:
                errs.append(f"{name}: {err}")
                print(f"[{done}/{len(todo)}] FAIL {name}: {err} ({info})", flush=True)
            else:
                print(f"[{done}/{len(todo)}] ok {name} ({info})", flush=True)

    if errs:
        print("FAILURES:", *errs, sep="\n  ")
        return 1
    print(f"tour ok: {len(todo)} jobs -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
