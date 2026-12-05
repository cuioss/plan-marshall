envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4
epic=lessons-routing
kind=candidate-lesson
created=2026-12-05T15:23:24Z

component=plan-marshall:plan-marshall
category=improvement
confidence=high

# Forward --step-id on every record-dispatch-boundary call

## Context

In plan-v2-261 all 11 dispatch-boundary rows (1 in 4-plan, 5 in 5-execute, 5 in 6-finalize) were written without a step key. The dispatch audit's firing comparison therefore paired 0 boundary rows with the 25 execution-log rows of 5-execute and 6-finalize, and `reconcile-ledgers` falls back to timestamp windows for every row.

## Root cause

The orchestrator call sites of `manage-metrics record-dispatch-boundary` omit `--step-id`, although the verb documents that the step key must be forwarded on every call that has a step.

## Proposed action

Pass the dispatched step's key (`execute envelope id` for 5-execute, the finalize step id for 6-finalize, the phase role for 4-plan) as `--step-id` at each orchestrator call site, and have the retrospective flag a keyless row whose dispatch did have a step.

## Evidence

- aspect: execution-context-dispatch-audit - keyless_boundary_rows 1 / 5 / 5, paired_firings 0 in every phase
- aspect: logging_gap_analysis - DISPATCH_TERMINATION_CAUSE gap: all boundary rows keyless
- aspect: log_analysis - dispatch_boundaries rows carry no step key column value
