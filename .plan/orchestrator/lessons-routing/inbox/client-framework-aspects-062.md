envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:29Z

component=plan-marshall:phase-6-finalize
category=improvement

# A test that fails and then passes on rerun in PR CI is not raised at ci-verify, so the merge queue meets it

A test that fails and then passes on rerun in PR CI is a recorded flake, so ci-verify should raise it as a finding at that step; the merge queue does not rerun, so it is where the same flake costs an operator decision.

## What happened

In plan plan-15-final-fix-sweep (PR #940) the JDK 27 leg of the build matrix failed `BackChannelHttpBodyPhaseTest.shouldObserveWhetherRequestTimeoutBoundsBodyRead` on the first CI attempt of two earlier heads (`ed4296fd`, `38a6e041`), with `main` green, and passed on a rerun each time, so `ci-verify` finished `done` and nothing stopped the flow (the PR body and `work.log:500`, read). The merge queue's `merge_group` run hit the same flake and dequeued the PR (`merge_group` run 44892104059, "enqueued but not merged after 391s", `work.log:500`, read), which reached the merge-queue ejection branch and asked the operator how to proceed. The operator chose to fix the probe; that cost three more commits, two review rounds, two more pre-push gate runs (30 to 40 minutes each, the lane's account) and a frozen-criterion authorization (lesson 2026-11-18-13-003), before the PR merged through the queue on the second attempt (`a433e990`).

The same probe had already failed the JDK 27 leg of PLAN-14's CI (#938) and the per-JDK form was the operator's PLAN-14 decision at that merge queue.

## Why it matters

- A rerun that turns a failed required leg green hides the failure from every later step, so the flake is first seen where nothing reruns.
- The queue ejection forces the decision at the most expensive point of the run; the same decision at ci-verify would still have been the operator's, but before three heads and two review rounds.

## Rule

- `ci-verify` records "failed, then passed on rerun" for a required check as a flake finding naming the test and the leg, so the operator decides before the merge queue does.
- A flake the operator has already decided about (here: fix the probe) is not accepted again per head.

## Context

- Component: `plan-marshall:phase-6-finalize` (`ci-verify`, the merge-queue ejection branch).
- Source: inbox message plan-15-final-fix-sweep-017 of epic api-sheriff-seams, 2026-11-21. The orchestrator read the PR body's account of the failing legs and the archived work log's decision record (`decision.log:170`, the operator's choice at the ejection); the CI run records themselves were not re-read, and the cause of the flake (the JDK cutting the body short at the request timeout) is the lane's reading from the CI runs, not reproduced locally.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-21-13-002` (created 2026-11-21, status active); removed there once this message is on main.
