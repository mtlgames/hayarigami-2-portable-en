# PSP script extraction

Run `python -X utf8 tools/extract.py --check` from the repository root. It checks
the pinned ISO, reads BOOT and PARAM.SFO directly and follows the DATA.DAT
directory into NISPACK. It never reads the unpacked working copy or the build.
The same check runs under `tools/check.py` when the ISO is present.

A first dump uses `python -X utf8 tools/extract.py`. It refuses to overwrite
any script file. Only use `--force` when deliberately discarding all edits.
The target field defaults to `en` and can be selected with `--lang`.

## Editing

Each row in `script/*.json` represents one disjoint span. Edit the target,
`notes` and `status`. Leave `data` rows alone. Original Japanese, including
spaces and punctuation, remains in `jp`. A row's ID gives the bank and hex
start offset in the original member. `end` is exclusive and includes padding.
`max` gives available payload bytes before the terminating NUL for an in-place
field. Measure the rendered pixel width separately in phase 5.

The nine story files group rows by 512 KiB start-offset range. `label` is the
current numeric label. Pass `msg` to `tools/debug/view.py` to see the parent
message. The ID of a message part points to the first byte after its header,
intervening label or credit command. A message can span several rows. Keep
the original command order, including any commands between adjacent rows.

- `[n]`, `[p]`, `[w]`, `[e]` are the four line/page controls in [script.md](script.md).
  In database bodies and logic profiles `[n]` separates NUL-terminated lines.
  `[lf]` is a literal line feed in system strings.
- `[rb:reading]…[/rb]` carries ruby. `[kw:id=word]` records a keyword separately
  from the visible word. `[name:0]` and `[name:1]` insert surname and given name.
- `[wait:decimal]`, `[pause:hex]`, `[var:hex]`, `[choice:hex]…[/choice]`
  and `[c:opcode:hex]` retain control arguments. Argument-free commands
  omit the last colon. `[XX]` preserves a single unknown byte.
- `refs` on BOOT rows lists file offsets of candidate literal pointers,
  pairs of MIPS instructions, isolated low halves or indexed table entries.
  Inspect shared registers and address calculations before relocating any of them.

## Coverage on the pinned ISO

| Bank | Rows | Check |
|---|---:|---|
| story | 27,790 | Walk to EOF, 266,999 commands, 2,120 exact label targets, 3,311 jumps, 271 calls with label arguments, 27,415 message IDs and 73,851 runs |
| occult | 469 | 200 indexed titles and bodies, 5,232 body lines, 69 unindexed rows |
| logic | 996 | All 842 record pointers, 190 profiles and 806 topic slots across eight boards |
| keyword | 1,299 | All three pointers and lengths per record including empty readings and blank slot zero |
| chapter | 20 | Both titles at each of ten offsets |
| boot | 392 | 339 CP932 strings, 50 keyboard arrays and three UTF-8 savedata fields |
| sfo | 1 | UTF-8 TITLE slot and stored length |

The extractor re-encodes every row and compares its entire span with the source.
It checks the source fields of the committed JSON against this fresh extraction.
It also scans for kana outside the parsed ranges. A separate search of the other
1,537 DATA.DAT members found no plain or inverted CP932 occurrences of
`風海`, `純也` or `流行り神`.

- There are 24 labels and one credit command inside open messages. Splitting
  there preserves all 25 boundaries. The two stray runs, control-only parts
  and two blank credit sequences are data. The actual credit text is extracted.
- The final indexed database entry ends at byte 195044. An unindexed fragment
  follows, then 34 records from byte 196820 to EOF. Preserve these as data.
  The keyword pool ends at byte 18554 and has a verified duplicate suffix.
- Keep the bytes after each logic slot's first NUL intact. Topic zero repeats
  identical empty fields within each board. The 41 topics with flag 1 on the
  last three boards account for 250 additional text slots.
- Keyboard tables, isolated `亜` samples and spacing constants are data.
  The BOOT halfword sequence near `0x7B98D` resembles kana in a byte scan.

This checks the known static text ranges. It cannot prove which strings the
engine displays, whether it constructs additional text in code, or whether
translated text fits. Verify those in the marker build. Graphics and movie
captions are tracked in [graphics.md](graphics.md).
