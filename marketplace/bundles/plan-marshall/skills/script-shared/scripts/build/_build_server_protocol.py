#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Wire protocol and job/result schema for the marshalld build server.

This module is the ONE contract shared by the ``marshalld`` daemon and the
``build-server-client`` skill: the daemon and the client never re-declare the
frame format or the result shape, they both import from here. It is a pure
deterministic helper library that extends the ``script-shared`` build library
exactly as :mod:`_build_result` / :mod:`_build_queue_slot` do — no
LLM-in-the-loop behaviour, no I/O beyond the socket read/write helpers.

Three concerns live here:

* **Frame codec** — a length-prefixed JSON framing (a 4-byte big-endian
  unsigned length prefix followed by a UTF-8 JSON object). Length-prefixing
  avoids the delimiter-in-payload ambiguity a newline-delimited framing hits on
  multi-line error messages, so nested/multi-line payloads round-trip
  losslessly. Both an :mod:`asyncio` ``StreamReader``/``StreamWriter`` pair (the
  daemon's server side) and a blocking :class:`socket.socket` (the client's
  synchronous calls, each over a short-lived connection) are
  supported by parallel read/write helpers over the SAME on-wire bytes.
* **Job spec** — :class:`JobSpec`, the submit struct (command, exec_path,
  project_path, plan_id, fingerprint). :func:`compute_fingerprint` derives the
  idempotent-submit fingerprint (plan_id + command + tree) the scheduler uses to
  attach an identical concurrent submit to one in-flight job.
* **Status schema** — helpers that map to and from the shared
  :mod:`_build_result` result shape (``errors[N]{file,line,message,category}``,
  ``log_file``, ``duration_seconds``) so a terminal result crosses the wire in
  the daemon's status vocabulary (``success|failure|timeout|killed``) without
  either side re-implementing the result contract. The wire vocabulary is
  four-valued while ``_build_result``'s is six-valued, so the forward
  translation is total but not injective — see
  :data:`_RESULT_STATUS_TO_WIRE`.

Usage:
    from _build_server_protocol import (
        JobSpec, compute_fingerprint, make_job_spec,
        encode_frame, read_frame, write_frame, recv_frame, send_frame,
        status_from_result, normalize_errors,
        LogVerdict, read_log_verdict,
        FrameError, FrameTooLargeError, FrameTruncatedError, FrameDecodeError,
        PROTOCOL_VERSION, MARSHALLD_JOB_ENV,
        STATUS_RUNNING, STATUS_SUCCESS, STATUS_FAILURE, STATUS_TIMEOUT,
        STATUS_KILLED, STATUS_NOT_FOUND, STATUS_REFUSED, STATUS_QUEUED,
        TERMINAL_STATUSES,
    )
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shlex
import socket
import struct
from collections.abc import Iterable
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Any

import _build_result
from toon_parser import ToonParseError, parse_toon, parse_toon_table

# =============================================================================
# Framing constants
# =============================================================================

PROTOCOL_VERSION = '1'
"""The wire/identity version shared by the daemon and the client.

The daemon reports this string in its ``ping`` response (``marshalld.VERSION``);
the client's S3 identity handshake compares the reported version against this
constant and treats a mismatch as an untrusted peer (fallback), never trusting a
response from a daemon speaking a different protocol version.
"""

MARSHALLD_JOB_ENV = 'MARSHALLD_JOB'
"""Re-entrancy marker set on a marshalld build child's environment.

The build-execute routing seam (D5, ``_build_execute_factory``) routes a build
to marshalld by RE-SUBMITTING the same executor-form command; the daemon's
supervisor then spawns ``python3 {tree}/.plan/execute-script.py {notation} …`` —
which runs the build wrapper's ``cmd_run`` AGAIN inside the daemon child. Without
a guard that second ``cmd_run`` would preflight-``ready`` and route back to the
daemon, recursing without bound. The supervisor stamps this variable on the
child's clean baseline env (:mod:`_marshalld_supervisor`), and the routing seam
skips routing whenever it is present — so a build already running inside a
marshalld job always runs in-process. The value is the job id: the child states it on
its directory record, which is how one build with two records is counted once and how
the run-alone rule tells the admitted job's own child from another build.
"""

LENGTH_PREFIX_BYTES = 4
"""Width of the frame length prefix in bytes (4-byte big-endian unsigned)."""

_LENGTH_STRUCT = struct.Struct('>I')
"""Big-endian unsigned 32-bit packer for the length prefix (max 4 GiB)."""

MAX_FRAME_BYTES = 16 * 1024 * 1024
"""Hard cap on a single frame's JSON body (16 MiB).

A declared length above this is rejected BEFORE the body is read, so a
malformed or hostile length prefix cannot force an unbounded allocation or an
unbounded read. Build results — even with large captured error lists — stay
comfortably under this bound; the daemon truncates oversized captures upstream.
"""


# =============================================================================
# Status vocabulary (wire schema)
# =============================================================================
# The daemon's terminal classification is success|failure|timeout|killed — note
# ``failure`` (not ``error``): the ``killed`` state is its own terminal status
# rendered "externally killed — not flaky, do not blind-retry", never folded
# into ``failure``. Non-terminal and control statuses complete the vocabulary.

REASON_CANCELLED = 'cancelled'
"""``reason`` of the ``killed`` result of a job that a ``cancel`` request ended."""

REASON_NOT_TAKEN_OVER = 'not_taken_over'
"""``reason`` of the ``killed`` result of a handed-over job that the new server does not take."""

REFUSAL_FIELD = 'refusal'
"""Key beside :data:`REASON_NOT_TAKEN_OVER`: what the check of the job against the registration said."""

UNANSWERED_FIELD = 'unanswered'
"""Key of a ``wait`` result: why the server that has the job did not answer this session.

The client writes it, no server sends it. ``job_status`` is then ``queued`` because nothing
better is known; the job may have ended."""

ERROR_SUBMIT_NOT_CONFIRMED = 'submit_not_confirmed'
"""``error`` of a submit that a server may have accepted without the client getting to know it.

The build may run or have run there, so whoever submitted it must not build it itself."""

REFUSE_OTHER_TREE = 'other_working_tree'
"""``reason`` of a refused ``cancel`` of a job that another working tree submitted."""

REFUSE_SEVERAL_SUBMITS = 'several_submits'
"""``reason`` of a refused ``cancel`` of a job that more than one submit waits for."""

REFUSE_IN_PROCESS_BUILD = 'in_process_build'
"""``reason`` of a refused ``cancel`` of a build that runs in its own session, not in the daemon."""

CANCEL_FORCIBLE = frozenset({REFUSE_OTHER_TREE, REFUSE_SEVERAL_SUBMITS})
"""The refusals that ``force`` overrides: the daemon applies them, and the client offers the flag for them."""

STATUS_QUEUED = 'queued'
"""Job accepted, waiting for a scheduler slot (not yet running)."""

STATUS_RUNNING = 'running'
"""Job's child process is executing; a bound-expiry wait returns this."""

STATUS_SUCCESS = 'success'
"""Terminal: child exited 0."""

STATUS_FAILURE = 'failure'
"""Terminal: child exited non-zero (maps from _build_result ``error``)."""

STATUS_TIMEOUT = 'timeout'
"""Terminal: child exceeded its timeout and was terminated."""

STATUS_KILLED = 'killed'
"""Terminal: child died externally (harness reap / daemon restart).

Its own state — "externally killed — not flaky, do not blind-retry" — never
folded into ``failure``.
"""

STATUS_NOT_FOUND = 'not_found'
"""No job for the requested id (unknown, or its result expired the journal)."""

STATUS_REFUSED = 'refused'
"""Submit rejected by the verifier (S1/S2); carries a ``reason``."""

TERMINAL_STATUSES = frozenset({STATUS_SUCCESS, STATUS_FAILURE, STATUS_TIMEOUT, STATUS_KILLED})
"""The four terminal job statuses — a wait resolves once one of these is seen."""

LIVE_STATUSES = frozenset({STATUS_RUNNING, STATUS_QUEUED})
"""The non-terminal statuses a ``wait`` can return with a live payload.

``running`` means the child is executing; ``queued`` means the job is accepted
and admitted-but-not-started. Neither is a verdict, so the routed client keeps
waiting inside its bound on either — treating ``queued`` as an unrecognised
TERMINAL value is what turned a job that had not begun into ``indeterminate``.
"""

_RESULT_STATUSES: frozenset[str] = frozenset(
    value for name, value in vars(_build_result).items() if name.startswith('STATUS_') and isinstance(value, str)
)
"""Every ``_build_result`` status value, DERIVED from that module's namespace.

Derived rather than restated so the totality guard in
:func:`wire_status_from_result` cannot be checking a stale copy of the
vocabulary. A hand-maintained list here would go quietly out of date the moment a
sixth ``STATUS_*`` is added to :mod:`_build_result` — which is precisely the
event the guard exists to catch, so the guard would fail exactly when it was
needed. ``_build_result`` imports no ``STATUS_``-prefixed name from anywhere
else, so this scan sees its own constants and nothing borrowed.
"""

