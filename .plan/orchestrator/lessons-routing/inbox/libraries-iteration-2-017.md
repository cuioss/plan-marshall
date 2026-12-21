envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:22Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-18, plan-marshall plan plan-18-tags-concept), inbox message plan-18-tags-concept-008, created 2026-12-10T12:52:35Z.

component=plan-marshall:phase-6-finalize
category=improvement

# Offer criteria-authorize when an operator decision overtakes a frozen criterion

## Context

plan-18-tags-concept froze criterion D5.C4 "The five open questions are listed". On 2026-12-09 the operator settled one
of the five (tags on catalog entries), so only four could be listed. Four functional-review rounds then argued over it:
authors graded it met by judgement, one verifier refused (`grading_supported: false`), another graded it not_met, and
the run ended with an operator close and a waiver instead of a corrected criterion.

## Root cause

Nothing connects an operator decision that changes a deliverable's subject to the frozen criteria of that deliverable,
so the stale criterion survives until a reviewer trips over it, every round.

## Proposed action

When an operator answer is recorded against a deliverable whose frozen criteria it contradicts, prompt for
`criteria-authorize` at that point; and have functional review raise a stale-criterion question once instead of
grading it by judgement each round.

## Evidence

- aspect: chat_history_analysis - D5.C4 disputed in 4 rounds; operator close and merge waiver
- aspect: request_result_alignment - gap on D5 criterion C4, no criteria-authorize record
