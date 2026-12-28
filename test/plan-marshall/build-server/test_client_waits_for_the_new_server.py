#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A client whose request finds no server waits for an announced new one, and only then.

The home is the test's own, so no socket exists and the real handshake answers
``socket_absent``. Where a server is needed, the two daemon seams of the client
(``_handshake`` and ``_call_daemon``) are replaced; no socket is opened.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import socket
import tempfile
import time
from argparse import Namespace
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import _build_execute_factory as factory
import _build_server_handover as handover
import _ledger_core as ledger_core
import pytest
from _build_directory_state import process_identity
from _build_execute import CaptureStrategy
from _build_extension_fixtures import execute_config
from _build_server_protocol import MARSHALLD_JOB_ENV, PROTOCOL_VERSION, recv_frame, send_frame
from _build_server_registry import register_project

from conftest import load_script_module, parse_ns

_BUNDLE = 'plan-marshall'
_SKILL = 'build-server-client'
_SCRIPT = 'build_server.py'

client = load_script_module(_BUNDLE, _SKILL, _SCRIPT, register=False)

_SUBMIT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'submit', '--command', '[]', register=False)
_WAIT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'wait', '--job-id', 'job-1', register=False)
_COMMAND = json.dumps(
    ['python3', '/tree/.plan/execute-script.py', 'plan-marshall:build-pyproject:pyproject_build', 'run']
)
_ANNOUNCED_SECONDS = 0.6
_QUEUED = {'status': 'queued', 'job_id': 'job-1'}
_LEAVING = {'status': 'refused', 'reason': handover.REFUSE_HANDOVER, handover.HANDOVER_SUBMIT_FLAG: True}


