# PLAN-LB-233: The build server is upgraded without ending a build, cancels a single build, and starts none while memory is short

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-233.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

Today an upgrade of a busy build server is either refused, or it ends the builds with `--force`. After this plan the server
accepts the upgrade at any time: the running builds end normally, the queue is paused, the new version starts, and it goes on
with the queue. No session notices more than a longer wait, and no build is ended or built twice.

One gap stays where a server is killed by force, because it hangs or because the operator asks for it: its builds run in
process groups of their own and go on unseen. This plan closes that gap as well.

Two features join it, because they change the same places. A build that nobody needs any more can be cancelled on its own,
without stopping the server and without hitting another session that waits for the same build. And no further build starts
while the machine is short of memory, whether it runs on the server or in process.

## Deliverables

1. Accept an upgrade while the server builds. `upgrade` on a server that runs or holds builds hands it the request and answers
   at once that the upgrade is pending, with the builds it waits for; it does not block until they end. From then on the
   server starts no queued job, and it still takes new jobs and puts them in the queue. When the last running job has ended
   normally and its result is stored and answered, the server exits and the new version starts. The new version is the copy
   that lies beside the control script which was called, as today; no request to the server ever carries a path or a command
   for it. An idle server is upgraded at once, as today, and `--force` ends the builds and upgrades now, as today. A live
   server that does not answer, or does not say how many builds it has, no longer counts as idle: without `--force` nothing
   is changed, and the answer has its own reason and names `--force`.
   The edges are several running jobs, only queued jobs, a job that runs into its own time limit during the pause, a submit that joins
   a running job, a second `upgrade` while one is pending (the newest version wins and only one server starts), `stop`,
   `drain` and `--force` while one is pending, a new version that is missing or cannot start (the old server goes on with its
   queue if it still runs), whatever carries out the pending upgrade being killed (the old server goes on with its queue and
   says so in `daemon.log`), and an older server that does not know the request (refused as today with `builds_in_flight`).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Carry the queue over. The jobs that were queued when the old server exits are handed over by name, and the new server takes
   them with their job id, their arrival time and their order, including whose project's turn it is and a build that runs
   alone. It checks each one again against the registration before it takes it; one that no longer passes ends with a named
   reason. Only jobs that were handed over are taken: after a crash or a kill every open job is `killed`, as today. A
   submit whose record cannot be written is refused by name and leaves nothing in the queue; today its session builds in
   process while the server builds the same job later.
   A handover that no new server takes within the time the clients wait for one (deliverable 3) is void, and its jobs end as
   `killed`, so a server started an hour later builds nothing that nobody waits for. The edges are an empty queue, two
   projects with several jobs each, a job whose worktree or registration is gone, a handover that cannot be written (the
   server does not exit and goes on with its queue) or cannot be read, a kill between the handover and the start, and a
   second start that finds the same handover (no job runs twice).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Let the waiting sessions wait through the change of servers. Today a session whose `wait` loses the server builds in process
   at once, so a job that was carried over would be built twice. While a handover is announced, `submit` and `wait` try again
   for a bounded time and then go on with the same job id. Without an announced handover they fall back at once, as today, so
   a server that is only down costs no session any time. The seconds between the two servers count as no degraded build in
   the fallback record. The edges are a session that waits for a running job and gets its result before the exit, one that
   waits for a queued job, a submit between the two servers, a new server that does not come (the session builds in process
   once the bound has passed, and its job is void), a session with an older client, and a new version with another protocol
   version, which older sessions cannot talk to: the queue is then not carried over, and `upgrade` waits until the queued
   builds have run too or is refused as today.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
4. Leave no build behind when a server is killed. When `stop` or `upgrade` ends a server with `SIGKILL`, it also ends the
   process groups of that server's running jobs, and a server that starts after a crash or a kill ends those that are still
   alive before it records their jobs as `killed`. A group is ended only when the process id AND the start time that were
   recorded for the job match; in doubt nothing is ended and the log names the job. The result of `stop` and `upgrade` names
   the builds that were ended this way. The edges are a hanging server with one and with several running jobs, a build that
   ignores the first signal, a process id that was given to another program, a job that had just ended, a job whose process
   was never recorded, and a build that runs in process beside the server (untouched).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
