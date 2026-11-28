______________________________________________________________________

## name: pre-review description: Manual-only skill. Do not invoke automatically. Use only when the user explicitly runs or mentions pre-review by name. disable-model-invocation: true user-invocable: true

# Pre-Review

Review staged changes before they are committed. Suggest improvements that keep core logic and behavior the same.

## Steps

1. Run `git diff --cached` to get staged changes. If nothing is staged, say so and stop.
1. Read surrounding code in touched files only when needed for context.
1. Review the diff for:
   - **Bugs**: logic errors, edge cases, null/empty handling, error handling gaps
   - **Performance**: redundant loops, repeated I/O or queries, inefficient data structures
   - **DRY**: duplicated logic that could be extracted or replaced with an existing helper
   - **Improvements**: readability, naming, dead code, leftover debug statements, missing types
1. Assign each finding a priority:
   - **High**: bugs, security issues, correctness or data loss risks
   - **Medium**: performance problems, meaningful duplication, fragile code
   - **Low**: style, naming, minor cleanup
1. Present findings in the format below, numbered across all groups.
1. Ask the user what to fix: **Skip**, **High only**, **High + Medium**, **All**, or specific finding numbers.
1. Apply only the selected fixes, then summarize what changed.

## Output Format

```
### High
1. `path/to/file.py:42` - Short description of the issue.
   **Fix:** Concrete change to make.

### Medium
2. ...

### Low
3. ...
```

## Rules

- Never change core logic or intended behavior.
- Stay within the staged diff; only flag code outside it if the issue is High priority.
- Do not stage or commit. Leave fixes in the working tree so the user can review them with `git diff`.
- If there are no findings, say so in one line.
- Keep each finding to 1-2 lines plus the fix.
