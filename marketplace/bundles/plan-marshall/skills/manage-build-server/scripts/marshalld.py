#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""marshalld — the plan-marshall build-server daemon.

``marshalld`` is a machine-global, double-forked (ppid=1) asyncio daemon on a
Unix domain socket that owns build-class work for every registered plan-marshall
project on the host. It ties together the four cores:

* the VERIFIER (:mod:`_marshalld_verifier`, S1/S2) — every submit is verified
  positionally against the project's registration before it can run;
* the SCHEDULER (:mod:`_marshalld_scheduler`) — bounded ``max_slots`` admission
  with per-project round-robin fairness and idempotent-submit attach;
* the SUPERVISOR (:mod:`_marshalld_supervisor`) — one clean-env subprocess per
  job with liveness tracking, a per-job log written INSIDE the submitting project's
  tree, and ``success|failure|timeout|killed`` classification;
* the JOURNAL (:mod:`_marshalld_journal`) — durable specs/results with bounded
  retention and restart replay.

Beside them the HISTORY (:mod:`_marshalld_history`) keeps how long each build took,
and the VIEW (:mod:`_marshalld_queue_view`) makes the expected starts and ends of the
builds from it.

The daemon answers these ops over length-prefixed JSON frames: ``ping`` (identity
handshake, which also reports the slot cap the daemon is applying AND where that
value came from), ``submit`` (verify → schedule → journal, re-resolving the cap so
an operator's ``config set`` takes effect without a restart), ``wait``
(server-side bounded long-poll returning a terminal result OR a live
running-status TOON on bound expiry), ``queue`` (every build of the machine in
expected start order, read-only), ``cancel`` (end one job, never the server), and
``upgrade`` and ``handover`` (accept an upgrade while builds run, and hand the queue
to the next server when they have ended; both name only the process that carries the
upgrade out, never a path or a command). The socket is ``0600`` inside a ``0700``
directory; a stale socket is taken over only after liveness-probing the previous
pidfile.

The OS-level helpers (:func:`double_fork`, :func:`pid_alive`,
:func:`stale_socket_takeover`, :func:`rotate_log`) and the request dispatch
(:meth:`Daemon.handle_request`) are separable so they are unit-testable without
standing up the full socket server.

Usage:
    python3 .plan/execute-script.py plan-marshall:manage-build-server:marshalld run
    python3 .plan/execute-script.py plan-marshall:manage-build-server:marshalld run --foreground
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import math
import os
import signal
import sys
import time
from pathlib import Path
from typing import Any

import _marshalld_supervisor
from _build_directory_state import (
    PID_STARTED_FIELD,
    WAITS_FOR_DIRECTORY,
    WAITS_FOR_SLOT,
    MachineBuild,
    child_record,
    held_directories,
    lone_block,
    lone_reason,
    machine_builds,
    process_identity,
    record_is_live,
    slot_of,
    slots_of_unlisted_builds,
)
from _build_directory_state import pid_alive as _shared_pid_alive
from _build_memory import (
    WAITS_FOR_FIELD,
    WAITS_FOR_MEMORY,
    MemoryRule,
    MemoryShortage,
    memory_rule,
    memory_shortage,
)
from _build_queue_slot import LONGEST_WAIT_BEFORE_BUILD_SECONDS, exchange_server_jobs
from _build_server_handover import (
    HANDOVER_FILENAME,
    HANDOVER_SUBMIT_FLAG,
    REASON_HANDOVER_VOID,
    REFUSE_HANDOVER,
    REFUSE_SUBMIT_TOO_OLD,
    STATE_HANDED_OVER,
    UnreadableHandover,
    announce_handover,
    clear_handover,
    forget_waiting_jobs,
    handover_remains,
    mark_served,
    mark_taken,
    may_be_taken,
    note_taken_jobs,
    open_handover,
    read_handover,
    void_handover,
    waiting_jobs,
)
from _build_server_protocol import (
    CANCEL_FORCIBLE,
    JOB_TIME_FIELDS,
    JOB_VIEW_FIELDS,
    NOT_AVAILABLE,
    NOT_REPORTED,
    REASON_CANCELLED,
    REASON_NOT_TAKEN_OVER,
    REFUSE_IN_PROCESS_BUILD,
    REFUSE_OTHER_TREE,
    REFUSE_SEVERAL_SUBMITS,
    STATUS_KILLED,
    STATUS_NOT_FOUND,
    STATUS_QUEUED,
    STATUS_REFUSED,
    STATUS_RUNNING,
    STATUS_SUCCESS,
    TERMINAL_STATUSES,
    TIMEOUT_SOURCE_DAEMON_DEFAULT,
    TIMEOUT_SOURCE_EXPLICIT,
    FrameError,
    JobSpec,
    describe_command,
    read_frame,
    status_payload,
    write_frame,
)
from _build_server_registry import canonicalize_root, find_project_for_root, read_registry
from _machine_config import SOURCE_MACHINE_CONFIG, CapResolution, report_safe, resolve_max_slots
from _marshalld_audit import InteractionAudit
from _marshalld_code import code_digest, code_directories
from _marshalld_history import BuildHistory, Estimate, samples_from_records, seconds_built
from _marshalld_journal import Journal
from _marshalld_orphans import end_builds_left_behind
from _marshalld_queue_view import (
    ROUTE_IN_PROCESS,
    ROUTE_SERVER,
    Pause,
    ViewedBuild,
    lone_build_state,
    outside_wait_cause,
    queue_rows,
    seconds_of,
)
from _marshalld_scheduler import JobEntry, Scheduler
from _marshalld_submits import AnsweredSubmits, may_be_forgotten
from _marshalld_supervisor import (
    REASON_DAEMON_SHUTDOWN,
    JobLogUnavailable,
    JobProgress,
    job_log_dir,
    log_file_failure_payload,
    run_job,
)
from _marshalld_verifier import git_common_dir_resolver, verify_submit
from file_ops import now_utc_iso
from marketplace_paths import ensure_home_root, home_root, names_real_plan

VERSION = '1'
"""Daemon protocol/identity version reported by ``ping`` and the handshake."""

CODE_DIGEST_FIELD = 'code_digest'
"""Field of a ``ping`` that carries the digest of the daemon's code, taken when it started."""

CODE_DIRECTORIES_FIELD = 'code_directories'
"""Field of a ``ping`` that names the directories the digest was taken of.

The control script that asks may run from another copy of the code, so it reads the files
again where the daemon found them."""


_DEFAULT_JOB_TIMEOUT = 1800
"""Default wall-clock bound (seconds) the supervisor runs a build child under.

This bounds ONE job's child process — the executor-form command re-run inside
the daemon — and is the value applied when a submit states no bound of its own.
It is a FLOOR, not a ceiling: a :class:`JobSpec` carrying an explicit ``timeout``
RAISES it (see :meth:`Daemon._resolve_job_timeout`), because the build wrapper's
``--timeout`` is documented as an override and a routed build must honour it
exactly as an in-process one does. A request never LOWERS this bound: the child
enforces its own (floored) bound already, and an outer bound below the inner one
would kill the run before the child could report which step hung."""

_JOB_TIMEOUT_MARGIN_SECONDS = 30
"""Headroom added to a requested bound so the CHILD's own timeout fires first.

The daemon's timer starts before the child process does, so an outer bound equal
to the child's inner bound expires first and turns the child's diagnosable
``timeout`` (which names the step that hung) into an opaque outer kill. The
margin keeps the two ordered. Mirrors the client's ``_WAIT_TIMEOUT_MARGIN_SECONDS``."""

_CHILD_WAIT_ALLOWANCE_SECONDS = LONGEST_WAIT_BEFORE_BUILD_SECONDS
"""Seconds a job may take beyond its bound, for what its child waits before it builds.

The supervisor times the child as a whole. The child's own bound starts only when its
build tool does: before that it may wait for its directory, for a build that runs
alone, and for a slot. Without this allowance a job whose build waited would be ended
by the daemon although the build was inside its limit. With it the daemon ends a job
only after the build's own bound has had its full time, so a build that hangs is
reported by the build itself.
"""

_DEFAULT_WAIT_BOUND = 300
_POLL_INTERVAL_SECONDS = 0.5

_FAILED_EXCHANGE_PAUSE = 8
"""How many times as long as a failed write of the queue file took the next one waits.

The write runs on the thread that answers the requests, and one that fails has waited for
the file. The pause keeps that to about a ninth of the thread's time."""

REFUSE_DAEMON_STOPPING = 'daemon_stopping'
"""``reason`` of the refusal a submit gets from a daemon that has been told to stop."""

REFUSE_RECORD_NOT_STORED = 'job_record_not_stored'
"""``reason`` of the refusal a submit gets when the record of its job cannot be written."""

UPGRADE_PENDING = 'pending'
"""``status`` of an accepted ``upgrade`` request, and ``upgrade`` in a ``ping`` while it waits."""

REFUSE_OTHER_SERVER = 'other_server'
"""``reason`` of a refused ``upgrade`` request that was meant for the server before this one."""

REFUSE_NOT_PENDING = 'upgrade_not_pending'
REFUSE_SUPERSEDED = 'upgrade_superseded'
REFUSE_BUILDS_OPEN = 'builds_open'
REFUSE_HANDOVER_NOT_WRITTEN = 'handover_not_written'
"""The reasons a ``handover`` request is refused with: no upgrade is pending, a later
``upgrade`` request replaced this one, a build still runs or must run here, and the
queue could not be written (the upgrade is then off and the server goes on)."""

_SHUTDOWN_POLL_SECONDS = 0.02
"""Interval at which a stopping daemon looks whether a job has its result and a client its answer."""

_SHUTDOWN_REAP_SECONDS = 0.5
"""How long a stopping daemon waits for its jobs beyond the grace their process groups get.

It waits that long twice: once for the jobs that end on the stop, and once more for
those it then has to cancel."""

_SHUTDOWN_ANSWER_SECONDS = 0.5
"""How long a stopping daemon keeps its connections open for the answers still to be sent.

It waits that long twice: once for the answers, and once more for the connections it then
closes. The two waits above and these two are what a shutdown takes after the grace of the
jobs, and together they are half of ``SHUTDOWN_RESERVE_SECONDS`` of the supervisor. The
longest shutdown therefore ends that far before the window of ``manage_build_server stop``
(``STOP_WINDOW_SECONDS``) closes, so a stop needs no ``SIGKILL``."""

_KEPT_RESULTS_MAX = 200
"""How many results that could not be stored the daemon keeps in memory for waiting clients.

The oldest is dropped first, and the daemon log names it."""

_STORE_FAULT_WRITE = 'write_failed'
_STORE_FAULT_NO_RECORD = 'no_record'
"""The two values of ``reason`` in a ``job_result_not_stored`` line of the daemon log."""

_NO_RECORD_FAULT = 'the journal holds no readable record of the job'
"""``store_fault`` of a kept result whose job has no record the result could be written to."""

_RECORD_RETENTION_INTERVAL_SECONDS: float = 24 * 3600
"""How long the daemon waits between two passes that remove the records of long-ended jobs."""

_LOG_MAX_BYTES = 8 * 1024 * 1024
_DIR_MODE = 0o700
_SOCKET_MODE = 0o600
_FILE_MODE = 0o600

_STARTING_FILENAME = 'daemon.starting'
"""Name of the readiness marker written while the daemon is starting.

The control verbs read it to tell "a daemon is coming up" (do not spawn a second
one, do not unlink its socket or pidfile) from "no daemon and nothing coming up"
(a genuinely stale socket / pidfile). The marker holds the starting daemon's pid
and is removed once the socket is bound and the pidfile is written, so its
presence means the daemon has not yet answered a readiness probe.
"""

_STARTING_MARKER_MAX_AGE_SECONDS = 600
"""Age past which a readiness marker is stale regardless of its pid's liveness.

A daemon publishes the marker only for the seconds before it binds, so a marker
older than this was left by a daemon that died during start-up. Ignoring it keeps
that marker from wedging ``start`` forever if the pid it names is later reused by
an unrelated process. The control verb additionally checks the pid's process
identity, which covers a reuse inside the window.
"""

LIFECYCLE_AUDIT_FILENAME = 'lifecycle-audit.log'
"""Append-only lifecycle audit shared by the daemon and the control verbs.

The control script imports this name, so the daemon's own start/exit lines and
the control verbs' start/stop/drain lines land in ONE store rather than two
copies of the filename drifting apart.
"""


def _ensure_private_directory(path: Path) -> None:
    """Create ``path`` (no parents) and tighten it to :data:`_DIR_MODE`, never following a link.

    ``mkdir(exist_ok=True)`` accepts an existing symlink to a directory, and the
    ``chmod`` that followed resolved it — so a component swapped for a link after the
    daemon's probe could redirect the mode change. The directory is opened with
    ``O_DIRECTORY | O_NOFOLLOW`` and ``fchmod``-ed through that descriptor instead:
    a symlink at the name fails the open (``ELOOP``), which is the fail-closed answer
    the caller turns into a ``log_file_failed`` job result.
    """
    try:
        path.mkdir(mode=_DIR_MODE, exist_ok=True)
    except FileExistsError:
        pass
    flags = os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0) | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(path, flags)
    try:
        if os.fstat(fd).st_mode & 0o777 != _DIR_MODE:
            if hasattr(os, 'fchmod'):
                os.fchmod(fd, _DIR_MODE)
            else:  # pragma: no cover - every supported platform has fchmod
                os.chmod(path, _DIR_MODE)
    finally:
        os.close(fd)


# =============================================================================
# Path resolution
# =============================================================================


def daemon_dir() -> Path:
    """Return the machine-global marshalld state directory."""
    return home_root() / 'marshalld'


def socket_path() -> Path:
    """Return the Unix domain socket path."""
    return daemon_dir() / 'socket'


def pidfile_path() -> Path:
    """Return the daemon pidfile path."""
    return daemon_dir() / 'daemon.pid'


def log_path() -> Path:
    """Return the daemon log path."""
    return daemon_dir() / 'daemon.log'


