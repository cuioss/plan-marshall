#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Three states the control script finds a server in: dead with files, another program's pid, silent.

No server is started and no signal reaches a process: the spawn and the signal are
stand-ins, and the process id in the pidfile is the test's own.
"""

from __future__ import annotations

import json
import os

import pytest

from conftest import load_script_module, parse_ns

control = load_script_module('plan-marshall', 'manage-build-server', 'manage_build_server.py', register=False)

_DRAIN_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'drain', register=False)
_START_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'start', register=False)
_STATUS_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'status', register=False)

_DEAD_PID = 2**22 - 1  # above any process id the machine gives out
_SERVER = ['/usr/bin/python3', control.marshalld.__file__, 'run']
_ANOTHER_PROGRAM = ['/usr/bin/python3', '/opt/another/program.py']


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A home of its own with a pidfile and a socket file; records every signal and spawn."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    control.marshalld.ensure_daemon_dir()
    control.marshalld.socket_path().touch()
    done: dict[str, list] = {'signals': [], 'spawns': []}
    monkeypatch.setattr(control, '_signal', lambda pid, signum: done['signals'].append((pid, signum)))
    monkeypatch.setattr(control, '_spawn_detached', lambda command, env: done['spawns'].append(command))
    monkeypatch.setattr(control, '_READINESS_WAIT_SECONDS', 0.2)
    monkeypatch.setattr(control, '_READINESS_POLL_SECONDS', 0.05)
    return done


def _pidfile(pid: int) -> None:
    control.marshalld.pidfile_path().write_text(f'{pid}\n', encoding='utf-8')


def _left() -> list[bool]:
    return [control.marshalld.pidfile_path().exists(), control.marshalld.socket_path().exists()]


def _actions() -> list[str]:
    path = control.marshalld.daemon_dir() / control.marshalld.LIFECYCLE_AUDIT_FILENAME
    lines = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    return [json.loads(line)['action'] for line in lines if line]


@pytest.mark.parametrize('exit_recorded', [False, True], ids=['a-death-without-a-record', 'control-a-recorded-exit'])
def test_a_drain_of_a_dead_server_removes_its_files_and_records_the_death(machine, exit_recorded):
    """A drain that finds only the files of a dead server removes them and says when no exit was recorded."""
    _pidfile(_DEAD_PID)
    if exit_recorded:
        control.marshalld.write_daemon_log('exit', pid=_DEAD_PID, reason='signal')

    drained = control.run_drain(_DRAIN_ARGS)

    assert (drained['was_running'], machine['signals'], _left()) == (False, [], [False, False])
    assert _actions() == ([] if exit_recorded else ['stale_state_cleaned'])


@pytest.mark.parametrize(
    ('argv', 'spawns', 'left', 'already_running'),
    [(_ANOTHER_PROGRAM, 1, [False, False], False), (_SERVER, 0, [True, True], True)],
    ids=['the-pid-of-another-program', 'control-the-pid-of-a-server'],
)
def test_a_start_over_the_pid_of_another_program_starts_a_server(
    machine, monkeypatch, argv, spawns, left, already_running
):
    """A live pid that is not a server is stale state: the start removes the files, signals nothing and spawns."""
    _pidfile(os.getpid())
    monkeypatch.setattr(control, '_read_process_argv', lambda pid: argv)

    started = control.run_start(_START_ARGS)

    assert (len(machine['spawns']), _left(), started['already_running']) == (spawns, left, already_running)
    assert machine['signals'] == []
    assert started['running'] is False


@pytest.mark.parametrize('silent', [True, False], ids=['a-silent-socket', 'control-a-socket-that-answers'])
def test_a_live_server_with_a_silent_socket_is_unreachable_and_is_left_alone(machine, monkeypatch, silent):
    """A live server that does not answer is reported as ``unreachable``; a start waits and replaces nothing."""
    _pidfile(os.getpid())
    answer = {'status': 'ok', 'pid': os.getpid(), 'version': control.marshalld.VERSION, 'in_flight': 0, 'queued': 0}
    monkeypatch.setattr(control, '_read_process_argv', lambda pid: _SERVER)
    monkeypatch.setattr(control, '_ask', lambda op, **_kwargs: None if silent else dict(answer))

    status = control.run_status(_STATUS_ARGS)
    started = control.run_start(_START_ARGS)

    assert (status['running'], status.get('reason')) == ((False, 'unreachable') if silent else (True, None))
    assert (started['running'], started['readiness']) == ((False, 'starting') if silent else (True, 'ready'))
    assert (started['already_running'], machine['spawns'], machine['signals'], _left()) == (True, [], [], [True, True])
