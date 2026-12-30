# Font system and text renderer (`FontA`, `FontB`, `BOOT.BIN`)

All font assets live uncompressed in `NISPACK` (`DATA.DAT[1537]`) and are loaded at boot by `0x08851EFC..0x08851FC8` -> `0x088317F8` -> `0x0883EA28`.

## Font files (verified by parsing headers, pixel data, and disassembly of `0x0883D79C..0x0883E640`)

Two font sets exist: **FontA** (font id `0`) and **FontB** (font id `1`, slightly different glyph/bearing tables — likely serif vs gothic or dialogue vs UI; confirm usage per screen in phase 5). Each set consists of 5 files:

| File | Size (B) | Format |
|---|---:|---|
| `FontA.fnt` / `FontB.fnt` | 23,232 | `u16 count (11,615)` + `11,615 × u16` glyph index inside the selected `.ftx` texture |
| `FontA.ftd` / `FontB.ftd` | 23,232 | `u16 count (11,615)` + `11,615 × (s8 left_trim, s8 right_trim)` **built-in proportional (VWF) bearings** |
| `FontA0.ftx` / `FontB0.ftx` | 360,464 / 359,504 | 4bpp antialiased 32×32 glyph atlas: 16-byte header + `npal × 64`-byte RGBA32 CLUT (`npal=16` on A0, `1` on B0) + `702` glyphs (`32 × 22,464`, 512 B/glyph) — ASCII `0x20..0x7E`, symbols, kana (`0x8140..0x889E`) |
| `FontA1.ftx` / `FontB1.ftx` | 1,518,672 | Same format (`npal=1`), `2,966` glyphs (`32 × 94,912`) — JIS Level 1 kanji (`0x889F..0x9872`) |
| `FontA2.ftx` / `FontB2.ftx` | 232,016 | Same format (`npal=1`), `453` glyphs (`32 × 14,496`) — JIS Level 2 kanji (`0x9873..`) |

Total: **4,121 distinct 32×32 4bpp antialiased glyphs** per font, rendered scaled by percentage (`scale / 100`).

## Character indexing (`0x0883E498`, verified from MIPS disassembly)

Given a 16-bit code `$a1` (`b0 = $a1 & 0xFF`, `b1 = ($a1 >> 8) & 0xFF`):
- If `0x20 <= b0 < 0x7F`: `index = b0 - 0x20` (`0..94` = **all 95 printable ASCII characters**).
- Else: `row = b0 - 0x81` (`0x81..0x9F`) or `b0 - 0xC1` (`0xE0..`), `index = row * 192 + (b1 - 0x40) + 0x5F` (`95..11,614`).

**Both 1-byte ASCII (`0x20..0x7E`) AND fullwidth Shift-JIS (`0x8260..0x829A`) already have glyphs in `FontA0.ftx` and proportional bearings in `FontA.ftd`!** (Verified by rendering `A`, `a`, `Ａ`, `ａ` from `FontA0.ftx`: ASCII `A` has `left=8, right=7 -> eff_w=17/32`; ASCII `a` has `left=9, right=7 -> eff_w=16/32`.)

## Proportional width & string stepping (`0x0883DE68..0x0883EEB8`, verified from MIPS disassembly)

- **Built-in VWF:** When proportional mode is enabled (`byte 0x16 == 0`), each character's rendered advance is:
  `advance = (base_w - left_trim - right_trim) * scale / 100`
  where `base_w = 32` (`0x0883E11C`), `left_trim = (s8)ftd[2 + idx*2]` (`0x0883E2C8`), and `right_trim = (s8)ftd[2 + idx*2 + 1]` (`0x0883E3B0`).
- **Special non-drawing spaces (`0x0883D924`, `0x0883E11C`):**
  - `0x0020` (ASCII space) and `0x876E` (`㌻`): skipped by renderer, advance `12` (unscaled? verify in phase 5).
  - `0x8140` (fullwidth space): skipped by renderer, advance `25`.
  - `0x876A` (`㌦`): skipped by renderer, advance `25 * scale / 100`.
- **Important Phase 5 constraints discovered in disassembly:**
  1. **2-byte stepping:** The string draw loop (`0x0883DF10..0x0883E0E8`) and width-measuring loop (`0x0883ECF0..0x0883ED6C`) currently read `lhu` and advance by **2 bytes** (`addiu $s2, 2` / `addiu $s5, 2`). Even though `0x0883E498` supports `0x20..0x7E`, passing raw 1-byte ASCII into `0x0883DE68` would skip every second byte unless those stepping loops (and the dialogue parser) are hooked to step by 1 byte when `b0 < 0x80` (with `ch = b0`).
  2. **64-byte string queue limit:** `0x0883EAD0` (`queue_box`, 11 callers) copies at most `0x40` (64) bytes into its `0x58`-byte queue record (`slti $a1, $a2, 0x40` at `0x0883EC54`), and `0x0883ECF0` measures at most `0x40` bytes (`slti $v0, $s5, 0x40` at `0x0883ED64`). Supporting 1-byte ASCII doubles the effective character capacity of every 64-byte buffer from 32 to 63 characters!
  3. **Glyph cache:** `0x0883D8E4` caches glyphs dynamically into a 512×512 4bpp RAM atlas (`16 × 16 = 256` slots of 32×32 glyphs, LRU/slot search at `0x0883D968`), so up to 256 distinct glyphs can appear on screen simultaneously — far more than English needs.
  4. **Name entry:** The `英数` tab has fullwidth A–Z, a–z and 0–9 in the 80-cell table at BOOT offset `0x833D0`. Test selection, rendering, saved names and variable substitution with mixed case before deciding how to support ASCII.

## Text size (read from the code in phase 6; not yet tried in the emulator)

- `queue_box` `0x0883EAD0` multiplies the scale of every string by one global percentage, the word at `0x08884874` (75).
- The drawing calls of the menus pass a step to `0x088320DC`: a negative step n gives `100 + 10n` percent of that, so
  75, 67, 60, 52, 45 for 0, -1, -2, -3, -4. `0x088321B8` measures the same way.
- `0x08839100` already lowers the step of a save slot's name until it fits: the pattern to copy for keywords.
- So the sizes in `tools/fit.py` (`ENGLISH`: box -> pixels, percent) are changes of arguments, not of the font. The build
  of phase 7 has to set each of them; a box without a row there keeps the size in `docs/boxes.tsv`.

## What the English needs from the build (phase 7)

- `tools/fit.py` lays each string out. `[np]` in its result is a page turn the Japanese does not have: end the message
  there with `0004` and open the next with `0003` (see the marker notes: `[p]` waits, only a new message clears the box).
- No byte limits were enforced on the English: the 64-byte queue (31 letters at 2 bytes each), the 45 bytes of a logic
  topic and the BOOT.BIN string slots all have to be lifted (one byte per letter, or longer buffers and moved strings).
- Sound Room: titles from x 53, conditions from x 158 (D15). A few keywords are wider than the list's 148 px at 45%.
- Save dialogs: the button gap in `boot:084b6c` ("     or      button to continue.") has to match the button signs.
- `../hayarigami-portable-jpn-psp-caravan-en` (the first Portable game, phase 7 done) solved the same limits in a close
  relative of this engine: its `docs/re/text-engine.md` and `tools/bootpatch.py`.
