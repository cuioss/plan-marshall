# PLAN-LB-229: Any session can see the build queue with expected ends, and a build can ask to run alone

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-229.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

A session that waits for a build cannot learn who is building, who is ahead, or when its own build will start and end.
The build server reports two counts, gives a queued job no estimate, and estimates a running job from the mean of the last
twenty builds of the same build TOOL over all projects, failures included. Sessions of a consumer repository therefore
agree their builds by message and leave the server when it is busy.

Measured on this machine: over three days 771 of 1228 jobs waited, 337 of them longer than five minutes, 76 hours
together. Replayed over the successful builds of 60 seconds or more of 14 days, the present estimate is off by 61 percent
in the median; the median of earlier successful runs of the same command in the same repository is off by 6 percent, and
90 percent of those builds had such a run.

The server also treats all builds alike and runs two at once. Two heavy builds together, native-image builds above all,
have exhausted the memory of the machine, and the kernel then killed a build. Only the caller knows that a build is
heavy, so the caller says it in the build call.

## Deliverables

1. Estimate a build from its own history. The history key is the build tool's notation, the canonical repository root (all
   worktrees of one repository share it) and the command arguments; the plan id, the project directory and the timeout are
   not part of it. Only successful runs are recorded. The estimate is the median of the most recent samples, together with
   the number of samples, and there is none without a sample. The samples of the old per-tool keys are never used for an
   estimate. The history is filled once from the job records the server still holds, outside the request path and without
   delaying the socket, so that known commands have an estimate on the first day. The file stays bounded in keys and in
   samples per key. The edges are a command seen only in failed runs (no estimate), the same command in another repository
   (no estimate), two worktrees of one repository (shared), a run with no duration (not recorded), and an unreadable
   history file (no estimate, no failed request).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Add the flag `--no-parallel` to the `run` call that all build tools share. A build with the flag runs ALONE on the
   machine: it starts only when no other build runs, and while it runs no other build starts, flagged or not, over all
   repositories, all build tools and both routes, through the server and in process. The flag belongs to the one call: there
   is no project setting, no learned value and no detection from the command. A flagged build cannot be overtaken for ever:
   once it is its turn, no build that came later starts before it, the builds that already run finish, and then it starts;
   builds that came earlier go first. While it waits it holds no slot and no directory. An in-process build follows the same
   rule on both sides, as the flagged one and as the one that waits. Waiting does not count against the timeout of a build.
   A build whose wait bound ends does not run and names the build it waited for. A holder or a waiter whose process is gone
   blocks nobody. A server job that was admitted before the flagged build's turn finishes, its child included, although that
   child takes its directory lock later. The edges are a flagged build arriving while two others run (it waits for both), a
   build without the flag arriving while a flagged one runs and while one waits (it waits), free slots during a flagged build
   (they stay free), two flagged builds of two repositories, each pair of routes in both orders, a flagged build that is
   killed while it runs and while it waits, a flagged build and another one for the same directory (no deadlock), and the same
   build submitted with and without the flag (two different jobs).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Add a read-only daemon operation that lists every running and queued job in expected start order. Each row names the
   job id, the state, the repository, the worktree, the plan, the command, the time it has run or waited, its `no_parallel` value, and
   what it waits for. A running job has its expected remaining time; once it has run longer than its estimate it is `overdue` and no
   remaining time is stated. A queued job has its expected start and end, computed by applying the scheduler's own admission
   rule (slots, rotation over projects, one job per directory, a flagged job alone) to the expected ends, never by a second copy of that rule.
   An estimate is `n/a` when the job has no history, and a start or end is `n/a` when it depends on a job whose end is
   `n/a` or overdue. The timeout bound of the job is a separate field, the latest end, and never stands in for an estimate. Builds that
   run in process, outside the server, are listed from the per-directory locks and marked as such, with the same estimate
   rule; a server job whose child holds the lock is listed once. The edges are an empty queue, more free slots than jobs, two
   jobs for one directory, two projects taking turns, a slot cap lowered below the running count, an in-process holder of a
   queued job's directory, and an unreadable lock file (the list says that the in-process part is unknown).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
4. Make the view reachable from where sessions already are. `build_server queue` prints the list for any session, whether or
   not it submitted a job; `manage_build_server status` shows the same rows beside its counts. The replies of `submit` and
   `wait`, and the running hand-back of the build wrapper, carry the expected start and end of the caller's own job in its
   TOON and its JSON form, also while it is queued. The same
   replies and the final result of a build carry `no_parallel` (true or false) for that build, so a caller sees that its flag
   was applied; a daemon that does not report it reads `unknown`, never false. A build that waits because of a flagged build
   says so: the reply names that build and the reason, apart from a wait for a slot or for the directory, and `status` says
   whether a flagged build runs or is next. Times are given in seconds from now and as a local clock time. The
   existing field `eta` of a running job is the expected remaining time, or `n/a`, everywhere it appears. A daemon that is
   down and a daemon that predates the operation are each named as that, with the remedy, and never shown as an empty queue.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
