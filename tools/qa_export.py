"""Export build/text.tsv (for boxes.py and qa_gate.py --export) and build/strings.tsv (for textcover.py).

    python -X utf8 tools/qa_export.py [--out build]

`text.tsv`: id<TAB>group<TAB>jp<TAB>en across every active row of script/*.json (via tools/windows.py).
`strings.tsv`: id<TAB>hex_addr using real built addresses where the game reads them (built story.dat offset for
story:, relocated BOOT.BIN virtual address for boot:, bank-tagged offsets for chapter/keyword/logic/occult/sfo)."""
import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import english  # noqa: E402
import extract  # noqa: E402
import romdiff  # noqa: E402
import story  # noqa: E402
import windows  # noqa: E402
from paths import BUILD, ROOT  # noqa: E402
from system_text import BASE  # noqa: E402
from textfmt import u16, u32  # noqa: E402

BANK_TAG = {
    "chapter": 0x20000000,
    "keyword": 0x30000000,
    "logic": 0x40000000,
    "occult": 0x50000000,
    "sfo": 0x60000000,
}


def built_story_offsets(source_story, rows):
    """Map each story: id to its built offset (or enclosing 0x0003 message offset for msg/choice) in built story.dat."""
    ordered = sorted(rows, key=lambda r: r["start"])
    out_len = 0
    pos = 0
    mapped = {}
    story_dat = bytearray(source_story)
    english.credits(story_dat, ordered)
    src = bytes(story_dat)
    for row in ordered:
        a, b = row["start"], int(row["end"], 16)
        out_len += a - pos
        built_a = out_len
        if row["box"] in ("msg", "choice"):
            msg_orig = int(row["msg"], 16)
            # If the message's 0x0003 header lies immediately before `a` (unchanged span), use built_a - (a - msg_orig)
            built_msg = built_a - (a - msg_orig) if msg_orig >= pos else built_a
            mapped[row["id"]] = built_msg
            chunk = english.message(row, src)
        else:
            mapped[row["id"]] = built_a
            chunk = english.special(row, src)
        out_len += len(chunk)
        pos = b
    return mapped


def built_boot_addrs(boot_writes_path, rows):
    """Map each boot: id to its built virtual address in BOOT.BIN (0x088XXXXX) using build/boot_writes.txt."""
    by_id = {}
    if boot_writes_path.exists():
        for at, _old, _new, by in romdiff.load_writes(str(boot_writes_path)):
            if by.startswith("strings:boot:"):
                by_id[by.removeprefix("strings:")] = BASE + at
    out = {}
    for row in rows:
        out[row["id"]] = by_id.get(row["id"], BASE + row["start"])
    return out


def export(out_dir=None):
    out_dir = Path(out_dir or BUILD.parent)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = english.banks()
    originals = extract.originals()[2]

    # 1. build/text.tsv
    raw_kw = originals["keyword.dat"]
    by_start = {r["start"]: r for r in rows["keyword"]}
    values = {u16(raw_kw, i): by_start[u32(raw_kw, i + 4)] for i in range(32, 4 + 28 * u32(raw_kw), 28)}
    text_lines = ["id\tgroup\tjp\ten\n"]
    for bank_rows in rows.values():
        for row in bank_rows:
            if row["box"] in windows.METADATA:
                continue
            for idx, (group, jp, en) in enumerate(windows.layouts(row, values)):
                ident = row["id"] + (f"#{idx + 1}" if idx else "")
                text_lines.append(f"{ident}\t{group}\t{jp.replace(chr(10), r'\\n')}\t{en.replace(chr(10), r'\\n')}\n")
    (out_dir / "text.tsv").write_text("".join(text_lines), encoding="utf-8", newline="\n")

    # 2. build/strings.tsv
    story_map = built_story_offsets(originals["story.dat"], rows["story"])
    boot_map = built_boot_addrs(out_dir / "boot_writes.txt", rows["boot"])
    str_lines = ["# id\taddr\n"]
    for bank in sorted(rows):
        for row in rows[bank]:
            rid = row["id"]
            if bank == "story":
                addr = story_map[rid]
            elif bank == "boot":
                addr = boot_map[rid]
            else:
                addr = BANK_TAG[bank] + row["start"]
            str_lines.append(f"{rid}\t{addr:08X}\n")
    (out_dir / "strings.tsv").write_text("".join(str_lines), encoding="utf-8", newline="\n")
    print(f"Exported {len(text_lines) - 1} text rows -> {out_dir / 'text.tsv'}, "
          f"{len(str_lines) - 1} string ids -> {out_dir / 'strings.tsv'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=BUILD.parent)
    export(ap.parse_args().out)
