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

`tools/gfx.py check` reads the File column: `[00, 07..17]` after a name (or after the end of a range) means only those
pictures of it hold Japanese text; without brackets every picture must be in `gfx/survey.json`.

### Core game (Title, Opening, Story Cards, Ending, System)

| # | Archive | File / Entry | Type | Japanese text on asset | Scope / notes |
|---|---|---|---|---|---|
| G01 | `DCHT.BIN` | `TITLESET.SFS` [00, 03, 04] | TIM | `死者の呼ぶ館` logo (`PANDORA MAX SERIES Vol.2`, `©PANDORA BOX`) | Main logo: keep Japanese per D5 (no official EN logo) or add EN subtitle |
| G02 | `DCHT.BIN` | `TITLESET.SFS` [01] | TIM | `はじめから / データロード / おまけ / オプション / つづきから` | **Redraw** — Title menu wooden buttons (5 rows) |
| G03 | `DCHD.BIN` | `OPTIM.FUS` [07..17] + `OP17.TIM` | TIM (12) | Opening sequence captions (`深い森の中をさまよう男女七人。`, character quotes, `一行は、『迷いの森』の中で、一軒の館を発見する。`, `どうぞ、ごゆっくり…`) | **Redraw** — Verified live in `tour_boot` and `smoke/final.png` (`OP17.TIM` duplicates `OPTIM_17`) |
| G04 | `SIGRAPH.GRP` | `N018.DIV`..`N020.DIV` | DIV | `DAY 日目 ONE`, `DAY 日目 TWO`, `DAY 日目 THREE` | **Redraw** — Day 1 / Day 2 / Day 3 chapter cards (the numerals `1`/`2`/`3` are `N021..N023`) |
| G05 | `SIGRAPH.GRP` | `N024_00.ANI`, `N024_01.ANI`, `N024_02.ANI` | ANI (6 + 1 + 9 frames) | `百物語` | **Redraw** — *Hyakumonogatari* title in blood: forms, holds, runs off (named at `HKBASE.DAT` 0x4DED, 0x4DD4, 0x4E06) |
| G06 | `SIGRAPH.GRP` | `N038.DIV` | DIV | `死者の呼ぶ館 完` | **Redraw** — Ending "The End" card |
| G07 | `SIGRAPH.GRP` | `SISHALG.DIV` | DIV | `死者の呼ぶ館` logo | Trailer/in-game logo (match G01) |
| G08 | `SYSG.GRP` | `WARNING.TIM` | TIM | `Warning!! 画像欠落 原因: ・画像が無い ・メモリが無い` | Debug missing-image fallback (low priority / optional redraw) |

### Options & Omake Menu (`DCHO.BIN` + `SIGRAPH.GRP` copies)

| # | Archive | File / Entry | Type | Japanese text on asset | Scope / notes |
|---|---|---|---|---|---|
| G09 | `DCHO.BIN` | `AP_0.TIM`, `AP_1.TIM`, `AP_4.TIM` | TIM (3) | Options labels (`サウンド / 振動設定 / 音量 / メッセージ速度 / ウィンドウ / 終了`, `モノラル / ステレオ`, `通常 / 半透明`) | **Redraw** — Options menu |
| G10 | `DCHO.BIN` | `SONOFF.TIM` | TIM | `選択肢色変更 / ON / OFF` | **Redraw** — Choice-color toggle in Options |
| G11 | `DCHO.BIN`, `SIGRAPH.GRP` | `APSERIES.FUS` [01, 02, 06, 07, 08, 09, 10], `AP24.DIV`, `AP25.DIV` | TIM (7), DIV (2) | Omake menu tiles: `ごちゃちる チルちゃん、皿あげをするの巻`, `予告`, `百物語`, `達成率`, `外伝・1`, `外伝・2`, `設定資料集` | **Redraw** (also update copies in `SIGRAPH.GRP`: `AP24.DIV`, `AP25.DIV`!) |
| G12 | `DCHO.BIN` | `CLFONT.TIM` | TIM | `LAST TIME 前回の値 / PRESENT 今回の値 / DIFFERENCE 増加値 / ACHIEVEMENT 達成率` | **Redraw** — Completion rate screen |
| G13 | `DCHO.BIN` | `IN000.TIM`..`IN009.TIM` + `INFOICON.SFS` [00..09] | TIM (20) | Information / fan-corner headers & tiles (normal + highlight pairs): `死者の呼ぶ館 インフォメーション`, `募集告知`, `ドラゴンナイツ ヒントコーナー`, `応募の決まり`, `イラストギャラリー`, `あなたのまわりの変わりモノ`, `パンドラ編集部への伝言板`, `なんでも自慢！`, `こんなコーナー希望！`, `マイちゃんを探せ！` | **Redraw** — Both `IN000..009` and `INFOICON.SFS` copies! |
| G14 | `DCHO.BIN` | `MINIG0.TIM`, `MINIG1.TIM` | TIM (2) | `神経衰弱 / 15パズル / ラストワン / 王様の結婚`, `通常 / 特別編 / ?????` | **Redraw** — Minigame select menu |
| G15 | `DCHO.BIN` | `YOKOKUP.FUS` [00..09], `B165.TIM` | TIM (11) | Trailer select thumbnails (`Dragon Knights Glorious`, `闇の蛹`, `ラビッシュブレイズン`, `リストラの朝`, `Catch! 気持ちセンセーション` — color + mono pairs) and wall legend (`選択 / 上映`) | **Redraw** (thumbnails + wall legend `Select / Play`) |

