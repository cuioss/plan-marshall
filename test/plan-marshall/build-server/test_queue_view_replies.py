#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""What the build client, the build wrapper and the operator's status say about the queue.

The client and the wrapper are the real ones and their requests are answered by a real
in-memory daemon, so each test compares what callers read with the daemon's own list.
The time stands still except while somebody waits, so the times are compared exactly.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from typing import Any

import _build_execute_factory as factory
import _ledger_core
import _marshalld_scheduler
import _marshalld_submits
import _marshalld_supervisor
import marshalld
import pytest
from _build_daemon_fixtures import NOTATION, Clock, Server
from _build_execute import CaptureStrategy
from _build_extension_fixtures import execute_config
from _build_server_protocol import MARSHALLD_JOB_ENV
from toon_parser import parse_toon

from conftest import load_script_module, parse_ns

client = load_script_module('plan-marshall', 'build-server-client', 'build_server.py', register=False)
control = load_script_module('plan-marshall', 'manage-build-server', 'manage_build_server.py', register=False)

_STATUS_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'status', register=False)

_TIMES = (
    'eta',
    'expected_start_seconds',
    'expected_end_seconds',
    'latest_end_seconds',
    'expected_start_at',
    'expected_end_at',
    'latest_end_at',
)

_WRAPPER_WAIT = 1
"""The seconds one call of the wrapper waits here: one wait, which is asked for in whole seconds."""


def _client_args(*argv: str) -> Any:
    return client._build_arg_parser().parse_args(argv)


@pytest.fixture
def logged(monkeypatch) -> list[str]:
    """The messages the client writes to a log."""
    messages: list[str] = []
    monkeypatch.setattr(client, 'log_entry', lambda *entry: messages.append(str(entry)))
    return messages


@pytest.fixture
def clock(monkeypatch) -> Clock:
    """The time of the client, the wrapper, the operator script and the daemon."""
    daemon = (marshalld, _marshalld_scheduler, _marshalld_submits, _marshalld_supervisor)
    clock = Clock(monkeypatch, client, factory, control, *daemon)
    # A job takes its start from the function that its class was defined with, not from the module.
    progress = _marshalld_supervisor.JobProgress
    monkeypatch.setattr(marshalld, 'JobProgress', lambda: progress(start=clock.now, last_activity=clock.now))
    return clock


