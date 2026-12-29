#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The process that carries an upgrade out: when it starts the new version, and what it leaves alone."""

from __future__ import annotations

import contextlib
import os
import signal
from argparse import Namespace
from typing import Any

import _build_directory_state as directory_state
import _build_server_handover as handover
import pytest
from _poll_until import poll_until
from _real_server import Site, control, gone

_SERVER_PID = 4711
_ME = {'pid': 1, 'pid_started': 1}
_READY = {'status': 'ok', 'upgrade': 'pending', 'upgrade_waits_for': []}


class _Server:
    """A server that answers from a script; it is gone once the script of its pings has ended."""

    def __init__(self, monkeypatch, tmp_path) -> None:
        monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
        self.pings: list[dict[str, Any]] = []
        self.answers: list[dict[str, Any] | None] = []
        self.asked = 0
        monkeypatch.setattr(control, '_HANDOVER_POLL_SECONDS', 0.0)
        monkeypatch.setattr(control, '_new_version_problem', lambda: '')
        monkeypatch.setattr(control, '_ping', lambda: self.pings.pop(0) if self.pings else None)
        monkeypatch.setattr(control, '_ask', self._ask)
        monkeypatch.setattr(control.marshalld, 'pid_alive', lambda _pid: bool(self.pings))

    def _ask(self, op: str, **_fields: Any) -> dict[str, Any] | None:
        assert op == 'handover'
        self.asked += 1
        return self.answers.pop(0)


@pytest.fixture
def server(monkeypatch, tmp_path):
    return _Server(monkeypatch, tmp_path)


def _write_handover(server_pid: int) -> None:
    handover.handover_path().parent.mkdir(parents=True, exist_ok=True)
    handover.write_handover({'state': handover.STATE_HANDED_OVER, 'server_pid': server_pid, 'written_epoch': 1.0})


def test_a_handover_request_without_an_answer_is_sent_again(server):
    """The answer may be lost while the server hands its queue over; leaving then would start no server."""
    server.pings = [_READY, _READY]
    server.answers = [None, {'status': 'ok', 'handed_over': []}]

    assert control._await_handover(_SERVER_PID, _ME) == ''
    assert server.asked == 2


@pytest.mark.parametrize(
    ('written_by', 'reason'),
    [(_SERVER_PID, ''), (_SERVER_PID + 1, 'server_gone'), (None, 'server_gone')],
    ids=['it-handed-over', 'control-a-handover-of-another-server', 'control-no-handover'],
)
def test_a_server_that_is_gone_is_replaced_only_when_it_handed_its_queue_over(server, written_by, reason):
    """The lost answer and the exit come together; a server that was stopped or killed stays stopped."""
    server.pings = [_READY]
    server.answers = [None]
    if written_by is not None:
        _write_handover(written_by)

    assert control._await_handover(_SERVER_PID, _ME) == reason


@pytest.mark.parametrize(
    ('given_to', 'reason'),
    [
        ({'pid': 2, 'pid_started': 2}, 'upgrade_superseded'),
        ({'pid': 1, 'pid_started': 2}, 'upgrade_superseded'),
        (_ME, ''),
    ],
    ids=['a-later-upgrade', 'a-later-upgrade-with-the-same-pid', 'control-this-upgrade'],
)
def test_a_replaced_upgrade_starts_nothing_when_the_server_left_for_a_later_one(server, given_to, reason):
    """It was asleep while the later one got the queue: its own version is the older one."""
    handover.handover_path().parent.mkdir(parents=True, exist_ok=True)
    handover.write_handover(
        {'state': handover.STATE_HANDED_OVER, 'server_pid': _SERVER_PID, 'written_epoch': 1.0, 'carrier': given_to}
    )

    assert control._await_handover(_SERVER_PID, _ME) == reason


@pytest.mark.parametrize('breaks', [True, False], ids=['it-no-longer-loads', 'control-it-loads'])
def test_a_new_version_that_broke_meanwhile_is_not_waited_for(server, monkeypatch, breaks):
    """The server is not asked to leave, so it goes on with its queue when this process is gone."""
    server.pings = [_READY]
    server.answers = [{'status': 'ok', 'handed_over': []}]
    if breaks:
        monkeypatch.setattr(control, '_new_version_problem', lambda: 'it does not load')

    reason = control._await_handover(_SERVER_PID, _ME)

    assert (reason, server.asked) == (('new_version_cannot_start', 0) if breaks else ('', 1))


