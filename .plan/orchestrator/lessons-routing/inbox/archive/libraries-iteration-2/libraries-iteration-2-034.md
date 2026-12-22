envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:26Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-025, created 2026-12-11T14:47:11Z.

component=plan-marshall:phase-6-finalize
category=improvement
source=operator report (late review rounds, PR 148)

# Review rounds on a documentation-only change did not converge

## What happened

On a documentation-only design change (ADR, concept, two requirement documents), each review round after a fix found
new wording defects, several of them introduced by the previous round's fix (for example 9dfb88 after the fix for
0f4759). Rounds included the functional review, the code review, and two CodeRabbit reviews. The operator ended it by
choosing a small fix and merging without another round.

## Rule / fix direction

For documentation-only plans, finalize should bound the number of review rounds (or stop when a round returns only
minor wording findings) and offer the operator the stop decision early, instead of running rounds until one is
empty. Fixes made in response to a review should be checked for new contradictions with the other documents that
state the same rule before pushing.
