# PLAN-LB-193: `deliverable_count` in `corpus enumerate` and an `append-deliverable` verb

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for hand-off.
> Source: inbox finding `pm-mcp-core-m2-m4-v2-002` (ask 2), verified against HEAD.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

An orchestrator that wants to append residue to an open staged plan cannot see which plan has room and has to edit the spec by hand, renumbering deliverables and extending Done-when and Expected Surface itself. Publish a per-spec deliverable count and add a script-mediated verb that appends one deliverable to a staged spec and reports the plan's new deliverable count and shared-file count.

## Deliverables

1. `corpus enumerate` carries a `deliverable_count` per spec, counted from the top-level numbered items of `## Deliverables`, with a derivation state for a spec whose section could not be counted and the total beside its population.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
2. A verb appends one deliverable, read from a staged file, to a staged spec: it numbers the new item, unions the deliverable's declared surface paths into `## Expected Surface`, appends the deliverable's Done-when clause, and writes the spec in one atomic replace.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
3. The verb refuses a spec whose row is `launched` or `running` (a running plan owns its scope), an archived or absent spec, an ambiguous plan id and an unreadable section, each with a distinct code and nothing written.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
4. The verb's success payload reports the new `deliverable_count`, the surface entries added, and the plan's shared-file count against in-flight work, read from the same cross-check the gate uses.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
5. `SKILL.md` documents both surfaces and the tests cover the count, the append, the three refusals and the renumbering.
   - Skills: pm-dev-python:pytest-testing, pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: module-tester

Done when: appending one deliverable to a staged spec with N deliverables yields a spec whose `corpus enumerate` row reports N+1, whose `corpus surfaces` row claims the added paths as their own rows, and whose Done-when carries the added clause, holds at the merge head; the same call against a `running` row writes nothing and returns its refusal code, holds at the merge head.

## Standing Constraints

- The verb is the one sanctioned writer of a staged spec's deliverable list; the epic-tree write boundary is unchanged.
- ADR-019: a count that could not be taken is reported as such and never as `0`.
- The appended text is data, never executed; the verb reads a staged file and never takes the body from a shell argument.

## Claim Labels

- OBSERVED: no `append-deliverable` verb and no `deliverable_count` exist in the plan-orchestrator skill — a content sweep for `depends_on|do not emit before|deliverable_count|append-deliverable` returned no file under `plan-orchestrator` (3776 files scanned, none unreadable, not truncated)
- OBSERVED: `corpus enumerate` publishes the queue/spec reconciliation and a `status_tally` and no per-spec content figure — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md` § corpus enumerate
- OBSERVED: the fold disposition already owes an `## Expected Surface` update in the same act — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md` § Step 5b
- HYPOTHESIS: the count can be taken from the numbered items under `## Deliverables` without a new reader because the template numbers them — confirm/refute at `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py` § section readers (verify-at-outline)
- HYPOTHESIS: specs vary enough ("Done when" with and without a colon, extra sections) that the verb needs a tolerant locator for the Done-when block — confirm/refute against the staged corpus in `plans/archive/` (verify-at-outline)
- Verify-first clause: settle at outline how a Done-when block is located across spec variants before the verb writes; a refusal naming the unlocatable block is the fail-closed answer.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md`
- OBSERVED: `test/plan-marshall/script-shared/test_epic_spec_parser.py`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_corpus.py`
- HYPOTHESIS: `test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py` (new file; verify-at-outline)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-191 and PLAN-LB-192 (parser, `orchestrator.py`, `SKILL.md`)
- Adjacent to: `analyze.md` Step 5b stays untouched here; PLAN-LB-195 consumes this verb

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-193-deliverable-count-and-append.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. See
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
