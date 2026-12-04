# PLAN-LB-196: Mechanical orchestrator gates — dependency gate, append-aware overlap, deliverable count and append verb, in-flight slot count

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for hand-off.
> Source: inbox finding `pm-mcp-core-m2-m4-v2-002` (asks 2, 4 and 5), verified against HEAD.
> Folds the former PLAN-LB-191 to 194, which shared the same files and would have collided.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Four mechanical gaps in `plan-orchestrator` cost an orchestrator session judgement it should not need. A spec's `Depends on:` is prose that nothing reads, so `next` can admit a plan its own spec says not to emit yet. The overlap count weighs a file a plan only appends to like one it rewrites. No script shows which staged plan still has room for more deliverables or appends one, so a session edits specs by hand. And `next` counts free slots from `launched` rows alone, so a plan emitted and started but not yet confirmed is invisible. Close all four in one plan, because they share one reader, one script and one workflow document.

## Deliverables

1. Settle and document the append-only entry semantics of `## Expected Surface` for the four pairings (rewrite/rewrite, rewrite/append, append/rewrite, append/append), recording the answer in the reader's contract before any code relies on it.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
2. The shared spec reader resolves three more things: the `- Depends on:` bullet of `## Dependencies and Sequencing` into plan ids with a derivation status, an append-only marking on an Expected Surface entry into an intent (rewrite when unmarked), and the numbered items of `## Deliverables` into a count with a derivation status.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
3. A corpus read publishes each spec's declared dependencies with each dependency's current state (live row status, archived and shipped, or no such row), and `corpus enumerate` carries `deliverable_count` per spec; every figure rides with the population it was computed over.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
4. `corpus cross-check` carries the intent of each side on every overlap row and computes `max_shared_file_count` and `overlap_prompt_required` under the settled semantics; an unmarked entry counts exactly as today.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
5. A verb appends one deliverable, read from a staged file, to a staged spec: it numbers the item, unions its declared surface paths into `## Expected Surface`, appends its Done-when clause and writes the spec in one atomic replace; it refuses a `launched` or `running` row, an archived or absent spec, an ambiguous plan id and an unreadable section with a distinct code each and nothing written, and reports the new `deliverable_count`, the entries added and the plan's shared-file count against in-flight work.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
6. `workflow/orchestrate.md` Step 4 gains a fourth admission test, **Dependencies satisfied**: a dependency not at `shipped` or `landed` blocks the candidate and the shortfall reason names it; an unreadable declaration or a dependency with no row is indeterminate and sequences the candidate, never admits it.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
7. `workflow/orchestrate.md` Step 4 counts `R` over `launched` and `running` rows together, and under `auto_emit=false` asks the operator which staged plans are already running before computing `N − R` whenever an emit may be outstanding, recording each confirmed plan through `queue --transition`.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
8. A deterministic read tells `next` whether an emit may be outstanding, derived from the decision log's emit records against the queue rows, and the `next` output block carries `launched_count`, `running_count` and `outstanding_emit`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
9. The plan-spec template, `decompose.md` Step 4 and `SKILL.md` state the machine-read bullet, the append-only marking, the changed overlap count, the count column and the verb.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
10. Tests cover the three reader additions and their malformed values, the dependency states and fail-closed arms, the four overlap pairings and an unmarked entry, the count, the verb's append, renumbering and refusals, and the slot count with and without an outstanding emit, including a decision log with no emit record and one that cannot be read.
    - Skills: pm-dev-python:pytest-testing, pm-dev-python:python-core, plan-marshall:ref-code-quality
    - Persona: module-tester

