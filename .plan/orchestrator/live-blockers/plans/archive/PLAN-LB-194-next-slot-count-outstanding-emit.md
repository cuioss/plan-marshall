# PLAN-LB-194: `next` counts free slots from the plans actually in flight

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for hand-off.
> Source: inbox finding `pm-mcp-core-m2-m4-v2-002` (ask 4), verified against HEAD.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

With `auto_emit=false` the ledger knows only what the operator has confirmed, so a plan that was emitted and started still reads `staged` and `next` over-counts free slots; the same step counts `R` from `launched` rows alone, which leaves a `running` row out of the count. Make `next` count in-flight plans from both live in-flight statuses and ask the operator for the running set before counting whenever an emit may be outstanding.

## Deliverables

1. `workflow/orchestrate.md` Step 4 counts `R` over the `launched` and `running` rows together, and the report names both figures.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
2. Under `auto_emit=false`, `next` asks the operator which staged plans are already running before it computes `N − R`, and records each confirmed plan through `queue --transition`; the question is asked only when a previous emit of this epic has no recorded `launched` or `running` row.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
3. A deterministic read tells `next` whether an emit may be outstanding, so the question is not asked from memory: it derives the answer from the decision log's emit records against the queue rows.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
4. The `next` output block carries `launched_count`, `running_count` and `outstanding_emit` so a reader sees what the slot figure was computed over.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
5. Tests cover `R` over both statuses and the outstanding-emit read, including a decision log with no emit record and a log that cannot be read.
   - Skills: pm-dev-python:pytest-testing, pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: module-tester

Done when: with one row `running` and none `launched`, the reported slot figure is `N − 1`, holds at the merge head; an epic whose log holds an emit with no matching `launched` or `running` row reports `outstanding_emit` true and `next` asks before counting, holds at the merge head; an unreadable log reports `outstanding_emit` as unknown and `next` asks as well.

## Standing Constraints

- ADR-019: an unreadable decision log is `unknown` and treated as possibly outstanding, never as none.
- The emit≠running invariant holds: `next` never records `running` itself; the operator confirms it.
- No new row status is introduced; the vocabulary stays as declared.

## Claim Labels

- OBSERVED: Step 4 reads "Count `R`, the plans currently in `launched` status" and selects up to `N − R` candidates — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` § Step 4
- OBSERVED: under `auto_emit == false` the `launched` transition is recorded only when the operator confirms a launch, and `launched → running` stays operator-owned under both values — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` § Step 5
- OBSERVED: the status vocabulary has `launched` ("handed to the plan lifecycle, not yet observed running") and `running` and no status between `staged` and `launched` — read at `marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md` § Plan-Status Vocabulary
- OBSERVED: Step 4 defines `R` over the `launched` status alone and names no other status, so by the document's own text a row past `launched` is not counted — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` § Step 4 (the document is executed by the orchestrator session, with no script computing `R`)
- HYPOTHESIS: the decision log's emit records are machine-recognisable by message prefix — confirm/refute at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` § Step 6 (verify-at-outline)
- Verify-first clause: settle at outline whether the outstanding-emit read lives in `resume-summary` or in a new verb; refusal of both loops back to re-scope deliverable 3.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_queue_view.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-191 and PLAN-LB-192 (`orchestrate.md`, `orchestrator.py`, `SKILL.md`)
- Adjacent to: the overlap prompt and the three admission tests stay untouched

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-194-next-slot-count-outstanding-emit.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. See
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
