#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""What ``upgrade`` and ``stop`` report and write, with the server stood in for.

No server is started here: the process id, the signal, the spawn and the socket are
stand-ins, and the files are those of the test's own home.
"""

from __future__ import annotations

import copy
import json
import signal
from typing import Any

import pytest

from conftest import load_script_module, parse_ns

control = load_script_module('plan-marshall', 'manage-build-server', 'manage_build_server.py', register=False)

_UPGRADE_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'upgrade', register=False)
_STOP_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'stop', register=False)

_OLD, _NEW = 888, 999
_ROW = {
    'job_id': 'j1',
    'state': 'running',
    'route': 'server',
    'repository': '/r',
    'worktree': '/r/w',
    'command': 'verify',
}


class Machine:
    """A server stood in for: what it answers, and what the control script did to it."""

    def __init__(
        self,
        monkeypatch,
        *,
        in_flight: int = 0,
        queued: int = 0,
        exits: bool = True,
        silent: bool = False,
        dies: bool = True,
        given_away: bool = False,
        no_counts: bool = False,
        knows_upgrade: bool = False,
        pending: bool = False,
        successor: str = '',
        version: str = control.marshalld.VERSION,
    ):
        #: Whether an earlier upgrade of the server is pending.
        self.pending = pending
        #: The code of a server that another process starts as soon as this one is told to stop.
        self.successor = successor
        monkeypatch.setattr(control, '_running_binary_path', lambda pid: successor if pid == _NEW else None)
        #: The protocol version the server states.
        self.version = version
        #: Whether the server answers a ping without saying how many builds it has.
        self.no_counts = no_counts
        #: Whether the server knows the request that makes an upgrade pending.
        self.knows_upgrade = knows_upgrade
        #: The servers a process was started for, to carry their upgrade out.
        self.carried: list[int] = []
        monkeypatch.setattr(control, '_new_version_problem', lambda: '')
        monkeypatch.setattr(control, '_start_carrier', self._carry)
        self.alive: int | None = _OLD
        self.signals: list[int] = []
        self.spawned = 0
        self.exits, self.silent, self.counts = exits, silent, {'in_flight': in_flight, 'queued': queued}
        #: Whether SIGKILL ends the server; ``exits`` says the same of SIGTERM.
        self.dies = dies
        #: Whether the server exits on SIGTERM and another program gets its pid at once.
        self.given_away = given_away
        #: The pid that now belongs to a program that is not a build server.
        self.foreign: int | None = None
        control.marshalld.ensure_daemon_dir()
        control.marshalld.pidfile_path().write_text(f'{_OLD}\n', encoding='utf-8')
        control.marshalld.socket_path().touch()
        monkeypatch.setattr(control, '_running_pid', lambda: self.alive)
        monkeypatch.setattr(control, '_is_foreign_pid', lambda pid: pid == self.foreign)
        monkeypatch.setattr(control, '_signal', self._signal)
        monkeypatch.setattr(control, '_wait_for_exit', lambda pid, grace: self.alive != pid)
        monkeypatch.setattr(control, '_spawn_detached', self._spawn)
        monkeypatch.setattr(control, '_ask', self._ask)
        monkeypatch.setattr(control, '_wait_for_ready', lambda *_a, **_k: (True, self._ask('ping'), 0.01))

    def _signal(self, pid: int, signum: int) -> None:
        self.signals.append(signum)
        if self.given_away and signum == signal.SIGTERM:
            # The pid stays alive, but it is another program's now, and that one answers nothing.
            self.foreign, self.silent = pid, True
            return
        if self.exits or (signum == signal.SIGKILL and self.dies):
            self.alive = _NEW if self.successor else None

    def _spawn(self, _command: list[str], _env: dict[str, str]) -> None:
        self.spawned += 1
        self.alive, self.silent, self.counts = _NEW, False, {'in_flight': 0, 'queued': 0}

    def _ask(self, op: str, **_kwargs: Any) -> dict[str, Any] | None:
        if self.alive is None or self.silent:
            return None
        if op == 'queue':
            return {'status': 'ok', 'in_process': 'listed', 'builds': [_ROW] if any(self.counts.values()) else []}
        counts = {} if self.no_counts else self.counts
        upgrade = 'pending' if self.pending and self.alive == _OLD else 'none'
        return {'status': 'ok', 'pid': self.alive, 'version': self.version, 'upgrade': upgrade, **counts}

    def _carry(self, server_pid: int) -> tuple[dict[str, Any], int]:
        """Stand in for the started process: an older server answers that it does not know the request."""
        self.carried.append(server_pid)
        if not self.knows_upgrade:
            return {'status': 'error', 'error': 'unknown_op'}, 4242
        return {'status': 'pending', 'waits_for': [_ROW['job_id']], 'replaced': False}, 4242

    def files(self) -> dict[str, bytes]:
        directory = control.marshalld.daemon_dir()
        return {path.name: path.read_bytes() for path in sorted(directory.iterdir()) if path.is_file()}


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    return tmp_path


def _upgrade(force: bool = False) -> dict[str, Any]:
    args = copy.copy(_UPGRADE_ARGS)
    args.force = force
    result: dict[str, Any] = control.run_upgrade(args)
    return result


def _actions() -> list[str]:
    path = control.marshalld.daemon_dir() / control.marshalld.LIFECYCLE_AUDIT_FILENAME
    lines = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    return [json.loads(line)['action'] for line in lines if line]


@pytest.mark.parametrize(
    ('counts', 'refused'),
    [({'in_flight': 1}, True), ({'queued': 1}, True), ({}, False)],
    ids=['a-running-build', 'a-queued-build', 'control-an-idle-server'],
)
def test_a_refused_upgrade_sends_no_signal_and_writes_nothing(home, monkeypatch, counts, refused):
    """An upgrade that finds builds names them and the way on, and touches neither the server nor a file."""
    machine = Machine(monkeypatch, **counts)
    before = machine.files()

    result = _upgrade()

    assert (machine.signals, machine.spawned) == (([], 0) if refused else ([signal.SIGTERM], 1))
    assert result['status'] == ('error' if refused else 'success')
    if refused:
        assert (result['reason'], result['error'], result['serving']) == ('builds_in_flight', 'builds_in_flight', 'old')
        assert result['builds'] == [
            {name: _ROW[name] for name in ('job_id', 'state', 'repository', 'worktree', 'command')}
        ]
        assert '--force' in result['message']
        assert (result['in_flight'], result['queued']) == (counts.get('in_flight', 0), counts.get('queued', 0))
        assert machine.files() == before


@pytest.mark.parametrize('knows', [True, False], ids=['a-server-that-knows-the-request', 'control-an-older-server'])
def test_a_busy_server_that_knows_the_request_is_handed_the_upgrade(home, monkeypatch, knows):
    """The upgrade of a busy server is pending and signals nothing; an older server is refused as before."""
    machine = Machine(monkeypatch, in_flight=1, knows_upgrade=knows)

    result = _upgrade()

    assert (machine.signals, machine.spawned, machine.carried) == ([], 0, [_OLD])
    assert (result['serving'], result['pid']) == ('old', _OLD)
    if knows:
        assert (result['status'], result['upgrade'], result['waits_for']) == ('success', 'pending', ['j1'])
        assert _actions() == ['upgrade_pending']
    else:
        assert (result['status'], result['reason']) == ('error', 'builds_in_flight')
        assert _actions() == []


@pytest.mark.parametrize(
    ('pending', 'accepts'),
    [(True, True), (True, False), (False, False)],
    ids=['it-has-not-left-yet', 'it-has-handed-its-queue-over', 'control-no-upgrade-is-pending'],
)
def test_a_server_whose_upgrade_is_pending_gets_no_signal_when_its_builds_have_ended(
    home, monkeypatch, pending, accepts
):
    """It leaves by itself; a signal would make this upgrade report the new server as the old one."""
    machine = Machine(monkeypatch, pending=pending, knows_upgrade=accepts)

    result = _upgrade()

    assert (machine.signals, machine.spawned) == (([], 0) if pending else ([signal.SIGTERM], 1))
    assert (result['status'], result.get('upgrade')) == ('success', 'pending' if pending else None)
    assert result['serving'] == ('old' if pending else 'new')


@pytest.mark.parametrize('present', [True, False], ids=['of-this-version', 'control-of-other-code'])
def test_a_server_that_another_process_started_in_place_of_the_old_one_is_the_new_one(home, monkeypatch, present):
    """It counts as the new server when it runs the code this upgrade would have started."""
    resolved = control._resolve_daemon_command()[2]
    machine = Machine(monkeypatch, successor=resolved if present else '/elsewhere/marshalld.py')

    result = _upgrade()

    assert (machine.signals, machine.spawned, result['pid']) == ([signal.SIGTERM], 0, _NEW)
    expected = ('success', 'new', False) if present else ('error', 'old', True)
    assert (result['status'], result['serving'], result['already_running']) == expected
    assert control.marshalld.socket_path().exists()


@pytest.mark.parametrize('same', [False, True], ids=['another-version', 'control-the-same-version'])
def test_a_queue_is_not_handed_to_a_server_its_sessions_cannot_talk_to(home, monkeypatch, same):
    """A busy server of another protocol version is left as it is and is asked for nothing."""
    version = control.marshalld.VERSION if same else 'another'
    machine = Machine(monkeypatch, in_flight=1, knows_upgrade=True, version=version)
    before = machine.files()

    result = _upgrade()

    assert (machine.signals, machine.spawned, machine.carried) == ([], 0, [_OLD] if same else [])
    assert (result['status'], result.get('reason')) == (('success', None) if same else ('error', 'builds_in_flight'))
    if not same:
        assert (result['serving'], result['running_version'], machine.files()) == ('old', 'another', before)


@pytest.mark.parametrize(('flags', 'force'), [(('--force',), True), ((), False)], ids=['--force', 'control-no-flag'])
def test_upgrade_takes_the_flag_that_forces_it(flags, force):
    """``upgrade --force`` is part of the command line, and an upgrade without it is not forced."""
    args = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'upgrade', *flags, register=False)

    assert getattr(args, 'force', False) is force


@pytest.mark.parametrize('force', [True, False], ids=['forced', 'not-forced'])
def test_a_forced_upgrade_replaces_a_busy_server(home, monkeypatch, force):
    """``--force`` is the one thing that lets an upgrade end the builds of a busy server."""
    machine = Machine(monkeypatch, in_flight=1)

    result = _upgrade(force=force)

    assert (machine.signals, machine.spawned) == (([signal.SIGTERM], 1) if force else ([], 0))
    assert (result['status'], result['serving']) == (('success', 'new') if force else ('error', 'old'))


@pytest.mark.parametrize(
    ('state', 'serving', 'status', 'signals'),
    [
        ({}, 'new', 'success', [signal.SIGTERM]),
        ({'exits': False}, 'new', 'success', [signal.SIGTERM, signal.SIGKILL]),
    ],
    ids=['the-old-server-exits', 'the-old-server-stays-and-answers'],
)
def test_an_upgrade_says_which_server_serves_and_leaves_one(home, monkeypatch, state, serving, status, signals):
    """A server that was told to stop is replaced, whether it exits or answers on."""
    machine = Machine(monkeypatch, **state)

    result = _upgrade()

    assert (result['serving'], result['status'], machine.signals) == (serving, status, signals)
    assert machine._ask('ping') is not None
    assert result['pid'] == (_NEW if serving == 'new' else _OLD)


@pytest.mark.parametrize(
    ('state', 'force', 'refused'),
    [
        ({'silent': True}, False, True),
        ({'no_counts': True}, False, True),
        ({'silent': True, 'exits': False}, True, False),
        ({}, False, False),
    ],
    ids=['it-does-not-answer', 'it-reports-no-counts', 'it-does-not-answer-and-is-forced', 'control-it-is-idle'],
)
def test_a_live_server_that_does_not_say_what_it_builds_is_replaced_only_when_forced(
    home, monkeypatch, state, force, refused
):
    """A server that may be building is left as it is, with its own reason and the way on."""
    machine = Machine(monkeypatch, **state)
    before = machine.files()

    result = _upgrade(force=force)

    if refused:
        assert (result['status'], result['reason'], result['serving']) == ('error', 'server_state_unknown', 'old')
        assert '--force' in result['message']
        assert (machine.signals, machine.spawned, machine.files()) == ([], 0, before)
    else:
        assert (result['status'], result['serving'], result['pid'], machine.spawned) == ('success', 'new', _NEW, 1)
        assert machine.signals == ([signal.SIGTERM, signal.SIGKILL] if force else [signal.SIGTERM])


@pytest.mark.parametrize(
    ('state', 'force', 'serving', 'status', 'reason', 'spawned'),
    [
        ({'in_flight': 1, 'exits': False}, True, 'new', 'success', None, 1),
        ({'in_flight': 1, 'exits': False, 'dies': False}, True, 'none', 'error', 'drain_did_not_exit', 0),
        ({'in_flight': 1}, False, 'old', 'error', 'builds_in_flight', 0),
    ],
    ids=[
        'forced-and-the-old-server-answers-on',
        'forced-and-the-old-server-cannot-be-ended',
        'control-not-forced-and-nothing-signalled',
    ],
)
def test_a_server_that_was_told_to_stop_is_never_the_one_that_serves(
    home, monkeypatch, state, force, serving, status, reason, spawned
):
    """A stopping server refuses every build and exits soon, so ``serving: old`` is only for one left alone."""
    machine = Machine(monkeypatch, **state)

    result = _upgrade(force=force)

    assert (result['serving'], result['status'], result.get('reason')) == (serving, status, reason)
    assert machine.spawned == spawned
    assert not (machine.signals and result['serving'] == 'old')
    assert result['pid'] == {'new': _NEW, 'old': _OLD, 'none': None}[serving]


@pytest.mark.parametrize(
    ('state', 'signals', 'killed'),
    [
        ({'given_away': True}, [signal.SIGTERM], False),
        ({'exits': False}, [signal.SIGTERM, signal.SIGKILL], True),
    ],
    ids=['the-pid-was-given-to-another-program-during-the-drain', 'control-the-pid-is-still-the-server'],
)
def test_an_upgrade_kills_only_a_pid_that_still_is_the_server(home, monkeypatch, state, signals, killed):
    """A pid another program got during the drain gets no kill: the old server is gone, and the new one starts."""
    machine = Machine(monkeypatch, **state)

    result = _upgrade()

    assert machine.signals == signals
    assert (result['old_daemon_killed'], result['drain_exited']) == (killed, not killed)
    assert (machine.spawned, result['serving'], result['status'], result['pid']) == (1, 'new', 'success', _NEW)


@pytest.mark.parametrize('exits', [False, True], ids=['it-has-to-be-killed', 'control-it-exits'])
def test_no_other_start_gets_through_until_the_old_server_is_gone(home, monkeypatch, exits):
    """The kill and what follows it would hit the server another process had started meanwhile."""
    machine = Machine(monkeypatch, exits=exits)
    kept_out: list[bool] = []
    send = machine._signal

    def look(pid: int, signum: int) -> None:
        with control._holding_start_lock() as free:
            kept_out.append(not free)
        send(pid, signum)

    monkeypatch.setattr(control, '_signal', look)

    assert _upgrade()['serving'] == 'new'
    assert kept_out == ([True] if exits else [True, True])


@pytest.mark.parametrize('submitted', [True, False], ids=['a-build-submitted-after-the-check', 'control-none'])
def test_an_upgrade_names_the_build_its_signal_ended(home, monkeypatch, submitted):
    """A build that arrives between the check and the signal is ended by the server and named in the result."""
    machine = Machine(monkeypatch)
    journal = control.marshalld.Journal()
    sent = machine._signal

    def signal_after_a_submit(pid: int, signum: int) -> None:
        if submitted:
            journal.record_spec('late', {'command': ['python3', 'x', 'n:s:c', 'run'], 'project_path': '/r/w'})
            journal.record_result('late', {'status': 'killed', 'reason': 'daemon_shutdown'})
        sent(pid, signum)

    monkeypatch.setattr(control, '_signal', signal_after_a_submit)

    result = _upgrade()

    assert result['status'] == 'success'
    assert (result.get('ended_builds') or []) == (['late'] if submitted else [])


@pytest.mark.parametrize('ended_by', ['the-stop', 'something-else'], ids=['a-forced-stop', 'control-found-dead'])
def test_a_forced_stop_is_not_recorded_as_an_unrecorded_death(home, monkeypatch, ended_by):
    """A server the stop itself had to kill has its record in the ``stop`` line and in no other."""
    machine = Machine(monkeypatch, exits=False)
    if ended_by != 'the-stop':
        machine.alive = None

    result = control.run_stop(_STOP_ARGS)

    assert not control.marshalld.pidfile_path().exists()
    if ended_by == 'the-stop':
        assert (result['forced'], machine.signals) == (True, [signal.SIGTERM, signal.SIGKILL])
        assert _actions() == ['stop']
    else:
        assert (result['was_running'], machine.signals) == (False, [])
        assert _actions() == ['stale_state_cleaned']
