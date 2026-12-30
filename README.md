# Hayarigami 2 Portable: Keishichou Kaii Jiken File English translation

Unofficial English fan translation of **Hayarigami 2 Portable: Keishichou Kaii Jiken File** (流行り神2 PORTABLE
警視庁怪異事件ファイル, PSP, Nippon Ichi Software): the source text and tools that build the patch.

**Work in progress:** there is no patch to download yet. This repository holds no game data you can play; you need your
own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue / story | Not started |
| Menus and system messages | Not started |
| Title screen and graphics with text | Not started |

## What's here

| Path | What it is |
|---|---|
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python tools. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Your own dump

The tools need Python 3.12+ and your own dump of the Japanese game (ULJS00149, version 1.02), copied to
`rom/Hayarigami 2 Portable.iso` (397,377,536 bytes, SHA-1 `b7f3343b5e6daf3d02bbffcbd9b6a7f84c9e3d30`). Any other dump is
refused, see `rom.sha1`.

Run `python -X utf8 tools/build.py` from the repository root to unpack the disc in memory, rebuild the archives and
write `build/hayarigami2_portable_en.iso`. The current build is still Japanese. It must match your dump byte for byte.
Use `python -X utf8 tools/build.py --verify-identity` to run that check without changing the image in `build/`.

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text is Nippon Ichi Software's. Hayarigami 2 is (c) Nippon
Ichi Software; this project is not affiliated with them. Do not share patched ROMs.

The translation is made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
