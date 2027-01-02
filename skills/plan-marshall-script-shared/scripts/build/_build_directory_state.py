#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared reader for the builds of this machine, and the run-alone rule over them.

The machine-global ``build-queue.json`` (see ``manage-locks/build_queue``) records
which build is writing which project directory right now, which builds wait, and
which jobs the build server runs and holds queued. TWO very different processes
decide from it whether a build may start:

* the build wrapper, which takes and releases the per-directory lock
  (``_build_queue_slot.directory_lock`` → ``build_queue.run_directory_acquire``),
  and
* the ``marshalld`` daemon, which consults it at admission so it never spends a
  machine slot on a child that would then wait for the directory.

Two copies of the field names, the liveness rule or the run-alone rule is one copy
too many: a change to either would silently desynchronise admission from the lock —
the daemon admitting a job beside a build that must run alone, or the wrapper
waiting on a directory the daemon considers free. This module is the ONE
implementation both import:

* :func:`machine_builds` lists every build that runs or waits on the machine, on
  either route, each exactly once;
* :func:`lone_block` is the rule of a build that asked to run alone
  (``--no-parallel``).

It is a pure reader plus predicates: no writes, no I/O beyond reading a state the
caller hands in. Liveness is by PROCESS — a plan-less lane build (``NO_PLAN``) has no
plan directory, so a plan-anchored check would declare a running build dead. A record
names its process by pid and by the time that process started, and both decide
(:func:`record_is_live`): a pid alone is given to another process once its owner is
gone.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DIRECTORY_LOCKS_FIELD = 'directory_locks'
"""Top-level ``build-queue.json`` field: ``{canonical_directory: holder record}``.

A holder record is ``{plan_id, command, pid, pid_started, acquired_at, ticket, job_id,
no_parallel, notation, variant, build_timeout_seconds}``. ``job_id`` is the server job
whose child holds the directory, and the empty string for a build that runs in process;
a record WITHOUT the key was written by an install that does not state it. ``notation``,
``variant`` and ``build_timeout_seconds`` name the build tool, the working directory and
environment the build's durations are kept under, and the build's own timeout; no rule
reads them, only the view of the queue does.
"""

DIRECTORY_WAITERS_FIELD = 'directory_waiters'
"""Top-level ``build-queue.json`` field: the FIFO list of builds waiting to start.

A waiter record is ``{directory, ticket, plan_id, command, pid, pid_started, ts, job_id,
no_parallel, notation, variant, build_timeout_seconds}``.
"""

SERVER_JOBS_FIELD = 'server_jobs'
"""Top-level ``build-queue.json`` field: the jobs the build server runs or holds queued.

A job record is ``{job_id, state, directory, plan_id, command, pid, pid_started, ts,
acquired_at, no_parallel}``. ``pid`` is the DAEMON's: a daemon that is
gone neither runs nor will start a job, so its records count for nothing. A child
that outlived it still holds its directory under its own pid and is counted there.
"""

PID_STARTED_FIELD = 'pid_started'
"""Record field: when the process named by ``pid`` started (:func:`process_start`).

Holder, waiter and job records state it, and so do the slot entries (``active`` /
``waiting``) beside their ``pid``. A record without it was written by an install that
does not state it, or on a system that offers no start time, and is judged by its pid
alone (:func:`record_is_live`).
"""

SERVER_JOB_RUNNING = 'running'
"""``state`` of a server job that was admitted; any other value is a queued job."""

WAITER_CEILING_SECONDS = 7200
"""Age past which a queued WAITER counts as abandoned.

A waiter's own wait bound is 30 minutes (``_DIRECTORY_WAIT_SECONDS``), so nothing
legitimately queues for two hours, and a stuck waiter blocks everyone behind it.
"""

WAITS_FOR_SLOT = 'slot'
"""``waiting_reason``: every slot is taken that the build could run in."""

WAITS_FOR_DIRECTORY = 'directory'
"""``waiting_reason``: another build holds, or is ahead for, the build's directory."""

