# Graphics formats and graphics-text survey

## Formats (**verified** by disassembly of `0x80032648`, `0x800330E4`, `0x80014850` and decoding 1,584 PNGs)

1. **`.TIM`** — standard PS1 TIM (4bpp/8bpp with 16-bit BGR555 CLUT, or 16bpp direct). Loaded by `0x80033400` when `*(u32*)file == 0x10`.
2. **`.FUS` / `.SFS`** — raw concatenated `.TIM` files back-to-back with no wrapper header (verified exact `rem == 0` on 18/19 files; `LONE.BIN/CONTI.FUS` has 11 TIMs followed by 12,562 zero-padding bytes).
3. **`.DIV` / `.ANI`** — Pandora Box sprite/still/animation container (`0x80014850`, `0x80014974`):
   - `0x00` (`u16`): total canvas width
   - `0x02` (`u16`): total canvas height
   - `0x04` (`u8`): `frame_count` (sub-strips for `.DIV`, animation frames for `.ANI`)
   - `0x05` (`u8`): `0` = `.DIV`, `1` = `.ANI`
   - `0x06` (`u8`): `shared_clut` (`1` = shared palette at `clut_off`; `0` = palette prepended to each frame)
   - `0x07` (`u8`): `bpp_mode` (`0` = 4bpp, `1` = 8bpp, `2` = 16bpp)
   - `0x08` (`u32`): `clut_offset` (if `shared_clut == 1`)
   - `0x0C` (`u32`): `flags` — byte `0x0F` (`flags >> 24`) is compression:
     - `0`: uncompressed (736 files)
     - `1`: PS1 MDEC/BS via `0x8001354C` (45 photographic backgrounds in `SIGRAPH.GRP`: `B052_1`, `YB*`, `LO*`)
     - `2`: Pandora Box LZSS via `0x8001D2E8` -> `0x8001CF08` (281 files; see `docs/re/compression.md`). Re-imported `.DIV`/`.ANI` can be recompressed or stored as `comp = 0`.
   - `0x10`: `frame_count` × 16-byte descriptors `{ u16 w, u16 h, i16 x, i16 y, u32 data_off, u32 runtime_handle }`.
4. **`.STR` movies** — 15 Mode 2 Form 2 (2336 B/sector) streams:
   - `PANDORA.STR`: English logo only.
   - `ZMV00.STR`..`ZMV06.STR`, `ZMV08.STR`..`ZMV11.STR` (11 main-story horror FMVs): **no Japanese text or speech** (verified via `str2352.py` + `ffmpeg` sampling + `ocr_jp.py`).
   - `RBDEMO0.STR`: audio-only XA stream (used with `RYOKOKU.DAT` / `RUGRAPHY.GRP`).
   - `DKG.STR` (89.9 MB) and `RISUTORA.STR` (33.7 MB): Omake promo trailers with burnt-in Japanese captions (see note below).

## Graphics-text survey (Phase 1 static sweep + boot/title/gameplay tour)

Per `docs/decisions.md` D5: translate all graphics text (titles, menus, banners, cards); the main Japanese title logo `死者の呼ぶ館` stays Japanese only because it has no official English version (confirm or subtitle beneath it in Phase 6).

Every non-portrait/non-background asset across all 13 graphics archives (plus all 114 `SIGRAPH.GRP/B*` backgrounds and `DATA.GRP` ending sets) was decoded and visually inspected.

### Core game (Title, Opening, Story Cards, Ending, System)

| # | Archive | File / Entry | Type | Japanese text on asset | Scope / notes |
|---|---|---|---|---|---|
| G01 | `DCHT.BIN` | `TITLESET.SFS` [00, 03, 04] | TIM | `死者の呼ぶ館` logo (`PANDORA MAX SERIES Vol.2`, `©PANDORA BOX`) | Main logo: keep Japanese per D5 (no official EN logo) or add EN subtitle |
| G02 | `DCHT.BIN` | `TITLESET.SFS` [01] | TIM | `はじめから / データロード / おまけ / オプション / つづきから` | **Redraw** — Title menu wooden buttons (5 rows) |
| G03 | `DCHD.BIN` | `OPTIM.FUS` [07..17] + `OP17.TIM` | TIM (12) | Opening sequence captions (`深い森の中をさまよう男女七人。`, character quotes, `一行は、『迷いの森』の中で、一軒の館を発見する。`, `どうぞ、ごゆっくり…`) | **Redraw** — Verified live in `tour_boot` and `smoke/final.png` (`OP17.TIM` duplicates `OPTIM_17`) |
| G04 | `SIGRAPH.GRP` | `N017_01.DIV`, `N017_02.DIV`, `N017_03.DIV` | DIV | `DAY 日目 ONE`, `DAY 日目 TWO`, `DAY 日目 THREE` | **Redraw** — Day 1 / Day 2 / Day 3 chapter cards (paired with `N018..N020` `1`/`2`/`3`) |
| G05 | `SIGRAPH.GRP` | `N022.DIV`, `N023.DIV` | DIV (2) | `百物語` | **Redraw** — *Hyakumonogatari* (100 Ghost Stories) title card |
| G06 | `SIGRAPH.GRP` | `N038.DIV` | DIV | `死者の呼ぶ館 完` | **Redraw** — Ending "The End" card |
| G07 | `SIGRAPH.GRP` | `SISHALG.DIV` | DIV | `死者の呼ぶ館` logo | Trailer/in-game logo (match G01) |
| G08 | `SYSG.GRP` | `WARNING.TIM` | TIM | `Warning!! 画像欠落 原因: ・画像が無い ・メモリが無い` | Debug missing-image fallback (low priority / optional redraw) |

