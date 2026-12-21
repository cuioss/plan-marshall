envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:32Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-014, created 2026-12-13T12:24:51Z.

# Candidate lesson: GitPersonDirectoryTest pseudonym-race assertions removed, accepted by operator (round 2)

- Source: Q-Gate finding d82a0c (phase 6-finalize, functional-review, rule weakened_test, severity error, resolution accepted)
- File: GitPersonDirectoryTest.java

## Observation

Five assertions of shouldPreferEntryBoundDuringPseudonym are gone; no test drives an entry bound while pseudonym() runs. Operator decision 2026-12-11: accept the AnchorEngineTest, DraftExpiryTest and StoreProvidersTest changes and the GitPersonDirectoryTest case as is; bind() keeps needing no prior login(). The same removal surfaced in three findings (520e72, d82a0c, a882ba) across rounds.

## Possible rule

One accepted test removal should be recorded once by test identity; the same removal re-filed each round costs operator time.
