#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The memory rule at the per-directory lock, which every in-process build passes.

Every test drives the real acquire against an isolated machine-global file. The reading
is given, and the reserve is set to 1 000 MiB. A build is named by a short label, which is
also its directory unless a test states another one.
"""

from __future__ import annotations

import json
import os
import sys
import time
from argparse import Namespace

import pytest
from _build_queue_fixtures import build_queue, isolated_base

_build_memory = sys.modules['_build_memory']
MIB = 1024 * 1024
SHORT, AMPLE = 900, 9000


class _Machine:
    """The builds of one isolated machine and the memory it reports."""

    def __init__(self, base: dict, monkeypatch) -> None:
        self._path = base['queue_path']
        self._root = base['base']
        self._home = base['home']
        self._monkeypatch = monkeypatch

    def memory(self, available: int | None) -> None:
        reading = None if available is None else _build_memory.MemoryReading(available * MIB, 10_000 * MIB)
        self._monkeypatch.setattr(_build_memory, 'read_memory', lambda _path=None: reading)

    def reserve(self, megabytes: int) -> None:
        (self._home / 'marshalld').mkdir(exist_ok=True)
        config = {'version': 1, 'build': {'queue': {'memory_reserve_mb': megabytes}}}
        (self._home / 'marshalld' / 'machine-config.json').write_text(json.dumps(config), encoding='utf-8')

    def directory(self, name: str) -> str:
        return str((self._root / name).resolve())

    def ask(self, name: str, *, directory: str = '', **build) -> dict:
        """Let build ``name`` ask to start; a second call is its re-poll."""
        result: dict = build_queue.run_directory_acquire(
            Namespace(
                directory=self.directory(directory or name),
                plan_id=name,
                command='verify',
                pid=os.getpid(),
                ticket=f't-{name}',
                **build,
            )
        )
        return result

    def starts(self, name: str, **build) -> bool:
        return bool(self.ask(name, **build)['admission'] == 'admitted')

    def finish(self, name: str) -> None:
        build_queue.run_directory_release(Namespace(directory=self.directory(name), ticket=f't-{name}'))

    def state(self) -> dict:
        content: dict = json.loads(self._path.read_text(encoding='utf-8'))
        return content

    def age(self, name: str, seconds: float) -> None:
        """Let the running build ``name`` have started ``seconds`` ago."""
        state = self.state()
        state['directory_locks'][self.directory(name)]['acquired_at'] = time.time() - seconds
        self._path.write_text(json.dumps(state), encoding='utf-8')

    def serve(self, *jobs: dict) -> None:
        build_queue.exchange_server_jobs(os.getpid(), lambda _builds: list(jobs))

    def job(self, name: str, *, state: str = 'running') -> dict:
        now = time.time()
        return {
            'job_id': f'job-{name}',
            'state': state,
            'directory': self.directory(name),
            'plan_id': name,
            'command': 'verify',
            'no_parallel': False,
            'ts': now - 600,
            'acquired_at': now - 600,
        }


@pytest.fixture
def machine(isolated_base: dict, monkeypatch) -> _Machine:
    machine = _Machine(isolated_base, monkeypatch)
    machine.reserve(1000)
    return machine


@pytest.fixture
def one_runs(machine: _Machine) -> _Machine:
    """A machine on which one build has run for ten minutes."""
    assert machine.starts('running')
    machine.age('running', 600)
    return machine


@pytest.mark.parametrize(('available', 'started'), [(SHORT, False), (AMPLE, True)], ids=['short', 'control-ample'])
def test_a_build_does_not_start_beside_another_while_memory_is_short(one_runs, available, started):
    one_runs.memory(available)

    assert one_runs.starts('next') is started


def test_the_wait_names_memory_with_the_available_and_the_required_amount(one_runs):
    one_runs.memory(SHORT)

    reply = one_runs.ask('next')

    assert (reply['admission'], reply['waiting_reason'], reply['waiting_on']) == ('blocked', 'memory', {})
    assert reply['memory'] == {'available_mb': SHORT, 'required_mb': 1000}


def test_a_build_starts_at_once_when_no_other_build_runs(machine):
    """The control is the same reading beside a running build."""
    machine.memory(1)

    assert machine.starts('first')
    assert not machine.starts('second')


def test_a_build_that_runs_alone_never_waits_for_memory(one_runs):
    """It waits for the running build and no longer; an ordinary build is the control."""
    one_runs.memory(1)
    assert not one_runs.starts('lone', no_parallel=True)
    assert 'waits_for' not in one_runs.state()['directory_waiters'][0]

    one_runs.finish('running')

    assert one_runs.starts('lone', no_parallel=True)
    assert not one_runs.starts('ordinary')


def test_a_held_build_starts_when_memory_comes_back_without_a_build_ending(one_runs):
    one_runs.memory(SHORT)
    assert not one_runs.starts('next')

    one_runs.memory(AMPLE)

    assert one_runs.starts('next')
    assert one_runs.state()['directory_waiters'] == []


def test_a_held_build_starts_when_the_other_build_has_ended(one_runs):
    one_runs.memory(SHORT)
    assert not one_runs.starts('next')

    one_runs.finish('running')

    assert one_runs.starts('next')


def test_builds_that_arrive_together_do_not_all_start_on_one_reading(one_runs):
    """Each build that just started adds one reserve: 3 500 MiB is room for three more."""
    one_runs.memory(3500)

    started = [one_runs.starts(f'build-{number}') for number in range(5)]

    assert started == [True, True, True, False, False]


def test_a_later_build_does_not_pass_one_that_waits_for_memory(one_runs):
    """The control is the same later build with nothing waiting ahead of it."""
    one_runs.memory(SHORT)
    assert not one_runs.starts('earlier')

    one_runs.memory(1500)

    assert not one_runs.starts('later')
    assert one_runs.starts('earlier')
    one_runs.finish('earlier')
    assert one_runs.starts('later')


def test_the_builds_start_in_their_order_once_memory_is_back(one_runs):
    one_runs.memory(SHORT)
    for name in ('first', 'second'):
        assert not one_runs.starts(name)

    one_runs.memory(AMPLE)

    assert not one_runs.starts('second')
    assert one_runs.starts('first')
    assert one_runs.starts('second')


def test_a_build_held_by_its_directory_and_by_memory_names_the_directory(one_runs):
    """It would not start with more memory either, so it keeps nobody waiting for memory."""
    one_runs.memory(SHORT)

    reply = one_runs.ask('same', directory='running')

    assert reply['waiting_reason'] == 'directory'
    assert 'waits_for' not in one_runs.state()['directory_waiters'][0]
    one_runs.memory(1500)
    assert one_runs.starts('other')


def test_the_waiter_record_says_that_it_waits_for_memory_and_how_much(one_runs):
    one_runs.memory(SHORT)

    one_runs.ask('next')

    waiter = one_runs.state()['directory_waiters'][0]
    assert (waiter['waits_for'], waiter['memory']) == ('memory', {'available_mb': SHORT, 'required_mb': 1000})


def test_the_child_of_an_admitted_job_is_not_asked_again(machine):
    """The server asked when it admitted the job; the control is an in-process build."""
    machine.serve(machine.job('server'), machine.job('other'))
    machine.memory(1)

    assert machine.starts('child', directory='server', job_id='job-server')
    assert not machine.starts('in-process')


def test_the_child_of_an_admitted_job_passes_a_build_of_its_directory_that_waits_for_memory(machine):
    """That build waits for the job itself to end; an in-process build is the control and keeps the order."""
    machine.serve(machine.job('other'))
    machine.memory(SHORT)
    assert machine.ask('held', directory='server')['waiting_reason'] == 'memory'
    machine.serve(machine.job('other'), machine.job('server'))

    assert machine.ask('later', directory='server')['waiting_reason'] == 'directory'
    assert machine.starts('child', directory='server', job_id='job-server')


def test_the_child_of_an_admitted_job_waits_for_the_build_that_holds_its_directory(machine):
    machine.memory(AMPLE)
    assert machine.starts('holder', directory='server')
    machine.serve(machine.job('server'))

    reply = machine.ask('child', directory='server', job_id='job-server')

    assert (reply['admission'], reply['waiting_reason']) == ('blocked', 'directory')


@pytest.mark.parametrize(('state', 'started'), [('running', False), ('queued', True)])
def test_a_running_server_job_counts_as_a_build_that_runs(machine, state, started):
    machine.serve(machine.job('server', state=state))
    machine.memory(SHORT)

    assert machine.starts('in-process') is started


def test_a_server_job_that_waits_for_memory_is_not_passed(machine):
    """The control is the same queued job without the mark."""
    waiting = {**machine.job('server', state='queued'), 'waits_for': 'memory'}
    machine.serve(machine.job('running'), waiting)
    machine.memory(1500)
    assert not machine.starts('in-process')

    machine.serve(machine.job('running'), machine.job('server', state='queued'))

    assert machine.starts('in-process')


def test_a_caller_whose_bound_has_run_out_starts_without_the_rule(one_runs):
    one_runs.memory(SHORT)
    assert not one_runs.starts('next')

    assert one_runs.starts('next', ignore_memory=True)


def test_a_caller_whose_bound_has_run_out_still_waits_for_its_directory(one_runs):
    one_runs.memory(SHORT)

    reply = one_runs.ask('same', directory='running', ignore_memory=True)

    assert (reply['admission'], reply['waiting_reason']) == ('blocked', 'directory')


def test_a_reserve_of_zero_holds_nothing_back(one_runs):
    """The control is the same reading under the reserve set before."""
    one_runs.memory(1)
    assert not one_runs.starts('held')

    one_runs.reserve(0)

    assert one_runs.starts('next')


def test_a_machine_without_a_reading_holds_nothing_back(one_runs):
    one_runs.memory(None)

    assert one_runs.starts('next')


def test_a_running_build_is_never_ended_for_memory(one_runs):
    one_runs.memory(1)
    one_runs.ask('next')

    assert list(one_runs.state()['directory_locks']) == [one_runs.directory('running')]
