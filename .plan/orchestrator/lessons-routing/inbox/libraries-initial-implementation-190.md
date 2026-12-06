envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:59Z

component=plan-marshall:plan-marshall
category=bug
source=plan-retrospective (execution-context-dispatch-audit, log-analysis, routing-decisions)

# Pass --step-id and the context-load figures on every record-dispatch-boundary call

## Context

All 17 dispatch-boundary rows of plan-34-module-docs (1 in 4-plan, 6 in 5-execute, 10 in 6-finalize) carry no
step_id and leave all four context-load columns unmeasured. The firing comparison therefore paired 0 boundary rows
with the 59 execution-log rows. 6-finalize recorded 10 boundary rows against 31 [DISPATCH] lines (channel ratio 0.134,
confidence low); branch-cleanup and lessons-capture have no token evidence. The single 4-plan row says
`voluntary_checkpoint` although the phase returned complete with 8 tasks. 14 of 59 execution-log rows are unmeasured,
and one early code-review record-step row carried invented figures (2263000/470/3200000) before being re-recorded.

## Root cause

The orchestrator callers omit the optional `--step-id` and context-load flags, choose the termination cause by hand,
and record-step accepts caller-typed figures without stating where they came from.

## Proposed action

Make the dispatch wrapper pass `--step-id` and the measured usage split on every boundary row, derive
`termination_cause` from the returned status (a complete phase is never `voluntary_checkpoint`), and have record-step
record a provenance marker (measured from a usage tag vs typed) so invented figures are visible.

## Evidence

- execution-context-dispatch-audit: keyless_boundary_rows 1/6/10, paired_firings 0, channel confidence low
- log-analysis: context_position_cost measured_rows 0 of 17
- routing-decisions: execution_log_rows_unmeasured 14 of 59