WAITS_FOR_NO_PARALLEL = 'no_parallel'
"""``waiting_reason``: a build that runs alone on the machine runs, or is ahead."""

WAITS_TO_RUN_ALONE = 'run_alone'
"""``waiting_reason``: this build runs alone, and an ordinary build runs or is ahead."""


def is_zombie(pid: Any) -> bool:
    """Return whether ``pid`` is an unreaped zombie (Linux ``/proc``), else False.

    ``os.kill(pid, 0)`` SUCCEEDS for a process that has exited but has not been
    reaped by its parent, and a build child the daemon killed can stay unreaped for
    a while. Counting that as a live holder would block its directory for as long
    as the corpse lives. Where ``/proc`` is unavailable (macOS) there is no portable
    probe and the caller's signal test alone decides.
    """
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    try:
        stat = Path(f'/proc/{pid}/stat').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False
    # Field 3 is the process state; the comm field (2) may contain spaces and
    # parentheses, so the state is read after the LAST ')' of the comm field.
    _, _, tail = stat.rpartition(')')
    state = tail.strip().split(' ', 1)[0] if tail.strip() else ''
    return state == 'Z'


def pid_alive(pid: Any) -> bool:
    """Return whether ``pid`` names a live, non-zombie process.

    Never guesses and never raises:

    * a malformed pid is NOT alive — a corrupt record must be reclaimable rather
      than wedging a directory forever;
    * ``ProcessLookupError`` means gone;
    * ``PermissionError`` means the process exists (another user owns it);
    * any OTHER errno (``ENOSYS`` under a seccomp filter, ``EINVAL``, …) means the
      probe could not answer, and it fails toward ALIVE: letting a second build
      into a directory a live build may be writing is the hazard this lock exists
      to prevent, whereas a stale record has an explicit escape
      (``build_queue directory clear``).
    """
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return not is_zombie(pid)
    except OSError:
        return True
    return not is_zombie(pid)


def process_start(pid: Any) -> int | None:
    """Return when the process ``pid`` started, as the system counts it, or ``None``.

    Linux states it as field 22 of ``/proc/<pid>/stat``, in clock ticks since boot. The
    fields are read after the LAST ``)``, because the name of the program (field 2) may
    hold blanks and parentheses. ``None`` means the system offers no such value to the
    standard library (macOS), or the process cannot be read.
    """
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return None
    try:
        stat = Path(f'/proc/{pid}/stat').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None
    fields = stat.rpartition(')')[2].split()
    # ``fields[0]`` is field 3 (the state), so field 22 is ``fields[19]``.
    if len(fields) < 20 or not fields[19].isdigit():
        return None
    return int(fields[19])


def process_identity(pid: Any) -> dict[str, int]:
    """Return what a record states about the process that writes it.

    ``pid_started`` (:data:`PID_STARTED_FIELD`) is left out where :func:`process_start`
    has no answer, and the record is then judged by its pid alone.
    """
    identity = {'pid': pid if isinstance(pid, int) and not isinstance(pid, bool) else 0}
    started = process_start(pid)
    if started is not None:
        identity[PID_STARTED_FIELD] = started
    return identity


def record_is_live(record: dict[str, Any]) -> bool:
    """Return whether the process that wrote ``record`` still lives.

    The pid must name a live process (:func:`pid_alive`). A pid is given to another
    process once its owner is gone, so a record that states when its process started
    counts only while the process of that pid started then. A record that states no
    start time, and a process whose start time cannot be read, are judged by the pid
    alone.
    """
    pid = record.get('pid')
    if not pid_alive(pid):
        return False
    recorded = record.get(PID_STARTED_FIELD)
    if isinstance(recorded, bool) or not isinstance(recorded, int):
        return True
    started = process_start(pid)
    return started is None or started == recorded


