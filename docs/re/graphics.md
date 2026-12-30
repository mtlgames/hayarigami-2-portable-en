# Graphics formats and Japanese graphics-text survey

Method (2026-12-30): decoded all **1,394 texture slots** across the entire disc (`PSP_GAME/*.PNG`, `DATA.DAT[0]`,
`DATA.DAT[2..21]` ANM containers, `DATA.DAT[22..30]` logic board TXP packs, `DATA.DAT[31..41]` `TRP1` flowcharts,
`DATA.DAT[42..1032]` standalone TXPs, and `NISPACK` PNGs/TXPs/`anm0000.dat`), yielding **1,294 unique images**
(`work/recon_gfx/all/index.tsv`). Visually inspected labeled contact sheets covering 100% of UI, `NISPACK`, ANM,
DXT5 overlays/headers/stamps, logic-board packs, and all 58 DS-matched scene-art images; ran local RapidOCR
(`ocr_jp.py`) across all 592 remaining DXT1 backgrounds/CGs and visually inspected all flagged hits and system-BG tail
entries (`dat_0415..0437`). Also sampled `OP01.PMF` at 0.5 fps (75 frames). Not yet verified against a phase-5
marker-build tour.

## Texture container formats (verified: all 1,294 unique images decoded cleanly)

1. **TXP (16-byte header, uncompressed):**
   - `0x00`: `u16 width`, `0x02`: `u16 height`, `0x04`: `u8 log2_w`, `0x05`: `u8 log2_h`
   - `0x06`: `u16 format`:
     - `0x0000`: PSP GU **DXT1** (8 B per 4×4 block: 4 B lookup indices first, then `c0, c1` RGB565)
     - `0x0002`: PSP GU **DXT5** (16 B per 4×4 block: 8 B DXT1 color block first, then 6 B alpha indices + `a0, a1`)
     - `0x0010`: 4bpp indexed (`GU_PSM_T4`) + RGBA32 CLUT (`clut_colors * clut_count * 4` B)
     - `0x0100`: 8bpp indexed (`GU_PSM_T8`) + RGBA32 CLUT (`clut_colors * clut_count * 4` B)
   - `0x08`: `u16 clut_colors`, `0x0A`: `u16 clut_count`, `0x0C`: `u8 swizzle` (`1` = PSP 16×8 GE-swizzled), `0x0D`: `u8 flags`, `0x0E`: `u16 stride` (pixels).
   - Note: `BOOT.BIN` maps script resource IDs to `DATA.DAT` indices via three tables:
     - `0x79A30`: 396 BGs (`rid -> DATA.DAT[42..437]`)
     - `0x7A690`: 394 busts/CIs/headers/stamps (`rid -> DATA.DAT[438..831]`)
     - `0x7B2E8`: 200 Occult File banners (`1..200 -> DATA.DAT[833..1032]`)
2. **ANM (`DATA.DAT[2..21]`, `NISPACK/anm0000.dat`):**
   - `u32 sub_count`, 12 B pad, then `sub_count` sub-blocks (`u32 sub_size`, header with `u16 n_pals, u16 n_tex` at `+0x0C` and 9 section offsets at `+0x18`; `offs[3]` = `(u32 pal_off, u32 ncolors)` RGBA32 palettes, `offs[4]` = 16-byte texture descriptors `u32 off, u16 w, u16 h, u8 lw, u8 lh, u16 stride, u8 bpp, u8 u1, u8 u2, u8 swiz`).
3. **Logic TXP pack (`DATA.DAT[22..30]`):**
   - `u32 first_off, u32 count`, `count` pairs `(u32 id, u32 offset)`, followed by TXP textures (`0x0010` / `0x0100`).
   - **`DATA.DAT[22]`, `[23]`, and `[24]` are byte-identical**: edits to shared plates must update all three copies.
4. **`TRP1` (`DATA.DAT[31..41]`):**
   - Flowchart layout + one 512×256 8bpp swizzled icon sheet (1,024 B RGBA32 palette + `0x20000` B pixels at file end). All 11 files share the exact same icon sheet, which contains **no Japanese text**.

