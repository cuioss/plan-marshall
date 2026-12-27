# PLAN-LB-231: Every repeated round counts, a blocked task holds the phase, and a build the server cannot record holds up no other

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-231.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

PLAN-LB-230 lets a fix task whose build is red again run again and limits its rounds. Its landing left one route without a
limit and several states with a wrong or missing exit. This plan closes them, together with the leftovers of earlier
landings that touch the same documents and scripts and lead to a stall, to a task closed as done without its build, or to
a phase left with work undone. It also removes the two environment faults that keep turning full test runs of a fresh
worktree red or its tree dirty.

It also carries what the landing of PLAN-LB-229 left open in the build server. A build can now run alone on the machine, so
a job that the server never lets go of holds up every build and not only its own directory: one failed write of a job
record is enough. Beside it, the estimate mixes two builds that differ only in their working directory, some promises of
the queue view have no test, and nothing removes old job records.

## Deliverables

1. Count every repeated round. In `execution.md` § "Verification-feedback triage" the "All owned" branch makes the counted
   reset for each owner that has run, whether its step is open or not; an owner that is still `pending` has not run since
   its last reset and is neither reset nor counted. `blocked` gets one meaning, "the rounds have ended and the operator
   decides": the leaf no longer sets it on a failed verification, but reports the findings and leaves the task open, as
   step 11a of `phase-5-execute/SKILL.md` already says. The same holds for the other places where the leaf sets it: the two
   checks of step 9 (`no_changes_detected`, `verification_mismatch`) keep their reason and their triage and leave the task
   unfinished, but not `blocked`, and a test task that finds no implementation reports that. A counted call that is refused (`status: error`) stops the run and
   names the error to the operator; it is never followed by a dispatch. When the operator goes on without a blocked owner,
   the other owners of the same round that are still owed are reset with the counted call before the next dispatch. The
   operator is told that a blocked task that is reset without the option is blocked again by its next red build, and
   `manage-tasks read` shows the counter. The edges are an owner whose build was handed back as `running`, a `pending`
   owner, two owners of which one is blocked on entry, two owners of which one reaches the limit in this round, and a
   refused call for the second of two owners after the first was reset.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: implementer
2. Let the script hold the phase while a task is blocked. `loop-exit-guard` reports the blocked tasks and does not answer
   "clean exit permitted" while one exists; its answer differs from `continue`, because a dispatch would run nothing, and
   the workflow branches on it. The phase boundary refuses for the same reason. The operator's decision to go on without the
   task is recorded on the task by one documented call, and after it the guard and the boundary let the phase end. The
   prose conditions of `execution.md` § "Ending the rounds of a task" that search the logs for this state go away, and the
   queue peek, the boundary fence and Step 12a follow the guard. A `failed` task keeps its present treatment. The edges are
   a blocked task beside a pending one, a blocked task alone, a task released by the operator, a `--force` transition, and
   the fallback of the boundary check when the guard cannot be called.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Apply the planned-failure exception everywhere it is due, and only to a complete result. A build that stopped before all
   its modules or tests ran gives no complete failing set, so the exception does not apply to it (a Maven reactor that skips
   modules after the first failure, a test run ended by a failure limit). A triage that runs while planned failures are
   among the findings is told which tests are planned, also when only one task is owed; it creates no fix task for them and
   leaves their findings pending. A narrow unit that the leaf runs itself and that fails only on planned tests is not
   repaired by the leaf: the same conditions decide it. The conditions stay in `breaking-refactor-task-split.md` § (c), and
   the other documents refer to them. The edges are one owed task with planned failures plus a regression, a skipped
   module, a narrow unit red on planned tests only, and a narrow unit red on a planned and another test.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: implementer
4. Close an owed task only through its build, and give two stuck records a way out. `finalize-step` on a task that is
   verification-owed and would close it as done without `--verification-complete` is refused with its own code, writes
   nothing and names the call that closes it; a repeated call with `--verification-owed` stays accepted, and a call that
   records a failed step stays possible. A stored baseline that names no commit of the repository counts as missing: a reset
   and `update --task-start-sha` replace it like a malformed one, while a repository that cannot be read is still refused. A
   reset reopens every failed step as well as the last one, so a task whose earlier step failed can close as done after a
   green run; the result names each reopened step. The edges are an owed task closed with neither flag, a baseline whose
   commit was pruned, a failed step before a finished last step, and a failed step beside an open one.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
