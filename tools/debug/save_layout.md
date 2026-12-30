# PSP Save Data Layout (`ULJS00149`)

Verified by disassembly of `BOOT.BIN` (`0x08818C38..0x08819CB4`, `0x08837390..0x0883C060`, `0x08847254..0x08847CE0`,
`0x0884BFA4..0x0884C060`, `0x08876594..0x088768E0`) and by creating and inspecting unencrypted saves in PPSSPPHeadless
using `tools/debug/plain_save.ini` (`[SystemParam] EncryptSave = False`).

## Files under `PSP/SAVEDATA/`

| Folder | Payload file | Plain size | Contents |
|---|---|---:|---|
| `ULJS00149SYSTEMDATA` | `DATA.DAT` | `5,248` (`0x1480`) B | `SAVE_HDR` (`0x340`) + `SYS_SAVE` (`0x1110`) + `0x30` zero pad |
| `ULJS00149PLAYDATA00`..`39` | `DATA.DAT` | `8,768` (`0x2240`) B | `SAVE_HDR` (`0x340`) + `SYS_SAVE` (`0x1110`) + `PLAY_SAVE` (`0xCB0`) + `LOGIC_SAVE` (`0x140`) |

**Checksums:**
- `ULJS00149SYSTEMDATA/DATA.DAT`: no game-side checksum (`0x04`/`0x08` are `0`).
- `ULJS00149PLAYDATA00..39/DATA.DAT`: LCG-sampled byte checksum computed in `BOOT.BIN` at `0x0883758C..0x088377BC`.
  `u32 seed` at `0x04` (random `0..0x7CFF`); 33 rounds (`s1 = 0..32`, due to `slti $s1, 0x20` before the delay-slot
  `addiu $s1, 1`) × `0x2000` steps of `a3 = (a3 * 0x6D + 0x3FF) & 0xFFFFFFFF` starting at `seed + s1`, summing
  `data[0x1450 + (a3 % 0xDF0)]` into `u32` at `0x08`. Verified exact against game-written saves; `save.py` recomputes
  it automatically (`fix_play_checksum`).
- On a stock PSP / encrypted config, the PSP firmware additionally MACs and encrypts `DATA.DAT` (+16 B). Under
  `tools/debug/plain_save.ini` (`EncryptSave = False`), PPSSPP reads and writes plain unencrypted `DATA.DAT` directly.

## `SAVE_HDR` (`0x0000..0x033F`, RAM `0x08939540`)

| Offset | Size | Type | Field |
|---|---:|---|---|
| `0x0000` | 4 | `u32` | Reserved / flags (0) |
| `0x0004` | 4 | `u32` | LCG checksum seed (`PLAYDATA` only; `0..0x7CFF`) |
| `0x0008` | 4 | `u32` | LCG-sampled checksum of `0x1450..0x223F` (`PLAYDATA` only) |
| `0x0012` | 26 | CP932 NUL | Display player name (`風海　純也`, written by `0x0884729C`; the timestamp follows) |
| `0x002C` | 12 | `u16,5×u8,u32` | Save timestamp (year, month, day, hour, min, sec, usec; `0x08819C14`) |
| `0x003E` | 36 | CP932 NUL | Chapter title shown on save/load slot (`0x08847344`) |
| `0x0062` | 1 | `u8` | Total read percentage (`0..100`, mirrored from `+0x315`) |
| `0x0063` | 1 | `u8` | Occult File DB percentage (`0..100`, mirrored from `+0x316`) |
| `0x0064` | 92 | CP932 NUL | Last dialogue line preview (`0x08847354`) |
| `0x0314` | 1 | `u8` | Sound / stereo option flags (`-0x67AC`) |
| `0x0315` | 1 | `u8` | Total read percentage (`-0x67AB`) |
| `0x0316` | 1 | `u8` | Occult File DB percentage (`-0x67AA`) |
| `0x0317` | 1 | `u8` | Unread skip flag (`-0x67A9`) |
| `0x0318` | 2 | `2×s8` | Screen adjust X/Y (`-0x67A8`, `-0x67A7`) |
| `0x031A` | 3 | `3×s8` | BGM volume (`-0x67A6`), auto-wait, SE volume (`-0x67A4`) |
| `0x031D` | 8 | `8×u8` | Key config mapping (`0..7`) |

## `SYS_SAVE` (`0x0340..0x144F`, size `0x1110`, RAM `0x0893841C`)

When loading or saving any slot, `SYS_SAVE` is merged with RAM (`0x08819AE4` / `0x08819B70`) via bitwise OR for
bitfields and `max()` for best chapter scores.

| File off | Struct off | Size | Contents |
|---|---|---:|---|
| `0x0340` | `+0x0000` | `0x1000` | Read-message bitfield (`story.did`, 27,415 messages, 1 bit each) |
| `0x1340` | `+0x1000` | `0x0100` | **System flags `2000..3999` (`0x7D0..0xF9F`)**, 1 bit per flag (`byte = (id-2000)>>3`, `bit = (id-2000)&7`):<br>- `2000..2199` (`0x7D0..0x897`): **200 Occult File DB entries** (`0x0884BFA4`)<br>- `2400..2408` (`0x960..0x968`): **Scenario Select episode unlock flags** (`Selecter.dat +0x48`)<br>- `2410..2418` (`0x96A..0x972`): **Episode clear flags** (`Selecter.dat +0x3C >> 16`)<br>- `2429` (`0x97D`): **Title -> New Game `シナリオ選択` unlock flag** (`0x08850A70`)<br>- `2440..2485` (`0x988..0x9B5`): **46 Sound Room tracks** (`0x08876594`) |
| `0x1440` | `+0x1100` | `0x0010` | **Best chapter scores (`var 0x0B..0x1A`)**, 16 signed bytes (`0..100`; `100` = S rank) |

## `PLAY_SAVE` (`0x1450..0x20FF`, size `0xCB0`, RAM `0x08939880`)

| File off | Struct off | Size | Type | Field |
|---|---|---:|---|---|
| `0x1450` | `+0x0000` | 2 | `u16` | Saved game mode (`0x00C9` = Story, `0x0320` = Scenario Select) |
| `0x1452` | `+0x0002` | `0x00FE` | bitfield | Story flags `0..1999` (`byte = id>>3`, `bit = id&7`; `0x08818D88`) |
| `0x1C52` | `+0x0802` | 32 | CP932 NUL | Protagonist surname (`風海`, `0x0881900C(0, s)`) |
| `0x1C72` | `+0x0822` | 32 | CP932 NUL | Protagonist given name (`純也`, `0x0881900C(1, s)`) |
| `0x20D4` | `+0x0C84` | 4 | `u32` | Saved `story.dat` label ID (`0x0893A504`) |
| `0x20D8` | `+0x0C88` | 4 | `u32` | Saved 1-based message counter inside label (`0x0893A508`; `0x0881A0D0` increments before comparing, so use `>= 1`, never `0`) |
| `0x20E0` | `+0x0C90` | 1 | `u8` | `GAME_FLAGS` (`0x0893A510`: bit 0 = Logic enabled, bit 3 = In-game menu enabled) |
| `0x20E6` | `+0x0C96` | 1 | `u8` | Current chapter ID (`1..10`, `0x0893A516`; matches `Selecter.dat +0x44`) |

## `LOGIC_SAVE` (`0x2100..0x223F`, size `0x140`, RAM `0x08A395A4`)

Reasoning Logic board state copied verbatim by `0x08844A54` / restored by `0x08844A64`.
