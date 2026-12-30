"""Text-bearing records in the resident NISPACK archive."""
from textfmt import Bank, Entry, JP, align, require, u16, u32


def directory(raw, count):
    require(u32(raw) == count, "unexpected directory count")
    offsets = [u32(raw, 8 + 8*i) for i in range(count)]
    require(offsets[0] == 4 + 8*count and offsets == sorted(set(offsets)), "bad directory")
    return offsets


def chapters(raw):
    bank = Bank(raw)
    require(u32(raw) == 10, "chapter count")
    offsets = [u32(raw, 4 + i*4) for i in range(10)]
    # The prologue lacks the final four bytes of the other records.
    require(offsets == [44] + list(range(116, 800, 76)) and len(raw) == 800, "chapter offsets")
    for a in offsets:
        bank.fixed(a, a+32, "chapter")
        bank.fixed(a+32, a+48, "chapter_short")
    return bank


def keywords(raw):
    bank = Bank(raw)
    require(u32(raw) == 433, "keyword count")
    head = pos = 4 + 433*28
    for row in range(4, head, 28):
        for box, ptr, size in (("keyword", 4, 2), ("family", 16, 12), ("given", 20, 14)):
            length = u16(raw, row+size)
            require(u32(raw, row+ptr) == pos and raw.index(0, pos) == pos + length,
                    f"keyword offset or length at {row:#x}")
            end = pos + (length // 2 + 1)*2
            jp = JP.decode(raw, pos, length)[0]
            bank.add(Entry(pos, end, box, jp, data=not length or row == 4),
                     JP.encode(jp).ljust(end-pos, b"\0"))
            pos = end
    bank.complete(head, pos)
    require(pos == 18554 and raw[pos:] == raw[pos-412:pos], "unexpected duplicate keyword suffix")
    bank.unused.update(range(pos, len(raw)))
    return bank


def occult(raw):
    bank = Bank(raw)
    offsets = directory(raw, 200)
    require({u16(raw, a+2) for a in offsets} == set(range(1, 201)), "database IDs")
    end = 195044
    lines = 0
    for i, (a, b) in enumerate(zip(offsets, offsets[1:] + [end])):
        require(u16(raw, a+2) == u32(raw, 4+8*i), f"database pointer {i}")
        bank.fixed(a+8, a+78, "db_title")
        count = u16(raw, a+6)
        bank.lines(a+92, b, count, "db_body")
        lines += count
    require(lines == 5232, "database line count")
    # Old, unindexed data after entry 200. Includes part of a line and 34
    # complete records. Account for the text without sending it to translators.
    bank.lines(end, 196820, 66, "unused_fragment", data=True)
    a = 196820
    for _ in range(34):
        bank.fixed(a+8, a+78, "unused_title", data=True)
        count = u16(raw, a+6)
        pos = a+92
        for _ in range(count):
            pos = raw.index(0, pos) + 1
        bank.lines(a+92, align(pos), count, "unused_body", data=True)
        a = align(pos)
    require(a == len(raw), "unparsed database tail")
    return bank


def logic(raw):
    bank = Bank(raw)
    offsets = directory(raw, 8)
    profiles = topics = slots = layout = 0
    for board, (a, b) in enumerate(zip(offsets, offsets[1:] + [len(raw)])):
        first = u32(raw, a+16)
        records = sorted(u32(raw, i) for i in range(a+16, first, 4))
        require(records[0] == first and records[-1] < b and len(set(records)) == len(records)
                and all(x % 4 == 0 for x in records), f"board {board} offsets")
        for x, y in zip(records, records[1:] + [b]):
            count, flag = raw[x+1], u16(raw, x+2)
            if count and y-x == 4 + count*48:
                require(flag == int(board >= 5), f"topic flag at {x:#x}")
                if not raw[x]:
                    # Topic zero lists keyword IDs. Each 46-byte field starts
                    # with NUL followed by the same unused bytes on this board.
                    for pos in range(x+6, y, 48):
                        require(raw[pos] == 0 and raw[pos:pos+46] == raw[x+6:x+52],
                                f"nonempty keyword slot at {pos:#x}")
                        bank.unused.update(range(pos, pos+46))
                    continue
                for pos in range(x+6, y, 48):
                    bank.fixed(pos, pos+46, "logic_topic", tail=True)
                    slots += 1
                topics += 1
            elif y-x >= 36 and flag in (4, 5):
                bank.lines(x+4, y, flag, "logic_profile")
                profiles += 1
            else:
                require(y-x in (8, 12, 16, 20, 32, 36), f"unknown logic record at {x:#x}")
                layout += 1
    require((profiles, topics, slots, layout) == (190, 127, 806, 517), "logic record totals")
    return bank
