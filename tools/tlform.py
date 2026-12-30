"""The translator's form of a string, and back. script/*.json holds the build's codes; batches, pairs and chapter files
show this shorter form (tools/batches.py converts on read and write).

    [c1] [c2] ..      a run of effect codes ([c:..], [wait:..], [pause:..]): one alias a run
    [choice1] ..      [choice:XXXXXXXX]
    [v1=WORD]         [var:XXXX], the keyword the game draws there; the English writes [v1]
    [kw:N]word[/kw]   word[kw:N=word], a marked word
    ruby              dropped
    [n]               shown only where the Japanese breaks the line on purpose; tools/fit.py wraps the rest

Adapted from the DS version's tools/tlform.py."""
import functools
import re

RUN = re.compile(r"(?:\[(?:c|wait|pause):[^\]]*\]|\[c:[0-9a-f]{4}\])+")
CODE = re.compile(RUN.pattern + r"|\[choice:[^\]]*\]|\[var:[^\]]*\]")
RUBY = re.compile(r"\[/?rb[^\]]*\]")
MARK = re.compile(r"([^\[\]]*)\[kw:(\d+)=([^\]]*)\]")
DASH = re.compile("㊤㊥*㊦?|㊥+㊦?|㊦")  # the font's three dash segments
SHORT_LINE = 14  # characters of an article or profile line that ends early on purpose (a full one has 20 or more)
MESSAGE = ("msg", "choice")


def join_keyword(text):
    """word[kw:N=word] -> [kw:N]word[/kw]"""
    def turn(m):
        before, number, word = m.groups()
        return f"{before[:-len(word)]}[kw:{number}]{word}[/kw]" if word and before.endswith(word) else m[0]
    return MARK.sub(turn, text)


def reflow(text, box):
    """Drop the [n] that only wrap Japanese lines."""
    if box in ("db_body", "logic_profile"):
        out = []
        lines = [line.rstrip("㌻　") for line in text.split("[n]")]
        while lines and not lines[-1]:
            lines.pop()
        if box == "db_body":  # the blank guard row in front; the fitter puts both back
            while lines and not lines[0]:
                lines.pop(0)
        for i, line in enumerate(lines):
            out.append(line)
            following = lines[i + 1] if i + 1 < len(lines) else None
            if following is None:
                break
            ends = line == "" or following == "" or line[-1] in "。」』）！？" and len(line) <= SHORT_LINE
            if ends or box == "logic_profile" and i == 0:
                out.append("[n]")
        return "".join(out)
    if box not in MESSAGE or "[e]" in text and "[choice" not in text:
        return text

    def turn(m):
        before, after = text[:m.start()], text[m.end():]
        if not before or before.endswith(("[n]", "】", "[w]")) or \
                re.match(r"(?:\[c\d+\])*(?:\[n\]|\[choice|　|㌻|【|・|※)", after):
            return m[0]
        if after.startswith("「") or before.endswith("」"):  # a change of speaker, or from speech to narration
            return m[0]
        # two Latin words must not run together
        return " " if re.search(r"[ａ-ｚＡ-Ｚ]$", before) and re.match(r"[ａ-ｚＡ-Ｚ]", after) else ""
    return re.sub(r"\[n\]", turn, text)


@functools.lru_cache(None)
def aliases(jp):
    """[(alias, stored codes)] of a stored Japanese string, in order."""
    out, counts = [], {"c": 0, "choice": 0, "v": 0}
    for m in CODE.finditer(RUBY.sub("", jp)):
        kind = "choice" if m[0].startswith("[choice:") else "v" if m[0].startswith("[var:") else "c"
        counts[kind] += 1
        out.append((f"[{kind}{counts[kind]}]", m[0]))
    return out


def to_alias(text, table):
    pos = 0
    for alias, stored in table:
        at = text.find(stored, pos)
        if at < 0 and alias.startswith("[v"):  # the English may name two keywords the other way round
            at = text.find(stored)
        if at >= 0:
            text = text[:at] + alias + text[at + len(stored):]
            pos = at + len(alias)
    return text


def short(jp, box, word=lambda arg: "?"):
    """Stored Japanese -> translator's form. word: the keyword a [var:XXXX] argument draws."""
    text = to_alias(RUBY.sub("", jp), aliases(jp))
    for alias, stored in aliases(jp):
        if alias.startswith("[v"):
            text = text.replace(alias, f"{alias[:-1]}={word(stored[5:-1])}]", 1)
    return DASH.sub("──", reflow(join_keyword(text), box))


def short_en(en, jp):
    """Stored English -> translator's form, with the aliases of its Japanese."""
    return join_keyword(to_alias(en, aliases(jp)))


def expand(en, jp):
    """Translator's English -> stored form."""
    table = dict(aliases(jp))
    en = re.sub(r"\[(c\d+|choice\d+|v\d+)(?:=[^\]]*)?\]", lambda m: table.get(f"[{m[1]}]", m[0]), en)
    return re.sub(r"\[kw:(\d+)\]([^\[\]]*)\[/kw\]", r"\2[kw:\1=\2]", en)
