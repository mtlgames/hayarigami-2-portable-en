# Hayarigami 2 Portable: Keishichou Kaii Jiken File (PSP) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json). `python tools/skill.py` prints its folder; `python tools/skill.py X.py ...` runs one of its scripts. Read its SKILL.md before ROM, text or QA work.

## Commands (run from repo root)
- Build:    `python -X utf8 tools/build.py` -> build/hayarigami2_portable_en.iso (the English image, `docs/re/text-engine.md`). `--verify-identity` rebuilds the Japanese disc unedited and compares. Both run `tools/check_rom.py` first.
- Gates:    `python -X utf8 tools/translated.py` (text, pictures, movie, reviews); `tools/fitted.py` (that, tests, build, `tools/scope.py` writes, smoke, `tools/screens.py` sizes on screen, `docs/polish.md`)
- Check:    `python -X utf8 tools/check.py`  (every `tests/test_*.py`; the pre-commit hook runs this)
- Extract:  `python -X utf8 tools/extract.py --check` (verify `script/*.json` against the original ISO, see `docs/re/extraction.md`. Omit the flag for a first dump only.)
- Marker:   `python -X utf8 tools/marker.py --check` (signed `build/marker.iso`, PPSSPP tour, `docs/boxes.tsv` and width gate, see `docs/re/marker.md`)
- Smoke:    `python -X utf8 tools/smoke.py` (built ISO, cold boot to the title menu, 8 s); `tools/smoke.py rom` does the original
- Emulator: `python -X utf8 tools/skill.py emu.py IMAGE --out work/qa/NAME --route-str "1400 -;6 circle" --sheet` (never pipe it: the exit code is the result)
- Warp:     `python -X utf8 tools/debug/warp.py run <SCENE> --out work/qa/warp` (`tools/debug/scenes.tsv`; never ask the user to play to a scene)
- All scenes: `python -X utf8 tools/debug/regen.py [--rom ISO] [--resume]` (65 states + proof shots in `work/states/`, 3 plain-save boot checks, 5 string-viewer messages); string viewer `tools/debug/view.py <HEX_ID>..`; save editor `tools/debug/save.py` (`docs/re/debug.md`)
- Release:  `python -X utf8 tools/release.py --version X.Y` (not written yet: phase 9; never publish without the user)
- Clean:    `python -X utf8 tools/skill.py clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)
- Fresh clone: `git config core.hooksPath tools/hooks`

## Paths
- Original ISO: `rom/Hayarigami 2 Portable.iso` (ULJS00149, version 1.02; gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`; paths in `tools/paths.py`). Unpacked copy: `work/iso/` (`tools/skill.py iso9660.py x ISO work/iso`).
- Emulator: PPSSPP v2.0.2 in `tools/ppsspp/` for playing (`tools/skill.py fetch_emu.py ppsspp`, https://github.com/hrydgard/ppsspp/releases/download/v2.0.2/PPSSPP-v2.0.2-Windows-x64.zip; gitignored, default settings). QA runs use the shared PPSSPPHeadless fork qa-4 (`fetch_emu.py ppsspp-headless`).
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.
- Reference: `../hayarigami-2-ds-toshidensetsu-kaii-jiken-en` (the DS version, translated and released; read only).

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- The opening movie and the title animation each need one circle press (circle is OK); Start skips neither.
- Keep commands quick: run independent slow jobs side by side in one call; a check script should finish in about a minute. Run every check as often as before, and never overload the machine: other projects share it.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
