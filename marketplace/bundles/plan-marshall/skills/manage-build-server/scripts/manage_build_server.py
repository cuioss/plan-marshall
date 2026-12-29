#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""manage-build-server — the operator control surface for ``marshalld``.

Notation: ``plan-marshall:manage-build-server:manage_build_server``

This is the user-invocable control skill's executor: the deterministic verbs the
operator drives to enrol a project and manage the machine-global build-server
daemon. It is the **operator-interactivity wall** (S1) — ``register`` /
``unregister`` write the machine-global ``registry.json`` and live ONLY here,
never in a dispatch's ``skills[]``, so a plan can never launder itself onto the
served set. The daemon is strictly opt-in: registration IS the enable signal —
there is no config knob that turns the daemon on and nothing git-tracked that
does. That statement is about the ENABLE signal specifically; the build-slot cap
and the memory reserve do have a machine-wide setting, reached through the
``config`` verbs below and stored in the machine-global ``machine-config.json``
(host state, still nothing git-tracked).

Verbs:

* ``register`` / ``unregister`` — upsert / drop a project in the machine-global
  registry via the shared :mod:`_build_server_registry` module (each mutation
  appends a registration audit line inside that module).
* ``start`` — launch the daemon detached, pinned to the verified bundle copy of
  :mod:`marshalld` co-located with THIS control skill (S5: the daemon runs from
  the same verified plugin-cache/bundle version that owns the control surface,
  never a project-local executor an attacker could tamper with). Refuses to
  start a second daemon when one is already live. Reports ``running: true`` only
  once the socket answers a ping: after spawning it waits a bounded interval for
  a reply, and a bound that passes reports ``readiness: starting`` with
  ``running: false`` rather than a started daemon.
* ``stop`` — forced stop: ``SIGTERM`` then ``SIGKILL`` after a grace window, then
  clean up the socket / pidfile.
* ``drain`` — graceful stop: request the daemon to shut down (``SIGTERM``) and
  wait for it to exit on its own, without escalating to ``SIGKILL``. The daemon
  ends its running and its queued jobs as ``killed``, as it does on ``stop``.
* ``status`` — ping the daemon over its ``0600`` socket and report the running
  version, the daemon's in-flight / queued job counts (``unknown`` when the
  daemon did not send them — never ``0``, which would read as idle), the builds
  of the machine with their expected starts and ends, the build-slot cap the
  RUNNING daemon is applying with its ``max_slots_source`` (``unknown`` for a
  daemon predating the cap fields; an ``invalid`` or ``unreadable`` source also
  gets a ``max_slots_warning`` line), and the binary the RUNNING process is
  executing (``running_binary_path``, read from the live process) alongside the
  resolve-now path (``resolved_binary_path``); ``binary_diverges`` flags
  a stale daemon and an undeterminable running provenance is ``unknown``, never
  the resolved path (S5, D4). ``stale`` and ``code_changed`` say whether the
  server is the present code, and ``upgrade`` names a pending upgrade. Reports
  ``down`` with a named reason when the daemon is unreachable.
* ``install`` — idempotent version-pinned start (a no-op when already running).
* ``upgrade`` — replace the running daemon by the verified version (S7). An idle
  daemon is drained and the new one started. A daemon that runs or holds builds
  ends none of them: the verb answers ``upgrade: pending`` and starts the detached
  ``carry-upgrade`` process, which carries the upgrade out when the builds have
  ended. ``--force`` ends the builds and upgrades now. Reports ``drain_exited``
  and ``already_running`` — the two fields that can carry a FAILED upgrade — and
  sets ``status: error`` with a ``reason`` when no new daemon took over, so a
  caller never has to read success out of the word alone.
* ``logs`` — read-only, project-scoped inspection of the daemon's central
  ``interaction-audit.log`` (the derived per-project view); never mutates it.
  Each row is rendered with an explicit ``kind`` label, and an interaction row
  carries its request-scoped ``request_status`` and the job's ``fate`` as two
  separate columns, so a per-request row can never be misread as a job record.
* ``config get`` — report the machine-global build-slot cap with its source and
  path, the memory rule with its reserve, plus the caller project's per-repo
  ``build.queue.max_slots``: ``absent``, or its value together with
  ``in_effect: false``. Read-only.
* ``config set --max-slots N`` — set the machine-global cap. The unconditional
  writer, and therefore the only verb that can repair an invalid or unreadable
  machine-config value. A running daemon applies it on its next submit.
* ``config set --memory-reserve-mb N`` — set the memory that must stay available
  before one more build starts; ``0`` turns the rule off. Alone or with
  ``--max-slots``.
* ``config migrate`` — move the caller repository's ``build.queue.max_slots`` to
  its machine-global home in one step. It copies the value ONLY when nothing is
  set machine-wide, then removes the per-repo key; when the two values differ it
  changes NEITHER file and reports both. It never picks a winner — a per-caller
  cap over one shared queue is a disagreement to surface, not to silently
  resolve.

Every lifecycle verb appends one JSON-lines entry to the append-only lifecycle
audit log (``lifecycle-audit.log`` under the daemon state dir) so the daemon's
operational history stays reconstructable alongside the registration audit.

Usage:
    python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server register
    python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server start
    python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server status
    python3 .plan/execute-script.py plan-marshall:manage-build-server:manage_build_server stop
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import select
import signal
import socket
import subprocess
import sys
import time
from argparse import Namespace
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import marshalld
from _build_directory_state import process_identity, record_is_live
from _build_execute_factory import routable_notations
from _build_memory import memory_rule
from _build_server_handover import clear_handover, handover_path, read_handover
from _build_server_protocol import FrameError, queue_view, recv_frame, send_frame
from _build_server_registry import (
    canonicalize_root,
    find_project_for_root,
    get_project,
    read_registry,
    register_project,
    unregister_project,
)
from _machine_config import (
    SOURCE_DEFAULT,
    SOURCE_INVALID,
    SOURCE_MACHINE_CONFIG,
    SOURCE_UNREADABLE,
    CapResolution,
    MachineConfigPostCommitError,
    read_per_repo_max_slots,
    report_safe,
    resolve_max_slots,
    write_max_slots,
    write_max_slots_if_unset,
    write_memory_reserve,
)
from _marshalld_audit import (
    FATE_UNKNOWN,
    KIND_INTERACTION,
    KIND_JOB_FATE,
    InteractionAudit,
)
from _marshalld_supervisor import STOP_WINDOW_SECONDS
from file_ops import get_marshal_path, now_utc_iso
from marketplace_paths import main_checkout_root
from triage_helpers import ErrorCode, make_error, print_toon, safe_main

_LIFECYCLE_AUDIT_FILENAME = marshalld.LIFECYCLE_AUDIT_FILENAME
_FILE_MODE = 0o600
_DAEMON_LOG_TAIL_BYTES = 64 * 1024
"""Bound on the ``daemon.log`` tail read when checking for a recorded exit."""

_STOP_GRACE_SECONDS = STOP_WINDOW_SECONDS
"""Seconds ``stop`` waits for the daemon before it kills it.

The daemon derives the length of its own shutdown from the same value, and ends it
before this window closes."""

_DRAIN_GRACE_SECONDS = 30.0
_POLL_INTERVAL_SECONDS = 0.2
_PING_TIMEOUT_SECONDS = 5.0
_SPAWN_REAP_TIMEOUT_SECONDS = 10.0
_PS_TIMEOUT_SECONDS = 5.0
"""Bounded timeout for the ``ps`` provenance fallback on non-``/proc`` platforms."""

_READINESS_WAIT_SECONDS = 30.0
"""Bound (seconds) a start/install/upgrade waits for the socket to answer a ping.

The bound is stated on every readiness result (``readiness_wait_seconds``) so a
caller never has to guess how long the verb waited. When it passes without an
answer the verb returns ``readiness: starting`` and ``running: false`` — never
``running: true`` on a daemon that has not answered. The wait is bounded because
the daemon binds its socket before its start-up work: a large interaction-audit
retention pass or a journal replay can still delay the bind, and this bound is
what stops a verb from blocking indefinitely on a daemon that never comes up."""

_READINESS_POLL_SECONDS = 0.2
"""Interval between readiness pings while a start waits for the socket."""

_START_LOCK_FILENAME = 'daemon.start.lock'
"""Control-side admission guard so two concurrent ``start`` calls cannot both spawn.

The daemon publishes its own readiness marker (:func:`marshalld.write_starting_marker`)
but only once its process is up; this lock covers the window between the control
verb's stale-state cleanup and that marker's appearance. It is held with
``flock`` (kernel-held, released automatically if the holder dies), so an
acquisition that has not yet written anything can never be mistaken for a dead
one. A second ``start`` that cannot take the lock neither spawns a daemon nor
unlinks the first one's state."""

_UNKNOWN_PROVENANCE = 'unknown'
"""Sentinel ``status`` reports when the RUNNING daemon's binary cannot be
determined from the live process. It is NEVER the resolved-now path — substituting
that path for an undeterminable running provenance IS the drift-hiding defect."""

_UNREPORTED = 'unknown'
"""Sentinel ``status`` reports for any field the RUNNING daemon did not send.

A daemon pinned to an older copy answers ``ping`` with fewer keys than the
current one does, and the running daemon's version is the only thing that decides
which shape arrives. Every such absence renders as this sentinel rather than as a
plausible substitute value, because the substitute is always indistinguishable
from a real reading:

* ``in_flight`` / ``queued`` — coercing an absent count to ``0`` makes a daemon
  that said nothing indistinguishable from one that said it is idle, which is
  precisely what once let a reconcile drain a live build.
* ``max_slots`` / ``max_slots_source`` — filling these in from a local resolve
  would report what a FRESH daemon would apply as though it were what the running
  one is applying, the same substitution ``running_binary_path`` refuses to make
  for provenance."""

_DEFAULT_LOGS_LIMIT = 50
"""Default bounded tail size for the read-only ``logs`` audit-inspection verb."""


# ---------------------------------------------------------------------------
# Root resolution
# ---------------------------------------------------------------------------


def _resolve_root(explicit: str | None) -> str:
    """Resolve the project root to register / unregister.

    An explicit ``--root`` wins; otherwise the caller's main checkout root is
    used (registration is an operator action taken from within the project).
    The value is canonicalised (symlink-resolved, absolute) so it matches the
    verifier's canonical key.

    Args:
        explicit: The ``--root`` value, or ``None``.

    Returns:
        The canonical project root string.

    Raises:
        RuntimeError: when no explicit root is given and the caller is not in a
            git repository.
    """
    if explicit:
        return canonicalize_root(explicit)
    return canonicalize_root(main_checkout_root())


# ---------------------------------------------------------------------------
# Lifecycle audit
# ---------------------------------------------------------------------------


def _append_lifecycle_audit(action: str, **detail: Any) -> None:
    """Append one JSON-lines entry to the append-only lifecycle audit log.

    The lifecycle audit is the daemon-operations analogue of the registration
    audit the registry module keeps: every ``start`` / ``stop`` / ``drain`` /
    ``install`` / ``upgrade`` adds exactly one line and no line is rewritten, so
    the daemon's operational history stays reconstructable. Written under the
    ``0700`` daemon state dir with ``0600`` mode.

    Args:
        action: The lifecycle action name.
        **detail: Extra fields to record on the audit line.
    """
    marshalld.ensure_daemon_dir()
    entry: dict[str, Any] = {
        'timestamp': now_utc_iso(),
        'action': action,
    }
    entry.update(detail)
    path = marshalld.daemon_dir() / _LIFECYCLE_AUDIT_FILENAME
    created = not path.exists()
    with open(path, 'a', encoding='utf-8') as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + '\n')
    if created and (path.stat().st_mode & 0o777) != _FILE_MODE:
        os.chmod(path, _FILE_MODE)


# ---------------------------------------------------------------------------
# Injectable OS seams (monkeypatched in tests)
# ---------------------------------------------------------------------------


def _resolve_daemon_command() -> tuple[list[str], dict[str, str], str]:
    """Build the version-pinned daemon launch command, env, and binary path.

    The daemon is pinned to the copy of :mod:`marshalld` co-located with THIS
    control skill (``Path(marshalld.__file__)``) — the same verified bundle /
    plugin-cache version that owns the control surface (S5). The child inherits
    the current process's import path via ``PYTHONPATH`` so the daemon's
    cross-skill imports resolve exactly as they do for this control script.

    Returns:
        A ``(command, env, binary_path)`` triple: the ``argv`` to launch the
        daemon (``run`` without ``--foreground`` so it double-forks), the child
        environment, and the resolved daemon binary path (reported by
        ``status`` / audited by ``start``).
    """
    binary_path = str(Path(marshalld.__file__).resolve())
    command = [sys.executable, binary_path, 'run']
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join(p for p in sys.path if p)
    return command, env, binary_path