5. Make a full test run of a fresh worktree reliable and leave its tree clean. Parallel test workers no longer start the
   target-tree generation at the same time: one worker generates, the others wait and use the result, and a failed
   generation still fails each of them with its output. The tests in `test_unmeasured_rung_owed_hold.py` no longer read the
   live worktree, so an edit during the run does not fail them. `test_two_plan_less_builds_of_one_directory_do_not_overlap`
   no longer fails now and then, and it still fails when the two builds overlap or the wait is not reported. `uv.lock` matches `pyproject.toml`, a check fails when the
   two differ, and the dependency updates that change one also change the other. The edges are a worker that arrives while
   the generation runs, one that arrives after it finished, a generation that fails, and a worker that dies while it
   generates.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
6. Let a build that the server cannot record hold up no other. A job leaves the running set when its build has ended, also
   when its result, its fate record or its duration cannot be stored. A client that waits for such a job gets an end state
   with the reason and never an endless `running`. An admitted job whose start cannot be stored is either started or ended,
   and the other jobs admitted in the same pass start in any case. The daemon log names each such fault. When the fault is
   over, builds go on without a restart of the daemon. The edges are a job that runs alone, a job that does not with a
   flagged one behind it, several jobs admitted in one pass of which one cannot be stored, a fault that ends while jobs
   wait, and a daemon start after a lost result. Two safeguards of the run-alone rule get the test they lack: the child of a
   server job passes over builds that only wait, and a daemon start drops the job records of the previous daemon.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
7. Remove old job records. The daemon removes the record of an ended job after seven days, the window that its request audit
   already has, and the documents state that window in place of the hour that nothing keeps today. The pass runs outside the
   request path, at the start of the daemon after the history has been filled from the records, and again while the daemon
   runs for longer than a day. A `wait` for a removed job answers `not_found` as documented. The edges are the first pass
   over more than twenty thousand records (requests are answered meanwhile), a history that is not filled yet or whose fill
   failed (nothing is removed), a queued or running job of any age (kept), a job that ends while the pass runs, and a record
   that cannot be read (left alone, the pass goes on).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
8. Give an estimate to exactly one build, and the promises of the queue view a test. `--working-dir` and `--env` become part
   of the history key, so the same script in two packages of one repository has two estimates; the environment enters the
   key as a digest, because its values can be secret. A build without these flags keeps its key and its history. Tests
   cover what no test catches today: the order of the list when it is not the first project's turn, compared with the real
   scheduler; the local clock time, compared with the seconds; `status` saying that the in-process part is unknown; and a
   fault of the view that fails neither `submit` nor `wait`. The docstring in `_marshalld_audit.py` names `queue`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer

Done when: a test in which a fix task's build is handed back as running and is red each time sees the task `blocked` after exactly `max_iterations` rounds, and the same test without the counted call sees no counter; a test shows that a `pending` owner is not counted; with a blocked task the guard does not permit a clean exit and the boundary refuses, and after the operator's recorded decision both let the phase end; no document tells the leaf to set a task `blocked` on a failed verification; a build with a skipped module does not close an owed task as a planned failure; a triage over planned failures and one regression creates one fix task, for the regression; an owed task cannot be closed as done without `--verification-complete`; a task with a missing-commit baseline and a task with an earlier failed step each close as done after a reset and a green run; several workers that need the target trees at once start one generation; a full test run in a fresh worktree leaves `git status` clean; each command line the changed documents print is parsed by the real parser in a test; with a store that refuses the result of a job that runs alone, and with one that refuses the status of one of several admitted jobs, later builds on both routes start without a daemon restart and the waiting client gets an end state; an ended job's record is gone after seven days and the estimates are unchanged, while an unfilled history keeps every record; two packages with the same script have separate estimates; each of the behaviours that deliverables 6 and 8 name as untested has a test that fails when the behaviour is switched off; turning round the order of the "All owned" steps, dropping the stop at the limit and dropping the stop on a refused call each make a test fail; every refusal named above has a test that also shows nothing was written; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too).

## Standing Constraints

