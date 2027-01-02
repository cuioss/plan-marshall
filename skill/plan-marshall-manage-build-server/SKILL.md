---
name: plan-marshall-manage-build-server
description: Operator control surface for the marshalld build server — enrol/drop a project in the machine-global registry (the opt-in enable signal and anti-laundering wall), manage the daemon lifecycle (start, stop, drain, status, install, upgrade) version-pinned to the verified bundle copy, read/set/migrate the machine-global build-slot cap and read/set the memory reserve held in machine-config.json, and inspect the daemon's per-project interaction-audit log (read-only)
mode: script-executor
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: manage-build-server
---

# Manage Build Server Skill

The operator's control surface for `marshalld`, the machine-global plan-marshall
build server. This skill is `script-deterministic` — every verb is a deterministic
executor script call, no LLM judgement. It owns three responsibilities: **project
enrolment** (the opt-in registry), the **daemon lifecycle** (start/stop/drain/
status/install/upgrade), and the **machine-global build settings**, the build-slot
cap and the memory reserve (`config get`/`set`/`migrate`). Build *consumption*
(submit/wait/queue/cancel/ping/preflight) lives in
the separate `build-server-client` skill — this skill never submits work.

`marshalld` is strictly opt-in: **registration IS the enable signal.** There is no
config knob that turns the daemon on and nothing git-tracked that does. A project
is served by the daemon only after an operator runs `register` here; an
unregistered project's builds never touch the daemon or its socket and behave
byte-identically to a machine with no build server.

That statement is about the **enable signal** specifically. The build-slot cap and the
memory reserve DO have a machine-wide setting — reached through the `config` verbs
below and stored in the machine-global `machine-config.json` — but it is host state, so
still nothing git-tracked, and it governs how many builds run at once and when one more
may start, never whether the daemon serves a project.

## Enforcement

> **Base contract**: See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for shared enforcement rules, TOON output format, and error-response patterns.

**Execution mode**: Run the control verbs via the executor; parse the TOON output for `status` / `running` and route accordingly.

**Prohibited actions:**
- Do not read, write, or mutate the machine-global `registry.json`, the daemon socket, or the pidfile directly — every mutation goes through the script API so the registry's atomic write + audit-line invariant holds.
- Do not hand-edit the machine-global `machine-config.json` either — `config set` and `config migrate` are its only writers, and they serialize on one `O_EXCL` guard file so `migrate`'s "is the cap unset?" check and its write cannot be separated by a concurrent writer.
- Do not invent script arguments not listed in the **Canonical invocations** section below.
- Do not add daemon lifecycle logic to any other skill — this skill is the single owner of start/stop/drain/register/unregister. `marshall-steward` carries a read-only status pointer only.

**Constraints:**
- This skill is **user-invocable ONLY**. It MUST NEVER be resolved into a dispatch's `skills[]` (see the anti-laundering wall below).
- `register` / `unregister` mutate only `registry.json` (plus its audit line) — never source, never `.plan/` plan state.

## The anti-laundering wall (S1)

`register` and `unregister` are the operator-interactivity wall for the build
server. Registration is a deliberate, human-driven enrolment action — so it lives
ONLY in this user-invocable control skill and is NEVER reachable from a dispatched
agent's `skills[]`. A plan cannot enrol itself onto the served set, and the daemon
never *resolves* what to run: it **verifies** every submit positionally against the
project's existing registration (executor path inside the verified tree, notation
allowlist, argument schema) and refuses anything off-template. The interpreter is
NOT part of that registration — no registration field holds one. `command[0]` is
checked daemon-wide as an argv shape: against an explicit interpreter pin when the
caller supplies one (exact path or basename), and with no pin — what the shipped
daemon runs — only as a bare canonical `python3` / `python` name carrying no path
separator, so the daemon resolves the binary from its own server-side `PATH`
rather than following a client-supplied location such as `/tmp/x/python3`. That
is defence-in-depth on argv shape; the containment boundary remains the owner-only
socket (`0600` inside a `0700` state dir). The
control surface (enrolment) and the consumption surface (`build-server-client`
submit/wait) are deliberately split across two skills so enrolment can never be
laundered through a build dispatch.

## Default registration scope

`register` populates each project's scope fields so a plain enrolment yields a
routable project rather than an inert empty-scope entry. When `--container` /
`--notation` are omitted, registration stores canonical defaults:

- **`notation_allowlist`** — the routable build notations (Maven, Gradle, npm,
  Python), derived from the single source of truth shared with the daemon's
  build-routing seam, so a build tool that is routable is default-allowlisted
  from the same edit.
- **`worktree_containers`** — the canonical worktree location every plan uses,
  `<root>/.plan/local/worktrees`.

Re-running `register` is the **repair path** for an already-registered project
whose scope is empty: it backfills the missing defaults without hand-editing
`registry.json`. Per-field precedence is explicit CLI value > existing non-empty
stored value > computed default, so re-registration is idempotent — it backfills
empty fields, preserves any deliberately-customised non-empty values, and lets an
explicit `--container` / `--notation` override both the stored value and the
default.

## Platform constraint (WSL2)

`marshalld` requires a POSIX runtime (Unix domain sockets, `fork`/`setsid`
double-forking, `ppid==1` re-parenting). Supported platforms are macOS and Linux;
on Windows, plan-marshall runs exclusively inside WSL2 with the entire runtime
in-distro. One distro is one machine: each distro has its own `~/.plan-marshall/`,
registry, and daemon, and `wsl --shutdown` / reboot / idle timeout stops the
daemon (a `down` status is routine on Windows — the init preflight re-asks). The
full statement lives in `doc/user/install-claude.adoc` § Prerequisites — see there,
not duplicated here.

## Daemon state layout

