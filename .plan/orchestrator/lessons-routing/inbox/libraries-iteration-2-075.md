envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:37Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-040, created 2026-12-13T12:31:03Z.

# Candidate lesson: 93 maven runs left no build row with a duration in the change-ledger

- Source: plan-retrospective log-analysis aspect (build_time, build_count_reconciliation), plan plan-03-store-leftovers
- Component: plan-marshall:build-maven (maven run) and plan-marshall:manage-change-ledger

## Observation

1. The script log holds 93 `plan-marshall:build-maven:maven` calls (13,826 s cumulative, 69% of all script time).
2. `build_time` read the ledger (`ledger_present: true`, `ledger_readable: true`, `ledger_rows_scanned: 56`) and summed 0 rows: `build_count: 0`, `total_build_seconds: unavailable`.
3. `build_count_reconciliation` says the change-ledger holds no build row for this plan, so the oracle build count is unmeasured.

The plan's total build time, the largest cost item of the run, is therefore not measured anywhere a report can read.

## Possible rule

Check whether `maven run` appends a `kind=build` ledger entry with `duration_seconds` when the plan runs in a worktree, and whether the retrospective reads the ledger of the main checkout after the worktree is removed. The 56 scanned rows suggest the build rows are written somewhere else or under another plan key.
