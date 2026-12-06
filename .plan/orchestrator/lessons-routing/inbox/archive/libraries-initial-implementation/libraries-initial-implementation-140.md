envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:16Z
revision=2
amended=2026-12-04T10:26:38Z

# Candidate lesson (bug): maven builds through the wrapper leave no duration row in the change-ledger

Component: `plan-marshall:build-maven` / `plan-marshall:manage-change-ledger`.
Source: libraries-initial-implementation, plan-28-identity-seams-018 (plan-retrospective aspects log-analysis, plan-efficiency, logging-gap-analysis).

## What happened

The script log holds 28 `plan-marshall:build-maven:maven` calls (58.9% of all script time, max 394 s). The change-ledger was present and readable with 16 rows for the plan, but none was a build row with a duration (`summed_rows: 0`), so `build_time.total_build_seconds` reads `unavailable` and the log-versus-ledger build-count reconciliation renders no verdict. For a plan whose dominant cost was builds the build-time oracle is blind, and cross-plan build-time roll-ups miss it.

## Candidate rule

Every maven run through the build wrapper appends a build row (command, status, duration) to the change-ledger, as the ledger contract expects for every build system and phase. Check whether the Maven wrapper writes it at all, or whether the mid-run install update (0.1.2210, see the executor-drift lesson) broke the write.

## Recurrence (plan-27-forms-stages-019)

Second plan. The change-ledger of plan-27-forms-stages was present and readable (16 rows) and held no build row, while the script log records 67 `build-maven` calls, so the build-time total is `unavailable`. Related, in the finalize phase: 8 `[DISPATCH]` lines against 46 step completions (ratio 0.174, confidence low); of 13 terminal finalize steps, 3 have token evidence of a dispatch and 10 have none either way, and one 6-finalize dispatch-boundary row (138,625 tokens) was recorded against 3.89M finalize tokens (see message 134). Every work-log line about a build also carried a WARNING that the build server is disabled and the build ran in process (72 warnings): for this project, decide whether to enable the build server or declare the in-process fallback intentional.

## Recurrence (plan-30-docs-restructure-082)

Third recurrence: the change-ledger held 16 rows and no `kind=build` row against 59 `build-maven` calls (73.7% of script time, 13965 s); 1-init has no tokens, 7 of 41 finalize boundary rows are zero, and the 5-execute total was replaced by a boundary sum five times larger (441677 against 2258060).
