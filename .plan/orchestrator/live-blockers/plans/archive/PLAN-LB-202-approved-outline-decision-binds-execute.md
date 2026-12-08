# PLAN-LB-202: An operator-approved outline decision binds through execute

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-202-approved-outline-decision-binds-execute.md` and is queued as one row file,
> `queue/PLAN-LB-202.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

A phase-5 execute or task leaf can re-open and revert a decision the operator already approved at outline, instead of
handing back. No rule binds a leaf to an approved outline decision, so the cost is re-planned and re-executed work and
a decision log that contradicts the tree. The source lesson records a leaf reverting the operator's decision UA-002.
This plan states the binding rule where a leaf reads it and adds a check that flags a reversal.

## Deliverables

1. State the rule in the phase-5 execution workflow and in the `execute-task` skill: an operator-approved outline
   decision is binding through execute; a leaf that believes the decision is wrong stops and hands back with the
   disagreement and its evidence, and never re-decides, reverts or works around it. The statement names where the
   approved decisions are read from, so a leaf can find them.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: documenter
2. Add a check that flags a reversal: given the plan's approved decisions and the task's resulting diff, report a
   change that undoes a decision as a finding that names the decision and the path. Where the approved decisions are
   recorded in a form the check can read, it is a deterministic script; where a decision is prose only, the check
   reports `not_checkable` for it rather than passing it. Consumer-visible fields with one criterion each: the finding's
   decision reference, the finding's path, and the edges no approved decisions, a decision with no checkable form, a
   diff that touches a decided path without reversing it, and a diff that reverses one.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: implementer
3. Tests for the check and its not-checkable and clean edges.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-architecture
   - Persona: module-tester

## Standing Constraints

- The check reports and never reverts anything itself.
- A decision whose form the check cannot read is named as not checkable; it is never counted as a pass.
- The rule text lives once and is cross-referenced from the other skill, not copied.

## Claim Labels

- OBSERVED: the phase-5-execute skill carries no binding-decision rule — a content search for `operator-approved`,
  `binding decision` and `approved decision` over all 3,781 inventoried files returns 0 matches.
- OBSERVED: `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md` lines 183-192 forbid a batched
  destructive `git checkout`/`git restore` and say nothing about re-deciding an approved outline decision.
- HYPOTHESIS: operator-approved decisions are recorded in the plan's decision log or the solution outline in a form a
  script can enumerate — confirm/refute at `marketplace/bundles/plan-marshall/skills/manage-solution-outline/SKILL.md`
  and the decision-log record shape in `marketplace/bundles/plan-marshall/skills/manage-logging/SKILL.md`
  (verify-at-outline).
- HYPOTHESIS: the phase-5 scripts `scope_creep_check.py` and `verify_failure_scope.py` are the natural home for the
  reversal check — confirm/refute by reading both (verify-at-outline).
- Verify-first clause: if no checkable record of an approved decision exists, deliverable 2 narrows to the rule text
  plus a hand-back requirement and the check is split to its own plan; refutation loops back to re-scope.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/scope_creep_check.py` (verify-at-outline)
- HYPOTHESIS: `test/plan-marshall/phase-5-execute/` (verify-at-outline)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/sync-with-main.md` holds the one
  unrelated revert mention and stays untouched.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-202-approved-outline-decision-binds-execute.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
