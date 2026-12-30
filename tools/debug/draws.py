"""Which code draws each string of a screen: break at the menu queue from a warp state.

    python -X utf8 tools/debug/draws.py STATE.ppst [..] [--rom ISO] [--keys down,circle]

Prints the chain of return addresses, x, y, the record's size and style bytes and the text, once per caller and
text. --keys presses the buttons (one after another) before it breaks. After the caravan version's tool."""
import argparse
import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(ROOT / "tools"))
import warp  # noqa: E402
from warp import psp  # noqa: E402

QUEUE = 0x0883EAD0


def probe(state, rom, keys):
    out = ROOT / "work/qa/draws" / state.stem
    out.mkdir(parents=True, exist_ok=True)
    run = psp.Run(psp.find_emu(None), str(rom), str(out), state=str(state))
    try:
        drv = warp.Driver(run)
        drv.step(3)
        for key in keys:  # "up*4", "+150" (wait), "flags" (every logic keyword found), else a button
            if key == "flags":
                drv.wbytes(0x08939882, b"\xff" * 250)
                drv.wbytes(warp.ADDR_GAME_FLAGS, b"\x09")
            elif key.startswith("+"):
                drv.step(int(key[1:]))
            else:
                name, _, times = key.partition("*")
                for _ in range(int(times or 1)):
                    drv.tap(name)
        run.shot("shot.png")
        run.ws.s.settimeout(10)
        call = run.ws.call
        call("cpu.breakpoint.add", address=QUEUE)
        seen = set()
        for _ in range(150):
            run.ws._send(1, b'{"event": "cpu.resume"}')  # no reply but the next stop
            try:
                run.ws.wait("cpu.stepping")
            except TimeoutError:
                break

            def read(address, size):
                return base64.b64decode(call("memory.read", address=address, size=size)["base64"])

            regs = {label: value for category in call("cpu.getAllRegs")["categories"]
                    for label, value in zip(category["registerNames"], category["uintValues"])}
            chain = [regs["ra"]]  # then every return address on the stack: a word right after a jal
            stack = read(regs["sp"], 0x180)
            for i in range(0, len(stack), 4):
                value = int.from_bytes(stack[i:i+4], "little")
                if 0x08804000 < value < 0x0887A000 and not value & 3:
                    if int.from_bytes(read(value - 8, 4), "little") >> 26 == 3:
                        chain.append(value)
            try:
                raw = read(regs["a0"], 64).split(b"\0")[0]
                record = read(regs["a1"], 0x18)
            except RuntimeError:  # a call that does not pass a string
                continue
            x, y = (int.from_bytes(record[i:i+4], "little", signed=True) for i in (0, 4))
            key = (tuple(chain[:4]), raw, x, y)
            if key not in seen:
                seen.add(key)
                print("<-".join(f"{c:x}" for c in chain[:4]), x, y, record[0x10:0x18].hex(),
                      repr(raw.decode("cp932", "replace")))
    finally:
        run.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("states", nargs="+", type=Path)
    ap.add_argument("--rom", type=Path, default=ROOT / "build/hayarigami2_portable_en.iso")
    ap.add_argument("--keys", default="")
    a = ap.parse_args()
    for state in a.states:
        print("==", state.stem, flush=True)
        probe(state.resolve(), a.rom.resolve(), [k for k in a.keys.split(",") if k])