- **No code review on this plan (operator instruction: staged as the follow-up of a batch that runs without code
  review).** The pull request is created with `--label skip-bot-review` in the `ci pr create` call itself, after
  `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or otherwise, waits for none, and
  starts no quota or stall recovery. The required-reviewer list is empty for this plan: `review-gate` is called WITHOUT
  `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask. Everything else of the merge gate
  stays: the build gate, green required checks, the lane's own self-review, and `review-gate` reporting
  `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- An uncounted `update --status pending` keeps reading neither counter nor limit, so an operator can always run a task
  again.
- No second fix task is allocated for a failure that an open fix task already owns, and an empty set of pending findings
  still never takes the "All owned" branch.
- `next` keeps passing over a verification-owed task without an open step: such a task normally waits for a build.
- `update --status done` stays refused, and a reset keeps a baseline whose commit exists.
- The finalize phase has its own round budgets; they do not change.
- The order in which builds are admitted does not change, with and without a flagged build.
- Tests use their own home directory and never the running daemon, its socket or its files.
- The removal of job records touches the journal directory only, never a log file.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

- OBSERVED: an owner with an open step is dispatched without a reset, and only the reset counts a round — read at
  `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md` (`:353`, `:360`).
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: execution.md:353 resets only an owner without an open step, :360 exempts one with an open step
- OBSERVED: a `running` hand-back leaves its task `in_progress`, not owed, and the no-progress check exempts it — read at
  `marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md` (`:1123`) and `execution.md` (`:255`). Six rounds at a
  limit of two left no counter in a scratch clone (`landings/PLAN-LB-230.md` L1-1). That a run follows the prose this way
  was read, not run.
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: phase-5-execute/SKILL.md:1123 and execution.md:255 read as stated; file unchanged since the scratch run
- OBSERVED: `execute-task` tells the leaf to mark a task `blocked` on a failed verification, against step 11a — read at
  `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md` (`:218`, `:473`, `:518`) and `phase-5-execute/SKILL.md`
  (`:1067`).
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: execute-task/SKILL.md:218, :473, :518 set blocked; phase-5-execute/SKILL.md:1067 (step 11a) leaves the status
- OBSERVED: the leaf also sets `blocked` for a task without changed files and for a result that a second run contradicts,
  both routed to triage, and `execute-task` does so for a missing implementation — read at `phase-5-execute/SKILL.md`
  (`:738`, `:766`, `:884`) and `execute-task/SKILL.md` (`:473`).
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: phase-5-execute/SKILL.md:738, :766 set blocked, :884 routes to triage; execute-task/SKILL.md:473
- OBSERVED: `loop-exit-guard` counts `pending` and `in_progress` only and answers "clean exit permitted" beside a blocked
  task, and the boundary check adds up the same two counts — read at
  `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_query.py` (`:480`) and
  `marketplace/bundles/plan-marshall/skills/plan-marshall/scripts/_invariants.py` § `_capture_unfinished_tasks_count`. That
  `manage-status transition` then advances was run in a scratch clone.
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: _tasks_query.py cmd_loop_exit_guard and _invariants.py _capture_unfinished_tasks_count read pending and in_progress
- OBSERVED: the planned-failure procedure tells triage about the planned tests only for "another owed task of the same
  build" — read at `execution.md` (`:540`); the triage input table has no field for them — read at
  `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/verification-feedback.md` § Inputs.
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: execution.md:540 names only another owed task of the same build; the Inputs table has no field for planned tests
- OBSERVED: "A red narrow unit is a failure of this gate: fix it before going further" has no exception — read at
  `execute-task/SKILL.md` § "Profile: implementation", Step 5 (b).
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: execute-task/SKILL.md:358 states the rule without an exception
- OBSERVED: `finalize-step` on an owed task with neither owed flag closes it as done and drops the marker — read at
  `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py` § `cmd_finalize_step`.
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: _cmd_step.py cmd_finalize_step unchanged since the staging read
- OBSERVED: `recorded_baseline` checks the form of the stored id and not that the commit exists, and `_reopen_last_step`
  reopens the last step only — read at `_task_artifacts.py` and `_tasks_crud.py` in the same directory.
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: _task_artifacts.py:178 checks the form only; _tasks_crud.py:801 reopens the last step only
- OBSERVED: each test worker calls `_ensure_target_trees` through a module fixture without a lock — read at
  `test/plan-marshall/plan-marshall/test_target_tree_foundational_skill_freshness.py`. The lanes of at least PLAN-LB-104,
  115, 123, 226, 228 and 230 report a full run that failed while a worker created its environment.
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: test_target_tree_foundational_skill_freshness.py:120, :151 module fixture, no lock in the file
- OBSERVED: `uv.lock` records `ruff >=0.17.7` and `types-pyyaml >=6.0.12.20261215`, `pyproject.toml` asks for `>=0.17.8` and
  `>=6.0.12.20261220`; the dependency updates run under the `pip` ecosystem — read at both files and at
  `.github/dependabot.yml`.
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: uv.lock:380-381 against pyproject.toml:38; .github/dependabot.yml:16 pip ecosystem
- OBSERVED: the daemon stores a job's result before it frees the job, outside any guard, and it stores the status of an
  admitted job inside the loop over all admitted ones — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` (`:1432`, `:1435`, `:1153`). With a
  simulated full disk every later build waited until a restart (`landings/PLAN-LB-229.md` L3-1).
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: marshalld.py:1432 before :1435 outside the try block, :1153 inside the loop over the admitted jobs
- OBSERVED: `Journal.gc` has no caller outside the tests, its window is one hour, and the replay at the start reads every
  record before the socket is bound — read at `_marshalld_journal.py` (`:55`, `:218`) and `marshalld.py` (`:1491`). This
  machine holds 22,765 records.
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: _marshalld_journal.py:55, :218; no caller of Journal.gc in the scripts; marshalld.py:1491 replay before the bind
- OBSERVED: the history key takes the value of `--command-args` and drops every other flag when that one is present — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py` § `describe_command`.
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: _build_server_protocol.py:858-875 returns the command-args value alone when the flag is present
- OBSERVED: the flaky lock test fails in about 3 percent of runs, before and after PLAN-LB-229 — 9 of 300 and 8 of 300 runs in
  a scratch clone (`landings/PLAN-LB-229.md` L3-5).
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: run by the landing review in a scratch clone at this commit: 9 of 300 runs failed, 8 of 300 at the parent
- HYPOTHESIS: the flaky lock test fails because the second thread sometimes arrives after the first has finished, so there is
  no wait to report — confirm/refute at the test (verify-at-outline). If the lock itself loses the wait, the lock is fixed.
- HYPOTHESIS: no reader needs a job record that is older than seven days, once the history is filled — confirm/refute at the
  callers of `Journal.get` and `samples_from_records` (verify-at-outline).
- HYPOTHESIS: `infeasible`, which is terminal and already means that a task is dropped, can record the operator's decision to
  go on without a blocked task — confirm/refute at its readers in `manage-tasks` and `phase-5-execute` (verify-at-outline).
  If it cannot, the call sets a field of its own.
- HYPOTHESIS: no script but the counted reset sets `blocked`, so the guard can treat every blocked task alike —
  confirm/refute by a search over the bundle scripts (verify-at-outline).
- HYPOTHESIS: the build result or its raw log shows that a run stopped early, for the Maven reactor and for the Python test
  run — confirm/refute at the parsers (verify-at-outline). Where neither shows it, the set counts as not established.
- HYPOTHESIS: Dependabot's `uv` ecosystem updates `uv.lock` together with `pyproject.toml` and accepts the cooldown keys in
  use — confirm/refute at its documentation (verify-at-outline). One rejected key disables all updates of the repository, as
  the comment in the file says.
- Verify-first clause: reproduce the uncounted rounds, the false clean exit, the owed close without a build, the parallel
  generation and the job that is never let go with failing tests before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/verification-feedback.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/triage.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/scripts/_invariants.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-4-plan/standards/breaking-refactor-task-split.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/standards/task-contract.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/manage-tasks.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_query.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_tasks_crud.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_cmd_step.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_task_artifacts.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_owned_failure_rounds.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_verification_rounds.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_loop_exit_guard.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_baseline_recovery.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_manage_tasks_finalize_step.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_owed_build_planned_failure.py`
