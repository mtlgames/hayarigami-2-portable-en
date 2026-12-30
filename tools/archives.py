"""Hayarigami 2 Portable archive formats. See docs/re/archive-and-eboot.md."""
from dataclasses import dataclass
from struct import Struct

DATA_TABLE = 0x76A20  # in BOOT.BIN, not in DATA.DAT
DATA_COUNT = 1538
DATA_RECORD = Struct("<II")
DATA_ALIGN = 0x8000
NIS_INDEX = 1537
NIS_HEADER = Struct("<8sII")
NIS_RECORD = Struct("<32sIII")
NIS_ALIGN = 0x800


def _pad(out, alignment):
    out.extend(bytes(-len(out) % alignment))


def data_index(boot):
    """Read the external DATA.DAT directory in game ID order."""
    return [DATA_RECORD.unpack_from(boot, DATA_TABLE + i * DATA_RECORD.size)
            for i in range(DATA_COUNT)]


def unpack_data(boot, data):
    """Return views so the 253 MiB archive isn't copied for each unpack."""
    raw = memoryview(data)
    files = []
    for i, (offset, size) in enumerate(data_index(boot)):
        if offset % DATA_ALIGN or offset + size > len(raw):
            raise ValueError(f"invalid DATA.DAT entry {i}: {offset:#x} + {size:#x}")
        files.append(raw[offset:offset + size])
    return files


def pack_data(boot, files):
    """Return a fresh BOOT.BIN with rewritten index and a sector-padded DATA.DAT."""
    if len(files) != DATA_COUNT:
        raise ValueError(f"expected {DATA_COUNT} DATA.DAT entries, got {len(files)}")
    elf = bytearray(boot)
    out = bytearray()
    for i, payload in enumerate(files):
        DATA_RECORD.pack_into(elf, DATA_TABLE + i * DATA_RECORD.size, len(out), len(payload))
        out.extend(payload)
        _pad(out, DATA_ALIGN)
    return bytes(elf), out


@dataclass
class NisFile:
    name: str
    timestamp: int
    data: bytes


def unpack_nis(data):
    """Return NISPACK members in directory order, retaining their DOS timestamps."""
    magic, reserved, count = NIS_HEADER.unpack_from(data)
    if magic != b"NISPACK\0" or reserved != 0:
        raise ValueError("invalid NISPACK header")
    end = NIS_HEADER.size + count * NIS_RECORD.size
    if end > len(data):
        raise ValueError("truncated NISPACK directory")
    files = []
    for i in range(count):
        pos = NIS_HEADER.size + i * NIS_RECORD.size
        field, offset, size, timestamp = NIS_RECORD.unpack_from(data, pos)
        name = field.rstrip(b"\0").decode("ascii")
        if offset < end or offset % NIS_ALIGN or offset + size > len(data):
            raise ValueError(f"invalid NISPACK entry {name}: {offset:#x} + {size:#x}")
        files.append(NisFile(name, timestamp, bytes(data[offset:offset + size])))
    return files


def pack_nis(files):
    """Align file starts only. The final member ends exactly at NISPACK's size."""
    out = bytearray(NIS_HEADER.size + len(files) * NIS_RECORD.size)
    NIS_HEADER.pack_into(out, 0, b"NISPACK\0", 0, len(files))
    for i, member in enumerate(files):
        name = member.name.encode("ascii")
        if not name or len(name) > 32 or b"\0" in name:
            raise ValueError(f"invalid NISPACK name: {member.name!r}")
        _pad(out, NIS_ALIGN)
        pos = NIS_HEADER.size + i * NIS_RECORD.size
        NIS_RECORD.pack_into(out, pos, name, len(out), len(member.data), member.timestamp)
        out.extend(member.data)
    return bytes(out)
