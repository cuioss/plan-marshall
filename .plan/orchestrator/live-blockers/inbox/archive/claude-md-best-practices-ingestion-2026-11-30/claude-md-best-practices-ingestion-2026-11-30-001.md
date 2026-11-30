envelope_version=1
sender_type=orchestrator
sender_id=claude-md-best-practices-ingestion-2026-11-30
epic=live-blockers
kind=finding
created=2026-11-30T08:35:06Z

# What the agent-file hygiene sweep reads (code follow-ups)

## Where it comes from

An ingestion in plan-marshall-documentation read the article "CLAUDE.md NEW Best Practices" (UX Planet, 2026-11-18)
and checked it against the vendor's memory documentation (https://code.claude.com/docs/en/memory). The analysis is
`doc/articles/claude-md-new-best-practices.adoc` of plan-marshall-documentation, pull request #220. For
plan-marshall-mcp the harvest point is deferred to its Milestone 10 (`L-99` of its `later-improvements.adoc`).
plan-marshall stays in daily production use, so its share is handed here. It follows
`claude-code-new-rules-ingestion-2026-11-29-001` (emphasis markers), which covered steps 1-4 of that message and is
not repeated. No code of plan-marshall was touched.

## The point

The hygiene sweep judges only files named `CLAUDE.md` or `AGENTS.md`, but Claude Code loads more than that, and loads
some of those files only on demand. These are vendor-documented facts, not measured against a running harness:

- Every `.md` file below `.claude/rules/` (recursively) is an instruction file. One without `paths:` frontmatter loads
  at launch "with the same priority as `.claude/CLAUDE.md`". One with `paths:` loads only when a matching file is read
  or edited.
- A file that an instruction file imports with `@path` is "expanded and loaded into context alongside" the importing
  file, up to four hops, with a relative path resolved from the importing file. Splitting a file with imports saves no
  context.
- A `CLAUDE.md` in a subdirectory below the working directory loads only when Claude reads, writes or edits a file in
  that subdirectory, not at launch. Only the files in the working directory and above it load at launch.

## Built today (origin/main at `3ac602d9c`)

- *Discovery takes two file names*: `recipe-agentfile-hygiene/SKILL.md` Step 1 (l. 45-50) globs `**/CLAUDE.md` and
  `**/AGENTS.md`. The deterministic backstop does the same:
  `pm-plugin-development/skills/plugin-doctor/scripts/_analyze_agentfile_shared.py` l. 32
  (`AGENTFILE_NAMES = ('CLAUDE.md', 'AGENTS.md')`) and `discover_agentfiles` (l. 55-75). A rule file under
  `.claude/rules/` and an imported file are never classified. `agentfile-line-count-over-budget` counts only the
  importing file, so a 50-line file that imports 400 lines passes the 200-line budget.
- *A demotion may be an import*: the rubric's remediation for `demotable-to-skill`
  (`plan-marshall/skills/ref-agentfile-hygiene/standards/rubric.md` l. 46) and the recipe's change per file
  (`recipe-agentfile-hygiene/SKILL.md` l. 82) say "replace it with a one-line pointer". Neither says that the pointer
  must not be an `@path` import, which keeps the content always-on.
- *Every agentfile is treated as always-on*: the rubric (l. 3, l. 7) and the recipe (l. 11) call a `CLAUDE.md` "at any
  nesting level" always-on, loaded "on every session". A nested `CLAUDE.md` loads only when its area is touched, so its
  cost is per area. Like a rule file with `paths:`, it is a destination for a rule of one area, which the rubric now
  classifies only as `demotable-to-skill` (l. 42).

## Recommended actions

1. Widen the discovery of the recipe and of `discover_agentfiles` to every `.md` file below `.claude/rules/`, and
   follow `@path` imports from each discovered file (up to four hops, relative paths resolved from the importing file,
   only targets inside the repository). Count an imported file and a rule file without `paths:` as always-on, and add
   their lines to the importing file's line budget.
2. The rubric states that a demotion's pointer is a plain reference the model follows on demand, never an `@path`
   import. The recipe reports an existing import of a long file as an offending section.
3. The rubric distinguishes launch-loaded files (root `CLAUDE.md`, rule files without `paths:`, imports) from
   area-loaded ones (a nested `CLAUDE.md`, a rule file with `paths:`), and names an area-loaded file as a demotion
   target for a rule of one area, beside a skill. Keep in mind that `AGENTS.md` consumers (OpenCode) read neither
   `.claude/rules/` nor `paths:`, so a repository whose agentfiles serve both harnesses needs the rule in a place both
   read.
4. The epic decides how to cut and order the work. Step 1 changes a script with tests (`discover_agentfiles` and its
   callers); steps 2 and 3 are wording in the rubric and the recipe and can go with it in one plan.