def starting_marker_path() -> Path:
    """Return the readiness-marker path a starting daemon publishes."""
    return daemon_dir() / _STARTING_FILENAME


def read_starting_pid() -> int | None:
    """Return the pid of a daemon that is currently starting, or ``None``.

    A marker is reported only when the pid it names is alive AND the marker is
    younger than :data:`_STARTING_MARKER_MAX_AGE_SECONDS`. A marker whose process
    has exited, or that is older than that bound, is a stale leftover and reads as
    "nothing is starting", so the caller is free to clean it up and spawn. The
    age bound also keeps a SIGKILL'ed daemon's marker from wedging starts forever
    when its pid is later reused.
    """
    path = starting_marker_path()
    try:
        text = path.read_text(encoding='utf-8').strip()
        modified = path.stat().st_mtime
    except OSError:
        return None
    try:
        pid = int(text)
    except ValueError:
        return None
    if not pid_alive(pid):
        return None
    if (time.time() - modified) > _STARTING_MARKER_MAX_AGE_SECONDS:
        return None
    return pid


def write_starting_marker(pid: int) -> None:
    """Publish the readiness marker for the daemon process ``pid``.

    The write goes through a sibling temporary file and ``os.replace`` so a
    reader never observes a truncated pid; the marker is created ``0600`` inside
    the ``0700`` state dir, like every other daemon-owned file.
    """
    ensure_daemon_dir()
    path = starting_marker_path()
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(f'{pid}\n', encoding='utf-8')
    os.chmod(temporary, _FILE_MODE)
    os.replace(temporary, path)


def clear_starting_marker() -> None:
    """Remove the readiness marker (idempotent)."""
    starting_marker_path().unlink(missing_ok=True)


# =============================================================================
# Lifecycle / daemon-log writers
# =============================================================================


def _append_json_line(filename: str, entry: dict[str, Any]) -> None:
    """Append one timestamped JSON line to ``filename`` under the state dir.

    Best-effort by contract: the daemon's own logging must never abort its work,
    so a disk failure is swallowed. ``timestamp`` is stamped by the writer and the
    caller's keys ride beside it.
    """
    try:
        ensure_daemon_dir()
        path = daemon_dir() / filename
        created = not path.exists()
        stamped = {'timestamp': now_utc_iso(), **entry}
        with open(path, 'a', encoding='utf-8') as handle:
            handle.write(json.dumps(stamped, ensure_ascii=False) + '\n')
        if created:
            os.chmod(path, _FILE_MODE)
    except OSError:
        pass


def write_lifecycle_audit(action: str, **detail: Any) -> None:
    """Append one lifecycle line (the daemon's own exit / exception record)."""
    _append_json_line(LIFECYCLE_AUDIT_FILENAME, {'action': action, **detail})


def write_daemon_log(event: str, **detail: Any) -> None:
    """Append one JSON line to ``daemon.log`` — the daemon's own trace.

    The double fork sends the daemon's stdio to ``/dev/null``, so without this
    writer an uncaught exception or a clean exit left nothing on disk. The line
    shape is ``{"timestamp", "event", ...}``. The lifecycle events are ``started``,
    ``signal``, ``exit``, ``uncaught_exception`` and ``start_refused``; a record of a
    job that could not be stored is named by ``job_start_not_stored``,
    ``job_result_not_stored``, ``job_fate_not_stored`` or ``job_duration_not_stored``
    with the job's id. The lines of an upgrade, of a cancelled job and of builds a
    killed server left behind are listed in ``manage-build-server/SKILL.md`` § Daemon
    state layout. :func:`rotate_log` runs before every write, so ``daemon.log`` rotates
    to ``daemon.log.1`` at append time once it passes the cap and never grows unbounded
    between restarts.
    """
    rotate_log(log_path())
    _append_json_line(log_path().name, {'event': event, **detail})


def ensure_daemon_dir() -> Path:
    """Create the marshalld state dir ``0o700`` and return it.

    Only machine-global state lives here — socket, pidfile, daemon log, registry,
    journal, interaction audit. Per-job build logs live inside the submitting
    project's tree instead (see :func:`_marshalld_supervisor.job_log_dir`), so this
    tier carries no ``job-logs`` directory.
    """
    ensure_home_root()
    directory = daemon_dir()
    directory.mkdir(mode=_DIR_MODE, parents=True, exist_ok=True)
    if (directory.stat().st_mode & 0o777) != _DIR_MODE:
        os.chmod(directory, _DIR_MODE)
    return directory


def log_builds_left_behind(journal_dir: Path) -> list[str]:
    """End the builds a killed server left behind and name them in ``daemon.log``.

    Called by a server that starts, and by the control verbs after they killed one. The
    jobs that were ended are named in one ``builds_ended_after_kill`` line; each job
    that may still run and could not be identified gets a ``build_left_running`` line
    with the reason (:mod:`_marshalld_orphans`). A fault ends nothing and is logged.

    Returns:
        The ids of the jobs whose builds were ended, oldest first.
    """
    try:
        left = end_builds_left_behind(journal_dir)
    except Exception as exc:  # a fault here must stop neither a start nor a stop
        write_daemon_log('builds_left_behind_not_checked', error=f'{type(exc).__name__}: {exc}')
        return []
    if left.ended:
        write_daemon_log('builds_ended_after_kill', job_ids=left.ended)
    for job_id, reason in left.doubted.items():
        write_daemon_log('build_left_running', job_id=job_id, reason=reason)
    return left.ended


# =============================================================================
# Pidfile / liveness / stale-socket takeover
# =============================================================================


class DaemonAlreadyRunning(RuntimeError):
    """Raised when a live daemon already owns the socket."""

    def __init__(self, pid: int) -> None:
        self.pid = pid
        super().__init__(f'marshalld already running (pid {pid})')


def read_pid(pidfile: Path) -> int | None:
    """Read a pid from a pidfile, or ``None`` when absent / malformed."""
    try:
        text = pidfile.read_text(encoding='utf-8').strip()
    except OSError:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def write_pid(pidfile: Path, pid: int) -> None:
    """Write ``pid`` to ``pidfile``."""
    pidfile.write_text(f'{pid}\n', encoding='utf-8')


def pid_alive(pid: int) -> bool:
    """Return whether a process with ``pid`` is alive.

    Delegates to the shared probe (:func:`_build_directory_state.pid_alive`) so the
    daemon and the build wrapper's lock cannot disagree: one rule decides, and it
    treats an unreaped ZOMBIE as dead — ``signal 0`` succeeds for a exited-but-
    unreaped child, and counting that as alive would let a dead daemon's pidfile
    defend its socket and a dead build child pin its directory.
    """
    return _shared_pid_alive(pid)


def stale_socket_takeover(sock_path: Path, pidfile: Path) -> None:
    """Take over a stale socket, or refuse when a live daemon owns it.

    When the socket already exists, the previous pidfile is liveness-probed: a
    live owner means another daemon is running (:class:`DaemonAlreadyRunning`);
    a dead / missing owner means the socket is stale and is unlinked so this
    daemon can bind. The socket is NEVER unlinked before the liveness probe.

    Args:
        sock_path: The socket path.
        pidfile: The pidfile path.

    Raises:
        DaemonAlreadyRunning: when a live daemon still owns the socket.
    """
    if not sock_path.exists():
        return
    owner = read_pid(pidfile)
    if owner is not None and pid_alive(owner):
        raise DaemonAlreadyRunning(owner)
    sock_path.unlink(missing_ok=True)


# =============================================================================
# Daemonization / log rotation
# =============================================================================


def rotate_log(path: Path, max_bytes: int = _LOG_MAX_BYTES) -> None:
    """Rotate ``path`` to ``{path}.1`` when it exceeds ``max_bytes`` (single gen)."""
    try:
        if path.exists() and path.stat().st_size > max_bytes:
            backup = path.with_name(path.name + '.1')
            backup.unlink(missing_ok=True)
            path.rename(backup)
    except OSError:
        # Rotation is best-effort — a failure must not abort daemon start.
        pass


def double_fork() -> None:
    """Detach into a daemon via the classic double fork (re-parents to ppid=1).

    The first fork + ``setsid`` divorces the process from the controlling
    terminal and makes it a session leader; the second fork ensures the daemon
    is NOT a session leader (so it can never reacquire a controlling terminal)
    and, once the intermediate leader exits, the daemon is re-parented to PID 1.
    stdio is redirected to ``/dev/null`` and cwd is moved to ``/`` so the daemon
    holds no working-directory or terminal references.
    """
    if os.fork() > 0:
        os._exit(0)
    os.setsid()
    if os.fork() > 0:
        os._exit(0)
    os.chdir('/')
    os.umask(0o077)
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)
    if devnull > 2:
        os.close(devnull)


# =============================================================================
# Daemon core
# =============================================================================