@pytest.fixture(autouse=True)
def _own_home(tmp_path, monkeypatch) -> None:
    """Keep the socket, the handover and the ledger in the test's own directory, and the waits short."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    monkeypatch.setattr(ledger_core, 'resolve_ledger_path', lambda: Path(tmp_path) / 'change-ledger.jsonl')
    monkeypatch.setattr(client, 'compute_worktree_sha', lambda _path: 'test-sha')
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
    monkeypatch.setattr(client, 'HANDOVER_RETRY_SECONDS', 0.05)
    monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', _ANNOUNCED_SECONDS)


def _announce() -> None:
    """Write the handover a leaving server writes, as of now."""
    handover.handover_path().parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    handover.write_handover({'state': handover.STATE_HANDED_OVER, 'written_epoch': time.time()})


def _submit(tmp_path: Path) -> dict[str, Any]:
    args: Namespace = copy.copy(_SUBMIT_ARGS)
    args.command = _COMMAND
    args.project_path = str(tmp_path)
    result: dict[str, Any] = client.run_submit(args)
    return result


def _wait() -> dict[str, Any]:
    result: dict[str, Any] = client.run_wait(copy.copy(_WAIT_ARGS))
    return result


def _server_after(monkeypatch, answers: list[dict[str, Any] | None]) -> list[dict[str, Any]]:
    """Serve one answer per try, in order; ``None`` is a try that finds no server. Returns the requests sent."""
    pending = list(answers)
    sent: list[dict[str, Any]] = []
    state: dict[str, Any] = {}

    def handshake(_path: Path) -> tuple[dict[str, Any] | None, str | None]:
        state['answer'] = pending.pop(0) if pending else None
        return ({'status': 'ok'}, None) if state['answer'] is not None else (None, 'socket_absent')

    def call(request: dict[str, Any], *, timeout: float) -> dict[str, Any]:
        sent.append(request)
        answer: dict[str, Any] = state['answer']
        return answer

    monkeypatch.setattr(client, '_handshake', handshake)
    monkeypatch.setattr(client, '_call_daemon', call)
    return sent


def test_a_submit_without_an_announced_server_falls_back_at_once(tmp_path):
    """CONTROL: a server that is only down costs the session no time and is a degraded build."""
    began = time.monotonic()

    result = _submit(tmp_path)

    assert (result['status'], result['reason'], result['fallback']) == ('degraded', 'socket_absent', 'in_process')
    assert time.monotonic() - began < _ANNOUNCED_SECONDS / 2


@pytest.mark.parametrize('verb', ['submit', 'wait'])
def test_a_request_waits_for_the_announced_server_and_then_builds_in_process(tmp_path, verb):
    """No server came in the announced time: the session builds itself, and no server is called down."""
    _announce()
    began = time.monotonic()

    result = _submit(tmp_path) if verb == 'submit' else _wait()

    assert (result['status'], result['reason'], result['fallback']) == ('degraded', 'handover_void', 'in_process')
    assert time.monotonic() - began >= _ANNOUNCED_SECONDS / 2


def test_a_submit_goes_to_the_new_server_as_soon_as_it_answers(tmp_path, monkeypatch):
    """Two tries find no server and the third finds the new one: the job is queued there once."""
    _announce()
    sent = _server_after(monkeypatch, [None, None, _QUEUED])

    result = _submit(tmp_path)

    assert (result['status'], result['job_status'], result['job_id']) == ('success', 'queued', 'job-1')
    assert [request['op'] for request in sent] == ['submit']
    assert sent[0][handover.HANDOVER_SUBMIT_FLAG] is True


def test_a_submit_the_leaving_server_refuses_is_sent_again_to_the_new_one(tmp_path, monkeypatch):
    """The old server still answers between its handover and its exit; its refusal is not the result."""
    _announce()
    sent = _server_after(monkeypatch, [_LEAVING, None, _QUEUED])

    result = _submit(tmp_path)

    assert (result['status'], result['job_id']) == ('success', 'job-1')
    assert len(sent) == 2


def test_the_refusal_of_a_leaving_server_stands_when_nothing_is_announced(tmp_path, monkeypatch):
    """CONTROL: without an announced handover the same answer is given back and nothing is tried twice."""
    sent = _server_after(monkeypatch, [_LEAVING, _QUEUED])

    result = _submit(tmp_path)

    assert (result['status'], result['reason']) == ('refused', handover.REFUSE_HANDOVER)
    assert len(sent) == 1


def _preflight(tmp_path: Path) -> dict[str, Any]:
    register_project(str(tmp_path), worktree_containers=[], notation_allowlist=[])
    result: dict[str, Any] = client.run_preflight(Namespace(project_path=str(tmp_path)))
    return result


@pytest.mark.parametrize('announced', [True, False], ids=['announced', 'control-only-down'])
def test_a_preflight_waits_for_the_announced_server_and_no_other(tmp_path, monkeypatch, announced):
    """Every routed build asks it first, so its ``down`` would send the build past the new server."""
    if announced:
        _announce()
    _server_after(monkeypatch, [None, None, {'status': 'ok'}])

    result = _preflight(tmp_path)

    assert (result['preflight'], result.get('reason')) == (('ready', None) if announced else ('down', 'socket_absent'))


def test_a_preflight_whose_announced_server_does_not_come_says_so(tmp_path):
    _announce()

    result = _preflight(tmp_path)

    assert (result['preflight'], result['reason']) == ('down', 'handover_void')


@pytest.mark.parametrize('announced', [True, False], ids=['announced', 'control-only-down'])
def test_a_routed_build_that_starts_between_the_servers_goes_to_the_new_one(tmp_path, monkeypatch, announced):
    """The build wrapper runs its preflight, its submit and its wait through the change of servers."""
    monkeypatch.delenv(MARSHALLD_JOB_ENV, raising=False)
    monkeypatch.setattr(factory, '_load_build_server', lambda: client)
    register_project(str(tmp_path), worktree_containers=[], notation_allowlist=[])
    if announced:
        _announce()
    ended = {'status': 'success', 'job_id': 'job-1', 'exit_code': 0, 'duration_seconds': 1, 'log_file': ''}
    sent = _server_after(monkeypatch, [None, None, {'status': 'ok'}, _QUEUED, ended])

    config = execute_config(factory, CaptureStrategy.TOOL_LOG_FLAG)
    result, reason = factory._route_to_daemon(config, str(tmp_path), 'plan-x')

    if announced:
        assert (result is not None and result['status'], reason) == ('success', '')
        assert [request['op'] for request in sent] == ['submit', 'wait']
    else:
        assert (result, reason, sent) == (None, 'socket_absent', [])


@pytest.mark.parametrize('announced', [True, False], ids=['announced', 'control-nothing-announced'])
def test_a_cancel_the_leaving_server_refuses_is_sent_to_the_new_one(tmp_path, monkeypatch, announced):
    """The job is with the new server by then; without one the caller reads why, and no ``--force`` is offered."""
    if announced:
        _announce()
    cancelled = {'status': 'ok', 'cancelled': True, 'job_status': 'queued'}
    sent = _server_after(monkeypatch, [_LEAVING, None, cancelled])
    args = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'cancel', '--job-id', 'job-1', register=False)
    args.project_path = str(tmp_path)

    result = client.run_cancel(args)

    if announced:
        assert (result['status'], result['cancelled'], len(sent)) == ('success', True, 2)
    else:
        assert (result['status'], result['reason'], len(sent)) == ('refused', handover.REFUSE_HANDOVER, 1)
        assert 'being replaced' in result['message']
        assert '--force' not in result['message']


@pytest.mark.parametrize(
    ('announced', 'comes', 'expected'),
    [
        (True, True, ('success', None)),
        (True, False, ('degraded', 'handover_void')),
        (False, True, ('degraded', 'socket_absent')),
    ],
    ids=['the-new-server-is-there', 'it-does-not-come', 'control-nothing-announced'],
)
def test_an_announcement_that_ends_during_the_first_try_still_gives_one_more(
    tmp_path, monkeypatch, announced, comes, expected
):
    if announced:
        _announce()
    _server_after(monkeypatch, [None, _QUEUED] if comes else [None, None])
    handshake = client._handshake

    def slow(path: Path) -> Any:
        time.sleep(_ANNOUNCED_SECONDS + 0.1)
        return handshake(path)

    monkeypatch.setattr(client, '_handshake', slow)

    result = _submit(tmp_path)

    assert (result['status'], result.get('reason')) == expected


_ENDED = {'status': 'success', 'job_id': 'job-1', 'exit_code': 0}


def _taken_by(server: dict[str, Any]) -> None:
    """Write the handover of a server that has said that it builds the jobs, long after it was written."""
    _announce()
    payload = {**(handover.read_handover() or {}), 'state': handover.STATE_SERVED, 'server': server}
    handover.write_handover({**payload, 'written_epoch': time.time() - 3600})


@pytest.mark.parametrize('lives', [True, False], ids=['it-lives', 'control-it-is-gone'])
def test_a_session_builds_no_job_the_new_server_has_said_it_builds(monkeypatch, lives):
    """Its waiting time is over, but the job is the server's: it asks on until that one answers or is gone."""
    _taken_by(process_identity(os.getpid()) if lives else {'pid': 0})
    _server_after(monkeypatch, [None, None, None, _ENDED])

    result = _wait()

    assert (result['status'], result.get('reason')) == (('success', None) if lives else ('degraded', 'handover_void'))


