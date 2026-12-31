# Bugs

Tick `- [x] (fixed in <build>)` once re-checked from the cited state.

## 2027-01-01 playtest - hayarigami2_portable_en.iso sha1 7c569df7163c
Evidence: `work/playtest/ep1-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (waived: built-in engine elision for long titles in the 150 px corner F.O.A.F. unlock toast; full title displays in the F.O.A.F. File Database and its banner) step 0013 - text - F.O.A.F. File popup banner - keyword title is truncated mid-word with an ellipsis instead of showing "Precognitive Dream" - "F.O.A.F. File / Precognitive Dr..."

## 2027-01-01 playtest - hayarigami2_portable_en.iso sha1 7c569df7163c
Evidence: `work/playtest/ep2-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in build caa16f70: tools/fit.py strips redundant [pause:00000000] immediately following [np], fixing all 34 hits across the script; verified by test_no_empty_pause_after_page_turn and view.py) step 0020 - text - Compilation Office narration - empty dialogue page with only a wait arrow appears between the `[Kagome Kamoizumi]` keyword line and the next narration line, requiring an extra press to advance - "[empty box with ▶]"
- [x] (waived: intentional tools/fit.py orphan-avoidance split pulling row 4 onto page 2 when a single 5-line sentence would otherwise leave a 1-line stub) step 0018-0019 - text - Compilation Office narration - page breaks mid-sentence after line 3 with no punctuation and resumes lowercase on the next page - "floor, only to be greeted by a high-strung" / "voice that had no place in such a fresh,"
- [x] (fixed in build caa16f70: reduced leading spaces on line 3 of story:1b2af8 so all 4 centered lines fit on one page; verified via view.py v0003) step 0008 - text - Episode 2 naraku opening narration - indented centered line overflows and auto-wraps "lead below" flush-left to the screen margin, breaking the centered layout - "In the stage floor, holes that / lead below"
- [x] (fixed in build caa16f70: moved '-' inside [c:00cd:02ff] on story:1b20e4 Sa-3 and story:0cba20 Ya-2; verified via view.py v0001-v0002) step 0005-0006 - text - Episode 2 title card - underscore/low dash rendered on the baseline instead of a centered hyphen in the case file number (unlike "Case File  Ha-13" in Episode 3) - "Case File  Sa_3"
- [x] (fixed in build caa16f70: tightened Kagome's line in story:1b31f0 so both speeches fit cleanly on one page without splitting Indou's quote; verified via view.py v0006 and in-game shot) step 0013 - text - Compilation Office dialogue - Inspector Indou's reply splits across a page break onto a new page with no opening quote after Kagome's 3-line dialogue fills lines 1-3 - "\"Report?" / "Was there one o' those?\""

## 2027-01-01 playtest - hayarigami2_portable_en.iso sha1 7c569df7163c
Evidence: `work/playtest/ep3-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in build caa16f70: tightened prompt in story:270610 to "I stood up and made a forceful declaration." so the full prompt stays on row 1 above all 3 choices; verified via view.py v0008) step 0012-0013 - text - Compilation Office first choice prompt - prompt line overflows the 1-line choice header and splits mid-sentence onto two pages, leaving only "declaration." above the three choices - "I rose from my chair and made a forceful" / "declaration."
- [x] (waived: intentional tools/fit.py orphan-avoidance split for a single 5-line sentence) step 0011 - text - Compilation Office narration - page breaks mid-sentence after line 3 with no punctuation and resumes lowercase on the next page - "so steeped in modern civilization, right down" / "to the marrow, that we couldn't work"
- [x] (waived: intentional tools/fit.py orphan-avoidance split for a single 5-line sentence) step 0020 - text - Compilation Office dialogue - Kagome's speech breaks mid-sentence after line 3 with no punctuation and resumes lowercase on the next page - "flooding the Compilation Office, then running" / "an air conditioner and increasing CO2"

## 2027-01-01 playtest - hayarigami2_portable_en.iso sha1 7c569df7163c
Evidence: `work/playtest/kagome-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (waived: intentional tools/fit.py orphan-avoidance split for a single 5-line sentence) step 0008 - text - dialogue - page breaks mid-sentence in the middle of "in the way" after three lines instead of using the fourth line or breaking cleanly - "It was as though they were proclaiming at / the top of their voices that people, and / everything people make, were only in the" -> "way, and that they were the true / masters here."

## 2027-01-01 playtest - hayarigami2_portable_en.iso sha1 7c569df7163c
Evidence: `work/playtest/kogure-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in build caa16f70: aligned [c:00cd:02ff] chunks in story:3654b4 so "Case File" renders at uniform large title size; verified via view.py v0023) step 0003-0004 - text - title card - the letters "le" in "Case File" render in a much smaller font size than the surrounding text - "Case File  Unregistered"
- [x] (waived: single 5-line Japanese sentence with inline keyword [var:f513] fills all 4 rows before turning the page) step 0009 - text - dialogue - page breaks mid-sentence after four lines between "and" and "show" - "〔gravestone dealer〕 and hurry up and" -> "show her a grandchild. The gap between"

## 2027-01-01 playtest - hayarigami2_portable_en.iso sha1 7c569df7163c
Evidence: `work/playtest/yuuka-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in build caa16f70: changed story:40a518 to "I got an email. It was from a friend."; verified via view.py v0024) step 0013 - wording - dialogue - unnatural singular "a mail" (calqued from Japanese keitai "mail"; prefer "a message", "a text", or "an email") - `I got a mail. It was from a friend.`

## 2027-01-01 playtest - hayarigami2_portable_en.iso sha1 7c569df7163c
Evidence: `work/playtest/domyouji-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in build caa16f70: tightened lead-in of story:45e3ac while keeping "Police History Compilation Office" so [name:1] [name:0]'s stays together on page 2) step 0013 - text - dialogue - page breaks mid-name and mid-sentence between `Junya` and `Kazami's`, and the next page wraps prematurely after `got` - `The guy who's just been hit with that rude / hello from the old lady used to be a star / detective in the Police History Compilation / Office, back before Junya` -> `Kazami's bunch got / assigned there...`
- [x] (waived: tools/fit.py reserves worst-case 8+8 fullwidth kana width for [name:1] [name:0] so max-length player names never overflow the 424 px box) step 0010 - text - dialogue - page ends mid-sentence on `that` and continues lowercase on the next page (also leaves `Junya Kazami's` alone on a short line) - `I think this is the first time since / Junya Kazami's / assignment to the Compilation Office that` -> `the Director's said a word about his / own family.`
- [x] (fixed in build caa16f70: tools/fit.py strips redundant [pause:00000000] immediately following [np], fixing all 34 hits across the script) step 0006 - text - dialogue - empty screen showing only an inline wait triangle `▸` between two pages of the same speech (after `"Nah, not as much as the Compilation Office.` and before `You guys just got landed with another newbie...`) - `▸`
