envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-22T20:34:02Z

# The retrospective is dispatched with a workflow notation that `resolve-workflow` rejects

Severity: high (operator)
Bundle: plan-marshall (phase-6-finalize, extension-api)

Two consumer plans dispatched the retrospective with `workflow: plan-marshall:plan-retrospective`. `resolve-workflow` accepts only `{bundle}:{skill}/{path}.md`, and the execution-context contract says to stop on `workflow_not_found`, so an obeying leaf loses the step. Both recovered by retrying with `/SKILL.md`, which the contract does not allow. The dispatch template asks for the step's own SKILL.md notation, but the roster names this step bare and the workflow-doc table has no row for it.

Related, from reading only: the template's own example `project:finalize-step-plugin-doctor/SKILL.md` cannot resolve either, because the verb looks only under bundle directories and never in `.claude/skills/`. No run has been seen failing on it.

Evidence at 19597266b: the bare notation returns `error: workflow_not_found` (run). Under `marketplace/bundles/plan-marshall/skills/`: `extension-api/scripts/extension_api.py:229-299`; `phase-6-finalize/SKILL.md:679-685`, `:1142-1152`; `phase-6-finalize/standards/dispatch-inline-split.md:33`.

Sources: `libraries-iteration-2-016`, `-043`.