### Options & Omake Menu (`DCHO.BIN` + `SIGRAPH.GRP` copies)

| # | Archive | File / Entry | Type | Japanese text on asset | Scope / notes |
|---|---|---|---|---|---|
| G09 | `DCHO.BIN` | `AP_0.TIM`, `AP_1.TIM`, `AP_4.TIM` | TIM (3) | Options labels (`サウンド / 振動設定 / 音量 / メッセージ速度 / ウィンドウ / 終了`, `モノラル / ステレオ`, `通常 / 半透明`) | **Redraw** — Options menu |
| G10 | `DCHO.BIN` | `SONOFF.TIM` | TIM | `選択肢色変更 / ON / OFF` | **Redraw** — Choice-color toggle in Options |
| G11 | `DCHO.BIN` | `APSERIES.FUS` [01, 02, 06, 07, 08, 09, 10] | TIM (7) | Omake menu tiles: `ごちゃちる チルちゃん、皿あげをするの巻`, `予告`, `百物語`, `達成率`, `外伝・1`, `外伝・2`, `設定資料集` | **Redraw** (also update copies in `SIGRAPH.GRP`: `AP24.DIV`, `AP25.DIV`!) |
| G12 | `DCHO.BIN` | `CLFONT.TIM` | TIM | `LAST TIME 前回の値 / PRESENT 今回の値 / DIFFERENCE 増加値 / ACHIEVEMENT 達成率` | **Redraw** — Completion rate screen |
| G13 | `DCHO.BIN` | `IN000.TIM`..`IN009.TIM` + `INFOICON.SFS` [00..09] | TIM (20) | Information / fan-corner headers & tiles (normal + highlight pairs): `死者の呼ぶ館 インフォメーション`, `募集告知`, `ドラゴンナイツ ヒントコーナー`, `応募の決まり`, `イラストギャラリー`, `あなたのまわりの変わりモノ`, `パンドラ編集部への伝言板`, `なんでも自慢！`, `こんなコーナー希望！`, `マイちゃんを探せ！` | **Redraw** — Both `IN000..009` and `INFOICON.SFS` copies! |
| G14 | `DCHO.BIN` | `MINIG0.TIM`, `MINIG1.TIM` | TIM (2) | `神経衰弱 / 15パズル / ラストワン / 王様の結婚`, `通常 / 特別編 / ?????` | **Redraw** — Minigame select menu |
| G15 | `DCHO.BIN` | `YOKOKUP.FUS` [00..09] | TIM (10) | Trailer select thumbnails (`Dragon Knights Glorious`, `闇の蛹`, `ラビッシュブレイズン`, `リストラの朝`, `Catch! 気持ちセンセーション` — color + mono pairs) | **Redraw** (or translate titles cleanly) |

### In-game & Omake Minigames (`DIKE.BIN`, `KINGM.BIN`, `LONE.BIN`)

| # | Archive | File / Entry | Type | Japanese text on asset | Scope / notes |
|---|---|---|---|---|---|
| G16 | `DIKE.BIN` | `EFECT.TIM`, `STB.TIM` | TIM (2) | `ミス / 残り / GAME CLEAR`, `スタートボタンで説明画面をスキップします` | **Redraw** — Concentration minigame HUD |
| G17 | `KINGM.BIN` | `CURVIEW.TIM`, `KAN.TIM`, `KMICON.TIM`, `STB.TIM`, `STOP.TIM` | TIM (5) | `カーソル`, `完成！！`, `1枚 / 2枚` (under `SELECT / GO!`), `スタートボタンで説明画面をスキップします`, `そこまで！ / GAME OVER` | **Redraw** — King's Marriage & 15-Puzzle HUD (`15GRA04..07` are decorative puzzle art) |
| G18 | `LONE.BIN` | `AGM.TIM`, `BTITLE.TIM`, `EFECT.TIM`, `GOFONT.FUS` [02], `LONESET.SFS` [02, 03], `LONETIT.TIM`, `LOPSELP.TIM`, `NEWCHA.TIM`, `STB.TIM`, `TURNC.TIM`, `WINLOSE.TIM` | TIM (12) | `手札` (tutorial), `番外編`, `ミス / 残り / ゲームクリアー`, `再戦`, `ターンチェンジ`, `勝負あり！`, `番外編 〜チコの休日争奪戦〜`, `ゲームスタート / ルール説明 / EXIT / EASY / HARD`, `挑戦者出現！`, `スタートボタンで説明画面をスキップします` | **Redraw** — *Last One* minigame UI & menus (`TURNC`/`WINLOSE` duplicate `LONESET_02`/`03`) |

