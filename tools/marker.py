"""Build a signed, disposable English layout probe without editing script/."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import insert
import story
from paths import ROOT
from textfmt import require

ISO = ROOT / "build/marker.iso"
WORK = ROOT / "work/marker"
ABC = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
FILL = " The quick brown fox jumps over the lazy dog. "
LENGTH = dict(msg=36, choice=34, name_prompt=30, confirm=28, credit=11,
              logic_profile=30, logic_topic=22, keyword=13, family=5, given=5, sound_title=8,
              db_body=31, db_title=26, chapter=15, chapter_short=7)


def code(n):
    return (code(n//len(ABC)) if n >= len(ABC) else "") + ABC[n % len(ABC)]


def fill(key, size):
    if size == 0:
        return ""
    if size <= len(key)+1:
        return key.rjust(size, "0")[-size:]
    return ("[" + key + "]" + FILL*4)[:size].rstrip()


def message(row, key):
    key = key.zfill(4)
    if row["start"] == 0x67e0:
        # Unused developer test. Split away from [ so no tag can be formed.
        chars = "".join(insert.LETTERS) + "  A"
        return "[n]".join(chars[i:i+25] for i in range(0, len(chars), 25)) + "[p]"
    if row["start"] in (0x6830, 0x6870):
        # The tour plays these two developer test branches back-to-back.
        line = ("[0001] The quick brown fox jumps back." if row["start"] == 0x6830
                else "[0002] The quick brown fox jumps high!")
        return "[n]".join([line]*4)+"[p]"
    out = []
    line = []
    choice = False
    option = 0

    def flush():
        parts = sum(t is None for t in line)
        budget = LENGTH["choice" if option else "msg"]
        if parts > 3:
            budget = 32
        budget -= sum(11 if t.startswith("[name:") else 17 if t.startswith("[var:") else 0
                      for t in line if t)
        for t in line:
            if t is None:
                size = max(1, budget//parts)
                out.append(fill(ABC[option]+key[1:] if choice else key, size))
                budget -= size
                parts -= 1
            else:
                out.append(t)
        line.clear()

    pos = 0
    for m in story.TOKEN.finditer(row["jp"]):
        if m.start() > pos:
            line.append(None)
        tag = m[0]
        if m[1] in ("choice", "/choice", *story.LINES):
            flush()
            out.append(tag)
            if m[1] in ("choice", "/choice"):
                choice = m[1] == "choice"
                option += int(choice)
        elif m[1] == "rb":
            line.append(f"[rb:{key}]")
        elif m[1] == "kw":
            line.append(f"[kw:{m[2].split('=')[0]}={key}]")
        else:
            line.append(tag)
        pos = m.end()
    if pos < len(row["jp"]):
        line.append(None)
    flush()
    return "".join(out)


def marker(row, key):
    box = row["box"]
    if box in ("msg", "choice"):
        return message(row, key)
    if box in ("db_body", "logic_profile"):
        lines = row["jp"].split("[n]")
        return "[n]".join("" if box == "db_body" and i in (0, len(lines)-1)
                          else fill(key + "." + code(i), LENGTH[box]) for i in range(len(lines)))
    if box == "default_name":
        return {"純也": "JuN", "風海": "KaZ", "道明寺": "DoM", "秋彦": "AkI"}[row["jp"]]
    if box == "name_ui" and "%s" in row["jp"]:
        return "%s %s"
    if re.fullmatch("[０-９：－]+", row["jp"]):
        return unicodedata.normalize("NFKC", row["jp"])
    if box == "save_dialog" and row["start"] == 0x84b6c:
        return "       [L] The quick   "
    if box == "keyword" and key in ("4O", "4P", "66", "67", "68"):
        # Bracketed names share a line in story:2760a8 and story:40a21c.
        return fill(key, 7)
    if "max" not in row:
        return fill(key, LENGTH[box])
    utf = box in ("savedata", "xmb_title")
    size = row["max"] if utf else row["max"]//2
    suffix = "".join(re.findall(r"%[sd]|\[lf\]", row["jp"]))
    size -= sum((2 if utf else 1) if t.startswith("%") else 1
                for t in re.findall(r"%[sd]|\[lf\]", suffix))
    return fill(key, min(size, LENGTH.get(box, 31))) + suffix


def prepare():
    banks = defaultdict(list)
    counts = Counter()
    for path in sorted((ROOT / "script").glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf8")):
            if row["status"] == "data":
                continue
            bank, start = row["id"].split(":")
            row["start"] = int(start, 16)
            key = code(counts[row["box"]])
            counts[row["box"]] += 1
            row["key"] = key
            row["en"] = marker(row, key)
            banks[bank].append(row)
    require(sum(counts.values()) == 30050, "inventory changed")
    return banks


def tour(run):
    """Reuse only a complete, unchanged tour of the exact same signed disc."""
    root = ROOT / "tools/debug"
    out = WORK / "shots"
    stamp = out / "verified.sha256"
    from skill import SCRIPTS

    def fingerprint():
        with ISO.open("rb") as src:
            digest = hashlib.file_digest(src, "sha256")
        for path in [root/name for name in ("measure.py", "probe.py", "view.py", "warp.py", "plain_save.ini")] + [
                ROOT/"tools/marker.py", ROOT/"docs/boxes.tsv", ROOT/SCRIPTS/"psp.py",
                *sorted(out.glob("*.png")), *sorted(out.glob("*.txt"))]:
            digest.update(path.name.encode())
            digest.update(hashlib.sha256(path.read_bytes()).digest())
        return digest.hexdigest()

    if stamp.is_file() and stamp.read_text() == fingerprint():
        print("Reusing verified shots for unchanged image and tour")
        return
    run("tools/debug/measure.py")
    stamp.write_text(fingerprint(), encoding="ascii")


def check(banks):
    import extract
    import windows

    def run(*args):
        subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], cwd=ROOT,
                       stdin=subprocess.DEVNULL, check=True)

    with ThreadPoolExecutor(max_workers=2) as pool:
        shots = pool.submit(tour, run)
        smoke = pool.submit(run, "tools/skill.py", "emu.py", ISO, "--out", WORK/"smoke",
                            "--route-str", "1400 -;6 circle;500 -;6 circle;300 -", "--smoke")
        windows.export(banks, extract.originals()[2], WORK)
        shots.result()
        smoke.result()
    run("tools/skill.py", "boxes.py", WORK/"text.tsv", windows.BOXES, "--root", ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    banks = prepare()
    insert.image(banks, ISO)
    if args.check:
        check(banks)


if __name__ == "__main__":
    main()
