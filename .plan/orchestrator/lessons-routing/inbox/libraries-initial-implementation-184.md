envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:57Z

component=plan-marshall:phase-6-finalize
category=anti-pattern
source=script-failure cluster, notation plan-marshall:phase-6-finalize:ci_complete_precondition (1 argparse rejection)

# ci_complete_precondition resolve called without its required flags

## What happened

In the third ci-verify pass, `ci_complete_precondition resolve` was rejected (exit 2): required flags `--pr-number` and
`--worktree-path` were missing.

## Rule

`resolve` always needs `--pr-number` and `--worktree-path`, including after the PR already exists from an earlier pass;
carry both from the plan metadata on a re-fire.