def test_a_session_asks_a_server_that_never_answers_for_a_limited_time(monkeypatch):
    monkeypatch.setattr(client, '_SERVED_WAIT_SECONDS', 0.3)
    _taken_by(process_identity(os.getpid()))

    assert _wait()['reason'] == 'handover_void'


@pytest.mark.parametrize('verb', ['wait', 'control-submit'])
def test_a_session_that_waited_for_a_job_says_that_it_builds_it(tmp_path, verb):
    """No server may take the job after that. A submit has no job there, so it leaves the queue as it is."""
    _announce()

    result = _wait() if verb == 'wait' else _submit(tmp_path)

    assert result['reason'] == 'handover_void'
    expected = handover.STATE_VOID if verb == 'wait' else handover.STATE_HANDED_OVER
    assert (handover.read_handover() or {})['state'] == expected


def test_a_session_whose_handover_was_removed_meanwhile_asks_the_server_once_more(monkeypatch):
    """The new server removes the file once it serves, which may be right after the last try."""
    _announce()
    tries: list[int] = []

    def handshake(_path: Path) -> tuple[dict[str, Any] | None, str | None]:
        tries.append(1)
        if handover.handover_path().exists():
            if handover.announced_until() is None:
                handover.clear_handover()
            return None, 'socket_absent'
        return {'status': 'ok'}, None

    monkeypatch.setattr(client, '_handshake', handshake)
    monkeypatch.setattr(client, '_call_daemon', lambda _request, *, timeout: _ENDED)

    assert _wait()['status'] == 'success'


