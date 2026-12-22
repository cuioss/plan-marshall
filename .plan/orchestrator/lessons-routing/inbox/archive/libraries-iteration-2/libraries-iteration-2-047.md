envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:30Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-002, created 2026-12-13T12:22:14Z.

# Candidate lesson: a behaviour change in one deliverable breaks fixtures edited by an earlier one

- Source: Q-Gate finding 4002ab (phase 3-outline, severity warning, resolution taken_into_account)
- File: git-directory/src/test/java/de/cuioss/git/document/directory/ConfirmationTest.java

## Observation

Deliverable 2 made GitPersonDirectory.pseudonym create nothing, so writes by a Caller with no entry and no login are refused. ConfirmationTest, PrefilledEntryTest and DirectoryFixtures write as administrator Callers; they were edited in deliverable 1 but were missing from deliverable 2's affected files. After reading them, only PrefilledEntryTest was fully affected; DirectoryFixtures was added as the home of a shared login helper.

## Possible rule

When a deliverable tightens a precondition (here: no implicit creation), list as affected every test that relies on the old leniency, including tests already touched by an earlier deliverable.
