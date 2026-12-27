# PLAN-LB-232: The build server lets no build hang and none run on unseen, and a plan merges only what was checked

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-232.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

This is the final cleanup plan of the epic for the build server and for the last steps of a plan.

A build can run alone on the machine since PLAN-LB-229, so a job that the server never lets go of holds up every build and
not only its own directory: one failed write of a job record is enough. A second state is as bad: a server that is stopped
or upgraded while it builds leaves the build running without supervision, and an upgrade can end with no server at all.
Beside these two, a build can be killed only because the machine was busy, a dead build whose process id was given to
another process blocks its directory or the machine, nothing removes old job records, and the estimate mixes two builds
that differ only in their working directory.

At the end of a plan, the merge gate checks the local head and never compares it with the head of the pull request, two
plans that finish together break each other's update of the main checkout, a stop in the merge step leaves no record, and
the two review gates let some stated concerns pass.

## Deliverables

1. Let a build that the server cannot record hold up no other. A job leaves the running set when its build has ended, also
   when its result, its fate record or its duration cannot be stored. A client that waits for such a job gets an end state
   with the reason and never an endless `running`. An admitted job whose start cannot be stored is either started or ended,
   and the other jobs admitted in the same pass start in any case. The daemon log names each such fault. When the fault is
   over, builds go on without a restart of the daemon. The edges are a job that runs alone, a job that does not with a
   flagged one behind it, several jobs admitted in one pass of which one cannot be stored, a fault that ends while jobs
   wait, and a daemon start after a lost result. Two safeguards of the run-alone rule get the test they lack: the child of a
   server job passes over builds that only wait, and a daemon start drops the job records of the previous daemon.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Remove old job records. The daemon removes the record of an ended job after seven days, the window that its request audit
   already has, and the documents state that window in place of the hour that nothing keeps today. The pass runs outside the
   request path, at the start of the daemon after the history has been filled from the records, and again while the daemon
   runs for longer than a day. A `wait` for a removed job answers `not_found` as documented. A test fails when this pass or
   the existing pass over the request audit runs before the socket is bound; the second has no such test today. The edges
   are the first pass over more than twenty thousand records (requests are answered meanwhile), a history that is not filled
   yet or whose fill failed (nothing is removed), a queued or running job of any age (kept), a job that ends while the pass
   runs, and a record that cannot be read (left alone, the pass goes on).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Give an estimate to exactly one build, and the promises of the queue view a test. `--working-dir` and `--env` become part
   of the history key, so the same script in two packages of one repository has two estimates; the environment enters the
   key as a digest, because its values can be secret. A build without these flags keeps its key and its history. Tests
   cover what no test catches today: the order of the list when it is not the first project's turn, compared with the real
   scheduler; the local clock time, compared with the seconds; `status` saying that the in-process part is unknown; and a
   fault of the view that fails neither `submit` nor `wait`. The docstring in `_marshalld_audit.py` names `queue`.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
4. Stop and upgrade a busy server cleanly. On a stop signal the daemon admits nothing more, answers every waiting client at
   once with an end state or a named reason, ends each running job together with its whole process tree, records it as
   `killed` and exits within the window that `stop`, `drain` and `upgrade` wait for. No build runs on without a server, and
   no queued job starts during the shutdown. `upgrade` on a server that runs or holds builds changes nothing: it answers
   with its own reason, names the builds and the way to go on; `--force` ends them and upgrades. After an upgrade a server
   is always running, the new one or the old one, and the result says which. `reconcile_daemon` treats the new reason as
   deferred and not as failed. A forced `stop` no longer writes that the daemon died without a record. The edges are an idle
   server, a running job without and with a waiting client, a job queued behind a running one, a job that runs alone, a
   build that ignores the first signal, and a job submitted between the check of `upgrade` and its signal. Three states of
   the control script get the test they lack: `drain` of a dead daemon with stale files, a start over a process id that
   belongs to another program, and a live daemon whose socket is silent.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
5. Kill no build only because the machine is busy. The limit after which a build is stopped leaves twice the learned time,
   at most the documented maximum and never less than today; an explicit limit stays exactly as given. The limit of the
   daemon always lies above the build's own, also when the caller stated none, and the time a build spends waiting for its
   directory or for a build that runs alone does not count against either. So the build itself reports a timeout, with the
   step that hung. The learned value, the factor in `run_config.py`, the choice where a build runs, the announced Bash
   timeout and the CI waits keep their figures. The edges are a learned value close to the maximum, a build without a
   learned value, an explicit limit below the learned one, a build that waits longer than its own limit, and a build that
   really hangs.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
