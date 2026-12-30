# Non-scenario text sources (`NISPACK` data files and `BOOT.BIN`)

## Summary

| Source | Size (B) | Encoding | Contents | DS overlap | State |
|---|---:|---|---|---|---|
| `NISPACK/OccultFile.dat` | 238,156 | XOR 0xFF CP932 | 200 urban-legend database entries (200 titles, 5,232 body lines) | 200/200 titles, 163/200 exact bodies | verified by parse |
| `NISPACK/logic.dat` | 99,956 | XOR 0xFF CP932 | 8 Reasoning Logic boards (193 profiles = 775 lines, 86 topics = 556 slots) | same boards as DS | verified by parse |
| `NISPACK/keyword.dat` | 18,966 | **plain** CP932 | 432 keywords + readings (slot 0 is blank space) | 432/432 (100%) | verified by parse |
| `NISPACK/Selecter.dat` | 800 | XOR 0xFF CP932 | 10 chapter titles + 10 short titles | 10/10 (100%) | verified by parse |
| `BOOT.BIN` (`.data`, SJIS) | ~260 strings | **plain** CP932 | Menus, save/load/MS dialogs, Logic UI, default names (`風海`/`純也`), Sound Room titles & unlock conditions | partial (PSP-specific MS dialogs) | verified by scan + xrefs |
| `BOOT.BIN` (`.data`, UTF-8) | 3 strings | **UTF-8** | PSP savedata SFO title, read/DB % subtitle, system-data description | PSP-specific | verified by scan + xrefs |
| `PSP_GAME/PARAM.SFO` | 1 string | **UTF-8** | XMB game title (`流行り神２ＰＯＲＴＡＢＬＥ`, 128-byte slot) | — | verified via `sfo.py` |

## Data file layouts (verified by parsing all records)

- **`OccultFile.dat`**: `u32 count (200)`, then 200 pairs `(u32 id, u32 offset)`. Each record: `u16 category, u16 id, u16 unk (1), u16 line_count`, 70-byte XOR-0xFF title (NUL-padded), 14 bytes metadata, then `line_count` NUL-terminated XOR-0xFF body lines (max original line 52 bytes), padded to 4-byte alignment. (Same structure as DS; PSP has slightly different line wrapping -> 238 KB vs DS 191 KB.)
- **`logic.dat`**: `u32 count (8)`, then 8 pairs `(u32 id, u32 offset)`. Inside each section, every non-zero `u32` from `section + 0x10` up to the first record offset is an absolute file offset to a record:
  - **Profile record:** `u16 id, u16 lines (4 or 5)`, followed by `lines` NUL-terminated XOR-0xFF strings, padded to 4.
  - **Topic record:** `u8 id, u8 slots, u16 0`, followed by `slots` × `0x30`-byte entries (`u16 label_id`, 46-byte NUL-padded XOR-0xFF string).
  - **Layout records** (563 records): node coordinates and link metadata, no text.
- **`keyword.dat`**: Byte-for-byte same size (18,966 B) and layout as DS: `u32 count (433)`, then 433 × 28-byte records `(u16 id, u16 word_bytes, u32 word_off, u32 category, u16 unk, u16 reading_bytes, u32 reading_off1, u32 reading_off2, u32 flags)` pointing into a plain CP932 string pool (NUL-terminated, 2-byte aligned).
- **`Selecter.dat`**: Byte-for-byte same size (800 B) and layout as DS: `u32 count (10)`, 10 `u32` offsets, each record `0x4C` bytes: 32-byte XOR-0xFF title, 16-byte XOR-0xFF short title, 28 bytes other data.

## `BOOT.BIN` string ranges (verified by scan and xref lookup)

All addresses below are `BOOT.BIN` file offsets (`vaddr = 0x08803FAC + off`). Strings are referenced by both `.data` 32-bit pointers and `.text` `lui`/`addiu` pairs (static `ET_EXEC`, zero relocations).

| File offset range | Vaddr range | Encoding | Count | Contents |
|---|---|---|---:|---|
| `0x763E0..0x76A00` | `0x0887A38C..0x0887A9AC` | CP932 | 24 | Name-entry prompts, skip/auto/log labels, screen-adjust prompt, new-BGM notice, default names (`純也` at `0x769F4`, `風海` at `0x769FC`, loaded via `lui`/`addiu` at `0x08850C34`) |
| `0x7FB8C..0x7FDA8` | `0x08883B38..0x08883D54` | CP932 | 16 | Yes/No (`はい`/`いいえ`), Scenario Select, Play Time (`%s：%s：%s`), Save/Load slot status (`全体既読率`, `ＤＢ取得率`, `総プレイ時間`) |
| `0x808D4..0x809A0` | `0x08884880..0x0888494C` | CP932 | 14 | Reasoning Logic mode & button help labels (`フリーカーソルモード`, `ズームアウト`, `キーワード一覧`, etc.) |
| `0x809E8..0x83563` | `0x08884994..0x0888750F` | CP932 | ~3,016 | **Name-entry kana/kanji grid** (data table, 3-byte NUL-terminated entries; **contains 0 Latin letters** — requires English keyboard work in phase 5) |
| `0x83564..0x83BF8` | `0x08887510..0x08887BA4` | CP932 | ~50 | In-game menu table at `0x835B4` (10 × 24-byte structs: `char label[16]` + two `0x0884xxxx` function pointers — `セーブ`, `ロード`, `データ削除`, `オプション`, `データベース`, `氏名変更`, `推理ロジック`, `タイトル画面`, `シナリオ選択`, `戻る`), Shortcut Box labels, return prompts, and **second copy** of default names (`風海` at `0x836B0`, `純也` at `0x836C4`, beside `苗字の変更`/`名前の変更`) |
| `0x84768..0x84860` | `0x08888714..0x0888880C` | **UTF-8** | 3 | PSP savedata metadata (`流行り神２ＰＯＲＴＡＢＬＥ`, `既読率 %d％　取得率 %d％`, system-save description) |
| `0x84868..0x850C0` | `0x08888814..0x0888906C` | CP932 | 60 | Memory Stick save/load/delete/error dialogs (uses `㌣` = `™` and `㌻` = half-width space; `%s` KB placeholders) |
| `0x850C8..0x854B0` | `0x08889074..0x0888945C` | CP932 | 74 | Sound Room track titles (incl. `聴いｔｅハ逝ケなイ唄`, `濫㌃`, `挿入歌`) and unlock conditions (`第零話㌻Ｄランク以上`..`総合既読率１００％`) |