@pytest.mark.parametrize('reused', [True, False], ids=['another-server-has-its-pid', 'control-it-is-the-same-one'])
def test_only_the_server_that_accepted_the_upgrade_is_killed(server, monkeypatch, reused):
    """Its pid may be given to another build server between its exit and the look at it."""
    pid, started, signals = os.getpid(), [7], []

    def handed_over(_pid: int, _me: dict[str, Any]) -> str:
        started[0] += int(reused)
        return ''

    monkeypatch.setattr(directory_state, 'process_start', lambda _pid: started[0])
    monkeypatch.setattr(control.os, 'dup2', lambda *_descriptors: None)
    monkeypatch.setattr(control, '_ask', lambda _op, **_fields: {'status': 'pending'})
    monkeypatch.setattr(control, '_await_handover', handed_over)
    monkeypatch.setattr(control, '_wait_for_exit', lambda *_args: False)
    monkeypatch.setattr(control, '_is_foreign_pid', lambda _pid: False)
    monkeypatch.setattr(control, '_signal', lambda *sent: signals.append(sent))
    monkeypatch.setattr(control, '_start_daemon', lambda **_kwargs: {'running': False})
    _write_handover(pid)

    control.run_carry_upgrade(Namespace(server_pid=pid))

    assert signals == ([] if reused else [(pid, signal.SIGKILL)])


@pytest.mark.parametrize('held', [True, False], ids=['a-session-is-writing', 'control-nobody-is'])
@pytest.mark.parametrize('verb', ['stop', 'drain'])
def test_a_stop_beside_a_writer_that_pauses_is_no_success(monkeypatch, tmp_path, verb, held):
    """The writer puts the file back when it goes on, and a server may then follow."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    monkeypatch.setattr(handover, '_LOCK_WAIT_SECONDS', 0.05)
    control.marshalld.ensure_daemon_dir()
    _write_handover(_SERVER_PID)

    with handover._alone() if held else contextlib.nullcontext():
        result = getattr(control, f'run_{verb}')(Namespace())

    assert (result['status'], result.get('reason')) == (
        ('error', 'handover_not_removed') if held else ('success', None)
    )


@pytest.mark.parametrize(
    ('fault', 'certain'),
    [(PermissionError, False), (FileNotFoundError, True), (None, True)],
    ids=['the-lock-cannot-be-opened', 'control-there-is-no-directory', 'control-it-can'],
)
def test_a_queue_is_taken_back_for_certain_only_under_the_lock(monkeypatch, tmp_path, fault, certain):
    """A writer may hold a lock that this process cannot open, and put the file back."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    if fault is not FileNotFoundError:
        _write_handover(_SERVER_PID)
    if fault is PermissionError:
        monkeypatch.setattr(handover, '_LOCK_FILENAME', 'closed.lock')
        monkeypatch.setattr(handover.os, 'open', _raise_for('closed.lock', os.open))

    assert handover.clear_handover() is certain
    assert not handover.handover_path().exists()


def _raise_for(name: str, really_open: Any) -> Any:
    """Open every file but the one with this name, which only another user could open."""

    def opens(path: Any, *args: Any, **kwargs: Any) -> int:
        if os.path.basename(os.fspath(path)) == name:
            raise PermissionError(name)
        descriptor: int = really_open(path, *args, **kwargs)
        return descriptor

    return opens


@pytest.fixture
def site(monkeypatch):
    site = Site(monkeypatch)
    try:
        yield site
    finally:
        site.close()


def test_a_server_that_already_serves_is_left_as_it_is(site):
    """Another start was faster: its socket and its pid file stay, and no second server is started."""
    old = site.start()
    os.kill(old, signal.SIGKILL)
    poll_until(lambda: gone([old]), timeout_seconds=10, description='the old server to be gone')
    new = site.start()

    outcome = control._start_after_handover({'pid': old})

    assert (outcome['serving'], outcome['pid'], site.serving()) == ('new', new, new)
    assert len([line for line in site.daemon_log() if line['event'] == 'started']) == 2


@pytest.mark.parametrize('verb', ['stop', 'drain', 'control-it-exits-by-itself'])
def test_a_server_stopped_after_its_handover_stays_stopped(site, verb):
    """The operator's stop reaches the process that waits for the exit; without one the new server starts."""
    old = site.start()
    _write_handover(old)
    if verb in ('stop', 'drain'):
        assert getattr(control, f'run_{verb}')(Namespace())['was_running'] is True
    else:
        os.kill(old, signal.SIGTERM)

    outcome = control._start_after_handover({'pid': old})

    starts = len([line for line in site.daemon_log() if line['event'] == 'started'])
    if verb in ('stop', 'drain'):
        assert (outcome['started'], outcome['serving'], starts) == (False, 'none', 1)
        assert not handover.handover_path().exists()
    else:
        assert (outcome['started'], site.serving() != old, starts) == (True, True, 2)