5. Document the view and the flag once each and reference them: the verb, its fields, how an estimate is made, what `n/a`, `overdue` and the
   latest end mean, and that a session asks the view before it starts or waits for a long build; what `--no-parallel` guarantees, that a native
   build is called with it, and that it does not reach a build started without the build call. The status contract in the
   client skill, the operator skill and the concept page agree with the replies.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-documents:ref-asciidoc, pm-plugin-development:plugin-architecture
   - Persona: documenter

Done when: with two running and three queued jobs of two projects, a session that submitted none of them gets one list with all five in the order in which the scheduler then really admits them, shown by a test that compares the list with the admission of the real scheduler; the estimate of a job is the median of earlier successful runs of the same command in the same repository, and a test shows that a failed run, another repository and another command do not change it; a job without history reads `n/a`, so does every start that depends on it, and its latest end is still stated; a running job past its estimate reads `overdue`; an in-process build is listed exactly once and marked; `submit`, `wait` and the wrapper's running hand-back state the same expected end as the list at the same moment; a stopped daemon and an older daemon are named and not shown as an empty queue; no other build, flagged or not, runs at any moment while a build with `--no-parallel` runs, on any mix of the two routes, shown by tests that record the overlap of real child processes, with two unflagged builds that do overlap as the control; a flagged build starts although builds without the flag keep arriving; `no_parallel` has the same value in the list, in `status`, in the replies of `submit` and `wait`, in the running hand-back and in the final result, in TOON and in JSON, for a flagged and for an unflagged build on both routes, and a waiting build names the flagged build as the reason; every edge named above has a test; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too).

## Standing Constraints

- **No code review on this plan (operator instruction: staged on "run without code review").** The pull request is created
  with `--label skip-bot-review` in the `ci pr create` call itself, after `ci repo label ensure --label skip-bot-review`.
  The run triggers no reviewer, by comment or otherwise, waits for none, and starts no quota or stall recovery. The
  required-reviewer list is empty for this plan: `review-gate` is called WITHOUT `--required-reviewer`, and a missing bot
  review is not a gap and not a reason to ask. Everything else of the merge gate stays: the build gate, green required
  checks, the lane's own self-review, and `review-gate` reporting `merge_allowed: true`. A comment that a bot or a person
  posts anyway is handled as usual.
- The view changes nothing: it admits, reorders, cancels and restarts no job. The admission rule gains the flag and is
  otherwise unchanged; without a flagged build running or waiting on the machine the order of admission is the same as before.
- The flag is not part of the history key: it does not change how long a build takes.
- One reader and one writer hold the state of the flag for both routes; the server and the wrapper do not keep two.
- The commands appear in the reply only, never in the interaction audit, the work log or another log; those keep to the
  fields they write today. Text that comes from another checkout is made safe before it is printed, as `_waiting_on` does.
- A request never reads the directory of job records: it holds more than twenty thousand files.
- A fault while an estimate is made never fails a submit, a wait or a build; the estimate is then `n/a`.
- Tests use their own home directory and never the running daemon, its socket or its files.
- Out of scope: a verb that cancels a build, an admission rule that measures memory or recognises heavy builds by itself, timeouts that follow the machine
  load, and the clean-up of old job records.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

- OBSERVED: the estimate key is the third element of the command, the notation alone — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` § `_command_key` (`:1168`).
- OBSERVED: every terminal result records a duration, failures and timeouts too, and a missing duration counts as 0 — read
  at the same file (`:1027`).
- OBSERVED: a queued job's live status has `waiting_on` and `queued_seconds` and no estimate; a running job's `eta` is the
  expected total duration, not the time left — read at the same file § `_live_status` (`:714-744`).
- OBSERVED: the daemon answers `ping`, `submit` and `wait` only, and `ping` reports counts — read at the same file
  § `handle_request` and § `_ping` (`:500-545`).
- OBSERVED: the estimate is the mean of the last 20 samples, or none — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_journal.py` § `estimate_eta` (`:283`).
- OBSERVED: a job record holds the full command with `--command-args`, `--project-dir` and `--timeout`, the project path,
  the plan id and the result with its duration, so no new data is needed — read at a live record of the running daemon.
