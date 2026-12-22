envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-20T22:24:25Z

component=plan-marshall:phase-6-finalize
category=improvement
title=Script-call and gate friction in finalize: bare flags, empty-value arguments, a hand-back build, and a review bot that edits after triage

## What happened

signal-scan reported five failing notations (plus 8 prescribed verification hand-backs, not counted):

- `review_completeness check --not-triggered false` was invalid: `--not-triggered` is a bare store_true flag and takes no value.
- `conflict_gate gate --conflicts 0` read the 0 as a file named "0"; the empty case needs `--conflicts ""`.
- `manage-metrics record-dispatch-boundary` refused an invented termination cause; `step_complete` is the right one for a finished inline step.
- `manage-findings` and `architecture` calls also failed once each, and `halt_continuation` once.
- `mark-step-done pre-push-quality-gate` was refused after formatter output was committed (2b5efe34): the gate wants a plain `verify` as the last whole-tree row, so a `-Ppre-commit` run followed by a commit is not enough.
- CodeRabbit edited its summary issue comment after triage, so the first pre-merge barrier pass reopened finding 2b51d1 and looped back to triage (one extra wait-region round, 3 of 5). The edit restated three already-known windows and added nothing.
- The plan's CodeRabbit quota is one included review per hour, so it did not re-review the fix commit 614108ae; its earlier finished review counted for participation.

## Corrective action

Read `--help` for bare flags and empty-value arguments before the first call. After a formatter-rewrite commit, finish with a plain `verify` run. Expect a bot summary edit to reopen a triaged finding at the barrier, and answer the edit once. Plan for a one-review-per-hour bot by batching fixes before the push that triggers its review.

## Routing note

Routed by the orchestrator of epic client-framework-aspects (Token-Sheriff) on 2026-12-20 under its 2026-11-24 standing rule, from the plan's inbox message session-lifecycle-and-termination-007.md (PR #1009 in cuioss/TokenSheriff).
