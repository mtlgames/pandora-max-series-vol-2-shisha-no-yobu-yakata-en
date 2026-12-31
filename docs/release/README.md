# Pandora Max Series Vol. 2: Shisha no Yobu Yakata — English Translation v{VERSION}

Unofficial English fan translation of **Pandora Max Series Vol. 2: Shisha no Yobu Yakata** (死者の呼ぶ館; PlayStation,
Pandora Box, 2000, SLPS-02551 Rev 1).

## Translation status

- **Dialogue & story** (main story, Side Stories 1 & 2, *Gochachiru*, *Hyakumonogatari*): Translated (all 7,504 text entries; 1 internal loader key kept verbatim).
- **Menus, system messages, inventory, backlog, Data Convert:** Translated.
- **Title screen & graphics with text:** Translated (all 17 graphics groups / 244 members; main Japanese title logo `死者の呼ぶ館` kept Japanese as no official English logo exists; Omake `.STR` promo trailers carry English runtime caption overlays).
- **Name entry:** Translated (10-char / 72 px Western ASCII Given & Family name entry).
- **Minigames** (*Concentration*, *15 Puzzle*, *Last One*, *King's Marriage*, *Last One DKG*): Translated.
- **Credits roll:** Translated.

## Supported base disc & verification hashes

Base disc (Redump: `Pandora Max Series Vol. 2 - Shisha no Yobu Yakata (Japan) (Rev 1)`, `SLPS-02551`):
- **Original `.bin`:** {BASE}
- **Original `.bin` MD5:** `49fefab0f20cd0d2accf9fca05118f28`
- **Patched `.bin`:** {PATCHED}

## How to patch

1. Apply `Shisha_no_Yobu_Yakata_EN_v{VERSION}.xdelta` to your clean Japanese Rev 1 `.bin` image using xdelta3, Delta Patcher, or Rom Patcher JS, writing e.g. `shisha_en.bin`.
   - Command line: `xdelta3 -d -s "Pandora Max Series Vol. 2 - Shisha no Yobu Yakata (Japan) (Rev 1).bin" Shisha_no_Yobu_Yakata_EN_v{VERSION}.xdelta shisha_en.bin`
2. Place a matching `.cue` file beside `shisha_en.bin`:
   ```
   FILE "shisha_en.bin" BINARY
     TRACK 01 MODE2/2352
       INDEX 01 00:00:00
   ```
3. **Cold boot** the patched `.cue` from a fresh boot. Do not load Japanese savestates onto the patched disc; in-game memory card saves (`.mcd`) work normally.

Tested in **PCSX-Redux** (`qa-3` with Japanese SCPH-5500 BIOS).

## Known issues and intentional choices

- The main Japanese title logo `死者の呼ぶ館` (and on the two *Shisha* 15-Puzzle logo pictures) is kept Japanese because no official English logo exists.
- The two Omake FMV promo trailers (*Dragon Knights Glorious* `DKG.STR` and *Morning of the Layoff* `RISUTORA.STR`) display English runtime caption overlays over the original unmodified video stream.
- Physical multi-disc swap prompts for Data Convert (Vol. 1 disc swap) and fatal PS1 SDK `FntPrint` diagnostics are translated in the executable, though not triggered during single-disc headless emulation.

## Credits & Licence

Unofficial fan translation; do not share pre-patched disc images. Tools and English translation are MIT licensed; redrawn graphics fonts are SIL OFL 1.1 / Apache 2.0 / Liberation (see `docs/fonts.md` in the repository). *Shisha no Yobu Yakata* is (c) Pandora Box; this project is not affiliated with them.

This translation was made with extensive AI assistance. Report bugs at https://github.com/mtlgames/pandora-max-series-vol-2-shisha-no-yobu-yakata-en/issues
