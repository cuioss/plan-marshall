#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Build-queue slot wrapper for the build execute path (D6).

Provides :func:`build_queue_slot` — a context manager every ``cmd_run`` build
site wraps around its ``execute_direct(...)`` call so that, **only when
``plan_id`` names a real plan** (neither falsy nor the ``NO_PLAN`` sentinel),
the build participates in the machine-global build queue
(``plan-marshall:manage-locks:build_queue``, the bounded-``k``-slot admitter over
the single machine-global ``build-queue.json``).

This is the **in-process** limiter path of the build-execute routing seam: a
build that runs in process — because it was NOT routed to the marshalld daemon
(the project is unregistered, or the daemon is down), or because it is the child
of a daemon job — acquires its slot here, as a slot entry of the machine-global
``build-queue.json``. The daemon's scheduler counts its own jobs apart from these
entries; which builds each of the two counts covers, and what they add up to, is
stated once, in the module docstring of ``manage-locks/scripts/build_queue.py``.
The PROCESS that routed a build to the daemon takes no slot entry: the ``routed``
guard below (and the routing seam returning before it is ever called) keeps it
from taking one beside the job it submitted.

This module is a **pure concurrency limiter**: it admits, waits, and releases
build-queue slots and does nothing else. It writes no terminal-title state.

It owns a SECOND limiter beside the slot: :func:`directory_lock`, the
per-directory build lock. The two answer different questions — the slot is "how
many builds may run on this host", the directory lock is "is a build already
writing THIS directory's ``target/``" — and they are taken in one fixed order,
**directory first, then slot**; that order is what rules out a build process
waiting on a directory while it holds a slot (one bounded daemon/child window is
described in :func:`directory_lock` and in the manage-locks contract), because a
build holding a slot never waits on a directory. The directory lock is taken by
EVERY in-process build, including the plan-less ones the slot path below skips:
the hazard is the shared directory, not the slot budget. Because every in-process
build passes it, the same acquire also applies the run-alone rule of a build called
with ``--no-parallel`` (:func:`_build_directory_state.lone_block`).

The one thing it additionally *reports* is the queue's own ``warnings`` — today,
a surviving per-repo ``build.queue.max_slots`` that has no effect. Each
is surfaced once per invocation, deduplicated by ``code`` across the blocked
re-polls (see :func:`_surface_warnings`), to stderr and to the plan work log. A
warning never blocks, delays, or aborts the build; reporting is not gating.

Behaviour:

* **routed → NO-OP passthrough.** When ``routed`` is true the build already ran
  on (or is being served by) the marshalld daemon, whose scheduler counts it as
  one of its jobs and whose child takes the slot entry itself. An entry of the
  routing process would count the same build a second time among the in-process
  builds, so the context manager yields immediately without touching the queue.
* **No plan_id → NO-OP passthrough.** When ``names_real_plan(plan_id)`` is false
  the context manager yields immediately and does nothing else. A build invoked
  without a plan (ad-hoc CLI run, the standalone ``run`` subcommand) therefore
  runs completely unchanged — this is the critical backward-compatibility
  guarantee, and enrolling those builds in the shared queue would serialize work
  that has always run free.
* **plan_id set → acquire / wait / release.** On entry it calls ``build_queue
  acquire``. On ``admitted`` it yields so the caller runs the build. On
  ``blocked`` it sleeps ``_WAIT_SECONDS`` and re-polls ``acquire`` WITHOUT
  releasing first, up to ``build.queue.max_retries`` (default 10 from
  marshal.json). Every re-poll carries the SAME per-invocation token, and the
  queue matches by token, so this build KEEPS its FIFO position across retries
  rather than being shuffled to the back — and a second concurrent build of the
  same plan is a second entry rather than a second claimant on this one. Whether
  the slot is admitted or the retries are exhausted, the held / queued admission
  id is ALWAYS released in a ``finally`` block, so the queue never leaks a slot or
  a waiting entry.
* **Retries exhausted → BuildQueueTimeout.** When the build is still blocked
  after the final retry the queued id is released (cleanup) and
  :class:`BuildQueueTimeout` is raised, carrying a structured "try again later"
  message the build site turns into an error result without running the build.

The queue ``acquire`` / ``release`` calls are NOT best-effort: an ``acquire``
that cannot reach the queue is a hard failure (the build must not silently
bypass the concurrency limiter), and a ``release`` failure is logged but cannot
itself abort an already-finished build.

