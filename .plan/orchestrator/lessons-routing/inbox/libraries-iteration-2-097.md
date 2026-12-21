envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:42Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-043, created 2026-12-14T09:24:42Z.

# Record token figures on finalize dispatch-boundary rows for every dispatched step

- Source: plan-retrospective (finalize-step), plan forms-leftovers
- Component: plan-marshall:phase-6-finalize
- Category: bug
- Confidence: high

## Context

In forms-leftovers 28 of the 39 6-finalize dispatch-boundary rows carry 0 tokens and 0 tool uses (unmeasured), including repeated functional-review, code-review and simplify dispatches that clearly ran. The finalize dispatcher also wrote only 4 `[DISPATCH]` lines for 44 step completions, so the dispatch audit graded its channel confidence `low` and could classify only 3 of 14 finalize steps.

## Root cause

The finalize dispatcher calls `record-dispatch-boundary` without forwarding the returned usage for most dispatches (and without a `--step-id` on 8 rows), and does not emit a `[DISPATCH]` line per dispatch, so the per-step spend of the phase that took 71% of the plan's tokens is mostly invisible.

## Proposed action

After every finalize leaf return, forward the leaf's total tokens, tool uses and duration plus the step key to `record-dispatch-boundary`, and emit one `[DISPATCH]` work-log line per dispatch through the dispatch-logging seam.

## Evidence

- aspect: logging_gap_analysis - 28 of 39 finalize boundary rows record 0 tokens
- aspect: execution_context_dispatch_audit - channel_completeness dispatch_line_count 4 vs completion_count 44, confidence low; dispatch_coverage no_evidence 11 of 14; 8 keyless boundary rows
- aspect: log_analysis - context_position_cost measured_rows 0 of 48
