# PLAN-LB-231: Every repeated round counts, a blocked task holds the phase, and nothing written for a plan gets lost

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

Beside them it carries the older leftovers of planning and execution that a check of all open points against the code
confirmed: a recovery step that rewrites the whole step list of a plan, two readers that drop a part of a written document
without a word, and commands that lose or run a part of the text they pass on. The build server and the last steps of a
plan are PLAN-LB-232.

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
   repaired by the leaf: the same conditions decide it. A failure that names no test, a compile error or an import error
   while tests are collected, counts as planned when every file it names is a test file that the test task lists; one that
   names another file, or none, goes to triage as today. The conditions stay in `breaking-refactor-task-split.md` § (c), and
   the other documents refer to them. The edges are one owed task with planned failures plus a regression, a skipped
   module, a narrow unit red on planned tests only, a narrow unit red on a planned and another test, a compile error in a
   planned test file only, and one in a planned test file and a production file. The tests of these rules check the
   documents and not only their own helper.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: implementer
4. Close an owed task only through its build, and give two stuck records a way out. `finalize-step` on a task that is
   verification-owed and would close it as done without `--verification-complete` is refused with its own code, writes
   nothing and names the call that closes it; a repeated call with `--verification-owed` stays accepted, and a call that
   records a failed step stays possible. A stored baseline that names no commit of the repository counts as missing: a reset
   and `update --task-start-sha` replace it like a malformed one, while a repository that cannot be read is still refused. A
   reset reopens every failed step as well as the last one, so a task whose earlier step failed can close as done after a
   green run; the result names each reopened step. Every refusal of a close or a baseline names the call that helps, also
   with several open steps, with a failed one, and with a baseline that cannot be read; the remedy for a build whose scope
   cannot be read says that declaring the quality gate makes it readable. The edges are an owed task closed with neither flag, a baseline whose
   commit was pruned, a failed step before a finished last step, and a failed step beside an open one.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
5. Make a full test run of a fresh worktree reliable and leave its tree clean. Parallel test workers no longer start the
   target-tree generation at the same time: one worker generates, the others wait and use the result, and a failed
   generation still fails each of them with its output. The tests in `test_unmeasured_rung_owed_hold.py` no longer read the
   live worktree, so an edit during the run does not fail them. The fixture of the
   task tests that hashes the live checkout uses a repository of its own. `uv.lock` matches `pyproject.toml`, a check fails when the
   two differ, and the dependency updates that change one also change the other. The edges are a worker that arrives while
   the generation runs, one that arrives after it finished, a generation that fails, and a worker that dies while it
   generates.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: implementer
6. Let the recovery of an overfull task change only what it has to. `manage-tasks update --envelope-id` raises the number of
   envelopes in the manifest when the id is higher, with the function that a new task already uses, and says so in its
   result. `recovery.md` no longer runs `compose` for it: that call is refused as printed, and with the missing arguments it
   rewrites the manifest, loses the record of the steps that already ran and brings `push` back into a plan that must not
   push. The edges are an id that the number already covers, a gap in the ids, a manifest that is missing or has no number,
   and a plan with `commit_and_push: false`, whose list of steps and records stays byte for byte the same.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
7. Read a written document completely or say what was not read. In the outline a blank line between two bullets of the
   profiles, the metadata or the affected files no longer ends the list; the list ends at the next label, heading or
   paragraph, and a bullet that cannot be read is reported and not skipped. In a staged plan a sentence that only mentions
   "depends on" beside a plan id does not make the plan unreadable, while a declaration with two spaces, with a formatted
   label or with an id without its prefix is read or refused and never taken as "no dependency"; a refusal names the line.
   The edges are a blank line before the first bullet, two blank lines, a bullet with a continuation line, a list followed by
   a second list under another label, a dependency declared under another heading (refused as today), and an outline without
   a blank line, whose result does not change.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
8. Pass free text on unchanged, and tell a leaf only what it can do. The commands in the workflow documents that carry text
   from a person, a build, a reviewer or a plan title quote it the way § "Shell-safe free text in command templates" of
   `functional-review.md` states; the documents refer to that rule and do not repeat it. A test finds a command template
   that puts such a text in double quotes, or literal backticks inside double quotes, in the documents this plan lists. The
   step that settles an unclear change type tells the leaf to follow `detect-change-type.md` itself, because a leaf cannot
   dispatch. The table that chooses how a task is verified has a row for a task without a build and for a `resolve` that
   fails. The execute document names `worktree-executor-refresh` for a script or verb that the plan itself adds and the
   executor refuses. The edges are a title with backticks, with `$` and with a single quote.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer

