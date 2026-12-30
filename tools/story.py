"""Walk the PSP scenario, keeping its control codes editable and label boundaries explicit."""
import re
from collections import Counter
from struct import pack

from textfmt import Bank, Entry, align, decode_xor, encode_xor, padded, require, u16, u32

LINES = {"n": b"\0\0", "w": b"\1\0", "p": b"\1\3", "e": b"\0\3"}
SPECIAL = {0x3E9: ("name_prompt", 8), 0x51E: ("confirm", 2), 0x579: ("credit", 4)}
RAW = {"pause": 0xCA, "var": 0x7D1, "choice": 0x74, "/choice": 0x75, "/rb": 0xD1}
NUM = {"name": 0xD5, "wait": 0xC9}
TOKEN = re.compile(r"\[([a-z/]+)(?::([^]]*))?\]")


def command(op, args=b""):
    return padded(pack("<BBH", 255, 4 + len(args), op) + args)


def tag(op, args):
    if op == 0xCC:
        return next(f"[{key}]" for key, value in LINES.items() if value == args)
    if op == 0xD0:
        return f"[rb:{decode_xor(args[1:-1])}]"
    if op == 0x7DD:
        return f"[kw:{u16(args)}={decode_xor(args[3:-1])}]"
    for name, code in NUM.items():
        if op == code:
            return f"[{name}:{u16(args)}]"
    for name, code in RAW.items():
        if op == code:
            return f"[{name}:{args.hex()}]" if args else f"[{name}]"
    return f"[c:{op:04x}:{args.hex()}]" if args else f"[c:{op:04x}]"


def encode_tag(name, arg, encode=encode_xor):
    if name in LINES:
        return command(0xCC, LINES[name])
    if name in RAW:
        return command(RAW[name], bytes.fromhex(arg))
    if name in NUM:
        return command(NUM[name], pack("<H", int(arg)))
    if name == "rb":
        raw = encode(arg)
        return command(0xD0, bytes([len(raw)]) + raw + b"\0")
    if name == "kw":
        ident, text = arg.split("=", 1)
        raw = encode(text)
        return command(0x7DD, pack("<HB", int(ident), len(raw)) + raw + b"\0")
    if name == "c":
        op, _, args = arg.partition(":")
        return command(int(op, 16), bytes.fromhex(args))
    raise ValueError(f"unknown message tag [{name}]")


def encode_message(text, encode=encode_xor):
    out = bytearray()
    pos = 0
    for match in TOKEN.finditer(text):
        out += padded(encode(text[pos:match.start()]))
        out += encode_tag(match[1], match[2] or "", encode)
        pos = match.end()
    return bytes(out + padded(encode(text[pos:])))


def encode_special(op, args, text, encode=encode_xor):
    raw = encode(text)
    head = pack("<H", len(raw)) if op == 0x51E else args[:SPECIAL[op][1]]
    return command(op, head + raw + (b"\0" if op == 0x3E9 else b"\0\0"))


def scenario(st, did):
    bank = Bank(st)
    start = u32(st)
    labels = {u32(st, i): u32(st, i+4) for i in range(8, start, 8)}
    require(len(labels) == u32(st, 4) == 2120 and start == 8 + 8 * len(labels),
            "bad label directory")
    require(len(did) == 4 + 8 * u32(did) and u32(did) == 27415, "story.did mismatch")
    counts = Counter()
    message = label = None
    pieces = []
    has_text = False
    runs = size = commands = 0
    strays = []
    seen = {}
    part = pos = start

    def flush():
        nonlocal part, has_text
        if pieces:
            jp = "".join(pieces)
            box = "choice" if "[choice:" in jp else "msg"
            bank.add(Entry(part, pos, box, jp, label=label, msg=message, data=not has_text),
                     encode_message(jp))
            pieces.clear()
        has_text = False

    while pos < len(st):
        if st[pos] != 255:
            end = st.index(255, pos)
            raw = st[pos:end].rstrip(b"\0")
            jp = decode_xor(raw)
            require(raw and padded(encode_xor(jp)) == st[pos:end], f"text at {pos:#x}")
            runs += 1
            size += len(raw)
            if message is None:
                strays.append(pos)
                bank.add(Entry(pos, end, "stray", jp, data=True), padded(encode_xor(jp)))
            else:
                pieces.append(jp)
                has_text |= bool(jp.strip(" 　㌻㌦"))
            pos = end
            continue
        length, op = st[pos+1], u16(st, pos+2)
        end = pos + align(length)
        args = st[pos+4:pos+length]
        require(length >= 4 and command(op, args) == st[pos:end], f"bad command at {pos:#x}")
        commands += 1
        counts[op] += 1
        if op in (0x65, 0x515):
            require(u32(args) in labels, f"unknown jump target at {pos:#x}")
        if op in (1, 3, 4) or op in SPECIAL:
            # 24 labels and one 0579 occur inside open messages. No translated
            # span may cross a jump target or own another entry's command.
            flush()
            part = end
            if op == 1:
                label = u32(args)
                seen[label] = pos
            elif op == 3:
                message = pos
            elif op == 4:
                message = None
            else:
                box, head = SPECIAL[op]
                jp = decode_xor(args[head:].rstrip(b"\0"))
                bank.add(Entry(pos, end, box, jp, label=label), encode_special(op, args, jp))
        elif message is not None:
            pieces.append(tag(op, args))
            has_text |= op in (0xD5, 0x7D1, 0xD0, 0x7DD)
        else:
            require(op not in (0xD0, 0x7DD), f"orphan string argument at {pos:#x}")
        pos = end
    flush()
    require(pos == len(st) and commands == 266999 and len(counts) == 109, "scenario walk incomplete")
    require(seen == labels and counts[1] == len(labels), "label table disagrees with command boundaries")
    require(counts[3] == u32(did) and (runs, size) == (73851, 2225646), "scenario count mismatch")
    require(len({e.msg for e in bank.entries if e.msg is not None}) == counts[3],
            "message omitted from script")
    require(strays == [0x1C878C, 0x466558], "unexpected out-of-message text")
    for op, count in {0x65: 3311, 0x515: 271, 0xD0: 800, 0x7DD: 204,
                      0x579: 335, 0x3E9: 2, 0x51E: 11}.items():
        require(counts[op] == count, f"unexpected opcode count {op:#x}")
    # Independent sweep, including command arguments. 0321 contains lists
    # of small numeric IDs that can resemble two XOR-encoded kana.
    for m in re.compile(rb"(?:[\x7c\x7d][\x03-\xbf]){3,}").finditer(st, start):
        require(bank.covered[m.start()], f"unexplained kana at {m.start():#x}")
    return bank