def _spawn_detached(command: list[str], env: dict[str, str]) -> None:
    """Launch the daemon detached and reap the double-fork intermediate.

    :mod:`marshalld`'s ``run`` double-forks (the launched process forks, the
    intermediate ``setsid``+forks and exits, and the grandchild re-parents to
    PID 1), so the process this spawns exits almost immediately once the daemon
    has detached. The bounded ``wait`` reaps that intermediate rather than
    leaving a zombie; the daemon itself outlives this call under PID 1.

    Args:
        command: The daemon launch ``argv``.
        env: The child environment (carries ``PYTHONPATH``).
    """
    devnull = subprocess.DEVNULL
    proc = subprocess.Popen(
        command,
        env=env,
        stdin=devnull,
        stdout=devnull,
        stderr=devnull,
        start_new_session=True,
    )
    try:
        proc.wait(timeout=_SPAWN_REAP_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        # The intermediate did not exit in time — it is harmless (it will exit
        # after its own double-fork); do not block the control verb on it.
        pass


def _signal(pid: int, sig: int) -> None:
    """Send ``sig`` to ``pid``, tolerating an already-exited process."""
    try:
        os.kill(pid, sig)
    except ProcessLookupError:
        pass


def _ask(op: str, *, timeout: float = _PING_TIMEOUT_SECONDS, **fields: Any) -> dict[str, Any] | None:
    """Send the daemon one request, returning the reply or ``None``.

    Opens a short-lived blocking connection to the ``0600`` socket. Any failure —
    the socket is absent, the connection is refused, the peer closes early, or a
    frame decode fails — returns ``None``.

    Args:
        op: The daemon operation (``ping``, ``queue``, ``upgrade``, ``handover``).
        timeout: Socket connect / I/O timeout in seconds.
        **fields: The arguments of the request.
    """
    sock_path = marshalld.socket_path()
    if not sock_path.exists():
        return None
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(str(sock_path))
        send_frame(sock, {'op': op, **fields})
        return recv_frame(sock)
    except (OSError, FrameError):
        return None
    finally:
        sock.close()


def _ping(timeout: float = _PING_TIMEOUT_SECONDS) -> dict[str, Any] | None:
    """Ping the daemon over its socket, returning the response or ``None``.

    Args:
        timeout: Socket connect / I/O timeout in seconds.

    Returns:
        The decoded ping response, or ``None`` when the daemon is unreachable.
        A current daemon answers with ``status`` (``'ok'``), ``pid`` (``int``),
        ``version`` (``str``), ``in_flight`` (``int``), ``queued`` (``int``),
        ``max_slots`` (``int``) and ``max_slots_source`` (``str``), plus
        ``max_slots_detail`` when that source is not ``machine_config``.

        Only ``status``, ``pid`` and ``version`` are guaranteed: a daemon pinned
        to a copy predating the counts extension answers without the counts, and
        one predating the cap-reporting extension answers without the cap fields.
        The RUNNING daemon's version is the only thing that decides which shape
        arrives. Callers MUST treat every absent field as *unreported* (see
        :func:`_reported_int` / :func:`_reported_text`) rather than substituting a
        plausible value — an absent count is not zero, and an absent cap is not
        whatever a local resolve would return now.
    """
    return _ask('ping', timeout=timeout)


def _queue_fields(view: dict[str, Any]) -> dict[str, Any]:
    """Return the fields of a ``queue_view`` that ``status`` reports beside its own."""
    fields: dict[str, Any] = {
        name: view[name]
        for name in ('queue_view', 'in_process', 'no_parallel_state', 'no_parallel_build', 'builds')
        if name in view
    }
    if 'message' in view:
        fields['queue_view_message'] = view['message']
    return fields


def _reported_int(response: dict[str, Any], key: str) -> int | str:
    """Return a daemon-reported integer field, or the ``unknown`` sentinel.

    Reports the number ONLY when the ping response actually carries it. A daemon
    older than the extension that added the key omits it entirely, and that
    absence is reported as :data:`_UNREPORTED` rather than coerced to ``0`` — so
    "the daemon did not tell us" stays distinguishable from "the daemon told us
    zero". For the job counts the two were once the same value, and a reconcile
    read the resulting zero as idleness and drained a live build; for the slot cap
    a zero would read as a daemon that can admit nothing at all.

    Args:
        response: The decoded ping response.
        key: The integer key to read (``in_flight``, ``queued``, ``max_slots``).

    Returns:
        The value as an ``int``, or :data:`_UNREPORTED` when the key is absent or
        its value is not an integer.
    """
    if key not in response:
        return _UNREPORTED
    try:
        return int(response[key])
    except (TypeError, ValueError):
        return _UNREPORTED


def _reported_text(response: dict[str, Any], key: str) -> str:
    """Return a daemon-reported string field, or the ``unknown`` sentinel.

    The string counterpart of :func:`_reported_int`, for ``max_slots_source``.
    The source is the field that makes the cap auditable — it is what separates a
    configured cap from one that degraded to the default — so a daemon that did
    not send it must render as :data:`_UNREPORTED` and never as a guessed source.
    An empty string is treated as unreported too: a source is a named member of a
    closed set, and the empty string is not one of them.

    Args:
        response: The decoded ping response.
        key: The string key to read.

    Returns:
        The reported value, or :data:`_UNREPORTED` when the key is absent, not a
        string, or empty.
    """
    value = response.get(key)
    if not isinstance(value, str) or not value:
        return _UNREPORTED
    return value


def _cap_source_warning(response: dict[str, Any]) -> str | None:
    """Return a ``WARNING`` line for a degraded cap source, else ``None``.

    The running daemon is admitting against :data:`_machine_config.DEFAULT_MAX_SLOTS`
    while a cap it could not use sits in the machine-global config — either
    mistyped (:data:`SOURCE_INVALID`) or unreachable (:data:`SOURCE_UNREADABLE`).
    Reporting the value and the source is what makes that state VISIBLE, but an
    operator scanning a status block reads a line that says WARNING long before
    they read a source field, so the degradation gets one.

    Only those two sources warn. :data:`SOURCE_MACHINE_CONFIG` is nominal, and
    ``default`` is a legitimate unconfigured state, not a fault — warning on it
    would train the operator to ignore the line. An unreported source warns
    nothing either: nothing is known about it, and a warning would be a claim.

    Args:
        response: The decoded ping response.

    Returns:
        The warning line, carrying the daemon's ``max_slots_detail`` when it sent
        one, or ``None`` when the source is nominal, absent, or unreported.
    """
    source = _reported_text(response, 'max_slots_source')
    if source not in (SOURCE_INVALID, SOURCE_UNREADABLE):
        return None
    detail = response.get('max_slots_detail')
    applied = _reported_int(response, 'max_slots')
    suffix = f' ({detail})' if detail else ''
    return (
        f'WARNING: the running daemon could not use the configured build-slot cap '
        f'(max_slots_source={source}){suffix}. It is admitting against the fallback '
        f'{applied}. Repair it with `config set --max-slots N`.'
    )


def _wait_for_exit(pid: int, grace: float) -> bool:
    """Poll until ``pid`` is gone or ``grace`` seconds elapse.

    Args:
        pid: The process to wait for.
        grace: Maximum seconds to wait.

    Returns:
        ``True`` when the process exited within the grace window, else ``False``.
    """
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        if not marshalld.pid_alive(pid):
            return True
        time.sleep(_POLL_INTERVAL_SECONDS)
    return not marshalld.pid_alive(pid)


def _running_pid() -> int | None:
    """Return the live daemon pid from the pidfile, or ``None`` when down."""
    pid = marshalld.read_pid(marshalld.pidfile_path())
    if pid is not None and marshalld.pid_alive(pid):
        return pid
    return None


def _has_daemon_exit_record() -> bool:
    """Return whether ``daemon.log``'s newest lifecycle line records an exit.

    A daemon that exits cleanly, or that dies from an uncaught exception, writes
    an ``exit`` / ``uncaught_exception`` line itself. When the newest lifecycle
    line is instead ``started`` or ``signal`` (or the file is absent), the death
    was one no handler could observe — an external SIGKILL — and the control verb
    cleaning up its state records that it went unrecorded.

    Only a bounded tail is read, so a large daemon.log is never loaded whole.
    """
    path = marshalld.log_path()
    try:
        size = path.stat().st_size
        with open(path, 'rb') as handle:
            handle.seek(max(0, size - _DAEMON_LOG_TAIL_BYTES))
            tail = handle.read().decode('utf-8', 'replace')
    except OSError:
        return False
    newest_event: str | None = None
    for line in tail.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            entry = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict) and 'event' in entry:
            newest_event = str(entry.get('event'))
    return newest_event in ('exit', 'uncaught_exception')


def _down_reason() -> str:
    """Name why ``status`` reports the daemon as not reachable.

    * ``no_pidfile`` — nothing claims to be running.
    * ``dead`` — the pidfile names a pid that is no longer alive; the daemon died
      and left stale state behind.
    * ``stale_pid`` — the pidfile's pid is alive but positively NOT a marshalld
      process (a reused pid), so it is not the daemon.
    * ``unreachable`` — a live (or unidentifiable) daemon pid whose socket does not
      answer.
    """
    running_pid = _running_pid()
    if running_pid is None:
        recorded_pid = marshalld.read_pid(marshalld.pidfile_path())
        return 'dead' if recorded_pid is not None else 'no_pidfile'
    if _is_foreign_pid(running_pid):
        return 'stale_pid'
    return 'unreachable'


def _cleanup_stale_state(*, record_death: bool = True, exited: int | None = None) -> list[str]:
    """Remove the socket and pidfile after the daemon has exited.

    ``exited`` is the pid of the daemon the caller saw exit. Nothing is removed when
    another daemon serves or starts by then: the files are that one's.

    When state is actually removed and the daemon left no exit record, a
    ``stale_state_cleaned`` lifecycle line is appended naming what was cleaned up
    and that the death went unrecorded — the control verb is the only witness a
    SIGKILL'ed daemon's death gets. ``record_death=False`` is used by a caller
    that is cleaning for a reason other than a death.

    Returns:
        The state-file names removed (``socket`` and/or ``pidfile``).
    """
    removed: list[str] = []
    if exited is not None and (_running_pid() not in (None, exited) or _live_starting_pid() not in (None, exited)):
        return removed
    if marshalld.socket_path().exists():
        marshalld.socket_path().unlink(missing_ok=True)
        removed.append('socket')
    if marshalld.pidfile_path().exists():
        marshalld.pidfile_path().unlink(missing_ok=True)
        removed.append('pidfile')
    if removed and record_death and not _has_daemon_exit_record():
        _append_lifecycle_audit(
            'stale_state_cleaned',
            removed=removed,
            death_recorded=False,
            detail='the daemon was down with no exit record; the death went unrecorded',
        )
    return removed


