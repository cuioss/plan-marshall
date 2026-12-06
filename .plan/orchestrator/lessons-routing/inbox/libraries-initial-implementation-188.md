envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:59Z

component=plan-marshall:phase-6-finalize
category=improvement
source=plan-retrospective (plan-efficiency, chat-history-analysis, status loop_back_budgets)

# Enforce a plan's own review-round stop rule in the finalize loop-back machinery

## Context

The outline of plan-34-module-docs stated: when review rounds on one artifact still find new cases after the second
round, the plan stops and puts ship, cut or redesign to the owner. In finalize, functional-review fired 14 times and
code-review 13 times (3 of 3 budgeted rounds plus 3 operator-granted extra rounds, then a delta and a closing round).
The operator question was first asked after functional-review round 4; code review never asked it until its budget
was spent. 6-finalize consumed at least 5.32M of 8.19M recorded tokens (65%), against a multi_module + feature error
anchor of 2.5M for the whole plan.

## Root cause

The loop-back budget is a fixed per-step ceiling; a stop rule written in the outline's Approach is prose the finalize
dispatcher never reads, so it applied only when a person remembered it.

## Proposed action

Let the outline declare a review-round cap per step (for example a structured `review_round_cap` in Solution
Metadata) that the finalize loop-back accounting reads; when a step reaches it with new findings, return a
prompt-required envelope offering ship, cut or redesign instead of admitting another round.

## Evidence

- plan-efficiency: max_phase_token_share=0.65, dominant phase 6-finalize=5323461, total 8193886 (floor)
- status.json: functional-review firing_count 14, code-review firing_count 13, code-review grants 3
- chat-history-analysis: operator decision after functional-review round 4 "Correct the false sentence, ship"
