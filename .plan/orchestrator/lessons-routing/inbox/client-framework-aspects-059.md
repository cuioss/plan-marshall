envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:28Z

component=plan-marshall:phase-6-finalize
category=improvement

# The finalize functional review runs before the PR exists, so a success criterion that needs a read at the PR head is always unevidenced there and is accepted by the operator each time

The finalize functional review runs before the PR exists, so a success criterion that needs a read at the PR head is always unevidenced there and is accepted by the operator each time.

## What happened

In plan plan-13-final-finalize (PR #931), the functional review raised `unevidenced_criterion` for D6.C5, "the Sonar open-issue read at the PR head is 0" (finding 063716). The criterion cannot be evidenced before a PR exists, and the landing's `steps` order runs `functional-review` before `create-pr`. The operator accepted the finding at the review gate. The read was owed to `sonar-roundtrip`, which runs after `create-pr`: the work log records it at PR 931 head `a9f97d16` as 4 open issues (`java:S125`), 0 hotspots, quality gate OK (`work.log:475`). The plan fixed them in `17ae6487`, and the PR body states 0 issues and 0 hotspots at `95f0e11a`. A functional-review advisory carries the same point (D6.R1, "Sonar read open until the PR exists", decision log 275250).

## Why it matters

A criterion that cannot be graded at the step that grades it produces a finding on every run, so the finding stops meaning anything and the operator's acceptance becomes routine. The epic's spec Done-when for PLAN-12 and PLAN-13 carried the same clause, so the orchestrator's own specs created the finding.

## Rule

- A criterion that needs PR state (a Sonar read at the head, CI results, review-gate numbers) is declared as owed to the finalize step that can read it (`sonar-roundtrip`, `ci-verify`, `automatic-review`), and the functional review grades it as owed, not as unevidenced.
- A spec's Done-when states such a clause as owed after `create-pr`, not as a deliverable criterion the review grades before it.

## Context

- Component: `plan-marshall:phase-6-finalize` (functional-review, the criteria snapshot) and the orchestrator's spec authoring.
- Source: inbox message plan-13-final-finalize-007 of epic api-sheriff-seams, 2026-11-19. The orchestrator re-read the work-log line `:475`, the decision-log advisory 275250 (the plan's archived `logs/decision.log`) and the `steps` order of the landing message. Whether the criteria snapshot has a field for "owed" was not read.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-19-21-002` (created 2026-11-19, status active); removed there once this message is on main.
