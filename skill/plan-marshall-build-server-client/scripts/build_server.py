#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""build_server — the marshalld build-server CLIENT (consumption surface).

Notation: ``plan-marshall:build-server-client:build_server``

This is the tiny, deterministic consumption surface a build-dispatching context
uses to talk to ``marshalld``. It owns the verbs below and NOTHING else — it never
provisions, starts, registers, or enrols anything (that is the separate
user-invocable ``manage-build-server`` control skill, the anti-laundering wall):

* ``submit`` — S3-verify the daemon (socket-owner uid check + version handshake),
  send a job spec, and on acceptance persist the daemon-assigned ``job_id`` to the
  change-ledger (``kind=job``) so a rebuilt / harness-reaped session can re-attach
  from plan state alone. When the daemon is unreachable or an impostor owns the
  socket, returns ``degraded(reason=…)`` so the caller falls back to an in-process
  build (never a hard failure).
* ``wait`` — one server-side bounded long-poll. Returns a terminal status-TOON, or
  on bound expiry a LIVE ``running`` or ``queued`` status with the job's place in the
  queue and its expected start and end — NEVER a timeout-shaped empty body. The caller
  re-issues ``wait`` on a live return; it MUST NOT ``run_in_background`` or ``sleep``
  the wait (a harness-reaped wait costs one re-poll, not the whole build). With no
  ``--job-id`` the verb re-attaches via the latest ``kind=job`` ledger row for the
  plan.
* ``queue`` — list every build of the machine, whoever started it, with its expected
  start and end. A daemon that is down or predates the list is named with the remedy.
* ``cancel`` — end one build of the daemon and never the daemon. A build of another
  working tree, or one that several submits stand behind, is ended only with ``--force``.
* ``ping`` — the identity handshake alone: report the daemon version/pid, or
  ``down`` + a named reason.
* ``preflight`` — F2, ONE deterministic call returning exactly one of
  ``disabled`` (project not registered — NO daemon round-trip), ``ready`` (daemon
  answered a verified handshake), or ``down`` + a named reason.

The daemon answers one op per connection (it reads one frame, replies, closes), so
the S3 handshake is its own short-lived ``ping`` connection distinct from the
connection of the request that follows it. The socket lives beside the registry
under the machine-global marshalld state dir; the client resolves it from
:func:`_build_server_registry.registry_dir` rather than importing the daemon.

Usage:
    python3 .plan/execute-script.py plan-marshall:build-server-client:build_server preflight
    python3 .plan/execute-script.py plan-marshall:build-server-client:build_server submit \
        --command '["python3", "/tree/.plan/execute-script.py", "notation", "run"]' \
        --exec-path /tree --project-path /tree --plan-id my-plan
    python3 .plan/execute-script.py plan-marshall:build-server-client:build_server wait --job-id JOB
    python3 .plan/execute-script.py plan-marshall:build-server-client:build_server queue
    python3 .plan/execute-script.py plan-marshall:build-server-client:build_server ping
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import socket
import time
import uuid
from argparse import Namespace
from pathlib import Path
from typing import Any

from _build_server_handover import (
    HANDOVER_RETRY_SECONDS,
    HANDOVER_SUBMIT_FLAG,
    REASON_HANDOVER_VOID,
    REFUSE_HANDOVER,
    REFUSE_SUBMIT_TOO_OLD,
    STATE_VOID,
    SUBMIT_FIRST_SENT_FIELD,
    SUBMIT_ID_FIELD,
    announced_until,
    give_up_handover,
    had_queued,
    look_at_handover,
    server_has_job,
)
from _build_server_protocol import (
    APPLIED_BOUND_WIRE_FIELDS,
    CANCEL_FORCIBLE,
    ERROR_SUBMIT_NOT_CONFIRMED,
    LIVE_STATUSES,
    PROTOCOL_VERSION,
    REASON_CANCELLED,
    REASON_NOT_TAKEN_OVER,
    REFUSAL_FIELD,
    REFUSE_IN_PROCESS_BUILD,
    REFUSE_OTHER_TREE,
    REFUSE_SEVERAL_SUBMITS,
    STATUS_KILLED,
    STATUS_NOT_FOUND,
    STATUS_QUEUED,
    STATUS_REFUSED,
    TERMINAL_STATUSES,
    UNANSWERED_FIELD,
    FrameError,
    job_view,
    make_job_spec,
    positive_timeout_seconds,
    queue_view,
    recv_frame,
    send_frame,
)
from _build_server_registry import (
    canonicalize_root,
    find_project_for_root,
    read_registry,
    registry_dir,
)
from _ledger_core import (
    KIND_JOB,
    append_entry,
    job_record,
    read_entries,
    read_entries_recovering,
)
from marketplace_paths import NO_PLAN_SENTINEL, main_checkout_root, names_real_plan
from plan_logging import log_entry
from triage_helpers import ErrorCode, make_error, print_toon, safe_main
from worktree_sha import compute_worktree_sha

# The socket filename mirrors marshalld.socket_path() — the daemon binds
# `<home_root>/marshalld/socket`, and registry_dir() resolves that same
# `<home_root>/marshalld` directory, so the client reaches the socket without
# importing (or coupling to) the daemon module.
_SOCKET_FILENAME = 'socket'

_DEFAULT_WAIT_BOUND = 300
"""Default wait long-poll bound in seconds (matches the daemon default)."""

_CONNECT_TIMEOUT_SECONDS = 5.0
"""Socket connect / short-op (ping, submit) I/O timeout."""

_WAIT_TIMEOUT_MARGIN_SECONDS = 30
"""Extra socket-read budget over the wait bound (the daemon holds up to `bound`)."""

# Degraded (fallback) reasons — the caller reads `reason` and falls back to an
# in-process build; NONE of these is a hard failure.
REASON_SOCKET_ABSENT = 'socket_absent'
REASON_IMPOSTOR_SOCKET = 'impostor_socket'
REASON_UNREACHABLE = 'unreachable'
REASON_VERSION_MISMATCH = 'version_mismatch'
REASON_HANDSHAKE_FAILED = 'handshake_failed'

