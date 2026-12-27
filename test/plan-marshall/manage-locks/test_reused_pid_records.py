#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A record of the build queue counts only while the process that wrote it lives.

The system gives the process id of an ended build to a later process. Each record
therefore states the start time of its process beside the id, and a record whose id
belongs to a process with another start time counts for nothing. A record without a
start time, and one whose process cannot be read, count while the id is alive.

Every test writes a record through the real queue, as the test's own process, and then
states the start time the case is about.
"""

from __future__ import annotations

import json
import os
import time
from argparse import Namespace

import _build_directory_state
import pytest
from _build_queue_fixtures import _make_live_plan, _set_max_slots, build_queue, isolated_base


def _start_of(pid: int) -> int | None:
    """Read the start time of a process the way the system states it, or ``None``."""
    try:
        with open(f'/proc/{pid}/stat', encoding='utf-8') as handle:
            return int(handle.read().rpartition(')')[2].split()[19])
    except (OSError, ValueError, IndexError):
        return None


_OWN_START = _start_of(os.getpid())

pytestmark = pytest.mark.skipif(_OWN_START is None, reason='the system does not state the start time of a process')

_CASES = pytest.mark.parametrize(
    ('stored', 'readable', 'counts'),
    [('another', True, False), ('own', True, True), ('none', True, True), ('another', False, True)],
    ids=[
        'the-pid-belongs-to-a-younger-process',
        'control-the-same-process',
        'control-a-record-without-a-start-time',
        'control-a-process-that-cannot-be-read',
    ],
)


class _Machine:
    """The builds of one isolated machine; a build is named by a label that is also its directory."""

    def __init__(self, base: dict, monkeypatch) -> None:
        self._path = base['queue_path']
        self._root = base['base']
        self._home = base['home']
        self._monkeypatch = monkeypatch

    def directory(self, name: str) -> str:
        return str((self._root / name).resolve())

    def ask(self, name: str, *, alone: bool = False, directory: str = '') -> dict:
        """Let build ``name`` ask for its directory; a second call is its re-poll."""
        build = {'plan_id': name, 'command': 'verify', 'pid': os.getpid(), 'no_parallel': alone, 'job_id': ''}
        result: dict = build_queue.run_directory_acquire(
            Namespace(directory=self.directory(directory or name), ticket=f't-{name}', **build)
        )
        return result

    def starts(self, name: str, **build) -> bool:
        return bool(self.ask(name, **build)['admission'] == 'admitted')

    def finish(self, name: str, *, directory: str = '') -> None:
        build_queue.run_directory_release(Namespace(directory=self.directory(directory or name), ticket=f't-{name}'))

    def serve(self, name: str) -> None:
        """Publish one running job, which runs alone, of a build server that is the test's own process."""
        job = {'job_id': f'job-{name}', 'state': 'running', 'directory': self.directory(name), 'plan_id': name}
        published = {**job, 'command': 'verify', 'no_parallel': True, 'ts': time.time()}
        build_queue.exchange_server_jobs(os.getpid(), lambda _builds: [published])

    def slot(self, plan: str) -> dict:
        """Let a build of ``plan`` ask for a slot of the machine, which has one."""
        _set_max_slots(self._home, 1)
        _make_live_plan(self._root, plan)
        result: dict = build_queue.run_acquire(Namespace(plan_id=plan, token=f't-{plan}', pid=os.getpid()))
        return result

    def state(self) -> dict:
        state: dict = json.loads(self._path.read_text(encoding='utf-8'))
        return state

    def stamp(self, find, stored: str, readable: bool) -> None:
        """State the start time of the record ``find`` returns, and whether its process can be read."""
        state = self.state()
        record = find(state)
        record['pid'] = os.getpid()
        record.pop('pid_started', None)
        if stored != 'none':
            assert _OWN_START is not None
            record['pid_started'] = _OWN_START if stored == 'own' else _OWN_START - 1
        self._path.write_text(json.dumps(state), encoding='utf-8')
        if not readable:
            self._monkeypatch.setattr(_build_directory_state, 'process_start', lambda _pid: None, raising=False)