The queue primitive ``manage-locks/scripts/build_queue.py`` is NOT an
executor-registered notation — like its sibling ``merge_lock.py`` it is loaded
by FILE PATH and its ``run_acquire`` / ``run_release`` handlers are called
in-process with an ``argparse.Namespace``. This mirrors
``integrate_into_main.py``'s ``_load_merge_lock`` pattern (the single owner of
the lock logic is reused, never re-implemented or shelled out to).
"""

from __future__ import annotations

import importlib.util
import logging
import os
import sys
import time
import uuid
from argparse import Namespace
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _build_directory_state import WAITS_FOR_DIRECTORY, WAITS_FOR_NO_PARALLEL, MachineBuild
from _build_memory import WAITS_FOR_MEMORY, describe_amounts
from file_ops import get_marshal_path, read_json
from marketplace_bundles import resolve_sibling_skill_path
from marketplace_paths import NO_PLAN_SENTINEL, names_real_plan
from plan_logging import log_entry

logger = logging.getLogger(__name__)

# build_queue.py lives in the sibling manage-locks skill. Reached through the
# shared flat-aware join, so a flat install answers
# ``skills/plan-marshall-manage-locks/…`` where the bare join named a path that
# does not exist: the SINGLE owner of the queue logic is reused by file-path
# import, mirroring integrate_into_main._load_merge_lock.
_THIS_DIR = Path(__file__).resolve().parent
_BUILD_QUEUE_PATH = resolve_sibling_skill_path(
    Path(__file__), 'plan-marshall', 'skills/manage-locks/scripts/build_queue.py'
)

BUILD_QUEUE_MODULE = _BUILD_QUEUE_PATH.stem
"""Name of that module, for whoever asks which code runs here without loading it."""

# Seconds to sleep between blocked-acquire retries. A module constant (not a
# parameter) so unit tests can monkeypatch it to 0 — the build wrapper never
# needs to vary the wait interval per invocation.
_WAIT_SECONDS = 60

_DEFAULT_MAX_RETRIES = 10

# Re-poll interval and default wait bound for the PER-DIRECTORY lock. The bound
# is generous on purpose: the standing rule is "queue, never reject", so an error
# is allowed only when a wait bound runs out, and a normal build of one directory
# is over well inside half an hour.
_DIRECTORY_POLL_SECONDS = 5
_DIRECTORY_WAIT_SECONDS = 1800

LONGEST_WAIT_BEFORE_BUILD_SECONDS = (
    _DIRECTORY_WAIT_SECONDS + _DIRECTORY_POLL_SECONDS + _WAIT_SECONDS * _DEFAULT_MAX_RETRIES
)
"""The longest a build waits before its tool starts, under the default retry count.

