envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:58Z

component=plan-marshall:manage-execution-manifest
category=anti-pattern
source=script-failure cluster, notation plan-marshall:manage-execution-manifest:manage-execution-manifest (1 argparse rejection)

# manage-execution-manifest record-step called without --phase

## What happened

After a delta code review in 6-finalize, `manage-execution-manifest record-step` was rejected (exit 2): the required
flag `--phase` was missing.

## Rule

`record-step` always needs `--phase`; pass `--phase 6-finalize` for a finalize step, including for operator-selected
re-fires outside the normal step loop.
