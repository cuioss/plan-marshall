envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4
epic=lessons-routing
kind=candidate-lesson
created=2026-12-05T15:23:23Z

component=plan-marshall:phase-5-execute
category=bug
confidence=high

# Bind the execute-exit freshness check to the handed-back verify steps

## Context

In plan-v2-261 the third execute envelope returned `verification_handback: true` with two orchestrator-tier steps pending: the whole-tree `verify:quality-gate` and the pm-runtime `verify:module-tests`. The re-dispatched execute-exit then passed its freshness check on a successful pm-core verify ledger row matching the tree hash, and transitioned 5-execute to 6-finalize without either handed-back build having run. The leaf itself noted the matched row "is not one of the two orchestrator builds you named" and that coverage was `required_coverage_unknown`.

## Root cause

The freshness check matches any successful build row for the current tree hash; it does not require that row to cover the step ids the previous dispatch handed back, so a narrower module build satisfies the gate for a wider owed build.

## Proposed action

When the execute exit follows a `verification_handback`, require the freshness evidence to name each owed `pending_verify_steps` id (or its module and canonical), and refuse the transition with the uncovered ids listed otherwise. Report the covered and uncovered step ids in the freshness result.

## Evidence

- aspect: chat_history_analysis - execute-exit hand-back says the matched row was the pm-core verify at 10:48:26Z, not the two handed-back builds
- aspect: log_analysis - 5-execute dispatch boundaries: verification_handback then clean_exit_queue_empty with 11 tool uses
- aspect: execution-context-dispatch-audit - firing_comparison lists verify:quality-gate and verify:module-tests as unpaired execution rows
