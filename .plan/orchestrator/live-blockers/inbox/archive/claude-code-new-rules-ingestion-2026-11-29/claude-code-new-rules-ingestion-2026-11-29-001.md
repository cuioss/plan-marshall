envelope_version=1
sender_type=orchestrator
sender_id=claude-code-new-rules-ingestion-2026-11-29
epic=live-blockers
kind=finding
created=2026-11-29T17:18:30Z

# Emphatic markers in the marketplace skills (code follow-ups)

## Where it comes from

An ingestion in plan-marshall-documentation read the article "Anthropic Just Released New Rules of Claude Code"
(UX Planet, 2026-11-17), checked against the vendor's prompting guide. The analysis is
`doc/articles/claude-code-new-rules.adoc` of plan-marshall-documentation, pull request #215. For plan-marshall-mcp the
point is deferred to its Milestones 7 and 10 (`L-94`, `L-95` of its `later-improvements.adoc`). plan-marshall stays in
daily production use, so its share is handed here. No code of plan-marshall was touched.

## The point

Current Claude models are more responsive to the system prompt than earlier ones. The vendor's guide says a prompt
written against undertriggering ("CRITICAL: You MUST use this tool when …") now overtriggers, and recommends plain
wording ("Use this tool when …") (https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices,
the passage on aggressive language). This is vendor guidance, not a published measurement. The effect to expect is a
step or constraint applied where it does not fit, and the marked lines crowding out the unmarked ones.

## Built today (origin/main at `0d2ac7c84`)

- *The authoring standard prescribes the markers*:
  `marketplace/bundles/pm-plugin-development/skills/plugin-architecture/references/execution-directive.md`, section
  "MANDATORY and CRITICAL Markers" (l. 40–78): use `**MANDATORY**` at the start of workflow steps, `**CRITICAL**`
  before constraints, `**NEVER**` for prohibited actions; its checklist asks for them (l. 449, "MANDATORY markers
  used").
- *The content follows it*: 147 `CRITICAL`, 134 `NEVER`, 48 `MANDATORY`, 32 `ALWAYS` and 4 `IMPORTANT` in capitals, in
  143 of the 709 Markdown files under `marketplace/` (by bundle: plan-marshall 216, pm-plugin-development 87,
  pm-dev-oci 19, pm-dev-java 15, pm-documents 12, pm-dev-java-cui 9, pm-requirements 5, pm-dev-frontend 2); 3 files use
  an alarm emoji. Most per file: `plugin-architecture/references/execution-directive.md` (17),
  `phase-6-finalize/standards/branch-cleanup.md` (12), `plan-marshall/workflow/planning.md`,
  `phase-6-finalize/standards/external-step-contract.md` and `phase-4-plan/SKILL.md` (8 each). `MUST` (1,042 times)
  is mostly the RFC 2119 keyword and is not counted.
- *A sibling check exists*: plugin-doctor's content rule `thinking-directive-in-workflow-doc`
  (`marketplace/bundles/pm-plugin-development/skills/plugin-doctor/references/rule-catalog.md` l. 247) refuses a
  reasoning-level directive in a dispatched workflow doc. No rule looks at emphasis.
- *The agent-file rubric* (`marketplace/bundles/plan-marshall/skills/ref-agentfile-hygiene/standards/rubric.md`, 80
  lines) has no criterion for an emphasis marker in a project's `CLAUDE.md`, nor for a line that steers effort or
  persistence ("think hard", "keep working until the task is finished").

## Recommended actions

1. Change the authoring standard first: `execution-directive.md` states a step's or constraint's weight through its
   place and wording (a numbered step, a plain imperative, the reason in one clause), not through markers; drop the
   checklist item at l. 449.
2. Rewrite the marked lines of the 143 files in plain words, bundle by bundle, keeping every rule's content. A rule
   whose element must be present becomes a field or a check where one exists, as the `thinking` precedent did.
3. Add a plugin-doctor content rule beside `thinking-directive-in-workflow-doc`: an alarm word of a closed list in
   capitals (`CRITICAL`, `IMPORTANT`, `MANDATORY`, `NEVER`, `ALWAYS`) or an alarm emoji used as a marker in an
   LLM-consumed file is a finding. Publish the population size like the sibling rule, and keep `MUST` and quoted
   examples out of it. Wire it into the quality gate only after step 2, so it does not fail on the backlog.
4. Give the `ref-agentfile-hygiene` rubric two criteria: an emphasis marker is reported with the line in plain words,
   and a line that steers thinking effort or persistence is deleted, since the dispatched execution-context level sets
   the effort.
5. The epic decides how to cut and order the work. Step 1 is small and unblocks the rest; steps 2 and 3 can be one
   plan per bundle group.
