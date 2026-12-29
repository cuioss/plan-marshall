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
from types import SimpleNamespace
from typing import Any

import _build_execute_factory as factory
import _build_server_handover as handover
import _ledger_core as ledger_core
import _marshalld_submits
import marshalld
import pytest
from _build_daemon_fixtures import NOTATION, Clock, Server
from _build_directory_state import process_identity
from _build_execute import CaptureStrategy
from _build_extension_fixtures import execute_config
from _build_server_protocol import MARSHALLD_JOB_ENV

from conftest import load_script_module, parse_ns

_BUNDLE = 'plan-marshall'
_SKILL = 'build-server-client'
_SCRIPT = 'build_server.py'

client = load_script_module(_BUNDLE, _SKILL, _SCRIPT, register=False)

_COMMAND = json.dumps(['python3', '/tree/.plan/execute-script.py', NOTATION, 'run'])
_SUBMIT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'submit', '--command', _COMMAND, register=False)
_QUEUED = {'status': 'queued', 'job_id': 'job-1'}
_LOST = 'lost'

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
    """The ids do not add up. This client does not state when it sent the submit first."""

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


@pytest.mark.parametrize('ended', [True, False], ids=['its-build-ended', 'its-build-is-queued'])
@pytest.mark.parametrize('late', [True, False], ids=['too-late', 'control-in-time'])
@_HANDED_ON
def test_a_submit_that_comes_again_after_it_was_forgotten_is_refused(server, monkeypatch, handed_on, late, ended):
    """The session paused. The server cannot tell any more whether it has the job, so it takes no new one."""

    async def scenario(server):
        if not ended:
            assert server.in_process('a/w1')
        sent = time.time() - 1.0
        first = await server.submit_reply('a/w1', waits_through=True, submit_id='s1', first_sent=sent)
        if ended:
            await server.finish('a/w1')
        if late:
            monkeypatch.setattr(_marshalld_submits, 'SUBMIT_MEMORY_SECONDS', 0.0)
        if handed_on:
            await _change_servers(server)

        again = await server.submit_reply('a/w1', waits_through=True, submit_id='s1', first_sent=sent)

        await asyncio.sleep(0.05)
        assert len(server.job_env) == (1 if ended else 0)
        assert server.daemon._submits.get(first['job_id'], 1) == 1
        if late:
            assert (again['status'], again['reason']) == ('refused', 'submit_too_old')
        else:
            assert (again['status'], again['job_id']) == ('queued', first['job_id'])

    server.run(scenario, slots=1)


@pytest.mark.parametrize('refuses', ['not_registered', 'daemon_stopping'])
@pytest.mark.parametrize(
    ('again_as', 'late', 'reason'),
    [('s1', False, None), ('s1', True, 'submit_too_old'), ('s2', False, 'the-server')],
    ids=['the-same-submit', 'the-same-submit-too-late', 'control-another-submit'],
)
@_HANDED_ON
def test_a_submit_that_comes_again_is_recognised_before_a_new_one_is_refused(
    server, monkeypatch, handed_on, again_as, late, reason, refuses
):
    """Its build has run. A plain refusal would tell the session to build it a second time."""

    async def scenario(server):
        sent = time.time() - 1.0
        first = await server.submit_reply('a/w1', waits_through=True, submit_id='s1', first_sent=sent)
        await server.finish('a/w1')
        if handed_on:
            await _change_servers(server)
        if late:
            monkeypatch.setattr(_marshalld_submits, 'SUBMIT_MEMORY_SECONDS', 0.0)
        if refuses == 'not_registered':
            refusal = SimpleNamespace(accepted=False, reason=refuses, record=None)
            monkeypatch.setattr(marshalld, 'verify_submit', lambda *_args, **_kwargs: refusal)
        else:
            server.daemon.stop_admitting()

        again_sent = sent if again_as == 's1' else time.time()
        again = await server.submit_reply('a/w1', waits_through=True, submit_id=again_as, first_sent=again_sent)

        await asyncio.sleep(0.05)
        assert len(server.job_env) == 1
        if reason is None:
            assert (again['status'], again['job_id']) == ('queued', first['job_id'])
        else:
            assert (again['status'], again['reason']) == ('refused', refuses if reason == 'the-server' else reason)

    server.run(scenario, slots=1)


@pytest.mark.parametrize('first_sent', [None, 'x', True, 2.0**40], ids=['none', 'text', 'a-flag', 'later'])
def test_a_submit_that_states_no_time_it_could_have_been_sent_at_is_taken(server, first_sent):
    """The time only bounds how late a submit may come again."""

    async def scenario(server):
        assert (await server.submit_reply('a/w1', submit_id='s1', first_sent=first_sent))['status'] == 'queued'

    server.run(scenario)


