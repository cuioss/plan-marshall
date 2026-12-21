envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:32Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-015, created 2026-12-13T12:24:56Z.

# Candidate lesson: AnchorEngineTest lost one assertion with the removed open overload, accepted (round 2)

- Source: Q-Gate finding a32715 (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution accepted)
- File: AnchorEngineTest.java

## Observation

One assertion of nothingAnchoredWithoutProvider is gone with the removed signing-source-only open overload. Accepted by the operator on 2026-12-11 together with the other weakened-test findings of the round.

## Possible rule

See 35cefb: declare test cases removed with an API overload in the deliverable.
