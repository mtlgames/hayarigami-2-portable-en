"""The gate of phase 8: emulator QA, visual-QA verdicts, inkbox alignment, box fit and text coverage.

    python -X utf8 tools/qa_phase8.py

Runs every Phase 8 check in sequence and exits non-zero on the first failure:
  smoke:     cold-boot built ISO to the title menu and verify menu highlight.
  screens:   widest text lines and stress names stay inside their real PSP frames.
  inkbox:    centred Yes/No dialogs and centred story titles pass inkbox.py balance checks.
  boxes:     all exported strings in build/text.tsv fit docs/boxes.tsv.
  textcover: every string ID in build/strings.tsv is shown in work/qa/cover or waived in docs/text_unshown.tsv.
  qa_gate:   all contact sheets in work/qa/manifest.tsv have current `ok` verdicts and 0 stale/unreviewed sheets."""
import subprocess
import sys

from paths import ROOT
from skill import SKILL

PY = [sys.executable, "-X", "utf8"]
STEPS = [
    ("smoke", [*PY, "tools/smoke.py"]),
    ("screens", [*PY, "tools/screens.py"]),
    ("inkbox", [*PY, "tools/check_inkbox.py"]),
    ("boxes", [*PY, f"{SKILL}/scripts/boxes.py", "build/text.tsv", "docs/boxes.tsv", "--root", "."]),
    ("textcover", [*PY, f"{SKILL}/scripts/textcover.py", "work/qa/cover", "build/strings.tsv", "--waive", "docs/text_unshown.tsv"]),
    ("qa_gate", [*PY, f"{SKILL}/scripts/qa_gate.py", "check", "work/qa/manifest.tsv", "work/qa/verdicts", "--polish", "docs/polish.md"]),
]

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for name, cmd in STEPS:
        print(f"== {name}", flush=True)
        code = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL).returncode
        if code:
            sys.exit(f"FAIL: {name} ({code})")
    print("phase 8: ok")
