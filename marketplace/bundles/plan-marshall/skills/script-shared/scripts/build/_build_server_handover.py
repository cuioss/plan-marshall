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

A session whose waiting time is over builds its job itself, and the new server may have
the same job by then. Who builds it is decided in the file, by the first of the two to say
so: the server with :data:`STATE_SERVED` before it answers anyone (:func:`mark_served`),
the session with :data:`STATE_VOID` (:func:`give_up_handover`). Each of them reads the
state and changes it under one lock, so both cannot succeed.

The new server may stop answering after it removed the file, and still build the jobs when
it goes on. Before it removes the file it therefore writes down which jobs it took
(:func:`note_taken_jobs`), and a session that waits for one of them asks
:func:`server_has_job` before it builds.

The daemon writes and takes the file and the client reads the announcement, so the
names and the two bounds live here and nowhere else. For a session reading never raises: a
file that is absent, unreadable or of another shape announces nothing, and the session then
behaves as without any handover. The server that is to take the jobs tells the two apart
(:func:`open_handover`), because the jobs of a file it cannot read have no builder.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import time
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any

from _build_directory_state import record_is_live
from _build_server_registry import registry_dir
from file_ops import atomic_write_file

HANDOVER_FILENAME = 'handover.json'

STATE_HANDED_OVER = 'handed_over'
"""``state`` of a queue that the next server may take."""

STATE_TAKEN = 'taken'
"""``state`` of a queue that a starting server took and does not serve yet; ``server`` beside it names its process."""

STATE_SERVED = 'served'
"""``state`` of a queue whose jobs the new server builds; ``server`` beside it names its process."""

STATE_VOID = 'void'
"""``state`` of a queue whose jobs no server builds.

A session that waited for one gave up, or a server sent the sessions to build (:func:`void_handover`)."""

STATE_UNREADABLE = 'unreadable'
"""``state`` a session reads while the file is there and cannot be read. It is never written."""

_LOCK_FILENAME = 'handover.lock'

_TAKEN_JOBS_FILENAME = 'handover-jobs.json'
"""The jobs that the last server which took a queue has from it, and its process.

It stays when the handover is removed. It says nothing once that process is gone, and the
next server that takes a queue replaces it."""

_WAITING_JOBS_FILENAME = 'handover-waiting.json'
"""The jobs of the handover beside it, which the server that wrote both never started.

It stands in for a handover that cannot be read. The server that takes the queue removes it
first, because it may start the jobs."""

_LOCK_WAIT_SECONDS: float = 2.0
"""How long a change of the state waits for another one, which takes a moment."""

HANDOVER_SUBMIT_FLAG = 'handover'
"""Key of a ``submit`` request whose client waits through a change of servers.

Only a job whose every submit carried it is handed over: the session of an older client
builds in process as soon as it loses the server, so its job runs before the server
exits. The same key marks the ``wait`` answer of a job that was handed over."""

SUBMIT_ID_FIELD = 'submit_id'
"""Key of a ``submit`` request that names the submit, the same for every time it is sent.

A client whose answer was lost sends it again, and the server that has answered it already,
or took the queue of the one that did, gives the same job."""

SUBMIT_FIRST_SENT_FIELD = 'submit_first_sent'
"""Key of a ``submit`` request that states, as ``time.time()``, when it was sent the first time.

A server knows the submits it answered for a limited time. One that is older than that and
that it does not know may have been answered and forgotten, so it is refused."""

REFUSE_SUBMIT_TOO_OLD = 'submit_too_old'
"""``reason`` of that refusal. The build may run or have run, so the client does not start it itself."""

REFUSE_HANDOVER = 'server_changing'
"""``reason`` of the refusal a submit gets between the handover and the exit."""

REASON_HANDOVER_VOID = 'handover_void'
"""``reason`` of the ``killed`` result of a job whose handover no server took in time, or could read.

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

A server that takes the jobs in the last moment hardly serves in time: the clients give
up first, and it has started for jobs it may not build."""

