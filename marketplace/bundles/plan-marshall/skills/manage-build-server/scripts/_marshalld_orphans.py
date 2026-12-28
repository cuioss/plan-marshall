#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""End the builds that a killed build server left behind.

A build runs in a process group of its own, so it outlives a server that is killed
(``SIGKILL``) or crashes. The server records the process of every job it starts
(:data:`PROCESS_FIELD` of the job's journal record: the pid of the group's leader and
when that process started). Whoever finds the server gone — ``stop`` and ``upgrade``
after their ``SIGKILL``, and a server that starts — calls
:func:`end_builds_left_behind`, which ends the groups of the jobs that have no end state.

A group is ended only when the recorded pid AND the recorded start time both match a
live process that leads its own group. In every other case nothing is signalled and the
job is returned with the reason, for the caller to name in the log: a pid is given to
another program once its owner is gone, and ending that program would be worse than a
build that runs on.

A build that runs in process beside the server has no job record and is never touched.
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from _build_directory_state import PID_STARTED_FIELD, pid_alive, process_start
from _build_server_protocol import TERMINAL_STATUSES

PROCESS_FIELD = 'process'
"""Field of a job record: ``{pid, pid_started}`` of the leader of the job's process group."""

GROUP_GRACE_SECONDS: float = 6.0
"""Seconds between the ``SIGTERM`` and the ``SIGKILL`` a left-behind group gets.

It is the grace a stopping server gives its jobs: above the build wrapper's own grace, so
the wrapper has ended a build that ignores ``SIGTERM`` before it is killed itself."""

_GROUP_POLL_SECONDS = 0.05

_STATUS_RUNNING = 'running'

DOUBT_NOT_RECORDED = 'process_not_recorded'
"""The job ran and its record names no process."""

DOUBT_START_UNKNOWN = 'start_time_unknown'
"""The record or the system states no start time, so the pid alone would decide."""

DOUBT_PID_REUSED = 'pid_reused'
"""The process of the recorded pid started at another time: it is another program."""

DOUBT_NOT_GROUP_LEADER = 'not_group_leader'
"""The process of the recorded pid does not lead a group of its own."""

DOUBT_LEADER_GONE = 'leader_gone'
"""The recorded process has ended and its group still has members: nothing tells whose they are."""


@dataclass(frozen=True)
class LeftBuilds:
    """What :func:`end_builds_left_behind` did.

    Attributes:
        ended: The ids of the jobs whose process group was ended, oldest first.
        doubted: ``{job_id: reason}`` of the jobs that may still run and were not touched.
    """

    ended: list[str] = field(default_factory=list)
    doubted: dict[str, str] = field(default_factory=dict)


def _open_records(journal_dir: Path) -> list[dict[str, Any]]:
    """Return the job records without an end state, oldest first; an unreadable one is passed over."""
    try:
        paths = list(journal_dir.glob('*.json'))
    except OSError:
        return []
    records: list[dict[str, Any]] = []
    for path in paths:
        try:
            entry = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not isinstance(entry, dict) or not isinstance(entry.get('job_id'), str):
            continue
        if entry.get('status') not in TERMINAL_STATUSES:
            records.append(entry)
    return sorted(records, key=lambda entry: float(entry.get('created_epoch') or 0.0))


def _group_of(entry: dict[str, Any]) -> tuple[int | None, str]:
    """Return the process group to end for one open job, or ``None`` with the doubt.

    Both are empty for a job that needs nothing: it never started, or its whole group is gone.
    """
    process = entry.get(PROCESS_FIELD)
    if not isinstance(process, dict):
        return None, DOUBT_NOT_RECORDED if entry.get('status') == _STATUS_RUNNING else ''
    pid = process.get('pid')
    if not isinstance(pid, int) or pid <= 0:
        return None, ''
    if not pid_alive(pid):
        return None, '' if _group_is_empty(pid) else DOUBT_LEADER_GONE
    recorded = process.get(PID_STARTED_FIELD)
    started = process_start(pid)
    if isinstance(recorded, bool) or not isinstance(recorded, int) or started is None:
        return None, DOUBT_START_UNKNOWN
    if started != recorded:
        return None, DOUBT_PID_REUSED
    try:
        leads = os.getpgid(pid) == pid
    except OSError:
        return None, ''
    return (pid, '') if leads else (None, DOUBT_NOT_GROUP_LEADER)


def _signal_group(pgid: int, signum: int) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, signum)


def _group_is_empty(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except (ProcessLookupError, PermissionError):
        return True
    return False


def end_builds_left_behind(journal_dir: Path, grace: float | None = None) -> LeftBuilds:
    """End the process groups of the jobs that have no end state, and say which.

    Each group gets ``SIGTERM`` and, when it is not empty after ``grace`` seconds,
    ``SIGKILL``. A group that still has a member keeps its id, so the second signal
    cannot reach another program. The records are not changed: the server that starts
    next gives the jobs their ``killed`` state.

    Args:
        journal_dir: The directory of the job records.
        grace: Seconds between the two signals; :data:`GROUP_GRACE_SECONDS` when not given.

    Returns:
        The jobs that were ended and those that were left alone in doubt.
    """
    if not hasattr(os, 'killpg'):
        return LeftBuilds()
    groups: dict[str, int] = {}
    doubted: dict[str, str] = {}
    for entry in _open_records(journal_dir):
        pgid, doubt = _group_of(entry)
        if pgid is not None:
            groups[entry['job_id']] = pgid
        elif doubt:
            doubted[entry['job_id']] = doubt
    for pgid in groups.values():
        _signal_group(pgid, signal.SIGTERM)
    deadline = time.monotonic() + (GROUP_GRACE_SECONDS if grace is None else grace)
    while time.monotonic() < deadline and not all(_group_is_empty(pgid) for pgid in groups.values()):
        time.sleep(_GROUP_POLL_SECONDS)
    for pgid in groups.values():
        if not _group_is_empty(pgid):
            _signal_group(pgid, signal.SIGKILL)
    return LeftBuilds(ended=list(groups), doubted=doubted)
