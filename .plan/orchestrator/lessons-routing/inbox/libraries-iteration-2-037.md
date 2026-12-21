envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:27Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-028, created 2026-12-11T14:47:15Z.

component=plan-marshall:phase-3-outline
category=improvement
source=operator report (done-when not reachable by CI, PR 148)

# A done-when must be reachable by the CI that runs for the change type

## What happened

The plan's done-when named a build on Java 21, 25 and 27. CI in this repository skips the Java build for
documentation-only changes, so for this documentation-only plan CI could not meet that criterion.

## Rule

When authoring done-when criteria, derive the CI criteria from what CI actually runs for the change's file types. For
a documentation-only change, do not name the Java build matrix; name the checks that run (for example the required
`build / conclusion` check and review).