@pytest.mark.parametrize(
    ('written', 'kept'),
    [
        (lambda row: [row], 1),
        (lambda _row: 'x', 0),
        (lambda _row: [None], 0),
        (lambda _row: [{'submit_id': 's1'}], 0),
        (lambda row: [{**row, 'job_id': 7}], 0),
        (lambda row: [{**row, 'at': 'x'}], 0),
        (lambda row: [{**row, 'more': 1}], 0),
    ],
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
def test_a_submit_the_old_server_wrote_in_another_shape_is_passed_over(written, kept):
    row = {'submit_id': 's1', 'fingerprint': 'f', 'job_id': 'j', 'attached': False, 'at': time.time()}
    known = _marshalld_submits.AnsweredSubmits()

    known.take_over(written(row))

    assert len(known.to_hand_over()) == kept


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
def home_in_real_time(tmp_path, monkeypatch) -> Path:
    """Keep the client's handover and ledger in the test's own directory, and its waits short."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    monkeypatch.setattr(ledger_core, 'resolve_ledger_path', lambda: Path(tmp_path) / 'change-ledger.jsonl')
    monkeypatch.setattr(client, 'compute_worktree_sha', lambda _path: 'test-sha')
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
    monkeypatch.setattr(client, 'HANDOVER_RETRY_SECONDS', 0.02)
    monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 0.2)
    handover.handover_path().parent.mkdir(mode=0o700, parents=True)
    return Path(tmp_path)


@pytest.fixture
def clock(monkeypatch) -> Clock:
    return Clock(monkeypatch, client, handover)


@pytest.fixture
def home(home_in_real_time, clock) -> Path:
    """The same for a client without a real server: its time is the one of the test."""
    return Path(home_in_real_time)


def _submit(home: Path) -> dict[str, Any]:
    args = copy.copy(_SUBMIT_ARGS)
    args.project_path = str(home)
    result: dict[str, Any] = client.run_submit(args)
    return result


def _announce(state: str = handover.STATE_HANDED_OVER, **fields: Any) -> None:
    handover.write_handover({'state': state, 'written_epoch': handover.time.time(), **fields})


def _name_in_the_handover(submit_id: str, job: str = 'queued') -> None:
    """Name a submit in the announced handover, as the server that accepted it and left does.

    ``job`` says what its job is there: ``queued``, or ``ended`` before the handover.
    """
    found = handover.read_handover()
    if found is not None:
        row = {'submit_id': submit_id, 'fingerprint': 'f', 'job_id': 'job-1', 'attached': False, 'at': time.time()}
        jobs = [{'job_id': 'job-1'}] if job == 'queued' else []
        handover.write_handover({**found, 'jobs': jobs, 'answered_submits': [row]})


def _answers(monkeypatch, *answers: dict[str, Any] | str | None) -> list[dict[str, Any]]:
    """Serve one answer per try, in order; ``None`` finds no server. Returns the requests sent.

    A submit whose answer is lost was accepted, so an announced handover names its job.
    """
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
            _name_in_the_handover(request['submit_id'])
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
    first, again, other = (request['submit_first_sent'] for request in sent)
    assert first == again < other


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


def _server_that_pauses_on(monkeypatch, *, lives: bool) -> None:
    """The submit's answer is lost, and the server that has the jobs answers nobody after that."""
    monkeypatch.setattr(client, '_LOST_SUBMIT_SECONDS', 0.4)
    _announce(handover.STATE_SERVED, server=process_identity(os.getpid()) if lives else {'pid': 0})
    _answers(monkeypatch, _LOST)


@pytest.mark.parametrize('lives', [True, False], ids=['it-lives', 'control-it-is-gone'])
def test_a_session_whose_submit_may_be_queued_never_builds_while_the_server_pauses(home, monkeypatch, lives):
    """The server may go on after the session stopped asking, and then builds the job."""
    _server_that_pauses_on(monkeypatch, lives=lives)

    result = _submit(home)

    if lives:
        assert (result['status'], result['error']) == ('error', 'submit_not_confirmed')
        assert (handover.read_handover() or {})['state'] == handover.STATE_SERVED
    else:
        assert (result['status'], result['reason']) == ('degraded', 'handover_void')


@pytest.mark.parametrize(
    ('reason', 'status', 'error'),
    [('submit_too_old', 'error', 'submit_not_confirmed'), ('not_registered', 'refused', None)],
    ids=['it-came-too-late', 'control-another-refusal'],
)
def test_a_submit_that_came_again_too_late_is_not_confirmed(home, monkeypatch, reason, status, error):
    """The server may have built the job already, so a session that is refused for that does not build."""
    _answers(monkeypatch, {'status': 'refused', 'reason': reason})

    result = _submit(home)

    assert (result['status'], result.get('error')) == (status, error)


@pytest.mark.parametrize(
    ('answer', 'plain'),
    [
        ({'status': 'refused', 'reason': 'not_registered'}, ('refused', 'not_registered')),
        ({'status': 'refused', 'reason': 'server_changing', 'handover': True}, ('refused', 'server_changing')),
        ({'status': 'error', 'error': 'invalid_job'}, ('degraded', 'unreachable')),
    ],
    ids=['refused', 'refused-by-a-leaving-server', 'an-answer-without-a-job'],
)
@pytest.mark.parametrize('announced', [True, False], ids=['during-a-change-of-servers', 'without-one'])
@pytest.mark.parametrize('lost', [True, False], ids=['its-first-answer-was-lost', 'control-it-was-not'])
def test_an_answer_that_gives_no_job_does_not_undo_a_submit_whose_answer_was_lost(
    home, monkeypatch, lost, announced, answer, plain
):
    """The first try may have been accepted, and its build may have run since."""
    if announced:
        _announce()
        if answer.get('handover'):
            monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 0.01)
    _answers(monkeypatch, *([_LOST] if lost else []), *[answer] * 40)

    result = _submit(home)

    if lost:
        assert (result['status'], result['error'], result['reason']) == ('error', 'submit_not_confirmed', 'reply_lost')
    else:
        assert (result['status'], result['reason']) == plain


