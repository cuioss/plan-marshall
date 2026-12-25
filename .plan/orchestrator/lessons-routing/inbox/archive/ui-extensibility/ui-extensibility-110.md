envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:59Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-07 (plan tags-on-persons), candidate message 007.

Addendum: Same term in the routed messages `libraries-iteration-2-122` (text search only, not compared). Reported by PLAN-06, PLAN-07 and PLAN-17.

## Candidate lesson: scope-creep check flags files owned by the plan's own fix tasks, three times

Source signal: Q-Gate findings, phase 5-execute (plan tags-on-persons), all `rule=scope_creep_warning`, component `plan-marshall:phase-5-execute:scope_creep_check`, all resolved `accepted`.

Records:
- c9bd03 (15:27): 10 files outside declared scope — web-mock scenario and person data written by verification-feedback fix tasks TASK-17/18; "The guard measures against the declared affected_files of TASK-5, which does not own them."
- f2205c (18:12): 14 files — the same ten plus four web-app unit tests fixed by TASK-20.
- 3cb7d4 (20:49): 15 files — "Same residual as the round-1 scope-creep finding f2205c", raised again during the TASK-026 loop-back.

What happened: the guard compares the branch footprint with the affected_files of the task currently running, not with the union of the plan's tasks including fix tasks added by verification-feedback. Each time the same residual was re-flagged and had to be accepted by hand with the same justification.

Possible corrective directions: count fix-task (origin fix / loop-back) affected files into the declared scope, or carry an accepted residual set forward so an unchanged residual is not re-raised.