Done when: a staged spec whose `Depends on:` names a plan still `staged` is refused by `next` with a reason naming that plan, holds at the merge head; a spec whose bullet cannot be parsed is reported indeterminate and sequenced, never admitted, holds at the merge head; two specs sharing one file with no marking report the same `overlap_count` and `overlap_prompt_required` as before the change, holds at the merge head; appending one deliverable to a staged spec with N deliverables yields a spec whose `corpus enumerate` row reports N+1 and whose `corpus surfaces` row claims the added paths, holds at the merge head; the same call against a row in flight writes nothing and returns its refusal code, holds at the merge head; with one row in flight and none `launched`, the reported slot figure is `N − 1`, holds at the merge head; an unreadable decision log reports `outstanding_emit` as unknown and `next` asks, holds at the merge head.

## Standing Constraints

- ADR-019: an unreadable declaration, count, intent or log is reported as unevaluated and never as satisfied, zero, append or none.
- The reader is the marketplace's single spec reader (`epic_spec_parser`); no second parser of any of the three additions.
- Counts stay beside their denominators; no figure is published without the population it was computed over.
- Git conflicts between adjacent appends to one file are real: the settled append/append semantics must say whether it is non-conflicting or a reduced weight, and why.
- The appended deliverable text is data, read from a staged file and never taken from a shell argument.
- No change to who decides: the operator still owns every emit and every launch, and `next` never records `running` itself. No new row status is introduced.

## Claim Labels

- OBSERVED: no script reads the `Depends on:` bullet — a content sweep for `Depends on|Dependencies and Sequencing` over the script category found zero files (474 scanned, none unreadable)
- OBSERVED: no `append-deliverable` verb and no `deliverable_count` exist in the plan-orchestrator skill — a sweep for `depends_on|do not emit before|deliverable_count|append-deliverable` returned no file under it (3776 scanned, none unreadable, not truncated)
- OBSERVED: `orchestrate.md` Step 4 leaves the dependency check to judgement ("whose dependencies (sequencing notes in their spec) are satisfied") beside three parser-decided admission tests — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` § Step 4
- OBSERVED: each entry of a pair's overlap row counts as one file, and the prompt fires at `max_shared_file_count` of 2 or more — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md` § corpus cross-check
- OBSERVED: no `## Expected Surface` entry shape carries an intent — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md` § Expected Surface
- OBSERVED: Step 4 defines `R` over the `launched` status alone and names no other, and under `auto_emit == false` the `launched` transition is recorded only on the operator's confirmation — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` § Steps 4 and 5
- OBSERVED: the plan-spec template already carries `- Depends on: {PLAN-NN or none}` — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md` § Dependencies and Sequencing
- HYPOTHESIS: `epic_spec_parser` can host three more readers without a new module — confirm/refute at `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py` § section readers (verify-at-outline)
- HYPOTHESIS: a dependency on an archived row resolves from `queue/archive/` through the layout module — confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_orchestrator_ledger.py` § archive listing (verify-at-outline)
- HYPOTHESIS: append/append on one file is non-conflicting often enough to lower the count — refute by the git behaviour of adjacent appends (verify-at-outline)
- HYPOTHESIS: specs vary ("Done when" with and without a colon, extra sections) so the verb needs a tolerant locator for the Done-when block — confirm/refute against the specs in `plans/archive/` (verify-at-outline)
- HYPOTHESIS: the decision log's emit records are machine-recognisable by message prefix — confirm/refute at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` § Step 6 (verify-at-outline)
- Verify-first clause: deliverable 1 is the spec question and gates deliverables 2 to 4; a refutation of the append/append hypothesis loops back to re-scope it. Settle at outline where the dependency state is published (`corpus surfaces`, `corpus cross-check` or a new `corpus` verb) and whether the outstanding-emit read lives in `resume-summary` or its own verb.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/decompose.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md`
- OBSERVED: `test/plan-marshall/script-shared/test_epic_spec_parser.py`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_corpus.py`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_queue_view.py`
- HYPOTHESIS: `test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py` (new file; verify-at-outline)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-195 (`orchestrator.py`, `SKILL.md`); 195 depends on this plan
- Adjacent to: the `## Expected Surface` entry resolution, the three existing admission tests and the status vocabulary stay untouched

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-196-orchestrator-mechanical-gates.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. See
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
