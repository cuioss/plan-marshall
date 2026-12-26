#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The builds of this machine with their expected starts and ends.

The daemon describes each build as a :class:`ViewedBuild` and :func:`queue_rows`
turns them into the rows of the ``queue`` reply. The replies about one job take their
times from the same rows, so a job has one expected end wherever it is asked for.

The expected times come from :func:`project`, which plays the queue forward: it copies
the scheduler and lets the COPY admit, so the order is the scheduler's own admission
rule and not a second statement of it. Nothing here admits, reorders or ends a job.

A build without an estimate, or past it, has no expected end. The queue is played forward
until such an end could change which build starts next; what starts from there on depends
on it and gets no time. The latest end comes from the same play over the timeout bounds:
it is the end if every listed build uses its whole timeout, and never an estimate.

Usage:
    from _marshalld_queue_view import ViewedBuild, queue_rows

    rows = queue_rows(scheduler, outside, builds, time.time())
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from _build_directory_state import WAITS_FOR_DIRECTORY, MachineBuild, lone_block, lone_reason
from _build_server_protocol import NOT_AVAILABLE, STATUS_QUEUED, STATUS_RUNNING
from _machine_config import report_safe
from _marshalld_history import Estimate
from _marshalld_scheduler import Scheduler

ROUTE_SERVER = 'server'
"""``route`` of a build that is a job of this daemon."""

ROUTE_IN_PROCESS = 'in_process'
"""``route`` of a build that runs outside this daemon, known from its lock record."""


