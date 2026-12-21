envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:36Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-038, created 2026-12-13T12:30:58Z.

# Candidate lesson: chat extract-signal counts subagent hand-backs as operator turns

- Source: plan-retrospective chat-history aspect, plan plan-03-store-leftovers, session a19e3b0c-72af-441b-99bd-444a3b7d1cdf
- Component: plan-marshall:platform-runtime (chat extract-signal), consumed by plan-marshall:plan-retrospective extract-chat-signal

## Observation

1. `extract-chat-signal run` reported `operator_turn_count: 103` and `kept_raw_count: 103`. Nearly every kept turn is a `user:` turn that carries an `<agent-message>` subagent hand-back, not text the operator typed. The operator's real input in this session was about 10 turns (`gate_decision_count: 10`, the `operator-decision:` lines).
2. Each hand-back appears twice in a row in `reduced_transcript` (for example the code-review round-2 report and its verifier report both repeat). `symmetric_pair_dropped` is only 3, so the duplicates are not caught.
3. Result: the reduced transcript is 318 KB, about half of it duplicates, and the "operator" count overstates operator involvement about tenfold.

## Possible rule

Classify a `user:` turn whose body is a harness-framed `<agent-message>` hand-back as a subagent turn, not an operator turn, and drop an agent-message body identical to the one just before it. Report the operator count only over turns the operator typed or answered.
