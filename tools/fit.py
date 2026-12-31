"""English text -> the lines and pages its box shows. Used by batches.py (as the width check) and the build.

A message is written as running text in the build's codes. Lines break at the window's pixels, and [np] marks where a
page is full: the build ends the message there and opens another. [n] forces a line break; every other code stays where
the translator put it. Window sizes: docs/boxes.tsv. Glyph bearings (tbl/bearings.json) are the game fonts' own.
The wrap follows the DS version's tools/insert.py."""
import functools
import json
import re

from paths import ROOT

BEARINGS = json.loads((ROOT / "tbl/bearings.json").read_text(encoding="utf-8"))
LINES = 4  # rows of the message window
NAME_CELLS = 8  # letters of a surname or given name in the English build (tools/english.py)
TOPIC = 45  # bytes of a logic topic's fixed slot in logic.dat
PREVIEW_BYTES = 91  # bytes of a save slot's preview in SAVE_HDR + 0x64 (tools/bootpatch.py)
CODE = re.compile(r"(\[[^\]]*\])")
BREAKS = ("[n]", "[w]", "[p]", "[np]", "[e]")
KEYWORD_END = re.compile(r"\[var:[^\]]*\](\[[^\]]*\])*$")
NAME_MARKS = "㌫㍊"  # an article draws the player's surname and given name for these
# boxes of script/*.json whose rows are not one fixed line
FLOWING = {"db_body": "db_body", "logic_profile": "logic_profile"}
METADATA = {"savedata", "xmb_title"}  # drawn by the console


# The English draws these smaller than the Japanese, or wider where the screen art is redrawn: {group: (pixels, percent)}.
# Every draw call passes its size as a step of 7.5% (75, 67, 60, 52, 45), docs/re/fonts.md; the build sets it
# (tools/bootpatch.py SIZES; tests/test_fit.py holds the two together, tools/screens.py looks at the screens).
MESSAGE = 67
# A message raises or lowers its own size from [c:00cd:SSxx] (SS: a signed step) to the next [c:00ce]; they nest,
# and every message starts at step 0. The build draws each step one lower (tools/bootpatch.py smaller()).
SIZE, SIZE_END = re.compile(r"\[c:00cd:([0-9a-f]{2})[0-9a-f]{2}\]"), "[c:00ce]"
ENGLISH = {
    "msg": (424, MESSAGE), "choice": (398, MESSAGE), "opening": (424, MESSAGE), "backlog": (444, MESSAGE),
    "preview": (450, MESSAGE), "highlight": (424, MESSAGE), "inline_keyword": (424, MESSAGE),
    "logic_profile": (442, 67), "logic_topic": (442, 60),
    "keyword": (400, 75),  # the logic board's answer list and slots grow with their widest name
    "credit": (200, 52),  # placed card by card with 057B commands (tools/english.py credits() moves what is too wide)
    "save_dialog": (410, 67), "shortcut": (176, 75), "system": (116, 60), "controls": (176, 75),
    "name_tab": (44, 60), "menu_item": (140, 67), "name_prompt": (430, 75),
    "chapter": (208, 52), "menu_confirm": (400, 75), "full_name": (400, 75), "new_music": (290, 75),
    "playing": (124, 60), "sound_title": (100, 45), "sound_unlock": (145, 45),  # the columns move with the redrawn background (bg9700)
}


class Fit(ValueError):
    """The English does not fit its box."""


