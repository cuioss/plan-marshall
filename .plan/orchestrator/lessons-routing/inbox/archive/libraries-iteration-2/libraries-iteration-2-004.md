envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:28:59Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-02-core-leftovers, PR 137), inbox message plan-02-core-leftovers-009.

component=plan-marshall:automatic-review
category=anti-pattern
source=script-failure cluster plan-marshall:automatic-review:review_completeness (work log 2e4daf at 19:35:19Z during branch-cleanup; exit 1, error malformed_bot_flag)

# Pair-shaped token `coderabbit:review_body` passed to the bare-form `--finished-review-bots` flag

## Observation

At the merge gate (branch-cleanup), `review_completeness` was called with `--finished-review-bots` carrying the
token `coderabbit:review_body`. That flag expects bare `bot_kind` tokens; a `bot_kind:value` pair belongs on one of
the pair-form flags. The script refused with `malformed_bot_flag` (exit 1) instead of silently matching no bot. The
branch-cleanup step returned loop_back and passed on its next run, which merged PR #137.

## Rule

`--finished-review-bots` takes bare bot kinds (for example `coderabbit`, `sourcery`); `bot_kind:value` pairs go only
on the pair-form flags. Check the branch-cleanup / merge-gate workflow text for the place that composes this
argument from finding records (whose `kind` is `review_body`), since that is where the pair shape leaked in.