## UI, menus, cards, banners, and stamps to redraw (D5: all in scope)

Note: Unlike the DS port, PSP credits are text (`0x0579` in `story.dat`) and many menu/save/name/logic labels are font-rendered from `BOOT.BIN` strings rather than bitmaps.

| Location | Size / Format | Japanese text | Kind |
|---|---|---|---|
| `DATA.DAT[0]` | 256×256 DXT5 | `済` (red cleared stamp; rest is buttons, digits, `Now Loading`, `ShortCut BOX`) | system icon sheet |
| `NISPACK/SYS2.txp` | 256×256 DXT5 | `初めから`, `続きから`, `結論`, `音物保管室`, `オプション設定` (`AUTO-SKIP`, `AUTO-PLAY`, `0-9%` already English) | glowing title menu items + conclusion badge |
| `DATA.DAT[6]` (`s0_t9`) | 288×72 ANM 8bpp | `初めから`, `続きから`, `オプション設定`, `音物保管室` | unselected title menu items (animation) |
| `DATA.DAT[816..818]` (`ci9000..9002`) | 384×36 DXT5 (3 states) | `序章より開始`, `シナリオ選択` | New Game mode choice overlay |
| `NISPACK/Selecter0..8.txp` (9) | 256×76 DXT5 | `第零話 黒闇天`, `第一話 予知夢`, `第二話 心霊写真`, `最終話 流行り神`, `かごめ編 座敷わらし`, `小暮編 エレベーター幽霊`, `ゆうか編 作られた都市伝説`, `終章 道明寺レポート`, `人見編 よみがえり` | scenario-select chapter cards |
| `NISPACK/SelecterC.txp` | 128×256 DXT5 | `未読`, `Sクラス`, `Aクラス`, `Bクラス`, `Cクラス`, `Dクラス`, `－クラス` | scenario-select status/rank badges |
| `DATA.DAT[430]` (`bg9558`) | 480×272 DXT1 | `総合既読率`, `プレイするシナリオを選択して下さい`, `最高評価`, `既読率`, `音物保管室`, `メインメニュー` | Scenario Select background |
| `DATA.DAT[432]` (`bg9560`) | 480×272 DXT1 | `オプション設定`, `サウンド：`, `音楽 ボリューム`, `効果音 ボリューム`, `未読テキストのスキップ： 有 無`, `オートプレイ時の待ち時間： 秒`, `キーコンフィグ`, `決定`, `キャンセル`, `初期化` | Options screen background |
| `DATA.DAT[434]` (`bg9562`) | 480×272 DXT1 | `ここまで見えるようにテレビの明度設定を調整してください` | brightness adjust screen (check if reachable on PSP) |
| `DATA.DAT[435]` (`bg9600`) | 480×272 DXT1 | `キーコンフィグ設定`, `決定`, `キャンセル`, `初期化` (`ShortCut BOX`, `SELECT`, `START` already English) | Key Config screen background |
| `DATA.DAT[436]` (`bg9700`) | 480×272 DXT1 | `音物保管室`, `取得数 /46`, `名前`, `取得条件` | Sound Room screen background |
| `NISPACK/sndparts.txp` | 128×128 DXT5 | `再生`, `一時停止`, `停止`, `戻る` | Sound Room playback buttons |
| `NISPACK/OFBG0.txp` | 480×272 DXT1 | `F.O.A.F. ファイル データベース`, `取得率`, `詳細を見る`, `戻る` | Occult File database background |
| `DATA.DAT[833..1032]` (200) | 480×96 T8 | 200 Occult File title banners with furigana (`秘密結社 【ひみつけっしゃ】` .. `F.O.A.F.`), indexed `1..200` in `0x7B2E8` | database entry headers |
| `DATA.DAT[765..800]` (`ci4000..4603`, 36) | 112–420×28 DXT5 | 36 Self-Question / Reasoning topic headers (`鏡の下に隠されていたのは……` .. `迫り来る者の正体`) | reasoning topic headers |
| `DATA.DAT[801..802]` (`ci5000..5001`, 2) | 240×108 DXT5 | `報告受理` (red stamp), `受理不可` (blue stamp) | Reasoning Logic result stamps |
| `DATA.DAT[808..814]` (`ci8000..8060`, 7) | 360×112 DXT5 | `総合評価` + chapter title (Ep 0–3, Kogure, Yuuka, Kagome) | chapter evaluation headers |
| `DATA.DAT[822..823]` (`ci9104..9105`, 2) | 96×96 DXT5 | `可`, `否` | evaluation pass/fail marks |
| `DATA.DAT[824..829]` (`ci9200..9205`, 6) | 96×48 DXT5 | `Sクラス`, `Aクラス`, `Bクラス`, `Cクラス`, `Dクラス`, `－クラス` | evaluation rank marks |
| `NISPACK/anm0000.dat` (`s2_t5`) | 208×32 ANM 8bpp | `零一二三四五六七` | Courage Point gauge numerals (0–7) |
| `DATA.DAT[22..30]` (~85 plates + 10 place/topic cards) | T8 / T4 | ~85 character portrait name plates (`賀茂泉 かごめ` .. `佐倉 智子`) and 10 place/topic cards (`女を描いた絵`, `JOF事件`, `劇場公演` + poster `死の道行`, `ホテル`, `賀茂泉家`, `エレベーター`, `証拠品保管倉庫`, `B事件`, `狗山女学校`, `資料編纂室`); remember `[22]==[23]==[24]` | Reasoning Logic board cards |