### In-game & Omake Minigames (`DIKE.BIN`, `KINGM.BIN`, `LONE.BIN`)

| # | Archive | File / Entry | Type | Japanese text on asset | Scope / notes |
|---|---|---|---|---|---|
| G16 | `DIKE.BIN` | `EFECT.TIM`, `STB.TIM` | TIM (2) | `ミス / 残り / GAME CLEAR`, `スタートボタンで説明画面をスキップします` | **Redraw** — Concentration minigame HUD |
| G17 | `KINGM.BIN` | `CURVIEW.TIM`, `KAN.TIM`, `KMICON.TIM`, `STB.TIM`, `STOP.TIM`, `15GRA04.TIM`..`15GRA07.TIM` | TIM (9) | `カーソル`, `完成！！`, `1枚 / 2枚` (under `SELECT / GO!`), `スタートボタンで説明画面をスキップします`, `そこまで！ / GAME OVER`, logos on the puzzle pictures | **Redraw** — King's Marriage & 15-Puzzle HUD; puzzle pictures 06 (*Rubbish Blazon*) and 07 (*Gochachiru*). 04 and 05 carry the game's own logo (kept, D5) |
| G18 | `LONE.BIN` | `AGM.TIM`, `BTITLE.TIM`, `CONTI.FUS` [10], `EFECT.TIM`, `GOFONT.FUS` [02], `LONESET.SFS` [02, 03], `LONETIT.TIM`, `LOPSELP.TIM`, `NEWCHA.TIM`, `STB.TIM`, `TURNC.TIM`, `WINLOSE.TIM` | TIM (13) | `手札` (tutorial), `ちょっと待ったぁ!!`, `番外編`, `ミス / 残り / ゲームクリアー`, `再戦`, `ターンチェンジ`, `勝負あり！`, `番外編 〜チコの休日争奪戦〜`, `ゲームスタート / ルール説明 / EXIT / EASY / HARD`, `挑戦者出現！`, `スタートボタンで説明画面をスキップします` | **Redraw** — *Last One* minigame UI & menus (`TURNC`/`WINLOSE` duplicate `LONESET_02`/`03`) |

### Bonus Scenario (`TGRAPH.GRP` — *Gochachiru*) & Omake Trailers (`SIGRAPH.GRP`, `RUGRAPHY.GRP`, `DKGD.BIN`, `*.STR`)

