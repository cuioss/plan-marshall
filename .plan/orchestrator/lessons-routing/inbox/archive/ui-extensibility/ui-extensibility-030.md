envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-05-declared-catalogs-018.md` (plan lane `plan-05-declared-catalogs`), filed 2026-12-15T07:06:53Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:plan-marshall`, category `bug`.

Same subject as `plan-14-samm-model-in-german-017` (record-dispatch-boundary without `--step-id`), routed in the same batch.

component=plan-marshall:plan-marshall
category=bug
confidence=high
source=plan-retrospective (logging-gap-analysis, execution-context-dispatch-audit, log-analysis)

# Pass --step-id and the agent usage to record-dispatch-boundary on every dispatch

## Context

All 17 dispatch-boundary rows of plan-05 (4-plan 1, 5-execute 7, 6-finalize 9) are keyless and carry no context-load columns. Three rows record 0 tokens and 0 tool uses for dispatches that did run: two 5-execute `budget_yield` rows and the last 6-finalize `step_complete` row. 21 of the 26 execution_log rows record `total_tokens=unmeasured`, and 1-init has no token figure.

## Root cause

The orchestrator calls `manage-metrics record-dispatch-boundary` without `--step-id`, and in some cases without the `<usage>` figures of the returning dispatch. The `firing_comparison` join therefore pairs 0 of 7 execute rows and 0 of 19 finalize rows, and the per-phase token totals are floors.

## Proposed action

Forward the dispatch's step key and its usage figures on every `record-dispatch-boundary` call. Also make `record-step` receive the same usage, so the two ledgers can be reconciled on the key.

## Evidence

- aspect: execution_context_dispatch_audit: firing_comparison 5-execute keyless_boundary_rows 7, paired_firings 0; 6-finalize keyless 9, paired 0
- aspect: log_analysis: context_position_cost measured_rows 0 of 17; zero-token budget_yield rows at 00:00:07Z and 00:19:33Z
- aspect: routing_decisions: execution_log_rows_measured 5 of 26
