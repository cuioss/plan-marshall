envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:41Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-02-choices-and-tags-concept-003.md` (plan lane `plan-02-choices-and-tags-concept`), filed 2026-12-14T11:13:59Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store.

## Candidate lesson: a dispatched leaf must record its own terminal step outcome

- Plan: plan-02-choices-and-tags-concept (PR #154)
- Signal source: orchestrator observation during 6-finalize (finalize-step-simplify dispatch, 2026-12-14T09:27-09:29Z); reported by the main-context orchestrator, not visible as a separate log marker
- Suggested component: plan-marshall:phase-6-finalize (dispatch prompt for `finalize-step-simplify`), plan-marshall:execution-context
- Suggested category: anti-pattern

### What happened

The orchestrator's dispatch prompt told the `finalize-step-simplify` leaf not to call `mark-step-done`. The leaf obeyed, so it returned without recording its terminal outcome. The step then had to be recorded by hand in the main context and re-stamped, which cost extra calls and risked a mismatch between the step record and what the leaf actually did.

### Rule

A dispatched leaf records its own terminal outcome (`mark-step-done` with the outcome it reached) before it returns; the workflow doc's "Required termination" is part of the step, not something the dispatching prompt may suppress. An orchestrator prompt must not override a workflow's termination contract.

### Suggested correction

State in the dispatch-prompt guidance (and, if possible, enforce at the dispatcher) that a leaf prompt may not disable the workflow's required termination; when a re-fire is wanted, let the leaf record with `--force` rather than leaving the step unrecorded.