@pytest.mark.parametrize(
    ('first', 'outcome'),
    [(_LOST, ('error', 'reply_lost')), (None, ('degraded', 'handover_void'))],
    ids=['its-answer-was-lost', 'it-reached-no-server'],
)
def test_a_submit_keeps_its_own_limit_while_a_change_of_servers_stays_announced(
    home, clock, monkeypatch, first, outcome
):
    """Another upgrade announces the change anew, so the announcement alone would never end it."""
    monkeypatch.setattr(client, '_LOST_SUBMIT_SECONDS', 0.2)
    monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 4.0)
    _announce()
    _answers(monkeypatch, first)
    started = clock.now

    result = _submit(home)

    assert clock.now - started < 2.0
    assert (result['status'], result['reason']) == outcome


@pytest.mark.parametrize(
    ('answers', 'outcome'),
    [
        ([_LOST, None], ('error', 'reply_lost')),
        ([_LOST, _LOST, _LOST, _QUEUED], ('success', None)),
        ([None, _QUEUED], ('degraded', 'socket_absent')),
    ],
    ids=['then-no-server-is-there', 'then-the-slow-server-answers', 'control-it-reached-no-server'],
)
def test_a_submit_whose_answer_was_lost_is_not_built_in_process_without_a_change_of_servers(
    home, monkeypatch, answers, outcome
):
    """The server may have built the job. While it takes requests, it is asked on for its answer."""
    _answers(monkeypatch, *answers)

    result = _submit(home)

    assert (result['status'], result.get('reason')) == outcome


def _route_build(monkeypatch, directory: str) -> tuple[Any, str]:
    """Route one build as the wrapper does; without a result the wrapper builds in process."""
    monkeypatch.delenv(MARSHALLD_JOB_ENV, raising=False)
    monkeypatch.setattr(factory, '_load_build_server', lambda: client)
    monkeypatch.setattr(client, 'run_preflight', lambda _args: {'preflight': 'ready'})
    config = execute_config(factory, CaptureStrategy.TOOL_LOG_FLAG)
    routed: tuple[Any, str] = factory._route_to_daemon(config, directory, 'plan-x')
    return routed


