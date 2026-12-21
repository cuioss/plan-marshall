envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:33Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-019, created 2026-12-13T12:25:17Z.

# Candidate lesson: accepted test removal re-filed with the full path (GitPersonDirectoryTest)

- Source: Q-Gate finding a882ba (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution accepted)
- File: git-directory/src/test/java/de/cuioss/git/document/directory/GitPersonDirectoryTest.java

## Observation

Re-filed with the full path of the earlier round's finding so the accepted removal is recorded by test identity. Earlier findings used only the bare file name, which does not match by test identity in later rounds.

## Possible rule

File weakened-test findings with the repository-relative path from the start; a bare file name forces a re-file to make the acceptance stick.
