#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The run-alone rule of ``build_queue.run_directory_acquire``.

A build that states ``no_parallel`` runs alone on the machine: it starts once no
other build runs, and no build that came later starts before it. Every test drives
the real acquire against an isolated machine-global file and names builds by a short
label, which is also their directory unless a test states another one.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from argparse import Namespace

import pytest
from _build_queue_fixtures import build_queue, isolated_base

DEAD_PID = 999_999


class _Machine:
    """The builds of one isolated machine."""

    def __init__(self, base: dict) -> None:
        self._path = base['queue_path']
        self._root = base['base']

    def directory(self, name: str) -> str:
        return str((self._root / name).resolve())

    def ask(self, name: str, *, alone: bool = False, directory: str = '', job_id: str = '') -> dict:
        """Let build ``name`` ask to start; a second call is its re-poll."""
        result: dict = build_queue.run_directory_acquire(
            Namespace(
                directory=self.directory(directory or name),
                plan_id=name,
                command='verify',
                pid=os.getpid(),
                ticket=f't-{name}',
                no_parallel=alone,
                job_id=job_id,
            )
        )
        return result

    def starts(self, name: str, **build) -> bool:
        return bool(self.ask(name, **build)['admission'] == 'admitted')

    def finish(self, name: str, *, directory: str = '') -> None:
        build_queue.run_directory_release(Namespace(directory=self.directory(directory or name), ticket=f't-{name}'))

    def edit(self, change) -> None:
        state = json.loads(self._path.read_text(encoding='utf-8')) if self._path.exists() else {}
        change(state)
        self._path.write_text(json.dumps(state), encoding='utf-8')

    def serve(self, *jobs: dict, pid: int | None = None) -> None:
        """Publish jobs of a build server whose process id is ``pid``."""
        build_queue.exchange_server_jobs(pid or os.getpid(), lambda _builds: list(jobs))

    def job(self, name: str, *, state: str = 'running', alone: bool = False, ts: float | None = None) -> dict:
        return {
            'job_id': f'job-{name}',
            'state': state,
            'directory': self.directory(name),
            'plan_id': name,
            'command': 'verify',
            'no_parallel': alone,
            'ts': time.time() if ts is None else ts,
        }


@pytest.fixture
def machine(isolated_base: dict) -> _Machine:
    return _Machine(isolated_base)


# -- the turn of a build that runs alone --------------------------------------


@pytest.mark.parametrize(('alone', 'started'), [(True, False), (False, True)], ids=['alone', 'control-ordinary'])
def test_a_build_that_runs_alone_waits_for_the_builds_that_run(machine, alone, started):
    machine.ask('first')
    machine.ask('second')

    assert machine.starts('third', alone=alone) is started


def test_it_starts_when_the_last_running_build_has_finished(machine):
    machine.ask('first')
    machine.ask('second')
    machine.ask('lone', alone=True)

    machine.finish('first')
    assert not machine.starts('lone', alone=True)
    machine.finish('second')
    assert machine.starts('lone', alone=True)


@pytest.mark.parametrize(('alone', 'started'), [(True, False), (False, True)], ids=['alone', 'control-ordinary'])
def test_no_build_starts_while_one_runs_alone(machine, alone, started):
    assert machine.starts('running', alone=alone)

    assert machine.starts('other') is started


@pytest.mark.parametrize(('alone', 'started'), [(True, False), (False, True)], ids=['alone', 'control-ordinary'])
def test_a_later_build_does_not_pass_one_that_waits_to_run_alone(machine, alone, started):
    """Without this a steady stream of ordinary builds would hold it back for ever."""
    machine.ask('running')
    machine.ask('waiting', alone=alone, directory='running')

    assert machine.starts('later') is started


def test_an_earlier_waiting_build_goes_first(machine):
    machine.ask('running')
    machine.ask('earlier', directory='running')
    machine.ask('lone', alone=True)

    machine.finish('running')

    assert not machine.starts('lone', alone=True)
    assert machine.starts('earlier', directory='running')
    machine.finish('earlier', directory='running')
    assert machine.starts('lone', alone=True)


def test_two_builds_that_run_alone_take_turns_in_arrival_order(machine):
    machine.ask('running')
    machine.ask('lone-1', alone=True)
    machine.ask('lone-2', alone=True)
    machine.finish('running')

    assert not machine.starts('lone-2', alone=True)
    assert machine.starts('lone-1', alone=True)
    assert not machine.starts('lone-2', alone=True)
    machine.finish('lone-1')
    assert machine.starts('lone-2', alone=True)


def test_two_builds_of_one_directory_do_not_wait_for_each_other(machine):
    machine.ask('running')
    machine.ask('lone', alone=True, directory='shared')
    machine.ask('ordinary', directory='shared')
    machine.finish('running')

    assert machine.starts('lone', alone=True, directory='shared')
    machine.finish('lone', directory='shared')
    assert machine.starts('ordinary', directory='shared')


# -- what a waiting build is told ---------------------------------------------


def test_the_wait_names_the_build_that_runs_alone(machine):
    machine.ask('lone', alone=True)

    reply = machine.ask('other')

    assert reply['waiting_reason'] == 'no_parallel'
    assert reply['waiting_on']['plan_id'] == 'lone'
    assert reply['waiting_on']['no_parallel'] is True


