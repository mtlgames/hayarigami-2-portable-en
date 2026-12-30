"""Story pass: the review agent (docs/decisions.md D8) reads every chapter that has no current verdict.

    python -X utf8 tools/story_review.py [CHAPTER ..] [--jobs 4] [--limit N] [--agent codex]
    python -X utf8 tools/story_review.py --fixes OUT.tsv     the corrected English of every open Critical/Important

Per chapter: prompt = brief + synopsis + voices + glossary rulings + chapter file, report in work/qa/story/reports/,
verdict through qa_gate.py. After fixes: `batches.py chapters`, `qa_gate.py init`, and run this again: a chapter that was
read before goes out with its earlier reports (kept in reports/beforeN/) and docs/story-rulings.md, the findings we turned
down and why. A verdict only ever comes from the reviewer.
"""
import argparse
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / "work/qa/story"
MANIFEST, VERDICTS, REPORTS = QA / "manifest.tsv", QA / "verdicts", QA / "reports"
PY = [sys.executable, "-X", "utf8"]


def gate(*args):
    return subprocess.run([*PY, str(Path(SKILL) / "scripts/qa_gate.py"), *map(str, args)], cwd=ROOT, text=True,
                          encoding="utf-8", capture_output=True, stdin=subprocess.DEVNULL)


def waiting():
    """Chapters without a current verdict."""
    out = gate("todo", MANIFEST, VERDICTS, "--size", 1).stdout
    return sorted({m[1] for m in re.finditer(r"^(\d\d_\w+)\t", out, re.M)})


def prompt(name):
    def read(path):
        return (ROOT / path).read_text(encoding="utf-8")
    rulings = read("glossary.md").split("## Characters")[0]
    return "\n\n".join([
        read("docs/story-reviewer-brief.md"),
        "Everything you need is in this prompt: run no commands and open no files. Codes such as [w], [cN], [vN] are "
        "explained by their place: [w] key wait, [cN] effect, [vN=word] a keyword the game draws, [choiceN] an option, "
        "[p]/[e] end of the message, [kw:N]word[/kw] a database word. A corrected line must hold the same codes in the "
        "same order. Do not report line breaks or wrapping. Chapter files are cut by length, so a file may start and "
        "stop in the middle of a scene.",
        "# docs/synopsis.md\n" + read("docs/synopsis.md"), "# docs/style-reference.md\n" + read("docs/style-reference.md"),
        "# glossary.md, rulings\n" + rulings, f"# Chapter file {name}\n" + (QA / "chapters" / f"{name}.txt").read_text(encoding="utf-8"),
        *again(name),
        "Now write the report in the format of the brief, starting with `## Report`, without code fences: "
        "one row per line, real tabs between its three cells. The Assessment starts with `ok` or `issue`."])


def again(name):
    """The earlier reports of a chapter that was corrected since, for its next reading."""
    old = sorted(REPORTS.glob(f"before*/{name}.md"))
    if not old:
        return []
    kept = QA.parents[2] / "docs/story-rulings.md"
    return ["# This chapter was reviewed before and corrected\nThe chapter file above is the corrected text. Check that each "
            "Critical and Important row below is solved (the wording may differ from the proposal) and that the corrections "
            "read well with the lines around them. Beyond that, list as Critical or Important only what you are sure a "
            "bilingual editor would call an error; matters of taste are Minor. With no Critical or Important row left the "
            "Assessment is `ok`.\n\n" + kept.read_text(encoding="utf-8")] + [
            f"## Report {i}\n" + p.read_text(encoding="utf-8") for i, p in enumerate(old, 1)]


def review(name, agent):
    start = time.time()
    out = REPORTS / f"{name}.md"
    p = subprocess.run([*PY, str(Path(SKILL) / "scripts/review_agent.py"), agent, "--out", str(out), "--timeout", "1800"],
                       cwd=ROOT, input=prompt(name), text=True, encoding="utf-8", capture_output=True)
    took = f"{time.time() - start:.0f} s"
    if p.returncode:
        return f"{name}: FAILED after {took}: {(p.stderr or p.stdout).strip()[-300:]}"
    v = gate("verdict", out, VERDICTS / f"{name}.tsv", "--polish", "docs/polish.md")
    return f"{name}: {took}, {(v.stdout + v.stderr).strip().splitlines()[-1][:160]}"


def findings(path):
    """(severity, id, problem, English) of every row of a report."""
    rows, level = [], ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            level = line.strip("# ").split(" ")[0]
        cells = line.lstrip("-* `").rstrip("`").split("\t")
        if level in ("Critical", "Important", "Minor") and len(cells) >= 3 and ":" in cells[0]:
            rows.append((level, cells[0].strip("` >"), cells[1], cells[2]))
    return rows


def open_rows():
    """(chapter, severity, id, problem, English) of the Critical and Important rows in the reports still to fix."""
    return [(path.stem, *row) for path in sorted(REPORTS.glob("*.md")) for row in findings(path) if row[0] != "Minor"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--agent", default="codex")
    ap.add_argument("--fixes")
    a = ap.parse_args()
    if a.fixes:
        rows = open_rows()
        Path(a.fixes).write_text("".join("\t".join(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
        print(f"{len(rows)} rows to {a.fixes}")
        return 0
    for folder in (VERDICTS, REPORTS):
        folder.mkdir(parents=True, exist_ok=True)
    names = (a.names or waiting())[:a.limit]
    for name in names:              # what was said about the text before its corrections
        if (REPORTS / f"{name}.md").is_file():
            n = 1 + len(list(REPORTS.glob(f"before*/{name}.md")))
            (REPORTS / f"before{n}").mkdir(exist_ok=True)
            (REPORTS / f"{name}.md").replace(REPORTS / f"before{n}" / f"{name}.md")
    print(f"{len(names)} chapters", flush=True)
    bad = 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for line in pool.map(lambda n: review(n, a.agent), names):
            print(line, flush=True)
            bad += "FAILED" in line
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
