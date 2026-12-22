envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:43Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-044, created 2026-12-14T09:24:43Z.

# Emit the OUTCOME and changed_files record for a task closed by a later envelope

- Source: plan-retrospective (finalize-step), plan forms-leftovers
- Component: plan-marshall:phase-5-execute
- Category: bug
- Confidence: high

## Context

In forms-leftovers TASK-012 changed files but has no `[OUTCOME] (plan-marshall:phase-5-execute) Completed` line, and one of 21 completed task records lacks a `changed_files` list. TASK-012 was left in progress by the envelope that ran its steps (whole-tree verify handed back) and was set to done by the next envelope. TASK-012, 015, 016 and 017 also carry no `[ARTIFACT]` line.

## Root cause

Closing a task that an earlier envelope left `in_progress` with `--verification-owed` takes a path that marks it done without writing the completion outcome line and the per-task change set.

## Proposed action

Route every task completion, including the deferred close after a verification hand-back, through the same completion helper that writes the `[OUTCOME]` line, the `[ARTIFACT]` lines and the task's `changed_files`.

## Evidence

- aspect: log_analysis - outcome_for_diffed_tasks tasks_with_diff_no_outcome TASK-012; tasks_without_artifacts TASK-012, TASK-015, TASK-016, TASK-017; change_attribution unavailable (20 of 21 records carry changed_files)
- aspect: logging_gap_analysis - OUTCOME_COVERAGE 20 of 21
- aspect: chat_history_analysis - "TASK-12 was still marked in progress with all 8 steps done, so I set it to done"