HANDOVER_TAKE_SECONDS: float = HANDOVER_WAIT_SECONDS - HANDOVER_TAKE_MARGIN_SECONDS
"""How long after it was written a handover may be taken. A later one is void."""

_FILE_MODE = 0o600


def handover_path() -> Path:
    """Return the path of the handover file, beside the socket and the registry."""
    return registry_dir() / HANDOVER_FILENAME


def read_handover() -> dict[str, Any] | None:
    """Return the content of the handover file, or ``None`` when there is none to read."""
    try:
        return _content(handover_path())
    except OSError:
        return None


class UnreadableHandover(Exception):
    """The handover file is there and gives no handover."""


def open_handover() -> dict[str, Any] | None:
    """Return the handover for the server that is to take it, or ``None`` when no file is there.

    Raises:
        UnreadableHandover: when the file cannot be opened, holds no JSON object, or is a link
            that leads nowhere. An old server handed jobs over, and nobody can tell which.
    """
    path = handover_path()
    try:
        content = _content(path)
    except OSError as exc:
        raise UnreadableHandover(f'{type(exc).__name__}: {exc}') from exc
    if content is None and os.path.lexists(path):
        raise UnreadableHandover('it gives no JSON object')
    return content


def look_at_handover() -> dict[str, Any]:
    """Return the handover for a session that must know whether there is one.

    Empty when there is none, or one of a shape that no server can take. A file that
    cannot be read right now may name a server that builds the jobs, so it is no missing
    one: the state is then :data:`STATE_UNREADABLE`.
    """
    try:
        return _content(handover_path()) or {}
    except OSError:
        return {'state': STATE_UNREADABLE}


def _content(path: Path) -> dict[str, Any] | None:
    """Return the JSON object in a file, or ``None`` when there is no file or no object in it.

    Raises:
        OSError: when the file is there and cannot be read.
    """
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError, NotADirectoryError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def note_taken_jobs(server: dict[str, Any], job_ids: Iterable[str]) -> None:
    """Write down which jobs a server has from the handover it is about to remove.

    Args:
        server: The identity of the server's process.
        job_ids: The jobs it builds.

    Raises:
        OSError: when it cannot be written. The handover then has to stay: it names the
            server and the jobs as well.
    """
    _write(registry_dir() / _TAKEN_JOBS_FILENAME, {'server': server, 'jobs': list(job_ids)})


def server_has_job(job_id: str) -> bool:
    """Return whether a living server took this job from a handover, so that it may still build it.

    Ask after :func:`look_at_handover` found nothing, because the note is written before the
    handover is removed. A note that cannot be read may name the job, so the answer is then
    ``True``.
    """
    try:
        note = _content(registry_dir() / _TAKEN_JOBS_FILENAME) or {}
    except OSError:
        return True
    server, jobs = note.get('server'), note.get('jobs')
    return isinstance(jobs, list) and job_id in jobs and isinstance(server, dict) and record_is_live(server)


def had_queued(handover: dict[str, Any], submit_id: str) -> bool:
    """Return whether the server that wrote this handover still had the job of a submit in its queue.

    ``False`` is also the answer for a submit that it does not name. Its build may have run
    in both cases.
    """
    rows, jobs = handover.get('answered_submits'), handover.get('jobs')
    queued = [job.get('job_id') for job in jobs if isinstance(job, dict)] if isinstance(jobs, list) else []
    return any(
        isinstance(row, dict) and row.get('submit_id') == submit_id and row.get('job_id') in queued
        for row in (rows if isinstance(rows, list) else [])
    )


def announce_handover(payload: dict[str, Any]) -> None:
    """Write the handover of a server that leaves, while no other process changes the file.

    The list of its jobs is written first (:func:`waiting_jobs`), so no handover is without
    one and none has the list of an earlier one beside it.

    Raises:
        OSError: when a file cannot be written, or another process does not finish its
            change. The caller then hands nothing over.
    """
    with _alone():
        _write(_waiting_jobs_path(), {'jobs': [job['job_id'] for job in payload['jobs']]})
        write_handover(payload)


def _waiting_jobs_path() -> Path:
    return registry_dir() / _WAITING_JOBS_FILENAME


