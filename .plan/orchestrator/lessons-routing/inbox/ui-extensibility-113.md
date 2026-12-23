envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:02:01Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-07 (plan tags-on-persons), candidate message 022.

Addendum: Same term in the routed messages `ui-extensibility-068` (text search only, not compared). Related to the PLAN-17 message on boundary rows.

## Candidate lesson: record tokens on verification_handback and finalize dispatch boundary rows

Source signal: plan-retrospective (plan tags-on-persons) — log-analysis, execution-context dispatch audit and logging-gap aspects. Component: plan-marshall:manage-metrics (bug).

## Context

The plan wrote 34 dispatch-boundary rows (2 in 4-plan, 20 in 5-execute, 12 in 6-finalize). 21 of them carry `total_tokens 0` and `tool_uses 0`: 13 of 20 execute rows (all verification_handback or clean_exit_queue_empty) and 8 of 12 finalize step_complete rows. The context-position-cost block is unmeasured on all 34 rows (no input/output/cache columns). The dispatch audit's firing comparison shows 3 of 6 paired finalize firings unmeasured, and its channel completeness is low (5 finalize-scoped dispatch lines for 20 completions; 7 of 10 terminal finalize steps carry no evidence).

## Root cause

Not verified. Likely the boundary is recorded without the leaf's usage figures on hand-back and inline step paths, so a zero is written where the value is unknown.

## Proposed action

Record `unmeasured` rather than `0` when the usage is not available, and pass the leaf's usage figures on verification_handback and step_complete boundaries; add a test that a boundary with missing usage is not rendered as a measured zero.

## Evidence

- log-analysis: dispatch_boundaries rows; context_position_cost measured_rows 0 of 34.
- execution-context-dispatch-audit: channel_completeness ratio 0.25, confidence low; firing_comparison measured 2, unmeasured 3, no_tool_use 1.
- logging-gap: warning on 21 of 34 zero-token rows.
