#!/usr/bin/env python3
"""PSP string viewer for Hayarigami 2 Portable: draw any story.dat message in the game's own box.

    python -X utf8 tools/debug/view.py 0x00D5E4 0x00F370 [--rom ISO] [--out work/qa/view]
    python -X utf8 tools/debug/view.py --from 0x010000 --to 0x012000 [--rom ISO] [--out work/qa/view]
    python -X utf8 tools/debug/view.py --sample 12 [--rom ISO] [--out work/qa/view]

Each string ID is the hex file offset of a 0x0003 message command in NISPACK/story.dat (any offset
inside a message maps to its 0x0003 start). One cold boot per --block messages: after reaching a
clean story box (ep0_10001), each message is staged into story_base+0x100 (the 16 KB label-table
region unused during playback) with a trailing 0x0002 stop op, paged through at state==7
(wait-for-button), shot to vNNNN.png, and logged as `TEXT <hex offset>` in log.txt (for textcover.py)
plus ids.tsv."""
import argparse
import bisect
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
import iso9660  # noqa: E402
import psp  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp  # noqa: E402

ADDR_STORY_BASE = 0x0893A550   # u32 RAM pointer to NISPACK/story.dat
ADDR_TH0_STATE = 0x0893A554    # u8 thread 0 state (0=stop, 1=run, 7=message, 12=choice)
ADDR_TH0_SUB = 0x0893A555      # u8 thread 0 substate (in state 7: 0=typing, 1=page complete & waiting for circle)
ADDR_TH0_LABEL = 0x0893A55C    # u32 thread 0 label_id
ADDR_TH0_LOFF = 0x0893A560     # u32 thread 0 label_file_offset
ADDR_TH0_PC = 0x0893A568       # u32 thread 0 relative PC offset
STAGE_OFF = 0x100              # inside story.dat's 16 KB label table (0x08..0x4248), unused during playback
STAGE_MAX = 0x4000             # 16 KB staging capacity (largest message is 5,016 B)

OP_WAIT_PAGE = b"\xFF\x06\xCC\x00\x01\x03\x00\x00"  # [p] wait+new page
OP_MSG_END = b"\xFF\x04\x04\x00"                    # 0x0004 end message
OP_WAIT_LONG = b"\xFF\x06\xC9\x00\xFF\x7F\x00\x00"  # 0x00C9 wait 32767 frames (keeps thread 0 alive in story mode)


def read_story_from_iso(iso_path):
    """Extract NISPACK/story.dat bytes directly from a PSP ISO (works on rom/ and build/)."""
    with open(iso_path, "rb") as f:
        entries = {p.lstrip("/"): (lba, sz) for p, lba, sz, _ in iso9660.listing(f)}
        boot_lba, boot_sz = entries["PSP_GAME/SYSDIR/BOOT.BIN"]
        f.seek(boot_lba * 2048)
        boot = f.read(boot_sz)
        nis_off, nis_sz = struct.unpack_from("<II", boot, 0x76A20 + 1537 * 8)
        dat_lba, _ = entries["PSP_GAME/USRDIR/DATA.DAT"]
        f.seek(dat_lba * 2048 + nis_off)
        nis = f.read(nis_sz)
    cnt = struct.unpack_from("<I", nis, 12)[0]
    for i in range(cnt):
        rec = nis[16 + i * 44 : 16 + (i + 1) * 44]
        name = rec[:32].split(b"\0")[0].decode("ascii")
        if name == "story.dat":
            off, sz, _ = struct.unpack_from("<III", rec, 32)
            return nis[off : off + sz]
    raise RuntimeError("story.dat not found in NISPACK")


def index_messages(st):
    """Return list of (msg_off, end_off, label_id, has_choice) for every 0x0003 message in story.dat."""
    code_start, lcnt = struct.unpack_from("<II", st, 0)
    lab_by_off = sorted((struct.unpack_from("<II", st, 8 + i * 8)[1], struct.unpack_from("<II", st, 8 + i * 8)[0])
                        for i in range(lcnt))
    lab_offs = [x[0] for x in lab_by_off]

    def label_for(off):
        i = bisect.bisect_right(lab_offs, off) - 1
        return lab_by_off[i][1] if i >= 0 else 1

    msgs = []
    p = code_start
    cur = None
    has_choice = False
    while p < len(st):
        if st[p] == 0xFF:
            ln = st[p + 1]
            op = struct.unpack_from("<H", st, p + 2)[0]
            step = (ln + 3) & ~3
            if op == 0x0003:
                if cur is not None:
                    msgs.append((cur, p, label_for(cur), has_choice))
                cur = p
                has_choice = False
            elif op == 0x0004 and cur is not None:
                msgs.append((cur, p, label_for(cur), has_choice))
                cur = None
            elif op == 0x0074 and cur is not None:
                has_choice = True
            p += step
        else:
            while p < len(st) and st[p] != 0xFF:
                p += 1
    if cur is not None:
        msgs.append((cur, len(st), label_for(cur), has_choice))
    return msgs


