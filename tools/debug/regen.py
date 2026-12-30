#!/usr/bin/env python3
"""Phase 2 check and state library: every scene from a cold boot, edited saves, and the string viewer.

    python -X utf8 tools/debug/regen.py [--rom "rom/Hayarigami 2 Portable.iso"] [--out work/states] [--jobs 4] [--resume]

1. Regenerates (or verifies with --resume) all 65 scene savestates + proof shots in tools/debug/scenes.tsv via
   tools/debug/warp.py.
2. Ensures a game-written plain base save exists in work/saves/base_plain (creates one from a cold boot if missing),
   edits three save test cases via tools/debug/save.py (Ep 2 unlock-all, Kagome custom name, Hitomi DB+Sound), and
   cold-boots each through Title -> Continue -> Slot 1 -> Yes to prove it loads live into Story mode at the target
   chapter and label.
3. Runs tools/debug/view.py on five messages spanning story.dat in one cold boot and checks every message rendered
   non-blank and logged `TEXT <hex offset>` for textcover.py.

Exit 0 only when every scene, save case, and string-viewer message passes."""
import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from paths import ROM  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
SCENES = Path(__file__).resolve().parent / "scenes.tsv"
SAVE_SCRIPT = Path(__file__).resolve().parent / "save.py"
VIEW_SCRIPT = Path(__file__).resolve().parent / "view.py"

SAVE_CASES = [
    ("case_ep2", ["--label", "30401", "--unlock-all"]),
    ("case_kagome", ["--label", "60301", "--unlock-all", "--name", "賀茂泉", "かごめ"]),
    ("case_hitomi", ["--label", "90001", "--db-count", "200", "--sound-count", "46"]),
]

# Five representative 0x0003 message offsets across Prologue, Ep 0, Ep 2, Kogure, and Hitomi
VIEW_IDS = ["0x00DE78", "0x010704", "0x1B3000", "0x366000", "0x460000"]


def ensure_saves(rom_path, saves_root):
    base = saves_root / "base_plain"
    if not (base / "ULJS00149PLAYDATA00" / "DATA.DAT").exists():
        print("creating plain base save from cold boot...", flush=True)
        subprocess.run(PY + [str(SAVE_SCRIPT), "--make-base", "--rom", str(rom_path), str(base)], check=True)
    case_dirs = []
    for name, flags in SAVE_CASES:
        dst = saves_root / name
        subprocess.run(PY + [str(SAVE_SCRIPT), str(base), str(dst), *flags], check=True)
        case_dirs.append(dst)
    return case_dirs


def run_viewer(rom_path, view_out):
    p = subprocess.run(
        PY + [str(VIEW_SCRIPT), *VIEW_IDS, "--rom", str(rom_path), "--out", str(view_out), "--block", "40", "--jobs", "1"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out_txt = (p.stdout + p.stderr).strip()
    if p.returncode != 0:
        return "viewer", f"view.py exit {p.returncode}: {out_txt}", ""
    logs = list(Path(view_out).rglob("log.txt"))
    text_hits = [ln for lg in logs for ln in lg.read_text(encoding="utf-8").splitlines() if ln.startswith("TEXT ")]
    blanks = [ln for lg in logs for ln in lg.read_text(encoding="utf-8").splitlines() if ln.startswith(("BLANK ", "MISS "))]
    if blanks or len(text_hits) < len(VIEW_IDS):
        return "viewer", f"view.py incomplete (hits={len(text_hits)} blanks={blanks})", out_txt
    return "viewer", None, f"{len(VIEW_IDS)} msgs ({len(text_hits)} pages)"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default=str(ROM))
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "states")
    ap.add_argument("--saves", type=Path, default=ROOT / "work" / "saves")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--resume", action="store_true", help="keep up-to-date, non-blank scene states")
    ap.add_argument("--no-scenes", action="store_true", help="skip scenes and run only save cases + viewer")
    a = ap.parse_args(argv)

    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    if not a.no_scenes:
        rc = warp.main(
            ["regen", str(SCENES), "--rom", a.rom, "--out", str(out), "--jobs", str(a.jobs)]
            + (["--resume"] if a.resume else [])
        )
        if rc != 0:
            sys.exit("regen: scene warps failed")

    case_dirs = ensure_saves(a.rom, a.saves.resolve())
    view_out = out / "_view"
    errs = []
    # Run the 3 edited-save boot checks + 1 string-viewer cold boot side by side (up to --jobs)
    with ThreadPoolExecutor(max_workers=max(1, min(a.jobs, len(case_dirs) + 1))) as ex:
        futs = {ex.submit(warp.run_one_save_case, a.rom, str(out), str(d)): d.name for d in case_dirs}
        futs[ex.submit(run_viewer, a.rom, view_out)] = "viewer"
        for fut in as_completed(futs):
            name, err, info = fut.result()
            if err:
                errs.append(err)
                print(f"FAIL {name}: {err}", flush=True)
            else:
                print(f"ok {name}: {info}", flush=True)

    if errs:
        for e in errs:
            print("MISS", e)
        return 1
    print(f"regen ok: scenes + {len(case_dirs)} save cases + {len(VIEW_IDS)} viewer messages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
