# PLAN-LB-205: marshalld start reports ready only when the socket answers, and the audit and death records are bounded and complete

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-205-marshalld-start-readiness-and-audit-lifecycle.md` and is queued as one row file,
> `queue/PLAN-LB-205.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

`manage_build_server start` returns `running: true` the moment it has spawned the daemon, although the daemon binds
its socket and writes its pidfile only after its start-up work (log rotation, journal replay, and a synchronous
read-and-rewrite of the whole interaction-audit log). On one machine a 347 MB audit log, which nothing bounds at
runtime, kept the socket and pidfile absent for about a minute while `start` had already reported success, and a
daemon that had died earlier left no stop, crash or exit record at all. This plan makes `start` report ready only
when the socket answers a ping, bounds the audit log at runtime, moves its retention pass off the bind path,
records a daemon's death, and corrects `SKILL.md` where it contradicts the script.

## Deliverables

1. Make `start`, `install` and the start half of `upgrade` report readiness from the socket, not from the spawn.
   After spawning, the verb waits up to a stated bound for a ping to be answered and returns `running: true` only
   when it was; when the bound passes it returns an explicit `starting` state naming the bound it waited and never
   `running: true`. A `start` issued while an earlier daemon is still starting must neither spawn a second daemon nor
   remove the starting daemon's socket or pidfile. Consumer-visible fields with one criterion each: `running`, a new
   readiness state with its waited-bound, `already_running`, `pid`, and the `upgrade` payload's `running`,
   `drain_exited` and `already_running`; the edges are a daemon that answers at once, one that answers after the
   wait, one that never answers within the bound, a second `start` during the starting window, and a stale pidfile
   or socket left by a dead daemon.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Bound the interaction-audit log at runtime and take its retention pass off the bind path. A size-bounded rotation
   applies at append time, as `daemon.log` already has one at start, with the bound and the retained generation
   stated; the start-up retention pass no longer delays the bind (the socket is bound first, or the pass runs off
   the serving path) and neither pass loads the whole file into memory at once. The pass and the appender must
   not lose or interleave records while both run. Consumer-visible fields with one criterion each: the rotated
   generation's name and mode, the `logs` verb's read of a log that has rotated (it reads the current generation and
   states whether older records exist), and the retention figure the docs state; the edges are an empty log, a log
   below the bound, a log exactly at the bound, a log far above it at start, and an append that crosses the bound
   while retention is running.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Record a daemon's death and give `daemon.log` an author. Today nothing writes `daemon.log` and the daemon's
   stdio goes to the null device after the double fork, so an uncaught exception is lost; the daemon installs no
   signal handler and writes no lifecycle line, so a crash, an external kill or a clean exit leaves none; and
   `drain` of a daemon that is already down, like `start`'s stale-state cleanup, removes the socket and pidfile
   without recording that it did. The daemon writes its own uncaught-exception and exit record to `daemon.log` and a
   last lifecycle line on every exit it can observe; the control verbs, when they find a pidfile or socket whose
   daemon is dead with no exit record, write a lifecycle line naming what they cleaned up and that the death went
   unrecorded. Consumer-visible fields with one criterion each: the new lifecycle action names and their detail
   keys, the `daemon.log` line shape, and `status`'s `reason` for a dead daemon; the edges are a clean exit on
   SIGTERM, an uncaught exception, an external SIGKILL (which no handler can observe), a stale pidfile with a live
   but unrelated pid, and a down daemon with no state files.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
4. Correct `SKILL.md` and add the tests the operator named. The `config get|set|migrate` verbs exist in the script
   and in `--help`, so the "config — not exposed" section is removed and the sections that document the verbs stay;
   the state-layout table and the retention paragraph state what the code now does for `daemon.log`, rotation and
   retention; the `start` documentation states the readiness semantics; and the lifecycle section states that
   `upgrade` is the restart path when the daemon is down, because a drain of a down daemon is a no-op and the start
   half runs. No `restart` verb is added. The tests: a start-up test with a large audit log asserts that `start`
   returns `running: true` only once the socket answers a ping and reports `starting` otherwise, a rotation test
   asserts the size bound, and the death-record edges of deliverable 3 each have a test.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing, pm-documents:ref-documentation
   - Persona: module-tester

## Standing Constraints

- The daemon's socket protocol, the `ping` payload keys and the registry and journal formats do not change; a
  consumer written against today's `ping` keeps working.
- The audit log keeps its secrets discipline (no spec, command or env field) and its `0600` mode on every
  generation it writes.
