# Non-scenario text sources (`NISPACK` data files and `BOOT.BIN`)

## Summary

| Source | Size (B) | Encoding | Contents | DS overlap | State |
|---|---:|---|---|---|---|
| `NISPACK/OccultFile.dat` | 238,156 | XOR 0xFF CP932 | 200 urban-legend database entries (200 titles, 5,232 body lines) | 200/200 titles, 163/200 exact bodies | verified by parse |
| `NISPACK/logic.dat` | 99,956 | XOR 0xFF CP932 | 8 Reasoning Logic boards (190 profiles = 760 lines, 127 topics = 806 slots) | same boards as DS | verified by parse |
| `NISPACK/keyword.dat` | 18,966 | **plain** CP932 | 432 keywords + readings (slot 0 is blank space) | 432/432 (100%) | verified by parse |
| `NISPACK/Selecter.dat` | 800 | XOR 0xFF CP932 | 10 chapter titles + 10 short titles | 10/10 (100%) | verified by parse |
| `BOOT.BIN` (`.data`, SJIS) | 339 strings + 50 grids | **plain** CP932 | Menus, save/load/MS dialogs, Logic UI, default names (`風海`/`純也`), Sound Room titles & unlock conditions | partial (PSP-specific MS dialogs) | verified by scan + xrefs |
| `BOOT.BIN` (`.data`, UTF-8) | 3 strings | **UTF-8** | PSP savedata SFO title, read/DB % subtitle, system-data description | PSP-specific | verified by scan + xrefs |
| `PSP_GAME/PARAM.SFO` | 1 string | **UTF-8** | XMB game title (`流行り神２ＰＯＲＴＡＢＬＥ`, 128-byte slot) | — | verified via `sfo.py` |

## Data file layouts (verified by parsing all records)

- **`OccultFile.dat`**: `u32 count (200)`, then 200 pairs `(u32 id, u32 offset)`. Each record: `u16 category, u16 id, u16 unk (1), u16 line_count`, 70-byte XOR-0xFF title (NUL-padded), 14 bytes metadata, then `line_count` NUL-terminated XOR-0xFF body lines (max original line 52 bytes), padded to 4-byte alignment. (Same structure as DS; PSP has slightly different line wrapping -> 238 KB vs DS 191 KB.)
- **`logic.dat`**: `u32 count (8)`, then 8 pairs `(u32 id, u32 offset)`. Inside each section, every non-zero `u32` from `section + 0x10` up to the first record offset is an absolute file offset to a record:
  - **Profile record** has `u16 id, u16 lines` followed by four NUL-terminated XOR-0xFF strings, padded to 4.
  - **Topic record** has `u8 id, u8 slots, u16 flag` followed by `slots` × `0x30`-byte entries (u16 ID and 46-byte field). Flag is 0 on the first five boards and 1 on the last three. Read only to the first NUL. The unused bytes often contain garbage. Each board also has a topic zero with keyword IDs and empty strings.
  - **Layout records** (517 records) hold coordinates and link metadata.
- **`keyword.dat`** has `u32 count (433)`, then 433 × 28-byte records `(u16 id, u16 word_bytes, u32 word_off, u32 category, u16 family_bytes, u16 given_bytes, u32 family_off, u32 given_off, u32 flags)` pointing into a plain CP932 string pool (NUL-terminated, 2-byte aligned). The last 412 bytes duplicate the end of the pool.
- **`Selecter.dat`** has `u32 count (10)` and 10 `u32` offsets. Each record holds a 32-byte XOR-0xFF title, a 16-byte XOR-0xFF short title and 28 bytes of metadata (24 for the prologue).

## `BOOT.BIN` string ranges (verified by scan and xref lookup)

All addresses below are `BOOT.BIN` file offsets (`vaddr = 0x08803FAC + off`). Strings are referenced by both `.data` 32-bit pointers and `.text` `lui`/`addiu` pairs (static `ET_EXEC`, zero relocations).

| File offset range | Vaddr range | Encoding | Count | Contents |
|---|---|---|---:|---|
| `0x763E0..0x76A00` | `0x0887A38C..0x0887A9AC` | CP932 | 24 | Name-entry prompts, skip/auto/log labels, screen-adjust prompt, new-BGM notice, default names (`純也` at `0x769F4`, `風海` at `0x769FC`, loaded via `lui`/`addiu` at `0x08850C34`) |
| `0x7DBF0..0x7DC13` | `0x08881B9C..0x08881BBF` | CP932 | 5 | `道明寺`, `秋彦`, `風海`, `純也`, `亜`. Name references at file offsets `0x1CD5C..0x1CE5C`. |
| `0x7FB8C..0x7FDB7` | `0x08883B38..0x08883D63` | CP932 | 22 | Yes/No (`はい`/`いいえ`), Scenario Select, Play Time (`%s：%s：%s`), Save/Load slot status (`全体既読率`, `ＤＢ取得率`, `総プレイ時間`) |
| `0x808D4..0x809A0` | `0x08884880..0x0888494C` | CP932 | 14 | Reasoning Logic mode & button help labels (`フリーカーソルモード`, `ズームアウト`, `キーワード一覧`, etc.) |
| `0x809E8..0x83563` | `0x08884994..0x0888750F` | CP932 | 16 + 3,441 cells | Name-entry labels, 3-byte NUL-terminated cells. The directory at `0x8325C` pairs pointers to counts and lists for 46 kana. The separate 80-cell grid at `0x833D0` contains fullwidth digits, both Latin cases and a dash. |
| `0x83564..0x83BFF` | `0x08887510..0x08887BAB` | CP932 | 84 | In-game menu table at `0x835B4` (10 × 24-byte structs with `char label[16]` and two function pointers), Shortcut Box labels, coordinates, return prompts and a third copy of `風海` at `0x836B0`, `純也` at `0x836C4`. |
| `0x84768..0x84860` | `0x08888714..0x0888880C` | **UTF-8** | 3 | PSP savedata metadata (`流行り神２ＰＯＲＴＡＢＬＥ`, `既読率 %d％　取得率 %d％`, system-save description) |
| `0x84868..0x850C7` | `0x08888814..0x08889073` | CP932 | 58 | Memory Stick save/load/delete/error dialogs (`㌣` = `™`, `㌻` = half-width space, `%s` KB placeholders) |
| `0x850C8..0x8567B` | `0x08889074..0x08889627` | CP932 | 116 | Sound Room track titles (incl. `聴いｔｅハ逝ケなイ唄`, `濫㌃`, `挿入歌`), unlock conditions, exit prompt and time strings |
