#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Unified merge lock — the SINGLE main-anchored merge-to-main serializer with a
FIFO admission queue.

Notation: ``plan-marshall:manage-locks:merge_lock``

This standalone script serializes the merge-to-main critical section across
concurrently-finalizing plans with one main-anchored lock file at the MAIN
checkout's ``.plan/local/merge.lock``, fronted by a main-anchored FIFO admission
queue at ``.plan/local/merge-queue.json``. It is the SINGLE merge serializer used
by BOTH consumers — ``integrate_into_main``'s inner move-back mutex and the
``branch-cleanup.md`` Pre-Merge Gate — reconciling the two formerly-duplicated
merge-lock layers (the file ``O_EXCL`` lock and the ``status.metadata``
marker-scan) into one primitive on the shared ``_locks_core`` coordination core.

**The FIFO admission layer (fairness).** The bare ``O_EXCL`` mutex grants the
lock to whichever racing acquirer wins the kernel ``EEXIST`` race — under N
concurrently-finalizing plans this has no ordering, so the plan that happens to
re-poll first after a release wins, never the longest-waiting one. This script
layers a FIFO admission queue (``merge-queue.json``, managed through the SAME
shared :func:`_locks_core.rmw_json` TOCTOU-safe read-modify-write the build queue
uses) onto the lock so the longest-waiting plan merges next. ``acquire`` first
FIFO-enqueues ``--plan-id`` into ``merge-queue.json`` (idempotently — a plan
already in the queue KEEPS its FIFO position (its existing list slot), never
re-appended to the back, mirroring ``build_queue.run_acquire``'s idempotent
fast-path). A plan is admission-eligible ONLY when it is the FIFO front (the first
entry in serialized arrival order — list position, not admit-``ts``, see
``_fifo_front``); when eligible it attempts the existing ``O_EXCL`` create and on success returns
``admission: admitted``. A non-front plan, or a front plan that loses the
``O_EXCL`` create, returns ``admission: blocked`` — a structured re-poll signal,
NOT an error. By default ``acquire`` is a single non-waiting attempt and re-polling
is the CONSUMER's job (the Pre-Merge Gate's admission loops, bounded by
``merge_queue_wait_budget_seconds``). ``acquire --wait-seconds S`` moves that
re-poll into one bounded call: it repeats the WHOLE non-waiting attempt — FIFO
enqueue, front check and ``O_EXCL`` create, each re-decided on a fresh guarded
read — and paces BETWEEN attempts, never inside the ``rmw_json`` guard, so no guard
is held while it waits. The consumer re-issues the call until admitted or its
budget is spent. The ``O_EXCL`` mutex stays the final ``k=1`` grant — the FIFO
layer decides WHO may attempt it, the kernel race decides the single winner.

It exposes eight actions — the three merge-mutex actions, the dequeue-only
``dequeue`` cleanup, the budget-aware ``budget-reclaim`` recovery verb, the read-only
``queue-list`` inspection of the FIFO queue, the ``rate-window`` claim that
co-tenants the same store, and the storeless ``poll-delay`` computation:

  * ``acquire`` — FIFO-enqueue ``--plan-id`` into ``merge-queue.json`` (idempotent,
    FIFO-position-preserving), then — only when this plan is the FIFO front —
    atomically create the lock file via ``O_EXCL``, writing the holder source
    (the acquiring ``plan_id``). A lock whose recorded holder no longer
    corresponds to a live plan is reclaimed (re-verified atomically after the
    reclaim decision). On a successful create or reclaim, returns
    ``status: success`` with ``admission: admitted``. **Reentrant per ``plan_id``:**
    when the existing lock is already held by the SAME ``plan_id``, acquire returns
    ``status: success`` with ``action: already_held`` and ``admission: admitted``
    immediately — no second ``O_EXCL`` create, no staleness check — so the
    finalize auto-merge path (``branch-cleanup`` then ``integrate_into_main``,
    re-acquiring under the same ``plan_id``) does not self-deadlock. The reentrant
    grant is not a second independent acquisition: release stays idempotent and
    holder-scoped, so the single ``os.unlink`` fires once when the holder releases.
    A non-front plan, or a front plan that loses the ``O_EXCL`` race against a
    FOREIGN live holder, returns ``status: blocked`` with ``admission: blocked``
    (carrying ``blocked_reason`` + ``blocking_plan_id`` + ``waiting_count``) — NOT a
    hard error — so the consumer re-polls (preserving FIFO position), by re-issuing
    ``acquire --wait-seconds`` (which repeats whole non-waiting attempts within a
    bounded call and adds ``waited_seconds`` + ``timed_out``), until admitted or its
    budget is exhausted, then the Pre-Merge Gate's
    ``AskUserQuestion`` last-resort escape hatch fires. ``blocked_reason`` (one of
    :data:`BLOCKED_REASONS`) is what separates the three causes the single ``blocked``
    label used to collapse: only the lock-contended ones have a blocking plan to name,
    so ``blocking_plan_id: null`` beside a non-zero ``waiting_count`` is EXPLAINED by
    the payload rather than reading as a contradiction; the ``not_fifo_front``
    cause also carries ``queue_front`` — the entry in front with its ``liveness``,
    its ``retention`` reason and the ``merge_lock dequeue`` command that withdraws
    it. A genuine error (resolution
    failure, unremovable file) stays ``status: error``.
  * ``check`` — a non-blocking holder read: ``status: free`` when no lock file
    exists, ``status: held`` + ``holder_plan_id`` when one does, and
    ``status: unreadable`` when the path could not be read as a holder.
    Never attempts
    to create or mutate the lock, and never touches the FIFO queue. On the
    ``held`` branch it also surfaces the authoritative main-anchored ``staleness``
    verdict (``fresh`` / ``stale`` / ``unknown``) so the manual-release recovery
    recipe consults a cwd-independent signal instead of a cwd-scoped enumeration.
  * ``queue-list`` — the READ-ONLY inspection of the FIFO admission queue
    ``check`` deliberately does not touch. Returns the ``waiting`` entries in FIFO
    (arrival) order, each with its holder's liveness resolved through
    ``git-workflow locate-plan-checkout`` — never a raw plans-directory read, which
    is the re-implementation that pruned a live sibling plan's slot — and each with
    the ``retention`` reason the admission prune consults, beside that liveness, so
    a retained entry and a pruned one are distinguishable from the payload alone. It
    mutates
    nothing under any input, reports a point-in-time snapshot and says so in its
    own payload, and takes no ``--plan-id``: it asks about the queue, not about one
    plan.
  * ``release`` — remove the lock file (only when this caller holds it), then
    dequeue ``--plan-id`` from ``merge-queue.json`` so the next FIFO entry becomes
    the front and is admitted on its next re-poll. With ``--require-stale`` it
    becomes a fail-closed recovery release: the removal is CONDITIONAL on the
    recorded holder's main-anchored ``holder_staleness`` verdict — evicting only a
    provably ``stale`` holder (through the observed-file eviction arbitration, never
    a blind unlink) and REFUSING (``status: refused``,
    ``reason: holder_not_provably_dead``) on a ``fresh`` or ``unknown`` verdict, so
    a holder live in a sibling worktree is never force-released.
  * ``dequeue`` — remove ``--plan-id`` from ``merge-queue.json`` and nothing else:
    it never reads, creates, or removes ``merge.lock`` and never touches the
    ``rate_windows`` key. It is the cleanup for an acquire that took no lock. A
    ``release`` there would be wrong: it unlinks ``merge.lock`` whenever the
    recorded holder equals ``--plan-id``, so a concurrent call for the SAME plan
    admitted after the refused attempt would lose its live lock. Returns
    ``action: dequeued`` when an entry was removed, ``action: noop`` when none was
    queued.
  * ``budget-reclaim`` — the waiter-side reclaim for the orchestrator-layer
    ``merge_hold_budget_seconds`` bound: given the recorded ``--hold-start``
    instant and ``--hold-budget-seconds``, a hold still blocked at/past budget
    reclaims ONLY a provably ``stale`` holder through the same observed-file
    eviction arbitration (and dequeues it from the FIFO front); a ``fresh`` or
    ``unknown`` holder is refused, and a hold inside budget reports
    ``not_due``. A live-but-slow holder is never force-released here.
  * ``rate-window {claim,check,wait,release}`` — the cross-plan claim on ONE review
    bot's rate window, used by the automatic-review recovery sequence to stop two
    concurrently-finalizing plans from both re-triggering a rate-limited bot. State
    lives under a ``rate_windows`` top-level key inside the SAME main-anchored
    ``merge-queue.json`` store, keyed by ``bot_kind``, mutated through the SAME
    :func:`_locks_core.rmw_json` critical section. ``claim`` is idempotent for the
    self-holder (it renews rather than contending) and enforces a recursion cap —
    ``--attempt-cap``, defaulting to :data:`_DEFAULT_RECOVERY_ATTEMPT_CAP` — of
    recovery events per bot per PLAN, returning an explicit ``exhausted`` verdict on
    the attempt past the cap; ``check`` is a pure read that reports the SAME per-plan
    budget ``claim`` would apply — the cap is keyed on the plan and not the PR, so a
    close-and-reopen cycle inside one plan spends from one budget; ``wait`` is the bounded read-only poll of that
    same read, returning once the window plus a wake margin has elapsed — the margin
    defaults to :data:`_RATE_WINDOW_WAKE_MARGIN_SECONDS` and ``--grace-seconds``
    replaces it — or its per-call bound lapses; ``release`` drops the holder while
    RETAINING the attempt counter so the cap survives the release between attempts.
  * ``poll-delay`` — a bounded random delay, in seconds. It COMPUTES and RETURNS
    the number; it never sleeps. See "No mutating verb sleeps" below.

**No verb sleeps inside a critical section — two verbs wait, both between whole
operations.** Nothing in this module sleeps while holding the guard, and no store
mutation embeds a wait. ``_claim_rate_window`` / ``_release_rate_window`` and the
single ``acquire`` attempt are non-waiting by design — an atomic claim, release or
admission attempt — because a wait embedded in one would hold a process open
inside a critical section every concurrently-finalizing plan contends on. Two verbs
wait, and both wait only BETWEEN complete operations. ``acquire --wait-seconds``
paces between whole non-waiting attempts: each attempt runs its own guarded
read-modify-write to completion and releases the guard before the pause, and the
next attempt re-decides admission from a fresh read rather than acting on what the
previous one saw. ``rate-window wait`` is outside the rule's reach by construction:
it is a read-only poll over the non-mutating
:func:`_read_store`, it takes no guard between reads, and it writes nothing —
neither the ``rate_windows`` key nor a ``[LOCK]`` event. Its return is a wake
signal and decides nothing: whoever acts on an elapsed window re-reads the claim
and goes through the guarded read-modify-write core, so the decision is made on a
fresh read under the guard, never on this verb's answer (the check-then-act menu
is ``ref-code-quality/standards/code-organization.md#toctou--check-then-act-hazards``).
``check`` and ``poll-delay`` stay single calls that return at once. ``poll-delay``
is a COMPUTATION only; ``--grace-seconds`` of ``rate-window wait`` is where a
caller would pass its number. ``poll-delay`` also touches NO state — no
``--plan-id``, no store read, and no write to ``merge.lock``, ``merge-queue.json``,
or the ``rate_windows`` key — so it is a pure function behind a CLI, safe to call
from anywhere without contending for anything.

**The rate window shares the STORE, never the MUTEX.** The rate-window actions
read and write only the ``rate_windows`` key. They never create, read, reclaim, or
release ``merge.lock``, and never read or mutate the ``waiting`` FIFO list —
claiming a bot's rate window does NOT serialize against merges. Coupling a bot's
multi-minute cooldown to the ``k=1`` merge serializer would stall every
concurrently-finalizing plan's merge behind a review-bot rate limit; the two
claims are independent and only co-reside in one file, sharing nothing but the
brief ``rmw_json`` guard both mutations serialize on. That co-tenancy is what
makes the FIFO mutators' sibling-key preservation load-bearing: ``_enqueue_fifo``
and ``_dequeue_fifo`` MERGE their ``waiting`` result into the state they were
handed, because a wholesale ``{'waiting': ...}`` replace would silently erase the
``rate_windows`` key on the next merge acquire.

**Reconciliation (the unified design).** This primitive KEEPS the file
``O_EXCL`` lock's proven correctness core — atomic ``O_EXCL`` create,
main-anchored resolution, cross-tree (main + worktree) holder-liveness
reclamation, idempotent foreign-safe release. It LAYERS ON the richer surface of
the former status-marker scan — the ``check`` action and the structured
``blocked`` + ``blocking_plan_id`` timeout payload that drives consumer re-poll —
AND the FIFO admission queue that gives merge contention a fair ordering. It DROPS
the status-marker scan's storage mechanism (the cross-plan ``status.metadata``
scan), its non-atomic optimistic write, and its lexicographic ``plan_id``
tiebreaker — the tiebreaker existed only to patch the scan's missing atomicity,
and the ``O_EXCL`` kernel race (loser gets ``EEXIST`` and re-polls) is the sole
arbiter of the single winner, so the tiebreaker is dead by construction. The merge
lock stays a ``k=1`` kernel-race mutex; the FIFO queue is the fairness layer in
FRONT of that mutex, deciding admission order, not a second concurrency bound.

**Holder liveness via the shared core (no duplicate).** The plan-liveness
predicate is :func:`_locks_core.holder_is_dead`, imported from the shared
coordination core, NOT re-implemented here — a holder is dead when its plan dir
lives in NEITHER the main checkout NOR the holder's worktree (both main-anchored,
cwd-independent). Checking both is load-bearing: an actively-executing holder's
plan dir has been MOVED into the worktree (ADR-002), so a main-only check would
wrongly declare it dead and let a concurrent acquirer steal the lock. The same
predicate prunes dead FIFO-queue entries so a crashed waiter's entry never blocks
the front indefinitely.

**Main-anchored resolution — via the single sanctioned utility (ADR-002):** every
other path resolution in the codebase is uniform cwd-relative (see
``persona-plan-marshall-agent`` / ``tools-script-executor/standards/cwd-policy.md``
and :func:`file_ops.get_base_dir`). The merge lock always resolves both its lock
file AND its FIFO queue file against the MAIN checkout regardless of the caller's
cwd, because cross-session coordination is inherently main-scoped: phase-5+
callers run with cwd pinned to their own worktree, yet they must all contend for
one shared lock and one shared queue. This script CALLS the single sanctioned
main-anchored resolver :func:`marketplace_paths.resolve_main_anchored_path`, the
ONE mechanism covering the per-repo bounded exception set (``merge.lock``,
``merge-queue.json``, ``run-configuration.json``, ``lessons-learned``,
``orchestrator``, ``plans/NO_PLAN/build-results``). (The build-slot queue is NOT
in this set — it is machine-global
under ``home_root()`` per ADR-008, not per-repo main-anchored.) See ADR-002
(``doc/adr/002-Plan-scoped_operations_move_into_a_cwd-pinned_hermetic_worktree.adoc``)
and ``tools-script-executor/standards/cwd-policy.md`` for the contract.

**Concurrency correctness (TOCTOU / check-then-act):** ``acquire`` is a two-layer
check-then-act — the FIFO enqueue/promote (read-modify-write of
``merge-queue.json``) followed by the ``O_EXCL`` create on ``merge.lock``. The
FIFO mutation runs entirely inside :func:`_locks_core.rmw_json` (serialized
``O_EXCL`` guard + atomic temp-file replace), so two sessions cannot both observe
the same queue pre-state and both decide they are the front. The lock grant stays
a check-then-act (does-the-lock-exist → create it) collapsed into a single atomic
``os.open(..., O_CREAT | O_EXCL | O_WRONLY)``: two sessions racing to create the
same path — exactly one wins (the other gets ``FileExistsError`` and re-polls).
Neither layer widens the other's window. Stale reclamation is itself a
check-then-act (decide-holder-is-dead → evict → recreate) whose eviction step must
arbitrate on the SPECIFIC observed stale file, not the bare path:
:func:`_reclaim_stale_lock` claims that specific file by ``os.rename``-ing it aside
to a per-reclaimer unique sidecar (``{lock}.reclaim.{pid}.{uuid}``) — a target only
this reclaimer names — then re-confirms the renamed-away content is exactly the
dead holder it decided to evict AND that the holder is still dead. A concurrent
reclaimer that already swapped a LIVE holder into the path before this rename is
caught by that re-confirmation: the sidecar is linked back (no-clobber) to restore the
live holder and the reclaimer loses cleanly. While the file is aside the path is
free, so the acquire leg's create, the reclaim and the eviction all run under one
short arbitration guard (:func:`_arbitration_guard`): no claimant can win the
freed path of a holder that is about to be restored as live. When the path is already gone (a
racing reclaimer claimed it a beat earlier) the rename fails with
``FileNotFoundError`` and the reclaimer falls through to lose. Only on a confirmed
dead-holder match does the reclaimer unlink the sidecar and ``O_EXCL``-recreate the
lock for itself. This eviction-of-the-observed-file arbitration closes the former
blind-``os.unlink(path)`` window, where a reclaimer could remove a live holder a
concurrent reclaimer had just installed and both acquirers would then recreate and
win — a silent double-grant of the ``k=1`` mutex. See the TOCTOU / check-then-act
mitigation menu (option (c), atomic primitive) in
``ref-code-quality/standards/code-organization.md#toctou--check-then-act-hazards``.

