# Hayarigami 2 Portable: Keishichou Kaii Jiken File - English translation v{VERSION}

Unofficial English fan translation of 流行り神2 PORTABLE 警視庁怪異事件ファイル (PlayStation Portable, Nippon Ichi
Software, 2008). This download is a patch. It contains no game: you need your own dump of the Japanese UMD.

## Your dump

ULJS00149 (version 1.02). The patch only works on this exact ISO image:

    {BASE}

After patching you should have:

    {PATCHED}

## How to patch

The patch is an xdelta (VCDIFF) file.

- **Delta Patcher** (Windows) or **MultiPatch** (macOS): choose your unmodified Japanese ISO as the original, the
  `.xdelta` file as the patch, and apply.
- **Command line:**

      xdelta3 -d -s "your-dump.iso" Hayarigami2_Portable_EN_v{VERSION}.xdelta "Hayarigami 2 Portable (English).iso"

## Playing

- Start the patched game from a cold boot. Do not load an emulator savestate made on the Japanese game or on another
  patch version: it carries old text and graphics. In-game saves work.
- The opening movie and the title animation each take one Circle press to skip (Circle is OK; Start skips neither).
- Tested in PPSSPP only (from a cold boot, default settings, signed EBOOT.BIN, no texture pack or cheats). Not tested
  on real PSP or PS Vita (Adrenaline) hardware.
- Entering the surname `Domyoji` and the given name `Akihiko` in the prologue unlocks a hidden story.

## What is translated

- **Story, side stories and interludes:** Translated.
- **Menus, F.O.A.F. File Database, keywords, Reasoning Logic and system messages:** Translated.
- **Graphics with text (menus, banners, topic headers, cards, signs, props):** Translated. The Japanese title logo and
  company logo stay Japanese (no official English logo exists), and tiny unreadable print inside artwork stays as art.
- **Opening movie (`OP01.PMF`):** Overlaid captions redrawn in English; filmed Japanese text on physical props/boards
  stays as scenery with English subtitles.
- **Name entry:** Defaults to ABC Latin letters, up to 8 characters per name; the Hiragana and Katakana tabs still work.
- **Credits:** Translated.

## Known issues

- A Save/Load slot holds 25 bytes for the player's name: if you enter two long full-width Japanese kana names, the slot
  displays only the given name. Latin names (up to 8+8 characters) always display in full.
- The corner popup that announces a new F.O.A.F. File cuts long titles short ("Precognitive Dr..."). The full title shows
  in the F.O.A.F. File Database.
- Some long sentences turn the page partway through. No text is missing.

## Credits

Shared story translation and terminology are adapted from the Hayarigami 2 DS English fan translation (v1.0). The
translation was made with extensive AI assistance (Claude by Anthropic and Gemini by Google). Fonts used in redrawn
graphics: Old Standard, Caveat Brush, and Fira Sans (SIL Open Font License 1.1). Corrections are welcome on the
project's issue page.

Hayarigami 2 is (c) Nippon Ichi Software. This project is not affiliated with them. Do not share patched ROMs or ISOs.
