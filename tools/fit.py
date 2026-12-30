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
CODE = re.compile(r"(\[[^\]]*\])")
BREAKS = ("[n]", "[w]", "[p]", "[np]", "[e]")
KEYWORD_END = re.compile(r"\[var:[^\]]*\](\[[^\]]*\])*$")
NAME_MARKS = "㌫㍊"  # an article draws the player's surname and given name for these
# boxes of script/*.json whose rows are not one fixed line
FLOWING = {"db_body": "db_body", "logic_profile": "logic_profile"}
METADATA = {"savedata", "xmb_title"}  # drawn by the console


# The English draws these smaller than the Japanese, or wider where the screen art is redrawn: {group: (pixels, percent)}.
# Every draw call passes its size as a step of 7.5% (75, 67, 60, 52, 45), docs/re/fonts.md; the build sets it.
MESSAGE = 67
ENGLISH = {
    "msg": (424, MESSAGE), "choice": (398, MESSAGE), "opening": (424, MESSAGE), "backlog": (444, MESSAGE),
    "preview": (450, MESSAGE), "highlight": (424, MESSAGE), "inline_keyword": (424, MESSAGE),
    "logic_profile": (442, 67), "logic_topic": (442, 60),
    "keyword": (200, 45),  # each name at the largest step that fits; seven need more than the 148 px of the list row
    "credit": (200, 52),  # placed card by card with 057B commands
    "save_dialog": (400, 60), "shortcut": (176, 67), "system": (116, 60), "controls": (176, 67),
    "name_tab": (44, 60), "menu_item": (140, 67), "name_prompt": (430, 60),
    "chapter": (208, 52), "menu_confirm": (400, 67), "full_name": (400, 67), "new_music": (290, 67),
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


SPACE = width(" ")
LINE, CHOICE = boxes()["msg"][0], boxes()["choice"][0]
NAME = NAME_CELLS * width("W")


def keyword_width(arg, words):
    """[var:XXXX] draws keyword XXXX between two fullwidth brackets. words: {argument: English}."""
    return 2 * advance("〔", "A", MESSAGE) + width(words.get(arg, "        "))


def code_width(code, words):
    if code.startswith("[name:"):
        return NAME
    if code.startswith("[var:"):
        return keyword_width(code[5:-1], words)
    return 0


def atoms(text, words):
    """Split at spaces: (pixels, text) of each unbreakable piece, a break code alone (None, code), or a space. The
    words before a [kw:N=words] stay on one line: the game marks them by counting back from the code."""
    held = {}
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
            piece += part
            size += code_width(part, words)
        else:
            for i, char in enumerate(part):
                if char == " " and pos + i not in held:
                    flush()
                    out.append((0, " "))
                else:
                    piece += char
                    size += width(char)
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
        total += size or SPACE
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
        pages[-1:] = wrap_message(pages[-1].replace("[n]", " "), words, LINE, free).split("[np]")
    return "[np]".join(pages) + ("[n]" if CODE.sub("", pages[-1]) or "[name:" in pages[-1] else "") + tail[1] + rest


def wrap_message(text, words=None, line=LINE, lines=LINES):
    """Break a message's lines and pages. Spaces that open a line the translator broke stay (they centre it)."""
    out, x, row, gap = [], 0, 1, 0

    def newline(code):
        nonlocal x, row, gap
        x, gap = 0, 0
        if code in ("[n]", "[w]") and row == lines:
            code = "[np]"
        out.append(code)
        row = 1 if code in ("[np]", "[p]", "[e]") else row + 1

    def turn(at):
        """The message again with the page turned in front of piece at."""
        head = "".join(p for _, p in pieces[:at]).rstrip(" ")
        rest = "".join(p for _, p in pieces[at + (pieces[at][1] in ("[w]", "[n]")):]).lstrip(" ")
        return wrap_message(f"{head}[np]{rest}", words, line, lines)

    pieces = atoms(text, words or {})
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
                    out.append(piece)
            elif piece == "[n]" and row >= lines and ended is not None and \
                    any(w for w, _ in pieces[turned:ended]) and not sentence_end(pieces[i - 1][1]):
                return turn(ended)
            else:
                newline(piece)
            continue
        if piece == " ":
            gap += SPACE
            continue
        if gap == SPACE and x and (piece.startswith("[var:") or shut):
            gap = 0  # a keyword stands between fullwidth brackets, which bring half a cell of space of their own
        shut = bool(KEYWORD_END.search(piece))
        if size > line:
            raise Fit(f"{size} px word in a {line} px line: {piece}")
        if x and x + gap + size > line:
            if row == lines:  # the page is full: turn it where it reads best
                at = ended if ended is not None else opened if lines > 2 and short_rest(pieces[i:], line) else None
                if at is not None and any(w for w, _ in pieces[turned:at]):
                    return turn(at)
            soft.append(len(out))
            newline("[n]")
            opened = i
            turned = i if row == 1 else turned
        out.append(" " * (gap // SPACE))
        x, gap = x + gap + size, 0
        out.append(piece)
        if row >= 2 and sentence_end(piece) and after == " ":
            ended = i + 1
    return "".join(company(out, soft, line))


def company(out, soft, line):
    """No line of a single word at the end of a paragraph: the last word of the line above comes down to it. out: what
    wrap_message collected (spaces and pieces in turns); soft: the places of its own [n]."""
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
        pair = "".join(out[i] for i in above[-1:] + below)
        size = width(CODE.sub("", pair)) + 160 * len(re.findall(r"\[(?:name|var):", pair)) + SPACE
        if len(below) == 1 and len(above) >= 4 and out[above[-1] - 1] == " " and size < line:
            out[at], out[above[-1] - 1] = " ", "[n]"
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
            size = width("".join(c for c in word if c not in NAME_MARKS), face, scale) + NAME * marks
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
