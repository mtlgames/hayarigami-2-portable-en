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

`tools/bootpatch.py` holds the patch. Its code and scratch buffer lie in two functions nothing references
(`08855894`, 464 bytes; `08854CA4`, 364 bytes): no `jal`/`j`, `lui` pair or data pointer leads into them.

The ASCII space was a hardcoded 12 px at every size (`0883E11C`, and no trims in `0883E2C8`/`0883E3B0`). The patch
removes those three special cases, so a space scales with its bearings (10, 10), as `tools/fit.py` measures it.

The glyph list of the menu draw holds 500 records (`0883DFE8`), the dialogue page 680 (`0882A708`). English has about
twice the letters of Japanese: check the backlog and other full screens in the emulator.

Name-entry cells keep the two-byte aliases of `tools/insert.py` (CP932 row 85), so typed names are proportional.
