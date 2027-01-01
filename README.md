# Hayarigami 2 Portable: Keishichou Kaii Jiken File English translation

Unofficial English fan translation of **Hayarigami 2 Portable: Keishichou Kaii Jiken File** (流行り神2 PORTABLE
警視庁怪異事件ファイル, PSP, Nippon Ichi Software, 2008): the source text and tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese UMD.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Story, side stories and interludes | Translated |
| Menus, F.O.A.F. File Database, keywords, Reasoning Logic, system messages | Translated |
| Graphics with text (menus, banners, topic headers, cards, signs, props) | Translated (428 of 432 redrawn; 4 have no readable text); title and company logos stay Japanese |
| Opening movie (`OP01.PMF`) | Overlaid captions redrawn in English; filmed props stay as scenery with English subtitles |
| Name entry | Latin letters (ABC default), up to 8 per name; Hiragana and Katakana tabs still work |
| Credits | Translated |

### Known issues

- A Save/Load slot holds 25 bytes for the player's name: if you enter two long full-width Japanese kana names, the slot
  displays only the given name (Latin names up to 8+8 characters fit in full).
- The corner popup that announces a new F.O.A.F. File cuts long titles short ("Precognitive Dr..."). The full title shows
  in the F.O.A.F. File Database.
- Some long sentences turn the page partway through. No text is missing.
- See [Issues](../../issues) for any later reports.

## Base ROM

| | |
|---|---|
| Product ID | ULJS00149 (version 1.02) |
| Size | 397,377,536 bytes |
| CRC32 | 830148F5 |
| MD5 | 6f5d2dd344d17203f779504bfd4d60cd |
| SHA-1 | b7f3343b5e6daf3d02bbffcbd9b6a7f84c9e3d30 |

Start the patched ISO from a cold boot (do not load savestates made on the Japanese ISO or another patch version;
in-game saves work). The opening movie and title animation each take one Circle press to skip (Circle is OK; Start skips
neither).

Tested in PPSSPP only (v2.0.2 / headless QA fork, default settings, signed `EBOOT.BIN`, no texture pack or cheats). Not
tested on real PSP or PS Vita (Adrenaline) hardware.

Entering the surname `Domyoji` and the given name `Akihiko` in the prologue unlocks a hidden story.

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, graphics, movie, lint, QA, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ISO

Needs Python 3.12+ with `pyeboot`, `keystone-engine`, `capstone`, `Pillow`, `numpy`, `pytest` (plus `ffmpeg` if
rebuilding `OP01.PMF`), and your own dump of the Japanese UMD.

```sh
git clone https://github.com/mtlgames/hayarigami-2-portable-en
cd hayarigami-2-portable-en
# copy your dump to: rom/Hayarigami 2 Portable.iso
#   (the build refuses any other dump, see rom.sha1)
python -X utf8 tools/build.py                          # -> build/hayarigami2_portable_en.iso
python -X utf8 tools/check.py                          # tests + text lint
python -X utf8 tools/build.py --verify-identity        # byte-identical repack check on the Japanese dump
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Nippon Ichi Software's and is included
only so the translation can be checked against it. Hayarigami 2 is (c) Nippon Ichi Software; this project is not
affiliated with them. Do not share patched ROMs or ISOs.

Shared story translation and terminology are adapted from the Hayarigami 2 DS English fan translation (v1.0). The
translation was made with extensive AI assistance (Claude by Anthropic and Gemini by Google). Fonts used in redrawn
graphics (Old Standard, Caveat Brush, Fira Sans) are licensed under the SIL Open Font License 1.1; see `docs/fonts.md`.
Corrections are very welcome.