def seconds_of(value: Any) -> float | None:
    """Return a stored number of seconds, or ``None`` for a value that is none."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return None
    return float(value)


@dataclass(frozen=True)
class ViewedBuild:
    """One build with what its row states and what its times are made from.

    Attributes:
        build: The build as the admission rules see it.
        route: :data:`ROUTE_SERVER` or :data:`ROUTE_IN_PROCESS`.
        repository: The canonical root of its repository.
        command: Its command arguments.
        no_parallel: Whether it runs alone, or ``unknown`` for a record that does not say.
        elapsed: Seconds it has run; ``0`` while it waits.
        waited: Seconds it waited before it started, or so far; ``None`` when not recorded.
        estimate: Its expected duration, or ``None`` without a history.
        bound: Its timeout bound in seconds, counted from its start, or ``None``.
        waiting_on: What it waits for; empty when it runs or nothing holds it back.
        waiting_reason: Why it waits, one of the ``WAITS_*`` values, or empty. An
            in-process build that holds its directory and waits for a slot has one
            although ``build`` counts as running: the admission rules see a holder.
    """

    build: MachineBuild
    route: str
    repository: str
    command: str
    no_parallel: bool | str
    elapsed: float = 0.0
    waited: float | None = None
    estimate: Estimate | None = None
    bound: float | None = None
    waiting_on: str = ''
    waiting_reason: str = ''

    @property
    def runs(self) -> bool:
        """Whether the build itself runs, and does not only hold its directory."""
        return self.build.running and not self.waiting_reason

    @property
    def _holds_only(self) -> bool:
        """Whether it holds its directory and waits for a slot, for an unknown time."""
        return self.build.running and not self.runs

    @property
    def remaining(self) -> float | None:
        """Seconds the build still needs, or ``None`` when nothing tells its end."""
        if self._holds_only or self.estimate is None or self.elapsed >= self.estimate.seconds:
            return None
        return self.estimate.seconds - self.elapsed

    @property
    def overdue(self) -> bool:
        """Whether the build has run for as long as was expected, or longer."""
        return self.runs and self.estimate is not None and self.remaining is None

    @property
    def latest_remaining(self) -> float:
        """Seconds until the bound ends the build; infinite when nothing tells it."""
        if self._holds_only or self.bound is None:
            return math.inf
        return max(0.0, self.bound - self.elapsed)


@dataclass(frozen=True)
class Span:
    """When a build starts and ends in a projection, in seconds from now."""

    position: int
    start: float
    end: float


def project(scheduler: Scheduler, outside: Sequence[MachineBuild], durations: dict[str, float]) -> dict[str, Span]:
    """Play the queue forward and return the span of every build whose start is certain.

    A build with an infinite duration ends at an unknown time. Which build starts next is
    asked twice, as if none of those had ended and as if all had. Every build that runs
    can only hold others back, so when both answers agree the start does not depend on
    them; where they differ, the play stops and the builds left over get no span.

    Args:
        scheduler: The scheduler in its present state. It is copied and not changed.
        outside: The builds that are not jobs of ``scheduler``, running and waiting.
        durations: Seconds each build still needs from now or from its start, by build
            id; infinite for a build whose end is not known.
    """
    ahead = scheduler.copy()
    running = {build.build_id: build for build in outside if build.running}
    waiting = {build.build_id: build for build in outside if not build.running}
    spans: dict[str, Span] = {}
    ends: list[tuple[float, int, str]] = []
    open_ended: set[str] = set()

    def start(build_id: str, at: float) -> None:
        span = Span(position=len(spans), start=at, end=at + durations[build_id])
        spans[build_id] = span
        if math.isfinite(span.end):
            heapq.heappush(ends, (span.end, span.position, build_id))
        else:
            open_ended.add(build_id)

    def admit(jobs: Scheduler, beside: dict[str, MachineBuild]) -> str | None:
        """Return the build that starts next; a job of ``jobs`` is admitted there."""
        others = [*beside.values(), *waiting.values()]
        entry = jobs.admit_next({build.directory for build in beside.values()}, others)
        if entry is not None:
            return entry.job_id
        builds = [*others, *(job.as_build() for job in jobs.entries())]
        for build in waiting.values():
            taken = any(other.running and other.directory == build.directory for other in builds)
            if not taken and lone_block(build, builds) is None:
                return build.build_id
        return None

    def admit_without_open_ended() -> str | None:
        jobs = ahead.copy()
        for build_id in open_ended:
            jobs.complete(build_id)
        return admit(jobs, {key: build for key, build in running.items() if key not in open_ended})

    for build_id in [*(entry.job_id for entry in ahead.entries() if entry.admitted_at), *running]:
        start(build_id, 0.0)
    now = 0.0
    while True:
        while True:
            without = admit_without_open_ended() if open_ended else None
            chosen = admit(ahead, running)
            if open_ended and chosen != without:
                return spans
            if chosen is None:
                break
            if chosen in waiting:
                running[chosen] = replace(waiting.pop(chosen), running=True)
            start(chosen, now)
        if not ends:
            return spans
        now, _, ended = heapq.heappop(ends)
        running.pop(ended, None)
        ahead.complete(ended)


def outside_wait_cause(
    build: MachineBuild, builds: Sequence[MachineBuild], name: Callable[[MachineBuild], str]
) -> tuple[str, str]:
    """Return what a waiting in-process build waits for and why.

    Args:
        build: The waiting build.
        builds: Every build of the machine, waiting ones in the order of their arrival.
        name: Returns how a build is named in a reply.
    """
    blocker = lone_block(build, builds)
    if blocker is not None:
        return name(blocker), lone_reason(blocker)
    same = [other for other in builds if other.directory == build.directory]
    holder = next((other for other in same if other.running), None)
    if holder is None and same and same[0].build_id != build.build_id:
        holder = same[0]
    return (name(holder), WAITS_FOR_DIRECTORY) if holder is not None else ('', '')


def queue_rows(
    scheduler: Scheduler, outside: Sequence[MachineBuild], builds: Sequence[ViewedBuild], now: float
) -> list[dict[str, Any]]:
    """Return one row per build: the running ones first, then the rest as they will start.

    The order of the rest takes a build whose end is not known as ending at once, so that
    every build has a place. A projection that fails costs the times of the waiting
    builds and no row.

    Args:
        scheduler: The scheduler that holds the jobs among ``builds``.
        outside: The builds among ``builds`` that are not its jobs.
        builds: Every build to list.
        now: The present time in epoch seconds, which the clock times are counted from.
    """

    def spans(duration: Callable[[ViewedBuild], float]) -> dict[str, Span]:
        return project(scheduler, outside, {viewed.build.build_id: duration(viewed) for viewed in builds})

    never = Span(position=len(builds), start=math.inf, end=math.inf)
    try:
        expected = spans(lambda viewed: math.inf if viewed.remaining is None else viewed.remaining)
        order = spans(lambda viewed: viewed.remaining or 0.0)
        latest = spans(lambda viewed: viewed.latest_remaining)
    except Exception:  # the times are a convenience, never a reason to fail a request
        expected = order = latest = {}

    def place(viewed: ViewedBuild) -> tuple[bool, float]:
        if viewed.runs:
            return False, -viewed.elapsed
        return True, order.get(viewed.build.build_id, never).position

    rows = []
    for viewed in sorted(builds, key=place):
        build_id = viewed.build.build_id
        if viewed.runs:
            end = math.inf if viewed.remaining is None else viewed.remaining
            span, limit = Span(position=0, start=-viewed.elapsed, end=end), viewed.latest_remaining
        elif viewed.build.running:  # it holds its directory, and no rule here gives it a slot
            span, limit = never, math.inf
        else:
            span, limit = expected.get(build_id, never), latest.get(build_id, never).end
        rows.append(_row(viewed, span, limit, now))
    return rows


def _row(viewed: ViewedBuild, span: Span, limit: float, now: float) -> dict[str, Any]:
    """Return the row of one build, every text in it safe to print."""
    record, running, estimate = viewed.build.record, viewed.runs, viewed.estimate
    row = {
        'job_id': str(record.get('job_id') or ''),
        'state': STATUS_RUNNING if running else STATUS_QUEUED,
        'route': viewed.route,
        'repository': viewed.repository,
        'worktree': viewed.build.directory,
        'plan_id': str(record.get('plan_id') or ''),
        'pid': record.get('pid') or '',
        'command': viewed.command,
        'no_parallel': viewed.no_parallel,
        'elapsed': int(viewed.elapsed),
        'queued_seconds': NOT_AVAILABLE if viewed.waited is None else int(viewed.waited),
        'waiting_on': viewed.waiting_on,
        'waiting_reason': viewed.waiting_reason,
        'estimate_seconds': NOT_AVAILABLE if estimate is None else round(estimate.seconds),
        'samples': 0 if estimate is None else estimate.samples,
        'eta': math.ceil(viewed.remaining) if running and viewed.remaining is not None else NOT_AVAILABLE,
        'overdue': viewed.overdue,
        **_time('expected_start', span.start, now),
        **_time('expected_end', span.end, now),
        **_time('latest_end', limit, now),
    }
    return {name: report_safe(value) for name, value in row.items()}


def _time(name: str, seconds: float, now: float) -> dict[str, Any]:
    """Return a time as seconds from now and as local clock time, or as not available."""
    try:
        if math.isfinite(seconds):
            whole = math.ceil(seconds)
            at = datetime.fromtimestamp(now + whole).strftime('%Y-%m-%d %H:%M:%S')
            return {f'{name}_seconds': whole, f'{name}_at': at}
    except (OverflowError, ValueError, OSError):  # a stored bound beyond the calendar
        pass
    return {f'{name}_seconds': NOT_AVAILABLE, f'{name}_at': NOT_AVAILABLE}


def lone_build_state(rows: Sequence[dict[str, Any]]) -> tuple[str, dict[str, Any] | None]:
    """Return where the first build that runs alone stands, with its row.

    The state is ``running``, ``next`` when no build starts before it, ``waiting`` when
    one does, or ``none`` without such a build.
    """
    flagged = next((row for row in rows if row['no_parallel'] is True), None)
    if flagged is None:
        return 'none', None
    if flagged['state'] == STATUS_RUNNING:
        return 'running', flagged
    first = next(row for row in rows if row['state'] != STATUS_RUNNING)
    return ('next' if first is flagged else 'waiting'), flagged
