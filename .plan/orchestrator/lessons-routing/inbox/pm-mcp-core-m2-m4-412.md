envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4
epic=lessons-routing
kind=candidate-lesson
created=2026-12-05T15:23:24Z

component=plan-marshall:platform-runtime
category=bug
confidence=high

# Exclude subagent hand-back messages from chat extract-signal operator turns

## Context

For session 90f7b583 (plan-v2-261) `chat extract-signal` reported `operator_turn_count: 45`, `no_signal: false`. Almost every kept turn is a harness-injected "Another Claude session sent a message" subagent hand-back delivered in the user role; the real operator input was two "continue" turns plus three recovered gate decisions. Several hand-backs also appear twice, inflating the reduced transcript to 154 KB.

## Root cause

The operator-provenance predicate treats any user-role turn as operator-authored, and the harness delivers subagent hand-backs (framed by `<agent-message from=...>`) in the user role.

## Proposed action

Classify user-role turns carrying the subagent hand-back frame as harness injections, not operator turns, count them separately, and de-duplicate identical hand-backs from the same agent id. Only genuine operator turns and gate decisions should keep `no_signal` false.

## Evidence

- aspect: chat_history_analysis - 45 operator turns counted, 2 genuine continue turns plus 3 gate decisions observed
- aspect: permission_prompt_analysis - evaluated population is the same reduced transcript
