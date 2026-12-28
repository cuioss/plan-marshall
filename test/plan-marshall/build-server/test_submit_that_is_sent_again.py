#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A submit whose answer was lost is sent again, and is the same submit for every server that reads it.

The server half runs in this process over the real job records. For the client half the two
daemon seams of the client (``_handshake`` and ``_call_daemon``) are replaced; no socket is
opened.
"""

from __future__ import annotations

import asyncio
import copy
import json
import os
import time
from pathlib import Path
from typing import Any

import _build_server_handover as handover
import _ledger_core as ledger_core
import _marshalld_submits
import pytest
from _build_daemon_fixtures import NOTATION, Server
from _build_directory_state import process_identity

from conftest import load_script_module, parse_ns

_BUNDLE = 'plan-marshall'
_SKILL = 'build-server-client'
_SCRIPT = 'build_server.py'

client = load_script_module(_BUNDLE, _SKILL, _SCRIPT, register=False)

_COMMAND = json.dumps(['python3', '/tree/.plan/execute-script.py', NOTATION, 'run'])
_SUBMIT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'submit', '--command', _COMMAND, register=False)
_QUEUED = {'status': 'queued', 'job_id': 'job-1'}
_LOST = 'lost'
_ROW = {'submit_id': 's1', 'fingerprint': 'f', 'job_id': 'j', 'attached': False, 'at': time.time()}

_SAME = pytest.mark.parametrize('same', [True, False], ids=['the-same-submit', 'control-another-submit'])
_HANDED_ON = pytest.mark.parametrize('handed_on', [False, True], ids=['the-same-server', 'the-next-server'])


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


async def _change_servers(server: Server) -> None:
    await server.upgrade()
    assert server.hand_over()['status'] == 'ok'
    server.next_server(1)


@_SAME
@_HANDED_ON
def test_a_submit_that_comes_again_after_its_build_ended_starts_no_second_build(server, handed_on, same):
    """The session gets the job it had, whose result it then reads."""

    async def scenario(server):
        first = await server.submit_reply('a/w1', waits_through=True, submit_id='s1')
        await server.finish('a/w1')
        if handed_on:
            await _change_servers(server)

        again = await server.submit_reply('a/w1', waits_through=True, submit_id='s1' if same else 's2')

        await asyncio.sleep(0.05)
        assert (again['status'], again['job_id'] == first['job_id']) == ('queued', same)
        assert len(server.job_env) == (1 if same else 2)
        if same:
            assert (await server.status(again['job_id']))['status'] == 'success'

    server.run(scenario, slots=1)


@_SAME
@_HANDED_ON
def test_a_submit_that_comes_again_is_no_second_session(server, handed_on, same):
    """Its session is the only one that waits for the build, so it may cancel it without force."""

    async def scenario(server):
        assert server.in_process('a/w1')
        first = await server.submit_reply('a/w1', waits_through=True, submit_id='s1')
        if handed_on:
            await _change_servers(server)

        again = await server.submit_reply('a/w1', waits_through=True, submit_id='s1' if same else 's2')

        assert again['job_id'] == first['job_id']
        assert again['attached'] is (not same)
        answer = server.answer({'op': 'cancel', 'job_id': first['job_id'], 'project_path': server.tree('a/w1')})
        assert (answer.get('cancelled'), answer.get('reason')) == ((True, None) if same else (None, 'several_submits'))

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    ('submit_id', 'args'),
    [('s1', 'compile'), ('', 'verify'), (7, 'verify'), ('s' * 65, 'verify')],
    ids=['the-id-of-another-build', 'an-empty-id', 'a-number', 'an-id-that-is-too-long'],
)
def test_only_the_id_of_the_same_build_makes_a_submit_the_same(server, submit_id, args):
    """Anything else is a submit of its own, as one without an id."""

    async def scenario(server):
        first = await server.submit_reply('a/w1', submit_id=submit_id)
        await server.finish('a/w1')

        again = await server.submit_reply('a/w1', args=args, submit_id=submit_id)

        assert again['job_id'] != first['job_id']

    server.run(scenario)


@pytest.mark.parametrize('old', [True, False], ids=['it-is-old', 'control-it-is-not'])
@_HANDED_ON
def test_an_old_submit_is_forgotten(server, monkeypatch, handed_on, old):
    """No client sends one again after that time, so the ids do not add up."""

    async def scenario(server):
        first = await server.submit_reply('a/w1', waits_through=True, submit_id='s1')
        await server.finish('a/w1')
        if old:
            monkeypatch.setattr(_marshalld_submits, 'SUBMIT_MEMORY_SECONDS', -1.0)
        if handed_on:
            await _change_servers(server)

        again = await server.submit_reply('a/w1', waits_through=True, submit_id='s1')

        assert (again['job_id'] != first['job_id']) is old
        await server.submit('b/w1')
        assert len(server.daemon._answered_submits.to_hand_over()) == (0 if old else 1)

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    'rows',
    [None, 'x', [None], [{'submit_id': 's1'}], [{**_ROW, 'job_id': 7}], [{**_ROW, 'at': 'x'}], [{**_ROW, 'more': 1}]],
    ids=[
        'control-its-own-shape',
        'no-list',
        'no-row',
        'a-row-too-short',
        'a-job-that-is-no-id',
        'a-time-that-is-none',
        'a-row-too-long',
    ],
)
def test_a_submit_the_old_server_wrote_in_another_shape_is_passed_over(rows):
    known = _marshalld_submits.AnsweredSubmits()

    known.take_over([_ROW] if rows is None else rows)

    assert len(known.to_hand_over()) == (1 if rows is None else 0)


@pytest.mark.parametrize('held', [True, False], ids=['a-session-changes-it', 'control-nobody-does'])
def test_a_server_writes_its_queue_over_no_change_of_another_process(server, monkeypatch, held):
    """A session that is about to write its own state would otherwise write over the new queue."""
    monkeypatch.setattr(handover, '_LOCK_WAIT_SECONDS', 0.05)

    async def scenario(server):
        assert server.in_process('a/w1')
        await server.submit('a/w1', waits_through=True)
        await server.upgrade()

        if held:
            with handover._alone():
                answer = server.hand_over()
        else:
            answer = server.hand_over()

        assert (answer['status'], answer.get('reason')) == (
            ('refused', 'handover_not_written') if held else ('ok', None)
        )

    server.run(scenario)


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    """Keep the client's handover and ledger in the test's own directory, and its waits short."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    monkeypatch.setattr(ledger_core, 'resolve_ledger_path', lambda: Path(tmp_path) / 'change-ledger.jsonl')
    monkeypatch.setattr(client, 'compute_worktree_sha', lambda _path: 'test-sha')
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
    monkeypatch.setattr(client, 'HANDOVER_RETRY_SECONDS', 0.02)
    monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 0.2)
    handover.handover_path().parent.mkdir(mode=0o700, parents=True)
    return Path(tmp_path)


