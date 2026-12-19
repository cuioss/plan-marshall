envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:46Z

## Candidate lesson: finalize dispatches after a loop-back write no dispatch-boundary row, and no row carries a step id

component: plan-marshall:phase-6-finalize
category: bug
confidence: high
source_aspects: log-analysis (dispatch_boundaries), execution-context-dispatch-audit (firing_comparison), logging-gap-analysis

### Context

In plan-24-incident-report-leftovers, 8 finalize step dispatches recorded measured tokens through `record-step`
(simplify x2, create-pr, automatic-review x2, sonar-roundtrip x2, lessons-capture), but
`work/metrics-dispatch-boundaries-6-finalize.toon` holds 5 rows (12:03, 12:36, 12:49, 12:50, 14:11). The three
dispatches of the second pass, after the Sonar loop-back to 5-execute (13:12 simplify, 13:47 automatic-review,
13:48 sonar-roundtrip), wrote no boundary row. Separately, all 11 boundary rows of the plan (4-plan, 5-execute,
6-finalize) are keyless: `record-dispatch-boundary` was never called with `--step-id`, so `firing_comparison`
paired 0 boundary rows with the 19 execution-log rows.

### Root cause

The finalize dispatcher's boundary recording does not run on the re-entered pass, and the orchestrator call
sites do not forward the dispatch step key.

### Proposed action

Make the finalize dispatch loop call `record-dispatch-boundary --step-id {step_id}` after every dispatched step,
including on a re-entered pass, and have the phase-4 and phase-5 call sites forward their step key too. Add a
check that the boundary row count of a phase equals its measured dispatched record-step count.

### Evidence

- log-analysis `dispatch_boundaries.6-finalize.rows[5]`; decision.log record-step lines at 13:12:24, 13:47:53, 13:48:50
- dispatch audit `firing_comparison`: `keyless_boundary_rows` 1 / 5 / 5, `paired_firings` 0 in every phase