5. Show a pending upgrade and use it. `status` and `build_server queue` say that an upgrade is pending and which builds it waits
   for, and the expected starts of the queued builds take the pause into account. `reconcile_daemon` asks for the upgrade of a
   busy stale server that knows the request, in place of only noting that it is owed; it reports a pending upgrade as
   deferred, and its marker goes away when a later read shows the new version. A server is stale also when the code at its own
   path has changed since it started: in this repository it runs from the source tree, both paths are then the same, and
   today `status` and the reconcile call it current after every merge. A server whose version or counts are unknown,
   and one that does not know the request, is left alone as today. The documents that describe the refusal, the deferral and
   the restart (`manage-build-server/SKILL.md`, `build-server-client/SKILL.md`, `build-server.adoc` and the three sync
   documents) state the new behaviour once and link to it. The edges are a status read from an older server, a pending upgrade
   behind a long build, and two reconciles during one pending upgrade.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-documents:ref-documentation
   - Persona: implementer
6. Cancel a single build. `build_server cancel --job-id ID` ends one job of the server: a queued job leaves the queue and never
   starts, a running one is ended with its whole process group, the way a stopping server ends its jobs. Every session that
   waits for the job is answered at once with `killed` and the reason `cancelled`, and none of them builds in process instead.
   The message says that the build was cancelled, and not that it was killed from outside. The slot and the directory are free
   once the process group is gone, the next build then starts, and the run adds nothing to the learned times. Identical
   submits share one job, so a cancel could hit somebody else: the server counts the submits that stand behind a job, and it
   refuses a job that more than one submit stands behind, and a job of another working tree than the caller's, each with its
   own reason and with nothing changed. `--force` cancels such a job all the same; the documents reserve it for the operator.
   The count may be too high, because a session that submits its own build again is counted twice, and never too low. The
   edges are a job that has just ended (its result stands and the reply says so), an unknown job id, a second cancel, a cancel
   while the child still waits for its directory or its slot, an identical submit while the cancelled build still ends (it
   gets a new job and does not join the ending one), the last running build being cancelled while an upgrade is pending (the
   upgrade goes on), a queued job cancelled before the handover (it is not handed over, and the counts of the others are), an
   in-process build (refused by name, because it is no job of the server), and an older server that does not know the request.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
7. Start no further build while memory is short. A build starts only while the memory that the machine has available is above a
   reserve. The rule holds for the jobs of the server and for the builds in process, which are asked at the per-directory lock
   that every one of them passes, and both read it through one function. It never stops the last one: when no other build of
   the machine runs, the next build starts whatever the memory says, so nothing can wait for ever. A build that started less
   than a minute ago has not taken its memory yet, so each of those adds one more reserve to what must be available; five
   builds that arrive together therefore do not all start on the same reading. A build that is held back keeps its place, and
   no later one passes it. `status`, `queue` and a waiting session name the reason `memory` with the available and the required
   amount. A build in process shares the wait bound of the directory lock, and when that bound ends on memory alone it starts;
   it does not fail. The reserve is one machine-wide setting beside the slot cap: a tenth of the machine's memory when nothing
   is set, `config set` changes it without a restart, and `0` turns the rule off. Where the available memory cannot be read
   (another system than Linux, an unreadable source), nothing is held back and `status` says that the rule is not in effect.
   A running build is never ended for memory. The edges are the child of an admitted job (not asked again), a build that runs
   alone, a build held back by memory and by its directory at once, memory that comes back without a build ending, an invalid
   setting, a queue file that cannot be written, and a pending upgrade.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-documents:ref-documentation
   - Persona: implementer

Done when: with a real throwaway server that runs one build and holds two of different projects, `upgrade` returns before the running build has ended, that build ends with its own result, the two others keep their job ids and run on the new server in the order the old one would have used, each of the three builds has run exactly once, and the sessions that waited for them get the result without building in process; a build submitted during the pause and one submitted between the two servers run once; when the new version cannot start, the old server runs its queue on, and when nothing takes the handover, every waiting session builds in process once and a server started later runs none of those jobs; after a crash the open jobs are `killed` as before and none is taken up; a server that hangs and is killed by `stop`, and one killed from outside and started again, leave no process of their builds, while a process that got a recorded id is not touched; `status` names a pending upgrade and its builds; `reconcile_daemon` on a busy stale server leads to the new version without ending a build; an older server is refused as today; a live server that does not answer keeps its builds until `--force`; a submit whose record cannot be written is built exactly once, by its session; after the code at the path of a running server has changed, `status` names the server as stale and `reconcile_daemon` upgrades it; of two running and one queued build, `cancel` ends exactly the named one, leaves no process of it, frees its place for the next, and gives its waiting session `killed` with the reason `cancelled` without a build in process, and the same call on a job with two submits or of another tree is refused until `--force`; with a given memory reading below the reserve and one build running, neither a server job nor an in-process build starts, both name `memory`, both start in their order once the reading is above it, one starts at once when no other build runs, and of five builds that arrive together only as many start as the reading allows with the reserve of each new one; every refusal named above has a test that also shows nothing was changed; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too, and a control for a new option or field is exempt).