# Map the shared _build_result status vocabulary
# (success|error|timeout|killed|indeterminate|running) to the wire vocabulary
# (success|failure|timeout|killed).
#
# The table is TOTAL over :data:`_RESULT_STATUSES` — every result status has a
# row, and :func:`wire_status_from_result` raises rather than passing through if
# one ever does not. The totality is load-bearing: a status without a row falls
# through the pass-through fallback, so the daemon publishes that literal string —
# a value absent from :data:`TERMINAL_STATUSES` — and a waiting client re-polls
# forever.
#
# ``killed`` is listed EXPLICITLY rather than left to that fallback. The two
# spellings coincide, so the fallback produced the right answer — but only by
# accident of naming, and a table that silently omits a status it must translate
# is one rename away from mapping a kill onto nothing.
#
# ``indeterminate`` maps onto ``failure``, and that is a deliberate
# TERMINALITY-OVER-FIDELITY trade rather than the folding :mod:`_build_result`
# forbids. The wire vocabulary is four-valued and adding a fifth wire status is
# explicitly not taken here, so the only alternative to a terminal row is the
# non-terminal string that hung the client. A waiting client must be able to
# stop; what it loses is the distinction between "ran and failed" and "could not
# be established", which the log the result points at still carries. The
# direction is one-way: see :data:`_WIRE_STATUS_TO_RESULT`.
#
# ``running`` maps onto ``failure`` under the same trade. A ``running`` result is
# a daemon-routed hand-back, not a verdict — the build is still working and the
# result carries the daemon ``job_id`` for re-attach — so it must never reach
# the wire as the non-terminal ``running`` string, which a waiting client would
# re-poll forever. The log the result points at still carries the hand-back.
_RESULT_STATUS_TO_WIRE = {
    _build_result.STATUS_SUCCESS: STATUS_SUCCESS,
    _build_result.STATUS_ERROR: STATUS_FAILURE,
    _build_result.STATUS_TIMEOUT: STATUS_TIMEOUT,
    _build_result.STATUS_KILLED: STATUS_KILLED,
    _build_result.STATUS_INDETERMINATE: STATUS_FAILURE,
    _build_result.STATUS_RUNNING: STATUS_FAILURE,
}

# The inverse is an EXPLICIT table, NOT an inversion of the one above. Three result
# statuses now map onto ``failure``, so a dict comprehension over
# ``_RESULT_STATUS_TO_WIRE.items()`` would silently rebind ``failure`` to
# whichever row came last — making ``result_status_from_wire('failure')`` return
# ``indeterminate`` instead of ``error``, a break with no error and no test
# touching the forward direction. Stating the four wire rows here makes the
# forward table's non-injectivity harmless.
_WIRE_STATUS_TO_RESULT = {
    STATUS_SUCCESS: _build_result.STATUS_SUCCESS,
    STATUS_FAILURE: _build_result.STATUS_ERROR,
    STATUS_TIMEOUT: _build_result.STATUS_TIMEOUT,
    STATUS_KILLED: _build_result.STATUS_KILLED,
}

ERROR_FIELDS = ('file', 'line', 'message', 'category')
"""Canonical field order for a single ``errors[]`` entry on the wire."""

TIMEOUT_SOURCE_DAEMON_DEFAULT = 'daemon_default'
"""``timeout_source`` of a bound the daemon applied from its OWN default.

One of the five ``timeout_source`` values a build result can carry. The other
four (``explicit`` / ``learned`` / ``default`` / ``floor``) are produced by
``run_config.timeout_resolve`` for the in-process wrapper; this one exists only
on the daemon's supervisory bound, which never consults that resolver.
"""

TIMEOUT_SOURCE_EXPLICIT = 'explicit'
"""``timeout_source`` of a daemon bound a submit's explicit ``timeout`` raised.

Spelled identically to ``run_config.TIMEOUT_SOURCE_EXPLICIT`` on purpose: both
name a bound the caller stated. It is restated here rather than imported because
this module is the daemon/client wire contract and takes no dependency on the
run-configuration store.
"""

APPLIED_BOUND_WIRE_FIELDS = ('timeout_used_seconds', 'timeout_source')
"""The applied-bound fields a terminal wire payload carries when known.

``timeout_used_seconds`` is the bound the job was measured against — never the
elapsed time — and ``timeout_source`` names where it came from. Both are omitted
when the producer does not know the bound, so a client talking to a daemon that
predates them sees neither rather than a substituted value. ``command_key`` is
deliberately NOT a wire field: the daemon has no notion of it, and the routing
client supplies its own.
"""


# =============================================================================
# Frame errors
# =============================================================================


class FrameError(Exception):
    """Base class for every framing / decoding failure raised by this module."""


class FrameTooLargeError(FrameError):
    """A frame's declared or encoded body exceeds :data:`MAX_FRAME_BYTES`.

    Raised on encode when the JSON body is too large to send, and on decode
    when the declared length prefix exceeds the cap — in the decode case BEFORE
    the oversized body is read, so no unbounded allocation occurs.
    """

    def __init__(self, declared_bytes: int, limit_bytes: int) -> None:
        self.declared_bytes = declared_bytes
        self.limit_bytes = limit_bytes
        super().__init__(f'frame body of {declared_bytes} bytes exceeds the {limit_bytes}-byte limit')


class FrameTruncatedError(FrameError):
    """The connection ended before a full frame (prefix or body) was read.

    Signals a truncated frame — the peer closed the socket mid-frame or a
    partial write was flushed. The caller treats the connection as unusable.
    """


class FrameDecodeError(FrameError):
    """A fully-read frame body was not a UTF-8 JSON object.

    Raised when the body is not valid UTF-8, not valid JSON, or valid JSON that
    is not a top-level object (the frame payload contract is a JSON object).
    """


# =============================================================================
# Frame codec — shared byte layout
# =============================================================================


def encode_frame(payload: dict[str, Any]) -> bytes:
    """Encode a payload dict into a length-prefixed JSON frame.

    Args:
        payload: The JSON-serialisable object to frame.

    Returns:
        The 4-byte big-endian length prefix followed by the UTF-8 JSON body.

    Raises:
        FrameTooLargeError: when the encoded body exceeds
            :data:`MAX_FRAME_BYTES`.
        TypeError: when ``payload`` is not JSON-serialisable.
    """
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    if len(body) > MAX_FRAME_BYTES:
        raise FrameTooLargeError(len(body), MAX_FRAME_BYTES)
    return _LENGTH_STRUCT.pack(len(body)) + body


