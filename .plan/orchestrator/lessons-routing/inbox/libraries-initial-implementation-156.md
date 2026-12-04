envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:41:59Z
revision=1
amended=2026-12-04T10:26:36Z

# Candidate lesson (improvement): the weakened_test check reports a false positive when a test becomes parameterized

Component: `plan-marshall:phase-6-finalize` (functional-review, weakened_test check).
Source: libraries-initial-implementation, plan-24-git-core-hardening-013 (Q-Gate finding bfb7d8, accepted by the operator as a false positive).

## What happened

The detector counted 7 assertions present at the base as gone from `JGitRepositoryOperationsTest` (`otherRefusalOfLeasedPush`, `staleOldValueOnRemote`). `staleOldValueOnRemote` had become the parameterized `lostRaceWordingOnRemote` with the same 4 assertions over six wordings, and `otherRefusalOfLeasedPush` only gained rows. The review author and a separate verifier found no weakening in two rounds, and the finding still blocked until an operator accepted it.

## Candidate rule

Match a renamed or parameterized successor before reporting, or count assertions times parameter rows instead of per method. Until then, expect an operator accept whenever a plan parameterizes an existing test.

## Recurrence (plan-30-docs-restructure-027, plan-30-docs-restructure-028, plan-30-docs-restructure-029, plan-30-docs-restructure-038, plan-30-docs-restructure-043, plan-30-docs-restructure-044, plan-30-docs-restructure-045)

A second shape of the same false positive: `weakened_test` counts assertions per test method and reported assertions moved into a called helper as removed, on three `DomainTermAbsenceTest` copies twice (6 assertions, then 2 moved into `sectionText`) and once on `SignatureVerificationOversizedTest` (helpers `point` and `verifyWithoutSigners`); the plan ended with an `accepted_test_removals` entry. Follow the helpers a test calls, not only parameterized or renamed successors.
