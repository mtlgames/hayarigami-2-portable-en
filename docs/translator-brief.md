# Translator brief - Hayarigami 2 Portable (PSP, 2009)

You translate part of the Japanese script of Hayarigami 2 into English for a fan patch: a first-person horror detective
visual novel about urban legends, where every case has a scientific and an occult answer.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next.
Do all translation yourself; do not dispatch subagents. Never edit anything outside `work/tl/`.
Read files over ~4 KB in parts (Read with offset/limit, about 60 lines a part); a whole read may come back cut.

## Read first (once)
1. `docs/style-reference.md` - voices, address forms, example pairs. Match these voices.
2. `docs/synopsis.md` - the section of your episode and "Everyone". Its **Keep** lines are binding: they protect twists.
3. `work/tl/<batch>.draft.tsv` (`id<TAB>why it was not carried over<TAB>draft`): the finished DS translation of the
   same story, cut at the nearest matching lines. Keep its wording wherever it fits. Usually the Japanese is the same
   and only an effect code moved into the middle of an English sentence: put each code where the same thought ends. But
   many drafts belong to a neighbouring line, miss a part or are empty: the Japanese decides, always.
   `work/tl/<batch>.context.txt` shows each of your lines (`>>`) between its neighbours, whose English is finished: yours
   must read on from the line before and into the one after, without repeating or skipping anything.
4. `build/terms_<batch>.txt` for each batch - binding names and terms (full table in `glossary.md`).

## Input: `work/tl/<batch>.tsv`
`id<TAB>portrait<TAB>label or box<TAB>limit<TAB>Japanese`, in script order.
- *Portrait* is the picture on screen when the message starts: a hint, often NOT the speaker. The narrator is
  never shown. Decide the speaker from the speech style and the flow.
- *Label* is the script label number. When it changes, the next lines may be another branch, not what happens next.

## Codes (copy each one, in the same order; the check enforces it)
| Code | Meaning |
|---|---|
| `[p]` `[e]` | end of the message: keep at the end |
| `[w]` | waits for a key, then goes on below: a natural pause between two sentences or two speakers |
| `[c1]` `[c2]` | an effect (sound, pause, picture): keep it at the same point of the sentence |
| `[choice1]text[/choice]` | one option the player picks; the question and all options share one box of 4 rows, each option one row (about 40 characters). Keep the `[n]` before the first |
| `[name:0]` `[name:1]` | the player's surname / given name. Full name: `[name:1] [name:0]` |
| `[v1=看護師]` | the game draws this keyword's fixed English, listed after `=` in the terms file as `[v:看護師] -> nurse`. Write only `[v1]` and make the sentence fit that word as it stands (its capitals, singular, no article inside) |
| `[kw:5]word[/kw]` | marks a word for the database: wrap the English word or phrase that matches |
| `[n]` | a line break that matters (a heading, a list, a letter). Elsewhere never write one: the game wraps the text itself |

Special messages:
- *Title cards* (警視庁非公認事件記録, one code per character) type themselves out. Spread the codes through the words:
  `  [c1]Un[c2]offi[c3]cial [c4]Metro[c5]politan [c6]Po[c7]lice [c8]Case [c9]Fi[c10]le[c11][n]  [c12]Ka[c13]-[c14]2[c15]6[n][c16]  [c17]"[c18]Koku[c19]an[c20]ten[c21]"[c22][e]`
  (か－２６ is Ka-26, 未登録 is Unregistered, 被験者 is Subject).
- *Tutorials*: 【チュートリアル『推理ロジック』】 is `Tutorial: Deduction Logic`, no brackets (square ones are only for codes).
  A code right before マーク draws the badge itself: "marked with a [c1] symbol".

No length limit for messages: extra pages are added on their own. A row holds about 43 characters.
Button signs are drawn by a code before ボタン: "Press the [c1] Button".

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII: straight quotes, `...`, `--`; also allowed: é ♪ ○ × ■.

## Validate
`python -X utf8 tools/batches.py check <batch>` from the repo root; fix every reported id until it prints OK. If the check
demands a glossary name that would read badly there, still use the name. Try one line with
`python -X utf8 tools/batches.py fit "text" --id <id>`.

## Style
- Faithful: keep the information and the order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt
  wordplay so the joke still lands (no translator notes).
- Prose a novel reader would enjoy: vary sentence openings, no stacked "It was... that", no literal 「〜ようだ」 chains
  ("it seemed that it appeared"). 「…………」 alone is "...".
- Keep the speaker audible: register markers become the English devices of the style table. A line any speaker could have
  said is a mistake.
- Read each scene back as English only, once it is done. The usual failures: a dropped subject given to the wrong person
  ("you" for "she", "sir" to a woman), a set phrase taken word by word (そうですね as "None"), three clauses piled up in
  Japanese order, an idiom that means something else.
- Two speakers in one message are divided by `[w]` or by closing and opening quotes: keep each speech in its own quotes.
- A speech that runs over several messages opens with a quote in the first and closes in the last, as in the Japanese.
- Clues are exact: times, numbers, left and right, who said what, colors, smells. Vague Japanese stays vague: 犯人, 人物,
  あの人, 相手 get no gender ("the culprit", "the figure", "they") unless the text has given one.
- Clock times: "2 PM", "2:10 PM", "a little after 11 at night". Ages, counts under ten and floors in words, larger in digits.
- Fix obvious typos of the Japanese silently and report them as `UNSURE`.
- Clock times also go 12-hour in timelines, ranges and choices ("1:25 to 1:45 PM").
- Quotes: 「」 is "...", 『』 is '...', speech over the phone and quoted letters too. ！？ and ？！ are both "!?".
- Repeated lines (letters, mails, catchphrases in the synopsis) use the fixed wording. Before you word a letter, mail,
  message on a wall or a line quoted from an earlier scene, grep `script/` and `work/tl/*.out.tsv` for its Japanese.
- Phone メール is "mail" ("I got a mail"), never "text". Dashes are always "--", never longer.
- Calques the reviewers keep finding: 口を開いた "spoke up" (not "opened his mouth"), 微妙な顔 "an awkward look", 人が悪い
  "that's mean of you", 〜のことが……？ asks about feelings.
- Kogure's であります lines keep "sir" / "ma'am" even when short, angry or factual; with Yuuka he is gruff and plain. Check
  that a line is his before adding it. A sentence that runs over two messages must read whole when the two are joined.
- An ominous line with no subject or object (もう逃がさない) stays as open in English ("No getting away now").
- Before a short reply (そう, いいえ, 何故そう思う) or a quoted promise, look at who asked what in the line before.
- A guess of the narrator's (例えば, とか, かもしれない) stays a guess: "Say he had...", never a plain fact.

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this, no summary of the story)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