## Scene art and signs with Japanese lettering (D5/D16: redraw readable lettering)

All 58 scene-art images identified in the DS reference match 1-for-1 by resource ID on PSP, plus `bg1485` (`青山医院`, caught by OCR) and `DATA.DAT[8]` (`ビデオ1`, animation):

| `DATA.DAT` index | Resource ID | What |
|---|---|---|
| `52` | `bg0105` | Archive door plaque `警察史編纂室` |
| `57..62` | `bg0125..0127`, `bg0130..0132` | Hospital canopy `鴨根大学付属病院`, reception `2号棟` |
| `99..100`, `109`, `208`, `225..227`, `288`, `351` | `bg0240..0241`, `bg0300`, `bg1255`, `bg1300..1302`, `bg1485`, `bg1740` | Gate `須未乃大学`, bus stop `子倉山` (Kokurayama, D16), gravestone `曽我家代々之墓`, theatre `劇団千年紀`, clinic `青山医院`, barrier `安全第一` |
| `173..174`, `211`, `216..217`, `221..222`, `254..255` | `bg1190..1191`, `bg1270`, `bg1285..1286`, `bg1296..1297`, `bg1410..1411` | PC records (`<死亡>` etc.), manuscript, door/elevator signs, island maps |
| `594..598`, `600` | `ci2485..2489`, `ci2495` | 6 phone mails (`次はあなたよ` .. `私はここよ`) |
| `551..552`, `565`, `677` | `ci2260..2261`, `ci2325`, `ci3005` | Blood writing (`次はおまえ` etc.), threat note, wall writing |
| `559`, `579`, `676`, `691` | `ci2296`, `ci2405`, `ci3000`, `ci3085` | Book/newspaper page, theatre poster (`死の道行`), TV news caption, web board |
| `543`, `549`, `614`, `673..674` | `ci2210`, `ci2245`, `ci2615`, `ci2880..2881` | Business cards, police notebook (`警視庁`), police ID |
| `575`, `669` | `ci2375`, `ci2865` | Staff and phone lists |
| `519`, `523`, `536`, `542`, `573`, `578`, `611..613`, `636`, `641`, `672`, `675` | `ci2015..2885` | Room sign (`美術室`), portrait/flyer, letter, vending cans, book spines, map, product box, book covers, evidence room sign, exit sign |
| `DATA.DAT[8]` (`s0_t4`) | ANM | `ビデオ1` on yellow VCR screen |

## Opening movie (`PSP_GAME/USRDIR/OP01.PMF`)