- OBSERVED: `test/plan-marshall/manage-tasks/test_task_close_doc_contract.py`
- OBSERVED: `test/plan-marshall/plan-marshall/test_invariants.py`
- OBSERVED: `test/plan-marshall/execute-task/test_unmeasured_rung_owed_hold.py`
- OBSERVED: `test/plan-marshall/plan-marshall/test_target_tree_foundational_skill_freshness.py`
- OBSERVED: `test/plan-marshall/script-shared/test_build_queue_slot.py`
- OBSERVED: `uv.lock`
- OBSERVED: `.github/dependabot.yml`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_journal.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_history.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_audit.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py`
- OBSERVED: `doc/developer/build-architecture.adoc`
- OBSERVED: `test/plan-marshall/build-server/test_run_alone_admission.py`
- OBSERVED: `test/plan-marshall/build-server/test_job_fate_reporting.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_journal.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_history.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_estimates.py`
- OBSERVED: `test/plan-marshall/build-server/test_queue_view.py`
- OBSERVED: `test/plan-marshall/build-server/test_queue_view_replies.py`
- OBSERVED: `test/plan-marshall/build-server/test_manage_build_server.py`
- OBSERVED: `test/plan-marshall/manage-locks/test_run_alone_acquire.py`

## Dependencies and Sequencing

- Depends on: PLAN-LB-229
- Overlaps with: none in flight.
- Order: deliverable 1 before 2 and 6 before 7; the others are independent.
- Eight deliverables are the operator's upper limit for a leftover plan. Deliverables 1 to 5 and 6 to 8 share no file, so
  the run can take them as two blocks.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-231-execute-phase-leftovers-and-build-queue-residue.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
