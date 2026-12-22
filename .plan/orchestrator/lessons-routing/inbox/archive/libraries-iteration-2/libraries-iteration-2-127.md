envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:07Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-07, plan-marshall plan plan-07-directory-contacts), inbox message plan-07-directory-contacts-010, created 2026-12-21T13:47:51Z.

# Candidate lesson (retrospective 2/3): dispatch-boundary rows cannot be joined to the execution log

## What happened

The two per-dispatch records of this plan do not share a usable key, so the retrospective could not tell which dispatch belongs to which step.

- In 5-execute all 16 dispatch-boundary rows were written without `--step-id` (keyless), so the firing comparison paired 0 of 16 rows with the 16 `execution_log` rows (`verify:module-tests`, `verify:quality-gate`).
- In 6-finalize the boundary rows that do carry a key use a prefixed form (`default:code-review`, `default:functional-review`, `plan-marshall:automatic-review`), while `record-step` writes the bare step id (`code-review`, `functional-review`, `automatic-review`). Only 8 of 48 boundary rows paired; 22 prefixed rows and 58 execution rows stayed unpaired, and 18 boundary rows were keyless.
- Six finalize boundary rows record `total_tokens 0` and `tool_uses 0`; three of them carry a non-zero duration (up to 1,796,000 ms), so a long dispatch was recorded as free.

Because the 6-finalize token figure is the larger of the competing measures (the boundary total, 14.5M, won over 6.4M), unpaired and zero rows feed straight into the plan's headline cost.

## Evidence

Plan plan-07-directory-contacts: `work/metrics-dispatch-boundaries-5-execute.toon`, `work/metrics-dispatch-boundaries-6-finalize.toon`; the execution-context-dispatch-audit fragment, `firing_comparison` (5-execute: keyless_boundary_rows 16, paired_firings 0; 6-finalize: paired_firings 8, unpaired_boundary 22, unpaired_execution 58, keyless_boundary_rows 18).

## What to do differently

Tooling (phase-6-finalize and phase-5-execute dispatchers, manage-metrics record-dispatch-boundary): pass `--step-id` on every boundary call, in the same bare form `record-step` uses (strip the `default:` / bundle prefix, or normalise both sides in the join). When a dispatch return carries no usage figure, record the token columns as unmeasured instead of `0`.
