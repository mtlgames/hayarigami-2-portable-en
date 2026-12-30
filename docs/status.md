# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon, not started. Phase 0 (setup) passed 2026-12-30. No build yet.
- **Done:** repo wired (hooks, `tools/check.py`, `tools/smoke.py`), dump pinned in `rom.sha1`, PPSSPP v2.0.2 and xdelta3 in
  `tools/`, headless fork qa-4 boots the game to the title menu and takes input (`tools/smoke.py rom`, `emu.py --selfcheck`).
- **Next:** phase 1. Leads seen so far, none of them checked further:
  - `../hayarigami-2-ds-toshidensetsu-kaii-jiken-en` (released v1.0; reference allowed by the owner, D11) has
    `script/*.tsv`, `glossary.md`, `docs/style-reference.md`, `docs/synopsis.md`, `docs/re/`. Measure how many of this
    game's strings match its Japanese before planning phase 6.
  - `../hayarigami-portable-jpn-psp-caravan-en` is the first game on PSP, by the same developer: its title screen has the
    same layout, so the engine may be shared. It was also only at the start of phase 1 on 2026-12-30; look at its
    `docs/re/` for newer findings (read only).
  - The disc (unpacked in `work/iso/`) has a plain ELF `SYSDIR/BOOT.BIN` beside `EBOOT.BIN`, one 264,896,512-byte
    archive `USRDIR/DATA.DAT` with no obvious magic (starts `0001 0001 0808 0200`), and one movie, `USRDIR/OP01.PMF`.
  - Japanese seen on screen, probably graphics or video: the memory stick check box, the fiction disclaimer, the four
    title menu items, the chapter choice after "new game", and captions inside the opening movie.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`, default settings), because the run is unattended.
  Input through `emu.py` is proven.
- **Waiting on the user:** nothing.
