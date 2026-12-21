envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:31Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-010, created 2026-12-13T12:24:34Z.

# Candidate lesson: test renamed and retargeted when the behaviour it raced was removed (GitPersonDirectoryTest, round 1)

- Source: Q-Gate finding 520e72 (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution taken_into_account, superseded by the round at d578b1b)
- File: GitPersonDirectoryTest.java

## Observation

shouldPreferEntryBoundDuringPseudonym became shouldPreferEntryBoundDuringLogin, with its assertions aimed at login(). pseudonym() no longer creates, so no bind can race it. The finding needed operator acceptance and was superseded by the next review round (see d82a0c, a882ba).

## Possible rule

When a plan removes behaviour that a test raced against, say in the task outcome which assertions are retired and why, so the weakened-test gate can be answered without an extra operator round.
