#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Real build processes on both routes, and when each of them ran.

Every build is a child process that takes the real per-directory lock and records its
start and its end. A server build is started by the real daemon and supervisor; an
in-process build is started by the test, as a session starts one. The recorded spans
tell whether two builds ran at the same moment.
"""

from __future__ import annotations

import asyncio
import json
import os
import signal
import sys
from pathlib import Path
from types import SimpleNamespace

import marshalld
import pytest
from _build_server_protocol import make_job_spec
from _locks_core import held_guard
from _machine_config import write_memory_reserve
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

NOTATION = 'plan-marshall:build-pyproject:pyproject_build'

#: Stands in for a tree's executor: the build is a sleep inside the real lock.
_BUILD = """
import os, sys, time
sys.path[:0] = {paths!r}
import _build_queue_slot as slot
slot._DIRECTORY_POLL_SECONDS = 0.02
tree = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with slot.directory_lock(
    tree,
    plan_id=os.path.basename(tree),
    command='verify',
    timeout_seconds=30,
    no_parallel='--no-parallel' in sys.argv,
    job_id=os.environ.get('MARSHALLD_JOB', ''),
):
    start = time.time()
    with open({started!r}, 'w', encoding='utf-8') as marker:
        marker.write(repr(start))
    while {wait_for!r} and not os.path.exists({wait_for!r}):
        time.sleep(0.01)
    if not {wait_for!r}:
        time.sleep(float(sys.argv[-1]))
    with open({spans!r}, 'a') as handle:
        handle.write('%s %r %r\\n' % (os.path.basename(tree), start, time.time()))
