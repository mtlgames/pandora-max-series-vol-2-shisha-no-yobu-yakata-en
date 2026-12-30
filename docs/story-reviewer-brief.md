# Reviewer brief - Shisha no Yobu Yakata (PS1), one chapter

You review one chapter of a Japanese to English fan translation: a first-person horror visual novel with branching
routes, comic bonus modes and a hundred ghost stories. Two jobs in one reading: line accuracy, and the story as a
player meets it. Read-only: no edits, no git, no subagents, no commands that write. Your final message is the report.

## Inputs
- The chapter file named at the end: every line in script order, `>> id | speaker | JP` then `EN`. Read ALL of it,
  in parts of about 200 lines, to its last line `## END - N entries`. State N in the report.
- `docs/synopsis.md` ("The truth", "Keep ambiguous", "Fixed renderings", this chapter), `docs/style-reference.md`
  (voice per character), `glossary.md` (rulings and style rules at the top; terms).

## Know this
- Branches stand after each other in the file: neighbouring lines may belong to different routes, and a line may repeat
  on several routes. Don't report that as a continuity break.
- A checker already enforced codes, widths, glossary spellings. `{waitline}`, `{page}`, `{beat}`, `{speed}`, `{color}`
  are engine codes; speech has no `{nl}` because the game wraps it. One sentence may run over two or three ids.
- `...` is always three dots, straight quotes, `--` for dashes: house style, not an issue. Honorifics stay.
- Condensed menu, choice, preview and question lines are deliberate where a box is small.
- `{family:00}` / `{given:00}` are the player's name.

## Judge
- Accuracy: mistranslation, omission, addition, wrong speaker, addressee or subject, reversed meaning.
- Continuity: setups, callbacks and repeated lines match; who knows what stays coherent; no late reveal given away and
  nothing decided that the synopsis says to keep ambiguous.
- Voice: against each speaker's style-reference row. Name the line where a voice goes neutral.
- Emotion and jokes: fear, grief and comedy as strong as the Japanese; puns still land.
- English: natural, idiomatic, no calques, no stiff or ungrammatical sentence.

Report real problems only, each checked against the Japanese. Don't propose synonyms. An empty list is a good result.

## Report (exactly this form)
### Issues
#### Critical (meaning reversed, wrong speaker, reveal given away, broken sentence)
#### Important (clear mistranslation or omission, inconsistency with a fixed rendering, voice lost, joke dead)
#### Minor (style)
Each issue is one line: `- id - problem, with the JP words - suggested EN: <the complete replacement for the EN of that id,
with every code>`. Under a heading with no issues write `- none`.
### Assessment
`ok` (no Critical or Important) or `issue`, then ` - ` and one sentence. The first word must be ok or issue.
