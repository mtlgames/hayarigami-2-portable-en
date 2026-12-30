# Scenario bytecode (`NISPACK/story.dat`)

File: `story.dat` inside `NISPACK` (`DATA.DAT[1537]`, offset `0x0648000`, size 4,637,052 B, uncompressed).
Unlike the DS version (which split episodes into separate LZ10 `.dat` files), the PSP version combines **all episodes, side stories, prologue, epilogue, and credits** into one `story.dat`.

## File layout (verified: full bytecode walk hits exact EOF `0x46C17C`, all 2,120 labels land on `FF 0C 01 00`)

- Header: `u32 code_start` (`0x4248`), `u32 label_count` (`2,120`).
- Label table: `2,120` pairs `(u32 label_id, u32 file_offset)` from `0x08` to `0x4248`. Every label offset lands on an `FF 0C 01 00 <u32 label_id> <u32 arg>` command (opcode `0x0001`).
- **Offsets are absolute in `story.dat`**, so any edit changing script lengths must rebuild the label table.
- Jumps (`0x0065 u32`) target label IDs, not raw file offsets.
- `NISPACK/story.did` (219,324 B): `u32 msg_count` (`27,415` — exact match to `0x0003` count in `story.dat`) followed by 27,415 × 8-byte records (`01 00 00 00 00 00 00 00`, etc.); holds message-read flags/metadata, no file offsets (verified by size and header check).

## Encoding (verified: all 73,851 text runs / 2,225,646 B decode cleanly as CP932 with 0 errors)

- **Shift-JIS (CP932) with every byte XORed with `0xFF`** (same as DS).
- Commands and text runs start on **4-byte boundaries** and are zero-padded to the next multiple of 4. A text run whose byte length is a multiple of 4 has no NUL terminator: the next command's `0xFF` lead byte ends it.
- Special custom CP932 characters verified in `FontA0.ftx` and the renderer (`0x0883D924`, `0x0883E11C`):
  - `0x876E` (`㌻`): non-drawing half-width blank space (skipped by draw routine, fixed advance `12` units before scaling). Used heavily for indent/centering and padding.
  - `0x876A` (`㌦`): non-drawing fullwidth blank space (skipped by draw routine, advance `25 * scale / 100`).
  - `0x876B` (`㌣`): `™` trademark symbol (`メモリースティック™`).
  - `0x8785`, `0x8786`, `0x8787` (`㊤`, `㊥`, `㊦`): left/middle/right horizontal dash segments (`──` / em-dash bars).
- Two tiny stray non-command runs sit outside `0003..0004` (`0x1C878C`: `'60>'`; `0x466558`: `' '`), likely compiler artifacts; preserve verbatim during roundtrip.

## Command format and string-bearing opcodes (verified by full scan: 109 distinct opcodes, 266,999 commands)

Every command begins with `FF <u8 len> <u16 opcode_le> <args...>`, where `len` includes the 4-byte header, padded up to a multiple of 4 (`step = (len + 3) & ~3`).

| Opcode | Count | Payload / Role | State |
|---|---:|---|---|
| `0x0001` | 2,120 | Label target (`len=12`: `u32 label_id, u32 unk`) | verified |
| `0x0003` | 27,415 | Message start (`len=10`: args incl. msg index); followed by text runs + inline codes until `0x0004` (16 messages omit `0x0004` before the next `0x0003`, e.g. timed choices across labels) | verified |
| `0x0004` | 27,402 | Message end (`len=4`) | verified |
| `0x00CC` | 68,335 | Line/page control (`len=6`) with `0000`=`[n]` newline (30,287), `0103`=`[p]` wait+new page (26,491), `0100`=`[w]` wait+new line (11,379), `0003`=`[e]` end/auto-clear (178). Two `[n]` and two `[e]` are outside messages. | verified by walk |
| `0x00D0` / `0x00D1` | 800 / 800 | Ruby reading (`len=8..24`: `u8 text_len`, XOR-0xFF CP932 reading, NUL) / ruby end | verified |
| `0x00D5` | 569 | Protagonist name (`0` = surname, `1` = given name) | verified against DS |
| `0x0074` / `0x0075` | 1,653 / 1,653 | Choice option start / end | verified against DS |
| `0x00C9` / `0x00CA` | 2,290 / 1,415 | Wait / mid-line pause (inside messages) | verified against DS |
| `0x03E9` | 2 | Name-entry prompt (`len=57` odd: 8 header bytes + XOR-0xFF string + NUL, e.g. `苗字（主人公・あなたの苗字を入力して下さい）`) | verified |
| `0x051E` | 11 | Confirmation prompt (`len=24..36`: `u16 byte_len`, XOR-0xFF string, NULs, e.g. `これで決定でよろしいですか？`) | verified |
| `0x0579` | 335 | **Credits / logic slot text** (`len=14..40`, `u32 flags/style`, XOR-0xFF string, two NULs, e.g. `【シナリオ】`, `＜シナリオ構成＞`, `皆川㌻千尋`) | verified |
| `0x07D1` | 462 | Variable string insertion | guess (matches DS) |
| `0x07DD` | 204 | Keyword highlight/registration (`len=10..32`: `u16 id, u8 byte_len`, XOR-0xFF word, NUL, e.g. `シュロン`, `監視するシステム`) | verified |

## Overlap with DS translation (`../hayarigami-2-ds-toshidensetsu-kaii-jiken-en`)

Measured directly against the DS `script/*.tsv` (32,101 rows, stripping tags, fullwidth spaces, and `㌻`):
- **23,114 / 27,401 (84.4%)** of non-empty PSP `0x0003` messages match a DS message **character-for-character**.
- Another **4,100 (15.0%)** match as split/merged DS lines (**99.3% combined overlap**).
- The remaining **187** entries are mostly test strings (`テストです。`, `はいを選びましたね。`) and short lines containing PSP's `㊤㊥㊦` dash glyphs (`「え㊤㊥㊦？」`, `「はい、編纂室㊤㊥㊦」`) whose text also exists in DS with `──`.
