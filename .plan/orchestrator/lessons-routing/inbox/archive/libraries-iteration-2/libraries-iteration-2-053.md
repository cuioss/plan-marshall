envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:31Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-012, created 2026-12-13T12:24:41Z.

# Candidate lesson: owner decision changed expiry semantics and replaced a test (DraftExpiryTest, round 1)

- Source: Q-Gate finding b719a6 (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution taken_into_account, superseded by the round at d578b1b)
- File: DraftExpiryTest.java

## Observation

keepsDraftUpdatedDuringExpiry was replaced by busyExpiryIsConflictThenRetryExpires: per the owner decision of 2026-12-11, expiry no longer waits for a paused update. The kept-draft assertions live on. Needed operator acceptance; superseded by 52caa4 and 1865f5.

## Possible rule

When an owner decision changes semantics mid-plan, record the decision on the affected test task so the weakened-test gate can cite it instead of asking again.
