envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:44Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-06, plan-marshall plan directory-leftovers), inbox message directory-leftovers-013, created 2026-12-14T12:09:22Z.

# An operator re-fire waiver for the review steps can only be recorded by rewriting the `push` step as an operator close

Source: main-session observation, checked against the decision log of plan directory-leftovers:

- 2026-12-14T08:36:48Z: "Both review steps are recorded at 4191bb86 on that basis and closed by operator override."
- 2026-12-14T11:56:32Z: "merged with operator re-fire waivers on code-review, finalize-step-simplify, functional-review at 4379c583".
- 2026-12-14T12:05:51Z (WARNING): "merge passed on operator re-fire waivers at 4379c583... for code-review, finalize-step-simplify and functional-review (basis: operator close of push, operator-selected 2026-12-14); these steps did not validate the merged head".

What happened: after the review steps were closed at 4191bb86, later commits (CodeRabbit and Sonar fixes up to 4379c583) moved HEAD. `manage-status loop-back close` correctly refuses to close a review step at a head it never validated. The operator chose to waive re-firing both reviews, but the only place the waiver could be attached was the `push` step via `--waive-refire`, which rewrote the push step's own record as an operator close.

Defect: the waiver is about the review steps, but it is recorded on, and changes the outcome record of, a different step (`push`) that had completed normally. The audit trail then shows `push` as operator-closed, and the reason the reviews did not re-fire lives only in a free-text basis.

Suggested direction: a waiver verb (or `loop-back close --waive-refire`) that records the re-fire waiver on the review step itself, bound to the head it waives, without touching other steps' outcomes.

Component: plan-marshall:manage-status (loop-back close, --waive-refire), plan-marshall:phase-6-finalize (branch-cleanup re-fire barrier).
