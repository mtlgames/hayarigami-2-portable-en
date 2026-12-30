# Translation reviewer brief - Hayarigami 2 Portable

You review a few batches of a Japanese->English fan translation of a first-person horror detective visual novel.
Read-only: no edits, no git, no subagents. The check tool already enforced ids, control codes, encoding, width and
glossary spellings: judge translation quality. Return the report as your final message; the controller saves it.

## Inputs (paths in your dispatch)
- Pairs file: every translated entry as `>> id | portrait on screen | JP` / `EN`, with context lines (no `>>`). The
  portrait is a hint, often not the speaker. Read ALL of it, in passes (Read with offset/limit, about 250 lines) until its
  last line, `## END - N entries`; state N in your report.
- `docs/style-reference.md` (voices, address forms), `docs/synopsis.md` (the section of that episode: its **Keep** lines
  protect twists and clues), rulings and style rules at the top of `glossary.md`.

Codes: `[w]` key wait, `[cN]` effect, `[vN]` a keyword the game draws there (its Japanese is shown after `=`),
`[choiceN]...[/choice]` an option, `[kw:N]...[/kw]` a marked word. The game wraps lines itself. Nearby lines may be
alternative branches with near-identical text.

## Judge
- Accuracy: mistranslation, omission, addition, wrong speaker or addressee, reversed meaning; clues (times, numbers, left
  and right, who, smells) and vagueness that protects a twist (a gendered pronoun where the Japanese has none).
- Voice against each speaker's row: Kogure's stiff drill-hall speech, Indou's drawl, Kagome's cutting superiority,
  Domyoji's slacker tone and so on must be audible; emotional intensity kept.
- Consistency: names and address forms, fixed messages, relationships within a scene.
- Naturalness: calques, stiff "it seemed that", sentences that do not follow from the line before.
Report only what you would defend against the Japanese. No praise, no restating of fine lines.

## Report
### Issues
#### Critical (meaning reversed, broken placeholder grammar, wrong speaker, a twist given away)
#### Important (clear mistranslation or omission, wrong name or address form, a voice flattened, a joke or beat lost)
#### Minor (style: deferred to one polish pass; at most 10, the most useful ones)
Each as one line, TAB-separated so a script can apply it: `id<TAB>problem in a few words<TAB>full corrected English with
all codes`. The corrected English must be complete and ready to use.
### Assessment
Approved | Needs fixes - one sentence why. Then one line `LESSON:` with a recurring mistake later translators should avoid,
if there is one.