REASON_REPLY_LOST = 'reply_lost'
"""``reason`` of a cancel or a submit that was sent and whose answer did not arrive.

It is not one of the fallback reasons: a submit reports it with
:data:`ERROR_SUBMIT_NOT_CONFIRMED`."""

_LOST_SUBMIT_SECONDS = 90.0
"""How long a submit whose answer was lost asks a server that may have its job.

A server that lives and answers nobody for that long is not waited for. It may still go on and
build the job, so the session reports :data:`ERROR_SUBMIT_NOT_CONFIRMED` and builds nothing."""

_KILLED_MESSAGE = 'externally killed — not flaky, do not blind-retry'
_CANCELLED_MESSAGE = 'cancelled with `build_server cancel` — the build was ended on request and has no result'

# Fields passed through from a daemon status payload to the client-facing TOON. What a
# job's reply says about its place in the queue is added by `job_view`.
_PASSTHROUGH_STATUS_FIELDS = (
    'job_id',
    'elapsed',
    'last_progress',
    'exit_code',
    'duration_seconds',
    'log_file',
    # The bound a `timeout` / `killed` job was measured against and where it came
    # from. Without them the client-facing TOON names a non-finish while
    # withholding which bound applied, and a consumer falls back to reading
    # `duration_seconds` as if it were the bound. A daemon that predates the
    # fields sends neither, and neither is rendered. Spliced from the wire
    # contract's own tuple, so a field added there is passed through here.
    *APPLIED_BOUND_WIRE_FIELDS,
    # A daemon status_payload(STATUS_REFUSED, reason=...) carries its refusal
    # detail in `reason`; without it here the wait path silently drops the only
    # field saying WHY the job was refused.
    'reason',
    REFUSAL_FIELD,
    # A daemon that could not prepare or use the job log reports a LAUNCH fault
    # (`error`) with where it looked (`wrapper`, `project_dir`) and no log to read.
    # Without these the routed client cannot tell a log-file fault from a red build,
    # and the reason it does receive has no class to travel beside.
    'error',
    'wrapper',
    'project_dir',
    # How long an admitted-but-not-started job has waited, or a started one did.
    'queued_seconds',
    UNANSWERED_FIELD,
)


# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------


def _socket_path() -> Path:
    """Return the machine-global marshalld socket path (beside the registry)."""
    return registry_dir() / _SOCKET_FILENAME


def _resolve_project_root(explicit: str | None) -> str:
    """Resolve the project root for a registry lookup, canonicalised.

    An explicit ``--project-path`` wins; otherwise the caller's main checkout
    root is used, falling back to the current working directory when the caller
    is not inside a git repository.

    Args:
        explicit: The ``--project-path`` value, or ``None``.

    Returns:
        The canonical (symlink-resolved, absolute) project root string.
    """
    if explicit:
        return canonicalize_root(explicit)
    try:
        return canonicalize_root(main_checkout_root())
    except RuntimeError:
        return canonicalize_root(os.getcwd())


# ---------------------------------------------------------------------------
# S3 identity: socket-owner check + version handshake
# ---------------------------------------------------------------------------


def _socket_owner_reason(sock_path: Path) -> str | None:
    """Return a degraded reason when the socket is absent or owned by another uid.

    S3: the client trusts a daemon response only when the socket is owned by the
    client's own uid — an impostor socket planted by another user is treated as
    unreachable (fallback), never trusted. A missing socket means the daemon is
    down.

    Args:
        sock_path: The daemon socket path.

    Returns:
        :data:`REASON_SOCKET_ABSENT`, :data:`REASON_IMPOSTOR_SOCKET`, or ``None``
        when the socket exists and is owned by this uid.
    """
    if not sock_path.exists():
        return REASON_SOCKET_ABSENT
    try:
        stat_result = os.stat(sock_path)
    except OSError:
        return REASON_SOCKET_ABSENT
    if stat_result.st_uid != os.getuid():
        return REASON_IMPOSTOR_SOCKET
    return None


class ReplyLost(FrameError):
    """The daemon got the request and its answer did not arrive: it may have carried the request out."""


def _call_daemon(request: dict[str, Any], *, timeout: float) -> dict[str, Any]:
    """Open a short-lived connection, send one request frame, return the response.

    The daemon serves exactly one op per connection, so each call gets a fresh
    connection. The socket is closed unconditionally.

    Args:
        request: The request payload (carries the ``op`` discriminator).
        timeout: Socket connect / I/O timeout in seconds.

    Returns:
        The decoded response payload.

    Raises:
        OSError: on connect / send failure; the daemon has not read the request.
        ReplyLost: when the request was sent and no readable answer came back.
    """
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(str(_socket_path()))
        send_frame(sock, request)
        try:
            return recv_frame(sock)
        except (OSError, FrameError) as exc:
            raise ReplyLost(str(exc)) from exc
    finally:
        sock.close()


