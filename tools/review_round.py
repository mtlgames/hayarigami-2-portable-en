"""After fixes: tick docs/polish.md, read the changed text again (story and menus) and show what is open.

    python -X utf8 tools/review_round.py"""
import subprocess
import sys

import story_review
import text_review
from paths import ROOT

STEPS = (["polish.py", "tick"], ["batches.py", "chapters"], ["story_review.py", "--jobs", "4"],
         ["text_review.py", "--jobs", "4"])

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    failed = 0
    for script, *args in STEPS:
        if script == "story_review.py":  # its queue is what qa_gate.py init finds changed
            story_review.gate("init", story_review.MANIFEST, story_review.QA / "chapters", "--glob", "*.txt")
        p = subprocess.run([sys.executable, "-X", "utf8", f"tools/{script}", *args], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        lines = [x for x in (p.stdout + p.stderr).splitlines() if "(ok)" not in x and "is current" not in x]
        print(f"== {script}: {p.returncode}", *lines[-15:], sep="\n", flush=True)
        failed |= p.returncode
    rows = [r[1:] for r in story_review.open_rows()]
    rows += [r for p in sorted(text_review.REPORTS.glob("*.md")) for r in story_review.findings(p) if r[0] != "Minor"]
    for r in rows:
        print(*r[:3], sep="\t")
    print(f"{len(rows)} open Critical/Important")
    sys.exit(1 if failed else 0)
