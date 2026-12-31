"""The fitter (tools/fit.py): the sizes it assumes are the ones the build sets, and what it lets through fits."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bootpatch  # noqa: E402
import fit  # noqa: E402

# the call that draws each box whose size the build changes (tools/bootpatch.py STEPS)
DRAWS = {
    "logic_topic": 0x08844158, "logic_profile": 0x08844080, "save_dialog": 0x08836408, "preview": 0x08839228,
    "chapter": 0x0884C8D4, "name_tab": 0x0884604C, "playing": 0x08877340, "sound_title": 0x08877680,
    "sound_unlock": 0x088776A4, "system": 0x08847E3C, "menu_item": 0x08848E84,
}
MESSAGES = {"msg", "choice", "opening", "highlight", "inline_keyword"}  # bootpatch.smaller()
BACKLOG_INIT = 0x0882A088  # bootpatch.WIDTHS: sets 08953DB9 = -1 on dialogue/backlog buffer reset (08829FFC)


def japanese_percent(group):
    for line in (ROOT / "docs/boxes.tsv").read_text(encoding="utf-8").splitlines():
        if line.split("\t")[0] == group:
            return int(line.split("\t")[4].split()[0][1:])
    raise KeyError(group)


def test_every_assumed_size_is_one_the_build_draws():
    steps = {at: step for at, _, step in bootpatch.STEPS}
    widths = {at: new for at, _, new in bootpatch.WIDTHS}
    for group, (_, percent) in fit.ENGLISH.items():
        if group in MESSAGES:
            assert percent == fit.percent(0), group
        elif group == "backlog":
            assert widths[BACKLOG_INIT] == "sb $a0, 0x3db9($v1)"
            assert percent == fit.percent(0), group
        elif group in DRAWS:
            assert percent == 75 * (100 + 10 * steps[DRAWS[group]]) // 100, group
        elif group != "credit":  # the staff roll's commands carry their own size
            assert percent == japanese_percent(group), f"{group}: no patch draws it at {percent}%"
    assert fit.PREVIEW_BYTES == bootpatch.PREVIEW_BYTES


def test_save_preview_limits_small_text_and_byte_capacity():
    small = '[c:00cd:feff]"Act Two, Scene Three... The entrance is too quick. Try it again!"'
    laid = fit.wrap_message(small)
    first = laid.split("[n]", 1)[0]
    px67, nbytes = fit.preview_metrics(first, {})
    assert px67 <= fit.PREVIEW and nbytes <= fit.PREVIEW_BYTES
    with pytest.raises(fit.Fit):
        fit.wrap_message("." * (fit.PREVIEW_BYTES + 1))


def test_a_message_is_measured_at_the_size_its_code_asks_for():
    assert [fit.percent(step) for step in (-1, 0, 1, 2, 3, 5)] == [60, 67, 75, 90, 105, 135]
    words = "Somewhere out there a dog is waiting for its owner to come home"
    assert "[n]" not in fit.wrap_message(words[:40])
    assert "[n]" in fit.wrap_message("[c:00cd:02ff]" + words[:40] + "[c:00ce]")
    assert fit.open_sizes("[c:00cd:01ff]a[c:00ce][c:00cd:02ff]b") == "[c:00cd:02ff]"


def test_the_spaces_that_centre_a_line_count():
    title = "'The Human-Faced Dog'[kw:1='The Human-Faced Dog']"
    fit.wrap_message("[c:00cd:01ff]" + " " * 10 + title)
    with pytest.raises(fit.Fit):
        fit.wrap_message("[c:00cd:01ff]" + " " * 26 + title)


def test_a_name_takes_eight_full_width_cells():
    assert fit.name_width(67) == 8 * 21 and fit.name_width(75) == 8 * 24
    line = "[name:0] [name:1], wait"
    assert fit.wrap_message(line).count("[n]") == 0
    assert fit.wrap_message("Now then, " + line + " a moment.").count("[n]") == 1


def test_no_empty_pause_after_page_turn():
    msg = (
        "The source of the commotion, needless to say, was Lieutenant [var:c212]. "
        "[pause:00000000]Whenever she had a moment to spare, she would bombard the "
        "Inspector with questions, then lecture her endlessly on her slothful attitude to work.[p]"
    )
    laid = fit.wrap_message(msg, {"c212": "Kagome Kamoizumi"})
    assert "[np]" in laid and "[np][pause:00000000]" not in laid
