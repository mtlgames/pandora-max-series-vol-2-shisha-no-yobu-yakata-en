# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `FONT.GRP/YKTFONT0.BIN` | User's SLPS-02551 Rev 1 dump | Original game assets | Derive from the supported disc at build time. Keep the font files out of git and the zip. | Latin letters, digits and symbols | Reindex to lead 0x80, centre keyboard variants on 15 px cells |
| `tools/latin.py` | Original project bitmap patterns | Repository licence | Yes | Missing ASCII punctuation and space | One-pixel outline, 15 px high. Includes a literal @ because the game uses fullwidth @ for a heart. |
