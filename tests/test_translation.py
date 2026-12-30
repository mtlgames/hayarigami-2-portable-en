"""The English in script/: every rule holds, and its two forms (translator's, stored) are the same text."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tlform  # noqa: E402

ROWS = [r for p in sorted((ROOT / "script").glob("*.json")) for r in json.loads(p.read_text(encoding="utf-8"))]


def test_every_line_is_translated_and_clean():
    p = subprocess.run([sys.executable, "-X", "utf8", "tools/batches.py", "lint"], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    assert p.returncode == 0, p.stdout[-3000:]


def test_the_short_form_goes_back_to_the_stored_one():
    done = [r for r in ROWS if r.get("en") and r["box"] in ("msg", "choice")]
    assert len(done) > 27000
    bad = [r["id"] for r in done if tlform.expand(tlform.short_en(r["en"], r["jp"]), r["jp"]) != r["en"]]
    assert not bad, bad[:10]


def test_stored_english_holds_the_games_codes_not_the_translators():
    left = re.compile(r"\[(?:c\d+|choice\d+|v\d+[=\]]|/kw)")
    bad = [r["id"] for r in ROWS if left.search(r.get("en") or "")]
    assert not bad, bad[:10]
