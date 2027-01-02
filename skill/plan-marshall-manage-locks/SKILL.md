---
name: plan-marshall-manage-locks
description: Cross-session coordination primitives — the unified file-based merge mutex fronted by a FIFO admission queue for fair merge ordering, the cross-plan review-bot rate-window claim co-tenanting that store, and the build-queue concurrency limiter, on one shared, TOCTOU-safe read-modify-write + plan-liveness core
mode: script-executor
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: plan-marshall
  skill: manage-locks
---

# Manage Locks Skill

The single home for cross-session coordination primitives in plan-marshall. Both
primitives serialize concurrent sessions regardless of which worktree the caller
is pinned to, and both sit on one shared, TOCTOU-safe read-modify-write +
plan-liveness core (`scripts/_locks_core.py`). They differ in scope: the merge
mutex is **per-repo main-anchored** (it serializes one repository's merges to its
own `main`), while the build-queue limiter is **machine-global** (it caps build
concurrency across every checkout on the host, so its state lives under the
machine-global home root, not the per-repo main checkout). The skill is
`script-deterministic` — pure file coordination, no LLM judgement.

Two primitives live here:

- **The unified merge mutex** (`scripts/merge_lock.py`, notation
  `plan-marshall:manage-locks:merge_lock`) — a file-based `O_EXCL` mutex fronted by
  a FIFO admission queue that serializes merge-to-main across
  concurrently-finalizing plans with fair ordering. It is the single merge
  serializer used by BOTH `integrate_into_main`'s inner move-back mutex and the
  `branch-cleanup.md` Pre-Merge Gate. `acquire` FIFO-enqueues the plan into the
  main-anchored `merge-queue.json` (idempotently, preserving FIFO position on
  re-poll, managed through the same `_locks_core.rmw_json` the build queue uses),
  admits ONLY the FIFO-front plan, and on a successful `O_EXCL` create returns
  `admission: admitted`; a non-front or lock-contended plan returns
  `admission: blocked` — a structured re-poll signal. By default `acquire` is one
  non-waiting attempt; `acquire --wait-seconds` repeats whole non-waiting attempts
  within one bounded call, pacing between them and holding no guard while it waits,
  and the consumer re-issues that call under its total budget. `O_EXCL` atomicity guarantees
  exactly one holder; plan-liveness reclamation (across main + worktree) frees a
  crashed holder's lock AND prunes a crashed waiter's FIFO entry — but a
  live-worktree guard refuses the automatic reclaim on a mid-recovery holder
  (plan-dir-dead but its worktree still genuinely live — a git-worktree marker or
  live plan dir present, not a bare orphaned shell), returning a
  `stale_holder_live_worktree` blocked signal for operator confirmation instead of
  force-releasing it; a `blocked` + `blocked_reason` + `blocking_plan_id` admission
  payload (distinct from a hard error) drives the Pre-Merge Gate's poll loop and
  last-resort orchestrator escalation. **`queue-list`** is the read-only inspection
  of that FIFO queue — ordered entries with each holder's liveness, mutating
  nothing — so diagnosing a `blocked` never requires opening `merge-queue.json` by
  hand. **`dequeue`** removes one plan's FIFO entry without touching the lock — the
  cleanup for an acquire that took no lock. The same entry point also carries the **rate-window claim** (`rate-window claim` / `check` / `wait` / `release`) — a cross-plan claim on ONE
  review bot's rate window that shares the merge-lock STORE but never the merge
  MUTEX (see below) — and the **`poll-delay`** computation, a bounded random
  delay in seconds. Two verbs of this script wait, both between complete
  operations and never inside the guard: `acquire --wait-seconds` (between whole
  admission attempts) and `rate-window wait`, a bounded, read-only poll of the
  claim's expiry that writes nothing and takes no guard between reads. `poll-delay`
  shares neither the store nor the mutex: it is a pure computation that touches no
  state and never sleeps.
