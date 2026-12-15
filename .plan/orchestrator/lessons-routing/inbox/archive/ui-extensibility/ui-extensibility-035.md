envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-03-content-structure-concept-004.md` (plan lane `plan-03-content-structure-concept`), filed 2026-12-15T07:55:42Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `improvement`.

New: `ci_verify.py:220,576-580,882-890` map GitHub's transient `unknown`, `checking` and `unchecked` merge states straight to `ci_merge_state_unreadable` with one read.

# `ci-verify` treats GitHub's transient `unknown` merge state as needing triage

## Observation

Right after a push, GitHub reports the pull request's merge state as `unknown` while it computes mergeability. `ci-verify` returned `needs_triage` (`ci_merge_state_unreadable`) once on that state. A re-run a little later was green with no change.

## Effect

One extra triage round for a state that resolves without any action.

## Suggested direction

`ci-verify` should re-read the merge state a few times, with a bounded wait, while it is `unknown`. It should report `ci_merge_state_unreadable` only when the state stays `unknown` past that wait.

## Source

plan-03-content-structure-concept, phase 6-finalize (ci-verify, PR #164).
