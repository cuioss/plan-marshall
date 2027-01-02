---
name: plan-marshall-build-server-client
description: The tiny build-consumption client for the marshalld build server — submit a build job, bounded long-poll for its result, list every build of the machine with its expected start and end, cancel one job, ping the daemon identity, and preflight registry-plus-liveness in one call; consumption only, never provisioning or enrolment
mode: script-executor
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: build-server-client
---

# Build Server Client Skill

The **consumption** surface for `marshalld`, the machine-global plan-marshall
build server. A build-dispatching context loads this skill to hand a build to the
daemon and long-poll for its result; enrolment and daemon lifecycle live in the
separate user-invocable `manage-build-server` control skill (the anti-laundering
wall). This skill is `script-deterministic` — every verb is a deterministic
executor call, no LLM judgement, no logic in this prose the script does not
enforce.

The client is deliberately tiny and **fail-soft**: when the daemon is down,
unregistered, or an impostor owns the socket, `submit` returns `degraded` and the
caller falls back to an in-process build. A build against a machine with no daemon,
or an unregistered project, behaves byte-identically to today.

## Enforcement

> **Base contract**: See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for shared enforcement rules, TOON output format, and error-response patterns.

**Execution mode**: Run the verbs via the executor; parse the TOON output (`status`, `job_status`, `queue_view`, `preflight`, `daemon`, `reason`) and route accordingly.

**Prohibited actions:**
- Never `run_in_background` or `sleep` the `wait`. The wait is a foreground, server-side bounded long-poll — a harness-reaped wait costs ONE re-poll (re-issue `wait`), never the whole build. Backgrounding it re-introduces exactly the harness-kill loss the daemon exists to remove.
- Never `run_in_background` a daemon-routed build. One runnable rule: the wrapper call for a daemon-routed build returns within a bound below the per-call ceiling with a terminal result or a live running status plus job id, and the orchestrator re-attaches with a bounded wait on that id; backgrounding (`run_in_background`) is named only for the non-daemon fallback, never for a daemon-routed build.
- Do not start, register, unregister, or otherwise provision the daemon from this skill — that surface lives ONLY in `manage-build-server`. This skill never mutates the registry, the socket, the pidfile, or the daemon lifecycle.
- Do not invent script arguments not listed in the **Canonical invocations** section below.
- Do not trust a daemon response without the S3 identity check — the script performs the socket-owner uid check + version handshake; an impostor socket is treated as unreachable (fallback), never trusted.

**Constraints:**
- Strictly comply with all rules from persona-plan-marshall-agent, especially tool usage and workflow step discipline.
- All script output uses TOON format (see `plan-marshall:ref-toon-format`).
- The entry-point script (`build_server.py`) is invoked only through `python3 .plan/execute-script.py` with the 3-part notation.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## The call model — submit, then bounded long-poll

1. **submit** — the client S3-verifies the daemon (socket-owner uid check +
   version handshake), sends the job spec (the exact executor-form `command`, the
   `exec_path` tree root, the `project_path`, the `plan_id`, and — when the
   caller named one — the explicit `timeout` bound), and on
   acceptance **writes the daemon-assigned `job_id` to the change-ledger**
   (`kind=job`). That ledger row is what lets a rebuilt or harness-reaped session
   RE-ATTACH — `wait` with no `--job-id` recovers the id from the latest `kind=job`
   row for the plan. An unreachable daemon or impostor socket returns
   `degraded(reason=…)`; a verifier rejection returns `refused(reason=…)`.
2. **wait** — ONE server-side bounded long-poll (the caller chooses `--bound`,
   defaulting to the foreground-safe 300s ceiling). The daemon holds the connection up to `bound`
   seconds; on a terminal result it returns the full status-TOON, and on bound
   expiry it returns a LIVE `running` OR `queued` status — the caller re-issues
   `wait`. The wait NEVER returns an empty / timeout-shaped body on bound expiry.

### Both replies name the tree they built

A green result says nothing about WHICH tree it is green for unless the reply
names it, and the daemon's own status payload carries the job's outcome and never
its paths. So both replies carry the three fields a caller compares against the
tree it meant:

