# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [archive-and-eboot.md](archive-and-eboot.md) | ISO layout, `EBOOT.BIN`/`BOOT.BIN` static ELF, `DATA.DAT` 1,538-entry container, `NISPACK` 46-file resident archive, compression, prior work | verified (parsed all entries, disassembled loaders, `pyeboot` sign/decrypt roundtrip) |
| [script.md](script.md) | `NISPACK/story.dat` bytecode, XOR-0xFF CP932 encoding, label table, string-bearing opcodes, `story.did`, DS overlap (99.3%) | verified (full walk to EOF, 0 CP932 errors, all 2,120 labels checked) |
| [extraction.md](extraction.md) | JSON fields, control tags, coverage, unused records and limits of static checks | verified against the original ISO by `tools/extract.py --check` |
| [marker.md](marker.md) | Signed marker ISO, ASCII aliases, archive growth, pixel widths, name input and limits | verified by `tools/marker.py --check` |
| [text-engine.md](text-engine.md) | The English build's one-byte ASCII drawing, the `BOOT.BIN` patches (`tools/bootpatch.py`), glyph-list limits | disassembly; a 65-scene tour of the English build |
| [text-sources.md](text-sources.md) | `OccultFile.dat`, `logic.dat`, `keyword.dat`, `Selecter.dat`, `BOOT.BIN` CP932/UTF-8 strings & name-entry grid, `PARAM.SFO` | verified by parse, string scan, and xrefs |
| [fonts.md](fonts.md) | `FontA`/`FontB` (`.fnt`, `.ftd`, `.ftx` 32×32 4bpp), built-in VWF bearings, ASCII support, 2-byte stepping & 64-byte buffer limits | verified from MIPS disassembly (`0x0883D79C..0x0883EEB8`) and glyph renders |
| [graphics.md](graphics.md) | TXP/ANM/TRP1 texture formats and complete static sweep of all 1,294 unique images + `OP01.PMF` captions | verified (all 1,394 slots decoded, UI/ANM/DXT5/pack/DS-art sheets visually inspected, remaining 592 BGs/CGs scanned with RapidOCR) |
| [debug.md](debug.md) | Main game mode dispatcher (`0x08A48F04`), `Selecter.dat` RAM warp, script thread 0 & string viewer (`view.py`), controls, save pointers | verified (disassembly + live PPSSPPHeadless WebSocket warps, plain-save loads, and string viewer) |