- No record the audit log holds today is dropped by the new bound except through the stated rotation or retention.
- A readiness wait is bounded and its bound is reported; no verb blocks indefinitely on a daemon that never answers.
- The existing tests of the three scripts keep their meaning; a test whose assertion the new behaviour changes is
  rewritten with the reason stated, never deleted.

## Claim Labels

- OBSERVED: `_start_daemon` returns `running: True` straight after `_spawn_detached` and the lifecycle audit line,
  with no read of the socket — read at `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py`
  § `_start_daemon` (lines 648-677).
- OBSERVED: `Daemon.serve` runs `rotate_log`, `stale_socket_takeover`, journal replay and `_interaction_audit.gc()`
  before `asyncio.start_unix_server`, and writes the pidfile after the bind, so the socket and the pidfile are both
  absent for the whole of the start-up work — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` § `Daemon.serve` (lines 905-949).
- OBSERVED: `InteractionAudit.gc` reads the whole log through `read_text`, parses every record, and rewrites the file
  through `atomic_write_file`; `_append` has no size bound — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_audit.py` § `read_records_or_none`,
  `gc`, `_append` (lines 210-219, 339-396).
- OBSERVED: `_running_pid` reads only the pidfile, and `_start_daemon` calls `_cleanup_stale_state` (which unlinks
  the socket and the pidfile) whenever it finds no live pid — read at `manage_build_server.py` § `_running_pid`,
  `_cleanup_stale_state`, `_start_daemon` (lines 439-450, 656-669).
- OBSERVED: nothing writes `daemon.log`: `log_path()` has one call site, `rotate_log(log_path())` in `Daemon.serve`,
  and `double_fork` redirects descriptors 0-2 to the null device — read at `marshalld.py` § `rotate_log`, `double_fork`,
  `Daemon.serve` (lines 249-282, 908). `SKILL.md` line 110 documents the file as the daemon log.
- OBSERVED: the daemon installs no signal handler and appends no lifecycle line; `_append_lifecycle_audit` is called
  only from the control script, at the `start`, `stop`, `drain` and `upgrade` verbs — read at `manage_build_server.py`
  (lines 669, 712, 740, 790) and a content search of `marshalld.py` for `signal` and `lifecycle`.
- OBSERVED: `run_drain` with no live pid removes the socket and pidfile and returns without an audit line — read at
  `manage_build_server.py` § `run_drain` (lines 731-734).
- OBSERVED: `--help` lists `config` among the verbs, `SKILL.md` documents `config get|set|migrate` at its top
  sections and in the verb table, and the section "config — not exposed" at lines 448-454 says the script has no
  `config` verb.
- OBSERVED: `upgrade` on a down daemon drains as a no-op, starts the verified version and reports `drain_exited: true`
  — read at `manage_build_server.py` § `run_upgrade` (lines 750-789), so `upgrade` already serves as the restart when
  the daemon is down and only the docs fail to say so.
- HYPOTHESIS: the observed one-minute delay is the synchronous retention pass over the 347 MB log — confirm/refute by
  timing `InteractionAudit.gc` on a generated log of that size at `_marshalld_audit.py` § `gc` (verify-at-outline).
- HYPOTHESIS: the daemon observed down at the start of the session died from an external kill, an out-of-memory kill
  or an uncaught exception with its stdio on the null device, and the missing pidfile was removed by a later `drain`
  of the dead daemon — confirm/refute at `manage_build_server.py` § `run_drain` and `marshalld.py` § `double_fork`
  (verify-at-outline; the original evidence is gone, so the plan can only close the gap, not name the cause).
- Verify-first clause: settle at outline, by timing, whether the retention pass alone explains the start-up delay; if
  other pre-bind work (journal replay, imports) contributes, deliverable 1's readiness rule and deliverable 2's
  runtime bound stand unchanged and the pre-bind work is moved with the pass.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_audit.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md`
- OBSERVED: `test/plan-marshall/build-server/test_manage_build_server.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_audit.py`
- OBSERVED: `test/plan-marshall/build-server/test_marshalld_daemonize.py`
- HYPOTHESIS: `marketplace/targets/claude/reconcile_daemon.py` (verify-at-outline: reads the `upgrade` payload's `reason`; changes only if the new readiness state alters what it reads)

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none
- Adjacent to: `marketplace/bundles/plan-marshall/skills/build-server-client/` consumes the daemon's `ping` and stays
  untouched, because the `ping` payload does not change.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-205-marshalld-start-readiness-and-audit-lifecycle.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