def stage_payload(st, msg_off, end_off, has_choice, close_prev=False):
    """Build a self-contained message slice ending with [p] (if needed) + 0x0004 + long 0x00C9 wait.

    Strips inline 0x00C9/0x00CA pauses and 0x00D8/0x02BD text/screen fades so title-card fade-outs
    never hide subsequent messages in the same block. Converts non-choice auto-clear 0x00CC(0003)
    into [p] (0x00CC 0103) so timed messages pause on screen for capture before clearing.
    Never emits 0x0002 (stop): setting thread 0 state=0 causes the story loop to exit back to Scenario Select."""
    src = st[msg_off:end_off]
    raw = bytearray(OP_MSG_END if close_prev else b"")
    has_wait = has_choice
    p = 0
    while p < len(src):
        if src[p] == 0xFF:
            ln = src[p + 1]
            op = struct.unpack_from("<H", src, p + 2)[0]
            step = (ln + 3) & ~3
            if op in (0x00C9, 0x00CA, 0x00D8, 0x02BD):
                p += step
                continue
            if op == 0x00CC and ln >= 6:
                if not has_choice and src[p + 4] == 0 and src[p + 5] == 3:
                    raw += OP_WAIT_PAGE
                    has_wait = True
                    p += step
                    continue
                if src[p + 4] == 1:
                    has_wait = True
            raw += src[p : p + step]
            p += step
        else:
            q = p
            while q < len(src) and src[q] != 0xFF:
                q += 1
            raw += src[p:q]
            p = q
    if not has_wait:
        raw += OP_WAIT_PAGE
    raw += OP_MSG_END + OP_WAIT_LONG
    assert len(raw) <= STAGE_MAX, f"message 0x{msg_off:X} exceeds stage buffer ({len(raw)} B)"
    return bytes(raw)


