envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:34Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-022, created 2026-12-13T12:25:31Z.

# Candidate lesson: accepted test removal re-filed with the full path (StoreProvidersTest)

- Source: Q-Gate finding 396722 (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution accepted)
- File: git-store/src/test/java/de/cuioss/git/document/store/StoreProvidersTest.java

## Observation

Re-filed with the full path so the accepted removal is recorded by test identity. Same pattern as a882ba.

## Possible rule

See a882ba: use repository-relative paths in weakened-test findings.
