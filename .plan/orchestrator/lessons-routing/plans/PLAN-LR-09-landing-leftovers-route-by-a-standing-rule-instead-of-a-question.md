# PLAN-LR-09: The leftovers of a landing analysis route by a standing fold-by-content rule instead of one operator question per finding

epic: lessons-routing
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall` hand-off.
> The orchestrator EMITS the command below; it never launches the plan inline.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> See `persona-plan-orchestrator/standards/orchestration-model.md` for the tier and hand-off contract.

## Objective

After every landing the three-layer analysis produces leftovers (layer-3 defects, layer-2 test gaps, layer-1 spec flaws) of the landed plan. Today each batch stops at the operator: the `default` plan-profile, which `analyze.md` defers to, says a layer-3 defect "becomes a staged fix-plan spec only on the operator's word", and the Step 5b Fold disposition applies only to a message, with the orchestrator left to choose the target spec. This plan makes the operator's standing rule mechanical: a leftover goes, without asking, into the staged plan that fits by content as a new deliverable (same edit as its Expected Surface, claims stamped through `corpus set-verdict`), or into a held-back follow-up container plan for the module when none fits or the fitting plan already holds more than 10 deliverables; the operator is asked only at a real fork. Source: change request `libraries-initial-implementation-079` (operator of that epic, priority high; staged here on the operator's word during the 2026-11-24 drain).

⚠ **Inbound Routing check owed at outline.** This epic owns where a finding goes and whether it survives; the request is mainly `plan-orchestrator` analyze / handle-open behaviour about routing a landing's leftovers into staged specs, which may belong to the orchestrator-tooling epic rather than here. The operator staged it here on 2026-11-24 regardless; outline settles the ownership question against the Inbound Routing rule and `corpus cross-check` and records the result, and a finding that it belongs elsewhere is a reason to hand the spec over, not to continue silently.

⚠ **Partly shipped since staging (re-grounded at `eb82e5152`).** Two landed changes cover part of this spec. #2098 (`7a6ff083c`) shipped `corpus append-deliverable`, which numbers the deliverable, adds its paths to `## Expected Surface` in the same write and refuses a row that is not `staged`: that is deliverable 2 except the claim stamping of deliverable 5. #2100 (`9f4bb8dbe`) shipped the plan-profile, a per-epic choice of leftover rule; its `consolidating` profile appends residue to an open staged plan of the same workstream or surface up to a cap of six: that is the epic-level standing decision of deliverable 4. Still open: the fit read (1), the container plan with a held-back queue field (3), claim stamping (5), and any fork rule the profiles do not state. Scope only that remainder, as a plan-profile or an extension of one, never as a second `routing_rule` mechanism.

## Deliverables

Five deliverables, matching the request's five changes; the note above says which parts are already shipped.

1. **Fit predicate.** A verb (suggested `orchestrator corpus route --slug S --paths ... [--module M]`) returning, for a set of repository paths or a module, the staged specs whose declared surface covers them, each with its queue status, `deliverables_total`, whether it is frozen (`launched`, `running`, `parked` with a worktree) and whether it is held back. The rule's choice (a staged, not frozen, fitting plan with at most 10 deliverables; otherwise the module's container) is then a read.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: implementer
2. **Deliverable-append write.** A verb (suggested `orchestrator corpus fold --slug S --plan PLAN-NN --deliverable-file F --surface path...`) that appends the numbered deliverable with its `Skills:` and `Persona:` lines, adds the named paths to `## Expected Surface` in the same write, refuses a frozen plan, and returns the new `claimed_count` and `deliverables_total`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: implementer
3. **Container-plan template and held-back marker.** `templates/plan-spec.md` gets a container variant (objective naming the module group, "later leftovers fold in until launch", the hold-back line). The held-back state is a field of the queue row, not prose in the spec, so `next` refuses it mechanically and `corpus cross-check` reports it as held back, not indeterminate. A configured limit for the deliverable bound (default 10; the scope-bloat guard of about six for an emitted plan stays a separate recorded decision).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: implementer
4. **Verb text.** `analyze.md` Step 4 "Routing what the three-layer analysis finds" replaces "staged only on the operator's word" with the rule where an epic carries it (an epic-level standing decision, `routing_rule: fold-by-content`, in `status.json` metadata or `epic.md`) and keeps the question for a real fork (a fix that changes a documented behaviour, an owner decision, a finding touching two modules). `handle-open` applies the same rule to Open Defects marked "not yet routed"; `lessons` and `next` read the held-back marker.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: documenter
5. **Claims and tests.** A folded deliverable's `OBSERVED` claims are stamped through `corpus set-verdict` by the same verb call when the folding run re-read them, never by an edit of the spec text; tests for the acceptance cases.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: module-tester

