# PLAN-LB-228: A reset owed task runs again, and a waiver, an owed close and a recovered baseline each rest on evidence

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-228.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Four open majors from the landings of PLAN-LB-219, 221 and 224 are fixed together, because three of them meet in the
same execute documents and task scripts:

- A verification-owed task whose build is red is reset to `pending` when a fix task is created. All its steps are
  finished, so nothing in it can be selected: `next` answers "All tasks completed", later tasks are hidden, and the
  execute phase stalls.
- `loop-back waive-refire` records "operator waiver" on a rationale alone. A run that was never answered can record it,
  and the command the merge gate prints is accepted with its `{rationale}` placeholder unreplaced.
- The documented close of an owed task cannot be carried out when an approved decision is `not_checkable`: the recipe
  names no source for the decisions document and no `--confirmed-reading`.
- The documented recovery for a task without a baseline lets the current HEAD stand in for the task's start, so a
  reversal committed earlier disappears from the diff that the reversal check reads.

## Deliverables

1. Make a reset task selectable again. `manage-tasks update --status pending` on a task that has no open step reopens
   its last step and drops the `verification_owed` marker and the stored reversal verdict in the same write; the result
   names the reopened step. The baseline and the earlier steps stay as they are. `next` never reports "All tasks
   completed" while a pending task exists: a pending task with no open step (a record written before this change) does
   not hide a later runnable task, and when it is the only one left the answer names it and the way out.
   `plan-marshall/workflow/execution.md` and `phase-5-execute/SKILL.md` describe that route at every place that resets a
   verification task, and the `fix_tasks_created == 0` bullet of `phase-5-execute/SKILL.md` names the fresh reversal
   verdict that an owed close needs. The task and step state tables of `manage-tasks/standards/task-contract.md`, which
   know no way back to `pending` from an open or finished state, gain this one transition. The edges are an owed task reset after a red build (the fix task is selected first,
   then the reset task, then later tasks), a reset task with an open step (no step is reopened), a task without steps,
   and a reset task whose dependency is unmet.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
2. Make `loop-back waive-refire` rest on a recorded operator answer. The merge gate offers one option whose label names
   the steps and the full candidate head, and it prints the calls in order: `halt record --escalate-ask --option
   "{label}"`, `halt answer --selected "{label}"`, then `waive-refire`. The verb reads the recorded answer, compares it
   with the label built from its own `--step` and `--head` values, and refuses before any write when there is no answer,
   the halt cannot be read, the answer came from a leaf, or it names other steps or another head. One function builds the
   label for the gate and the verb. A rationale that is an unreplaced placeholder is refused. `branch-cleanup.md` and
   `manage-status/SKILL.md` state the same sequence. The edges are each of those refusals, the same steps in another
   order (accepted), a step list wider than the answered one (refused as a whole) and a repeated call (idempotent).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
3. Complete the owed-close recipe in `execution.md`, in the green close and in "Closing an owed task on a planned
   failure". It says how the decisions document is assembled (the records `criteria-decisions` returns, plus the
   prose-only decisions of the solution outline and the decision log that the task's surface could affect), how each
   `not_checkable` decision is read and then named in `--confirmed-reading`, and it calls the check through the executor
   as `plan-marshall:phase-5-execute:reversal_check`. The recipe is stated once and referenced from the other place. The
   sentence about the time before the flag existed goes.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
4. Give a task without a baseline a start commit that cannot be too late. For a task that was already opened, the
   documented recovery is the start of the plan's branch (the merge base with the plan's base branch), because the diff
   from there contains all of the task's work; HEAD never stands in for it. `update --task-start-sha` refuses, with
   nothing written and one error code each, a commit that does not exist, a commit that is not an ancestor of HEAD, a
   commit later than the branch start, and a repository state it cannot read. `phase-5-execute/standards/workflow.md`,
   `manage-tasks/SKILL.md` and the message a missing baseline produces name the same recovery, the message with the full
   executor command. An existing baseline is never overwritten, and the baseline that opening a task records stays HEAD.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer

Done when: A test that resets an owed task after a red build sees `next` return the fix task, then the reset task, then the later task; a waiver is recorded only when the plan holds a recorded operator answer for exactly those steps at exactly that head, shown by a test that runs the calls the gate prints and then passes the gate; a test closes an owed task with a `not_checkable` approved decision by following the documented recipe; a task that lost its baseline after committing a reversal is recovered by the documented call and its check reports that reversal; every refusal named above has a test that also shows nothing was written; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too).

## Standing Constraints

