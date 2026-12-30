"""Who is on screen when a message starts, and the keywords a message draws: context for translators and reviewers.

The game draws no speaker names. Command 0899 N shows picture ciN (portraits are below 1000) and 08A6 clears it, so the
portrait is a hint: usually the speaker or the person the narrator is talking to. Read from the ROM once and kept in
work/stage.json; without the ROM every answer is empty. Picture numbers are the DS version's (tools/stage.py there)."""
import functools
import json
import os
import tempfile

from paths import ROM, ROOT

CACHE = ROOT / "work/stage.json"
PORTRAITS = {
    1: "Kogure (disguised)", 2: "Kogure", 3: "Kogure", 46: "Kogure", 47: "Kogure", 51: "Kogure",
    5: "Kagome", 6: "Kagome", 52: "Kagome", 10: "Yuuka", 11: "Yuuka", 15: "Suimei", 16: "Suimei", 53: "Suimei",
    20: "Hitomi", 21: "Hitomi", 25: "Indou", 30: "Sasaki", 335: "Sasaki", 35: "Ochiai", 36: "Ochiai",
    40: "Kazami", 50: "Kazami", 45: "Domyoji", 100: "Yukino", 101: "Yukino", 105: "Shizue Kozeki",
    110: "Kazuko Kozeki", 115: "Imamura", 120: "Kikokuji priest", 200: "Mai", 201: "Mai/Wakana?", 202: "Mai/Wakana?",
    205: "girl (past)", 206: "girl (past)", 207: "girl (past)", 210: "Soga", 215: "Nogami", 220: "Atsushi Miyamoto",
    225: "Kusakabe", 305: "Saeki", 310: "Hatsushiba", 315: "Seto", 320: "woman in black", 325: "Ando",
    330: "Iwanaga", 400: "Kakizaki", 405: "Tani", 410: "Nanahara", 415: "Aoyama", 420: "Otori", 425: "Onohara",
    430: "Fukui", 435: "Nireeda", 500: "Chizuru", 505: "Chizuru", 510: "grandmother", 515: "woman of the fire",
    520: "old woman", 600: "Misono", 601: "Misono", 602: "Misono", 605: "unknown man", 700: "Hosaka"}


def read():
    from extract import originals
    from textfmt import align, u16, u32
    members = originals()[2]
    st, raw = members["story.dat"], members["keyword.dat"]
    shown, pos, on_screen = "", u32(st), {}
    while pos < len(st):
        if st[pos] != 255:
            pos = st.index(255, pos)
            continue
        op, end = u16(st, pos + 2), pos + align(st[pos + 1])
        if op == 0x08A6:
            shown = ""
        elif op == 0x0899:
            number = u16(st, pos + 4)
            shown = PORTRAITS.get(number, "" if number < 1000 else shown)
        elif op == 0x0003 and shown:
            on_screen[f"{pos:06x}"] = shown
        pos = end
    words = {raw[i:i + 2].hex(): f"keyword:{u32(raw, i + 4):06x}"
             for i in range(4, 4 + 28 * u32(raw), 28) if u16(raw, i)}
    return {"screen": on_screen, "keywords": words}


@functools.cache
def data():
    if not CACHE.exists():
        if not ROM.exists():
            return {"screen": {}, "keywords": {}}
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        # checks start side by side: each writes its own file, and the cache appears only when it is whole
        with tempfile.NamedTemporaryFile("w", dir=CACHE.parent, prefix="stage.", suffix=".tmp", delete=False,
                                         encoding="utf-8") as f:
            json.dump(read(), f)
        try:
            os.replace(f.name, CACHE)
        except PermissionError:             # Windows: another job is reading the same text it has just put there
            os.unlink(f.name)
    return json.loads(CACHE.read_text(encoding="utf-8"))


def portrait(row):
    return data()["screen"].get(row.get("msg", ""), "")


@functools.cache
def _keyword_rows():
    rows = json.loads((ROOT / "script/keyword.json").read_text(encoding="utf-8"))
    return {r["id"]: r for r in rows}


def keyword(arg):
    """The Japanese keyword a [var:XXXX] draws."""
    row = _keyword_rows().get(data()["keywords"].get(arg))
    return row["jp"] if row else "?"


def keyword_english():
    """{argument: English} of every keyword."""
    rows = _keyword_rows()
    return {arg: rows[ident]["en"] for arg, ident in data()["keywords"].items() if ident in rows and rows[ident]["en"]}
