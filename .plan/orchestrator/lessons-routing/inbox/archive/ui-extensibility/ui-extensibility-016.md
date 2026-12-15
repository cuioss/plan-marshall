envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:49Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-18-repository-topology-002.md` (plan lane `plan-18-repository-topology`), filed 2026-12-13T18:49:03Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `improvement`.

# Inline review rounds leave head-bound step records stale, and the close verb cannot repair them

## Context

On PR #149 the review rounds were handled inline: fix, commit, gate, push, ask the bot again. The head-bound records of `automatic-review` (head 6c81cc6) and `finalize-step-simplify` (head 87a87f7) were never re-written, so at the merge `pre_merge_gate merge` refused with `merge_candidate_not_gated`. Its message points to `loop-back close --waive-refire`, but that verb refuses with `close_head_not_validated` unless the closed step itself was validated at the closing head.

## Lesson

The sanctioned path that worked: record the force-done WARNING decision for `plan-marshall:automatic-review`, mark that step done at the live head, then `loop-back close --step plan-marshall:automatic-review --head <full sha> --waive-refire <other step>`. The refusal message of the merge gate should name this order, or the inline round should re-mark the step at the new head once CI is green and the findings are resolved.

## Evidence

- `merge_candidate_not_gated` naming `automatic-review` and `finalize-step-simplify`.
- `loop-back close` then `close_head_not_validated` (validated head 6c81cc6, closing head d8b8a83).
- The step docs name the step `automatic-review` in the gate output and `plan-marshall:automatic-review` in the manifest of the mark verb.
