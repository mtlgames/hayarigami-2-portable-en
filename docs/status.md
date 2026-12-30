# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check: not started. Phase 6 passed 2026-12-31.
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
    - Phase 4 corrected the BOOT inventory to 339 CP932 strings (including three copies of `風海`/`純也`),
      3 UTF-8 savedata strings and 3,441 name-entry cells, including fullwidth Latin upper and lowercase.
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
  - Phase 4 (extraction) passed `python -X utf8 tools/extract.py --check` on the pinned ISO.
    `script/*.json` holds 30,967 rows, including 917 data rows. All 27,415 message IDs, 2,120 label targets,
    non-scenario fields, 806 logic topic slots and keyboard arrays are checked. See `docs/re/extraction.md`
    for the row format and `docs/re/text-sources.md` for corrected layouts. All 18 tests passed.
  - Phase 5 (engine spike) passed `python -X utf8 tools/marker.py --check` twice. See
    [marker notes](re/marker.md) and [50 measured boxes](boxes.tsv). The signed `build/marker.iso`
    uses two-byte aliases for proportional ASCII, shared kanji pages, 2,120 relocated labels and
    rebuilt text banks. Cold-boot smoke, 24 glyph checks, two full pages, database scrolling,
    mixed-case input, substitution and save passed. 87,014 placements, zero width errors.
    All 23 tests passed. The default build is still the Japanese identity ISO.
  - Phase 6 (translation and graphics) passed `python -X utf8 tools/translated.py` (text, pictures, movie, reviews):
    - All 30,050 lines have English: the DS translation where the Japanese is the same (D11), new translation for the rest.
    - Codex read all 62 story chapters until each was `ok` (`tools/story_review.py`) and all other text until no Critical or
      Important finding was left (`tools/text_review.py`). Findings turned down: `docs/story-rulings.md`, `docs/text-rulings.md`.
    - 428 of 432 pictures are redrawn in `gfx/out/`, 4 have nothing readable (`gfx/keep.tsv`). They were compared with the
      originals side by side; none has been seen in the game yet.
    - The opening movie has English captions: `gfx/out/movies/OP01.pmf` (21 MB, not in git: `tools/movies.py build`,
      2 minutes). Its seven subtitles stay at 15 characters a second or less (D21). The generators `tools/gfx_*.py` read text from `script/`: run `gfx_terms.py` after a database title changes.
    - The harness review of phase 6 (2 Important, 3 Minor) is fixed: subtitle speed, the 65 text findings missing from
      `docs/polish.md`, two lost "-san", glow outside `nis_SelecterC`'s areas (`gfx.AREAS`: only this sheet is listed; other
      redraws are not checked for paint outside their words), and the cache race in `tools/stage.py`.
- **Next:** phase 7. `docs/re/fonts.md` §What the English needs from the build lists the engine work (text size 67 %, longer BOOT
  slots, Sound Room columns x 130 to 158); `gfx.patched()` and `movies.files()` hand the pictures and the movie to the build.
  `docs/polish.md` holds about 760 Minor wordings to judge and tick, from the story chapters and from the menus, keywords,
  boards and articles; a changed line needs its chapter or part read again (`tools/story_review.py`,
  `tools/text_review.py`; both add new Minor findings to the list, and ticked ones stay decided). `docs/re/graphics.md` ends with what to confirm in the game.
- **Open bugs:** no blocking marker failures. Phase 7 needs longer BOOT slots for default names,
  track titles and other labels, and individual credit positioning. See `docs/re/marker.md`.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`, default settings), because the run is unattended.
  Input through `emu.py` is proven.
- **Waiting on the user:** nothing.
