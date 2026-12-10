envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:29:00Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-02-core-leftovers, PR 137), inbox message plan-02-core-leftovers-012.

component=plan-marshall:phase-5-execute
category=bug
source=plan-retrospective logging-gap aspect (work.log [ARTIFACT] lines after each [OUTCOME] Completed TASK-NNN)

# Emit per-task ARTIFACT lines from the task's own diff, not the cumulative worktree diff

## Context

After each `[OUTCOME] Completed TASK-NNN`, phase-5-execute writes `[ARTIFACT] (plan-marshall:phase-5-execute:N) Wrote
<path>` lines. In this plan those lines list every file changed in the worktree since the last commit, not the files
the task wrote: TASK-002 lists the 8 files TASK-001 wrote plus its own 2 tests; TASK-004 repeats TASK-003's two files;
TASK-006 repeats all 12 files of TASK-005 although it changed none of them. The `ARTIFACT_EMISSION` population check
still passes (9 of 9 tasks emitted), so the wrong attribution is invisible to the retrospective rules.

## Root cause

The emission diffs the worktree against the last commit (or the deliverable start), and per-deliverable commits land
only after the paired tasks, so a task inherits the uncommitted changes of earlier tasks in the same deliverable.

## Proposed action

Diff against a per-task start snapshot (the tree at the task's first step) and persist that range or the task's
`changed_files` list on the task record, so both the log and the `change_attribution: measured` path read the task's
own change set.

## Evidence

- aspect: logging_gap_analysis — TASK-006 [ARTIFACT] lines at 14:40:42Z repeat TASK-005's 12 files from 14:40:37Z
- aspect: log_analysis — artifact_entries 61 over 9 tasks
