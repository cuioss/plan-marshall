#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The build server ends a job only after the build's own limit and its longest wait.

The server times a job from the start of its child, and the child waits for its
directory, for a build that runs alone and for a slot before its build starts. The
server's limit therefore leaves room for the longest such wait on top of the build's
own limit, so a build that hangs is reported by the build and the server is the backstop.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from argparse import Namespace
from types import SimpleNamespace

import _build_queue_slot
import marshalld
import pytest
from _build_server_protocol import make_job_spec
from _machine_config import write_memory_reserve
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

NOTATION = 'plan-marshall:build-pyproject:pyproject_build'

#: The longest time a build waits before it starts: for its directory, then for a slot.
_SLOT_WAIT = _build_queue_slot._WAIT_SECONDS * _build_queue_slot._DEFAULT_MAX_RETRIES
_LONGEST_WAIT = _build_queue_slot._DIRECTORY_WAIT_SECONDS + _SLOT_WAIT

#: The server's own limit in the tests that run a child, in seconds.
_SERVER_LIMIT = 3

#: Stands in for a tree's executor: it waits for the directory ``gate`` and then builds.
_BUILD = """
import sys, time
sys.path[:0] = {paths!r}
import _build_queue_slot as slot
slot._DIRECTORY_POLL_SECONDS = 0.02
with slot.directory_lock({gate!r}, command='verify', timeout_seconds=60):
    time.sleep(float(sys.argv[-1]))
"""


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path / 'home'))
    (tmp_path / 'home').mkdir()
    # The child reads the memory of this machine, and its wait may not depend on it.
    write_memory_reserve(0)
    monkeypatch.setattr(marshalld, 'read_registry', lambda: {})

    def accepted(spec, *_args, **_kwargs):
        return SimpleNamespace(accepted=True, record={'canonical_root': spec.project_path})

    monkeypatch.setattr(marshalld, 'verify_submit', accepted)
    return tmp_path


def _daemon(tmp_path, **settings) -> marshalld.Daemon:
    return marshalld.Daemon(
        scheduler=Scheduler(max_slots=2), journal=Journal(), log_dir=tmp_path / 'logs', poll_interval=0.02, **settings
    )


def _spec(tree, timeout: int | None, *arguments: str):
    command = [sys.executable, str(tree / '.plan' / 'execute-script.py'), NOTATION, 'run', '--command-args', *arguments]
    return make_job_spec(command, str(tree), str(tree), 'p', timeout=timeout)


@pytest.mark.parametrize(
    'stated',
    [None, 120, 1790, 3000],
    ids=['no-limit-stated', 'a-small-limit', 'a-limit-near-the-default', 'a-large-limit'],
)
def test_the_server_ends_a_job_only_after_the_builds_limit_and_its_longest_wait(home, monkeypatch, stated):
    """The time the server gives a job exceeds the build's own limit by the longest wait before a build."""
    given: dict = {}

    async def run_job(*_args, **kwargs):
        given.update(kwargs)
        return {'status': 'success', 'duration_seconds': 1, 'log_file': ''}

    monkeypatch.setattr(marshalld, 'run_job', run_job)
    daemon = _daemon(home)
    spec = _spec(home, stated, 'verify')
    job_id = daemon._scheduler.submit(spec, 'root').job_id
    daemon._journal.record_spec(job_id, spec.to_dict())
    assert daemon._scheduler.admit_next() is not None

    asyncio.run(daemon._execute(job_id, spec.to_dict()))

    own_limit = stated or marshalld._DEFAULT_JOB_TIMEOUT
    assert given['timeout'] + given.get('wait_allowance', 0) > own_limit + _LONGEST_WAIT


class _Gate:
    """The directory the stand-in build waits for, held by the test."""

    def __init__(self, tmp_path) -> None:
        self.directory = str(tmp_path / 'gate')
        self._queue = _build_queue_slot._load_build_queue()

    def hold(self) -> None:
        other = {'plan_id': 'other', 'command': 'verify', 'pid': os.getpid(), 'no_parallel': False, 'job_id': ''}
        held = self._queue.run_directory_acquire(Namespace(directory=self.directory, ticket='held', **other))
        assert held['admission'] == 'admitted', held

    def free(self) -> None:
        self._queue.run_directory_release(Namespace(directory=self.directory, ticket='held'))

    def is_waited_for(self) -> bool:
        path = marshalld.home_root() / 'build-queue.json'
        state = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        return any(waiter.get('directory') == self.directory for waiter in state.get('directory_waiters', []))


async def _until(reached, bound: float = 30.0) -> None:
    for _ in range(int(bound / 0.02)):
        if reached():
            return
        await asyncio.sleep(0.02)
    raise AssertionError('not reached')


def _run_a_job(home, monkeypatch, *, allowance: int, build_seconds: float, waits: bool) -> dict:
    """Run one job whose child waits for the gate, and return what a client is answered."""
    monkeypatch.setattr(marshalld, '_JOB_TIMEOUT_MARGIN_SECONDS', 0)
    monkeypatch.setattr(marshalld, '_CHILD_WAIT_ALLOWANCE_SECONDS', allowance, raising=False)
    gate = _Gate(home)
    tree = home / 'tree'
    (tree / '.plan').mkdir(parents=True)
    body = _BUILD.format(paths=[path for path in sys.path if path], gate=gate.directory)
    (tree / '.plan' / 'execute-script.py').write_text(body, encoding='utf-8')

    async def scenario() -> dict:
        daemon = _daemon(home, job_timeout=_SERVER_LIMIT)
        try:
            if waits:
                gate.hold()
            spec = _spec(tree, _SERVER_LIMIT, str(build_seconds))
            job_id = (await daemon.handle_request({'op': 'submit', 'job': spec.to_dict()}))['job_id']
            if waits:
                await _until(lambda: job_id in daemon._progress)
                progress = daemon._progress[job_id]
                await _until(lambda: gate.is_waited_for() or job_id not in daemon._progress)
                await _until(lambda: progress.elapsed() > _SERVER_LIMIT + 0.5)
                gate.free()
            answered: dict = await daemon.handle_request({'op': 'wait', 'job_id': job_id, 'bound': 40})
            return answered
        finally:
            tasks = [*daemon._tasks.values(), *filter(None, [daemon._admission_task])]
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    return asyncio.run(scenario())


@pytest.mark.parametrize('waits', [True, False], ids=['a-wait-longer-than-the-limit', 'control-no-wait'])
def test_a_job_whose_build_waited_longer_than_its_limit_ends_as_a_success(home, monkeypatch, waits):
    """The wait of the child for its turn does not count against the limit of the job."""
    answered = _run_a_job(home, monkeypatch, allowance=30, build_seconds=0.1, waits=waits)

    assert answered['status'] == 'success', answered


def test_the_server_still_ends_a_job_whose_build_never_ends(home, monkeypatch):
    """A child that outlives the build's limit and the allowance is ended by the server as ``timeout``."""
    answered = _run_a_job(home, monkeypatch, allowance=1, build_seconds=300, waits=False)

    assert answered['status'] == 'timeout', answered
