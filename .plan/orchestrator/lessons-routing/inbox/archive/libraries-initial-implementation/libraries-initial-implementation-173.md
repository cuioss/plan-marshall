envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-02T16:18:06Z

# Candidate lesson (improvement): state in the task plan which dependent fix tasks form a chain committed at its tail

Component: `plan-marshall:phase-4-plan` and `plan-marshall:phase-5-execute` (the per-task commit rule).
Source: libraries-initial-implementation, plan-16-directory-login-lifecycle-004 (phase 5-execute fix-task chains).

## What happened

The per-task commit rule conflicts with dependent fix tasks: when a chain of fix tasks only builds green as a whole, committing after each task either commits a red intermediate state or forces the chain-tail commit rule (commit once at the last task of the chain). Which rule applied was decided ad hoc, round after round.

## Candidate rule

State up front, in the task plan, which fix tasks form a chain committed at its tail, so the executing leaf does not have to choose between a red commit and a late one. (The whole-tree build timeout of the same message is recorded as a recurrence of message 132.)
