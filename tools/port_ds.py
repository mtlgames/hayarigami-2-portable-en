"""Carry the DS version's English over by matching the Japanese (decision D11).

    python -X utf8 tools/port_ds.py     work/tl/port.tsv      id<TAB>English, lines that need no judgement
                                        work/tl/port_ask.tsv  id<TAB>reason<TAB>Japanese<TAB>draft from the DS English

Both games hold the same story, cut into messages differently. Each DS file becomes one stream of Japanese characters
with its codes at their places and an English piece between two codes; a PSP message is a range of that stream.
Reads ../hayarigami-2-ds-toshidensetsu-kaii-jiken-en, writes only work/tl/. Texts are in the translator's form."""
import bisect
import importlib.util
import json
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher

import tlform
from paths import ROOT

DS = ROOT.parent / "hayarigami-2-ds-toshidensetsu-kaii-jiken-en"
STORY = ("opening", "episode0", "episode1", "episode2", "episode3", "ex_domyouji", "ex_kagome", "ex_kogure",
         "ex_newstory", "ex_yuuka", "sukima")
TOKEN = re.compile(r"\[[^\]]*\]")
SAME_BOX = {"db_body": "occult_body", "db_title": "occult_title", "chapter": "db_chapter"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ds_form = load("ds_tlform", DS / "tools/tlform.py")


def table(stem):
    """Rows of one DS script file as dicts."""
    head, *lines = (DS / f"script/{stem}.tsv").read_text(encoding="utf-8").splitlines()
    names = head.split("\t")
    return [dict(zip(names, line.split("\t"))) for line in lines if line]


def norm(text):
    """What must agree: the characters, not blanks, dash lengths or the width of a mark."""
    text = re.sub("[　 ㌻㌦]", "", text)
    text = re.sub("[㊤㊥㊦─―]+", "─", text)
    return text.translate(str.maketrans("?!", "？！"))


def plain(jp, words):
    """Japanese without layout codes; a name is one private character, a drawn keyword its Japanese."""
    jp = tlform.RUBY.sub("", jp)
    jp = re.sub(r"\[name:(\d)\]", lambda m: chr(0xE000 + int(m[1])), jp)
    jp = re.sub(r"\[var:(\w+)\]", lambda m: words.get(m[1], "〓"), jp)
    jp = re.sub(r"([^\[\]]*)\[kw:\d+=[^\]]*\]", r"\1", jp)
    return norm(TOKEN.sub("", jp))


def is_structure(token):
    return not re.match(r"\[(?:n\]|name:|var:|v\d|/?kw)", token)


def pieces(text):
    """[(piece, code after it or "")]: text cut at its structure codes."""
    out, last = [], 0
    for m in TOKEN.finditer(text):
        if is_structure(m[0]):
            out.append((text[last:m.start()], m[0]))
            last = m.end()
    return out + [(text[last:], "")]


class Stream:
    """All DS messages end to end."""

    def __init__(self, words):
        self.jp, self.cuts, self.en, self.codes, self.rows = [], [0], [], [], []
        size = 0
        for stem in STORY:
            for row in table(stem):
                if row["box"] != "msg":
                    continue
                jp = tlform.to_alias(tlform.RUBY.sub("", row["jp"]), tlform.aliases(row["jp"]))
                jp = re.sub(r"\[v(\d+)\]", lambda m, r=row: dict(tlform.aliases(r["jp"]))[f"[v{m[1]}]"], jp)
                en = tlform.to_alias(row["en"], tlform.aliases(row["jp"]))
                en = re.sub(r"\[v(\d+)\]", lambda m, r=row: dict(tlform.aliases(r["jp"]))[f"[v{m[1]}]"], en)
                a, b = pieces(jp), pieces(en)
                if [c for _, c in a] != [c for _, c in b]:
                    print(f"{row['id']}: codes of the DS row differ, left out")
                    a, b = [("", "")], [("", "")]
                for (left, code), (right, _) in zip(a, b):
                    text = plain(left, words)
                    size += len(text)
                    self.jp.append(text)
                    self.cuts.append(size)
                    self.en.append(right)
                    self.codes.append(code or "[M]")
                    self.rows.append(row["id"])
                self.codes[-1] = "[M]"
            self.jp.append("\n")  # no match across files
            size += 1
            self.cuts.append(size)
            self.en.append("")
            self.codes.append("[M]")
            self.rows.append("")
        self.text = "".join(self.jp)

    def find(self, text):
        out, at = [], self.text.find(text)
        while at >= 0 and len(out) < 4000:
            out.append(at)
            at = self.text.find(text, at + 1)
        return out


def locate(stream, texts):
    """The place of every PSP message in the stream (None: not there whole), keeping to the DS order where a line
    occurs often: a shortest path in which going straight on is free and jumping costs."""
    states = {0: (0.0, None)}  # end position -> (cost, link)
    chain = []
    for text in texts:
        found = stream.find(text) if text else []
        if not found:
            chain.append(None)
            continue
        best_end, (best, _) = min(states.items(), key=lambda s: s[1][0])
        new = {}
        ends = sorted(states)
        for at in found:
            choice = (best + 6.0, best_end)
            i = bisect.bisect_right(ends, at)
            for end in ends[max(0, i - 6):i]:
                gap = at - end
                if gap < 4000:
                    choice = min(choice, (states[end][0] + (gap and 1 + gap / 1000), end))
            for end in ends[i:i + 3]:  # a little back: a branch told twice
                if end - at < 4000:
                    choice = min(choice, (states[end][0] + 3 + (end - at) / 1000, end))
            new[at + len(text)] = choice
        chain.append((len(text), {e: link for e, (_, link) in new.items()}))
        states = new
    out = [None] * len(texts)
    end = min(states.items(), key=lambda s: s[1][0])[0]
    for i in range(len(texts) - 1, -1, -1):
        if chain[i]:
            size, links = chain[i]
            out[i] = end - size
            end = links[end]
    return out


SENTENCE = re.compile(r"""(?:[.!?]|--)["')]*(?=\s|$|["'])""")


def split_english(en, jp, at):
    """(left, right, sure) of an English piece cut where its Japanese is cut after `at` characters: at the sentence
    end that has as many sentences before it, else at the nearest one by length."""
    if not en.strip():
        return en, "", True
    if at <= 0:
        return "", en, True
    if at >= len(jp):
        return en, "", True
    enders = [m.end() for m in re.finditer("[。？！…─]+[」』）]*", jp)]
    ends = [m.end() for m in SENTENCE.finditer(en) if m.end() < len(en.rstrip())]
    inner = [e for e in enders if e < len(jp)]
    if at in inner and len(inner) == len(ends):
        cut, sure = ends[inner.index(at)], True
    elif ends and at in inner:
        cut, sure = min(ends, key=lambda e: abs(e / len(en) - at / len(jp))), False
    else:
        spaces = [m.start() for m in re.finditer(" ", en)]
        if not spaces:
            return en, "", False
        cut, sure = min(spaces, key=lambda e: abs(e / len(en) - at / len(jp))), False
    return en[:cut], en[cut:].lstrip(), sure


def joint(left, right):
    """Between two English pieces the PSP keeps in one paragraph."""
    if not left.strip() or not right.strip() or left.endswith(("[n]", " ")):
        return ""
    if re.search(r"""["']$""", left.rstrip()) and re.match(r"""["']""", right.lstrip()):
        return "[n]"
    if left.count('"') % 2 == 0 and (right.lstrip().startswith('"') or left.rstrip().endswith('"')):
        return "[n]"
    return " "


def compose(stream, at, row, words, english):
    """(English in the translator's form, [reasons it needs a look])."""
    jp = tlform.to_alias(tlform.RUBY.sub("", row["jp"]), tlform.aliases(row["jp"]))
    jp = re.sub(r"\[v(\d+)\]", lambda m: dict(tlform.aliases(row["jp"]))[f"[v{m[1]}]"], jp)
    cuts, pos, why = [], at, []
    for text, code in pieces(jp):
        pos += len(plain(text, words))
        cuts.append((pos, code))
    end = pos
    i = bisect.bisect_right(stream.cuts, at) - 1
    while i and stream.cuts[i] == at and stream.jp[i - 1] == "" and stream.codes[i - 1] != "[M]":
        i -= 1  # empty pieces between two codes at the very start hold English layout
    out, wanted = "", [c for c in cuts if c[1]]
    rest, start = stream.en[i], stream.cuts[i]
    if at > start:
        _, rest, sure = split_english(rest, stream.jp[i], at - start)
        start = at
        if not sure:
            why.append("starts inside a DS sentence")
    source = stream.jp[i][start - stream.cuts[i]:]
    while True:
        stop = start + len(source)
        # codes of the PSP message inside this piece
        while wanted and wanted[0][0] < stop:
            place, code = wanted.pop(0)
            head, rest, sure = split_english(rest, source, place - start)
            if not sure:
                why.append(f"{code} inside a DS sentence")
            out += head.rstrip() + code
            source, start = source[place - start:], place
        if end < stop:
            head, _, sure = split_english(rest, source, end - start)
            if not sure:
                why.append("ends inside a DS sentence")
            out += head.rstrip()
            break
        out += rest
        code = stream.codes[i]
        i += 1
        if stop == end and (code == "[M]" or i >= len(stream.en) or stream.jp[i] or not wanted):
            out += "".join(c for _, c in wanted)
            break
        here = []
        if not stream.jp[i] and stream.cuts[i + 1] == stop and stream.codes[i] != "[M]" and wanted \
                and wanted[0][0] == stop and len(wanted) > 1 and wanted[1][0] == stop:
            here = [wanted.pop(0)[1]]  # several codes at one place: keep the English between them
        else:
            while wanted and wanted[0][0] == stop:
                here.append(wanted.pop(0)[1])
        rest, source, start = stream.en[i], stream.jp[i], stop
        if here:
            out = out.rstrip() + "".join(here) if "[w]" in here else out + "".join(here)
        elif code in ("[w]", "[M]", "[p]", "[e]"):
            out += joint(out, rest)
            rest = rest.lstrip()
    return finish(out, row, words, english, why)


def finish(en, row, words, english, why):
    """Name the drawn and marked words as this game's row has them."""
    table_ = tlform.aliases(row["jp"])
    drawn = [(alias, code[5:-1]) for alias, code in table_ if alias.startswith("[v")]

    def draw(m):
        for i, (alias, arg) in enumerate(drawn):
            if arg == m[1]:
                del drawn[i]
                return alias
        why.append(f"no {words.get(m[1])} code here")
        return english.get(m[1], "?")
    en = re.sub(r"\[var:(\w+)\]", draw, en)
    if drawn:
        why.append(f"must draw {[f'{a} {words.get(b)}' for a, b in drawn]}")
    marked = re.findall(r"\[kw:(\d+)", row["jp"])
    for number in set(re.findall(r"\[kw:(\d+)\]", en)) - set(marked):
        en = re.sub(rf"\[kw:{number}\](.*?)\[/kw\]", r"\1", en)
    for number in marked:
        if f"[kw:{number}]" not in en:
            why.append(f"must mark [kw:{number}]")
    en = re.sub(r"(\[n\])+(?=\[[pwe]\])|(?<=\[w\])(\[n\]|\s+(?=\S))+", "", en) if "[e]" not in en else en
    effects = r"((?:\[c\d+\])+)"
    if "[e]" not in en:
        # a DS key press the PSP lacks stood beside these effects; and no blank opens a line
        en = re.sub(rf"""([.!?]"){effects}(?=")""", r"\1\2[n]", en)
        en = re.sub(rf"""([a-z][.!?]+['"]?){effects}(?=['"]?[A-Z.])""", r"\1\2 ", en)
        if not re.search(r"\[[wp]\](?:\[[^\]]*\])*[　 ㌻]", row["jp"]):
            en = re.sub(rf"(\[w\]){effects} +", r"\1\2", en)
        if re.match(r"(?:\[[^\]]*\])*[　 ㌻]", row["jp"]) is None:
            en = re.sub(rf"^{effects} +", r"\1", en)
    en = en.replace("é", "e")
    short = tlform.short(row["jp"], row["box"])
    want = [t for t in TOKEN.findall(re.sub(r"\[(v\d+)=[^\]]*\]", r"[\1]", short)) if is_structure(t)]
    have = [t for t in TOKEN.findall(en) if is_structure(t)]
    if want != have:
        why.append("codes differ")
    if en.count('"') % 2 and (row["jp"].count("「") == row["jp"].count("」")):
        why.append("odd quotes")
    return en, why


def near(stream, texts, places, i):
    """English of the DS passage nearest to a PSP message that the DS version words differently."""
    before = next((places[j] + len(texts[j]) for j in range(i - 1, max(-1, i - 40), -1) if places[j] is not None), None)
    after = next((places[j] for j in range(i + 1, min(len(texts), i + 40)) if places[j] is not None), None)
    if before is None and after is None:
        return ""
    lo = before if before is not None else max(0, after - 400)
    hi = after if after is not None and lo <= after < lo + 1500 else lo + 400
    a, b = bisect.bisect_right(stream.cuts, lo) - 1, bisect.bisect_left(stream.cuts, hi)
    best = [(SequenceMatcher(None, texts[i], stream.jp[k], autojunk=False).ratio(), k) for k in range(a, b)
            if stream.jp[k]]
    keep = sorted(k for r, k in best if r > 0.25)
    return " / ".join(stream.en[k] for k in keep[:12]) if keep else ""


def keyword_maps():
    """{var argument: Japanese} and {var argument: English} of the shared keyword list."""
    rows = json.loads((ROOT / "script/keyword.json").read_text(encoding="utf-8"))
    ds = {row["jp"]: row["en"] for row in table("keyword") if row["box"] == "keyword"}
    from extract import originals
    from textfmt import u16, u32
    raw = originals()[2]["keyword.dat"]
    by_start = {int(r["id"].split(":")[1], 16): r["jp"] for r in rows}
    jp = {raw[i:i + 2].hex(): by_start[u32(raw, i + 4)] for i in range(4, 4 + 28 * u32(raw), 28) if u16(raw, i)}
    return jp, {k: ds.get(v, "?") for k, v in jp.items()}


def main():
    words, english = keyword_maps()
    stream = Stream(words)
    done, ask, count = [], [], Counter()
    story, other = [], []
    for path in sorted((ROOT / "script").glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["status"] != "data":
                (story if row["box"] in tlform.MESSAGE else other).append(row)
    texts = [plain(r["jp"], words) for r in story]
    places = locate(stream, texts)
    for i, (row, at) in enumerate(zip(story, places)):
        if at is None:
            en, why = near(stream, texts, places, i), ["different text"]
        else:
            en, why = compose(stream, at, row, words, english)
        count["story ask" if why else "story done"] += 1
        (ask if why else done).append((row, en, why))

    lists = defaultdict(list)
    for path in sorted((DS / "script").glob("*.tsv")):
        for r in table(path.stem):
            if r["box"] != "msg":
                lists[plain(r["jp"], words)].append((r["box"], r["en"], r["jp"]))
    bodies = [(plain(r["jp"], words), r["en"]) for r in table("occult") if r["box"] == "occult_body"]
    for row in other:
        key = plain(row["jp"], words)
        same = lists.get(key, [])
        same = [s for s in same if s[0] == SAME_BOX.get(row["box"], row["box"])] or same
        if same and key:
            en, why = same[0][1], []
            if row["box"] == "db_body":  # what the DS row stored as wrapped lines is running text here
                en = ds_form.short_en(en, same[0][2])
        elif row["box"] == "db_body":
            score, en = max((SequenceMatcher(None, key, k, autojunk=False).quick_ratio(), e) for k, e in bodies)
            why = [f"different text, nearest DS article {score:.2f}"]
        else:
            en, why = "", ["not in the DS version"]
        count[f"{row['box']} {'ask' if why else 'done'}"] += 1
        (ask if why else done).append((row, en, why))

    folder = ROOT / "work/tl"
    folder.mkdir(parents=True, exist_ok=True)
    fixes = {}  # lines reworded for this game's boxes
    for path in sorted(folder.glob("port_fix*.tsv")):
        fixes.update(line.split("\t", 1) for line in path.read_text(encoding="utf-8").splitlines())
    lines = [f"{r['id']}\t{fixes.get(r['id'], en).replace('é', 'e')}\n" for r, en, _ in done]
    # the keywords first: messages draw them, so their widths must be known
    (folder / "port_keywords.tsv").write_text("".join(x for x in lines if x.startswith("keyword")),
                                              encoding="utf-8", newline="\n")
    (folder / "port.tsv").write_text("".join(x for x in lines if not x.startswith("keyword")),
                                     encoding="utf-8", newline="\n")
    (folder / "port_ask.tsv").write_text("".join(
        f"{r['id']}\t{'; '.join(why)}\t{tlform.short(r['jp'], r['box'], lambda a: words.get(a, '?'))}\t{en}\n"
        for r, en, why in ask), encoding="utf-8", newline="\n")
    for name, n in sorted(count.items()):
        print(f"{n:6} {name}")
    reasons = Counter(re.sub(r"\[.*?\]|\d.*", "", w) for _, _, why in ask for w in why)
    print(reasons.most_common())


if __name__ == "__main__":
    main()
