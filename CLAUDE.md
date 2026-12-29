# CLAUDE.md

@AGENTS.md

## Claude Code

- The PreToolUse hook that enforces the hard rules is installed per machine in `.claude/settings.local.json`; a fresh
  clone has none.
- A cloud session is bound to its pre-assigned `claude/{slug}-{hash}` branch: keep it instead of creating a prefixed
  one, or a replacement VM cannot find the work.
- Ask the operator about ambiguous triage cases with `AskUserQuestion`.
- Writes under `.plan/temp/` are covered by the `Edit(.plan/**)` permission.
- IDE diagnostics come from the IntelliJ MCP; the file must be active in the editor.