def waiting_jobs() -> list[str]:
    """Return the jobs of a handover that cannot be read, which no server has started.

    Empty when that is not known. A job that is not named may have run: its record can say
    ``queued`` all the same, because a job starts also when its record cannot be written.
    """
    try:
        named = (_content(_waiting_jobs_path()) or {}).get('jobs')
    except OSError:
        return []
    return [str(job_id) for job_id in named] if isinstance(named, list) else []


def forget_waiting_jobs() -> bool:
    """Remove the list behind :func:`waiting_jobs`; return whether none is left."""
    try:
        _waiting_jobs_path().unlink(missing_ok=True)
    except OSError:
        return False
    return True


def write_handover(payload: dict[str, Any]) -> None:
    """Write the handover file in one step, readable by its owner alone.

    Raises:
        OSError: when the file cannot be written. The caller then hands nothing over.
    """
    _write(handover_path(), payload)


def _write(path: Path, payload: dict[str, Any]) -> None:
    atomic_write_file(path, json.dumps(payload, indent=2))
    if (path.stat().st_mode & 0o777) != _FILE_MODE:
        os.chmod(path, _FILE_MODE)


@contextlib.contextmanager
def _alone() -> Iterator[None]:
    """Keep every other change of the state out while the block runs.

    Raises:
        OSError: when the lock cannot be had within :data:`_LOCK_WAIT_SECONDS`.
    """
    descriptor = os.open(registry_dir() / _LOCK_FILENAME, os.O_CREAT | os.O_RDWR, _FILE_MODE)
    try:
        deadline = time.monotonic() + _LOCK_WAIT_SECONDS
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.01)
        yield
    finally:
        os.close(descriptor)


def _change_state(allowed: Callable[[dict[str, Any]], bool], after: str, **fields: Any) -> bool:
    """Bring the handover to its next state if it is ``allowed``; return whether it was and is written."""
    try:
        with _alone():
            payload = read_handover()
            if payload is None or not allowed(payload):
                return False
            write_handover({**payload, **fields, 'state': after})
    except OSError:
        return False
    return True


def mark_taken(server: dict[str, Any]) -> bool:
    """Offer the handover to no other server, and keep it announced; return whether that worked.

    Its age is checked before the write and again after it. A session that finds a queue
    nobody took, too old to be taken, may build at once, even when it cannot get the lock:
    a server that paused in between reads its own write as too late and takes nothing.

    Args:
        server: The identity of the process that takes it, for a session that waits for it.
    """
    return _change_state(may_be_taken, STATE_TAKEN, server=server) and _is_in_time(read_handover())


def mark_served(server: dict[str, Any]) -> bool:
    """Say that the server that took the queue builds its jobs; return whether it may.

    Said before the server answers anyone. ``False`` means that a session gave up first,
    or that it cannot be written: the server then builds none of the jobs.

    Args:
        server: The identity of the server's process, for a session that waits for it.
    """
    return _change_state(lambda found: found.get('state') == STATE_TAKEN, STATE_SERVED, server=server)


def void_handover() -> bool:
    """Offer the handover to no server any more; return whether none can take its jobs.

    For a server that sends the sessions to build jobs whose results it cannot store. The
    records of these jobs still say ``queued``, so a server that took them would build them a
    second time. A file that cannot be read now may be read later, so the answer is then
    ``False``.
    """
    _change_state(may_be_taken, STATE_VOID)
    found = look_at_handover()
    return found.get('state') != STATE_UNREADABLE and not may_be_taken(found)


def give_up_handover() -> dict[str, Any]:
    """Say that no server builds the jobs of the handover; return the handover as it is afterwards.

    For a session that waited for one of the jobs and whose time is over. It builds the job
    itself with the state :data:`STATE_VOID` and with no other. Any other state means that
    a server builds the job or may still say that it does. An empty answer means that there
    is no handover.

    The state is written under the lock. Where that is not possible, or a server has the
    jobs already, :func:`_as_it_counts` decides from what is there.
    """
    if not look_at_handover():
        return {}
    with contextlib.suppress(OSError), _alone():
        found = look_at_handover()
        if not found:
            return {}
        decided = found.get('state') in (STATE_SERVED, STATE_VOID, STATE_UNREADABLE)
        if not decided and _announced_until(found, time.time()) is None:
            void = {**found, 'state': STATE_VOID}
            write_handover(void)
            return void
    return _as_it_counts()