Done when: a test in which a fix task's build is handed back as running and is red each time sees the task `blocked` after exactly `max_iterations` rounds, and the same test without the counted call sees no counter; a test shows that a `pending` owner is not counted; with a blocked task the guard does not permit a clean exit and the boundary refuses, and after the operator's recorded decision both let the phase end; no document tells the leaf to set a task `blocked` on a failed verification; a build with a skipped module does not close an owed task as a planned failure; a triage over planned failures and one regression creates one fix task, for the regression; an owed task cannot be closed as done without `--verification-complete`; a task with a missing-commit baseline and a task with an earlier failed step each close as done after a reset and a green run; several workers that need the target trees at once start one generation; a full test run in a fresh worktree leaves `git status` clean; each command line the changed documents print is parsed by the real parser in a test; a compile error in a planned test file closes the owed task as planned, and one that also names a production file goes to triage; the documented recovery of an overfull task on a plan that must not push leaves every step and every record as they were and only raises the number of envelopes; an outline with blank lines between its bullets gives the same deliverables as the one without; a plan whose text mentions "depends on PLAN-…" in a sentence is admitted, and one with a malformed declaration is refused with its line; the template of `pr create` passes a title with backticks, `$` and a single quote unchanged through a real shell; turning round the order of the "All owned" steps, dropping the stop at the limit and dropping the stop on a refused call each make a test fail; every refusal named above has a test that also shows nothing was written; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too, and a control for a new option or field is exempt).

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
- `compose` keeps its behaviour; only the recovery stops calling it.
- `phase-6-finalize/SKILL.md`, `branch-cleanup.md` and everything of the build server belong to PLAN-LB-232 and are not
  edited here.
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
- OBSERVED: `recovery.md` raises the number of envelopes by running `manage-execution-manifest compose --envelope-count {N}`
  again — read at `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/recovery.md` (`:63`). A missing
  `--commit-and-push` means true, and the manifest is written anew — read at
  `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py` (`:2874`,
  `:3570`). Run in a scratch clone with the three required arguments added: all step records were gone, `push` and both
  reviews were back in the list of a plan with `commit_and_push: false`. A new task raises the number with
  `_bump_manifest_envelope_count` — read at `_tasks_crud.py` (`:227`, `:395`).
- OBSERVED: a failure without a test identity always goes to triage — read at `execution.md` (`:477`). That a duplicate fix
  task follows was inferred, not run.
- OBSERVED: the lists of a deliverable are matched as bullets without a line between them, so a blank line ends them — read at
  `marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/_plan_parsing.py` § `_extract_metadata_block`,
  `_extract_profiles`. Run on seven shapes: a second profile and later files vanished without an error.
- OBSERVED: any line outside the dependency bullets that holds "depends on" and a plan id makes a plan `unreadable` — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py` § `_is_dependency_declaration`,
  `_stray_dependency_declaration`. Run: a declaration with two spaces, a formatted label or an id without its prefix read
  `absent`.
- OBSERVED: `create-pr.md` passes `--title "{pr_title}"`, `planning-outline.md` passes a person's feedback in double quotes, and
  `q-gate-validation.md` holds literal backticks inside double quotes — read at those files (`:349`, `:392`, `:884`).
- OBSERVED: `phase-3-outline/SKILL.md` (`:263`) and `outline-workflow-detail.md` § "Spawn Detection Agent" tell the running leaf
  to dispatch another agent, which it cannot.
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
  generation, the lost profile and the rewritten manifest with failing tests before changing code.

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
- OBSERVED: `uv.lock`
- OBSERVED: `.github/dependabot.yml`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/recovery.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-solution-outline/scripts/_plan_parsing.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/templates/plan-spec.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-3-outline/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-3-outline/standards/outline-workflow-detail.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/planning-outline.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/q-gate-validation.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/create-pr.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/adr-propose.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/lessons-capture.md`
- OBSERVED: `test/plan-marshall/manage-tasks/_manage_tasks_fixtures.py`
- OBSERVED: `test/plan-marshall/manage-solution-outline/test_plan_parsing.py`
- OBSERVED: `test/plan-marshall/script-shared/test_epic_spec_parser.py`
- OBSERVED: `test/plan-marshall/plan-orchestrator/test_orchestrator_corpus.py`

## Dependencies and Sequencing

- Depends on: PLAN-LB-229
- Overlaps with: none. PLAN-LB-232 shares no file with this plan, so both can run at the same time.
- Order: deliverable 1 before 2, and 4 before 6; the others are independent.
- Eight deliverables are the operator's upper limit for a leftover plan.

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
