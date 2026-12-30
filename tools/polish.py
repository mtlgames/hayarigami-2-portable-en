"""The open lines of docs/polish.md, to judge and to tick.

    python -X utf8 tools/polish.py notes OUT.txt   each open line with its Japanese, its English of today and the
                                                   reviewer's proposal (and every open Critical or Important row)
    python -X utf8 tools/polish.py tick            mark every line judged (accepted ones are applied first, with
                                                   tools/batches.py fix FILE)"""
import json
import re
import sys

import story_review
import text_review
from paths import ROOT

POLISH = ROOT / "docs/polish.md"
OPEN = re.compile(r"(?m)^- \[ \] (\S+)\t([^\t]*)\t(.*)$")


def notes(out):
    rows = {r["id"]: r for p in sorted((ROOT / "script").glob("*.json"))
            for r in json.loads(p.read_text(encoding="utf-8"))}
    todo = [(m[1], m[2], m[3]) for m in OPEN.finditer(POLISH.read_text(encoding="utf-8"))]
    todo += [(r[2], f"{r[1]}: {r[3]}", r[4]) for r in story_review.open_rows()]
    for report in sorted(text_review.REPORTS.glob("*.md")):
        todo += [(i, f"{level}: {why}", en) for level, i, why, en in story_review.findings(report) if level != "Minor"]
    text = []
    for i, why, proposed in todo:
        row = rows.get(i, {})
        text.append(f"## {i}\nJP: {row.get('jp', '?')}\nEN: {row.get('en', '?')}\nNOTE: {why}\nPROPOSED: {proposed}\n")
    open(out, "w", encoding="utf-8", newline="\n").write("".join(text))
    print(f"{len(text)} findings to {out}")


def tick():
    text, n = OPEN.subn(lambda m: m[0].replace("- [ ]", "- [x]", 1), POLISH.read_text(encoding="utf-8"))
    POLISH.write_text(text, encoding="utf-8", newline="\n")
    print(f"{n} lines ticked")


if __name__ == "__main__":
    if sys.argv[1:2] == ["notes"] and len(sys.argv) == 3:
        notes(sys.argv[2])
    elif sys.argv[1:] == ["tick"]:
        tick()
    else:
        sys.exit(__doc__)
