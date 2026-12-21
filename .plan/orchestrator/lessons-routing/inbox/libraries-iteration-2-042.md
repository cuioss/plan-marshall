envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:28Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-034, created 2026-12-11T14:51:19Z.

component=plan-marshall:platform-runtime
category=bug
source=plan-retrospective (chat-history-analysis pre-pass)

# Do not count subagent hand-backs as operator turns in chat extract-signal

## Context

`chat extract-signal` reported operator_turn_count 50 for this session. All 50 kept turns are subagent hand-backs
("Another Claude session sent a message: <agent-message ...>"); the operator wrote only the opening command and the 5
gate decisions. Several hand-backs appear twice, once directly and once after the task notification.

## Root cause

The operator-provenance predicate treats every `user` role turn as operator-authored, and the harness delivers
subagent hand-backs in the `user` role.

## Proposed action

Classify turns that carry an `<agent-message` frame (and task notifications) as non-operator, and drop exact
duplicates of a hand-back already kept.

## Evidence

- extract-chat-signal: raw_turn_count 2915, operator_turn_count 50, gate_decision_count 5, reduced 178 KB of hand-backs
