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
check shows as an omission. This plan lands after PLAN-LB-207, which edits the same documents and script. Two layer-3 majors of the PLAN-LB-207
landing (`landings/PLAN-LB-207.md`, re-read at the merge) ride along because they sit on the same files: a directory
`path_preserved` decision reads ONE deleted file under it as a reversal (deliverable 4), and the contract demands a
SHA-256 comparison that no sanctioned verb performs (deliverable 5).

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
4. Decide a directory path_preserved reversal from the whole directory, not from the changed files under it
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
5. Give the snapshot digest comparison a sanctioned verb, or state the rule the leaf can perform
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer

Done when: A path_preserved decision over a directory reports a reversal only when the diff deletes every file the directory holds at the base, and a diff that deletes some of them is touched and not reversed; consumer-visible fields with one criterion each: the reversal_count, the not_checkable count, the per-decision verdict and the stated reason of a directory decision; the edges are one deleted file of a directory that keeps others (touched, not a reversal), every file deleted (a reversal), a directory whose contents at the base cannot be read (not_checkable, never a pass), a directory replaced by a file of the same name (a reversal, the directory is gone), and the spellings that normalise to no key ('.', a leading '/', a doubled '/') which are refused as not_checkable and not read as untouched; the test that pins one deleted file as a reversal is rewritten with the reason stated, and every new test has a matched control that differs in the one variable; The tamper check the execute-task Approved-Decision Binding Contract demands can be performed through a sanctioned manage-* verb, or the rule is replaced by one the leaf can perform, so that no step of the contract requires a digest no sanctioned verb computes; consumer-visible fields with one criterion each: the snapshot state the verb reports (frozen, present, tampered, deleted, none), the digest comparison it performs on the exact bytes, and the sentence of the contract that names the verb; the edges are a frozen snapshot whose digest matches (frozen), a snapshot whose bytes differ from the recorded digest (tampered, the task stops and hands back), a recorded freeze whose bytes are gone (deleted), a readable snapshot with no freeze recorded (present), no snapshot and no freeze (none, the legacy shape contributes nothing) and a snapshot that cannot be parsed (a read failure, never the legacy shape); settle at outline whether the verb belongs to manage-solution-outline, manage-status or the existing review_support open-criteria read, and whether review_support's source vocabulary is the one the contract states; each new test fails when the comparison is removed and has a matched control that differs in the one variable.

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
- OBSERVED: `reversal_check.py:796` reads a directory `path_preserved` as reversed when every CHANGED file under it is
  deleted, a diff lists only changed files, and `test_reversal_check.py:1145-1159` pins the single-file case as a
  reversal (PLAN-LB-207 landing L3-1; both re-read at merge `b8a71a7da`).
- OBSERVED: `execute-task/SKILL.md:62` requires a SHA-256 of the exact snapshot bytes compared with `snapshot_digest`,
  and no `manage-files` or `manage-status` verb computes a digest (PLAN-LB-207 landing L3-2; re-read at merge
  `b8a71a7da`, and the rule text re-read at `3c99be89c`). Whether leaves skip, stall on or work around it is not shown.
- HYPOTHESIS: the base tree's file list under a directory is readable by `git ls-tree` in the leaf's context, so a
  whole-directory decision can be made without widening the diff — confirm/refute at outline in `reversal_check.py`
  (verify-at-outline); the fallback is `not_checkable` for any directory decision.
- HYPOTHESIS: `review_support open-criteria` (`phase-6-finalize/scripts/review_support.py`) already carries the four-way
  snapshot state and could be the sanctioned read — its vocabulary was not read by the 207 analysis (L1-3); confirm/refute
  at outline.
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
- OBSERVED: `test/plan-marshall/manage-solution-outline/test_manage_solution_outline_cli.py` [append]

## Dependencies and Sequencing

- Depends on: PLAN-LB-207
- Overlaps with: none. PLAN-LB-215 (the accepted-scope hash in `_criteria_snapshot.py`) is merged and did not touch that
  file, so this plan reads `_criteria_snapshot.py` as it stands on main.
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
