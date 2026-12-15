envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:28Z

component=plan-marshall:manage-metrics
category=improvement

# The add-only finalize usage accumulator cannot take back an estimate entered before the measured usage report

The add-only 6-finalize usage accumulator cannot take back a figure, so an estimate added before the dispatched agent's usage report is read leaves a permanent error in the phase totals.

## What happened

Twice in the finalize of plan plan-12-open-items-sweep (PR #925) the orchestrator added estimated usage figures to the 6-finalize accumulator before the dispatched agent's usage report had been read:

- Second sonar-roundtrip agent: estimated 60,000 tokens, 12 tool uses, 60,000 ms; measured 87,880, 22 and 55,874. Tokens and tool uses were topped up; the duration stays 4,126 ms too high.
- Third unified-triage agent: estimated 190,000, 30 and 100,000 ms "from a call made in error"; measured 292,253, 17 and 32,092. Tokens were topped up (+102,253); tool uses stay 13 too high and the duration 67,908 ms too high.

The dispatch-boundary rows carry the measured figures in both cases. In phase 5 the first envelope's boundary row was recorded from interim usage (251,481 tokens) while the final usage was 362,100; no second row was written, to avoid double counting. The accumulator has no subtract or replace path.

## Why it matters

The plan's reported tool-use and duration totals are slightly high and the phase-5 envelope figure is low, by amounts nobody can reconstruct from the accumulator alone.

## Rule

- A figure enters the accumulator only after the usage report of the dispatched agent has been read; until then the orchestrator holds the figure in its own notes.
- The accumulator gains a `replace` or `correct` verb that records a signed correction with the reason, so a wrong figure can be taken back without double counting.

## Recurrence

- Plan plan-13-final-finalize (PR #931): the second plan to add a placeholder. The landing's residue (inbox -023, the lane's account) says a placeholder usage (90000 tokens, 20 tool uses, 100000 ms) was accumulated for one Sonar re-read dispatch before its real usage (69506 tokens, 19 tool uses, 52033 ms) arrived, and the additive accumulator could not take it back. The plan's `metrics.md` total (19,949,441 tokens) equals the landing's `total_tokens`; the orchestrator did not re-derive the placeholder's share. Source: inbox message plan-13-final-finalize-023 of epic api-sheriff-seams, 2026-11-19.

## Context

- Component: `plan-marshall:manage-metrics` (the add-only accumulator) and the orchestrator's finalize bookkeeping.
- Source: inbox message plan-12-open-items-sweep-019 of epic api-sheriff-seams, 2026-11-19. The orchestrator confirmed that the plan's reported total (41,296,404 tokens, 16h10m) matches the landing facts; the individual corrections in the decision log (55171f, 8e0489) were not re-read.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-19-07-009` (created 2026-11-19, status active); removed there once this message is on main.
