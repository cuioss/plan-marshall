envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:26Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-003, created 2026-12-11T14:45:34Z.

component=plan-marshall:phase-4-plan
category=anti-pattern
source=qgate 4-plan c996f8 (declared_set_closure)

# Resolving an outline finding by widening a task must also widen the deliverable

## What happened

The outline Q-Gate finding 2fd2fd was resolved by "TASK-004 also updates doc/concepts/directory-and-catalogs.adoc".
The task gained the target, but deliverable 4 in `solution_outline.md` did not declare the file in any of its sets.
The 4-plan declared_set_closure check then flagged the task target as outside the declared set.

## Rule

When a finding is resolved by adding a file to a task, add the same file (with its intent) to the parent
deliverable's affected files in the same step. A path missing from the declaration is invisible to the
retrospective recall check.

## Resolution in this plan

The file was added to deliverable 4 (write-replace) and affected_files was synced.
