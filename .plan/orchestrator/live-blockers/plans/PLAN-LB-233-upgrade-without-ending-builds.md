# PLAN-LB-233: The build server is upgraded without ending a build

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

## Deliverables

1. Accept an upgrade while the server builds. `upgrade` on a server that runs or holds builds hands it the request and answers
   at once that the upgrade is pending, with the builds it waits for; it does not block until they end. From then on the
   server starts no queued job, and it still takes new jobs and puts them in the queue. When the last running job has ended
   normally and its result is stored and answered, the server exits and the new version starts. The new version is the copy
   that lies beside the control script which was called, as today; no request to the server ever carries a path or a command
   for it. An idle server is upgraded at once, as today, and `--force` ends the builds and upgrades now, as today. The edges
   are several running jobs, only queued jobs, a job that runs into its own time limit during the pause, a submit that joins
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
   handover that no new server takes within the time the clients wait for one (deliverable 3) is void, and its jobs end as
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
   deferred, and its marker goes away when a later read shows the new version. A server whose version or counts are unknown,
   and one that does not know the request, is left alone as today. The documents that describe the refusal, the deferral and
   the restart (`manage-build-server/SKILL.md`, `build-server-client/SKILL.md`, `build-server.adoc` and the three sync
   documents) state the new behaviour once and link to it. The edges are a status read from an older server, a pending upgrade
   behind a long build, and two reconciles during one pending upgrade.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-documents:ref-documentation
   - Persona: implementer

Done when: with a real throwaway server that runs one build and holds two of different projects, `upgrade` returns before the running build has ended, that build ends with its own result, the two others keep their job ids and run on the new server in the order the old one would have used, each of the three builds has run exactly once, and the sessions that waited for them get the result without building in process; a build submitted during the pause and one submitted between the two servers run once; when the new version cannot start, the old server runs its queue on, and when nothing takes the handover, every waiting session builds in process once and a server started later runs none of those jobs; after a crash the open jobs are `killed` as before and none is taken up; a server that hangs and is killed by `stop`, and one killed from outside and started again, leave no process of their builds, while a process that got a recorded id is not touched; `status` names a pending upgrade and its builds; `reconcile_daemon` on a busy stale server leads to the new version without ending a build; an older server is refused as today; every refusal named above has a test that also shows nothing was changed; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable (a control and a pin of unchanged behaviour pass before the change too, and a control for a new option or field is exempt).

## Standing Constraints

- The order in which builds are admitted does not change, apart from the pause. An in-process build that starts in the seconds
  between the two servers may pass a queued one; the documents say so.
- `stop`, `drain` and `upgrade --force` keep what they do to the builds. `drain` does not become the new upgrade.
- No request over the socket can make a server start a program: the new version is resolved by the control script alone. The
  control verbs stay in the control skill, and the client skill gains none.
- Tests and experiments use their own home directory and never the running server, its socket or its files. A test ends only
  processes that it started itself.
- Records of an older version stay readable, and an older server that still runs is not misread.
- A pending upgrade never ends or shortens a build.
- Not part of this plan: a verb that cancels a single build, and holding back builds while memory is short.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

The code was read on the branch of PLAN-LB-232 at `0f2e71845`, before its merge, because that plan rewrites these places.
The first step of the run is to read them again on main.

- OBSERVED: `upgrade` refuses a server with running or queued builds, `builds_in_flight`, and otherwise sends `SIGTERM`, waits,
  escalates to `SIGKILL` and starts the new server — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py` § `_busy_upgrade_refusal`,
  `run_upgrade`.
- OBSERVED: a server that gets `SIGTERM` refuses new jobs and ends all of its own, running and queued — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` § `_submit`, `end_jobs`. There is no
  state in which it takes jobs and starts none.
- OBSERVED: at its start a server marks every job that has no end state as `killed` — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_journal.py` § `replay_on_restart`. The
  record of a job holds its spec and creation time, and not its place in the order.
- OBSERVED: the scheduler gives each submitted job a new id and arrival time, and the turn of the projects lives in memory
  alone — read at `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_scheduler.py` § `submit`,
  `admit_next`.
- OBSERVED: a lost server answers a `wait` as `degraded`, and the build wrapper then builds in process at once — read at
  `marketplace/bundles/plan-marshall/skills/build-server-client/scripts/build_server.py` § `run_wait` and
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py` § `_route_to_daemon`.
- OBSERVED: a build runs in its own session (`start_new_session`), so it outlives a server that is killed — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_supervisor.py` § `run_job`. That it then
  runs on was not run.
- OBSERVED: `reconcile_daemon` defers a busy server and gives the executor call 120 seconds, so an `upgrade` that waited for
  the builds would be cut off — read at `marketplace/targets/claude/reconcile_daemon.py` § `decide`, `_invoke_executor`.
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
- OBSERVED: `marketplace/targets/claude/reconcile_daemon.py`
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
- OBSERVED: `test/sync-harnesses/test_reconcile_daemon.py`

PLAN-LB-232 adds further test files for the busy upgrade, its refusal, the stopping server and the busy reconcile. They change
with this plan and join this list once 232 has landed.

## Dependencies and Sequencing

- Depends on: PLAN-LB-232
- Overlaps with: PLAN-LB-232 in the build server, its client side and `reconcile_daemon.py`, so this plan runs after it.
- Order: deliverable 2 and 3 before 1 is switched on, 5 last; 4 is independent.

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
