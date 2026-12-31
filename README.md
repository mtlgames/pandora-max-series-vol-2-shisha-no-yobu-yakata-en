# Pandora Max Series Vol. 2: Shisha no Yobu Yakata English translation

Unofficial English fan translation of **Pandora Max Series Vol. 2: Shisha no Yobu Yakata** (死者の呼ぶ館; PlayStation,
Pandora Box, 2000, SLPS-02551 Rev 1), a first-person horror visual novel. This repository holds the translated text,
redrawn graphics, engine patches, and build tools that generate the xdelta patch; it contains no copyrighted game data.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a memory
card save (`.mcd`) or savestate helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue & story (main story, Side Stories 1 & 2, *Gochachiru*, *Hyakumonogatari*) | Translated (all 7,504 text entries; 1 internal loader key kept verbatim) |
| Menus, system messages, inventory, backlog, Data Convert | Translated |
| Title screen & graphics with text | Translated (all 17 graphics groups / 244 members; main Japanese title logo `死者の呼ぶ館` kept Japanese as no official English logo exists; Omake `.STR` promo trailers carry English runtime caption overlays) |
| Name entry | Translated (10-char / 72 px Western ASCII Given & Family name entry, uppercase/lowercase/digits/symbols) |
| Minigames (*Concentration*, *15 Puzzle*, *Last One*, *King's Marriage*, *Last One DKG*) | Translated |
| Credits roll | Translated |

## Base disc image (Redump)

Apply the release `.xdelta` patch to a clean Japanese Rev 1 dump matching these hashes:

- **Redump entry:** `Pandora Max Series Vol. 2 - Shisha no Yobu Yakata (Japan) (Rev 1)` (`SLPS-02551`)
- **`.bin`:** `358,463,616` bytes | CRC32 `673EF03E` | MD5 `49fefab0f20cd0d2accf9fca05118f28` | SHA-1 `ffda78325fbda31857804212095c07020174719a`
- **`.cue`:** `131` bytes | CRC32 `5A806211` | MD5 `36d3202ee8d521198145d4f32ce5dc96` | SHA-1 `3a0b320873e49196dafec79a8f9b732b6766a928`

### Patching

1. Apply `Shisha_no_Yobu_Yakata_EN_v1.0.xdelta` to the `.bin` file above using [xdelta3](https://github.com/jmacd/xdelta), [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher), or [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/), outputting e.g. `shisha_en.bin`.
2. Create or update a `.cue` sheet beside `shisha_en.bin`:
   ```
   FILE "shisha_en.bin" BINARY
     TRACK 01 MODE2/2352
       INDEX 01 00:00:00
   ```
3. **Cold boot** the patched `.cue` in your PlayStation emulator or ODE. Do not load Japanese savestates onto the patched disc (savestates carry old executable code and VRAM); in-game memory card saves (`.mcd`) work normally.

Tested in **PCSX-Redux** (`qa-3` with Japanese SCPH-5500 BIOS).

## Known issues and intentional choices

- The main Japanese title logo `死者の呼ぶ館` (also shown on the two *Shisha* 15-Puzzle logo pictures) is kept Japanese because no official English logo exists.
- The two Omake FMV promo trailers (*Dragon Knights Glorious* `DKG.STR` and *Morning of the Layoff* `RISUTORA.STR`) display English runtime caption overlays over the original unmodified video stream rather than re-encoding the video.
- Physical multi-disc swap prompts for Data Convert (Vol. 1 disc swap) and fatal PS1 SDK `FntPrint` diagnostics are translated in the executable, though not triggered during single-disc headless emulation.

## What's here

| Path | What it is |
|---|---|
| `glossary.md` | Binding names, terms and style rules. |
| `script/` | Extracted & translated JSON script files (204 files, 7,504 entries). |
| `gfx/` | Redrawn graphics specs, sources, and trailer caption manifests. |
| `tools/` | Python build, ASM patches (`tools/asm/`), QA tour, and release chain. |
| `tests/` | Unittest suite (tests that need the disc skip when it is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress; phase gates. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |

## Build your own patched disc

Needs Python 3.12+ and your own dump of the Japanese game (Rev 1).

```sh
git clone https://github.com/mtlgames/pandora-max-series-vol-2-shisha-no-yobu-yakata-en
cd pandora-max-series-vol-2-shisha-no-yobu-yakata-en
# copy your dump (.bin and .cue) to rom/, named as in rom.sha1
#   (.bin: 358,463,616 bytes, SHA-1 ffda78325fbda31857804212095c07020174719a; the build refuses any other dump)
# unpack mkpsxiso 2.30 (https://github.com/Lameguy64/mkpsxiso/releases) into tools/mkpsxiso/
# unpack armips v0.11.0 (https://github.com/Kingcom/armips/releases) into tools/armips/
python -X utf8 tools/build.py                          # -> build/shisha_en.bin + .cue
python -X utf8 tools/check.py                          # tests
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Credits & Licence

Tools and English translation: MIT. Fonts used for redrawn graphics are SIL OFL 1.1 / Apache 2.0 / Liberation (see `docs/fonts.md`). The original Japanese text is Pandora Box's and is included only so the translation can be checked against it. *Shisha no Yobu Yakata* is (c) Pandora Box; this project is unofficial and not affiliated with them. Do not distribute pre-patched disc images.

The translation was made with extensive AI assistance. Corrections and bug reports are very welcome.