def _read_process_argv(pid: int) -> list[str] | None:
    """Return a live process's argv, or ``None`` when it cannot be read.

    The RUNNING daemon's provenance is read from the process itself — its own
    launch ``argv`` — never re-resolved at call time. The Linux fast path reads
    the exact NUL-separated ``argv`` from ``/proc/{pid}/cmdline``; on a platform
    without ``/proc`` (macOS) it falls back to ``ps -ww -p {pid} -o args=`` and
    whitespace-splits the reported command line.

    Args:
        pid: The live daemon pid (read back from the verified ``ping``).

    Returns:
        The process argv as a list of tokens, or ``None`` when neither source
        yields one (an empty read, a missing process, a ``ps`` failure) — which
        the caller renders as :data:`_UNKNOWN_PROVENANCE`.
    """
    proc_cmdline = Path('/proc') / str(pid) / 'cmdline'
    try:
        raw = proc_cmdline.read_bytes()
    except OSError:
        raw = b''
    if raw:
        parts = [chunk.decode('utf-8', 'replace') for chunk in raw.split(b'\x00') if chunk]
        if parts:
            return parts

    try:
        completed = subprocess.run(
            ['ps', '-ww', '-p', str(pid), '-o', 'args='],
            capture_output=True,
            text=True,
            timeout=_PS_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    line = completed.stdout.strip()
    if completed.returncode != 0 or not line:
        return None
    return line.split()


def _running_binary_path(pid: int) -> str | None:
    """Return the ``marshalld`` binary the live process ``pid`` is executing.

    Reads the RUNNING process's own argv (:func:`_read_process_argv`) and returns
    the single entry whose basename matches the daemon binary's filename — the
    binary the daemon is ACTUALLY executing, which after a plugin-cache bump is
    the older pinned copy, not the version a fresh import would resolve today.

    Fail closed: returns ``None`` (→ the caller renders
    :data:`_UNKNOWN_PROVENANCE`) when the argv cannot be read, or does not carry
    exactly one unambiguous ``marshalld`` entry, so an undeterminable provenance
    is NEVER silently replaced by the resolved-now path.

    Args:
        pid: The live daemon pid.

    Returns:
        The running daemon binary path, or ``None`` when it cannot be determined.
    """
    argv = _read_process_argv(pid)
    if not argv:
        return None
    target_name = Path(marshalld.__file__).name
    matches = [token for token in argv if token and Path(token).name == target_name]
    if len(matches) != 1:
        return None
    return matches[0]


# ---------------------------------------------------------------------------
# Readiness (start / install / upgrade)
# ---------------------------------------------------------------------------


def _start_lock_path() -> Path:
    """Return the control-side start-admission lock path."""
    return marshalld.daemon_dir() / _START_LOCK_FILENAME


def _acquire_start_lock() -> int | None:
    """Take the cross-process start lock, returning its fd or ``None`` when busy.

    The lock is a kernel-held ``flock`` rather than a pidfile. Contention is
    reported atomically by the kernel, and the lock is released when the holder's
    file descriptor closes — including on process death — so a holder that has not
    yet written anything can never be mistaken for a dead one (the window an
    ``O_EXCL`` + pid protocol leaves open).
    """
    marshalld.ensure_daemon_dir()
    descriptor = os.open(_start_lock_path(), os.O_CREAT | os.O_RDWR, _FILE_MODE)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(descriptor)
        return None
    return descriptor


def _release_start_lock(descriptor: int | None) -> None:
    """Release the start lock held on ``descriptor`` (idempotent on ``None``)."""
    if descriptor is None:
        return
    try:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
    finally:
        os.close(descriptor)


_START_LOCK_WAIT_SECONDS = 35.0
"""How long ``stop`` waits for another control verb. A start holds the lock for up to 30 seconds."""

_START_LOCK_POLL_SECONDS = 0.1


@contextlib.contextmanager
def _holding_start_lock(*, wait_seconds: float = 0.0) -> Iterator[bool]:
    """Keep every start out while the block runs; yields ``False`` when another control verb has the lock.

    Without the lock another server may be there at any moment, so a caller that got
    ``False`` kills no server and ends no build.
    """
    deadline = time.monotonic() + wait_seconds
    descriptor = _acquire_start_lock()
    while descriptor is None and time.monotonic() < deadline:
        time.sleep(_START_LOCK_POLL_SECONDS)
        descriptor = _acquire_start_lock()
    try:
        yield descriptor is not None
    finally:
        _release_start_lock(descriptor)


def _is_foreign_pid(pid: int) -> bool:
    """Return whether ``pid`` is POSITIVELY a non-marshalld process.

    Fail-safe by contract: an unreadable argv is not evidence of a foreign
    process, so the caller keeps treating the pid as possibly-live rather than
    unlinking state under a process it could not identify. Only a readable argv
    with no ``marshalld`` token is a reused pid.
    """
    argv = _read_process_argv(pid)
    if not argv:
        return False
    target_name = Path(marshalld.__file__).name
    return all(Path(token).name != target_name for token in argv if token)


def _live_starting_pid() -> int | None:
    """Return a genuinely-starting daemon's pid, clearing a reused-pid marker.

    :func:`marshalld.read_starting_pid` already rejects a dead or expired marker.
    This adds the identity check: a live pid behind the marker that is positively
    NOT a marshalld process is a reused pid, so the marker is stale and is cleared
    rather than waited on — waiting would leave start/install/upgrade unresolved.
    """
    pid = marshalld.read_starting_pid()
    if pid is None:
        return None
    if _is_foreign_pid(pid):
        marshalld.clear_starting_marker()
        return None
    return pid


def _wait_for_ready(bound: float | None = None) -> tuple[bool, dict[str, Any] | None, float]:
    """Poll the socket until it answers a ping or ``bound`` seconds elapse.

    Args:
        bound: Seconds to wait. ``None`` (the default) resolves the CURRENT
            module-level :data:`_READINESS_WAIT_SECONDS`, so the production value
            is the default while a caller (or test) can shrink it explicitly.

    Returns:
        ``(ready, response, waited_seconds)``. ``ready`` is true only when a
        ``status: ok`` ping was decoded; a bound that passed returns ``False``
        with ``response`` ``None`` — never a fabricated success.
    """
    if bound is None:
        bound = _READINESS_WAIT_SECONDS
    started = time.monotonic()
    deadline = started + bound
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        response = _ping(timeout=min(_READINESS_POLL_SECONDS, remaining))
        if response is not None and response.get('status') == 'ok':
            return True, response, time.monotonic() - started
        sleep_for = min(_READINESS_POLL_SECONDS, max(0.0, deadline - time.monotonic()))
        if sleep_for > 0:
            time.sleep(sleep_for)
    return False, None, time.monotonic() - started


def _readiness_payload(
    *,
    action: str,
    ready: bool,
    response: dict[str, Any] | None,
    waited: float,
    already_running: bool,
    pid: int | None = None,
    binary_path: str | None = None,
    bound: float | None = None,
) -> dict[str, Any]:
    """Build the start / install / upgrade readiness payload.

    ``running`` is true ONLY for a daemon that answered a ping. A bound that
    elapsed is reported as ``readiness: starting`` with ``running: false`` — a
    started daemon is never claimed from a spawn that has not been probed. The
    bound itself rides on ``readiness_wait_seconds`` so the caller sees how long
    the verb waited; ``None`` resolves the CURRENT module-level bound.
    """
    if bound is None:
        bound = _READINESS_WAIT_SECONDS
    reported_pid = response.get('pid') if isinstance(response, dict) else None
    if isinstance(reported_pid, int):
        resolved_pid: int | str = reported_pid
    elif pid is not None:
        resolved_pid = pid
    else:
        resolved_pid = _UNREPORTED
    result: dict[str, Any] = {
        'status': 'success',
        'action': action,
        'running': bool(ready),
        'readiness': 'ready' if ready else 'starting',
        'readiness_wait_seconds': bound,
        'waited_seconds': round(waited, 3),
        'already_running': already_running,
        'pid': resolved_pid,
        'version': response.get('version', marshalld.VERSION) if isinstance(response, dict) else marshalld.VERSION,
    }
    if binary_path is not None:
        result['binary_path'] = binary_path
    return result


# ---------------------------------------------------------------------------
# Registration verbs
# ---------------------------------------------------------------------------


def _default_worktree_containers(root: str) -> list[str]:
    """Return the default worktree container for ``root``.

    The canonical, platform-neutral worktree location every plan uses:
    ``<root>/.plan/local/worktrees``.

    Args:
        root: The canonical project root.

    Returns:
        A single-element list holding the canonical worktree container path.
    """
    return [str(Path(root) / '.plan' / 'local' / 'worktrees')]


def _effective_scope_value(
    explicit: list[str] | None,
    existing: dict[str, Any] | None,
    field: str,
    default: list[str],
) -> list[str]:
    """Resolve a scope field by precedence: explicit CLI > existing non-empty > default.

    The backfill/preserve policy that makes re-``register`` a safe repair path:
    an explicit CLI value always wins; otherwise a non-empty stored value is
    preserved (never wiped); otherwise the computed default backfills an empty or
    absent entry.

    Args:
        explicit: The repeatable CLI value (``--container`` / ``--notation``), or
            ``None`` when the operator supplied none.
        existing: The stored project record, or ``None`` when unregistered.
        field: The record field name to read the stored value from.
        default: The computed default to backfill when nothing else applies.

    Returns:
        The effective scope list.
    """
    if explicit:
        return list(explicit)
    if existing:
        stored = existing.get(field) or []
        if stored and isinstance(stored, list):
            return list(stored)
    return list(default)


def run_register(args: Namespace) -> dict[str, Any]:
    """Register (or update) a project in the machine-global registry.

    Upserts the project keyed by its canonical root via the shared registry
    module, which appends a registration audit line. This verb is the sole
    registration entry point — it lives only in this user-invocable control
    skill, never in a dispatch's ``skills[]`` (the S1 operator-interactivity
    wall).

    When the operator omits ``--container`` / ``--notation``, the scope fields
    are populated from canonical defaults — the routable build notations and the
    canonical worktree container (``<root>/.plan/local/worktrees``) — so a plain
    ``register`` yields a routable project rather than an inert empty-scope entry.
    Re-running ``register`` is the repair path: it backfills empty fields while
    preserving any non-empty stored values (precedence:
    explicit CLI value > existing non-empty stored value > computed default).
    """
    try:
        root = _resolve_root(args.root)
    except RuntimeError as exc:
        return make_error(str(exc), code=ErrorCode.NOT_FOUND)
    existing = get_project(read_registry(), root)
    worktree_containers = _effective_scope_value(
        args.container, existing, 'worktree_containers', _default_worktree_containers(root)
    )
    # The default allowlist is the routable build notations — the single source
    # of truth shared with the D5 routing seam, so a newly-added build tool
    # becomes routable AND default-allowlisted from one edit, with no drift.
    notation_allowlist = _effective_scope_value(
        args.notation, existing, 'notation_allowlist', list(routable_notations())
    )
    record = register_project(
        root,
        worktree_containers=worktree_containers,
        notation_allowlist=notation_allowlist,
    )
    return {
        'status': 'success',
        'action': 'register',
        'canonical_root': record['canonical_root'],
        'worktree_containers': record['worktree_containers'],
        'notation_allowlist': record['notation_allowlist'],
        'registered_at': record['registered_at'],
        'updated_at': record['updated_at'],
    }


def run_unregister(args: Namespace) -> dict[str, Any]:
    """Unregister a project from the machine-global registry.

    Removes the project keyed by its canonical root (appending an audit line
    when a record was present). Unregistering a project that was not registered
    is an idempotent no-op success (``removed: false``).
    """
    try:
        root = _resolve_root(args.root)
    except RuntimeError as exc:
        return make_error(str(exc), code=ErrorCode.NOT_FOUND)
    removed = unregister_project(root)
    return {
        'status': 'success',
        'action': 'unregister',
        'canonical_root': root,
        'removed': removed,
    }


# ---------------------------------------------------------------------------
# Lifecycle verbs
# ---------------------------------------------------------------------------


def _start_daemon(*, record_death: bool = True, handover_of: int | None = None) -> dict[str, Any]:
    """Start the version-pinned daemon, or report it already running / starting.

    Shared by ``start``, ``install`` and ``upgrade``. It no longer reports
    ``running: true`` the moment the spawn returns: it waits up to
    :data:`_READINESS_WAIT_SECONDS` for the socket to answer a ping and reports
    ``running`` only when one was answered. A bound that passes reports
    ``readiness: starting`` and ``running: false``.

    A concurrent ``start`` while an earlier daemon is still starting neither
    spawns a second daemon nor removes the starting one's socket / pidfile: the
    daemon's readiness marker, or the control-side start lock, is detected and
    the verb waits for that daemon instead. A live pidfile whose pid is
    positively a non-marshalld process (a reused pid) is treated as stale state,
    never as a running daemon.

    ``record_death=False`` is for a caller that ended the old daemon itself and
    records that (:func:`_cleanup_stale_state`). ``handover_of`` is for the process that
    carries an upgrade out: it spawns only while the handover of that server is there. It
    looks under the lock that ``stop`` and ``drain`` hold, so a handover they take back is
    never followed by a server.
    """
    existing = _running_pid()
    if existing is not None:
        response = _ping()
        if response is not None and response.get('status') == 'ok':
            return _readiness_payload(
                action='start',
                ready=True,
                response=response,
                waited=0.0,
                already_running=True,
                pid=existing,
                bound=0.0,
            )
        if not _is_foreign_pid(existing):
            # Alive but not answering and not a reused pid: it may be (re)starting.
            # Wait for it rather than unlinking state under a live process.
            ready, response, waited = _wait_for_ready()
            return _readiness_payload(
                action='start',
                ready=ready,
                response=response,
                waited=waited,
                already_running=True,
                pid=existing,
            )
        # A positively-foreign live pid is cleaned under the lock below.

    starting_pid = _live_starting_pid()
    if starting_pid is not None:
        ready, response, waited = _wait_for_ready()
        return _readiness_payload(
            action='start',
            ready=ready,
            response=response,
            waited=waited,
            already_running=False,
            pid=starting_pid,
        )

    lock_fd = _acquire_start_lock()
    if lock_fd is None:
        # Another control verb is spawning or waiting on a daemon. Wait for it.
        ready, response, waited = _wait_for_ready()
        return _readiness_payload(
            action='start',
            ready=ready,
            response=response,
            waited=waited,
            already_running=False,
        )
    try:
        # Re-read EVERYTHING under the lock. A concurrent start may have completed
        # between the checks above and this acquisition, so an absent marker (or a
        # stale foreign pid) alone does not establish that no daemon is running —
        # cleaning on that assumption would remove a live daemon's state.
        current = _running_pid()
        if current is not None:
            response = _ping()
            if response is not None and response.get('status') == 'ok':
                return _readiness_payload(
                    action='start',
                    ready=True,
                    response=response,
                    waited=0.0,
                    already_running=True,
                    pid=current,
                    bound=0.0,
                )
            if not _is_foreign_pid(current):
                ready, response, waited = _wait_for_ready()
                return _readiness_payload(
                    action='start',
                    ready=ready,
                    response=response,
                    waited=waited,
                    already_running=True,
                    pid=current,
                )
            # `current` is a reused pid: clean it and start.
        else:
            starting_pid = _live_starting_pid()
            if starting_pid is not None:
                ready, response, waited = _wait_for_ready()
                return _readiness_payload(
                    action='start',
                    ready=ready,
                    response=response,
                    waited=waited,
                    already_running=False,
                    pid=starting_pid,
                )
        if handover_of is not None and not _was_handed_over_by(handover_of):
            return _readiness_payload(action='start', ready=False, response=None, waited=0.0, already_running=False)
        marshalld.clear_starting_marker()
        _cleanup_stale_state(record_death=record_death)
        command, env, binary_path = _resolve_daemon_command()
        _spawn_detached(command, env)
        _append_lifecycle_audit('start', binary_path=binary_path, version=marshalld.VERSION)
        ready, response, waited = _wait_for_ready()
        return _readiness_payload(
            action='start',
            ready=ready,
            response=response,
            waited=waited,
            already_running=False,
            binary_path=binary_path,
        )
    finally:
        _release_start_lock(lock_fd)


def run_start(_args: Namespace) -> dict[str, Any]:
    """Start the daemon detached, pinned to the verified bundle version (S5)."""
    return _start_daemon()


def run_install(_args: Namespace) -> dict[str, Any]:
    """Idempotent version-pinned start — a no-op when the daemon is already up."""
    result = _start_daemon()
    result['action'] = 'install'
    return result


REASON_SERVER_CHANGING = 'server_changing'
"""``reason`` of a verb that signalled nothing because the server is changing at that moment.

A server is being started, or another control verb is starting or stopping one. ``stop``
and ``upgrade`` answer it as an error when a server lives that they left alone."""

REASON_HANDOVER_NOT_REMOVED = 'handover_not_removed'
"""``reason`` of a ``stop`` or a ``drain`` that left a handed-over queue behind."""


def _was_handed_over_by(server_pid: int) -> bool:
    """Tell whether the handover that is there now is the one of ``server_pid``."""
    return (read_handover() or {}).get('server_pid') == server_pid


def _nothing_to_stop(action: str, pid: int | None, *, ends_upgrade: bool, starts_kept_out: bool) -> dict[str, Any]:
    """Clean up after a server that is gone, and return the answer of a verb that signalled nothing.

    ``pid`` is the pid the pidfile names when another program has it by now: the server
    is gone, its pid was given away, and that program gets no signal. A queue the server
    handed over before it went is taken back, so that no new one follows. While a server
    is being started nothing is touched: the socket and the handover are that one's.
    """
    result: dict[str, Any] = {'status': 'success', 'action': action, 'was_running': False}
    if not starts_kept_out or _running_pid() not in (None, pid) or _live_starting_pid() is not None:
        return {**result, 'reason': REASON_SERVER_CHANGING}
    kept = ends_upgrade and not clear_handover()
    _cleanup_stale_state()
    if pid is not None:
        result = {**result, 'reason': 'stale_pid', 'pid': pid}
    return _with_kept_handover(result) if kept else result


def _left_to_other_verb(action: str, pid: int) -> dict[str, Any]:
    """Return the answer of a verb that left a live server alone because another verb has the start lock."""
    return {
        'status': 'error',
        'action': action,
        'was_running': True,
        'pid': pid,
        'reason': REASON_SERVER_CHANGING,
        'error': REASON_SERVER_CHANGING,
        'message': (
            f'Another control verb is starting or stopping the build server (pid {pid}), so nothing was '
            f'changed. Run `{action}` again in a moment.'
        ),
    }


def _with_kept_handover(result: dict[str, Any]) -> dict[str, Any]:
    """Return the answer of a ``stop`` or a ``drain`` that could not take a handed-over queue back."""
    return {
        **result,
        'status': 'error',
        'reason': REASON_HANDOVER_NOT_REMOVED,
        'error': REASON_HANDOVER_NOT_REMOVED,
        'message': (
            f'The queue handed over for an upgrade could not be removed for good ({handover_path()}), so the '
            f'process of that upgrade may still start a server. Run `{result["action"]}` again.'
        ),
    }


def run_stop(_args: Namespace) -> dict[str, Any]:
    """Force-stop the daemon: ``SIGTERM`` then ``SIGKILL`` after a grace window.

    Sends ``SIGTERM``; if the daemon has not exited within
    :data:`_STOP_GRACE_SECONDS`, escalates to ``SIGKILL``. Cleans the socket and
    pidfile afterwards and audits the stop. A server that had handed its queue over for
    an upgrade is not followed by the new one: no start gets through while this verb runs,
    and the handover is taken back once the server is gone and can write none any more.
    Stopping an already-down daemon is an idempotent no-op success (``was_running:
    false``), and so is a pidfile whose pid belongs to another program: nothing is
    signalled, the stale socket and pidfile are removed, and the result carries
    ``reason: stale_pid``. A server that is being started cannot be stopped yet: nothing
    is changed and the reason is :data:`REASON_SERVER_CHANGING`. A running server is
    stopped only while every start is kept out, because the builds that are ended after a
    kill could otherwise be those of a new server: this verb waits for another control
    verb, and one that takes too long makes the same reason an error. A handover that cannot be
    removed is an error (:data:`REASON_HANDOVER_NOT_REMOVED`): a server may still follow.
    """
    found = _running_pid()
    lives = found is not None and not _is_foreign_pid(found)
    with _holding_start_lock(wait_seconds=_START_LOCK_WAIT_SECONDS if lives else 0.0) as starts_kept_out:
        pid = _running_pid()
        if pid is None or _is_foreign_pid(pid):
            return _nothing_to_stop('stop', pid, ends_upgrade=True, starts_kept_out=starts_kept_out)
        if not starts_kept_out:
            return _left_to_other_verb('stop', pid)

        _signal(pid, signal.SIGTERM)
        forced = False
        killed_builds: list[str] = []
        if not _wait_for_exit(pid, _STOP_GRACE_SECONDS):
            _signal(pid, signal.SIGKILL)
            forced = True
            if _wait_for_exit(pid, _STOP_GRACE_SECONDS):
                killed_builds = _end_builds_of_killed_server()
        kept = _was_handed_over_by(pid) and not clear_handover()
        # A daemon this verb killed has its record in the `stop` line below.
        _cleanup_stale_state(record_death=not forced, exited=pid)
    _append_lifecycle_audit('stop', pid=pid, forced=forced, **({'killed_builds': killed_builds} if forced else {}))
    result = {
        'status': 'success',
        'action': 'stop',
        'was_running': True,
        'pid': pid,
        'forced': forced,
        'killed_builds': killed_builds,
    }
    return _with_kept_handover(result) if kept else result


def _end_builds_of_killed_server() -> list[str]:
    """End the builds of a server this verb killed, and return the ids of their jobs.

    A killed server ends nothing itself, and its builds run in process groups of their
    own. Only a group whose recorded pid and start time match is ended
    (:func:`marshalld.log_builds_left_behind`); ``daemon.log`` names every other job.
    Called only once the server is gone: a server that still lives may be ending them.
    """
    return marshalld.log_builds_left_behind(marshalld.Journal().directory)


def run_drain(_args: Namespace) -> dict[str, Any]:
    """Gracefully stop the daemon (``SIGTERM`` + patient wait, no ``SIGKILL``).

    Requests a graceful shutdown and waits up to :data:`_DRAIN_GRACE_SECONDS`
    for the daemon to exit on its own, never escalating to ``SIGKILL``. The daemon
    ends its running and its queued jobs itself and records each as ``killed``
    before it exits. Draining an already-down daemon is an
    idempotent no-op success (``was_running: false``); a pidfile whose pid belongs
    to another program, a server that is being started and a queue that was handed over
    are handled as :func:`run_stop` handles them.
    """
    with _holding_start_lock() as starts_kept_out:
        return _drain(ends_upgrade=True, starts_kept_out=starts_kept_out)


def _drain(*, ends_upgrade: bool, starts_kept_out: bool) -> dict[str, Any]:
    """Carry :func:`run_drain` out; an ``upgrade`` that drains leaves a handed-over queue to the new server.

    Called inside :func:`_holding_start_lock`, whose answer is ``starts_kept_out``. An
    ``upgrade`` kills a server that outlives the drain and ends its builds, so without the
    lock it signals nothing (:func:`_left_to_other_verb`). A ``drain`` does neither.
    """
    pid = _running_pid()
    if pid is None or _is_foreign_pid(pid):
        return _nothing_to_stop('drain', pid, ends_upgrade=ends_upgrade, starts_kept_out=starts_kept_out)
    if not ends_upgrade and not starts_kept_out:
        return _left_to_other_verb('upgrade', pid)

    _signal(pid, signal.SIGTERM)
    exited = _wait_for_exit(pid, _DRAIN_GRACE_SECONDS)
    kept = ends_upgrade and _was_handed_over_by(pid) and not clear_handover()
    if exited:
        _cleanup_stale_state(exited=pid)
    _append_lifecycle_audit('drain', pid=pid, exited=exited)
    result = {
        'status': 'success',
        'action': 'drain',
        'was_running': True,
        'pid': pid,
        'exited': exited,
    }
    return _with_kept_handover(result) if kept else result


_SERVING_NEW, _SERVING_OLD, _SERVING_NONE = 'new', 'old', 'none'
"""Values of ``serving`` in the result of ``upgrade``: which server serves afterwards.

``old`` is a server this verb left alone. One it told to stop is never ``old``: it takes
no build and exits, so it is replaced, and ``none`` says that it could not be."""

_READINESS_NOT_STARTED = 'not_started'
"""``readiness`` of an ``upgrade`` that started no server because the old one could not be ended."""

REASON_BUILDS_IN_FLIGHT = 'builds_in_flight'
"""``reason`` of an ``upgrade`` that left a server alone because it runs or holds builds."""

_REFUSAL_BUILD_FIELDS = ('job_id', 'state', 'repository', 'worktree', 'command')


REASON_SERVER_STATE_UNKNOWN = 'server_state_unknown'
"""``reason`` of an ``upgrade`` that left a live server alone because it does not say what it builds."""

REASON_NEW_VERSION_CANNOT_START = 'new_version_cannot_start'
"""``reason`` of an ``upgrade`` of a busy server whose new version is missing or does not load."""

UPGRADE_PENDING = marshalld.UPGRADE_PENDING
"""``upgrade`` in the result of an ``upgrade`` the server accepted and carries out when its builds end."""

_CARRIER_VERB = 'carry-upgrade'
_CARRIER_ANSWER_SECONDS = 20.0
"""How long ``upgrade`` waits for the process it started to say what the server answered."""

_NEW_VERSION_CHECK_SECONDS = 30.0
_HANDOVER_POLL_SECONDS = 0.5
_CARRIERS: list[subprocess.Popen[str]] = []
"""The processes this one started to carry an upgrade out; kept so none is collected while it runs."""


def _state_unknown_refusal(pid: Any, what: str) -> dict[str, Any]:
    """Return the answer of an upgrade of a live server that does not say what it builds."""
    return {
        'status': 'error',
        'action': 'upgrade',
        'reason': REASON_SERVER_STATE_UNKNOWN,
        'error': REASON_SERVER_STATE_UNKNOWN,
        'message': (
            f'The build server (pid {pid}) is alive and {what}, so it may be building: it was not '
            'upgraded and nothing was changed. Run `upgrade --force` to end its builds and upgrade now.'
        ),
        'serving': _SERVING_OLD,
        'running': True,
        'pid': pid,
        'version': marshalld.VERSION,
    }


def _busy_upgrade_refusal() -> dict[str, Any] | None:
    """Return the answer of an upgrade that does not replace the server now, or ``None`` when it may.

    Nothing is signalled here. A live server that does not answer, or that does not
    report its counts, may be building and is left as it is
    (:data:`REASON_SERVER_STATE_UNKNOWN`). A server that reports a running or a queued
    build is handed the upgrade (:func:`_request_pending_upgrade`); one that does not
    know the request, or whose version the new one's sessions could not talk to, is
    left as it is with :data:`REASON_BUILDS_IN_FLIGHT`. A server with a pending upgrade
    whose builds have ended is about to leave, or already is: it is asked too, and when
    it no longer accepts, the answer is still ``pending``, for the upgrade under way.
    """
    response = _ping()
    if response is None or response.get('status') != 'ok':
        pid = _running_pid()
        if pid is None or _is_foreign_pid(pid):
            return None
        return _state_unknown_refusal(pid, 'does not answer')
    in_flight = _reported_int(response, 'in_flight')
    queued = _reported_int(response, 'queued')
    if not (isinstance(in_flight, int) and isinstance(queued, int)):
        return _state_unknown_refusal(response.get('pid'), 'does not say how many builds it has')
    leaving = in_flight == 0 and queued == 0
    if leaving and response.get('upgrade') != UPGRADE_PENDING:
        return None
    view = _ask('queue') or {}
    listed = view.get('builds')
    rows = listed if isinstance(listed, list) else []
    builds = [
        {name: row.get(name, '') for name in _REFUSAL_BUILD_FIELDS}
        for row in rows
        if isinstance(row, dict) and row.get('route') == 'server'
    ]
    state = {
        'action': 'upgrade',
        'serving': _SERVING_OLD,
        'running': True,
        'pid': response.get('pid'),
        'running_version': response.get('version'),
        'version': marshalld.VERSION,
        'in_flight': in_flight,
        'queued': queued,
        'builds': builds,
    }
    refusal = {
        'status': 'error',
        'reason': REASON_BUILDS_IN_FLIGHT,
        'error': REASON_BUILDS_IN_FLIGHT,
        'message': (
            f'The build server (pid {response.get("pid")}) runs {in_flight} and holds {queued} queued '
            'build(s), so it was not upgraded and nothing was changed. Run `upgrade` again when they '
            'have ended, or `upgrade --force` to end them and upgrade now.'
        ),
        **state,
    }
    if leaving:
        refusal = {
            **state,
            'status': 'success',
            'upgrade': UPGRADE_PENDING,
            'replaced_pending_upgrade': False,
            'waits_for': [],
            'message': (
                f'The build server (pid {response.get("pid")}) is already leaving for the upgrade that was '
                'asked for before this one, so nothing was changed. Read `status` in a moment, and run '
                '`upgrade` again if it then says `stale`.'
            ),
        }
    if response.get('version') != marshalld.VERSION or not isinstance(response.get('pid'), int):
        # The sessions of the queued builds could not talk to the new version, so the
        # queue is not carried over to it.
        return refusal
    answer = _request_pending_upgrade(int(response['pid']), state, refusal)
    # Another server came between the ping and the request: it is looked at like the first one.
    return _busy_upgrade_refusal() if answer is None else answer


def _new_version_problem() -> str:
    """Return why the new version cannot start, or ``''`` when it loads.

    Asked before a busy server is told to leave: a server that exits for a version that
    is not there would leave the machine without one.
    """
    command, env, binary_path = _resolve_daemon_command()
    if not Path(binary_path).is_file():
        return f'{binary_path} does not exist'
    try:
        probe = subprocess.run(
            [*command[:-1], '--help'],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=_NEW_VERSION_CHECK_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f'{binary_path} could not be run: {type(exc).__name__}'
    if probe.returncode != 0:
        tail = (probe.stderr or '').strip().splitlines()[-1:] or ['no output']
        return f'{binary_path} does not load: {tail[0]}'
    return ''


def _start_carrier(server_pid: int) -> tuple[dict[str, Any], int]:
    """Start the process that carries the upgrade out; return what the server answered it, and its pid.

    The process ends by itself on any answer but ``pending``. One that says nothing in
    :data:`_CARRIER_ANSWER_SECONDS` is ended here, so that it asks for nothing later, and
    the answer is then empty.
    """
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join(p for p in sys.path if p)
    carrier = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), _CARRIER_VERB, '--server-pid', str(server_pid)],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        start_new_session=True,
    )
    _CARRIERS.append(carrier)
    reply: dict[str, Any] = {}
    assert carrier.stdout is not None
    readable, _, _ = select.select([carrier.stdout], [], [], _CARRIER_ANSWER_SECONDS)
    if readable:
        try:
            parsed = json.loads(carrier.stdout.readline() or '{}')
            reply = parsed if isinstance(parsed, dict) else {}
        except ValueError:
            reply = {}
    else:
        carrier.kill()
    carrier.stdout.close()
    return reply, carrier.pid


