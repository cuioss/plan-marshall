envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:21Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-18, plan-marshall plan plan-18-tags-concept), inbox message plan-18-tags-concept-006, created 2026-12-10T12:52:33Z.

component=plan-marshall:phase-6-finalize
category=bug

# Pass --step-id and real token figures on every finalize dispatch boundary

## Context

plan-18-tags-concept recorded 15 finalize dispatch-boundary rows. All 15 carry no step key, and the first 10 (finalize
simplify, functional review and code review dispatches) record `total_tokens=0`, `tool_uses=0`, `duration_ms=0` although
those steps were dispatched and did work. The retrospective's firing comparison therefore paired 0 of 23 finalize
execution-log rows.

## Root cause

The finalize dispatcher calls `manage-metrics record-dispatch-boundary` without `--step-id`, and on the early rows
without the agent-reported usage figures, so the rows are neither joinable nor measured.

## Proposed action

Forward `--step-id {step key}` and the returned `total_tokens` / `tool_uses` / `duration_ms` on every
`record-dispatch-boundary` call in the finalize dispatcher; omit a figure (unmeasured) rather than writing 0 when it is
not available.

## Evidence

- aspect: execution_context_dispatch_audit - firing_comparison 6-finalize: 15 keyless boundary rows, 0 paired firings
- aspect: log_analysis - dispatch_boundaries 6-finalize: 10 rows with 0 tokens before 07:45Z
- aspect: logging_gap_analysis - DISPATCH_TERMINATION_CAUSE gap
