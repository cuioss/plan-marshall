envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:32Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-016, created 2026-12-13T12:25:02Z.

# Candidate lesson: DraftExpiryTest lost seven assertions after the expiry decision, accepted (round 2)

- Source: Q-Gate finding 52caa4 (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution accepted)
- File: DraftExpiryTest.java

## Observation

Seven assertions of keepsDraftUpdatedDuringExpiry are gone, replaced by the conflict-then-retry test after the owner decision that expiry does not wait. Accepted by the operator on 2026-12-11.

## Possible rule

See b719a6: tie a semantics-changing owner decision to the tests it retires.