The wait for the directory, which the wait for a build that runs alone shares, plus
one poll past its bound, plus the wait for a slot. None of it counts against the
build's own limit, which starts with the tool. The build server times a job from
the start of its child and adds this figure to its limit for that reason.
"""

# Lazily-imported build_queue module (file-path import; see _load_build_queue).
_build_queue_mod: Any = None


# Sibling-skill ``scripts`` dirs that ``build_queue.py`` imports transitively
# (``_locks_core`` from manage-locks, ``file_ops`` from tools-file-ops,
# ``triage_helpers`` from script-shared/scripts/workflow, ``_machine_config``
# from this file's OWN dir; ``marketplace_paths`` lives in script-shared/scripts).
# A file-path import does not inherit the importing skill's PYTHONPATH for these
# transitive imports, so they are ensured on ``sys.path`` before the exec —
# the build subprocess's executor PYTHONPATH does not include manage-locks.
_BUILD_QUEUE_DEP_DIRS: tuple[Path, ...] = (
    _BUILD_QUEUE_PATH.parent,  # manage-locks/scripts
    resolve_sibling_skill_path(Path(__file__), 'plan-marshall', 'skills/tools-file-ops/scripts'),  # file_ops
    _THIS_DIR.parent / 'workflow',  # triage_helpers
    _THIS_DIR.parent,  # marketplace_paths, toon_parser
    _THIS_DIR,  # _machine_config (the machine-global cap resolver)
)


def _load_build_queue() -> Any:
    """Import the sibling ``build_queue.py`` by file path (cached).

    Mirrors ``integrate_into_main._load_merge_lock`` — the queue primitive is NOT
    an executor-registered notation, so it is reused as the single owner of the
    queue logic via an in-process file-path import rather than a subprocess. The
    sibling-skill ``scripts`` dirs ``build_queue.py`` imports transitively are
    ensured on ``sys.path`` first, since a file-path import does not carry them.
    """
    global _build_queue_mod
    if _build_queue_mod is not None:
        return _build_queue_mod
    for dep_dir in _BUILD_QUEUE_DEP_DIRS:
        dep_str = str(dep_dir)
        if dep_dir.is_dir() and dep_str not in sys.path:
            sys.path.insert(0, dep_str)
    spec = importlib.util.spec_from_file_location(BUILD_QUEUE_MODULE, _BUILD_QUEUE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load build_queue from {_BUILD_QUEUE_PATH}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _build_queue_mod = module
    return module


class BuildQueueTimeout(RuntimeError):
    """Raised when a build cannot acquire a slot within ``max_retries`` polls.

    Carries the plan_id, the exhausted retry count, and a "try again later"
    message the build site renders into a structured error result instead of
    running the build.
    """

    def __init__(self, plan_id: str, max_retries: int) -> None:
        self.plan_id = plan_id
        self.max_retries = max_retries
        super().__init__(f'build queue saturated for plan {plan_id!r} after {max_retries} retries — try again later')


class BuildQueueUnavailable(RuntimeError):
    """Raised when the build queue answers an error instead of an admission.

    The counterpart of :class:`BuildQueueTimeout` for the other failure: the queue
    was reachable but could not be read, so no slot decision exists. Carries the
    plan id and the acquire's own error text, so the build site renders a named
    fault instead of letting a bare exception escape as a crash.
    """

    def __init__(self, plan_id: str, error: str) -> None:
        self.plan_id = plan_id
        self.error = error
        super().__init__(f'build queue unavailable for plan {plan_id!r}: {error}')


def _resolve_max_retries() -> int:
    """Read ``build.queue.max_retries`` from marshal.json, defaulting to 10.

    A missing file, missing ``build`` block, missing ``queue`` block, missing
    ``max_retries`` key, or a non-positive / non-integer value all degrade to the
    conservative default so a misconfigured queue still bounds the wait loop
    rather than spinning forever. A ``bool`` is rejected although it is an
    ``int`` subclass, so ``true`` never becomes a retry budget of 1.

    Unlike the slot CAP — which is machine-global, because every caller contends
    for one shared slot budget — ``max_retries`` stays a per-repo
    ``marshal.json`` key: it bounds only THIS caller's own wait loop and is
    never evaluated against another caller's entries.
    """
    config = read_json(get_marshal_path(), default={})
    if not isinstance(config, dict):
        return _DEFAULT_MAX_RETRIES
    build = config.get('build')
    if not isinstance(build, dict):
        return _DEFAULT_MAX_RETRIES
    block = build.get('queue')
    if not isinstance(block, dict):
        return _DEFAULT_MAX_RETRIES
    raw = block.get('max_retries')
    if isinstance(raw, bool) or not isinstance(raw, int):
        return _DEFAULT_MAX_RETRIES
    return raw if raw > 0 else _DEFAULT_MAX_RETRIES


def _acquire(plan_id: str, token: str | None = None) -> dict[str, Any]:
    """Call ``build_queue.run_acquire`` in-process and return its result dict.

    ``token`` is this build INVOCATION's identity. It is passed on every re-poll
    so the queue keeps this build's own FIFO place, and so a second concurrent
    build of the same plan is a second entry instead of inheriting this one's
    slot. The entry also names this process, so the slot of a build that was
    killed does not outlive it.

    Any exception from the queue handler (file-path import failure, I/O error in
    the read-modify-write) degrades to a ``status: error`` dict so the caller can
    branch on ``status`` — an acquire that cannot reach the queue is a hard
    failure the wait loop turns into a raise, never a silent bypass.
    """
    try:
        bq = _load_build_queue()
        result = bq.run_acquire(Namespace(plan_id=plan_id, token=token, pid=os.getpid()))
    except Exception as exc:  # surface as a structured error dict
        return {'status': 'error', 'error': f'acquire failed: {exc}'}
    return result if isinstance(result, dict) else {'status': 'error', 'error': 'non-dict acquire result'}


def _surface_warnings(result: dict[str, Any], plan_id: str, seen: set[str]) -> None:
    """Surface each new ``acquire`` warning to stderr and the plan work log.

    Emission mirrors ``_build_execute_factory._record_resolution``: stderr
    unconditionally (the only sink a build subprocess has without a configured
    logging handler — a ``logger.warning`` call here would be discarded), and the
    plan's captured work log at ``WARNING`` when ``plan_id`` names a real plan.

    **Deduplicated by ``code``, not by message.** ``seen`` is created once per
    :func:`build_queue_slot` invocation and threaded through every re-poll, so a
    build that blocks and re-polls N times reports the demoted-key warning ONCE
    rather than N+1 times. The code is the stable identity for this: a message
    embeds the live cap resolution, so two messages for one condition can differ
    in text while naming the same problem, and deduplicating on text would let
    the queue spam a blocked build.

    A warning is a report, never a verdict: nothing here blocks, delays, or
    aborts the build. Malformed entries are skipped rather than raised on,
    because a queue result that fails to describe itself must not take down a
    build that was legitimately admitted.

    Args:
        result: The ``acquire`` result dict.
        plan_id: The acquiring plan. The ``names_real_plan`` test below is
            redundant at the sole call site — :func:`build_queue_slot` already
            returned early for a plan-less build — and is kept so the emitter
            owns its own precondition rather than inheriting it from a caller.
        seen: Codes already surfaced during this invocation; mutated in place.
    """
    for warning in result.get('warnings') or []:
        if not isinstance(warning, dict):
            continue
        code = warning.get('code')
        message = warning.get('message')
        if not isinstance(code, str) or not isinstance(message, str) or code in seen:
            continue
        seen.add(code)
        line = f'[BUILD-QUEUE] {message}'
        # The stderr sink is best-effort BY CONTRACT (see the docstring above): a
        # report must never take down a build that was legitimately admitted. The
        # guard is load-bearing at BOTH ``_wait_for_admission`` call sites, which
        # run with an entry already on the machine-global build-queue.json: a
        # raising ``print`` (closed/full stderr, a broken pipe) must not turn a
        # legitimate admission into a failed build.
        #
        # Scoped to ``Exception``, deliberately NOT ``BaseException``: a
        # ``KeyboardInterrupt`` raised while writing a warning must still abort
        # the build, and swallowing it here would make an interrupt during
        # warning output silently unkillable.
        #
        # That scope does NOT leave the slot leaking, and the two concerns are
        # distinct: a ``BaseException`` from here propagates into
        # ``_wait_for_admission``'s ``except BaseException`` arm, which RELEASES
        # the admitted-or-queued id and RE-RAISES. Releasing is not swallowing —
        # the interrupt stays fatal, and the host's shared slot budget stays
        # whole. Do NOT widen this guard to ``BaseException`` to "also handle"
        # the leak: that swallow is what would make an interrupt unkillable, and
        # the cleanup scope already covers it.
        #
        # The asymmetry with the ``log_entry`` call below is intentional and must
        # not be "tidied" into a shared wrapper: ``plan_logging.log_entry``
        # already swallows its own exceptions internally, so a second guard round
        # it would be dead code.
        try:
            print(line, file=sys.stderr)
        except Exception:
            pass
        if names_real_plan(plan_id):
            log_entry('work', plan_id, 'WARNING', line)


def _release(plan_id: str, admission_id: str) -> None:
    """Best-effort release of ``admission_id`` (logged, never raised).

    Release is idempotent at the queue (a not-present id is a no-op success), so
    releasing a blocked or already-released id is benign. A release that fails is
    logged at WARNING — the build has already finished, so a release failure
    cannot abort it.
    """
    result = _release_raw(plan_id, admission_id)
    if result.get('status') != 'success':
        logger.warning(
            'build_queue release failed for %s (id=%s): %s',
            plan_id,
            admission_id,
            result.get('error', 'unknown'),
        )


def _release_raw(plan_id: str, admission_id: str) -> dict[str, Any]:
    """Raw ``build_queue.run_release`` call (separated so tests can assert on it)."""
    try:
        bq = _load_build_queue()
        result = bq.run_release(Namespace(plan_id=plan_id, id=admission_id))
    except Exception as exc:  # surface as a structured error dict
        return {'status': 'error', 'error': f'release failed: {exc}'}
    return result if isinstance(result, dict) else {'status': 'error', 'error': 'non-dict release result'}


def _wait_for_admission(plan_id: str, max_retries: int, token: str) -> str:
    """Acquire a slot, polling while blocked, and return the admitted id.

    ``token`` is this invocation's identity, passed on EVERY re-poll WITHOUT
    releasing first: the queue matches the entry by token, so this build keeps
    its FIFO position in place. A tokenless caller would fall back to the plan id,
    the queue's own idempotence rule, but the wrapper always mints one, so two
    concurrent builds of one plan never share a slot. The poll re-acquires in
    place rather than releasing-then-re-acquiring, which would push the plan to
    the back of the waiting queue on each poll and defeat FIFO; that release is
    therefore absent from the loop. Raises
    :class:`BuildQueueTimeout` when still blocked after ``max_retries`` re-polls
    (the final queued id IS released first, as cleanup, so an exhausted plan does
    not leak a waiting entry), and :class:`BuildQueueUnavailable` when the queue
    answers an error instead of an admission.

    Each ``acquire`` result's ``warnings`` are surfaced through
    :func:`_surface_warnings`, deduplicated by ``code`` across every re-poll via
    the ``seen`` set created here — so the whole wait reports a given condition
    once, not once per poll.

    From the moment the first ``acquire`` commits an entry, EVERY non-return exit
    releases that entry and re-raises — the pre-loop warning surfacing included,
    since it runs before :func:`build_queue_slot` establishes its release
    ``finally`` and a leaked machine-global entry never self-heals. Releasing is
    not swallowing: a ``KeyboardInterrupt`` still propagates and still aborts the
    build.
    """
    seen: set[str] = set()
    result = _acquire(plan_id, token)
    if result.get('status') != 'success':
        # acquire is NOT best-effort: a queue we cannot reach is a hard failure.
        raise BuildQueueUnavailable(plan_id, str(result.get('error')))

    # Read the id FIRST, before anything else can raise. The acquire above has
    # already committed an entry to the machine-global queue, so from this point
    # every non-return exit needs an id to release — and the read itself is the
    # one step that cannot be covered, because a result carrying no ``id`` leaves
    # nothing to release in the first place.
    admission_id = str(result['id'])

    # The cleanup scope opens HERE, not after the admitted-return decision, and
    # that placement is the whole point: ``_surface_warnings`` and the
    # ``admission`` read below run with an entry already on the machine-global
    # ``build-queue.json``, outside ``build_queue_slot``'s release ``finally``
    # (which is only established once this function has RETURNED). A
    # ``BaseException`` escaping either of them with the scope opened later left
    # an ADMITTED entry with no release path in scope — permanently shrinking
    # every caller's admission capacity on the host, since nothing self-heals it.
    #
    # The same scope covers the poll loop below, where ``admission_id`` is a
    # QUEUED waiting entry rather than a held slot: a hard acquire failure, retry
    # exhaustion, or an interrupt during ``time.sleep`` must release the queued
    # id or the waiting entry leaks. ``BaseException`` so cleanup also runs on
    # ``KeyboardInterrupt`` / ``SystemExit`` — the handler RELEASES and RE-RAISES
    # and never swallows, so an interrupt stays fatal.
    #
    # Both ``return admission_id`` statements are INSIDE this try deliberately: a
    # ``return`` bypasses the handler, so a live held slot is still never
    # released here (its release is owned by ``build_queue_slot``'s ``finally``).
    try:
        _surface_warnings(result, plan_id, seen)
        if result.get('admission') == 'admitted':
            return admission_id

        for _ in range(max_retries):
            time.sleep(_WAIT_SECONDS)
            # Re-poll WITHOUT releasing — the queue matches this invocation by its
            # own token, so the waiting entry keeps its FIFO position in place
            # instead of being shuffled to the back on each retry.
            result = _acquire(plan_id, token)
            if result.get('status') != 'success':
                raise BuildQueueUnavailable(plan_id, str(result.get('error')))
            _surface_warnings(result, plan_id, seen)
            admission_id = str(result['id'])
            if result.get('admission') == 'admitted':
                return admission_id

        # Retries exhausted while still blocked — fail (the queued id is released
        # by the handler below as cleanup, so an exhausted plan does not leak a
        # waiting entry).
        raise BuildQueueTimeout(plan_id, max_retries)
    except BaseException:
        _release(plan_id, admission_id)
        raise


@contextmanager
def build_queue_slot(plan_id: str | None, *, routed: bool = False, token: str = '') -> Iterator[None]:
    """Context manager wrapping a build in the machine-global build queue.

    When ``routed`` is true this is a pure no-op passthrough — the build was
    routed to the marshalld daemon, whose SCHEDULER holds the machine-global slot
    for it, so acquiring a fallback slot here would stack a second slot on the
    same build (the no-stacking guard). When ``plan_id`` does not name a real plan
    this is likewise a no-op passthrough for the SLOT — the body runs with no
    slot interaction (the backward-compatibility guarantee for plan-less builds).
    It is not a no-op for the per-directory lock: that is taken by
    :func:`directory_lock` around this context manager, for every in-process build
    regardless of plan. When ``plan_id`` names a REAL plan and the build was
    NOT routed, the body runs only after a slot is admitted on the shared
    machine-global ``build-queue.json``; the slot is released in a ``finally``
    regardless of how the body exits.

    Args:
        plan_id: The plan acquiring a slot; anything :func:`names_real_plan`
            rejects is a plan-less no-op.
        routed: When true, the build is served by the daemon — take no fallback
            slot (the explicit no-stacking guard).
        token: What the slot entry of this build is matched by: the ticket of the
            build's :class:`DirectoryLease`, so that a reader of the queue file knows
            which build waits for the slot. One is made when it is omitted.

    Raises:
        BuildQueueTimeout: when no slot is admitted within ``max_retries``.
        BuildQueueUnavailable: when the queue answers an error instead of an
            admission, so no slot decision exists at all.
    """
    if routed or not names_real_plan(plan_id):
        yield
        return
    assert plan_id is not None  # names_real_plan() rejects None

    max_retries = _resolve_max_retries()
    admission_id = _wait_for_admission(plan_id, max_retries, token or uuid.uuid4().hex)

    try:
        yield
    finally:
        _release(plan_id, admission_id)


# ---------------------------------------------------------------------------
# Per-directory lock
# ---------------------------------------------------------------------------


class DirectoryBusy(RuntimeError):
    """Raised when a build may not start before its wait bound ends.

    Carries the identifying facts of the build it waited for, so the caller can name
    WHO is in the way, what it is running and for how long — a bare "busy" would
    leave an operator with nothing to act on. ``reason`` says why it was in the way:
    it held the directory, it runs alone on the machine, or the waiting build asked to
    run alone (the ``WAITS_*`` values of :mod:`_build_directory_state`).
    """

    def __init__(
        self, directory: str, holder: dict[str, Any], waited_seconds: float, reason: str = WAITS_FOR_DIRECTORY
    ) -> None:
        self.directory = directory
        self.reason = reason or WAITS_FOR_DIRECTORY
        self.holder_plan_id = str(holder.get('plan_id') or NO_PLAN_SENTINEL)
        self.holder_command = str(holder.get('command') or '')
        self.holder_pid = holder.get('pid')
        self.holder_seconds = int(float(holder.get('held_seconds') or 0))
        self.holder_job_id = str(holder.get('job_id') or '')
        waited = f'waited {int(waited_seconds)}s'
        if self.reason == WAITS_FOR_DIRECTORY:
            message = (
                f'directory {directory} is busy: held by {self.holder_plan_id} '
                f'(pid {self.holder_pid}) for {self.holder_seconds}s running {self.holder_command!r}; {waited}'
            )
        else:
            does = 'is running' if holder.get('running') else 'waits to run'
            message = (
                f'the build of {directory} did not start: {describe_lone_wait(self.reason, holder)} '
                f'and {does} {self.holder_command!r}; {waited}'
            )
        super().__init__(message)


def describe_lone_wait(reason: str, blocker: dict[str, Any]) -> str:
    """Say which build the run-alone rule makes this one wait for, without its command.

    Args:
        reason: ``no_parallel`` or ``run_alone``.
        blocker: The ``waiting_on`` view of the acquire (already made safe to print).
    """
    job = f'job {blocker.get("job_id")}, ' if blocker.get('job_id') else ''
    who = f'build {blocker.get("plan_id") or NO_PLAN_SENTINEL} ({job}pid {blocker.get("pid")})'
    if reason == WAITS_FOR_NO_PARALLEL:
        return f'{who} runs alone on this machine (--no-parallel)'
    return f'this build runs alone (--no-parallel) and {who} goes first'


def describe_memory_wait(memory: Any) -> str:
    """Say how much memory is available and how much a build needs before it starts.

    Args:
        memory: The ``memory`` field of the acquire (``available_mb``, ``required_mb``).
    """
    return f'{describe_amounts(memory)} while another build runs or waits ahead'


class DirectoryLockUnavailable(RuntimeError):
    """Raised when the per-directory lock answers an error instead of a decision.

    The counterpart of :class:`DirectoryBusy` for the other failure: the lock was
    asked and could not answer, so the build has neither a granted lease nor a
    named holder. Carries the canonicalised directory and the acquire's own error
    text so the build site can render a named fault.
    """

    def __init__(self, directory: str, error: str) -> None:
        self.directory = directory
        self.error = error
        super().__init__(f'directory lock unavailable for {directory!r}: {error}')


@dataclass(frozen=True)
class DirectoryLease:
    """The lease a build holds on its directory for the whole build.

    Attributes:
        waited_seconds: How long this build waited for the directory before it
            was admitted — ``0`` when it was free. The build reports it so a
            serialised run is visible as serialised rather than merely slow.
        ticket: What the lock record of this build is matched by.
    """

    waited_seconds: float
    ticket: str = ''


def _directory_acquire(directory: str, plan_id: str, command: str, ticket: str, **build: Any) -> dict[str, Any]:
    """Call ``build_queue.run_directory_acquire`` in-process (separated for tests).

    ``build`` carries what else the record states about the build: ``no_parallel``,
    ``job_id``, ``notation``, ``build_timeout_seconds`` and ``variant``. The record
    names this process by its pid and the time it started.
    """
    try:
        bq = _load_build_queue()
        result = bq.run_directory_acquire(
            Namespace(directory=directory, plan_id=plan_id, command=command, pid=os.getpid(), ticket=ticket, **build)
        )
    except Exception as exc:  # surface as a structured error dict
        return {'status': 'error', 'error': f'directory acquire failed: {exc}'}
    return result if isinstance(result, dict) else {'status': 'error', 'error': 'non-dict directory result'}


_SERVER_GUARD_SECONDS = 0.25
"""How long the daemon waits for the guard of the queue file.

