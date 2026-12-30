# Skill gotchas

One line each: the skill reference file it belongs in, then the fact.

- emulator-qa.md (§QA order): `--smoke` only fails a blank last frame, so a route that stops in the opening movie or the title animation passes. Check something only the target screen has (here: the selected menu item's glow moves after a press).
- platform-psp.md (§Save data): when adding `EncryptSave = False` to a copy of `assets/ppsspp-hw.ini`, put it under the existing `[SystemParam]` section — appending a second `[SystemParam]` header makes PPSSPP ignore it and keep encrypting saves.
- emulator-qa.md (§PPSSPP): `psp.Run.wait_stop` polls once per second when every guest thread is idle (e.g. waiting for input on a menu), so polling RAM in tiny 15–20 frame `run_to` loops stalls; step 60+ frames at a time when waiting on menu transitions.