All daemon state lives under the machine-global home root
(`~/.plan-marshall/marshalld/`, overridable via `PLAN_MARSHALL_HOME`), created
`0700`:

| Path | Contents |
|------|----------|
| `socket` | Unix domain socket (`0600`, owner-only) |
| `daemon.pid` | Running daemon pid |
| `daemon.starting` | Readiness marker: the starting daemon's pid, present only until the socket is bound and the pidfile written |
| `daemon.log` | The daemon's own log (`0600`): `started` / `signal` / `exit` / `uncaught_exception` / `start_refused` JSON lines, and the lines of an upgrade (`upgrade_pending`, `upgrade_cancelled`, `handed_over`, `handover_not_written`, `handover_taken`, `handover_void`, `handover_not_removed`), of a cancelled job (`job_cancelled`) and of builds a killed server left behind (`builds_ended_after_kill`, `build_left_running`). Rotated to `daemon.log.1` past an 8 MiB cap |
| `handover.json` | The queue a server hands to the version that replaces it (`0600`); written before the old server exits, marked as taken by the new one, and removed once that one serves. See **Upgrading a server that builds** |
| `registry.json` | Machine-global project registry (`0600`) |
| `machine-config.json` | Machine-global build configuration — the single home of the build-slot cap and the memory reserve (`0600`); written only by `config set` / `config migrate`, serialized on a `machine-config.json.lock` guard |
| `registry-audit.log` | Append-only registration audit |
| `lifecycle-audit.log` | Append-only start/stop/drain/install/upgrade audit, plus the daemon's own `daemon_exit` / `daemon_uncaught_exception` / `daemon_start_refused` lines and the control verbs' `stale_state_cleaned` lines |
| `interaction-audit.log` | Append-only per-request interaction audit (`0600`); bounded at runtime — rotated to `interaction-audit.log.1` past an 8 MiB cap and pruned by the seven-day retention pass |
| `interaction-audit.log.1` | The single retained rotated interaction-audit generation (`0600`) |
| `journal/` | Durable job specs and results, one file per job. The record of an ended job is removed seven days after the job ended; a queued or running job keeps its record |
| `build-history.json` | Durations of recent successful builds (`0600`), which the estimates of the queue view rest on; filled once from the journal when it is first created, and bounded in builds and in runs per build. A build that names a working directory or an environment has runs of its own, and of the environment only a digest is kept |

Per-job build logs are **not** machine-global: each routed job's log is written
inside the submitting project's own tree, at
`.plan/local/marshalld/job-logs/{job_id}.log` — a machine-local tier the project
already ignores, so the log is removed with the worktree it belongs to and a
consumer that may read only the project can open the `log_file` a build result
names. A tree that cannot hold the log fails the job as `log_file_failed`; there
is no fall-back to this directory. The directory and every component the daemon
creates under it are `0700`; the file is `0600`.

The daemon **never sweeps** these logs and applies no size cap. A plan worktree's
logs die with the worktree, and the only place they accumulate is a main checkout
that routes builds itself; a sweep there could delete a log another session is
still streaming into, and a cap would truncate the evidence a failed result
points at. Removing old logs is the operator's call, per project.

The **interaction audit** is a central append-only log — the natural third
sibling of `registry-audit.log` and `lifecycle-audit.log` — which answers "who
asked the daemon to do what, and how did it turn out?". It carries two record
kinds, discriminated by an explicit `kind` field:

| `kind` | Written when | Fields |
|--------|--------------|--------|
| `interaction` | Every request the daemon dispatches (`ping` / `submit` / `wait` / `queue` / `cancel` / `upgrade` / `handover`) | `op`, `project_root`, `plan_id`, `job_id`, `request_status`, `timestamp` (plus a non-secret `reason`) |
| `job_fate` | A job terminalizes — after the journal records its result, and once per job the restart replay forces to `killed` | `job_id`, `fate`, `project_root`, `plan_id`, `timestamp` |

`request_status` is the **request's** response status (e.g. `queued` for an
accepted submit) — it is deliberately not called `outcome`, because it says
nothing about how the job itself ended. `fate` is the **job's** terminal status
(`success` / `failure` / `timeout` / `killed`); a fate the daemon cannot
substantiate is recorded and rendered as `unknown`, never a terminal value and
never `queued`.

The fate is emitted into this log rather than resolved by a read-time join
against the journal, so the `logs` verb reads one file and a fate never depends
on a job record that is still there. Both stores keep an entry for seven days:
the record of an ended job in `journal/`, and an audit record (which the 8 MiB
size rotation can retire sooner). No record of either kind ever carries a secret-bearing
spec field — a fate record's attribution copies only `project_root` and `plan_id`
out of the stored spec.

The log is bounded twice over. **At append time** it rotates to the single
retained generation `interaction-audit.log.1` once the current generation passes
an **8 MiB** cap, exactly as `daemon.log` rotates to `daemon.log.1`. **At daemon
start** a retention pass streams records older than the **seven-day** window out
of the current generation; it runs OFF the bind path (as a background task after
the socket is bound and the pidfile written), so a large log never delays the
daemon coming up. Both passes stream line by line rather than loading the whole
file, and the retention pass and the appender share a lock so neither loses nor
interleaves records while both run. The `logs` verb reads the CURRENT generation
and reports `older_generations_exist: true` when `interaction-audit.log.1` is
present, so an empty or short current tail is never read as "nothing older
happened".

## Lifecycle operations

- **start** — launch the daemon detached, **version-pinned** to the copy of
  `marshalld` co-located with this control skill (the verified bundle / plugin-cache
  version, never a project-local executor an attacker could tamper with — S5).
  Refuses to launch a second daemon when one is already live (idempotent). It
  reports `running: true` **only once the socket answers a `ping`**: after spawning
  it waits up to a stated bound (`readiness_wait_seconds`) for a reply, and when
  the bound passes it returns `readiness: starting` with `running: false` — never
  `running: true` on a socket nothing probed. A second `start` issued while a
  daemon is still starting neither spawns a second daemon nor removes the
  starting daemon's socket or pidfile; it waits on the `daemon.starting` marker.