def _request_pending_upgrade(server_pid: int, state: dict[str, Any], refusal: dict[str, Any]) -> dict[str, Any] | None:
    """Hand a busy server the upgrade and answer at once that it is pending.

    Returns ``None``, with nothing changed, when another server answers in place of ``server_pid``.

    A process of this script is started detached (:func:`run_carry_upgrade`). It asks the
    server, says here what the server answered, and then starts the new version when
    the server has handed its queue over and is gone. The server gets its process id
    and start time and which server is meant: no request names a path or a command. A
    server that does not know the request is left as it is, with ``refusal``.
    """
    problem = _new_version_problem()
    if problem:
        return {
            **state,
            'status': 'error',
            'reason': REASON_NEW_VERSION_CANNOT_START,
            'error': REASON_NEW_VERSION_CANNOT_START,
            'message': f'The new version cannot start ({problem}), so the build server was not asked to '
            'leave and nothing was changed.',
        }
    reply, carrier_pid = _start_carrier(server_pid)
    if reply.get('reason') == marshalld.REFUSE_OTHER_SERVER:
        return None
    if reply.get('status') != UPGRADE_PENDING:
        # An older server answers `unknown_op`, and nothing was changed.
        return refusal
    waits_for = reply.get('waits_for')
    _append_lifecycle_audit('upgrade_pending', pid=server_pid, version=marshalld.VERSION, carrier_pid=carrier_pid)
    return {
        **state,
        'status': 'success',
        'upgrade': UPGRADE_PENDING,
        'replaced_pending_upgrade': bool(reply.get('replaced', False)),
        'waits_for': waits_for if isinstance(waits_for, list) else [],
        'carrier_pid': carrier_pid,
        'message': (
            f'The build server (pid {server_pid}) accepted the upgrade. It starts no queued build from '
            f'now on, ends none, and hands its queue to version {marshalld.VERSION} when the builds in '
            '`waits_for` have ended. Read `status` for the progress, or run `upgrade --force` to end '
            'the builds and upgrade now.'
        ),
    }


def run_carry_upgrade(args: Namespace) -> dict[str, Any]:
    """Carry a pending upgrade out: the body of the process ``upgrade`` starts for a busy server.

    Not an operator verb. It asks the server for the upgrade under its own process
    identity and prints the answer as one line for the ``upgrade`` that started it. Then
    it asks for the handover until the server grants it, waits for the server to exit
    and starts the new version. It ends without starting anything when a later
    ``upgrade`` replaced it, when the server is stopped or took the upgrade back, and
    when the new version does not load: the server then sees that it is gone and goes on
    with its queue.
    """
    server_pid = int(args.server_pid)
    # Before the request: the pid is that of the server that accepts it, or of one that is gone.
    server = process_identity(server_pid)
    me = process_identity(os.getpid())
    reply = _ask('upgrade', carrier=me, server_pid=server_pid) or {}
    print(json.dumps(reply), flush=True)
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 1)
    os.close(devnull)
    outcome: dict[str, Any] = {'status': 'success', 'action': _CARRIER_VERB, 'started': False}
    if reply.get('status') != UPGRADE_PENDING:
        return {**outcome, 'reason': 'not_accepted'}
    reason = _await_handover(server_pid, me)
    if reason:
        return {**outcome, 'reason': reason}
    return {**outcome, **_start_after_handover(server)}


def _await_handover(server_pid: int, me: dict[str, Any]) -> str:
    """Ask the server for its queue until it hands it over; return ``''``, or why no server is to be started.

    A server that is gone may have handed its queue to the process of a later upgrade,
    while this one slept. The handover names that process, and it starts the server.
    """
    while True:
        state = _ping()
        if state is None:
            if not marshalld.pid_alive(server_pid) or _is_foreign_pid(server_pid):
                left = read_handover() or {}
                if left.get('server_pid') != server_pid:
                    return 'server_gone'
                return '' if left.get('carrier', me) == me else marshalld.REFUSE_SUPERSEDED
        elif state.get('upgrade') != UPGRADE_PENDING:
            return 'upgrade_taken_back'
        elif not state.get('upgrade_waits_for'):
            if _new_version_problem():
                return REASON_NEW_VERSION_CANNOT_START
            granted = _ask('handover', carrier=me)
            # No answer says nothing: the server may have handed its queue over all the
            # same. It is asked again, or found gone with its handover written.
            if granted is not None:
                if granted.get('status') == 'ok':
                    return ''
                if granted.get('reason') != marshalld.REFUSE_BUILDS_OPEN:
                    return str(granted.get('reason') or 'handover_refused')
        time.sleep(_HANDOVER_POLL_SECONDS)


