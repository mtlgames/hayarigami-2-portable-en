"""The gate of phase 7: insert, fit, check. Each step needs the ones before it; the first to fail stops it.

    python -X utf8 tools/fitted.py

translated: lint (every line clean, control codes kept, fits its box) and the reviews of the present text. tests:
tools/check.py. build: the English image. scope: no write outside the allowed places, every redraw in the image.
jp_scan: no reachable Japanese remains in BOOT.BIN, PARAM.SFO or the five text banks.
smoke: it boots to the title menu. screens: in the emulator, the widest cases are drawn at the assumed sizes and stay
inside. polish: docs/polish.md has no open line."""
import re
import subprocess
import sys

from paths import ROOT

STEPS = ("translated", "check", "build", "scope", "jp_scan", "smoke", "screens")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for step in STEPS:
        print(f"== {step}", flush=True)
        code = subprocess.run([sys.executable, "-X", "utf8", f"tools/{step}.py"], cwd=ROOT,
                              stdin=subprocess.DEVNULL).returncode
        if code:
            sys.exit(f"FAIL: tools/{step}.py ({code})")
    todo = re.findall(r"(?m)^- \[ \].*", (ROOT / "docs/polish.md").read_text(encoding="utf-8"))
    if todo:
        sys.exit(f"FAIL: {len(todo)} open lines in docs/polish.md")
    print("phase 7: ok")
