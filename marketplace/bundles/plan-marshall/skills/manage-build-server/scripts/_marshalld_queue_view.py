#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The builds of this machine with their expected starts and ends.

The daemon describes each build as a :class:`ViewedBuild` and :func:`queue_rows`
turns them into the rows of the ``queue`` reply. The replies about one job take their
times from the same rows, so a job has one expected end wherever it is asked for.

The expected times come from :func:`project`, which plays the queue forward: it copies
the scheduler and lets the COPY admit, so the order is the scheduler's own admission
rule and not a second statement of it. It also plays what comes after the admission: the
turn at the directory and the slots of the plans, which the builds outside the server use
too. Nothing here admits, reorders or ends a job.

While an upgrade is pending, the jobs the server keeps for the next one start in the play
only when the builds the upgrade waits for have ended (:class:`Pause`).

While memory holds a build back, no build that has not started has a time: nobody knows
when memory comes back.

A build without an estimate, or past it, has no expected end. The queue is played forward
until such an end could change which build starts next; what starts from there on depends
on it and gets no time. The latest end comes from the same play over the timeout bounds:
it is the end if every listed build uses its whole timeout, and never an estimate. An
admitted job ends at the daemon's own bound when that comes first.

Usage:
    from _marshalld_queue_view import ViewedBuild, queue_rows

    rows = queue_rows(scheduler, outside, builds, time.time())
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Mapping, Sequence, Set
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from _build_directory_state import WAITS_FOR_DIRECTORY, WAITS_FOR_SLOT, MachineBuild, lone_block, lone_reason
from _build_memory import MEMORY_AMOUNTS_FIELD, WAITS_FOR_FIELD, WAITS_FOR_MEMORY, describe_amounts
from _build_server_protocol import NOT_AVAILABLE, STATUS_QUEUED, STATUS_RUNNING
from _machine_config import report_safe
from _marshalld_history import Estimate
from _marshalld_scheduler import Scheduler

ROUTE_SERVER = 'server'
"""``route`` of a build that is a job of this daemon."""

ROUTE_IN_PROCESS = 'in_process'
"""``route`` of a build that runs outside this daemon, known from its lock record."""

# The stages of a build. A server job goes through all of them, any other build is never
# ``_ADMITTED``. A build that needs no slot leaves ``_HOLDS`` at once.
_QUEUED = 'queued'
_ADMITTED = 'admitted'  # the server gave the job a slot, its child still asks for the directory
_HOLDS = 'holds'  # it holds its directory and asks for a slot of the plans
_RUNS = 'runs'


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
        bound: Its timeout bound in seconds, counted from its start, or ``None``. The bound
            of a job runs from its admission, so what it waited since then is taken off.
        waiting_on: What it waits for; empty when it runs or nothing holds it back.
        waiting_reason: Why it waits, one of the ``WAITS_*`` values, or empty. A build
            that was admitted, or holds its directory, and still waits has one although
            ``build`` counts as running: the admission rules see it as one that runs.
        needs_slot: Whether it runs in one of the slots of the plans.
        asked: When it asked for what it waits for after its admission, the directory or
            the slot, in epoch seconds; infinite while it has not.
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
    needs_slot: bool = False
    asked: float = math.inf

    @property
    def stage(self) -> str:
        """Where the build stands on its way from the queue to running."""
        if not self.build.running:
            return _QUEUED
        if not self.waiting_reason:
            return _RUNS
        return _HOLDS if self.waiting_reason == WAITS_FOR_SLOT else _ADMITTED

    @property
    def runs(self) -> bool:
        """Whether the build itself runs, and was not only admitted."""
        return self.stage == _RUNS

    @property
    def remaining(self) -> float | None:
        """Seconds the build still needs, or ``None`` when nothing tells its end."""
        if self.estimate is None or self.elapsed >= self.estimate.seconds:
            return None
        return self.estimate.seconds - self.elapsed

    @property
    def overdue(self) -> bool:
        """Whether the build has run for as long as was expected, or longer."""
        return self.runs and self.estimate is not None and self.remaining is None

    @property
    def latest_remaining(self) -> float:
        """Seconds until the bound ends the build; infinite when nothing tells it."""
        return math.inf if self.bound is None else max(0.0, self.bound - self.elapsed)