@_HANDED_ON
@pytest.mark.usefixtures('home_in_real_time')
def test_a_server_that_goes_on_after_the_session_gave_up_makes_the_only_build(server, monkeypatch, handed_on):
    """The paused server got every try and reads them only when it goes on."""
    monkeypatch.setattr(client, '_LOST_SUBMIT_SECONDS', 0.3)
    tree = Path(server.tree('a/w1'))
    tree.mkdir(parents=True)
    unread: list[dict[str, Any]] = []

    def pauses(request: dict[str, Any], *, timeout: float) -> dict[str, Any]:
        unread.append(request)
        raise client.ReplyLost('timed out')

    monkeypatch.setattr(client, '_handshake', lambda _path: ({'status': 'ok'}, None))
    monkeypatch.setattr(client, '_call_daemon', pauses)

    async def scenario(server):
        if handed_on:
            assert server.in_process('b/w1')
            await server.submit('b/w1', waits_through=True)
            await server.upgrade()
            assert server.hand_over()['status'] == 'ok'
            assert len(server.next_server(1, serves=False)) == 1
            assert (handover.read_handover() or {})['state'] == handover.STATE_SERVED

        Clock(monkeypatch, client, handover)  # from here on; the server above needs the real time
        result, _reason = _route_build(monkeypatch, str(tree))
        built_in_process = result is None

        replies = [await server.daemon.handle_request(request) for request in unread]
        await server.finish('a/w1')

        assert len(replies) > 1
        assert {reply['status'] for reply in replies} == {'queued'}
        assert len({reply['job_id'] for reply in replies}) == 1
        assert (len(server.job_env), built_in_process) == (1, False)
        assert (await server.status(replies[0]['job_id']))['status'] == 'success'

    server.run(scenario, slots=1)


@pytest.mark.parametrize('ended', [True, False], ids=['its-build-ended', 'control-its-build-is-queued'])
@pytest.mark.usefixtures('home_in_real_time')
def test_a_build_that_ended_before_a_handover_nobody_takes_is_not_made_again(server, monkeypatch, ended):
    """The session never got the answer to its submit. It takes back the queue, which is not the build that ran."""
    tree = Path(server.tree('a/w1'))
    tree.mkdir(parents=True)
    replies: list[dict[str, Any]] = []

    async def scenario(server):
        loop = asyncio.get_running_loop()
        if not ended:
            assert server.in_process('a/w1')

        async def accept_and_leave(request: dict[str, Any]) -> None:
            replies.append(await server.daemon.handle_request(request))
            if ended:
                await server.finish('a/w1')
            await server.upgrade()
            assert server.hand_over()['handed_over'] == ([] if ended else [replies[0]['job_id']])

        def call(request: dict[str, Any], *, timeout: float) -> dict[str, Any]:
            asyncio.run_coroutine_threadsafe(accept_and_leave(request), loop).result(timeout=5)
            raise client.ReplyLost('closed')

        monkeypatch.setattr(client, '_handshake', lambda _path: (None, 'socket_absent') if replies else ({}, None))
        monkeypatch.setattr(client, '_call_daemon', call)

        result, reason = await asyncio.to_thread(_route_build, monkeypatch, str(tree))

        assert replies[0]['status'] == 'queued'
        built_in_process = result is None
        assert (len(server.job_env), built_in_process) == ((1, False) if ended else (0, True))
        assert reason == ('' if ended else 'handover_void')

    server.run(scenario, slots=1)


@pytest.mark.parametrize('names', ['ended', 'another-submit', 'nothing', 'control-queued'])
def test_a_session_builds_only_a_job_that_the_void_handover_had_queued(home, monkeypatch, names):
    """Whatever else the handover says, the build may have run."""
    _announce()
    _answers(monkeypatch, _LOST)
    name = _name_in_the_handover

    def say(submit_id: str) -> None:
        if names == 'ended':
            name(submit_id, 'ended')
        elif names != 'nothing':
            name(submit_id if names == 'control-queued' else 'another')

    monkeypatch.setitem(globals(), '_name_in_the_handover', say)

    result = _submit(home)

    if names == 'control-queued':
        assert (result['status'], result['reason']) == ('degraded', 'handover_void')
    else:
        assert (result['status'], result['error'], result['reason']) == ('error', 'submit_not_confirmed', 'reply_lost')


@pytest.mark.parametrize('lives', [True, False], ids=['it-lives', 'control-it-is-gone'])
def test_the_build_wrapper_builds_nothing_for_a_submit_that_is_not_confirmed(home, monkeypatch, capsys, lives):
    """It reports that the outcome is not known: neither a red build nor a second one."""
    _server_that_pauses_on(monkeypatch, lives=lives)

    result, reason = _route_build(monkeypatch, str(home))

    if not lives:
        assert (result, reason) == (None, 'handover_void')
        return
    assert result is not None and reason == ''
    factory.cmd_run_common(result=result, parser_fn=lambda _log: pytest.fail('no log to parse'), tool_name='python')
    printed = capsys.readouterr().out
    assert 'status: indeterminate' in printed and 'submit_not_confirmed' in printed
