envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:19:45Z

# Script failure: review_completeness trigger-bot crashed with a traceback

Component: plan-marshall:automatic-review

## What happened

13:02:25Z, plan-marshall 0.1.2253: `review_completeness trigger-bot` for PR #995 exited 1 with an uncaught traceback through `main`. A further `trigger-bot` call at 13:02:47Z exited 0.

The logged stderr is truncated before the exception, so the cause is not known. Arguments of the failing call: `--required-bots coderabbit --optional-bots sourcery --stale-participation-bots coderabbit:inline --finished-review-bots coderabbit:review_body` with reviewed commit 33ce3d9f and head 66a5bb05.

## Suggested change

Keep the last lines of a traceback, not the first, when truncating logged stderr.

Source: TokenSheriff epic client-framework-aspects, plan pending-authorization-store (PR cuioss/TokenSheriff#995, merge cc2274c9), message pending-authorization-store-014.md.