def _start_after_handover(server: dict[str, Any]) -> dict[str, Any]:
    """Start the new version once the server that handed its queue over is gone; return what serves.

    ``server`` is its process identity. A server that does not exit is killed, and never
    another one that was given its pid. Nothing is started when the handover is gone too:
    another server has taken it, or a ``stop`` or a ``drain`` took it back
    (:func:`run_stop`) and the server stays stopped.
    """
    server_pid = int(server['pid'])
    killed = False
    if (
        not _wait_for_exit(server_pid, _DRAIN_GRACE_SECONDS)
        and record_is_live(server)
        and not _is_foreign_pid(server_pid)
    ):
        # It handed its queue over and holds no build; left alone it would keep the new one out.
        _signal(server_pid, signal.SIGKILL)
        killed = _wait_for_exit(server_pid, _STOP_GRACE_SECONDS)
    # The start cleans up after the old server under its lock: another start may already
    # have a server up. A server this process killed has its record in the line below.
    started = _start_daemon(record_death=not killed, handover_of=server_pid)
    if not started.get('running') and not _was_handed_over_by(server_pid):
        return {'started': False, 'serving': _SERVING_NONE, 'pid': None, 'reason': 'stopped'}
    serving = _SERVING_NEW if started.get('running') and started.get('pid') != server_pid else _SERVING_NONE
    _append_lifecycle_audit(
        'upgrade',
        drained=True,
        version=marshalld.VERSION,
        serving=serving,
        pending=True,
        **({'old_daemon_killed': True} if killed else {}),
    )
    return {'started': serving == _SERVING_NEW, 'serving': serving, 'pid': started.get('pid')}


def _builds_ended_by_shutdown(since: float) -> list[str]:
    """Return the ids of the jobs a stopping server ended from ``since`` on, oldest first.

    Read from the job records, so it names a job that arrived after the caller looked.
    """
    ended: list[tuple[float, str]] = []
    try:
        paths = list(marshalld.Journal().directory.glob('*.json'))
    except OSError:
        return []
    for path in paths:
        try:
            entry = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not isinstance(entry, dict) or not isinstance(entry.get('result'), dict):
            continue
        updated = entry.get('updated_epoch')
        if entry['result'].get('reason') != marshalld.REASON_DAEMON_SHUTDOWN or not isinstance(updated, (int, float)):
            continue
        if updated >= since:
            ended.append((float(entry.get('created_epoch') or 0.0), str(entry.get('job_id', path.stem))))
    return [job_id for _created, job_id in sorted(ended)]


def run_upgrade(_args: Namespace) -> dict[str, Any]:
    """Drain the running daemon then start the verified version (S7).

    A version-pinned in-place upgrade: gracefully drain the current daemon, then
    launch the verified bundle copy. When no daemon is running the drain is a
    no-op and this reduces to a plain start.

    A server that runs or holds builds ends none of them unless ``--force`` is given
    (:func:`_busy_upgrade_refusal`): it accepts the upgrade and the verb answers
    ``upgrade: pending`` at once, or the verb changes nothing and answers
    ``builds_in_flight`` (a server that cannot accept one), ``server_state_unknown``
    (a live server that does not say what it builds) or ``new_version_cannot_start``.
    Forced or not, it changes nothing and answers ``server_changing`` while another
    control verb starts or stops a server.
    With ``--force``, and for a build that arrives
    after that check, the stopping server ends the builds and ``ended_builds`` names
    them. ``serving`` says which server serves afterwards — ``new``, ``old`` or
    ``none`` — and ``none`` is an error. ``old`` is only ever a server that got no
    signal. An old server that was told to stop and has not exited within the drain
    window is killed, whether it still answers or not: it takes no build and would
    exit later, leaving no server, so the new one is started in its place
    (``old_daemon_killed``). The kill goes only to a pid that still is the build
    server: one that another program has by then gets no signal, the old server
    counts as exited, and the new one is started. When the old server cannot be
    ended, no server is started and the verb answers ``serving: none`` with the
    reason ``drain_did_not_exit``.

    Reports two fields that can carry a FAILED upgrade, so a caller never has to
    infer success from the word ``success`` alone:

    * ``drain_exited`` — whether the old daemon actually exited within the drain
      grace window. ``False`` means the process the upgrade meant to replace
      outlived the window; ``old_daemon_killed`` says whether it was ended after
      it. An upgrade with nothing to drain reports ``True``: there was no process
      that failed to exit.
    * ``already_running`` — whether the start half found a daemon up that is not
      the new one. For an upgrade this is a failure signal, not an idempotent
      no-op: the version it was to start does not serve. A daemon that another
      process started in place of the drained one, from the code this upgrade would
      have started, IS the new one and is reported as such.

    A daemon found up by the start half, an old daemon that could not be ended and
    a result without a serving server each set ``status: error``.

    The failure payload carries the full shared error shape — ``error`` (the
    machine-readable code) and ``message`` (a human-readable sentence naming what
    failed) from ``ref-workflow-architecture/standards/manage-contract.md``,
    alongside the ``reason`` this verb has always reported. ``reason`` is kept
    because ``reconcile_daemon._reconcile_failure`` and the operator surface in
    ``SKILL.md`` read it; ``error`` and ``message`` are added because a payload
    that survives to a contract-aware consumer (``print_toon`` exits 0, so
    ``_invoke_executor`` hands the whole dict on) must be decodable by one. Every
    error branch sets the three fields from a single place, so the code can
    never drift from the reason.
    """
    if not getattr(_args, 'force', False):
        refusal = _busy_upgrade_refusal()
        if refusal is not None:
            return refusal
    signalled_at = time.time()
    old_daemon_killed = False
    killed_builds: list[str] = []
    # No other start gets through until the old server and its builds are gone: what
    # follows here would end the builds of the server that start had brought up.
    with _holding_start_lock() as starts_kept_out:
        drain_result = _drain(ends_upgrade=False, starts_kept_out=starts_kept_out)
        if drain_result.get('error') == REASON_SERVER_CHANGING:
            return {**drain_result, 'serving': _SERVING_OLD, 'running': True, 'version': marshalld.VERSION}
        # Absent `exited` means the drain had no daemon to wait for, which is not a
        # failure — nothing was left running.
        drain_exited = bool(drain_result.get('exited', True))
        old_pid = drain_result.get('pid')
        signalled = isinstance(old_pid, int) and bool(drain_result.get('was_running'))
        if not drain_exited and isinstance(old_pid, int) and _is_foreign_pid(old_pid):
            # The pid was the server's when the drain signalled it and is another program's
            # now: the server exited and its pid was given away. That program gets no signal.
            _cleanup_stale_state(exited=old_pid)
            drain_exited = True
        if not drain_exited and isinstance(old_pid, int):
            # It was told to stop: whether it still answers or not, it takes no build and
            # exits at a moment of its own, and until then it keeps the new server from
            # starting. Left alone it would leave the machine without a server.
            _signal(old_pid, signal.SIGKILL)
            old_daemon_killed = _wait_for_exit(old_pid, _STOP_GRACE_SECONDS)
            if old_daemon_killed:
                killed_builds = _end_builds_of_killed_server()
                _cleanup_stale_state(record_death=False, exited=old_pid)
    old_daemon_stays = not drain_exited and not old_daemon_killed
    if old_daemon_stays:
        # A start would only wait for the server that is stopping, and report it.
        start_result: dict[str, Any] = {
            'already_running': True,
            'running': False,
            'readiness': _READINESS_NOT_STARTED,
            'readiness_wait_seconds': 0.0,
        }
    else:
        start_result = _start_daemon()
    # The start half reports `running` only for a server that answered a ping. The one
    # this verb told to stop serves nobody, even while it still answers. One that was up
    # already is the new one only when it took the old one's place with the new code.
    answering_pid = start_result.get('pid') if start_result.get('running') else None
    took_its_place = (
        signalled
        and isinstance(answering_pid, int)
        and answering_pid != old_pid
        and _running_binary_path(answering_pid) == _resolve_daemon_command()[2]
    )
    already_running = bool(start_result.get('already_running', False)) and not took_its_place
    if answering_pid is None or (signalled and answering_pid == old_pid):
        serving, answering_pid = _SERVING_NONE, None
    elif already_running:
        serving = _SERVING_OLD
    else:
        serving = _SERVING_NEW
    _append_lifecycle_audit(
        'upgrade',
        drained=drain_result.get('was_running', False),
        version=marshalld.VERSION,
        serving=serving,
        **({'old_daemon_killed': True} if old_daemon_killed else {}),
    )
    result: dict[str, Any] = {
        'status': 'success',
        'action': 'upgrade',
        'drained': drain_result.get('was_running', False),
        'drain_exited': drain_exited,
        'old_daemon_killed': old_daemon_killed,
        'already_running': already_running,
        'serving': serving,
        'pid': answering_pid,
        'ended_builds': _builds_ended_by_shutdown(signalled_at),
        # The builds of an old server that had to be killed: it ended none itself.
        'killed_builds': killed_builds,
        # The start half is a readiness WAIT now, so `running` is true only when
        # the new daemon answered a ping; a bound the new daemon missed surfaces
        # as `readiness: starting` with `running: false` rather than as a start
        # that was never probed. A server that was told to stop is not running
        # for a caller either, although it may still answer.
        'running': serving != _SERVING_NONE and bool(start_result.get('running', False)),
        'readiness': start_result.get('readiness', 'ready' if start_result.get('running') else 'starting'),
        'readiness_wait_seconds': start_result.get('readiness_wait_seconds', _READINESS_WAIT_SECONDS),
        'binary_path': start_result.get('binary_path'),
        'version': marshalld.VERSION,
    }

    def _fail(code: str, message: str) -> None:
        """Stamp the full error shape from ONE place, so ``error`` cannot drift."""
        result['status'] = 'error'
        result['reason'] = code
        result['error'] = code
        result['message'] = message

    if old_daemon_stays:
        _fail(
            'drain_did_not_exit',
            f'The running daemon (pid {drain_result.get("pid")}) did not exit within the '
            f'{_DRAIN_GRACE_SECONDS}s drain window and could not be ended after it; the process '
            f'this upgrade meant to replace is still alive, so version {marshalld.VERSION} was not '
            'started. It was told to stop and takes no build. Run `stop`, then `start`.',
        )
    elif already_running and start_result.get('running'):
        _fail(
            'already_running_after_drain',
            'A daemon was already running when the upgrade tried to start version '
            f'{marshalld.VERSION}, and it is not known to run that code, so that version was '
            'not started. Read `status`, and run `upgrade` again if it says `stale`.',
        )
    elif serving == _SERVING_NONE:
        _fail(
            'no_server_after_upgrade',
            f'No build server answers after the upgrade to version {marshalld.VERSION} '
            f'(readiness: {result["readiness"]}). Run `start`, and read `status` for the cause.',
        )
    return result


def _code_changed(response: dict[str, Any]) -> bool | str:
    """Return whether the daemon's code changed on disk since it started, or ``unknown``.

    The daemon reports the digest of its code as it started and the directories it was
    taken of; it is compared with the digest of those directories now. This script may be
    another copy, so its own files say nothing about the daemon's. A daemon that reports
    either not, and files that cannot be read now, give ``unknown``: neither is evidence
    of a current daemon.
    """
    reported = response.get(marshalld.CODE_DIGEST_FIELD)
    stated = response.get(marshalld.CODE_DIRECTORIES_FIELD)
    directories = [Path(name) for name in stated if isinstance(name, str) and name] if isinstance(stated, list) else []
    if not isinstance(reported, str) or not reported or not directories:
        return _UNREPORTED
    present = marshalld.code_digest(directories)
    if not present:
        return _UNREPORTED
    return reported != present