- **No code review on this plan (operator instruction: one plan for all four, "run like this batch without code
  review").** The pull request is created with `--label skip-bot-review` in the `ci pr create` call itself, after
  `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or otherwise, waits for none,
  and starts no quota or stall recovery. The required-reviewer list is empty for this plan: `review-gate` is called
  WITHOUT `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask. Everything else of the
  merge gate stays: the build gate, green required checks, the lane's own self-review, and `review-gate` reporting
  `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- `next` keeps skipping an `in_progress` owed task with no open step, and keeps selecting an unmarked one, which is the
  drift signal.
- `update --status done` stays refused; only the closing `finalize-step` closes a task, with every refusal of its
  reversal gate unchanged.
- `close_head_not_validated` and the behaviour of `loop-back close`, its `--waive-refire` included, stay as they are.
  `loop-back close` keeps its exemption from the review-round check (`_review_round_tie.py` § `is_operator_close`): its
  namespace carries no `func`.
- The waiver's answer is stored by the existing `halt answer`; no second writer of an operator answer is added. The
  platform cannot tell a leaf from the main context, so an `unknown` source is admitted with the warning
  `mark-step-done` already gives.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of
  restating.

## Claim Labels

- OBSERVED: the red-build path resets the verification task to `pending` — read at
  `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md` (`:391`) and
  `marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md` (`:1129`).
- OBSERVED: `update --status pending` sets the status and touches no step, marker or verdict — read at
  `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_crud.py` § `cmd_update`.
- OBSERVED: `next` takes the first runnable pending task, fix tasks first, and answers `next: null` with "All tasks
  completed" when that task has no open step — read at
  `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_query.py` (`:215-303`).
- OBSERVED: `waive-refire` checks the step, a non-blank rationale, the full SHA, the `done` record and the current head,
  and asks for no operator answer — read at
  `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py` § `cmd_loop_back_waive_refire`.
- OBSERVED: the gate prints the command with `--rationale '{rationale}'` — read at
  `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py` § `_waiver_remedy`.
- OBSERVED: the build-verdict override already refuses a label typed by the caller and accepts only the answer that
  `halt answer` stored, matched against the offered options — read at
  `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py` § `_override_provenance` and
  `_cmd_halt.py` § `cmd_halt_answer`.
- OBSERVED: the owed-close recipe names `{decisions_file}` without a source, has no `--confirmed-reading` and names the
  script by its file name — read at `execution.md` (`:443`). A `not_checkable` decision that is not confirmed refuses the
  close with `reversal_not_checkable_unconfirmed`, and the assembly rule for the leaf is in
  `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md` § "Approved-Decision Binding Contract".
- OBSERVED: the stored verdict keeps the decision ids and bindings, not the decisions document — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/decision_check.py` § `VERDICT_RECORD_FIELDS`.
- OBSERVED: the recovery text resolves HEAD when no baseline exists and then forbids a later commit without saying how to
  find the right one — read at `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md` (`:83`,
  `:85`). The verb accepts any well-formed object id.
- HYPOTHESIS: the red-build path is the only one that resets a task to `pending` — confirm/refute at the outline by a
  content search over the execute, triage and orchestration documents (verify-at-outline).
- HYPOTHESIS: the halt that carries the waiver's question belongs to the step `branch-cleanup`, the gate's own step, and
  an answered halt there does not stop that step's later `done` — confirm/refute at `_cmd_halt.py` and
  `halt_continuation.py` (verify-at-outline).
- HYPOTHESIS: `manage-tasks` can read the plan's base branch from the plan's references — confirm/refute at
  `manage-references` (verify-at-outline). If it cannot, the verb reports that as the unreadable state and guesses
  nothing.
- HYPOTHESIS: a changed argument surface reaches the installed executor only after its regeneration — confirm/refute at
  the executor's embedded argument surface (verify-at-outline), and say so in the landing message.
- Verify-first clause: reproduce the stall, the waiver without an answer and the hidden reversal with failing tests
  before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_crud.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_query.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/manage-tasks.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/standards/task-contract.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/scripts/manage-status.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_next.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_update_remove.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_finalize_step.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_owed_build_planned_failure.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_task_close_doc_contract.py`
- OBSERVED: `test/plan-marshall/manage-status/test_loop_back_waive_refire.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_pre_merge_gate_waiver_remedy.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_lb55_merge_head_binding.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none in flight.
- Order: deliverables 1, 3 and 4 share the execute documents and the task scripts; deliverable 2 is independent of them.
- Adjacent to: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md` describes the waiver record and
  offers `loop-back close --waive-refire`; neither changes, so its text stays true.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-228-owed-task-reset-and-waiver-proof.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