@pytest.fixture
def machine(isolated_base: dict, monkeypatch) -> _Machine:
    return _Machine(isolated_base, monkeypatch)


@_CASES
def test_the_holder_of_a_directory_blocks_it_only_while_its_process_lives(machine, stored, readable, counts):
    """A directory whose holder's pid belongs to a younger process is free for the next build."""
    machine.ask('first', directory='shared')
    machine.stamp(lambda state: state['directory_locks'][machine.directory('shared')], stored, readable)

    assert machine.starts('second', directory='shared') is not counts


@_CASES
def test_a_build_that_runs_alone_blocks_the_machine_only_while_its_process_lives(machine, stored, readable, counts):
    """A run-alone record whose pid belongs to a younger process holds back no other directory."""
    machine.ask('first', alone=True)
    machine.stamp(lambda state: state['directory_locks'][machine.directory('first')], stored, readable)

    assert machine.starts('second') is not counts


@_CASES
def test_a_waiter_keeps_its_place_only_while_its_process_lives(machine, stored, readable, counts):
    """The build behind a waiter whose pid belongs to a younger process gets the free directory."""
    for name in ('first', 'second', 'third'):
        machine.ask(name, directory='shared')
    machine.finish('first', directory='shared')
    machine.stamp(lambda state: state['directory_waiters'][0], stored, readable)

    assert machine.starts('third', directory='shared') is not counts


@_CASES
def test_a_job_of_a_build_server_blocks_the_machine_only_while_the_server_lives(machine, stored, readable, counts):
    """A run-alone job record whose server pid belongs to a younger process holds back no build."""
    machine.serve('first')
    machine.stamp(lambda state: state['server_jobs'][0], stored, readable)

    assert machine.starts('second') is not counts


@_CASES
def test_a_slot_is_free_at_once_when_the_process_of_its_build_is_gone(machine, stored, readable, counts):
    """A slot entry whose pid belongs to a younger process leaves its slot to the next build."""
    machine.slot('plan-a')
    machine.stamp(lambda state: state['active'][0], stored, readable)

    assert (machine.slot('plan-b')['admission'] == 'blocked') is counts


@_CASES
def test_a_build_that_waits_for_a_slot_gets_one_only_while_its_process_lives(machine, stored, readable, counts):
    """A freed slot goes past a waiting entry whose pid belongs to a younger process."""
    held, second, third = (machine.slot(plan)['id'] for plan in ('plan-a', 'plan-b', 'plan-c'))
    machine.stamp(lambda state: state['waiting'][0], stored, readable)

    released = build_queue.run_release(Namespace(plan_id='plan-a', id=held))

    assert released['promoted'] == (second if counts else third)


@_CASES
def test_the_readers_of_the_queue_file_judge_a_record_the_same_way(monkeypatch, stored, readable, counts):
    """What the build server reads from the file follows the same rule as the queue itself."""
    record = {'pid': os.getpid(), 'plan_id': 'p', 'command': 'verify', 'ts': time.time(), 'acquired_at': time.time()}
    if stored != 'none':
        assert _OWN_START is not None
        record['pid_started'] = _OWN_START if stored == 'own' else _OWN_START - 1
    if not readable:
        monkeypatch.setattr(_build_directory_state, 'process_start', lambda _pid: None, raising=False)
    job = {**record, 'job_id': 'j', 'state': 'running', 'directory': '/d'}
    state = {'directory_locks': {'/d': record}, 'server_jobs': [job]}

    assert bool(_build_directory_state.held_directories(state)) is counts
    assert bool(_build_directory_state.server_jobs(state)) is counts
    assert _build_directory_state.waiter_is_live({**record, 'directory': '/e'}, time.time()) is counts
