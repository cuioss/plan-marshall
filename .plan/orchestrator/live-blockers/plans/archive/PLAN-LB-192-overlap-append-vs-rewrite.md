# PLAN-LB-192: Overlap prompt distinguishes a file a plan appends to from one it rewrites

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for hand-off.
> Source: inbox finding `pm-mcp-core-m2-m4-v2-002` (ask 5, second half), verified against HEAD.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

The overlap computation counts every shared path as one file, so a plan that only appends to a file weighs the same as one that rewrites it, and appending a deliverable to a staged plan can turn an admissible plan into one that needs the overlap prompt. Let a spec declare an Expected Surface entry as append-only and let the overlap count and prompt reflect it, once the spec question of what an append-only overlap is has been settled.

## Deliverables

1. Settle and document the append-only entry grammar of `## Expected Surface` and the overlap semantics for the four pairings (rewrite/rewrite, rewrite/append, append/rewrite, append/append), recording the answer in the reader's contract.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
2. The shared spec reader resolves the append-only marking into the entry's intent and publishes it beside the path, defaulting to rewrite when unmarked.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
3. `corpus cross-check` carries the intent of each side on every overlap row and computes `max_shared_file_count` and `overlap_prompt_required` from the counted files under the settled semantics; an unmarked entry counts exactly as today.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
4. `workflow/orchestrate.md`, `SKILL.md` and the plan-spec template describe the marking and the changed count.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
5. Tests cover each of the four pairings, an unmarked entry, and a directory or glob entry beside an append-only one.
   - Skills: pm-dev-python:pytest-testing, pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: module-tester

Done when: two specs sharing one file that both mark append-only report the settled count and prompt verdict, holds at the merge head; two specs sharing a file with no marking report the same `overlap_count` and `overlap_prompt_required` as before the change, holds at the merge head.

## Standing Constraints

- ADR-019: an entry whose intent could not be read counts as a rewrite and is reported as such, never as an append.
- The count stays beside its denominator; no figure is published without the population it was computed over.
- Git conflicts between adjacent appends to one file are real: the settled semantics must say whether append/append is treated as non-conflicting or as a reduced weight, and why.

## Claim Labels

- OBSERVED: each entry of a pair's overlap row counts as one file, a directory or recursive-glob containment included — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md` § corpus cross-check
- OBSERVED: the prompt fires at `max_shared_file_count` of 2 or more and a single shared file never sets it — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md` § corpus cross-check
- OBSERVED: no `Expected Surface` entry shape carries an intent; the four resolved shapes are a file, a directory, a recursive glob and a filename glob — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md` § Expected Surface
- HYPOTHESIS: the marking can be a trailing token on the entry the reader already strips like the `OBSERVED:` prefix — confirm/refute at `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py` § entry parsing (verify-at-outline)
- HYPOTHESIS: append/append on one file is non-conflicting often enough to lower the count — refute by the git behaviour of adjacent appends (verify-at-outline)
- Verify-first clause: the semantics of append/append is the spec question; a refutation loops back to re-scope deliverable 1.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md`
- OBSERVED: `test/plan-marshall/script-shared/test_epic_spec_parser.py`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_corpus.py`

## Dependencies and Sequencing

- Depends on: PLAN-LB-191
- Overlaps with: PLAN-LB-191 (parser, `orchestrator.py`, `orchestrate.md`, template), PLAN-LB-193 (parser, `orchestrator.py`)
- Adjacent to: the gate's reading contract in `orchestration-model.md` stays untouched

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-192-overlap-append-vs-rewrite.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. See
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
