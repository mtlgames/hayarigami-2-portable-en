# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release: v1.0 published 2027-01-01 (https://github.com/mtlgames/hayarigami-2-portable-en/releases/tag/v1.0).
- **Done** (each phase's command is in `docs/status.json`; notes in `docs/re/`):
  - 0 setup, 1 recon, 2 debug tool (`tools/debug/warp.py`, 65 scenes; plain-save editor; string viewer `view.py`),
    3 identity build, 4 extraction (30,967 rows), 5 engine spike and 50 measured boxes, 6 translation and graphics
    (30,050 lines; 428 of 432 pictures redrawn, 4 kept; captioned opening movie), 7 insert/fit/check
    (`python -X utf8 tools/fitted.py`: English image build, `scope.py`, `jp_scan.py`, `smoke.py`, `screens.py`),
    8 QA in the emulator (`python -X utf8 tools/qa_phase8.py`: 78/78 paired EN+JP contact sheets `ok` under 2-pass
    `claude:claude-sonnet-5-6` visual QA, 8/8 inkbox checks, 87,014 box checks, 2,115 shown + 27,935 waived coverage).
  - 9 Release (`python -X utf8 tools/release.py --version 1.0 --force`):
    - Agent playtests on the release candidate across all 10 chapters (cold-boot Prologue + Title/Options/Key Config/Name
      Entry/Save/Database, Episodes 0–3, Kagome/Kogure/Yuuka/Hitomi side stories, and Epilogue/Domyouji Report); every
      finding exported to `docs/bugs.md` and resolved (fixed or waived):
      - Fixed all 34 `[np][pause:00000000]` empty-page wait bugs systematically in `tools/fit.py` (with regression test
        in `tests/test_fit.py`).
      - Fixed title card `[c:00cd:02ff]` size-code alignment on Episode 1 (`story:0cba20`, `Ya-2`), Episode 2
        (`story:1b20e4`, `Sa-3`), and Kogure Side Story (`story:3654b4`, `Case File`).
      - Fixed Episode 2 naraku centered line overflow (`story:1b2af8`), Indou quote page split (`story:1b31f0`),
        Episode 3 choice header split (`story:270610`), Yuuka `"a mail"` -> `"an email"` (`story:40a518`), and
        Domyouji Report mid-name split (`story:45e3ac`).
      - Re-verified all fixes via `tools/debug/view.py`, re-reviewed the 6 changed story chapters (`claude:claude-sonnet-5-6`,
        6/6 `ok`), re-toured all 27 QA jobs (`qa_gate.py scope`: 0 scenes to re-tour), and passed 2-pass visual QA on the
        1 changed sheet (`menus/title_all`, `claude:claude-sonnet-5-6`: `ok`).
    - Committed 4 verified full-frame page screenshots in `docs/screenshots/` (`01-title.png`, `02-dialogue.png`,
      `03-play.png`, `04-menu.png`).
    - Filled in `README.md` and `docs/patch/README.md` (base ROM hashes, translation status, known issues, cold-boot
      note, PPSSPP-only note, credits/AI disclosure), and added `tools/release.py`.
    - Release artifacts (local, gitignored):
      - `build/hayarigami2_portable_en.iso`: 397,377,536 bytes, CRC32 `A4DD5E92`, SHA-1 `caa16f70eddd649a1654bc2ef884197472bd11d4`
      - `release/Hayarigami2_Portable_EN_v1.0.xdelta`: 10,129,712 bytes (9.7 MB), SHA-1 `c1f320b16f877c8986e44d372d33bc04196ff1c1` (re-applied to clean original and compared byte-identical; `patchaudit.py`: 13.0 MB carried, 0 original data)
      - `release/Hayarigami2_Portable_EN_v1.0.zip`: SHA-1 `dc8a2bd7fe081d051682f8fd05d6e857a5059bf6`, on the GitHub release (`Hayarigami2_Portable_EN_v1.0.xdelta` + `README.md`)
- **Next:** player bug reports (`gh issue list --label bug`). A later release needs a new go-ahead (D25).
- **After `clean.py`** (run 2027-01-01): `tests/test_scope.py` needs `work/iso/` (so does the pre-commit hook) and the QA
  gate needs `build/`; both are restored. Still removed: `tools/ppsspp/` and `tools/xdelta3/` (`tools/skill.py
  fetch_emu.py ppsspp` / `xdelta3`; `release.py` needs xdelta3).
- **Open bugs:** none (`docs/bugs.md` all ticked).
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`, default settings), because the run is unattended.
  Input through `emu.py` is proven. No check of the English image on real PSP or PS Vita (Adrenaline) hardware.
- **Waiting on the user:** nothing. Known issues in both READMEs: save slot names (D22), popup titles (D23), page
  breaks (D24).
