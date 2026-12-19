envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:22:50Z

component=plan-marshall:plan-marshall
category=bug
confidence=high
source=plan-retrospective of incident-report-content-language

# Forward --step-id on every phase-5 record-dispatch-boundary call

## Context

In plan incident-report-content-language, all 7 dispatch-boundary rows of 5-execute and 7 of the 15 rows of 6-finalize carry no `step_id`. The 5-execute rows are the six `verification_handback` returns and one `clean_exit_queue_empty`. The dispatch audit's firing comparison therefore paired 0 of 8 5-execute execution-log rows, and it grades the dispatch channel's confidence `low` (ratio 0.25).

## Root cause

The orchestrator's `record-dispatch-boundary` call after a phase-5 execution-context return (and some finalize returns) omits `--step-id`, so the reconciliation falls back to time windows and cannot attribute dispatch spend to execution-log steps.

## Proposed action

Pass the dispatch's step key (the envelope or task step id that `record-step` also writes) on every `record-dispatch-boundary` call in the phase-5 orchestration path and in the finalize dispatcher. Add a check that fails when a dispatching phase writes a keyless boundary row.

## Evidence

- aspect: execution_context_dispatch_audit - firing_comparison 5-execute: keyless_boundary_rows 7, paired_firings 0; 6-finalize keyless_boundary_rows 7
- aspect: logging_gap_analysis - DISPATCH_TERMINATION_CAUSE warning on keyless rows