def _submit(home: Path) -> dict[str, Any]:
    args = copy.copy(_SUBMIT_ARGS)
    args.project_path = str(home)
    result: dict[str, Any] = client.run_submit(args)
    return result


def _announce(state: str = handover.STATE_HANDED_OVER, **fields: Any) -> None:
    handover.write_handover({'state': state, 'written_epoch': time.time(), **fields})


def _answers(monkeypatch, *answers: dict[str, Any] | str | None) -> list[dict[str, Any]]:
    """Serve one answer per try, in order; ``None`` finds no server. Returns the requests sent."""
    pending = list(answers)
    sent: list[dict[str, Any]] = []

    def handshake(_path: Path) -> tuple[dict[str, Any] | None, str | None]:
        if pending and pending[0] is not None:
            return {'status': 'ok'}, None
        if pending:
            pending.pop(0)
        return None, 'socket_absent'

    def call(request: dict[str, Any], *, timeout: float) -> dict[str, Any]:
        sent.append(request)
        answer = pending.pop(0)
        if answer == _LOST:
            raise client.ReplyLost('closed')
        assert isinstance(answer, dict)
        return answer

    monkeypatch.setattr(client, '_handshake', handshake)
    monkeypatch.setattr(client, '_call_daemon', call)
    return sent


def test_every_try_of_one_submit_has_the_same_id_and_the_next_submit_another(home, monkeypatch):
    _announce()
    sent = _answers(monkeypatch, _LOST, None, _QUEUED, _QUEUED)

    assert [_submit(home)['job_id'], _submit(home)['job_id']] == ['job-1', 'job-1']

    first, again, other = (request['submit_id'] for request in sent)
    assert first and first == again != other


@pytest.mark.parametrize(
    ('first', 'state'),
    [(_LOST, handover.STATE_VOID), (None, handover.STATE_HANDED_OVER)],
    ids=['its-answer-was-lost', 'control-it-reached-no-server'],
)
def test_a_session_whose_submit_may_be_queued_says_that_it_builds_the_job(home, monkeypatch, first, state):
    """The announced server did not come. One that comes later must not build the job as well."""
    _announce()
    _answers(monkeypatch, first)

    result = _submit(home)

    assert (result['status'], result['reason']) == ('degraded', 'handover_void')
    assert (handover.read_handover() or {})['state'] == state


@pytest.mark.parametrize('first', [_LOST, None], ids=['its-answer-was-lost', 'control-it-reached-no-server'])
def test_a_session_whose_submit_may_be_queued_leaves_the_job_to_a_server_that_pauses(home, monkeypatch, first):
    """The server has said that it builds the jobs, and it answers only after the announced time."""
    server = process_identity(os.getpid())
    _announce(handover.STATE_SERVED, server=server)
    sent = _answers(monkeypatch, first, *[None] * 20, _QUEUED)

    result = _submit(home)

    if first == _LOST:
        assert (result['status'], result.get('job_id'), len(sent)) == ('success', 'job-1', 2)
    else:
        assert (result['status'], result['reason'], sent) == ('degraded', 'handover_void', [])
