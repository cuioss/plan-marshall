envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:15Z
revision=2
amended=2026-12-02T16:18:06Z

# Candidate lesson (bug): dispatch boundaries are recorded without `--step-id`, and finalize dispatches record none or are unpaired

Component: `plan-marshall:phase-6-finalize` (and `plan-marshall:plan-marshall` dispatch sites, `plan-marshall:manage-metrics record-dispatch-boundary`).
Source: libraries-initial-implementation, plan-26-git-timestamp-hardening-015 and plan-28-identity-seams-017 (plan-retrospective aspects; confidence high).

## What happened

- plan-26: 36 dispatch-boundary rows (4-plan 1, 5-execute 13, 6-finalize 22), every one keyless: no `--step-id` was passed to `manage-metrics record-dispatch-boundary`. The dispatch audit's `firing_comparison` paired 0 boundary rows with the 38 `execution_log[]` rows, and reports one `missing_dispatch_emission` (6 finalize steps with token attribution, 5 distinct `(role, workflow)` `[DISPATCH]` lines for the finalize dispatcher). Channel confidence `low` (ratio 0.147).
- plan-28: about ten finalize steps ran as dispatches (simplify twice, ci-verify triage, automatic-review twice, finalize-feedback with a loop-back, lessons-capture, the retrospective), but no `work/metrics-dispatch-boundaries-6-finalize.toon` was written. The 6-finalize row of `metrics.md` reads `unknown` tokens and the dispatch audit reports the finalize firing comparison `not_evaluated`.

## Root cause and proposed action

The call sites of `record-dispatch-boundary` (phase dispatch and the finalize step dispatcher) omit `--step-id`, which the verb documents as "forward on EVERY call", and the finalize dispatcher sometimes records no boundary at all and misses a `[DISPATCH]` emission (also on a re-fire after a loop-back). Pass `--step-id {step_id}` (the key `record-step` writes) at every call site, record one boundary row per dispatched finalize step, and emit the `[DISPATCH]` line for every finalize dispatch. A plugin-doctor or contract test that fails on a `record-dispatch-boundary` invocation without `--step-id` in a workflow document would keep it from regressing.

## Recurrence (plan-15-directory-catalogs-persons-009)

The 6-finalize phase of plan-15-directory-catalogs-persons recorded 36 dispatch-boundary rows but only 11 finalize-scoped `[DISPATCH]` work-log lines; the dispatch audit rates the channel's confidence low (ratio 0.22) and every one of the 52 finalize execution rows came out unpaired (`firing_comparison` paired_firings 0). Re-fires from 08:21Z on logged an `Executing step ... (re-fire ...)` line and no `[DISPATCH]` line. Lines the orchestrator wrote by hand used non-canonical component names (`plan-marshall:execute-context.phase-5-execute` instead of `execution-context`, and `plan-marshall:execution-context.phase-5-execute-envelope-6`), and execute envelope 6 was dispatched with `role=default` (decision log 4f0522), not `phase-5-execute`. Proposed action, in addition to the above: every finalize dispatch, re-fires included, goes through the one seam that writes the `[DISPATCH]` line and resolves the role, so no dispatch depends on a hand-written line, and an execute re-entry from finalize resolves `role=phase-5-execute`. Evidence: fragment execution-context-dispatch-audit (dispatch_line_count 11, boundary rows 36, by_role default 1); work.log 479, 544, 592.

## Recurrence (plan-16-directory-login-lifecycle-010)

In plan-16-directory-login-lifecycle the finalize dispatcher wrote 9 `[DISPATCH]` lines against 59 step completions (ratio 0.153); six of 13 terminal steps (architecture-refresh, automatic-review, branch-cleanup, ci-verify, pre-push-quality-gate, push) have no token or dispatch evidence, and none of the 24 finalize boundary rows carries a step key, so 70 execution rows stay unpaired and the dispatch audit grades its own confidence low. Same cause: only some finalize step firings go through the emitting seam and boundary rows are written without the `step_id` the firing comparison keys on.
