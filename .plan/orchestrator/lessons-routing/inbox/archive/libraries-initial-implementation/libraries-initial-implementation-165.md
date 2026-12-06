envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T13:21:29Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-15-directory-catalogs-persons (PR #95, merged 2026-12-01 as 3c953fb), inbox message plan-15-directory-catalogs-persons-006.md, forwarded under the epic's standing routing rule.

## Candidate lesson: route blocking code-review fixes through fix tasks, not free-standing fix agents

component=plan-marshall:phase-6-finalize category=anti-pattern confidence=high

**Observation.** In plan-15-directory-catalogs-persons, five commits on the PR branch (7921387, 1fabc85, 559629c, ea3c944, 14df6a0) came from fix agents the orchestrator dispatched outside phase 5-execute. No fix task records them, no `[OUTCOME]` line names them, and their builds were written under `.plan/local/plans/NO_PLAN/build-results/git-directory/` (for example `maven-2026-12-01-082239.log`, `-101908.log`, `-102440.log`). The first one, 7921387 (the blocking unpaired-surrogate collision in `SubjectHash`, code-review round 2), happened while the code-review loop-back budget still had rounds left (round 2 of 3). It was not only a fallback after the budget ran out.

**Distinct from candidate -005.** -005 is about the loop-back ceiling being spent early. This lesson is about the fix path: a blocking finding was fixed and committed outside the task pipeline even when a loop-back was still available. That broke task-level attribution, build provenance (NO_PLAN) and the change ledger's per-task view.

**Corrective action (for the orchestrator to weigh).** A blocking code-review or functional-review finding becomes a fix task and goes through 5-execute, even for a one-line correction. Where an inline correction is allowed (documentation after the budget is spent), dispatch it with the real `plan_id` so its builds and ledger rows attach to the plan, and record it as a task.

**Evidence.** work.log 307-311 (code-review loop_back at 08:21Z followed directly by a simplify re-fire at head 7921387, with no 6-finalize -> 5-execute transition), 491, 498-500, 603, 610; transcript hand-backs of the fix agents reporting `build_log: .plan/local/plans/NO_PLAN/...`; decision log 095a0b, b815b6.