def _as_it_counts() -> dict[str, Any]:
    """Return the handover, with the state :data:`STATE_VOID` if no server can build its jobs any more.

    Needs no lock, because the file is read after the fact that decides:

    * The time to take the queue is over, and the file read then says that nobody took it.
      A server that writes later finds its own write too late (:func:`mark_taken`). A queue
      written after the time was read is a new one, whose own time is not over.
    * The process that has the queue is gone, and the file read then is still the one that
      names it. A server that hands its jobs on writes that before it ends.

    A file that cannot be read decides nothing.
    """
    now = time.time()
    found = look_at_handover()
    state = found.get('state')
    if not found or state == STATE_UNREADABLE:
        return found
    if state in (STATE_TAKEN, STATE_SERVED):
        server = found.get('server')
        if (isinstance(server, dict) and record_is_live(server)) or read_handover() != found:
            return found
    else:
        written = written_at(found)
        if written is not None and now < written + HANDOVER_WAIT_SECONDS:
            return found
    return {**found, 'state': STATE_VOID}


def clear_handover() -> bool:
    """Remove the handover file; return whether none is left and none comes back.

    The file is removed also when the lock cannot be had. Another process may have it then
    and be about to write the file again, so the answer is ``False``. The list of its jobs
    goes with it; one that stays says nothing without the handover. Whoever may start one of
    these jobs afterwards has to ask :func:`handover_remains`.
    """
    forget_waiting_jobs()
    try:
        with _alone():
            handover_path().unlink(missing_ok=True)
            return True
    except FileNotFoundError:
        return True  # the directory of the file and the lock does not exist
    except OSError:
        with contextlib.suppress(OSError):
            handover_path().unlink(missing_ok=True)
        return False


def handover_remains() -> bool:
    """Return whether a later server may still find the handover or the list of its jobs.

    Either says that nobody started the jobs. When it cannot be told, the answer is ``True``.
    """
    for path in (handover_path(), _waiting_jobs_path()):
        try:
            path.lstat()
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return True
        return True
    return False


def written_at(payload: dict[str, Any] | None) -> float | None:
    """Return when a queue was handed over, taken since or not, or ``None`` for anything else."""
    if not isinstance(payload, dict) or payload.get('state') not in (STATE_HANDED_OVER, STATE_TAKEN, STATE_SERVED):
        return None
    written = payload.get('written_epoch')
    if isinstance(written, bool) or not isinstance(written, (int, float)):
        return None
    return float(written)


def may_be_taken(payload: dict[str, Any] | None, now: float | None = None) -> bool:
    """Return whether a new server may still take the jobs of this handover."""
    return payload is not None and payload.get('state') == STATE_HANDED_OVER and _is_in_time(payload, now)


def _is_in_time(payload: dict[str, Any] | None, now: float | None = None) -> bool:
    """Return whether this handover, taken or not, is young enough to be taken."""
    written = written_at(payload)
    if written is None:
        return False
    age = (time.time() if now is None else now) - written
    return 0 <= age <= HANDOVER_TAKE_SECONDS


def announced_until(now: float | None = None) -> float | None:
    """Return until when a client waits for the new server, or ``None`` when none is announced.

    The time is in epoch seconds. ``None`` means that no handover was written, or that
    its time has passed: the client then behaves as with a server that is only down.
    """
    return _announced_until(read_handover(), time.time() if now is None else now)


def _announced_until(payload: dict[str, Any] | None, now: float) -> float | None:
    """Return until when this handover is announced, or ``None`` when it is not at ``now``."""
    written = written_at(payload)
    if written is None:
        return None
    deadline = written + HANDOVER_WAIT_SECONDS
    return deadline if written <= now < deadline else None