**Title-token surface (best-effort, OUTSIDE the atomic window).** ``acquire`` and
``release`` surface the merge-lock state in the terminal title — ⏳ (``lock-waiting``)
while a live holder blocks this caller and 🔒 (``lock-owned``) once the lock is
held — mirroring the build wrapper's build-phase pair (🕐/🔨, D6). Every
``manage-status title-token`` set/clear and every ``platform_runtime
session push-title-token`` is best-effort: it is wrapped so a failure NEVER
affects lock acquisition or release. The token is a display affordance, not a
correctness primitive. Critically, the token writes are placed OUTSIDE the
``O_EXCL`` check-then-act window — ``lock-owned`` is set only AFTER the atomic
create has already succeeded (the lock is held, so the TOCTOU window is closed),
and ``lock-waiting`` is set on the ``blocked`` admission return (it never runs
inside the FIFO mutation or between the holder-read and the re-create). This
guarantees the token surface does not widen the kernel race the lock's correctness
depends on. The release path clears the ``lock-owned`` state AND settles the
state through the SAME canonical ``session push-title-token`` seam
(``_push_title_token`` with no icon) so the NEXT render event drops the glyph;
that settle runs only after the real ``os.unlink``, so it too stays outside the
``O_EXCL`` window. All three surfaces (``_surface_lock_owned`` /
``_surface_lock_waiting`` / ``_surface_lock_cleared``) are consumers of that one
seam.

Every write this surface makes is stamped with the ``merge-lock`` owner, and its
clear is owner-scoped: a lock release retires only a token this surface set, so
it can neither clobber a concurrent build bracket's ``build-busy`` token nor be
clobbered by one. See ``platform-runtime/standards/terminal-title-architecture.md``
§ Channel Delivery Contract ruling (c) for the arbitration rule.

**[LOCK] observability (best-effort, OUTSIDE the atomic window).** Each merge-lock
lifecycle point emits a ``[LOCK]`` event through the shared
:func:`_locks_core.log_lock_event` helper into the SINGLE main-anchored global
lock-event log: ``acquired`` after a fresh ``O_EXCL`` create succeeds (carrying the
FIFO ``waiting_count``), ``reclaimed`` after a stale-reclaim re-create succeeds
(carrying the reclaimed-from holder), ``blocked`` on a non-front or lock-contended
admission (carrying the blocking holder / waiter correlation and ``waiting_count``),
and ``released`` after the real ``os.unlink`` (the ``action: released`` branch ONLY
— never the foreign/already-free noops, which changed no ownership). ``check`` is a
non-mutating read and emits nothing. The ``lock_id`` is the holder ``plan_id``.
Like the title-token surface, every emission is best-effort, placed OUTSIDE the
``O_EXCL`` check-then-act window, and unconditional (the ``[LOCK]`` timeline always
records, independent of the ``set_title_token`` opt-out) — a logging failure can
never affect lock acquisition or release.

**Two invocation channels, by registration status (mirrors D6).** The two
best-effort title-token operations live in executor-registered skills
(``manage-status`` and ``platform-runtime``) whose multi-module layouts make a
file-path import fragile; they are invoked through the executor
(``python3 .plan/execute-script.py {notation} ...``) as a subprocess, exactly as
``_build_queue_slot.py`` (D6) invokes them. The glyph vocabulary lives once in
``manage-terminal-title`` (the ``state → glyph`` map); the push ``--icon`` carries
the resolved glyph, while ``manage-status`` is passed the bare state name — the
lock branching never hard-codes a glyph.
"""

from __future__ import annotations

import errno
import json
import logging
import math
import os
import random
import subprocess
import sys
import time
import uuid
from argparse import Namespace
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from _locks_core import (
    RETENTION_NONE,
    held_guard,
    holder_has_live_worktree,
    holder_is_dead,
    holder_staleness,
    log_lock_event,
    rmw_json,
    waiter_retention,
)
from file_ops import get_executor_path
from input_validation import is_valid_plan_id
from manage_terminal_title import TITLE_TOKEN_GLYPHS
from marketplace_paths import (
    resolve_main_anchored_path,
)
from toon_parser import parse_toon
from triage_helpers import (
    ErrorCode,
    create_workflow_cli,
    make_error,
    print_toon,
    safe_main,
)

logger = logging.getLogger(__name__)

_LOCK_FILENAME = 'merge.lock'
_QUEUE_FILENAME = 'merge-queue.json'

# Rate-window co-tenancy: the top-level key the rate-window verbs own inside the
# SAME main-anchored store the FIFO admission queue uses. The two keys are
# independent — the rate-window verbs never read or write `waiting`, and the FIFO
# mutators never read or write `rate_windows`.
_RATE_WINDOWS_KEY = 'rate_windows'

# Recursion cap DEFAULT: a plan may generate at most this many recovery events
# per bot per PLAN before the next attempt returns the explicit `exhausted` verdict
# for the orchestrator to escalate, rather than looping a bot into its own rate
# limit. It is the `--attempt-cap` default, not a fixed bound — the resolved cap
# is threaded through every rate-window verb as a parameter, so a caller whose
# recovery sequence needs a different budget supplies one rather than editing
# this module.
#
# TEN, because that is the operator policy's own figure: `coderabbit.md`
# § "Operator review policy" allows the review window to be waited out and the
# trigger re-posted "up to 10 windows" before the reviewer is treated as
# unavailable. The policy is the source of the default, so the two cannot drift
# into a loop that gives up before the policy says it may, or one that outlives it.
_DEFAULT_RECOVERY_ATTEMPT_CAP = 10

# Fallback window length when the caller has no parsed ETA from the bot's
# `rate_limit_eta_patterns`. It is the operator policy's ONE window — 90 minutes
# (`coderabbit.md` § "Operator review policy") — because the policy, not the
# coarsest advertised reset, is what decides how long a refused required reviewer
# is waited for. The figure replaces an earlier one-hour fallback that was shorter
# than a policy window; the reason for the change is recorded here rather than left
# to a reader comparing two documents: a claim shorter than one policy window would
# hand the bot back a window that had not actually passed, which is the
# premature-trigger case the claim exists to prevent.
_DEFAULT_WINDOW_SECONDS = 5400.0

# Default bounds for the `poll-delay` jitter, in seconds — 5 to 20 minutes.
#
# The range is CORROBORATED, not invented: `.claude/skills/cloud-plan-lane/standards/step-7-review-cycle.md`
# § "A `Reopens? yes` refusal is RETRIED, not recorded" instructs a cloud-lane run to
# "wait the window the notice states, then add jitter — a random 5-20 minutes on top".
# Matching it keeps one jitter magnitude across both lanes.
_DEFAULT_POLL_DELAY_MIN_SECONDS = 300.0
_DEFAULT_POLL_DELAY_MAX_SECONDS = 1200.0

# Seconds between two reads of the claim under `rate-window wait` when the caller
# named no interval of its own. The observable is one local file, so the interval
# only bounds how late a foreign release or re-claim is noticed.
_DEFAULT_RATE_WINDOW_WAIT_INTERVAL_SECONDS = 15.0

# The longest a single `rate-window wait` call holds its wait, whatever the caller
# asked for. The call is issued through a host tool call whose ceiling this verb
# does not control (600 s on the reference target), so the internal deadline sits
# a margin below it and the verb — not the caller — owns that margin. A rate window
# runs to an hour, so the caller re-issues the call until the wake is reached
# (`plan-marshall/standards/waiting.md` § "The inner ceiling must margin-clear the
# outer one"). The value matches `bot_completion --wait-seconds`, so a caller of
# either bounded wait reasons about one per-call magnitude.
_RATE_WINDOW_WAIT_CEILING_SECONDS = 480.0

# The longest a single `acquire --wait-seconds` call holds its wait, whatever the
# caller asked for. Same reasoning and same magnitude as
# `_RATE_WINDOW_WAIT_CEILING_SECONDS`: the call is issued through a host tool call
# whose ceiling this verb does not control, so the internal deadline sits a margin
# below it, and a caller holding a longer admission budget re-issues the call.
_ACQUIRE_WAIT_CEILING_SECONDS = 480.0

# Seconds between two whole acquire attempts under `acquire --wait-seconds` when the
# caller named no interval of its own. Each attempt is a guarded read-modify-write
# of the shared store, so the interval bounds both how late a release is noticed
# and how often a waiting plan contends for the guard.
_DEFAULT_ACQUIRE_WAIT_INTERVAL_SECONDS = 15.0

# Title-token state names persisted via manage-status (the bare state string;
# manage-terminal-title owns the state → glyph rendering).
_STATE_LOCK_WAITING = 'lock-waiting'
_STATE_LOCK_OWNED = 'lock-owned'

# Title-token icons for the two merge-lock phases (⏳ waiting on a live holder,
# 🔒 holding the lock), fed to the push ``--icon`` only — the lock branching
# passes the bare STATE NAME to manage-status, never a glyph. The glyph
# vocabulary is the display contract OWNED by manage-terminal-title; these two
# are derived from its single ``TITLE_TOKEN_GLYPHS`` source of truth rather than
# re-literalled here (mirrors _build_queue_slot.py's build-phase pair).
_ICON_LOCK_WAITING = TITLE_TOKEN_GLYPHS[_STATE_LOCK_WAITING]
_ICON_LOCK_OWNED = TITLE_TOKEN_GLYPHS[_STATE_LOCK_OWNED]

# Owner stamped on every title-token this surface writes. Must stay in the
# ``TITLE_TOKEN_OWNERS`` vocabulary owned by
# ``manage-status/scripts/_status_core.py``. Owner-scoping is what keeps a lock
# glyph and a concurrent build bracket from clobbering each other.
_TITLE_TOKEN_OWNER = 'merge-lock'

_TITLE_TOKEN_NOTATION = 'plan-marshall:manage-status:manage-status'
_PUSH_TOKEN_NOTATION = 'plan-marshall:platform-runtime:platform_runtime'


# ---------------------------------------------------------------------------
# Main-anchored resolution (the single deliberate exception, ADR-002)
# ---------------------------------------------------------------------------


def _resolve_main_lock_path() -> Path:
    """Resolve the merge-lock path against the MAIN checkout, cwd-independent.

    Delegates to the shared main-anchored resolver
    :func:`marketplace_paths.resolve_main_anchored_path` — the single sanctioned
    mechanism (ADR-002) that resolves to the main checkout regardless of cwd
    (test override first, then git-common-dir). The lock lives at
    ``<main>/.plan/local/merge.lock``. merge_lock is ONE of the bounded-exception
    consumers of that utility, not the sole owner of the resolution.
    """
    return resolve_main_anchored_path(_LOCK_FILENAME)


def _resolve_merge_queue_path() -> Path:
    """Resolve the FIFO merge-queue path against the MAIN checkout, cwd-independent.

    Delegates to the same single sanctioned main-anchored resolver
    :func:`marketplace_paths.resolve_main_anchored_path` (ADR-002). The queue lives
    at ``<main>/.plan/local/merge-queue.json`` — the FIFO active+waiting fairness
    state in FRONT of the ``O_EXCL`` ``merge.lock``. ``merge-queue.json`` is one of
    the per-repo bounded-exception files routed through that utility. (Unlike the
    merge queue, ``build_queue.py`` resolves ``build-queue.json`` under the
    machine-global ``home_root()`` tier, NOT this main-anchored utility — see
    ADR-008.)
    """
    return resolve_main_anchored_path(_QUEUE_FILENAME)


# ---------------------------------------------------------------------------
# FIFO merge-queue state helpers (rmw_json-managed, mirrors build_queue.py)
# ---------------------------------------------------------------------------


def _queue_waiting(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Return ``state['waiting']`` as a list of FIFO entry dicts, junk → empty.

    A corrupt or absent ``waiting`` value (missing, non-list, or holding entries
    without a string ``plan_id``) degrades to an empty list so a malformed
    ``merge-queue.json`` is rebuilt from scratch rather than crashing the mutator.
    Each retained entry must carry a string ``plan_id`` (the FIFO identity); the
    list order is the arrival order and the sole FIFO-front key (see
    :func:`_fifo_front`).  The admit-``ts`` is retained as an informational
    enqueue timestamp only; a non-numeric ``ts`` value (e.g., a string from a
    manually edited state file) is coerced to ``0.0`` so the field stays a float
    rather than tripping later numeric consumers.
    """
    raw = state.get('waiting')
    if not isinstance(raw, list):
        return []
    waiting: list[dict[str, Any]] = []
    for e in raw:
        if not isinstance(e, dict):
            continue
        plan_id = e.get('plan_id')
        if not isinstance(plan_id, str):
            continue
        ts = e.get('ts', 0.0)
        if not isinstance(ts, (int, float)):
            ts = 0.0
        waiting.append({'plan_id': plan_id, 'ts': float(ts)})
    return waiting


