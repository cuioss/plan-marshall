envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:43Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-17 (plan plan-17-administration-views), candidate message 009.

Addendum: Same term in the routed messages `ui-extensibility-068`, `libraries-iteration-2-039` (text search only, not compared).

## Candidate lesson: Record every envelope dispatch boundary with its usage, true cause and step key

- component: plan-marshall:plan-marshall
- category: bug
- confidence: high
- source: plan-retrospective of plan-17-administration-views

## Context

The 5-execute dispatch-boundary ledger of this plan holds 6 rows for at least 7 envelope returns. Both `budget_yield` rows carry `total_tokens=0, tool_uses=0, duration_ms=0`, although each envelope ran tasks (envelope 1 TASK-2/3, envelope 2 TASK-8). The TASK-1 return carried `yield_reason: budget_yield` plus `verification_handback: true`, but its row is stamped `voluntary_checkpoint`. The envelope-2 dispatch that the harness ended on an API weekly rate limit (HTTP 429) left no `harness_cancellation` row. All 15 boundary rows across 4-plan, 5-execute and 6-finalize are keyless (no `--step-id`) and have every context-load column `unmeasured`, so `firing_comparison` paired 0 of 73 execution-log rows.

## Root cause

The orchestrator's after-return recording in the execution workflow does not forward the return's `<usage>` figures on the budget_yield path, picks the cause from a single flag instead of the documented classification order, has no recording step for a dispatch that ends with a harness failure notification instead of a hand-back, and never passes `--step-id`.

## Proposed action

In `plan-marshall/workflow/execution.md` § "After execution-context returns": forward the task-notification usage on every return including budget_yield; classify a return carrying both `budget_yield` and `verification_handback` by the documented table (not as voluntary_checkpoint); add a branch that records `harness_cancellation` when the notification reports `failed` (rate limit, API error) before re-dispatching; and pass `--step-id` on every `record-dispatch-boundary` call.

## Evidence

- aspect: log-analysis — 5-execute rows: 1 voluntary_checkpoint (229746 tokens), 2 budget_yield (0 tokens each), 2 verification_handback, 1 clean_exit_queue_empty
- aspect: execution-context-dispatch-audit — keyless_boundary_rows 1/6/8, paired_firings 0 in every phase
- aspect: chat-history-analysis — task-notification "Agent terminated early due to an API error: You've hit your weekly limit (rate_limit, HTTP 429)" for envelope 2; TASK-1 hand-back with yield_reason budget_yield
- metrics.md — 5-execute Worked and Tool Uses render `-`; dispatch-boundary total 679,799 is a floor