def directory_locks(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the directory-holder map, dropping records that are not mappings."""
    raw = state.get(DIRECTORY_LOCKS_FIELD)
    if not isinstance(raw, dict):
        return {}
    return {str(key): value for key, value in raw.items() if isinstance(value, dict)}


def directory_waiters(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the FIFO waiter list, dropping records missing a ticket or directory.

    The admission scan keys on both, so a record missing either would raise inside
    the read-modify-write and take every acquire down with it. Junk is DROPPED, in
    the same fail-open-to-reclaim direction the dead-holder prune takes.
    """
    raw = state.get(DIRECTORY_WAITERS_FIELD)
    if not isinstance(raw, list):
        return []
    return [
        entry
        for entry in raw
        if isinstance(entry, dict) and isinstance(entry.get('ticket'), str) and isinstance(entry.get('directory'), str)
    ]


def held_directories(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return ``{directory: holder}`` for the directories a LIVE holder occupies.

    The single answer to "which directories are held right now", shared by the
    daemon's admission check and by anything else that must not enter a held
    directory. A record whose process is gone (:func:`record_is_live`) is not held.
    """
    return {directory: holder for directory, holder in directory_locks(state).items() if record_is_live(holder)}


def waiter_is_live(waiter: dict[str, Any], now: float) -> bool:
    """Return whether a queued waiter may still hold its place.

    Two ways to lose it: the owning process is gone (:func:`record_is_live`), or the
    record has outlived :data:`WAITER_CEILING_SECONDS`. The second is the backstop
    for a record that states no start time and whose pid was given to an unrelated
    process: without it a single leaked waiter would hold back every caller behind it.
    """
    if not record_is_live(waiter):
        return False
    queued_at = waiter.get('ts')
    if not isinstance(queued_at, (int, float)):
        return True
    return (now - float(queued_at)) <= WAITER_CEILING_SECONDS


def server_jobs(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the job records of a LIVE daemon, dropping records with no job id."""
    raw = state.get(SERVER_JOBS_FIELD)
    if not isinstance(raw, list):
        return []
    return [
        entry
        for entry in raw
        if isinstance(entry, dict)
        and isinstance(entry.get('job_id'), str)
        and entry['job_id']
        and record_is_live(entry)
    ]


def slot_of(state: dict[str, Any], ticket: str) -> tuple[bool, float | None]:
    """Return whether a build waits for its slot, and since when it waits for it or has it.

    A build of a plan takes its directory first and its slot second, the child of a server
    job included, so its lock record alone does not say whether it runs. The slot entry
    carries the ticket of the lock record as its ``token``. A build that needs no slot has
    no entry.

    Args:
        state: The content of ``build-queue.json``.
        ticket: The ticket of the build's lock record.
    """

    def entry_in(name: str) -> dict[str, Any] | None:
        entries = state.get(name)
        found = entries if isinstance(entries, list) else []
        return next((entry for entry in found if isinstance(entry, dict) and entry.get('token') == ticket), None)

    if not ticket:
        return False, None
    waiting = entry_in('waiting')
    since = (entry_in('active') or {}).get('active_since') if waiting is None else waiting.get('ts')
    if isinstance(since, bool) or not isinstance(since, (int, float)):
        since = None
    return waiting is not None, None if since is None else float(since)


def slots_of_unlisted_builds(state: dict[str, Any]) -> int:
    """Return how many slots are taken by builds that no live lock record names.

    The build of an install that does not state the ticket in its slot entry is one of
    them: its lock record does not tell that it has a slot.
    """
    tickets = [holder.get('ticket') for holder in held_directories(state).values()]
    entries = state.get('active')
    return sum(
        isinstance(entry, dict) and entry.get('token') not in tickets
        for entry in (entries if isinstance(entries, list) else [])
    )


def child_record(state: dict[str, Any], job_id: str, now: float) -> tuple[dict[str, Any] | None, bool]:
    """Return the lock record of a server job's child, and whether it holds its directory.

    The record is ``None`` for a job whose child has not asked for its directory yet.
    """
    waiting = (waiter for waiter in directory_waiters(state) if waiter_is_live(waiter, now))
    for records, holds in ((held_directories(state).values(), True), (waiting, False)):
        for record in records:
            if str(record.get('job_id')) == job_id:
                return record, holds
    return None, False


# ---------------------------------------------------------------------------
# The builds of the machine, and the run-alone rule
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MachineBuild:
    """One build that runs or waits on this machine, on either route.

    Attributes:
        build_id: The server job id, or the lock ticket of an in-process build.
        directory: The canonical directory the build writes.
        running: Whether it runs; otherwise it waits to start.
        no_parallel: Whether it runs alone on the machine.
        arrival: When it asked to run, in epoch seconds: one order for both routes.
        in_process: Whether it runs outside the build server.
        record: The stored record, for the identity a report names.
    """

    build_id: str
    directory: str
    running: bool
    no_parallel: bool = False
    arrival: float = 0.0
    in_process: bool = False
    record: dict[str, Any] = field(default_factory=dict)


def build_of_record(record: dict[str, Any], directory: str, *, running: bool, in_process: bool) -> MachineBuild:
    """Return the :class:`MachineBuild` a stored holder, waiter or job record describes.

    A lock record is identified by its ticket even when it names a job: a daemon that
    does not tell its children apart marks them all with one value.
    """
    arrival = record.get('ts')
    return MachineBuild(
        build_id=str(record.get('ticket') or record.get('job_id') or directory),
        directory=directory,
        running=running,
        no_parallel=record.get('no_parallel') is True,
        arrival=float(arrival) if isinstance(arrival, (int, float)) else 0.0,
        in_process=in_process,
        record=record,
    )


def machine_builds(state: dict[str, Any], now: float) -> list[MachineBuild]:
    """Return every live build of the machine, each exactly once.

    The child of a server job takes the per-directory lock itself, so one build can
    have two records. It is counted as the server job: by its ``job_id``, and for a
    record that states none by the directory a running job writes.
    """
    held = held_directories(state)
    child_ids = {str(holder.get('job_id')) for holder in held.values()}
    builds = [
        build_of_record(
            job,
            str(job.get('directory', '')),
            # A child that holds its directory runs, whatever the record says.
            running=job.get('state') == SERVER_JOB_RUNNING or job['job_id'] in child_ids,
            in_process=False,
        )
        for job in server_jobs(state)
    ]
    job_ids = {build.build_id for build in builds}
    job_directories = {build.directory for build in builds if build.running}

    def is_child(record: dict[str, Any], directory: str) -> bool:
        if 'job_id' not in record:
            return directory in job_directories
        return str(record['job_id']) in job_ids

    waiting = [(waiter['directory'], waiter) for waiter in directory_waiters(state) if waiter_is_live(waiter, now)]
    for records, running in ((list(held.items()), True), (waiting, False)):
        builds.extend(
            build_of_record(record, directory, running=running, in_process=not record.get('job_id'))
            for directory, record in records
            if not is_child(record, directory)
        )
    return builds


def lone_block(build: MachineBuild, builds: Iterable[MachineBuild]) -> MachineBuild | None:
    """Return the build that keeps ``build`` from starting under the run-alone rule.

    A build that runs alone starts only when no other build runs, and no other build
    starts while it runs. Waiting builds go in arrival order around it: an earlier one
    goes first and a later one stays behind, so ordinary builds that keep arriving can
    never hold it back. Two ordinary builds never block each other here.

    Args:
        build: The waiting build that is asked about.
        builds: The builds of the machine; an entry for ``build`` itself is ignored.

    Returns:
        A running build that blocks it, else the earliest waiting one, else ``None``.
    """
    ahead: MachineBuild | None = None
    for other in builds:
        if other.build_id == build.build_id or not (other.no_parallel or build.no_parallel):
            continue
        if other.running:
            return other
        if other.arrival < build.arrival and (ahead is None or other.arrival < ahead.arrival):
            ahead = other
    return ahead


def lone_reason(blocker: MachineBuild) -> str:
    """Return the ``waiting_reason`` for a build that :func:`lone_block` holds back."""
    return WAITS_FOR_NO_PARALLEL if blocker.no_parallel else WAITS_TO_RUN_ALONE