"""


class _Builds:
    """Starts builds on either route and reads back when they ran."""

    def __init__(self, tmp_path: Path) -> None:
        self._tmp_path = tmp_path
        self._spans = tmp_path / 'spans.txt'
        self.daemon = marshalld.Daemon(
            scheduler=Scheduler(max_slots=4), journal=Journal(), log_dir=tmp_path / 'logs', poll_interval=0.02
        )
        self._children: list[asyncio.subprocess.Process] = []

    def _started_path(self, name: str) -> Path:
        return self._tmp_path / f'{name}.started'

    def started(self, name: str) -> bool:
        """Tell whether the build ``name`` has taken its directory and begun."""
        return self._started_path(name).exists()

    def _command(
        self, name: str, seconds: float, flags: tuple[str, ...], hold_until: str | None = None
    ) -> tuple[list[str], str]:
        tree = self._tmp_path / name
        script = tree / '.plan' / 'execute-script.py'
        script.parent.mkdir(parents=True, exist_ok=True)
        wait_for = str(self._started_path(hold_until)) if hold_until else ''
        script.write_text(
            # The daemon starts its children without PYTHONPATH, so the path is stated here.
            _BUILD.format(
                paths=[path for path in sys.path if path],
                spans=str(self._spans),
                started=str(self._started_path(name)),
                wait_for=wait_for,
            ),
            encoding='utf-8',
        )
        return [sys.executable, str(script), NOTATION, 'run', *flags, '--command-args', str(seconds)], str(tree)

    async def start(
        self, name: str, route: str, *flags: str, seconds: float = 0.3, hold_until: str | None = None
    ) -> asyncio.subprocess.Process | None:
        """Start a build and return once it is known to the machine.

        ``hold_until`` keeps this build running until the build of that name has started,
        instead of ending it after ``seconds``.
        """
        command, tree = self._command(name, seconds, flags, hold_until)
        if route == 'server':
            spec = make_job_spec(command, tree, tree, name)
            await self.daemon.handle_request({'op': 'submit', 'job': spec.to_dict()})
            return None
        env = {key: value for key, value in os.environ.items() if key != 'MARSHALLD_JOB'}
        child = await asyncio.create_subprocess_exec(*command, env=env)
        self._children.append(child)
        await self.until(lambda: f'"plan_id": "{name}"' in self._queue_text() or name in self.spans())
        return child

    def _queue_text(self) -> str:
        path = marshalld.home_root() / 'build-queue.json'
        return json.dumps(json.loads(path.read_text(encoding='utf-8'))) if path.exists() else ''

    def kill(self, name: str) -> None:
        """Kill the process of a build, at a moment when it does not write the queue file.

        A process killed in the middle of a write leaves the guard of the file behind, and
        the file then stays closed to every build until the guard counts as stale.
        """
        with held_guard(marshalld.home_root() / 'build-queue.json.lock'):
            pid = self.lock_pid(name)
            assert pid, 'the build has a lock record'
            os.kill(pid, signal.SIGKILL)

    def lock_pid(self, name: str) -> int:
        """The process that holds the directory of a build or waits for its turn, or 0."""
        state = json.loads(self._queue_text() or '{}')
        records = [*state.get('directory_locks', {}).values(), *state.get('directory_waiters', [])]
        return next((record['pid'] for record in records if record['plan_id'] == name), 0)

    def runs(self) -> list[tuple[str, tuple[float, float]]]:
        """The builds that ended, in the order they did, each with its start and end."""
        lines = self._spans.read_text(encoding='utf-8').splitlines() if self._spans.exists() else []
        return [(name, (float(start), float(end))) for name, start, end in (line.split() for line in lines)]

    def spans(self) -> dict[str, tuple[float, float]]:
        return dict(self.runs())

    async def until(self, reached, bound: float = 15.0) -> None:
        for _ in range(int(bound / 0.02)):
            if reached():
                return
            await asyncio.sleep(0.02)
        logs = [path.read_text(encoding='utf-8')[-600:] for path in (self._tmp_path / 'logs').glob('*.log')]
        raise AssertionError(f'not reached; logs: {logs}; ran: {self.runs()}; queue: {self._queue_text()}')

    async def all_ran(self, *names: str) -> dict[str, tuple[float, float]]:
        await self.until(lambda: set(names) <= set(self.spans()))
        return self.spans()

    async def close(self) -> None:
        for child in self._children:
            if child.returncode is None:
                child.kill()
            await child.wait()
        jobs = [*self.daemon._tasks.values()]
        if jobs:
            # A build records its end before its process has exited.
            await asyncio.wait(jobs, timeout=5)
        tasks = [*jobs, *filter(None, [self.daemon._admission_task])]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


@pytest.fixture
def run(tmp_path, monkeypatch):
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(home))
    # The children read the memory of this machine, and no span may depend on it.
    write_memory_reserve(0)
    monkeypatch.setattr(marshalld, 'read_registry', lambda: {})
    monkeypatch.setattr(
        marshalld,
        'verify_submit',
        lambda spec, *_a, **_k: SimpleNamespace(accepted=True, record={'canonical_root': spec.project_path}),
    )

    def _run(scenario) -> None:
        async def _drive():
            builds = _Builds(tmp_path)
            try:
                await scenario(builds)
            finally:
                await builds.close()

        asyncio.run(_drive())

    return _run


def overlap(one: tuple[float, float], other: tuple[float, float]) -> bool:
    return one[0] < other[1] and other[0] < one[1]


ROUTE_PAIRS = pytest.mark.parametrize(
    ('first', 'second'),
    [('server', 'server'), ('server', 'in_process'), ('in_process', 'server'), ('in_process', 'in_process')],
)


@ROUTE_PAIRS
@pytest.mark.parametrize(
    ('first_flags', 'second_flags', 'overlaps'),
    [
        pytest.param(['--no-parallel'], [], False, id='flagged-first'),
        pytest.param([], ['--no-parallel'], False, id='flagged-second'),
        pytest.param(['--no-parallel'], ['--no-parallel'], False, id='both-flagged'),
        pytest.param([], [], True, id='control-neither'),
    ],
)
def test_no_other_build_runs_beside_a_flagged_one(run, first, second, first_flags, second_flags, overlaps):
    async def scenario(builds):
        if overlaps:
            # The control shows that two builds may overlap: the first stays until the second starts.
            await builds.start('one', first, *first_flags, hold_until='two')
            await builds.until(lambda: builds.started('one'))
            await builds.start('two', second, *second_flags)
        else:
            await builds.start('one', first, *first_flags, seconds=1.0)
            await builds.start('two', second, *second_flags)
        spans = await builds.all_ran('one', 'two')

        assert overlap(spans['one'], spans['two']) is overlaps

    run(scenario)


def test_a_flagged_build_gets_its_turn_among_builds_that_keep_coming(run):
    async def scenario(builds):
        await builds.start('early', 'server', seconds=0.6)
        await builds.start('lone', 'in_process', '--no-parallel')
        late = [f'late{index}' for index in range(4)]
        for index, name in enumerate(late):
            await builds.start(name, 'server' if index % 2 else 'in_process')
        spans = await builds.all_ran('early', 'lone', *late)

        assert not overlap(spans['early'], spans['lone'])
        assert all(spans['lone'][1] <= spans[name][0] for name in late)

    run(scenario)


@pytest.mark.parametrize(
    ('route', 'state'),
    [('in_process', 'running'), ('server', 'running'), ('in_process', 'queued')],
    ids=['in-process-while-running', 'job-while-running', 'in-process-while-waiting'],
)
def test_a_killed_flagged_build_holds_nobody_back(run, route, state):
    async def scenario(builds):
        if state == 'queued':
            await builds.start('early', 'server', seconds=3.0)
        await builds.start('lone', route, '--no-parallel', seconds=60)
        await builds.until(lambda: builds.lock_pid('lone'))
        await builds.start('other', 'server')

        rows = {row['plan_id']: row for row in (await builds.daemon.handle_request({'op': 'queue'}))['builds']}
        assert rows['lone']['state'] == state
        assert (rows['other']['state'], rows['other']['waiting_reason']) == ('queued', 'no_parallel')

        builds.kill('lone')

        await builds.all_ran('other')

    run(scenario)


@ROUTE_PAIRS
def test_a_flagged_build_and_another_of_its_directory_both_finish(run, first, second):
    """Both wait for one directory and for each other's turn, and neither for ever.

    The directory alone keeps the two apart, so this pins the absence of a deadlock and
    not the run-alone rule.
    """

    async def scenario(builds):
        await builds.start('early', 'server', seconds=0.4)
        await builds.start('shared', first, '--no-parallel')
        await builds.start('shared', second, seconds=0.31)
        await builds.until(lambda: len(builds.runs()) == 3)

        one, two = [span for name, span in builds.runs() if name == 'shared']
        assert not overlap(one, two)

    run(scenario)
