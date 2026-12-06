envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:57Z

component=plan-marshall:manage-status
category=anti-pattern
source=script-failure cluster, notation plan-marshall:manage-status:manage-status (2 argparse rejections)

# manage-status read called with --field

## What happened

`manage-status read --field ...` was rejected twice in 6-finalize (exit 2): `read` declares only `plan-id` and `store`.
`--field` exists on the sibling verbs `metadata` and `update-field`.

## Rule

Read one metadata value with `manage-status metadata --field X` (get form); `read` returns the whole status. Recurred
identically in two separate finalize passes.
