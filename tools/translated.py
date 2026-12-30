"""The gate of phase 6: is everything translated, drawn and reviewed? Its parts run side by side; exit 1 when any fails.

    python -X utf8 tools/translated.py

lint: every line has English that passes the text checks and fits its box. pictures: each texture of gfx/rows.tsv is
redrawn or kept for a reason (gfx/keep.tsv), and can be stored. movie: the opening with English captions is built
(`tools/movies.py build`). story: every chapter, as script/ has it now, has a verdict ok or fixed of the story pass. texts:
the reviewer's reports on all other text are about the present text and hold no Critical or Important row.
(After hayarigami-portable-jpn-psp-caravan-en tools/translated.py.)"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from paths import ROOT
from skill import SKILL

PY = [sys.executable, "-X", "utf8"]
GATE = [*PY, f"{SKILL}/scripts/qa_gate.py"]
STORY = "work/qa/story"
JOBS = {
    "lint": [[*PY, "tools/batches.py", "lint"]],
    "pictures": [[*PY, "tools/gfx.py", "survey"], [*PY, "tools/gfx.py", "check"]],
    "movie": [[*PY, "tools/movies.py", "check"]],
    "story": [[*PY, "tools/batches.py", "chapters"],
              [*GATE, "init", f"{STORY}/manifest.tsv", f"{STORY}/chapters", "--glob", "*.txt"],
              [*GATE, "check", f"{STORY}/manifest.tsv", f"{STORY}/verdicts"]],
    "texts": [[*PY, "tools/text_review.py", "--check"]],
}


def run(job):
    said = []
    for command in JOBS[job]:
        p = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
        said += (p.stdout + p.stderr).strip().splitlines()[-12:]
        if p.returncode:
            return job, False, said
    return job, True, said[-2:]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    good = True
    with ThreadPoolExecutor(len(JOBS)) as pool:
        for job, passed, said in pool.map(run, JOBS):
            print(f"== {job}: {'ok' if passed else 'FAIL'}", *said, sep="\n   ", flush=True)
            good &= passed
    sys.exit(not good)
