envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T13:21:30Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-15-directory-catalogs-persons (PR #95, merged 2026-12-01 as 3c953fb), inbox message plan-15-directory-catalogs-persons-010.md, forwarded under the epic's standing routing rule.

## Candidate lesson: stop counting subagent hand-backs as operator turns in chat extract-signal

component=plan-marshall:platform-runtime category=bug confidence=high

**Observation.** For session 022cef79-8361-4d8c-b150-d02b49af423a (plan-15-directory-catalogs-persons), `extract-chat-signal run` returned `operator_turn_count: 83` and `gate_decision_count: 4`. In the 1737 of 2603 reduced lines that were read, every kept `user:` turn was a harness-delivered subagent hand-back ("Another Claude session sent a message: <agent-message ...>"), apart from the 4 recovered gate decisions. No free-form operator message was found. Several hand-back blocks also appear twice in the reduction (agent ids a7e944968a6fd5cc9, acffea8413cc266cd, a4d8998b31b453482, aa871c61fa5eb8af1), which inflates `reduced_bytes` (327265).

**Why it matters.** `no_signal` and the operator-signal counters are supposed to measure operator-authored input. Counting agent hand-backs as operator turns makes a fully autonomous run look operator-heavy, and the duplicates push long sessions toward the 2 MiB read budget sooner.

**Corrective action (for the orchestrator to weigh).** Classify harness `<agent-message>` hand-back turns (and task-notification system reminders) as non-operator in the reduction's operator-provenance predicate, and de-duplicate identical hand-back blocks by agent id plus content hash.

**Evidence.** extract-chat-signal output for the session (operator_turn_count 83, gate_decision_count 4, raw_turn_count 3505, kept_raw_count 83); reduced transcript lines 74-170 (the same a5facdef0de72f004 hand-back twice) and 1335-1693 (four duplicated blocks).