@pytest.mark.parametrize('verb', ['stop', 'drain', 'control-no-verb'])
def test_a_handover_written_after_the_signal_starts_no_server_either(site, monkeypatch, verb):
    """The process that waits for the exit is as fast as it can be: it looks before the verb has cleaned up."""
    old = site.start()
    monkeypatch.setattr(control, '_READINESS_WAIT_SECONDS', 0.5)
    wait_for_exit, outcomes = control._wait_for_exit, []

    def exits(pid: int, grace: float) -> bool:
        monkeypatch.setattr(control, '_wait_for_exit', wait_for_exit)
        _write_handover(pid)
        gone_in_time: bool = wait_for_exit(pid, grace)
        outcomes.append(control._start_after_handover({'pid': pid}))
        return gone_in_time

    if verb == 'control-no-verb':
        os.kill(old, signal.SIGTERM)
        monkeypatch.setattr(control, '_READINESS_WAIT_SECONDS', 30.0)
        exits(old, 20.0)
    else:
        monkeypatch.setattr(control, '_wait_for_exit', exits)
        assert getattr(control, f'run_{verb}')(Namespace())['was_running'] is True

    starts = len([line for line in site.daemon_log() if line['event'] == 'started'])
    stopped = verb != 'control-no-verb'
    assert ([outcome['started'] for outcome in outcomes], starts) == ([not stopped], 1 if stopped else 2)
    assert not handover.handover_path().exists()


@pytest.mark.parametrize('verb', ['stop', 'drain', 'control-no-verb'])
def test_a_stop_between_the_two_servers_leaves_none(site, verb):
    """The old server is gone and the new one is not started yet: the queue is taken back all the same."""
    old = site.start()
    _write_handover(old)
    os.kill(old, signal.SIGTERM)
    poll_until(lambda: gone([old]), timeout_seconds=10, description='the old server to be gone')
    stopped = verb != 'control-no-verb'
    if stopped:
        assert getattr(control, f'run_{verb}')(Namespace())['was_running'] is False

    outcome = control._start_after_handover({'pid': old})

    starts = len([line for line in site.daemon_log() if line['event'] == 'started'])
    assert (outcome['started'], starts) == ((False, 1) if stopped else (True, 2))


@pytest.mark.parametrize('starting', [True, False], ids=['a-server-is-being-started', 'control-none-is'])
@pytest.mark.parametrize('verb', ['stop', 'drain'])
def test_a_stop_touches_nothing_of_a_server_that_is_being_started(monkeypatch, tmp_path, verb, starting):
    """Without a pid file it cannot be stopped: its socket and its queue stay, and the answer says so."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    control.marshalld.ensure_daemon_dir()
    control.marshalld.socket_path().touch()
    _write_handover(_SERVER_PID)
    held = control._acquire_start_lock() if starting else None
    try:
        result = getattr(control, f'run_{verb}')(Namespace())
    finally:
        control._release_start_lock(held)

    assert (result['was_running'], result.get('reason')) == (False, 'server_changing' if starting else None)
    assert control.marshalld.socket_path().exists() is starting
    assert handover.handover_path().exists() is starting


@pytest.mark.parametrize('stays', [True, False], ids=['the-handover-stays', 'control-it-is-removed'])
@pytest.mark.parametrize('running', [True, False], ids=['a-server-runs', 'between-the-two-servers'])
@pytest.mark.parametrize('verb', ['stop', 'drain'])
def test_a_stop_that_cannot_take_the_queue_back_is_no_success(site, monkeypatch, verb, running, stays):
    """The process that carries the upgrade may still start a server, and the answer says so."""
    pid = site.start() if running else _SERVER_PID
    _write_handover(pid)
    if stays:
        monkeypatch.setattr(control, 'clear_handover', lambda: False)

    result = getattr(control, f'run_{verb}')(Namespace())

    assert result['was_running'] is running
    if stays:
        assert (result['status'], result['reason'], result['error']) == ('error', *['handover_not_removed'] * 2)
        assert 'may still start' in result['message']
    else:
        assert (result['status'], 'error' in result) == ('success', False)


@pytest.mark.parametrize('killed_by', ['the-carrier', 'control-somebody-else'])
def test_a_server_the_carrier_had_to_kill_is_no_unrecorded_death(site, monkeypatch, killed_by):
    """Its own kill is in the line of the upgrade; a death nobody recorded gets a line of its own."""
    monkeypatch.setattr(control, '_DRAIN_GRACE_SECONDS', 0.5)
    old = site.start()
    _write_handover(old)
    os.kill(old, signal.SIGSTOP if killed_by == 'the-carrier' else signal.SIGKILL)

    outcome = control._start_after_handover({'pid': old})

    assert (outcome['serving'], site.serving() != old) == ('new', True)
    lines = site.lifecycle()
    upgraded = [line.get('old_daemon_killed', False) for line in lines if line['action'] == 'upgrade']
    unrecorded = [line for line in lines if line['action'] == 'stale_state_cleaned']
    assert (upgraded, len(unrecorded)) == (([True], 0) if killed_by == 'the-carrier' else ([False], 1))
