# PLAN-LB-191: Machine-read `Depends on:` gate for `next`

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for hand-off.
> Source: inbox finding `pm-mcp-core-m2-m4-v2-002` (ask 5, first half), verified against HEAD.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

The `next` verb admits a staged plan whose own spec says it must not be emitted before other plans have landed, because dependencies are prose sequencing notes that only a reader's judgement honours. Make the spec's existing `- Depends on:` bullet machine-read: a dependency that has not shipped blocks the emit and names the dependency, and an unreadable declaration is sequenced rather than admitted.

## Deliverables

1. The shared spec reader resolves the `- Depends on:` bullet of `## Dependencies and Sequencing` into a list of plan ids with a derivation status, so the grammar has one reader.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
2. A corpus read publishes each spec's declared dependencies and, for each, the dependency's current state (live row status, archived and shipped, or no such row), with the population the figure was computed over.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core
   - Persona: implementer
3. `next` gains a fourth admission test, **Dependencies satisfied**, in `workflow/orchestrate.md`: a dependency not at `shipped` or `landed` blocks the candidate and the shortfall reason names it; an unreadable declaration or a dependency with no row is indeterminate and sequences the candidate, never admits it.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
4. The plan-spec template and `decompose.md` Step 4 state that the bullet is machine-read and give its grammar.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
5. Tests cover the grammar (none, one, several ids, a malformed value), the three dependency states, and the fail-closed arms.
   - Skills: pm-dev-python:pytest-testing, pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: module-tester

Done when: a staged spec whose `Depends on:` names a plan that is still `staged` or `running` is refused by `next` with a reason naming that plan, holds at the merge head; a spec naming only shipped plans (live or archived) is admitted on this test, holds at the merge head; a spec whose bullet cannot be parsed is reported indeterminate and sequenced, never admitted.

## Standing Constraints

- ADR-019: an unreadable declaration is reported as unevaluated and never as satisfied.
- The reader is the marketplace's single spec reader (`epic_spec_parser`); no second parser of the bullet is added.
- No change to who decides an emit: the operator still owns every emit and every launch.

## Claim Labels

- OBSERVED: no script reads the `Depends on:` bullet — a content sweep for `Depends on|Dependencies and Sequencing` over the script category found zero files (474 scanned, none unreadable)
- OBSERVED: `workflow/orchestrate.md` Step 4 tells the orchestrator to walk staged plans "whose dependencies (sequencing notes in their spec) are satisfied", with the three admission tests (Disjoint, Prep-ready, Declared) all parser-decided and the dependency check left to judgement — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` § Step 4
- OBSERVED: the plan-spec template already carries `- Depends on: {PLAN-NN or none}` — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md` § Dependencies and Sequencing
- HYPOTHESIS: `epic_spec_parser` can host a section-bullet reader beside its `## Expected Surface` reader without a new module — confirm/refute at `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py` § section readers (verify-at-outline)
- HYPOTHESIS: a dependency on an archived row is resolvable from `queue/archive/` through the layout module — confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_orchestrator_ledger.py` § archive listing (verify-at-outline)
- Verify-first clause: settle at outline whether the dependency state belongs in `corpus surfaces`, `corpus cross-check` or a new `corpus` verb; the choice must keep every count beside its denominator.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/decompose.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md`
- OBSERVED: `test/plan-marshall/script-shared/test_epic_spec_parser.py`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_corpus.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-192 and PLAN-LB-193 share `epic_spec_parser.py` and `orchestrator.py`; PLAN-LB-194 shares `orchestrate.md`
- Adjacent to: the `## Expected Surface` reader stays untouched

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-191-depends-on-gate.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. See
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