## Standing Constraints

- The order in which builds are admitted does not change, apart from the pause; a lack of memory delays a start and changes no
  order. An in-process build that starts in the seconds between the two servers may pass a queued one; the documents say so.
- `stop`, `drain` and `upgrade --force` keep what they do to the builds. `drain` does not become the new upgrade.
- No request over the socket can make a server start a program: the new version is resolved by the control script alone. The
  verbs that control the server stay in the control skill. The client skill gains `cancel` and nothing else, because a
  session needs it for its own build; it acts on one job and never on the server.
- Tests and experiments use their own home directory and never the running server, its socket or its files. A test ends only
  processes that it started itself. The memory reading is given to the code under test, and no test uses up memory.
- Records of an older version stay readable, and an older server that still runs is not misread.
- A pending upgrade never ends or shortens a build.
- Not part of this plan: cancelling a build in process, ending a running build because memory is short, and learning how much
  memory a build needs.
- The whole `verify` runs green before the pull request is opened: it type-checks the test tree, which `quality-gate` does
  not. New test files can move the ratio that `test_conftest_loader_contract.py` bounds; its bounds are then set by the
  measured ratio.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

The code was read on main at `b3d451678`, the merge of PLAN-LB-232, which rewrote these places.

- OBSERVED: `upgrade` refuses a server with running or queued builds, `builds_in_flight`, and otherwise sends `SIGTERM`, waits,
  escalates to `SIGKILL` and starts the new server — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py` § `_busy_upgrade_refusal`,
  `run_upgrade`.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: manage_build_server.py:1155 _busy_upgrade_refusal and :1223 run_upgrade: builds_in_flight, SIGTERM through run_drain, SIGKILL, _start_daemon
- OBSERVED: a server that gets `SIGTERM` refuses new jobs and ends all of its own, running and queued — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` § `_submit`, `end_jobs`. There is no
  state in which it takes jobs and starts none.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: marshalld.py:1590 stop_admitting and :1597 end_jobs: queued jobs get killed, running ones are ended; only a stopping server refuses a submit
- OBSERVED: at its start a server marks every job that has no end state as `killed` — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_journal.py` § `replay_on_restart`. The
  record of a job holds its spec and creation time, and not its place in the order.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: _marshalld_journal.py:197 replay_on_restart marks every entry without an end state killed
- OBSERVED: the scheduler gives each submitted job a new id and arrival time, and the turn of the projects lives in memory
  alone — read at `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_scheduler.py` § `submit`,
  `admit_next`.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: _marshalld_scheduler.py:215 submit sets a new uuid and arrival; :257 admit_next keeps the rotation in memory
- OBSERVED: a lost server answers a `wait` as `degraded`, and the build wrapper then builds in process at once — read at
  `marketplace/bundles/plan-marshall/skills/build-server-client/scripts/build_server.py` § `run_wait` and
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py` § `_route_to_daemon`.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: build_server.py:650 run_wait answers degraded on OSError or FrameError; _build_execute_factory.py:1404 _route_to_daemon returns None and the reason at once
- OBSERVED: a build runs in its own session (`start_new_session`), so it outlives a server that is killed — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_supervisor.py` § `run_job`. That it then
  runs on was not run.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: _marshalld_supervisor.py:765 start_new_session
- OBSERVED: `reconcile_daemon` defers a busy server and gives the executor call 120 seconds, so an `upgrade` that waited for
  the builds would be cut off — read at `marketplace/targets/claude/reconcile_daemon.py` § `decide`, `_invoke_executor`.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: reconcile_daemon.py:78 and :85: builds_in_flight is deferred, _EXECUTOR_TIMEOUT_SECONDS is 120
- OBSERVED: the server answers `ping`, `submit`, `wait` and `queue`; the only event that ends a running job is one for all jobs
  together, and a job whose task is cancelled kills its process group — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` § `handle_request`, `_execute`,
  `end_jobs` and `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_supervisor.py` § `run_job`.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: marshalld.py:619-629 answers ping, submit, wait and queue; :1597 end_jobs sets one stop event for all jobs
