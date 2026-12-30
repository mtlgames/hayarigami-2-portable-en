# Disc image, DATA.DAT archive, NISPACK, and EBOOT/BOOT.BIN

Dump: `rom/Hayarigami 2 Portable.iso` (ULJS00149, disc version 1.02, 397,377,536 bytes, SHA-1 in `rom.sha1`).
Unpacked copy: `work/iso/`.

## Disc layout (verified: unpacked via `iso9660.py`)

| Path | Size (B) | Role |
|---|---|---|
| `PSP_GAME/PARAM.SFO` | 472 | XMB metadata (`TITLE` = `流行り神２ＰＯＲＴＡＢＬＥ`, 128-byte UTF-8 slot) |
| `PSP_GAME/ICON0.PNG` | 16,519 | XMB icon (144×80, title logo) |
| `PSP_GAME/PIC1.PNG` | 188,891 | XMB background (480×272, title logo) |
| `PSP_GAME/SND0.AT3` | 433,172 | XMB audio (ATRAC3+) |
| `PSP_GAME/SYSDIR/EBOOT.BIN` | 548,352 | Encrypted `~PSP` executable (`pyeboot.decrypt` -> exact match to `BOOT.BIN`) |
| `PSP_GAME/SYSDIR/BOOT.BIN` | 548,004 | Plain ELF left on disc (identical to decrypted `EBOOT.BIN`) |
| `PSP_GAME/SYSDIR/UPDATE/*` | 25.8 MB | Firmware 3.95 updater (untouched) |
| `PSP_GAME/USRDIR/DATA.DAT` | 264,896,512 | Main archive (1,538 entries, 0x8000-aligned, uncompressed) |
| `PSP_GAME/USRDIR/OP01.PMF` | 21,487,616 | Opening movie (PSMF H.264 480×272 29.97 fps, 2m29s, ATRAC3+ audio) |
| `UMD_DATA.BIN` | 48 | Disc identification |

## Identity build (verified by `tests/test_identity.py`)

`python -X utf8 tools/build.py --verify-identity` checks the pinned dump, reads all 12 files from it and writes
them back into a temporary copy using the local `tools/iso9660.py`. This preserves the UMD layout outside the files.
`tools/archives.py` regenerates the NISPACK directory, payloads and inter-file padding, then the outer DATA.DAT
and all 1,538 offset/size pairs in BOOT.BIN. NISPACK ends at the last byte of `wfm2.txp`. Its 9,200 trailing zero
bytes on disc belong to DATA.DAT and are excluded from entry 1537's size.

The builder keeps the original signed EBOOT.BIN only if the rebuilt BOOT.BIN matches the disc ELF. An edited ELF
will need a corresponding signed executable in the insertion build. The identity check compares both images
through EOF and reports the offset of the first difference.

## EBOOT.BIN / BOOT.BIN (verified: ELF parsed, `pyeboot.sign`/`decrypt` roundtrip passes)

- **Format:** Static `ET_EXEC` MIPS Allegrex ELF (`e_type = 2`, **zero relocations** — every `.rel.*` section has size 0).
- **Load mapping:** Single `PT_LOAD` segment (`p_offset = 0x54`, `p_vaddr = 0x08804000`, `p_filesz = 0x85730`, `p_memsz = 0x27ed80`, `rwx`). File offset to RAM virtual address: `vaddr = 0x08803FAC + file_off`.
  - `.text`: file `0x54..0x74360` (`0x08804000..0x0887830C`)
  - `.data`: file `0x755F4..0x85784` (`0x088795A0..0x08889730`)
  - `.bss`: `0x08889730..0x08A82D80` (2,070,096 B zero-initialized RAM)
- **Signing:** `pyeboot.sign(elf, out, "1")` produces a 548,352-byte `~PSP` EBOOT whose `pyeboot.decrypt` output matches `BOOT.BIN` byte-for-byte. Update `BOOT.BIN` or leave/sync per release rules (never ship a plain ELF as `EBOOT.BIN`).
- **Free space candidates (unverified — must prove via trap/watch before use, or extend ELF):**
  - Zero runs ≥ 256 B inside loaded file: `0x7507C` (1,400 B, `0x08879028`, inside `.rodata.sceNid` tail — likely unused padding), `0x83F99` (707 B, `0x08887F45`, inside `.data`).
  - Because `BOOT.BIN` is a static `ET_EXEC` with no relocations, appending a new `PT_LOAD` segment or growing `p_filesz` at the end of `.bss` (if needed for relocated UI strings or MIPS hooks) requires zero relocation fixups (guess; verify in phase 5).

## DATA.DAT container (verified: all 1,538 entries parsed, 0 non-zero gaps, loader disassembled at `0x08852AD0`)