class Daemon:
    """Wires the verifier, scheduler, supervisor, and journal behind the socket."""

    def __init__(
        self,
        *,
        scheduler: Scheduler,
        journal: Journal,
        history: BuildHistory | None = None,
        interaction_audit: InteractionAudit | None = None,
        baseline_interpreter: str | None = None,
        common_dir_resolver: Any = None,
        job_timeout: int = _DEFAULT_JOB_TIMEOUT,
        log_dir: Path | None = None,
        poll_interval: float = _POLL_INTERVAL_SECONDS,
        cap_resolution: CapResolution | None = None,
    ) -> None:
        """Initialise the daemon.

        Args:
            scheduler: The admission scheduler.
            journal: The durable journal.
            history: The duration history estimates are made from; defaults to a
                fresh :class:`BuildHistory` resolving the machine-global home.
            interaction_audit: The central interaction-audit log (injectable for
                tests, like ``journal``); defaults to a fresh
                :class:`InteractionAudit` resolving the machine-global home.
            baseline_interpreter: Optional explicit interpreter pin for the
                verifier. There is no registered baseline: when it is left
                unset (``None`` — what :func:`build_daemon` passes), the
                verifier applies its canonical ``python3`` / ``python``
                basename set instead. It is NEVER defaulted to this daemon's
                own ``sys.executable``, which would silently pin the check to
                whichever interpreter happened to launch the daemon.
            common_dir_resolver: Worktree-liveness resolver for the verifier
                (defaults to the git-backed resolver).
            job_timeout: Default per-job wall-clock timeout in seconds, applied
                when a submit states no bound of its own and used as the floor
                when it does (see :meth:`_resolve_job_timeout`).
            log_dir: Explicit per-job build-log directory. Left unset — the
                production case — every job's log is written INSIDE that job's own
                project tree, at :func:`job_log_dir` of its ``project_path``, so a
                consumer that may read the project can open the ``log_file`` the
                result names and the log dies with the tree. The parameter exists
                for a caller that needs a fixed directory (the build-server tests);
                it is an OVERRIDE, never a fall-back — a tree that cannot hold the
                log fails the job (:func:`log_file_failure_payload`) rather than
                writing one somewhere else.
            poll_interval: Wait long-poll interval in seconds.
            cap_resolution: The slot-cap resolution this daemon is applying —
                the value AND the source it came from, which ``ping`` reports so
                an operator can tell a configured cap from a fallback (the cap
                value alone cannot: a fallback 5 is byte-identical to a
                configured 5). :func:`build_daemon` passes the SAME resolution it
                sized ``scheduler`` from, so the held resolution and the
                scheduler's cap start in lock-step and :meth:`_apply_current_cap`
                keeps them there on every submit. Left unset it is resolved here,
                which keeps a hand-constructed daemon's report sourced from a real
                resolution rather than a fabricated one; a caller that asserts on
                the reported cap should inject the resolution matching the
                ``scheduler`` it passed.
        """
        self._scheduler = scheduler
        self._journal = journal
        self._history = history or BuildHistory()
        self._interaction_audit = interaction_audit or InteractionAudit()
        self._cap = cap_resolution if cap_resolution is not None else resolve_max_slots()
        self._baseline_interpreter = baseline_interpreter
        self._common_dir_resolver = common_dir_resolver or git_common_dir_resolver
        self._job_timeout = job_timeout
        self._log_dir = Path(log_dir) if log_dir is not None else None
        self._poll_interval = poll_interval
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._progress: dict[str, JobProgress] = {}
        # The results of ended jobs that could not be stored, oldest first.
        self._kept_results: dict[str, dict[str, Any]] = {}
        # Reference to the off-bind-path retention task, so it is neither garbage
        # collected mid-run nor duplicated on a second serve() call.
        self._retention_task: asyncio.Task[None] | None = None
        # The same for the task that fills the duration history.
        self._history_task: asyncio.Task[None] | None = None
        # For the one that removes the records of long-ended jobs.
        self._record_retention_task: asyncio.Task[None] | None = None
        # And for the one that keeps admitting while jobs are queued.
        self._admission_task: asyncio.Task[None] | None = None
        # Whether a job was added, admitted or finished since the queue file was
        # last written, and whether that write is currently failing.
        self._jobs_changed = False
        self._publish_failed = False
        # When the file may be tried again after a write that failed (monotonic).
        self._exchange_not_before = 0.0
        # Whether the daemon has been told to stop: from then on it admits nothing.
        self._stopping = False
        # Set when the running jobs are to be ended.
        self._stop_jobs = asyncio.Event()
        # The connections whose request is not answered yet.
        self._clients: set[asyncio.Task[Any]] = set()
        # The process that carries out a pending upgrade (``{pid, pid_started}``), or
        # ``None`` while none is pending. While it is set, no job that can be handed
        # over is started.
        self._upgrade: dict[str, Any] | None = None
        self._upgrade_task: asyncio.Task[None] | None = None
        # Whether the queue was handed over: the daemon then exits and ends no job.
        self._handed_over = False
        self._handed_over_jobs: list[str] = []
        # The jobs this server took from the one before it and builds.
        self._from_handover: list[str] = []
        # Whether the handover those jobs came by may still be found by a later server:
        # this one could not end it for certain (:meth:`_end_handover`).
        self._handover_stays = False
        # Set by serve(); what makes it return.
        self._leave: asyncio.Event | None = None
        # The queued jobs whose every submit came from a client that waits through a
        # change of servers, and how many submits stand behind each open job.
        self._carriable: set[str] = set()
        self._submits: dict[str, int] = {}
        # The job each submit got, for one that comes again because its answer was lost.
        self._answered_submits = AnsweredSubmits()
        # Per started job, what a cancel request sets to end it.
        self._cancels: dict[str, asyncio.Event] = {}
        # The queued job that would start next but for the memory of the machine, and
        # the two amounts that keep it waiting. No later job passes it.
        self._memory_held = ''
        self._memory_shortage: MemoryShortage | None = None
        # The digest of the code this daemon runs: the files as they were when it started.
        self._code_digest = code_digest()
        self._code_directories = [str(directory) for directory in code_directories()]

    # -- request dispatch --------------------------------------------------

    async def handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        """Dispatch one decoded request frame to its handler.

        Args:
            request: The decoded request payload with an ``op`` discriminator.

        Returns:
            The response payload to frame back to the client.
        """
        op = request.get('op')
        if op == 'ping':
            response = self._ping()
        elif op == 'submit':
            response = await self._submit(request)
        elif op == 'wait':
            response = await self._wait(request)
        elif op == 'queue':
            response = self._queue()
        elif op == 'upgrade':
            response = self._request_upgrade(request)
        elif op == 'handover':
            response = self._hand_over(request)
        elif op == 'cancel':
            response = self._cancel(request)
        else:
            response = {'status': 'error', 'error': 'unknown_op', 'op': op}
        self._audit_interaction(op, request, response)
        return response

    def _ping(self) -> dict[str, Any]:
        # The identity handshake also carries the scheduler's read-only in-flight
        # and queued counts. They let an operator (and the meta-project's
        # post-sync reconcile) read daemon idleness from the daemon's OWN count
        # rather than inferring it — draining a busy daemon on a guessed-idle
        # signal is the one outcome the reconcile gate exists to prevent. Adding
        # them here is backward-compatible: the client handshake reads only
        # `status` and `version`.
        #
        # The cap rides along for the same reason, and `max_slots_source` rides
        # with it because the VALUE alone is not a reportable fact: a cap that
        # degraded to the default is indistinguishable from one an operator set
        # to the same number, which is exactly how the daemon's post-`chdir('/')`
        # degradation stayed invisible. The source is what makes the resolution
        # auditable, so it is never omitted (ADR-009, ADR-014).
        payload: dict[str, Any] = {
            'status': 'ok',
            'pid': os.getpid(),
            'version': VERSION,
            'in_flight': self._scheduler.running_count,
            'queued': self._scheduler.queued_count,
            'max_slots': self._cap.value,
            'max_slots_source': self._cap.source,
            **self._upgrade_state(),
            **memory_rule().report(),
        }
        if self._code_digest:
            # Lets `status` tell a daemon that runs older code from the same path. One
            # that could not read its own files sends none and is of unknown age.
            payload[CODE_DIGEST_FIELD] = self._code_digest
            payload[CODE_DIRECTORIES_FIELD] = self._code_directories
        # `detail` exists only to explain a non-nominal source (which value was
        # rejected, which error was hit), so it is sent only when there is a
        # source to explain — a `machine_config` resolution needs none.
        if self._cap.source != SOURCE_MACHINE_CONFIG:
            payload['max_slots_detail'] = self._cap.detail
        return payload

    # -- interaction audit -------------------------------------------------

    def _audit_interaction(self, op: Any, request: dict[str, Any], response: dict[str, Any]) -> None:
        """Append exactly one attributed interaction record for this request.

        Attribution (``project_root`` / ``plan_id`` / ``job_id``) is derived from
        the request/job spec where present and left empty when absent (e.g. a
        ``ping`` carries none); ``request_status`` is the response ``status`` —
        how the REQUEST was answered, never the job's fate (that is recorded
        separately by :meth:`_audit_job_fate`). Audit writing is best-effort — a
        disk failure must never abort request handling. Secrets discipline lives
        in :meth:`InteractionAudit.record`: only ``kind`` / ``op`` /
        ``project_root`` / ``plan_id`` / ``job_id`` / ``request_status`` /
        ``timestamp`` (plus a non-secret ``reason``) are ever written.
        """
        try:
            # Attribution derivation is inside the guard too: canonicalize_root()
            # resolves the project path (Path.resolve()) and can raise OSError on a
            # symlink loop / resolution failure. Deriving it outside the try would
            # let that raise propagate out of handle_request and abort an otherwise
            # successful request — the exact contract this best-effort guard exists
            # to uphold ("a disk failure must never abort request handling").
            project_root, plan_id = self._audit_attribution(op, request)
            job_id = self._audit_job_id(op, request, response)
            # Failure responses are not uniform: status_payload(STATUS_REFUSED)
            # sets `reason`, but unknown_op / invalid_job / missing_job set
            # `error`. Fall back to `error` so those failure paths keep their
            # detail in the audit trail instead of recording reason=None.
            reason = response.get('reason') or response.get('error')
            self._interaction_audit.record(
                op=str(op or ''),
                project_root=project_root,
                plan_id=plan_id,
                job_id=job_id,
                request_status=str(response.get('status', '')),
                reason=str(reason) if reason else None,
            )
        except Exception:  # audit is best-effort, never abort request handling
            pass

    def _audit_job_fate(self, job_id: str, fate: str, spec: dict[str, Any]) -> None:
        """Append exactly one job-fate record for a terminalized job.

        Called at the daemon's two terminalization seams — after
        ``journal.record_result`` in :meth:`_execute`, and once per id returned by
        ``journal.replay_on_restart`` in :meth:`serve` — so a job's real outcome
        is carried into the audit store, whose readers never open the journal.
        Both keep an entry for seven days
        (``_marshalld_journal.DEFAULT_RETENTION_SECONDS``).

        Attribution is derived from the job's stored spec: only ``project_path``
        (canonicalised into ``project_root``) and ``plan_id`` are read, never the
        raw ``command`` or any other secret-bearing spec field. Like
        :meth:`_audit_interaction` this write is best-effort — a disk,
        attribution, or serialization failure is swallowed so it can abort
        neither request handling nor daemon startup.

        Args:
            job_id: The job the fate belongs to.
            fate: The job's terminal status; a value outside the terminal
                vocabulary is stored as ``unknown`` by the audit writer.
            spec: The job's stored spec dict, used only for attribution.
        """
        try:
            project_path = str(spec.get('project_path', ''))
            self._interaction_audit.record_job_fate(
                job_id=job_id,
                fate=fate,
                project_root=canonicalize_root(project_path) if project_path else '',
                plan_id=str(spec.get('plan_id', '')),
            )
        except Exception as exc:  # fate audit is best-effort, never abort the caller
            write_daemon_log('job_fate_not_stored', job_id=job_id, error=f'{type(exc).__name__}: {exc}')

    @staticmethod
    def _audit_attribution(op: Any, request: dict[str, Any]) -> tuple[str, str]:
        """Return the ``(project_root, plan_id)`` attribution for a request.

        A ``submit`` carries a job spec, and a ``cancel`` names the tree it was asked
        from, which with ``--force`` need not be the tree of the build. Every other
        request carries neither, so both fields are empty for it. ``project_root`` is
        canonicalised so it matches the caller-canonical root the operator ``logs`` verb
        filters on.
        """
        if op == 'cancel':
            asked_from = request.get('project_path')
            return canonicalize_root(asked_from) if isinstance(asked_from, str) and asked_from else '', ''
        if op == 'submit':
            job_raw = request.get('job')
            if isinstance(job_raw, dict):
                project_path = str(job_raw.get('project_path', ''))
                project_root = canonicalize_root(project_path) if project_path else ''
                return project_root, str(job_raw.get('plan_id', ''))
        return '', ''

    @staticmethod
    def _audit_job_id(op: Any, request: dict[str, Any], response: dict[str, Any]) -> str:
        """Return the ``job_id`` attribution: from the response on ``submit``, else from the request."""
        if op == 'submit':
            return str(response.get('job_id', ''))
        if op in ('wait', 'cancel'):
            return str(request.get('job_id', ''))
        return ''

    async def _submit(self, request: dict[str, Any]) -> dict[str, Any]:
        job_raw = request.get('job')
        if not isinstance(job_raw, dict):
            return {'status': 'error', 'error': 'missing_job'}
        try:
            spec = JobSpec.from_dict(job_raw)
        except ValueError as exc:
            return {'status': 'error', 'error': 'invalid_job', 'message': str(exc)}
        if self._handed_over:
            # The queue is with the next server; the caller submits there.
            return {**status_payload(STATUS_REFUSED, reason=REFUSE_HANDOVER), HANDOVER_SUBMIT_FLAG: True}
        # Before every refusal that sends the caller to build elsewhere: a submit that comes
        # again has its job, and the registration may have changed since.
        known = self._answered_submits.find(request, spec.fingerprint)
        if known is not None:
            # Its first answer was lost. The job has it counted already, and may have ended.
            return self._accepted(known.job_id, known.attached, canonicalize_root(spec.project_path))
        if may_be_forgotten(request):
            return status_payload(STATUS_REFUSED, reason=REFUSE_SUBMIT_TOO_OLD)
        if self._stopping:
            # A job taken now would be ended a moment later; the caller builds elsewhere.
            return status_payload(STATUS_REFUSED, reason=REFUSE_DAEMON_STOPPING)

        registry = read_registry()
        outcome = verify_submit(
            spec,
            registry,
            baseline_interpreter=self._baseline_interpreter,
            common_dir_resolver=self._common_dir_resolver,
        )
        if not outcome.accepted:
            return status_payload(STATUS_REFUSED, reason=outcome.reason)

        assert outcome.record is not None  # accepted implies a matched record
        directory = canonicalize_root(spec.project_path)
        result = self._scheduler.submit(spec, outcome.record.get('canonical_root', ''), directory)
        waits_through = request.get(HANDOVER_SUBMIT_FLAG) is True
        if not result.attached:
            try:
                self._journal.record_spec(result.job_id, spec.to_dict())
            except Exception as exc:
                # Without its record the job has no result a client could read, and a
                # caller that is refused builds in process: the job must not run here too.
                self._scheduler.withdraw(result.job_id)
                write_daemon_log('job_record_not_stored', job_id=result.job_id, error=f'{type(exc).__name__}: {exc}')
                return status_payload(STATUS_REFUSED, reason=REFUSE_RECORD_NOT_STORED)
            self._jobs_changed = True
            if waits_through:
                self._carriable.add(result.job_id)
        elif not waits_through:
            # One of its sessions builds in process when the server goes: the job runs here.
            self._carriable.discard(result.job_id)
        self._submits[result.job_id] = self._submits.get(result.job_id, 0) + 1
        self._answered_submits.remember(request, spec.fingerprint, result.job_id, result.attached)
        return self._accepted(result.job_id, result.attached, directory)

    def _accepted(self, job_id: str, attached: bool, directory: str) -> dict[str, Any]:
        """Start what may start, and return the answer to the submit that got this job."""
        # Read the same-directory job BEFORE admitting: after `_admit_ready` this
        # submit's own job may be the one running, and a job is never "queued
        # behind itself". An ATTACHED submit is the running job, so it reads empty
        # for the same reason.
        running = self._scheduler.running_in_directory(directory)
        queued_behind = '' if running == job_id else running
        self._apply_current_cap()
        self._admit_ready()
        return {
            'status': STATUS_QUEUED,
            'job_id': job_id,
            'attached': attached,
            # The id of the job running in the SAME directory, empty when there
            # is none. A caller that is about to wait on a busy directory learns
            # here what it is waiting for, instead of inferring it from a
            # `queued` wait a poll later.
            'queued_behind': queued_behind,
            **self._job_view(job_id),
        }

    async def _wait(self, request: dict[str, Any]) -> dict[str, Any]:
        job_id = request.get('job_id', '')
        bound = int(request.get('bound', _DEFAULT_WAIT_BOUND))
        deadline = time.monotonic() + bound

        # Re-evaluate admission on entry and on every poll — never only once: a
        # directory released by an IN-PROCESS holder mid-wait must not leave this
        # job reported as `queued` for a directory that is free. The bound is looked at
        # last, so that a zero-bound wait still admits and returns a finished job's result.
        while True:
            self._admit_ready()
            entry = self._journal.get(job_id)
            kept = self._kept_results.get(job_id)
            if kept is not None:
                # The job ended and its result could not be stored: the journal still
                # says `running`, and the client gets the end state with the fault.
                spec = entry.get('spec') if isinstance(entry, dict) else None
                command = spec.get('command') if isinstance(spec, dict) else None
                return {**kept, 'no_parallel': describe_command(command).no_parallel}
            if entry is None:
                return status_payload(STATUS_NOT_FOUND, job_id=job_id)
            status = entry.get('status', '')
            if status in TERMINAL_STATUSES:
                result = entry.get('result')
                reply = result if isinstance(result, dict) else status_payload(status, job_id=job_id)
                return {**reply, 'no_parallel': describe_command((entry.get('spec') or {}).get('command')).no_parallel}
            if self._handed_over:
                # The job is with the next server, where the client asks again.
                return {**self._live_status(job_id), HANDOVER_SUBMIT_FLAG: True}
            if time.monotonic() >= deadline:
                break
            # A stopping daemon ends its jobs at once, and their clients get the answer as soon.
            await asyncio.sleep(_SHUTDOWN_POLL_SECONDS if self._stopping else self._poll_interval)

        # Bound expired without a terminal result — return a LIVE status TOON
        # (never a timeout-shaped body), saying whether the job is still queued
        # or already running.
        return self._live_status(job_id)

    def _live_status(self, job_id: str) -> dict[str, Any]:
        """Return the live status of a job that has not reached a terminal one.

        A job the scheduler has not admitted yet is reported as ``queued`` with
        what it is waiting for and how long it has waited, instead of as
        ``running`` with ``elapsed 0`` — the shape that made a queued job
        indistinguishable from a just-started one.
        """
        entry = self._journal.get(job_id)
        if entry is None:
            return status_payload(STATUS_NOT_FOUND, job_id=job_id)
        queued_seconds = self._scheduler.queued_seconds(job_id)
        view = self._job_view(job_id)
        # The scheduler says whether a job of this daemon was admitted: the journal still
        # says `queued` for one whose start could not be stored.
        scheduled = self._scheduler.entry(job_id)
        admitted = scheduled is not None and scheduled.admitted_at > 0
        if str(entry.get('status', '')) == STATUS_QUEUED and not admitted:
            return status_payload(STATUS_QUEUED, job_id=job_id, queued_seconds=queued_seconds, **view)
        progress = self._progress.get(job_id)
        return status_payload(
            STATUS_RUNNING,
            job_id=job_id,
            elapsed=int(progress.elapsed()) if progress else 0,
            last_progress=int(progress.idle_seconds()) if progress else 0,
            queued_seconds=queued_seconds,
            **view,
        )

    # -- the view of the queue ---------------------------------------------

    def _queue(self) -> dict[str, Any]:
        """List every build of the machine in expected start order. Admits nothing."""
        state, readable = self._read_queue_state()
        rows = self._rows(state)
        lone_state, lone = lone_build_state(rows)
        return {
            'status': 'ok',
            'in_flight': self._scheduler.running_count,
            'queued': self._scheduler.queued_count,
            'max_slots': self._scheduler.max_slots,
            # The builds outside this daemon come from the queue file alone, so one that
            # cannot be read leaves that part of the list unknown and not empty.
            'in_process': 'listed' if readable else 'unknown',
            'no_parallel_state': lone_state,
            'no_parallel_build': '' if lone is None else lone['job_id'] or self._identity(lone),
            **self._upgrade_state(),
            **memory_rule().report(),
            'builds': rows,
        }

    def _job_view(self, job_id: str) -> dict[str, Any]:
        """Return what the row of one job says about its times, its flag and its wait.

        A fault costs the values and not the request.
        """
        try:
            row = next(row for row in self._rows(self._queue_state()) if row['job_id'] == job_id)
        except Exception:  # the times are a convenience, never a reason to fail a request
            entry = self._scheduler.entry(job_id)
            return {
                **dict.fromkeys(JOB_TIME_FIELDS, NOT_AVAILABLE),
                'no_parallel': NOT_REPORTED if entry is None else entry.no_parallel,
                'overdue': False,
                'waiting_on': '',
                'waiting_reason': '',
            }
        return {name: row[name] for name in JOB_VIEW_FIELDS}

    def _rows(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        """Return the rows of the ``queue`` reply for one reading of the queue file."""
        now = time.time()
        outside = self._outside(machine_builds(state, now))
        builds = [
            *(self._viewed_job(entry, state, outside, now) for entry in self._scheduler.entries()),
            *self._viewed_outside(outside, state, now),
        ]
        # A pending upgrade starts no queued job here; the queue goes on when the builds
        # it waits for have ended.
        pause = None if self._upgrade is None else Pause(frozenset(self._open_before_exit()), self._held_jobs())
        return queue_rows(self._scheduler, outside, builds, now, slots_of_unlisted_builds(state), pause)

    def _viewed_job(
        self, entry: JobEntry, state: dict[str, Any], outside: list[MachineBuild], now: float
    ) -> ViewedBuild:
        """Describe one job of this daemon for the view.

        The child of an admitted job still takes its directory and, for a plan, a slot. It
        runs from the last of them on, and what came before counts as time it waited.
        """
        build = entry.as_build()
        progress = self._progress.get(entry.job_id)
        admitted_for = elapsed = progress.elapsed() if build.running and progress else 0.0
        needs_slot, asked = names_real_plan(entry.plan_id), math.inf
        waiting_on = waiting_reason = ''
        child, holds = child_record(state, entry.job_id, now) if build.running else (None, False)
        if not build.running:
            waiting_on, waiting_reason = self._wait_cause(entry.job_id, outside, held_directories(state))
        elif child is not None and holds:
            waits_for_slot, slot_since = slot_of(state, str(child.get('ticket') or ''))
            waiting_reason = WAITS_FOR_SLOT if waits_for_slot else ''
            needs_slot = waits_for_slot or slot_since is not None
            asked = slot_since if waits_for_slot and slot_since is not None else asked
            since = seconds_of(child.get('acquired_at')) if slot_since is None else slot_since
            elapsed = elapsed if since is None else min(elapsed, max(0.0, now - since))
        elif child is not None:
            waiting_on, waiting_reason = self._child_wait_cause(build, outside)
            asked = seconds_of(child.get('ts')) or 0.0
            elapsed = 0.0  # also when nothing holds the child back any more: it has not asked again yet
        if waiting_reason:
            elapsed = 0.0
        waited_since_admission = admitted_for - elapsed
        # The build has its whole limit from the moment it runs; only a wait beyond the
        # allowance of the daemon's own timer takes from it.
        beyond_allowance = max(0.0, waited_since_admission - _CHILD_WAIT_ALLOWANCE_SECONDS)
        return ViewedBuild(
            build=build,
            route=ROUTE_SERVER,
            repository=entry.project_root,
            command=describe_command(entry.spec.get('command')).arguments,
            no_parallel=entry.no_parallel,
            elapsed=elapsed,
            waited=self._scheduler.queued_seconds(entry.job_id) + waited_since_admission,
            estimate=self._estimate(entry.job_id),
            bound=self._resolve_job_timeout(entry.spec.get('timeout'))[0] - beyond_allowance,
            waiting_on=waiting_on,
            waiting_reason=waiting_reason,
            needs_slot=needs_slot,
            asked=asked,
        )

    def _viewed_outside(self, outside: list[MachineBuild], state: dict[str, Any], now: float) -> list[ViewedBuild]:
        """Describe the builds outside this daemon for the view, from their lock records.

        A build that holds its directory and waits for a slot does not run yet, and one
        that got its slot runs since then. A record of an install that states less leaves
        the values it does not state unknown.
        """
        if not outside:
            return []
        everything = [*outside, *(entry.as_build() for entry in self._scheduler.entries())]
        registry = read_registry()
        viewed = []
        for build in outside:
            record = build.record
            since = seconds_of(record.get('acquired_at' if build.running else 'ts'))
            waiting_on = waiting_reason = ''
            needs_slot, asked = names_real_plan(str(record.get('plan_id') or '')), math.inf
            if not build.running:
                waiting_on, waiting_reason = outside_wait_cause(build, everything, self._name_of)
            else:
                waits_for_slot, slot_since = slot_of(state, str(record.get('ticket') or ''))
                waiting_reason = WAITS_FOR_SLOT if waits_for_slot else ''
                needs_slot = waits_for_slot or slot_since is not None
                if waits_for_slot:
                    asked = asked if slot_since is None else slot_since
                elif slot_since is not None:
                    since = slot_since
            age = 0.0 if since is None else max(0.0, now - since)
            runs = build.running and not waiting_reason
            repository = self._repository_of(build.directory, registry)
            command = str(record.get('command') or '')
            viewed.append(
                ViewedBuild(
                    build=build,
                    route=ROUTE_IN_PROCESS,
                    repository=repository,
                    command=command,
                    no_parallel=build.no_parallel if 'no_parallel' in record else NOT_REPORTED,
                    elapsed=age if runs else 0.0,
                    waited=None if runs else age,
                    estimate=self._estimate_of(
                        str(record.get('notation') or ''), repository, command, str(record.get('variant') or '')
                    ),
                    bound=seconds_of(record.get('build_timeout_seconds')),
                    waiting_on=waiting_on,
                    waiting_reason=waiting_reason,
                    needs_slot=needs_slot,
                    asked=asked,
                )
            )
        return viewed

    @staticmethod
    def _repository_of(directory: str, registry: dict[str, Any]) -> str:
        """Return the registered repository of a directory, else the directory itself."""
        try:
            record = find_project_for_root(registry, directory)
        except Exception:  # a path that does not resolve has no known repository
            record = None
        return str((record or {}).get('canonical_root') or directory)

    def _name_of(self, build: MachineBuild) -> str:
        """Name a build in a reply: a job of this daemon by its id, any other by plan and pid."""
        own = self._scheduler.entry(build.build_id) is not None
        return build.build_id if own else self._identity(build.record)

    def _estimate(self, job_id: str) -> Estimate | None:
        """Return the expected duration of a job, or ``None`` when there is none.

        Estimating never fails a request: any fault reads as "no estimate".
        """
        entry = self._scheduler.entry(job_id)
        if entry is None:
            return None
        build = describe_command(entry.spec.get('command'))
        return self._estimate_of(build.notation, entry.project_root, build.arguments, build.variant)

    def _estimate_of(self, notation: str, repository: str, arguments: str, variant: str = '') -> Estimate | None:
        """Return the expected duration of a build, or ``None`` when there is none."""
        if not notation:
            return None
        try:
            return self._history.estimate(notation, repository, arguments, variant)
        except Exception:  # an estimate is a convenience, never a reason to fail
            return None

    def _record_duration(self, job_id: str, payload: dict[str, Any]) -> None:
        """Add what a successful run's build took to the history; any other run adds nothing."""
        if payload.get('status') != STATUS_SUCCESS:
            return
        try:
            entry = self._scheduler.entry(job_id)
            if entry is not None:
                build = describe_command(entry.spec.get('command'))
                recorded = self._history.record(
                    build.notation, entry.project_root, build.arguments, seconds_built(payload), build.variant
                )
                if recorded and self._history.save_error:
                    write_daemon_log('job_duration_not_stored', job_id=job_id, error=self._history.save_error)
        except Exception as exc:  # the build has its result; a lost sample must not change it
            write_daemon_log('job_duration_not_stored', job_id=job_id, error=f'{type(exc).__name__}: {exc}')

    def _waiting_on(self, directory: str, held: dict[str, dict[str, Any]] | None = None) -> str:
        """Name what a job queued for ``directory`` is waiting on.

        The running job's id when this daemon holds the directory, otherwise the
        identity of an in-process holder (``{plan_id} (pid {pid})``), otherwise
        the empty string when nothing is holding it any more. ``held`` are the
        in-process holders; left out, they are read from the queue file.
        """
        running = self._scheduler.running_in_directory(directory)
        if running:
            return running
        holder = (self._held_directories() if held is None else held).get(directory)
        return self._identity(holder) if isinstance(holder, dict) else ''

    @staticmethod
    def _identity(record: dict[str, Any]) -> str:
        """Name an in-process build by its plan and pid, safe to print.

        The fields come from the machine-global queue file, written by another
        checkout's build — foreign text. `report_safe` strips the control characters
        that would otherwise break the identity out of its single TOON line and be
        reparsed as a sibling key of the wait payload (an injected `status: success`
        turning a queued job's payload into a green one).
        """
        return str(report_safe(f'{record.get("plan_id") or "NO_PLAN"} (pid {record.get("pid")})'))

    def _wait_cause(self, job_id: str, outside: list[MachineBuild], held: dict[str, dict[str, Any]]) -> tuple[str, str]:
        """Return what a queued job waits for and why, as ``(waiting_on, waiting_reason)``.

        The run-alone rule is named before the directory and the directory before the
        slots, because a job held back by the first starts no sooner when the others
        are free. Both are empty for a job that nothing holds back.
        """
        blocker = self._scheduler.lone_blocker(job_id, outside, self._held_jobs())
        if blocker is not None:
            return self._name_of(blocker), lone_reason(blocker)
        directory = self._waiting_on(self._scheduler.directory_of(job_id), held)
        if directory:
            return directory, WAITS_FOR_DIRECTORY
        if self._scheduler.available_slots() == 0:
            return '', WAITS_FOR_SLOT
        if self._memory_shortage is not None and job_id not in self._held_jobs():
            # The job that memory holds back, and every job behind it: none passes it.
            return self._memory_shortage.describe(), WAITS_FOR_MEMORY
        return '', ''

    def _child_wait_cause(self, build: MachineBuild, outside: list[MachineBuild]) -> tuple[str, str]:
        """Return what the child of an admitted job waits for and why, like :meth:`_wait_cause`.

        Only builds outside this daemon hold it back: the admission saw all its own jobs.
        """
        ordered = sorted(outside, key=lambda other: not other.running)
        blocker = lone_block(build, [other for other in ordered if other.running])
        if blocker is not None:
            return self._name_of(blocker), lone_reason(blocker)
        ahead = next((other for other in ordered if other.directory == build.directory), None)
        # The child passes a build that memory holds back, and with it all that wait behind that one.
        passes = ahead is None or (not ahead.running and ahead.record.get(WAITS_FOR_FIELD) == WAITS_FOR_MEMORY)
        return ('', '') if ahead is None or passes else (self._name_of(ahead), WAITS_FOR_DIRECTORY)

    def _held_directories(self) -> dict[str, dict[str, Any]]:
        """Read the live in-process per-directory holders from the machine-global queue.

        The field names and the pid-liveness rule are NOT restated here: they come
        from :func:`_build_directory_state.held_directories`, the same reader the
        build wrapper's lock uses. Two copies of that rule is one copy too many — a
        change to either would silently desynchronise admission (which must not
        spend a slot on a directory that is held) from the lock itself.

        Best-effort by contract: the daemon must never fail a request because a
        lock record could not be read. An unreadable store therefore reads as
        "no directory is held in process" — never as a claim that a holder exists.
        """
        return held_directories(self._queue_state())

    def _queue_state(self) -> dict[str, Any]:
        """Return the content of the machine-global queue file, or ``{}`` when unreadable."""
        return self._read_queue_state()[0]

    @staticmethod
    def _read_queue_state() -> tuple[dict[str, Any], bool]:
        """Return the content of the queue file and whether it is known.

        A file that does not exist is known: no build of this machine has used it.
        """
        try:
            payload = json.loads((home_root() / 'build-queue.json').read_text(encoding='utf-8'))
        except FileNotFoundError:
            return {}, True
        except (OSError, ValueError):
            return {}, False
        return (payload, True) if isinstance(payload, dict) else ({}, False)

    # -- admission / execution --------------------------------------------

    def _is_terminalized(self, job_id: str) -> bool:
        """Return whether ``job_id``'s journal entry already holds a terminal status.

        The journal is the daemon's durable record of a job's fate, so a terminal
        status there is the authoritative "this job has already ended" signal.
        A job with no journal entry reads as NOT terminalized — absence is not
        evidence of an outcome, and a job whose entry has not been written yet
        must still be allowed to run.

        Args:
            job_id: The job id to test.

        Returns:
            ``True`` when the stored entry's status is one of the terminal
            statuses (``success|failure|timeout|killed``).
        """
        entry = self._journal.get(job_id)
        if not isinstance(entry, dict):
            return False
        return str(entry.get('status', '')) in TERMINAL_STATUSES

    def _apply_current_cap(self) -> CapResolution:
        """Re-resolve the machine-global cap and apply it to the scheduler.

        Called on every submit, immediately before :meth:`_admit_ready`, for two
        reasons that are really one: an operator's ``config set`` must take effect
        without restarting a machine-global daemon that may be serving other
        projects' builds, and a long-lived daemon must not admit against a cap the
        host stopped agreeing with hours ago. Resolving once at startup gave both
        problems the same shape — a stale cap nobody could see.

        Storing and applying happen HERE, together, which is what keeps the
        resolution ``ping`` reports and the cap admission actually uses the same
        fact. Splitting them would let the daemon report one cap and admit against
        another, which is the class of divergence this deliverable exists to close.

        Cheap enough to run per submit: it is a single small read of one
        machine-global file, on a path that is already about to start a build
        subprocess, and :func:`_machine_config.resolve_max_slots` never raises.

        Returns:
            The resolution now in effect.
        """
        self._cap = resolve_max_slots()
        self._scheduler.set_max_slots(self._cap.value)
        return self._cap

    def _admit_ready(self) -> None:
        """Start every queued job that may start now, and publish this daemon's jobs.

        The jobs are published in the machine-global queue file, where the in-process
        builds see them, and an admission is decided in the same serialized mutation
        (:meth:`_exchange`). The file is written only when a job was added, admitted
        or finished: a poll that changes nothing reads at most, and an idle daemon's
        poll touches no disk at all. After a write that failed the next one is put off,
        and the timer of :meth:`_keep_admitting` makes it. A daemon that stops admits
        nothing: :meth:`end_jobs` ends its jobs and :meth:`_withdraw_jobs` unpublishes them.
        """
        if self._stopping:
            return
        while time.monotonic() >= self._exchange_not_before and (
            self._jobs_changed or (self._scheduler.available_slots() > 0 and self._scheduler.queued_count > 0)
        ):
            if not self._jobs_changed and not self._would_change():
                break
            admitted = self._exchange()
            for entry in admitted:
                if self._is_terminalized(entry.job_id):
                    # The job already reached a terminal status, so this admission is
                    # for a job that has ALREADY ended. Executing it again would
                    # re-run the build, clobber the terminal journal status back to
                    # `running`, and append a SECOND `job_fate` record for a single
                    # terminalization. Release the admission (freeing the slot and the
                    # idempotency fingerprint) instead of running it — one
                    # terminalization can therefore only ever emit one fate.
                    self._scheduler.complete(entry.job_id)
                    self._jobs_changed = True
                    continue
                fault = ''
                try:
                    if self._journal.record_status(entry.job_id, STATUS_RUNNING) is None:
                        fault = _NO_RECORD_FAULT  # a journal without the job has stored no start either
                except Exception as exc:  # the job is admitted, so it starts; the others do too
                    fault = f'{type(exc).__name__}: {exc}'
                if fault:
                    # The one job that does not start: its handover stays, so a later server
                    # could read a record that does not say `running` as a job nobody built.
                    if self._handover_stays and entry.job_id in self._from_handover:
                        self._end_unstarted_job(entry, fault)
                        continue
                    if fault != _NO_RECORD_FAULT:
                        write_daemon_log('job_start_not_stored', job_id=entry.job_id, error=fault)
                self._progress[entry.job_id] = JobProgress()
                self._tasks[entry.job_id] = asyncio.create_task(self._execute(entry.job_id, entry.spec))
            if not admitted:
                break
        self._keep_admitting()

    def _end_unstarted_job(self, entry: JobEntry, fault: str) -> None:
        """End an admitted job of a handover that stays, whose start could not be stored, before it builds.

        Its record still says ``queued``, and the handover names it. Had it built here, a
        server that starts after a kill of this one would find both and send the session to
        build it a second time. So it does not start: it ends as ``killed``, and its slot and
        its directory are free for the next job. Its session builds it, under the rule of
        :meth:`_end_unbuilt_jobs`: only when no later server can build the job as well.

        Args:
            entry: The admitted job.
            fault: Why its start could not be stored.
        """
        job_id = entry.job_id
        write_daemon_log('handover_void', reason='start_not_stored', job_ids=[job_id], error=fault)
        self._scheduler.complete(job_id)
        self._jobs_changed = True
        unbuilt = status_payload(STATUS_KILLED, reason=REASON_HANDOVER_VOID)
        if not self._store_result(job_id, unbuilt) and not void_handover():
            self._store_result(job_id, status_payload(STATUS_KILLED))
        self._audit_job_fate(job_id, STATUS_KILLED, entry.spec)
        self._forget(job_id)
        # A job has ended, so the results that could not be stored earlier are tried again.
        self._store_kept_results(but=job_id)

    def _exchange(self) -> list[JobEntry]:
        """Admit what may start and publish all jobs, in one mutation of the queue file.

        A file that cannot be written fails no job. The admission is then decided on
        what can still be read, the jobs stay marked as unpublished so the next call
        publishes them, and the child of an admitted job waits for every build that runs
        and that the run-alone rule keeps apart from it (``build_queue directory acquire``).

        Returns:
            The entries admitted by this call.
        """
        held = set(self._held_directories())
        admitted: list[JobEntry] = []
        decided = False
        rule = memory_rule()  # read here: the mutation below does no I/O of its own

        def admit(builds: list[MachineBuild]) -> None:
            nonlocal decided
            decided = True
            others = self._outside(builds)
            busy = held | {build.directory for build in others if build.running}
            kept = self._held_jobs()
            waiting, shortage = '', None
            while (entry := self._scheduler.peek_next(busy, others, kept)) is not None:
                # Asked again for each job: one that was admitted a moment ago has not
                # taken its memory yet and adds a reserve for the next.
                shortage = self._memory_shortage_of(entry, others, rule)
                if shortage is not None:
                    waiting = entry.job_id
                    break
                if self._scheduler.admit_next(busy, others, kept) is None:
                    break
                admitted.append(entry)
            self._memory_held, self._memory_shortage = waiting, shortage

        def update(builds: list[MachineBuild]) -> list[dict[str, Any]]:
            admit(builds)
            memory = {WAITS_FOR_FIELD: WAITS_FOR_MEMORY}
            return [
                {**self._job_record(entry), **(memory if self._waits_for_memory(entry) else {})}
                for entry in self._scheduler.entries()
            ]

        started = time.monotonic()
        try:
            exchange_server_jobs(update)
            self._jobs_changed = False
        except Exception as exc:  # a queue file that fails must not stop the builds
            ended = time.monotonic()
            self._exchange_not_before = ended + max(self._poll_interval, _FAILED_EXCHANGE_PAUSE * (ended - started))
            if not self._publish_failed:
                write_daemon_log('queue_publish_failed', error=f'{type(exc).__name__}: {exc}')
            self._jobs_changed = self._publish_failed = True
            if not decided:
                admit(self._machine_builds())
        else:
            self._publish_failed = False
        return admitted

    def _memory_shortage_of(
        self, entry: JobEntry, others: list[MachineBuild], rule: MemoryRule | None = None
    ) -> MemoryShortage | None:
        """Return why memory keeps a queued job from starting, or ``None``.

        Asked through :func:`_build_memory.memory_shortage`, the function the per-directory
        lock of the in-process builds asks too.
        """
        builds = [*others, *(other.as_build() for other in self._scheduler.entries())]
        return memory_shortage(entry.job_id, entry.arrival, builds, time.time(), rule or memory_rule())

    def _waits_for_memory(self, entry: JobEntry) -> bool:
        """Return whether ``entry`` is the job that memory alone holds back."""
        return bool(self._memory_held) and entry.job_id == self._memory_held and self._memory_shortage is not None

    def _would_change(self) -> bool:
        """Return whether an exchange would admit a job or change what the file says.

        A job that memory holds back is asked about on every pass and written only once:
        the pass after memory came back admits it.
        """
        others = self._outside_builds()
        entry = self._scheduler.peek_next(set(self._held_directories()), others, self._held_jobs())
        if entry is None:
            return bool(self._memory_held)
        shortage = self._memory_shortage_of(entry, others)
        if shortage is None:
            return True
        published = self._memory_held == entry.job_id
        if published:
            self._memory_shortage = shortage  # the amounts a waiting session is told
        return not published

    @staticmethod
    def _job_record(entry: JobEntry) -> dict[str, Any]:
        """Return the record of one job for the machine-global queue file."""
        build = describe_command(entry.spec.get('command'))
        admitted = entry.admitted_at > 0
        return {
            'job_id': entry.job_id,
            'state': STATUS_RUNNING if admitted else STATUS_QUEUED,
            'directory': entry.directory,
            'plan_id': entry.plan_id,
            'command': build.arguments,
            'no_parallel': entry.no_parallel,
            'ts': entry.arrival,
            **({'acquired_at': time.time() - (time.monotonic() - entry.admitted_at)} if admitted else {}),
        }

    def _outside(self, builds: list[MachineBuild]) -> list[MachineBuild]:
        """Return the builds that are neither a job of this daemon nor the child of one.

        The scheduler is the authority on this daemon's jobs: the file still states a
        job that finished a moment ago, and that record must not hold back the next.
        """
        own = {entry.job_id for entry in self._scheduler.entries()}
        return [
            build
            for build in builds
            if str(build.record.get('job_id')) not in own
            and ('ticket' in build.record or build.record.get('pid') != os.getpid())
        ]

    def _outside_builds(self) -> list[MachineBuild]:
        """Return the machine's builds outside this daemon, as the queue file states them."""
        return self._outside(self._machine_builds())

    def _machine_builds(self) -> list[MachineBuild]:
        """Return the builds the queue file states; an unreadable file states none."""
        return machine_builds(self._queue_state(), time.time())

    def _keep_admitting(self) -> None:
        """Re-evaluate admission on a timer for as long as a job is queued.

        A waiting client polls on its own, but a queued job whose client has gone must
        still start: a job that runs alone holds back every later build of the machine
        until it has had its turn.
        """
        if self._scheduler.queued_count == 0 and not self._jobs_changed:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        if self._admission_task is None or self._admission_task.done():
            self._admission_task = loop.create_task(self._admit_while_queued())

    async def _admit_while_queued(self) -> None:
        """Call :meth:`_admit_ready` every poll interval until no job is queued."""
        while self._scheduler.queued_count > 0 or self._jobs_changed:
            await asyncio.sleep(self._poll_interval)
            try:
                self._admit_ready()
            except Exception as exc:  # one failed pass must not strand the queue
                write_daemon_log('admission_failed', error=f'{type(exc).__name__}: {exc}')

    def _resolve_job_timeout(self, requested: int | None) -> tuple[int, str]:
        """Return the supervisory bound for a job together with its origin.

        A submit that stated no bound (``requested is None``) gets this daemon's
        configured default unchanged. A submit that DID state one — the routing
        wrapper states the limit the build itself runs under on every submit —
        raises the bound to that request plus :data:`_JOB_TIMEOUT_MARGIN_SECONDS`,
        so the child's own bound is the one that fires and reports. The default
        still floors the result, because the child already enforces the smaller
        bound itself and an outer kill underneath it would only destroy the
        child's diagnosis. The child is ended only
        :data:`_CHILD_WAIT_ALLOWANCE_SECONDS` after this bound, for what it waits
        before it builds.

        The origin names which of the two produced the returned number:
        :data:`TIMEOUT_SOURCE_DAEMON_DEFAULT` when the daemon's own default is
        the bound — including a request too small to raise it — and
        :data:`TIMEOUT_SOURCE_EXPLICIT` only when a request actually raised it.

        Args:
            requested: The spec's explicit bound in seconds, or ``None``.

        Returns:
            ``(bound_seconds, source)`` — the wall-clock bound to run the child
            under, and where it came from.
        """
        if requested is None:
            return self._job_timeout, TIMEOUT_SOURCE_DAEMON_DEFAULT
        raised = requested + _JOB_TIMEOUT_MARGIN_SECONDS
        if raised > self._job_timeout:
            return raised, TIMEOUT_SOURCE_EXPLICIT
        return self._job_timeout, TIMEOUT_SOURCE_DAEMON_DEFAULT

    def _prepare_job_log(self, job_id: str, spec: JobSpec) -> str:
        """Return the job's log path, creating its directory inside the tree.

        The directory is the SUBMITTING PROJECT's own ``.plan/local/marshalld/
        job-logs`` (see :func:`job_log_dir`): the child runs inside that tree, so its
        log belongs there too, a consumer that may read the project can open the
        ``log_file`` the result names, and the log is removed with the worktree. An
        injected ``log_dir`` replaces it for a caller that needs a fixed directory;
        it is never used as a fall-back for a tree that fails. Either way ``job_id``
        — unique per submit — is the FILE name, which is what keeps two jobs of one
        project apart.

        Three things are refused rather than worked around, because each of them
        would put the log somewhere the result's path does not promise: a project
        tree that is not there or holds no ``.plan``, a log directory that resolves
        outside the tree (a symlinked component), and a directory that cannot be
        created. The directory is created ``0o700`` and tightened if it already
        exists wider, so a shared project tree does not publish build output.

        Args:
            job_id: The job identifier (unique per submit).
            spec: The verified job spec, whose ``project_path`` is the tree.

        Returns:
            The absolute path the job's log is to be written at.

        Raises:
            JobLogUnavailable: when the log cannot be written in the tree — the
                tree or its ``.plan`` is missing, the directory cannot be created
                (a read-only tree), or it resolves outside the tree. An injected
                ``log_dir`` is exempt from the tree checks, since it writes no part
                of the submitting tree.
        """
        project_root = Path(canonicalize_root(spec.project_path))
        directory = self._log_dir if self._log_dir is not None else job_log_dir(project_root)
        log_file = str(directory / f'{job_id}.log')
        if self._log_dir is None:
            # The probes touch the tree, so they are inside the logging-failure leg:
            # a directory that cannot be searched is a tree that cannot hold a log.
            try:
                root_ok = project_root.is_dir()
                plan_ok = root_ok and (project_root / '.plan').is_dir()
            except OSError as exc:
                raise JobLogUnavailable(
                    log_file, f'the submitting project tree {project_root} cannot be inspected: {exc}'
                ) from exc
            if not root_ok:
                # A missing tree is not the daemon's to fabricate: creating
                # `.plan/local/...` under a non-existent root would both invent a
                # project tree and hide the real condition behind a later spawn
                # failure. An explicitly injected ``log_dir`` is exempt — it writes
                # no part of the tree, so a tree it does not touch cannot matter.
                raise JobLogUnavailable(log_file, f'the submitting project tree {project_root} is not a directory')
            if not plan_ok:
                raise JobLogUnavailable(
                    log_file, f'the submitting project tree {project_root} holds no .plan directory'
                )
            # No symlinked component between the tree root and the log directory: a
            # symlink would redirect the write outside the tree while the lexical
            # path still looks in-tree. Checked BEFORE anything is created, so the
            # escaped target is not materialised first.
            try:
                probe = project_root
                for part in directory.relative_to(project_root).parts:
                    probe = probe / part
                    if probe.is_symlink():
                        raise JobLogUnavailable(
                            log_file,
                            f'the log directory component {probe} is a symlink, which would place the log outside the tree',
                        )
            except OSError as exc:
                raise JobLogUnavailable(log_file, f'the log directory {directory} cannot be inspected: {exc}') from exc
        # Created one component at a time from the path the log actually lives at,
        # never with `parents=True`: a tree that vanished under the queue must fail
        # the job, not be recreated from a stale check. An injected directory is
        # created as given. The parts come from the resolved directory rather than a
        # second copy of the tuple, so moving the constant moves the creation with it
        # — and a constant whose FIRST part is not `.plan` still creates the directory
        # its logs are written to, instead of creating a shadow under `.plan`. The
        # `.plan` component is the pre-existing anchor: it is required above and is
        # never created or re-moded here. Each other component is created AND
        # tightened through `_ensure_private_directory`, which refuses to follow a
        # symlink: `mkdir(exist_ok=True)` accepts one and the `chmod` that followed
        # resolved it, so a component swapped after the probe could have redirected
        # the mode change.
        try:
            if self._log_dir is None:
                relative = directory.relative_to(project_root)
                anchor = project_root
                for index, part in enumerate(relative.parts):
                    anchor = anchor / part
                    if index == 0 and part == '.plan':
                        continue
                    _ensure_private_directory(anchor)
            else:
                directory.mkdir(mode=_DIR_MODE, parents=True, exist_ok=True)
                _ensure_private_directory(directory)
        except OSError as exc:
            raise JobLogUnavailable(log_file, str(exc)) from exc
        if self._log_dir is None:
            resolved_root = project_root.resolve()
            if not directory.resolve().is_relative_to(resolved_root):
                raise JobLogUnavailable(
                    log_file,
                    f'the log directory {directory} resolves outside the submitting project tree {resolved_root}',
                )
        return log_file

    async def _execute(self, job_id: str, spec_dict: dict[str, Any]) -> None:
        try:
            spec = JobSpec.from_dict(spec_dict)
            log_file = self._prepare_job_log(job_id, spec)
            timeout, timeout_source = self._resolve_job_timeout(spec.timeout)
            payload = await run_job(
                spec.command,
                spec.project_path,
                timeout=timeout,
                timeout_source=timeout_source,
                log_file=log_file,
                progress=self._progress.get(job_id),
                job_id=job_id,
                stop=self._stop_jobs,
                wait_allowance=_CHILD_WAIT_ALLOWANCE_SECONDS,
                on_spawn=lambda pid: self._record_process(job_id, pid),
                cancel=self._cancels.setdefault(job_id, asyncio.Event()),
            )
        except JobLogUnavailable as exc:
            # A tree that cannot hold the job's log fails the JOB, with the condition
            # named: the log belongs in the submitting tree, so there is no other
            # directory to write it to.
            payload = log_file_failure_payload(
                exc.log_file,
                ' '.join(str(token) for token in spec_dict.get('command') or []),
                exc.reason,
            )
        except Exception as exc:  # any failure becomes a terminal result
            payload = status_payload('failure', error=str(exc))
        asked = self._cancels.get(job_id)
        named = payload.get('status') == STATUS_KILLED and payload.get('reason')
        if asked is not None and asked.is_set() and not named:
            # The build ended by itself, or was killed from outside, while it was cancelled.
            # The caller was told that it is cancelled, and its session must read the same.
            payload = status_payload(
                STATUS_KILLED,
                reason=REASON_CANCELLED,
                duration_seconds=payload.get('duration_seconds', 0),
                log_file=payload.get('log_file', ''),
                exit_code=-1,
            )
        # How long this job waited for its directory/slot, carried on the
        # terminal result so the routed client can report the wait it paid.
        payload.setdefault('queued_seconds', self._scheduler.queued_seconds(job_id))
        # The build has ended, so the job leaves the running set whatever happens to its
        # records: a job that stays in it holds back its directory, and one that ran
        # alone every build of the machine.
        try:
            self._store_result(job_id, payload)
            self._audit_job_fate(job_id, str(payload.get('status', '')), spec_dict)
            self._record_duration(job_id, payload)
        finally:
            self._scheduler.complete(job_id)
            self._jobs_changed = True
            self._progress.pop(job_id, None)
            self._tasks.pop(job_id, None)
            self._forget(job_id)
        self._store_kept_results(but=job_id)
        self._admit_ready()

    def _forget(self, job_id: str) -> None:
        """Drop what is kept about a job only while it is open."""
        self._carriable.discard(job_id)
        self._submits.pop(job_id, None)
        self._cancels.pop(job_id, None)

    # -- cancel one build ----------------------------------------------------

    def _cancel(self, request: dict[str, Any]) -> dict[str, Any]:
        """End one job of this daemon: a queued one leaves the queue, a running one ends with its group.

        Its result is ``killed`` with the reason :data:`REASON_CANCELLED`, which is what
        every client that waits for it reads. Without ``force`` only the job of the
        asking working tree is ended, and only when one submit stands behind it. A job
        that has ended is left as it is, and so is one that is being ended.
        """
        job_id = str(request.get('job_id') or '')
        if self._handed_over:
            # The queue is with the next server; the caller asks there.
            return {
                **status_payload(STATUS_REFUSED, reason=REFUSE_HANDOVER, job_id=job_id),
                HANDOVER_SUBMIT_FLAG: True,
            }
        entry = self._scheduler.entry(job_id) if job_id else None
        if entry is None:
            record = self._journal.get(job_id) if job_id else None
            # A result that could not be stored is kept here; the record then still says `running`.
            ended = self._kept_results.get(job_id) or (record or {}).get('result') or {}
            if ended or record is not None:
                return {
                    'status': 'ok',
                    'job_id': job_id,
                    'cancelled': False,
                    'job_status': str(ended.get('status') or (record or {}).get('status', '')),
                    'job_reason': str(ended.get('reason') or ''),
                }
            if any(job_id in (build.build_id, self._identity(build.record)) for build in self._outside_builds()):
                # A build that runs in its own session is ended there, not here.
                return status_payload(STATUS_REFUSED, reason=REFUSE_IN_PROCESS_BUILD, job_id=job_id)
            return status_payload(STATUS_NOT_FOUND, job_id=job_id)
        running = entry.admitted_at > 0
        state = STATUS_RUNNING if running else STATUS_QUEUED
        asked = self._cancels.get(job_id)
        if asked is not None and asked.is_set():
            return {'status': 'ok', 'job_id': job_id, 'cancelled': False, 'job_status': state, 'ending': True}
        forced = request.get('force') is True
        refusal = self._cancel_refusal(entry, request)
        if refusal and not (forced and refusal['reason'] in CANCEL_FORCIBLE):
            return status_payload(STATUS_REFUSED, job_id=job_id, **refusal)
        if running:
            # No later submit joins a build that is being ended.
            self._scheduler.detach(job_id)
            self._cancels.setdefault(job_id, asyncio.Event()).set()
        else:
            self._scheduler.withdraw(job_id)
            self._store_result(job_id, status_payload(STATUS_KILLED, job_id=job_id, reason=REASON_CANCELLED))
            self._audit_job_fate(job_id, STATUS_KILLED, entry.spec)
            self._forget(job_id)
            self._jobs_changed = True
            self._admit_ready()
        write_daemon_log('job_cancelled', job_id=job_id, state=state, forced=forced)
        return {'status': 'ok', 'job_id': job_id, 'cancelled': True, 'job_status': state}

    def _cancel_refusal(self, entry: JobEntry, request: dict[str, Any]) -> dict[str, Any]:
        """Return why the asking session may not end this job by itself, or ``{}`` when it may."""
        tree = request.get('project_path')
        try:
            asking = canonicalize_root(tree) if isinstance(tree, str) and tree else ''
        except OSError:
            asking = ''
        if asking != entry.directory:
            return {'reason': REFUSE_OTHER_TREE}
        submits = self._submits.get(entry.job_id, 1)
        return {'reason': REFUSE_SEVERAL_SUBMITS, 'submits': submits} if submits > 1 else {}

    def _record_process(self, job_id: str, pid: int) -> None:
        """Record the process of a started job, so that it can be ended if this server is killed.

        A record that cannot be written costs the job nothing: the build runs, and the
        log names the job, whose process nobody could end after a kill.
        """
        try:
            self._journal.record_process(job_id, process_identity(pid))
        except Exception as exc:  # the build has started; its record must not end it
            write_daemon_log('job_process_not_stored', job_id=job_id, error=f'{type(exc).__name__}: {exc}')

    def _store_result(self, job_id: str, payload: dict[str, Any]) -> bool:
        """Store the result of an ended job; keep it in memory when that fails.

        A result that cannot be stored (a full disk, an I/O error) is kept for the
        clients that wait for it, with the fault named in ``store_fault``, and the
        daemon log names the job. The journal still says ``running`` for it, which a
        daemon start turns into ``killed``. A journal that holds no readable record of
        the job has stored nothing either, and its result is kept in the same way.

        Returns:
            Whether the result was stored.
        """
        try:
            stored = self._journal.record_result(job_id, payload)
            fault, reason = ('', '') if stored is not None else (_NO_RECORD_FAULT, _STORE_FAULT_NO_RECORD)
        except Exception as exc:  # the store must not decide whether the job ends
            fault, reason = f'{type(exc).__name__}: {exc}', _STORE_FAULT_WRITE
        if not fault:
            self._kept_results.pop(job_id, None)
            return True
        if job_id not in self._kept_results:
            write_daemon_log('job_result_not_stored', job_id=job_id, reason=reason, error=fault)
        self._kept_results.pop(job_id, None)
        self._kept_results[job_id] = {**payload, 'store_fault': fault}
        while len(self._kept_results) > _KEPT_RESULTS_MAX:
            dropped = next(iter(self._kept_results))
            del self._kept_results[dropped]
            write_daemon_log('job_result_dropped', job_id=dropped)
        return False

    def _store_kept_results(self, but: str = '') -> None:
        """Try again to store the results that could not be stored, oldest first.

        Stops at the first write that fails again: the fault is not over, and the next
        job that ends tries again. A job without a record is passed over, because that
        fault is its own and says nothing about the others.
        """
        for job_id, kept in list(self._kept_results.items()):
            if job_id == but:
                continue
            result = {name: value for name, value in kept.items() if name != 'store_fault'}
            if self._store_result(job_id, result):
                continue
            if self._kept_results.get(job_id, {}).get('store_fault') != _NO_RECORD_FAULT:
                break

    # -- upgrade without ending a build ------------------------------------

    @property
    def handed_over(self) -> bool:
        """Whether this daemon gave its queue to the next one and exits for that reason."""
        return self._handed_over

    def _held_jobs(self) -> set[str]:
        """Return the ids of the queued jobs a pending upgrade keeps for the next server."""
        if self._upgrade is None:
            return set()
        # A job stays carriable while it runs, and a running one is a build like any other.
        return self._carriable & {entry.job_id for entry in self._scheduler.queued()}

    def _open_before_exit(self) -> list[str]:
        """Return the ids of the jobs that end here before an upgrade: the running ones first.

        A queued job counts when one of its sessions has a client that builds in process
        as soon as it loses the server (:data:`HANDOVER_SUBMIT_FLAG`).
        """
        return [
            entry.job_id
            for entry in self._scheduler.entries()
            if entry.admitted_at > 0 or entry.job_id not in self._carriable
        ]

    def _upgrade_state(self) -> dict[str, Any]:
        """Return what ``ping`` and ``queue`` say about a pending upgrade."""
        if self._upgrade is None:
            return {'upgrade': 'none'}
        return {'upgrade': UPGRADE_PENDING, 'upgrade_waits_for': self._open_before_exit()}

    @staticmethod
    def _carrier_of(request: dict[str, Any]) -> dict[str, int]:
        """Read the identity of the process that carries an upgrade out: two numbers, nothing else."""
        stated = request.get('carrier')
        stated = stated if isinstance(stated, dict) else {}
        return {
            name: value
            for name in ('pid', PID_STARTED_FIELD)
            if isinstance(value := stated.get(name), int) and not isinstance(value, bool)
        }

    def _request_upgrade(self, request: dict[str, Any]) -> dict[str, Any]:
        """Accept an upgrade: start no queued job from now on, and say which builds it waits for.

        The request names the process that will start the new version, and nothing about
        that version. The newest request wins: the process of an earlier one is refused
        when it asks for the handover. Nothing is ended and nothing is shortened.

        ``server_pid`` says which server the request is for. That process waits for the
        exit of the server it names, so one that names another is refused: this server
        would leave and nobody would start the next one.
        """
        if request.get('server_pid', os.getpid()) != os.getpid():
            return status_payload(STATUS_REFUSED, reason=REFUSE_OTHER_SERVER)
        carrier = self._carrier_of(request)
        if 'pid' not in carrier or not record_is_live(carrier):
            return {'status': 'error', 'error': 'invalid_carrier'}
        if self._stopping:
            return status_payload(STATUS_REFUSED, reason=REFUSE_DAEMON_STOPPING)
        replaced = self._upgrade is not None
        self._upgrade = carrier
        waits_for = self._open_before_exit()
        write_daemon_log('upgrade_pending', carrier_pid=carrier['pid'], replaced=replaced, waits_for=waits_for)
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop is not None and (self._upgrade_task is None or self._upgrade_task.done()):
            self._upgrade_task = loop.create_task(self._watch_carrier())
        return {
            'status': UPGRADE_PENDING,
            'replaced': replaced,
            'in_flight': self._scheduler.running_count,
            'queued': self._scheduler.queued_count,
            'waits_for': waits_for,
        }

    async def _watch_carrier(self) -> None:
        """Take the upgrade back when the process that carries it out is gone."""
        while self._upgrade is not None and not self._handed_over:
            if not record_is_live(self._upgrade):
                self._cancel_upgrade('carrier_gone')
                return
            await asyncio.sleep(self._poll_interval)

    def _cancel_upgrade(self, reason: str) -> None:
        """End a pending upgrade and go on with the queue; ``daemon.log`` says why."""
        write_daemon_log('upgrade_cancelled', reason=reason, queued=self._scheduler.queued_count)
        self._upgrade = None
        self._admit_ready()

    def _hand_over(self, request: dict[str, Any]) -> dict[str, Any]:
        """Write the queued jobs down for the next server and leave, once no build is open here.

        Asked by the process that carries the pending upgrade out, again and again until
        the answer is ``ok``. The jobs are named with their arrival, their order and the
        project whose turn is next; their specs stay in their records. A handover that
        cannot be written ends the upgrade and not the server. When a part of it stays on the
        disk, a later server may read that nobody started its jobs, so this one starts none of
        them (:meth:`_void_queue`). A server that is told to stop hands nothing over. Asked
        again after the handover, the same process gets the same answer, because the first one
        may not have reached it.
        """
        if self._upgrade is None:
            return status_payload(STATUS_REFUSED, reason=REFUSE_NOT_PENDING)
        if self._carrier_of(request) != self._upgrade:
            return status_payload(STATUS_REFUSED, reason=REFUSE_SUPERSEDED)
        if self._handed_over:
            return {'status': 'ok', 'handed_over': list(self._handed_over_jobs)}
        if self._stopping:
            return status_payload(STATUS_REFUSED, reason=REFUSE_DAEMON_STOPPING)
        waits_for = self._open_before_exit()
        if waits_for or self._tasks:
            return status_payload(STATUS_REFUSED, reason=REFUSE_BUILDS_OPEN, waits_for=waits_for)
        queued = self._scheduler.queued()
        now = time.monotonic()
        payload = {
            'state': STATE_HANDED_OVER,
            'version': VERSION,
            'written_epoch': time.time(),
            'server_pid': os.getpid(),
            # Who starts the next server: the process of a replaced upgrade may look only now.
            'carrier': self._upgrade,
            'projects': self._scheduler.project_order(),
            'next_project': self._scheduler.next_project(),
            'jobs': [
                {
                    'job_id': entry.job_id,
                    'arrival': entry.arrival,
                    'waited_seconds': max(0.0, now - entry.enqueued_at),
                    'submits': self._submits.get(entry.job_id, 1),
                }
                for entry in queued
            ],
            'answered_submits': self._answered_submits.to_hand_over(),
        }
        try:
            announce_handover(payload)
        except Exception as exc:  # the queue stays here, and so does the server
            clear_handover()  # the write may have failed after the file was in its place
            write_daemon_log('handover_not_written', error=f'{type(exc).__name__}: {exc}')
            if handover_remains():
                self._void_queue('not_removed')
            self._cancel_upgrade(REFUSE_HANDOVER_NOT_WRITTEN)
            return status_payload(STATUS_REFUSED, reason=REFUSE_HANDOVER_NOT_WRITTEN)
        self._handed_over = True
        self.stop_admitting()
        self._scheduler.withdraw_queued()
        self._jobs_changed = True
        self._handed_over_jobs = job_ids = [entry.job_id for entry in queued]
        write_daemon_log('handed_over', job_ids=job_ids)
        if self._leave is not None:
            self._leave.set()
        return {'status': 'ok', 'handed_over': job_ids}

    def _take_handover(self) -> set[str]:
        """Queue the jobs the server before this one handed over, and return their ids.

        The file is marked as taken before a job is, so a second start takes none, and it
        stays until this server serves (:meth:`_end_handover`): the clients that find no
        server meanwhile go on waiting. A handover that is too old, already taken, of
        another version or cannot be marked is void: its jobs end as ``killed`` with
        :data:`REASON_HANDOVER_VOID`. So is one that cannot be read. The list beside it
        (:func:`_build_server_handover.waiting_jobs`) then names the jobs that end that way,
        and any other open job ends as after a crash. The list is removed before a job is
        taken, and nothing is taken when that fails.
        Each job is checked against the registration again; one that no longer passes ends
        as ``killed`` with :data:`REASON_NOT_TAKEN_OVER`.
        """
        try:
            handover = open_handover()
        except UnreadableHandover as exc:
            waiting = waiting_jobs()
            write_daemon_log(
                'handover_void', reason='unreadable', file=HANDOVER_FILENAME, error=str(exc), job_ids=waiting
            )
            self._end_unbuilt_jobs({'jobs': [{'job_id': job_id} for job_id in waiting]}, but=set())
            return set()
        if handover is None:
            return set()
        named = handover.get('jobs')
        listed = named if isinstance(named, list) else []
        # Also of a void handover: a submit that comes again then reads how its job ended.
        self._answered_submits.take_over(handover.get('answered_submits'))
        if not may_be_taken(handover):
            void = 'too_old_or_taken'
        elif handover.get('version') != VERSION:
            void = 'version'
        else:
            void = '' if forget_waiting_jobs() and mark_taken(process_identity(os.getpid())) else 'not_marked'
        if void:
            write_daemon_log('handover_void', reason=void)
            self._end_unbuilt_jobs(handover, but=set())
            return set()
        registry = read_registry()
        taken: list[str] = []
        refused: dict[str, str] = {}
        for job in listed:
            job_id = str(job.get('job_id') or '') if isinstance(job, dict) else ''
            entry = self._journal.get(job_id) if job_id else None
            if entry is None or entry.get('status') != STATUS_QUEUED:
                continue
            refusal = self._restore_job(job_id, entry, job, registry)
            if not refusal:
                taken.append(job_id)
                continue
            refused[job_id] = refusal
            spec = entry.get('spec')
            self._store_result(job_id, status_payload(STATUS_KILLED, reason=REASON_NOT_TAKEN_OVER, refusal=refusal))
            self._audit_job_fate(job_id, STATUS_KILLED, spec if isinstance(spec, dict) else {})
        self._scheduler.restore_rotation(
            [str(project) for project in handover.get('projects') or []], str(handover.get('next_project') or '')
        )
        write_daemon_log('handover_taken', job_ids=taken, refused=refused)
        return set(taken)

    def _take_queue(self) -> set[str]:
        """Take the handover (:meth:`_take_handover`); a fault ends the jobs it left out, not the start."""
        try:
            return self._take_handover()
        except Exception as exc:  # a handover that fails is void, and the start goes on
            write_daemon_log('handover_void', reason=f'{type(exc).__name__}: {exc}')
            taken = {entry.job_id for entry in self._scheduler.queued()}
            self._end_unbuilt_jobs(read_handover(), but=taken)
            return taken

    def _end_open_jobs(self, taken: set[str]) -> list[str]:
        """Mark the jobs the server before this one left open as ``killed``; return their ids.

        A job of the handover whose result could not be stored a moment ago gets that
        result, so the reason in it outlives this server.
        """
        kept = {
            job_id: {name: value for name, value in result.items() if name != 'store_fault'}
            for job_id, result in self._kept_results.items()
        }
        try:
            replayed = self._journal.replay_on_restart(keep=taken, results=kept)
        except OSError:
            # Journal replay is best-effort — it reads and rewrites the on-disk
            # journal, either of which can raise OSError. A replay failure must
            # never abort daemon startup; the unreplayed records are simply
            # carried to the next start's replay.
            return []
        for job_id in replayed:
            self._kept_results.pop(job_id, None)
        return replayed

    def _end_unbuilt_jobs(self, handover: dict[str, Any] | None, *, but: set[str]) -> None:
        """Give the queued jobs of a handover the result that nobody built them.

        A session that still asks for one builds it in process. It is sent to build only when
        no later server can build the job as well: its result is stored, or the handover can
        no longer be taken (:func:`_build_server_handover.void_handover`). Otherwise the job
        ends as ``killed`` without a reason, and no session builds it.

        Args:
            handover: The handover that names the jobs.
            but: The ids of the jobs this server builds.
        """
        named = (handover or {}).get('jobs')
        for job in named if isinstance(named, list) else []:
            job_id = str(job.get('job_id') or '') if isinstance(job, dict) else ''
            if not job_id or job_id in but:
                continue
            try:
                entry = self._journal.get(job_id)
                if entry is None or entry.get('status') != STATUS_QUEUED:
                    continue
                spec = entry.get('spec')
                unbuilt = status_payload(STATUS_KILLED, reason=REASON_HANDOVER_VOID)
                if not self._store_result(job_id, unbuilt) and not void_handover():
                    self._store_result(job_id, status_payload(STATUS_KILLED))
                self._audit_job_fate(job_id, STATUS_KILLED, spec if isinstance(spec, dict) else {})
            except Exception as exc:  # one record that fails must not keep the others open
                write_daemon_log('job_fate_not_stored', job_id=job_id, error=f'{type(exc).__name__}: {exc}')

    def _claim_queue(self, taken: set[str]) -> None:
        """Say that this server builds the jobs it took, before it answers anyone.

        A session whose waiting time is over says the same of itself in the same file
        (:func:`_build_server_handover.give_up_handover`), and the first one decides. When
        this server is not the first, its jobs end here as :data:`REASON_HANDOVER_VOID`.
        """
        if not taken:
            return
        if mark_served(process_identity(os.getpid())):
            self._from_handover = sorted(taken)
            return
        self._void_queue('not_claimed')

    def _void_queue(self, reason: str) -> None:
        """End every queued job as :data:`REASON_HANDOVER_VOID`: its sessions build it, and this server does not."""
        queued = [entry.job_id for entry in self._scheduler.withdraw_queued()]
        write_daemon_log('handover_void', reason=reason, job_ids=queued)
        for job_id in queued:
            self._forget(job_id)
        self._jobs_changed = True
        self._end_unbuilt_jobs({'jobs': [{'job_id': job_id} for job_id in queued]}, but=set())

    def _end_handover(self) -> None:
        """Remove the handover, once this server answers the clients that waited for it.

        The jobs it took are written down first, for a session that finds neither an answer
        nor the handover later. When they cannot be, the handover stays and says the same.

        A handover that was not ended for certain is remembered: a later server may find it,
        so a job of it whose start cannot be stored does not start (:meth:`_admit_ready`).
        """
        if self._from_handover:
            try:
                note_taken_jobs(process_identity(os.getpid()), self._from_handover)
            except OSError as exc:
                write_daemon_log('handover_not_removed', error=f'{type(exc).__name__}: {exc}')
                self._handover_stays = True
                return
        if not clear_handover():
            write_daemon_log('handover_not_removed')
            self._handover_stays = True

    def _restore_job(self, job_id: str, entry: dict[str, Any], job: dict[str, Any], registry: dict[str, Any]) -> str:
        """Queue one handed-over job; return why not, or ``''`` when it is queued."""
        try:
            spec = JobSpec.from_dict(entry.get('spec') or {})
        except ValueError:
            return 'invalid_job'
        outcome = verify_submit(
            spec,
            registry,
            baseline_interpreter=self._baseline_interpreter,
            common_dir_resolver=self._common_dir_resolver,
        )
        if not outcome.accepted or outcome.record is None:
            return str(outcome.reason or 'refused')
        if not Path(spec.project_path).is_dir():
            # The tree was removed while its job waited: there is nothing left to build.
            return 'project_path_missing'
        arrival = seconds_of(job.get('arrival')) or seconds_of(entry.get('created_epoch')) or time.time()
        restored = self._scheduler.restore(
            job_id,
            spec.to_dict(),
            str(outcome.record.get('canonical_root', '')),
            canonicalize_root(spec.project_path),
            arrival,
            seconds_of(job.get('waited_seconds')) or 0.0,
        )
        if not restored:
            # Named twice in one handover: the job is queued once and nothing is ended.
            return '' if self._scheduler.entry(job_id) is not None else 'same_build_already_queued'
        submits = job.get('submits')
        self._submits[job_id] = submits if isinstance(submits, int) and not isinstance(submits, bool) else 1
        self._carriable.add(job_id)
        return ''

    # -- shutdown ----------------------------------------------------------

    def stop_admitting(self) -> None:
        """Take no more jobs and start none: every later submit is refused by name."""
        self._stopping = True

    async def end_jobs(self) -> None:
        """End every job of a daemon that stops, and give each its ``killed`` result.

        A queued job gets the result at once and never starts. A running job is ended
        together with its process group by its own :func:`run_job`, which this call
        waits for. A job whose task has not ended after the grace of its group is
        cancelled, which kills the group at once, and this call waits for that too,
        so no build is left running when the daemon exits. The cancelled job gets its
        ``killed`` result here (:meth:`_end_cancelled_job`), so every job has one when
        this call returns and every client that waits for one is answered.
        """
        self.stop_admitting()
        for entry in self._scheduler.withdraw_queued():
            payload = status_payload(
                STATUS_KILLED,
                reason=REASON_DAEMON_SHUTDOWN,
                queued_seconds=max(0, int(time.monotonic() - entry.enqueued_at)),
            )
            try:
                self._store_result(entry.job_id, payload)
                self._audit_job_fate(entry.job_id, STATUS_KILLED, entry.spec)
            except Exception as exc:  # one record that fails must not keep the others open
                write_daemon_log('job_fate_not_stored', job_id=entry.job_id, error=f'{type(exc).__name__}: {exc}')
        self._jobs_changed = True
        self._stop_jobs.set()
        running = dict(self._tasks)
        if not running:
            return
        bound = _marshalld_supervisor._SHUTDOWN_KILL_GRACE_SECONDS + _SHUTDOWN_REAP_SECONDS
        _done, late = await asyncio.wait(running.values(), timeout=bound)
        if not late:
            return
        for task in late:
            task.cancel()
        # The cancellation makes each of these jobs kill its process group; the daemon
        # must not exit before it has.
        await asyncio.wait(late, timeout=_SHUTDOWN_REAP_SECONDS)
        for job_id, task in running.items():
            if task in late:
                self._end_cancelled_job(job_id)

    def _end_cancelled_job(self, job_id: str) -> None:
        """Give a job whose task the shutdown cancelled its ``killed`` result.

        The cancelled task stores nothing, and without a result the client that waits
        for the job would get no answer before its connection is closed.
        """
        entry = self._scheduler.entry(job_id)
        if entry is None:
            return
        progress = self._progress.get(job_id)
        payload = status_payload(
            STATUS_KILLED,
            reason=REASON_DAEMON_SHUTDOWN,
            duration_seconds=int(progress.elapsed()) if progress else 0,
            queued_seconds=self._scheduler.queued_seconds(job_id),
        )
        try:
            self._store_result(job_id, payload)
            self._audit_job_fate(job_id, STATUS_KILLED, entry.spec)
        except Exception as exc:  # one record that fails must not keep the others open
            write_daemon_log('job_fate_not_stored', job_id=job_id, error=f'{type(exc).__name__}: {exc}')
        finally:
            self._scheduler.complete(job_id)
            self._jobs_changed = True
            self._progress.pop(job_id, None)
            self._tasks.pop(job_id, None)

    async def _answer_clients(self) -> None:
        """Give the open connections a moment to send their answer, then close the rest."""
        waiting = [task for task in self._clients if not task.done()]
        if not waiting:
            return
        _done, late = await asyncio.wait(waiting, timeout=_SHUTDOWN_ANSWER_SECONDS)
        for task in late:
            task.cancel()
        if late:
            await asyncio.wait(late, timeout=_SHUTDOWN_ANSWER_SECONDS)

    # -- socket server -----------------------------------------------------

    async def serve(self) -> None:
        """Bind the Unix socket and serve requests until cancelled.

        A readiness marker is published before any start-up work and removed
        only once the socket is bound and the pidfile written, so a concurrent
        ``start`` can tell this daemon is still coming up (and must neither spawn
        a second one nor unlink its socket / pidfile). The marker is cleared on
        every exit path, including a start-up failure.
        """
        ensure_daemon_dir()
        existing_starting = read_starting_pid()
        if existing_starting is not None and existing_starting != os.getpid():
            raise DaemonAlreadyRunning(existing_starting)
        write_starting_marker(os.getpid())
        try:
            await self._serve_bound()
        finally:
            clear_starting_marker()

    async def _serve_bound(self) -> None:
        """Run the start-up sequence and serve until cancelled.

        Split from :meth:`serve` so the readiness marker is cleared on every exit
        path — a raised ``DaemonAlreadyRunning``, a bind failure, or cancellation
        — without duplicating the cleanup.
        """
        # Install shutdown handlers BEFORE the pre-bind work, so a SIGTERM that
        # arrives during start-up is observed (logged) rather than taking the
        # process default and leaving no trace.
        stop_event = self._leave = asyncio.Event()
        loop = asyncio.get_running_loop()
        installed_signals: list[int] = []

        def _on_signal(signum: int) -> None:
            write_daemon_log('signal', pid=os.getpid(), signum=int(signum))
            self.stop_admitting()
            stop_event.set()

        for signum in (signal.SIGTERM, signal.SIGINT):
            try:
                loop.add_signal_handler(signum, _on_signal, signum)
                installed_signals.append(signum)
            except (NotImplementedError, RuntimeError):
                # A loop that cannot install a handler falls back to serve_forever;
                # the process default (terminate) still applies.
                pass
        rotate_log(log_path())
        stale_socket_takeover(socket_path(), pidfile_path())
        # A server that was killed left its builds running. They are ended before their
        # jobs are recorded as `killed`, so that state is true of every one of them.
        log_builds_left_behind(self._journal.directory)
        taken = self._take_queue()
        replayed = self._end_open_jobs(taken)
        # Second terminalization seam: a job the previous daemon left in flight
        # was just forced to `killed`, which IS its real fate — emit it so the
        # operator log can distinguish an abandoned job from a completed one long
        # after the journal entry has been GC'd.
        try:
            for replayed_job_id in replayed:
                entry = self._journal.get(replayed_job_id)
                spec = entry.get('spec', {}) if isinstance(entry, dict) else {}
                self._audit_job_fate(
                    replayed_job_id,
                    STATUS_KILLED,
                    spec if isinstance(spec, dict) else {},
                )
        except OSError:
            # Re-reading each replayed entry for its attribution touches the disk;
            # like the replay and GC guards around it, a failure here must never
            # abort daemon startup.
            pass
        self._claim_queue(taken)
        server = await asyncio.start_unix_server(self._on_client, path=str(socket_path()))
        os.chmod(socket_path(), _SOCKET_MODE)
        write_pid(pidfile_path(), os.getpid())
        # The socket is bound and the pidfile written — the daemon is READY. Clear
        # the readiness marker NOW (the finally below is only the crash/unwind
        # safety net), so its presence means exactly "still starting".
        clear_starting_marker()
        self._end_handover()
        # Drop the job records of an earlier daemon: their process id may meanwhile
        # belong to another live process, which would make them count. The write may
        # wait for the file's guard, so the bind does not wait for it.
        self._jobs_changed = True
        self._keep_admitting()
        # Start the retention pass OFF the serving path: it streams the (possibly
        # large) interaction audit into a pruned copy in a worker thread, so the
        # bind never waits on it and a readiness ping is answered meanwhile.
        self._schedule_retention()
        self._history_task = asyncio.create_task(self._fill_history(before=time.time()))
        self._record_retention_task = asyncio.create_task(self._keep_removing_old_records(self._history_task))
        try:
            async with server:
                if installed_signals:
                    await stop_event.wait()
                    # Before the socket closes: no build runs on without a server, and
                    # every client that waits gets the end state of its job. A server
                    # that handed its queue over has no build left and ends none.
                    if not self._handed_over:
                        await self.end_jobs()
                    await self._answer_clients()
                else:
                    await server.serve_forever()
        finally:
            self._withdraw_jobs()

    def _withdraw_jobs(self) -> None:
        """Take this daemon's jobs out of the queue file when it stops.

        A child that is still running keeps its directory under its own process id. A
        file that cannot be written keeps the records, and they count for nothing once
        this process is gone.
        """
        for task in (self._admission_task, self._record_retention_task):
            if task is not None:
                task.cancel()
        with contextlib.suppress(Exception):
            exchange_server_jobs(lambda _builds: [])

    def _schedule_retention(self) -> None:
        """Start the interaction-audit retention pass without blocking the bind.

        The pass runs as a background task on the already-running loop and does
        its work in a worker thread (:func:`asyncio.to_thread`), so the Unix
        socket accepts and answers requests while it streams. Best-effort by
        contract, exactly as the previous in-line call was: a retention failure
        must never abort startup or serving.
        """
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:  # pragma: no cover - serve() always runs in a loop
            self._run_retention_blocking()
            return
        self._retention_task = loop.create_task(self._run_retention())

    async def _fill_history(self, before: float) -> None:
        """Fill the history from the existing job records, once per history file.

        The records are read in a worker thread, so requests are answered
        meanwhile; the result is merged on the event loop, the only place that
        changes the history. A failure leaves the history as it is and the next
        start tries again.

        Args:
            before: Records finished from this time on, in epoch seconds, belong to
                this daemon, which adds their durations itself.
        """
        try:
            if self._history.records_merged:
                return
            registry = read_registry()

            def canonical_root_of(project_path: str) -> str:
                record = find_project_for_root(registry, project_path) if project_path else None
                return str(record.get('canonical_root', '')) if record is not None else ''

            found = await asyncio.to_thread(samples_from_records, self._journal.directory, canonical_root_of, before)
            self._history.merge_records(found, before)
        except Exception:  # the history is a convenience; never abort serving
            pass

    async def _keep_removing_old_records(self, history_filled: asyncio.Task[None]) -> None:
        """Remove the records of long-ended jobs once the history is filled, then once a day.

        The first pass waits for the history: the durations are taken from the
        records, so a record must not go before its duration is kept. Each pass
        reads every record of the journal in a worker thread, so requests are
        answered meanwhile.

        Args:
            history_filled: The task that fills the history from the records.
        """
        await asyncio.gather(history_filled, return_exceptions=True)
        while True:
            await self._remove_old_records()
            await asyncio.sleep(_RECORD_RETENTION_INTERVAL_SECONDS)

    async def _remove_old_records(self) -> None:
        """Run one pass of :meth:`Journal.gc`; a history that is not filled removes nothing."""
        try:
            if self._history.records_merged:
                await asyncio.to_thread(self._journal.gc)
        except Exception as exc:  # retention is best-effort; never abort serving
            write_daemon_log('record_retention_failed', error=f'{type(exc).__name__}: {exc}')

    async def _run_retention(self) -> None:
        """Run :meth:`InteractionAudit.gc` in a worker thread, swallowing failures."""
        try:
            await asyncio.to_thread(self._interaction_audit.gc)
        except Exception:  # retention is best-effort; never abort serving
            pass

    def _run_retention_blocking(self) -> None:
        """Run the retention pass synchronously when no loop is running."""
        try:
            self._interaction_audit.gc()
        except Exception:  # retention is best-effort; never abort startup
            pass

    async def _on_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        current = asyncio.current_task()
        if current is not None:
            self._clients.add(current)
            current.add_done_callback(self._clients.discard)
        try:
            request = await read_frame(reader)
            response = await self.handle_request(request)
            await write_frame(writer, response)
        except FrameError:
            pass
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()


# =============================================================================
# Entry point
# =============================================================================


def build_daemon() -> Daemon:
    """Construct a :class:`Daemon` with config-resolved slots, a journal, and an interaction audit.

    The slot cap comes from the MACHINE-GLOBAL ``machine-config.json`` via
    :func:`_machine_config.resolve_max_slots`, which consults no working
    directory. That is load-bearing here rather than incidental: :func:`main`
    calls :func:`double_fork` — which ``chdir('/')`` — BEFORE calling this
    function, so the previous cwd-relative ``marshal.json`` read walked up from
    ``/``, found no repository, and silently produced the default cap,
    indistinguishable from a deliberately configured one. With the
    machine-global resolver nothing in the daemon reads a cwd-relative path at
    all, so the daemon's cap is the same value every other consumer on the host
    resolves.

    The resolution is seeded into the :class:`Daemon` as well as sized into the
    :class:`Scheduler` — ONE resolution feeding both, so the cap ``ping`` reports
    and the cap admission applies cannot start out disagreeing. It is a seed, not
    the daemon's final answer: :meth:`Daemon._apply_current_cap` re-resolves on
    every submit, so the reportable fact is whether a resolution reached its
    source, never the order of calls in :func:`main`.
    """
    cap = resolve_max_slots()
    scheduler = Scheduler(max_slots=cap.value)
    journal = Journal()
    interaction_audit = InteractionAudit()
    return Daemon(
        scheduler=scheduler,
        journal=journal,
        interaction_audit=interaction_audit,
        cap_resolution=cap,
    )


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='marshalld', allow_abbrev=False)
    sub = parser.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run', help='Run the daemon (double-forks unless --foreground).', allow_abbrev=False)
    run.add_argument(
        '--foreground',
        action='store_true',
        help='Run in the foreground without daemonizing (for supervision / tests).',
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: ``run`` starts the daemon.

    Every exit the daemon can observe leaves a trace in TWO places: a
    ``daemon.log`` line (the double fork's stdio goes to ``/dev/null``, so this is
    the only destination) and a lifecycle-audit action, so a clean SIGTERM exit,
    a refusal to start a second daemon, and an uncaught exception are each
    distinguishable from an external SIGKILL — which no handler can observe — in
    the same store the control verbs write to.
    """
    args = _build_arg_parser().parse_args(argv)
    if args.command == 'run':
        if not args.foreground:
            double_fork()
        pid = os.getpid()
        # write_daemon_log rotates first, so this run's start line lands in the
        # fresh current generation rather than the one it renames to `.1`.
        write_daemon_log('started', pid=pid, version=VERSION)
        try:
            daemon = build_daemon()
            asyncio.run(daemon.serve())
        except DaemonAlreadyRunning as exc:
            write_daemon_log('start_refused', pid=pid, reason=str(exc))
            write_lifecycle_audit('daemon_start_refused', pid=pid, reason=str(exc))
            print(f'marshalld: {exc}', file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            write_daemon_log('exit', pid=pid, reason='keyboard_interrupt')
            write_lifecycle_audit('daemon_exit', pid=pid, reason='keyboard_interrupt')
            return 0
        except BaseException as exc:
            error = f'{type(exc).__name__}: {exc}'
            write_daemon_log('uncaught_exception', pid=pid, error=error)
            write_lifecycle_audit('daemon_uncaught_exception', pid=pid, error=error)
            raise
        else:
            reason = 'handover' if getattr(daemon, 'handed_over', False) else 'signal'
            write_daemon_log('exit', pid=pid, reason=reason)
            write_lifecycle_audit('daemon_exit', pid=pid, reason=reason)
    return 0


if __name__ == '__main__':
    sys.exit(main())
