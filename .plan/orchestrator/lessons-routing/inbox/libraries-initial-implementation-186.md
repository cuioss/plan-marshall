envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:58Z

component=plan-marshall:phase-6-finalize
category=anti-pattern
source=script-failure cluster, notation plan-marshall:phase-6-finalize:review_support (1 argparse rejection)

# review_support validate called with --findings-file instead of --verdict-file

## What happened

During a code-review dispatch, `review_support validate --findings-file ...` was rejected (exit 2). `validate` declares
`kind, plan-id, verdict-file, verifier-file`; the parser itself suggested `--verdict-file`.

## Rule

The review verdict file is passed as `--verdict-file` (plus `--verifier-file` for the verifier pass); there is no
`--findings-file`.
