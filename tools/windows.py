"""Build the as-drawn inventory. Pixel advances round each bearing independently."""
import re
from collections import Counter, defaultdict
from functools import lru_cache
from struct import unpack_from

import story
from paths import ROOT
from textfmt import require, u16, u32

BOXES = ROOT / "docs/boxes.tsv"
# The firmware owns these fields. Their limits are UTF-8 bytes, never game pixels.
METADATA = {"savedata", "xmb_title"}


def metrics(ftd, scale):
    @lru_cache(None)
    def advance(c):
        if c == "　":  # widest ordinary keyboard glyph before trimming
            return 32*scale//100
        if c in "〔〕":
            return 32*scale//100
        if c == " ":
            left = right = 10
        else:
            require("!" <= c <= "~", f"unmapped: {c}")
            left, right = unpack_from("bb", ftd, 2+(ord(c)-32)*2)
            if c == "\\":
                left, right = unpack_from("bb", ftd, 2+(ord("/")-32)*2)
        return int(32*scale/100)-int(left*scale/100)-int(right*scale/100)
    return lambda text: sum(map(advance, text))


def fields(row):
    """One row can constrain several screens. Route on original bank and offset."""
    box, a = row["box"], row["start"]
    if row["id"].startswith("story:"):
        if box == "credit" and row["label"] >= 10000:
            return ["verification"]
        return [box]
    if box == "confirm":
        return ["yes_no"]
    if box == "name_prompt":
        return ["name_confirm"]
    if box == "menu_prompt":
        return ["name_prompt" if a < 0x836d0 else "full_name" if a == 0x836d0 else "menu_confirm"]
    if box == "name_ui":
        return ["slot_name" if a == 0x8355c else "name_cell" if a <= 0x83520 else "name_ui"]
    if box == "default_name":
        return [box, "name_cell"]
    if box == "save_slot":
        return ["system" if a >= 0x7fd54 else "slot_no" if a == 0x7fd2c else box]
    if box == "logic_ui":
        return ["logic_mode" if a in (0x808d4, 0x8091c, 0x80954, 0x80978, 0x80984) else box]
    if box == "shortcut":
        return [box, "keyconfig"]
    if box == "sound_title":
        return [box, "playing"]
    if box == "keyword":
        return [box, "inline_keyword"]
    if box == "sound_ui" and a == 0x854a8:
        return ["sound_unlock"]
    if box == "menu_heading":
        return ["save_chapter" if a in (0x83564, 0x83588) else "preview"]
    if box == "scenario_select":
        return ["save_chapter" if a == 0x7fc98 else "preview"]
    return [box]


def display(row, values, target):
    text = row[target]
    box = row["box"]
    if box in ("msg", "choice"):
        def token(m):
            tag, args = m.groups()
            if tag in story.LINES or tag in ("choice", "/choice"):
                return "\n"
            if tag == "name":
                return "　"*5 if target == "en" else ("風海", "純也")[int(args)]
            if tag == "var":
                ident = int.from_bytes(bytes.fromhex(args), "little")
                return "〔"+values[ident][target]+"〕"
            return ""
        return story.TOKEN.sub(token, text)
    if box in ("db_body", "logic_profile"):
        return text.replace("[n]", "\n")
    if box == "name_ui":
        text = text.replace("%s", "　"*5)
    if box == "scenario_select":
        for number in ("999", "59", "59"):
            text = text.replace("%s", number, 1)
    return text.replace("[lf]", "\n").replace("%s", "9999")


def layouts(row, values):
    jp, en = (display(row, values, k) for k in ("jp", "en"))
    if row["box"] not in ("msg", "choice"):
        for field in fields(row):
            yield field, jp, en
        return
    if row["box"] == "choice":
        def split(target):
            question, answers = row[target].split("[choice:", 1)
            return (display({**row, target: question}, values, target),
                    display({**row, target: "[choice:"+answers}, values, target))

        jp_prompt, jp_options = split("jp")
        en_prompt, en_options = split("en")
        yield "msg", jp_prompt, en_prompt
        yield "choice", jp_options, en_options
    elif row["label"] == 1:
        yield "opening", jp, en
    else:
        yield "msg", jp, en
    yield "backlog", jp, en
    yield "preview", jp.split("\n")[0], en.split("\n")[0]
    for kind, regex in (("ruby", r"\[rb:([^]]*)\]"), ("highlight", r"\[kw:\d+=([^]]*)\]")):
        if re.search(regex, row["jp"]):
            yield kind, "\n".join(re.findall(regex, row["jp"])), "\n".join(re.findall(regex, row["en"]))


def export(banks, original, work):
    """Validate all widths from original font tables and export for the skill's gate."""
    raw = original["keyword.dat"]
    by_start = {r["start"]: r for r in banks["keyword"]}
    values = {u16(raw, i): by_start[u32(raw, i+4)] for i in range(32, 4+28*u32(raw), 28)}
    widths = {}
    for line in BOXES.read_text(encoding="utf8").splitlines()[1:]:
        if not line or line.startswith("#"):
            continue
        group, wrap, limit, shot, note = line.split("\t")
        require(group not in widths and wrap == "px", group)
        font = note.split()[0]
        require(font[0] in "AB" and int(limit) > 0, group)
        widths[group] = int(limit), metrics(original["Font"+font[0]+".ftd"], int(font[1:]))
    errors = Counter()
    worst = defaultdict(int)
    used = set()
    with (work/"text.tsv").open("w", encoding="utf8", newline="\n") as out:
        print("id\tgroup\tjp\ten", file=out)
        for rows in banks.values():
            for row in rows:
                if row["box"] in METADATA:
                    continue
                for i, (group, jp, en) in enumerate(layouts(row, values)):
                    ident = row["id"] + (f"#{i+1}" if i else "")
                    used.add(group)
                    limit, measure = widths[group]
                    width = max(map(measure, en.split("\n")))
                    if width > limit:
                        errors[group] += 1
                        if width > worst[group]:
                            worst[group] = width
                            print(f"{ident} {group} {width}>{limit}: {en[:60]!r}")
                    print(ident, group, jp.replace("\n", r"\n"), en.replace("\n", r"\n"),
                          sep="\t", file=out)
    require(not errors, f"overflow {errors}")
    require(used == set(widths), f"unmapped boxes {set(widths)-used}")