- **The build-queue limiter** (`scripts/build_queue.py`, notation
  `plan-marshall:manage-locks:build_queue`) — a bounded-`k`-slot admitter with a
  FIFO waiting queue, persisted in the machine-global `build-queue.json` under the
  home root (`~/.plan-marshall/build-queue.json`, overridable via
  `PLAN_MARSHALL_HOME`). It caps how many build sessions run concurrently across
  every checkout on the host; each entry is stamped with its originating
  checkout's `project_root` so a foreign project's live holder is judged against
  its own repo and never reclaimed. It is the **single reader/writer of the one
  machine-global queue file**. Its slot entries (`active` / `waiting`) count the
  builds that run in process for a real plan (`_build_queue_slot`): on the
  unregistered / daemon-down path, and in the child of a daemon job. The process
  that routes a build to the daemon takes no slot entry, and the daemon's
  scheduler counts its own jobs in memory, apart from these entries; what the two
  counts add up to is stated at
  [`manage-build-server/SKILL.md`](../manage-build-server/SKILL.md) § "The
  machine-global build-slot cap". There is no separate project-level queue. An
  unregistered build touches no daemon or socket and acquires its slot against
  this file. It exposes **four** actions —
  two slot actions (`acquire` / `release`) and two threshold actions (`limit get`
  / `limit set`). Both of the values it admits against are machine-global too: the
  slot cap `max_slots` resolves from `machine-config.json` through the shared
  cwd-independent resolver (NOT the calling repository's `marshal.json`), and the
  adaptive stale-reclaim threshold `upper_limit_seconds` is a top-level field of
  `build-queue.json` itself — see **The cap and the reap threshold are
  machine-global** below.

  The same file holds the **per-directory build lock**, as the top-level
  `directory_locks` map plus the `directory_waiters` FIFO. It answers a different
  question from the slot: not "how many builds may run on this host" but "is a
  build already writing THIS directory's `target/`". Two builds of one worktree
  serialise on it; two builds of different worktrees do not.
  - **Keyed on the build's own directory**, canonicalised, so the main checkout and
    each of its worktrees are separate keys — unlike the slot, which is one
    machine-global budget.
  - **Taken by every in-process build, plan-less ones included** (`NO_PLAN`, which
    every `--project-dir` lane build is): the hazard is the shared `target/`, not
    the slot budget. The daemon child runs the same leg and therefore holds it too.
  - **Lock order is directory first, then slot, everywhere.** No build PROCESS waits
    for a directory while holding a slot, and the daemon never admits a job whose
    directory a live in-process holder has. One bounded window survives that
    pre-check: the daemon spends a slot at admission and its child takes the
    directory a moment later, so an in-process build slipping in between makes the
    child wait with that slot spent. That wait is closed by whichever budget lapses
    first (the in-process build's slot retries, or the child's directory-wait
    bound) — a bounded stall, not a deadlock.
  - Liveness is by **process**, not by plan directory: a plan-less holder has no plan
    directory, so a plan-anchored check would declare a running lane build dead and
    steal its directory. A record names its process by `pid` and by `pid_started`,
    the time that process started (Linux: field 22 of `/proc/<pid>/stat`), and it
    counts only while a process with that pid AND that start time lives — the system
    gives the pid of a dead build to the next process, which the pid alone cannot
    tell from the build. A dead holder's record is reclaimed, so a crashed build
    cannot block a directory forever. The same rule holds for a directory waiter,
    for a job the daemon publishes (by the daemon's process) and for a slot entry
    the build wrapper writes: the slot of a killed build is free at the next
    `acquire` or `release`, and a dead waiting entry is never promoted. A record
    without `pid_started` (an older install, or a system that offers no start time
    to the standard library, such as macOS) and a process that cannot be read are
    judged by the pid alone; a slot entry without a `pid` (the CLI) is judged by its
    plan directory and the reap threshold.
  - Waiting is a FIFO queue, never a refusal. A caller whose wait bound runs out
    does not run the build and reports a `directory_busy` error naming the holder
    (plan id or `NO_PLAN`, command, pid, seconds held).
  - **It also carries the run-alone rule** of a build called with `--no-parallel`: a
    holder and a waiter record state the flag, and the daemon publishes the jobs it runs
    and holds queued as the top-level `server_jobs` list. Both routes decide from these
    records through one implementation, `_build_directory_state.lone_block`. A wait for
    this rule shares the wait bound of the directory lock and ends in
    `run_alone_wait_expired` instead of `directory_busy`. What the flag guarantees is
    stated at [`build-api-reference.md` § Running alone](../extension-api/standards/build-api-reference.md#running-alone---no-parallel).
  - **It also carries the memory rule.** A build that would run beside another one is
    admitted only while the available memory is above the reserve
    `build.queue.memory_reserve_mb`, which resolves from `machine-config.json` like the
    slot cap. The acquire then answers `waiting_reason: memory` with a `memory` field
    (`available_mb`, `required_mb`), and the waiter record states `waits_for: memory`,
    so no later build of either route starts before it. Both routes decide through one
    implementation, `_build_memory.memory_shortage`. At this lock a wait for the rule shares
    the wait bound of the directory lock and never fails the build: when the bound ends on
    memory alone, the in-process build starts. The daemon has no such bound: it keeps the
    job queued and asks again until there is memory. The rule and its setting are stated once, at
    [`parallelism-and-locking.adoc` § The memory reserve](../../../../../doc/user/parallelism-and-locking.adoc#memory-reserve).

## Enforcement

> **Base contract**: See [manage-contract.md](../ref-workflow-architecture/standards/manage-contract.md) for shared enforcement rules, TOON output format, and error-response patterns.

**Execution mode**: Run scripts via the executor; parse TOON output for `status` and route accordingly.

**Prohibited actions:**
- Do not read, write, or mutate the lock file (`merge.lock`) or either state file (`merge-queue.json`, `build-queue.json`) directly — every mutation goes through the script API so the atomic `O_EXCL` / serialized read-modify-write invariant holds. Reading is covered too, and the verbs are the way: `check` for the mutex, `queue-list` for the FIFO queue. A hand-read has to re-derive the queue's semantics including holder liveness, which is how a live sibling plan's slot came to be pruned.
- Do not couple the rate-window claim to the merge mutex — a `rate-window` action must never acquire, contend for, or release `merge.lock`, and must never read or mutate the `waiting` FIFO list. The two claims share the store, not the mutex.
- Do not return a freshly-constructed state dict from an `rmw_json` mutator — merge into the state handed in, so a co-tenant top-level key is never silently erased.
- Do not invent script arguments not listed in the **Canonical invocations** section below.
- Do not re-implement holder-liveness, main-anchored read-modify-write, or the guard acquire/release pair in a consumer — import the shared helpers from `_locks_core` so there is one TOCTOU-safe serialization surface, not parallel copies. A consumer that needs the guard around a critical section that is not a JSON read-modify-write holds it through `_locks_core.held_guard`; `_acquire_guard` is private to `_locks_core` and is never imported (see **Holding the guard around a non-JSON critical section** below).
- Do not add a second main-anchored resolution path for per-repo state — route `merge.lock` and `merge-queue.json` through `resolve_main_anchored_path` (the single ADR-002 sanctioned utility). Route `build-queue.json` through `home_root()` (the machine-global tier), NOT `resolve_main_anchored_path` — the build queue is host-wide, and binding it to one repository's main checkout would break cross-repo build coordination.

**Constraints:**
- Strictly comply with all rules from persona-plan-marshall-agent, especially tool usage and workflow step discipline.
- All script output uses TOON format (see `plan-marshall:ref-toon-format` for the full specification).
- Entry-point scripts (`merge_lock.py`, `build_queue.py`) are invoked only through `python3 .plan/execute-script.py` with the 3-part notation; `_locks_core.py` is an importable module (underscore-prefixed), consumed by the entry-point scripts via PYTHONPATH, never invoked directly.

## Storage Location

The merge-mutex files live under the MAIN checkout's `.plan/local`, resolved via
the single sanctioned `resolve_main_anchored_path` utility (ADR-002), so every
session in one repository contends for the same file regardless of its pinned
cwd. The build-queue file is machine-global — it lives under the home root
(`home_root()`) so every checkout on the host shares one slot budget:

```text
<main>/.plan/local/merge.lock          # the unified merge mutex (one-line holder plan_id)
<main>/.plan/local/merge-queue.json    # the merge-lock store: `waiting` (FIFO admission) + `rate_windows` (per-bot claims)
~/.plan-marshall/build-queue.json      # the machine-global build-queue active + waiting + run-log state, plus the top-level `upper_limit_seconds` reap threshold, the `directory_locks` / `directory_waiters` per-directory build lock, and the `server_jobs` the daemon runs and holds queued
~/.plan-marshall/marshalld/machine-config.json  # the machine-global build-slot cap `max_slots` and the memory reserve `memory_reserve_mb` (read here, written only by manage-build-server `config set` / `config migrate`)
```

## The rate window shares the STORE, never the MUTEX

`merge-queue.json` is a **shared store with two independent top-level keys**, not a
single queue file:

- `waiting` — the FIFO admission queue in FRONT of the `k=1` `merge.lock` mutex.
  Owned exclusively by `acquire` / `release` / `dequeue`.
- `rate_windows` — the per-`bot_kind` rate-window claims. Owned exclusively by the
  `rate-window` verbs.

Claiming a bot's rate window **does not serialize against merges**. No `rate-window`
action creates, reads, reclaims, or releases `merge.lock`, and none reads or mutates
the `waiting` list; conversely no merge action reads or mutates `rate_windows`.
Coupling a review bot's multi-minute cooldown to the merge serializer would stall
every concurrently-finalizing plan's merge behind that cooldown. The two claims
share nothing but the brief `_locks_core.rmw_json` guard both mutations serialize
on — which is exactly why the FIFO mutators **merge** their result into the state
they were handed rather than returning a freshly-constructed `{"waiting": ...}`: a
wholesale replace would silently erase the co-tenant `rate_windows` key on the next
merge acquire.

## Holding the guard around a non-JSON critical section

`_locks_core.held_guard(guard_path)` is the sanctioned way to hold the shared
`O_EXCL` guard-file mutex around a critical section that is **not** a JSON
read-modify-write. It is a context manager: it acquires the guard, runs the
`with` block, and releases the guard in a `finally` whether the block returns
or raises. It is the one
acquire/release implementation in the skill: `rmw_json` and `read_json_guarded`
are themselves expressed on top of it, with the same spin backoff, timeout and
stale-reclaim constants. A guard that cannot be acquired within the budget raises
`TimeoutError` to the caller, and the block does not run.

**The critical section must be short.** A guard older than the stale threshold is
treated as abandoned and reclaimed by the next acquirer, so a block that outlives
that threshold loses its mutual exclusion while it is still running. Keep network
round-trips, builds, and anything else of unbounded duration outside the block.
The check-then-act mitigation menu this guard belongs to lives in
[`ref-code-quality/standards/code-organization.md`](../ref-code-quality/standards/code-organization.md#toctou--check-then-act-hazards).

Two consumers hold the guard this way:

- `manage-status/scripts/_orchestrator_ledger.py` — `create_row` holds the queue
  guard across the existing-file check, the row scan, the sequence allocation and
  the publish of the new row file.
- `plan-orchestrator/scripts/_orchestrator_land.py` — the ledger land module holds
  the guard in its `snapshot` (twice: around the commit, and around the ref
  writes after the push), `bind` and `resync` (around the replay and the ref
  deletion) verbs, with the git calls of each section on one shared deadline
  below the stale threshold.

`_acquire_guard` is private to `_locks_core`. Nothing outside that module imports
it, and no consumer pairs it with a release of its own.

## Anchoring: per-repo main vs machine-global home root

Every other path resolution in the codebase is uniform cwd-relative (see
`tools-script-executor/standards/cwd-policy.md` and `file_ops.get_base_dir`). The
coordination files are the deliberate exceptions, but they split across two tiers:

- **Per-repo main-anchored (ADR-002)** — the merge mutex (`merge.lock`,
  `merge-queue.json`) serializes ONE repository's merges to its own `main`, so it
  routes through the single sanctioned
  `marketplace_paths.resolve_main_anchored_path` utility — the ONE mechanism
  covering the per-repo bounded exception set (`merge.lock`, `merge-queue.json`,
  `run-configuration.json`, `lessons-learned`, `orchestrator`,
  `plans/NO_PLAN/build-results`). New **per-repo**
  cross-session shared state MUST route through that utility rather than
  re-implementing git-common-dir resolution.
- **Machine-global home root (ADR-008)** — the build queue coordinates build
  concurrency across EVERY checkout on the host, so `build-queue.json` lives under
  `marketplace_paths.home_root()` (`~/.plan-marshall`, overridable via
  `PLAN_MARSHALL_HOME`), NOT the per-repo main-anchored utility. Machine-wide state
  belongs here, not in the per-repo exception set above.

See ADR-002 (`doc/adr/002-Plan-scoped_operations_move_into_a_cwd-pinned_hermetic_worktree.adoc`)
and ADR-008 (`doc/adr/008-machine-global-home-root-anchor-tier.adoc`).

## The cap and the reap threshold are machine-global

Both values the build queue admits and reaps against are machine-global, for the
same reason the queue file itself is: they are applied to EVERY repository's
entries in the one shared queue, so a per-repo value is one a caller can hold while
contending against a caller holding a different one.

**The cap.** `max_slots` resolves through the shared
`_machine_config.resolve_max_slots()` from `~/.plan-marshall/marshalld/machine-config.json`
— never the calling repository's `marshal.json`. The resolver is cwd-independent, so
a process that has moved its working directory (the daemon's post-`double_fork`
`chdir('/')`) can no longer degrade silently to the default. Every `acquire` /
`release` result therefore reports `max_slots_source` beside `max_slots`. The
source vocabulary and the operator verbs that write the file are documented where
that script is — [`manage-build-server/SKILL.md`](../manage-build-server/SKILL.md)
§ "The machine-global build-slot cap".

**The reap threshold.** `upper_limit_seconds` is a TOP-LEVEL field of
`build-queue.json` — the same file whose entries it governs — rather than a per-repo
key in the main-anchored `run-configuration.json`. Under a per-repo value, a repo
that had never seen a long build could reap another repo's live long build early,
while each repo's releases ratcheted only its own copy; living in the queue's own
state makes it single-valued host-wide by construction. It is read and written
INSIDE the queue's own `rmw_json` critical section on every path: the reaper reads
it from the state it is already mutating, `release` recomputes `max(current, held)`
clamped to `[600, 3600]` there too, and `limit set` writes through the same
mutation. The reaper's threshold is `2 ×` that value. A release persists the
recomputed value ONLY when it actually moves — writing back an unchanged floor would
materialise the field and destroy the `default_floor` / `queue_state` distinction.

**A surviving per-repo value is reported, never honoured.** A `build.queue.max_slots`
in the caller's `marshal.json` is read by `acquire` for the SOLE purpose of reporting
it (`per_repo_max_slots` + a `per_repo_max_slots_not_in_effect` warning); a
`build.queue.upper_limit_seconds` in the caller's `run-configuration.json` is read by
`limit get` for the SOLE purpose of reporting it (`per_repo_value`). Neither value
ever reaches the applied cap or threshold.

### Cap disagreement is reported, never reconciled

Because the cap is resolved per process while the queue is shared host-wide, two
sessions can still admit against different caps — a daemon started before a `config
set`, or a caller whose machine-global file became unreadable. Every new entry is
therefore stamped at admission with **`admitted_under_max_slots`**, the cap it was
actually admitted under. The stamp is written once and never rewritten: a promotion
moves the entry dict from `waiting` to `active` and carries the original stamp with
it.

`acquire` compares its own resolved cap against the stamps of every pre-existing
active and waiting entry and reports `cap_agreement`:

| Verdict | When |
|---------|------|
| `disagree` | At least one stamped entry was admitted under a different cap |
| `unknown` | Nothing disagreed, but at least one entry carries no usable stamp |
| `agree` | Every entry carries a stamp equal to this caller's cap |

`disagree` outranks `unknown`, because a proven disagreement is not made less true
by a second entry that could not be compared. An entry whose stamp is absent, or is
not a positive `int` (a `bool` is rejected despite being an `int` subclass), counts
as unstamped and is **never** counted as agreement — a missing measurement treated
as a match is what would let a real disagreement report as `agree`. See
[scope-limited-negative-is-unknown.md](standards/scope-limited-negative-is-unknown.md).

The verdict always rides with its population (`cap_compared_count` /
`cap_unstamped_count`), so an `agree` can never be read off a comparison that never
happened: publishing the population is what makes an `agree` over an EMPTY queue
visible as such rather than reading like a clean bill of health. The comparison runs
after the reaper and the dead-holder prune — so a reclaimed entry's stamp raises no
conflict nobody can act on — and BEFORE the caller's own entry is appended, so an
empty queue reports `cap_compared_count: 0` rather than counting the entry this very
call is about to create. Both the comparison and the stamp happen inside the SAME
serialized `rmw_json` mutation that admits, so the verdict describes exactly the
queue state the admission decided against.

On a `disagree`, `acquire` emits **one** WARN-level `cap-disagreement` `[LOCK]`
event — one per acquire, not one per disagreeing holder, because the disagreement is
a single property of this admission and the holders ride along as fields
(`caller_max_slots`, `caller_max_slots_source`, `disagreeing_count`,
`compared_count`, `unstamped_count`, `disagreeing_holders`).

**Reporting is the whole of it.** Admission logic is unchanged: the admitting caller
applies ITS OWN cap, existing stamps are left exactly as they were admitted, and
neither value is picked as authoritative. Reconciling the two is deliberately out of
scope, because choosing a winner is what a per-caller cap over a shared queue cannot
do correctly — which is also why the warning names no remedy command.

## Shared Core (`scripts/_locks_core.py`)

The shared core is the TOCTOU / check-then-act mitigation surface for every
consumer. It exposes:

- `holder_is_dead(holder, project_root=None)` — the plan-liveness predicate. A
  holder is dead when its plan directory exists in NEITHER
  `{root}/.plan/local/plans/{holder}` NOR
  `{root}/.plan/local/worktrees/{holder}/.plan/local/plans/{holder}`, where
  `{root}` is the supplied `project_root` when given, else the CALLING project's
  main checkout (cwd-independent). The optional `project_root` parameter
  project-qualifies the liveness check for machine-global consumers: under the
  machine-global build queue (ADR-008) a session in project B checking a holder
  recorded by project A must resolve liveness against A's checkout — the queue
  stamps each entry with its acquirer's `project_root` and the prune forwards it,
  so a foreign project's LIVE holder is never falsely reclaimed. The merge-lock
  caller passes nothing and keeps the caller-anchored behaviour unchanged. An
  empty/malformed holder is treated as dead (a corrupt lock is reclaimable);
  resolution failures propagate loudly. Checking both paths is load-bearing — an
  actively-executing holder's plan dir has been MOVED into the worktree
  (ADR-002), so a main-only check would wrongly declare it dead and let a
  concurrent acquirer steal the lock. Its FIFO-prune contract (dropping a
  crashed waiter's queue entry) is unchanged.
- `holder_has_live_worktree(holder)` — a STRONGER presence/heartbeat liveness
  signal that gates automatic stale-reclaim. It does NOT trust the bare existence
  of the worktree directory `<main>/.plan/local/worktrees/{holder}`: an orphaned
  empty shell (a worktree dir left on disk after a never-persisted plan or an
  incomplete/post-migration finalize teardown, carrying no git plumbing and no
  live plan) would masquerade as mid-recovery under a bare `dir.exists()` check
  and permanently block the merge-lock auto-reclaim. Instead it returns True ONLY
  for a genuine live/mid-recovery worktree — one carrying a concrete live-worktree
  marker under `worktrees/{holder}`: EITHER a git-worktree gitdir link (the `.git`
  marker at the worktree root — a `.git` file pointing at the registered worktree
  admin dir, or a `.git` directory — meaning the git plumbing is still wired up)
  OR a live plan dir moved into the worktree
  (`worktrees/{holder}/.plan/local/plans/{holder}`, present while the plan is
  executing or mid-finalize). It returns False for an orphaned empty shell
  carrying NEITHER marker. A holder judged dead-by-plan-dir-absence may still be
  MID-RECOVERY — its worktree is on disk with git plumbing intact but the plan dir
  has been moved out (an interrupted finalize move-back). The `merge_lock` acquire
  path evaluates this guard BEFORE the auto-reclaim branch and REFUSES to reclaim
  a plan-dir-dead-but-live-worktree holder (see the `stale_holder_live_worktree`
  blocked payload below); the FIFO prune retains such a waiter rather than
  dropping it, through `waiter_retention` below, which is what `queue-list`
  reports as the entry's `retention`. Strengthening the predicate only NARROWS the refuse-reclaim set —
  an orphaned shell now permits auto-reclaim while a genuine mid-recovery worktree
  stays protected. Anchored at main (cwd-independent) exactly like
  `holder_is_dead`; an empty/malformed holder → False.
- `holder_staleness(holder, project_root=None)` — the main-anchored three-valued
  staleness verdict (`fresh` / `stale` / `unknown`) that the manual-release recovery
  path consults instead of a cwd-scoped enumeration. It composes the two predicates
  above, consulting ONLY main-anchored paths: `fresh` when the holder is alive or
  mid-recovery (a live worktree present), `stale` only when main-anchored-dead AND
  no live worktree, and `unknown` when the main-anchored `.plan/local` base cannot be
  resolved — surfaced explicitly, NEVER swallowed as `stale` (ADR-009 fail-closed).
  It is the guard against the sibling-worktree misjudgement: a holder live in a
  DIFFERENT worktree reads `fresh` regardless of the querying cwd, so it is never
  force-released. See [scope-limited-negative-is-unknown.md](standards/scope-limited-negative-is-unknown.md).
- `waiter_retention(holder)` — WHY the FIFO admission prune KEEPS a holder's queue
  entry, as the closed vocabulary `queue-list` publishes beside `liveness`:
  `plan_dir` (the holder's plan directory exists), `git_marker` (no plan directory,
  but `worktrees/{holder}` carries the `.git` marker, so the entry is retained as a
  possible mid-recovery worktree), `none` (neither marker — the next prune drops
  it), or `unknown` (the predicates could not be consulted; NEVER read as `none`,
  ADR-009 fail-closed). It composes `holder_is_dead` and
  `holder_has_live_worktree` rather than re-deriving either, and it is the ONE
  predicate behind both the prune and the reported field, so the retainer and the
  reporter cannot disagree about which entries survive.
- `rmw_json(path, mutate)` — the TOCTOU-safe read-modify-write helper for JSON
  state files. It is path-agnostic: the CALLER resolves the path (main-anchored
  for the merge queue, machine-global under `home_root()` for the build queue). It
  serializes the mutation (an `O_EXCL` guard / atomic temp-file replace) so two
  sessions cannot both observe the same pre-state and both claim a slot/lock. A
  missing or corrupt file is treated as empty (`{}`). It is the single
  read-modify-write mechanism BOTH the build queue (`build-queue.json`) and the
  merge lock's FIFO admission queue (`merge-queue.json`) build on; the merge lock's final `k=1` grant stays the
  atomic `O_EXCL` create on `merge.lock` (NOT `rmw_json`), with `rmw_json` serving
  only the FIFO enqueue/dequeue in FRONT of that grant. The TOCTOU / check-then-act
  mitigation menu lives in `ref-code-quality/standards/code-organization.md#toctou--check-then-act-hazards`
  and is not duplicated here.
- `log_lock_event(lock, event, lock_id, **fields)` — the single best-effort
  `[LOCK]` emission point both lock primitives call at each lifecycle point
  (`merge_lock`: acquired / reclaimed / blocked / released; `build_queue`:
  acquired / blocked / released / reaped-stale / cap-disagreement). It appends a `[LOCK]`-tagged
  line to the single main-anchored global lock-event log (`lock-{date}.log`
  under `<main>/.plan/local/logs/`, the same global-log directory every other
  global-log producer and consumer uses) — never the per-worktree work-log —
  because locks are cross-session, main-anchored coordination whose event
  timeline must be shared across all sessions. The directory is resolved
  main-anchored rather than via the cwd-relative `get_base_dir()`, which would
  fragment one shared timeline into one file per worktree. Uses `WARNING` level for `reaped-stale` and
  `cap-disagreement`; `INFO` for
  every other event. The entire body is best-effort: any failure (resolution,
  unwritable dir, encoding) is swallowed so a logging error can never affect
  lock correctness.

Consumers import the core via PYTHONPATH (mirroring how `script-shared` modules
are consumed):

```python
from _locks_core import holder_is_dead, rmw_json, log_lock_event
```

## Canonical invocations

The canonical argparse surface for the two entry-point scripts this skill
registers: `merge_lock.py` and `build_queue.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT,
matching its heading only — the body is never read; `manage-invocation-invalid` derives
its accept-set from a live `--help` walk rather than from this section. Consuming docs
xref this section by name instead of restating the command inline. See
[`pm-plugin-development:plugin-script-architecture` cross-skill-integration.md](../../../pm-plugin-development/skills/plugin-script-architecture/standards/cross-skill-integration.md) § "Script invocation in documentation".

### merge_lock — acquire

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock acquire \
  --plan-id PLAN_ID [--wait-seconds WAIT_SECONDS] \
  [--interval-seconds INTERVAL_SECONDS] [--no-title-token]
```

`acquire` FIFO-enqueues `--plan-id` into `merge-queue.json` (idempotently — a
re-poll preserves the plan's FIFO position) and admits ONLY the FIFO-front plan.

**Non-blocking by default; bounded waiting with `--wait-seconds`.** With the default
`--wait-seconds 0` the call is ONE non-waiting attempt and a blocked result returns
at once. With `--wait-seconds S` (`S > 0`) it repeats the WHOLE non-waiting attempt —
FIFO enqueue, front check and `O_EXCL` create, each re-decided on a fresh guarded
read — every `--interval-seconds` (default `15`) until it is admitted, it returns
`status: error`, or the per-call bound lapses. The bound is `S` clamped to 480
seconds so the call returns before the host's per-call ceiling (see
[`plan-marshall/standards/waiting.md`](../plan-marshall/standards/waiting.md) § "The
inner ceiling must margin-clear the outer one"). The pause runs only between
attempts, after each attempt has released the guard, so the wait never holds the
store's critical section. A reentrant self-holder acquire returns
`action: already_held` on the first attempt with no wait.

**Re-issue until the budget is spent.** A consumer holding an admission budget longer
than one call (the Pre-Merge Gate's `merge_queue_wait_budget_seconds`) re-issues
`acquire --wait-seconds {per_call}` — `{per_call}` being the remaining budget capped
at the per-call bound — subtracting each call's `waited_seconds`, until
`admission: admitted` or the budget is spent. Each call is one bounded tool call; the
consumer never sleeps between calls.

A non-finite or negative `--wait-seconds`, or a non-finite or non-positive
`--interval-seconds`, is refused (`status: error`, `error_code: INVALID_INPUT`)
before the store is touched.

Every payload past that refusal carries the last attempt's fields plus:

| Field | Meaning |
|-------|---------|
| `waited_seconds` | Whole seconds this call spent waiting (`0` for a single attempt); a caller holding a total budget subtracts it |
| `timed_out` | `true` when the per-call bound lapsed while the plan was still blocked — a bound, not a verdict, so the caller re-issues the call. `false` on an admitted or error result |

Output carries an `admission` discriminator:

- **`status: success`, `admission: admitted`** — this plan is the FIFO front and
  holds the `O_EXCL` lock (`action: acquired`, or `action: already_held` on a
  reentrant self-holder re-acquire). Fields: `holder`, `lock_path`, `reclaimed`,
  `waiting_count`.
- **`status: blocked`, `admission: blocked`** — this plan is NOT the FIFO front,
  or is the front but a FOREIGN live holder holds the lock. A structured re-poll
  signal (NOT a hard error). Fields: `blocked_reason`, `blocking_plan_id`,
  `lock_path`, `waiting_count`, and — on the `not_fifo_front` cause — `queue_front`
  (`plan_id`, `position`, `liveness`, `location`, `retention`, `exit_command`), the
  entry this plan is queued behind with its liveness, its retention reason and the
  `merge_lock dequeue --plan-id {front}` command that withdraws it. The consumer
  re-issues `acquire --wait-seconds`
  (preserving FIFO position) until `admission: admitted` or its wait budget is
  exhausted, then fires the last-resort `question`. A `queue_front` whose
  `retention` is `git_marker` will never leave on its own — that is the entry to
  hand to the operator, with its `exit_command`, instead of polling to budget.
  - **`blocked_reason`** names WHICH cause produced the block, and is
    present on every blocked payload. Three causes hid behind the one `blocked`
    label, and only `not_fifo_front` has no blocking plan to name — the two
    lock-contended causes name the holder:

    | `blocked_reason` | Meaning | `blocking_plan_id` |
    |------------------|---------|--------------------|
    | `not_fifo_front` | This plan is not the queue front, so it never attempted the `O_EXCL` create. What blocks it is its own queue position, not a holder. | `null` **by construction** whenever no lock happens to be held |
    | `lock_held_by_live_holder` | This plan IS the front and lost the `O_EXCL` race (or its stale reclaim) to a live foreign holder. | the holder |
    | `stale_holder_live_worktree` | The front met a plan-dir-dead holder whose worktree is still live, so auto-reclaim was refused (see below). | the holder |

    ⛔ `blocking_plan_id: null` beside `waiting_count > 0` is **not** a
    contradiction — it is the ordinary shape of `not_fifo_front`, and reading it
    as one is what sent an operator to open `merge-queue.json` by hand. Read
    `blocked_reason` first; use `queue-list` when you need the queue itself.
  - **`stale_holder_live_worktree: true`** — a distinct blocked sub-case (present
    ONLY on this path; the ordinary non-front / foreign-live-holder blocked payload
    omits the field). It is the refuse-auto-reclaim signal a
    plan-dir-dead-but-live-worktree holder produces: acquire found the holder dead
    by plan-dir absence but its worktree directory is still on disk
    (`holder_has_live_worktree` True), so it REFUSES to force-release a possibly
    mid-recovery holder and returns this discriminator instead. The existing
    branch-cleanup budget-exhaustion escalation surfaces it to the operator for
    explicit confirmation. The deliberate reclaim path for a dead holder past
    its hold budget is the `budget-reclaim` verb below (fail-closed on
    `fresh`/`unknown`) — the acquire surface is unchanged apart from this added
    discriminator.

`--no-title-token` suppresses the terminal-title surface for this call (the
move-back merge lock passes it so no spurious glyph appears). Otherwise `acquire`
writes a ⏳ `lock-waiting` / 🔒 `lock-owned` title token stamped with the
`merge-lock` **owner**; the paired `release` clear is owner-scoped, so a lock
surface can neither clobber a concurrent build bracket's `build-busy` token nor
be clobbered by one. See
[`platform-runtime/standards/terminal-title-architecture.md`](../platform-runtime/standards/terminal-title-architecture.md)
§ Channel Delivery Contract ruling (c) for the record shape and arbitration rule.

### merge_lock — check

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock check \
  --plan-id PLAN_ID
```

A non-mutating holder read: `status: free` when no lock file exists,
`status: held` + `holder_plan_id` when one does, and `status: unreadable` +
`error` when the path cannot be read as a holder (a read fault, an unreadable
parent, a directory in its place, bytes that are not UTF-8, or a file naming no
holder). On the `held` branch it also
surfaces a `staleness` field (`fresh` / `stale` / `unknown`, from
`holder_staleness`) — the authoritative main-anchored verdict the manual-release
recovery recipe consults instead of a cwd-scoped `manage-status list` /
`worktree-list` enumeration. The three-valued read is what
`read_lock_holder` publishes, and `check` reports it rather than collapsing
`unreadable` into `free`.

**This is the proof the merge dispatch asks for.** `pre_merge_gate merge` reads the merge-lock holder through `merge_lock.read_lock_holder` — never by re-deriving the lock file's shape — and refuses with `merge_lock_not_held` unless the recorded holder is the plan asking to merge, naming the `holder` it read, the `plan_id` it asked about and the remedy. A lock held by another plan, an absent lock and an unreadable lock file are three distinct refusals, and the last two fail closed.


### merge_lock — queue-list

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock queue-list
```

The read-only inspection of the FIFO admission queue `check` deliberately does not
touch. It declares **no `--plan-id`** — it asks about the queue, not about one
plan, so appending one is an `unrecognized arguments` rejection.

**It mutates nothing, under any input.** The store is read non-mutatingly (never
through `rmw_json`, which always commits a state back), and EVERY entry is
reported — including one whose holder is not live. Reporting a dead front entry is
the answer; removing it belongs to `acquire` / `release` under their own
serialization. This verb exists because the alternative was opening
`merge-queue.json` by hand, and that hand-read re-implemented the queue's
semantics including holder liveness, got it wrong, and pruned a live sibling
plan's slot.

Fields: `snapshot`, `queue_path`, `lock_path`, `lock_held`, `lock_holder`,
`waiting_count`, `entries[]`. Each entry carries `position`, `plan_id`, `ts`, `liveness`, `retention` and `location`.

- **Order is arrival order.** `entries[]` is the stored `waiting` list order,
  which IS the FIFO order, and is NOT re-sorted by `ts`, `plan_id`, or liveness.
  `position` is the 0-based index, so position `0` is the front and the only
  admission-eligible entry.
- **`liveness`** is resolved through `git-workflow locate-plan-checkout` — the
  same seam the `manage-status` read verbs consult, so there is one resolution
  contract rather than two. `live` (the verb found the plan on a checkout or in
  its worktree), `not_live` (the verb rendered a verdict and no checkout holds
  it), or `unknown` (the verb could not be consulted or answered outside its
  vocabulary). ⛔ `unknown` is **not** a synonym for `not_live`: reading an
  unanswerable consult as "dead" is precisely the inference that pruned a live
  slot. `location` carries the verb's own verdict (`current` / `worktree` /
  `not_found`), or `null` when it did not answer.
- **`retention`** names what KEEPS the entry in the queue — the same
  `_locks_core.waiter_retention` predicate the admission prune consults, so the
  retainer and this report cannot disagree: `plan_dir` (the holder's plan
  directory exists), `git_marker` (no plan directory, but `worktrees/{holder}`
  carries a `.git` marker, so the entry is retained as a possible mid-recovery
  worktree), `none` (the next prune drops it), or `unknown` (the predicate could
  not be consulted — never read as `none`). `liveness` and `retention` are
  deliberately separate readings: an entry can be `not_live` and still retained,
  and that pairing is exactly the case where a dead-looking holder keeps every
  waiter behind it. A retained entry does not expire on its own; the exit is
  `merge_lock dequeue --plan-id {holder}`, which the `not_fifo_front` blocked
  reply names in its `queue_front.exit_command` field.
- **`snapshot: point_in_time`** says so in the payload: the read is deliberately
  unguarded, so a caller acting on an entry it saw is acting on a snapshot the
  front may already have moved past. The mitigation menu for the general shape is
  [`ref-code-quality/standards/code-organization.md`](../ref-code-quality/standards/code-organization.md#toctou--check-then-act-hazards) § "TOCTOU / Check-Then-Act Hazards".

### merge_lock — release

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
  --plan-id PLAN_ID [--require-stale] [--no-title-token]
```

By default `release` is the unconditional self-holder release (removes the lock
only when this caller is the recorded holder; idempotent no-op otherwise). With
`--require-stale` it becomes a fail-closed recovery release: the removal is
CONDITIONAL on the recorded holder's `holder_staleness` verdict — it evicts only a
provably `stale` holder (through the observed-file eviction arbitration, never a
blind unlink) and REFUSES (`status: refused`, `reason: holder_not_provably_dead`)
on a `fresh` or `unknown` verdict, so a holder live in a sibling worktree is never force-released.

`--no-title-token` matches the acquire-side suppression: the caller never set a
token, so there is nothing to clear. Otherwise the release path issues an
owner-scoped `merge-lock` clear and settles the state for the next render event.

### merge_lock — dequeue

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock dequeue \
  --plan-id PLAN_ID
```

Removes `--plan-id`'s entry from the FIFO admission queue and touches nothing
else: it never reads, creates, or removes `merge.lock`, and never touches the
`rate_windows` key. It is the cleanup for an `acquire` that took no lock — a
`status: error` result, or a blocked admission the caller abandons — which must
undo the FIFO enqueue an attempt may already have made.

⛔ `release` is the wrong verb for that cleanup. `release` unlinks `merge.lock`
whenever the recorded holder equals `--plan-id`, and a concurrent session for the
SAME plan shares that one FIFO entry: if it was admitted and created the lock after
the refused attempt, a `release` deletes its live lock mid-merge and breaks the
`k=1` mutex. `dequeue` leaves that lock to its holder.

Idempotent. Output: `status: success` with `action: dequeued` (an entry was
removed) or `action: noop` (none was queued), plus `plan_id` and the post-removal
`waiting_count`. A queue that cannot be resolved or whose guarded
read-modify-write fails returns `status: error`. `integrate_into_main` runs the
same dequeue in-process (`merge_lock.run_dequeue`) for its own refused acquire.

### merge_lock — budget-reclaim

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock budget-reclaim \
  --plan-id PLAN_ID --hold-start EPOCH --hold-budget-seconds SECONDS
```

The waiter-side reclaim for the orchestrator-layer `merge_hold_budget_seconds`
bound.

`--hold-start` is a **POSIX epoch in seconds**. It is declared `type=float`, so the
integer form `date +%s` prints is accepted, and so is a fractional epoch. An
ISO-8601 timestamp string is NOT an epoch: argparse rejects it (exit 2) before the
script body runs, so the lock is never touched. `acquire` returns no timestamp, so
the caller captures the value itself — the binding lives in
[`phase-6-finalize/standards/branch-cleanup.md`](../phase-6-finalize/standards/branch-cleanup.md)
§ "Merge-Mutex Hold Window" invariant 2 and is not restated here. Outcomes:

- **No lock file** → `status: success`, `action: nothing_to_reclaim`
  (a concurrently-released lock is not an error).
- **Elapsed (`now - hold_start`) below budget** → `status: success`,
  `action: not_due` — the holder keeps its budget; the waiter keeps polling.
- **Elapsed at/past budget** → the removal is CONDITIONAL on the recorded
  holder's `holder_staleness` verdict, reusing the `release --require-stale`
  eviction core: only a provably `stale` holder is evicted (observed-file
  sidecar arbitration, dequeued from the FIFO front); a `fresh` or `unknown`
  holder is REFUSED (`status: refused`, `reason: holder_not_provably_dead`),
  so a live-but-slow holder is never force-released here.

Caller bugs fail before the lock is touched: a non-finite or negative
`--hold-start` (`error: invalid_hold_start`) and a non-finite or
non-positive `--hold-budget-seconds` (`error: invalid_hold_budget`) return
`status: error`. Every branch carries `elapsed_seconds` and
`hold_budget_seconds` for budget auditing — including the invalid-input
refusals, where a non-finite input reads as the `0.0` sentinel (a shape
totality marker, never a measurement). No title-token surface: the caller
waits; it holds nothing.

### merge_lock — rate-window claim

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock rate-window claim \
  --plan-id PLAN_ID --bot-kind BOT_KIND --pr-number PR_NUMBER \
  [--window-seconds WINDOW_SECONDS] [--attempt-cap ATTEMPT_CAP]
```

Claims `--bot-kind`'s rate window for `--plan-id`, recording the window expiry and
advancing the recovery-attempt counter. The plan id is validated as kebab-case in the
rate-window dispatcher BEFORE any store access — this CLI builds its own argument table
and does not inherit the shared `--plan-id` validator, so without that check an empty id
would write its count under a key the ledger reader drops. `--window-seconds` carries the ETA parsed
from the bot's registry `rate_limit_eta_patterns` (default: the shipped one-policy-window
length, which `rate-window --help` prints). `--attempt-cap`
is the recovery budget per `(bot_kind, plan)`; omit it to take the shipped
default, which `rate-window --help` prints — this page names the flag rather than
restating its value, so the number cannot drift out of agreement with the code that
defines it. Idempotent for the self-holder: a re-claim renews the same record in
place rather than contending. `--pr-number` is REQUIRED and identifies the window
record; it is NOT part of the attempt counter's key, so a replacement PR inside one
plan spends from the same budget. Outcomes:

- **`status: success`** — the claim is held. `action` is `claimed` (first claim),
  `renewed` (self-holder re-claim), or `reclaimed` (the previous holder's window
  elapsed or its plan is dead). Fields: `holder` (this plan), `expires_at`,
  `seconds_remaining`, `attempts`, `attempt_cap`, `attempts_remaining`,
  `reclaimed_from`.
- **`status: blocked`, `reason: window_held_by_other_plan`** — a DIFFERENT live plan
  holds an unexpired window. No mutation. Fields: `holder`, `expires_at`,
  `seconds_remaining`.
- **`status: refused`, `reason: recovery_cap_exhausted`** — the recursion cap
  (`attempt_cap` recovery events per bot per PLAN) is spent. No mutation; the consumer
  escalates rather than re-triggering the bot. The attempt counter is scoped to
  `(bot_kind, plan_id)` — never to the PR — and survives a release, a takeover by
  another PLAN, and a takeover by another PR. Because a close-and-reopen cycle keeps
  the plan while changing the PR, the cap cannot be reset by re-opening the pull
  request: the replacement PR spends from the same ledger.

### merge_lock — rate-window check

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock rate-window check \
  --plan-id PLAN_ID --bot-kind BOT_KIND --pr-number PR_NUMBER [--attempt-cap ATTEMPT_CAP]
```

A pure non-mutating read: `status: held` while a holder's window is unexpired,
`status: free` otherwise (including a released or elapsed record). Fields: `holder`,
`pr_number`, `expires_at`, `seconds_remaining`, `expired`, `attempts`,
`attempts_for_plan`, `attempt_cap`, `attempts_remaining` — on BOTH branches, including
the one where no record exists yet, so a consumer never branches on whether the
window has been claimed. It reads once and returns at once; the verb that waits on
this same read is `rate-window wait` below.

**Re-entry read.** A `check` by the plan whose own claim has elapsed and was never
released reports `status: free`, `expired: true` and `holder` naming that plan — for
this PR, with `attempts_for_plan` unchanged. That is how a re-dispatched
`automatic-review` step recognises its own elapsed claim without issuing a second
`claim`, which matters because a self-holder re-claim (`action: renewed`) advances
the attempt counter exactly as a first claim does.

`--pr-number` is REQUIRED here for the same reason it is on `claim`: it identifies
the window record being read. It is not part of the attempt budget, which is the
caller's PLAN's — so the same plan reads the same remaining budget across a
close-and-reopen cycle. A `check` without one is refused (`status: error`) before
the store is read.

Two counts are published because they answer different questions. `attempts` is the
raw stored count for `--bot-kind`, whatever plan it belongs to. `attempts_for_plan` is
the part of it that counts against the CALLER: zero exactly when the caller has no
ledger entry, and still the caller's own spent count when the record currently
belongs to a DIFFERENT plan — the ledger keeps a displaced plan's count, which is
what makes it survive a takeover.
`attempts_remaining` is derived from `attempts_for_plan`, never from `attempts`.

**Invariant — `check` and `claim` agree.** A `check` immediately followed by a
successful `claim` by the SAME plan reports exactly one more remaining attempt than
that claim does, because both compute the spent count the same way. This is what
makes `check` safe to read before acting: when the two disagreed, a `check` for a
plan the stored record did not belong to reported the budget exhausted while the
`claim` that followed would have succeeded, so a read-before-act consumer skipped a
recovery it was still allowed to run.

### merge_lock — rate-window wait

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock rate-window wait \
  --plan-id PLAN_ID --bot-kind BOT_KIND --pr-number PR_NUMBER \
  [--grace-seconds GRACE_SECONDS] [--wait-seconds WAIT_SECONDS] \
  [--interval-seconds INTERVAL_SECONDS] [--attempt-cap ATTEMPT_CAP]
```

A bounded, read-only wait until `--bot-kind`'s rate window has elapsed. It re-reads
the claim's own expiry — the same read `rate-window check` performs — every
`--interval-seconds` (default `15`) until the **wake instant**, the stored
`expires_at` plus `--grace-seconds`, has passed, or until the per-call bound
`--wait-seconds` lapses first. `--pr-number` is REQUIRED, as on `check`.

`--grace-seconds` defaults to a stated non-zero wake margin, the script's
`_RATE_WINDOW_WAKE_MARGIN_SECONDS`; `rate-window --help` prints its value, so this page
names the constant rather than restating the number. With no margin the wake instant
IS the expiry, and the re-dispatch it triggers races the claim's own expiry. An
explicit value replaces the margin, and `--grace-seconds 0` wakes at `expires_at`
itself.

It returns every `check` field as of its last read, plus:

| Field | Meaning |
|-------|---------|
| `timed_out` | `true` when the per-call bound lapsed before the wake instant. A bound, not a verdict — the caller re-issues the call. `false` means the wake instant was reached |
| `waited_seconds` | Whole seconds this call spent waiting; a caller holding a total budget subtracts it |
| `wake_at` | The wake instant in epoch seconds, or `null` when no window is recorded (never claimed, or released) — there is then nothing to wait for and the call returns at once |
| `grace_seconds` | The margin this call applied past `expires_at` — the default or the caller's explicit value. A caller holding a total budget accounts it outside that budget: it is waited past the window, not inside it |

The per-call bound is clamped to 480 seconds, whatever value is passed, so the call
returns before the host's per-call ceiling can cut it off mid-wait (see
[`plan-marshall/standards/waiting.md`](../plan-marshall/standards/waiting.md) § "The
inner ceiling must margin-clear the outer one"). A rate window runs to an hour, so
the caller re-issues the call until `timed_out` is `false`. The expiry is re-read on
every iteration rather than captured once, so a release, a renewal, or a takeover
while the call sleeps moves the wake instant with it, and each sleep is cut to the
wake instant so the call returns as the window elapses.

**It writes nothing and decides nothing.** The verb mutates no key of the store,
emits no `[LOCK]` event, and takes no guard between reads — it sleeps holding
nothing. Its return is a wake signal
only. Another plan can claim the window between this call reporting the wake and the
caller acting on it, so whoever acts re-reads the claim itself, and every claim or
release still goes through the guarded read-modify-write core: the decision is made
on a fresh read under the guard, never on this verb's answer. The mitigation menu
for that shape is
[`ref-code-quality/standards/code-organization.md`](../ref-code-quality/standards/code-organization.md#toctou--check-then-act-hazards).

A non-finite or negative `--grace-seconds` / `--wait-seconds`, or a non-finite or
non-positive `--interval-seconds`, is refused (`status: error`,
`error_code: INVALID_INPUT`) before the store is read.

The consumer is `phase-6-finalize` item 7a, in the main context. It issues this call
with no `--grace-seconds`, so the wake instant is the claim's `expires_at` plus the
default margin, and re-issues it under its total budget until `timed_out` is `false`. A `status: error`
return is a failed call, not a spent budget, and the consumer does not treat it as
one. No dispatched step calls this verb.

### merge_lock — rate-window release

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock rate-window release \
  --plan-id PLAN_ID --bot-kind BOT_KIND
```

Drops this plan's claim (`action: released`), or is a benign no-op when the window
is unclaimed or held by another plan (`action: noop`). The record is RETAINED with
its `plan_id` and `attempts` counter intact — the recursion cap counts recovery
events per bot per PLAN across the whole sequence, which releases the window between
attempts, and a released record that dropped its `plan_id` would leave the next
claim with no plan to charge the retained count to.

Unlike `claim` and `check`, `release` takes no `--pr-number` and refuses nothing when
it is absent: it drops the holder without consulting the attempt counter, so it has
no window to identify.

### merge_lock — poll-delay

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock poll-delay \
  [--min-seconds MIN_SECONDS] [--max-seconds MAX_SECONDS]
```

Returns ONE uniformly-drawn delay in seconds, bounded by `--min-seconds` (default
`300`) and `--max-seconds` (default `1200`) — the 5-to-20-minute range. Output:

- **`status: success`** — fields `delay_seconds` (the drawn value), plus
  `min_seconds` and `max_seconds` echoing the range it was drawn from, so a consumer
  reading only the payload need not know the defaults.
- **`status: error`** (`error_code: INVALID_INPUT`) — the bounds are malformed, in
  exactly three ways, checked in this order. Either bound is **non-finite** (`nan`,
  `inf`, `-inf`): `nan` compares False against every bound so neither check below can
  see it, and both it and `+inf` produce a non-finite draw. Either bound is
  **negative**: the drawn value is a duration a caller passes on, so a
  negative bound leaves this verb as a refused call rather than as a merely-odd
  number. Or `--min-seconds` **exceeds**
  `--max-seconds`: the pair is REFUSED, never silently swapped, because a swap returns
  a plausible delay drawn from a range the caller never asked for, so the caller's
  mistake survives as a wrong-but-believable number instead of surfacing as an error
  it can act on. Every refusal echoes `min_seconds` and `max_seconds`.

**It computes; it does not wait.** The verb returns the number and exits. No verb
sleeps while holding the guard, and no claim, release or single admission attempt
embeds a wait, because a wait inside one would hold a process open inside a critical
section every concurrently-finalizing plan contends on. Two verbs wait, both between
complete operations: `acquire --wait-seconds`, which pauses only between whole
admission attempts, and `rate-window wait`, which is read-only and guard-free; the
latter's `--grace-seconds` flag is where a caller would pass a drawn delay. No
workflow in this bundle calls `poll-delay`.

**It shares neither the store nor the mutex — it touches no state at all.** Unlike
the `rate-window` verbs, which at least co-tenant `merge-queue.json`, `poll-delay`
is a pure computation behind a CLI. It takes no `--plan-id`, reads no store, and
writes nothing to `merge.lock`, `merge-queue.json`, or the `rate_windows` key, so it
can be called from anywhere without contending for anything.

The randomness is injectable at the function seam (`compute_poll_delay`'s `rng`
parameter) rather than through a `--seed` flag, so a test can pin the draw and
assert the range deterministically. There is deliberately no seed flag: a seed is an
operator-facing reproducibility knob, and this value has no operator-facing reason to
be reproducible.

### build_queue — acquire

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:build_queue acquire \
  --plan-id PLAN_ID [--token TOKEN]
```

Accepted flags: `--plan-id` (**required**), `--token` (optional).

`--token` is the per-INVOCATION identity. A re-poll with the same token keeps this
build's FIFO place, and a second token for the same plan is a SECOND entry — two
concurrent builds of one plan each hold their own slot, so the first release
cannot free the second's. Omitted, the identity falls back to `--plan-id`, which
is the pre-token idempotence an older caller relies on.

Beyond `id` / `admission` / `active_count` / `waiting_count` / `queue_path`, every
result reports the cap it admitted under and the two cap reports:

| Field | Present | Meaning |
|-------|---------|---------|
| `max_slots` | always | The cap this call admitted against |
| `max_slots_source` | always | Where that cap came from (`machine_config` / `default` / `invalid` / `unreadable`) — reported unconditionally, because the value alone cannot distinguish a configured `5` from a fallback `5` |
| `max_slots_detail` | when `max_slots_source != machine_config` | Why a non-nominal source was reached; a nominal resolution has nothing to explain |
| `warnings` | **always** (empty when nothing applies) | Each entry is `{code, message}`. Consumers deduplicate on `code`, never on the message text. Two producers: `per_repo_max_slots_not_in_effect` and `cap_disagreement` |
| `per_repo_max_slots` | only when the caller's `marshal.json` carries the demoted key | `{value, in_effect: false}` — `in_effect` is stated explicitly so a reported value cannot be misread as an operative one |
| `cap_agreement` | always | `agree` / `disagree` / `unknown` — see the verdict rules below |
| `cap_compared_count` | always | The examined POPULATION (pre-existing active + waiting entries), `0` for an empty queue |
| `cap_unstamped_count` | always | How many of that population carried no usable stamp and so could not be compared |
| `cap_disagreement` | always (empty list when none) | One row per disagreeing holder: `id`, `plan_id`, `project_root`, `admitted_under_max_slots` |

`warnings` is always present so a consumer iterates it unconditionally and never
branches on whether a key is there — an optional-key shape is what makes a consumer
forget to look.

### build_queue — release

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:build_queue release \
  --plan-id PLAN_ID --id ID
```

Accepted flags: `--plan-id` (**required**), `--id` (**required** — the admission id
returned by `acquire`).

Reports `action` (`released` / `noop`), `promoted` (the FIFO-promoted waiter's id, or
null), `active_count`, `waiting_count`, `queue_path`, and the same `max_slots` /
`max_slots_source` / `max_slots_detail` cap fields as `acquire`. It does **not**
carry `warnings`, `per_repo_max_slots`, or any `cap_*` field: the demotion report and
the disagreement verdict are properties of an ADMISSION decision, and a release makes
none.

### build_queue — directory verbs

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:build_queue directory status \
  [--directory DIRECTORY]
python3 .plan/execute-script.py plan-marshall:manage-locks:build_queue directory clear \
  --directory DIRECTORY [--force]
```

`directory status` reports the per-directory build holder(s) and waiter(s) —
`holders[]` carrying `directory`, `plan_id`, `command`, `pid`, `held_seconds`,
`aged` and `reclaimable`, plus `waiters[]` and `reclaimable_count`. `reclaimable`
means the holder's process is gone (its pid is dead or an unreaped zombie, or
belongs to a process that started at another time), which is the only state
`directory clear` acts on without `--force`; `aged` says the record has outlived
the two-hour ceiling, which is evidence something is wrong but NOT that the holder
is dead. It is read-only, and it is the sanctioned way to ask who holds a
directory: a hand-read of `build-queue.json` has to re-derive pid liveness and
staleness, which is the same reason every other read here goes through the script.

`directory clear` reclaims one. Without `--force` only a DEAD holder is cleared —
its process is gone, as `reclaimable` states it. Age alone is not enough: a build may
legitimately run for hours and its directory is exactly what must not be stolen, so
an aged record whose process still reads alive needs `--force`, the operator's own
assertion that no build is running there. `action` is `cleared`, `noop` (nothing to
clear) or `refused_live` (a live holder and no `--force`), and `cleared_holder`
carries the record that was removed. Use it when a build was killed past its own
release and its record states no start time: a pid given to another process keeps
such a record looking alive, and nothing in the admission path may steal a live
build's directory.

### build_queue — the `limit` verbs and the threshold's home

`limit get` / `limit set --value N` read and write the adaptive stale-reclaim
threshold, a top-level field of `build-queue.json` itself (see **The cap and the
reap threshold are machine-global**).

## Integration

| Producer / Consumer | Direction | Notation |
|---------------------|-----------|----------|
| `workflow-integration-git:integrate_into_main` | consumes | `merge_lock acquire`/`release` around the move-back; in-process `run_dequeue` after an acquire that took no lock |
| `phase-6-finalize/standards/branch-cleanup.md` Pre-Merge Gate | consumes | `merge_lock acquire --wait-seconds` (re-issued under the admission budget on `admission: blocked`)/`check`/`release`; `dequeue` on an acquire `status: error` and on every exit that gives up the admission without holding the lock, including the budget-exhaustion "Skip merge" |
| build wrappers (`_build_execute_factory`, `_pyproject_execute`) | consume | `build_queue acquire`/`release` around `execute_direct` — the in-process fallback path (unregistered / daemon-down) |
| `manage-build-server:_marshalld_scheduler` (via the D5 routing seam) | consumes | the same machine-global `build-queue.json` — the registered path (daemon-served builds) |
| `automatic-review/SKILL.md` rate-limit recovery sequence | consumes | `merge_lock rate-window claim`/`check`/`release` |
| `phase-6-finalize/SKILL.md` item 7a (`rate_window_await` branch, main context) | consumes | `merge_lock rate-window wait`, re-issued one bounded call at a time under the total budget until the window has expired; `merge_lock rate-window release` when the budget is spent with the window still open |
| machine-global `machine-config.json` | produces | the machine-global `max_slots` that `build_queue acquire`/`release` resolve and report the source of; this skill only READS it |
| `_locks_core.rmw_json` | consumed by | both `build_queue` (`build-queue.json`) and `merge_lock` (`merge-queue.json` FIFO layer AND `rate_windows` claims) |

## Standards

- [scope-limited-negative-is-unknown.md](standards/scope-limited-negative-is-unknown.md) — the structural encoding of the invariant "an empty result from a scope that could not have observed the subject is `unknown`, not `absent`", the scope-limited-enumeration generalization of ADR-009 that `holder_staleness` + `release --require-stale` realize in code.
- [cwd-keyed-store-resolution-audit.md](standards/cwd-keyed-store-resolution-audit.md) — the fix-or-justify enumeration of every CWD-keyed store-resolution site against that invariant.
- [machine-global-config-scope-audit.md](standards/machine-global-config-scope-audit.md) — the derived enumeration of the sites where a config key and the state it governs sit in different anchoring tiers: a key read after a process moved its cwd away from the key's resolution root, and a key read per caller yet applied to machine-global shared state. Publishes both populations with the sweeps and the `ast` classification that re-derive them, the supplementary sweep covering the trees the inventory does not walk, and a current-state disposition for `build.queue.max_slots` and `build.queue.upper_limit_seconds`.

## Related

- `plan-marshall:script-shared` — provides `marketplace_paths.resolve_main_anchored_path` (the main-anchored resolver) and `triage_helpers` (CLI/error helpers).
- `plan-marshall:workflow-integration-git` — `integrate_into_main` consumer of the merge mutex.
- `plan-marshall:ref-code-quality` — the TOCTOU / check-then-act mitigation menu the shared core implements.
