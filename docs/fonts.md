# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| FontA and FontB | Original ULJS00149 v1.02 NISPACK in the player's dump | Original game assets | No standalone font distribution | Dialogue and UI | Reuse ASCII glyphs and bearings, mirror slash for backslash, share A's kanji pages. See [marker notes](re/marker.md). |
| fonts/OldStandard-Bold.ttf, OldStandard-Regular.ttf | github.com/google/fonts, ofl/oldstandardtt | OFL 1.1 (fonts/OldStandard-OFL.txt) | yes, as pixels | headings, banners, cards, menus drawn as graphics | none |
| fonts/CaveatBrush.ttf | github.com/google/fonts, ofl/caveatbrush | OFL 1.1 (fonts/CaveatBrush-OFL.txt) | yes, as pixels | brush lettering (title menu), handwriting | none |
| fonts/FiraSans-Medium.ttf, FiraSansCondensed-Medium.ttf | github.com/google/fonts, ofl/firasans, ofl/firasanscondensed | OFL 1.1 (fonts/FiraSans-OFL.txt) | yes, as pixels | name plates, signs, phone and PC screens drawn as graphics | none |
