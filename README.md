# Pandora Max Series Vol. 2: Shisha no Yobu Yakata English translation

Unofficial English fan translation of **Pandora Max Series Vol. 2: Shisha no Yobu Yakata** (死者の呼ぶ館; PlayStation,
Pandora Box, 2000, SLPS-02551), a first-person horror adventure: the source text and tools that build the patch.

**Work in progress: there is no patch to play yet.** This repository holds no game data you can play; you need your own
dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue / story | Not started |
| Menus, system messages | Not started |
| Title screen, graphics with text | Not started |
| Name entry | Not started |
| Credits roll | Not started |

## What's here

| Path | What it is |
|---|---|
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain. |
| `tests/` | unittest suite (tests that need the disc skip when it is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched disc

Needs Python 3.12+ and your own dump of the Japanese game (Rev 1).

```sh
git clone https://github.com/mtlgames/pandora-max-series-vol-2-shisha-no-yobu-yakata-en
cd pandora-max-series-vol-2-shisha-no-yobu-yakata-en
# copy your dump (.bin and .cue) to rom/, named as in rom.sha1
#   (.bin: 358463616 bytes, SHA-1 ffda78325fbda31857804212095c07020174719a; the build refuses any other dump)
# unpack mkpsxiso 2.30 (https://github.com/Lameguy64/mkpsxiso/releases) into tools/mkpsxiso/
python -X utf8 tools/build.py                          # -> build/shisha_en.bin + .cue
python -X utf8 tools/check.py                          # tests
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text is Pandora Box's and is included only so the translation
can be checked against it. Shisha no Yobu Yakata is (c) Pandora Box; this project is not affiliated with them.
Do not share patched discs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
