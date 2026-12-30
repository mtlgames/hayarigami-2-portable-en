# Graphics brief - Hayarigami 2 Portable (PSP)

You redraw Japanese text drawn as graphics (menu labels, headers, name plates, signs) in English for a fan patch of a
horror detective visual novel. Work only on the group named in your dispatch. Do all the drawing yourself; do not dispatch
subagents. Read files over ~4 KB in parts (offset/limit, about 60 lines): a whole read may come back cut.

## Read first
1. The rows of your group in `gfx/rows.tsv`: `key, group, DS picture, Japanese, English`. That English is binding.
2. `tools/gfxkit.py` (drawing helpers) and the docstring of `tools/gfx.py`.
3. The DS version's generator for the same pictures, in `../hayarigami-2-ds-toshidensetsu-kaii-jiken-en/tools/gfx_*.py`
   (read only), and its results in `../hayarigami-2-ds-toshidensetsu-kaii-jiken-en/gfx/out/`. **Take over its wording and
   its ideas for the difficult objects**, not its code for sprites and palettes: this version's pictures are larger
   (480x272 screens) and have real half-transparent edges, so draw for this size.
4. `glossary.md` for names and terms; `docs/fonts.md`: only fonts under `fonts/`.

## How it works
- `python -X utf8 tools/gfx.py export KEY ..` writes the original to `work/gfx/jp/KEY.png`.
- Write one generator, `tools/gfx_<group>.py`, with the file-write tool: it reads originals with `gfxkit.open`, redraws and
  saves with `gfxkit.save(a, "<group>", KEY)`. Wording in one table at the top. Running it with no arguments redraws the
  whole group in under a minute; with keys, only those.
- The build re-encodes only the 4x4 blocks (or palette pixels) that changed. Leave everything else untouched, to the pixel.
- The game cuts sprites out of the shared sheets by fixed rectangles: every label stays inside the area the Japanese label
  had (its ink plus glow), at the same place.

## You may write only
`tools/gfx_<group>.py`, `gfx/out/<group>/`, and scratch files in `work/gfx/<group>/`. Don't edit other tools, `gfx/*.tsv`,
`glossary.md`, docs or another group's files; don't run the build or an emulator; don't commit.

## Style
| Class | Font | Look |
|---|---|---|
| Headings, menus, banners, cards, stamps | `OldStandard-Bold.ttf` | the original's fill, edge, glow, shadow and texture |
| Brush lettering on blood splatter (title menu) | `CaveatBrush.ttf`, as large as the splatter holds | the original's colours and splatter |
| Handwriting, blood writing | `CaveatBrush.ttf` | the original's ink, slant, wear |
| Name plates, printed signs, phone and PC screens, maps | `FiraSans-Medium.ttf`, `FiraSansCondensed-Medium.ttf` | nearest to the original's weight |
| Printed books, cards, newspapers | `OldStandard-Regular.ttf` or `-Bold.ttf` | the original's ink |

- Take colours from the original's own pixels. One size and one baseline for labels of the same kind.
- Full words, no abbreviations, no invented text. Lettering at least 11 px high in size on screens the player has to read;
  if a label cannot fit, report it with the widest wording that would.
- Same place and alignment as the original. What lies behind the letters is healed (`gfxkit.heal`), never a flat patch.
- Long print inside art: translate what a player can read at 1:1. Print nobody can read in the original stays.

## Check every image (offline)
- `python -X utf8 tools/gfx.py check <group>` exits 0.
- `python -X utf8 tools/gfx.py show KEY .. --zoom 2 --out work/gfx/<group>/show.png` puts the original beside the redraw as
  the game will hold it. Look at every picture with the Read tool, a few at a time (a sheet at most about 1700 px wide and
  1500 px high): every letter readable, nothing left of the Japanese, no smudge, box or halo, nothing cut at an edge, same
  weight and brightness as the original. Fix and look again until it is right.

## Report (your final message, only this)
Pictures done; pictures not done and why; pictures you suggest to keep Japanese, with the reason; English you had to choose
yourself (`KEY: JP -> EN`); places where the game's own drawing (numbers, cursors, bars) must sit and that you kept free.
