envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4
epic=lessons-routing
kind=candidate-lesson
created=2026-11-29T08:38:07Z

component=plan-marshall:plan-marshall
category=improvement

# Forward --step-id and context-load totals on every dispatch-boundary row

## Context

In plan-v2-193 all 24 `manage-metrics record-dispatch-boundary` rows (4-plan 1, 5-execute 8, 6-finalize 15) were written without `--step-id` and without the four context-load flags (`--input-tokens`, `--output-tokens`, `--cache-read-input-tokens`, `--cache-creation-input-tokens`). The retrospective's firing comparison therefore paired 0 of 36 finalize execution-log rows on the shared key, and `context_position_cost` reported every phase as unmeasured.

## Root cause

The orchestrator's dispatch-boundary call sites do not pass the dispatch's step key or the per-dispatch usage split, although the recorder accepts both. The reconciliation falls back to time windows, and the context-load view stays empty.

## Proposed action

At every orchestrator call site of `record-dispatch-boundary`, pass `--step-id` with the same key `record-step` writes for that dispatch, and pass the four context-load totals whenever the runtime reports them. Add a check (for example in the dispatch audit) that reports the share of keyless rows so a regression is visible.

## Evidence

- aspect: execution_context_dispatch_audit - firing_comparison keyless_boundary_rows 1/8/15, paired_firings 0 in every phase
- aspect: logging_gap_analysis - 24 of 24 rows unmeasured on the context-load columns; channel completeness confidence low (8 finalize dispatch lines vs 31 completions)
