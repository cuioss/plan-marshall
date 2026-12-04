envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-04T10:26:40Z

# Candidate lesson (improvement): the bot flags of `review_completeness` take different token shapes and get swapped

Component: `plan-marshall:automatic-review`.
Source: libraries-initial-implementation, plan-30-docs-restructure-078.

## What happened

At the pre-merge barrier `--participated-bots` was given the bare `coderabbit` (it needs `bot_kind:evidence_kind`) and the retry gave `--finished-review-bots` the pair form (it needs bare tokens); the third call passed.

## Candidate rule

Show both flags with literal examples in the workflow block, or accept either form where it is unambiguous.