6. Recognise a dead build also when its process id was given away. Each record of a directory, a waiter and a server job
   stores the start time of its process beside the id, and both together decide whether it lives. A slot entry of a build
   without a server stores both as well, so the slot of a killed build is free at once and a dead waiter is never promoted.
   A record without a start time, and a system that does not offer one, are judged as today. The documents that describe the
   old rule are corrected: the docstring of `build_queue.py`, the sentence on "never both" in
   `parallelism-and-locking.adoc`, and the paragraph "One budget", which does not say that the daemon's slots and the
   in-process ones are counted apart. `test_two_plan_less_builds_of_one_directory_do_not_overlap` no longer fails now and
   then, and it still fails when the two builds overlap or the wait is not reported. The edges are a reused id at a
   directory, at a build that runs alone and at a waiter, a record written by an older version, and a process that cannot be
   read.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-documents:ref-documentation
   - Persona: implementer
7. Merge exactly the checked commit, and finish beside another plan. The provider read returns the head commit of the pull
   request, and the merge gate refuses with its own reason when it differs from the local head that all its other checks
   use, or cannot be read; the message names both commits and the way on. `switch-and-pull` repeats checkout and pull a
   bounded number of times when another git process was in the way; uncommitted changes and a missing base branch are
   reported at once. Each stop of the merge step records the step as failed with its reason and ends the finalize loop, so
   no later step archives a plan that is not merged. The gate offers the operator a waiver only when it lets the merge
   through, and otherwise names the steps that need a run. The edges are a local commit that was not pushed, a commit that
   someone else pushed, the merge queue and the direct route, two plans that update the main checkout at the same moment,
   and a waivable step beside one that is not.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer
8. Let no stated concern pass the review gates. In the runbook lane an acknowledgement that is negated by any word is none
   ("cannot be considered fixed in", "no part of it was fixed in"), an inline entry outside every group without a thread is
   an unread finding, a `<details>` inside a code span does not make a body unreadable, and a `Critical` group is counted
   once. In the full lifecycle a reply of a review bot in a resolved thread that does not acknowledge the fix becomes one
   pending finding, so triage decides on it, also when the time of the resolution is unknown; the same reply is not filed
   twice. The four places that wait for a review without naming a Bash timeout name it, and the test that guards such places
   covers them. The log command of the loadability check in `phase-6-finalize/SKILL.md`, which holds literal backticks inside
   double quotes, is safe to run. The edges are an acknowledgement, a reply that acknowledges and raises a new point, an edited first
   comment in a resolved thread, a person's reply (unchanged), and a second fetch.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture
   - Persona: implementer

Done when: with a store that refuses the result of a job that runs alone, and with one that refuses the status of one of several admitted jobs, later builds on both routes start without a daemon restart and the waiting client gets an end state; an ended job's record is gone after seven days and the estimates are unchanged, while an unfilled history keeps every record; two packages with the same script have separate estimates; a real daemon that is stopped with one running and one queued build exits within the window of `stop`, leaves no process of either build and answers the waiting client; `upgrade` on a busy daemon leaves the same daemon serving and its builds running, and with `--force` a new daemon answers a ping afterwards; a build that takes 1.8 times its learned time succeeds and one that hangs is stopped and reported by the build itself; a record whose process id belongs to a younger process blocks neither its directory nor the machine; the merge gate refuses a pull request head that differs from the local head on both routes; two `switch-and-pull` calls started together on one checkout both succeed in repeated runs; each stop of the merge step leaves a failed step record with its reason; each of the four texts named in deliverable 8 for the runbook gate has the stated result; a bot reply "still applies" in a resolved thread is one pending finding after two fetches; each of the behaviours that deliverables 1 to 4 name as untested has a test that fails when the behaviour is switched off; every refusal named above has a test that also shows nothing was written; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too, and a control for a new option or field is exempt).

## Standing Constraints

