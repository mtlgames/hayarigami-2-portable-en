# English text engine (phase 7)

How the English build draws one byte per ASCII letter. Verified statically by disassembly unless a line says
"shot". Addresses are `BOOT.BIN` virtual addresses (file offset = vaddr - 0x08803FAC).

## Readers

| Reader | Where | One-byte ASCII |
|---|---|---|
| Dialogue typing | `08825D9C` (lead byte 81-9F/E0-FC steps 2, else 1), glyph append `0882A6F0(c0, c1)` | native: code = c0 |
| Choice lines | `08829098` | native |
| Menu draw `0883DE68` | copies the string (`jal 08868FD0` at `0883DEC4`) to `sp+0x50`, steps 2 | patched: the copy widens ASCII to `b, 0` |
| Menu measure `0883EC88` | reads the string, steps 2, stops at 0x40 bytes | patched: widens into a scratch buffer, limit 0x80 |
| Queue `0883EAD0` | copies at most 0x40 bytes | unchanged: 63 one-byte letters |

`tools/bootpatch.py` holds the patch. Its code and scratch buffer lie in unreferenced libgum functions
(`08855894`, 840 bytes; `08854CA4`, 364 bytes): no `jal`/`j`, branch, `lui` pair or data pointer leads into them.

The ASCII space was a hardcoded 12 px at every size (`0883E11C`, and no trims in `0883E2C8`/`0883E3B0`). The patch
removes those three special cases, so a space scales with its bearings (10, 10), as `tools/fit.py` measures it.

The glyph list of the menu draw holds 500 records (`0883DFE8`), the dialogue page 680 (`0882A708`). English has about
twice the letters of Japanese: check the backlog and other full screens in the emulator.

Name-entry cells keep the two-byte aliases of `tools/insert.py` (CP932 row 85), so typed names are proportional.

## Sizes (checked on screen by `tools/screens.py`)

- A draw call's step n gives `75 * (100 + 10n) / 100` percent below zero; `tools/bootpatch.py` `STEPS` sets them and
  `tests/test_fit.py` holds them to `tools/fit.py` `ENGLISH`. A box no patch touches draws at the Japanese size.
- A message changes its own size with `[c:00cd:SSxx]` (signed step SS, -10..10; else inherited) up to `[c:00ce]`.
  The build draws every step one lower: 00 = 67%, 01 = 75%, 02 = 90%, 03 = 105%, 05 = 135%, FF = 60%. Spans nest and
  each message (`0003`) starts afresh, so a page the fitter adds says the open codes again.
- Backlog (`08829FFC`): clears the dialogue buffer including `08953DB9` without calling `0882AC80`; `0882A088` replaces
  a redundant `lui $v1, 0x895` with `sb $a0, 0x3db9($v1)` (`$a0` is `0xFF`, step -1 = 67%) so backlog replays match the
  story window.
- Save slot preview (`SAVE_HDR + 0x64`, 92 bytes): `08847354` packs the first dialogue line as 1-byte ASCII / 2-byte
  Shift-JIS up to 91 bytes + NUL (`pack_preview`, lifting the 46 two-byte cell limit), and `0883922C` widens it back
  into `SCRATCH` before `0882B79C` (`widen_preview`), with `08839228` drawing at step -1 (67%).
- Save completion dialog (`08836430`, `boot:084b6c`): `08836474` aligns the Cross button icon to `line1_x + 0x48`
  between "or" and "button" at 67%.
- Logic board: the chosen topic's strip is drawn at `08844154`, profile lines at `0884407C`. The keyword answer list
  and slots size themselves to the widest name.

## Names

- The entry takes eight letters or full-width kana; the fitter budgets eight full cells.
- Full-name confirmation (`08848AE8`..): `0886BC44` / `0886BB34` compose "given㌻surname"; the question is the second
  line argument (`$t0`) of the dialog `08833DD8`. It draws at 75%.
- Save slot: the name is composed as the save menu opens (`0884729C`) into the header's 26 bytes at `0x12`; the
  timestamp at `0x2C` overwrites the rest (`tools/debug/save_layout.md` says 44: wrong). The patch stores one byte per
  Latin letter, and only the given name when two kana names still do not fit.
