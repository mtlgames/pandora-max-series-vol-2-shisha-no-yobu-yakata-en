# Glossary - Pandora Max Series Vol. 2: Shisha no Yobu Yakata

Binding for every translator and reviewer. Agents propose additions in reports; only the controller edits this file.

## Rulings (asked of the user once; options and reasons in docs/decisions.md)
- Honorifics: kept, hyphenated (Tanaka-san). Name order: Western (given name first).
- Romanisation source: official English names where they exist, else an earlier fan patch, else Hepburn without macrons. No earlier English patch was found (web search, 2026-12-31).
- Credits: English.
- Abbreviations: full names and terms everywhere, prefer engine changes over shortening.

## Style rules
- Punctuation map: 「」 -> "...", 『』 -> '...', ・・・ -> ..., ！？ -> !?

## Characters
(Verified from EXE character name table at `0x800603F0` / `0x800758B4..0x80075948`; Hepburn without macrons per D2.)

| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 秋山 圭介 | Keisuke Akiyama | | Protagonist (renameable via `NAME.BIN`); given `0x1b 00`, family `0x1d 00` | |
| 一条 省吾 | Shogo Ichijo | | Tour guest; given `0x1b 01`, family `0x1d 01` | |
| 植田 舞子 | Maiko Ueda | | Shogo's girlfriend; given `0x1b 02`, family `0x1d 02` | |
| 遠藤 直樹 | Naoki Endo | | Prof. Kanda's assistant; given `0x1b 03`, family `0x1d 03` | |
| 神田 美沙 | Misa Kanda | | Prof. Kanda's daughter; given `0x1b 04`, family `0x1d 04` | |
| 緒方 浩二 | Koji Ogata | | Tour guest, father of Kana/Midori; given `0x1b 05`, family `0x1d 05` | |
| 緒方 可奈 | Kana Ogata | | Koji's daughter; given `0x1b 06`, family `0x1d 06` | |
| 佐倉 葵 | Aoi Sakura | | Woman of the mansion; given `0x1b 07`, family `0x1d 07` | |
| 佐倉 聡 | Satoshi Sakura | | Old man of the mansion; given `0x1b 08`, family `0x1d 08` | |
| 雅経 | Masatsune | | Heian-era figure in protagonist's dreams (`0x1b 09`) | |
| 家隆 | Ietaka | | Heian-era figure (`0x1b 0a`) | |
| みどり | Midori | | Kana's doll / younger sister (`0x1b 0b`) | |

## Places
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 迷いの森 | Forest of Lost Souls | | Tentatively check tone in Phase 6 (lit. "Forest of Wandering / Lost Forest") | |

## Items / skills / terms
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 死者の呼ぶ館 | Shisha no Yobu Yakata | | Title (lit. "Mansion Where the Dead Call") | |
| 百物語 | Hyakumonogatari | | 100 Ghost Stories bonus mode | |
| ごちゃちる | Gochachiru | | Pandora Max bonus series | |

## Decisions from earlier batches
