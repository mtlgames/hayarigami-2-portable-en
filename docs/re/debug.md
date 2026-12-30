# Engine state machine, debug warps, and string viewer

All addresses are static MIPS virtual addresses in `BOOT.BIN` (`ET_EXEC` at `0x08804000`, zero relocations), verified
by disassembly and live PPSSPPHeadless WebSocket reads/writes (`tools/debug/warp.py`, `tools/debug/view.py`).

## Main game mode dispatcher (`0x088523F4`, verified)

Controlled by `u32` at **`0x08A48F04`** (`0x08A50000 - 0x70FC`). Each screen has an `(init, loop)` pair `(N, N+1)`:

| Mode | Init / Loop | Screen | Substate RAM |
|---|---|---|---|
| `0x2328` | boot check | Initial Memory Stick check | — |
| `0x000A` / `0x000B` | `0x08847254` / `0x08848058` | Save / Load / Delete | `0x08A45640` (`u8[4]`) |
| `0x0064` / `0x0065` | `0x0884FF8C` / `0x0885007C` | Title screen | `0x08A48188` (`4`=menu, `7`=New Game submenu), `0x08A48190` (`u32` cursor `0..3`) |
| `0x00C8` / `0x00C9` | `0x088490F8` / `0x08849C34` | Story / scenario playback | `0x08A4570C` (`1`=Shortcut Box, `2`=Backlog, `5`=Hide window) |
| `0x0190` / `0x0191` | `0x08844D38` / `0x08846988` | Name Entry (`氏名変更` / `L2`) | — |
| `0x01F4` / `0x01F5` | `0x0884AFC4` / `0x0884B0B0` | Occult File Database | `0x08A45740` (`1`=list, `2`=entry detail) |
| `0x0258` / `0x0259` | `0x0884CD40` / `0x0884CE0C` | Options & Key Config | `0x08A47D5C` (`0`=main, `3`=Key Config), `0x08A47D61` (cursor `0..4`) |
| `0x028A` / `0x028B` | `0x08876B2C` / `0x088778A0` | Sound Room (`音物保管室`) | — |
| `0x02BC` / `0x02BD` | `0x08841BC4` / `0x08841F24` | Reasoning Logic board | — |
| `0x0320` / `0x0321` | `0x0884E7F8` / `0x0884EA04` | Scenario Select | — |
| `0x0460` / `0x0461` | `0x088484D0` / `0x08848548` | In-game Menu | `0x08A45660` (`1`=menu, `4`=confirm, `5`=name) |

Note: `bg9562` (TV brightness adjustment, `DATA.DAT[434]`) has **zero** references in `BOOT.BIN` (unused PS2 leftover).

## Story warp mechanism (verified)

- `0x08A47DB4` holds a pointer to the `Selecter.dat` entry pointer table in RAM (`entry0 = *(u32*)(*(u32*)0x08A47DB4)`).
- When selecting Title -> New Game -> `序章より開始`, `0x0884ECF0..0x0884ED14` reads `chapter_id = *(u8*)(entry0 + 0x44)`
  and `start_label = *(u32*)(entry0 + 0x30)`, initializes the chapter's label lookup table (`0x08826320`, which always
  includes all labels `< 10001` plus the chapter's range), and calls `0x0884ADD4(start_label)` -> `0x088264D0(0, label, 0)`.
- Writing `target_label` and `target_chapter` into `entry0` in RAM before confirming `序章より開始` warps cleanly to
  any of the 2,120 labels (every chapter, choice, Self-Question, evaluation, Game Over, ending, and both credit rolls
  `L6001` / `L7000`) through the engine's native initializer with zero breakpoints.
- **Reasoning Logic verification scenes (`story_logic:`):** each chapter's opening label executes `0x07D8(chap_id)` to
  load that chapter's Logic board and clear `LOGIC_SAVE` (`0x08A395A4`, 64 `u32` selected-answer slots at
  `0x08A395E4..0x08A396E3`, read by `0x08843A24` / opcode `0x07D6`). Warping straight to a Logic verification label
  without `0x07D8` dereferences NULL (`0x00000009` at `0x0883F2FC`). `warp.py`'s `story_logic:` enters the chapter's
  opening label, stages `[0x07D8(chap_id), 0x02BD(0,0), 0x0065(target_label)]` at `story_base + 0x100`, and optionally
  seeds `0x08A395E4` with the branch's answer ID (`0x1324`, `0x1398`, `0x1457`) after `0x07D8` finishes so `0x07D6`
  enters the full Logic Verification dialogue.

## Script thread 0 & String Viewer (`tools/debug/view.py`, verified)

- `0x0893A550` (`u32`): RAM base pointer to resident `NISPACK/story.dat`.
- Thread 0 struct at **`0x0893A554`** (stride `0x3A0`):
  - `+0x00` (`0x0893A554`, `u8`): thread state (`0`=stopped — exits Story mode back to Scenario Select!, `1`=running, `7`=message box active, `12`=choice menu)
  - `+0x01` (`0x0893A555`, `u8`): substate (in state 7: `0`=typing, `1`=page finished & waiting for circle)
  - `+0x08` (`0x0893A55C`, `u32`): current `label_id`
  - `+0x0C` (`0x0893A560`, `u32`): `label_file_offset` (relative to `story.dat` base)
  - `+0x14` (`0x0893A568`, `u32`): `pc_rel_offset` (added to `story_base + label_file_offset` via 32-bit `addu`)
- The 16 KB label table at `story_base + 0x08..0x4247` is unused during message playback (`0x08826284` uses the sorted
  chapter copy at `0x089509B8`). `tools/debug/view.py` stages any `0x0003..0x0004` message slice (max 5,016 B) plus a
  trailing `0x00C9` long wait (`FF 06 C9 00 FF 7F 00 00`, keeping thread 0 alive so Story mode never exits) at
  `story_base + 0x100`, redirects thread 0 atomically while paused to `(label_id, 0x100, 0, state=1)`, waits for
  `state==7, sub==1` (or `state==12`), captures each finished page, logs `TEXT <hex offset>` for `textcover.py`, and
  advances to the next message once `pc` passes `0x0004`.

## Controls & in-game triggers (verified from `0x08814F08`, `0x08849210`, `0x08849500`, `0x08849604`)

- `circle`: confirm / advance text; `cross`: cancel; `triangle`: In-Game Menu (`0x460`, requires `GAME_FLAGS` bit 3);
  `square`: Shortcut Box (`0x08A4570C = 1`); `rtrigger`: Backlog (`0x08A4570C = 2`); `ltrigger`: Auto-Play toggle;
  `select`/`start`: quick Save/Load.

## Save format

Documented in [`tools/debug/save_layout.md`](../../tools/debug/save_layout.md); edited by `tools/debug/save.py` under
`tools/debug/plain_save.ini` (`EncryptSave = False`).
