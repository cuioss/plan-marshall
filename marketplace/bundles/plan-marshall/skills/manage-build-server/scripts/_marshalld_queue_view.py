#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The builds of this machine with their expected starts and ends.

The daemon describes each build as a :class:`ViewedBuild` and :func:`queue_rows`
turns them into the rows of the ``queue`` reply. The replies about one job take their
times from the same rows, so a job has one expected end wherever it is asked for.

The expected times come from :func:`project`, which plays the queue forward: it copies
the scheduler and lets the COPY admit, so the order is the scheduler's own admission
rule and not a second statement of it. Nothing here admits, reorders or ends a job.

A build without an estimate, or past it, has no expected end. The queue is therefore
played twice, once as if such builds ended at once and once as if they never did, and a
time is stated only when both agree: then it does not depend on them. The latest end is
a third pass over the timeout bounds. It is a limit and never stands in for an estimate.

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

JOB_TIME_FIELDS = (
    'eta',
    'expected_start_seconds',
    'expected_start_at',
    'expected_end_seconds',
    'expected_end_at',
    'latest_end_seconds',
    'latest_end_at',
)
"""The fields of a row that state a time, for a reply about one job."""

_SAME_TIME_SECONDS = 0.5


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
        waiting_reason: Why it waits, one of the ``WAITS_*`` values, or empty.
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
    def remaining(self) -> float | None:
        """Seconds the build still needs, or ``None`` without an estimate or past it."""
        if self.estimate is None or self.elapsed >= self.estimate.seconds:
            return None
        return self.estimate.seconds - self.elapsed

    @property
    def overdue(self) -> bool:
        """Whether the build has run for as long as was expected, or longer."""
        return self.build.running and self.estimate is not None and self.remaining is None

    @property
    def latest_remaining(self) -> float:
        """Seconds until the bound ends the build; infinite when no bound is known."""
        return math.inf if self.bound is None else max(0.0, self.bound - self.elapsed)


@dataclass(frozen=True)
class Span:
    """When a build starts and ends in a projection, in seconds from now."""

    position: int
    start: float
    end: float


def project(scheduler: Scheduler, outside: Sequence[MachineBuild], durations: dict[str, float]) -> dict[str, Span]:
    """Play the queue forward and return the span of every build.

    Args:
        scheduler: The scheduler in its present state. It is copied and not changed.
        outside: The builds that are not jobs of ``scheduler``, running and waiting.
        durations: Seconds each build still needs from now or from its start, by build
            id; infinite for a build that is taken never to end.
    """
    ahead = scheduler.copy()
    running = {build.build_id: build for build in outside if build.running}
    waiting = {build.build_id: build for build in outside if not build.running}
    spans: dict[str, Span] = {}
    ends: list[tuple[float, int, str]] = []

    def start(build_id: str, at: float) -> None:
        span = Span(position=len(spans), start=at, end=at + durations[build_id])
        spans[build_id] = span
        heapq.heappush(ends, (span.end, span.position, build_id))

    def may_start(build: MachineBuild) -> bool:
        builds = [*running.values(), *waiting.values(), *(entry.as_build() for entry in ahead.entries())]
        taken = any(other.running and other.directory == build.directory for other in builds)
        return not taken and lone_block(build, builds) is None

    for build_id in [*(entry.job_id for entry in ahead.entries() if entry.admitted_at), *running]:
        start(build_id, 0.0)
    now = 0.0
    while True:
        busy = {build.directory for build in running.values()}
        while (entry := ahead.admit_next(busy, [*running.values(), *waiting.values()])) is not None:
            start(entry.job_id, now)
        for build in list(waiting.values()):
            if may_start(build):
                del waiting[build.build_id]
                running[build.build_id] = replace(build, running=True)
                start(build.build_id, now)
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

    A projection that fails costs the expected times of the waiting builds and no row.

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
        late = spans(lambda viewed: math.inf if viewed.remaining is None else viewed.remaining)
        early = spans(lambda viewed: viewed.remaining or 0.0)
        latest = spans(lambda viewed: viewed.latest_remaining)
    except Exception:  # the times are a convenience, never a reason to fail a request
        late = early = latest = {}

    def place(viewed: ViewedBuild) -> tuple[bool, float]:
        if viewed.build.running:
            return False, -viewed.elapsed
        return True, late.get(viewed.build.build_id, never).position

    rows = []
    for viewed in sorted(builds, key=place):
        build_id = viewed.build.build_id
        if viewed.build.running:
            start: float | None = -viewed.elapsed
            end, limit = viewed.remaining, viewed.latest_remaining
        else:
            slow, fast = late.get(build_id, never), early.get(build_id, never)
            start, end = _agreed(slow.start, fast.start), _agreed(slow.end, fast.end)
            limit = latest.get(build_id, never).end
        rows.append(_row(viewed, start, end, limit, now))
    return rows


def _agreed(slow: float, fast: float) -> float | None:
    """Return a time that is the same in both projections, or ``None``."""
    return slow if math.isfinite(slow) and abs(slow - fast) <= _SAME_TIME_SECONDS else None


def _row(viewed: ViewedBuild, start: float | None, end: float | None, limit: float, now: float) -> dict[str, Any]:
    """Return the row of one build, every text in it safe to print."""
    record, running, estimate = viewed.build.record, viewed.build.running, viewed.estimate
    row = {
        'job_id': record.get('job_id') or '',
        'state': STATUS_RUNNING if running else STATUS_QUEUED,
        'route': viewed.route,
        'repository': viewed.repository,
        'worktree': viewed.build.directory,
        'plan_id': record.get('plan_id') or '',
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
        **_time('expected_start', start, now),
        **_time('expected_end', end, now),
        **_time('latest_end', limit if math.isfinite(limit) else None, now),
    }
    return {name: report_safe(value) for name, value in row.items()}


def _time(name: str, seconds: float | None, now: float) -> dict[str, Any]:
    """Return a time as seconds from now and as local clock time, or as not available."""
    try:
        if seconds is not None:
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
