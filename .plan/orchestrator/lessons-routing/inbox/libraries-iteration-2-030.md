envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:25Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-001, created 2026-12-11T14:45:29Z.

component=plan-marshall:phase-3-outline
category=improvement
source=qgate 3-outline 2fd2fd (scope_criterion_validator, under_coverage)

# Replacing a placeholder reference must sweep every document that carries it

## What happened

Deliverable 4 replaced the placeholder "the inbox of PLAN-10 (design)" with a link to the new messaging concept in
`doc/concepts/data-protection.adoc` only. `doc/concepts/directory-and-catalogs.adoc` carried the same placeholder
twice (a layout line and an open question). The outline listed that file as read-only in deliverable 2.

## Rule

When a deliverable retires a placeholder or forward reference, search the whole documentation tree for that
placeholder text and put every hit in the deliverable's affected files, or record the exclusion with its reason.

## Resolution in this plan

TASK-004 was extended to update the second file (see also the 4-plan finding c996f8 this caused).
