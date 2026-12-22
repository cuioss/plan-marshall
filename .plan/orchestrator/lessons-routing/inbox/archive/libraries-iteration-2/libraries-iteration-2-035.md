envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:26Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-026, created 2026-12-11T14:47:12Z.

component=plan-marshall:phase-6-finalize
category=bug
source=operator report (loop-back close refused after waived review, PR 148)

# A waived further review leaves no clean way to close the loop-back on the new HEAD

## What happened

After the operator waived a further review, `loop-back close` refused the new HEAD with `close_head_not_validated`,
because no review had validated that HEAD. To pass the merge gate, code-review and functional-review had to be
recorded `skipped` (functional-review with `--force`).

## Rule / fix direction

An operator waiver of further review should be a recorded, first-class input that lets `loop-back close` accept the
new HEAD (with the waiver as its evidence), rather than forcing the review steps to `skipped` with `--force`, which
records the waiver as if the reviews never ran.