- **stop** (forced kill) — send `SIGTERM`, then escalate to `SIGKILL` after a grace
  window, then remove the socket and pidfile. Use `stop` when the daemon is wedged.
  `forced` says whether the `SIGKILL` was needed. A server that is killed cannot end
  its builds, so the verb ends the process groups of that server's running jobs
  itself, as `upgrade` does when it has to kill the old server, and names them in
  `killed_builds`. A group is ended only when the process id and the start time
  recorded for the job both match; in doubt nothing is ended and the log names the job.
  A group whose first process is gone while others of it live is such a doubt
  (`leader_gone`).
- **drain** (graceful) — request a graceful shutdown (`SIGTERM`) and wait for the
  daemon to exit on its own, never escalating to `SIGKILL`. Prefer `drain` for
  planned restarts. What the daemon does with its builds on either verb is in
  **A server that stops** below.

  Both verbs signal only a build server. A pidfile whose pid is alive but belongs to
  another program (the `stale_pid` state of `status`) gets no signal: the verb
  removes the stale socket and pidfile and answers `was_running: false` with
  `reason: stale_pid` and the `pid` it found. While a server is being started, or another
  control verb starts or stops one, there may be none to signal: the verb then changes
  nothing and answers `was_running: false` with `reason: server_changing`. Run it again.

  `stop` signals a running server only while no other control verb can start one, because
  the builds it ends after a kill could otherwise be those of a new server. It waits up to
  35 seconds for the other verb. After that it changes nothing and answers `status: error`
  with the reason `server_changing`. Run it again.
