# English engine probe and width gate

Run `python -X utf8 tools/marker.py --check`. This needs the pinned ISO,
`pyeboot`, PPSSPPHeadless and the skill. It produces a disposable
`build/marker.iso`. The default identity build and the JSON are untouched.
The gate rebuilds and smoke-boots every time. It reuses a completed tour
only if the ISO, tour code, box table, captures and glyph logs still hash
the same. To force another tour, run `python -X utf8 tools/debug/measure.py`.
A fresh tour needs one emulator slot for roughly a minute, longer on a
busy machine. All intermediate states come from that boot.

## Files and coverage

- [boxes.tsv](../boxes.tsv) has 50 window budgets in native 480×272 pixels.
  In the notes, A75 means FontA at 75 percent. Budgets are safe areas with
  margin for controls and adjacent fields. They are not character counts.
  The `px` mode delegates widths to `tools/windows.py`. The skill's
  `boxes.py` checks group coverage and evidence.
- `work/marker/text.tsv` has 87,014 placements. Rows with multiple uses
  get #2, #3 etc. The first save-preview line also appears in the dialogue
  and replay checks. The conditional alternatives in a single span are
  counted together conservatively. Split the alternatives when fitting
  final text. Rendered choices have their own inset.
- The 30,050 candidate rows get synthetic targets. Labels use base 62 in
  original offset order within each box, starting at 0. Choices change
  the leading digit for each option. Small fixed fields use compact IDs.
  Name defaults are odd-length case probes. Numeric constants, punctuation
  in clocks and printf arguments must retain their function. The 917 data
  rows stay out, including keyboards and unindexed database records.
  Three UTF-8 savedata metadata fields and PARAM.SFO TITLE are checked
  against byte slots separately. The firmware owns these, with no in-game
  window. The grid uses the original 80-cell alphanumeric page.
- `work/marker/shots/*.png` shows the boxes. Sidecars record the last
  glyph array at 0x089D7FC0 + 0x57780. The game resets the active count
  before the frame stop. Old glyphs may remain after the current run.
  Use the PNG to judge the actual frame, not the tail of a log.
  The tour asserts 24 characteristic runs, RAM modes and the mixed-case
  name in the plain save. The off-screen portion of the legacy adjustment
  page is outside the PSP viewport even in the original code (y=300..370).
  The heading and X/Y labels were reached by forcing options substate 1.
  The new-music notice uses selection substate 2.

## Insertion

`tools/insert.py` keeps two bytes per glyph. Unassigned CP932 lead 85
with trails 40..9F skipping 7F aliases the original ASCII glyphs in
both font sets. Use printable ASCII in English targets. The font's yen
sign at ASCII 5C is replaced with a mirrored slash. A space has 10/10
bearings. Advance is the scaled 32 px cell minus each separately
truncated scaled bearing. The script reader accepts runs beyond 31
characters. The queued UI path still needs a NUL within 64 bytes.
The marker uses no new font and makes no changes to machine instructions.

The first large probe (8,168,648-byte story with separate kanji atlases)
crashed during startup at the render callback dispatcher 0880EDBC.
A smaller probe booted. The signed gate build retains both Latin/kana
pages and shares A1/A2 for the two sets of kanji, including A's indices
and bearings. NISPACK stores two names for the same data, saving about
1.75 MB without dropping input characters. The verified resident size
is 12,692,496 bytes with a 7,329,308-byte story. This is a tested size,
not a maximum. Cold-boot and revisit busy scenes if the resident grows.
The ISO writer appends the expanded DATA.DAT. Do not distribute the ISO.

All original absolute label destinations are moved and checked. Commands
and intervening labels between split spans retain their order. The
inserter updates variable keyword lengths and pointers, both logic index
levels, database line counts and record pointers, and the SFO size.
Fixed slots fail on overflow. BOOT text remains in place and the newly
signed EBOOT is decrypted and compared to the edited BOOT during build.

## Translation handoff

- Dialogue and narration use x16, four rows at 29 px pitch. See
  `full.png` and `page.png` for 424 and 423 px lines, each with the arrow
  on row four. A lone [p] waits but leaves old lines visible. Follow
  the existing 0004/0003 message boundary for a fresh page. Handle read
  flags and saved message counters before adding new message headers.
  Keep choice rows within 398 px. Preserve commands even when moving text.
- The input grid accepts uppercase and lowercase. The tour enters Ａｂ,
  confirms both names, stages the real name variables, writes slot 1 and
  verifies the saved bytes. The save list automatically scales the name
  below 171 px at 08839100. The adjacent chapter comes from +0x20, the
  short field, at 0884FC94. Five input cells are available per part.
  The original BOOT defaults only hold three two-byte letters each.
  Expand or relocate defaults for Junya and Kazami and test the longer
  names before insertion. Check BOOT references individually. Other
  likely relocation needs include Sound Room titles and menu captions.
- Database bodies have blank first and last rows, with the final
  original exception using a spacer. Keep the guards. `article.png`
  starts on 0.1 and `scroll.png` ends on 0.L. The detail title is art.
  Treat logic profile line counts as structural. Credit positions use
  per-slot opcode 057B, with multiple scales and columns. Reposition the
  English lines per card in phase 7. The measured budget is conservative
  for single-column names. Check button icons in save-completion messages.
- Japanese source widths can exceed the English safe areas. In particular
  the original uses branch-dependent lines, dynamic scale, positioning,
  shorter names and tighter margins. Never infer English budgets from a
  Japanese character count. The gate checks synthetic text, not the final
  script, layouts of every individual credit card, text drawn as graphics,
  glyphs generated outside the extracted inventory or actual PSP hardware.
  Follow with the translation, fit and visual QA phases.
