# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract, not started. Phase 3 (identity build) passed 2026-12-30.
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
  - Phase 2 (debug tool): documented in `docs/re/debug.md` and `tools/debug/save_layout.md`; passes via
    `python -X utf8 tools/debug/regen.py --resume`:
    - `tools/debug/warp.py` + `tools/debug/scenes.tsv` (65 scenes): cold-boots every title/in-game menu, Key Config,
      Sound Room (46/46), Occult File DB (200/200 + deep entry), Name Entry, Reasoning Logic board, Shortcut Box,
      Backlog, all 10 chapters, choices, Self-Questions, Logic verifications (`story_logic:` runs `0x07D8` + optional
      `LOGIC_SAVE` `0x08A395E4` seeding), evaluations, Game Overs, endings, and both credit rolls (`L6001`/`L7000`)
      over PPSSPPHeadless WebSocket with RAM proof checks and non-blank `.png` + `.ppst` states in `work/states/`.
    - `tools/debug/save.py` + `tools/debug/plain_save.ini` (`EncryptSave = False`): edits plain `SYSTEMDATA` and
      `PLAYDATA00` saves (chapter, label, name, story/system flags, 200 DB, 46 Sound Room) and recomputes the exact
      33×0x2000 LCG checksum (`0x0883758C`); 3 edited cases (`case_ep2`, `case_kagome`, `case_hitomi`) boot-verified.
    - `tools/debug/view.py`: stages any of the 27,415 `story.dat` `0x0003` messages into `story_base + 0x100` (stripping
      inline pauses and `0x00D8`/`0x02BD` fades, converting timed auto-clear `0x00CC(0003)` to `[p]`), captures every
      page in the game's own box, and logs `TEXT <hex offset>` for `textcover.py`.
  - Phase 3 (identity build): `python -X utf8 tools/build.py` checks the dump and rebuilds all 12 ISO files, including
    the 46 NISPACK members and 1,538 DATA.DAT entries with the external BOOT.BIN table. EBOOT.BIN stays signed and
    unchanged. `build/hayarigami2_portable_en.iso` is byte-identical to the Japanese dump (397,377,536 bytes,
    SHA-1 `b7f3343b5e6daf3d02bbffcbd9b6a7f84c9e3d30`). PPSSPPHeadless cold boot and title input passed.
    `python -X utf8 tools/build.py --verify-identity` and `tests/test_identity.py` use temporary outputs.
- **Next:** phase 4 (extract). Use `tools/archives.py`, `docs/re/script.md` and `docs/re/text-sources.md` to extract
  the scenario, other resident text, BOOT.BIN and PARAM.SFO into `script/`. Prove byte-exact roundtrips and full
  coverage of original text ranges, including jump targets and fixed-width fields.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`, default settings), because the run is unattended.
  Input through `emu.py` is proven.
- **Waiting on the user:** nothing.
