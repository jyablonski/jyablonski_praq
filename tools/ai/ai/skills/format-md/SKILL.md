______________________________________________________________________

## name: format-md description: Manual-only skill. Do not invoke automatically. Use only when the user explicitly runs or mentions format-md by name with a Markdown file supplied through /skill FILE.md. disable-model-invocation: true user-invocable: true

# Markdown Formatter

Format and lightly edit Markdown notes, drafts, and findings while preserving their meaning, structure, evidence, uncertainty, and author voice.

## Invocation Policy

This skill is manual-only. Use it only when the user explicitly invokes `$format-md` or mentions `format-md` by name. Do not apply it automatically because a Markdown document or formatting request appears.

If the user invokes the skill without naming a mode, use `Format`.

## Intended Use

The primary invocation is `/skill <file_name.md>`, where `<file_name.md>` is the Markdown file supplied by the user.

- Treat the supplied file as the primary and only target.
- Do not search for, select, or modify another file when the supplied path is missing or ambiguous.
- If no file is supplied, ask the user to provide one. Pasted Markdown may be used only when the user explicitly provides it as the input.
- If the supplied file does not exist or cannot be read, report that clearly and ask for a corrected path.

## Modes

Choose the least invasive mode that satisfies the request:

- **Format:** Fix Markdown formatting and remove hard wraps when requested. Do not rewrite meaning.
- **Polish:** Shorten or clarify prose when the user asks to rewrite, tighten, simplify, or apply smart brevity.
- **Fact-check:** Verify claims only when the user explicitly asks for fact-checking, verification, or source review.

If the user explicitly requests multiple modes, apply them in this order: Format, Polish, then Fact-check.

## Shared Rules

- Inspect the document's existing conventions before changing its style. Preserve deliberate patterns such as separators, list numbering, heading hierarchy, and section order unless the user asks for restructuring.
- Preserve YAML front matter, fenced and indented code blocks, commands, configuration, tables, HTML blocks, Mermaid or other diagram blocks, blockquotes and callouts, task-list syntax, footnotes, inline math, and wiki-links.
- Preserve link destinations, reference identifiers, citations, direct quotes, and attributed statements. Do not silently replace sources or invent citations.
- Preserve the distinction between observations, interpretations, hypotheses, decisions, recommendations, and open questions.
- Preserve uncertainty and attribution. Do not turn “may,” “likely,” “appears,” or “I suspect” into definitive claims.
- Do not invent facts, conclusions, examples, sources, or missing context. Flag ambiguity separately when it materially affects the document.

## Format

Reflow only ordinary prose paragraphs. A newline is not automatically a hard wrap.

- Join consecutive lines only when they belong to the same plain paragraph.
- Preserve blank lines and all Markdown block boundaries.
- Preserve intentional inline breaks created by trailing double spaces, a backslash, or `<br>`.
- Do not alter fenced code, indented code, YAML front matter, tables, HTML, blockquotes, or callouts.
- Within list items, join continuation lines only when indentation and task-list syntax remain unchanged; never join separate items.
- Do not use line length alone to decide whether a line should be joined.
- Make other whitespace or Markdown normalization changes only when requested or when the change is clearly semantics-preserving.

## Polish

Make the smallest edit that improves clarity and scanability.

- Lead with the key point when the existing structure supports it.
- Remove filler, redundancy, and unnecessary throat-clearing.
- Prefer concrete words, active voice, and short sentences.
- Keep necessary technical terms, qualifiers, caveats, numbers, dates, and scope.
- Preserve the author's voice and the strength of each claim.
- Do not rewrite all prose by default, change the document structure, or convert prose into lists unless the user requests it or the improvement is clearly necessary.
- Do not rewrite code, configuration, commands, direct quotes, or attributed statements.

For findings and drafting notes, clarity must not come at the cost of epistemic precision. Keep tentative findings tentative and do not merge evidence with interpretation.

## Fact-check

Run this mode only after an explicit request.

- Focus on consequential claims such as statistics, benchmarks, version-specific behavior, architectural guarantees, dates, timelines, and historical facts.
- Do not treat opinions, hypotheses, personal observations, or internal claims as false merely because they cannot be verified publicly.
- For current or version-sensitive claims, consult authoritative and preferably primary sources. Include source links, relevant dates, and scope in the findings.
- Report a verdict of **Supported**, **Contradicted**, **Outdated**, or **Not verified**. Do not claim certainty beyond the available evidence.
- Identify each claim's document location and quote only enough text to disambiguate it.
- Keep the original document unchanged unless the user explicitly asks for corrections.
- Return fact-check findings separately by default. Add a `## Fact-Check Notes` section to the document only when the user requests that format.
- If no claims require flagging, say so briefly outside the document rather than adding a “no issues found” section.

## Output

- For pasted content, return the full updated Markdown unless the user asks for a diff or review only.
- For a local file, edit it only when the user asks for a file change; otherwise provide review feedback.
- After an authorized edit, summarize the meaningful changes and call out anything intentionally preserved or left unverified.
- Before a broad prose rewrite of a document longer than 500 lines, confirm the intended scope. Formatting-only changes do not require this confirmation.
