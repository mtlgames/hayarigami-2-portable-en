# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool, not started. Phase 1 (research and recon) passed 2026-12-30. No build yet.
- **Done:**
  - Phase 0 (setup): repo wired (hooks, `tools/check.py`, `tools/smoke.py`), dump pinned in `rom.sha1`, PPSSPP v2.0.2
    and xdelta3 in `tools/`, headless fork qa-4 boots to the title menu and takes input.
  - Phase 1 (research and recon): full RE documented in `docs/re/` (`archive-and-eboot.md`, `script.md`,
    `text-sources.md`, `fonts.md`, `graphics.md`):
    - `EBOOT.BIN` decrypts via `pyeboot` to exact `BOOT.BIN` (static `ET_EXEC` ELF at `0x08804000`, zero relocations);
      `pyeboot.sign` roundtrips byte-identical after re-decryption.
    - `DATA.DAT` (1,538 entries, 0x8000-aligned, uncompressed, dynamically `memalign`-allocated from `BOOT.BIN` table at
      `0x76A20`) and `NISPACK` (`DATA.DAT[1537]`, 46 uncompressed files, no checksum) are completely mapped.
    - `NISPACK/story.dat` (4.64 MB, 2,120 labels, 27,415 messages, 73,851 XOR-0xFF CP932 text runs, 0 decode errors)
      uses the exact same bytecode as the DS version with **99.3% text overlap** against
      `../hayarigami-2-ds-toshidensetsu-kaii-jiken-en/script/*.tsv`; `keyword.dat` (432/432), `Selecter.dat` (10/10),
      `OccultFile.dat` (200/200 titles), and `logic.dat` (8 boards) also match DS formats.
    - `BOOT.BIN` holds ~260 CP932 UI/save/Sound Room strings (incl. a 10-entry 24-byte menu struct table at `0x835B4`
      and two copies of default names `風海`/`純也`), 3 UTF-8 savedata strings, and a 3,016-entry name-entry grid with
      0 Latin letters (needs English keyboard in phase 5).
    - `FontA`/`FontB` (`.fnt`/`.ftd`/`.ftx`) already have 32×32 4bpp antialiased ASCII (`0x20..0x7E`) + proportional
      VWF bearings (`.ftd`), but the draw/measure loops (`0x0883DF10`, `0x0883ECF0`) currently step 2 bytes at a time
      and cap queued strings at `0x40` (64) bytes.
    - Graphics survey decoded all 1,394 texture slots (1,294 unique images across TXP DXT1/DXT5/T4/T8, ANM, logic TXP
      packs, `TRP1`, PNGs) plus `OP01.PMF` captions (`docs/re/graphics.md`).
- **Next:** phase 2 (debug tool). Reach any scene, menu, ending, and string ID from a cold boot (`scene_states.py regen`
  + proof shots, save editor / `--sav-cases`, string viewer). Remember `BOOT.BIN` is a static `ET_EXEC` ELF at
  `0x08804000`, `story.dat` is loaded into RAM inside `NISPACK` (`0x08852828` / `0x08852080`), and PPSSPP has no Lua
  (so phase 2 uses MIPS code hooks / CWCheat or patched scratch ISO + plain-save `EncryptSave = False` config).
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`, default settings), because the run is unattended.
  Input through `emu.py` is proven.
- **Waiting on the user:** nothing.
