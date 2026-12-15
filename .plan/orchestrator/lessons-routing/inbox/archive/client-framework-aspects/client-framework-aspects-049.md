envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:23Z

component=plan-marshall:phase-6-finalize
category=improvement

# The queue-landing gate waits out its budget on a hung merge-group run and a PR ejected from the queue is re-enqueued without a mergeability check

The branch-cleanup queue-landing gate should watch the merge-group run's job states while it waits, so a hung runner is reported early, and a PR ejected from the queue is re-checked for mergeability against the current main before it is re-enqueued.

## What happened

In plan plan-10-client-and-cache-residuals (PR #920, merged as dd68517b) the PR was enqueued at 10:44Z and left the queue without merging. From the plan's own decision log (`logs/decision.log:172-173`, read by the orchestrator):

- merge-group run 44288298902 was ended as cancelled by GitHub at 11:15:37Z because of a hung `e2e-tests` runner, which removed the PR from the queue unmerged;
- the re-enqueue at 11:37Z found the PR CONFLICTING/DIRTY: main had advanced with #921 (plan-11, d8aba512), which conflicts in `doc/client/specification/test-strategy.adoc` and `ClientConfigurationTest.java`;
- the operator authorized a rebase and force-push, and the head-dependent finalize steps (code-review, functional-review, pre-push gate, ci-verify, sonar, automatic-review) ran again; the lane puts the recovery at about 1h50m.

The lane's account, not re-read: the gate polled until its 1800 s budget ran out (`settle: timeout`) while the run's `e2e-tests / test` job sat in post-checkout cleanup from 10:45Z after the Maven step was cancelled.

## Why it matters

- A fixed polling budget turns a dead runner into half an hour of waiting before anyone is told.
- While a PR sits in the queue, a sibling plan of the same epic can land on main and make the PR conflicting, so re-enqueueing without a mergeability check repeats the wait.
- The pairing of #920 and #921 was the overlap the epic's `next` gate had flagged and the operator had answered "emit"; the collision it predicted happened, in `test-strategy.adoc` and `ClientConfigurationTest.java`.

## Rule

- While waiting, the queue-landing gate reads the merge-group run's job states; a job that stays in progress past its normal duration or sits in a post-step with no progress is reported as a dead runner at once, instead of after the budget.
- When a queued PR is ejected, check its mergeability against the current main before re-enqueueing.
- Two plans of one epic that share files should be sequenced when the overlap is more than a single file, or the operator's "emit" answer records that a conflict at landing is accepted.

## Context

- Component: `plan-marshall:phase-6-finalize` (branch-cleanup queue-landing gate) and `plan-marshall:tools-integration-ci` (`pr merge-queue`, `wait-for-queue-settle`).
- Source: inbox message plan-10-client-and-cache-residuals-001 of epic api-sheriff-seams, 2026-11-18. The orchestrator read `logs/decision.log:172-173` of the archived plan; the hung job, the 1803 s timeout and the 1h50m figure are the lane's account and were not re-run.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-18-13-001` (created 2026-11-18, status active); removed there once this message is on main.