- OBSERVED: an identical submit gets the id of the job that is queued or runs, and nothing counts how many joined it — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_scheduler.py` § `submit`.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: _marshalld_scheduler.py:236 returns the id of the job with the same fingerprint and counts nothing
- OBSERVED: a `killed` answer is an end state, so the build wrapper returns it and does not build in process; the client gives
  every `killed` job the message "externally killed" — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py` § `_route_to_daemon` and
  `marketplace/bundles/plan-marshall/skills/build-server-client/scripts/build_server.py` § `_render_job_status`.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: _build_execute_factory.py:1404 returns every status outside the live ones as the result; build_server.py:117 has one message for every killed job
- OBSERVED: only a successful run adds to the learned times — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` § `_record_duration`.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: marshalld.py:1059 _record_duration returns unless the status is success
- OBSERVED: every build in process, with a plan or without one, and the child of every server job pass the per-directory
  acquire, which already applies the run-alone rule of the whole machine and tells such a child apart by its job — read at
  `marketplace/bundles/plan-marshall/skills/manage-locks/scripts/build_queue.py` § `run_directory_acquire` and
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_queue_slot.py` § `directory_lock`. At the end of
  its wait bound a build fails with `DirectoryBusy` today.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: build_queue.py:1396 run_directory_acquire applies lone_block and finds own_job by job id; _build_queue_slot.py:641 directory_lock raises DirectoryBusy at the bound
- OBSERVED: the slot cap has its one machine-wide home, its reader and its writer in
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_machine_config.py` § `resolve_max_slots`,
  `write_max_slots`, and the server reads it again on every submit. A search of the bundles found no place that reads the
  memory of the machine.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: _machine_config.py:272 and :709; git grep for meminfo, MemAvailable, virtual_memory and SC_AVPHYS over marketplace finds nothing
- OBSERVED: a server that does not answer, or reports no counts, is drained by an `upgrade` without `--force` — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py` § `_busy_upgrade_refusal`. The
  document and a test of PLAN-LB-232 state it on purpose; both change with this plan.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: manage_build_server.py:1163-1169 returns None for no answer, a non-ok answer and absent counts; run_upgrade then drains
- OBSERVED: a submit puts the job in the queue before it writes the record, outside any guard — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` § `_submit`.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: marshalld.py:786 scheduler.submit before :788 journal.record_spec, no guard around either
- OBSERVED: `binary_diverges` compares two paths and `VERSION` is a constant, so a server started before a merge reads as
  current — read at `manage_build_server.py` § `run_status` and `reconcile_daemon.py` § `decide`, and seen on the live server
  of this machine: started before the merge of PLAN-LB-232, `binary_diverges: false` after it.
  - verdict: corroborated | checked_at: b3d4516783ebbef2e71d4b492f66bc42df97675c | by: live-blockers/cleanup | rescoped: n/a | evidence: manage_build_server.py:1424 compares two paths; marshalld.py:120 VERSION is 1; live server started 2026-12-27 12:33, merge pulled 23:44, binary_diverges false
- HYPOTHESIS: `MemAvailable` and `MemTotal` of `/proc/meminfo` are a good enough reading, without a new dependency —
  confirm/refute in the new function in `_build_directory_state.py` or beside it (verify-at-outline).
- HYPOTHESIS: a tenth of the memory and one minute fit the builds of this repository. How much memory a build takes was not
  measured; the run measures the peak of one full verify, states it in its report, and changes the two figures when it speaks
  against them (verify-at-outline).
- HYPOTHESIS: the expected starts of the queue view can say "not known" for a build that memory holds back, because nobody knows
  when memory comes back — confirm/refute at `_marshalld_queue_view.py` § `queue_rows` (verify-at-outline).
- HYPOTHESIS: a digest of the server's own modules, taken at its start and reported by `ping`, tells changed code at the same
  path — confirm/refute at `marshalld.py` § `handle_request` (verify-at-outline). A server that reports none is of unknown
  age, not current.
- HYPOTHESIS: a detached process of the control script can carry out the pending upgrade, and the server can tell that it is
  gone — confirm/refute at `manage_build_server.py` § `_spawn_detached` and `_start_daemon` (verify-at-outline). Another form
  is fine when it keeps the constraint on programs started over the socket.
- HYPOTHESIS: the server can record the process id and start time of a job's group when it starts the build, with the
  identity that `_build_directory_state.py` already offers — confirm/refute at `_marshalld_supervisor.py` § `run_job` and
  `_build_directory_state.py` § `process_identity` (verify-at-outline).
- HYPOTHESIS: the time a new server needs until it answers fits into a bound that sessions can wait, about the 30 seconds of the
  readiness wait — confirm/refute at `manage_build_server.py` § `_READINESS_WAIT_SECONDS` (verify-at-outline).
- HYPOTHESIS: the expected starts of the queue view can show the pause with a scheduler copy that admits nothing until the last
  running build has ended — confirm/refute at `_marshalld_queue_view.py` (verify-at-outline).
- Verify-first clause: reproduce the queued job that a restart ends, the session that builds a job a second time after the
  server is gone, and the build that outlives a killed server with failing tests before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_journal.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_scheduler.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_supervisor.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_queue_view.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-server-client/scripts/build_server.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-server-client/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_directory_state.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_queue_slot.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_machine_config.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-locks/scripts/build_queue.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-locks/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-locks/standards/machine-global-config-scope-audit.md`
