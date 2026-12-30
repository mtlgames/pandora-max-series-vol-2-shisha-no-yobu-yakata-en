# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `FONT.GRP/YKTFONT0.BIN` | User's SLPS-02551 Rev 1 dump | Original game assets | Derive from the supported disc at build time. Keep the font files out of git and the zip. | Latin letters, digits and symbols | Reindex to lead 0x80, centre keyboard variants on 15 px cells |
| `fonts/Bangers-Regular.ttf` | https://github.com/googlefonts/bangers | SIL OFL 1.1 (`fonts/Bangers-OFL.txt`) | Yes | Redrawn graphics text | None |
| `fonts/BarlowCondensed-Bold.ttf` | https://github.com/jpt/barlow | SIL OFL 1.1 (`fonts/BarlowCondensed-OFL.txt`) | Yes | Redrawn graphics text | None |
| `fonts/Jersey10-Regular.ttf` | https://github.com/scfried/soft-type-jersey | SIL OFL 1.1 (`fonts/Jersey10-OFL.txt`) | Yes | Redrawn graphics text | None |
| `fonts/KaushanScript-Regular.ttf` | Pablo Impallari, Igino Marini (www.impallari.com) | SIL OFL 1.1 (`fonts/kaushanscript-OFL.txt`) | Yes | Redrawn graphics text | None |
| `fonts/LiberationSans-*.ttf`, `fonts/LiberationSerif-*.ttf` | Red Hat Liberation fonts 2.x | SIL OFL 1.1 (`fonts/OFL-Liberation.txt`, `fonts/LICENSE-Liberation.txt`) | Yes | Redrawn graphics text | None |
| `fonts/LiberationSansNarrow-Bold.ttf` | Red Hat Liberation fonts 1.x | Liberation Font licence, GPLv2 with font exception (`fonts/LICENSE-LiberationNarrow.txt`) | Yes, as drawn pixels; the font file itself is not shipped | Redrawn graphics text | None |
| `fonts/LilitaOne-Regular.ttf` | Juan Montoreano | SIL OFL 1.1 (`fonts/OFL-lilitaone.txt`) | Yes | Redrawn graphics text | None |
| `fonts/MPLUSRounded1c-ExtraBold.ttf` | https://github.com/coz-m/MPLUS_FONTS | SIL OFL 1.1 (`fonts/OFL-MPLUSRounded1c.txt`) | Yes | Redrawn graphics text | None |
| `fonts/PermanentMarker-Regular.ttf` | Google Fonts, Permanent Marker | Apache 2.0 (`fonts/PermanentMarker-LICENSE.txt`) | Yes | Redrawn graphics text | None |
| `fonts/RacingSansOne-Regular.ttf` | Pablo Impallari, Rodrigo Fuenzalida (www.impallari.com) | SIL OFL 1.1 (`fonts/RacingSansOne-OFL.txt`) | Yes | Redrawn graphics text | None |
| `fonts/Shojumaru-Regular.ttf` | Brian J. Bonislawsky, Astigmatic | SIL OFL 1.1 (`fonts/OFL-Shojumaru.txt`) | Yes | Redrawn graphics text | None |
| `fonts/Tiny5-Regular.ttf` | https://github.com/Gissio/font_tiny5 | SIL OFL 1.1 (`fonts/tiny5-OFL.txt`) | Yes | Redrawn graphics text | None |
| `tools/latin.py` | Original project bitmap patterns | Repository licence | Yes | Missing ASCII punctuation and space | One-pixel outline, 15 px high. Includes a literal @ because the game uses fullwidth @ for a heart. |