@functools.cache
def boxes():
    """{group: (pixels, font, scale)} of docs/boxes.tsv."""
    out = {}
    for line in (ROOT / "docs/boxes.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        if line and not line.startswith("#"):
            group, _, limit, _, note = line.split("\t")
            face = note.split()[0]
            out[group] = int(limit), face[0], int(face[1:])
    return {**out, **{group: (room, out[group][1], scale) for group, (room, scale) in ENGLISH.items()}}


@functools.cache
def advance(char, face, scale):
    cell = 32 * scale // 100
    if not " " <= char <= "~":
        return cell
    left, right = BEARINGS[face][ord(char) - 32]
    return cell - int(left * scale / 100) - int(right * scale / 100)


def width(text, face="A", scale=MESSAGE):
    return sum(advance(c, face, scale) for c in text)


LINE, CHOICE = boxes()["msg"][0], boxes()["choice"][0]
BACKLOG, PREVIEW = boxes()["backlog"][0], boxes()["preview"][0]


def percent(step):
    """What a message's own size step draws at: the build takes one step off it."""
    step -= 1
    return 75 * (100 + (20 if step >= 0 else 10) * step) // 100


def resize(steps, code):
    """Apply a size code to the stack of open steps; any other code leaves it."""
    if m := SIZE.fullmatch(code):
        step = int(m[1], 16) - (256 if int(m[1], 16) >= 128 else 0)
        steps.append(step if -10 <= step <= 10 else steps[-1] if steps else 0)
    elif code == SIZE_END and steps:
        steps.pop()


def open_sizes(text):
    """The size codes of `text` still open at its end: a new message has to say them again."""
    open_ = []
    for code in CODE.findall(text):
        if SIZE.fullmatch(code):
            open_.append(code)
        elif code == SIZE_END and open_:
            open_.pop()
    return "".join(open_)


def name_width(scale):
    """The widest name the entry takes: every letter a full cell (kana)."""
    return NAME_CELLS * (32 * scale // 100)


def keyword_width(arg, words, scale=MESSAGE):
    """[var:XXXX] draws keyword XXXX between two fullwidth brackets. words: {argument: English}."""
    return 2 * advance("〔", "A", scale) + width(words.get(arg, "        "), "A", scale)


def code_width(code, words, scale):
    if code.startswith("[name:"):
        return name_width(scale)
    if code.startswith("[var:"):
        return keyword_width(code[5:-1], words, scale)
    return 0


def atoms(text, words):
    """Split at spaces: (pixels, text) of each unbreakable piece or space, or a break code alone (None, code). The
    words before a [kw:N=words] stay on one line: the game marks them by counting back from the code."""
    held, steps = {}, []
    for m in re.finditer(r"\[kw:\d+=([^\]]*)\]", text):
        if text[:m.start()].endswith(m[1]):
            held.update(dict.fromkeys(range(m.start() - len(m[1]), m.start())))
    out, piece, size, pos = [], "", 0, 0

    def flush():
        nonlocal piece, size
        if piece:
            out.append((size, piece))
        piece, size = "", 0

    for part in CODE.split(text):
        if part in BREAKS or part.startswith("[choice:") or part == "[/choice]":
            flush()
            out.append((None, part))
        elif part.startswith("[") and part.endswith("]"):
            resize(steps, part)
            piece += part
            size += code_width(part, words, percent(steps[-1] if steps else 0))
        else:
            scale = percent(steps[-1] if steps else 0)
            for i, char in enumerate(part):
                if char == " " and pos + i not in held:
                    flush()
                    out.append((width(" ", "A", scale), " "))
                else:
                    piece += char
                    size += width(char, "A", scale)
        pos += len(part)
    flush()
    return out


def sentence_end(piece):
    text = CODE.sub("", piece)
    return bool(re.search(r"[.!?][\"')]*$", text)) and text not in ("Dr.", "Mr.", "Mrs.", "Ms.", "No.", "St.")


def short_rest(pieces, room):
    """What is left before the next break fills less than one line: alone on a page it looks like a mistake."""
    total = 0
    for size, piece in pieces:
        if size is None:
            break
        total += size
    return total < room


def options(text, words, line=CHOICE):
    """The choices, each on as few rows as it needs: (text, rows)."""
    out, rows = [], 0
    for part in re.split(r"(\[choice:[^\]]*\].*?\[/choice\])", text):
        if part.startswith("[choice:"):
            head, body = re.match(r"(\[choice:[^\]]*\])(.*)", part).groups()
            body = wrap_message(body[:-9], words, line, 99)
            rows += body.count("[n]") + 1
            part = f"{head}{body}[/choice]"
        out.append(part)
    return "".join(out), rows


def fit_choice(text, words):
    """A question and its choices share the window's rows: the question turns the page until its end fits above them."""
    at = text.find("[choice:")
    if at < 0:
        raise Fit("no [choice] in a choice message")
    question, rest = text[:at], text[at:]
    rest, rows = options(rest, words)
    if rows >= LINES:
        raise Fit(f"the choices need {rows} rows, the window has {LINES} with the question")
    tail = re.search(r"(?:\[n\])?((?:\[(?!name:|var:|kw:)[^\]]*\])*)$", question)  # the break and codes before them
    question = question[:tail.start()]
    if question.endswith("[w]"):  # the question ends on a key press: the choices take a page of their own
        raise Fit("a [w] right before the choices")
    pages = wrap_message(question, words).split("[np]")
    free = LINES - rows
    if CODE.sub("", question) and pages[-1].count("[n]") + pages[-1].count("[w]") + 1 > free:
        sizes = open_sizes("".join(pages[:-1]))
        last = wrap_message(sizes + pages[-1].replace("[n]", " "), words, LINE, free)
        pages[-1:] = last[len(sizes):].split("[np]")
    return "[np]".join(pages) + ("[n]" if CODE.sub("", pages[-1]) or "[name:" in pages[-1] else "") + tail[1] + rest


def preview_metrics(piece, words):
    """(pixels at 67%, CP932 bytes in SAVE_HDR+0x64) of a dialogue piece on the save preview."""
    px, size = 0, 0
    for part in CODE.split(piece):
        if not part:
            continue
        if part.startswith("[") and part.endswith("]"):
            if part.startswith("[name:"):
                px += name_width(MESSAGE)
                size += 2 * NAME_CELLS
            elif part.startswith("[var:"):
                word = words.get(part[5:-1], "        ")
                px += keyword_width(part[5:-1], words, MESSAGE)
                size += len(f"〔{word}〕".encode("cp932"))
        else:
            px += width(part, "A", MESSAGE)
            size += len(part.encode("cp932"))
    return px, size


def wrap_message(text, words=None, line=LINE, lines=LINES, check_preview=None):
    """Break a message's lines and pages. Spaces that open a line the translator broke stay (they centre it)."""
    words = words or {}
    if check_preview is None:
        check_preview = line == LINE
    out, sizes, x, row, gap, spaces = [], [], 0, 1, 0, 0  # sizes: the pixels of each part of out
    px67, pbytes, gap67, gapbytes = 0, 0, 0, 0  # row 1 save-preview width (67%) and stored bytes

    def put(part, size=0):
        out.append(part)
        sizes.append(size)

    def newline(code):
        nonlocal x, row, gap, spaces, px67, pbytes, gap67, gapbytes
        x, gap, spaces = 0, 0, 0
        px67, pbytes, gap67, gapbytes = 0, 0, 0, 0
        if code in ("[n]", "[w]") and row == lines:
            code = "[np]"
        put(code)
        row = 1 if code in ("[np]", "[p]", "[e]") else row + 1

    def turn(at):
        """The message again with the page turned in front of piece at."""
        head = "".join(p for _, p in pieces[:at]).rstrip(" ")
        rest = "".join(p for _, p in pieces[at + (pieces[at][1] in ("[w]", "[n]")):]).lstrip(" ")
        return wrap_message(f"{head}[np]{rest}", words, line, lines, check_preview)

    pieces = atoms(text, words)
    soft, shut = [], False  # where `out` breaks a line only for want of room; the last piece ended in a keyword
    turned = 0  # first piece of this page
    ended, opened = None, 0  # piece after the page's last full sentence (from its second line on); first of this line
    for i, ((size, piece), (_, after)) in enumerate(zip(pieces, pieces[1:] + [(None, "")])):
        if size is None:
            # the player's press at a [w] may turn the page as well: better there than inside the next sentence
            ended = ended if piece == "[n]" else i if piece == "[w]" and row < lines else None
            opened = i + 1
            if piece in ("[np]", "[p]", "[e]") or piece == "[w]" and row >= lines:
                turned = i + 1
            if piece in ("[n]", "[w]") and row >= lines and not any(w for w, _ in pieces[i + 1:]):
                if piece == "[w]":  # only effects follow: they belong to this page, not to an empty one after it
                    put(piece)
            elif piece == "[n]" and row >= lines and ended is not None and \
                    any(w for w, _ in pieces[turned:ended]) and not sentence_end(pieces[i - 1][1]):
                return turn(ended)
            else:
                newline(piece)
            continue
        if piece == " ":
            gap, spaces = gap + size, spaces + 1
            if check_preview and row == 1:
                gap67 += advance(" ", "A", MESSAGE)
                gapbytes += 1
            continue
        if spaces == 1 and x and (piece.startswith("[var:") or shut):
            gap = spaces = gap67 = gapbytes = 0  # a keyword stands between fullwidth brackets, which bring half a cell of space of their own
        shut = bool(KEYWORD_END.search(piece))
        if size + (0 if x else gap) > line:  # a line's first word and the spaces that centre it
            raise Fit(f"{size + (0 if x else gap)} px word in a {line} px line: {piece}")
        p_w, p_b = preview_metrics(piece, words) if check_preview and row == 1 else (0, 0)
        too_wide_preview = check_preview and row == 1 and (
            px67 + gap67 + p_w > PREVIEW or pbytes + gapbytes + p_b > PREVIEW_BYTES
        )
        if x and (x + gap + size > line or too_wide_preview):
            if row == lines:  # the page is full: turn it where it reads best
                at = ended if ended is not None else opened if lines > 2 and short_rest(pieces[i:], line) else None
                if at is not None and any(w for w, _ in pieces[turned:at]):
                    return turn(at)
            soft.append(len(out))
            newline("[n]")
            opened = i
            turned = i if row == 1 else turned
        put(" " * spaces, gap)
        x, gap, spaces = x + gap + size, 0, 0
        if check_preview and row == 1:
            px67 += gap67 + p_w
            pbytes += gapbytes + p_b
            gap67 = gapbytes = 0
        put(piece, size)
        if row >= 2 and sentence_end(piece) and after == " ":
            ended = i + 1
    out = company(out, sizes, soft, line)
    total = 0
    for part, size in zip(out, sizes):  # what is shown, whatever the steps above did
        total = 0 if part in BREAKS else total + size
        if total > line or total > BACKLOG:
            raise Fit(f"a line of {total} px in a {min(line, BACKLOG)} px box: {part}")
    result = "".join(out)
    if check_preview:
        for page in result.split("[np]"):
            first = re.split(r"\[(?:n|w|p|e)\]", page, maxsplit=1)[0]
            w67, nb = preview_metrics(first, words)
            if w67 > PREVIEW:
                raise Fit(f"{w67} px first line in the {PREVIEW} px preview: {first}")
            if nb > PREVIEW_BYTES:
                raise Fit(f"{nb} bytes first line in the {PREVIEW_BYTES} B preview: {first}")
    return result


def company(out, sizes, soft, line):
    """No line of a single word at the end of a paragraph: the last word of the line above comes down to it. out: what
    wrap_message collected (spaces and pieces in turns), sizes: their pixels (moved along); soft: the places of its own
    [n]."""
    out = list(out)

    def has_text(part):
        return bool(CODE.sub("", part).strip()) or "[name:" in part or "[var:" in part

    for at in reversed(soft):
        if out[at] != "[n]":
            continue  # a page turn
        end = next((i for i in range(at + 1, len(out)) if out[i] in BREAKS), len(out))
        start = next((i + 1 for i in range(at - 1, -1, -1) if out[i] in BREAKS), 0)
        above = [i for i in range(start, at) if has_text(out[i])]
        below = [i for i in range(at + 1, end) if has_text(out[i])]
        if len(below) == 1 and len(above) >= 4 and out[above[-1] - 1] == " " \
                and sizes[above[-1]] + sizes[above[-1] - 1] + sizes[below[0]] < line:
            space = sizes[above[-1] - 1]
            out[at], sizes[at] = " ", space
            out[above[-1] - 1], sizes[above[-1] - 1] = "[n]", 0
    return out


def wrap_lines(text, box):
    """[n]-separated lines of a box that draws stored lines."""
    line, face, scale = boxes()[box]
    space = width(" ", face, scale)
    out = []
    for paragraph in text.split("[n]"):
        current, x = [], 0
        for word in paragraph.split(" "):
            marks = sum(word.count(mark) for mark in NAME_MARKS)
            size = width("".join(c for c in word if c not in NAME_MARKS), face, scale) + name_width(scale) * marks
            if size > line:
                raise Fit(f"{size} px word in a {line} px line: {word}")
            if current and x + space + size > line:
                out.append(" ".join(current))
                current, x = [], 0
            x += size + (space if current else 0)
            current.append(word)
        out.append(" ".join(current))
    return out


def profile(text, jp):
    """A logic profile keeps its record's line count: short ones are filled with empty lines."""
    lines = []
    for paragraph in text.split("[n]"):
        part = wrap_lines(paragraph, "logic_profile")
        if len(part) > 1 and " " not in part[-1] and " " in part[-2]:  # no lone last word: the one before joins it
            part[-2], word = part[-2].rsplit(" ", 1)
            part[-1] = f"{word} {part[-1]}"
        lines += part
    count = jp.count("[n]") + 1
    while len(lines) > count and "" in lines:
        lines.remove("")
    if len(lines) > count:
        raise Fit(f"{len(lines)} lines, the box holds {count}")
    return "[n]".join(lines + [""] * (count - len(lines)))


def fit(row, text, words):
    """The laid-out form of one English string in the build's codes. row: its script/*.json row."""
    import windows
    box = row["box"]
    if box == "choice":
        return fit_choice(text, words)
    if box == "msg":
        return wrap_message(text, words)
    if box == "db_body":
        return "[n]".join(["", *wrap_lines(text, "db_body"), ""])
    if box == "logic_profile":
        return profile(text, row["jp"])
    if box in METADATA:
        size = len(text.replace("[lf]", "\n").encode())
        if size > row["max"]:
            raise Fit(f"{size} bytes, the field holds {row['max']}")
        return text
    if box == "logic_topic" and len(text.encode("cp932")) > TOPIC:
        raise Fit(f"{len(text)} letters, a logic topic holds {TOPIC}")
    start = {**row, "start": int(row["id"].split(":")[1], 16)}
    for _, _, shown in windows.layouts({**start, "en": text}, {}):
        for group in windows.fields(start):
            room, face, scale = boxes()[group]
            for part in shown.split("\n"):
                if (size := width(part, face, scale)) > room:
                    raise Fit(f"{size} px in the {room} px {group} box: {part}")
    return text
