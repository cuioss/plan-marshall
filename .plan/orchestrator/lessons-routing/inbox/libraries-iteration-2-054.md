envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:31Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-013, created 2026-12-13T12:24:45Z.

# Candidate lesson: converting hand-written doubles to EasyMock reads as lost assertions (StoreProvidersTest, round 1)

- Source: Q-Gate finding c065d8 (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution taken_into_account, superseded by the round at d578b1b)
- File: StoreProvidersTest.java

## Observation

The ThrowingId doubles and their fail(Throwable) helper became EasyMock mocks with verify. The removed fail was not a JUnit assertion and no assertion was lost, but the weakened-test check counted it as one. Superseded by 544314 and 396722.

## Possible rule

The weakened-test check counts helper calls named fail as assertions; a double-to-mock conversion should state the assertion mapping (fail helper to verify) up front.
