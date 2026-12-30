"""Reviewer pass over the text that is in no chapter (menus, titles, keywords, logic boards, articles) by the review agent.

    python -X utf8 tools/text_review.py [PART ..] [--jobs 6]    split `batches.py pairs --rest` into parts, review those
                                                                without a report on their present text
    python -X utf8 tools/text_review.py --fixes OUT.tsv         the corrected English of every Critical/Important
    python -X utf8 tools/text_review.py --minors                every Minor of all rounds that docs/polish.md lacks, added
    python -X utf8 tools/text_review.py --check                 exit 1 while a part lacks a current report, has such a row,
                                                                or has a Minor that is not in docs/polish.md

Reports: work/review/reports/PART.md, the hash of the text they are about in PART.sha1. After fixes run it again: a part
goes out with its earlier reports (beforeN/) and docs/text-rulings.md, the findings we turned down and why. Each review
adds its Minor findings to docs/polish.md, once by id and problem; what is ticked there stays ticked.
"""
import argparse
import hashlib
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import story_review
from skill import SKILL
from story_review import PY, ROOT

WORK = ROOT / "work/review"
REPORTS = WORK / "reports"
POLISH, LOCK = ROOT / "docs/polish.md", threading.Lock()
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


def noted():
    """{(id, problem): line} of the findings docs/polish.md holds, open or decided."""
    lines = POLISH.read_text(encoding="utf-8").splitlines() if POLISH.exists() else []
    return {(m[1], m[2].casefold()): line for line in lines if (m := re.match(r"- \[.\] (\S+)\t([^\t]*)", line))}


def untracked(reports, skip=()):
    """The Minor findings of these reports that docs/polish.md lacks, each once. skip: ids to leave out."""
    have, new = set(noted()), []
    for path in reports:
        for level, ident, problem, english in story_review.findings(path):
            if level == "Minor" and ident not in skip and (ident, problem.casefold()) not in have:
                have.add((ident, problem.casefold()))
                new.append(f"- [ ] {ident}\t{problem}\t{english}\n")
    return new


def track(reports, skip=()):
    """Append these to docs/polish.md. Lines that are there stay as they are, so a ticked one stays decided."""
    with LOCK:
        if new := untracked(reports, skip):
            old = POLISH.read_text(encoding="utf-8") if POLISH.exists() else ""
            with POLISH.open("a", encoding="utf-8", newline="\n") as f:
                f.write(("\n" if old and not old.endswith("\n") else "") + "".join(new))
    return len(new)


def decided(text):
    """The ticked findings about lines of this part, for its next reading."""
    rows = [line[6:] for (ident, _), line in noted().items() if line.startswith("- [x]") and f">> {ident} " in text]
    return ["# Minor findings that are decided: do not report these again\n" + "\n".join(rows)] if rows else []


def prompt(name, text):
    def read(path):
        return (ROOT / path).read_text(encoding="utf-8")
    old =sorted(REPORTS.glob(f"before*/{name}.md"))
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
        *again, *(f"## Report {i}\n" + p.read_text(encoding="utf-8") for i, p in enumerate(old, 1)), *decided(text),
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
    took = f"{name}: {time.time() - start:.0f} s, "
    if p.returncode:
        return took + "FAILED " + (p.stderr or p.stdout)[-300:]
    (REPORTS / f"{name}.sha1").write_text(digest(text) + "\n")
    return took + f"written, {track([out])} new Minor"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--agent", default="codex")
    ap.add_argument("--fixes")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--minors", action="store_true")
    a = ap.parse_args()
    story_review.REPORTS = REPORTS
    if a.minors:                    # latest round first: a line noted in it is not taken from an earlier one again
        added = [track(sorted(REPORTS.glob("*.md")))]
        for folder in sorted(REPORTS.glob("before*"), reverse=True):
            added.append(track(sorted(folder.glob("*.md")), {ident for ident, _ in noted()}))
        print(f"{sum(added)} Minor added {added}")
        return 0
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
        loose = untracked([REPORTS / f"{n}.md" for n in jobs if (REPORTS / f"{n}.md").exists()])
        print(f"{len(jobs)} parts, {len(old)} without a current report {' '.join(old)}, {len(rows)} open findings, "
              f"{len(loose)} Minor missing from docs/polish.md")
        return 1 if old or rows or loose else 0
    print(f"{len(jobs)} parts", flush=True)
    bad = 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for line in pool.map(lambda j: review(*j, a.agent), jobs.items()):
            print(line, flush=True)
            bad += "FAILED" in line
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