| Field | Meaning |
|-------|---------|
| `exec_path` | The submitted tree root the daemon was handed (`--exec-path`, defaulting to `--project-path`). |
| `project_path` | The build working directory the daemon was handed. |
| `plan_id` | The submitting plan, or the `NO_PLAN` sentinel STATED rather than left blank. |

`submit` states them from the job spec it just built. `wait` states the SAME three
by reading the `kind=job` row that submission wrote — the record the client keeps
is the one that knows. A
job whose row cannot be read, or a row written before the path fields existed,
reports no PATH fields: an absent path is honest, a guessed one is not. The plan
id the row itself states is still reported, so a legacy row answers with
`plan_id` and no `exec_path` / `project_path`.

## The status-TOON contract (two hard properties + `killed`)

A `wait` result carries `job_status` — the daemon's own status vocabulary. Two
properties are load-bearing:

- **Bound expiry is a LIVE status, never a timeout.** A `wait` that reaches its
  `bound` without a terminal result returns either `job_status: running` with
  `elapsed` / `last_progress`, or — for a job that is accepted but not yet
  admitted — `job_status: queued` with `queued_seconds` (how long it has
  waited). Both state when the job is expected to start and end and what it waits
  for, see [The caller's own job](#the-callers-own-job). A caller can always tell
  "still working" from "still waiting" from "finished", and re-issues `wait` in the
  first two cases. There is no timeout-shaped empty body. A `submit` response
  additionally carries `queued_behind`: the id of the job running in the same
  project directory, empty when there is none.
- **`killed` is its own terminal state.** A job whose child was reaped externally
  (harness kill, daemon restart) renders `job_status: killed` with the message
  `externally killed — not flaky, do not blind-retry`. It is NEVER folded into
  `failure`, so the caller never blind-retries a harness kill as if it were a
  flaky build. A server that is stopped ends its jobs itself and answers each
  waiting client with `killed` and the daemon's reason `daemon_shutdown`; a submit
  that reaches it meanwhile is refused with the reason `daemon_stopping`. See
  [A server that stops](../manage-build-server/SKILL.md#a-server-that-stops).
  A job that was cancelled is `killed` with the reason `cancelled`, and its message
  says that the build was cancelled, not that it was killed from outside
  (see [Cancelling one build](#cancelling-one-build)).
  A job that a new server did not take over from the one before it is `killed` with the
  reason `not_taken_over` and the cause in `refusal`, and its message says so. Its build
  never ran (see [Upgrading a server that builds](../manage-build-server/SKILL.md#upgrading-a-server-that-builds)).

Terminal statuses are `success` / `failure` / `timeout` / `killed`; `running` and
`queued` are non-terminal.

A `timeout` or `killed` result additionally names the bound the job was measured
against, when the daemon knows it:

| Field | Meaning |
|-------|---------|
| `timeout_used_seconds` | The bound that was **applied** — never the elapsed time, which is `duration_seconds`. For the daemon's own bound it includes the allowance for the waits of the build before it starts. |
| `timeout_source` | Where that bound came from: `daemon_default` (the daemon's own default) or `explicit` (the limit a submit stated raised it; the build wrapper states the limit of its build on every submit) for the daemon's own bound; the inner build wrapper's own source (`explicit` / `learned` / `default` / `floor`) when that wrapper reported the non-finish itself. |

Both fields are **absent** when the daemon does not state a bound — a daemon that
predates them, or a job log that carried none. A caller must read an absent bound
as unknown and never substitute `duration_seconds` for it. The vocabulary is
defined once in [`extension-api/standards/build-execution.md`](../extension-api/standards/build-execution.md)
§ "Execution Metadata".

## The queue view — who builds, who is ahead, and until when

`build_server queue` lists every build of the machine, whoever started it: the jobs
the daemon runs and holds queued, and the builds that run in process outside it. Any
session may ask, whether or not it submitted a job. **Ask it before you start a long
build and before you wait for one**: it states when the running builds are expected to
end and which builds go first. The view only reads. It admits, reorders, cancels and
restarts nothing; ending one build is [`cancel`](#cancelling-one-build).

| Reply field | Meaning |
|-------------|---------|
| `queue_view` | `listed`; or `unreachable` when no trusted daemon answers (`daemon: down` with the `reason` of the [Fallback semantics](#fallback-semantics)), or when a daemon that is up does not answer in time (`daemon: up`: ask again); or `unsupported` when the running daemon predates the view. The last two carry a `message` with the remedy and **no** `builds` field, so neither reads as an empty queue. |
| `in_flight`, `queued`, `max_slots` | The daemon's own counts and its slot cap. |
| `in_process` | `listed`, or `unknown` when the lock file could not be read: builds outside the daemon may then exist without a row. |
| `no_parallel_state` | Where the first `--no-parallel` build stands: `running`, `next` (it starts before every other waiting build), `waiting` or `none`. |
| `no_parallel_build` | The job id of that build, or its plan and pid when it runs in process; empty when there is none. |
| `upgrade`, `upgrade_waits_for` | `pending` while the server waits for the builds named in `upgrade_waits_for` before the new version takes its queue over, `none` otherwise. See [Upgrading a server that builds](../manage-build-server/SKILL.md#upgrading-a-server-that-builds). |
| `memory_rule`, `memory_reserve_mb`, `memory_reserve_source`, `memory_available_mb` | The memory rule as the daemon applies it. See [The memory reserve](../manage-build-server/SKILL.md#the-memory-reserve). |
| `builds` | One row per build: the running ones first, then the waiting ones in the order in which they are expected to start. |

### The fields of a row

| Field | Meaning |
|-------|---------|
| `job_id`, `plan_id`, `pid` | The identity of the build. `job_id` is empty for a build that runs in process. |
| `state` | `running` or `queued`. A build is `queued` until its turn has come. It asks for its directory and for a slot at intervals, so it can read `running` for up to a minute before it builds. A job that the daemon has admitted is therefore still `queued` here while its child waits for the directory or for a slot of the plans, although `wait` reports it as `job_status: running`; the reply to `wait` then has a `waiting_reason`. |
| `route` | `server` for a job of the daemon, `in_process` for a build outside it. A job is listed once, although its child holds the directory lock as well. |
| `repository`, `worktree`, `command` | What is built, and where. |
| `no_parallel` | `true` for a build that runs alone on the machine, `false` for any other, `unknown` when its record does not say. |
| `elapsed`, `queued_seconds` | Seconds the build has run, and seconds it waited before that or has waited so far. While the child of a job holds no lock record, which is the case shortly after the admission and shortly before the job ends, `elapsed` counts from the admission. `overdue` can then be `true` for that moment. |
| `waiting_reason` | Why a waiting build waits: `no_parallel` (a build that runs alone runs or goes first), `run_alone` (this build runs alone and another one runs or goes first), `directory` (its directory is taken), `slot` (every slot is taken) or `memory` (the machine is short of memory while another build runs). |
| `waiting_on` | The build it waits for: a job id, or the plan and pid of an in-process build. Empty for `slot`. For `memory` it states the available and the required amount. |
| `estimate_seconds`, `samples` | The expected duration and the number of runs it rests on. |
| `eta` | The expected **remaining** seconds of a running build. |
| `overdue` | `true` when a running build has run for as long as expected, or longer. |
| `expected_start_seconds`, `expected_end_seconds` | The expected start and end, in seconds from now. The start of a running build is negative. |
| `latest_end_seconds` | The latest end: when the build ends if it and every other build listed now use their whole timeouts. For a job that the daemon has admitted it is the end of the daemon's own bound, counted from the start of the build; what the child waited before it builds takes from it only beyond the daemon's allowance for such waits (see [`build-execution.md`](../extension-api/standards/build-execution.md) § R3). |
| `expected_start_at`, `expected_end_at`, `latest_end_at` | The same three times as local clock time. |

### How the times are made, and what `n/a` means

The estimate of a build is the median duration of its most recent successful runs: the
same command arguments, with the same build tool, in the same repository, over all of
its worktrees. A job submitted with `--working-dir` or `--env` counts only with the runs
that named the same working directory and the same variables with the same values, in
any order, so the same script in two packages has two estimates. A run counts with what the build itself took; where its result does not
state that, the whole job counts, the waits after its admission included. Only the runs of the build server count: an in-process build gets an
estimate from them and adds none. A failed run does not count, and `--no-parallel` makes
no difference to the estimate. The expected start and end of a waiting build follow from
the estimates of the builds ahead of it. The daemon's own admission rule decides which job
it admits next; after that a build takes its turn at its directory and, when it belongs to
a plan, at the slots that the builds of all plans share.

- **`n/a` means that nothing is known, never zero.** A build that never succeeded before
  has no estimate. As soon as the end of such a build, or of an `overdue` one, could
  change which build starts next, every start and end from there on is `n/a` too. The
  order of those rows assumes that such a build ends at once.
- **An `overdue` build has no expected end**, so its `eta` is `n/a`.
- **The latest end is never an estimate.** It is the end if every listed build uses its
  whole timeout, or for a job that the daemon has admitted the end of the daemon's own
  bound when that comes first. An expected end after the latest end means that the build
  is expected to run into its timeout. The latest end is stated also where the expected end is `n/a`, and is itself `n/a` only
  where it depends on a timeout that is not known, or on a slot that a build without a row
  has taken.

The times describe the queue at the moment of the call. A build submitted later by
another project takes its turn and can move them. They also assume that every build
listed keeps waiting until its turn comes, although a build gives up when its own wait
limit ends. An in-process build that waits for memory alone does not give up: it starts at
that limit. A job of the daemon has no such limit and stays queued until the memory rule
lets it start, which it also does when no other build is left, however short memory is.

### The caller's own job

`submit`, a `wait` that returns `running` or `queued`, and the live status the build
wrapper hands back carry the fields of the caller's own row: `eta`, `overdue`, the
expected start and end, the latest end, `no_parallel`, `waiting_on` and
`waiting_reason`. They state the same times as the list at the same moment. The final
result of a build carries `no_parallel`, so a caller sees that its flag was applied.
A daemon that does not report the flag reads `no_parallel: unknown`, never `false`, and
states no times.

What the flag guarantees and when to pass it is stated once, at
[`build-api-reference.md` § run](../extension-api/standards/build-api-reference.md#run-primary-api).

## Fallback semantics

`submit` is fail-soft. Every reason that leaves it without a trusted daemon is a
`degraded` return with a named `reason` and `fallback: in_process`, so the caller
falls back to an in-process build (and records the degradation) rather than
failing the build. The one answer after which it must not is
[`submit_not_confirmed`](#waiting-through-a-change-of-servers):

| `reason` | Meaning |
|----------|---------|
| `socket_absent` | No socket — the daemon is down. |
| `impostor_socket` | The socket is owned by another uid (S3) — untrusted, treated as down. |
| `unreachable` | Connect / I/O failed, or a malformed response frame. |
| `version_mismatch` | The daemon answered a different protocol version. |
| `handshake_failed` | The daemon did not answer a clean `ping`. |
| `handover_void` | A change of servers was announced and no new server took the job in time, or the new one could not read the handover (see below). |

### Waiting through a change of servers

A server that is upgraded while it holds queued jobs hands them to the new version
(see [Upgrading a server that builds](../manage-build-server/SKILL.md#upgrading-a-server-that-builds)).
While that handover is announced, a `submit`, `wait`, `cancel` or `preflight` that
finds no server does not fall back: it tries again every half second, for up to 45
seconds from the moment the old server wrote the handover, and a job keeps its id. The
announcement stands until the new server serves. A submit or a cancel that reaches the
old server between its handover and its exit is refused with `server_changing` and
tried again in the same way. When no new server comes in that
time the session builds in process once, and its job is void (`killed`, reason
`handover_void`). A `wait` first takes the job back, so that a server that comes later does
not build it too. When the new server was faster, the job is that server's while its process
lives, also when it served already and answers nobody any more: the `wait` asks it on. To take
such a job from a server that hangs, stop the server. A `wait` keeps its `bound` during all of this: one that reaches it
first returns `job_status: queued`
(see [Upgrading a server that builds](../manage-build-server/SKILL.md#upgrading-a-server-that-builds)). Those seconds count as no degraded build in the fallback record.

Without an announced handover every reason above falls back at once, with one exception: a `wait`
for a job that a living server took from a handover. It returns `job_status: queued` after its
`bound`, with the reason in `unanswered` and what to do in `message`. `queued` is then only the last
thing known: the job may run or have ended on that server. The live status that the build wrapper
hands back carries both fields too. Do not go on asking without end. With
`version_mismatch` the server is healthy and speaks another protocol version, so
`manage_build_server upgrade` brings one that answers with the result of the job; for the other
reasons `manage_build_server status` tells what holds the socket.

A `submit` whose answer is lost may have reached a server, so it is sent again also without
an announced handover, for up to 90 seconds while a server takes it and the answer is lost again.
During a change of servers it takes its job back as a `wait` does, but only a job that the
handover names as queued: a build that ended before the handover has run.
It carries the same id each time. The server that answered it, and the one that took that
server's queue, recognise the id for ten minutes: the caller gets the job it already had, also
when that job has ended, and the job counts no second submit. A session that was paused can come
later than that. Its submit states when it was first sent, so the server refuses it
(`submit_too_old`) instead of queueing a second job. The server looks at the id and the time
before it checks the registration, so a project that was unregistered meanwhile changes neither
answer.

**When nobody can tell whether a server has the job**, `submit` returns `status: error` with
`error: submit_not_confirmed`. That is no `degraded` return, and the caller must not build in
process: the job may run on the server at any moment, or have run there. The `reason` is

- `reply_lost`: the answer to the submit was lost, and sending it again brought no job either: it
  was refused, its answer was lost again, or no server was there. None of these says what became
  of the first try. The one exception is a change of servers in which the session took the job
  back: that is `degraded` with `handover_void`; or
- `submit_too_old`: the refusal above.

The build wrapper then reports `status: indeterminate` and builds nothing. Do not simply run the
build again: a new run is a new submit, and it starts a second build when the first has ended or the
server cannot be reached. Find out what became of the first one:

1. `build_server queue` lists the job while it is queued or running. Only a reply with
   `queue_view: listed` says anything about it.
2. `manage_build_server logs --root` with the directory of the build lists submits the server
   accepted there, with the `job_id` and how the job ended. The list has the latest 50 records unless
   `--limit` asks for more, and it does not read the older file that `older_generations_exist` names.
3. Make sure that the job is the one of this submit. A submit without an answer has no `job_id`, and
   the records name neither the submit nor its command, so a job of the same directory and plan can
   be another build. It is this one only when no other build of that directory and plan was submitted
   around that time.
4. `build_server wait --job-id` returns the result of that job. A `degraded` answer is no result, and its
   `fallback: in_process` does not hold here: the server may still have the job. Do not build in
   process.

When the job cannot be identified, or its `wait` is `degraded`, the outcome stays unknown. A missing
record does not show that the build never ran. Run the build again only when a second build of the
same tree does no harm, and report that the first one may have run.

## Cancelling one build

`build_server cancel --job-id ID` ends one job of the server and never the server
itself. A queued job leaves the queue and never starts; a running one is ended with
its whole process group, the way a stopping server ends its jobs. Every session that
waits for the job is answered at once with `killed` and the reason `cancelled`, and
none of them builds in process instead. The slot and the directory are free once the
process group is gone, and the run adds nothing to the learned durations.

Identical submits share one job, so a cancel can hit another session. The server
counts the submits that stand behind a job; the count can be too high, because a
session that submits its own build again is counted twice, and never too low.

| Answer | Meaning |
|--------|---------|
| `status: success`, `cancelled: true` | `job_status` says what the job was. A `queued` one has ended. For a `running` one the end was requested: its processes get up to six seconds to stop, and `wait` tells when it has ended. |
| `status: success`, `cancelled: false` | The job had already ended, and its result stands (`message` names its end state and the reason, `killed: cancelled` for a job that a cancel ended); or it is already being cancelled. Nothing was changed. |
| `status: refused`, reason `several_submits` | More than one submit stands behind the job (`submits` states how many). Nothing was changed. |
| `status: refused`, reason `other_working_tree` | The job belongs to another working tree than `--project-path`. Nothing was changed. |
| `status: refused`, reason `in_process_build` | The build runs in its own session and is no job of the server. `--force` does not change that. |
| `status: refused`, reason `server_changing` | The server had handed its queue over, and the cancel did not reach the new one. Nothing was changed; ask again. `--force` does not change that. |
| `status: error`, `job_not_found` | The server knows no such job. |
| `status: error`, `cancel_not_confirmed` | The request was sent and its answer was lost, so the job may or may not have been cancelled. Ask `queue` or `wait` before you cancel again. |
| `status: error`, `cancel_not_supported` | The running server predates the request. |
| `status: error`, `build_server_down` | No trusted server answered. |

`--force` cancels a job of another working tree and one with several submits all the
same. **It is reserved for the operator**: a session cancels its own build and never
passes it on its own judgement. This is a rule for the caller and no access control. The
socket answers only the user it belongs to, and every process of that user can end the
user's builds without the server too, so the server does not try to tell a session from
the operator. The two refusals keep a session from ending another one's build by mistake.

## Interaction audit logging (non-silent)

Every `submit` and `wait` interaction that reaches the routing decision is logged
to the plan's **work log** — the GLOBAL work log when the submission names no plan
— at a
captured level, through the same `plan_logging` substrate the `manage-logging`
work verb writes through, so no interaction outcome is emitted only at an
uncaptured Python log level: a `degraded` fallback or a `refused` submit stays
visible at the captured threshold. An invocation the verb REFUSES before that
point — an unparseable `--command`, a `wait` with neither a job id nor a
re-attachable ledger row — answers from its own error payload and writes no
interaction entry, because no job was submitted or waited on.

- **Normal outcomes log at INFO.** A queued `submit` acceptance and a `wait`
  result each write one entry carrying the `job_id` — the same id written to the
  change-ledger `kind=job` row, so the work log, the server-side interaction
  audit, and the ledger all correlate on one `job_id`.
- **Every fallback and refusal logs at WARNING.** No `degraded` (fallback) or
  `refused` branch returns without a captured entry naming the `reason`.
- **Every plan-less outcome is traced, not silent.** When no `--plan-id` is
  supplied the submission is recorded under the `NO_PLAN` sentinel (so the ledger
  `kind=job` row is never null), and there is no per-plan work log to write to —
  so `_audit_log` routes every such entry to the GLOBAL work log with
  `plan=NO_PLAN` in the message (a log path cannot carry the plan-less identity).
  That covers queued, degraded and refused submits and the wait outcomes alike,
  so a green main-checkout build leaves a trace beside the plans' own builds. The
  sentinel is truthy, so `_audit_log` tests for it
  explicitly rather than relying on falsiness — it is a routing/ledger value,
  never a plan-directory selector.
- **The build-execute routing seam's own resolution line lands here too.** The
  routing decision (`[BUILD-SERVER] resolved build (requested=…, resolved=routed|in_process|fail-loud, reason=…)`)
  is written to the same work log through the same substrate, at the same
  INFO-normal / WARNING-on-fallback levels, and is ALWAYS mirrored to stderr
  beside `[EXEC]` — the only sink a plan-less build has, because a plan-less
  dispatch owns no plan work log and its line goes to stderr alone. The emitting
  module is `script-shared/scripts/build/_build_execute_factory.py` — see it for
  the format string and the level rule (not restated here).
- **Secrets discipline.** A logged entry carries ONLY non-secret correlation
  fields — `job_id` / `job_status` / `reason` / `notation` / `attached` /
  `elapsed` / `eta`. It NEVER contains the raw `--command` argv, `exec_path` /
  `project_path`, env, or any spec field that may carry secrets. The commands of
  the queue view appear in its reply only; `queue` writes no entry.

## Preflight (F2) — one deterministic call

`preflight` is the single call the init phase branches on. It returns exactly one
of three outcomes, doing NO daemon round-trip when the project is unregistered:

- `disabled` — the project is not registered; the build server is off for this
  project (no socket is touched).
- `ready` — the project is registered AND a verified handshake succeeded.
- `down` — the project is registered but the daemon is unreachable; carries the
  named `reason` (same vocabulary as the fallback table).

During an announced change of servers it waits for the new one before it answers (see
[Waiting through a change of servers](#waiting-through-a-change-of-servers)).

## Scripts

**Script**: `plan-marshall:build-server-client:build_server`

| Verb | Purpose |
|------|---------|
| `submit` | S3-verify + submit a job; write `job_id` to the ledger; reply names the built tree; `degraded`/`refused` on failure |
| `wait` | One bounded long-poll; terminal, or a live `running`/`queued` status-TOON; reply names the built tree; re-attach via the ledger |
| `queue` | List every build of the machine with its expected start and end; `unreachable` or `unsupported` with the remedy when there is no list |
| `cancel` | End one job of the server; refused for a job of another working tree or with several submits unless `--force` |
| `ping` | Report the daemon identity (version + pid) or `down` + reason |
| `preflight` | One call: `disabled` \| `ready` \| `down` + reason |

## Canonical invocations

The canonical argparse surface for `build_server.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT,
matching its heading only — the body is never read; `manage-invocation-invalid` derives
its accept-set from a live `--help` walk rather than from this section. Consuming docs
xref this section by name instead of restating the command inline. See
[`pm-plugin-development:plugin-script-architecture` cross-skill-integration.md](../../../pm-plugin-development/skills/plugin-script-architecture/standards/cross-skill-integration.md) § "Script invocation in documentation".

### build_server — submit

```bash
python3 .plan/execute-script.py plan-marshall:build-server-client:build_server submit \
  --command '["python3", "/tree/.plan/execute-script.py", "NOTATION", "run"]' \
  [--exec-path EXEC_PATH] [--project-path PROJECT_PATH] [--plan-id PLAN_ID] [--timeout TIMEOUT]
```

`--command` is the executor-form argv as a JSON array of strings. `--exec-path`
defaults to `--project-path`; `--project-path` defaults to the current working
directory.

`--timeout` is a wall-clock bound in seconds that can only **raise** the daemon's
supervisory bound — it never lowers it. `marshalld._resolve_job_timeout` resolves
`max(requested + margin, daemon_default)` and reports which of the two produced the
bound (`explicit` only when the request actually raised it, `daemon_default`
otherwise). That is deliberate, not a defect — the inner
child reports a diagnosable timeout instead of losing a race to an opaque outer kill.
When `--timeout` is omitted the job spec carries no bound at all and the daemon applies
its own default.

A **lower** bound therefore takes effect only where something else enforces it. On the
routed leg it does: the routing client rebuilds `command` from its own argv tail (rewriting
only the `--project-dir` value onto the absolute project tree, so the child resolves the
same tree it was named with, and passing every other token through verbatim), so the
same `--timeout N` is a token inside the submitted command and the child re-runs it and
self-bounds. On the direct surface above, `--command` is whatever JSON array the caller
passes, so a lower `--timeout` there bounds nothing unless the caller also puts it in
that array. The value must be a positive integer; `0` and negatives are rejected by the
parser.

### build_server — wait

```bash
python3 .plan/execute-script.py plan-marshall:build-server-client:build_server wait \
  [--job-id JOB_ID] [--plan-id PLAN_ID] [--bound BOUND]
```

With no `--job-id`, the verb re-attaches via the latest `kind=job` ledger row for
`--plan-id`. `--bound` defaults to 300 seconds.

### build_server — queue

```bash
python3 .plan/execute-script.py plan-marshall:build-server-client:build_server queue
```

### build_server — cancel

```bash
python3 .plan/execute-script.py plan-marshall:build-server-client:build_server cancel \
  --job-id JOB_ID [--project-path PROJECT_PATH] [--force]
```

`--project-path` is the working tree that asks and defaults to the current working
directory.

### build_server — ping

```bash
python3 .plan/execute-script.py plan-marshall:build-server-client:build_server ping
```

### build_server — preflight

```bash
python3 .plan/execute-script.py plan-marshall:build-server-client:build_server preflight \
  [--project-path PROJECT_PATH]
```

## Related

- `manage-build-server` — the operator control surface (enrol/drop a project, daemon lifecycle); this client never provisions.
- `manage-change-ledger` — the append-only ledger this client writes `kind=job` re-attach rows to at submit time.
- `manage-locks` — the machine-global build-queue slot substrate the daemon and the in-process fallback share.
