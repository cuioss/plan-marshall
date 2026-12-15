envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:01:00Z

component=plan-marshall:platform-runtime
category=bug
source=plan-retrospective (chat-history-analysis, extract-chat-signal)

# Do not count subagent hand-backs as operator turns in chat extract-signal

## Context

For the session of plan-34-module-docs, `chat extract-signal` reported operator_turn_count 101 and
gate_decision_count 20. The sampled kept turns are almost all subagent hand-back reports, which the harness delivers
in the user role with an "[Subagent hand-back] ... NOT a message from the user" frame. Genuine operator input was the
start command and the 20 gate decisions.

## Root cause

The operator-provenance predicate keys on the user role and does not exclude harness-framed agent messages.

## Proposed action

Exclude turns carrying the subagent hand-back frame (and other harness agent-message frames) from operator_turn_count,
and count them under their own residual bucket so the reduction stays auditable.

## Evidence

- extract-chat-signal: raw_turn_count 5184, kept 101, operator_turn_count 101, gate_decision_count 20
- reduced transcript: kept turns open with "Another Claude session sent a message: <agent-message ...>"
