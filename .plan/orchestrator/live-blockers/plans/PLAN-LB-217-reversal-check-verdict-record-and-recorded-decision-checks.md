# PLAN-LB-217: The closing finalize-step records the reversal-check verdict, and an approved decision carries a recorded check

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-217-reversal-check-verdict-record-and-recorded-decision-checks.md` and is queued as one row
> file, `queue/PLAN-LB-217.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

The reversal check (`reversal_check.py`, PLAN-LB-202, hardened by PLAN-LB-206) is a deterministic script that reports a
task diff that undoes an operator-approved decision, but nothing makes a run call it: the instruction is a sentence the
leaf may skip (PLAN-LB-202 landing L2-1), and the check evaluates only the decisions the leaf enumerates, so an omitted
decision is invisible to it (L1-1). The operator decided both on 2026-12-16. First, the closing `finalize-step` of a task
records the check's verdict and refuses to close without one, so a skipped check shows as a refusal. Second,
`criteria-authorize` and the outline's decision records accept an optional recorded `check` of kind, path and value, the
leaf reads the recorded checks and enumerates only the prose decisions itself, so an approved decision with no recorded
check shows as an omission. This plan lands after PLAN-LB-207, which edits the same documents and script.

## Deliverables

1. Record the check's verdict at the closing `finalize-step` and refuse to close without one. The closing step is the
   task-level `manage-tasks` `finalize-step`; the check's invocation is stated in `execute-task/SKILL.md:65-67` and its
   inputs and output in `phase-5-execute/standards/workflow.md:70-108`. The step records the verdict (`status`,
   `reversal_count`, `not_checkable`) of the check the leaf ran after its last edit, and refuses to close the task when no
   verdict was recorded after that edit. Settle at outline where the verdict is stored (the task record or the task's
   progress artifact) and how "after the last edit" is read (the baseline the check already takes). Consumer-visible
   fields with one criterion each: the recorded `status`, `reversal_count` and `not_checkable`, and the refusal code of
   the step; the edges are a clean verdict (closes), a reversal (refuses and hands back), a `not_checkable` decision
   (closes only when the leaf recorded it as confirmed by reading), no verdict at all (refuses), a verdict recorded before
   a later edit (refuses as stale) and a task of a plan with no approved decisions (closes, the verdict is `none`).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Accept a recorded check on an approved decision. `criteria-authorize` (the entries of `authorized_changes` in the
   criteria snapshot) and the outline's decision records accept an optional `check` of `kind`, `path` and `value`, in the
   same `{kind,path,value}` shape `reversal_check.py` already reads. The leaf reads the recorded checks as the check's
   input and enumerates only the prose decisions itself, so an approved decision with no recorded check is visible as an
   omission rather than silently absent. Consumer-visible fields with one criterion each: the `check` on a snapshot entry
   and on a decision record, the decisions document the leaf assembles, and the check's `checkable_count` and
   `not_checkable` for a recorded and an unrecorded decision; the edges are a decision with a recorded check, a decision
   with none, a malformed check (refused at authorize time, nothing written), a snapshot that predates the field (reads as
   no check, never an error) and a `tampered` snapshot (stops, unchanged).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. State the new contract once and cover it with tests. Update `execute-task/SKILL.md` § Approved-Decision Binding
   Contract and `phase-5-execute/standards/workflow.md` § Reversal Check to describe the recorded verdict, the refusal and
   the recorded check by cross-reference, and drop the sentence that leaves the invocation to the leaf. Add tests that
   fail when the behaviour is removed, each with a matched control that differs in the one variable (a verdict against
   none, a recorded check against a prose decision). A test whose assertion the change alters is rewritten with the reason
   stated, never deleted.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The check stays a deterministic script: the same decisions and the same diff always yield the same verdict, and a
  decision it cannot evaluate is `not_checkable`, never a pass (PLAN-LB-206).
- A decision recorded in prose only keeps binding exactly as a structured one does; the recorded `check` is an addition,
  never a requirement that drops prose decisions.
- A value the code did not observe is reported unknown and fails closed (ADR-019).
- The separator refusal strictness (PLAN-LB-206 L1-1) is NOT in this plan; it stays the operator's decision.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

- OBSERVED: the reversal check is invoked from a sentence in `execute-task/SKILL.md:65-67` and has no call site that a
  run must pass (PLAN-LB-202 landing L2-1; re-read at `cfbffc478`).
- OBSERVED: the leaf enumerates the approved decisions and writes each `check`, and the check cannot detect an omission
  (`execute-task/SKILL.md:65-67`, re-read at `cfbffc478`); the check's inputs are stated at `workflow.md:70-108`.
- HYPOTHESIS: `manage-tasks` `finalize-step` can store and read a verdict beside its existing record — confirm/refute at
  `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py` § `finalize-step` (verify-at-outline).
- HYPOTHESIS: `criteria-authorize` and the decision log can carry an extra field without a schema migration — confirm/
  refute at `manage-solution-outline.py` § `criteria-authorize` and `_criteria_snapshot.py` § the entry schema
  (verify-at-outline).
- Verify-first clause: reproduce a task that closes with no reversal check run, and an approved decision that is silently
  absent from the decisions document, with failing tests before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/scripts/reversal_check.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/manage-solution-outline.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/_criteria_snapshot.py`
- OBSERVED: `test/plan-marshall/phase-5-execute/test_reversal_check.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_finalize_step.py`

## Dependencies and Sequencing

- Depends on: PLAN-LB-207
- Overlaps with: PLAN-LB-215 shares `_criteria_snapshot.py` (one file; 215 changes the accepted-scope hash, this plan the
  entry schema — different functions, the lane rebases over whichever lands first).
- Adjacent to: `manage-logging` (the decision log is read, not changed, unless a decision record must carry the check
  there — settle at outline) and the PLAN-LB-206 parser (changed by 207, read here).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-217-reversal-check-verdict-record-and-recorded-decision-checks.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
