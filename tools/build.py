"""Build the English PSP image (tools/english.py). --verify-identity rebuilds the original unedited instead."""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

import check_rom
import iso9660
from archives import NIS_INDEX, pack_data, pack_nis, unpack_data, unpack_nis
from paths import BUILD, ROM

BOOT = "/PSP_GAME/SYSDIR/BOOT.BIN"
EBOOT = "/PSP_GAME/SYSDIR/EBOOT.BIN"
DATA = "/PSP_GAME/USRDIR/DATA.DAT"


def unpack_iso(image):
    """Read from the checked ISO, independent of any old work/iso extraction."""
    files = {}
    with image.open("rb") as src:
        for path, lba, size, _ in iso9660.listing(src):
            src.seek(lba * 2048)
            files[path] = src.read(size)
            if len(files[path]) != size:
                raise ValueError(f"short ISO read: {path}")
    return files


def repack(files):
    entries = unpack_data(files[BOOT], files.pop(DATA))
    members = unpack_nis(entries[NIS_INDEX])
    entries[NIS_INDEX] = pack_nis(members)
    elf, files[DATA] = pack_data(files[BOOT], entries)
    # The disc already includes the plain ELF. Preserve the original signed
    # executable only when rebuilding its DATA.DAT table yields that exact ELF.
    if elf != files[BOOT] or not files[EBOOT].startswith(b"~PSP"):
        raise ValueError("cannot reuse the signed EBOOT.BIN for this BOOT.BIN")
    files[BOOT] = elf
    print(f"Repacked {len(members)} NISPACK files, {len(entries)} DATA.DAT entries, "
          f"{len(files)} ISO files")


def verify_identity(original, rebuilt):
    """Compare through both EOFs and report the first differing disc offset."""
    digest = hashlib.sha1()
    chunk = 1024 * 1024
    with original.open("rb") as src, rebuilt.open("rb") as dst:
        while True:
            a, b = src.read(chunk), dst.read(chunk)
            if a != b:
                first = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                raise ValueError(f"identity mismatch at ISO offset {src.tell() - len(a) + first:#x}")
            if not a:
                break
            digest.update(b)
    return digest.hexdigest()


def build_identity(output):
    check_rom.check()
    files = unpack_iso(ROM)
    repack(files)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as scratch:
        image = Path(scratch) / output.name
        iso9660.patch(ROM, image, files)
        sha1 = verify_identity(ROM, image)
        image.replace(output)
    print(f"{output}: byte-identical ({output.stat().st_size:,} bytes, SHA-1 {sha1})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-identity", action="store_true",
                        help="rebuild and compare in a temporary directory, leaving build/ alone")
    if parser.parse_args().verify_identity:
        with TemporaryDirectory() as tmp:
            build_identity(Path(tmp) / BUILD.name)
    else:
        import english  # it imports this module
        english.image(BUILD)