def _handshake(sock_path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Perform the S3 identity handshake: owner check + verified ``ping``.

    Returns the ping response when the socket is owned by this uid AND the daemon
    answers ``status: ok`` with the expected :data:`PROTOCOL_VERSION`; otherwise
    returns a named degraded reason and no response.

    Args:
        sock_path: The daemon socket path.

    Returns:
        A ``(response, reason)`` pair — exactly one is non-``None``.
    """
    reason = _socket_owner_reason(sock_path)
    if reason is not None:
        return None, reason
    try:
        response = _call_daemon({'op': 'ping'}, timeout=_CONNECT_TIMEOUT_SECONDS)
    except (OSError, FrameError):
        return None, REASON_UNREACHABLE
    if response.get('status') != 'ok':
        return None, REASON_HANDSHAKE_FAILED
    if str(response.get('version', '')) != PROTOCOL_VERSION:
        return None, REASON_VERSION_MISMATCH
    return response, None


def _ask_for_job(request: dict[str, Any], *, timeout: float, bound: float) -> tuple[dict[str, Any] | None, str | None]:
    """Ask for a job a server has or may have, and return without an answer only when this session may build it.

    The request is a ``wait``, whose job a server has queued, or a ``submit``. A submit that
    was sent and whose answer was lost may be queued too, so it is sent again: its id makes
    it the same one. A submit that reached no server has no job there.

    :func:`_ask_through_handover` ends when the announced time is over. The new server may
    have the job by then and serve a moment later, so this session first says that it takes
    the job back (:func:`_build_server_handover.give_up_handover`). When the server was
    faster the job is the server's for as long as its process lives, because it may go on
    at any moment and build it. That holds also after the server served and removed the
    handover (:func:`_build_server_handover.server_has_job`), and while nobody has said yet
    who builds the job. The server is asked on until ``bound`` seconds have passed. A ``wait``
    is then answered that its job is queued, as by a server that has not started it, and once no
    change of servers is announced any more also why no server answered (:data:`UNANSWERED_FIELD`).
    A submit has no job id to answer with, so its reason is :data:`ERROR_SUBMIT_NOT_CONFIRMED`: the one
    reason after which this session must not build.

    That is also the reason when the submit is sent again and the answer names no job, or none
    comes. Both speak of the later try. The first may have been accepted, by this server or
    by one before it, and the build may have run. So after a lost answer this session builds
    only a job that it took back, which is one that the handover had queued
    (:func:`_build_server_handover.had_queued`): a build that ended before is not in it.

    Returns:
        ``(response, None)`` or ``(None, reason)``, with the reasons of
        :func:`_ask_through_handover` and the one above.
    """
    waits = request['op'] == 'wait'
    may_be_queued = waits
    ends = time.monotonic() + bound
    # Read before the first try, because a server that serves during it removes the file.
    handed_over = bool(look_at_handover())
    asked_again = False
    while True:
        response, reason = _ask_through_handover(
            request, timeout=timeout, lost_reply='' if waits else REASON_REPLY_LOST, ends=ends
        )
        may_be_queued = may_be_queued or reason == REASON_REPLY_LOST
        if response is not None:
            settled = waits or not may_be_queued or response.get('status') == STATUS_QUEUED
            if settled or response.get('reason') == REFUSE_SUBMIT_TOO_OLD:
                return response, None
            return None, ERROR_SUBMIT_NOT_CONFIRMED
        if not may_be_queued:
            return None, reason
        found = give_up_handover()
        if not found and not (waits and server_has_job(request['job_id'])):
            # The new server removed the handover once it served, so it answers now, or there was none.
            # A server that loses the answer again still takes requests, so it is asked until the end.
            once_more = not asked_again and (handed_over or reason in (REASON_HANDOVER_VOID, REASON_REPLY_LOST))
            if not once_more and (reason != REASON_REPLY_LOST or time.monotonic() >= ends):
                return None, reason if waits else ERROR_SUBMIT_NOT_CONFIRMED
            if asked_again:
                time.sleep(HANDOVER_RETRY_SECONDS)
            asked_again = True
            continue
        handed_over = True
        if found.get('state') == STATE_VOID:
            taken_back = waits or had_queued(found, request[SUBMIT_ID_FIELD])
            return None, REASON_HANDOVER_VOID if taken_back else ERROR_SUBMIT_NOT_CONFIRMED
        if time.monotonic() >= ends:
            if not waits:
                return None, ERROR_SUBMIT_NOT_CONFIRMED
            # During an announced change nothing is wrong yet: the new server is starting.
            unanswered = {} if reason == REASON_HANDOVER_VOID else {UNANSWERED_FIELD: reason}
            return {'status': STATUS_QUEUED, 'job_id': request['job_id'], **unanswered}, None
        time.sleep(HANDOVER_RETRY_SECONDS)


def _ask_through_handover(
    request: dict[str, Any] | None, *, timeout: float, lost_reply: str = '', ends: float | None = None
) -> tuple[dict[str, Any] | None, str | None]:
    """Hand the daemon one request after the handshake, and wait through a change of servers.

    With no ``request`` the answer to the handshake is the response.

    While a server has announced that it hands its queue to the next one
    (:func:`_build_server_handover.announced_until`), a request that finds no server, or
    that the leaving server answers with the handover mark, is tried again until the
    announced time has passed. Without an announcement nothing is tried twice, so a
    server that is only down costs the caller no time. A try may take long, so whether
    a change is announced is read before the first one.

    ``lost_reply`` is for a request that must not count as undone when its answer is lost
    (:class:`ReplyLost`): it is then the reason, whatever a later try finds.

    ``ends`` is the ``time.monotonic()`` at which the request is over. No try follows it,
    also while the change is still announced. Each try of a ``wait`` asks the server to
    answer within what is left of it, in whole seconds, and ``timeout`` comes on top.

    Returns:
        ``(response, None)``, or ``(None, reason)`` with the degraded reason of the last
        try. After a wait for a new server that did not come the reason is
        :data:`REASON_HANDOVER_VOID`: no server is known to be down, the announced one
        was not there in time, so the fallback record counts no degraded build. A response
        that follows a lost answer comes with ``lost_reply`` as the reason.
    """
    waited = announced_until() is not None
    waits = request is not None and request['op'] == 'wait'
    last_try = False
    lost = ''
    while True:
        response, reason = _handshake(_socket_path())
        if request is not None and reason is None:
            bound = max(0, math.ceil(ends - time.monotonic())) if waits and ends is not None else 0
            asked = {**request, 'bound': bound} if waits else request
            try:
                response = _call_daemon(asked, timeout=timeout + bound)
            except (OSError, FrameError) as exc:
                response, reason = None, REASON_UNREACHABLE
                if isinstance(exc, ReplyLost):
                    lost = lost_reply
        if response is not None and response.get(HANDOVER_SUBMIT_FLAG) is not True:
            return response, lost or None
        until = announced_until()
        if until is None:
            if response is not None:
                return response, lost or None
            if waited and not last_try:
                # The announcement ended while this try ran: the new server may have
                # taken it a moment ago, so it is asked once more.
                last_try = True
                continue
            return None, lost or (REASON_HANDOVER_VOID if waited else reason)
        waited = True
        if ends is not None and time.monotonic() >= ends:
            return None, lost or REASON_HANDOVER_VOID
        time.sleep(max(0.0, min(HANDOVER_RETRY_SECONDS, until - time.time())))


# ---------------------------------------------------------------------------
# Result rendering
# ---------------------------------------------------------------------------


def _audit_log(plan_id: str, level: str, message: str) -> None:
    """Write one captured work-log entry for a build-server interaction outcome.

    A plan-scoped outcome goes to the plan's work log. A plan-less one — anything
    :func:`names_real_plan` rejects, which includes the ``NO_PLAN`` sentinel a
    plan-less submission carries on the wire and in the ledger — has no
    plan-scoped work log to write to, so it goes to the GLOBAL work log with its
    plan-less identity prefixed onto the message (a log path cannot carry it).
    Neither route is silent: every interaction outcome lands somewhere, which is
    what `build-server-client/SKILL.md` promises and what keeps a green
    main-checkout build visible beside the plans' own builds.

    Otherwise it delegates to the same ``plan_logging`` substrate the
    ``manage-logging`` work verb writes through, so no interaction outcome is
    emitted only at an uncaptured Python log level and silently lost.

    Secrets discipline: callers pass ONLY non-secret correlation fields
    (``job_id`` / ``job_status`` / ``reason`` / ``notation`` / ``attached`` /
    ``elapsed`` / ``eta``) — NEVER the raw ``--command`` argv, ``exec_path`` /
    ``project_path``, env, or any spec field that may carry secrets.

    Args:
        plan_id: Submitting plan id; empty or ``NO_PLAN`` for a plan-less build,
            which routes the entry to the global log.
        level: Captured log level — ``INFO`` for a normal outcome, ``WARNING``
            for a fallback / refusal.
        message: The pre-formatted, secret-free outcome message.
    """
    if not names_real_plan(plan_id):
        _audit_log_plan_less(level, f'plan={NO_PLAN_SENTINEL} ' + message)
        return
    log_entry('work', plan_id, level, message)


def _audit_log_plan_less(level: str, message: str) -> None:
    """Write a plan-less interaction outcome to the GLOBAL work log.

    A plan-less submission is a legitimate build — the main checkout's own
    ``generate-*`` calls run that way — and it is traced so a green result for the
    main checkout is never indistinguishable from a green result for a plan's
    worktree beside it in the same journal. The global
    fallback (``plan_id=None``) is the log that exists when no plan does; the
    caller states the plan-less identity IN the message, because the log path
    cannot.

    Best-effort like every other audit write: :func:`log_entry` swallows a failed
    append, so a logging fault never fails a submission.

    Args:
        level: Captured log level — ``INFO`` for a normal outcome, ``WARNING``
            for a fallback / refusal.
        message: The pre-formatted, secret-free outcome message.
    """
    log_entry('work', None, level, message)


def _degraded(reason: str) -> dict[str, Any]:
    """Render a degraded (fallback) result the caller acts on by building locally."""
    return {
        'status': 'degraded',
        'reason': reason,
        'fallback': 'in_process',
        'message': f'build server unavailable ({reason}); fall back to in-process build',
    }


def _render_job_status(response: dict[str, Any]) -> dict[str, Any]:
    """Map a daemon status payload to the client-facing TOON.

    The daemon's ``status`` becomes ``job_status`` (so the client-call ``status``
    stays free to report the CLIENT outcome); the running / terminal detail
    fields pass through, and a job's place in the queue is added by
    :func:`_build_server_protocol.job_view`. A ``killed`` job carries the
    no-blind-retry message so a harness reap is never mistaken for a flaky build. One that
    was cancelled, or that a new server did not take over, says that instead.

    Args:
        response: The decoded daemon status payload.

    Returns:
        The client-facing result dict.
    """
    job_status = str(response.get('status', ''))
    out: dict[str, Any] = {'status': 'success', 'job_status': job_status}
    for key in _PASSTHROUGH_STATUS_FIELDS:
        if key in response:
            out[key] = response[key]
    if job_status in LIVE_STATUSES | TERMINAL_STATUSES:
        out.update(job_view(response))
    if 'errors' in response:
        out['errors'] = response['errors']
    if job_status == STATUS_KILLED:
        out['message'] = _killed_message(response)
    if UNANSWERED_FIELD in out:
        why = out[UNANSWERED_FIELD]
        out['message'] = (
            f'the server that took this build did not answer this session ({why}), so the build may be queued, '
            'running or ended there. Do not build it in process. Asking again does not help while the reason stays: '
            f'see `manage_build_server {_QUEUE_REMEDIES.get(why, "status")}`.'
        )
    return out


def _killed_message(response: dict[str, Any]) -> str:
    """Say what ended a ``killed`` job, as far as the server states it."""
    reason = response.get('reason')
    if reason == REASON_CANCELLED:
        return _CANCELLED_MESSAGE
    if reason != REASON_NOT_TAKEN_OVER:
        return _KILLED_MESSAGE
    refusal = response.get(REFUSAL_FIELD)
    cause = f' ({refusal})' if refusal else ''
    return (
        f'not taken over by the new build server{cause} — the build never ran. '
        'Running it again helps only when the cause is gone'
    )


# ---------------------------------------------------------------------------
# Re-attach via the change-ledger
# ---------------------------------------------------------------------------


def _record_job(
    job_id: str,
    plan_id: str,
    fingerprint: str,
    notation: str,
    project_path: str,
    exec_path: str,
) -> None:
    """Persist a ``kind=job`` re-attach row to the change-ledger at submit time.

    ``plan_id`` is stored VERBATIM — a plan-less submission carries the
    ``NO_PLAN`` sentinel, never ``None``, so the ``kind=job`` row is on the same
    never-null contract as ``kind=build``. :func:`_latest_job_id_for_plan`
    matches on that same verbatim value, so the write and the re-attach read
    agree by construction.

    ``project_path`` / ``exec_path`` are recorded so a later ``wait`` — a
    separate process that never saw the submit's argv — can name the tree the
    job built. They stay out of the work log (a path can carry a secret); the
    ledger is the local, git-ignored store that already keeps this row's
    ``worktree_sha``, the hash of exactly these paths.
    """
    append_entry(
        job_record(
            job_id=job_id,
            plan_id=plan_id,
            fingerprint=fingerprint,
            notation=notation,
            worktree_sha=compute_worktree_sha(project_path),
            exec_path=exec_path,
            project_path=project_path,
        )
    )


def _job_row(job_id: str) -> dict[str, Any] | None:
    """Return the ``kind=job`` row for ``job_id``, or ``None`` when unreadable.

    This is the reader side of the submit/wait pair: the daemon's status payload
    carries the job's outcome and never its paths, so the wait reply takes the
    tree from the record the submit wrote. An unreadable ledger and a row-less
    job both answer ``None`` — the caller then reports no tree at all rather
    than a guessed one.
    """
    try:
        entries = read_entries()
    except (OSError, ValueError):
        # Reading the ledger is best-effort on this path. ``ValueError`` guards the
        # reader's own path resolution; a non-UTF-8 byte is swallowed INSIDE
        # ``read_entries`` (it answers what it decoded), so a corrupt ledger reaches
        # here as an empty or partial row list rather than as a raise. Either way a
        # wait must report the daemon's result with no tree fields rather than fail
        # with ``internal_error`` and lose a finished job.
        return None
    matching = [entry for entry in entries if entry.get('kind') == KIND_JOB and entry.get('job_id') == job_id]
    return matching[-1] if matching else None


def _job_tree_fields(row: dict[str, Any] | None) -> dict[str, Any]:
    """Render the tree a job built, from its ``kind=job`` row.

    The three fields a caller needs to compare "the tree built" with "the tree I
    meant": ``exec_path``, ``project_path`` and ``plan_id``, the last stated as
    the ``NO_PLAN`` sentinel rather than left blank. A row written before the
    path fields existed carries neither, and then renders nothing — the absence
    is the honest answer, and a fabricated path would be the one thing this
    reply exists to prevent.
    """
    if row is None:
        return {}
    fields: dict[str, Any] = {}
    for key in ('exec_path', 'project_path'):
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            fields[key] = value
    plan_id = row.get('plan_id')
    if isinstance(plan_id, str) and plan_id.strip():
        fields['plan_id'] = plan_id
    return fields


def _latest_job_id_for_plan(plan_id: str) -> str | None:
    """Return the most recent ledger ``kind=job`` ``job_id`` for ``plan_id``.

    The re-attach path: a session that lost its ``job_id`` (rebuilt context, a
    harness-reaped wait) recovers the in-flight build's id from the durable
    ledger rather than losing the running build.

    Args:
        plan_id: The plan whose latest submission to recover — the ``NO_PLAN``
            sentinel for a plan-less submission, matched verbatim against the
            value :func:`_record_job` wrote.

    Returns:
        The latest recorded ``job_id`` for the plan, or ``None`` when none exists.
    """
    try:
        entries = read_entries_recovering(after_last_gap=True)
    except (OSError, ValueError):
        # The re-attach path picks ONE row — the latest job id — so a TRUNCATED read
        # is not a degraded answer here, it is the WRONG answer: a prefix can hide the
        # newest job and hand back an older one. The recovering reader refuses a torn
        # or unreadable tail (as :class:`LedgerReadError`, an ``OSError``) but SKIPS a
        # malformed INTERIOR line, because one corrupt line in the middle of a
        # long-lived shared ledger must not make the running build unrecoverable for
        # good. An unreadable ledger is indistinguishable, from the caller's point of
        # view, from one that holds no matching row: returning None falls through to
        # run_wait's existing NOT_FOUND result instead of crashing the client.
        # ``ValueError`` guards the reader's own path resolution.
        return None
    matches = [
        entry.get('job_id')
        for entry in entries
        if entry.get('kind') == KIND_JOB and entry.get('plan_id') == plan_id and entry.get('job_id')
    ]
    return str(matches[-1]) if matches else None


_CONTROL_CHAR_PATTERN = re.compile(r'[\x00-\x1f\x7f]')
"""C0 control characters (incl. ``\\n`` / ``\\r``) plus DEL, stripped from the
notation before it is interpolated into a free-text ``_audit_log`` message.