def run_block(rom_path, st, block, out_dir):
    """Show a block of messages in one cold boot, writing vNNNN.png, ids.tsv, and log.txt."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    emu = psp.find_emu(None)
    t0 = time.time()
    run = None
    for attempt in range(3):
        try:
            if attempt:
                time.sleep(5)
            run = psp.Run(emu, str(rom_path), str(out))
            break
        except Exception as e:
            if attempt == 2:
                return 0, 0, time.time() - t0, f"{type(e).__name__}: {e}"
    ids_rows = []
    log_lines = []
    shot_idx = 0
    shown_msgs = 0
    try:
        run.ws.s.settimeout(240)
        drv = warp.Driver(run)
        drv.boot_to_title()
        # Start on a clean story background (ep0_10001)
        drv.warp_story(2, 10001, taps=1, wait=180)
        story_base = drv.r32(ADDR_STORY_BASE)
        if story_base < 0x08800000:
            raise RuntimeError(f"invalid story_base 0x{story_base:08X}")

        for idx, (msg_off, end_off, label_id, has_choice) in enumerate(block):
            payload = stage_payload(st, msg_off, end_off, has_choice, close_prev=(idx == 0))
            done_pc = len(payload) - len(OP_WAIT_LONG)
            drv.wbytes(story_base + STAGE_OFF, payload)
            # Redirect thread 0 atomically while CPU is paused (zero substate bytes too so state 7 waits for typing)
            drv.wbytes(ADDR_TH0_LABEL, struct.pack("<I", label_id))
            drv.wbytes(ADDR_TH0_LOFF, struct.pack("<I", STAGE_OFF))
            drv.wbytes(ADDR_TH0_PC, struct.pack("<I", 0))
            drv.wbytes(ADDR_TH0_STATE, b"\x01\x00\x00\x00")

            page = 0
            msg_limit = drv.f + 1800
            while drv.f < msg_limit:
                drv.step(60)
                st0 = drv.r8(ADDR_TH0_STATE)
                sub0 = drv.r8(ADDR_TH0_SUB)
                pc0 = drv.r32(ADDR_TH0_PC)
                if pc0 >= done_pc or st0 == 0:
                    # Finished cleanly (past 0x0004 into OP_WAIT_LONG)
                    break
                if st0 == 7 and sub0 == 0:
                    # Still typing: tap circle to instant-finish the page, then re-check next loop
                    drv.tap("circle", hold=6, wait=20)
                    continue
                if (st0 == 7 and sub0 >= 1) or st0 in (8, 9, 10, 11):
                    # Page 100% typed (waiting for button) or choice menu active
                    page += 1
                    shot_idx += 1
                    fname = f"v{shot_idx:04d}.png"
                    png = run.shot(fname)
                    if psp.blank(png):
                        log_lines.append(f"BLANK {msg_off:06X}#{page}")
                    ident = f"{msg_off:06x}" + (f"#{page}" if page > 1 else "")
                    ids_rows.append(f"{fname}\t{ident}\tL{label_id}")
                    log_lines.append(f"TEXT {msg_off:06X}")
                    # Advance to next page / close message cleanly via 0x0004
                    drv.tap("circle", hold=6, wait=45)
                    continue
            if page > 0:
                shown_msgs += 1
            else:
                log_lines.append(f"MISS {msg_off:06X}")

        (out / "ids.tsv").write_text("\n".join(ids_rows) + ("\n" if ids_rows else ""), encoding="utf-8")
        (out / "log.txt").write_text("\n".join(log_lines) + ("\n" if log_lines else ""), encoding="utf-8")
        return shown_msgs, shot_idx, time.time() - t0, None
    except Exception as e:
        return shown_msgs, shot_idx, time.time() - t0, f"{type(e).__name__}: {e}"
    finally:
        run.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", help="hex offsets in story.dat (e.g. 0x00D5E4 or D5E4)")
    ap.add_argument("--from", dest="lo", type=lambda s: int(s, 0), help="start offset (inclusive)")
    ap.add_argument("--to", dest="hi", type=lambda s: int(s, 0), help="end offset (exclusive)")
    ap.add_argument("--sample", type=int, help="pick N evenly spaced messages across story.dat")
    ap.add_argument("--rom", default=str(ROM))
    ap.add_argument("--out", default=str(ROOT / "work/qa/view"))
    ap.add_argument("--block", type=int, default=40, help="messages per emulator run")
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args(argv)

    st = read_story_from_iso(a.rom)
    all_msgs = index_messages(st)
    offs = [m[0] for m in all_msgs]

    selected = []
    if a.ids:
        for s in a.ids:
            v = int(s, 16) if not s.lower().startswith("0x") else int(s, 16)
            i = bisect.bisect_right(offs, v) - 1
            if i < 0:
                sys.exit(f"{s}: before first 0x0003 message (0x{offs[0]:X})")
            selected.append(all_msgs[i])
    if a.lo is not None or a.hi is not None:
        lo = a.lo or 0
        hi = a.hi or len(st)
        selected.extend(m for m in all_msgs if lo <= m[0] < hi)
    if a.sample:
        # Pick N evenly spaced non-choice messages across story.dat (starting after prologue intro)
        step = max(1, len(all_msgs) // a.sample)
        selected.extend(all_msgs[i] for i in range(10, len(all_msgs), step)[: a.sample])
    if not selected:
        ap.error("pass message hex IDs, --from/--to, or --sample N")

    # Deduplicate preserving order
    seen = set()
    todo = []
    for m in selected:
        if m[0] not in seen:
            seen.add(m[0])
            todo.append(m)

    blocks = [todo[i : i + a.block] for i in range(0, len(todo), a.block)]
    out_root = Path(a.out)
    out_root.mkdir(parents=True, exist_ok=True)
    total_shown = 0
    total_shots = 0
    errs = []
    with ThreadPoolExecutor(max_workers=max(1, min(a.jobs, len(blocks)))) as ex:
        futs = {
            ex.submit(run_block, a.rom, st, blk, out_root / f"blk_{idx:03d}_{blk[0][0]:06x}"): idx
            for idx, blk in enumerate(blocks)
        }
        for fut in as_completed(futs):
            idx = futs[fut]
            shown, shots, dt, err = fut.result()
            total_shown += shown
            total_shots += shots
            if err:
                errs.append(f"blk_{idx:03d}: {err}")
                print(f"[blk {idx+1}/{len(blocks)}] FAIL {err} ({dt:.1f}s)", flush=True)
            else:
                print(f"[blk {idx+1}/{len(blocks)}] ok {shown}/{len(blocks[idx])} msgs ({shots} shots) in {dt:.1f}s", flush=True)

    print(f"viewer: {total_shown}/{len(todo)} messages ({total_shots} shots) -> {out_root}")
    if errs or total_shown < len(todo):
        for e in errs:
            print("ERR", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