- **No code review on this plan (operator instruction: staged as the follow-up of a batch that runs without code
  review).** The pull request is created with `--label skip-bot-review` in the `ci pr create` call itself, after
  `ci repo label ensure --label skip-bot-review`. The run triggers no reviewer, by comment or otherwise, waits for none, and
  starts no quota or stall recovery. The required-reviewer list is empty for this plan: `review-gate` is called WITHOUT
  `--required-reviewer`, and a missing bot review is not a gap and not a reason to ask. Everything else of the merge gate
  stays: the build gate, green required checks, the lane's own self-review, and `review-gate` reporting
  `merge_allowed: true`. A comment that a bot or a person posts anyway is handled as usual.
- The order in which builds are admitted does not change, with and without a flagged build.
- Tests and experiments use their own home directory and never the running daemon, its socket or its files. A test ends only
  processes that it started itself.
- The removal of job records touches the journal directory only, never a log file.
- A record written by an older version stays readable, and an older daemon that is still running is not misread.
- The merge gate gets stricter only: nothing it refuses today is let through.
- The provider read keeps the same fields for GitHub and GitLab.
- Not part of this plan: a verb that cancels a single build, and holding back builds while memory is short.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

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
- OBSERVED: a stop signal only sets an event; no code ends the running jobs, and leaving `async with server` waits for the
  open requests — read at `marshalld.py` § `_serve_bound`. `run_upgrade` starts the new daemon although the drain has not
  ended — read at `manage_build_server.py` § `run_upgrade`. Run with throwaway daemons: a running build stayed alive without
  a server; with a waiting client the daemon exited only when the build ended; an upgrade with one running and one queued
  build returned `drain_did_not_exit`, started no new daemon, and the old one exited later, so none was left; the queued
  build started during the shutdown, ran on alone and was then recorded as `killed` while it was alive.
- OBSERVED: a learned limit is the stored duration times 1.25, without an upper bound when it is read — read at
  `marketplace/bundles/plan-marshall/skills/manage-run-config/scripts/run_config.py` § `timeout_resolve`; the build enforces
  it as wall-clock time — read at `_build_execute.py`. The client hands only an explicit limit to the daemon — read at
  `_build_execute_factory.py` (the `timeout=explicit_timeout` of the submit) — and without one the daemon uses its own
  default — read at `marshalld.py` § `_resolve_job_timeout`. `timeout_get` also serves the CI waits and the choice where a
  build runs.
- OBSERVED: a directory holder and a waiter live as long as their process id is in use by any process — read at
  `_build_directory_state.py` § `pid_alive`, `held_directories`, `waiter_is_live`. A slot entry is dead only when its plan
  directory is gone, or after twice the limit — read at
  `marketplace/bundles/plan-marshall/skills/manage-locks/scripts/build_queue.py` § `_prune_dead_active`,
  `validate_lock_queue`.
- OBSERVED: the flaky lock test fails in about 3 percent of runs, before and after PLAN-LB-229 — 9 of 300 and 8 of 300 runs in
  a scratch clone (`landings/PLAN-LB-229.md` L3-5).
  - verdict: corroborated | checked_at: 4675fd4f38c53da9207f973f2bc3d31a36afe184 | by: live-blockers/cleanup | rescoped: n/a | evidence: run by the landing review in a scratch clone at this commit: 9 of 300 runs failed, 8 of 300 at the parent
- OBSERVED: the provider read reports only whether the head of the pull request could be read, `merge_candidate_sha_resolved`,
  and the merge gate tests only that; every other check uses the local head — read at
  `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py` (`:3105`) and
  `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py` (`:1496`, `:2596`). A merge with two
  different heads was not run.
- OBSERVED: `switch-and-pull` runs checkout and pull once — read at
  `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/_cmd_switch_and_pull.py`. In a scratch clone, 13
  of 24 and 12 of 20 calls failed when two started at the same moment, with three different git messages; the lock message
  alone covers only a part of them.
- OBSERVED: the stops of the merge step say "log error and abort" or "STOP and return the error", and § "Mark Step Complete"
  has no branch for them — read at `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md`.
- OBSERVED: `post_resolution_followups` is written by the GitHub producer and read by no code and no workflow — search over the
  bundles and tests. The negation list of the runbook gate is `('not', 'never')`, and its badge table has no `critical` — read
  at `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` (`:3204`, `:3250`). The four results of
  the runbook gate were run on constructed bodies; no real body of the inline shape is known.
