envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:43Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-045, created 2026-12-14T09:24:44Z.

# Attribute build rows run in a plan worktree to the plan in the change ledger

- Source: plan-retrospective (finalize-step), plan forms-leftovers
- Component: plan-marshall:manage-change-ledger
- Category: bug
- Confidence: high

## Context

In forms-leftovers the script log shows 80 `plan-marshall:build-maven:maven` calls, yet the change ledger the retrospective reads holds 56 rows and none is a build row for this plan (`summed_rows: 0`), so total build time is `unavailable` and the build-count reconciliation renders no verdict. The builds ran inside `.plan/local/worktrees/forms-leftovers`.

## Root cause

Build rows are written to, or keyed by, the worktree's ledger copy and are not folded back or attributed to the plan in the ledger the retrospective resolves after the worktree is removed.

## Proposed action

Write `kind=build` rows to the main-anchored ledger with the plan id (or fold the worktree ledger back at integrate time), and add a check that a plan with build calls in its script log has at least one build row.

## Evidence

- aspect: log_analysis - build_time ledger_rows_scanned 56, summed_rows 0, build_count 0; log_build_calls 80; ledger_unavailable_reason "the change-ledger holds no row for this plan"
- aspect: plan_efficiency - total_build_seconds unavailable
