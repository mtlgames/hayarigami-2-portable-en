"""Extract PSP originals to script/*.json or verify them without touching translations."""
import argparse
import json
import re
from collections import defaultdict

import archives
import check_rom
import iso9660
import resident
import story
import system_text
from paths import ROM, ROOT
from textfmt import require


def originals():
    check_rom.check()
    with ROM.open("rb") as disc:
        index = {p.lstrip("/"): (lba*2048, size) for p, lba, size, _ in iso9660.listing(disc)}

        def read(name):
            pos, size = index["PSP_GAME/" + name]
            disc.seek(pos)
            return disc.read(size)

        boot = read("SYSDIR/BOOT.BIN")
        sfo = read("PARAM.SFO")
        start, size = archives.data_index(boot)[archives.NIS_INDEX]
        disc.seek(index["PSP_GAME/USRDIR/DATA.DAT"][0] + start)
        members = {f.name: f.data for f in archives.unpack_nis(disc.read(size))}
    return boot, sfo, members


def extract():
    boot, sfo, members = originals()
    yield "story", story.scenario(members["story.dat"], members["story.did"])
    for key, name, parse in (("occult", "OccultFile.dat", resident.occult),
                             ("logic", "logic.dat", resident.logic),
                             ("chapter", "Selecter.dat", resident.chapters),
                             ("keyword", "keyword.dat", resident.keywords)):
        bank = parse(members[name])
        kana = rb"(?:[\x82\x83][\x40-\x7e\x80-\xfc]){3,}" if key == "keyword" else (
            rb"(?:[\x7c\x7d][\x03-\xbf]){3,}")
        for match in re.finditer(kana, bank.raw):
            pos = match.start()
            require(bank.covered[pos] or pos in bank.unused,
                    f"unexplained kana in {name} at {pos:#x}")
        yield key, bank
    yield "boot", system_text.boot(boot)
    yield "sfo", system_text.sfo(sfo)


def inventory(lang="en"):
    banks = defaultdict(list)
    for key, bank in extract():
        ptrs = system_text.references(bank.raw, bank.entries) if key == "boot" else {}
        for entry in sorted(bank.entries, key=lambda e: e.start):
            row = entry.row(key, lang)
            if ptrs:
                row["refs"] = ptrs[entry.start]
            file = f"story_{entry.start // 0x80000:02d}" if key == "story" else key
            banks[file].append(row)
        print(f"{key:8} {len(bank.entries):6,} rows  {sum(bank.covered):9,} bytes roundtripped")
    return banks


def verify(rows, originals, lang, name):
    require(isinstance(rows, list) and len(rows) == len(originals), f"{name}: wrong row count")
    for row, source in zip(rows, originals):
        where = source["id"]
        require(isinstance(row, dict) and all(isinstance(row.get(k), str)
                                               for k in (lang, "notes", "status")),
                f"{where}: missing or invalid translation fields")
        for k, value in source.items():
            if k not in (lang, "notes", "status"):
                require(row.get(k) == value, f"{where}: {k} differs from original extraction")
        require((row["status"] == "data") == (source["status"] == "data"),
                f"{where}: changed data classification")
        require(row["status"] != "data" or not row[lang], f"{where}: translated data")


def run(folder, lang="en", check=False, force=False):
    require(re.fullmatch("[a-z]{2,3}", lang) and lang != "jp", "invalid target language")
    banks = inventory(lang)
    paths = {folder / (name + ".json"): rows for name, rows in banks.items()}
    if check:
        require(set(folder.glob("*.json")) == paths.keys(), f"{folder}: unexpected or missing script files")
    else:
        folder.mkdir(parents=True, exist_ok=True)
        if not force and any(path.exists() for path in paths):
            raise FileExistsError("script exists; use --check to verify or --force to discard translations")
    for path, rows in paths.items():
        if not check:
            path.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n",
                            encoding="utf8", newline="\n")
        verify(json.loads(path.read_text(encoding="utf-8-sig")), rows, lang, path.name)
    total = sum(map(len, banks.values()))
    data = sum(row["status"] == "data" for rows in banks.values() for row in rows)
    print(f"OK: {total:,} rows ({data:,} data) in {len(paths)} files verified against {ROM.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="verify the existing script, read-only")
    mode.add_argument("--force", action="store_true", help="overwrite existing translations")
    parser.add_argument("--lang", default="en", help="target language field (default en)")
    args = parser.parse_args()
    run(ROOT / "script", args.lang, args.check, args.force)