def _prune_dead_waiting(waiting: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop FIFO entries whose holder plan is dead AND has no live worktree.

    A waiter is dead-by-plan-dir when its plan dir lives in NEITHER the main
    checkout NOR its worktree (the shared :func:`_locks_core.holder_is_dead`
    predicate). Pruning such waiters before selecting the FIFO front frees the
    queue from a crashed session that would otherwise wedge the front indefinitely
    — its entry is never released (the crash skipped the release), so without this
    prune it would block every live waiter behind it forever.

    RETAINED is everything the shared :func:`_locks_core.waiter_retention`
    predicate does not answer ``none`` for — the plan-dir liveness above, the
    worktree marker that may be a mid-recovery holder, and a consult that could not
    be answered at all. Naming the retention through the SAME predicate
    ``queue-list`` publishes as its ``retention`` field is what keeps the retainer
    and the reporter from disagreeing about whether an entry is alive.
    """
    return [e for e in waiting if waiter_retention(e.get('plan_id', '')) != RETENTION_NONE]


def _fifo_front(waiting: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Return the FIFO-front entry (first by serialized arrival order), or None when empty.

    The ``waiting`` list order IS the arrival order: every enqueue/dequeue mutation
    runs inside the serialized :func:`_locks_core.rmw_json` critical section, so the
    list records plans in the exact order their enqueues were serialized. The front
    (the first list entry) is therefore the longest-waiting plan and the only
    admission-eligible one. List position — NOT the informational admit-``ts`` field
    — is the single ordering key: ``ts`` is sampled per call from the wall clock and
    under concurrent enqueue can disagree with serialization order (a ``ts`` sampled
    before the rmw section does not reflect when the append actually landed), so
    selecting the front by ``min(ts)`` could pick a different entry than the file's
    first and split the queue's notion of "front" — the no-double-grant drain race.
    Using list position keeps one source of truth for arrival order.
    """
    if not waiting:
        return None
    return waiting[0]


def _enqueue_fifo(plan_id: str, ts: float) -> dict[str, Any]:
    """Idempotently FIFO-enqueue ``plan_id`` and report whether it is the front.

    Runs a single serialized read-modify-write of ``merge-queue.json`` via
    :func:`_locks_core.rmw_json`: prune dead waiters, then — if ``plan_id`` already
    has a ``waiting`` entry — REUSE it (KEEPING its FIFO position; never re-append
    to the back, mirroring ``build_queue.run_acquire``'s idempotent re-poll
    fast-path). Only a plan with no existing entry is appended to ``waiting`` with
    a fresh admit-``ts``. Returns a small outcome dict carrying ``is_front`` (True
    when this plan is the FIFO front and therefore admission-eligible),
    ``front_plan_id`` (the entry that IS the front, so a blocked reply can name what
    holds the waiter) and ``waiting_count`` (the post-mutation queue depth) for the
    caller's ``[LOCK]`` correlation. The FIFO mutation is entirely inside
    ``rmw_json`` so two sessions cannot both observe the same queue pre-state and
    both decide they are front.

    **Sibling-key preservation.** The mutator MERGES its ``waiting`` result into
    the state it was handed (``{**state, 'waiting': waiting}``) rather than
    returning a freshly-constructed ``{'waiting': ...}``. The store is shared: the
    rate-window claim co-tenants a ``rate_windows`` top-level key in the same file,
    and a wholesale replace here would silently erase it on the very next merge
    acquire. The FIFO layer owns ``waiting`` and nothing else.
    """
    queue_path = _resolve_merge_queue_path()
    outcome: dict[str, Any] = {}

    def _mutate(state: dict[str, Any]) -> dict[str, Any]:
        waiting = _prune_dead_waiting(_queue_waiting(state))
        # Idempotent re-poll: an already-queued plan KEEPS its FIFO position.
        if not any(e['plan_id'] == plan_id for e in waiting):
            waiting.append({'plan_id': plan_id, 'ts': ts})
        front = _fifo_front(waiting)
        outcome['is_front'] = front is not None and front['plan_id'] == plan_id
        # The entry a NON-front waiter is queued behind, read from the same
        # post-mutation queue: only the front may attempt the lock, so it is the one
        # entry that decides when this plan can advance.
        outcome['front_plan_id'] = front['plan_id'] if front is not None else None
        outcome['waiting_count'] = len(waiting)
        return {**state, 'waiting': waiting}

    rmw_json(queue_path, _mutate)
    return outcome


def _dequeue_fifo(plan_id: str) -> int:
    """Remove ``plan_id`` from the FIFO queue, returning the post-removal depth.

    Runs a single serialized read-modify-write of ``merge-queue.json`` via
    :func:`_locks_core.rmw_json`: prune dead waiters and drop this plan's entry so
    the next FIFO entry (the next-oldest admit-``ts``) becomes the front and is
    admitted on its next re-poll. Idempotent — removing a plan_id not in the queue
    is a benign no-op (a crashed-and-retried release does not error). Returns the
    post-removal ``waiting`` depth for ``[LOCK]`` correlation.

    **Sibling-key preservation.** Like :func:`_enqueue_fifo`, the mutator MERGES
    into the state it was handed rather than replacing it, so the co-tenant
    ``rate_windows`` key survives a merge release.
    """
    waiting_count, _removed = _dequeue_fifo_reporting(plan_id)
    return waiting_count


def _dequeue_fifo_reporting(plan_id: str) -> tuple[int, bool]:
    """:func:`_dequeue_fifo` that also reports whether an entry was removed.

    Returns ``(waiting_count, removed)``: the post-removal ``waiting`` depth and
    ``True`` when the guarded read-modify-write found and dropped an entry for
    ``plan_id``. ``removed`` is decided inside the same :func:`_locks_core.rmw_json`
    critical section as the removal, so it describes exactly the state the
    mutation acted on. An entry the dead-waiter prune dropped in the same pass
    counts as not removed — it was not this plan's live slot.
    """
    queue_path = _resolve_merge_queue_path()
    waiting_count = 0
    removed = False

    def _mutate(state: dict[str, Any]) -> dict[str, Any]:
        nonlocal waiting_count, removed
        pruned = _prune_dead_waiting(_queue_waiting(state))
        waiting = [e for e in pruned if e['plan_id'] != plan_id]
        removed = len(waiting) != len(pruned)
        waiting_count = len(waiting)
        return {**state, 'waiting': waiting}

    rmw_json(queue_path, _mutate)
    return waiting_count, removed


# ---------------------------------------------------------------------------
# Rate-window claim state (co-tenant of the merge-queue store, NOT the mutex)
# ---------------------------------------------------------------------------


def _read_store() -> dict[str, Any]:
    """Read the merge-queue store non-mutatingly, junk → empty mapping.

    The ``rate-window check`` verb is a pure read, so it MUST NOT go through
    :func:`_locks_core.rmw_json` — that helper always commits a state back and
    would turn a read into a write. A missing or corrupt file reads as ``{}``,
    mirroring the same tolerance ``rmw_json`` applies on its read leg.
    """
    try:
        raw = _resolve_merge_queue_path().read_text(encoding='utf-8')
    except OSError:
        return {}
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _attempts_ledger(raw: Any) -> dict[str, int]:
    """Normalize a stored per-plan attempt ledger to ``{plan_id: attempts}``.

    Anything unreadable — a non-mapping, a non-string key, a non-integer or
    negative count — degrades to "no entry" rather than raising, the same
    hand-edited-store tolerance every other field in :func:`_rate_windows` gets.
    """
    if not isinstance(raw, dict):
        return {}
    ledger: dict[str, int] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not key:
            continue
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            continue
        ledger[key] = value
    return ledger


def _rate_windows(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return ``state['rate_windows']`` as a ``bot_kind → record`` map, junk → empty.

    Degraded-state tolerance mirroring :func:`_queue_waiting`'s handling of
    ``waiting``: a missing, non-dict, or malformed ``rate_windows`` value degrades
    to an empty mapping and is rebuilt from scratch, so a hand-edited store can
    never crash the merge path that shares this file. Each retained record is
    normalized to the six fields the claim contract defines:

      * ``holder`` — the claiming ``plan_id``, or ``''`` once released (a released
        record is RETAINED so its attempt counters survive; see
        :func:`_release_rate_window`).
      * ``plan_id`` — the plan the attempt counters belong to. It SURVIVES a
        release, which is what lets the cap outlive the ownership change: the
        recovery releases the window between attempts, and the next claim must find
        the count the released record was holding.
      * ``pr_number`` — the PR that most recently claimed this bot's window, or None.
      * ``expires_at`` — epoch seconds at which the bot's rate window elapses.
      * ``attempts_by_plan`` — the AUTHORITATIVE per-plan attempt ledger,
        ``{plan_id: attempts}``. The cap is per ``(bot_kind, plan_id)`` while this
        store is keyed by ``bot_kind`` ALONE, so a single stored counter is lost the
        moment a second plan claims the same bot's window — after which the first
        plan's next claim starts from zero and walks straight past a cap it had
        already spent. The ledger is what makes a prior plan's count SURVIVE the
        ownership change.
      * ``attempts`` — the ledger entry for this record's own ``plan_id``, kept as a
        top-level field because ``claim`` / ``check`` / ``release`` all publish it.

    **The cap is keyed on the PLAN, not the PR.** A close-and-reopen cycle produces
    a new PR number inside ONE plan, so a per-PR cap restarted at one on every
    replacement PR and the recovery could recurse indefinitely by re-opening.
    Keying on the plan is what makes the cap bound the whole recovery of a plan.

    **Migration.** Two earlier shapes are read rather than dropped. A record
    written before THIS ledger existed carries ``attempts_by_pr``: the count for the
    record's own ``pr_number`` belongs to the plan that claimed it, so it is seeded
    into the ledger under that plan rather than discarded. A record written before
    ``plan_id`` existed carries only ``holder``, which names the same plan while a
    claim is held; a record with no readable plan identity has no plan to attribute
    its count to and keeps the raw ``attempts`` unattributed (no plan is charged).
    Discarding either would hand an already-exhausted plan a fresh budget on the
    first read after an upgrade.
    """
    raw = state.get(_RATE_WINDOWS_KEY)
    if not isinstance(raw, dict):
        return {}
    windows: dict[str, dict[str, Any]] = {}
    for bot_kind, entry in raw.items():
        if not isinstance(bot_kind, str) or not isinstance(entry, dict):
            continue
        holder = entry.get('holder', '')
        if not isinstance(holder, str):
            continue
        expires_at = entry.get('expires_at', 0.0)
        if not isinstance(expires_at, (int, float)) or isinstance(expires_at, bool):
            expires_at = 0.0
        attempts = entry.get('attempts', 0)
        if not isinstance(attempts, int) or isinstance(attempts, bool):
            attempts = 0
        pr_number = entry.get('pr_number')
        if not isinstance(pr_number, int) or isinstance(pr_number, bool):
            pr_number = None
        plan_id = entry.get('plan_id')
        if not isinstance(plan_id, str) or not plan_id:
            plan_id = holder or None
        legacy_ledger = _attempts_ledger(entry.get('attempts_by_pr'))
        stored_ledger = entry.get('attempts_by_plan')
        if isinstance(stored_ledger, dict):
            attempts_by_plan = _attempts_ledger(stored_ledger)
        else:
            # Pre-ledger record: its own count belongs to its own plan. The
            # legacy per-PR entry for that PR is preferred when present, because it
            # is the count that PR actually spent.
            attempts_by_plan = {}
            if plan_id is not None and pr_number is not None and str(pr_number) in legacy_ledger:
                spent = legacy_ledger[str(pr_number)]
            else:
                spent = attempts
            if plan_id is not None and spent > 0:
                attempts_by_plan[plan_id] = spent
        windows[bot_kind] = {
            'holder': holder,
            'plan_id': plan_id,
            'pr_number': pr_number,
            'expires_at': float(expires_at),
            # The ledger is authoritative; `attempts` is its entry for the record's
            # own plan. A count no plan can be named for keeps its raw stored value.
            'attempts': attempts if plan_id is None else attempts_by_plan.get(plan_id, 0),
            'attempts_by_plan': attempts_by_plan,
        }
    return windows


def _attempts_for_plan(record: dict[str, Any] | None, plan_id: str) -> int:
    """Return the attempts already spent by ``plan_id``, read from the ledger.

    The store is keyed by ``bot_kind`` ALONE, so the record a caller reads may
    belong to a different plan — and the cap is per ``(bot_kind, plan_id)``. The
    spent count is therefore read from the record's ``attempts_by_plan`` ledger,
    never from its top-level ``attempts``, which names only whichever plan most
    recently claimed the window. A plan with no ledger entry has spent nothing; a
    plan that spent its cap keeps that count even after a DIFFERENT plan takes the
    window over, which is the whole reason the ledger exists. A plan that
    close-and-reopened keeps ITS count too, because the PR number is not part of the
    key — that is what makes the cap hold across replacement PRs.

    This is the single arithmetic both ``claim`` and ``check`` read. Keeping it in
    one place is the point: when the two computed the budget differently, a
    read-before-act caller skipped a recovery that was still allowed.
    """
    if record is None:
        return 0
    ledger: dict[str, int] = record['attempts_by_plan']
    return ledger.get(plan_id, 0)


def _claim_rate_window(
    plan_id: str,
    bot_kind: str,
    pr_number: int,
    window_seconds: float,
    now: float,
    attempt_cap: int,
) -> dict[str, Any]:
    """Claim ``bot_kind``'s rate window for ``plan_id``, enforcing the recursion cap.

    A single serialized read-modify-write of the SHARED merge-queue store via
    :func:`_locks_core.rmw_json`, touching ONLY the ``rate_windows`` key — never
    ``merge.lock`` and never the ``waiting`` FIFO list, so a multi-minute bot
    cooldown can never stall a concurrent plan's merge.

    Returns an outcome dict whose ``verdict`` is one of:

      * ``claimed`` / ``renewed`` / ``reclaimed`` — the claim succeeded (a fresh
        claim, a self-holder renewal, or a takeover from a holder whose window
        elapsed or whose plan is dead). ``expires_at`` and ``attempts`` are the
        committed values.
      * ``blocked`` — a DIFFERENT, live plan holds an unexpired window. No mutation.
      * ``exhausted`` — the recursion cap (``attempt_cap`` recovery events per bot
        per PLAN) is already spent. No mutation; the caller escalates.

    ``attempt_cap`` is the caller-resolved budget, passed in rather than read from
    module state, and the ``next_attempts > attempt_cap`` comparison lives INSIDE
    the :func:`_locks_core.rmw_json` mutator below — deciding exhaustion outside
    the critical section and handing in a verdict would reintroduce the TOCTOU
    window the serialized read-modify-write exists to close.

    The attempt counter is scoped to ``(bot_kind, plan_id)`` — deliberately not to the
    PR, so a close-and-reopen cycle inside one plan cannot restart it — and it
    survives both a release and a takeover, by two distinct mechanisms. A RELEASE
    retains the record and its ``plan_id`` (resetting on release would make the cap
    vacuous, since the recovery sequence releases the window between attempts). A
    TAKEOVER — by another plan, or by another PR — carries the whole
    ``attempts_by_plan`` ledger forward, so the displaced plan's spent count is still
    there when it claims again.
    """
    queue_path = _resolve_merge_queue_path()
    outcome: dict[str, Any] = {}

    def _mutate(state: dict[str, Any]) -> dict[str, Any]:
        windows = _rate_windows(state)
        record = windows.get(bot_kind)

        # A different, live plan holding an unexpired window blocks this claim.
        if (
            record is not None
            and record['holder'] not in ('', plan_id)
            and record['expires_at'] > now
            and not holder_is_dead(record['holder'])
        ):
            outcome.update(
                verdict='blocked',
                holder=record['holder'],
                pr_number=record['pr_number'],
                expires_at=record['expires_at'],
                attempts=record['attempts'],
            )
            return state

        reclaimed_from = record['holder'] if record is not None and record['holder'] not in ('', plan_id) else None
        # The cap is per PLAN (and bot): a record for a DIFFERENT plan starts fresh,
        # and a record for a DIFFERENT PR of the SAME plan does not.
        attempts_before = _attempts_for_plan(record, plan_id)
        next_attempts = attempts_before + 1
        if next_attempts > attempt_cap:
            outcome.update(
                verdict='exhausted',
                holder=plan_id,
                pr_number=pr_number,
                expires_at=record['expires_at'] if record is not None else 0.0,
                attempts=attempts_before,
            )
            return state

        expires_at = now + window_seconds
        # Carry the WHOLE per-plan ledger forward. A takeover by another plan
        # replaces `holder` / `plan_id` / `pr_number` / `attempts`, and if it
        # replaced the counts too the displaced plan's next claim would restart at
        # zero past a cap it had spent.
        attempts_by_plan = dict(record['attempts_by_plan']) if record is not None else {}
        attempts_by_plan[plan_id] = next_attempts
        windows[bot_kind] = {
            'holder': plan_id,
            'plan_id': plan_id,
            'pr_number': pr_number,
            'expires_at': expires_at,
            'attempts': next_attempts,
            'attempts_by_plan': attempts_by_plan,
        }
        if reclaimed_from is not None:
            verdict = 'reclaimed'
        elif attempts_before > 0:
            verdict = 'renewed'
        else:
            verdict = 'claimed'
        outcome.update(
            verdict=verdict,
            holder=plan_id,
            pr_number=pr_number,
            expires_at=expires_at,
            attempts=next_attempts,
            reclaimed_from=reclaimed_from,
        )
        return {**state, _RATE_WINDOWS_KEY: windows}

    rmw_json(queue_path, _mutate)
    return outcome


def _release_rate_window(plan_id: str, bot_kind: str) -> dict[str, Any]:
    """Release ``plan_id``'s claim on ``bot_kind``'s rate window (idempotent).

    Clears the holder and the expiry but RETAINS the record — its ``plan_id``, its
    ``attempts`` field and the ``attempts_by_plan`` ledger behind it — so the counters
    survive: the recursion cap counts recovery events per bot per plan across the
    whole recovery sequence, which releases the window between attempts. Keeping
    ``plan_id`` is what makes the count findable after the release: a released record
    otherwise names no plan, and the next claim would seed nothing. Releasing a window
    held by another plan, or one that was never claimed, is a benign no-op. Touches
    only the ``rate_windows`` key.

    Returns an outcome dict carrying ``action`` (``released`` / ``noop``), the
    observed ``holder``, and the retained ``attempts``.
    """
    queue_path = _resolve_merge_queue_path()
    outcome: dict[str, Any] = {}

    def _mutate(state: dict[str, Any]) -> dict[str, Any]:
        windows = _rate_windows(state)
        record = windows.get(bot_kind)
        if record is None or record['holder'] != plan_id:
            outcome.update(
                action='noop',
                holder=(record['holder'] or None) if record is not None else None,
                attempts=record['attempts'] if record is not None else 0,
            )
            return state
        windows[bot_kind] = {
            'holder': '',
            'plan_id': record['plan_id'],
            'pr_number': record['pr_number'],
            'expires_at': 0.0,
            'attempts': record['attempts'],
            'attempts_by_plan': record['attempts_by_plan'],
        }
        outcome.update(action='released', holder=plan_id, attempts=record['attempts'])
        return {**state, _RATE_WINDOWS_KEY: windows}

    rmw_json(queue_path, _mutate)
    return outcome


# ---------------------------------------------------------------------------
# Lock-file holder read + atomic create
# ---------------------------------------------------------------------------


def _read_holder(lock_path: Path) -> str:
    """Read the recorded holder from the lock file (best effort, '' on error).

    The best-effort projection of :func:`read_lock_holder`: callers that act on
    "who holds it" without having to prove an identity keep their long-standing ''
    shape, while the one reader below owns how the file is read.
    """
    return read_lock_holder(lock_path).get('holder') or ''


#: The closed vocabulary :func:`read_lock_holder` publishes as ``state``.
#:
#: - ``held`` — the lock file exists and names a holder.
#: - ``absent`` — no lock file at that path.
#: - ``unreadable`` — the path could not be read as a holder: a read fault
#:   (permission, a directory in its place, an unreadable parent, an I/O error),
#:   bytes that are not UTF-8, or a file naming no holder. Existence is deliberately
#:   not required for this answer — a parent nobody can traverse is not proof of
#:   absence.
#:   ⛔ NOT a synonym for ``absent``: a consumer that must PROVE it holds the lock
#:   cannot read "a file nobody can read" as "no lock at all".
HOLDER_HELD = 'held'
HOLDER_ABSENT = 'absent'
HOLDER_UNREADABLE = 'unreadable'
HOLDER_STATES = frozenset({HOLDER_HELD, HOLDER_ABSENT, HOLDER_UNREADABLE})


def read_lock_holder(lock_path: Path | None = None) -> dict[str, Any]:
    """Read the merge-lock holder without mutating anything — three-valued.

    The read-only holder query an authority-bearing consumer asks: is a lock there,
    WHO holds it, or can it not be read at all. It never creates, reclaims or
    removes anything, and it never touches the FIFO queue.

    ``absent`` and ``unreadable`` are separate answers on purpose. A caller that
    must prove it holds the mutex cannot treat "no lock file" and "a lock file
    nobody can read" as the same state, so the distinction is made HERE, at the one
    place the file is read, rather than by each consumer re-deriving the file's
    shape. A file that exists but names no holder (empty, or whitespace only) is
    ``unreadable`` for the same reason: it proves nothing about who holds it.

    The read itself is the existence test: a missing file raises
    ``FileNotFoundError`` and is ``absent``, while a read fault — a directory in the
    lock's place, a permission fault, an unreadable parent, a byte sequence that is
    not UTF-8 — is ``unreadable``. That ordering is what makes the three states total
    rather than guessed.

    Args:
        lock_path: The lock file to read. Resolved against the MAIN checkout when
            omitted (the shared main-anchored resolver, cwd-independent).

    Returns:
        ``{'state': 'held'|'absent'|'unreadable', 'holder': str|None,
        'lock_path': str}``, plus ``error`` naming the fault on the
        ``unreadable`` branch.
    """
    path = lock_path if lock_path is not None else _resolve_main_lock_path()
    verdict: dict[str, Any] = {'state': HOLDER_ABSENT, 'holder': None, 'lock_path': str(path)}
    try:
        holder = path.read_text(encoding='utf-8').strip()
    except FileNotFoundError:
        return verdict
    except (OSError, UnicodeError) as exc:
        # UnicodeError is a ValueError, not an OSError: a lock file whose bytes are
        # not UTF-8 is a holder nobody can read, and it must not escape as a crash
        # from a query whose contract is three total answers.
        return {**verdict, 'state': HOLDER_UNREADABLE, 'error': f'lock file unreadable: {exc}'}
    if not holder:
        return {**verdict, 'state': HOLDER_UNREADABLE, 'error': 'lock file names no holder'}
    return {**verdict, 'state': HOLDER_HELD, 'holder': holder}


def _try_atomic_create(lock_path: Path, holder: str) -> bool:
    """Attempt the atomic ``O_EXCL`` create. Return True on success.

    Collapses the check-then-act into one syscall: ``O_CREAT | O_EXCL`` fails
    with ``EEXIST`` when the file already exists, so exactly one racing creator
    wins. Returns False on ``EEXIST`` (someone else holds it); re-raises any
    other OSError.
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except OSError as exc:
        if exc.errno == errno.EEXIST:
            return False
        raise
    try:
        os.write(fd, (holder + '\n').encode('utf-8'))
    finally:
        os.close(fd)
    return True


@contextmanager
def _arbitration_guard(lock_path: Path) -> Iterator[None]:
    """Serialize every operation that creates the lock or moves it aside.

    The sidecar arbitration renames the lock file away while it re-confirms the
    holder, and for that moment the path is free. A claimant's ``O_EXCL`` create
    landing in that moment would win a lock whose previous holder turns out to be
    live — two holders at once, which no restore strategy can undo afterwards. The
    acquire leg's create, the stale reclaim and the stale eviction therefore all
    run under this one short guard, so the path is never observably free while a
    possibly-live lock is aside. The critical section is a handful of local
    filesystem calls, well inside ``held_guard``'s stale threshold.

    Raises:
        TimeoutError: when the guard cannot be acquired within its budget; every
            caller treats that as losing this attempt.
    """
    with held_guard(lock_path.with_name(f'{lock_path.name}.arbitration.lock')):
        yield


def _create_lock(lock_path: Path, holder: str) -> bool:
    """The acquire leg's ``O_EXCL`` create, serialized against sidecar arbitration.

    Returns False both when the lock is held and when the arbitration guard could
    not be acquired — either way this attempt did not win the lock.
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with _arbitration_guard(lock_path):
            return _try_atomic_create(lock_path, holder)
    except TimeoutError:
        return False


def _reclaim_stale_lock(lock_path: Path, observed_holder: str, new_holder: str) -> bool:
    """:func:`_reclaim_stale_lock_guarded` under the arbitration guard; False on guard timeout."""
    try:
        with _arbitration_guard(lock_path):
            return _reclaim_stale_lock_guarded(lock_path, observed_holder, new_holder)
    except TimeoutError:
        return False


def _evict_stale_lock(lock_path: Path, observed_holder: str) -> bool:
    """:func:`_evict_stale_lock_guarded` under the arbitration guard; False on guard timeout."""
    try:
        with _arbitration_guard(lock_path):
            return _evict_stale_lock_guarded(lock_path, observed_holder)
    except TimeoutError:
        return False


def _reclaim_stale_lock_guarded(lock_path: Path, observed_holder: str, new_holder: str) -> bool:
    """Atomically reclaim a stale lock by evicting the SPECIFIC observed file.

    Runs with :func:`_arbitration_guard` held (see :func:`_reclaim_stale_lock`).

    The reclaim eviction must arbitrate on the exact stale file the caller
    decided to evict, never the bare path — otherwise a concurrent reclaimer that
    installs a LIVE holder at the path between the liveness decision and the
    eviction would be silently evicted, and both acquirers would recreate and win
    (a double-grant of the ``k=1`` mutex). This helper closes that window:

    1. ``os.rename`` the lock file aside to a per-reclaimer unique sidecar
       (``{lock_path}.reclaim.{pid}.{uuid}``) — a target only this reclaimer
       names. The rename atomically claims the specific file currently at the
       path. ``FileNotFoundError`` / ``OSError`` (a racing reclaimer swapped or
       removed it first) → return False to lose.
    2. Read the renamed-away content and confirm it is exactly ``observed_holder``
       AND that the holder is still dead. If the file at the path had changed to a
       live (or different) holder before our rename, :func:`_restore_sidecar` the sidecar
       back to restore it intact and return False (lose cleanly).
    3. On a confirmed dead-holder match, unlink the sidecar and ``O_EXCL``-recreate
       the lock for ``new_holder``. The recreate uses ``O_EXCL`` so that even after
       the path was freed, a third reclaimer racing the now-empty path is still
       arbitrated by the kernel — exactly one ``O_EXCL`` create wins. Return its
       result (False on ``EEXIST`` → lose).

    Returns True only when this reclaimer atomically evicted the observed dead
    holder AND recreated the lock for ``new_holder``; False on every loss path.
    Restoring the sidecar (step 2) is best-effort-correct: a failure to restore
    leaves the sidecar on disk but never grants this reclaimer the lock.
    """
    sidecar = lock_path.with_name(f'{lock_path.name}.reclaim.{os.getpid()}.{uuid.uuid4().hex}')
    try:
        os.rename(str(lock_path), str(sidecar))
    except FileNotFoundError:
        # The path was already swapped or removed by a racing reclaimer — this
        # reclaimer did not claim the observed file. Lose cleanly.
        return False

    # The observed file is now ours (at the sidecar). Confirm it is exactly the
    # dead holder we decided to evict, and that the holder is still dead.
    renamed_holder = _read_holder(sidecar)
    if renamed_holder != observed_holder or not holder_is_dead(renamed_holder):
        # The file at the path had changed to a different / now-live holder before
        # our rename claimed it. Restore it intact so the live holder keeps its
        # lock, then lose cleanly.
        _restore_sidecar(sidecar, lock_path)
        return False

    # Confirmed dead-holder match — drop the sidecar and recreate the lock for us.
    try:
        os.unlink(str(sidecar))
    except OSError:
        pass
    return _try_atomic_create(lock_path, new_holder)


def _restore_sidecar(sidecar: Path, lock_path: Path) -> None:
    """Put a renamed-aside lock back at ``lock_path`` WITHOUT clobbering a new one.

    Called with :func:`_arbitration_guard` held, so no cooperating claimant can
    have created ``lock_path`` since the rename-aside: the path is expected to be
    free and the restore to succeed. The restore is still ``os.link`` + unlink
    rather than ``os.replace``, because ``os.replace`` succeeds when the target
    exists and would silently overwrite a lock created by a writer that bypassed
    the guard; ``os.link`` fails with ``FileExistsError`` in exactly that case,
    so that lock survives and the now-superseded sidecar is dropped.

    Any OTHER link failure (a filesystem that rejects hard links) leaves the path
    still free, so dropping the sidecar would strip a possibly-live holder of its
    lock. That case falls back to ``os.replace`` — safe here, where the guard
    keeps the path free — and if even that fails the sidecar is LEFT on disk
    rather than discarded: a stranded sidecar is recoverable, a deleted live lock
    is not. A failed restore never grants the caller the lock.
    """
    try:
        os.link(str(sidecar), str(lock_path))
    except FileExistsError:
        pass
    except OSError:
        try:
            os.replace(str(sidecar), str(lock_path))
        except OSError:
            pass
        return
    try:
        os.unlink(str(sidecar))
    except OSError:
        pass


def _evict_stale_lock_guarded(lock_path: Path, observed_holder: str) -> bool:
    """Atomically EVICT (remove) a provably-stale lock via observed-file arbitration.

    Runs with :func:`_arbitration_guard` held (see :func:`_evict_stale_lock`).

    The conditional ``release --require-stale`` recovery path is a check-then-act on
    a cooperative cross-process lock: the ``holder_staleness`` verdict could go live
    between the decision and the removal (the same TOCTOU / check-then-act window the
    auto-reclaim path faces). This helper closes that window with the SAME
    per-reclaimer sidecar arbitration :func:`_reclaim_stale_lock` uses — it differs
    ONLY in the terminal step: it REMOVES the lock (recovery release) instead of
    recreating it for a new holder, so a blind ``os.unlink(path)`` never force-releases
    a holder that another session made live in the window:

    1. ``os.rename`` the lock file aside to a per-reclaimer unique sidecar
       (``{lock_path}.reclaim.{pid}.{uuid}``) — a target only this caller names —
       atomically claiming the specific file currently at the path.
       ``FileNotFoundError`` (a racing reclaimer swapped/removed it first) → False.
    2. Re-confirm the renamed-away content is exactly ``observed_holder`` AND that the
       holder is STILL provably stale (``holder_staleness(...) == 'stale'``). If the
       file had changed to a live / different / no-longer-provably-dead holder before
       our rename claimed it, :func:`_restore_sidecar` the sidecar back to restore it intact and
       return False (lose cleanly, the live holder keeps its lock).
    3. On a confirmed stale-holder match, unlink the sidecar — the lock is now
       removed. Return True.

    Returns True only when this caller atomically claimed the observed stale holder
    and removed its lock; False on every loss path. Restoring the sidecar (step 2) is
    best-effort-correct: a failure to restore never grants a spurious removal.
    """
    sidecar = lock_path.with_name(f'{lock_path.name}.reclaim.{os.getpid()}.{uuid.uuid4().hex}')
    try:
        os.rename(str(lock_path), str(sidecar))
    except FileNotFoundError:
        # The path was already swapped or removed by a racing reclaimer — this
        # caller did not claim the observed file. Lose cleanly.
        return False

    # The observed file is now ours (at the sidecar). Confirm it is exactly the
    # holder we judged stale, and that the verdict still holds (fail-closed on any
    # drift to fresh/unknown).
    renamed_holder = _read_holder(sidecar)
    if renamed_holder != observed_holder or holder_staleness(renamed_holder) != 'stale':
        # The file at the path had changed to a different / now-live / unresolvable
        # holder before our rename claimed it. Restore it intact so the holder keeps
        # its lock, then lose cleanly.
        _restore_sidecar(sidecar, lock_path)
        return False

    # Confirmed stale-holder match — drop the sidecar; the lock is now removed.
    try:
        os.unlink(str(sidecar))
    except OSError:
        pass
    return True


# ---------------------------------------------------------------------------
# Best-effort title-token surface (executor channel, mirrors D6)
# ---------------------------------------------------------------------------


def _run_executor(notation: str, *cli_args: str) -> dict[str, Any]:
    """Invoke ``{notation}`` through the executor and parse its TOON stdout.

    Returns the parsed TOON dict on a clean (exit 0) run. On a non-zero exit or
    unparseable output, returns ``{'status': 'error', ...}`` so the caller can
    branch on ``status`` without catching exceptions for the common failure path.
    Never raises for a subprocess failure — the token call sites are all
    best-effort and swallow any error themselves. Mirrors
    ``_build_queue_slot._run_executor`` (D6).
    """
    cmd = [sys.executable, str(get_executor_path()), notation, *cli_args]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except OSError as exc:
        return {'status': 'error', 'error': f'executor invocation failed: {exc}'}
    if proc.returncode != 0:
        return {
            'status': 'error',
            'error': f'{notation} exited {proc.returncode}',
            'stderr': proc.stderr.strip(),
        }
    try:
        parsed = parse_toon(proc.stdout)
    except Exception as exc:  # any parse failure degrades to error
        return {'status': 'error', 'error': f'unparseable TOON from {notation}: {exc}'}
    return parsed if isinstance(parsed, dict) else {'status': 'error', 'error': 'non-dict TOON'}


def _set_title_token(plan_id: str, state: str) -> None:
    """Best-effort ``manage-status title-token set --state {state} --owner merge-lock``.

    Wrapped so any failure (script error, parse error, missing plan) is swallowed
    at DEBUG — the title token is a display affordance and MUST NOT influence the
    lock acquire/release outcome. The bare STATE NAME is passed; the lock
    branching never hard-codes a glyph.

    The write is stamped with the ``merge-lock`` owner, which is what makes the
    paired clear below owner-scoped: only this surface can retire its own lock
    glyph.
    """
    try:
        _run_executor(
            _TITLE_TOKEN_NOTATION,
            'title-token',
            'set',
            '--plan-id',
            plan_id,
            '--state',
            state,
            '--owner',
            _TITLE_TOKEN_OWNER,
        )
    except Exception as exc:  # token writes are best-effort
        logger.debug('title-token set(%s) for %s failed: %s', state, plan_id, exc)


def _clear_title_token(plan_id: str) -> None:
    """Best-effort owner-scoped ``title-token clear`` (every release path).

    Scoped to the ``merge-lock`` owner, so a lock release cannot clobber a live
    ``build-busy`` token a concurrent build bracket owns — that clear is a
    reported no-op on the manage-status side, and the build bracket retires its
    own token on its own ``PostToolUse:Bash`` event (Claude target; see
    ``platform-runtime/standards/terminal-title-architecture.md`` § Channel
    Delivery Contract ruling (c)).
    """
    try:
        _run_executor(
            _TITLE_TOKEN_NOTATION,
            'title-token',
            'clear',
            '--plan-id',
            plan_id,
            '--owner',
            _TITLE_TOKEN_OWNER,
        )
    except Exception as exc:  # token writes are best-effort
        logger.debug('title-token clear for %s failed: %s', plan_id, exc)


def _surface_lock_cleared(plan_id: str, set_title_token: bool = True) -> None:
    """Best-effort: clear the merge-lock title token for ``plan_id`` AND settle.

    Clears the persisted ``title_token`` state (owner-scoped to ``merge-lock``,
    so a foreign live token is left intact) and then settles the state through
    the canonical ``session push-title-token`` seam so the NEXT render event
    paints without the ⏳/🔒 glyph. Both writes run only AFTER the real
    ``os.unlink`` (the release branch), so they stay OUTSIDE the ``O_EXCL``
    check-then-act window and cannot widen the kernel race.

    When ``set_title_token`` is False the surface is suppressed entirely — the
    move-back merge lock never set a token, so there is nothing to clear and no
    settle should fire. Mirrors the gating in :func:`_surface_lock_owned` /
    :func:`_surface_lock_waiting` so all three title surfaces share one
    suppression contract.
    """
    if not set_title_token:
        return
    _clear_title_token(plan_id)
    # Settle the state through the canonical seam so the next render event
    # paints without the lock glyph.
    _push_title_token(plan_id)


def _push_title_token(plan_id: str, icon: str | None = None) -> None:
    """Best-effort state settle through the canonical ``session push-title-token`` seam.

    The single seam shared by every merge-lock title surface. When ``icon`` is
    supplied it settles that glyph (⏳ waiting / 🔒 owned); when ``icon`` is None
    it is a plain settle (no ``--icon``) that leaves the default active icon —
    the icon-optional form the clear path uses to drop the lock glyph. The seam
    binds and persists, it does not repaint: delivery is the next render event's
    outcome (Channel Delivery Contract ruling (b2)). Best-effort: any failure is
    swallowed at DEBUG so it never affects lock acquire/release.
    """
    args = ['session', 'push-title-token', '--plan-id', plan_id]
    if icon is not None:
        args += ['--icon', icon]
    try:
        _run_executor(_PUSH_TOKEN_NOTATION, *args)
    except Exception as exc:  # token push is best-effort
        logger.debug('push-title-token(%s) for %s failed: %s', icon, plan_id, exc)


def _surface_lock_owned(plan_id: str, set_title_token: bool = True) -> None:
    """Best-effort: surface the ``lock-owned`` state (🔒) for ``plan_id``.

    Called only AFTER the atomic ``O_EXCL`` create has already succeeded — the
    lock is held, so the TOCTOU window is closed and these writes cannot widen it.
    When ``set_title_token`` is False the surface is suppressed entirely (no
    glyph reaches the terminal title) — the move-back merge lock uses this so the
    brief integration lock does not flash a spurious 🔒 into the title.
    """
    if not set_title_token:
        return
    _set_title_token(plan_id, _STATE_LOCK_OWNED)
    _push_title_token(plan_id, _ICON_LOCK_OWNED)


def _surface_lock_waiting(plan_id: str, set_title_token: bool = True) -> None:
    """Best-effort: surface the ``lock-waiting`` state (⏳) for ``plan_id``.

    Called on a ``blocked`` admission return (non-front, or front-but-lock-lost) —
    it never runs inside the FIFO mutation or the holder-read → re-create
    check-then-act, so it cannot widen the ``O_EXCL`` race. When
    ``set_title_token`` is False the surface is suppressed entirely (no glyph
    reaches the terminal title).
    """
    if not set_title_token:
        return
    _set_title_token(plan_id, _STATE_LOCK_WAITING)
    _push_title_token(plan_id, _ICON_LOCK_WAITING)


# ---------------------------------------------------------------------------
# Acquire result builders (shared between admitted / blocked outcomes)
# ---------------------------------------------------------------------------


def _admitted_result(plan_id: str, action: str, lock_path: Path, reclaimed: bool, waiting_count: int) -> dict[str, Any]:
    """Build the ``admission: admitted`` success payload (acquired / reclaimed / already_held)."""
    return {
        'status': 'success',
        'plan_id': plan_id,
        'action': action,
        'admission': 'admitted',
        'lock_path': str(lock_path),
        'holder': plan_id,
        'reclaimed': reclaimed,
        'waiting_count': waiting_count,
    }


#: The closed vocabulary every ``admission: blocked`` payload publishes as
#: ``blocked_reason``. Three causes hide behind the one ``blocked`` label, and only
#: ``not_fifo_front`` has no blocking plan to name — the two lock-contended causes
#: name the holder:
#:
#: - ``not_fifo_front`` — this plan is not the queue front, so it never attempted
#:   the ``O_EXCL`` create. There is no blocking plan BY CONSTRUCTION: what blocks
#:   it is its own queue position, not a holder. ``blocking_plan_id`` is therefore
#:   routinely ``null`` beside a ``waiting_count`` above zero, and that pairing —
#:   which read as a self-contradiction when the causes shared one label — is
#:   explained by this reason rather than needing to be diagnosed by hand. This is
#:   also the only cause whose reply carries ``queue_front``.
#: - ``lock_held_by_live_holder`` — this plan IS the front and lost the ``O_EXCL``
#:   race (or its stale reclaim) to a live foreign holder. That holder is named in
#:   ``blocking_plan_id``.
#: - ``stale_holder_live_worktree`` — the front met a holder dead by plan-dir
#:   absence whose worktree is still on disk, so auto-reclaim is refused and the
#:   operator is asked instead. It keeps its long-standing boolean field as well;
#:   the reason is what makes the vocabulary TOTAL over the blocked branch, so no
#:   payload leaves without saying which cause produced it.
BLOCKED_NOT_FIFO_FRONT = 'not_fifo_front'
BLOCKED_LOCK_HELD_BY_LIVE_HOLDER = 'lock_held_by_live_holder'
BLOCKED_STALE_HOLDER_LIVE_WORKTREE = 'stale_holder_live_worktree'
BLOCKED_REASONS = frozenset(
    {
        BLOCKED_NOT_FIFO_FRONT,
        BLOCKED_LOCK_HELD_BY_LIVE_HOLDER,
        BLOCKED_STALE_HOLDER_LIVE_WORKTREE,
    }
)


def _blocked_result(
    plan_id: str,
    blocking_plan_id: str | None,
    lock_path: Path,
    waiting_count: int,
    *,
    blocked_reason: str,
    stale_holder_live_worktree: bool = False,
    queue_front: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the ``admission: blocked`` structured re-poll payload (NOT an error).

    Returned when this plan is NOT the FIFO front, or is the front but lost the
    ``O_EXCL`` create against a foreign live holder. The consumer's poll/backoff
    loop re-polls (idempotently preserving FIFO position) against this signal until
    admitted or its wait budget is exhausted, then fires the Pre-Merge Gate's
    last-resort ``AskUserQuestion`` naming the entry ahead — ``queue_front.plan_id``
    on the ``not_fifo_front`` cause, ``blocking_plan_id`` (the lock holder) on the
    other two.

    ``blocked_reason`` is REQUIRED and is one of :data:`BLOCKED_REASONS` — the
    machine-readable cause. It is not optional because the whole point is that the
    label is total: a payload that could omit it would reinstate the single
    undifferentiated ``blocked`` that made ``blocking_plan_id: null`` beside
    ``waiting_count: 2`` read as self-contradictory.

    ``stale_holder_live_worktree`` (default False) adds the refuse-auto-reclaim
    discriminator to the payload — set True ONLY on the live-worktree guard path
    (holder dead by plan-dir absence but its worktree directory is still on disk),
    so the existing branch-cleanup budget-exhaustion escalation can ask the
    operator to confirm rather than the primitive force-releasing a mid-recovery
    holder. The ordinary non-front / foreign-live-holder blocked payload omits the
    field entirely.

    ``queue_front`` (default None) describes the entry a NON-front waiter is queued
    behind — its plan id, ``liveness``, ``retention`` and the ``merge_lock dequeue``
    command that withdraws it. Without it a waiter polls its whole budget against
    an entry that will never leave on its own with nothing naming it; the ordinary
    foreign-holder and stale-guard branches carry no queue-front entry and omit the
    field.
    """
    result: dict[str, Any] = {
        'status': 'blocked',
        'plan_id': plan_id,
        'admission': 'blocked',
        'blocked_reason': blocked_reason,
        'blocking_plan_id': blocking_plan_id,
        'lock_path': str(lock_path),
        'waiting_count': waiting_count,
    }
    if stale_holder_live_worktree:
        result['stale_holder_live_worktree'] = True
    if queue_front is not None:
        result['queue_front'] = queue_front
    return result


def _queue_front_detail(front_plan_id: str) -> dict[str, Any]:
    """Describe the FIFO-front entry a blocked waiter is queued behind.

    Names the entry, its liveness, WHY admission keeps it (the same
    :func:`_locks_core.waiter_retention` predicate ``queue-list`` publishes) and the
    command that withdraws it, so a waiter held behind an entry that will never
    leave on its own learns that from the reply instead of polling to its budget.

    A liveness consult that cannot be answered reads ``unknown`` — never
    ``not_live``, on the shared rule that an unanswerable consult is not evidence of
    death.
    """
    try:
        liveness, location = _entry_liveness(front_plan_id)
    # Broad by intent: this is a DISCLOSURE read on a blocked reply. Any failure of
    # the locator hop must not turn a structured re-poll signal into a crash, and
    # ``unknown`` is the honest answer for a read nobody could complete.
    except Exception:
        liveness, location = LIVENESS_UNKNOWN, None
    return {
        'plan_id': front_plan_id,
        'position': 0,
        'liveness': liveness,
        'location': location,
        'retention': waiter_retention(front_plan_id),
        'exit_command': f'merge_lock dequeue --plan-id {front_plan_id}',
    }


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------


def run_acquire(
    args: Namespace,
    *,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Acquire the main-anchored merge lock for ``--plan-id`` via the FIFO queue.

    Each attempt FIFO-enqueues ``--plan-id`` into ``merge-queue.json``
    (idempotently, preserving FIFO position on re-poll), then — only when this plan
    is the FIFO front — attempts the atomic ``O_EXCL`` create on ``merge.lock`` (see
    :func:`_attempt_acquire`). On a successful create (or stale-reclaim of a dead
    holder) the attempt returns ``status: success`` with ``admission: admitted``. A
    non-front plan, or a front plan that loses the ``O_EXCL`` race against a FOREIGN
    live holder, gets ``status: blocked`` with ``admission: blocked`` (carrying
    ``blocking_plan_id`` + ``waiting_count``) — a structured re-poll signal, NOT a
    hard error. A resolution failure stays ``status: error``.

    **Non-waiting by default; bounded waiting with ``--wait-seconds``.** With the
    default ``--wait-seconds 0`` this is ONE non-waiting attempt, and a blocked
    result returns at once for the consumer to re-poll. With ``--wait-seconds S``
    (``S > 0``) the whole attempt is repeated, paced by ``--interval-seconds``,
    until it is admitted, it errors, or the per-call bound ``min(S,
    _ACQUIRE_WAIT_CEILING_SECONDS)`` lapses. Every attempt re-decides admission from
    a fresh guarded read-modify-write — nothing is carried over from a previous
    attempt — and the pause runs only after an attempt has released the guard, so
    the wait never holds the store's critical section. The payload is the last
    attempt's, plus ``waited_seconds`` (whole seconds this call spent) and
    ``timed_out`` (``True`` when the bound lapsed while the plan was still blocked).
    A caller holding a longer admission budget re-issues the call. Non-finite or
    negative ``--wait-seconds`` and a non-positive or non-finite
    ``--interval-seconds`` are refused before the store is touched.

    **Reentrant per plan_id.** When the existing lock is already held by the SAME
    ``plan_id``, this acquire is reentrant: the first attempt returns
    ``status: success`` with ``action: already_held`` and ``admission: admitted`` —
    no wait, no second ``O_EXCL`` create, no staleness evaluation. This is the
    self-holder short-circuit that lets the finalize auto-merge path re-enter the
    merge lock keyed by the same plan_id (``branch-cleanup`` acquires it, then
    ``integrate_into_main`` re-acquires it under the same ``plan_id``) without
    self-deadlocking. The reentrant grant is NOT an independent second acquisition
    — release is idempotent and holder-scoped, so the single real ``os.unlink``
    happens once when the holder releases (and dequeues the FIFO entry). Cross-plan
    mutual exclusion is unaffected: a FOREIGN live holder still blocks.

    Args:
        args: Parsed CLI arguments (``plan_id``, and optionally ``set_title_token``,
            ``wait_seconds``, ``interval_seconds`` — an in-process caller may omit
            the last two and gets the single non-waiting attempt).
        sleep: The pause between two attempts. Injectable so a test waits no real time.
        clock: The monotonic clock the per-call bound is measured on.
    """
    plan_id: str = args.plan_id
    # Default True preserves the title-token surface; callers (the move-back
    # merge lock) pass set_title_token=False to suppress the spurious glyph.
    set_title_token: bool = getattr(args, 'set_title_token', True)
    wait_seconds: float = getattr(args, 'wait_seconds', 0.0)
    interval_seconds: float = getattr(args, 'interval_seconds', _DEFAULT_ACQUIRE_WAIT_INTERVAL_SECONDS)

    # Validate before the store is touched: each value is a number a caller
    # computed, and a `nan` compares False against every deadline, which would turn
    # the bounded wait into an unbounded one.
    if (
        not math.isfinite(wait_seconds)
        or wait_seconds < 0
        or not math.isfinite(interval_seconds)
        or interval_seconds <= 0
    ):
        return make_error(
            'acquire requires a finite non-negative --wait-seconds and a finite positive --interval-seconds: '
            f'got wait_seconds={wait_seconds}, interval_seconds={interval_seconds}',
            code=ErrorCode.INVALID_INPUT,
            plan_id=plan_id,
        )

    bound = min(wait_seconds, _ACQUIRE_WAIT_CEILING_SECONDS)
    started = clock()
    while True:
        result = _attempt_acquire(plan_id, set_title_token)
        waited = clock() - started
        remaining = bound - waited
        still_blocked = result.get('status') == 'blocked'
        if not still_blocked or remaining <= 0:
            result['timed_out'] = still_blocked
            result['waited_seconds'] = int(waited)
            return result
        sleep(min(interval_seconds, remaining))


def _attempt_acquire(plan_id: str, set_title_token: bool) -> dict[str, Any]:
    """One non-waiting acquire attempt — the unit :func:`run_acquire` repeats.

    Reentrant short-circuit, then FIFO enqueue + front check (one guarded
    read-modify-write), then the ``O_EXCL`` create / stale reclaim. Returns the
    admitted, blocked, or error payload of THIS attempt; it never waits.
    """
    try:
        lock_path = _resolve_main_lock_path()
    except RuntimeError as exc:
        return make_error(str(exc), code=ErrorCode.NOT_FOUND, plan_id=plan_id)

    # Reentrant self-holder short-circuit FIRST — before touching the FIFO queue.
    # If this same plan already holds the lock, the finalize auto-merge path is
    # re-entering; grant immediately so it does not self-deadlock or churn the
    # queue. The plan is not enqueued (it already holds the lock); waiting_count
    # is returned as 0 (not read from the queue) to avoid unnecessary I/O on
    # a fast-path that performs no queue mutation.
    if lock_path.exists() and _read_holder(lock_path) == plan_id:
        return _admitted_result(plan_id, 'already_held', lock_path, reclaimed=False, waiting_count=0)

    # FIFO enqueue (idempotent, position-preserving) — decides admission eligibility.
    try:
        enqueue = _enqueue_fifo(plan_id, time.time())
    except (RuntimeError, OSError) as exc:
        return make_error(str(exc), code=ErrorCode.NOT_FOUND, plan_id=plan_id)
    waiting_count: int = enqueue['waiting_count']

    # Not the FIFO front → blocked (re-poll signal). Surface ⏳, emit [LOCK]
    # blocked, and return WITHOUT attempting the O_EXCL create — only the front
    # plan may contend for the lock, so a non-front plan never races the kernel.
    if not enqueue['is_front']:
        holder = _read_holder(lock_path) if lock_path.exists() else ''
        front_plan_id = enqueue.get('front_plan_id')
        # Name the entry this plan is queued behind, so a waiter held by an entry
        # that can never leave on its own is told so instead of polling to budget.
        queue_front = _queue_front_detail(front_plan_id) if isinstance(front_plan_id, str) else None
        _surface_lock_waiting(plan_id, set_title_token)
        log_lock_event(
            'merge',
            'blocked',
            lock_id=plan_id,
            lock_file=_LOCK_FILENAME,
            holder=holder or None,
            waiter=plan_id,
            waiting_count=waiting_count,
            blocked_reason=BLOCKED_NOT_FIFO_FRONT,
        )
        return _blocked_result(
            plan_id,
            holder or None,
            lock_path,
            waiting_count,
            blocked_reason=BLOCKED_NOT_FIFO_FRONT,
            queue_front=queue_front,
        )

    # This plan is the FIFO front → it is admission-eligible. Attempt the atomic
    # O_EXCL create; the front plan is the only contender, so the kernel race is
    # the sole arbiter of the single winner.
    if _create_lock(lock_path, plan_id):
        # Lock held — surface 🔒 (best-effort, AFTER the atomic create, OUTSIDE
        # the O_EXCL window), emit [LOCK] acquired.
        _surface_lock_owned(plan_id, set_title_token)
        log_lock_event('merge', 'acquired', lock_id=plan_id, lock_file=_LOCK_FILENAME, waiting_count=waiting_count)
        return _admitted_result(plan_id, 'acquired', lock_path, reclaimed=False, waiting_count=waiting_count)

    # The lock exists — inspect the holder. A dead holder is reclaimed atomically
    # (evict the SPECIFIC observed stale file → re-confirm dead → O_EXCL recreate).
    holder = _read_holder(lock_path)

    # Live-worktree guard (evaluated BEFORE the auto-reclaim branch, so it never
    # widens the O_EXCL / sidecar-reclaim window — no new grant path is opened).
    # A holder judged dead by plan-dir absence may still be MID-RECOVERY: its
    # worktree directory is on disk (an interrupted finalize move-back moved the
    # plan dir out but left the worktree). Refuse to auto-reclaim such a holder;
    # return a structured `blocked` signal carrying `stale_holder_live_worktree`
    # so the EXISTING branch-cleanup budget-exhaustion escalation asks the operator
    # to confirm, rather than the primitive force-releasing a mid-recovery holder.
    # The deliberate reclaim path for a dead holder past its hold budget is the
    # `budget-reclaim` verb (fail-closed on fresh/unknown), not this acquire leg.
    if holder_is_dead(holder) and holder_has_live_worktree(holder):
        _surface_lock_waiting(plan_id, set_title_token)
        log_lock_event(
            'merge',
            'blocked',
            lock_id=plan_id,
            lock_file=_LOCK_FILENAME,
            holder=holder or None,
            waiter=plan_id,
            waiting_count=waiting_count,
            stale_holder_live_worktree=True,
            blocked_reason=BLOCKED_STALE_HOLDER_LIVE_WORKTREE,
        )
        return _blocked_result(
            plan_id,
            holder or None,
            lock_path,
            waiting_count,
            blocked_reason=BLOCKED_STALE_HOLDER_LIVE_WORKTREE,
            stale_holder_live_worktree=True,
        )

    if holder_is_dead(holder):
        reclaimed_from = holder
        if _reclaim_stale_lock(lock_path, reclaimed_from, plan_id):
            _surface_lock_owned(plan_id, set_title_token)
            log_lock_event(
                'merge',
                'reclaimed',
                lock_id=plan_id,
                lock_file=_LOCK_FILENAME,
                reclaimed_from=reclaimed_from or None,
                waiting_count=waiting_count,
            )
            return _admitted_result(plan_id, 'acquired', lock_path, reclaimed=True, waiting_count=waiting_count)
        # Reclaim lost (a concurrent reclaimer won, or a live holder was installed
        # in between) — re-read the holder for the blocked payload below.
        holder = _read_holder(lock_path)

    # Front, but a FOREIGN live holder holds the lock (or the reclaim lost) →
    # blocked (re-poll signal). The consumer re-polls; this plan keeps its FIFO
    # front position, so it is first in line when the holder releases.
    _surface_lock_waiting(plan_id, set_title_token)
    log_lock_event(
        'merge',
        'blocked',
        lock_id=plan_id,
        lock_file=_LOCK_FILENAME,
        holder=holder or None,
        waiter=plan_id,
        waiting_count=waiting_count,
        blocked_reason=BLOCKED_LOCK_HELD_BY_LIVE_HOLDER,
    )
    return _blocked_result(
        plan_id,
        holder or None,
        lock_path,
        waiting_count,
        blocked_reason=BLOCKED_LOCK_HELD_BY_LIVE_HOLDER,
    )


def run_check(args: Namespace) -> dict[str, Any]:
    """Non-blocking read of the current merge-lock holder, with a staleness verdict.

    Reads the lock file without attempting to create or mutate it, and never
    touches the FIFO queue. Returns ``status: free`` when no lock file exists,
    ``status: held`` + ``holder_plan_id`` when one does (including a self-held
    lock), and ``status: unreadable`` + ``error`` when the path could not be read
    as a holder — the three-valued answer :func:`read_lock_holder`
    publishes, which a caller proving ownership needs and a bare holder-or-``None``
    read cannot give. On the ``held`` branch it also surfaces the authoritative
    main-anchored ``staleness`` verdict (``fresh`` / ``stale`` / ``unknown``, from
    :func:`_locks_core.holder_staleness`) so the manual-release recovery recipe
    consults an authoritative, cwd-independent signal instead of a cwd-scoped
    ``manage-status list`` / ``worktree-list`` enumeration. This serves the
    Pre-Merge Gate's ``check`` consumer directly from the file primitive.
    """
    plan_id: str = args.plan_id

    try:
        lock_path = _resolve_main_lock_path()
    except RuntimeError as exc:
        return make_error(str(exc), code=ErrorCode.NOT_FOUND, plan_id=plan_id)

    read = read_lock_holder(lock_path)
    if read['state'] == HOLDER_ABSENT:
        return {
            'status': 'free',
            'plan_id': plan_id,
            'lock_path': str(lock_path),
        }
    if read['state'] == HOLDER_UNREADABLE:
        return {
            'status': HOLDER_UNREADABLE,
            'plan_id': plan_id,
            'error': read.get('error'),
            'lock_path': str(lock_path),
        }

    holder = str(read['holder'])
    return {
        'status': 'held',
        'plan_id': plan_id,
        'holder_plan_id': holder,
        'staleness': holder_staleness(holder),
        'lock_path': str(lock_path),
    }


#: The closed vocabulary ``queue-list`` publishes as each entry's ``liveness``.
#:
#: - ``live`` — ``locate-plan-checkout`` found the waiter's plan directory, on the
#:   current checkout or in its worktree.
#: - ``not_live`` — the verb rendered a verdict and no checkout holds the plan.
#: - ``unknown`` — the verb could not be consulted or did not answer. ⛔ NOT a
#:   synonym for ``not_live``: reading an unanswerable consult as "dead" is exactly
#:   the inference that pruned a live sibling plan's slot by hand.
LIVENESS_LIVE = 'live'
LIVENESS_NOT_LIVE = 'not_live'
LIVENESS_UNKNOWN = 'unknown'
QUEUE_LIVENESS_STATES = frozenset({LIVENESS_LIVE, LIVENESS_NOT_LIVE, LIVENESS_UNKNOWN})

#: ``locate-plan-checkout``'s own ``location`` vocabulary, quoted rather than
#: re-invented so this consumer and the verb name the same three states.
_LOCATION_CURRENT = 'current'
_LOCATION_WORKTREE = 'worktree'
_LOCATION_NOT_FOUND = 'not_found'

_GIT_WORKFLOW_NOTATION = 'plan-marshall:workflow-integration-git:git-workflow'


def _holder_location(plan_id: str) -> str | None:
    """Ask ``git-workflow locate-plan-checkout`` where ``plan_id`` lives, or ``None``.

    Routes through the EXISTING verb over this module's own executor channel —
    never a raw plans-directory read. That re-implementation is what caused the
    incident behind this verb: a hand-read of ``merge-queue.json`` re-derived the
    queue's semantics including holder liveness, got it wrong, and pruned a live
    sibling plan's slot. One resolution contract, consulted by every caller that
    needs it.

    Returns the verb's ``location`` when it rendered one of its three declared
    verdicts, and ``None`` when it could not be consulted or answered outside that
    vocabulary — which the caller reports as ``unknown``, never as absence.
    """
    payload = _run_executor(_GIT_WORKFLOW_NOTATION, 'locate-plan-checkout', '--plan-id', plan_id)
    if payload.get('status') != 'success':
        return None
    location = payload.get('location')
    if location not in (_LOCATION_CURRENT, _LOCATION_WORKTREE, _LOCATION_NOT_FOUND):
        return None
    return str(location)


def _entry_liveness(plan_id: str) -> tuple[str, str | None]:
    """Return ``(liveness, location)`` for one queue entry's holder."""
    location = _holder_location(plan_id)
    if location is None:
        return LIVENESS_UNKNOWN, None
    if location == _LOCATION_NOT_FOUND:
        return LIVENESS_NOT_LIVE, location
    return LIVENESS_LIVE, location


def run_queue_list(_args: Namespace) -> dict[str, Any]:  # args unused: store-wide read, no --plan-id
    """``queue-list`` — report the FIFO admission queue. READ-ONLY; mutates nothing.

    The queue is real coordination state that had no read surface: ``check``'s own
    contract is that it "never touches the FIFO queue", so diagnosing an
    ``admission: blocked`` meant opening ``merge-queue.json`` by hand. That hand-read
    had to re-implement the queue's semantics including holder liveness, got it
    wrong, and pruned a live sibling plan's slot. This verb exposes the state the
    script already maintains so nobody has to.

    **Inspection only, never a prune.** The store is read through the
    non-mutating :func:`_read_store` rather than :func:`_locks_core.rmw_json`
    (which always commits a state back), and EVERY entry is reported — including
    one whose holder is not live. Reporting a dead front entry is the answer;
    removing it is ``acquire``'s and ``release``'s business, under their own
    serialization.

    **It is a point-in-time snapshot, and says so.** The read is unguarded by
    design — a guarded read would serialize every inspection against the merge
    path it is diagnosing — so a caller that acts on an entry it saw is acting on
    a snapshot the front may already have moved past. ``snapshot`` names that in
    the payload; the mitigation menu for the general shape lives in
    ``ref-code-quality/standards/code-organization.md`` § "TOCTOU / Check-Then-Act
    Hazards" and is not restated here.

    Entries are returned in FIFO order — the stored ``waiting`` list order, which
    IS arrival order (see :func:`_fifo_front`) — and are NOT re-sorted by ``ts``,
    ``plan_id``, or liveness. ``position`` is the 0-based index, so position ``0``
    is the front and the only admission-eligible entry.

    Each entry carries TWO readings of its holder, deliberately different:
    ``liveness`` (does a checkout hold the plan) and ``retention`` (WHY admission
    keeps its queue entry). A holder with no checkout whose worktree still carries
    a ``.git`` marker reads ``liveness: not_live`` and ``retention: git_marker``:
    the pruning logic keeps it as a possible mid-recovery worktree, so an operator
    who reads only ``liveness`` sees a dead holder beside a blocked queue with
    nothing explaining it. ``retention`` comes from the same
    :func:`_locks_core.waiter_retention` predicate the admission prune consults, so
    the two cannot disagree about which entries survive.
    """
    try:
        queue_path = _resolve_merge_queue_path()
        lock_path = _resolve_main_lock_path()
    except RuntimeError as exc:
        return make_error(str(exc), code=ErrorCode.NOT_FOUND)

    waiting = _queue_waiting(_read_store())
    entries: list[dict[str, Any]] = []
    for position, entry in enumerate(waiting):
        liveness, location = _entry_liveness(entry['plan_id'])
        entries.append(
            {
                'position': position,
                'plan_id': entry['plan_id'],
                'ts': entry['ts'],
                'liveness': liveness,
                'location': location,
                'retention': waiter_retention(entry['plan_id']),
            }
        )

    lock_exists = lock_path.exists()
    return {
        'status': 'success',
        'snapshot': 'point_in_time',
        'queue_path': str(queue_path),
        'lock_path': str(lock_path),
        'lock_held': lock_exists,
        'lock_holder': (_read_holder(lock_path) or None) if lock_exists else None,
        'waiting_count': len(entries),
        'entries': entries,
    }


def _run_conditional_release(plan_id: str, lock_path: Path, set_title_token: bool) -> dict[str, Any]:
    """Fail-closed ``release --require-stale`` — remove the lock ONLY when provably stale.

    The manual-release recovery path (release a foreign holder's lock under its
    ``plan_id``). Unlike the unconditional holder-scoped release, the removal is
    CONDITIONAL on the authoritative main-anchored verdict
    :func:`_locks_core.holder_staleness` for the RECORDED holder:

      * no lock file → nothing to release (idempotent ``noop`` success);
      * verdict ``fresh`` or ``unknown`` → REFUSE (``status: refused``,
        ``reason: holder_not_provably_dead``) with NO ``os.unlink`` — a live holder
        (or an unresolvable base, ADR-009) is never force-released;
      * verdict ``stale`` → evict via the observed-file eviction arbitration
        (:func:`_evict_stale_lock` — per-reclaimer sidecar rename + re-confirm
        still-stale), NOT a blind ``unlink``, so a holder that goes live in the
        TOCTOU window is not force-released.

    The evicted stale holder is also dequeued from the FIFO queue (best-effort) so
    its entry never wedges the front. The unconditional self-holder ``release`` path
    (finalize's ``release --plan-id {plan_id}``) is unaffected — this branch runs
    only under ``--require-stale``.
    """
    if not lock_path.exists():
        # Nothing to release — idempotent success (mirrors the plain-release noop).
        _surface_lock_cleared(plan_id, set_title_token)
        return {
            'status': 'success',
            'plan_id': plan_id,
            'action': 'noop',
            'lock_path': str(lock_path),
            'message': 'lock not held (already free)',
        }

    holder = _read_holder(lock_path)
    verdict = holder_staleness(holder)
    if verdict != 'stale':
        # Fail closed — the recorded holder is not PROVABLY dead (it is live,
        # mid-recovery, or its base is unresolvable). Refuse without any unlink.
        return {
            'status': 'refused',
            'plan_id': plan_id,
            'reason': 'holder_not_provably_dead',
            'holder': holder or None,
            'staleness': verdict,
            'lock_path': str(lock_path),
        }

    # Provably stale — evict the SPECIFIC observed file (no blind unlink).
    if _evict_stale_lock(lock_path, holder):
        # Dequeue the evicted stale holder so it never wedges the FIFO front
        # (best-effort — the lock is already removed, so a dequeue hiccup must not
        # turn a successful eviction into an error).
        waiting_count = 0
        try:
            waiting_count = _dequeue_fifo(holder)
        except (RuntimeError, TimeoutError):
            waiting_count = 0
        _surface_lock_cleared(plan_id, set_title_token)
        log_lock_event(
            'merge',
            'released',
            lock_id=plan_id,
            lock_file=_LOCK_FILENAME,
            reclaimed_from=holder or None,
            waiting_count=waiting_count,
        )
        return {
            'status': 'success',
            'plan_id': plan_id,
            'action': 'released',
            'staleness': 'stale',
            'reclaimed_from': holder or None,
            'lock_path': str(lock_path),
            'waiting_count': waiting_count,
        }

    # Lost the eviction arbitration — the holder went live / a racer claimed the
    # file in the window. Fail closed on the freshly-observed holder.
    holder_now = _read_holder(lock_path) if lock_path.exists() else ''
    return {
        'status': 'refused',
        'plan_id': plan_id,
        'reason': 'holder_not_provably_dead',
        'holder': holder_now or None,
        'staleness': holder_staleness(holder_now) if holder_now else 'unknown',
        'lock_path': str(lock_path),
    }


def run_release(args: Namespace) -> dict[str, Any]:
    """Release the main-anchored merge lock held by ``--plan-id`` and dequeue it.

    Removes the lock file only when this caller is the recorded holder, then
    dequeues ``--plan-id`` from ``merge-queue.json`` so the next FIFO entry becomes
    the front and is admitted on its next re-poll. A release of a lock not held by
    this caller (foreign holder, or already free) does not remove the lock file but
    STILL dequeues this plan from the FIFO queue and is a no-op success — release
    must be idempotent so a finalize that crashed mid-merge and retried does not
    error on the second release, and a plan that gave up waiting must not leave a
    stale FIFO entry blocking the front.

    **``--require-stale`` (fail-closed recovery release).** When ``--require-stale``
    is set, the removal is CONDITIONAL on the authoritative main-anchored staleness
    verdict for the RECORDED holder (see :func:`_run_conditional_release`): the lock
    is removed only when the holder is provably ``stale`` (via the observed-file
    eviction arbitration, never a blind unlink), and the release REFUSES fail-closed
    (``status: refused``, ``reason: holder_not_provably_dead``) on a ``fresh`` or
    ``unknown`` verdict. This is the manual-release recovery path — releasing a
    foreign holder's lock under its ``plan_id`` — hardened against the
    sibling-worktree misjudgement. The default (no ``--require-stale``) unconditional
    self-holder release below is unchanged.
    """
    plan_id: str = args.plan_id
    # Default True preserves the title-token clear; callers (the move-back merge
    # lock) pass set_title_token=False — they never set a token, so there is
    # nothing to clear.
    set_title_token: bool = getattr(args, 'set_title_token', True)
    require_stale: bool = getattr(args, 'require_stale', False)

    try:
        lock_path = _resolve_main_lock_path()
    except RuntimeError as exc:
        return make_error(str(exc), code=ErrorCode.NOT_FOUND, plan_id=plan_id)

    # Fail-closed recovery release — remove a foreign holder's lock ONLY when it is
    # provably stale (main-anchored verdict), via observed-file eviction arbitration.
    if require_stale:
        return _run_conditional_release(plan_id, lock_path, set_title_token)

    # Always dequeue this plan from the FIFO queue — whether it held the lock, was
    # still waiting, or gave up — so the next FIFO entry can advance to the front.
    # Idempotent: removing an absent plan_id is a benign no-op.
    try:
        waiting_count = _dequeue_fifo(plan_id)
    except (RuntimeError, TimeoutError) as exc:
        return make_error(str(exc), code=ErrorCode.NOT_FOUND, plan_id=plan_id)

    holder_read = read_lock_holder(lock_path)
    if holder_read['state'] == HOLDER_UNREADABLE:
        return make_error(
            holder_read.get('error') or 'lock file unreadable',
            code=ErrorCode.INVALID_INPUT,
            plan_id=plan_id,
            lock_path=str(lock_path),
            state=HOLDER_UNREADABLE,
        )
    if holder_read['state'] == HOLDER_ABSENT:
        # Already free — this caller holds no lock, so clear any stale
        # `lock-owned` token (best-effort). Mirrors the idempotent-release noop.
        _surface_lock_cleared(plan_id, set_title_token)
        return {
            'status': 'success',
            'plan_id': plan_id,
            'action': 'noop',
            'lock_path': str(lock_path),
            'waiting_count': waiting_count,
            'message': 'lock not held (already free)',
        }

    holder = holder_read.get('holder') or ''
    if holder != plan_id:
        # Do not remove a foreign holder's lock — release is scoped to the
        # caller. Report a no-op so a crashed-and-retried release is benign.
        # This caller does not hold the lock, so clear its own stale token.
        _surface_lock_cleared(plan_id, set_title_token)
        return {
            'status': 'success',
            'plan_id': plan_id,
            'action': 'noop',
            'lock_path': str(lock_path),
            'holder': holder,
            'waiting_count': waiting_count,
            'message': f'lock held by {holder}, not this caller; left intact',
        }

    try:
        os.unlink(str(lock_path))
    except OSError as exc:
        return make_error(
            f'failed to remove lock file {lock_path}: {exc}',
            code=ErrorCode.INVALID_INPUT,
            plan_id=plan_id,
            lock_path=str(lock_path),
        )
    # Lock removed — clear the `lock-owned` token (best-effort, after removal so
    # the token never lingers past the lock it represents).
    _surface_lock_cleared(plan_id, set_title_token)
    # [LOCK] `released` — best-effort, after the real os.unlink; this is the only
    # release branch that changed ownership (the noop/foreign branches above do
    # not emit, since they removed no lock this caller held).
    log_lock_event('merge', 'released', lock_id=plan_id, lock_file=_LOCK_FILENAME, waiting_count=waiting_count)
    return {
        'status': 'success',
        'plan_id': plan_id,
        'action': 'released',
        'lock_path': str(lock_path),
        'waiting_count': waiting_count,
    }


def run_dequeue(plan_id: str) -> dict[str, Any]:
    """Remove ``plan_id`` from the FIFO admission queue WITHOUT touching ``merge.lock``.

    The dequeue-only counterpart of :func:`run_release`, for a caller whose acquire
    took no lock and that must undo its FIFO enqueue. :func:`run_release` is the
    wrong tool for that caller: it removes ``merge.lock`` whenever the recorded
    holder equals the caller's ``plan_id``, and a concurrent call for the SAME
    ``plan_id`` (which shares the one FIFO entry) may have been admitted and created
    the lock after the refused attempt — a release would then delete that live
    lock mid-integration and let a foreign plan in. This helper never reads,
    creates, or removes the lock file, and never touches the co-tenant
    ``rate_windows`` key; it runs only the :func:`_dequeue_fifo` read-modify-write.

    Idempotent: dequeuing an absent entry is a no-op success. Two callers share it:
    ``integrate_into_main``'s refused-acquire cleanup loads this module by path and
    calls it in-process, and the ``dequeue`` CLI verb (:func:`run_dequeue_cli`)
    serves the ``branch-cleanup.md`` admission-loop error arm, which must undo its
    FIFO enqueue without the same-plan lock hazard ``release`` carries.

    Returns ``status: success`` with ``action: dequeued`` (an entry for
    ``plan_id`` was removed) or ``action: noop`` (no entry was queued) plus the
    post-removal ``waiting_count``, or a ``make_error`` payload when the queue path
    cannot be resolved or its guarded read-modify-write fails.
    """
    try:
        waiting_count, removed = _dequeue_fifo_reporting(plan_id)
    except (RuntimeError, TimeoutError, OSError) as exc:
        return make_error(f'merge-queue dequeue failed: {exc}', code=ErrorCode.NOT_FOUND, plan_id=plan_id)
    return {
        'status': 'success',
        'plan_id': plan_id,
        'action': 'dequeued' if removed else 'noop',
        'waiting_count': waiting_count,
    }


def run_dequeue_cli(args: Namespace) -> dict[str, Any]:
    """``dequeue`` — the CLI face of :func:`run_dequeue` (FIFO entry only, never the lock)."""
    return run_dequeue(args.plan_id)


def run_budget_reclaim(args: Namespace) -> dict[str, Any]:
    """Budget-aware reclaim of a dead merge-lock holder past its hold budget.

    The waiter-side counterpart to the orchestrator-layer
    ``merge_hold_budget_seconds`` bound (branch-cleanup): the orchestrator
    records the wall-clock instant of acquire as ``--hold-start`` and, when
    the held duration reaches ``--hold-budget-seconds`` with admission still
    blocked, calls this verb instead of only the holder releasing. The
    decision is two-gated, in order:

      * no lock file → ``status: success``, ``action: nothing_to_reclaim``
        (idempotent — a concurrently-released lock is not an error);
      * elapsed (``now - hold_start``) below budget → ``status: success``,
        ``action: not_due`` (the holder still owns its budget; the waiter
        keeps polling);
      * elapsed at/past budget → delegate to the fail-closed stale-eviction
        core (:func:`_run_conditional_release`): only a provably ``stale``
        holder (main-anchored :func:`_locks_core.holder_staleness` verdict,
        evicted through the observed-file sidecar arbitration, dequeued from
        the FIFO front) is released; a ``fresh`` or ``unknown`` holder is
        refused with ``status: refused`` / ``reason:
        holder_not_provably_dead``. A live-but-slow holder past budget is
        therefore never force-released by this verb — the orchestrator's
        release + re-enqueue + escalate path owns that case.

    ``--hold-start`` must be a finite non-negative epoch; ``--hold-budget-seconds``
    must be finite and positive — caller bugs are refused with
    ``invalid_hold_start`` / ``invalid_hold_budget`` before the lock is
    touched. The result carries ``elapsed_seconds`` and
    ``hold_budget_seconds`` on every branch so the caller can audit the
    budget arithmetic — including the invalid-input refusals, where a
    non-finite input reads as the ``0.0`` sentinel (documented here, never a
    measurement) so the shape stays total. No title-token surface: the caller
    is the waiter, not the holder, so no glyph is set or cleared here.
    """
    plan_id: str = args.plan_id
    hold_start: float = args.hold_start
    hold_budget_seconds: float = args.hold_budget_seconds

    def _audit_seconds(value: float) -> float:
        """Best-effort audit value: finite inputs pass through, anything else
        reads as the ``0.0`` sentinel so the payload shape stays total."""
        return value if math.isfinite(value) and value >= 0 else 0.0

    if not math.isfinite(hold_start) or hold_start < 0:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_hold_start',
            'message': f'--hold-start must be a finite non-negative epoch, got: {hold_start!r}',
            'elapsed_seconds': 0.0,
            'hold_budget_seconds': _audit_seconds(hold_budget_seconds),
        }
    if not math.isfinite(hold_budget_seconds) or hold_budget_seconds <= 0:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_hold_budget',
            'message': f'--hold-budget-seconds must be a finite positive number of seconds, got: {hold_budget_seconds!r}',
            'elapsed_seconds': max(0.0, time.time() - hold_start),
            'hold_budget_seconds': 0.0,
        }

    try:
        lock_path = _resolve_main_lock_path()
    except RuntimeError as exc:
        return make_error(
            str(exc),
            code=ErrorCode.NOT_FOUND,
            plan_id=plan_id,
            elapsed_seconds=max(0.0, time.time() - hold_start),
            hold_budget_seconds=hold_budget_seconds,
        )

    if not lock_path.exists():
        return {
            'status': 'success',
            'plan_id': plan_id,
            'action': 'nothing_to_reclaim',
            'lock_path': str(lock_path),
            'elapsed_seconds': max(0.0, time.time() - hold_start),
            'hold_budget_seconds': hold_budget_seconds,
            'message': 'lock not held (already free)',
        }

    holder = _read_holder(lock_path)
    elapsed = time.time() - hold_start
    if elapsed < hold_budget_seconds:
        return {
            'status': 'success',
            'plan_id': plan_id,
            'action': 'not_due',
            'holder': holder or None,
            'staleness': holder_staleness(holder),
            'lock_path': str(lock_path),
            'elapsed_seconds': elapsed,
            'hold_budget_seconds': hold_budget_seconds,
            'message': f'held {elapsed:.1f}s of {hold_budget_seconds:.1f}s budget — holder keeps its budget',
        }

    # Budget exhausted — reclaim ONLY a provably stale holder through the
    # shared fail-closed eviction core (sidecar arbitration + FIFO dequeue).
    # Title-token surface suppressed: this caller waits; it holds nothing.
    result = _run_conditional_release(plan_id, lock_path, False)
    result['elapsed_seconds'] = elapsed
    result['hold_budget_seconds'] = hold_budget_seconds
    return result


def _missing_pr_number(args: Namespace) -> dict[str, Any] | None:
    """Return the refusal payload when ``--pr-number`` is absent, else ``None``.

    ``claim`` and ``check`` both address ONE window record, and the record is
    identified by its PR, so neither has a meaningful answer without it. The guard
    runs BEFORE the store is touched: an absent PR previously read as a sentinel
    that matched no stored record, which silently reported (and granted) a full
    fresh budget instead of refusing. ``release`` is unaffected — it drops the
    holder without consulting the window, so it neither takes nor needs the flag.

    The flag identifies the WINDOW; it is deliberately not part of the attempt
    counter's key, which is the plan (see :func:`_attempts_for_plan`).
    """
    if args.pr_number is not None:
        return None
    return make_error(
        f'rate-window {args.action} requires --pr-number: it identifies the window record '
        '(the attempt cap itself is keyed on the plan, not the PR)',
        code=ErrorCode.INVALID_INPUT,
        plan_id=args.plan_id,
        bot_kind=args.bot_kind,
        action=args.action,
    )


def _run_rate_window_claim(args: Namespace) -> dict[str, Any]:
    """``rate-window claim`` — claim one bot's rate window under the recursion cap."""
    refusal = _missing_pr_number(args)
    if refusal is not None:
        return refusal

    plan_id: str = args.plan_id
    bot_kind: str = args.bot_kind
    pr_number: int = args.pr_number
    window_seconds: float = args.window_seconds
    attempt_cap: int = args.attempt_cap
    now = time.time()

    outcome = _claim_rate_window(plan_id, bot_kind, pr_number, window_seconds, now, attempt_cap)
    verdict = outcome['verdict']

    if verdict == 'blocked':
        log_lock_event(
            'rate-window',
            'blocked',
            lock_id=plan_id,
            bot_kind=bot_kind,
            holder=outcome['holder'],
            waiter=plan_id,
            pr_number=outcome['pr_number'],
        )
        return {
            'status': 'blocked',
            'plan_id': plan_id,
            'bot_kind': bot_kind,
            'reason': 'window_held_by_other_plan',
            'holder': outcome['holder'],
            'pr_number': outcome['pr_number'],
            'expires_at': outcome['expires_at'],
            'seconds_remaining': max(0.0, outcome['expires_at'] - now),
            'attempts': outcome['attempts'],
            'attempt_cap': attempt_cap,
        }

    if verdict == 'exhausted':
        log_lock_event(
            'rate-window',
            'exhausted',
            lock_id=plan_id,
            bot_kind=bot_kind,
            pr_number=pr_number,
            attempts=outcome['attempts'],
            attempt_cap=attempt_cap,
        )
        return {
            'status': 'refused',
            'plan_id': plan_id,
            'bot_kind': bot_kind,
            'reason': 'recovery_cap_exhausted',
            'pr_number': pr_number,
            'attempts': outcome['attempts'],
            'attempt_cap': attempt_cap,
        }

    log_lock_event(
        'rate-window',
        'reclaimed' if verdict == 'reclaimed' else 'claimed',
        lock_id=plan_id,
        bot_kind=bot_kind,
        pr_number=pr_number,
        expires_at=outcome['expires_at'],
        attempts=outcome['attempts'],
        reclaimed_from=outcome.get('reclaimed_from'),
    )
    return {
        'status': 'success',
        'plan_id': plan_id,
        'bot_kind': bot_kind,
        'action': verdict,
        # The holder after the mutation — always this plan on the success path.
        # Named identically on the blocked / release payloads so a consumer reads
        # one field for "who holds this window now" across every outcome.
        'holder': plan_id,
        'pr_number': pr_number,
        'expires_at': outcome['expires_at'],
        'seconds_remaining': max(0.0, outcome['expires_at'] - now),
        'attempts': outcome['attempts'],
        'attempt_cap': attempt_cap,
        'attempts_remaining': attempt_cap - outcome['attempts'],
        'reclaimed_from': outcome.get('reclaimed_from'),
    }


def _run_rate_window_check(args: Namespace) -> dict[str, Any]:
    """``rate-window check`` — non-mutating read of one bot's rate-window state.

    The budget this reports is the budget the ``claim`` that follows would apply:
    both derive the spent count through :func:`_attempts_for_plan`, so a ``check``
    for a plan the stored record does not belong to reports a fresh budget rather
    than the previous plan's spent one. Two counts are published because they answer
    different questions — ``attempts`` is the raw stored count (whatever plan it
    belongs to) and ``attempts_for_plan`` is what counts against THIS caller — and
    ``attempts_remaining`` is derived from the latter. Neither count is keyed on the
    PR: a close-and-reopen inside one plan spends from the same budget.
    """
    refusal = _missing_pr_number(args)
    if refusal is not None:
        return refusal

    return _rate_window_state(args, time.time())


def _rate_window_state(args: Namespace, now: float) -> dict[str, Any]:
    """Read one bot's rate-window state as of ``now`` — the ``check`` payload.

    The single non-mutating read behind both ``rate-window check``, which performs
    it once, and ``rate-window wait``, which repeats it. Sharing it is what makes
    "the wait polls the same read ``check`` performs" a property of the code rather
    than of two bodies kept in step by hand.
    """
    plan_id: str = args.plan_id
    bot_kind: str = args.bot_kind
    attempt_cap: int = args.attempt_cap

    record = _rate_windows(_read_store()).get(bot_kind)
    attempts_for_plan = _attempts_for_plan(record, plan_id)
    attempts_remaining = max(0, attempt_cap - attempts_for_plan)
    if record is None:
        # An unclaimed window carries the SAME field set as a claimed one — a
        # consumer polling `expired` / `seconds_remaining` / `attempts_for_plan`
        # must not have to branch on whether the record exists yet. `expires_at`
        # is None (no window), matching the sibling absent-value fields above it.
        return {
            'status': 'free',
            'plan_id': plan_id,
            'bot_kind': bot_kind,
            'holder': None,
            'pr_number': None,
            'expires_at': None,
            'seconds_remaining': 0.0,
            'expired': True,
            'attempts': 0,
            'attempts_for_plan': attempts_for_plan,
            'attempt_cap': attempt_cap,
            'attempts_remaining': attempts_remaining,
        }

    held = bool(record['holder']) and record['expires_at'] > now
    return {
        'status': 'held' if held else 'free',
        'plan_id': plan_id,
        'bot_kind': bot_kind,
        'holder': record['holder'] or None,
        'pr_number': record['pr_number'],
        'expires_at': record['expires_at'],
        'seconds_remaining': max(0.0, record['expires_at'] - now),
        'expired': not held,
        'attempts': record['attempts'],
        'attempts_for_plan': attempts_for_plan,
        'attempt_cap': attempt_cap,
        'attempts_remaining': attempts_remaining,
    }


def _run_rate_window_release(args: Namespace) -> dict[str, Any]:
    """``rate-window release`` — drop this plan's claim, retaining the attempt count.

    Deliberately takes no ``--pr-number``: the release drops the holder without
    consulting the attempt counter (it RETAINS whatever is stored), so unlike
    ``claim`` and ``check`` it has no window to identify and refuses nothing when
    the flag is absent.
    """
    plan_id: str = args.plan_id
    bot_kind: str = args.bot_kind
    attempt_cap: int = args.attempt_cap

    outcome = _release_rate_window(plan_id, bot_kind)
    if outcome['action'] == 'released':
        log_lock_event(
            'rate-window',
            'released',
            lock_id=plan_id,
            bot_kind=bot_kind,
            attempts=outcome['attempts'],
        )
    return {
        'status': 'success',
        'plan_id': plan_id,
        'bot_kind': bot_kind,
        'action': outcome['action'],
        'holder': outcome['holder'],
        'attempts': outcome['attempts'],
        'attempt_cap': attempt_cap,
    }


#: The default wake margin of ``rate-window wait``: seconds past the claim's
#: ``expires_at`` before the wait reports the window elapsed. With no margin the
#: wake instant IS the expiry, so the re-dispatch it triggers races the claim's own
#: expiry — and a bot's real window is an estimate that does not reopen on the
#: second it was stated to. An explicit ``--grace-seconds`` (``0`` included)
#: replaces it.
_RATE_WINDOW_WAKE_MARGIN_SECONDS = 60.0


def _run_rate_window_wait(
    args: Namespace,
    *,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    wall_clock: Callable[[], float] = time.time,
) -> dict[str, Any]:
    """``rate-window wait`` — bounded read-only wait until one bot's window has elapsed.

    Re-reads the claim's own expiry (:func:`_rate_window_state`, the read ``check``
    performs) until the WAKE INSTANT — the stored ``expires_at`` plus
    ``--grace-seconds``, which defaults to :data:`_RATE_WINDOW_WAKE_MARGIN_SECONDS`
    so the wake lands after the expiry rather than on it — has passed, or until the
    per-call bound ``--wait-seconds`` lapses first. Returns the ``check`` fields of
    the last read plus:

      * ``timed_out`` — ``True`` when the per-call bound lapsed before the wake
        instant. A bound, not a verdict: the caller re-issues the call. ``False``
        means the wake instant was reached.
      * ``waited_seconds`` — whole seconds this call spent waiting, which a caller
        holding a total budget subtracts from it.
      * ``wake_at`` — the wake instant in epoch seconds, or ``None`` when no window
        is recorded (never claimed, or released), in which case there is nothing to
        wait for and the call returns at once.
      * ``grace_seconds`` — the margin this call applied past ``expires_at``: the
        default, or the explicit value the caller passed. A caller holding a total
        budget accounts it outside that budget, since it is waited past the window
        rather than inside it.

    The expiry is RE-READ on every iteration rather than captured once, so a
    release, a renewal, or a takeover by another plan while this call sleeps moves
    the wake instant with it. Each sleep is cut to whichever comes first — the next
    interval, the wake instant, or the per-call bound — so the call returns as the
    window elapses rather than up to one interval late.

    **It decides nothing.** The verb writes nothing — no ``rate_windows`` mutation,
    no ``[LOCK]`` event — and takes no guard between reads. Its return is a wake
    signal only: another plan can claim between this call reporting the wake and the
    caller acting on it, so the actor re-reads the claim and every claim or release
    still goes through the guarded read-modify-write core.

    The per-call bound is clamped to :data:`_RATE_WINDOW_WAIT_CEILING_SECONDS` so the
    call returns before the host ceiling it is issued through. Non-finite or negative
    ``--grace-seconds`` / ``--wait-seconds`` and a non-positive or non-finite
    ``--interval-seconds`` are refused before the store is read: each is a number a
    caller computed, and a ``nan`` compares False against every deadline, which would
    turn the bounded wait into an unbounded one.

    Args:
        args: Parsed CLI arguments (``plan_id``, ``bot_kind``, ``pr_number``,
            ``attempt_cap``, ``grace_seconds``, ``wait_seconds``, ``interval_seconds``).
        sleep: The pause between two reads. Injectable so a test waits no real time.
        clock: The monotonic clock the per-call bound is measured on.
        wall_clock: The epoch clock the stored ``expires_at`` is compared against.
    """
    refusal = _missing_pr_number(args)
    if refusal is not None:
        return refusal

    grace_seconds: float = args.grace_seconds
    wait_seconds: float = args.wait_seconds
    interval_seconds: float = args.interval_seconds
    if (
        not math.isfinite(grace_seconds)
        or grace_seconds < 0
        or not math.isfinite(wait_seconds)
        or wait_seconds < 0
        or not math.isfinite(interval_seconds)
        or interval_seconds <= 0
    ):
        return make_error(
            'rate-window wait requires finite non-negative --grace-seconds and --wait-seconds and a finite '
            f'positive --interval-seconds: got grace_seconds={grace_seconds}, wait_seconds={wait_seconds}, '
            f'interval_seconds={interval_seconds}',
            code=ErrorCode.INVALID_INPUT,
            plan_id=args.plan_id,
            bot_kind=args.bot_kind,
            action=args.action,
        )

    bound = min(wait_seconds, _RATE_WINDOW_WAIT_CEILING_SECONDS)
    started = clock()
    while True:
        now = wall_clock()
        result = _rate_window_state(args, now)
        waited = clock() - started
        expires_at = result['expires_at']
        # A released record keeps `expires_at: 0.0` and an unclaimed one has none:
        # either way no window is recorded, so there is no instant to wait for.
        wake_at = expires_at + grace_seconds if expires_at else None
        until_wake = 0.0 if wake_at is None else wake_at - now
        remaining = bound - waited
        if until_wake <= 0 or remaining <= 0:
            result['timed_out'] = until_wake > 0
            result['waited_seconds'] = int(waited)
            result['wake_at'] = wake_at
            result['grace_seconds'] = grace_seconds
            return result
        sleep(min(interval_seconds, until_wake, remaining))


_RATE_WINDOW_ACTIONS = {
    'claim': _run_rate_window_claim,
    'check': _run_rate_window_check,
    'wait': _run_rate_window_wait,
    'release': _run_rate_window_release,
}


# ---------------------------------------------------------------------------
# Poll delay — a pure jitter computation (no store, no mutex, no sleep)
# ---------------------------------------------------------------------------


def compute_poll_delay(
    min_seconds: float,
    max_seconds: float,
    rng: Callable[[float, float], float] | None = None,
) -> float:
    """Return one uniformly-drawn delay in ``[min_seconds, max_seconds]``.

    ``rng`` is the injection seam: any ``(low, high) -> float`` callable, defaulting
    to :func:`random.uniform`. It exists so a test can pin the draw to a bound and
    assert the range deterministically — a bare module-level ``random.uniform`` call
    at the wait site would be observable only statistically, which is not a property
    a test can assert without flaking. It is deliberately NOT a ``--seed`` flag: a
    seed on the CLI is a reproducibility knob for the operator, and this value has no
    operator-facing reason to be reproducible. Injection keeps the determinism where
    it is needed (the test) instead of adding an argument every caller must ignore.

    The caller is responsible for having validated the bounds; :func:`run_poll_delay`
    is the boundary that does so.
    """
    draw = random.uniform if rng is None else rng
    return draw(min_seconds, max_seconds)


def run_poll_delay(args: Namespace) -> dict[str, Any]:
    """``poll-delay`` — compute a bounded jittered delay; NEVER sleep it.

    A pure computation behind a CLI: it reads no store, holds no lock, takes no
    ``--plan-id``, and writes nothing. A caller waits the returned
    ``delay_seconds`` by passing it to ``rate-window wait`` as ``--grace-seconds``.
    Keeping the draw a pure computation is the point; see the module docstring's
    "No mutating verb sleeps".

    Negative bounds are REFUSED. Both bounds arrive from a CLI flag a human types,
    and the returned ``delay_seconds`` is a duration a caller passes on — so a
    negative bound does not stay inside this function as a merely-odd number. It
    leaves as a refused call. This is the same already-guarded validation path the
    inversion check below occupies, one comparison wider.

    Inverted bounds are REFUSED rather than silently swapped. A swap would make
    ``--min-seconds 1200 --max-seconds 300`` return a plausible delay drawn from a
    range the caller never asked for, so the caller's mistake would survive as a
    wrong-but-believable number instead of surfacing as an error it can act on.

    NON-FINITE bounds are REFUSED FIRST, ahead of both checks above, because neither
    of them can see one. ``float('nan')`` compares False against every bound — so it
    is neither negative nor inverted — and ``float('inf')`` as the ceiling is a
    well-ordered pair. Both reach :func:`random.uniform`, which returns a non-finite
    draw, and a caller passing that draw on hands a ``nan`` duration to whatever
    waits it. The ordering also decides
    which refusal ``-inf`` gets — the accurate "not finite" one rather than the
    narrower "negative" one it would collect from the check below.
    """
    min_seconds: float = args.min_seconds
    max_seconds: float = args.max_seconds

    if not math.isfinite(min_seconds) or not math.isfinite(max_seconds):
        return make_error(
            f'poll-delay requires finite bounds: got min_seconds={min_seconds}, max_seconds={max_seconds}',
            code=ErrorCode.INVALID_INPUT,
            min_seconds=min_seconds,
            max_seconds=max_seconds,
        )

    if min_seconds < 0 or max_seconds < 0:
        return make_error(
            f'poll-delay requires non-negative bounds: got min_seconds={min_seconds}, max_seconds={max_seconds}',
            code=ErrorCode.INVALID_INPUT,
            min_seconds=min_seconds,
            max_seconds=max_seconds,
        )

    if min_seconds > max_seconds:
        return make_error(
            f'poll-delay requires --min-seconds <= --max-seconds: '
            f'got min_seconds={min_seconds}, max_seconds={max_seconds}',
            code=ErrorCode.INVALID_INPUT,
            min_seconds=min_seconds,
            max_seconds=max_seconds,
        )

    return {
        'status': 'success',
        'delay_seconds': compute_poll_delay(min_seconds, max_seconds),
        # Echoed so a consumer reading only this payload can see the range the
        # delay was drawn from, rather than having to know the defaults.
        'min_seconds': min_seconds,
        'max_seconds': max_seconds,
    }


def run_rate_window(args: Namespace) -> dict[str, Any]:
    """Dispatch the ``rate-window {claim,check,wait,release}`` action.

    The rate-window claim coordinates recovery from a review bot's rate-limit
    refusal across concurrently-finalizing plans. It SHARES the merge-lock store
    (``<main>/.plan/local/merge-queue.json``, under the ``rate_windows`` key) and
    the same :func:`_locks_core.rmw_json` critical section, but it NEVER shares the
    merge MUTEX: no rate-window action creates, reads, reclaims, or releases
    ``merge.lock``, and none reads or mutates the ``waiting`` FIFO list. Coupling a
    bot's multi-minute cooldown to the merge serializer would stall every
    concurrently-finalizing plan behind a review-bot rate limit.

    ⛔ **The plan id is validated HERE, before any store is touched**, because this
    CLI builds its own argument table and therefore does not inherit the shared
    ``--plan-id`` validator other marketplace scripts get from
    ``input_validation.add_plan_id_arg``. The attempt ledger is keyed by the plan, so
    an empty or malformed id would write its count under a key the ledger reader
    drops — leaving that identity with a cap that never accumulates — and the same
    string is joined onto plan-directory paths by the liveness probe. The check is
    the canonical kebab-case predicate :func:`_locks_core.holder_is_dead` already
    applies to holder values, so one shape governs both.
    """
    plan_id = str(getattr(args, 'plan_id', '') or '')
    if not is_valid_plan_id(plan_id):
        return make_error(
            f'rate-window {args.action} requires a well-formed --plan-id (kebab-case, '
            f'^[a-z][a-z0-9-]*$); got {plan_id!r}. The attempt ledger and the holder '
            'liveness probe both key on it.',
            code=ErrorCode.INVALID_INPUT,
            plan_id=plan_id,
            action=args.action,
        )
    return _RATE_WINDOW_ACTIONS[args.action](args)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> int:
    """Entry point — the merge-lock, FIFO-queue, rate-window and poll-delay verbs."""
    parser = create_workflow_cli(
        description='Unified merge lock: the single main-anchored merge-to-main serializer with a FIFO admission queue',
        epilog="""
Examples:
  merge_lock.py acquire --plan-id EXAMPLE-PLAN
  merge_lock.py acquire --plan-id EXAMPLE-PLAN --wait-seconds 480 [--interval-seconds 15]
  merge_lock.py check --plan-id EXAMPLE-PLAN
  merge_lock.py release --plan-id EXAMPLE-PLAN
  merge_lock.py dequeue --plan-id EXAMPLE-PLAN
  merge_lock.py budget-reclaim --plan-id WAITER-PLAN --hold-start 1699999999.0 --hold-budget-seconds 3600
  merge_lock.py rate-window claim --plan-id EXAMPLE-PLAN --bot-kind coderabbit --pr-number 42 [--window-seconds 5400] [--attempt-cap 10]
  merge_lock.py rate-window check --plan-id EXAMPLE-PLAN --bot-kind coderabbit --pr-number 42
  merge_lock.py rate-window wait --plan-id EXAMPLE-PLAN --bot-kind coderabbit --pr-number 42 [--grace-seconds 60] [--wait-seconds 480] [--interval-seconds 15]
  merge_lock.py rate-window release --plan-id EXAMPLE-PLAN --bot-kind coderabbit
  merge_lock.py poll-delay [--min-seconds 300] [--max-seconds 1200]
  merge_lock.py queue-list
""",
        subcommands=[
            {
                'name': 'acquire',
                'help': (
                    'FIFO-enqueue and atomically acquire the main-anchored merge lock (front-only; '
                    'non-blocking by default; --wait-seconds re-attempts within a bounded wait)'
                ),
                'handler': run_acquire,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Holder source — the plan_id acquiring the lock (mandatory)',
                    },
                    {
                        'flags': ['--wait-seconds'],
                        'dest': 'wait_seconds',
                        'type': float,
                        'default': 0.0,
                        'help': (
                            'Per-call bound in seconds for repeating whole non-waiting attempts until admitted. '
                            f'0 is a single attempt; clamped to {_ACQUIRE_WAIT_CEILING_SECONDS} so the call returns '
                            'before the host ceiling; re-issue the call while timed_out is true (default: 0)'
                        ),
                    },
                    {
                        'flags': ['--interval-seconds'],
                        'dest': 'interval_seconds',
                        'type': float,
                        'default': _DEFAULT_ACQUIRE_WAIT_INTERVAL_SECONDS,
                        'help': (
                            'Seconds between two attempts under --wait-seconds '
                            f'(default: {_DEFAULT_ACQUIRE_WAIT_INTERVAL_SECONDS})'
                        ),
                    },
                    {
                        'flags': ['--no-title-token'],
                        'dest': 'set_title_token',
                        'action': 'store_false',
                        'help': 'Suppress the terminal-title glyph surface (no ⏳/🔒 reaches the title)',
                    },
                ],
            },
            {
                'name': 'check',
                'help': 'Non-blocking read of the current merge-lock holder',
                'handler': run_check,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Querying plan_id (mandatory)',
                    },
                ],
            },
            {
                'name': 'queue-list',
                'help': 'Read-only FIFO admission-queue inspection: ordered entries with per-holder liveness (mutates nothing)',
                'handler': run_queue_list,
                'args': [],
            },
            {
                'name': 'release',
                'help': 'Release the main-anchored merge lock held by --plan-id and dequeue it from the FIFO queue',
                'handler': run_release,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Holder source — the plan_id releasing the lock (mandatory)',
                    },
                    {
                        'flags': ['--require-stale'],
                        'dest': 'require_stale',
                        'action': 'store_true',
                        'help': 'Fail-closed recovery release: remove the lock ONLY when the recorded holder is provably stale (main-anchored verdict); refuse on fresh/unknown',
                    },
                    {
                        'flags': ['--no-title-token'],
                        'dest': 'set_title_token',
                        'action': 'store_false',
                        'help': 'Suppress the terminal-title glyph clear (matches a --no-title-token acquire)',
                    },
                ],
            },
            {
                'name': 'dequeue',
                'help': (
                    'Remove --plan-id from the FIFO admission queue only — never reads, creates or removes '
                    'merge.lock (the refused-acquire cleanup; release would delete a same-plan lock)'
                ),
                'handler': run_dequeue_cli,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'The plan_id whose FIFO entry is removed (mandatory)',
                    },
                ],
            },
            {
                'name': 'budget-reclaim',
                'help': 'Waiter-side budget reclaim: past --hold-budget-seconds since --hold-start, evict ONLY a provably stale holder (refuse on fresh/unknown)',
                'handler': run_budget_reclaim,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Requesting waiter plan_id (mandatory; never force-releases on its own behalf)',
                    },
                    {
                        'flags': ['--hold-start'],
                        'dest': 'hold_start',
                        'type': float,
                        'required': True,
                        'help': 'Wall-clock epoch of the lock acquire the budget is measured against (mandatory)',
                    },
                    {
                        'flags': ['--hold-budget-seconds'],
                        'dest': 'hold_budget_seconds',
                        'type': float,
                        'required': True,
                        'help': 'Hold budget in seconds; elapsed at/past budget arms the stale-holder reclaim (mandatory)',
                    },
                ],
            },
            {
                'name': 'rate-window',
                'help': "Claim / check / wait on / release one review bot's rate window (shares the merge-lock STORE, never the merge MUTEX)",
                'handler': run_rate_window,
                'args': [
                    {
                        'flags': ['action'],
                        'choices': ['claim', 'check', 'wait', 'release'],
                        'help': (
                            'claim (idempotent for the self-holder, capped), check (non-mutating), '
                            'wait (bounded read-only wait until the window has elapsed), or release'
                        ),
                    },
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Claiming plan_id (mandatory)',
                    },
                    {
                        'flags': ['--bot-kind'],
                        'dest': 'bot_kind',
                        'required': True,
                        'help': 'Registry bot_kind whose rate window is claimed (mandatory)',
                    },
                    {
                        'flags': ['--pr-number'],
                        'dest': 'pr_number',
                        'type': int,
                        'default': None,
                        'help': (
                            'PR the window record identifies (required for claim, check and wait; ignored by '
                            'release). It is CLAIM METADATA, not the attempt counter key — the cap is per plan, so '
                            'a replacement PR spends the same budget'
                        ),
                    },
                    {
                        'flags': ['--grace-seconds'],
                        'dest': 'grace_seconds',
                        'type': float,
                        'default': _RATE_WINDOW_WAKE_MARGIN_SECONDS,
                        'help': (
                            'wait only: seconds added to the window expiry to form the wake instant, so the wake '
                            'lands after the expiry rather than on it; an explicit 0 wakes at the expiry '
                            f'(default: {_RATE_WINDOW_WAKE_MARGIN_SECONDS})'
                        ),
                    },
                    {
                        'flags': ['--wait-seconds'],
                        'dest': 'wait_seconds',
                        'type': float,
                        'default': _RATE_WINDOW_WAIT_CEILING_SECONDS,
                        'help': (
                            'wait only: per-call bound in seconds. Clamped to '
                            f'{_RATE_WINDOW_WAIT_CEILING_SECONDS} so the call returns before the host ceiling; '
                            f're-issue the call until timed_out is false (default: {_RATE_WINDOW_WAIT_CEILING_SECONDS})'
                        ),
                    },
                    {
                        'flags': ['--interval-seconds'],
                        'dest': 'interval_seconds',
                        'type': float,
                        'default': _DEFAULT_RATE_WINDOW_WAIT_INTERVAL_SECONDS,
                        'help': (
                            'wait only: seconds between two reads of the claim '
                            f'(default: {_DEFAULT_RATE_WINDOW_WAIT_INTERVAL_SECONDS})'
                        ),
                    },
                    {
                        'flags': ['--window-seconds'],
                        'dest': 'window_seconds',
                        'type': float,
                        'default': _DEFAULT_WINDOW_SECONDS,
                        'help': f'Window length in seconds, from the parsed bot ETA (default: {_DEFAULT_WINDOW_SECONDS})',
                    },
                    {
                        'flags': ['--attempt-cap'],
                        'dest': 'attempt_cap',
                        'type': int,
                        'default': _DEFAULT_RECOVERY_ATTEMPT_CAP,
                        'help': f'Recovery attempts allowed per (bot_kind, plan) before claim refuses (default: {_DEFAULT_RECOVERY_ATTEMPT_CAP})',
                    },
                ],
            },
            {
                'name': 'poll-delay',
                'help': 'Compute a bounded jittered delay in seconds (pure computation; touches no store, no lock, and never sleeps)',
                'handler': run_poll_delay,
                'args': [
                    {
                        'flags': ['--min-seconds'],
                        'dest': 'min_seconds',
                        'type': float,
                        'default': _DEFAULT_POLL_DELAY_MIN_SECONDS,
                        'help': f'Lower bound of the jitter range in seconds (default: {_DEFAULT_POLL_DELAY_MIN_SECONDS})',
                    },
                    {
                        'flags': ['--max-seconds'],
                        'dest': 'max_seconds',
                        'type': float,
                        'default': _DEFAULT_POLL_DELAY_MAX_SECONDS,
                        'help': f'Upper bound of the jitter range in seconds (default: {_DEFAULT_POLL_DELAY_MAX_SECONDS})',
                    },
                ],
            },
        ],
    )
    args = parser.parse_args()
    return print_toon(args.func(args))


if __name__ == '__main__':
    safe_main(main)()
