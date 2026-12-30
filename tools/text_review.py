"""Reviewer pass over the text that is in no chapter (menus, titles, keywords, logic boards, articles) by the review agent.

    python -X utf8 tools/text_review.py [PART ..] [--jobs 6]    split `batches.py pairs --rest` into parts, review those
                                                                without a report on their present text
    python -X utf8 tools/text_review.py --fixes OUT.tsv         the corrected English of every Critical/Important
    python -X utf8 tools/text_review.py --check                 exit 1 while a part lacks a current report or has such a row

Reports: work/review/reports/PART.md, the hash of the text they are about in PART.sha1. After fixes run it again: a part
goes out with its earlier reports (beforeN/) and docs/text-rulings.md, the findings we turned down and why.
"""
import argparse
import hashlib
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import story_review
from skill import SKILL
from story_review import PY, ROOT

WORK = ROOT / "work/review"
REPORTS = WORK / "reports"
KINDS = ("boot", "chapter", "keyword", "logic", "occult", "sfo")
SIZE = 90_000                   # characters a part


def parts():
    """{part: text}: whole entries, small files together."""
    pairs = WORK / "rest.txt"
    p = subprocess.run([*PY, "tools/batches.py", "pairs", "--rest", "--out", str(pairs)], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8")
    if p.returncode:
        raise SystemExit(p.stdout + p.stderr)
    out, kind, number = {}, "", 0
    for block in re.split(r"(?m)^(?=## |>> )", pairs.read_text(encoding="utf-8")):
        if block.startswith("## "):
            kind, number = re.match(r"## (\w+)", block)[1], 0
            continue
        if kind not in KINDS or not block.strip():
            continue
        group = kind if kind in ("logic", "occult") else "menus"
        name = f"{group}_{number}"
        if len(out.get(name, "")) + len(block) > SIZE:
            number += 1
            name = f"{group}_{number}"
        out[name] = out.get(name, "") + block
    return out


def digest(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def current(name, text):
    stamp = REPORTS / f"{name}.sha1"
    return (REPORTS / f"{name}.md").exists() and stamp.exists() and stamp.read_text().strip() == digest(text)


def prompt(name, text):
    def read(path):
        return (ROOT / path).read_text(encoding="utf-8")
    old = sorted(REPORTS.glob(f"before*/{name}.md"))
    again = ["# This part was reviewed before and corrected\nThe pairs above are the corrected text. Check that each Critical "
             "and Important row below is solved (the wording may differ from the proposal) and that the corrections read "
             "well. Beyond that, list as Critical or Important only what you are sure a bilingual editor would call an "
             "error; matters of taste are Minor.\n\n" + read("docs/text-rulings.md")] if old else []
    return "\n\n".join([
        read("docs/reviewer-brief.md"),
        "Everything you need is in this prompt: run no commands and open no files. This part holds no story: menus, save "
        "messages, chapter titles, keywords, logic-board labels or database articles. The game wraps lines itself, so do "
        "not report line breaks. Logic-board labels have room for 45 bytes.",
        "# docs/synopsis.md\n" + read("docs/synopsis.md"), "# glossary.md\n" + read("glossary.md"),
        f"# Pairs, part {name}\n{text}\n## END",
        *again, *(f"## Report {i}\n" + p.read_text(encoding="utf-8") for i, p in enumerate(old, 1)),
        "Now write the report in the format of the brief, starting with `## Report`, without code fences."])


def review(name, text, agent):
    start, out = time.time(), REPORTS / f"{name}.md"
    if current(name, text):
        return f"{name}: report is current"
    if out.exists():
        n = 1 + len(list(REPORTS.glob(f"before*/{name}.md")))
        (REPORTS / f"before{n}").mkdir(exist_ok=True)
        out.replace(REPORTS / f"before{n}" / out.name)
    p = subprocess.run([*PY, str(Path(SKILL) / "scripts/review_agent.py"), agent, "--out", str(out), "--timeout", "1800"],
                       cwd=ROOT, input=prompt(name, text), text=True, encoding="utf-8", capture_output=True)
    if not p.returncode:
        (REPORTS / f"{name}.sha1").write_text(digest(text) + "\n")
    return f"{name}: {time.time() - start:.0f} s, " + ("written" if not p.returncode else "FAILED " + (p.stderr or p.stdout)[-300:])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--agent", default="codex")
    ap.add_argument("--fixes")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    story_review.REPORTS = REPORTS
    if a.fixes:
        rows = story_review.open_rows()
        Path(a.fixes).write_text("".join("\t".join(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
        print(f"{len(rows)} rows to {a.fixes}")
        return 0
    REPORTS.mkdir(parents=True, exist_ok=True)
    jobs = {n: t for n, t in parts().items() if not a.names or n in a.names}
    if a.check:
        old = [n for n, t in jobs.items() if not current(n, t)]
        rows = [r for r in story_review.open_rows() if r[0] in jobs]
        for r in rows:
            print(*r[:4])
        print(f"{len(jobs)} parts, {len(old)} without a current report {' '.join(old)}, {len(rows)} open findings")
        return 1 if old or rows else 0
    print(f"{len(jobs)} parts", flush=True)
    bad = 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for line in pool.map(lambda j: review(*j, a.agent), jobs.items()):
            print(line, flush=True)
            bad += "FAILED" in line
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
