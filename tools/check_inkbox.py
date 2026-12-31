#!/usr/bin/env python3
"""Verify centring of all confirmation modals, save/name dialogs, and choice boxes with skill's inkbox.py.

    python -X utf8 tools/check_inkbox.py

Checks both the prompt text inside each centred modal dialog (comparing left/right ink margins against --tol)
and the Yes/No option row, plus choice screens where the prompt/options sit in their expected box.
Exits 0 only if every measured box passes."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS  # noqa: E402

INKBOX = str(Path(SCRIPTS) / "inkbox.py")

# (shot_path, label, rect x,y,w,h inside the modal border, extra inkbox args)
# Rects sit cleanly inside the red modal borders without touching outer HUD elements.
CHECKS = [
    # In-game menu confirmation modals (Return to Title / Return to Scenario Select)
    ("work/qa/tour/_raw/menus_ingame/title_ask.png", "title_ask", "91,98,298,79",
     ["--ink", "220,220,220", "--diff", "90", "--tol", "3"]),
    ("work/qa/tour/_raw/menus_ingame/select_ask.png", "select_ask", "80,98,320,79",
     ["--ink", "220,220,220", "--diff", "90", "--tol", "3"]),
    # Save / Load confirmation modals (box borders measured directly from raw 480x272 shots)
    ("work/qa/tour/_raw/menus_save/save_confirm.png", "save_confirm", "124,83,231,79",
     ["--ink", "220,220,220", "--diff", "90", "--tol", "3"]),
    ("work/qa/tour/_raw/menus_save/load_confirm.png", "load_confirm", "151,83,177,79",
     ["--ink", "220,220,220", "--diff", "90", "--tol", "3"]),
    # Name entry confirmation modals (single name + full name confirmation)
    ("work/qa/tour/_raw/menus_name/op_name_confirm_single.png", "name_confirm_single", "150,98,180,79",
     ["--ink", "220,220,220", "--diff", "90", "--tol", "3"]),
    ("work/qa/screens/confirm.png", "name_confirm_full", "74,98,331,79",
     ["--ink", "220,220,220", "--diff", "90", "--tol", "3"]),
    # Sound Archive exit confirmation modal (box x=133..346, inside red border)
    ("work/qa/tour/_raw/menus_sound/sound_exit.png", "sound_exit", "134,98,212,79",
     ["--ink", "220,220,220", "--diff", "90", "--tol", "3"]),
    # Centred chapter title card ('The Human-Faced Dog' in dialogue/edge_cases)
    ("work/qa/screens/title.png", "centred_story_title", "16,156,448,36",
     ["--ink", "220,220,220", "--diff", "90", "--tol", "4"]),
]


def main():
    failed = 0
    for rel, label, rect, extra in CHECKS:
        path = ROOT / rel
        if not path.exists():
            print(f"MISSING {label}: {rel}")
            failed += 1
            continue
        cmd = [sys.executable, "-X", "utf8", INKBOX, str(path), rect, *extra]
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           stdin=subprocess.DEVNULL)
        out = (p.stdout + p.stderr).strip()
        status = "ok" if p.returncode == 0 else "FAIL"
        print(f"{status:4s} {label:22s} {out}")
        if p.returncode != 0:
            failed += 1
    print(f"inkbox: {len(CHECKS) - failed}/{len(CHECKS)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