def decode_payload(body: bytes) -> dict[str, Any]:
    """Decode a frame body (the bytes AFTER the length prefix) into a dict.

    Args:
        body: The raw UTF-8 JSON body bytes.

    Returns:
        The decoded payload object.

    Raises:
        FrameDecodeError: when the body is not UTF-8, not JSON, or not a
            top-level JSON object.
    """
    try:
        obj = json.loads(body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FrameDecodeError(f'frame body is not UTF-8 JSON: {exc}') from exc
    if not isinstance(obj, dict):
        raise FrameDecodeError(f'frame payload must be a JSON object, got {type(obj).__name__}')
    return obj


def _decode_length(header: bytes) -> int:
    """Unpack and bounds-check a 4-byte length prefix.

    Raises:
        FrameTooLargeError: when the declared length exceeds the cap.
    """
    length = int(_LENGTH_STRUCT.unpack(header)[0])
    if length > MAX_FRAME_BYTES:
        raise FrameTooLargeError(length, MAX_FRAME_BYTES)
    return length


# =============================================================================
# Frame codec — asyncio StreamReader / StreamWriter (daemon server side)
# =============================================================================


async def read_frame(reader: asyncio.StreamReader) -> dict[str, Any]:
    """Read one length-prefixed JSON frame from an asyncio stream.

    Args:
        reader: The stream to read the next frame from.

    Returns:
        The decoded payload object.

    Raises:
        FrameTruncatedError: when EOF is reached before a full prefix or body.
        FrameTooLargeError: when the declared length exceeds the cap.
        FrameDecodeError: when the body is not a UTF-8 JSON object.
    """
    try:
        header = await reader.readexactly(LENGTH_PREFIX_BYTES)
    except asyncio.IncompleteReadError as exc:
        raise FrameTruncatedError(
            f'stream closed before length prefix (read {len(exc.partial)} of {LENGTH_PREFIX_BYTES} bytes)'
        ) from exc
    length = _decode_length(header)
    try:
        body = await reader.readexactly(length)
    except asyncio.IncompleteReadError as exc:
        raise FrameTruncatedError(
            f'stream closed before frame body (read {len(exc.partial)} of {length} bytes)'
        ) from exc
    return decode_payload(body)


async def write_frame(writer: asyncio.StreamWriter, payload: dict[str, Any]) -> None:
    """Encode and write one frame to an asyncio stream, then drain.

    Args:
        writer: The stream to write the frame to.
        payload: The JSON-serialisable object to frame.

    Raises:
        FrameTooLargeError: when the encoded body exceeds the cap.
    """
    writer.write(encode_frame(payload))
    await writer.drain()


# =============================================================================
# Frame codec — blocking socket (client synchronous calls)
# =============================================================================


def _recv_exactly(sock: socket.socket, count: int) -> bytes:
    """Read exactly ``count`` bytes from a blocking socket.

    Args:
        sock: The connected blocking socket.
        count: The exact number of bytes to read.

    Returns:
        Exactly ``count`` bytes.

    Raises:
        FrameTruncatedError: when the peer closes before ``count`` bytes arrive.
    """
    chunks: list[bytes] = []
    remaining = count
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise FrameTruncatedError(
                f'socket closed before frame complete (read {count - remaining} of {count} bytes)'
            )
        chunks.append(chunk)
        remaining -= len(chunk)
    return b''.join(chunks)


def recv_frame(sock: socket.socket) -> dict[str, Any]:
    """Read one length-prefixed JSON frame from a blocking socket.

    Args:
        sock: The connected blocking socket.

    Returns:
        The decoded payload object.

    Raises:
        FrameTruncatedError: when the peer closes before a full frame.
        FrameTooLargeError: when the declared length exceeds the cap.
        FrameDecodeError: when the body is not a UTF-8 JSON object.
    """
    header = _recv_exactly(sock, LENGTH_PREFIX_BYTES)
    length = _decode_length(header)
    body = _recv_exactly(sock, length)
    return decode_payload(body)


def send_frame(sock: socket.socket, payload: dict[str, Any]) -> None:
    """Encode and send one frame over a blocking socket.

    Args:
        sock: The connected blocking socket.
        payload: The JSON-serialisable object to frame.

    Raises:
        FrameTooLargeError: when the encoded body exceeds the cap.
    """
    sock.sendall(encode_frame(payload))


# =============================================================================
# Job spec
# =============================================================================

_JOB_SPEC_REQUIRED = ('command', 'exec_path', 'project_path', 'plan_id')
"""Fields a wire job spec MUST carry. ``timeout`` is deliberately NOT here — it
is optional, so a client that never sets it (and an older client that does not
know the field) still submits a valid spec."""


_ABSENT = object()
"""Sentinel distinguishing "the wire payload has no ``timeout`` key" from a key
that is present and carries ``null``. ``dict.get``'s default cannot be ``None``
here without collapsing the two, which is exactly the case
:func:`_coerce_wire_timeout` must tell apart."""


def positive_timeout_seconds(raw: str) -> int:
    """argparse ``type`` for a ``--timeout`` value: a strictly positive integer.

    Shared deliberately by BOTH ``--timeout`` parsers — the build wrapper's
    ``run`` and the build-server client's ``submit`` — so the two cannot drift
    into accepting different value sets. A bare ``type=int`` admits ``0`` and
    negatives at both, and neither is meaningful under either reading of the
    bound. The two paths fail differently and both badly: on the wire the daemon
    refuses a non-positive value as ``invalid_job`` (see
    :func:`_coerce_wire_timeout`), while on the in-process path the value is
    clamped to the engine's minimum and can silently REPLACE a larger learned
    timeout. Rejecting at the parser turns both into one argparse error the
    caller reads before anything runs.

    This validates the value's SHAPE only. It says nothing about how the bound is
    applied: a request can only RAISE the daemon's supervisory bound (see
    ``marshalld._resolve_job_timeout``), and that is deliberate.

    Args:
        raw: The raw command-line token.

    Returns:
        The parsed positive integer.

    Raises:
        argparse.ArgumentTypeError: when the token is not an integer, or is not
            strictly positive.
    """
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError(f'--timeout must be an integer number of seconds, got {raw!r}') from None
    if value <= 0:
        raise argparse.ArgumentTypeError(f'--timeout must be a positive number of seconds, got {value}')
    return value


def _coerce_wire_timeout(raw: Any) -> int | None:
    """Coerce the optional wire ``timeout`` to a positive int, or ``None``.

    ABSENCE is signalled by the :data:`_ABSENT` sentinel — never by ``None``.
    That distinction is the whole point of the sentinel: a frame carrying
    ``"timeout": null`` decodes to the same ``None`` an omitted key yields, so a
    function that read absence off the VALUE would apply the daemon default to a
    spec that explicitly named a null bound. That is the silent degrade this
    field exists to prevent, arriving by a different route — so a PRESENT
    ``null`` is refused as malformed rather than quietly treated as unset.

    A present value is validated rather than best-effort coerced: the daemon
    feeds it straight into the supervisor's wall-clock bound, so a string, a
    float, a bool, ``null``, or a non-positive number is a malformed spec and the
    submit is refused with ``invalid_job``.

    ``to_dict`` omits the key entirely when the bound is unset, so our own client
    never emits a present ``null``; this guards a hand-crafted or third-party
    frame.

    Args:
        raw: The decoded ``timeout`` value, or :data:`_ABSENT` when the key is
            not in the payload at all.

    Returns:
        The positive integer bound in seconds, or ``None`` when absent.

    Raises:
        ValueError: when the key is present but not a positive integer.
    """
    if raw is _ABSENT:
        return None
    # bool is an int subclass — `True` would otherwise coerce to a 1-second bound.
    if raw is None or isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
        raise ValueError(f'job spec timeout must be a positive integer, got {raw!r}')
    return raw


@dataclass
class JobSpec:
    """A build-job submission struct shared by the client and the daemon.

    Attributes:
        command: The exact executor-form argv tokens to run (e.g.
            ``['python3', '{tree}/.plan/execute-script.py', '{notation}', ...]``).
            Carried as a list so the verifier can check it positionally.
        exec_path: The submitted tree root the executor lives under —
            ``{exec_path}/.plan/execute-script.py`` is ``command[1]``.
        project_path: The project working directory the build runs in.
        plan_id: The submitting plan id — the ``NO_PLAN`` sentinel for a
            plan-less build (the client resolves it before constructing the
            spec, so the wire value is never the empty string).
        fingerprint: The idempotent-submit fingerprint; empty until derived via
            :func:`compute_fingerprint` (see :func:`make_job_spec`).
        timeout: The client's EXPLICIT wall-clock bound (seconds) for this job,
            or ``None`` when the submit stated none. Optional by construction —
            the daemon falls back to its own default when it is absent — because
            an explicit ``--timeout`` that cannot cross the socket is an
            override the routed leg silently drops.
    """

    command: list[str]
    exec_path: str
    project_path: str
    plan_id: str
    fingerprint: str = ''
    timeout: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-serialisable wire form of this job spec.

        ``timeout`` is emitted only when the submit carried one, so a spec that
        stated no bound has the exact wire shape it always had.
        """
        payload: dict[str, Any] = {
            'command': list(self.command),
            'exec_path': self.exec_path,
            'project_path': self.project_path,
            'plan_id': self.plan_id,
            'fingerprint': self.fingerprint,
        }
        if self.timeout is not None:
            payload['timeout'] = self.timeout
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JobSpec:
        """Build a :class:`JobSpec` from a decoded wire dict.

        Args:
            data: A decoded frame payload carrying the job-spec fields.

        Returns:
            The reconstructed job spec.

        Raises:
            ValueError: when a required field is missing, ``command`` is not a
                list of strings, or a PRESENT ``timeout`` is not a positive
                integer — ``"timeout": null`` is present, and is refused. An
                ABSENT ``timeout`` is valid and reads as ``None``.
        """
        missing = [key for key in _JOB_SPEC_REQUIRED if key not in data]
        if missing:
            raise ValueError(f'job spec is missing required field(s): {", ".join(missing)}')
        command = data['command']
        if not isinstance(command, list) or not all(isinstance(token, str) for token in command):
            raise ValueError('job spec command must be a list of strings')
        return cls(
            command=list(command),
            exec_path=str(data['exec_path']),
            project_path=str(data['project_path']),
            plan_id=str(data['plan_id']),
            fingerprint=str(data.get('fingerprint', '')),
            # `data.get('timeout')` would map a present `null` onto the same
            # `None` an omitted key yields; the sentinel keeps them distinct.
            timeout=_coerce_wire_timeout(data.get('timeout', _ABSENT)),
        )


def compute_fingerprint(
    plan_id: str,
    command: list[str],
    exec_path: str,
    project_path: str,
    timeout: int | None = None,
) -> str:
    """Derive the deterministic idempotent-submit fingerprint for a job.

    Two submits with the same plan, command (notation + args), and tree
    (exec_path + project_path) produce the SAME fingerprint, so the scheduler
    attaches an identical concurrent submit to one in-flight job rather than
    double-running it. The digest is order-stable (``sort_keys``) and
    independent of dict insertion order.

    ``timeout`` IS part of the material, because two submits that state different
    bounds are not the same job. :meth:`Scheduler.submit` attaches a matching
    fingerprint to the in-flight job and discards the attaching spec entirely, so
    a shared digest means the second caller's bound is silently dropped and it
    waits on the first caller's. That is the same observable — an explicit
    ``--timeout`` not honoured — that forwarding the bound to the daemon existed
    to remove, and the harm is ASYMMETRIC: the attaching submit inherits the
    running job's bound whether that is larger or smaller than the one it asked
    for, and the smaller case truncates a build the caller sized deliberately.

    The routing leg would digest apart regardless, since the routing client
    rebuilds ``command`` from its own argv tail and ``--timeout N`` is already a
    token inside it. The direct surface (``submit --command X --timeout N``) is
    the one that needs this: ``command`` there is the JSON array the caller
    passed, and the bound is not among its tokens.

    Including the field costs the deduplication nothing that matters. Identical
    submits — the common case, including two that both state no bound — still
    share a digest and still attach. Only submits that genuinely asked for
    different bounds now run separately, which is what asking for different
    bounds means.

    Args:
        plan_id: The submitting plan id.
        command: The exact executor-form argv tokens.
        exec_path: The submitted tree root.
        project_path: The project working directory.
        timeout: The submit's explicit wall-clock bound in seconds, or ``None``
            when it stated none. ``None`` and an explicit value digest apart, so
            a bounded submit never attaches to an unbounded one.

    Returns:
        A hex SHA-256 digest of the canonical job material.
    """
    material = json.dumps(
        {
            'plan_id': plan_id,
            'command': list(command),
            'exec_path': exec_path,
            'project_path': project_path,
            'timeout': timeout,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return sha256(material.encode('utf-8')).hexdigest()


def make_job_spec(
    command: list[str],
    exec_path: str,
    project_path: str,
    plan_id: str,
    fingerprint: str = '',
    timeout: int | None = None,
) -> JobSpec:
    """Construct a :class:`JobSpec`, deriving the fingerprint when absent.

    Args:
        command: The exact executor-form argv tokens.
        exec_path: The submitted tree root.
        project_path: The project working directory.
        plan_id: The submitting plan id.
        fingerprint: An explicit fingerprint; when empty it is derived via
            :func:`compute_fingerprint`.
        timeout: The submit's explicit wall-clock bound in seconds, or ``None``
            when it stated none (see :class:`JobSpec`). Part of the fingerprint
            material — see :func:`compute_fingerprint`.

    Returns:
        A fully-populated job spec with a non-empty fingerprint.
    """
    resolved = fingerprint or compute_fingerprint(plan_id, command, exec_path, project_path, timeout)
    return JobSpec(
        command=list(command),
        exec_path=exec_path,
        project_path=project_path,
        plan_id=plan_id,
        fingerprint=resolved,
        timeout=timeout,
    )


# =============================================================================
# What a submitted command builds
# =============================================================================

NOT_AVAILABLE = 'n/a'
"""What a reply states for a time that cannot be estimated."""

NOT_REPORTED = 'unknown'
"""What a reply states for a fact that the daemon or a lock record does not report."""

JOB_TIME_FIELDS = (
    'eta',
    'expected_start_seconds',
    'expected_start_at',
    'expected_end_seconds',
    'expected_end_at',
    'latest_end_seconds',
    'latest_end_at',
)
"""The fields of a reply about one job that state a time."""

JOB_VIEW_FIELDS = (*JOB_TIME_FIELDS, 'overdue', 'no_parallel', 'waiting_on', 'waiting_reason')
"""What every reply about one live job says about its place in the queue.

The daemon takes them from the job's row in the ``queue`` reply. The client, the build
wrapper and its output format pass on this one list, so no layer drops a field."""


def job_view(reply: dict[str, Any]) -> dict[str, Any]:
    """Return the :data:`JOB_VIEW_FIELDS` a reply states.

    A field the daemon did not send stays absent, except ``no_parallel``: it reads
    :data:`NOT_REPORTED`, because its absence means that the flag had no effect there.
    The ``eta`` of such a daemon is the whole expected duration and not the time left, so
    it reads :data:`NOT_AVAILABLE`.
    """
    view = {name: reply[name] for name in JOB_VIEW_FIELDS if name in reply}
    if 'no_parallel' not in view:
        view['no_parallel'] = NOT_REPORTED
        if 'eta' in view:
            view['eta'] = NOT_AVAILABLE
    return view


_CONTROL_NOTATION = 'plan-marshall:manage-build-server:manage_build_server'


def queue_view(reply: dict[str, Any] | None, remedy: str = 'start') -> dict[str, Any]:
    """Return the ``queue`` reply as a caller reports it, or why there is no list.

    ``queue_view`` is ``listed`` with the fields of the reply, ``unreachable`` without a
    reply, or ``unsupported`` for a daemon that predates the operation. The last two carry
    a ``message`` with the remedy and no ``builds``, so neither reads as an empty queue.

    Args:
        reply: The decoded reply, or ``None`` when no trusted daemon answered.
        remedy: The control verb that helps when no daemon answered; empty when the
            daemon answers and only its list did not arrive.
    """
    if reply is None and not remedy:
        return {
            'queue_view': 'unreachable',
            'message': 'the build server runs, but its queue did not arrive in time; ask again',
        }
    if reply is None:
        return {
            'queue_view': 'unreachable',
            'message': 'the build server does not answer, so its queue is not known; '
            f'run `python3 .plan/execute-script.py {_CONTROL_NOTATION} {remedy}`',
        }
    if 'builds' not in reply:
        return {
            'queue_view': 'unsupported',
            'message': 'the running build server predates the queue view; '
            f'run `python3 .plan/execute-script.py {_CONTROL_NOTATION} upgrade`',
        }
    return {'queue_view': 'listed', **{name: value for name, value in reply.items() if name != 'status'}}


COMMAND_ARGS_FLAG = '--command-args'
"""The ``run`` flag whose value is the build tool's own command line."""

NO_PARALLEL_FLAG = '--no-parallel'
"""The ``run`` flag that asks for the build to run alone on the machine."""

WORKING_DIR_FLAG = '--working-dir'
"""The ``run`` flag that names the directory below the project the build tool runs in."""

ENV_FLAG = '--env'
"""The ``run`` flag whose value is the ``NAME=VALUE`` pairs the build tool runs under."""

ENV_NOT_APPLIED_FIELDS = ('env_not_applied', 'env_not_applied_hint')
"""The routed-build result fields that name server-dropped caller variables and their hint."""

_ENV_SYNTAX_HINT = (
    'Give each variable as NAME=VALUE; quote a value that contains spaces inside the option, '
    'for example --env "NAME=\'a value with spaces\'".'
)


class EnvParseError(ValueError):
    """A ``--env`` value that cannot be read as ``NAME=VALUE`` pairs.

    The message names what is wrong and how to quote a value, never a value
    from the input because an environment value can be a secret.
    """


def parse_env_pairs(values: str | Iterable[str] | None) -> dict[str, str]:
    """Read every ``--env`` occurrence into its ``NAME=VALUE`` pairs.

    Each occurrence is split like a shell (single and double quotes keep a
    value whole), every occurrence counts, and a later occurrence of the same
    name wins. A part that is not ``NAME=VALUE``, an empty name and an unclosed
    quote raise :class:`EnvParseError` whose message names the defect and the
    quoting form, and shows no value from the input.

    Args:
        values: One option value, an iterable of values, or ``None``.

    Returns:
        The combined pairs, in first-seen key order with later values winning.

    Raises:
        EnvParseError: when any occurrence cannot be read.
    """
    if values is None:
        return {}
    raw_values = [values] if isinstance(values, str) else list(values)
    pairs: dict[str, str] = {}
    for raw in raw_values:
        try:
            tokens = shlex.split(raw, posix=True)
        except ValueError as exc:
            raise EnvParseError(
                f'a quote is not closed or a backslash has no character after it. {_ENV_SYNTAX_HINT}'
            ) from exc
        for token in tokens:
            name, separator, value = token.partition('=')
            if not separator:
                raise EnvParseError(f'an entry is not a NAME=VALUE pair. {_ENV_SYNTAX_HINT}')
            if not name:
                raise EnvParseError(f'a variable name is empty. {_ENV_SYNTAX_HINT}')
            pairs[name] = value
    return pairs


_NOT_THE_BUILD_FLAGS = frozenset({'--plan-id', '--project-dir', '--resolved-project-dir', '--timeout'})
"""Flags with a value that say who builds, where and how long, not what is built."""


@dataclass(frozen=True)
class CommandDescription:
    """What an executor-form command builds, read from its argument list.

    Attributes:
        notation: The executor notation of the build tool, or the empty string.
        arguments: The command arguments: the value of :data:`COMMAND_ARGS_FLAG`,
            or the remaining arguments of a command that carries no such flag.
        no_parallel: Whether the command carries :data:`NO_PARALLEL_FLAG`.
        variant: What tells this build from another one with the same arguments:
            its working directory and a digest of its environment (see
            :func:`_variant`). Empty for a command that names neither.
    """

    notation: str
    arguments: str
    no_parallel: bool
    variant: str = ''


def _legacy_env_pairs(env: list[str]) -> dict[str, str]:
    """Read an unreadable environment the way the history recorded it before quoting."""
    pairs: dict[str, str] = {}
    for pair in ' '.join(env).split():
        name, separator, value = pair.partition('=')
        if separator:
            pairs[name] = value
    return pairs


def _variant(working_dir: str | None, env: list[str]) -> str:
    """Return the working directory and the environment of a build as one text.

    The environment enters as a SHA-256 digest, because its values can be secret and
    the text is stored. The pairs are read through :func:`parse_env_pairs` — the
    same reader the build wrapper uses — so a quoted value is the pair the build
    receives and a later name wins. The reader never raises here because the
    description also reads commands others submitted: an unreadable environment
    falls back to the whitespace split the history recorded before quoting. A
    command whose pairs need no shell quoting or escaping therefore keeps the key
    its durations are stored under. A flag that is absent leaves its part out, and
    a command with neither flag has no variant.
    """
    parts: list[str] = []
    if working_dir is not None:
        parts.append(f'working-dir={os.path.normpath(working_dir)}')
    env = [value for value in env if value.strip()]
    if env:
        try:
            pairs = parse_env_pairs(env)
        except EnvParseError:
            pairs = _legacy_env_pairs(env)
        canonical = json.dumps(sorted(pairs.items()), ensure_ascii=False)
        parts.append(f'env=sha256:{sha256(canonical.encode("utf-8", errors="surrogatepass")).hexdigest()}')
    return ' '.join(parts)


def describe_command(command: Any) -> CommandDescription:
    """Read notation, command arguments, run-alone flag and variant from a command.

    The plan id, the project directory, the timeout and the run-alone flag never
    enter ``arguments``, so two submissions of one build describe the same build.
    The working directory and the environment do not enter it either: they are the
    ``variant``. A value that merely looks like a flag, as the value of another flag,
    is not the flag.

    Args:
        command: ``['python3', '{tree}/.plan/execute-script.py', notation, ...]``.

    Returns:
        The description; a value that is no such command describes nothing.
    """
    tokens = [str(token) for token in command] if isinstance(command, list) else []
    notation = tokens[2] if len(tokens) >= 3 else ''
    command_args: str | None = None
    working_dir: str | None = None
    env: list[str] = []
    rest: list[str] = []
    no_parallel = False
    tail = iter(tokens[3:])
    for token in tail:
        name, separator, value = token.partition('=')
        if name == COMMAND_ARGS_FLAG:
            command_args = value if separator else next(tail, '')
        elif name == WORKING_DIR_FLAG:
            working_dir = value if separator else next(tail, '')
        elif name == ENV_FLAG:
            env.append(value if separator else next(tail, ''))
        elif name in _NOT_THE_BUILD_FLAGS:
            if not separator:
                next(tail, None)
        elif token == NO_PARALLEL_FLAG:
            no_parallel = True
        else:
            rest.append(token)
    arguments = command_args if command_args is not None else ' '.join(rest)
    return CommandDescription(notation, arguments, no_parallel, _variant(working_dir, env))


# =============================================================================
# Status schema — mapping to/from the shared _build_result shape
# =============================================================================


def normalize_error(raw: dict[str, Any]) -> dict[str, Any]:
    """Coerce one error entry to the canonical ``{file,line,message,category}``.

    Missing keys default (``file``/``message``/``category`` → empty string,
    ``line`` → ``None``); extra keys are dropped so the wire shape is stable.

    Args:
        raw: A loosely-shaped error dict from a build-log parser.

    Returns:
        A dict with exactly the :data:`ERROR_FIELDS` keys.
    """
    return {
        'file': raw.get('file', ''),
        'line': raw.get('line'),
        'message': raw.get('message', ''),
        'category': raw.get('category', ''),
    }


def normalize_errors(raw_errors: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Normalise a list of error entries to the canonical error shape.

    Args:
        raw_errors: The parser's error list, or ``None``.

    Returns:
        A list of canonical error dicts (empty when input is falsy).
    """
    return [normalize_error(entry) for entry in (raw_errors or [])]


def wire_status_from_result(result_status: str) -> str:
    """Map a :mod:`_build_result` status to the wire status vocabulary.

    ``success`` → ``success``, ``error`` → ``failure``, ``timeout`` →
    ``timeout``, ``killed`` → ``killed``, ``indeterminate`` → ``failure``,
    ``running`` → ``failure``. Every
    one of the six lands on a member of :data:`TERMINAL_STATUSES`, which is the
    property a waiting client depends on to stop polling.

    An already-wire status (so the function is idempotent on the wire
    vocabulary), the empty string (:func:`status_from_result`'s default for a
    result carrying no status), and any value from outside both vocabularies pass
    through unchanged.

    Raises rather than passing through for exactly one input class: a value that
    IS a :mod:`_build_result` status (a member of :data:`_RESULT_STATUSES`) yet
    has no row in :data:`_RESULT_STATUS_TO_WIRE`. That is the drift this guard
    exists for — a sixth ``STATUS_*`` added to :mod:`_build_result` without a
    translation here — and passing it through is what published a non-terminal
    string onto the wire. The guard is UNREACHABLE while the table stays total,
    which is the intended steady state; a test proves it fires by REMOVING a row
    (simulating the real drift), never by inventing a status the vocabulary does
    not contain, because such a value legitimately passes through.

    Args:
        result_status: A ``_build_result`` status (``success`` / ``error`` /
            ``timeout`` / ``killed`` / ``indeterminate`` / ``running``), an already-wire
            status, or the empty string.

    Returns:
        The corresponding wire status, or the input unchanged when it belongs to
        neither vocabulary.

    Raises:
        ValueError: when ``result_status`` is a ``_build_result`` status with no
            row in the translation table.
    """
    mapped = _RESULT_STATUS_TO_WIRE.get(result_status)
    if mapped is not None:
        return mapped
    if result_status in _RESULT_STATUSES:
        raise ValueError(
            f'_build_result status {result_status!r} has no wire translation; '
            f'_RESULT_STATUS_TO_WIRE must be total over the {len(_RESULT_STATUSES)} '
            f'_build_result STATUS_* values. Passing it through would publish a '
            f'status outside the terminal wire vocabulary and hang a waiting client.'
        )
    return result_status


def result_status_from_wire(wire_status: str) -> str:
    """Map a wire status back to the :mod:`_build_result` vocabulary.

    ``success`` → ``success``, ``failure`` → ``error``, ``timeout`` →
    ``timeout``, ``killed`` → ``killed``. Statuses without a ``_build_result``
    equivalent (``running``, ``queued``, ``not_found``, ``refused``) pass through
    unchanged.

    **Not a true inverse of :func:`wire_status_from_result`**, and deliberately
    named without claiming to be. That function is non-injective — ``error``,
    ``indeterminate`` and ``running`` all map onto ``failure`` — so ``indeterminate`` has no wire
    representation to come back from. ``failure`` resolves to ``error``, the
    reading that was true before ``indeterminate`` gained a row and the one every
    caller already depends on; the ``indeterminate`` origin is not recoverable
    from the wire status alone and must be read from the job log if it is needed.

    Args:
        wire_status: A wire status value.

    Returns:
        The corresponding ``_build_result`` status, or the input unchanged.
    """
    return _WIRE_STATUS_TO_RESULT.get(wire_status, wire_status)


def status_payload(
    status: str,
    *,
    duration_seconds: int | None = None,
    log_file: str | None = None,
    exit_code: int | None = None,
    errors: list[dict[str, Any]] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Build a wire status payload, omitting absent optional fields.

    Args:
        status: The wire status (one of the ``STATUS_*`` constants).
        duration_seconds: Wall-clock duration, when known.
        log_file: Path to the captured build log, when present.
        exit_code: The child process exit code, when terminal.
        errors: Parser findings; normalised to the canonical error shape.
        **extra: Additional status-specific fields (e.g. ``reason`` for
            ``refused``, ``eta`` / ``last_progress`` for ``running``).

    Returns:
        The status payload dict ready to frame.
    """
    payload: dict[str, Any] = {'status': status}
    if duration_seconds is not None:
        payload['duration_seconds'] = duration_seconds
    if log_file is not None:
        payload['log_file'] = log_file
    if exit_code is not None:
        payload['exit_code'] = exit_code
    if errors is not None:
        payload['errors'] = normalize_errors(errors)
    payload.update(extra)
    return payload


def status_from_result(result: dict[str, Any], *, killed: bool = False, **extra: Any) -> dict[str, Any]:
    """Map a shared :mod:`_build_result` result dict to a wire status payload.

    The ``log_file`` / ``duration_seconds`` / ``exit_code`` / ``errors`` fields
    carry over from the result shape unchanged; only the status token is
    translated to the wire vocabulary. ``killed=True`` forces
    :data:`STATUS_KILLED` regardless of the result's own status — the supervisor
    marks an externally-killed job out of band and it must never be folded into
    ``failure``.

    The applied-bound fields (:data:`APPLIED_BOUND_WIRE_FIELDS`) carry over too
    when the result holds them, and are omitted when it does not — an absent
    bound is never rendered as a value. An explicit ``extra`` wins over the
    result's own field.

    Args:
        result: A ``DirectCommandResult``-shaped dict.
        killed: When ``True``, force the ``killed`` terminal status.
        **extra: Additional status fields to merge in.

    Returns:
        The wire status payload dict.
    """
    status = STATUS_KILLED if killed else wire_status_from_result(result.get('status', ''))
    bound = {name: result[name] for name in APPLIED_BOUND_WIRE_FIELDS if result.get(name) is not None}
    return status_payload(
        status,
        duration_seconds=result.get('duration_seconds'),
        log_file=result.get('log_file'),
        exit_code=result.get('exit_code'),
        errors=result.get('errors'),
        **{**bound, **extra},
    )


# =============================================================================
# Log-verdict reader — the single shared routed-build verdict authority
# =============================================================================
# The daemon's child is normally a build wrapper, and the wrapper exits 0 even
# when the build failed — it reports its real verdict in the build-result TOON it
# emits (``status:`` / ``exit_code:``), not in its process exit code. Both the
# daemon (:mod:`_marshalld_supervisor`'s ``run_job`` exit-0-necessary-not-
# sufficient narrowing) and the client (:mod:`_build_execute_factory`'s
# ``_daemon_result_to_direct`` cross-check) read that emitted verdict back through
# THIS one reader, so a routed false-green is caught the same way on both sides.


@dataclass(frozen=True)
class InnerFault:
    """A launch fault the INNER wrapper reported, with where it looked.

    A launch fault is not a red build: the build never ran, so no test-count,
    timeout bound or per-test row exists to read. The three carried facts are what
    make the difference between a missing wrapper and a daemon fault legible to the
    consumer — the reason line, the wrapper name tried, and the project directory it
    was looked for in.

    Attributes:
        error: The wrapper's own error identifier (``execution_failed`` /
            ``log_file_failed``).
        reason: The operator-facing reason the wrapper rendered.
        wrapper: The wrapper name the wrapper process resolved (``pwx``, ``mvn``,
            ``./pw`` …).
        project_dir: The absolute project directory the wrapper looked in.
    """

    error: str
    reason: str | None = None
    wrapper: str | None = None
    project_dir: str | None = None


#: The wrapper's error identifiers that mean "the build never launched".
LAUNCH_FAULT_ERRORS = _build_result.LAUNCH_FAULT_ERRORS
"""Error classes carrying no build verdict — the command never ran."""


@dataclass(frozen=True)
class ChildFault:
    """A PRE-TOOL fault the build process reported before any tool ran.

    The routing and dispatch layer's counterpart of :class:`InnerFault`. These
    faults carry no ``wrapper`` and no ``project_dir`` because no wrapper was ever
    looked for: the process refused while resolving the plan's tree, while rejecting
    the flags, while the executor refused the dispatch, or while no build slot was
    admitted. What the caller needs is the name, the reason and the exit code — a
    routing fault is never a red build.

    Which identifiers qualify is :data:`PRE_TOOL_FAULT_ERRORS`'s answer, and only
    its answer: this docstring names none of them, so adding a member cannot leave a
    stale list behind here.

    Attributes:
        error: The refusing process's own error identifier, a member of
            :data:`PRE_TOOL_FAULT_ERRORS`.
        reason: The ``reason:`` line the emitter wrote, or ``None`` when it wrote
            none. ``None`` is distinct from a reason that differs from the
            ``message:``: only the first says the process stated no reason at all.
        message: The ``message:`` line the emitter wrote, or ``None``. It is
            carried under its own name because that is the name the direct path
            already publishes, so a consumer reads the same field on both routes.
    """

    error: str
    reason: str | None = None
    message: str | None = None


#: The build process's error identifiers that mean "it refused before any tool ran".
PRE_TOOL_FAULT_ERRORS = _build_result.PRE_TOOL_FAULT_ERRORS
"""Error classes carrying no build verdict — no build tool was ever chosen."""


@dataclass(frozen=True)
class LogVerdict:
    """The build wrapper's own verdict, read back from a job log.

    Attributes:
        status: The ``status:`` value the emitted build TOON carried
            (``success`` / ``error`` / ``timeout`` / ``killed`` /
            ``indeterminate`` — the five-valued :mod:`_build_result` vocabulary,
            NOT the daemon's four-valued wire vocabulary).
            **Both readers must preserve WHICH of these it is.** ``timeout`` and
            ``killed`` are NON-FINISHES and ``indeterminate`` is an unestablished
            outcome: in none of the three did the wrapper report a verdict, so
            collapsing any of them into a failure at the cross-check reinstates
            the very false signal this shared reader exists to catch, one layer
            in.

            The field is a value READ OFF A LOG, so it is not guaranteed to be a
            member of that vocabulary at all — a truncated or foreign log can
            yield anything. A consumer that must translate it therefore treats an
            unrecognised value fail-closed as ``indeterminate`` (ADR-009) rather
            than passing it on or raising; see
            :mod:`_marshalld_supervisor`'s use of this reader.
        exit_code: The ``exit_code:`` value, or ``None`` when the log carried no
            parseable one.
        tests_run: The ``tests_run:`` value — the EXECUTED-test count the INNER
            wrapper measured and published (``passed + failed``, never the
            collected total). ``None`` when the log carried no parseable one,
            which means UNKNOWN and never zero: the routed client reconstructs its
            own count from this field, and a zero substituted for an absent one is
            what made a 2750-test run announce that it had tested nothing. Only a
            green run publishes the key at all, so ``None`` is the normal value on
            every non-green verdict.
        errors: The INNER wrapper's own structured ``errors[]`` rows — one
            ``{file, line, message, category}`` dict per finding it parsed out of
            the raw test-runner output — or empty when the log carried no
            parseable table (the normal state of a green verdict).

            Carried for the same reason ``tests_run`` is: the routed client's own
            parser sees only THIS log, which holds the wrapper's emitted TOON
            rather than the raw test-runner output, so re-parsing it finds no
            per-test rows at all. The client then had to synthesise one
            ``build_failure`` row reading *"Build failed but no structured errors
            were parsed"*, discarding per-test findings the inner wrapper had
            already produced correctly. The reader's job is to carry them, not to
            recompute them.
        timeout_used_seconds: The ``timeout_used_seconds:`` value — the bound the
            INNER wrapper applied to its build. ``None`` when the log carried no
            parseable positive one, which means UNKNOWN: a consumer must then
            omit the bound rather than substitute the elapsed time for it.
        timeout_source: The ``timeout_source:`` value — where the inner wrapper's
            bound came from (``explicit`` / ``learned`` / ``default`` /
            ``floor``). ``None`` when absent or empty.
        command_key: The ``command_key:`` value — the run-configuration key the
            inner wrapper's learned bound is stored under. ``None`` when absent
            or empty.

            The inner wrapper publishes these three only on a ``timeout`` or
            ``killed`` result, so ``None`` is the normal value on every other
            verdict.
    """

    status: str
    exit_code: int | None
    tests_run: int | None = None
    errors: tuple[dict[str, Any], ...] = field(default_factory=tuple)
    timeout_used_seconds: int | None = None
    timeout_source: str | None = None
    command_key: str | None = None
    fault: InnerFault | None = None
    """The INNER wrapper's own launch fault, when it reported one.

    ``None`` on every result that got as far as running the build. A launch fault
    (``execution_failed`` / ``log_file_failed``) carries the three facts that
    separate it from a red build: the reason, the wrapper it looked for and the
    project directory it looked in. Without them a routed job reports a bare
    ``build_failed``, and a reader cannot tell a missing wrapper from a daemon fault.
    """

    child_fault: ChildFault | None = None
    """The build process's own PRE-TOOL fault, when it refused before any tool ran.

    ``None`` on every result that reached a build tool. When the log names a member
    of :data:`PRE_TOOL_FAULT_ERRORS`, the process stopped while resolving the tree,
    rejecting the flags, refusing the dispatch, or waiting for a build slot — so the
    caller must report that name with its reason and exit code instead of a
    ``build_failed`` and a synthetic error row. ``build_failed`` deliberately never
    populates this: it is the tool RAN and failed case.

    No member is listed here: the set is the single statement of which identifiers
    qualify, and a list beside it drifts the moment a member is added.
    """

    message: str | None = None
    """The inner wrapper's own ``message:`` line, when the log carried one.

    The child's ``message`` is the only place some non-green verdicts state WHY.
    Without it a cross-checked ``indeterminate`` collapses to this client's generic
    "outside the build-result vocabulary" sentence, discarding the producer's own
    reason — the same substitution the ``killed`` leg already refuses to make (it
    prefers the daemon's wording over its own fallback).
    """

    findings_bound: dict[str, Any] | None = None
    """The child's own ``findings_bound`` block, when its result carried one.

    The child is the single storage writer for a routed run, so the bound its
    auto-store applied exists only in its result. Carrying it lets the parent
    republish what the run actually stored instead of reporting a bounded write
    as an unbounded one.
    """

    qgate_persist_failed: bool = False
    """Whether the child's own producer-mismatch finding could not be persisted.

    The parent cannot re-derive this: it no longer stores the child's rows. The
    flag rides through so a loss the child could not record is still reported.
    """

    qgate_persist_failure: dict[str, Any] | None = None
    """The child's descriptor for that unpersisted mismatch, when it stated one."""

    duration_seconds: int | None = None
    """How long the build itself took, measured by the wrapper that ran it.

    The wrapper starts to measure when it has its directory and its slot, so the time it
    waited for them is not in it. ``None`` when the log carried no parseable one.
    """


# The wrapper's emitted ``errors[N]{cols}:`` table header, matched at column 0 so
# an indented table row can never be mistaken for the start of a table. ``N`` is
# captured because it is the table's own declared row count, and comparing it
# against the rows actually present is the only way to detect a log the daemon
# truncated mid-table.
_ERRORS_TABLE_HEADER = re.compile(r'^errors\[(\d+)\]\{[^}]*\}:\s*$')

# The dash the build formatter renders for an absent ``file`` / ``line`` /
# ``detail`` cell (see ``_build_format.format_toon``), mapped back to ``None`` on
# the way in so a missing line number does not return as the string ``'-'``.
_ERRORS_NULL_MARKERS = frozenset({'-'})


def _toon_scalar(line: str) -> str:
    """Return the unquoted scalar value of a ``key: value`` TOON line.

    The unquoting is the CANONICAL parser's, not a local restatement of it: a
    quoted value is handed to :func:`toon_parser.parse_toon`, which owns the
    double-quote-plus-``\\"``-escape rule that :func:`toon_parser.serialize_toon`
    writes. A single-quoted value is not unquoted at all, because no writer in this
    tree emits that shape, and an internal quote is unescaped rather than kept.

    Only the scalar unquote is delegated. The surrounding scan stays top-level-only
    and streaming over a log that also carries non-TOON build chatter, so an
    unquoted value is returned as the log's own raw text, and every numeric caller
    keeps parsing it itself.
    """
    raw = line.split(':', 1)[1].strip()
    if len(raw) < 2 or not (raw.startswith('"') and raw.endswith('"')):
        return raw
    parsed = parse_toon(f'value: {raw}')
    value = parsed.get('value')
    # A quoted payload the canonical reader resolves to something other than a
    # string (an embedded JSON array or object) is not a scalar; the raw text is
    # the honest answer rather than a coerced repr of a different type.
    return value if isinstance(value, str) else raw


#: The column-0 scalar keys a build body states apart from ``status:``. A body is
#: read key-by-key inside its own block, so this list is what a key has to match to
#: become part of the verdict; a key outside it is ignored wherever it appears.
_BLOCK_SCALAR_KEYS = (
    'exit_code:',
    'duration_seconds:',
    'tests_run:',
    'timeout_used_seconds:',
    'timeout_source:',
    'command_key:',
    'error:',
    'reason:',
    'message:',
    'wrapper:',
    'project_dir:',
    'qgate_persist_failed:',
)

#: Nested blocks the reader recovers from the verdict body. The build formatter
#: renders each as a column-0 ``key:`` header over indented ``field: value`` lines,
#: so they cannot be read by the scalar loop above; the child's auto-store bound
#: and its failed-mismatch descriptor live ONLY here.
_BLOCK_NESTED_KEYS = ('findings_bound', 'qgate_persist_failure')

#: Numeric fields of a nested block, coerced back to ``int`` so a republished block
#: carries numbers rather than the strings the log rendered them as.
_NESTED_INT_FIELDS = frozenset({'cap', 'grouped_issues', 'suppressed_issues'})


def _block_scalar(line: str) -> tuple[str | None, str]:
    """Split one column-0 body line into its key and its unquoted scalar value.

    Args:
        line: A log line already stripped of its trailing newline.

    Returns:
        ``(key, value)`` for a recognised body key, or ``(None, '')`` for a line
        the verdict does not read.
    """
    for prefix in _BLOCK_SCALAR_KEYS:
        if line.startswith(prefix):
            return prefix[:-1], _toon_scalar(line)
    return None, ''


def _parse_errors_table(block_lines: list[str]) -> tuple[dict[str, Any], ...]:
    """Parse a captured ``errors[N]{...}`` table block into its rows.

    Delegates to the canonical TOON table parser rather than splitting on commas:
    a message or a failure detail legitimately contains commas and is quoted by
    the serializer, so a hand-rolled split would shred exactly the rows this
    exists to recover.

    A block that does not parse, and a block whose recovered row count disagrees
    with the count its own header declares, both yield NO rows rather than a
    partial set — the caller then falls back to its pre-existing behaviour, which
    points the reader at the full log. The count check is not belt-and-braces: the
    TOON parser returns whatever rows a truncated table did contain WITHOUT
    complaining, so publishing them would present three of a build's ten failures
    as if they were all of them — the same quiet understatement of a failure this
    whole carry exists to end.

    Args:
        block_lines: The header line followed by the indented row lines captured
            beneath it.

    Returns:
        The parsed rows, or an empty tuple when the block is unusable.
    """
    header = _ERRORS_TABLE_HEADER.match(block_lines[0])
    try:
        rows = parse_toon_table('\n'.join(block_lines) + '\n', 'errors', null_markers=set(_ERRORS_NULL_MARKERS))
    except (ToonParseError, ValueError):
        return ()
    parsed = tuple(row for row in rows if isinstance(row, dict))
    if header is not None and len(parsed) != int(header.group(1)):
        return ()
    return parsed


def read_log_verdict(log_file: str) -> LogVerdict | None:
    """Read the build wrapper's emitted TOON verdict back from a job log.

    Pure with respect to any daemon/client state — it only reads the log the
    supervisor already streamed. The top-level (column-0) keys parsed are
    ``status:``, ``exit_code:``, ``duration_seconds:``, ``tests_run:``, the applied-bound triple
    ``timeout_used_seconds:`` / ``timeout_source:`` / ``command_key:``, the
    launch-fault quadruple ``error:`` / ``reason:`` / ``wrapper:`` /
    ``project_dir:``, ``message:``, and the ``errors[N]{...}:`` table header, whose
    indented rows are then collected as that table's body. The list above IS the
    contract; no count is stated beside it, because a total kept by hand drifts.
    The launch-fault
    quadruple is read so an inner fault reaches the consumer as itself rather than
    as a bare build failure; it is attached as :class:`InnerFault` only for the two
    identifiers that mean the command never ran. ``message:`` is read because a
    PRE-TOOL emitter renders its detail there, and it reaches :class:`ChildFault`
    under its own name — see that class. Every other key is
    ignored. An applied-bound key that is
    absent, empty or (for the bound) not a positive integer reads as ``None``.

    **Each key is taken from the block that holds the verdict, never from the last
    occurrence anywhere in the log.** A log is a file, not a controlled channel: it
    can hold a body from an earlier writer — a nested invocation's TOON, a
    previous attempt's output — interleaved with the result. Reading each key
    last-wins across the whole file would let such a line supply a field of the
    verdict, so a ``reason:`` from one writer could be attached to a refusal that
    stated only ``message:``. A block begins at a column-0 ``status:`` line and
    runs to the next one; the verdict is the block that holds the LAST such line,
    and every key — the scalars and the ``errors[]`` table alike — is read inside
    it. A table written AHEAD of the first ``status:`` belongs to the block that
    status opens, because that is the only block it can belong to.

    ``status:`` is what makes a verdict exist; the other two are enrichment.
    ``tests_run`` is read here rather than re-derived by the client because the
    client's own parser sees only THIS log — the wrapper's emitted TOON — and not
    the raw test-runner output the inner build parsed. Re-parsing therefore yields
    no test summary, and reporting that as a zero is a false could-not-look over a
    fully-examined population. The inner wrapper already measured the count; the
    reader's job is to carry it, not to recompute it.

    A log with a ``status:`` but no ``tests_run:`` therefore yields a verdict whose
    ``tests_run`` is ``None`` — the honest "the log stated no count", which a
    caller must not collapse into ``0``. A ``tests_run:`` that is unparseable OR
    NEGATIVE yields that same ``None``: an executed-test count below zero is not a
    count, and reporting it as one would launder a nonsense value into a
    measurement. ``tests_run: 0`` is kept, because "executed no tests" is a real
    fact and a different one from "stated no count".

    A log carrying no TOON ``status:`` line falls back to
    :func:`_json_log_verdict`, because ``--format json`` is a supported caller
    request: without that fallback a JSON-formatted routed result reads as a build
    failure. The TOON path never pays for it.

    Args:
        log_file: Path to the job log the supervisor streamed the child into.

    Returns:
        The parsed :class:`LogVerdict`, or ``None`` when the log is missing,
        unreadable, or states no verdict in either format.
    """
    status: str | None = None
    exit_code: int | None = None
    tests_run: int | None = None
    timeout_used_seconds: int | None = None
    timeout_source: str | None = None
    command_key: str | None = None
    fault_error: str | None = None
    fault_reason: str | None = None
    fault_wrapper: str | None = None
    fault_project_dir: str | None = None
    fault_message: str | None = None
    errors: tuple[dict[str, Any], ...] = ()
    # Non-None only while an `errors[N]{...}:` header has been seen and its
    # indented rows are still being collected.
    errors_block: list[str] | None = None
    # Non-None while a nested `findings_bound:` / `qgate_persist_failure:` block is
    # being collected; holds its field map until the block closes.
    nested_key: str | None = None
    nested_block: dict[str, Any] = {}
    nested: dict[str, dict[str, Any]] = {}
    verdict_nested: dict[str, dict[str, Any]] | None = None
    # The scalar keys of the verdict block being read, and of the last completed
    # block that carried a `status:`. A key is read from the latter only, so a
    # line from a block that is not the verdict can never supply one of its fields.
    block: dict[str, str] = {}
    verdict_block: dict[str, str] | None = None
    # Whether the table currently held belongs to a block that was ALREADY open
    # when its header appeared. A table ahead of the first `status:` belongs to the
    # block that status opens and survives it; a table collected inside an open
    # block belongs to that block and is dropped when the next one begins.
    table_owned_by_open_block = False
    try:
        with open(log_file, encoding='utf-8', errors='replace') as handle:
            for raw_line in handle:
                line = raw_line.rstrip('\n')
                if errors_block is not None:
                    if line[:1].isspace() and line.strip():
                        errors_block.append(line)
                        continue
                    # A column-0 line closes the table; parse what was collected
                    # and let this same line fall through to the scalar checks.
                    errors = _parse_errors_table(errors_block)
                    errors_block = None
                if _ERRORS_TABLE_HEADER.match(line):
                    errors_block = [line]
                    table_owned_by_open_block = bool(block)
                    continue
                if nested_key is not None and line[:1].isspace() and ':' in line:
                    field_line = line.strip()
                    field, _, _ = field_line.partition(':')
                    nested_block[field.strip()] = _nested_value(field.strip(), _toon_scalar(field_line))
                    continue
                if nested_key is not None:
                    # A column-0 line closes the nested block; fall through.
                    nested[nested_key] = nested_block
                    nested_key = None
                    nested_block = {}
                if line.rstrip(':') in _BLOCK_NESTED_KEYS and line.endswith(':') and not line[:1].isspace():
                    nested_key = line[:-1]
                    nested_block = {}
                    continue
                if line.startswith('status:'):
                    # A `status:` line opens a block. The one being read becomes
                    # the verdict candidate, and if a later block states a status
                    # too, that later one replaces it — the result is the last
                    # complete body in the log. A table that an earlier block owned
                    # is dropped with that block: rows belong to the block that
                    # carried them, exactly as the scalars do.
                    if block:
                        verdict_block = block
                        verdict_nested = nested
                    block = {'status': _toon_scalar(line)}
                    nested = {}
                    nested_key = None
                    nested_block = {}
                    if table_owned_by_open_block:
                        errors = ()
                    # Whatever table is held now belongs to the block just opened,
                    # so the NEXT `status:` line has to drop it.
                    table_owned_by_open_block = True
                    continue
                key, value = _block_scalar(line)
                if key is not None and block:
                    block[key] = value
            # A table that ran to end-of-file is closed by the file's end.
            if errors_block is not None:
                errors = _parse_errors_table(errors_block)
            if nested_key is not None:
                nested[nested_key] = nested_block
    except OSError:
        return None
    if block:
        verdict_block = block
        verdict_nested = nested
    if verdict_block is None:
        return _json_log_verdict(log_file)
    status = verdict_block.get('status', '')

    raw_exit_code = verdict_block.get('exit_code')
    if raw_exit_code is not None:
        try:
            exit_code = int(raw_exit_code)
        except ValueError:
            exit_code = None
    raw_tests_run = verdict_block.get('tests_run')
    if raw_tests_run is not None:
        try:
            parsed_count = int(raw_tests_run)
        except ValueError:
            # An unparseable count is UNKNOWN, not zero — the whole point of
            # carrying the field is that the two differ.
            tests_run = None
        else:
            # ``int`` accepts ``-1`` happily, so the ValueError guard alone lets a
            # negative through as a real non-``None`` count. A negative
            # executed-test count is meaningless; publishing it launders nonsense
            # into a measurement. ``None`` is the honest "the log stated no usable
            # count". The bound is ``>= 0``, not ``> 0``: zero is a genuine "this
            # run executed no tests", a different fact from "the log stated no
            # count".
            tests_run = parsed_count if parsed_count >= 0 else None
    try:
        parsed_duration = int(verdict_block.get('duration_seconds', ''))
    except ValueError:
        parsed_duration = -1
    raw_bound = verdict_block.get('timeout_used_seconds')
    if raw_bound is not None:
        try:
            parsed_bound = int(raw_bound)
        except ValueError:
            timeout_used_seconds = None
        else:
            # A bound is a positive number of seconds; anything else is not one,
            # and UNKNOWN is the honest reading of it.
            timeout_used_seconds = parsed_bound if parsed_bound > 0 else None
    timeout_source = verdict_block.get('timeout_source') or None
    command_key = verdict_block.get('command_key') or None
    fault_error = verdict_block.get('error') or None
    fault_reason = verdict_block.get('reason') or None
    fault_message = verdict_block.get('message') or None
    fault_wrapper = verdict_block.get('wrapper') or None
    fault_project_dir = verdict_block.get('project_dir') or None
    fault = None
    if fault_error in LAUNCH_FAULT_ERRORS:
        fault = InnerFault(
            error=fault_error,
            reason=fault_reason,
            wrapper=fault_wrapper,
            project_dir=fault_project_dir,
        )
    child_fault = None
    if fault_error in PRE_TOOL_FAULT_ERRORS:
        child_fault = ChildFault(error=fault_error, reason=fault_reason, message=fault_message)
    raw_findings_bound = (verdict_nested or {}).get('findings_bound')
    findings_bound = raw_findings_bound if isinstance(raw_findings_bound, dict) else None
    raw_qgate_failure = (verdict_nested or {}).get('qgate_persist_failure')
    return LogVerdict(
        status=status,
        exit_code=exit_code,
        tests_run=tests_run,
        errors=errors,
        timeout_used_seconds=timeout_used_seconds,
        timeout_source=timeout_source,
        command_key=command_key,
        fault=fault,
        child_fault=child_fault,
        message=fault_message,
        findings_bound=findings_bound,
        qgate_persist_failed=_toon_flag(verdict_block.get('qgate_persist_failed')),
        qgate_persist_failure=raw_qgate_failure if isinstance(raw_qgate_failure, dict) else None,
        duration_seconds=parsed_duration if parsed_duration >= 0 else None,
    )


def _nested_value(field: str, value: str) -> Any:
    """Coerce one nested-block value: the numeric fields become ``int`` when they parse."""
    if field in _NESTED_INT_FIELDS:
        try:
            return int(value)
        except ValueError:
            return value
    return value


def _toon_flag(value: str | None) -> bool:
    """Read a TOON boolean: only an explicit true spelling is true."""
    return (value or '').strip().lower() in {'true', '1', 'yes'}


def _last_json_object(content: str) -> dict[str, Any] | None:
    """Return the LAST JSON object in ``content`` that carries a string ``status``.

    A log holds whatever the child wrote before its result — the wrapper's own
    ``[EXEC]`` line, progress output, a supervisor banner — and it can hold JSON
    after it too (a trailing empty object, a footer). So the scan walks every ``{``
    and keeps the last object that both decodes AND states a verdict: "the last
    object that parses" would let a verdict be discarded by any later object, which
    is the collapse this fallback exists to prevent.

    Args:
        content: The whole job log.

    Returns:
        The last decoded JSON object carrying a ``status``, or ``None`` when the log
        holds none.
    """
    decoder = json.JSONDecoder()
    found: dict[str, Any] | None = None
    offset = 0
    while True:
        start = content.find('{', offset)
        if start < 0:
            return found
        try:
            candidate, end = decoder.raw_decode(content, start)
        except ValueError:
            offset = start + 1
            continue
        if isinstance(candidate, dict) and isinstance(candidate.get('status'), str):
            found = candidate
        offset = end


def _json_log_verdict(log_file: str) -> LogVerdict | None:
    """Read a wrapper verdict emitted as JSON, for a log with no TOON ``status:`` line.

    ``--format json`` is a supported caller request, and the wrapper honours it: the
    child's result is then a JSON object rather than column-0 TOON keys. The line
    scanner finds no ``status:`` in such a log, and without this fallback the whole
    routed job would read as a build failure with the synthetic row — the same
    collapse the TOON path prevents, in the other output format.

    Every field the TOON path reads is read here too, with the same guards: the
    applied-bound triple matters because a JSON ``timeout`` or ``killed`` result
    without it names no bound, and the bound is what tells a reader whose number
    fired.

    It runs only when the line scan found no TOON ``status:`` at all, and it
    re-reads the log to do so: the two writers never share a log's verdict, so a
    scan that found nothing is the only case this answers, and holding every log in
    memory to avoid the second read would cost on every job.

    Args:
        log_file: Path to the job log.

    Returns:
        The verdict the JSON object states, or ``None`` when the log holds no JSON
        object carrying a ``status``.
    """
    try:
        with open(log_file, encoding='utf-8', errors='replace') as handle:
            content = handle.read()
    except OSError:
        return None
    result = _last_json_object(content)
    if result is None:
        return None
    status = result.get('status')
    if not isinstance(status, str):
        return None

    exit_code = result.get('exit_code')
    exit_code = exit_code if isinstance(exit_code, int) and not isinstance(exit_code, bool) else None
    tests_run = result.get('tests_run')
    tests_run = tests_run if isinstance(tests_run, int) and not isinstance(tests_run, bool) and tests_run >= 0 else None
    duration = result.get('duration_seconds')
    duration = duration if isinstance(duration, int) and not isinstance(duration, bool) and duration >= 0 else None
    bound = result.get('timeout_used_seconds')
    timeout_used_seconds = bound if isinstance(bound, int) and not isinstance(bound, bool) and bound > 0 else None
    timeout_source = result.get('timeout_source')
    timeout_source = timeout_source if isinstance(timeout_source, str) and timeout_source else None
    command_key = result.get('command_key')
    command_key = command_key if isinstance(command_key, str) and command_key else None
    rows = result.get('errors')
    errors = tuple(row for row in rows if isinstance(row, dict)) if isinstance(rows, list) else ()
    error_name = result.get('error')
    error_name = error_name if isinstance(error_name, str) else None
    reason = result.get('reason') if isinstance(result.get('reason'), str) else None
    message = result.get('message') if isinstance(result.get('message'), str) else None

    fault = None
    if error_name in LAUNCH_FAULT_ERRORS:
        fault = InnerFault(
            error=error_name,
            reason=reason,
            wrapper=result.get('wrapper') if isinstance(result.get('wrapper'), str) else None,
            project_dir=result.get('project_dir') if isinstance(result.get('project_dir'), str) else None,
        )
    child_fault = None
    if error_name in PRE_TOOL_FAULT_ERRORS:
        child_fault = ChildFault(error=error_name, reason=reason, message=message)
    raw_findings_bound = result.get('findings_bound')
    raw_qgate_failure = result.get('qgate_persist_failure')
    return LogVerdict(
        status=status,
        exit_code=exit_code,
        tests_run=tests_run,
        errors=errors,
        timeout_used_seconds=timeout_used_seconds,
        timeout_source=timeout_source,
        command_key=command_key,
        fault=fault,
        child_fault=child_fault,
        message=message,
        findings_bound=raw_findings_bound if isinstance(raw_findings_bound, dict) else None,
        qgate_persist_failed=bool(result.get('qgate_persist_failed')),
        qgate_persist_failure=raw_qgate_failure if isinstance(raw_qgate_failure, dict) else None,
        duration_seconds=duration,
    )