### Bonus Scenario (`TGRAPH.GRP` — *Gochachiru*) & Omake Trailers (`SIGRAPH.GRP`, `RUGRAPHY.GRP`, `DKGD.BIN`, `*.STR`)

| # | Archive | File / Entry | Type | Japanese text on asset | Scope / notes |
|---|---|---|---|---|---|
| G19 | `TGRAPH.GRP` | `LO031.DIV`, `M001_0..M005_0.DIV`, `M016_0..M020_0.DIV`, `N004_0..N010_0.DIV`, `N026_0..N029_0.DIV`, `KT001_0.ANI`, `LO004_0.DIV` | DIV/ANI | `ごちゃちる` logo, episode cards (`チルちゃん、釣りに行くの巻`, `チルちゃん、凧あげをするの巻`), comic SFX (`がぶっ`, `どかっ`, `がっ`, `ぎゅう`, `ばかっ`, `ざっ`), `ディスコ` sign | **Redraw** episode cards + logo; comic SFX optional/redraw in Phase 6 |
| G20 | `SIGRAPH.GRP` | `YMOJI00.DIV`..`YMOJI24.DIV` | DIV (25) | *Shisha no Yobu Yakata* trailer captions (`SISYA_Y.DAT`: `『迷いの森』`, `霊の存在`, `人食い屋敷`, `2000年1月20日発売予定`, `予価1,980円`, etc.) | **Redraw** — Omake trailer captions |
| G21 | `RUGRAPHY.GRP` | `IC_20_0..4.DIV`, `IC_23..IC_32.DIV`, `LC_13..LC_16.DIV`, `LC_18.DIV`, `LC_19.DIV`, `LC_22..LC_24.DIV` | DIV (24) | *Rubbish Blazing* trailer captions (`RYOKOKU.DAT`: `堂々登場!!`, `「勇者」とは？`, character intros, `2000年3月16日発売予定`, `予価 1,980円`, `ラビッシュブレイズン`, `モテモテだもんね～ッ`, `肉体美じゃぁ!`, `キャラクターデザイン 珠梨やすゆき`, `村長ー!`, `アルー!`, etc.) | **Redraw** — Omake trailer captions |
| G22 | `DKGD.BIN` | `0007..0009.TIM`, `CATCH.TIM`, `CYOKOKU0/1/A-H/X.TIM`, `F000..F004.TIM`, `S000..S010/S099..S109.TIM`, `YFONT.TIM`, `D010.TIM`, `LI001..LI019.TIM`, `LIFONT.FUS` [00..18], `LIFONTA.FUS` [00..08], `LIFONTB.FUS` [00..09], `LAFONT.FUS` [00..06], `TITL.TIM`, `MS.FUS` [00..03], `TIT.TIM`, `Y0000..Y0012.TIM`, `YAM.FUS` [00..05] | TIM (~118) | Graphics-rendered Omake trailers for *Catch! Kimochi Sensation*, *Dragon Knights Glorious*, *Risutora no Asa*, and *Yami no Sanagi* | **Redraw** — Batch-generatable via script (`tools/gfx_*.py`) in Phase 6 |
| G23 | Disc root | `DKG.STR` (89.9 MB), `RISUTORA.STR` (33.7 MB) | STR FMV | Omake promo trailers with burnt-in Japanese promo text | **Note for Phase 6/9**: re-encoding 124 MB of STR violates `patchaudit.py`'s 16 MB carry cap (`platform-ps1.md` §FMV subtitles). Check in Phase 6 whether to draw runtime subtitles, skip re-encoding, or ask the owner before release. |

### Checked & clean (no UI/dialogue text)
- `SIGRAPH.GRP`: `B000..B101` (114 main-story backgrounds — only tiny ambient street/cafe signs in `B007`/`B028`/`B066`), `NH*` (119 character portraits), `BA*`/`IO*`/`YC*`/`YB*`, `ICON001/003/004`, `WINDOW00/06` (text frame art), `FONT016.DIV` (unreferenced leftover bitmap font atlas — 0 refs in EXE/SYSD/OVERLAY).
- `DATA.GRP`: `ENDING00.PCK` & `ENDING01.PCK` (32 character portraits, silhouettes, sepia ending backgrounds).
- `SYSDATA.GRP`: `DANCE.ANI` (loading animation sprite).
- `ZMV00.STR`..`ZMV11.STR`: 11 main-story horror FMVs (no Japanese text).
- `DKGA.BIN`, `PANDORA_.BIN`, `RISUTORB.BIN`, `ZMV01..12.BIN`, `DUMMY.BIN`: 100% zero padding.
