"""PSP source text. Offsets always refer to the original uncompressed member."""
from dataclasses import dataclass
from functools import lru_cache
from struct import unpack_from

from tbl import Table

XOR = bytes(reversed(range(256)))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def u32(data, offset=0):
    return unpack_from("<I", data, offset)[0]


def u16(data, offset=0):
    return unpack_from("<H", data, offset)[0]


def align(n):
    return (n + 3) & ~3


def padded(raw):
    return raw.ljust(align(len(raw)), b"\0")


def make_table(encoding, characters):
    # Use Python's canonical encoding for duplicates. Table escapes alternate
    # forms as [XX] bytes. The display-specific glyphs retain their CP932 names.
    lines = ["0A=[lf]"]
    for char in characters:
        try:
            raw = char.encode(encoding)
        except UnicodeEncodeError:
            continue
        if raw.decode(encoding) == char:
            lines.append(f"{raw.hex()}={char}")
    return Table(lines)


JP = make_table("cp932", map(chr, range(32, 65536)))


@lru_cache(maxsize=8192)
def decode(raw):
    return JP.decode(raw, length=len(raw))[0]


def decode_xor(raw):
    return decode(raw.translate(XOR))


def encode_xor(text):
    return JP.encode(text).translate(XOR)


@dataclass(frozen=True)
class Entry:
    start: int
    end: int  # exclusive; covers padding, and inline commands for messages
    box: str
    jp: str
    limit: int | None = None  # fixed-slot payload bytes, excluding NUL
    label: int | None = None
    msg: int | None = None  # 0003 command offset, shared by continuations
    data: bool = False

    def row(self, bank, lang):
        row = {"id": f"{bank}:{self.start:06x}", "end": f"{self.end:06x}", "box": self.box}
        if self.label is not None:
            row["label"] = self.label
        if self.msg is not None:
            row["msg"] = f"{self.msg:06x}"
        if self.limit is not None:
            row["max"] = self.limit
        return dict(row, jp=self.jp, **{lang: ""}, status="data" if self.data else "new", notes="")


class Bank:
    """Reject overlap and prove each decoded entry encodes to its entire source span."""

    def __init__(self, raw):
        self.raw = raw
        self.entries = []
        self.covered = bytearray(len(raw))
        self.unused = set()

    def add(self, entry, encoded):
        a, b = entry.start, entry.end
        require(0 <= a < b <= len(self.raw) and not any(self.covered[a:b]),
                f"overlap or invalid span {a:#x}..{b:#x}")
        require(encoded == self.raw[a:b], f"{entry.box} roundtrip at {a:#x}: {entry.jp!r}")
        self.covered[a:b] = b"\1" * (b - a)
        self.entries.append(entry)

    def fixed(self, a, b, box, *, xor=True, data=False, tail=False, utf8=False):
        """NUL-terminated field. Some logic slots contain unrelated bytes after NUL."""
        stop = self.raw.index(0, a, b)
        raw = self.raw[a:stop]
        if utf8:
            table = make_table("utf8", sorted(set(raw.decode("utf8")) - {"\n"}))
            text = table.decode(raw, length=len(raw))[0]
            encoded = table.encode(text)
        else:
            text = decode_xor(raw) if xor else decode(raw)
            encoded = encode_xor(text) if xor else JP.encode(text)
        suffix = self.raw[stop+1:b] if tail else bytes(b - stop - 1)
        self.add(Entry(a, b, box, text, b - a - 1, data=data), encoded + b"\0" + suffix)

    def lines(self, a, end, count, box, *, data=False):
        parts = self.raw[a:end].split(b"\0", count)
        require(len(parts) == count + 1 and len(parts[-1]) < 4 and not any(parts[-1]),
                f"{box} count or padding at {a:#x}")
        text = "[n]".join(map(decode_xor, parts[:-1]))
        encoded = b"".join(encode_xor(line) + b"\0" for line in text.split("[n]"))
        self.add(Entry(a, end, box, text, data=data), padded(encoded))

    def complete(self, start, end):
        gap = self.covered.find(0, start, end)
        require(gap == -1, f"uncovered text at {gap:#x}")
