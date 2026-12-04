envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:14Z
revision=1
amended=2026-12-01T18:56:38Z

# Candidate lesson (improvement): measure Sonar new-code coverage locally before push

Component: `plan-marshall:workflow-integration-sonar` (with `pre-push-quality-gate`).
Source: libraries-initial-implementation, plan-26-git-timestamp-hardening-014 (plan-retrospective; confidence high).

## Context

The first CI run of PR #88 failed the SonarCloud quality gate on one condition, `new_coverage` 72.7 against the threshold 80. Every per-task verification had been green and none measured coverage of the new lines. The ci-verify triage wrote an ad-hoc helper `new_code_coverage.py` into the session scratchpad: it intersects the added lines of `git diff origin/main...HEAD` with `target/site/jacoco/jacoco.xml` and computes the Sonar-style figure. It was reused by TASK-7, TASK-8, TASK-9 and TASK-10 (five dispatches), and each fix task carried a hand-written "new-code coverage at least 85%" criterion.

## Root cause

No script in the marketplace computes Sonar-style new-code coverage locally, so the gate is first evaluated by CI after push, and the finalize chain pays a full loop-back (fix task, pre-commit gate, push, CI, review, Sonar) for a condition a local check would show before the first push.

## Proposed action

Promote the helper into a script verb (for example `sonar new-code-coverage --jacoco-xml PATH --base origin/main`) that returns lines covered, conditions covered and the Sonar-style percentage as TOON, and let `pre-push-quality-gate` (or the per-deliverable verify of a plan whose manifest includes `sonar-roundtrip`) run it after a `-Pcoverage` build and compare against the project's new-code gate threshold.

Evidence: loop-back 1 of 4 from 6-finalize was the coverage gate; 6-finalize boundary floor 4,144,946 tokens over 22 dispatches, each loop-back re-runs the finalize chain.

## Recurrence (plan-27-forms-stages-015)

The same pattern for Sonar new-code ISSUES rather than coverage: the first `ci-verify` on PR 100 (14 checks, `build / sonar-build` among them) returned `needs_triage`, and triage created three fix tasks and looped back to 5-execute: S9351, S6880, S6878 and S3358 in three main classes, cognitive complexity S3776 in two methods, and S5778 in two tests. The local quality gate (`verify -Ppre-commit`) and five internal code-review rounds had passed before the PR; none of them runs the Sonar rules. The run did not record the number of issues as findings in the plan store (the orchestrator's summary gives 10; not re-verified here). The proposed local check would cover the issue rules as well as the new-code coverage.
