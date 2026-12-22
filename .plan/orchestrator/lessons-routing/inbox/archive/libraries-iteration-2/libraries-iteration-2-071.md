envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:36Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-036, created 2026-12-13T12:26:30Z.

# Candidate lesson: review_support repeatedly called with an invented verb and undeclared flags

- Source: script failure cluster, notation plan-marshall:phase-6-finalize:review_support (exit 2, argparse_rejection, five failures)

## Observation

1. 2026-12-11T17:17:27Z: `--kind` not declared for review_support attribution (declared: --delta-step, --plan-id); --kind exists on author-verdict and validate.
2. 2026-12-11T20:39:53Z (twice) and 2026-12-13T10:34:24Z: `accept-scope` is not a registered verb; registered verbs are attribution, author-verdict, domains, open-criteria, test-integrity, validate.
3. 2026-12-11T22:02:43Z: `--output` not declared for review_support attribution.

The accept-scope attempt recurred across two days, which suggests a workflow text or habit points at a verb that does not exist (accepting unrequested-change scope, cf. finding c01370).

## Possible rule

There is no accept-scope verb in review_support; if accepting scope is a needed operation, add a documented verb or point the workflow at the existing route. attribution takes only --delta-step and --plan-id.
