envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:47Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-12-keyboard-shortcuts-014.md` (plan lane `plan-12-keyboard-shortcuts`), filed 2026-12-13T20:33:29Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `improvement`.

title=Pass --step-id on every record-dispatch-boundary call and measure inline steps

## Context

In plan-12-keyboard-shortcuts 26 of 28 dispatch-boundary rows (18 of 19 in 6-finalize, 8 of 8 in 5-execute) carry an empty step_id, including the wait-region unified-triage row. The dispatch audit's firing comparison could pair only 1 of 28 execution_log rows. In addition 16 of 33 execution_log rows (the inline finalize steps pre-push-quality-gate, push, ci-verify, branch-cleanup, and verify:* steps) record total_tokens=unmeasured, and metrics.md had to reconcile 6-finalize by taking the boundary sum (3.50M) over the accumulator (3.04M) without a per-step join.

## Root cause

The orchestrator call sites of record-dispatch-boundary omit --step-id, and inline steps have no usage source, so the two row ledgers cannot be joined and inline spend is invisible to per-step sums.

## Proposed action

Make phase-5-execute and phase-6-finalize forward --step-id on every record-dispatch-boundary call (including the unified-triage boundary), and stamp inline steps with a measured main-context figure (or an explicit inline marker) instead of unmeasured.

## Evidence

- aspect: execution_context_dispatch_audit — firing_comparison keyless_boundary_rows 18/19 (6-finalize), 8/8 (5-execute); paired_firings 1
- aspect: routing_decisions — execution_log_rows_unmeasured 16 of 33
- metrics.md — 6-finalize "(boundary floor)" 3,495,966 vs accumulator 3,041,206; 1-init tokens unknown