@dataclass(frozen=True)
class Play:
    """What :func:`project` needs to know of one build.

    Attributes:
        stage: Where it stands now, one of the stages above.
        directory: The canonical directory it writes.
        seconds: What it still needs from now or from its start; infinite when unknown.
        needs_slot: Whether it runs in one of the slots of the plans.
        asked: When it asked for the directory or the slot it waits for, else infinite.
    """

    stage: str
    directory: str
    seconds: float
    needs_slot: bool
    asked: float = math.inf


@dataclass(frozen=True)
class Pause:
    """The pause of a pending upgrade, as :func:`project` plays it.

    Attributes:
        waits_for: The builds that end on this server before it leaves.
        kept: The queued jobs that start only when the last of those has ended: the
            server that follows starts them.
    """

    waits_for: Set[str]
    kept: Set[str]


@dataclass(frozen=True)
class Span:
    """When a build starts and ends in a projection, in seconds from now."""

    position: int
    start: float
    end: float


def project(
    scheduler: Scheduler,
    outside: Sequence[MachineBuild],
    plays: Mapping[str, Play],
    pause: Pause | None = None,
) -> dict[str, Span]:
    """Play the queue forward and return the span of every build whose start follows from ``plays``.

    A server job is admitted, takes its directory and, for a plan, a slot; a build outside
    the server has the last two steps. A build with an infinite duration ends at an
    unknown time. Which step comes next is asked twice, as if none of those had ended and
    as if all had. A build can only hold others back and the steps are looked at in one
    order, so when both answers agree the step does not depend on them; where they differ,
    the play stops and the builds left over get no span.

    Args:
        scheduler: The scheduler in its present state. It is copied and not changed.
        outside: The builds that are not jobs of ``scheduler``, running and waiting.
        plays: What is known of each build, by build id. A build that is in neither of the
            other two only takes its slot.
        pause: The pause of a pending upgrade, or ``None`` without one. The time the
            change of servers takes is not counted.
    """
    paused = pause or Pause(frozenset(), frozenset())
    finished: set[str] = set()
    ahead = scheduler.copy()
    beside = {build.build_id: build for build in outside}
    stages: dict[str, str] = {}
    spans: dict[str, Span] = {}
    ends: list[tuple[float, int, str]] = []
    open_ended: set[str] = set()

    def reach(build_id: str, stage: str, at: float) -> None:
        stages.pop(build_id, None)  # the slots go to the builds in the order they ask
        stages[build_id] = stage
        if stage != _RUNS:
            return
        span = Span(position=len(spans), start=at, end=at + plays[build_id].seconds)
        spans[build_id] = span
        if math.isfinite(span.end):
            heapq.heappush(ends, (span.end, span.position, build_id))
        else:
            open_ended.add(build_id)

    def next_step(jobs: Scheduler, gone: Set[str]) -> tuple[str, str] | None:
        """Return the next build that moves and its new stage; ``jobs`` admits its own."""
        present = {build_id: stage for build_id, stage in stages.items() if build_id not in gone}
        slots_taken = sum(stage == _RUNS and plays[build_id].needs_slot for build_id, stage in present.items())
        for build_id, stage in present.items():
            if stage == _HOLDS and (slots_taken < jobs.max_slots or not plays[build_id].needs_slot):
                return build_id, _RUNS
        held = {plays[build_id].directory for build_id, stage in present.items() if stage != _ADMITTED}
        others = [build for build_id, build in beside.items() if build_id not in gone]
        # Until the last build the upgrade waits for has ended, the kept jobs do not start.
        kept = paused.kept if paused.waits_for - finished - gone else frozenset()
        entry = jobs.admit_next(held, others, kept)
        if entry is not None:
            return entry.job_id, _ADMITTED
        own = {job.job_id: job.as_build() for job in jobs.entries()}
        builds = [*others, *own.values()]
        running = [build for build in builds if build.running]
        # A directory goes to the build that asked first. The child of an admitted job had
        # its turn, so under the run-alone rule only a build that runs holds it back.
        asking = [(build.arrival, build, builds) for build in others if not build.running]
        admitted = [build_id for build_id, stage in present.items() if stage == _ADMITTED]
        asking += [(plays[build_id].asked, own[build_id], running) for build_id in admitted]
        for _, build, rivals in sorted(asking, key=lambda ask: ask[0]):
            if build.directory not in held and lone_block(build, rivals) is None:
                return build.build_id, _HOLDS
        return None

    def next_step_without_open_ended() -> tuple[str, str] | None:
        jobs = ahead.copy()
        for build_id in open_ended:
            jobs.complete(build_id)
        return next_step(jobs, open_ended)

    for build_id, play in sorted(plays.items(), key=lambda item: item[1].asked):
        if play.stage != _QUEUED:
            reach(build_id, play.stage, 0.0)
    now = 0.0
    while True:
        while True:
            without = next_step_without_open_ended() if open_ended else None
            step = next_step(ahead, frozenset())
            if open_ended and step != without:
                return spans
            if step is None:
                break
            build_id, stage = step
            if build_id in beside:
                beside[build_id] = replace(beside[build_id], running=True)
            reach(build_id, stage, now)
        if not ends:
            return spans
        now, _, ended = heapq.heappop(ends)
        stages.pop(ended)
        finished.add(ended)
        beside.pop(ended, None)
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
    if holder is not None:
        return name(holder), WAITS_FOR_DIRECTORY
    if build.record.get(WAITS_FOR_FIELD) == WAITS_FOR_MEMORY:
        return describe_amounts(build.record.get(MEMORY_AMOUNTS_FIELD)), WAITS_FOR_MEMORY
    return '', ''