- HYPOTHESIS: the flaky lock test fails because the second thread sometimes arrives after the first has finished, so there is
  no wait to report — confirm/refute at the test (verify-at-outline). If the lock itself loses the wait, the lock is fixed.
- HYPOTHESIS: no reader needs a job record that is older than seven days, once the history is filled — confirm/refute at the
  callers of `Journal.get` and `samples_from_records` (verify-at-outline).
- HYPOTHESIS: the path that ends a job after its timeout can end it on shutdown as well — confirm/refute at
  `_marshalld_supervisor.py` (verify-at-outline).
- HYPOTHESIS: the wait of a build for its directory or for a build that runs alone can be told apart from its run time where
  the limits are enforced — confirm/refute at `_build_execute.py` and `_build_queue_slot.py` (verify-at-outline). If the
  daemon cannot see it, its limit gets an allowance of the longest possible wait.
- HYPOTHESIS: `mark-step-done` accepts `failed` for the merge step without breaking a rerun of it — confirm/refute at
  `manage-status` (verify-at-outline); if not, the outcome that a rerun accepts is used.
- HYPOTHESIS: an acknowledgement of a fix can be told from other replies with what the GitHub producer already recognises —
  confirm/refute at `_github_pr.py` (verify-at-outline). In doubt the reply is filed.
- Verify-first clause: reproduce the job that is never let go, the build that outlives its server, the upgrade that leaves no
  server, the reused process id, the merge of an unchecked head and the two colliding updates with failing tests before
  changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_supervisor.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_journal.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_history.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_audit.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md`
- OBSERVED: `marketplace/targets/claude/reconcile_daemon.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_directory_state.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_queue_slot.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/extension-api/standards/build-execution.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-locks/scripts/build_queue.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-locks/SKILL.md`
- OBSERVED: `doc/developer/build-architecture.adoc`
- OBSERVED: `doc/concepts/parallelism-and-locking.adoc`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-git/scripts/_cmd_switch_and_pull.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/pre_merge_gate.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-github/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-gitlab/scripts/gitlab_pr.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-pr-doctor/standards/automated-review-lifecycle.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/tools-integration-ci/standards/pr-review-operations.md`
- OBSERVED: `test/plan-marshall/build-server/test_run_alone_admission.py`
- OBSERVED: `test/plan-marshall/build-server/test_job_fate_reporting.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_journal.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_history.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_audit.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_lifecycle.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_supervisor.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_estimates.py`
- OBSERVED: `test/plan-marshall/build-server/test_queue_view.py`
- OBSERVED: `test/plan-marshall/build-server/test_queue_view_replies.py`
- OBSERVED: `test/plan-marshall/build-server/test_manage_build_server.py`
- OBSERVED: `test/plan-marshall/build-server/test_explicit_timeout_routing.py`
- OBSERVED: `test/sync-harnesses/test_reconcile_daemon.py`
- OBSERVED: `test/plan-marshall/script-shared/test_build_execute.py`
- OBSERVED: `test/plan-marshall/script-shared/test_build_queue_slot.py`
- OBSERVED: `test/plan-marshall/manage-locks/test_run_alone_acquire.py`
- OBSERVED: `test/plan-marshall/manage-locks/test_build_queue_stale_reap.py`
- OBSERVED: `test/plan-marshall/workflow-integration-git/test_cmd_switch_and_pull_pull_core.py`
- OBSERVED: `test/plan-marshall/workflow-integration-github/test_github_pr_fetch_findings.py`
- OBSERVED: `test/plan-marshall/workflow-integration-gitlab/test_gitlab_pr_core.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_pre_merge_gate.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_pre_merge_gate_waiver_remedy.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_lb55_merge_head_binding.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_step_records_facts_contract_records.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_review_wait_bash_timeout_statement.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_layout_partial.py`

## Dependencies and Sequencing

- Depends on: PLAN-LB-229
- Overlaps with: none. PLAN-LB-231 shares no file with this plan, so both can run at the same time.
- Order: deliverable 1 before 2 and 4, 4 before 5, 5 before 6; 3, 7 and 8 are independent.
- Eight deliverables are the operator's upper limit for a leftover plan. Deliverables 1 to 6 and 7 to 8 share no file, so
  the run can take them as two blocks.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-232-build-server-and-finish-cleanup.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