def run_status(_args: Namespace) -> dict[str, Any]:
    """Report the daemon's running state, RUNNING provenance, and idleness (S5, D4).

    Pings the daemon over its ``0600`` socket. On a successful handshake reports
    ``running: true`` with the daemon-reported version + pid, the daemon's
    in-flight / queued job counts — reported as ``unknown`` when the daemon did
    not send them, so a daemon predating the counts extension is never rendered
    as an idle one — the build-slot cap the RUNNING daemon is applying together
    with ``max_slots_source``, the provenance that separates a configured cap from
    one that degraded to the default (both ``unknown`` when the daemon predates
    the cap-reporting extension, and a degraded source additionally gets a
    ``max_slots_warning`` line) — and — this is the D4 truthfulness fix — the
    binary the RUNNING process is actually executing (``running_binary_path``,
    sourced from the live process, not a call-time re-resolution) ALONGSIDE the
    resolved-now path a fresh start would use (``resolved_binary_path``). When the
    two differ the daemon is stale; ``binary_diverges`` says so explicitly and a
    ``note`` spells the divergence out, rather than showing one path as if it were
    the other. When the running provenance cannot be determined it is reported as
    ``unknown`` — NEVER the resolved-now path, which is the exact substitution that
    once rendered nineteen versions of drift as a clean status line.

    Beside the counts it lists the builds of the machine with their expected starts and
    ends (``builds``), and says whether a build that runs alone runs or is next. A daemon
    that predates the list, or does not answer, is named in ``queue_view`` with the remedy
    in ``queue_view_message`` and gets no ``builds``.

    When the daemon is unreachable reports ``running: false`` with a named reason
    (:func:`_down_reason`: ``no_pidfile`` when nothing claims to run, ``dead`` when
    the pidfile's pid is not alive, ``stale_pid`` when it is a live non-marshalld
    process, ``unreachable`` when a live daemon pid's socket does not answer). Also
    reports whether the caller's project is registered, so the operator sees
    enrolment and liveness in one call.
    """
    _, _, resolved_binary_path = _resolve_daemon_command()
    registry = read_registry()
    try:
        caller_root = canonicalize_root(main_checkout_root())
        registered = find_project_for_root(registry, caller_root) is not None
    except RuntimeError:
        caller_root = ''
        registered = False

    response = _ping()
    if response is not None and response.get('status') == 'ok':
        pid = response.get('pid')
        running_binary_path = _running_binary_path(pid) if isinstance(pid, int) else None
        diverges = running_binary_path is not None and running_binary_path != resolved_binary_path
        code_changed = _code_changed(response)
        waits_for = response.get('upgrade_waits_for')
        reserve_detail = response.get('memory_reserve_detail')
        result: dict[str, Any] = {
            'status': 'success',
            'action': 'status',
            'running': True,
            'version': response.get('version', ''),
            'pid': pid,
            # The RUNNING daemon's provenance, from the live process. `unknown`
            # (never the resolved path) when it cannot be read — fail-closed.
            'running_binary_path': running_binary_path if running_binary_path is not None else _UNKNOWN_PROVENANCE,
            # The resolve-now path: which binary a fresh start would launch today.
            'resolved_binary_path': resolved_binary_path,
            'binary_diverges': diverges,
            # Whether the code at the daemon's own path changed since it started. A
            # daemon that sends no digest is of unknown age, never a current one.
            'code_changed': code_changed,
            'stale': True if diverges or code_changed is True else code_changed,
            # A pending upgrade and the builds it waits for; `unknown` from a daemon
            # that predates the request.
            'upgrade': _reported_text(response, 'upgrade'),
            **({'upgrade_waits_for': waits_for} if isinstance(waits_for, list) else {}),
            # Reported only when the daemon actually sent them; an absent count
            # is `unknown`, NEVER 0 — see `_reported_int`.
            'in_flight': _reported_int(response, 'in_flight'),
            'queued': _reported_int(response, 'queued'),
            # The cap the RUNNING daemon is applying, and where it came from.
            # Both from the ping — never re-resolved here, because a local
            # resolve answers "what would a fresh daemon apply", a different
            # question. An older daemon sends neither and both read `unknown`.
            'max_slots': _reported_int(response, 'max_slots'),
            'max_slots_source': _reported_text(response, 'max_slots_source'),
            # The memory rule as the RUNNING daemon applies it: whether it holds builds
            # back, the reserve and the reading. `not_in_effect` says that the available
            # memory cannot be read here; an older daemon sends none and all read `unknown`.
            'memory_rule': _reported_text(response, 'memory_rule'),
            'memory_reserve_mb': _reported_int(response, 'memory_reserve_mb'),
            'memory_reserve_source': _reported_text(response, 'memory_reserve_source'),
            **({'memory_reserve_detail': reserve_detail} if isinstance(reserve_detail, str) else {}),
            'memory_available_mb': _reported_int(response, 'memory_available_mb'),
            'socket_path': str(marshalld.socket_path()),
            'caller_root': caller_root,
            'registered': registered,
        }
        cap_warning = _cap_source_warning(response)
        if cap_warning is not None:
            result['max_slots_warning'] = cap_warning
        if diverges:
            result['note'] = (
                f'running daemon is STALE: it is executing {running_binary_path}, but a fresh '
                f'start would resolve {resolved_binary_path}'
            )
        elif running_binary_path is None:
            result['note'] = (
                'running daemon provenance is unknown (could not read the live process argv); '
                'the resolved-now path is NOT substituted for it'
            )
        elif code_changed is True:
            result['note'] = (
                f'running daemon is STALE: the code at {running_binary_path} changed after it started; '
                'run `upgrade` to start the present code'
            )
        elif code_changed is not False:
            result['note'] = (
                'running daemon reports no digest of its code, so it is of unknown age and may predate '
                'the present code; run `upgrade` to start the present code'
            )
        if result['upgrade'] == UPGRADE_PENDING:
            result['upgrade_note'] = (
                'an upgrade is pending: the server starts no queued build, and the new version takes '
                'the queue over when the builds in `upgrade_waits_for` have ended'
            )
        return {**result, **_queue_fields(queue_view(_ask('queue'), remedy=''))}

    reason = _down_reason()
    return {
        'status': 'success',
        'action': 'status',
        'running': False,
        'reason': reason,
        # A live daemon that does not answer has to be replaced; a start would find it.
        **_queue_fields(queue_view(None, remedy='upgrade' if reason == 'unreachable' else 'start')),
        # What a build in process applies while no server answers.
        **_memory_report(),
        # No running process to read provenance from — report only the resolve-now
        # path, explicitly named so it is never misread as the running binary.
        'resolved_binary_path': resolved_binary_path,
        'socket_path': str(marshalld.socket_path()),
        'caller_root': caller_root,
        'registered': registered,
    }


# ---------------------------------------------------------------------------
# Audit-inspection verb (read-only)
# ---------------------------------------------------------------------------


def _render_audit_record(record: dict[str, Any], fates: dict[str, str]) -> dict[str, Any]:
    """Render one stored audit row into the explicit operator-view shape.

    Every rendered row leads with an explicit ``kind`` label, so an interaction
    row can never be read as a job record. An interaction row presents its
    request-scoped ``request_status`` (how the REQUEST was answered) and the
    job's ``fate`` as two separate columns — the fate is joined by ``job_id``
    from the job-fate rows in the same 7-day store.

    Fail-closed (ADR-009): a row written by an older daemon that predates these
    field names, or a job with no fate record yet, renders an explicit
    ``unknown`` rather than a silently missing field. ``unknown`` is never a
    terminal status and never the request-scoped ``queued``.

    Args:
        record: One stored audit row.
        fates: The ``job_id`` → ``fate`` map derived from the job-fate rows.

    Returns:
        The rendered row.
    """
    job_id = str(record.get('job_id', ''))
    if record.get('kind') == KIND_JOB_FATE:
        return {
            'kind': KIND_JOB_FATE,
            'job_id': job_id,
            'project_root': record.get('project_root', ''),
            'plan_id': record.get('plan_id', ''),
            'fate': record.get('fate', FATE_UNKNOWN),
            'timestamp': record.get('timestamp', ''),
        }
    rendered = {
        'kind': KIND_INTERACTION,
        'op': record.get('op', ''),
        'job_id': job_id,
        'project_root': record.get('project_root', ''),
        'plan_id': record.get('plan_id', ''),
        'request_status': record.get('request_status', FATE_UNKNOWN),
        'fate': fates.get(job_id, FATE_UNKNOWN),
        'timestamp': record.get('timestamp', ''),
    }
    reason = record.get('reason')
    if reason is not None:
        rendered['reason'] = reason
    return rendered


def run_logs(args: Namespace) -> dict[str, Any]:
    """Show the caller project's interaction-audit records (read-only, derived view).

    Resolves the caller's canonical root (``--root`` override, else the main
    checkout), reads the central ``interaction-audit.log`` through the
    :class:`InteractionAudit` reader, and returns the records whose
    ``project_root`` matches the caller — the derived project-scoped view,
    rendered through :func:`_render_audit_record` so each row's kind, its
    request-scoped status, and the job's fate are three distinct columns. The
    verb NEVER mutates the log.

    Fail-closed (ADR-9): when the log is absent or unreadable the verb returns an
    explicit empty ``records`` list with a named ``reason`` (``log_absent`` /
    ``log_unreadable``), never a fabricated success that hides a read failure. A
    present log with no matching records is a legitimate empty view (no reason).

    The verb reads the CURRENT generation. When the log has rotated past its size
    bound, ``older_generations_exist`` is true: the retained
    ``interaction-audit.log.1`` still holds older records, so an empty or short
    current tail is not read as "nothing older happened".

    Args:
        args: Parsed args carrying ``--root`` and ``--limit``.

    Returns:
        The TOON result with the project-scoped ``records`` tail.
    """
    try:
        root = _resolve_root(args.root)
    except RuntimeError as exc:
        return make_error(str(exc), code=ErrorCode.NOT_FOUND)

    limit = args.limit if args.limit is not None else _DEFAULT_LOGS_LIMIT
    audit = InteractionAudit()
    # The verb reads the CURRENT generation. When the log has rotated past its
    # size bound, the retained generation still holds older records; saying so
    # stops a caller from reading an empty tail as "nothing ever happened".
    older_generations_exist = audit.rotated_path.exists()

    if not audit.path.exists():
        return {
            'status': 'success',
            'action': 'logs',
            'caller_root': root,
            'count': 0,
            'records': [],
            'reason': 'log_absent',
            'older_generations_exist': older_generations_exist,
        }
    # read_records_or_none() is the single read+parse choke point: it returns None
    # when the log is present but unreadable/corrupt (OSError OR UnicodeDecodeError,
    # the latter not an OSError subclass), distinct from an empty [] for a
    # present-but-empty log. A corrupt log therefore fails closed to an explicit
    # log_unreadable reason here — never a crash, never a fabricated success that
    # hides the read failure (ADR-9). gc()/read_all() collapse the same None to []
    # so daemon startup stays crash-safe.
    all_records = audit.read_records_or_none()
    if all_records is None:
        return {
            'status': 'success',
            'action': 'logs',
            'caller_root': root,
            'count': 0,
            'records': [],
            'reason': 'log_unreadable',
            'older_generations_exist': older_generations_exist,
        }

    scoped = [record for record in all_records if record.get('project_root') == root]
    # Build the job_id -> fate map from EVERY project-scoped row, not just the
    # tail: a job's fate row can fall outside the --limit window while the
    # interaction row it belongs to is still rendered.
    fates = {
        str(record.get('job_id', '')): str(record.get('fate', FATE_UNKNOWN))
        for record in scoped
        if record.get('kind') == KIND_JOB_FATE and record.get('job_id')
    }
    tail = scoped[-limit:] if limit > 0 else scoped
    return {
        'status': 'success',
        'action': 'logs',
        'caller_root': root,
        'count': len(tail),
        'total_matched': len(scoped),
        'records': [_render_audit_record(record, fates) for record in tail],
        'older_generations_exist': older_generations_exist,
    }


# ---------------------------------------------------------------------------
# Machine-global build-slot cap (config get / set / migrate)
# ---------------------------------------------------------------------------


def _cap_report(cap: CapResolution) -> dict[str, Any]:
    """Render a :class:`CapResolution` as the machine-global cap report fields.

    ``max_slots_source`` and ``max_slots_detail`` ride along unconditionally,
    including a ``None`` detail on a nominal resolution: the operator surface is
    a report, and a key that appears only sometimes is one a reader learns to
    stop looking for. The VALUE alone can never distinguish a configured 5 from
    a fallback 5, which is why the source is not optional here.
    """
    return {
        'max_slots': cap.value,
        'max_slots_source': cap.source,
        'max_slots_detail': cap.detail,
        'path': cap.path,
    }


def _per_repo_report() -> dict[str, Any]:
    """Report the caller project's per-repo cap key, which never takes effect.

    Reads the CALLER's own ``marshal.json`` through the cwd-relative
    :func:`file_ops.get_marshal_path` — the same "the caller's repo" question
    ``config migrate`` asks, and deliberately NOT the cwd-independent resolver
    the cap itself uses.

    The reported ``value`` passes through :func:`_machine_config.report_safe`
    first. The read is raw by contract — the report must echo what is actually
    written — but the EMISSION is a single-line TOON field, and a newline in a
    config this process did not write would land at column zero where a consumer
    parses it as a sibling key of this very envelope.

    Returns:
        ``{'per_repo_max_slots': 'absent', ...}`` when no key is present, else
        the ``value`` together with ``in_effect: False`` — stated explicitly
        rather than implied, so a reader of the report cannot mistake a reported
        value for an operative one.
    """
    marshal_path = get_marshal_path()
    raw = read_per_repo_max_slots(marshal_path)
    if raw is None:
        return {'per_repo_max_slots': 'absent', 'marshal_json_path': str(marshal_path)}
    return {
        'per_repo_max_slots': {'value': report_safe(raw), 'in_effect': False},
        'marshal_json_path': str(marshal_path),
    }


def run_config_get(_args: Namespace) -> dict[str, Any]:
    """Report the machine-global build-slot cap, the memory rule and the caller's demoted key.

    Read-only: it writes neither file. The cap and the demoted key are reported together
    because that pairing IS the operator's question — "what cap am I running
    under, and is the key in my repository doing anything?" — and answering only
    one half is what leaves an operator editing an inert key.
    """
    return {
        'status': 'success',
        'action': 'config get',
        **_cap_report(resolve_max_slots()),
        **_memory_report(),
        **_per_repo_report(),
    }


def _memory_report() -> dict[str, Any]:
    """Report the memory rule as it stands: its state, the reserve and where it comes from.

    ``memory_rule`` is ``in_effect``, ``off`` for a reserve of ``0``, or ``not_in_effect``
    where the available memory cannot be read. A setting that is invalid or unreadable is
    named with its detail, and the default share applies in its place.
    """
    rule = memory_rule()
    report = rule.report()
    if rule.setting.detail:
        report['memory_reserve_detail'] = rule.setting.detail
    return report


def _set_memory_reserve(megabytes: int) -> dict[str, Any] | None:
    """Store the memory reserve; return an error payload when it could not be stored."""
    try:
        write_memory_reserve(megabytes)
    except ValueError as exc:
        return make_error(str(exc), code=ErrorCode.INVALID_INPUT, action='config set')
    except TimeoutError as exc:
        return make_error(str(exc), code=ErrorCode.TIMEOUT, action='config set')
    except OSError as exc:
        return make_error(str(exc), action='config set', reason='machine_config_write_failed')
    return None


def run_config_set(args: Namespace) -> dict[str, Any]:
    """Set the machine-global build-slot cap (``--max-slots``), the memory reserve, or both.

    ``--memory-reserve-mb N`` is the memory that must stay available before one more build
    starts, in MiB; ``0`` turns the rule off. It is validated before anything is written,
    so a call that names an invalid reserve changes neither setting. When the cap was
    stored and the reserve then could not be, the error carries ``max_slots_written: true``.
    A running daemon and every in-process build read the reserve again at each start.

    Rejects anything that cannot be a cap — a non-positive int, a non-int, and a
    ``bool`` (argparse ``type=int`` already excludes the latter two from the CLI,
    but the validation lives in the writer so an in-process caller is held to the
    same contract). This is the UNCONDITIONAL writer: it replaces whatever is
    there, which is also what makes it the only verb that can repair an invalid
    or unreadable machine-config value.

    The reported resolution is re-read from disk after the write, so the operator
    sees what was actually persisted rather than what was requested.
    """
    max_slots = getattr(args, 'max_slots', None)
    reserve = getattr(args, 'memory_reserve_mb', None)
    if reserve is not None and (isinstance(reserve, bool) or not isinstance(reserve, int) or reserve < 0):
        return make_error(
            f'memory_reserve_mb must be a non-negative integer, got {reserve!r}',
            code=ErrorCode.INVALID_INPUT,
            action='config set',
        )
    if max_slots is None:
        if reserve is None:
            return make_error(
                'config set needs --max-slots, --memory-reserve-mb, or both',
                code=ErrorCode.INVALID_INPUT,
                action='config set',
            )
        failed = _set_memory_reserve(reserve)
        return failed or {
            'status': 'success',
            'action': 'config set',
            **_cap_report(resolve_max_slots()),
            **_memory_report(),
            'note': 'Every build start reads the reserve again, so no restart is required.',
        }
    try:
        cap = write_max_slots(max_slots)
    except ValueError as exc:
        return make_error(str(exc), code=ErrorCode.INVALID_INPUT, action='config set')
    except TimeoutError as exc:
        return make_error(str(exc), code=ErrorCode.TIMEOUT, action='config set')
    except OSError as exc:
        # The write touches the filesystem at four points — the ``0o700`` state-dir
        # mkdir, the ``O_EXCL`` guard, the atomic temp-file replace, and the
        # ``chmod`` — so a read-only home root, a permission change under the
        # state dir, or a full disk surfaces HERE rather than as one of the two
        # arms above. Callers read the outcome from the payload ``status``, never
        # from the exit code, so letting this propagate as a traceback would break
        # the TOON envelope contract every verb on this surface is held to; a
        # louder failure is not the same thing as a reported one.
        #
        # No ``ErrorCode`` member names "the write itself failed" and borrowing
        # one that means something else would misroute it, so the named ``reason``
        # is the routing key — the same choice :func:`_remove_per_repo_max_slots`
        # makes for its guard refusal, and the same ``reason`` value the migrate
        # path already reports for a failed machine-global write.
        #
        # Ordered AFTER ``TimeoutError``, which is an ``OSError`` subclass: the
        # specific arm must be reachable, or every guard timeout would be
        # reclassified as a write failure and lose its ``TIMEOUT`` code.
        return make_error(str(exc), action='config set', reason='machine_config_write_failed')
    if reserve is not None:
        failed = _set_memory_reserve(reserve)
        if failed is not None:
            return {**failed, 'max_slots_written': True}
    return {
        'status': 'success',
        'action': 'config set',
        **_cap_report(cap),
        **_memory_report(),
        'note': (
            'A running daemon applies the new cap on its next submit — it re-resolves '
            'the cap per submit, so no restart is required.'
        ),
    }