It answers its requests on the same thread, and a client gives up after a few seconds."""


def exchange_server_jobs(update: Callable[[list[MachineBuild]], list[dict[str, Any]]]) -> None:
    """Publish this daemon's jobs through ``build_queue.exchange_server_jobs``.

    The daemon reaches the queue file through the same loaded module the build wrapper
    uses, so the file keeps one writer.

    Raises:
        TimeoutError: when the guard is not free within :data:`_SERVER_GUARD_SECONDS`.
    """
    _load_build_queue().exchange_server_jobs(os.getpid(), update, guard_timeout=_SERVER_GUARD_SECONDS)


def _announce(line: str) -> None:
    """Print one line to stderr; a sink that fails never fails the build."""
    try:
        print(line, file=sys.stderr, flush=True)
    except Exception:  # a note is a report, never a reason to stop a build
        pass


def _directory_release(directory: str, ticket: str) -> None:
    """Best-effort release of the directory lease (logged, never raised)."""
    try:
        bq = _load_build_queue()
        result = bq.run_directory_release(Namespace(directory=directory, ticket=ticket))
    except Exception as exc:  # a finished build must not fail on its release
        logger.warning('directory release failed for %s (ticket=%s): %s', directory, ticket, exc)
        return
    if isinstance(result, dict) and result.get('status') != 'success':
        logger.warning('directory release failed for %s (ticket=%s): %s', directory, ticket, result.get('error'))


@contextmanager
def directory_lock(
    directory: str,
    *,
    plan_id: str | None = None,
    command: str = '',
    timeout_seconds: float | None = None,
    no_parallel: bool = False,
    job_id: str = '',
    notation: str = '',
    build_timeout_seconds: int | None = None,
    variant: str = '',
) -> Iterator[DirectoryLease]:
    """Hold the per-directory build lock for the whole wrapped build.

    One build per directory at a time, on BOTH paths: an in-process build and the
    daemon child that re-runs this same leg block each other, because they take
    this same lock. The lock is SEPARATE from the slot and a plan-less build
    (``NO_PLAN``, which every ``--project-dir`` lane build is) takes it too — the
    hazard is the shared ``target/``, not the slot budget.

    Waiting is a FIFO queue, re-polled. The build runs only once the directory is
    free; if the wait bound runs out it does NOT run, and
    :class:`DirectoryBusy` names the holder — the build never runs concurrently
    and never passes silently.

    Lock order: this is taken BEFORE the build-queue slot, everywhere, so no build
    process ever waits for a directory while holding a slot. The ONE bounded
    exception is the daemon/child pair: the daemon spends a machine slot at
    admission and its child takes this lock a moment later, so an in-process build
    that claims the directory in between makes the child wait with that slot spent.
    Whichever budget lapses first closes it — the in-process build's slot retries or
    this build's directory-wait bound — so the pair stalls (bounded) rather than
    deadlocking.

    The same acquire applies the run-alone rule of the whole machine: a build with
    ``no_parallel`` starts only when no other build runs, and every build waits while
    one that runs alone runs or is ahead. Both waits share the one wait bound and
    neither is part of the build's own timeout, which starts with the build.

    The acquire also holds a build back while the machine is short of memory and another
    build runs (``_build_memory``). That wait shares the bound too, but it never fails the
    build: when the bound ends on memory alone, the build starts.

    Args:
        directory: The build's working directory (canonicalised here, so two
            spellings of one worktree are one key).
        plan_id: The build's plan id — the ``NO_PLAN`` sentinel for a plan-less
            build — reported to the next waiter as the holder's identity.
        command: The build command, reported to the next waiter.
        timeout_seconds: The wait bound; the module default when omitted.
        no_parallel: Whether the build runs alone on the machine.
        job_id: The build server job this process is the child of, or empty.
        notation: The executor notation of the build tool, recorded so that the view of
            the queue can estimate the build.
        build_timeout_seconds: The build's own timeout, recorded for the same view. It
            is not ``timeout_seconds``, which bounds the wait before the build.
        variant: The working directory and environment the durations of the build are
            kept under (``_build_server_protocol.CommandDescription.variant``),
            recorded for the same view.

    Raises:
        DirectoryBusy: when the bound runs out and the build still may not start; it
            names the build that was in the way.
        DirectoryLockUnavailable: when the lock answers an error instead of a
            decision, so the build has neither a lease nor a named holder.
    """
    key = str(Path(directory).resolve())
    identity = plan_id if names_real_plan(plan_id) else NO_PLAN_SENTINEL
    ticket = uuid.uuid4().hex
    bound = _DIRECTORY_WAIT_SECONDS if timeout_seconds is None else timeout_seconds
    started = time.monotonic()
    announced = ''

    # The ticket is committed to the queue by the FIRST acquire attempt, so from
    # then on every non-admitted exit must drop it again — including a
    # BaseException (a harness reap lands as one). A leaked waiter holds a place in
    # the directory's FIFO with a live pid, so a leak would pin the directory for
    # everyone until the process dies. Releasing here is the guarantee; the
    # age-based reclaim in `build_queue` is the backstop.
    ignore_memory = False
    try:
        while True:
            result = _directory_acquire(
                key,
                identity,
                command,
                ticket,
                no_parallel=no_parallel,
                job_id=job_id,
                notation=notation,
                build_timeout_seconds=build_timeout_seconds,
                variant=variant,
                ignore_memory=ignore_memory,
            )
            if result.get('status') != 'success':
                raise DirectoryLockUnavailable(key, str(result.get('error')))
            if result.get('admission') == 'admitted':
                break
            waiting_on = result.get('waiting_on') or {}
            reason = str(result.get('waiting_reason') or WAITS_FOR_DIRECTORY)
            waited = time.monotonic() - started
            if reason == WAITS_FOR_MEMORY:
                if waited >= bound:
                    # Memory alone never fails a build: it asks once more without the rule,
                    # and whatever else holds it back then is the reason it does not start.
                    _announce('[BUILD-QUEUE] the wait for memory ran out; the build starts without it')
                    ignore_memory = True
                    continue
                if announced != WAITS_FOR_MEMORY:
                    # The available amount changes at every ask, so the wait is said once.
                    _announce(f'[BUILD-QUEUE] waiting ({reason}): {describe_memory_wait(result.get("memory"))}')
                    announced = WAITS_FOR_MEMORY
                time.sleep(_DIRECTORY_POLL_SECONDS)
                continue
            if waited >= bound:
                raise DirectoryBusy(key, waiting_on, waited, reason)
            if reason != WAITS_FOR_DIRECTORY:
                # The caller sees nothing else until the build ends, so each build it
                # waits for under the run-alone rule is named once.
                note = describe_lone_wait(reason, waiting_on)
                if note != announced:
                    _announce(f'[BUILD-QUEUE] waiting ({reason}): {note}')
                    announced = note
            time.sleep(_DIRECTORY_POLL_SECONDS)
    except BaseException:
        _directory_release(key, ticket)
        raise

    with_lease = DirectoryLease(waited_seconds=round(time.monotonic() - started, 3), ticket=ticket)
    try:
        yield with_lease
    finally:
        _directory_release(key, ticket)
