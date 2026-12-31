# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 8. QA in the emulator: not started. Phase 7 passed 2026-12-31.
- **Done** (each phase's command is in `docs/status.json`; notes in `docs/re/`):
  - 0 setup, 1 recon, 2 debug tool (`tools/debug/warp.py`, 65 scenes; plain-save editor; string viewer `view.py`),
    3 identity build, 4 extraction (30,967 rows), 5 engine spike and 50 measured boxes, 6 translation and graphics
    (30,050 lines; 428 of 432 pictures redrawn, 4 kept; captioned opening movie).
  - 7 insert, fit, check (`python -X utf8 tools/fitted.py`): `tools/build.py` now builds the English image
    (`tools/english.py`, `tools/bootpatch.py`, `docs/re/text-engine.md`); `tools/scope.py` verifies every call-site
    BOOT write (`BootWriter`, planned disjoint string-pool writes) and every redraw in the image; `tools/jp_scan.py`
    runs `jp_left.py` with reachability checks across `BOOT.BIN`, `PARAM.SFO` and all five text banks
    (`docs/jp-known.txt` documents the two non-text LUT hits); all of `docs/polish.md` is judged.
    Both r1 and r2 review findings are fixed: sizes drawn on screen (including backlog `0882A088` and save preview
    `08839228` at 67%), save preview 91-byte ASCII/SJIS packing (`pack_preview`/`widen_preview`), save completion Cross
    icon alignment (`08836474`; loading a save returns directly to story with no completion dialog), centred titles,
    eight-kana names, and the write/JP gates. `tools/screens.py` checks all of these in PPSSPP. Name order is given
    name first.
- **Next:** phase 8 (skill `references/emulator-qa.md`). Nobody has passed the English image visually yet.
  - A tour of all 65 scenes on an earlier English build ran clean (`regen.py --rom build/...`, shots were in
    `work/qa/en/`): tour the present build again. `tools/debug/draws.py` names the code that draws a string.
  - Set phase 8's `check` in `docs/status.json` to the real manifest and verdict paths.
  - Confirm: the glyph lists hold 500 records (menus) and 680 (dialogue page), so look at the backlog and full pages
    (`docs/re/text-engine.md`); the list at the end of `docs/re/graphics.md`.
  - Fixes to wording go through `tools/batches.py fix`, then `python -X utf8 tools/review_round.py` (re-reads changed
    text; `tools/polish.py` lists and ticks the Minor findings). The last round's 17 were declined as matters of taste.
  - `story:308e98`, `3091d0`, `309538` say Aoyama was taken "to the hospital" near lines that call hers a clinic: check
    against the Japanese in context.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`, default settings), because the run is unattended.
  Input through `emu.py` is proven. No check of the English image on PSP hardware.
- **Waiting on the user:** nothing blocking. D22: a save slot shows only the given name when both names are long
  full-width kana.