Acceptance, from the request: a landing whose layer-3 findings all lie in one module while one staged plan with five deliverables is the only staged plan for it appends a deliverable to that plan, extends its Expected Surface when the paths were not declared, stamps the claims, writes the Open Defect entry and asks nothing; the same findings with the staged plan at 11 deliverables stage or extend the module's container instead; a finding whose only fitting plan is `running` goes to the container; a finding that changes a documented behaviour or needs an owner decision still produces the operator question, once; `next` never emits a held-back container.

## Standing Constraints

- Staging a fix plan never launches or emits it.
- The rule applies only where an epic carries the standing decision; an epic without it keeps today's behaviour.
- The routing is recorded as an Open Defect naming the plan and the deliverable, and as one decision-log line per finding group.
- Re-ground the request's description of `analyze.md`, `corpus surfaces` and `corpus spec-skills` against HEAD before scoping; they are the sender's reading at plugin 0.1.2184.

## Claim Labels

- OBSERVED: a layer-3 defect "becomes a staged fix-plan spec only on the operator's word" under the `default` plan-profile — read at `plan-orchestrator/standards/plan-profiles/default.md` § "Handling leftovers"; `analyze.md` § "Routing what the three-layer analysis finds" resolves the profile and states no rule of its own.
  - verdict: contradicted | checked_at: eb82e5152 | by: lessons-routing/cleanup | rescoped: yes | evidence: the sentence left analyze.md with #2100 (9f4bb8dbe) and now sits in standards/plan-profiles/default.md; claim, Objective and Expected Surface corrected, and the parts shipped by #2098 and #2100 named in the spec
- HYPOTHESIS: `corpus surfaces` and `corpus spec-skills` already publish `derivation_status`, the claimed paths and `deliverables_total`, so a fit predicate needs no new reader — confirm or refute at `plan-orchestrator/scripts/orchestrator.py` § corpus (verify-at-outline).
  - verdict: corroborated | checked_at: eb82e5152 | by: lessons-routing/cleanup | rescoped: n/a | evidence: corpus surfaces returned derivation_status and claimed[] per plan, corpus spec-skills returned deliverables_total, both run on this epic
- HYPOTHESIS: no queue-row field marks a plan held back, and `next` has no mechanical refusal for one — confirm or refute at `manage-status/scripts/_orchestrator_ledger.py` § row fields and `plan-orchestrator/workflow/orchestrate.md` § Step 4 (verify-at-outline).
  - verdict: corroborated | checked_at: eb82e5152 | by: lessons-routing/cleanup | rescoped: n/a | evidence: the queue field whitelist is landing, lane, plan_marshall_plan_id, pr; orchestrate.md Step 4 has four admission tests and uses hold_back only as an overlap-prompt answer
- Verify-first clause: the Inbound Routing ownership question above.
  - verdict: unverifiable | checked_at: eb82e5152 | by: lessons-routing/cleanup | rescoped: n/a | evidence: which epic owns the leftover rule is an operator decision owed at outline, not a fact in the source

## Expected Surface

- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/handle-open.md` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/standards/plan-profiles/**` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md` (verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_orchestrator_ledger.py` (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/plan-orchestrator/**` (verify-at-outline)

## Dependencies and Sequencing

- Depends on: none.
- Overlaps with: `PLAN-LR-08` (same `analyze.md`, `orchestrator.py` and `SKILL.md`; serialise, do not merge edits), and the `plan-orchestrator` surface other epics declare (`corpus cross-check` at emit time).
- Adjacent to: the `manage-status` ledger layout, where the held-back field would live.

## Hand-Off Command

```text
/plan-marshall task="implement .plan/orchestrator/lessons-routing/plans/PLAN-LR-09-landing-leftovers-route-by-a-standing-rule-instead-of-a-question.md"
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports its outcome through its PR and its inbox message.
