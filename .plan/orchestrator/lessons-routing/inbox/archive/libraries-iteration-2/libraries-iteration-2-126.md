envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:06Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-07, plan-marshall plan plan-07-directory-contacts), inbox message plan-07-directory-contacts-009, created 2026-12-21T13:47:37Z.

# Candidate lesson (retrospective 1/3): tasks completed through the verification hand-back keep verification_owed and get no outcome tail

## What happened

Nine of the 41 completed tasks (TASK-026, 027, 031, 032, 033, 034, 035, 036, 038) are `status: done` but still carry `verification_owed: true`, and their task records have no `outcome_emitted` and no `changed_files`. The work log has no `[OUTCOME] (plan-marshall:phase-5-execute) Completed` line for any of them, so the plan shows 32 outcome lines for 41 done tasks. A task completed on the ordinary path (for example TASK-030) carries `outcome_emitted: true` and a `changed_files` list and no `verification_owed` key. The nine tasks all ran in phase-5 re-entries whose dispatches ended as `verification_handback` or `step_complete`, so the orchestrator ran the owed build and closed the task, but nothing wrote the per-task tail (outcome line, artifact lines, changed files) or cleared the owed flag.

Consequences: the retrospective's OUTCOME_COVERAGE rule reports an error, and per-task change attribution is `unavailable` for the whole plan ("only 32 of 41 completed task records carry a changed_files list"), so the ARTIFACT_EMISSION check cannot run at all.

## Evidence

Plan plan-07-directory-contacts: task files TASK-026.json, TASK-031.json (verification_owed true, no changed_files) against TASK-030.json (outcome_emitted true, changed_files present); log-analysis fragment `phase5_logging_gaps.outcome_for_diffed_tasks.tasks_with_diff_no_outcome` lists the same nine tasks; `artifact_emission.change_attribution: unavailable`.

## What to do differently

Tooling (phase-5-execute / plan-marshall execution workflow): when the orchestrator discharges a handed-back verification and marks the task done, run the same completion tail the leaf runs on the direct path: emit the `[OUTCOME]` and `[ARTIFACT]` lines, record `changed_files` and `outcome_emitted`, and clear `verification_owed`. A guard could refuse `status: done` while `verification_owed` is still true.
