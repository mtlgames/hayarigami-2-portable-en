# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-30 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western name order (given name first). Owner's standing answer. |
| D2 | 2026-12-30 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons. Owner's standing answer. |
| D3 | 2026-12-30 | Credits | stay Japanese, translate | English. Owner's standing answer. |
| D4 | 2026-12-30 | Abbreviations | engine work first (default), abbreviate | Skill default (not asked): full names and terms, engine work before shortening. |
| D5 | 2026-12-30 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards); keep the original Japanese logo only if it has no official English version. Owner's standing answer. |
| D6 | 2026-12-30 | Specs and plans | need approval, pre-approved | Pre-approved: go through every checkpoint without asking. |
| D7 | 2026-12-30 | Existing saves or savestates | - | None provided; build the debug tool as usual. |
| D8 | 2026-12-30 | Review agent | claude, codex, opencode, antigravity | `codex`, through the skill's `review_agent.py` (harness setting; it wins over this file). |
| D9 | 2026-12-30 | Publishing | - | Push commits to `main`; never create a GitHub release or change the repo's visibility. The run ends at a built, verified release zip. |
| D10 | 2026-12-30 | Slow commands | - | Run every check as often as before, but split independent slow work and run it in parallel; measuring scripts should take about a minute unless a reliable answer needs longer. Never overload the machine or weaken a result for speed. |
| D11 | 2026-12-30 | The DS version's translation | - | The owner allows `../hayarigami-2-ds-toshidensetsu-kaii-jiken-en` (v1.0) as a reference. It is the "earlier fan patch" of D2: follow its names and terms, and its rulings in `docs/decisions.md` (ranks, long vowels, dialect) unless this game's text differs. |
| D12 | 2026-12-30 | How to translate this version (not asked) | translate anew, carry the DS English over | Carry it over: `tools/port_ds.py` aligned the Japanese of both versions and reused the DS patch's reviewed English for 28,841 of 30,050 rows; translator agents did the 526 story lines whose Japanese or effect codes differ, the rest (menus, credits, save messages) by hand. |
| D13 | 2026-12-30 | Size of the dialogue text (not asked) | 75% as in Japanese, 67% | 67%, one step of the game's own scale: about 43 characters a row instead of 38. In a 1-in-5 sample 84% of the messages then fit one page, at 75% only 76%. `tools/fit.py` holds the size and width of every box; `docs/re/fonts.md` where the game sets them. |
| D14 | 2026-12-30 | Kana readings over keywords (not asked) | translate, drop | Dropped (`script/keep_jp.txt`): they gloss names that are in English now, as in the DS patch. |
| D15 | 2026-12-30 | Sound Room columns (not asked) | shorten the titles, move the column | The border between title and condition moves from x 130 to 158 in the redrawn background; phase 7 moves the text with it. |
| D16 | 2026-12-30 | A clue that contradicts itself in Japanese (not asked): `story:424db4` puts Kaho at Sumino University, every other line at Seio Women's University | keep, correct | Worded so that both hold: she "was a college student, as I am at Sumino University". |
| D17 | 2026-12-30 | Developer notes left in the Japanese text (not asked): jump notes such as `→89206` in `story:3a02c8`, `3a29f0`, `3a2e18` and three choices | translate, drop | Dropped: they are for the scenario writers, not the player. |
| D18 | 2026-12-30 | Opening movie captions (not asked) | redraw, subtitle, leave | Captions laid over the picture are redrawn; writing on filmed objects stays as scenery; the title logo stays (D5). Same rule as `../hayarigami-portable-jpn-psp-caravan-en`, whose movie tools are used here. |
| D19 | 2026-12-31 | Print inside redrawn pictures that is too small to read or redraw (not asked) | redraw, paint out, keep | Every line a player can read is English. Unreadable print (notice boards, addresses on cards, small place names on the maps, the poster's cast list) stays as art; the poster's tiny credit is dropped, as in the DS version. Whole pictures left alone: `gfx/keep.tsv`. |
| D20 | 2026-12-31 | Yuuka and Asaki have known each other for half a year in one line and almost four in another (not asked) | follow each line, correct one | The English does not say in which year they met. Other findings turned down in review: `docs/story-rulings.md`, `docs/text-rulings.md`. |
| D22 | 2026-12-31 | A save slot holds 25 bytes of name: two long full-width kana names do not fit (not asked) | given name alone, cut mid-name, shorten the name entry | The given name alone. Latin names always fit (one byte a letter). The entry still takes eight kana. |
| D21 | 2026-12-31 | Subtitles for writing filmed in the opening, on screen for under a second (not asked) | everything, too fast to read; condense and hold longer | Condensed to at most 15 characters a second and held over the next shots (`movies.py check` measures it). Left out: the date and place of the murder email, the 10-yen coin and "will answer only one question", which flashes by as a caption of its own. |
| D23 | 2027-01-01 | The F.O.A.F. File unlock popup cuts long titles short ("Precognitive Dr...") | ship as a known issue, fix first | Ship v1.0 with it, listed under Known issues in both READMEs. The full title shows in the database. |
| D24 | 2027-01-01 | Some long sentences turn the page partway through, with no punctuation at the break | ship as is, fix the fitter first | Ship v1.0 as is, listed under Known issues. |
| D25 | 2027-01-01 | Publishing v1.0 | - | The owner asked for it: repo made public and GitHub release v1.0 created. Replaces D9 for v1.0 only; a later release needs a new go-ahead. |
