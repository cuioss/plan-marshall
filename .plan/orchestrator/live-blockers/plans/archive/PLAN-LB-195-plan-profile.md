# PLAN-LB-195: plan-profile — a chosen strategy for creating plans, distributing deliverables and handling leftovers

epic: live-blockers
workstream: WS-03

> Staged plan spec — one shippable unit of work, ready for hand-off.
> Source: inbox finding `pm-mcp-core-m2-m4-v2-002` (asks 1, 3 and 6) and the operator's design, verified against HEAD.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Which follow-ups become plans, how deliverables are distributed over plans, and where leftovers go is today decided by each orchestrator session's practice, so one epic added its own standing rules to stop staging many small closeout plans. Introduce **plan-profile**: a small set of built-in documents, each defining a strategy for creating plans, distributing deliverables and handling leftovers, with the epic pointing to exactly one of them. The shipped profiles are `default` (today's behaviour) and `consolidating` (the rules that epic ran by hand). A plan-profile is not a work-activity profile: those (`implementation`, `module_testing` and the others in `extension-api/standards/profiles.md`) choose the skill that executes a task and are unrelated.

## Deliverables

1. The plan-profile documents live under `plan-orchestrator/standards/plan-profiles/`: a fixed section skeleton (Creating plans, Distributing deliverables, Handling leftovers), the `default` profile that restates today's rules without changing them, and the `consolidating` profile.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
2. `consolidating` states: only a blocker, a major, a false claim and a test that cannot fail become a deliverable; minors and infos stay in the landing record with file and line; a lane's misstatement is stated once in the landing record; no closeout of a closeout whose landing has only minors; residue is appended to an open staged plan of the same workstream or surface until it holds the configured cap of deliverables, and a new plan is staged only when none fits; staged closeouts of one workstream with shared surfaces are folded with their binding sections kept and the originals `superseded` and archived.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
3. The epic names its plan-profile in epic metadata beside `parallelization_scope`, chosen at `init`, defaulting to `default`; an orchestrator verb lists the available profiles, reads an epic's, and sets it validated against the documents present, refusing an unknown name; its tests cover list, read, set, the refusal that writes nothing, and a pointer naming a missing document.
   - Skills: pm-dev-python:pytest-testing, pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: implementer
4. The verbs read the chosen profile: `analyze` Step 4 routing and its Follow-Ups, `cleanup` (propose a fold when two staged plans are closeouts of one workstream), `decompose` Step 4 split guard, and the landing-analysis template gains a "Minors kept here (no deliverable)" section; each names the profile document it reads rather than restating its rules.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
5. `orchestration-model.md` states that the limit on plan size is code reviews and lane runs rather than deliverable count and that the scope-bloat guard is advisory with a recorded rationale, and `SKILL.md` documents the profile verb and the epic pointer.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter

Done when: `init` records a plan-profile and `resume-summary` reports it, holds at the merge head; setting an epic to a profile with no document is refused and writes nothing, holds at the merge head; the `default` profile reproduces today's `analyze` staging behaviour with no spec staged without the operator's word, holds at the merge head; each verb document in deliverable 4 names its profile document and contains none of the profile's rules.

## Standing Constraints

- The operator still owns every fix-plan decision and every emit; no profile removes that.
- A profile is a document set, not an extension point: no bundle contributes one and no `extension-api` contract is added.
- ADR-019: an epic whose pointer names a missing or unreadable document is reported as unevaluated and falls back to `default` only with that fact stated, never silently.
- `consolidating` is allowed to exceed the scope-bloat guard's soft cap of about six deliverables, with a recorded rationale; it never splits on count alone.

## Claim Labels

- OBSERVED: analyze stages a fix plan for a layer-3 defect only on the operator's word and names the part of the specification to correct for layers 1 and 2 — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md` § Routing what the three-layer analysis finds
- OBSERVED: the scope-bloat guard presumptively splits a spec approaching six deliverables and allows proceeding unsplit with a recorded decision — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/decompose.md` § Step 4
- OBSERVED: `cleanup` is organised as Phase A (A1 to A5), B, C and D, and no fold or distribution phase exists in the lines read — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md` § Steps 2 to 5
- OBSERVED: the landing-analysis template carries severities `blocker | major | minor | info` for layer-3 defects and a Follow-Ups section with no threshold — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/landing-analysis.md`
- OBSERVED: `parallelization_scope` is epic metadata read through `manage-status metadata --get` — read at `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md` § Step 4
- OBSERVED: work-activity profiles are `implementation`, `module_testing`, `integration_testing`, `quality` and `documentation`, resolved per task in phase-5 — read at `marketplace/bundles/plan-marshall/skills/extension-api/standards/profiles.md`
- HYPOTHESIS: the epic metadata store accepts a second key without a schema change — confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-status/scripts/` § metadata (verify-at-outline)
- HYPOTHESIS: the `consolidating` cap can be a configured number in the profile document, read as a value by the verb, rather than prose — confirm/refute at outline
- Verify-first clause: the `consolidating` fold depends on `append-deliverable` and `deliverable_count` (PLAN-LB-196); settle at outline whether the profile may ship before them with the append rule marked as manual until they land.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/standards/plan-profiles/`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/analyze.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/cleanup.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/decompose.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/init.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/landing-analysis.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/persona-plan-orchestrator/standards/orchestration-model.md`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator.py`

## Dependencies and Sequencing

- Depends on: PLAN-LB-196
- Overlaps with: PLAN-LB-196 (`orchestrator.py`, `SKILL.md`)
- Adjacent to: a `fold` verb that merges two staged specs mechanically is not part of this plan; the `consolidating` profile folds by the operator's word through the verbs that exist, and the verb is a later plan

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-195-plan-profile.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. See
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