- OBSERVED: no caller runs the journal's own clean-up, so old records stay (`Journal.gc` is called from tests only) — read at
  the scripts of `manage-build-server`. A later clean-up must not take the history with it, so it stays in its own file.
- OBSERVED: admission takes the first job with a free directory, in turn over the projects, while a slot is free — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_scheduler.py` § `admit_next`.
- OBSERVED: a per-directory lock names the plan, the command arguments, the pid and the start time, and not the build
  tool; in-process builds and the children of server jobs both take it — read at
  `marketplace/bundles/plan-marshall/skills/manage-locks/scripts/build_queue.py` § `run_directory_acquire` (`:1311`) and
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_queue_slot.py` § `directory_lock` (`:561`).
- OBSERVED: the wrapper's TOON output drops every field that its list does not name — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_format.py` § `EXTRA_FIELDS`.
- OBSERVED: all build tools share one `run` parser, and the routed call hands its whole argument list to the server, which
  runs it again as a child; the child takes the per-directory lock itself — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_cli.py` § `add_run_subparser` and
  `_build_execute_factory.py` (`:1925-2055`).
- OBSERVED: a build passes the server when it is asked to, when the project is not registered, or when the server is down,
  so a flag that only the server knows would not hold — read at the routing audit of this machine and
  `_build_execute_factory.py`.
- HYPOTHESIS: every in-process build, plan-less ones included, already takes a per-directory lock in one machine-wide file,
  so "another build runs" can be read there together with the server's running set, and the flagged build needs one more
  record beside those locks, taken in one fixed order — confirm/refute at `_build_directory_state.py`, `_admit_ready`,
  `directory_lock` and `_held_directories` (verify-at-outline).
- HYPOTHESIS: no build starts another build through the wrapper and waits for it — confirm/refute at the outline
  (verify-at-outline). If one does, the inner build runs under the outer one's hold and never waits for a flagged build that
  waits for the outer one.
- HYPOTHESIS: the freshness check and the build record compare builds without regard to an unknown `run` flag —
  confirm/refute at `manage-tasks/scripts/_freshness_crosscheck.py` (verify-at-outline).
- HYPOTHESIS: an in-process build without the flag delays a server job only through its directory and takes no slot of the server —
  confirm/refute at `_admit_ready` and `_build_queue_slot.py` (verify-at-outline).
- HYPOTHESIS: the lock record can carry the build tool's notation without breaking a reader of an older record —
  confirm/refute at `_build_directory_state.py` and the callers of `directory_lock` (verify-at-outline). Without it the
  estimate of an in-process build is `n/a`.
- HYPOTHESIS: no caller computes with the present meaning of `eta` as a total duration — confirm/refute by a content search
  over the bundles (verify-at-outline).
- HYPOTHESIS: the wait bound a queued job has left is its bound counted from admission, so its latest end depends on the
  latest ends of the jobs ahead — confirm/refute at `_resolve_job_timeout` (`:860`) and the supervisor (verify-at-outline).
- HYPOTHESIS: a changed daemon and a new verb take effect only after the bundle sync, the executor regeneration and a
  daemon restart — confirm/refute at `manage_build_server upgrade` (verify-at-outline), and say so in the landing message. A session on an
  older install does not know the flag and starts its in-process builds beside a flagged one; the message says that too.
- Verify-first clause: reproduce the wrong estimate and the missing estimate of a queued job with failing tests before
  changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_journal.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_scheduler.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-server-client/scripts/build_server.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-server-client/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_directory_state.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_queue_slot.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_format.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_cli.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/extension-api/standards/build-api-reference.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-locks/scripts/build_queue.py`
- OBSERVED: `doc/concepts/build-server.adoc`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_journal.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_scheduler.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_server_client.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_server_protocol.py`
- OBSERVED: `test/plan-marshall/build-server/test_acceptance_status_toon.py`
- OBSERVED: `test/plan-marshall/build-server/test_manage_build_server.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_execute_routing.py`
- OBSERVED: `test/plan-marshall/script-shared/test_build_queue_slot.py`
- OBSERVED: `test/plan-marshall/script-shared/test_build_cli.py`
- OBSERVED: `test/plan-marshall/script-shared/test_build_execute_factory.py`
- OBSERVED: `test/plan-marshall/manage-locks/test_build_queue.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none in flight.
- Order: deliverables 1 and 2 before 3, because the view computes with both; 3 before 4, 4 before 5.
- Adjacent to: the consumer repository's own rules for agreeing builds by message are changed there, not by this plan; its
  rule of one heavy build at a time can become `--no-parallel` on those calls once this plan is installed.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-229-build-queue-view-with-eta.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