def _remove_per_repo_max_slots() -> dict[str, Any]:
    """Delete ONLY ``build.queue.max_slots`` from the caller's ``marshal.json``.

    Writes through :mod:`_config_core`'s own :func:`load_config` /
    :func:`save_config` — the writer ``manage-providers`` and ``marshall-steward
    upgrade`` already use from outside ``manage-config`` — so the canonical
    top-level key order and the concurrent-modification fingerprint guard both
    apply and NO second ``marshal.json`` writer is introduced.

    The import is deliberately deferred into this function: ``_config_core``
    binds ``MARSHAL_PATH`` at import time, so importing it at module scope would
    make every OTHER verb in this script depend on a resolvable ``marshal.json``
    — and ``register`` / ``start`` / ``status`` must keep working in a checkout
    that has none.

    ``max_retries`` and every other key in the ``build.queue`` block survive, as
    does the block itself: the demotion is of ONE key, not of the queue's config.

    Returns:
        ``{'status': 'success'}`` on a committed removal, else an error payload
        naming ``concurrent_modification`` — the guard refusing to clobber a
        concurrent writer, which is recoverable by re-running, not a crash.
    """
    from _config_core import (
        ConcurrentConfigModificationError,
        load_config,
        save_config,
    )

    config = load_config()
    queue = config.get('build', {}).get('queue')
    if isinstance(queue, dict):
        queue.pop('max_slots', None)
    try:
        save_config(config)
    except ConcurrentConfigModificationError as exc:
        # No ErrorCode member names "a guard declined to clobber a concurrent
        # writer", and borrowing a member that means something else would route
        # this to the wrong handler. The named `reason` IS the routing key here.
        return make_error(str(exc), reason='concurrent_modification')
    return {'status': 'success'}


def _migrate_refused(reason: str, message: str, **extra: Any) -> dict[str, Any]:
    """Build a ``refused`` payload — nothing was mutated on either side.

    Every refusal is reported with BOTH files untouched, which is the verb's
    central guarantee: a migration that cannot pick a winner must not leave the
    operator half-migrated, so it declines rather than choosing.
    """
    # No `code=`: a refusal is a well-typed outcome of this verb, not a generic
    # failure, and the `outcome` / `reason` pair is what a caller branches on.
    # Borrowing an ErrorCode member that means something else would misroute it.
    return make_error(
        message,
        action='config migrate',
        outcome='refused',
        reason=reason,
        machine_config_modified=False,
        marshal_json_modified=False,
        **extra,
    )


def _migrate_committed_report(
    exc: BaseException, per_repo_value: int, marshal_path: str, post: CapResolution
) -> dict[str, Any]:
    """Report the COMMITTED-then-failed write as ``partial``, on the marker's evidence.

    Reached only with :class:`MachineConfigPostCommitError` in hand, so
    ``machine_config_modified=True`` is a claim about THIS invocation backed by
    the writer's own marker — not by a post-state that any other writer could
    have produced. The per-repo key was not removed, which is exactly the
    recoverable half-state a re-run completes through the equal-values
    ``removed_duplicate`` branch.

    The detail — not the outcome — is what branches on the re-read, because the
    marker settles authorship while only the re-read can say what the machine
    side holds NOW: the guard was released before this report ran, so a
    concurrent writer may have replaced the just-committed value. Naming this
    repository's value over such a state would be a second untrue claim riding
    on a true one.
    """
    if post.source == SOURCE_MACHINE_CONFIG and post.value == per_repo_value:
        detail = (
            f'the machine-global write LANDED — {post.path} holds build.queue.max_slots={post.value} — but the '
            f'call then failed, so build.queue.max_slots is STILL present in {marshal_path} and was NOT '
            'removed. Re-run config migrate to complete the migration through the removed_duplicate branch.'
        )
    else:
        detail = (
            f'the machine-global write LANDED — this invocation committed build.queue.max_slots={per_repo_value} '
            f'to {post.path} — but the call then failed, and the machine side no longer reads back as that value '
            f'(source={post.source}, value={post.value}), so another writer has changed it since. '
            f'build.queue.max_slots is STILL present in {marshal_path} and was NOT removed. Inspect {post.path}, '
            'then re-run config migrate.'
        )
    return make_error(
        str(exc),
        action='config migrate',
        outcome='partial',
        reason='machine_config_write_failed_after_commit',
        machine_config_modified=True,
        marshal_json_modified=False,
        detail=detail,
        **_cap_report(post),
        marshal_json_path=marshal_path,
    )


def _migrate_uncommitted_report(
    exc: BaseException, per_repo_value: int, marshal_path: str, post: CapResolution
) -> dict[str, Any]:
    """Report a write that raised with NO commit evidence — ``refused`` or ``undetermined``.

    Reached when the raising write carried no
    :class:`MachineConfigPostCommitError`, so every pre-replace failure point
    lands here: the state-dir ``mkdir``, the ``O_EXCL`` guard's timeout, and the
    temp-file write inside ``atomic_write_file``. None of them committed
    anything, and this invocation therefore has nothing to claim authorship of.

    * The machine side is still unset (:data:`SOURCE_DEFAULT`) ⇒ ``refused``,
      verbatim and with both modification fields ``False``. Nothing committed and
      nothing is there, so the refusal is TRUE here and must not be weakened.
    * Any other post-state ⇒ ``undetermined`` — **including a
      :data:`SOURCE_MACHINE_CONFIG` that equals this repository's value.** That
      equality is not authorship: the guard is released in
      :func:`write_max_slots_if_unset`'s ``finally`` before the exception reaches
      the caller, so between the raise and this re-read another writer may have
      installed the same value (a concurrent ``config migrate``, or the
      ``config set --max-slots`` the not-in-effect warning prescribes). Claiming
      ``partial`` on it reported a commit this invocation never made.
    * ``undetermined`` OMITS ``machine_config_modified`` and
      ``marshal_json_modified`` entirely — a ``false`` there would read as the
      ``refused`` both-files-untouched guarantee and a ``true`` as ``partial``,
      so the absence of the keys is the report, exactly as the absent
      ``residual_count`` is on an unmeasurable scope-creep guard.
    """
    if post.source == SOURCE_DEFAULT:
        return _migrate_refused(
            'machine_config_write_failed',
            f'refusing to migrate: the machine-global write did not happen ({exc}). Neither file was changed.',
            marshal_json_path=marshal_path,
            per_repo_max_slots=per_repo_value,
        )

    if post.source == SOURCE_MACHINE_CONFIG and post.value == per_repo_value:
        detail = (
            f'the machine-global write raised without committing, so this invocation has NO evidence that it wrote '
            f"anything — yet {post.path} now holds build.queue.max_slots={post.value}, this repository's own "
            f'value. Another writer may have installed it (a concurrent config migrate, or the '
            f'`config set --max-slots` the not-in-effect warning prescribes), so this report claims NEITHER that '
            f'this migration landed NOR that both files are untouched. build.queue.max_slots is still present in '
            f'{marshal_path} — re-run config migrate, which converges through the removed_duplicate branch.'
        )
    else:
        detail = (
            f'the machine-global write failed and the machine-global state at {post.path} could not be established '
            f'afterwards (source={post.source}, detail={post.detail}). It is therefore UNKNOWN whether the cap was '
            f'written: this report claims neither that the migration partly landed nor that both files are '
            f'untouched. Inspect {post.path}, then re-run config migrate — build.queue.max_slots is still present '
            f'in {marshal_path}.'
        )

    return make_error(
        str(exc),
        action='config migrate',
        outcome='undetermined',
        reason='machine_config_state_undetermined',
        detail=detail,
        **_cap_report(post),
        marshal_json_path=marshal_path,
        per_repo_max_slots=per_repo_value,
    )


def _migrate_write_failure_report(
    exc: BaseException, per_repo_value: int, marshal_path: str, *, committed: bool
) -> dict[str, Any]:
    """Report a raising machine-global write from the writer's own commit evidence.

    The write is NOT all-or-nothing from this caller's point of view.
    :func:`_machine_config._write_cap_unguarded` commits the atomic replace and
    THEN stats and chmods the committed file, so an ``OSError`` from either of
    those two post-replace calls arrives with the migrated cap **already on
    disk**. Reporting that as ``refused`` asserted "Neither file was changed"
    over an already-migrated machine config — a false refusal, which is the same
    untrue-signal class as a false success and worse than a bare traceback,
    because it states a condition that does not hold.

    Whether the value landed is decided by ``committed`` — the caller's test for
    :class:`MachineConfigPostCommitError`, which
    :func:`_machine_config._write_cap_unguarded` raises if and only if the
    atomic replace already returned. It is emphatically NOT decided by the
    re-read: the write guard is released in
    :func:`write_max_slots_if_unset`'s ``finally`` BEFORE the exception reaches
    the caller's ``except`` arm, so between the raise and the re-read any other
    writer may install the same value and make an equal post-state that this
    invocation did not produce. Gating ``partial`` on that equality claimed
    authorship of a commit that never happened — the inverse of the false
    refusal above, in the same function.

    The two halves live in :func:`_migrate_committed_report` (marker present ⇒
    ``partial``) and :func:`_migrate_uncommitted_report` (marker absent ⇒
    ``refused`` / ``undetermined``); each documents the branch it owns. The
    re-read is still performed, and it is still what shapes every branch's
    detail — what the machine side holds now is the operator's next question
    either way — but it no longer decides the outcome.

    Args:
        exc: The exception the guarded write raised, quoted into every branch's
            detail so the operator sees the originating failure.
        per_repo_value: The repository's validated cap — the value this
            invocation attempted to commit.
        marshal_path: The repository config the per-repo key is still in.
        committed: Whether the raising write carried the post-replace commit
            marker. Keyword-only, because a positional bool at a call site
            reads as nothing at all and this one decides an authorship claim.

    Returns:
        The ``partial`` / ``refused`` / ``undetermined`` payload for the state
        the marker and the re-read together establish.
    """
    post = resolve_max_slots()
    if committed:
        return _migrate_committed_report(exc, per_repo_value, marshal_path, post)
    return _migrate_uncommitted_report(exc, per_repo_value, marshal_path, post)


def _classify_machine_side(cap: CapResolution, per_repo_value: int, marshal_path: str) -> dict[str, Any] | None:
    """Refuse when the machine-global side is not safely writable, else ``None``.

    The three refusals share one shape and one reason: something IS on the
    machine-global side, so copying over it would destroy it.

    * :data:`SOURCE_UNREADABLE` / :data:`SOURCE_INVALID` — the file exists and
      holds something. It is emphatically NOT "unset": a cap may well be
      configured there and merely unreachable or mistyped, and overwriting it
      would silently discard an operator's setting. ``config set`` is the verb
      that repairs those; migrate is not.
    * :data:`SOURCE_MACHINE_CONFIG` with a DIFFERENT value — the disagreement
      deliverable 4 reports at the queue is the same disagreement here, and
      picking a winner is precisely what this verb declines to do.

    :data:`SOURCE_MACHINE_CONFIG` with an EQUAL value is not a refusal (it is
    ``removed_duplicate``), and :data:`SOURCE_DEFAULT` is the migratable state;
    both return ``None``.
    """
    if cap.source == SOURCE_UNREADABLE:
        return _migrate_refused(
            'machine_config_unreadable',
            (
                f'refusing to migrate: the machine-global config at {cap.path} exists but cannot be read '
                f'({cap.detail}). It is not unset, so copying build.queue.max_slots={per_repo_value!r} over it '
                f'could discard a configured cap. Repair or remove {cap.path}, then re-run config migrate.'
            ),
            machine_config_path=cap.path,
            marshal_json_path=marshal_path,
            per_repo_max_slots=per_repo_value,
        )
    if cap.source == SOURCE_INVALID:
        return _migrate_refused(
            'machine_config_invalid',
            (
                f'refusing to migrate: the machine-global config at {cap.path} holds an invalid '
                f'build.queue.max_slots ({cap.detail}). It is not unset, so copying '
                f'build.queue.max_slots={per_repo_value!r} over it could discard a configured cap. '
                f'Fix it with `config set --max-slots N`, then re-run config migrate.'
            ),
            machine_config_path=cap.path,
            marshal_json_path=marshal_path,
            per_repo_max_slots=per_repo_value,
        )
    if cap.source == SOURCE_MACHINE_CONFIG and cap.value != per_repo_value:
        return _migrate_refused(
            'values_differ',
            (
                f'refusing to migrate: {marshal_path} sets build.queue.max_slots={per_repo_value!r} while the '
                f'machine-global cap at {cap.path} is {cap.value}. Neither file was changed. Either accept the '
                f'repository value machine-wide with `config set --max-slots {per_repo_value}` and re-run '
                f'config migrate, or accept the machine-global {cap.value} by deleting '
                f'build.queue.max_slots from {marshal_path}.'
            ),
            machine_config_path=cap.path,
            marshal_json_path=marshal_path,
            per_repo_max_slots=per_repo_value,
            machine_max_slots=cap.value,
        )
    return None


