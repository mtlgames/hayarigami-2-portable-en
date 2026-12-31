# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release: not started. Phase 8 passed 2026-12-31.
- **Done** (each phase's command is in `docs/status.json`; notes in `docs/re/`):
  - 0 setup, 1 recon, 2 debug tool (`tools/debug/warp.py`, 65 scenes; plain-save editor; string viewer `view.py`),
    3 identity build, 4 extraction (30,967 rows), 5 engine spike and 50 measured boxes, 6 translation and graphics
    (30,050 lines; 428 of 432 pictures redrawn, 4 kept; captioned opening movie), 7 insert/fit/check
    (`python -X utf8 tools/fitted.py`: English image build, `scope.py`, `jp_scan.py`, `smoke.py`, `screens.py`).
  - 8 QA in the emulator (`python -X utf8 tools/qa_phase8.py`): 27-job EN + JP cold-boot PPSSPP tour (`tools/tour.py`)
    producing 78 paired contact sheets across menus (`--div 1`), 10-chapter dialogue/choices/SQ/logic (`--zoom 2`),
    all 7 evaluation cards, all 7 game-over screens, both credit rolls, `OP01.PMF` captions/subs, 4 cold-booted stress
    saves (max 8+8 Latin, max 8+8 kana, 1-char names, 0% empty) + 2x slot crops, and all 428 redrawn graphics
    (signs, writings, props, 36 topic headers, stamps/ranks, 7 chapter logic boards, all 200 Occult File banners).
    - Independent 2-pass visual QA (`vqa.py claude:claude-sonnet-5-6` against `docs/visual-qa-brief.md` + `tour_jp/`):
      78/78 sheets `ok`, 0 `issue`, 0 stale, 0 unticked `docs/polish.md` lines.
    - Alignment & coverage gates: `tools/check_inkbox.py` 8/8 passed; `boxes.py build/text.tsv docs/boxes.tsv` 0 problems
      across 87,014 exported rows (`tools/qa_export.py`); `textcover.py work/qa/cover build/strings.tsv --waive
      docs/text_unshown.tsv` 2,115/30,050 shown + 27,935 waived, 0 failing; `ocr_jp.py` 0 unexpected Japanese hits.
    - Phase 8 fixes verified in-game and re-reviewed (`claude:claude-sonnet-5-6`): Sound Archive active timer patch
      (`0x0887708C` in `tools/bootpatch.py`: `▶ 0:` -> `▶ 0:01`); unselected title menu palette-0->palette-8 mapping
      (`dat_0006_s0_t9` crisp white contrast); credits same-row collision resolution and continuation-name column
      alignment (`tools/english.py`); `[var:...]` space preservation (`tools/fit.py`); evaluation card spacing
      (`MARK_AT = 236` in `tools/gfx_menus.py`); `dat_0432` `"1 sec."..`4 sec.` (`tools/gfx_screens.py`); single-line
      `dat_0790` `"Doubts About the Crime"` (`tools/gfx_headlines.py`); clean `dat_0910` (`Welcome to the World of AIDS`)
      and shifted `dat_0989` (`Horsehair Worms`) (`tools/gfx_terms.py`); clean Tokyo Bay shoreline on `dat_0611`
      (`tools/gfx_props.py`); 24 story text fixes (Aoyama clinic `story:308e98`/`3091d0`/`309538`, Ep 0 simulated
      Courage choice `story:013650`, Kagome quote `story:3aba7c`, balanced 3-line Prologue overlay `story:00d790`,
      8 `Unofficial Metropolitan Police / Case File` cards without `[np]`, and DS-indent wrap fixes).
- **Next:** phase 9 (Release: `tools/release.py`, project page screenshots in `docs/screenshots/`, patch/README/release
  checklist; do not run `gh release create` without user approval).
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`, default settings), because the run is unattended.
  Input through `emu.py` is proven. No check of the English image on PSP hardware.
- **Waiting on the user:** nothing blocking. D22: a save slot shows only the given name when both names are long
  full-width kana.
