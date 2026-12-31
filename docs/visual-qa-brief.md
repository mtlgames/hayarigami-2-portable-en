# Visual-QA reviewer brief - Hayarigami 2 Portable

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 $SKILL/scripts/sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that. Keep every file you write in
  your chunk's own folder: parallel reviewers overwrote each other's helper scripts in a shared one.
- When something looks wrong, open the same id from `tour_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box, menu row and speech bubble: a few pixels of misalignment don't show
  at sheet scale. To measure one: `python -X utf8 $SKILL/scripts/inkbox.py SHOT.png x,y,w,h`.

## Judge
An `issue` is any of:
- Japanese still visible (except the standing non-bugs listed below);
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout a player reported after release, every one passed by sheet reviewers: a cursor or icon covering a letter;
  two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the
  previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge;
  Japanese pixels left beside English;
- a list whose entries open a detail view (mail, quest, item or card description, log page) with no opened entry
  on the sheet: the tour never showed that box, so nobody has checked it (`issue`: "detail view not toured");
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok`:
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet;
- the game's Japanese title logo (`流行り神2 警視庁怪異事件ファイル`) on the title screen and opening movie, and the company logo (`日本一 SOFTWARE`), which are kept Japanese by user decision (D5);
- tiny unreadable background print inside scene artwork (small place names on maps, notice boards, tiny addresses on business cards, tiny cast list on a theater poster, blurred/pseudo-handwriting on props), kept as art by user decision (D19);
- filmed Japanese text on physical props/boards in the live-action opening movie (`OP01.PMF`), which stays as scenery with English subtitles below (D18/D21); overlaid captions are redrawn in English;
- the Hiragana and Katakana tabs on the Name Entry screen keep their Japanese kana grids for players who want to enter kana names (the default active tab is ABC);
- on a Save/Load slot with two 8-kana names (16 full-width kana), only the 8-kana given name is shown because the slot holds 25 bytes (D22); 8+8 Latin names fit in full;
- Save/Load slot headers and Location bars intentionally show the short chapter name (`Episode 0`, `Episode 2`, `Final Episode`, etc. from `chapter_short`) instead of the full Japanese chapter+subtitle so long 8+8 Latin names and slot numbers (`1`) never collide (same in live saves and stress saves);
- dialogue sheets cropped to the dialogue box (`y=148..272`) at 2x zoom are intentional for legibility;
- Sound Archive columns were intentionally shifted so the Title/How to Unlock divider sits at x=158 instead of x=130 (D15);
- in the stress-save sheets, artificial test names (`WWWWWWWW`, `MMMMMMMM`, `A`, `B`, `ああああああああ`, `ぬぬぬぬぬぬぬぬ`) are intentional overflow stress inputs;
- zoomed 2x detail sheets (`menus/sound_room_zoom`, `menus/logic_zoom`, `flow/credits_zoom`, `gfx/signs_zoom`, `gfx/props_zoom_cans`, `gfx/props_zoom_map`, `gfx/props_zoom_id`) are provided alongside full-frame sheets for small signs, props, credits, and footer text;
- on `dat_0573` (vending machine) the 4th can already reads English `"Spark Squash"` in the original JP art, and on `dat_0611` (map) `"Tokyo / Destinyla..."` matches the original JP's right-edge truncation (`東京 / ディスティニーラ`);
- on `dat_0910` (`Welcome to the World of AIDS`) the original red background handwriting (`Welcome to the world of AIDS.`) was intentionally removed so it does not double or stick out past the English title;
- on Sound Archive screens, the now-playing track title in the right-hand tape panel (`x=326..460`) is centered by the engine at `x=393` (identical to the original JP's `x=392.5`).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