- **status** — ping the daemon over its socket and report the running version, the
  daemon's in-flight / queued job counts — reported as `unknown` when the daemon
  did not send them (a daemon pinned to a copy predating the counts extension
  omits both keys), **never** coerced to `0`, which would render it as idle —
  the build-slot cap the **running** daemon is applying (`max_slots`) together
  with its `max_slots_source`, both taken from the ping and never re-resolved
  locally (a local resolve answers what a *fresh* daemon would apply, a different
  question), and the binary the **running process** is
  actually executing (`running_binary_path`, read from the live process) alongside
  the resolve-now path a fresh start would launch (`resolved_binary_path`).
  `binary_diverges` flags a stale daemon — one still executing an older pinned copy
  after a plugin-cache bump — and an undeterminable running provenance is reported
  as `unknown`, **never** the resolved-now path (S5, D4). `code_changed` and `stale`
  say whether the server is the present code (see **A stale server** below), and
  `upgrade` with `upgrade_waits_for` shows an upgrade the server has accepted and
  carries out when its builds have ended. A daemon predating the
  cap-reporting extension sends neither cap field, so both render `unknown`, and a
  degraded source (`invalid` / `unreadable`) additionally gets a
  `max_slots_warning` line naming the fallback being admitted against. Reports
  `down` with a named `reason` when unreachable: `no_pidfile` (nothing claims to
  be running), `dead` (the pidfile's pid is not alive), `stale_pid` (the
  pidfile's pid is alive but is not a `marshalld` process — a reused pid), or
  `unreachable` (a live daemon pid whose socket does not answer). Also reports
  whether the caller's project is registered. Beside the counts it shows the queue
  view: `queue_view: listed` with the `builds` rows, `in_process`, and
  `no_parallel_state` and `no_parallel_build`, which say whether a build that runs alone
  runs or is next. A daemon that predates the view answers `queue_view: unsupported`, and
  one that is down or stops answering after the ping `queue_view: unreachable`; both carry
  the remedy in `queue_view_message` and no `builds`. The rows and their fields are those of
  [`build_server queue`](../build-server-client/SKILL.md#the-queue-view--who-builds-who-is-ahead-and-until-when).
- **install** — idempotent version-pinned start (a no-op when already running).
- **upgrade** — replace the running daemon by the verified version (S7). An idle
  server is drained and the new one started. A server that runs or holds builds is
  handed the request and ends none of them: the verb answers at once with
  `upgrade: pending` — see **Upgrading a server that builds** below, which also
  states the answers that leave the server as it is. `upgrade --force` ends the
  builds and upgrades now. `ended_builds` names the jobs that the
  stopping server ended — those of a forced upgrade, and a job that was submitted
  after the verb had looked. `serving` says which server serves afterwards:
  `new`, `old`, or `none`, and `pid` is its process id. `old` is only ever a server
  that got no signal. An old server that was told to stop and outlives the drain
  window is killed, whether it still answers or not (`old_daemon_killed: true`):
  it takes no build and would exit later, so the new one is started in its place
  and the result is `serving: new`. The kill goes only to a pid that still is the
  build server: when another program has the pid by then, it gets no signal, the
  old server counts as exited (`drain_exited: true`, `old_daemon_killed: false`)
  and the new one is started. When it cannot be ended, no server is started
  (`readiness: not_started`) and the result is `serving: none`.
  Reports the two fields that can carry a **failed** upgrade: `drain_exited`
  (whether the old daemon actually exited within the drain grace window — an
  upgrade with nothing to drain reports `true`; beside a `false`,
  `old_daemon_killed` says whether it was ended afterwards) and `already_running`
  (whether the start half found a daemon up that is not the new one, which for an
  upgrade is a failure, not an idempotent no-op, because the version it was to start
  does not serve; a daemon that another process started in place of the old one from
  the same code is the new one). A caller gates on `status`, which is `error` whenever no new server took
  over, rather than on the word `success` alone. The failure payload carries
  the full shared error shape — `error` (the machine-readable code) and `message`
  (what failed, in words) per `ref-workflow-architecture/standards/manage-contract.md`
  — alongside `reason`, which `reconcile_daemon` reads. `error` and `reason` always
  carry the same value, drawn from the closed set `builds_in_flight`,
  `server_state_unknown` and `new_version_cannot_start` (the server was not touched;
  **Upgrading a server that builds** states each), `server_changing` (another control verb
  starts or stops a server, so the server was not touched, forced or not; run it again), `drain_did_not_exit`
  (the old daemon outlived the drain grace window and could not be ended after it;
  `serving: none`),
  `already_running_after_drain` (the start half found a daemon up that is not known to
  run the new code) and `no_server_after_upgrade` (the old daemon is gone and
  the new one does not answer; `serving: none`). Its `running` is the
  start half's readiness verdict — true only once the new daemon answered a ping —
  with `readiness` and `readiness_wait_seconds` beside it. That makes `upgrade` the
  restart path when the daemon is down: a drain of a down daemon is a no-op and the
  start half runs.

### Upgrading a server that builds

`upgrade` without `--force` never ends or shortens a build the server reports, with one
exception: a build that an idle server accepts in the moment between the answer that it
has none and its `SIGTERM` is ended with that server and named in `ended_builds`. What the
verb does depends on what the server answers:

| The server | Answer of `upgrade` | What changes |
|------------|---------------------|--------------|
| reports no running and no queued build | the drain-and-start result | the new version serves |
| runs or holds builds, and knows the request | `status: success`, `upgrade: pending`, `serving: old`, with `waits_for`, `carrier_pid` and `replaced_pending_upgrade` | see below |
| has an upgrade pending, and its last build has ended | the same answer; without `carrier_pid` when the server has already handed its queue over | this upgrade replaces the pending one, or nothing when the queue is already handed over |
| runs or holds builds, and does not know the request or has another protocol version | `status: error`, reason `builds_in_flight`, with the counts and the `builds` of the server | nothing |
| is alive and does not answer, or does not report its counts | `status: error`, reason `server_state_unknown` | nothing |
| runs or holds builds, and the new version is missing or does not load | `status: error`, reason `new_version_cannot_start` | nothing |

**A pending upgrade.** From the answer on the server starts no queued job that can
be handed over. It still takes new jobs and puts them in the queue. The builds named
in `waits_for` end normally: the running ones, and a queued job that one of its
sessions would build in process as soon as it loses the server, which therefore runs
on this server first. When the last of them has its result stored and answered, the
server writes the queued jobs to `handover.json` beside its socket and exits, and the
new version starts and takes them with their job ids, their arrival times and their
order, including whose project's turn it is. It checks each job against the
registration again; one that no longer passes, or whose directory is gone, ends as
`killed` with the reason `not_taken_over` and the cause in `refusal`. A session that
waits for a job waits through the change and gets the result of the same job id, so no
build runs twice.

The new version is the copy beside the control script that was called. A detached
process of that script carries the upgrade out; the server is told its process id
and start time and which server is meant, so no request over the socket names a path or
a command, and a server that came meanwhile does not leave for an upgrade of the one
before it. A second `upgrade` while one is pending replaces it
(`replaced_pending_upgrade: true`): the newest wins and one server starts.

**When it does not go through.** The server takes the upgrade back and goes on with
its queue when the carrying process is gone — it exits when the new version no
longer loads — or when the handover cannot be written. `daemon.log` says so as
`upgrade_cancelled` with the reason `carrier_gone` or `handover_not_written`. When a handover that
could not be written cannot be removed either, the server builds none of the jobs it had queued: they
end as `killed` with the reason `handover_void`, and it goes on with the jobs that come later. `stop`, `drain`
and `upgrade --force` do to a server with a pending upgrade what they do to any
other. A `stop` or a `drain` that comes before the new version is being started also
takes a written handover back: no new version starts, and the sessions of the queued jobs
build in process, as after any server that is down. One that comes while the new server is
being started answers `server_changing`. When either verb cannot remove the handover file, or
another process that is writing the file may put it back, it answers `status: error` with the reason `handover_not_removed`: the process that carries
the upgrade may still start a server, so run the verb again. A handover that no server takes
within 40 seconds is void, and so is one whose taker ended before it served: its jobs end as
`killed` with the reason `handover_void`, the sessions that waited build in process once,
and a server started later builds none of them. The same holds for a handover file that the
new server cannot open or that holds no JSON object: `daemon.log` then has a `handover_void`
line with the reason `unreadable`, the name of the file and the jobs that end that way. They are
those of `handover-waiting.json`, the list of its waiting jobs that the old server writes before the
handover, and that the new server removes before it takes one. A job that this list does not name may
have run already: it ends as after a crash, and no session builds it again. A job gets the reason
`handover_void` only when no later server can build it too. When its result cannot be stored, the
server first marks the handover as void; when that fails as well, the job ends as `killed` without
a reason, and no session builds it in process. A new server that cannot note which jobs it took,
or cannot remove the handover for certain, logs `handover_not_removed` and goes on. As long as that
holds, a job from the handover whose start cannot be stored, or of which the journal holds no
record, does not start: its record would not say `running` while it builds, and a server that starts after a kill would find the handover and that
record and send the session to build the job again. The job ends under the same rule as `killed`
with the reason `handover_void`, `daemon.log` has a `handover_void` line with the reason
`start_not_stored`, the job and the fault, and its slot and its directory are free for the next
job. Its end makes the server try again to store the results it kept in memory, as the end of a
built job does. After a crash or a kill nothing is handed
over, and every open job is `killed`.

**Who builds a job when the time runs out.** A session that has waited its whole time and the
new server that is about to serve both want the same job. The first of them to say so in the
handover file has it: the server says that it builds the jobs before it opens its socket, and
the session says that it gave up before it builds in process. A server that comes second
builds none of the jobs, and they end as `killed` with the reason `handover_void`. A session
that waits for a job and comes second asks the server on for as long as its process lives, however
long that server pauses, and builds in process only when the process is gone. The server removes the
handover file once it serves. Before that it writes the jobs it took and its own process to
`handover-jobs.json`, so this holds also for a server that stops answering later. A session whose
submit got no answer stops asking after a limit. It does not build in process either, and reports
that the submit is not confirmed; see
[how a session waits through a change of servers](../build-server-client/SKILL.md#waiting-through-a-change-of-servers).

**What shows it.** `status` and [`build_server queue`](../build-server-client/SKILL.md#the-queue-view--who-builds-who-is-ahead-and-until-when)
report `upgrade: pending` with `upgrade_waits_for`, and the expected start of a kept
job is the end of the last build the upgrade waits for. `upgrade` is `none` without
one and `unknown` from a server that predates the request.

**An in-process build may pass a queued one.** In the seconds between the two
servers nothing admits, so a build that starts in process then is not held back by a
job that waits in the handover.

### A stale server

`status` reports `stale: true` for a server that is not the present code, for
either of two reasons: `binary_diverges` (it runs another copy than a fresh start
would launch) and `code_changed` (the code at its own path changed after it
started, which is the case in a checkout that runs the server from its source
tree). The server takes a digest of its code when it starts and reports it on `ping`
together with the directories it was taken of; `status` compares it with the files there
now, also when the control script is another copy. A server that does not report both is of
unknown age, and so is one with a file that cannot be read: `code_changed` and `stale` are
`unknown`, never `false`.

The digest covers every plan-marshall module the server runs: all Python files of its own
directory and of the shared build modules, and in the other skills each module that the
server or the queue code imports (`build_queue.py` of `manage-locks`, which the server loads
only when it first needs it). A changed, an added or a removed module makes the server stale;
a change in a file that it does not run does not. A server that reports only the first two
directories is compared by those.

### A server that stops

On `SIGTERM` or `SIGINT` — sent by `stop`, `drain`, `upgrade` of an idle server and
`upgrade --force` — the daemon takes no more jobs: a submit is refused with the reason
`daemon_stopping`, and no queued job starts. Every job gets the end state `killed`
with the reason `daemon_shutdown`, in its record and in the answer to each client
that waits for it. A queued job gets it at once. A running job gets it when its
build has ended: the whole process group of the build receives `SIGTERM` and, when
it is not empty after six seconds, `SIGKILL`. A job that has still not ended half a
second later is cancelled, which kills its process group at once, and it is recorded
as `killed` all the same. Six seconds is longer than the five the build wrapper gives
its own build. After them the daemon needs at most two seconds more — for the jobs,
for the cancelled ones, for the answers and for the connections it then closes — so
its longest shutdown takes eight seconds and ends two seconds before the ten that
`stop` waits. The daemon has therefore recorded its jobs, answered its clients and
exited before `stop` would kill it, and no build runs on without a server.

**Crash recovery.** A crashed daemon leaves a stale socket and pidfile; the next
`start` liveness-probes the recorded pid and, finding it dead, cleans the stale
state and binds fresh. A daemon restart replays the journal: terminal results
survive, and any job that was in flight when the daemon died is marked `killed`
(never silently resumed). Before it records them, the starting daemon ends the
builds of those jobs that are still alive, under the same identity check as `stop`,
so no build runs on without a server. A build that runs in process beside the server
is no job of it and is not touched. **Log rotation** is automatic — `daemon.log` rotates to
`daemon.log.1` once it passes its 8 MiB cap, so daemon logging never grows
unbounded.

**Old job records.** The daemon removes the record of a job that ended more than
seven days ago. The pass runs in the background, never while a request is answered:
once after a start, when the socket is bound and the build history has taken the
durations out of the records, and then once a day. A history that could not be
filled keeps every record. A record that cannot be read is left alone, and a `wait`
for a removed job answers `not_found`. The estimates of the queue view rest on
`build-history.json`, so they do not change when a record goes.

**A job record that cannot be stored.** A job leaves the running set when its build
has ended, also when the journal, the audit or the history refuses the write (a full
disk, an I/O error), so it holds back neither its directory nor, when it ran alone,
the machine. `daemon.log` names the job and the fault as `job_result_not_stored`,
`job_fate_not_stored` or `job_duration_not_stored`. A result that could not be stored
is kept in memory: a `wait` for the job answers its end state with the fault in
`store_fault`, and the daemon stores it when a later job ends and the write works
again. A daemon that restarts before that reads the job as `killed`. A journal that
holds no readable record of the job has stored nothing either: the result is kept
in the same way, and the `job_result_not_stored` line carries `reason: no_record`
where a refused write carries `reason: write_failed`. A job whose
start could not be stored (`job_start_not_stored`) starts all the same, as do the
other jobs admitted with it. The one exception is a job that the server took from a
handover it could not end for certain (`handover_not_removed`): see
[Upgrading a server that builds](#upgrading-a-server-that-builds).

**Death records.** The double fork sends the daemon's stdio to the null device, so
the daemon writes its own trace to `daemon.log` — JSON lines
`{"timestamp", "event", ...}` for `started`, `signal`, `exit`,
`uncaught_exception` and `start_refused` — and a matching lifecycle-audit action
(`daemon_exit`, `daemon_uncaught_exception`, `daemon_start_refused`). A clean
`SIGTERM` leaves a `signal` line then an `exit` line; an uncaught exception leaves
an `uncaught_exception` line. An external `SIGKILL` is a death no handler can
observe, so the control verb that later finds the dead daemon's pidfile or socket
with no exit record writes a `stale_state_cleaned` lifecycle line naming what it
removed (`removed`) and that `death_recorded` is `false`. A daemon that `stop`
itself had to kill is recorded by the `stop` line with `forced: true` and gets no
such line.

## What the daemon runs at once, and where

Admission has four rules, and they answer different questions:

- **The machine-global slot cap** (below) — how many jobs the daemon runs at once,
  over every registered project. The cap is one value for the whole machine; the
  daemon and the builds that run in process each count their own builds against it
  (see **One cap, two counts** below).
- **The per-directory rule** — at most one job per project DIRECTORY. Two builds
  of one worktree write the same `target/`, so running them together produces
  false failures from the shared output tree; the scheduler therefore skips a
  queued job whose directory already has a running job (or a live in-process
  holder) and admits the next eligible job instead. Within a project, order stays
  FIFO; a job blocked on its directory never holds up a job for another directory
  queued behind it, and the per-project round-robin is unchanged.
- **The run-alone rule** — whether a build shares the machine at all. A job submitted
  with `--no-parallel` is admitted only when no other build runs, and nothing else is
  admitted while it runs or once it is its turn, so free slots stay free. Without such
  a build the rule changes nothing. What it guarantees is stated at
  [`build-api-reference.md` § Running alone](../extension-api/standards/build-api-reference.md#running-alone---no-parallel).
- **The memory rule** — whether the machine has room for one more build. A job that
  would run beside another build is admitted only while the available memory is above
  the reserve; it keeps its place meanwhile, and no later job passes it (see
  [The memory reserve](#the-memory-reserve)).

The serialisation key of the per-directory rule is the job's own directory — the canonicalised
`project_path` — NOT the registry's `canonical_root` the fairness queue uses: the
main checkout and each of its worktrees are separate keys, so two worktrees can
build in parallel while one worktree never builds twice at once. A second job for a
busy directory waits and says so: the submit reports `queued_behind`, `wait` reports
`queued` with `waiting_on` and `queued_seconds`, and the in-process leg holds the
same lock (directory first, then slot) so a routed and an in-process build of one
directory block each other too.

## The machine-global build-slot cap

`build.queue.max_slots` has exactly one home: the machine-global
`machine-config.json` in the daemon state dir, beside `registry.json`. Both
consumers that must agree resolve it through one shared, **cwd-independent**
function — the daemon's scheduler and the in-process admission
(`plan-marshall:manage-locks:build_queue`) — because both apply it to builds of
every repository on the machine. A cap read per caller from that caller's own
repository is a cap two callers can disagree on.

**One cap, two counts.** The cap is one value, and two counters apply it, each to
its own builds:

- The **daemon's scheduler** counts the jobs it has admitted, in memory, and admits
  no more than `max_slots` of them. It does not read the slot entries of
  `build-queue.json`.
- The **slot entries** of `build-queue.json` (`active` / `waiting`) count the builds
  that run in process for a real plan, and admit no more than `max_slots` of them.
  A plan-less build (`NO_PLAN`) takes no slot entry. The child of a daemon job runs
  the in-process leg, so a job for a real plan holds a slot entry as well as its
  place in the scheduler; a plan-less job holds only the latter.

Neither counter sees the other's builds. With the daemon serving and other builds
running in process beside it, more than `max_slots` builds can therefore run on the
machine: up to `max_slots` jobs of the daemon, up to `max_slots` in-process builds
of plans, and any number of plan-less in-process builds of different directories.
What the two routes do share through `build-queue.json` is the per-directory lock,
the run-alone rule and the memory rule.

Cwd independence is the point, not a side effect: the daemon double-forks and
`chdir('/')`, so a cwd-relative walk-up finds no repository at all, and a per-repo
cap would silently degrade to the default — indistinguishable from a deliberately
configured `5`.

### Every resolution names its source

The cap is never reported as a bare integer, because the value alone cannot
distinguish a configured `5` from a fallback `5`. Every resolution carries a
`max_slots_source` drawn from this closed, total set, plus a `max_slots_detail`
explaining any non-nominal one:

| `max_slots_source` | Meaning | Value applied |
|--------------------|---------|---------------|
| `machine_config` | `build.queue.max_slots` holds a positive int (a `bool` is rejected although it is an `int` subclass) | the configured value |
| `default` | The file or the key is absent — nothing is configured, which is a legitimate state | `5` |
| `invalid` | The key IS present but holds a non-int, a `bool`, or a non-positive int | `5`; `detail` names the offending value |
| `unreadable` | The file exists but could not be read or parsed, or does not hold a JSON object | `5`; `detail` names the error |

`invalid` and `unreadable` are deliberately NOT collapsed into `default`: the file
exists and holds something, so a cap may well be configured there and merely
unreachable or mistyped. `config set` is the verb that repairs either; `config
migrate` refuses on both rather than overwriting one.

### The daemon reports the cap it is applying

`ping` carries `max_slots` and `max_slots_source`, plus `max_slots_detail` when
that source is not `machine_config`. `status` renders those daemon-reported values
and never substitutes a local resolve — a local resolve answers "what would a
*fresh* daemon apply", a different question. Only `status`, `pid` and `version` are
guaranteed on a ping: a daemon pinned to a copy predating the cap fields answers
without them, and both then render `unknown` rather than a plausible substitute.

**The cap is re-resolved per submit.** The daemon resolves it when it starts and
again on every submit, applying the result to its scheduler — so a `config set`
takes effect on the next submitted build with **no restart required**. `config set`
says so in its returned `note`.

### `config migrate` outcomes

`migrate` moves a repository's lingering `build.queue.max_slots` to its
machine-global home in one step. The machine-global write happens FIRST,
deliberately: if the repository edit then fails, the recoverable state is "the value
is machine-wide, the key is still present", which a re-run completes. The reverse
order would delete the operator's only record of the value before it was stored
anywhere.

| `outcome` | `status` | What changed |
|-----------|----------|--------------|
| `nothing_to_migrate` | `success` | Nothing. The repository carries no per-repo key (the `marshal.json` may not exist) |
| `migrated` | `success` | The machine-global side was unset; the value was copied there and the per-repo key removed |
| `removed_duplicate` | `success` | The machine-global side already held the SAME value; only the per-repo key was removed, and `machine-config.json` was left byte-identical |
| `refused` | `error` | **Nothing, on either side** — both files byte-identical. See the reason table below |
| `partial` | `error` | The machine-global side is settled but the `marshal.json` edit did not commit. Re-running converges via `removed_duplicate`. On a RAISING machine-global write, "settled" rests on the writer's own post-commit marker, never on a re-read |
| `undetermined` | `error` | The machine-global write raised **without** that commit marker, so the state it left is not this invocation's to claim. Claims **neither** that the migration partly landed **nor** that both files are untouched |

Every `refused` payload reports `machine_config_modified: false` **and**
`marshal_json_modified: false`: a migration that cannot pick a winner must not
leave the operator half-migrated, so it declines rather than choosing.

`undetermined` is the one outcome that reports **neither** modification field.
The machine-global write is not all-or-nothing from the caller's side — the cap
file's `chmod` runs AFTER the atomic replace, so an `OSError` from it arrives
with the migrated cap already on disk. **Which side of the replace the failure
fell on is carried by the exception type, not read back from the file.** The
writer raises a distinct post-commit marker if and only if the atomic replace
already returned, and only that marker authorises `machine_config_modified:
true`:

- **Marker present** ⇒ `partial`. This invocation provably committed the cap; the
  per-repo key did not go, which a re-run completes.
- **Marker absent, machine side still unset** ⇒ `refused`, with both
  modification fields `false`. Nothing committed and nothing is there.
- **Marker absent, anything else** ⇒ `undetermined` — including a machine side
  that holds exactly this repository's value. The write guard is released before
  the exception reaches the caller, so between the raise and any re-read another
  writer can install the same value (a concurrent `config migrate`, or the
  `config set --max-slots` the not-in-effect warning itself prescribes). Equality
  is therefore not authorship, and reporting it as `partial` claimed a commit
  that never happened.

Sending `false` on `undetermined` would assert the `refused`
both-files-untouched guarantee the caller cannot honour, and `true` would assert
`partial` — so the keys are omitted and the absence is the report.

| `reason` | Why it refuses |
|----------|----------------|
| `values_differ` | The machine-global cap is set and differs from the repository's. Picking a winner is precisely what this verb declines to do, so the report names both values and both paths, plus the two ways out |
| `machine_config_invalid` | The machine-global file holds an invalid cap. It exists and is emphatically not "unset", so copying over it could discard a configured cap — repair it with `config set --max-slots N` first |
| `machine_config_unreadable` | The machine-global file exists but cannot be read or parsed. Same reasoning: not "unset" |
| `per_repo_value_invalid` | The repository's own value is not a positive int (`bool` rejected), so copying it would install a broken cap machine-wide |
| `machine_config_write_failed` | The guarded machine-global write raised without the post-commit marker AND the re-read shows the machine side still unset, so nothing committed. Its two siblings on the same raise are not refusals: `machine_config_write_failed_after_commit` carries `outcome: partial` (the marker proves the cap landed; the per-repo key did not go) and `machine_config_state_undetermined` carries `outcome: undetermined` |
| `machine_config_unresolved` | A concurrent writer won the write race, yet the post-state does not resolve to a configured cap — so the repository's key is never removed on the strength of a stale "unset" |

**A key removal leaves an uncommitted edit.** `marshal.json` is git-tracked, so
`migrated` and `removed_duplicate` both leave the working tree dirty; each says so
in its `detail`. Commit the edit. The removal goes through `manage-config`'s own
`load_config` / `save_config` — the writer `manage-providers` and `marshall-steward
upgrade` already use from outside `manage-config` — so the canonical top-level key
order and the concurrent-modification fingerprint guard both apply and no second
`marshal.json` writer is introduced. `max_retries` and every other key in the
`build.queue` block survive, as does the block itself: the demotion is of ONE key,
not of the queue's config. A concurrent edit to `marshal.json` surfaces as
`reason: concurrent_modification` — the guard declining to clobber another writer,
recoverable by re-running.

### The memory reserve

`build.queue.memory_reserve_mb` sits beside the cap in `machine-config.json`. The
daemon admits a job beside another build only while the available memory is above
it, and every in-process build is held to the same rule at the per-directory lock.
What the rule holds back, and what it never does, is stated once at
[`parallelism-and-locking.adoc` § The memory reserve](../../../../../doc/user/parallelism-and-locking.adoc#memory-reserve).

`config get` reports `memory_rule` (`in_effect`, `off`, or `not_in_effect` where the
available memory cannot be read), `memory_reserve_mb`, `memory_reserve_source` (the
four values of `max_slots_source`), `memory_available_mb`, and
`memory_reserve_detail` when the stored value is invalid or unreadable. `ping` carries
the same fields, and `status` renders the daemon's values: a daemon that
predates them renders `unknown`, and with no daemon running `status` reports the local
rule, which is the one an in-process build meets.

### A surviving per-repo key is reported, never honoured

A `build.queue.max_slots` sitting in a repository's `marshal.json` never reaches
the admitted cap. `config get` reports it as
`per_repo_max_slots: {value, in_effect: false}`, and every `build_queue acquire`
carries a `per_repo_max_slots_not_in_effect` warning naming the repository path and
its value, the cap actually in effect with its source and path, and the one-step fix
— emitted on every queued build, because a once-off notice is one an operator who
inherited the repository never saw. See [`manage-locks/SKILL.md`](../manage-locks/SKILL.md)
for the queue-side result fields and the separate cap-disagreement report.

## Scripts

**Script**: `plan-marshall:manage-build-server:manage_build_server`

| Verb | Purpose |
|------|---------|
| `register` | Enrol a project in the machine-global registry (the enable signal) |
| `unregister` | Drop a project from the registry |
| `start` | Start the daemon detached, version-pinned. Reports `running: true` only once the socket answers a ping; a bound the daemon misses reports `readiness: starting` with `running: false` |
| `stop` | Force-stop the daemon (`SIGTERM` then `SIGKILL`) |
| `drain` | Gracefully stop the daemon (no `SIGKILL`) |
| `status` | Report running version, in-flight/queued counts (`unknown` when the daemon did not send them — never `0`), one row per build of the machine with its expected start and end, the applied build-slot cap with its source (`unknown` for a daemon predating the fields; a degraded source gets a `max_slots_warning`), and running vs resolved binary provenance (divergence flagged; `unknown` never the resolved path), whether the server is `stale`, and a pending upgrade with the builds it waits for |
| `install` | Idempotent version-pinned start |
| `upgrade [--force]` | Replace the server by the verified version. A server with running or queued builds ends none of them: it accepts the upgrade (`upgrade: pending`) and hands its queue to the new version when they have ended — see [Upgrading a server that builds](#upgrading-a-server-that-builds). `--force` ends them and upgrades now. Reports `serving` (`new`, `old` or `none`), `ended_builds`, `drain_exited` and `already_running`; a failure returns `status: error` with `error` + `message` + `reason`, where `error` and `reason` carry the same code |
| `logs` | Read-only, project-scoped view of the daemon's interaction-audit log |
| `config get` | Report the machine-global `max_slots` with its source, detail and path, the memory rule with its reserve, plus the caller project's per-repo key (`absent`, or its value with `in_effect: false`). Read-only — writes neither file |
| `config set --max-slots N` | Set the machine-global cap. The **unconditional** writer, and therefore the only verb that can repair an `invalid` or `unreadable` machine-config value. A running daemon applies it on its next submit |
| `config set --memory-reserve-mb N` | Set the memory that must stay available before one more build starts, in MiB; `0` turns the rule off. Alone or together with `--max-slots`; an invalid reserve changes neither setting. When the cap was stored and the reserve then could not be, the error carries `max_slots_written: true`. Read again at every build start — see [The memory reserve](#the-memory-reserve) |
| `config migrate` | Move the caller repository's `build.queue.max_slots` machine-wide in one step. Copies the value **only when nothing is set machine-wide**, then removes the per-repo key; when the two values differ it changes **neither** file and reports both. Takes no flags |

**Script**: `plan-marshall:manage-build-server:marshalld` — the daemon binary,
launched by `start` (never invoked directly by an operator).

## Canonical invocations

The canonical argparse surface for `manage_build_server.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT,
matching its heading only — the body is never read; `manage-invocation-invalid` derives
its accept-set from a live `--help` walk rather than from this section.

### register

```bash
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server register \
  [--root ROOT] [--container DIR] [--notation NOTATION]
```

`--container` and `--notation` are repeatable. `--root` defaults to the caller's
main checkout. When `--container` / `--notation` are omitted, registration
populates canonical default scope and re-running `register` backfills an empty
existing entry — see **Default registration scope** above.

### unregister

```bash
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server unregister \
  [--root ROOT]
```

### start / stop / drain / status / install / upgrade

```bash
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server start
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server stop
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server drain
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server status
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server install
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server upgrade [--force]
```

`--force` lets `upgrade` end the running and the queued builds of the server.

The script has one more verb, `carry-upgrade --server-pid PID`. It is internal:
`upgrade` starts it as the detached process that carries out the upgrade of a busy
server, and an operator never calls it.

### config

```bash
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server config get
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server config set \
  [--max-slots MAX_SLOTS] [--memory-reserve-mb MEMORY_RESERVE_MB]
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server config migrate
```

`config set` needs at least one of its two flags.

### logs

```bash
python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server logs \
  [--root ROOT] [--limit LIMIT]
```

Read-only inspection of the daemon's central `interaction-audit.log`, filtered to
the caller project (the derived project-scoped view) — it never mutates the log.
`--root` defaults to the caller's main checkout; `--limit` returns the N most
recent records (default `50`), ordered oldest-first within the returned window
(so `records[0]` is the oldest of the window, not the newest). It reads the
CURRENT generation and reports `older_generations_exist: true` when a retained
`interaction-audit.log.1` is present, so a short current tail is never read as
"nothing older happened". When the log is absent or unreadable the verb returns an
explicit empty `records` list with a named `reason` (`log_absent` /
`log_unreadable`; fails closed).

Each returned record is **rendered**, not echoed verbatim, so a per-request row
can never be misread as a job record. Every row leads with its `kind`; an
`interaction` row carries `op`, `job_id`, `project_root`, `plan_id`,
`request_status`, `fate`, `timestamp` (plus `reason` when present), and a
`job_fate` row carries `job_id`, `project_root`, `plan_id`, `fate`, `timestamp`.
On an interaction row the two status columns are distinct: `request_status` is
how the request was answered, and `fate` is the job's outcome, joined by `job_id`
from the job-fate rows in the same log. A job with no fate record yet — and any
row written by an older daemon that predates these field names — renders an
explicit `unknown` rather than a silently missing field, the same fail-closed
discipline as `log_absent` / `log_unreadable`.

## Related

- `build-server-client` — the build-consumption surface (submit/wait/queue/cancel/ping/preflight); this skill never submits work.
- `manage-locks` — the machine-global build-queue file: the per-directory lock, the run-alone rule and the memory rule the daemon shares with the builds that run in process, and the slot entries of those builds.
- `marshall-steward` — carries a read-only daemon-status pointer into this skill; no daemon logic lives there.