- OBSERVED: `marketplace/targets/claude/reconcile_daemon.py`
- OBSERVED: `doc/user/parallelism-and-locking.adoc`
- OBSERVED: `doc/user/configuration.adoc`
- OBSERVED: `doc/concepts/build-server.adoc`
- OBSERVED: `.claude/skills/sync-harnesses/SKILL.md`
- OBSERVED: `.claude/skills/apply-changes/SKILL.md`
- OBSERVED: `.claude/skills/finalize-step-sync-plugin-cache/SKILL.md`
- OBSERVED: `test/plan-marshall/build-server/test_manage_build_server.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_journal.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_scheduler.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_lifecycle.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_supervisor.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_server_client.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_execute_routing.py`
- OBSERVED: `test/plan-marshall/build-server/test_queue_view.py`
- OBSERVED: `test/plan-marshall/build-server/test_queue_view_in_process.py`
- OBSERVED: `test/plan-marshall/build-server/test_run_alone_admission.py`
- OBSERVED: `test/plan-marshall/build-server/test_acceptance_idempotent_submit.py`
- OBSERVED: `test/plan-marshall/manage-locks/test_run_alone_acquire.py`
- OBSERVED: `test/plan-marshall/script-shared/test_build_queue_slot.py`
- OBSERVED: `test/plan-marshall/script-shared/test_machine_config.py`
- OBSERVED: `test/plan-marshall/build-server/_real_server.py`
- OBSERVED: `test/plan-marshall/build-server/test_upgrade_of_a_busy_server.py`
- OBSERVED: `test/plan-marshall/build-server/test_upgrade_refusal.py`
- OBSERVED: `test/plan-marshall/build-server/test_stop_ends_the_builds.py`
- OBSERVED: `test/plan-marshall/build-server/test_shutdown_of_the_jobs.py`
- OBSERVED: `test/plan-marshall/build-server/test_stopping_server_client.py`
- OBSERVED: `test/plan-marshall/build-server/test_cancelled_job_process_tree.py`
- OBSERVED: `test/plan-marshall/build-server/test_control_script_states.py`
- OBSERVED: `test/plan-marshall/build-server/test_job_fate_reporting.py`
- OBSERVED: `test/plan-marshall/build-server/test_queue_view_replies.py`
- OBSERVED: `test/plan-marshall/script-shared/test_conftest_loader_contract.py`
- OBSERVED: `test/sync-harnesses/test_reconcile_daemon.py`
- OBSERVED: `test/sync-harnesses/test_reconcile_daemon_busy_upgrade.py`
- OBSERVED: `test/sync-harnesses/test_reconcile_daemon_killed_old_server.py`

## Dependencies and Sequencing

- Depends on: PLAN-LB-232
- Overlaps with: none. PLAN-LB-232, which it shares the build server with, has landed.
- Order: 4 first, because 6 ends a process group in the same way; 2 and 3 before 1 is switched on; then 6 and 7, which need
  nothing of the upgrade; 5 last, because it states all of it in the documents.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-233-upgrade-without-ending-builds.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
