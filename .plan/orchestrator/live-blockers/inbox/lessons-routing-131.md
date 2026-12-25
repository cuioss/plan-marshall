envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-22T20:34:02Z
revision=1
amended=2026-12-25T14:36:34Z

# The retrospective is dispatched with a workflow notation that `resolve-workflow` rejects

Severity: high (operator)
Bundle: plan-marshall (phase-6-finalize, extension-api)

Two consumer plans dispatched the retrospective with `workflow: plan-marshall:plan-retrospective`. `resolve-workflow` accepts only `{bundle}:{skill}/{path}.md`, and the execution-context contract says to stop on `workflow_not_found`, so an obeying leaf loses the step. Both recovered by retrying with `/SKILL.md`, which the contract does not allow. The dispatch template asks for the step's own SKILL.md notation, but the roster names this step bare and the workflow-doc table has no row for it.

Related, from reading only: the template's own example `project:finalize-step-plugin-doctor/SKILL.md` cannot resolve either, because the verb looks only under bundle directories and never in `.claude/skills/`. No run has been seen failing on it.

Evidence at 19597266b: the bare notation returns `error: workflow_not_found` (run). Under `marketplace/bundles/plan-marshall/skills/`: `extension-api/scripts/extension_api.py:229-299`; `phase-6-finalize/SKILL.md:679-685`, `:1142-1152`; `phase-6-finalize/standards/dispatch-inline-split.md:33`.

Sources: `libraries-iteration-2-016`, `-043`.

## Addition, 2026-12-25: the same failure for `plan-marshall:automatic-review`

Two more consumer plans dispatched `automatic-review` with the bare step name and got `workflow_not_found`; both retried with `/SKILL.md`. This step does have a row in the workflow-doc table with the right notation (`phase-6-finalize/SKILL.md:684`), so a missing row is not the only cause: a step id and a workflow notation look alike, and the dispatcher passed the id through.

At 01f18ff13 the bare notation `plan-marshall:automatic-review` still returns `workflow_not_found` (run).

A fix that covers both steps: derive the notation from a skill-shaped step id by appending `/SKILL.md`, or let `resolve-workflow` read a bare `{bundle}:{skill}` as its `SKILL.md`. A table row for the retrospective alone would leave this case open.

Sources of the addition: `ui-extensibility-097`, `-101`.