def run_config_migrate(_args: Namespace) -> dict[str, Any]:
    """Move this repository's build-slot cap to its machine-global home, in one step.

    The whole verb is defined by what it refuses to do: it copies the repository
    value machine-wide ONLY when nothing is configured there, and when the two
    sides disagree it changes NEITHER file and reports both values. Picking a
    winner is not a convenience here — a per-caller cap over one shared queue is
    the disagreement the queue itself reports, so silently resolving it would
    install a cap the operator never chose.

    Outcomes:

    * ``nothing_to_migrate`` — no per-repo key (or no ``marshal.json``). Nothing
      written.
    * ``migrated`` — the machine-global side is unset; the value is copied there
      and the per-repo key removed.
    * ``removed_duplicate`` — the machine-global side already holds the SAME
      value; only the per-repo key is removed and ``machine-config.json`` is left
      byte-identical.
    * ``refused`` (``status: error``) — one of the ``reason`` values the
      ``config migrate`` table in ``manage-build-server/SKILL.md`` enumerates,
      which is the single authority for that set. Both files byte-identical on
      every one of them. The set is deliberately NOT restated here: a
      restatement drifts from the code the moment a refusal path is added, and
      this docstring had already drifted to four members while the function
      raised six.
    * ``partial`` (``status: error``) — the machine-global side is settled but
      the ``marshal.json`` edit did not commit. Re-running converges via
      ``removed_duplicate``. When it is reached from a RAISING machine-global
      write, the settled half is asserted only on the writer's own
      post-replace commit marker
      (:class:`_machine_config.MachineConfigPostCommitError`) — never on a
      re-read that merely finds this repository's value there, which any other
      writer could have put there once the write guard was released.
    * ``undetermined`` (``status: error``) — the machine-global write raised
      WITHOUT that commit marker and the state it left is not this invocation's
      to claim, so the report claims NEITHER that the migration partly landed
      NOR that both files are untouched. This covers an equal-valued
      machine-global cap as well as an unreadable or foreign one: with no
      marker, equality is a coincidence the report must not read as authorship.
      It deliberately omits ``machine_config_modified`` /
      ``marshal_json_modified`` rather than sending either a ``false`` (which
      reads as the ``refused`` guarantee) or a ``true`` (which reads as
      ``partial``): the absence IS the report. See
      :func:`_migrate_write_failure_report`.

    The machine-global write happens FIRST and is ordered that way deliberately:
    if the repository edit then fails, the recoverable state is "value is
    machine-wide, key still present", which a re-run completes. The reverse order
    would delete the operator's only record of the value before it was stored
    anywhere.
    """
    marshal_path = str(get_marshal_path())
    per_repo_raw = read_per_repo_max_slots(marshal_path)
    if per_repo_raw is None:
        return {
            'status': 'success',
            'action': 'config migrate',
            'outcome': 'nothing_to_migrate',
            'detail': (
                f'{marshal_path} carries no build.queue.max_slots (the file may not exist) — '
                'there is nothing to migrate.'
            ),
            'machine_config_modified': False,
            'marshal_json_modified': False,
            'marshal_json_path': marshal_path,
        }

    # Validate BEFORE consulting the machine side: copying a value that could
    # never be a cap would install a broken cap machine-wide, and reporting the
    # repository's own bad value is more useful than reporting a comparison
    # against it.
    #
    # This is the ONE branch a non-int value reaches, so it is also the one
    # branch that echoes arbitrary foreign text back into the refusal payload.
    # The reported field goes through `report_safe`: a newline in the
    # repository's value would otherwise land at column zero of this refusal's
    # own TOON, where a consumer reparses it as an envelope key — turning
    # `status: error` / `outcome: refused` (with both files deliberately
    # untouched) into a reported `status: success` / `outcome: migrated`. The
    # message keeps its `!r`, which escapes the same characters. Every LATER
    # refusal is reached only after this positive-int check, so their reported
    # value is an int by construction.
    if isinstance(per_repo_raw, bool) or not isinstance(per_repo_raw, int) or per_repo_raw <= 0:
        return _migrate_refused(
            'per_repo_value_invalid',
            (
                f'refusing to migrate: {marshal_path} sets build.queue.max_slots={per_repo_raw!r}, which is not a '
                'positive integer and could not be a valid cap. Correct or delete the key, then re-run '
                'config migrate.'
            ),
            marshal_json_path=marshal_path,
            per_repo_max_slots=report_safe(per_repo_raw),
        )

    cap = resolve_max_slots()
    refusal = _classify_machine_side(cap, per_repo_raw, marshal_path)
    if refusal is not None:
        return refusal

    if cap.source == SOURCE_MACHINE_CONFIG:
        # Equal values — the machine side is already correct, so ONLY the
        # redundant per-repo key goes and machine-config.json is not touched.
        removal = _remove_per_repo_max_slots()
        if removal.get('status') != 'success':
            return {
                **removal,
                'action': 'config migrate',
                'outcome': 'partial',
                'machine_config_modified': False,
                'marshal_json_modified': False,
                'detail': (
                    f'the machine-global cap at {cap.path} already holds {cap.value}, but removing '
                    f'build.queue.max_slots from {marshal_path} did not commit. Nothing was changed on either '
                    'side; re-run config migrate to complete it.'
                ),
                'machine_config_path': cap.path,
                'marshal_json_path': marshal_path,
            }
        return {
            'status': 'success',
            'action': 'config migrate',
            'outcome': 'removed_duplicate',
            'machine_config_modified': False,
            'marshal_json_modified': True,
            'detail': (
                f'the machine-global cap at {cap.path} already held {cap.value}; removed the redundant '
                f'build.queue.max_slots from {marshal_path} and left machine-config.json untouched. '
                'marshal.json is git-tracked — commit the edit.'
            ),
            **_cap_report(cap),
            'marshal_json_path': marshal_path,
        }

    # The machine side is unset. Copy the value there under the write guard, which
    # re-resolves INSIDE the guard — so a concurrent set/migrate that landed since
    # the resolve above is observed and preserved rather than overwritten.
    # ``OSError`` covers the write's filesystem points (the state-dir mkdir, the
    # ``O_EXCL`` guard, the atomic replace, the chmod). Without it a read-only
    # home root or a permission change propagated out as a traceback instead of
    # a structured envelope. ``TimeoutError`` is an ``OSError`` subclass and so is
    # now redundant in the tuple; it is kept named because the guard timeout is a
    # distinct, expected failure and a reader should not have to know the
    # exception hierarchy to see it handled.
    #
    # The envelope's CONTENT cannot be a flat refusal, because these failure
    # points do not all fall on the same side of the atomic replace: the chmod
    # runs AFTER it, so its ``OSError`` arrives with the migrated cap already
    # committed. Which side the failure fell on is carried by the exception TYPE
    # — ``MachineConfigPostCommitError`` is raised if and only if the replace
    # committed — and is forwarded as the ``committed`` marker rather than
    # re-derived from a post-read the guard no longer protects. See
    # :func:`_migrate_write_failure_report`.
    #
    # The marker arm is FIRST because the type is an ``OSError`` subclass: the
    # generic arm placed ahead of it would swallow every committed-then-failed
    # write and report it as having no commit evidence — the exact false
    # refusal this pair of arms exists to prevent.
    try:
        post, wrote = write_max_slots_if_unset(per_repo_raw)
    except MachineConfigPostCommitError as exc:
        return _migrate_write_failure_report(exc, per_repo_raw, marshal_path, committed=True)
    except (ValueError, TimeoutError, OSError) as exc:
        return _migrate_write_failure_report(exc, per_repo_raw, marshal_path, committed=False)

    if not wrote:
        # A concurrent writer won the race. Re-classify from the POST state — the
        # repository's key is never removed on the strength of a stale "unset".
        refusal = _classify_machine_side(post, per_repo_raw, marshal_path)
        if refusal is not None:
            return refusal
        if post.source != SOURCE_MACHINE_CONFIG:
            return _migrate_refused(
                'machine_config_unresolved',
                (
                    f'refusing to migrate: the machine-global write was skipped but {post.path} did not resolve '
                    f'to a configured cap (source={post.source}). Neither file was changed.'
                ),
                machine_config_path=post.path,
                marshal_json_path=marshal_path,
                per_repo_max_slots=per_repo_raw,
            )
        # Equal value landed concurrently — this is removed_duplicate, reached by
        # the race path rather than by the check above.
        removal = _remove_per_repo_max_slots()
        if removal.get('status') != 'success':
            return {
                **removal,
                'action': 'config migrate',
                'outcome': 'partial',
                'machine_config_modified': False,
                'marshal_json_modified': False,
                'detail': (
                    f'a concurrent writer set the machine-global cap at {post.path} to {post.value}, matching this '
                    f'repository, but removing build.queue.max_slots from {marshal_path} did not commit. '
                    'Re-run config migrate to complete it.'
                ),
                'machine_config_path': post.path,
                'marshal_json_path': marshal_path,
            }
        return {
            'status': 'success',
            'action': 'config migrate',
            'outcome': 'removed_duplicate',
            'machine_config_modified': False,
            'marshal_json_modified': True,
            'detail': (
                f'a concurrent writer had already set the machine-global cap at {post.path} to {post.value}, '
                f'matching this repository; removed the redundant build.queue.max_slots from {marshal_path}. '
                'marshal.json is git-tracked — commit the edit.'
            ),
            **_cap_report(post),
            'marshal_json_path': marshal_path,
        }

    removal = _remove_per_repo_max_slots()
    if removal.get('status') != 'success':
        return {
            **removal,
            'action': 'config migrate',
            'outcome': 'partial',
            'machine_config_modified': True,
            'marshal_json_modified': False,
            'detail': (
                f'the machine-global cap at {post.path} was written as {post.value}, but build.queue.max_slots is '
                f'STILL present in {marshal_path} — its removal did not commit. Re-run config migrate to '
                'complete the migration through the removed_duplicate branch.'
            ),
            **_cap_report(post),
            'marshal_json_path': marshal_path,
        }

    return {
        'status': 'success',
        'action': 'config migrate',
        'outcome': 'migrated',
        'machine_config_modified': True,
        'marshal_json_modified': True,
        'detail': (
            f'moved build.queue.max_slots={per_repo_raw} from {marshal_path} to the machine-global '
            f'{post.path}. marshal.json is git-tracked — commit the edit.'
        ),
        **_cap_report(post),
        'marshal_json_path': marshal_path,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    """Build the control-skill argparse surface."""
    parser = argparse.ArgumentParser(
        prog='manage_build_server',
        description='Operator control surface for the marshalld build server.',
        allow_abbrev=False,
    )
    sub = parser.add_subparsers(dest='command', required=True)

    register = sub.add_parser('register', help='Enrol a project (the enable signal).', allow_abbrev=False)
    register.add_argument('--root', help='Project root (default: caller main checkout).')
    register.add_argument(
        '--container',
        action='append',
        help='Worktree container directory (repeatable).',
    )
    register.add_argument(
        '--notation',
        action='append',
        help='Allowed executor notation (repeatable).',
    )
    register.set_defaults(func=run_register)

    unregister = sub.add_parser('unregister', help='Drop a project from the registry.', allow_abbrev=False)
    unregister.add_argument('--root', help='Project root (default: caller main checkout).')
    unregister.set_defaults(func=run_unregister)

    sub.add_parser('start', help='Start the daemon detached (version-pinned).', allow_abbrev=False).set_defaults(
        func=run_start
    )
    sub.add_parser('stop', help='Force-stop the daemon (SIGTERM then SIGKILL).', allow_abbrev=False).set_defaults(
        func=run_stop
    )
    sub.add_parser('drain', help='Gracefully stop the daemon (no SIGKILL).', allow_abbrev=False).set_defaults(
        func=run_drain
    )
    sub.add_parser(
        'status',
        help=(
            'Report running version, in-flight/queued counts (unknown when the daemon did not '
            'send them, never 0), the applied build-slot cap with its source (unknown for a daemon '
            'predating the fields; a degraded source is warned about), the memory rule, whether the '
            'daemon is stale (its binary differs from the resolved one, or its code changed since it '
            'started), and a pending upgrade with the builds it waits for.'
        ),
        allow_abbrev=False,
    ).set_defaults(func=run_status)
    sub.add_parser('install', help='Idempotent version-pinned start.', allow_abbrev=False).set_defaults(
        func=run_install
    )
    upgrade = sub.add_parser(
        'upgrade',
        help='Start the verified version; a server with builds is upgraded when they have ended, unless forced.',
        allow_abbrev=False,
    )
    upgrade.add_argument(
        '--force',
        action='store_true',
        help='End the running and the queued builds of the server and upgrade it.',
    )
    upgrade.set_defaults(func=run_upgrade)
    carry = sub.add_parser(
        _CARRIER_VERB,
        help='Internal: the process `upgrade` starts to carry out the upgrade of a busy server.',
        allow_abbrev=False,
    )
    carry.add_argument('--server-pid', type=int, required=True, help='The process id of the server to replace.')
    carry.set_defaults(func=run_carry_upgrade)

    logs = sub.add_parser(
        'logs',
        help="Show this project's interaction-audit records (read-only).",
        allow_abbrev=False,
    )
    logs.add_argument('--root', help='Project root (default: caller main checkout).')
    logs.add_argument(
        '--limit',
        type=int,
        help=(
            'Return the N most recent records (records are ordered oldest-first '
            f'within the returned window). Default: {_DEFAULT_LOGS_LIMIT}.'
        ),
    )
    logs.set_defaults(func=run_logs)

    config = sub.add_parser(
        'config',
        help='Read or set the machine-global build-slot cap and memory reserve, or migrate the cap.',
        allow_abbrev=False,
    )
    config_sub = config.add_subparsers(dest='config_command', required=True)
    config_sub.add_parser(
        'get',
        help=(
            'Report the machine-global max_slots with its source and path, the memory rule, plus this '
            "project's per-repo key (absent, or its value with in_effect: false)."
        ),
        allow_abbrev=False,
    ).set_defaults(func=run_config_get)
    config_set = config_sub.add_parser(
        'set',
        help='Set the machine-global max_slots, the memory reserve, or both (no restart is required).',
        allow_abbrev=False,
    )
    config_set.add_argument(
        '--max-slots',
        type=int,
        help='The machine-global build-slot cap — a positive integer.',
    )
    config_set.add_argument(
        '--memory-reserve-mb',
        type=int,
        help=(
            'The memory that must stay available before one more build starts, in MiB; '
            '0 turns the rule off. Unset, it is a third of the memory of the machine.'
        ),
    )
    config_set.set_defaults(func=run_config_set)
    config_sub.add_parser(
        'migrate',
        help=(
            "Move this repository's build.queue.max_slots machine-wide in one step: copied only "
            'when nothing is set machine-wide, per-repo key removed, and refused with neither file '
            'changed when the two values differ.'
        ),
        allow_abbrev=False,
    ).set_defaults(func=run_config_migrate)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point — dispatch a control verb and print its TOON result."""
    args = _build_arg_parser().parse_args(argv)
    return print_toon(args.func(args))


if __name__ == '__main__':
    safe_main(main)()