def _connect(monkeypatch, clock: Clock, answer: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
    """Let ``answer`` be the daemon that the client reaches; a wait takes its whole bound."""

    def call(request: dict[str, Any], **_kwargs: Any) -> dict[str, Any]:
        clock.sleep(request.get('bound', 0))
        return answer({**request, 'bound': 0})

    monkeypatch.setattr(client, '_call_daemon', call)


@pytest.fixture
def server(tmp_path, monkeypatch, logged, clock) -> Server:
    """A daemon that the client, the wrapper and the operator script reach."""
    bench = Server(tmp_path, monkeypatch)
    monkeypatch.delenv(MARSHALLD_JOB_ENV, raising=False)
    monkeypatch.setattr(client, '_handshake', lambda _path: ({'version': client.PROTOCOL_VERSION}, None))
    _connect(monkeypatch, clock, bench.answer)
    monkeypatch.setattr(client, 'compute_worktree_sha', lambda _path: 'sha')
    monkeypatch.setattr(client, 'run_preflight', lambda _args: {'preflight': 'ready'})
    monkeypatch.setattr(control, '_ask', lambda op, **_kwargs: bench.answer({'op': op}), raising=False)
    monkeypatch.setattr(_ledger_core, 'resolve_ledger_path', lambda: tmp_path / 'ledger.jsonl')
    monkeypatch.setattr(factory, '_load_build_server', lambda: client)
    monkeypatch.setattr(factory, '_DAEMON_WAIT_BOUND_SECONDS', _WRAPPER_WAIT)
    return bench


def _submit(server: Server, name: str, *flags: str) -> dict[str, Any]:
    tree = server.tree(name)
    command = ['python3', f'{tree}/.plan/execute-script.py', NOTATION, 'run', '--command-args', 'verify', *flags]
    reply: dict[str, Any] = client.run_submit(
        _client_args('submit', '--command', json.dumps(command), '--project-path', tree)
    )
    return reply


def _wait(job_id: str, bound: int = 0) -> dict[str, Any]:
    reply: dict[str, Any] = client.run_wait(_client_args('wait', '--job-id', job_id, '--bound', str(bound)))
    return reply


def _hand_back(server: Server, monkeypatch, name: str, *flags: str) -> dict[str, Any]:
    """Call the build wrapper for a build that outlives the call."""
    monkeypatch.setattr(sys, 'argv', ['pyproject_build.py', 'run', '--command-args', 'verify', *flags])
    config = execute_config(factory, CaptureStrategy.STDOUT_REDIRECT, tool_name='python')
    result, _ = factory._route_to_daemon(config, server.tree(name), None)
    assert result is not None
    return dict(result)


def _row(job_id: str) -> dict[str, Any]:
    rows: list[dict[str, Any]] = client.run_queue(_client_args('queue'))['builds']
    return next(row for row in rows if row['job_id'] == job_id)


def _times(reply: dict[str, Any]) -> dict[str, Any]:
    return {name: reply[name] for name in _TIMES}


@pytest.mark.parametrize('slots', [1, 2], ids=['queued', 'running'])
def test_every_reply_states_the_expected_end_of_the_list(server, monkeypatch, slots):
    """Each reply is compared with the list of the same moment."""

    async def scenario(bench: Server) -> None:
        bench.learn('a', 300)
        bench.learn('b', 100)
        await bench.submit('a/w1')
        expected_end = 400 if slots == 1 else 100

        submitted = _submit(bench, 'b/w1')
        job_id = submitted['job_id']
        waited = _wait(job_id)
        row = _row(job_id)

        assert row['expected_end_seconds'] == expected_end
        assert _times(submitted) == _times(waited) == _times(row)

        handed_back = _hand_back(bench, monkeypatch, 'b/w1')
        row = _row(job_id)

        assert handed_back['job_id'] == job_id
        assert row['expected_end_seconds'] == expected_end - _WRAPPER_WAIT
        assert _times(handed_back) == _times(row)

    server.run(scenario, slots=slots)


def test_a_reply_without_an_estimate_still_states_the_latest_end(server, monkeypatch):
    """The control: the same build, of a repository without a history."""

    async def scenario(bench: Server) -> None:
        submitted = _submit(bench, 'b/w1')
        replies = [submitted, _wait(submitted['job_id']), _hand_back(bench, monkeypatch, 'b/w1')]

        for reply in replies:
            assert reply['eta'] == reply['expected_end_seconds'] == reply['expected_end_at'] == 'n/a'
        assert [reply['latest_end_seconds'] for reply in replies] == [1800, 1800, 1800 - _WRAPPER_WAIT]

    server.run(scenario)


@pytest.mark.parametrize(('flags', 'alone'), [(['--no-parallel'], True), ([], False)], ids=['flagged', 'control'])
def test_every_reply_says_whether_the_build_runs_alone(server, monkeypatch, flags, alone):
    async def scenario(bench: Server) -> None:
        submitted = _submit(bench, 'a/w1', *flags)
        job_id = submitted['job_id']
        handed_back = _hand_back(bench, monkeypatch, 'a/w1', *flags)
        replies = [submitted, _wait(job_id), handed_back, _row(job_id)]
        replies += [row for row in control.run_status(_STATUS_ARGS)['builds'] if row['job_id'] == job_id]
        await bench.finish('a/w1')
        final = _wait(job_id, bound=1)

        assert final['job_status'] == 'success'
        assert [reply['no_parallel'] for reply in [*replies, final]] == [alone] * 6

    server.run(scenario)


def test_a_daemon_that_does_not_state_the_flag_reads_unknown(server, monkeypatch, clock):
    """An install without the flag ignores it, so ``false`` would hide that it was not applied."""

    def older(request):
        if request['op'] == 'submit':
            return {'status': 'queued', 'job_id': 'J', 'attached': False, 'queued_behind': ''}
        return {'status': 'running', 'job_id': 'J', 'elapsed': 3, 'eta': 'n/a', 'last_progress': 0}

    _connect(monkeypatch, clock, older)

    replies = [_submit(server, 'a/w1', '--no-parallel'), _wait('J'), _hand_back(server, monkeypatch, 'a/w1')]

    assert [reply['no_parallel'] for reply in replies] == ['unknown'] * 3
    assert 'expected_end_seconds' not in replies[1], 'a time nobody stated is left out'


@pytest.mark.parametrize(('stated', 'eta'), [({}, 'n/a'), ({'no_parallel': False}, 86)], ids=['older', 'control'])
def test_the_eta_of_an_older_daemon_is_not_passed_on(server, monkeypatch, stated, eta):
    """That daemon states the whole expected duration under this name, not the time left."""
    running = {'status': 'running', 'job_id': 'J', 'elapsed': 60, 'eta': 86, 'last_progress': 0, **stated}
    monkeypatch.setattr(client, '_call_daemon', lambda _request, **_kwargs: running)

    assert _wait('J')['eta'] == eta


@pytest.mark.parametrize(
    ('first', 'slots', 'reason'),
    [(('a/w1', '--no-parallel'), 2, 'no_parallel'), (('b/w1',), 2, 'directory'), (('a/w1',), 1, 'slot')],
    ids=['flagged', 'directory', 'slot'],
)
def test_a_waiting_build_names_what_holds_it_back(server, monkeypatch, first, slots, reason):
    async def scenario(bench: Server) -> None:
        holder = await bench.submit(*first, args='compile')

        submitted = _submit(bench, 'b/w1')
        handed_back = _hand_back(bench, monkeypatch, 'b/w1')

        for reply in (submitted, _wait(submitted['job_id']), handed_back, _row(submitted['job_id'])):
            assert reply['waiting_reason'] == reason
            assert reply['waiting_on'] == ('' if reason == 'slot' else holder)

    server.run(scenario, slots=slots)


def test_a_session_that_submitted_nothing_reads_the_list(server, capsys, logged):
    async def scenario(bench: Server) -> None:
        bench.learn('a', 100)
        first = await bench.submit('a/w1')
        second = await bench.submit('a/w2')

        assert client.main(['queue']) == 0

        printed = parse_toon(capsys.readouterr().out)
        assert (printed['daemon'], printed['queue_view'], printed['in_process']) == ('up', 'listed', 'listed')
        assert (printed['in_flight'], printed['queued'], printed['max_slots']) == (1, 1, 1)
        assert [row['job_id'] for row in printed['builds']] == [first, second]
        assert [row['expected_end_seconds'] for row in printed['builds']] == [100, 200]
        assert [row['command'] for row in printed['builds']] == ['verify', 'verify']
        assert not [message for message in logged if 'verify' in message]

    server.run(scenario, slots=1)


def test_an_empty_queue_is_listed_as_empty(server):
    """The control of the two tests below: here an empty list is what the daemon said."""

    async def scenario(_bench: Server) -> None:
        reply = client.run_queue(_client_args('queue'))
        assert (reply['daemon'], reply['queue_view'], reply['builds']) == ('up', 'listed', [])

        status = control.run_status(_STATUS_ARGS)
        assert (status['running'], status['queue_view'], status['builds']) == (True, 'listed', [])

    server.run(scenario)


def test_a_stopped_daemon_is_named_with_the_remedy(server, monkeypatch):
    monkeypatch.setattr(client, '_handshake', lambda _path: (None, client.REASON_SOCKET_ABSENT))

    reply = client.run_queue(_client_args('queue'))

    assert (reply['daemon'], reply['reason']) == ('down', 'socket_absent')
    assert reply['queue_view'] == 'unreachable'
    assert 'manage_build_server start' in reply['message']
    assert 'builds' not in reply


@pytest.mark.parametrize(
    ('reason', 'remedy'),
    [
        ('version_mismatch', 'upgrade'),
        ('impostor_socket', 'status'),
        ('handshake_failed', 'status'),
        ('unreachable', 'status'),
        ('socket_absent', 'start'),
    ],
)
def test_a_daemon_that_cannot_be_asked_is_named_with_the_remedy_for_it(server, monkeypatch, reason, remedy):
    monkeypatch.setattr(client, '_handshake', lambda _path: (None, reason))

    reply = client.run_queue(_client_args('queue'))

    assert (reply['daemon'], reply['reason'], reply['queue_view']) == ('down', reason, 'unreachable')
    assert reply['message'].count('manage_build_server ') == 1
    assert f'manage_build_server {remedy}' in reply['message']


@pytest.mark.parametrize(
    ('reason', 'remedy'),
    [('no_pidfile', 'start'), ('dead', 'start'), ('stale_pid', 'start'), ('unreachable', 'upgrade')],
)
def test_the_status_of_a_daemon_that_does_not_answer_names_the_remedy(server, monkeypatch, reason, remedy):
    monkeypatch.setattr(control, '_ask', lambda _op, **_kwargs: None)
    monkeypatch.setattr(control, '_down_reason', lambda: reason)

    status = control.run_status(_STATUS_ARGS)

    assert (status['running'], status['reason'], status['queue_view']) == (False, reason, 'unreachable')
    assert f'manage_build_server {remedy}' in status['queue_view_message']
    assert 'builds' not in status


def test_a_running_daemon_whose_list_does_not_arrive_is_not_to_be_started(server, monkeypatch):
    monkeypatch.setattr(control, '_ask', lambda op, **_kwargs: {'status': 'ok'} if op == 'ping' else None)

    status = control.run_status(_STATUS_ARGS)

    assert (status['running'], status['queue_view'], 'builds' in status) == (True, 'unreachable', False)
    assert 'ask again' in status['queue_view_message']
    assert 'manage_build_server start' not in status['queue_view_message']


@pytest.mark.parametrize('arrives', [False, True], ids=['lost', 'control-arrives'])
def test_the_client_does_not_call_a_daemon_down_that_has_just_answered(server, monkeypatch, arrives):
    def call(_request, **_kwargs):
        if arrives:
            return {'status': 'ok', 'builds': []}
        raise TimeoutError('no reply in time')

    monkeypatch.setattr(client, '_call_daemon', call)

    reply = client.run_queue(_client_args('queue'))

    assert (reply['daemon'], 'builds' in reply) == ('up', arrives)
    if not arrives:
        assert (reply['reason'], reply['queue_view']) == ('unreachable', 'unreachable')
        assert 'ask again' in reply['message']
        assert 'manage_build_server start' not in reply['message']


@pytest.mark.parametrize(('ended', 'state'), [(True, 'success'), (False, 'running')], ids=['ended', 'control'])
def test_a_wait_without_a_bound_returns_the_result_of_an_ended_job(server, ended, state):
    async def scenario(bench: Server) -> None:
        job = await bench.submit('a/w1', '--no-parallel')
        if ended:
            await bench.finish('a/w1')

        reply = _wait(job)

        assert (reply['job_status'], reply['no_parallel']) == (state, True)

    server.run(scenario)


def test_a_daemon_without_the_operation_is_named_with_the_remedy(server, monkeypatch):
    def older(request, **_kwargs):
        if request['op'] == 'ping':
            return {'status': 'ok', 'version': client.PROTOCOL_VERSION, 'in_flight': 0, 'queued': 0}
        return {'status': 'error', 'error': 'unknown_op', 'op': request['op']}

    monkeypatch.setattr(client, '_call_daemon', older)
    monkeypatch.setattr(control, '_ask', lambda op, **_kwargs: older({'op': op}), raising=False)

    for reply in (client.run_queue(_client_args('queue')), control.run_status(_STATUS_ARGS)):
        assert reply['queue_view'] == 'unsupported'
        assert 'manage_build_server upgrade' in reply['queue_view_message' if 'running' in reply else 'message']
        assert 'builds' not in reply


@pytest.mark.parametrize(
    ('names', 'flagged', 'state'),
    [(['a/w1'], 'a/w1', 'running'), (['a/w1', 'b/w1'], 'b/w1', 'next'), (['a/w1'], None, 'none')],
    ids=['running', 'next', 'control'],
)
def test_status_says_where_the_build_that_runs_alone_stands(server, names, flagged, state):
    async def scenario(bench: Server) -> None:
        jobs = {name: await bench.submit(name, *(['--no-parallel'] if name == flagged else [])) for name in names}

        status = control.run_status(_STATUS_ARGS)

        assert (status['in_flight'], status['queued']) == (1, len(names) - 1)
        assert (status['no_parallel_state'], status['no_parallel_build']) == (state, jobs.get(flagged, ''))
        assert [row['job_id'] for row in status['builds']] == list(jobs.values())

    server.run(scenario)
