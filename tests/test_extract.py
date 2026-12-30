"""Source coverage and failure paths for the PSP extraction."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import extract  # noqa: E402
import resident  # noqa: E402
import story  # noqa: E402
from paths import ROM, ROOT  # noqa: E402
from textfmt import Bank, Entry, JP, decode, encode_xor, padded  # noqa: E402


@pytest.mark.skipif(not ROM.is_file(), reason="needs the dump in rom/")
def test_original_ranges_and_committed_script():
    extract.run(ROOT / "script", check=True)


def test_cp932_whitespace_punctuation_and_unknown():
    raw = "　㌻……！！ ".encode("cp932") + b"\x81"
    assert decode(raw) == "　㌻……！！ [81]"
    assert JP.encode(decode(raw)) == raw


def test_inline_commands_and_unterminated_run():
    text = "あい[rb:かぜ]風[/rb][kw:12=風][name:1][c:0065:01000000][p]"
    raw = (encode_xor("あい") + story.command(0xD0, b"\4" + encode_xor("かぜ") + b"\0")
           + padded(encode_xor("風")) + story.command(0xD1)
           + story.command(0x7DD, b"\x0c\0\2" + encode_xor("風") + b"\0")
           + story.command(0xD5, b"\1\0") + story.command(0x65, b"\1\0\0\0")
           + story.command(0xCC, b"\1\3"))
    assert story.encode_message(text) == raw


def test_fixed_slot_and_padding():
    field = encode_xor("字") + b"\0\x7f"
    bank = Bank(field)
    with pytest.raises(ValueError, match="roundtrip"):
        bank.fixed(0, 4, "title")
    bank.fixed(0, 4, "logic_topic", tail=True)
    assert bank.entries == [Entry(0, 4, "logic_topic", "字", 3)]
    with pytest.raises(ValueError, match="overlap"):
        bank.fixed(0, 4, "logic_topic", tail=True)


def test_keyword_interior_pointer_rejected():
    data = bytearray(12132)
    data[:4] = (433).to_bytes(4, "little")
    data[8:12] = (12129).to_bytes(4, "little")
    with pytest.raises(ValueError, match="keyword offset"):
        resident.keywords(data)


def test_preserve_translation_and_check_source(tmp_path, monkeypatch):
    row = Entry(0, 4, "test", "字").row("sample", "en")
    monkeypatch.setattr(extract, "inventory", lambda lang: {"sample": [row]})
    path = tmp_path / "sample.json"
    translated = dict(row, en="Letter", status="done", notes="Reviewed")
    import json
    path.write_text(json.dumps([translated]), encoding="utf8")
    with pytest.raises(FileExistsError):
        extract.run(tmp_path)
    extract.run(tmp_path, check=True)
    assert json.loads(path.read_text(encoding="utf8")) == [translated]
    with pytest.raises(ValueError, match="jp differs"):
        extract.verify([dict(translated, jp="文")], [row], "en", path.name)
    with pytest.raises(ValueError, match="row count"):
        extract.verify([], [row], "en", path.name)
