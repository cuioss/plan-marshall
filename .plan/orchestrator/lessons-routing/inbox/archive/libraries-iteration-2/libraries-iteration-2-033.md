envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:26Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-08, plan-marshall plan plan-08-messaging-concept), inbox message plan-08-messaging-concept-024, created 2026-12-11T14:47:10Z.

component=plan-marshall:automatic-review
category=bug
source=script-failure cluster plan-marshall:automatic-review:review_completeness (1 script_failure marker)

# review_completeness rejects coderabbit:review_body given in bare form

## What happened

During automatic review of PR 148 the `review_completeness` check exited non-zero: it rejected `coderabbit:review_body`
passed as a bare-form flag value. This was the only failing script notation in the run (signal-scan:
script_failure 1, no FAILED lines, no no-progress reclassification).

## Rule / fix direction

Either the check should accept the bare `bot:kind` form a caller naturally writes, or the canonical invocation of
`review_completeness` should state the accepted form so callers do not guess. The CodeRabbit review_body kind is a
routine input (each CodeRabbit review posts one), so this path will recur.