The plan-scoped work log (``plan_logging.format_log_entry``) is a plain-text,
line-oriented format parsed back by a per-line header regex — it is NOT
JSON-escaped. ``command[2]`` is a client-supplied string (from ``--command``,
validated only as "a JSON array of strings"), so an unsanitized embedded
newline could forge a fake ``[timestamp] [LEVEL] [hash]`` header line into the
work log (CWE-117 log injection). Stripping control characters here closes
that vector while leaving a well-formed notation (e.g.
``plan-marshall:build-pyproject:pyproject_build``) byte-identical."""


def _sanitize_for_log(value: str) -> str:
    """Strip control characters so ``value`` is safe to interpolate into a message.

    The plan-scoped work log is a line-oriented plain-text format parsed back by a
    per-line header regex (see :data:`_CONTROL_CHAR_PATTERN`). Any client-supplied
    string interpolated into an ``_audit_log`` message — the executor notation OR a
    ``--job-id`` — could otherwise forge a fake header line (CWE-117 log injection).
    This is the single sanitization seam for every such value.
    """
    return _CONTROL_CHAR_PATTERN.sub('', value)


def _notation_from_command(command: list[str]) -> str:
    """Derive the executor notation (``command[2]``) from an executor-form argv.

    Control characters are stripped (see :func:`_sanitize_for_log`) so the
    returned value is always safe to interpolate into a free-text log message
    or ledger field. This sanitized value is used ONLY for correlation/logging
    (``_audit_log`` messages, the ledger ``kind=job`` row) — the original,
    unmodified ``command`` list is still what is submitted to the daemon, so
    the S1.4 notation-allowlist check the verifier performs is unaffected.
    """
    if len(command) < 3:
        return ''
    return _sanitize_for_log(command[2])


# ---------------------------------------------------------------------------
# Verbs
# ---------------------------------------------------------------------------


def _submit_not_confirmed(plan_id: str, notation: str, reason: str) -> dict[str, Any]:
    """Report a submit that a server may have accepted; it is no reason to build in process."""
    _audit_log(
        plan_id,
        'WARNING',
        f'build-server submit not confirmed: reason={reason} notation={notation}; nothing was built in this session',
    )
    return {
        'status': 'error',
        'error': ERROR_SUBMIT_NOT_CONFIRMED,
        'reason': reason,
        'message': f'a build server may have accepted this build without this session getting its answer ({reason}), '
        'so whether it runs or has run there is unknown. This session built nothing. Find out what became of it '
        'before you run the build again, which may build it a second time: `build_server queue` lists it while it '
        'is queued or running, and `manage_build_server logs` shows submits the server accepted and how their '
        'jobs ended, but not which submit a job belongs to. A job that neither names may have run all the same.',
    }


def run_submit(args: Namespace) -> dict[str, Any]:
    """Verify the daemon, submit a job, and record the ``job_id`` for re-attach."""
    try:
        command = json.loads(args.command)
    except json.JSONDecodeError as exc:
        return make_error(
            f'--command must be a JSON array of argv tokens: {exc}',
            code=ErrorCode.INVALID_INPUT,
        )
    if not isinstance(command, list) or not all(isinstance(token, str) for token in command):
        return make_error(
            '--command must be a JSON array of strings',
            code=ErrorCode.INVALID_INPUT,
        )

    project_path = args.project_path or os.getcwd()
    exec_path = args.exec_path or project_path
    # A plan-less submission carries the NO_PLAN sentinel, not the empty
    # string, so the job spec on the wire and the kind=job ledger row match the
    # kind=build row's never-null contract. `_audit_log` still treats the
    # sentinel as absent — there is no plan-scoped work log to write to — and
    # the queued line is written to the GLOBAL work log instead, below.
    plan_id = args.plan_id or NO_PLAN_SENTINEL
    notation = _notation_from_command(command)
    # ``args.timeout`` is the caller's EXPLICIT build bound, forwarded onto the
    # wire. ``None`` means "this submit stated no bound" and leaves the daemon on
    # its own default; anything else is a real override the daemon must honour,
    # because a ``--timeout`` the routed leg cannot transmit is a bound the
    # client asked for and never got.
    spec = make_job_spec(
        command=command,
        exec_path=exec_path,
        project_path=project_path,
        plan_id=plan_id,
        timeout=args.timeout,
    )

    # The flag says that this session waits through a change of servers, so the job
    # may be handed to the next one. The id and the time are the same each time this submit is sent.
    request = {
        'op': 'submit',
        'job': spec.to_dict(),
        HANDOVER_SUBMIT_FLAG: True,
        SUBMIT_ID_FIELD: uuid.uuid4().hex,
        SUBMIT_FIRST_SENT_FIELD: time.time(),
    }
    response, reason = _ask_for_job(request, timeout=_CONNECT_TIMEOUT_SECONDS, bound=_LOST_SUBMIT_SECONDS)
    if reason == ERROR_SUBMIT_NOT_CONFIRMED:
        return _submit_not_confirmed(plan_id, notation, REASON_REPLY_LOST)
    if response is not None and response.get('reason') == REFUSE_SUBMIT_TOO_OLD:
        return _submit_not_confirmed(plan_id, notation, REFUSE_SUBMIT_TOO_OLD)
    if response is None:
        _audit_log(
            plan_id,
            'WARNING',
            f'build-server submit degraded: reason={reason} notation={notation} mechanism=in_process_fallback',
        )
        return _degraded(reason or REASON_UNREACHABLE)

    status = str(response.get('status', ''))
    if status == STATUS_REFUSED:
        refused_reason = str(response.get('reason', ''))
        _audit_log(
            plan_id,
            'WARNING',
            f'build-server submit refused: reason={_sanitize_for_log(refused_reason)} notation={notation}',
        )
        return {
            'status': 'refused',
            'reason': refused_reason,
            'message': f'submit refused by verifier: {refused_reason}',
        }
    if status != STATUS_QUEUED:
        _audit_log(
            plan_id,
            'WARNING',
            f'build-server submit degraded: reason={REASON_UNREACHABLE} notation={notation} '
            f'mechanism=in_process_fallback',
        )
        return _degraded(REASON_UNREACHABLE)

    job_id = str(response.get('job_id', ''))
    attached = bool(response.get('attached', False))
    try:
        _record_job(job_id, plan_id, spec.fingerprint, notation, project_path, exec_path)
    except OSError:
        # Ledger recording is best-effort — it appends an entry and computes the
        # worktree sha, either of which can raise OSError. The job IS queued on
        # the daemon, so a ledger failure must degrade re-attach (a later
        # `wait` with no --job-id cannot find the row) rather than crash the
        # client and lose the job_id we are about to return.
        pass
    queued_message = (
        f'build-server submit queued: job_id={_sanitize_for_log(job_id)} job_status={STATUS_QUEUED} '
        f'attached={attached} notation={notation} mechanism=daemon_longpoll'
    )
    _audit_log(plan_id, 'INFO', queued_message)
    return {
        'status': 'success',
        'job_status': STATUS_QUEUED,
        'job_id': job_id,
        'attached': attached,
        # The tree this submission builds, stated rather than implied: a green
        # result for this job is a fact about THIS tree, and a caller comparing
        # it with the tree it meant needs the comparison in the reply.
        'exec_path': exec_path,
        'project_path': project_path,
        'plan_id': plan_id,
        # The job running in the same directory, empty when there is none. A
        # caller that is about to wait learns here what it is behind, rather than
        # one `queued` wait later.
        'queued_behind': response.get('queued_behind', ''),
        **job_view(response),
    }


def run_wait(args: Namespace) -> dict[str, Any]:
    """Do one bounded long-poll, re-attaching via the ledger when no id is given."""
    # Same resolution as `run_submit`, and load-bearing for re-attach: the
    # lookup below matches the ledger row VERBATIM, so an unresolved '' here
    # would never find the NO_PLAN row a plan-less submit wrote.
    requested_plan_id = args.plan_id or NO_PLAN_SENTINEL
    job_id = args.job_id or _latest_job_id_for_plan(requested_plan_id)
    if not job_id:
        return make_error(
            'no --job-id given and no kind=job ledger row to re-attach to'
            + (f' for plan {args.plan_id}' if names_real_plan(args.plan_id) else ''),
            code=ErrorCode.NOT_FOUND,
        )

    # The job RECORD is read before the first audit call, so the wait's own log
    # lines are routed by the submitted plan rather than by the caller's flags: a
    # wait given only `--job-id` would otherwise write a plan-scoped job's outcome
    # into the GLOBAL log under `plan=NO_PLAN`. The caller's value stays the
    # fallback for a job whose record is missing or unreadable.
    job_row = _job_row(job_id)
    record_plan_id = (job_row or {}).get('plan_id')
    plan_id = record_plan_id if isinstance(record_plan_id, str) and record_plan_id.strip() else requested_plan_id

    bound = args.bound if args.bound is not None else _DEFAULT_WAIT_BOUND
    response, reason = _ask_for_job({'op': 'wait', 'job_id': job_id}, timeout=_WAIT_TIMEOUT_MARGIN_SECONDS, bound=bound)
    if response is not None and (response.get('status'), response.get('reason')) == (
        STATUS_KILLED,
        REASON_HANDOVER_VOID,
    ):
        # No server took the job over in time, so nobody built it: this session does.
        response, reason = None, REASON_HANDOVER_VOID
    if response is None:
        _audit_log(plan_id, 'WARNING', f'build-server wait degraded: reason={reason} mechanism=in_process_fallback')
        return _degraded(reason or REASON_UNREACHABLE)

    result = _render_job_status(response)
    # Name the tree from the submission record, never from the daemon payload:
    # the daemon reports the job's OUTCOME and carries no paths. A job whose
    # record cannot be read reports no path fields rather than a guessed one, so
    # the caller sees the absence.
    result.update(_job_tree_fields(job_row))
    # job_id may be a client-supplied `--job-id`, and job_status/elapsed/eta come
    # back from the daemon response; sanitize every one before interpolating it
    # into the line-oriented work log (CWE-117), exactly as notation is sanitized.
    _audit_log(
        plan_id,
        'INFO',
        f'build-server wait result: job_id={_sanitize_for_log(job_id)} '
        f'job_status={_sanitize_for_log(str(result.get("job_status", "")))} '
        f'elapsed={_sanitize_for_log(str(result.get("elapsed", "")))} '
        f'eta={_sanitize_for_log(str(result.get("eta", "")))} mechanism=daemon_longpoll',
    )
    return result


_QUEUE_REMEDIES = {
    REASON_VERSION_MISMATCH: 'upgrade',
    REASON_IMPOSTOR_SOCKET: 'status',
    REASON_HANDSHAKE_FAILED: 'status',
    REASON_UNREACHABLE: 'status',
}
"""The control verb :func:`run_queue` names per reason; ``start`` for any other one.

