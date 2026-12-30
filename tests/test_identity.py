"""Disc identity and archive reallocation checks."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import archives  # noqa: E402
import build  # noqa: E402
from paths import ROM  # noqa: E402


@pytest.mark.skipif(not ROM.is_file(), reason="needs the dump in rom/")
def test_identity(tmp_path):
    # Use the same path through the builder as --verify-identity. Never overwrite
    # the image used for QA when the default build starts including English.
    image = tmp_path / "identity.iso"
    build.build_identity(image)
    assert image.stat().st_size == ROM.stat().st_size


@pytest.mark.parametrize("left,right", [(b"abc", b"axc"), (b"a", b"ab"), (b"ab", b"a")])
def test_compare_reports_first_mismatch(tmp_path, left, right):
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.write_bytes(left)
    dst.write_bytes(right)
    with pytest.raises(ValueError, match="ISO offset 0x1"):
        build.verify_identity(src, dst)


def test_nis_growth_moves_next_file_and_keeps_timestamp():
    files = [archives.NisFile("a.dat", 7, b"a"), archives.NisFile("b.dat", 8, b"xyz")]
    members = archives.unpack_nis(archives.pack_nis(files))
    assert members == files
    members[0].data *= 0x801
    data = archives.pack_nis(members)
    assert data[0x800:0x1001] == b"a" * 0x801
    assert data[0x1001:0x1800] == bytes(0x7ff)
    assert data[0x1800:] == b"xyz"
    assert archives.unpack_nis(data) == members


def test_data_growth_rewrites_external_table_and_pads_last_file():
    boot = b"\xff" * 0x79A30 + b"after"
    entries = [b"a" * 0x8001, b"next"] + [b""] * (archives.DATA_COUNT - 2)
    elf, data = archives.pack_data(boot, entries)
    assert elf[:0x76A20] == boot[:0x76A20]
    assert elf[0x79A30:] == b"after"
    assert archives.data_index(elf)[:2] == [(0, 0x8001), (0x10000, 4)]
    assert data[0x10000:] == b"next" + bytes(0x8000 - 4)
    assert archives.unpack_data(elf, data) == entries
