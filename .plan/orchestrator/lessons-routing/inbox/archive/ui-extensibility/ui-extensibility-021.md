envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-14-samm-model-in-german-013.md` (plan lane `plan-14-samm-model-in-german`), filed 2026-12-14T14:36:21Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `anti-pattern`.

component=plan-marshall:phase-6-finalize
category=anti-pattern
source_signal=script_failure_cluster
source_record=script failure: plan-marshall:manage-status pre-commit-verify-freshness (argparse rejection, invented verb)

# The finalize dispatcher invented a manage-status verb

## Context

During finalize of plan-14-samm-model-in-german, the main-context dispatcher called `manage-status pre-commit-verify-freshness`. `manage-status` has no such subcommand, so the call failed with an argparse rejection before reaching the script body.

## What happened

The dispatcher reported the failure as its own invented verb and corrected the call in the same run; no plan state was damaged. It still counts as one script-failure cluster.

## Proposed rule

This is a recurrence of the "verb-paraphrase" signature in `persona-plan-marshall-agent` § Never invent script subcommands. Before calling a manage-* verb named only in prose, quote it from the script's canonical-invocations block or its `--help`. Classify against the existing corpus before filing; likely a merge into an existing lesson rather than a new one.
