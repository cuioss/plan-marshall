envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:27Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-027, created 2026-12-11T14:47:14Z.

component=plan-marshall:phase-6-finalize
category=bug
source=operator report (pre-merge gate refused on a stale simplify stamp, PR 148)

# The pre-merge gate refused over finalize-step-simplify's stamp from an older HEAD

## What happened

After the late fix and the waiver, the pre-merge gate also refused because finalize-step-simplify carried a stamp
from an earlier HEAD. The step had to be re-run before merging.

## Rule / fix direction

When a late fix moves HEAD, finalize should name every step whose stamp the move invalidates in one report (here
code-review, functional-review and simplify), so the operator resolves them together instead of meeting each refusal
in turn at the gate.
