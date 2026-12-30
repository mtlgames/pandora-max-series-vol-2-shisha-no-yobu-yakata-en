# Translator brief - Shisha no Yobu Yakata (PS1, 2000)

You translate part of the Japanese script of Shisha no Yobu Yakata ("The Mansion Where the Dead Call") into English for a fan patch. It is a first-person horror visual novel with branching routes, plus comic bonus modes and a hundred ghost stories.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next. Do all translation yourself; do not dispatch subagents.
Read files in parts (Read with offset/limit, about 60 lines at a time); a whole read of a big file may come back cut. Command output over ~4 KB is cut too.

## Read first
1. `docs/style-reference.md` - voices and approved example pairs. Match them.
2. `glossary.md` rulings and style rules at the top (first 20 lines), then `build/terms_<batch>.txt` for each batch.
3. `docs/synopsis.md` - "The truth", "Keep ambiguous", "Fixed renderings", and your files' chapter paragraphs.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>form<TAB>limit<TAB>Japanese`. The speaker column is empty: the speaker is the first line of a speech box (`一条　省吾{nl}「…」`). Lines are in file order; branches follow each other. A row whose id starts with `=` repeats an earlier line: context only, never output it.
- form `speech` (portrait box: name line + quote), `dialogue` (narration), `caption`, `event`, `rules`, `promo`: limit `flow`. **The game wraps and pages these by itself**: write whole sentences with no manual line breaks. The Japanese `{nl}` inside sentences are only its line wraps, drop them.
- any other form shows `WIDTHpx xROWS [BYTES B]`: the English must fit that many wrapped rows. About 9 px per letter (256px is ~28 letters).
- `choice_*`: a menu option. Short, first person or imperative, same tense across the set.

## Codes `{...}`
- Copy every code exactly, except `{nl}`, which is free. The check counts them.
- `{page}` waits and clears, `{waitline}` and `{wait}` wait for a button. Put each where the same moment falls in English (between sentences where possible). Keep them in order. Never write `{nl}` next to `{waitline}` or `{page}`: they already break the line.
- `{color:04}..{color:7F}` wraps the same words; `{speed:NN}..{speed:7F}` wraps the slowly typed words; `{beat:..}` is a dramatic pause; `{font:..}`, `{fx2}` and others stay in the same place.
- `{family:00}` and `{given:00}` are the player's name (default Akiyama, Keisuke). Speaker line `{family:00}　{given:00}{nl}` becomes `{given:00} {family:00}{nl}`. `{family:00}さん` becomes `{family:00}-san`. Never type Akiyama or Keisuke where the Japanese has the code. No a/an before them.
- Use `{nl}` after a speaker name, and where a real break is meant (poems, lists, signs, separated short lines like `……。{nl}……。`).
- Leading fullwidth spaces that indent credits or menus: keep as spaces.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order (skip `=` rows), no header. Plain ASCII: straight quotes, `...`, `--`. A long batch may be written as `<batch>.out.json` (`{"id": "English"}`) instead.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK. If a glossary check asks for a term the English naturally expresses otherwise, reword to include it.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt wordplay so the joke still lands (no translator notes).
- Natural English sentences. Join the Japanese fragments into real sentences; vary "..." (the Japanese uses … far more than English can bear: keep it for real hesitation and dread, drop it elsewhere).
- Narration in past tense, first person. The Japanese drops subjects: check who acts.
- Keep the speaker audible (style-reference table). A line any speaker could have said is a mistake.
- Never abbreviate names or terms to fit. If a line can't fit without losing meaning, keep the meaning and report it as `LONG: id`.
- Honorifics kept and hyphenated (Ueda-san, Kana-chan); お客様 is "client(s)", 様 after a client's name in the salesman's speech is "-sama". 先生 as a title: Professor (Kanda) or -sensei. Name order: given name first.
- A quote that continues in the next id has no closing quote mark until it ends; a box starting mid-speech has no opening mark. Mirror the Japanese 「 and 」.
- Two boxes with near-identical Japanese get near-identical English.

## Consistency
Never edit `glossary.md` or anything in `tools/`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`. No other prose.