@pytest.fixture
def wire(monkeypatch) -> Iterator[Any]:
    """Serve the given answers on a real socket, one per connection; ``None`` closes it after the request."""
    # A Unix socket path is short, so this home is not below pytest's own directory.
    home = Path(tempfile.mkdtemp(prefix='mld-'))
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(home))
    client._socket_path().parent.mkdir(mode=0o700)
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(client._socket_path()))
    listener.listen()
    listener.settimeout(5)

    def answer_all(answers: list[dict[str, Any] | None]) -> None:
        for answer in answers:
            connection, _ = listener.accept()
            with connection:
                recv_frame(connection)
                if answer is not None:
                    send_frame(connection, answer)

    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            yield lambda *answers: pool.submit(answer_all, list(answers))
        finally:
            listener.close()
            shutil.rmtree(home, ignore_errors=True)


_PING = {'status': 'ok', 'version': PROTOCOL_VERSION}


def _cancel(tmp_path: Path) -> dict[str, Any]:
    args = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'cancel', '--job-id', 'job-1', register=False)
    args.project_path = str(tmp_path)
    result: dict[str, Any] = client.run_cancel(args)
    return result


def test_a_cancel_whose_answer_is_lost_does_not_say_that_nothing_was_cancelled(tmp_path, wire):
    """The server may have carried it out; the control is a cancel that reached no server."""
    served = wire(_PING, None)

    result = _cancel(tmp_path)

    served.result(timeout=5)
    assert (result['status'], result['error']) == ('error', 'cancel_not_confirmed')
    assert 'unknown' in result['message'] and 'nothing was cancelled' not in result['message']


def test_a_lost_answer_stays_lost_when_the_announced_server_does_not_come(tmp_path, wire, monkeypatch):
    """A later try that finds no server says nothing about the first one."""
    _announce()
    tries = iter([({}, None)])
    monkeypatch.setattr(client, '_handshake', lambda _path: next(tries, (None, 'socket_absent')))
    served = wire(None)

    result = _cancel(tmp_path)

    served.result(timeout=5)
    assert result['error'] == 'cancel_not_confirmed'


def test_a_cancel_whose_answer_was_lost_takes_the_answer_of_the_next_try(tmp_path, wire):
    _announce()
    served = wire(_PING, None, _PING, {'status': 'ok', 'cancelled': True, 'job_status': 'queued'})

    result = _cancel(tmp_path)

    served.result(timeout=5)
    assert (result['status'], result['cancelled']) == ('success', True)


def test_a_submit_whose_answer_is_lost_is_built_in_process(tmp_path, wire):
    """CONTROL: only a cancel tells a lost answer from a server that is not there."""
    served = wire(_PING, None)

    result = _submit(tmp_path)

    served.result(timeout=5)
    assert (result['status'], result['reason']) == ('degraded', 'unreachable')


def test_a_handover_whose_time_has_passed_is_no_announcement(tmp_path):
    """CONTROL: an old handover file makes no session wait."""
    _announce()
    written = handover.read_handover()
    assert written is not None
    handover.write_handover({**written, 'written_epoch': written['written_epoch'] - 3600})

    result = _submit(tmp_path)

    assert (result['status'], result['reason']) == ('degraded', 'socket_absent')
