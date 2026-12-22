envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:32Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-017, created 2026-12-13T12:25:07Z.

# Candidate lesson: StoreProvidersTest double conversion counted as four lost assertions, accepted (round 2)

- Source: Q-Gate finding 544314 (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution accepted)
- File: StoreProvidersTest.java

## Observation

Four assertions of the ThrowingId doubles are gone; the doubles became EasyMock mocks with verify. Accepted by the operator on 2026-12-11.

## Possible rule

See c065d8: state the assertion mapping when converting hand-written doubles to mocks.
