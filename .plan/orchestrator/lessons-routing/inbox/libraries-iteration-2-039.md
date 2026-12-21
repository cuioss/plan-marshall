envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:28Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-030, created 2026-12-11T14:51:15Z.

component=plan-marshall:plan-marshall
category=bug
source=plan-retrospective (logging-gap-analysis, execution-context-dispatch-audit)

# Forward --step-id on every record-dispatch-boundary call

## Context

All 8 dispatch-boundary rows of the plan (4-plan 1, 5-execute 1, 6-finalize 6) carry no step_id. The dispatch
audit's firing comparison therefore paired 0 of 24 execution_log rows. In 6-finalize only 6 boundary rows exist for
the 12 or more review and simplify dispatches in the work log; the rounds after 11:51Z recorded none.

## Root cause

The orchestrator's record-dispatch-boundary calls omit `--step-id`, and the later finalize review rounds run outside
the path that records a boundary at all.

## Proposed action

Pass `--step-id` with the dispatch's step key at every record-dispatch-boundary call site, and record a boundary for
every finalize dispatch, including re-runs after an operator decision.

## Evidence

- execution-context-dispatch-audit: firing_comparison keyless_boundary_rows 1/1/6, paired_firings 0 in every phase
- log-analysis: dispatch_boundaries 6-finalize rows[6], last at 11:51:02Z; work.log shows dispatches until 14:47Z
