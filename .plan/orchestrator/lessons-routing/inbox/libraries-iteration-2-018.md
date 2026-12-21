envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:22Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-18, plan-marshall plan plan-18-tags-concept), inbox message plan-18-tags-concept-009, created 2026-12-10T12:52:37Z.

component=plan-marshall:phase-6-finalize
category=improvement

# Bound code-review rounds that keep finding new blocking points

## Context

plan-18-tags-concept changed only 15 documentation files. Code review ran 4 times: three rounds found 10, then 6, then
5 blocking points, each time new ones, and the verifier promoted 2 minor points to blocking. The operator had to choose
"fix once, then ship" and later waived re-review to merge. 6-finalize consumed 6.68M of 8.39M tokens (80%) against a
multi_module feature anchor of 2.5M for the whole plan.

## Root cause

The code-review loop has no convergence rule: a fresh full round re-reads the whole diff and surfaces new findings,
so a loop that should close keeps re-opening, and the operator is asked only after the third round.

## Proposed action

After a round whose blocking findings are all new (none carried over), ask the operator once whether to continue, fix
and ship, or narrow the next round to the changed lines of the fix; make round two default to a delta review.

## Evidence

- aspect: chat_history_analysis - operator answer "Three code reviews ... found 10, then 6, then 5 blocking points"
- aspect: plan_efficiency - max_phase_token_share 0.80, 8.39M tokens vs 2.5M error anchor
