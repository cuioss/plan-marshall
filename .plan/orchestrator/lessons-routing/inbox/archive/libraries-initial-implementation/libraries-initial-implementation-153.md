envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:09:17Z
revision=1
amended=2026-12-01T09:41:57Z

# Candidate lesson (improvement): pass --step-id to record-dispatch-boundary so boundary rows join the execution log

Component: `plan-marshall:plan-marshall`.
Source: libraries-initial-implementation, plan-29-forms-hardening-2-016 (plan retrospective, confidence high; aspects execution-context-dispatch-audit and logging-gap-analysis).

## What happened

All 21 dispatch-boundary rows of the plan (4-plan 1, 5-execute 7, 6-finalize 13) were recorded without a step key and without the four context-load columns. The retrospective's firing comparison paired 0 boundary rows with the 36 execution-log rows (`keyless_boundary_rows` equals `boundary_rows` in every phase: 6-finalize keyless 13 of 13 with 30 execution rows unpaired, 5-execute 7 of 7 with 6 unpaired), and `context_position_cost` reported all 21 rows as unmeasured (total_rows 21, measured_rows 0).

## Root cause

The orchestrator call sites of `manage-metrics record-dispatch-boundary` omit `--step-id` and the `--input-tokens`, `--output-tokens` and cache flags, so the ledgers fall back to a timestamp window that did not pair a single row.

## Candidate rule

Forward the dispatched step key (the `record-step` step_id, for example `code-review` or the execute envelope id) as `--step-id` on every `record-dispatch-boundary` call in the plan-marshall orchestrator workflows, and forward the context-load figures when the runtime exposes them.

## Recurrence (plan-24-git-core-hardening-025)

The same gap in a second plan: all 9 dispatch-boundary rows (4-plan 1, 5-execute 5, 6-finalize 3) were keyless and left the four context-load columns `unmeasured`; `firing_comparison` paired 0 of 18 execution-log rows, finalize recorded 3 boundary rows against 30 `[DISPATCH]` lines, and 10 of 13 terminal finalize steps have no token evidence (channel confidence low, ratio 0.182). The two measures of 5-execute differ fivefold (phase `total_tokens` 406,855 against a boundary sum of 2,143,973). Additions to the candidate rule: call the recorder after every finalize step dispatch, not only after review-shaped ones, and add a retrospective check that flags a plan whose boundary rows are all keyless, so the regression is visible.
