envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:26Z

component=plan-marshall:phase-4-plan
category=improvement

# A task that walks many pull requests does not fit one execute envelope and is split per pull request at outline

A task that walks many pull requests does not fit one execute envelope; the outline splits it per pull request, and a hand-back that carries a build owed to the orchestrator is not mixed with unfinished review-disposition work.

## What happened

In plan plan-12-open-items-sweep (PR #925), deliverable 6 was one task (TASK-10) that dispositioned every undisposed review-body finding on eight older PRs. Envelope 3 returned after three other tasks with their builds owed to the orchestrator tier, but TASK-10 had finished 1 of 8 PRs when the context budget ran out. The B7 no-progress predicate reclassified the `voluntary_checkpoint` as `error` (in progress 1, completed delta 0, 353,441 tokens). The orchestrator ran the owed build first, then re-dispatched TASK-10, which completed in a recovery envelope. Separately, envelope 7 ended with `[BLOCKED] Worktree state not verified: worktree_mutated` and refused the 5-execute to 6-finalize transition until the orchestrator ran the final quality sweep.

The epic's own spec for this plan gave deliverable 6 as one deliverable over eight PRs; the outline kept it as one task.

## Why it matters

A task whose unit of work is a list of external objects has no checkpoint inside the task, so a context-budget stop looks like no progress and costs a reclassification and a recovery dispatch.

## Rule

- At outline, a deliverable that iterates over N independent external objects (pull requests, issues, modules) becomes one task per object, or per small group, each with its own checkpoint.
- A spec author (the orchestrator included) names the iteration count in the deliverable so the outline can see it.

## Context

- Component: phase-4-plan task derivation and the phase-5-execute B7 no-progress predicate.
- Source: inbox message plan-12-open-items-sweep-012 of epic api-sheriff-seams, 2026-11-19. The decision-log entries b7c7e9, 83b6b7 and 44ce83 were read at the metadata level only. The candidate also attributed `[ERROR]`/`[BLOCKED]` lines to the phase-5-execute notation; the lane's own correction in the landing message says that grouping was a guess by `signal-scan`, so it is not claimed here.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-19-07-006` (created 2026-11-19, status active); removed there once this message is on main.