def queue_rows(
    scheduler: Scheduler,
    outside: Sequence[MachineBuild],
    builds: Sequence[ViewedBuild],
    now: float,
    slots_elsewhere: int = 0,
    pause: Pause | None = None,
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
        slots_elsewhere: How many slots of the plans are taken by builds that are not in
            ``builds``, for a time that nothing tells.
        pause: The pause of a pending upgrade, or ``None`` without one.
    """

    def spans(duration: Callable[[ViewedBuild], float], unknown: float = math.inf) -> dict[str, Span]:
        plays = {
            viewed.build.build_id: Play(
                viewed.stage, viewed.build.directory, duration(viewed), viewed.needs_slot, viewed.asked
            )
            for viewed in builds
        }
        elsewhere = {f'slot {number}': Play(_RUNS, '', unknown, True) for number in range(slots_elsewhere)}
        return project(scheduler, outside, {**elsewhere, **plays}, pause)

    never = Span(position=len(builds), start=math.inf, end=math.inf)
    try:
        expected = spans(lambda viewed: math.inf if viewed.remaining is None else viewed.remaining)
        order = spans(lambda viewed: viewed.remaining or 0.0, unknown=0.0)
        latest = spans(lambda viewed: viewed.latest_remaining)
    except Exception:  # the times are a convenience, never a reason to fail a request
        expected = order = latest = {}
    if any(viewed.waiting_reason == WAITS_FOR_MEMORY for viewed in builds):
        # Nobody knows when memory comes back, so no build that has not started yet has
        # a time. The order stays: memory delays a start and changes no order.
        expected = latest = {}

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
        else:
            span, limit = expected.get(build_id, never), latest.get(build_id, never).end
            if viewed.route == ROUTE_SERVER and viewed.build.running:
                # The daemon ends an admitted job at its bound, whether or not its child got to build.
                limit = min(limit, viewed.latest_remaining)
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
