envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:47Z

## Candidate lesson: chat signal extraction counts sub-agent hand-back frames as operator turns

component: plan-marshall:platform-runtime
category: bug
confidence: high
source_aspects: chat-history-analysis (extract-chat-signal pre-pass)

### Context

For session 3fda39a1 of plan-24-incident-report-leftovers, `extract-chat-signal run` reported
`operator_turn_count: 30`, `kept_raw_count: 30`. Reading the reduced transcript, most kept `user:` turns are
harness-delivered sub-agent hand-backs (`Another Claude session sent a message: <agent-message ...>`, each
repeated twice), `Tool loaded.` notices and image placeholders. Genuine operator text is four turns: the
sibling-collision answer, two `continue` turns and `pause after the current task, prepare to restart`.

### Root cause

The operator-provenance predicate treats every `user`-role record as operator-authored; it does not exclude the
harness frames that carry sub-agent reports in the user role.

### Proposed action

Exclude `<agent-message>` hand-back frames, `Tool loaded.` notices and image-only records from
`operator_turn_count`, and drop the duplicate delivery of the same hand-back. Otherwise `no_signal` can never fire
on a dispatch-heavy session, and the reduced transcript spends most of its budget on reports the plan logs
already hold.

### Evidence

- pre-pass: `operator_turn_count: 30`, `reduced_bytes: 74967`, `residual_counts.harness_injection: 20`
- reduced transcript: 13 of the kept turns are hand-back frames, each report delivered twice
