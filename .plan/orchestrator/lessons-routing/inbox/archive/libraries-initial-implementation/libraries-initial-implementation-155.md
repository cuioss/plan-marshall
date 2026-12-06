envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:41:58Z
revision=1
amended=2026-12-04T10:26:37Z

# Candidate lesson (improvement): a review-bot fix to a file no deliverable declares is graded an unrequested change and blocks

Components: `plan-marshall:phase-6-finalize` (functional-review step), `plan-marshall:phase-5-execute` (verification feedback tasks).
Source: libraries-initial-implementation, plan-24-git-core-hardening-003 (Q-Gate functional-review finding 8f205c, accepted by operator override; review-bot finding 2f338d).

## What happened

CodeRabbit found that `@LocalRepository` constructor fixtures read the host Git configuration before `beforeEach` installed the hermetic reader. The fix task turned `HermeticGitConfigurationExtension`, an exported `git-testing` type, into a `TestInstancePreConstructCallback`. No deliverable declared that file as a behaviour change, so the functional review graded it `unrequested_change`, which is blocking under review-rubric section 2. The run passed only through an operator override at the final head. The change stayed inside the subject of deliverable 6 and its module, and the specification and tests were updated with it.

## Candidate rule

When verification feedback turns a review-bot comment into a fix task that touches a file outside every deliverable's affected files, the plan chooses before the next review: it amends the outline so a deliverable declares the file and the behaviour change, or it records the operator override at triage time. Without either, the next functional review blocks and an override only after the review costs one more round.

## Recurrence (plan-30-docs-restructure-035, plan-30-docs-restructure-040, plan-30-docs-restructure-046, plan-30-docs-restructure-051, plan-30-docs-restructure-055, plan-30-docs-restructure-080)

An operator-accepted or operator-requested change is re-raised at every new head: the `unrequested_change` finding on `SignatureVerification.java` (operator-requested fixes e5d9ecc and 4f9bb5b) was raised five times, each needing a new acceptance although the file was unchanged; `weakened_test` repeats and a stale PR-body review state showed the same loss of state between rounds. Record an operator request as a declared scope amendment, and carry acceptances forward while the file's content hash is unchanged.