| # | Archive | File / Entry | Type | Japanese text on asset | Scope / notes |
|---|---|---|---|---|---|
| G19 | `TGRAPH.GRP` | `LO031.DIV`, `M001_0.DIV`..`M005_0.DIV`, `M016_0.DIV`..`M020_0.DIV`, `N004_0.ANI`..`N010_0.ANI` [00], `N027_0.ANI`, `N028_0.ANI` [00], `N029_0.ANI` [00], `N029_0.DIV`, `KT001_0.ANI`, `LO004_0.ANI` | DIV/ANI | `ごちゃちる` logo, episode cards (`チルちゃん、釣りに行くの巻`, `チルちゃん、凧あげをするの巻`), comic SFX (`がぶっ`, `どかっ`, `がっ`, `ぎゅう`, `ばかっ`, `ざっ`), `ディスコ` sign | **Redraw** episode cards + logo; comic SFX optional/redraw in Phase 6 |
| G20 | `SIGRAPH.GRP` | `YMOJI00.DIV`..`YMOJI24.DIV` | DIV (25) | *Shisha no Yobu Yakata* trailer captions (`SISYA_Y.DAT`: `『迷いの森』`, `霊の存在`, `人食い屋敷`, `2000年1月20日発売予定`, `予価1,980円`, etc.) | **Redraw** — Omake trailer captions |
| G21 | `RUGRAPHY.GRP` | `IC_20_0.DIV`..`IC_20_4.DIV`, `IC_23.DIV`..`IC_32.DIV`, `LC_13.DIV`..`LC_16.DIV`, `LC_18.DIV`, `LC_19.DIV`, `LC_22.DIV`..`LC_24.DIV`, `IC_20_0.TIM`..`IC_20_4.TIM`, `IC_23.TIM`..`IC_32.TIM` | DIV (24), TIM twins (15) | *Rubbish Blazon* trailer captions (`RYOKOKU.DAT`: `堂々登場!!`, `「勇者」とは？`, character intros, `2000年3月16日発売予定`, `予価 1,980円`, `ラビッシュブレイズン`, `モテモテだもんね～ッ`, `肉体美じゃぁ!`, `キャラクターデザイン 珠梨やすゆき`, `村長ー!`, `アルー!`, etc.) | **Redraw** — Omake trailer captions |
| G22 | `DKGD.BIN` | `0007.TIM`..`0009.TIM`, `CATCH.TIM`, `CYOKOKU0.TIM`, `CYOKOKU1.TIM`, `CYOKOKUX.TIM`, `CYOKOKUA.TIM`..`CYOKOKUH.TIM`, `LO000.TIM`, `F000.TIM`..`F004.TIM`, `S009.TIM`..`S010.TIM`, `S099.TIM`..`S104.TIM`, `S106.TIM`..`S109.TIM`, `YFONT.TIM`, `Y001.TIM`..`Y003.TIM`, `LI001.TIM`..`LI019.TIM`, `LIFONT.FUS` [00..18], `LIFONTA.FUS` [00..08], `LIFONTB.FUS` [00..09], `LAFONT.FUS` [00..06], `TITL.TIM`, `WINL.TIM`, `DR00_0.TIM`, `DR04_0.TIM`, `MS.FUS` [00..03], `TIT.TIM`, `Y0000.TIM`..`Y0005.TIM`, `Y0008.TIM`..`Y0012.TIM`, `YAM.FUS` [00..05] | TIM (~118) | Graphics-rendered Omake trailers for *Catch! Kimochi Sensation*, *Dragon Knights Glorious*, *Risutora no Asa*, and *Yami no Sanagi* | **Redraw** — Batch-generatable via script (`tools/gfx_*.py`) in Phase 6 |
| G23 | Disc root | `DKG.STR` (89.9 MB), `RISUTORA.STR` (33.7 MB) | STR FMV | Omake promo trailers with burnt-in Japanese promo text | **Runtime overlays** — both are played: Trailer Select entry 0 is `DKG.STR` (3,656 frames), entry 2 is `RISUTORA.STR` (2,887 frames), both through the EXE's player at `0x80017BC8`. The footage stays as it is (re-encoding would put 124 MB in the patch, over `patchaudit.py`'s 16 MB cap). `gfx/movies.json` maps every frame of both to an English caption or a reason for none, and lists the disc's other movies as clean; `tools/movies.py` draws the overlays |
| G24 | `SIGRAPH.GRP` | `B007.DIV`, `B029.DIV`, `B066.DIV` | DIV | `小早川駅` on the station sign, `グロリアス` on a shop sign (sepia and colour) | **Redraw** — signs in the backgrounds the scripts show |
| G25 | `TGRAPH.GRP` | `KK008_0.DIV`, `KK034_0.ANI`, `KK035_0.DIV`, `KK066_0.DIV`..`KK075_0.DIV`, `KK076_0.ANI`, `KK077_0.DIV`..`KK084_0.DIV`, `BU075_0.ANI`, `BU084_0.ANI`, `TT007_0.ANI` | DIV/ANI | *Gochachiru* comic effects (`きゃー`, `よろ`, `どん`, `べき`, `ぼて`, `でん`, `どてっ`, `ぷち`...) and `おしまい` | **Redraw** — loaded by `TI04_00.DAT` |

### Checked & clean (no UI/dialogue text)
- `SIGRAPH.GRP`: `B000..B101` (114 main-story backgrounds; the signs in `B007`, `B029` and `B066` are G24), `NH*` (119 character portraits), `BA*`/`IO*`/`YC*`/`YB*`, `ICON001/003/004`, `WINDOW00/06` (text frame art), `FONT016.DIV` (unreferenced leftover bitmap font atlas — 0 refs in EXE/SYSD/OVERLAY).
- `DATA.GRP`: `ENDING00.PCK` & `ENDING01.PCK` (32 character portraits, silhouettes, sepia ending backgrounds).
- `SYSDATA.GRP`: `DANCE.ANI` (loading animation sprite).
- `ZMV00.STR`..`ZMV11.STR`: 11 main-story horror FMVs (no Japanese text).
- `DKGA.BIN`, `PANDORA_.BIN`, `RISUTORB.BIN`, `ZMV01..12.BIN`, `DUMMY.BIN`: 100% zero padding.
