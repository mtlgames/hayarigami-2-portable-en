# Skill gotchas

One line each: the skill reference file it belongs in, then the fact.

- pipeline.md (§Identity build): nested archives can disagree about final padding. Here NISPACK aligns only member starts, while DATA.DAT pads the final member to 0x8000 and excludes those 9,200 zeros from its index size.

- emulator-qa.md (§QA order): `--smoke` only fails a blank last frame, so a route that stops in the opening movie or the title animation passes. Check something only the target screen has (here: the selected menu item's glow moves after a press).
- platform-psp.md (§Save data): when adding `EncryptSave = False` to a copy of `assets/ppsspp-hw.ini`, put it under the existing `[SystemParam]` section — appending a second `[SystemParam]` header makes PPSSPP ignore it and keep encrypting saves.
- emulator-qa.md (§PPSSPP): `psp.Run.wait_stop` polls once per second when every guest thread is idle (e.g. waiting for input on a menu), so polling RAM in tiny 15–20 frame `run_to` loops stalls; step 60+ frames at a time when waiting on menu transitions.
- pipeline.md (§Extract) — Check every board's record flags. A zero-only test missed 250 logic text slots here, and nonzero bytes after the first NUL were common.
- platform-psp.md — A name-entry scan for ASCII misses fullwidth Latin. Here the 80-cell alphanumeric table follows the kana/kanji pointer directory.
- platform-psp.md — Test large resident archives at cold boot. Dynamic allocation still allowed a callback crash when the story grew. Sharing identical-purpose kanji pages recovered 1.75 MB.
- pipeline.md (§Marker) — Test two full pages together. Here [p] waits but only a message boundary clears the display. ASCII 5C needed a mirrored slash to replace the yen glyph.
- emulator-qa.md (§PPSSPP) — Set a finite end time and break on memory errors in exploratory probes. An invalid logic warp kept advancing the guest clock and filling the log.
- graphics.md (§Survey): opening movies flash captions for 2 to 5 frames. A survey at 0.5 frames a second missed about 20 of them here; decode every frame and look for sudden changes.
- graphics.md (§Survey): a swizzled texture whose height is no multiple of 8 is padded to 8 rows. A decoder that skips this shows noise, and one Japanese label hid in it.
- graphics.md (§Parallel redraws): `gfxkit` helpers plus one generator script per group let six agents redraw 430 pictures side by side. Put small originals and the DS pictures in the dispatch, and forbid edits to the shared kit while they run.
- translation.md (§Review): codex wraps its report in a code fence now and then. The verdict parser took the fence for a finding: ask for no fences and drop such lines.
- translation.md (§Review): a second story pass raises new matters of taste for ever unless it gets the earlier report and a file of findings turned down, with the reasons.
- translation.md (§Batches): reviewers judge a keyword alone, but the game draws it inside a sentence. Give them the sentence or they ask for forms that break its grammar.
- pipeline.md (§Width gate): a fitter's "drawn at N%" is a claim until a glyph list shows it. Six boxes had no patch setting their size, and messages had their own size codes; assert size and screen edge in the emulator.
- translation.md: a longer name entry also needs every composed name buffer checked (a save header cut two 8-letter two-byte names at 25 bytes).
- translation.md (§Voiced FMV): subtitles for writing filmed in a shot inherit the shot's length, often under a second. Gate them on 1 s and 15 characters a second, and hold them over the next shots.
- pipeline.md (§Checks) — Relocating strings into freed space: place the ones whose `lui` is shared first (only one 64 KB range reaches them), or a later wording change leaves no room for one.
- translation.md (§Review): ticking `polish.md` never converges, since each edit's re-read adds new Minor lines. Apply errors only on the second round and decline the last round without edits.
- translation.md (§Review): `batches.py fix` copies a fix to lines with identical Japanese; check each twin, another story branch may need the old English.
- translation.md (§Review): `qa_gate.py verdict --polish` collects Minor findings for story chapters only. A reviewer pass over other text needs its own step into docs/polish.md, and a gate that fails while one is missing.
- pipeline.md (§Release): `clean.py` deletes `work/iso/`, which a test run by the pre-commit hook may read, and `build/`, which `qa_gate.py check` needs. Run both after a clean; restore with `iso9660.py x` and the build.