Something answers on the socket, or owns it, in the last three cases, so a start does not
help before ``status`` has told what it is."""


def run_queue(_args: Namespace) -> dict[str, Any]:
    """List every build of the machine in expected start order.

    A daemon that has answered the handshake and not this request is up and busy, so the
    remedy is to ask again. The rows name the commands of other sessions, so this verb
    writes no log entry.
    """
    _, reason = _handshake(_socket_path())
    if reason is not None:
        remedy = _QUEUE_REMEDIES.get(str(reason), 'start')
        return {'status': 'success', 'daemon': 'down', 'reason': reason, **queue_view(None, remedy)}
    try:
        reply = _call_daemon({'op': 'queue'}, timeout=_CONNECT_TIMEOUT_SECONDS)
    except (OSError, FrameError):
        return {'status': 'success', 'daemon': 'up', 'reason': REASON_UNREACHABLE, **queue_view(None, '')}
    return {'status': 'success', 'daemon': 'up', **queue_view(reply)}


_CANCEL_REFUSALS = {
    REFUSE_OTHER_TREE: 'the build belongs to another working tree',
    REFUSE_SEVERAL_SUBMITS: 'more than one submit waits for the build',
    REFUSE_IN_PROCESS_BUILD: 'the build runs in its own session and not in the build server; end it there',
    REFUSE_HANDOVER: 'the server that had the build is being replaced; ask again when the new one serves',
}
"""What :func:`run_cancel` says per reason the daemon refuses a cancel with."""


def run_cancel(args: Namespace) -> dict[str, Any]:
    """End one build of the build server: a queued one leaves the queue, a running one is ended.

    Without ``--force`` the daemon ends only a build of this working tree that a single
    submit waits for. Every session that waits for the build reads ``killed`` with the
    reason ``cancelled``. A build that has ended is left as it is. ``cancelled: true`` for a
    running build says that its end was requested; ``wait`` tells when it has ended. A cancel
    whose answer is lost is reported as not confirmed, because the daemon may have done it.
    """
    job_id = args.job_id
    project_path = canonicalize_root(args.project_path or os.getcwd())
    response, reason = _ask_through_handover(
        {'op': 'cancel', 'job_id': job_id, 'project_path': project_path, 'force': bool(args.force)},
        timeout=_CONNECT_TIMEOUT_SECONDS,
        lost_reply=REASON_REPLY_LOST,
    )
    if response is None and reason == REASON_REPLY_LOST:
        return {
            'status': 'error',
            'error': 'cancel_not_confirmed',
            'reason': reason,
            'job_id': job_id,
            'message': 'the build server got the request and its answer was lost, so whether the build was '
            'cancelled is unknown. Read `wait --job-id` or `queue`, or run `cancel` again.',
        }
    if response is None:
        return {
            'status': 'error',
            'error': 'build_server_down',
            'reason': reason,
            'job_id': job_id,
            'message': f'no build server answered ({reason}), so nothing was cancelled',
        }
    status = str(response.get('status', ''))
    if response.get('error') == 'unknown_op':
        return {
            'status': 'error',
            'error': 'cancel_not_supported',
            'job_id': job_id,
            'message': 'the running build server does not know `cancel`; nothing was cancelled. '
            'Upgrade it with `manage_build_server upgrade`.',
        }
    if status == STATUS_NOT_FOUND:
        return {
            'status': 'error',
            'error': 'job_not_found',
            'job_id': job_id,
            'message': f'the build server knows no build {job_id}; nothing was cancelled',
        }
    if status == STATUS_REFUSED:
        refused = str(response.get('reason', ''))
        way_on = ' Pass --force to cancel it anyway.' if refused in CANCEL_FORCIBLE else ''
        return {
            'status': 'refused',
            'reason': refused,
            'job_id': job_id,
            **({'submits': response['submits']} if 'submits' in response else {}),
            'message': f'not cancelled: {_CANCEL_REFUSALS.get(refused, refused)}.{way_on}',
        }
    if status != 'ok':
        return {
            'status': 'error',
            'error': 'unexpected_answer',
            'job_id': job_id,
            'message': 'the build server gave no answer this client can read; whether the build was cancelled is unknown',
        }
    cancelled = response.get('cancelled') is True
    job_status = str(response.get('job_status', ''))
    _audit_log(
        str((_job_row(job_id) or {}).get('plan_id') or NO_PLAN_SENTINEL),
        'INFO',
        f'build-server cancel: job_id={_sanitize_for_log(job_id)} cancelled={cancelled} '
        f'job_status={_sanitize_for_log(job_status)} forced={bool(args.force)}',
    )
    if cancelled and job_status == STATUS_QUEUED:
        message = f'cancelled: the queued build has ended as killed with the reason {REASON_CANCELLED}'
    elif cancelled:
        message = (
            f'the end of the running build was requested: it ends as killed with the reason {REASON_CANCELLED}, '
            'and `wait` tells when it has ended'
        )
    elif response.get('ending') is True:
        message = 'the build is already being cancelled; nothing was changed'
    else:
        why = str(response.get('job_reason') or '')
        message = f'the build has already ended ({job_status}{f": {why}" if why else ""}); nothing was changed'
    return {'status': 'success', 'job_id': job_id, 'cancelled': cancelled, 'job_status': job_status, 'message': message}


def run_ping(_args: Namespace) -> dict[str, Any]:
    """Report the daemon identity (version + pid), or ``down`` + a named reason."""
    response, reason = _handshake(_socket_path())
    if response is not None:
        return {
            'status': 'success',
            'daemon': 'up',
            'version': str(response.get('version', '')),
            'pid': response.get('pid'),
            'socket_path': str(_socket_path()),
        }
    return {
        'status': 'success',
        'daemon': 'down',
        'reason': reason,
        'socket_path': str(_socket_path()),
    }


def run_preflight(args: Namespace) -> dict[str, Any]:
    """F2 — ONE deterministic call: ``disabled`` | ``ready`` | ``down`` + reason.

    ``disabled`` when the project is not registered (NO daemon round-trip —
    an unregistered project must never touch the socket); otherwise a verified
    handshake decides ``ready`` (daemon answered) or ``down`` (+ named reason).
    While an announced change of servers runs, it waits for the new one as ``submit``
    does, so a build asked for in those seconds is not sent past the server.
    """
    project_root = _resolve_project_root(args.project_path)
    registry = read_registry()
    if find_project_for_root(registry, project_root) is None:
        return {
            'status': 'success',
            'preflight': 'disabled',
            'registered': False,
            'project_root': project_root,
            'message': 'project not registered — build server disabled (no daemon probe)',
        }

    response, reason = _ask_through_handover(None, timeout=_CONNECT_TIMEOUT_SECONDS)
    if response is not None:
        return {
            'status': 'success',
            'preflight': 'ready',
            'registered': True,
            'project_root': project_root,
            'version': str(response.get('version', '')),
        }
    return {
        'status': 'success',
        'preflight': 'down',
        'registered': True,
        'project_root': project_root,
        'reason': reason,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    """Build the client argparse surface (submit / wait / queue / cancel / ping / preflight)."""
    parser = argparse.ArgumentParser(
        prog='build_server',
        description='marshalld build-server client (submit / wait / queue / cancel / ping / preflight).',
        allow_abbrev=False,
    )
    sub = parser.add_subparsers(dest='command', required=True)

    submit = sub.add_parser('submit', help='Verify the daemon and submit a build job.', allow_abbrev=False)
    submit.add_argument(
        '--command',
        required=True,
        help='The executor-form argv as a JSON array of strings.',
    )
    submit.add_argument('--exec-path', help='Submitted tree root (default: --project-path).')
    submit.add_argument('--project-path', help='Build working directory (default: cwd).')
    submit.add_argument('--plan-id', help='Submitting plan id (empty for a plan-less build).')
    # ``default=None`` is the same load-bearing sentinel the build wrapper's own
    # ``--timeout`` carries: it is the only way the spec can distinguish "the
    # caller named a bound" from "the caller named none, use the daemon default".
    submit.add_argument(
        '--timeout',
        type=positive_timeout_seconds,
        default=None,
        help='Wall-clock bound in seconds for this job, which can only RAISE the '
        "daemon's supervisory bound — never lower it. When omitted, the daemon "
        'default applies.',
    )
    submit.set_defaults(func=run_submit)

    wait = sub.add_parser('wait', help='One bounded long-poll for a job result.', allow_abbrev=False)
    wait.add_argument('--job-id', help='Job id to wait on (default: re-attach via ledger).')
    wait.add_argument('--plan-id', help='Plan id used to re-attach when --job-id is omitted.')
    wait.add_argument(
        '--bound',
        type=int,
        help=f'Long-poll bound in seconds (default: {_DEFAULT_WAIT_BOUND}).',
    )
    wait.set_defaults(func=run_wait)

    queue = sub.add_parser(
        'queue',
        help='List every build of the machine with its expected start and end.',
        allow_abbrev=False,
    )
    queue.set_defaults(func=run_queue)

    cancel = sub.add_parser(
        'cancel',
        help='End one build of the build server; its waiting sessions read killed with the reason cancelled.',
        allow_abbrev=False,
    )
    cancel.add_argument('--job-id', required=True, help='The job to cancel, as `queue` lists it.')
    cancel.add_argument('--project-path', help='The working tree that asks (default: cwd).')
    cancel.add_argument(
        '--force',
        action='store_true',
        help='Cancel also a build of another working tree, and one that more than one submit waits for.',
    )
    cancel.set_defaults(func=run_cancel)

    ping = sub.add_parser('ping', help='Report the daemon identity, or down + reason.', allow_abbrev=False)
    ping.set_defaults(func=run_ping)

    preflight = sub.add_parser(
        'preflight',
        help='One call: disabled | ready | down + reason.',
        allow_abbrev=False,
    )
    preflight.add_argument('--project-path', help='Project root (default: caller main checkout).')
    preflight.set_defaults(func=run_preflight)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point — dispatch a client verb and print its TOON result."""
    args = _build_arg_parser().parse_args(argv)
    return print_toon(args.func(args))


if __name__ == '__main__':
    safe_main(main)()
