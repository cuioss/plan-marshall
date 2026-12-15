envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:40Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-02-choices-and-tags-concept-001.md` (plan lane `plan-02-choices-and-tags-concept`), filed 2026-12-14T11:13:42Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store.

## Candidate lesson: build-verdict tie cannot read `verify -Ppre-commit` ledger rows

- Plan: plan-02-choices-and-tags-concept (PR #154)
- Signal source: script-failure / finalize warning (work log 1080b2 area, warning bc77d4, 2026-12-14T07:30:52Z)
- Suggested component: plan-marshall:manage-tasks (`_freshness_crosscheck.parse_row_scope`), consumer plan-marshall:phase-6-finalize pre-push-quality-gate
- Suggested category: bug

### What happened

In the `pre-push-quality-gate` finalize step, `mark-step-done` was refused with `build_verdict_no_gate_arm`. The build-verdict tie could not read the quality-gate ledger rows: their command-args were `verify -Ppre-commit`, and `parse_row_scope` returns `None` because the `-P` profile flag is not a known scope flag. The project's canonical quality gate is exactly `verify -Ppre-commit`, so every quality-gate row of this project is unreadable to the tie.

### Workaround used

The gate was resolved without an override by additionally running the plain whole-tree `verify` canonical, whose ledger row is readable. That costs a second full build (about 5 minutes here).

### Suggested correction

`parse_row_scope` should accept Maven `-P<profile>` flags (and treat them as scope-neutral), so that a project whose resolved quality-gate canonical carries a profile does not need a second build to satisfy the verdict tie.
