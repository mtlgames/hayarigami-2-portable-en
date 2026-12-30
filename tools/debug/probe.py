"""Continue a fresh marker scene, logging the glyph list beside each shot."""
import argparse
import struct
import time
from pathlib import Path

import warp
from warp import ROOT, psp
from story import command

BASE = 0x089D7FC0
OUT = ROOT / "work/marker"


def capture(drv, name):
    r = drv.run
    shot = Path(r.shot(name + ".png"))
    count = drv.r32(BASE+0x5ae30)
    data = r.ws.mem(BASE+0x57780, 28*500)
    glyphs = []
    for g in struct.iter_unpack("<iiiHHHHH6B", data):
        x, y, z, sx, sy, ch, *style = g
        if not ch:
            break
        if ch % 256 == 0x85:
            c = chr((ch >> 8)-32-int(ch >= 0x8085))
        else:
            c = ch.to_bytes(2, "little").decode("cp932", errors="replace")
        glyphs.append(f"{x}\t{y}\t{sx}\t{sy}\t{c}\t{style}")
    shot.with_suffix(".txt").write_text("\n".join(glyphs), encoding="utf8")
    print(name, hex(drv.mode()), hex(drv.r32(warp.ADDR_CUR_LABEL)), count, len(glyphs))


def route(drv, steps):
    for token in steps.split():
        if token.startswith("@"):
            capture(drv, token[1:])
        elif token == "flags":
            drv.wbytes(0x08939882, b"\xff"*250)
            drv.wbytes(0x08939882+512, b"\xff"*240)
            drv.wbytes(warp.ADDR_GAME_FLAGS, b"\x09")
        elif token.startswith("jump"):
            label = int(token[4:])
            stage(drv, command(0x65, struct.pack("<I", label)))
        elif token == "menu":
            drv.open_ingame_menu()
        elif token.startswith("+"):
            drv.step(int(token[1:]))
        else:
            key, _, n = token.partition("*")
            for _ in range(int(n or 1)):
                drv.tap(key)


def stage(drv, data):
    drv.wbytes(drv.r32(warp.ADDR_STORY_BASE)+0x100, command(4)+data)
    drv.wbytes(warp.ADDR_TH0_LOFF, struct.pack("<I", 0x100))
    drv.wbytes(warp.ADDR_CUR_PC, bytes(4))
    drv.wbytes(warp.ADDR_TH0_STATE, b"\x01\0\0\0")


def probe(scene, steps, dest):
    path = OUT / "scenes" / (scene + ".ppst")
    iso = ROOT / "build/marker.iso"
    if not path.exists() or path.stat().st_mtime < iso.stat().st_mtime:
        raise SystemExit(f"Run tools/debug/warp.py run {scene} --rom build/marker.iso "
                         "--out work/marker/scenes first")
    out = OUT / dest
    out.mkdir(exist_ok=True, parents=True)
    r = psp.Run(psp.find_emu(None), str(iso), str(out), state=str(path),
                extra=("--memread=break", "--memwrite=break"))
    try:
        print("PPSSPP PID", r.p.pid, flush=True)
        r.end = time.time()+90
        drv = warp.Driver(r)
        drv.step(3)
        route(drv, steps)
    finally:
        r.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene")
    p.add_argument("steps")
    p.add_argument("--out", default="probe")
    args = p.parse_args()
    probe(args.scene, args.steps, args.out)
