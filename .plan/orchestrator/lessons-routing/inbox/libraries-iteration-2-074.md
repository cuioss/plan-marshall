envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:36Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-039, created 2026-12-13T12:31:02Z.

# Candidate lesson: dispatch-boundary rows written without --step-id cannot be paired

- Source: plan-retrospective dispatch audit (firing_comparison) and logging-gap aspect, plan plan-03-store-leftovers
- Component: plan-marshall:plan-marshall (orchestrator calls of manage-metrics record-dispatch-boundary for 4-plan and 5-execute)

## Observation

1. `work/metrics-dispatch-boundaries-5-execute.toon` has 6 rows, all keyless (`keyless_boundary_rows: 6`). execution.toon has 6 `5-execute` rows (`verify:module-tests`, 5 x `verify:quality-gate`). `paired_firings: 0`, so all 6 execution rows are unpaired.
2. The 4-plan boundary row is keyless too. Only 6-finalize rows carry step keys (6 paired firings).
3. The dispatch audit's channel completeness is `low` (8 finalize dispatch lines against 62 completions, ratio 0.129), and 7 of 14 finalize steps have `no_evidence`.

## Possible rule

The phase-5 and phase-4 dispatch sites should pass `--step-id` to `record-dispatch-boundary` (task or envelope key), as the finalize sites do, so `reconcile-ledgers` and the retrospective can join on the key instead of a timestamp window.
