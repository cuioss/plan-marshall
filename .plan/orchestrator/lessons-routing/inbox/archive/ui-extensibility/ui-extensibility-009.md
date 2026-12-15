envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:44Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-02-choices-and-tags-concept-010.md` (plan lane `plan-02-choices-and-tags-concept`), filed 2026-12-14T11:18:56Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store.

## Candidate lesson: derive phase-5 verification steps for a docs-only outline from its declared files

- Plan: plan-02-choices-and-tags-concept (PR #154)
- Signal source: plan-retrospective (aspects plan_efficiency, manifest_decisions, log_analysis); decision log 4ffcc8 and 156ba3 (2026-12-13T22:07:46Z / 22:08:06Z)
- Suggested component: plan-marshall:manage-execution-manifest (compose), with phase-4-plan as caller
- Suggested category: improvement

### What happened

The plan changed 19 documentation files and nothing else (realized footprint: 20 documentation paths, 1 SVG). The manifest was composed at 4-plan, before the worktree existed, and logged `pre_push_quality_gate_inactive — kept pre-push-quality-gate on an unknown build verdict: plan footprint unresolvable`. It also kept `verify:quality-gate`, `verify:module-tests` and `verify:coverage` as phase-5 verification steps and appended the gate to 5 task verification lists. The run then made 13 maven build calls (about 52 minutes of build wall time by the script log) and spent 2,989,537 tokens, above the 2.5M error anchor for a multi_module feature. The outline itself had already narrowed the domains to `documentation` only, and `solution_outline.md` declared every file.

### Rule

When the footprint cannot be measured at compose time, the composer should read the outline's declared modification files instead of falling back to the full verification set. A docs-only declaration should drop `verify:coverage` and `verify:module-tests` from phase 5; whether the whole-tree gate stays is a project decision (see candidate -004 for the case where a doc file is test input).

### Suggested correction

Feed the declared `Affected files` of `solution_outline.md` (or `references.json` affected_files after `sync-affected-files`) into `manage-execution-manifest compose` as the footprint when no worktree evidence exists, and log which source was used.
