"""The review tools: Minor findings reach the polish list once, subtitles can be read, names keep their honorific."""
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batches  # noqa: E402
import movie_captions  # noqa: E402
import text_review  # noqa: E402
from paths import ROM  # noqa: E402

needs_dump = pytest.mark.skipif(not ROM.is_file(), reason="needs the dump in rom/")
REPORT = "## Report\n\n### Issues\n\n#### Important\nboot:1\tWrong\tRight\n\n#### Minor\n{}\n\n### Assessment\nApproved\n"


def test_minor_findings_are_added_once_and_ticks_stay(tmp_path, monkeypatch):
    polish = tmp_path / "polish.md"
    polish.write_text("- [x] boot:2\tStiff\tdecided\n- [ ] story:3\tOdd\tline\n", encoding="utf-8")
    monkeypatch.setattr(text_review, "POLISH", polish)
    report = tmp_path / "menus_0.md"
    report.write_text(REPORT.format("boot:2\tstiff\tsaid again\nboot:4\tVague\tClear\n- boot:4\tVague\tClearer"), encoding="utf-8")
    assert len(text_review.untracked([report])) == 1
    assert text_review.track([report]) == 1 and text_review.track([report]) == 0
    assert polish.read_text(encoding="utf-8").splitlines() == [
        "- [x] boot:2\tStiff\tdecided", "- [ ] story:3\tOdd\tline", "- [ ] boot:4\tVague\tClear"]
    assert "boot:2\tStiff" in text_review.decided(">> boot:2 | x\n>> boot:4 | y\n")[0]


def test_subtitles_can_be_read():
    def cue(first, last, en):
        return SimpleNamespace(first=first, last=last, en=en)
    assert not movie_captions.hurried([cue(1, 60, "a" * 30), cue(61, 90, "short")])
    assert len(movie_captions.hurried([cue(1, 60, "a" * 31), cue(70, 98, "short"), cue(98, 200, "x")])) == 3
    assert not movie_captions.problems("OP01")


@needs_dump     # the Japanese of a drawn word comes from the disc
def test_a_drawn_name_keeps_its_honorific():
    entry = next(e for _, _, entries in batches.docs() for e in entries if e["id"] == "story:1ba0ac")
    assert "[v1=佐伯竜彦]さん" in entry["jp"] and "[v1]-san" in entry["en"]
    assert not batches.problems(entry, entry["en"], [])
    assert any("honorific" in p for p in batches.problems(entry, entry["en"].replace("[v1]-san", "[v1]"), []))


@needs_dump
def test_checks_may_start_side_by_side_without_the_cache(tmp_path):
    code = ("import sys; sys.path.insert(0, 'tools'); import stage; from pathlib import Path; "
            "stage.CACHE = Path(sys.argv[1]) / 'stage.json'; print(len(stage.data()['keywords']))")
    jobs = [subprocess.Popen([sys.executable, "-X", "utf8", "-c", code, str(tmp_path)], cwd=ROOT, text=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(4)]
    said = [p.communicate() for p in jobs]
    assert [p.returncode for p in jobs] == [0] * 4, said
    assert len({out for out, _ in said}) == 1
    assert json.loads((tmp_path / "stage.json").read_text(encoding="utf-8"))["screen"]
    assert [p.name for p in tmp_path.iterdir()] == ["stage.json"]
