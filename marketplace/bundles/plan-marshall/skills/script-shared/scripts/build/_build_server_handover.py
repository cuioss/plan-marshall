#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The handover of a build server's queue to the server that replaces it.

A server that is upgraded while it holds queued jobs does not end them. It writes
their names to ONE file beside its socket and exits; the server that starts next takes
the jobs with their ids, their arrival times and their order. The file states
:data:`STATE_HANDED_OVER` and ``written_epoch``: from then on a new server may take the
jobs for :data:`HANDOVER_TAKE_SECONDS`, and a client whose request finds no server tries
again until :data:`HANDOVER_WAIT_SECONDS` have passed.

The new server has the jobs before it answers on its socket. It therefore marks the file
:data:`STATE_TAKEN` first, which offers the jobs to no other server and still announces
the change to the clients, and removes it once it serves.

The daemon writes and takes the file and the client reads the announcement, so the
names and the two bounds live here and nowhere else. Reading never raises: a file that
is absent, unreadable or of another shape announces nothing, and the reader then
behaves as without any handover.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from _build_server_registry import registry_dir
from file_ops import atomic_write_file

HANDOVER_FILENAME = 'handover.json'

STATE_HANDED_OVER = 'handed_over'
"""``state`` of a queue that the next server may take."""

STATE_TAKEN = 'taken'
"""``state`` of a queue that a starting server took and does not serve yet."""

HANDOVER_SUBMIT_FLAG = 'handover'
"""Key of a ``submit`` request whose client waits through a change of servers.

Only a job whose every submit carried it is handed over: the session of an older client
builds in process as soon as it loses the server, so its job runs before the server
exits. The same key marks the ``wait`` answer of a job that was handed over."""

REFUSE_HANDOVER = 'server_changing'
"""``reason`` of the refusal a submit gets between the handover and the exit."""

REASON_HANDOVER_VOID = 'handover_void'
"""``reason`` of the ``killed`` result of a job whose handover no server took in time.

Nobody built the job, so the session that still asks for it builds in process."""

HANDOVER_RETRY_SECONDS: float = 0.5
"""How long a client waits between two tries while a handover is announced."""

HANDOVER_WAIT_SECONDS: float = 45.0
"""How long a client whose request finds no server waits for the new one.

It counts from the moment the old server wrote the handover. It lies above the 30
seconds a start waits for the new server to answer, by what the old server takes to
exit and the control script to see it."""

HANDOVER_TAKE_MARGIN_SECONDS: float = 5.0
"""How long before the clients give up a new server stops taking the handover.

A server that took the jobs in the last moment would build them while the clients
that waited for them build in process."""

HANDOVER_TAKE_SECONDS: float = HANDOVER_WAIT_SECONDS - HANDOVER_TAKE_MARGIN_SECONDS
"""How long after it was written a handover may be taken. A later one is void."""

_FILE_MODE = 0o600


def handover_path() -> Path:
    """Return the path of the handover file, beside the socket and the registry."""
    return registry_dir() / HANDOVER_FILENAME


def read_handover() -> dict[str, Any] | None:
    """Return the content of the handover file, or ``None`` when there is none to read."""
    try:
        payload = json.loads(handover_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def write_handover(payload: dict[str, Any]) -> None:
    """Write the handover file in one step, readable by its owner alone.

    Raises:
        OSError: when the file cannot be written. The caller then hands nothing over.
    """
    path = handover_path()
    atomic_write_file(path, json.dumps(payload, indent=2))
    if (path.stat().st_mode & 0o777) != _FILE_MODE:
        os.chmod(path, _FILE_MODE)


def mark_taken(payload: dict[str, Any]) -> bool:
    """Offer the handover to no other server, and keep it announced; return whether that worked."""
    try:
        write_handover({**payload, 'state': STATE_TAKEN})
    except OSError:
        return False
    return True


def clear_handover() -> bool:
    """Remove the handover file; return whether none is left."""
    try:
        handover_path().unlink(missing_ok=True)
    except OSError:
        return False
    return True


def written_at(payload: dict[str, Any] | None) -> float | None:
    """Return when a queue was handed over, taken since or not, or ``None`` for anything else."""
    if not isinstance(payload, dict) or payload.get('state') not in (STATE_HANDED_OVER, STATE_TAKEN):
        return None
    written = payload.get('written_epoch')
    if isinstance(written, bool) or not isinstance(written, (int, float)):
        return None
    return float(written)


def may_be_taken(payload: dict[str, Any] | None, now: float | None = None) -> bool:
    """Return whether a new server may still take the jobs of this handover."""
    written = written_at(payload)
    if written is None or payload is None or payload['state'] == STATE_TAKEN:
        return False
    age = (time.time() if now is None else now) - written
    return 0 <= age <= HANDOVER_TAKE_SECONDS


def announced_until(now: float | None = None) -> float | None:
    """Return until when a client waits for the new server, or ``None`` when none is announced.

    The time is in epoch seconds. ``None`` means that no handover was written, or that
    its time has passed: the client then behaves as with a server that is only down.
    """
    written = written_at(read_handover())
    if written is None:
        return None
    current = time.time() if now is None else now
    deadline = written + HANDOVER_WAIT_SECONDS
    return deadline if written <= current < deadline else None
