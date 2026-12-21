envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:31Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-011, created 2026-12-13T12:24:37Z.

# Candidate lesson: removed open overload took a test case with it (AnchorEngineTest, round 1)

- Source: Q-Gate finding 35cefb (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution taken_into_account, superseded by the round at d578b1b)
- File: AnchorEngineTest.java

## Observation

nothingAnchoredWithoutProvider lost the case of a writer opened with only a signing key source, because D1 removed that open overload. Needed operator acceptance; superseded by a32715 and 1ccf3d.

## Possible rule

When an API overload is removed, list the tests whose cases disappear with it in the deliverable, so their removal is declared scope rather than a weakened-test finding.