- H.264 Main L2.1 (`480×272`, 29.97 fps, `has_b_frames=0`, 149.35 s, 21.49 MB) + ATRAC3+ audio track.
- Contains on-screen Japanese captions:
  - ~0:00–0:06: `この物語はフィクションです。実在する個人・企業・宗教・思想・団体とは一切関係ありません。`
  - ~0:18–0:30: `蔓延する噂`, `感染する恐怖`, `再降臨―`
  - ~0:42–0:46: `流行り神2 警視庁怪異事件ファイル` (title logo — kept Japanese per D5/D13)
  - ~1:15–2:15: brief live-action horror montage (`【さとるくん】` board, chain mail)
  - ~2:18–2:24: `友達の友達` / `トモダチノトモダチ`
- About 20 more captions flash by for 1 to 7 frames between 0:51 and 1:59 (`悪夢`, `斧`, `夢と同じ`, `写真`, `早死`, `トンネル`, `消える女`,
  `ワラ人形`, `振り向いたら殺す` ..). `gfx/captions.tsv` lists every one with its frames.
- Phase 6 redrew them all: `tools/movies.py build` (about 2 minutes) decodes the movie, draws the captions with
  `tools/movie_captions.py` and re-encodes only the groups of pictures that change (`tools/pmf.py`). Result:
  `gfx/out/movies/OP01.pmf`, same size, not in git. `movies.py check` fails when the captions, code or fonts are newer.
- Filmed writing (the rumour board, chain mails) stays as scenery and has a subtitle where it can be read (D18).

## Kept Japanese / already English (no redraw needed)

- **Title logos (kept Japanese per D5 & DS D13 — no official English logo):** `PSP_GAME/ICON0.PNG`, `PSP_GAME/PIC1.PNG`, `NISPACK/playsave.png`, `NISPACK/systemsave.png`, `DATA.DAT[6]` (`s0_t4`, `s0_t5`), `DATA.DAT[16]` (`s0_t0`).
- **Company logo (keep):** `DATA.DAT[815]` (`ci8500`, `日本一 SOFTWARE`).
- **Already English / no text:** `DATA.DAT[6]` (`s0_t8` `© 2007-2008 NIPPON ICHI SOFTWARE INC.`, `s0_t10` `PORTABLE`), `DATA.DAT[433]` (`bg9561` `GAME OVER`), `DATA.DAT[437]` (`bg9999` `NO DATA BG`), `NISPACK/anm0000.dat` (`s3_t7` `Self-question`; `s3_t2` is illegible decorative noise), `NISPACK/OFCard.txp` (`F.O.A.F. File`), `DATA.DAT[31..41]` (`TRP1` flowchart icons), `DATA.DAT[832]` (separator line), `NISPACK/background.png`.

## Phase 6: the texture codec and the redraws

- `tools/gfx.py` decodes and re-encodes every format above in place; `gfx.py verify` compares it with the 1,288 surveyed
  textures. In DXT blocks blue is in the low bits of the RGB565 colours, and the 2-bit indices come before them.
- The survey had read 19 swizzled logic-board textures wrongly (height not a multiple of 8: rows are padded to 8). Looking
  at them again found one more Japanese label: `dat_0022_id2110`, `202号室`.
- `gfx/rows.tsv` lists every picture with Japanese (key, group, DS picture, Japanese, English), `gfx/keep.tsv` those that
  stay, `gfx/out/<group>/` the redraws. `gfx.py survey` fails while one is missing, `gfx.py check` if one encodes badly.
- `gfx.patched()` gives the build the changed containers. Textures with the same bytes in several logic packs change
  together.
- One generator per group draws the redraws again: `tools/gfx_{plates,menus,screens,terms,signs,writings,props}.py`
  (`KEY ..` for single pictures), with the shared `tools/gfxkit.py`; rules for them in `docs/graphics-brief.md`.
- To confirm in the game (phases 7 and 8): the class mark on the evaluation cards `dat_0808`-`0814` (nothing is drawn past x
  246), the gauge digits of `nis_anm0000_s2_t5` (centred at x 12+24n), "seconds" beside a two-digit number in `dat_0432`,
  the Sound Room columns (D15), and `story:3a02c8`, `3a29f0`, `3a2e18`, which hold only an effect code (blank page?).
