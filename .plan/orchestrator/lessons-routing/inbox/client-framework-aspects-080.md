envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:19:45Z

# Script failure: invented flag on review_support validate

Component: plan-marshall:phase-6-finalize

## What happened

11:46:22Z: `review_support validate --findings-file` was rejected (exit 2). The declared flag is `--verdict-file`.

Source: TokenSheriff epic client-framework-aspects, plan pending-authorization-store (PR cuioss/TokenSheriff#995, merge cc2274c9), message pending-authorization-store-013.md.
