envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T17:35:50Z

# review_completeness check rejects a pair-shaped token on the bare-name flags

Component: plan-marshall:automatic-review

## What happened

`review_completeness check --finished-review-bots "coderabbit:review_body"` failed with `malformed_bot_flag`: that flag takes bare bot names, while `--participated-bots` and `--stale-participation-bots` take `bot:evidence` pairs. The producer's `finished_review_bots` rows carry an evidence kind, so forwarding a row verbatim looks right and is wrong. The same failure marker reached the plan's script-failure signal count (7 clusters), although every one was a recoverable call-shape mistake.

## Suggested change

- Accept a pair token on the bare-name flags by dropping the evidence part, or print the corrected call in the error.
- Until then, strip the evidence kind for the bare-name flags and keep it for the pair flags; the `review_completeness` docstring has the partition.

Source: TokenSheriff epic client-framework-aspects, plan session-module-core (PR cuioss/TokenSheriff#998), message session-module-core-004.md.