- **Index location:** Hardcoded table in `BOOT.BIN` at file offset `0x76A20` (`vaddr 0x0887A9CC`), directly after `"DATA.DAT\0\0\0\0"` (`0x76A14`).
- **Table format:** 1,538 records of `(u32 offset, u32 size)`, little-endian, ending at `0x79A30`. Every entry offset is aligned to `0x8000` (32,768 bytes = 16 UMD sectors). All padding bytes between `offset + size` and the next entry's `offset` are `0x00` (verified across all 1,538 entries).
- **Dynamic RAM allocation (verified from disassembly at `0x08852AD0..0x08852BF8`):** The file manager (`0x08852AD0`) reads `offset` and `size` from `DATA.DAT_tbl[index]` and dynamically calls `memalign(0x40, size)` (`0x0880C0EC` / `0x0880BEE0`). No hardcoded size check or checksum exists on `DATA.DAT` entries.
- **Contents by entry index:**

| Index range | Count | Format | Contents |
|---|---:|---|---|
| `0` | 1 | TXP (`0x0002`, DXT5 256×256) | System icons (`Now Loading`, buttons, `ShortCut BOX`, red `済` stamp) |
| `1` | 1 | Zeroes (20,971,520 B) | UMD dummy padding file (10,240 zero sectors; all zeroes verified) |
| `2..21` | 20 | Custom ANM container | Full-screen/title/cutscene animations with embedded 4bpp/8bpp swizzled textures (title menu unselected labels in `[6]`, `ビデオ1` in `[8]`) |
| `22..30` | 9 | TXP pack (`u32 first, u32 count, (u32 id, u32 off)*count`) | Reasoning Logic board portraits, name plates, arrows, and place/topic cards (`[22]==[23]==[24]` byte-identical) |
| `31..41` | 11 | `TRP1` flowchart | Route-tree layout + identical 512×256 8bpp swizzled icon sheet (last `0x20400` B; no Japanese text) |
| `42..437` | 396 | TXP (DXT1, DXT5, 1× T4 `[437]`) | Backgrounds (`bg*`), indexed by `BOOT.BIN` table at `0x79A30` (`rid -> didx`) |
| `438..831` | 394 | TXP (DXT1, DXT5) | Character busts (`438..514`), scene CIs (`515..764`), logic topic headers (`765..800`), stamps/results/ranks (`801..831`), indexed by `BOOT.BIN` table at `0x7A690` (`rid -> didx`) |
| `832` | 1 | TXP (`0x0100`, T8 480×96) | Horizontal separator line for Occult File viewer |
| `833..1032` | 200 | TXP (`0x0100`, T8 480×96) | Occult File title banners (Japanese + furigana), indexed by `BOOT.BIN` table at `0x7B2E8` (`1..200 -> 833..1032`) |
| `1033..1536` | 504 | `RIFF` (405 ATRAC3+) / `VAGp` (99 ADPCM) | BGM, voices, and sound effects |
| `1537` | 1 | `NISPACK\0` (11,590,672 B) | Core resident archive loaded whole into RAM at boot (`0x088527AC`: `index = 0x601`) |

## NISPACK container (`DATA.DAT[1537]`, verified: parsed and reader disassembled at `0x0883E8A8`)

- **Header:** `8s magic ("NISPACK\0")`, `u32 unk (0)`, `u32 count (46)`.
- **Directory:** `count` records of 44 bytes: `32s filename` (NUL-padded ASCII), `u32 offset` (relative to `NISPACK` start, 0x800-aligned), `u32 size`, `u32 dos_timestamp` (MS-DOS date/time from 2008-01..2008-06; **not a checksum** — verified from `0x0883E8A8`, which only compares case-insensitive filename and returns `base + offset`).
- **Padding:** All gaps between `offset + size` and the next `0x800` boundary are `0x00` (verified).
- **Files (46):**
  - Scripts & text data: `story.dat` (4,637,052 B), `story.did` (219,324 B), `OccultFile.dat` (238,156 B), `logic.dat` (99,956 B), `keyword.dat` (18,966 B), `Selecter.dat` (800 B).
  - Fonts & encoding: `FontA.fnt`, `FontA.ftd`, `FontA0..2.ftx`, `FontB.fnt`, `FontB.ftd`, `FontB0..2.ftx`, `jis2ucs.bin` (131,072 B).
  - UI graphics & animation: `SYS2.txp`, `Selecter0..8.txp`, `SelecterC.txp`, `OFBG0.txp`, `OFCard.txp`, `sndparts.txp`, `logicbg.txp`, `logicmask.txp`, `txtwnd.txp`, `wbg0..2.txp`, `wfm0..2.txp`, `anm0000.dat` (5 sub-animations), `background.png`, `playsave.png`, `systemsave.png`.
  - Sound bank: `static_se.phd`, `static_se.pbd`.

## Compression

- **None** on `DATA.DAT`, `NISPACK`, scripts, text tables, fonts, or audio.
- Textures in `.txp` use PSP hardware formats directly: DXT1 (`0x0000`), DXT5 (`0x0002`), 4bpp indexed (`0x0010`), and 8bpp indexed (`0x0100`, PSP 16×8 GE-swizzled).

## Earlier work

Web search (2026-12-30) found no English patch or public full-translation tool for *Hayarigami 2 Portable* (only a partial Chinese translation of Chapter 1 and raw audio rippers). The owner allows `../hayarigami-2-ds-toshidensetsu-kaii-jiken-en` (v1.0) as reference (D11), which shares the exact script bytecode, text tables, glossary, and >99% of scenario text.
