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
