envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-14-samm-model-in-german-017.md` (plan lane `plan-14-samm-model-in-german`), filed 2026-12-14T14:40:24Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:plan-marshall`, category `improvement`.

component=plan-marshall:plan-marshall
category=improvement
source_signal=plan_retrospective
source_record=21 of 22 dispatch-boundary rows keyless; 22 of 23 execution_log rows unpaired (plan-14-samm-model-in-german)

# Forward --step-id on every record-dispatch-boundary call

## Context

In plan-14-samm-model-in-german, 21 of the 22 `record-dispatch-boundary` rows (1 in 4-plan, 12 in 5-execute, 8 of 9 in 6-finalize) carry no `step_id`. The retrospective's firing comparison could pair only 1 of 23 `execution_log` rows with a boundary row and fell back to timestamps for the rest. All 22 rows also leave the four context-load columns unmeasured, so the context-position cost could not be computed.

## Root cause

The orchestrator's phase-5 and phase-6 dispatch paths call `record-dispatch-boundary` without `--step-id` (and without the context-load flags), although manage-metrics documents both and the reconciliation joins on the key first.

## Proposed action

Pass `--step-id` (the `record-step` key: task id for execute envelopes, finalize step id for finalize dispatches) on every `record-dispatch-boundary` call in the plan-marshall execution and finalize workflows, and pass the context-load flags whenever the return carries them.

## Evidence

- aspect: execution-context-dispatch-audit — firing_comparison keyless_boundary_rows 1 / 12 / 8, unpaired_execution 22 in 6-finalize
- aspect: log-analysis — context_position_cost measured_rows 0 of 22
- aspect: logging-gap-analysis — DISPATCH_TERMINATION_CAUSE keyless warning
