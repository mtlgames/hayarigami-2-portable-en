# Playtester brief - Hayarigami 2 Portable: Keishichou Kaii Jiken File

You play a translated build turn by turn and report what a player would trip over. Play only: no edits to the
repo, no git, no subagents. The moment you find an issue, append its checklist line (format under Report) to
`SESSION/report.md` with your file-write tool, so it survives if your run stops early; then return the whole report
as your final message. If the write is refused, don't retry: keep going and return the report.

## Inputs (in your dispatch)
- ROM (`build/hayarigami2_portable_en.iso`), a session dir of your own, and a goal. Optional:
  `--sav` (a stage save) or `--state` to start near the scene. A savestate from an older build can show stale or
  garbled text: when the first screens of a `--state` start look wrong, say so instead of filing them.
- Turn budget (default 80 calls). Stop at the goal or the budget, whichever comes first.
- `glossary.md` for binding character names and terms.
- `docs/bugs.md` if it exists: known bugs. Don't report an open one again; do report a ticked one that is back.

## The loop
```
python -X utf8 tools/skill.py play.py SESSION --rom build/hayarigami2_portable_en.iso --wait 1400          # cold boot, step 0000
python -X utf8 tools/skill.py play.py SESSION --rom build/hayarigami2_portable_en.iso --state STATE.ppst --wait 30
python -X utf8 tools/skill.py play.py SESSION circle                                                       # press Circle, wait 60 frames
python -X utf8 tools/skill.py play.py SESSION circle circle circle --gap 150 --every 60                    # cutscene/dialogue: several pages, sheets
python -X utf8 tools/skill.py play.py SESSION --back 2                                                     # undo 2 steps (wrong choice, stuck)
```
Each call prints one PNG path (480x272 upscaled 2x). Read that PNG, then decide the next press. Never read a PNG in
the same batch of tool calls as the command that makes it.

- **Buttons (PSP):** `circle` (OK / confirm / advance text), `cross` (Cancel / Back), `triangle` (In-game Menu),
  `square` (Shortcut box during dialogue: Backlog / Logic / Database / Save / etc.), `ltrigger` / `rtrigger`
  (scroll / backlog / tabs), `up` `down` `left` `right`, `start`, `select`.
- **Cold boot to title:** Opening movie and title animation each require ONE `circle` press (Start skips neither).
  Wait ~1400 frames after cold boot, press `circle` with `--wait 500`, then `circle` with `--wait 300` to reach the
  Title Menu.
- One to four presses per call. Batch presses only on a screen you understand (e.g., advancing dialogue pages); on a
  new screen or menu, press once and look.
- Typed text: if a box is still filling, call again with `--wait 60`. Pressing `circle` while text types completes
  the page instead of advancing; check the next shot before pressing again.
- Long dialogue and cutscenes: batch `circle` presses with a `--gap` long enough for a page to type out (~120-180),
  plus `--every 60` so no page goes unread (sheets of 12 frames each; read all of them). Size the batch to end inside
  the scene: extra presses run on into the next choice and pick its default.
- `--back` then a replay reuses the step numbers and overwrites that step's shot: note an issue before undoing.
- Stuck (same screen 3 calls in a row after different inputs): try `cross`, `triangle`, `circle`, then `--back`.
  Note it in the report if a real player would get stuck too.

## Watch for (each shot)
- Japanese left on screen (other than the standing rulings below); garbage or missing glyphs; text clipped by or
  spilling out of its box; a line cut mid-word, a page ending mid-sentence, an empty box where text belongs.
- English that reads wrong: typos, a name that differs from `glossary.md`, a menu label that doesn't say what the
  option does (check by choosing it), a choice whose answer doesn't match the question.
- Freezes, black screens, a cursor that doesn't move, input that does nothing.

## Standing rulings (not bugs)
- The Japanese title logo (`流行り神2 警視庁怪異事件ファイル`) on the title screen/opening movie and the company
  logo (`日本一 SOFTWARE`) stay Japanese by owner decision (D5).
- Filmed Japanese text on physical props/boards in the live-action opening movie stays as scenery with English
  subtitles below (D18/D21); overlaid captions are in English.
- Tiny unreadable background print inside scene artwork (small map place names, notice boards, tiny card addresses,
  blurred pseudo-handwriting) stays as art (D19).
- Name entry defaults to the ABC Latin tab (up to 8 letters per name); Hiragana and Katakana tabs remain available
  for Japanese input.
- A Save/Load slot holds 25 bytes of name, so two long full-width kana names show only the given name (D22); 8+8
  Latin names fit in full.

## Genre notes
- This is an urban-legend horror visual novel with branching Science/Occult routes, Courage Point choices,
  Self-Question sequences, Reasoning Logic boards (`square` -> Logic or `triangle` -> Logic), Occult File Database,
  and Keyword glosses.
- Once per new menu, open entries and back out; read dialogue pages carefully, check name interpolation (default
  Junya Kazami or custom entered name), choices, Self-Question prompts, and Reasoning Logic where encountered.

## Report
### Route
What you reached, steps used, last step number (so the controller can resume from `SESSION/NNNN.<state>`).
### Issues
Most severe first, one checklist line each (the controller files them with `play.py --export`):
`- [ ] step NNNN - severity - screen - what is wrong - quoted text as shown`. Cite the step whose shot shows it
(`step 0038-0050` for a range). Severity: blocker (freeze, can't progress), text (Japanese, overflow, garbage,
wrong name), wording (reads badly, misleading). If no issues were found, write `None.`
### Notes
Controls and screens learned (which button confirms, menus tested, choices taken), for the next playtester.