def test_a_build_that_runs_alone_is_told_which_build_it_waits_for(machine):
    machine.ask('running')

    reply = machine.ask('lone', alone=True)

    assert reply['waiting_reason'] == 'run_alone'
    assert reply['waiting_on']['plan_id'] == 'running'


def test_a_directory_wait_keeps_its_own_reason(machine):
    machine.ask('running')

    assert machine.ask('other', directory='running')['waiting_reason'] == 'directory'


# -- a build whose process is gone --------------------------------------------


@pytest.mark.parametrize('field', ['directory_locks', 'directory_waiters'], ids=['while-running', 'while-waiting'])
@pytest.mark.parametrize(('pid', 'started'), [(DEAD_PID, True), (os.getpid(), False)], ids=['dead', 'control-live'])
def test_a_dead_build_that_ran_alone_blocks_nobody(machine, field, pid, started):
    record = {
        'directory': machine.directory('lone'),
        'plan_id': 'lone',
        'pid': pid if pid == DEAD_PID else os.getpid(),
        'ticket': 't-lone',
        'ts': time.time(),
        'acquired_at': time.time(),
        'no_parallel': True,
        'job_id': '',
    }
    machine.edit(
        lambda state: state.update({field: {record['directory']: record} if field == 'directory_locks' else [record]})
    )

    assert machine.starts('other') is started


# -- the jobs of the build server ---------------------------------------------


def test_a_build_that_runs_alone_waits_for_a_running_server_job(machine):
    """The job counts from its admission, before its child holds any directory."""
    machine.serve(machine.job('server'))

    reply = machine.ask('lone', alone=True)

    assert reply['admission'] == 'blocked'
    assert reply['waiting_on']['job_id'] == 'job-server'
    machine.serve()
    assert machine.starts('lone', alone=True)


@pytest.mark.parametrize('state', ['running', 'queued'])
@pytest.mark.parametrize(('alone', 'started'), [(True, False), (False, True)], ids=['alone', 'control-ordinary'])
def test_an_in_process_build_waits_for_a_server_job_that_runs_alone(machine, state, alone, started):
    machine.serve(machine.job('server', state=state, alone=alone))

    assert machine.starts('other') is started


def test_the_child_of_an_admitted_job_takes_its_directory_past_a_waiting_lone_build(machine):
    """The job is what the waiting build waits for, so holding the child would deadlock."""
    machine.serve(machine.job('server'))
    machine.ask('lone', alone=True, directory='server')

    assert machine.starts('child', directory='server', job_id='job-server')
    assert not machine.starts('lone', alone=True, directory='server')


def test_a_child_whose_admission_was_not_recorded_follows_the_rule_in_its_jobs_place(machine):
    """The daemon could not write the file: the child must not run beside a lone build."""
    machine.ask('lone', alone=True)
    machine.serve(machine.job('server', state='queued'))

    assert not machine.starts('child', directory='server', job_id='job-server')
    machine.finish('lone')
    assert machine.starts('child', directory='server', job_id='job-server')


@pytest.mark.parametrize(
    ('running_alone', 'job_alone', 'started'),
    [(True, False, False), (False, True, False), (False, False, True)],
    ids=['running-build-alone', 'job-alone', 'control-ordinary'],
)
def test_a_child_waits_for_a_running_build_that_its_admission_overlooked(machine, running_alone, job_alone, started):
    """An admission decided without the file is published later; the job then reads as running."""
    machine.ask('running', alone=running_alone)
    machine.serve(machine.job('server', alone=job_alone))
    child = {'directory': 'server', 'job_id': 'job-server', 'alone': job_alone}

    assert machine.starts('child', **child) is started
    if not started:
        machine.finish('running')
        assert machine.starts('child', **child)


def test_the_jobs_of_a_daemon_that_is_gone_block_nobody(machine):
    machine.serve(machine.job('server', alone=True), pid=DEAD_PID)

    assert machine.starts('other')


def test_the_child_that_outlived_its_daemon_still_runs_alone(machine):
    machine.serve(machine.job('server', alone=True))
    machine.ask('child', alone=True, directory='server', job_id='job-server')
    machine.edit(lambda state: state['server_jobs'][0].update(pid=DEAD_PID))

    assert not machine.starts('other')


def test_a_child_record_without_a_job_id_counts_as_its_job(machine):
    """A wrapper of an older install states no job id; its directory tells the job."""
    machine.serve(machine.job('server'))
    record = {'plan_id': 'server', 'pid': os.getpid(), 'acquired_at': time.time(), 'ticket': 't-old'}
    machine.edit(lambda state: state.update(directory_locks={machine.directory('server'): record}))
    seen: list = []
    build_queue.exchange_server_jobs(os.getpid(), lambda builds: seen.extend(builds) or [])

    assert [build.build_id for build in seen] == ['job-server']


def _name_by_pid_alone(record: dict, pid: int) -> None:
    """Let ``record`` name process ``pid`` the way a record without a start time does."""
    record['pid'] = pid
    record.pop('pid_started', None)


def test_a_killed_process_stops_blocking_at_once(machine):
    """The record of a really killed process, not a pid that never existed."""
    process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    try:
        machine.ask('lone', alone=True)
        lone = machine.directory('lone')
        machine.edit(lambda state: _name_by_pid_alone(state['directory_locks'][lone], process.pid))
        assert not machine.starts('other')
    finally:
        process.kill()
        process.wait()

    assert machine.starts('other')
