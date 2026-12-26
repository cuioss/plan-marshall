# PLAN-LB-230: A fix task whose build is red again runs again, and the number of rounds has a limit that holds

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-230.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

A fix task can itself wait for a build that the orchestrator runs. When that build is red again, the reopened finding names
the fix task as its owner, so the "All owned" branch skips triage and dispatches the execute phase "so the owning fix task
is scheduled and runs". Nothing resets the task: it is `in_progress`, verification-owed and without an open step, `next`
passes over it, and the phase stalls (finding L3-1 of the PLAN-LB-228 landing).

Resetting the task alone would turn the stall into rounds without an end. The documents count rounds in `verify_iteration`
and stop at `max_iterations`, but no script writes or reads that counter and `manage-tasks` has no argument for it.

## Deliverables

1. Make the round limit real. `manage-tasks update --status pending` takes an option that counts a verification round: it
   raises the counter in the task record in the same write that resets the task, and the result names the count and the
   limit. When the limit (`phase-5-execute` `max_iterations`) is already spent, the same call sets the task `blocked`
   instead of `pending`, reopens no step, and says so in a result the workflow can branch on. The call without the option
   keeps its behaviour and counts nothing, so an operator can always run a task again. The counter survives the reset and
   belongs to the task, not to the phase. The edges are the first round of a task without a counter, the last allowed round,
   the first refused one, a task that is `blocked` already, a counter that is not a number (an error, nothing written), a
   limit that cannot be read (an error, nothing written), and the option with another status (refused).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Make the "All owned" branch run its owner again. In `execution.md` the branch resets, with the counted call, each owning
   fix task that is verification-owed and has no open step, and then dispatches; an owner that is still `pending` or has an
   open step is dispatched as today and not reset. An owner that is `blocked`, or that the counted call has just blocked,
   ends the rounds: the run names the task and its open findings to the operator and does not dispatch. The branch for new
   fix tasks and steps 11a, 11b and 11e of `phase-5-execute/SKILL.md` use the same counted call in place of the counter that
   nobody stores, and `manage-tasks/SKILL.md` and `task-contract.md` describe the option. The rule is stated once and
   referenced from the other places.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: implementer

Done when: a test files a failing build, has it owned by a fix task, runs that task until it is verification-owed, reports the same failure again, makes the calls the "All owned" branch documents, and sees `next` return the fix task; the same test without the counted call sees no runnable task; a task that is reset with the counted call is `blocked` after exactly `max_iterations` rounds and `next` no longer returns it; the uncounted reset still runs it again; no document tells a reader to raise or read a counter by hand; every refusal named above has a test that also shows nothing was written; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too).

## Standing Constraints

- **No code review on this plan (operator instruction: staged on "run without code review").** The pull request is created
  with `--label skip-bot-review` in the `ci pr create` call itself, after `ci repo label ensure --label skip-bot-review`.
  The run triggers no reviewer, by comment or otherwise, waits for none, and starts no quota or stall recovery. The
  required-reviewer list is empty for this plan: `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot
  review is not a gap and not a reason to ask. Everything else of the merge gate stays: the build gate, green required
  checks, the lane's own self-review, and `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person
  posts anyway is handled as usual.
- No second fix task is allocated for a failure that an open fix task already owns, and an empty set of pending findings
  still never takes the "All owned" branch.
- `next` keeps passing over a verification-owed task without an open step: such a task normally waits for a build.
- What a reset does since PLAN-LB-228 stays: it reopens the last step, drops the owed marker and the stored reversal
  verdict, and keeps the baseline. `update --status done` stays refused.
- The finalize phase has its own round budgets; they do not change.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

- OBSERVED: the "All owned" branch dispatches without resetting the owner, and raises `verify_iteration` on "the blocked
  verification task" — read at `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md` (`:350`).
- OBSERVED: the branch for new fix tasks raises the same counter in prose and resets the verification task — read at the
  same file (`:391`) and at `marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md` (`:1129`).
- OBSERVED: the limit is checked in prose in the leaf's step 11b, and `verify_iteration` occurs in no script and in no test
  — read at `phase-5-execute/SKILL.md` (`:1067`, `:1069`) and by a search over `marketplace/bundles` and `test`.
- OBSERVED: `manage-tasks update` has no argument for the counter — read at its `--help`.
- OBSERVED: a reset reopens the last step and drops the owed marker and the verdict — read at
  `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_crud.py` § `cmd_update` (`:850`).
- OBSERVED: with a verification-owed fix task and a pending finding, `next` returned nothing and `loop-exit-guard` answered
  `continue` — run in a scratch clone for `landings/PLAN-LB-228.md` L3-1. That a run follows the prose this way was read,
  not run.
- HYPOTHESIS: `manage-tasks` can read `plan.phase-5-execute.max_iterations` through an existing shared reader —
  confirm/refute at the readers in `script-shared` (verify-at-outline). If it cannot, the caller passes the limit and the
  document names the `manage-config` call that returns it.
- HYPOTHESIS: a `blocked` fix task is reported to the operator by an existing route of `execution.md` that this branch can
  use — confirm/refute at the outline (verify-at-outline).
- HYPOTHESIS: a new argument reaches the installed executor only after its regeneration — confirm/refute at the executor's
  embedded argument surface (verify-at-outline), and say so in the landing message.
- Verify-first clause: reproduce the stall and the missing limit with failing tests before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_crud.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/manage-tasks.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/standards/task-contract.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_update_remove.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_next.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_task_close_doc_contract.py`
- OBSERVED: `test/plan-marshall/build-pyproject/test_build_findings_store.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none in flight.
- Order: deliverable 1 before 2.
- Adjacent to: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/canonical_verify.md` names the retry
  limit in passing; it changes only if its sentence becomes untrue.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-230-red-fix-task-runs-again-within-a-limit.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
