envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:22:48Z

component=plan-marshall:platform-runtime
category=bug
confidence=high
source=plan-retrospective of incident-report-content-language

# Exclude subagent hand-backs and loop ticks from chat extract-signal operator turns

## Context

The retrospective of plan incident-report-content-language ran `extract-chat-signal` on session 71a8218a. It reported `operator_turn_count: 41` and `gate_decision_count: 3`. Reading the reduced transcript shows that nearly every kept `user:` turn is a harness-injected subagent hand-back (`Another Claude session sent a message: <agent-message ...>`) or an autonomous loop tick (`# Autonomous loop check`), not text the operator wrote. The only operator signal was the three gate decisions.

## Root cause

The operator-provenance predicate of `chat extract-signal` treats every `user`-role turn as operator-authored, so harness injections into the user channel pass it. `no_signal` and the operator count are inflated, and Tier 1 receives 160K of agent output as "operator" text.

## Proposed action

Classify `<agent-message>` hand-back frames and loop-tick prompts as harness injections in the Claude engine (next to the existing `harness_injection` residual), and add a fixture where a session holds only hand-backs, which must yield `operator_turn_count: 0`.

## Evidence

- aspect: chat_history_analysis - signal_quality: operator_turn_count 41, observed operator-authored 3; residual harness_injection only 29
