"""Invariants of the signed marker build that do not need an emulator."""
import sys
from pathlib import Path
from struct import pack

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import insert  # noqa: E402
import marker  # noqa: E402
import story  # noqa: E402
import windows  # noqa: E402
from textfmt import u32  # noqa: E402


def test_character_step():
    alphabet = "".join(map(chr, range(32, 127)))
    pairs = insert.latin(alphabet)
    assert len(pairs) == 190
    assert len(set(zip(pairs[::2], pairs[1::2]))) == 95
    assert set(pairs).isdisjoint({0, 255, 127})
    assert insert.inverted(alphabet) == bytes(255-c for c in pairs)
    with pytest.raises(KeyError):
        insert.latin("é")


def test_relocated_label_in_message():
    label = story.command(1, pack("<II", 33, 0))
    head = pack("<IIII", 16, 1, 33, 20)
    src = head + b"abcd" + label + b"abcd"
    rows = [dict(start=16, end="14", box="msg", en="Longer", id="a"),
            dict(start=32, end="24", box="msg", en="After[p]", id="b")]
    rebuilt = insert.scenario(src, rows)
    assert u32(rebuilt, 12) == 28
    assert rebuilt[28:40] == label
    assert rebuilt[40:] == story.encode_message("After[p]", insert.inverted)
    rows[0]["end"] = "20"
    with pytest.raises(ValueError, match="overwritten label"):
        insert.scenario(src, rows)


def test_special_and_inline_sizes():
    reading = story.encode_message("[rb:EN]a[/rb][kw:3=Keyword]", insert.inverted)
    assert reading[:5] == b"\xff\x0a\xd0\x00\x04"
    assert reading[20:27] == b"\xff\x16\xdd\x07\x03\x00\x0e"
    prompt = story.encode_special(0x51e, b"", "Yes?", insert.inverted)
    assert prompt[:6] == b"\xff\x10\x1e\x05\x08\x00"
    raw = bytearray(b"old\0XYZ")
    insert.fixed(raw, {"id": "slot", "start": 0, "end": "07"}, b"ab", tail=True)
    assert raw == b"ab\0\0XYZ"
    with pytest.raises(ValueError):
        insert.fixed(raw, {"id": "slot", "start": 0, "end": "07"}, b"1234567")


def test_width_rounding_and_variables():
    # floor(32*.75) - floor(7*.75) - floor(7*.75), not floor(18*.75)
    measure = windows.metrics(bytes([7]*200), 75)
    assert measure("x  x") == 48
    row = {"box": "msg", "en": "[name:0][var:f811][n][rb:abc]word[/rb][kw:1=word][p]"}
    assert windows.display(row, {0x11f8: {"en": "Term"}}, "en") == "　"*5+"〔Term〕\nword\n"


def test_every_marker_span():
    banks = marker.prepare()
    ids = set()
    for rows in banks.values():
        for row in rows:
            assert row["id"] not in ids
            ids.add(row["id"])
            assert row["status"] != "data" and row["en"]
            if row["box"] in ("msg", "choice") and row["label"] != 9000:
                assert [m[1] for m in story.TOKEN.finditer(row["en"])] == [
                    m[1] for m in story.TOKEN.finditer(row["jp"])]
    assert len(ids) == 30050
