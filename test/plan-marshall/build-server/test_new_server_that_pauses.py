#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A session never builds a job that a living server has said it builds, however long that one pauses.

The handover is the one a new server leaves between its claim and its first answer. The two
daemon seams of the client (``_handshake`` and ``_call_daemon``) are replaced; no socket is
opened. The process that claimed the jobs is this one, or one that does not exist.
"""

from __future__ import annotations

import contextlib
import copy
import os
import time
from pathlib import Path
from typing import Any

import _build_execute_factory as factory
import _build_server_handover as handover
import _ledger_core as ledger_core
import pytest
from _build_daemon_fixtures import Server
from _build_directory_state import process_identity
from _build_execute import CaptureStrategy
from _build_extension_fixtures import execute_config
from _build_server_protocol import MARSHALLD_JOB_ENV
from _build_server_registry import register_project

from conftest import load_script_module, parse_ns

_BUNDLE = 'plan-marshall'
_SKILL = 'build-server-client'
_SCRIPT = 'build_server.py'

client = load_script_module(_BUNDLE, _SKILL, _SCRIPT, register=False)

_WAIT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'wait', '--job-id', 'job-1', '--bound', '1', register=False)
_READY = {'status': 'ok'}
_QUEUED = {'status': 'queued', 'job_id': 'job-1'}
_ENDED = {'status': 'success', 'job_id': 'job-1', 'exit_code': 0, 'duration_seconds': 1, 'log_file': ''}

_LIVES = pytest.mark.parametrize('lives', [True, False], ids=['it-lives', 'control-it-is-gone'])


@pytest.fixture(autouse=True)
def _own_home(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    monkeypatch.setattr(ledger_core, 'resolve_ledger_path', lambda: Path(tmp_path) / 'change-ledger.jsonl')
    monkeypatch.setattr(client, 'compute_worktree_sha', lambda _path: 'test-sha')
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
    monkeypatch.setattr(client, 'HANDOVER_RETRY_SECONDS', 0.05)


class _Clock:
    """A time that passes only while somebody sleeps."""

    def __init__(self) -> None:
        self.now = 1000.0

    def time(self) -> float:
        return self.now

    monotonic = time

    def sleep(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock(monkeypatch) -> _Clock:
    clock = _Clock()
    monkeypatch.setattr(client, 'time', clock)
    monkeypatch.setattr(handover, 'time', clock)
    return clock


def _claimed(*, lives: bool, state: str = handover.STATE_SERVED, written: float | None = None) -> None:
    """Write the handover of a server that has said that it builds the jobs, long after it was written."""
    handover.handover_path().parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    server = process_identity(os.getpid()) if lives else {'pid': 0}
    epoch = time.time() - 3600 if written is None else written
    handover.write_handover({'state': state, 'written_epoch': epoch, 'server': server})


def _server_answers(monkeypatch, *answers: dict[str, Any] | None) -> None:
    """Serve one answer per try, in order; ``None``, and every try after the last, finds no server."""
    pending = list(answers)
    state: dict[str, Any] = {}

    def handshake(_path: Path) -> tuple[dict[str, Any] | None, str | None]:
        state['answer'] = pending.pop(0) if pending else None
        return (_READY, None) if state['answer'] is not None else (None, 'socket_absent')

    monkeypatch.setattr(client, '_handshake', handshake)
    monkeypatch.setattr(client, '_call_daemon', lambda _request, *, timeout: state['answer'])


def _wait(job: str = 'job-1') -> dict[str, Any]:
    args = copy.copy(_WAIT_ARGS)
    args.job_id = job
    result: dict[str, Any] = client.run_wait(args)
    return result


#: The session read the result of its own job, and the session builds the job itself.
_DONE = ('success', 'success', 'job-1', None)
_BUILDS = ('degraded', None, None, 'handover_void')


def _outcome(result: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(result.get(name) for name in ('status', 'job_status', 'job_id', 'reason'))


@_LIVES
def test_a_session_asks_on_until_the_server_answers_or_is_gone(monkeypatch, lives):
    """Its waiting time is over, but the job is the server's."""
    _claimed(lives=lives)
    _server_answers(monkeypatch, None, None, None, _ENDED)

    assert _outcome(_wait()) == (_DONE if lives else _BUILDS)


@_LIVES
def test_a_wait_that_ends_during_the_pause_says_that_the_job_is_queued(monkeypatch, lives):
    """The session asks again and gets the result once the server goes on; it is not told to build."""
    _claimed(lives=lives)
    _server_answers(monkeypatch)

    result = _wait()

    if not lives:
        assert (result['status'], result['reason']) == ('degraded', 'handover_void')
        return
    assert (result['status'], result['job_status'], result['job_id']) == ('success', 'queued', 'job-1')
    _server_answers(monkeypatch, _ENDED)
    assert (_wait()['job_status'], (handover.read_handover() or {})['state']) == ('success', handover.STATE_SERVED)


@pytest.mark.parametrize(
    ('serves_after', 'job_status', 'bounds'),
    [(None, 'queued', []), (4.01, 'success', [6]), (0.0, 'success', [10])],
    ids=['it-pauses-longer', 'it-serves-meanwhile', 'control-it-serves-already'],
)
def test_a_wait_keeps_its_bound_while_the_change_is_announced(monkeypatch, clock, serves_after, job_status, bounds):
    """The bound counts from the start of the wait: a server that comes later gets what is left of it."""
    began, asked = clock.now, []
    _claimed(lives=True, state=handover.STATE_TAKEN, written=began)

    def handshake(_path: Path) -> tuple[dict[str, Any] | None, str | None]:
        serves = serves_after is not None and clock.now >= began + serves_after
        return (_READY, None) if serves else (None, 'socket_absent')

    def answer(request: dict[str, Any], *, timeout: float) -> dict[str, Any]:
        asked.append(request['bound'])
        return _ENDED

    monkeypatch.setattr(client, '_handshake', handshake)
    monkeypatch.setattr(client, '_call_daemon', answer)
    args = copy.copy(_WAIT_ARGS)
    args.bound = 10

    result = client.run_wait(args)

    assert (result['status'], result.get('job_status'), asked) == ('success', job_status, bounds)
    assert clock.now - began < 10.5


@_LIVES
def test_a_server_that_serves_right_after_the_look_at_the_file_is_not_gone(monkeypatch, lives):
    """It removes the file once it serves, so a missing file does not say that its process is gone."""
    _claimed(lives=lives)
    _server_answers(monkeypatch, None, _ENDED)
    give_up = client.give_up_handover

    def look_and_then_serve() -> Any:
        found = give_up()
        handover.clear_handover()
        return found

    monkeypatch.setattr(client, 'give_up_handover', look_and_then_serve)

    assert _outcome(_wait()) == (_DONE if lives else _BUILDS)


@pytest.mark.parametrize('claimed', [True, False], ids=['it-has-the-jobs', 'control-there-is-no-handover'])
def test_a_server_that_serves_during_the_only_try_is_asked_again(monkeypatch, claimed):
    """The session starts to wait when the announced time is over, and the server removes the file meanwhile."""
    if claimed:
        _claimed(lives=True)
    _server_answers(monkeypatch, None, _ENDED)
    handshake = client._handshake

    def try_and_then_serve(path: Path) -> Any:
        answer = handshake(path)
        handover.clear_handover()
        return answer

    monkeypatch.setattr(client, '_handshake', try_and_then_serve)

    assert _outcome(_wait()) == (_DONE if claimed else ('degraded', None, None, 'socket_absent'))


@pytest.mark.parametrize('held', [True, False], ids=['it-pauses-in-its-claim', 'control-it-does-not'])
def test_a_session_that_cannot_say_that_it_gave_up_does_not_build(monkeypatch, held):
    """The server holds the lock and writes its claim as soon as it goes on."""
    _claimed(lives=True, state=handover.STATE_TAKEN)
    _server_answers(monkeypatch)
    monkeypatch.setattr(handover, '_LOCK_WAIT_SECONDS', 0.05)

    with handover._alone() if held else contextlib.nullcontext():
        result = _wait()

    if held:
        assert (result['status'], result.get('job_status')) == ('success', 'queued')
        assert handover.mark_served(process_identity(os.getpid()))
    else:
        assert (result['status'], result['reason']) == ('degraded', 'handover_void')
        assert not handover.mark_served(process_identity(os.getpid()))


def _out_of_reach(monkeypatch) -> None:
    """Let no session open the lock."""
    monkeypatch.setattr(handover, '_LOCK_FILENAME', 'no-such-directory/handover.lock')


@_LIVES
@pytest.mark.parametrize('state', [handover.STATE_TAKEN, handover.STATE_SERVED])
def test_a_session_that_cannot_open_the_lock_builds_only_without_a_server_that_has_the_jobs(monkeypatch, state, lives):
    """What keeps the session from the lock may be over when the server writes."""
    _claimed(lives=lives, state=state)
    _server_answers(monkeypatch)
    _out_of_reach(monkeypatch)

    assert _outcome(_wait()) == (('success', 'queued', 'job-1', None) if lives else _BUILDS)


@_LIVES
def test_a_session_that_cannot_write_builds_only_without_a_server_that_has_the_jobs(monkeypatch, lives):
    """It has the lock and the disk is full, which may be over when the server writes."""
    _claimed(lives=lives, state=handover.STATE_TAKEN)
    _server_answers(monkeypatch)
    refused: list[str] = []

    def refuse(payload: dict[str, Any]) -> None:
        refused.append(payload['state'])
        raise OSError('disk full')

    monkeypatch.setattr(handover, 'write_handover', refuse)

    assert _outcome(_wait()) == (('success', 'queued', 'job-1', None) if lives else _BUILDS)
    assert set(refused) == {handover.STATE_VOID}


@pytest.mark.parametrize('taken', [True, False], ids=['a-server-takes-it-meanwhile', 'control-none-does'])
def test_a_session_that_pauses_before_the_lock_decides_from_what_is_there_afterwards(monkeypatch, taken):
    """It read a queue nobody had taken; its time is over and the lock is out of reach when it goes on."""
    _claimed(lives=False, state=handover.STATE_HANDED_OVER)
    handover.write_handover({**(handover.read_handover() or {}), 'written_epoch': time.time()})
    alone = handover._alone

    @contextlib.contextmanager
    def pause_and_fail() -> Any:
        monkeypatch.setattr(handover, '_alone', alone)
        if taken:
            assert handover.mark_taken(process_identity(os.getpid()))
        monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 0.0)
        raise PermissionError('no lock')
        yield

    monkeypatch.setattr(handover, '_alone', pause_and_fail)

    assert handover.give_up_handover()['state'] == (handover.STATE_TAKEN if taken else handover.STATE_VOID)


@pytest.mark.parametrize('hands_on', [True, False], ids=['it-hands-the-job-on', 'control-it-only-ends'])
def test_a_server_that_handed_the_job_on_before_it_ended_is_not_the_last_one(monkeypatch, hands_on):
    """The session looks whether the process lives after the server served, was replaced and is gone."""
    _claimed(lives=False)
    _server_answers(monkeypatch, None, None, _ENDED)

    def look(_server: dict[str, Any]) -> bool:
        if hands_on:
            handover.write_handover({'state': handover.STATE_HANDED_OVER, 'written_epoch': time.time()})
        return False

    monkeypatch.setattr(handover, 'record_is_live', look)

    assert _outcome(_wait()) == (_DONE if hands_on else _BUILDS)


@pytest.mark.parametrize('replaced', [True, False], ids=['a-new-queue-is-written', 'control-nothing-changes'])
def test_a_queue_written_after_the_look_at_the_clock_is_no_old_one(monkeypatch, replaced):
    """The session read the time and paused; the queue it reads then is younger than that time."""
    _claimed(lives=False, state=handover.STATE_HANDED_OVER)
    _out_of_reach(monkeypatch)
    write = handover.write_handover

    class _Pause:
        def time(self) -> float:
            now = time.time()
            if replaced:
                write({'state': handover.STATE_HANDED_OVER, 'written_epoch': now + 1})
            return now

    monkeypatch.setattr(handover, 'time', _Pause())

    assert handover.give_up_handover()['state'] == (handover.STATE_HANDED_OVER if replaced else handover.STATE_VOID)


@pytest.mark.parametrize(
    ('content', 'expected'),
    [
        ('unreadable', ('success', 'queued', 'job-1', None)),
        ('absent', ('degraded', None, None, 'socket_absent')),
        ('corrupt', ('degraded', None, None, 'socket_absent')),
    ],
    ids=['it-cannot-be-read', 'control-there-is-none', 'control-no-server-can-take-it'],
)
def test_a_handover_that_cannot_be_read_does_not_say_that_there_is_none(tmp_path, monkeypatch, content, expected):
    """A server may have the job, so the session does not build it. A read of a directory fails for every user."""
    path = tmp_path / content
    if content == 'unreadable':
        path.mkdir()
    elif content == 'corrupt':
        path.write_text('{"state": "taken"', encoding='utf-8')
    monkeypatch.setattr(handover, 'handover_path', lambda: path)
    _server_answers(monkeypatch)

    assert _outcome(_wait()) == expected


def test_a_handover_that_cannot_be_read_for_a_moment_leaves_the_job_to_the_server(tmp_path, monkeypatch):
    """The server that has the job answers when the session asks again."""
    _claimed(lives=True)
    _server_answers(monkeypatch, None, None, _ENDED)
    (tmp_path / 'unreadable').mkdir()
    there = handover.handover_path()
    looks = iter([there, there])
    monkeypatch.setattr(handover, 'handover_path', lambda: next(looks, tmp_path / 'unreadable'))

    assert _outcome(_wait()) == _DONE


async def _hand_over(server: Server) -> str:
    """Queue one job, let its server hand it over, and return its id."""
    assert server.in_process('a/w1')
    job = await server.submit('a/w1', waits_through=True)
    await server.upgrade()
    assert server.hand_over()['handed_over'] == [job]
    return job


@pytest.mark.parametrize('waits', ['during-the-change', 'after-it'])
@pytest.mark.parametrize(
    ('lives', 'handed_on'),
    [(True, True), (False, True), (True, False)],
    ids=['it-has-the-job', 'control-it-is-gone', 'control-a-job-that-was-not-handed-over'],
)
def test_a_server_that_served_and_answers_nobody_keeps_the_jobs_it_took(tmp_path, monkeypatch, waits, lives, handed_on):
    """It removed the handover when it served. It may go on at any moment and build the job."""
    monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 0.2)

    async def scenario(server):
        job = await _hand_over(server)

        def serve() -> None:
            assert server.next_server(1) == {job}
            assert handover.read_handover() is None

        def handshake(_path: Path) -> tuple[None, str]:
            if handover.read_handover() is not None:
                serve()
            return None, 'socket_absent'

        monkeypatch.setattr(client, '_handshake', handshake)
        if waits == 'after-it':
            serve()
        asked = job if handed_on else 'job-of-another-submit'
        if not lives:
            monkeypatch.setattr(handover, 'record_is_live', lambda _server: False)

        result = _wait(asked)

        if lives and handed_on:
            assert _outcome(result) == ('success', 'queued', job, None)
        else:
            assert (result['status'], result['fallback']) == ('degraded', 'in_process')

    Server(tmp_path, monkeypatch).run(scenario, slots=1)


@pytest.mark.parametrize('full', [True, False], ids=['the-disk-is-full', 'control-it-is-not'])
def test_a_server_that_cannot_note_the_jobs_it_took_leaves_the_handover(tmp_path, monkeypatch, full):
    """The handover names the server and its jobs as well, so a session does not build one meanwhile."""
    write = handover.atomic_write_file

    def refuse(path: Path, content: str) -> None:
        if full and path.name != handover.HANDOVER_FILENAME:
            raise OSError('disk full')
        write(path, content)

    async def scenario(server):
        job = await _hand_over(server)
        monkeypatch.setattr(handover, 'atomic_write_file', refuse)
        assert server.next_server(1) == {job}
        _server_answers(monkeypatch)

        assert (handover.read_handover() or {}).get('state') == (handover.STATE_SERVED if full else None)
        assert _outcome(_wait(job)) == ('success', 'queued', job, None)

    Server(tmp_path, monkeypatch).run(scenario, slots=1)


@pytest.mark.parametrize(
    ('content', 'expected'),
    [
        ('unreadable', ('success', 'queued', 'job-1', None)),
        ('absent', ('degraded', None, None, 'socket_absent')),
        ('corrupt', ('degraded', None, None, 'socket_absent')),
        ('of-another-shape', ('degraded', None, None, 'socket_absent')),
    ],
)
def test_a_note_of_the_jobs_that_cannot_be_read_does_not_say_that_no_server_has_them(
    tmp_path, monkeypatch, content, expected
):
    """A read of a directory fails for every user."""
    path = tmp_path / 'marshalld' / 'handover-jobs.json'
    path.parent.mkdir(mode=0o700)
    if content == 'unreadable':
        path.mkdir()
    elif content != 'absent':
        path.write_text('{"server"' if content == 'corrupt' else '{"server": 7, "jobs": 7}', encoding='utf-8')
    _server_answers(monkeypatch)

    assert _outcome(_wait()) == expected


@_LIVES
def test_a_routed_build_is_handed_back_and_not_built_during_the_pause(tmp_path, monkeypatch, lives):
    """The build wrapper returns the job to wait for; only without the server does it build in process."""
    monkeypatch.delenv(MARSHALLD_JOB_ENV, raising=False)
    monkeypatch.setattr(factory, '_load_build_server', lambda: client)
    monkeypatch.setattr(factory, '_DAEMON_WAIT_BOUND_SECONDS', 1)
    register_project(str(tmp_path), worktree_containers=[], notation_allowlist=[])
    _claimed(lives=lives)
    _server_answers(monkeypatch, _READY, _QUEUED)

    config = execute_config(factory, CaptureStrategy.TOOL_LOG_FLAG)
    result, reason = factory._route_to_daemon(config, str(tmp_path), 'plan-x')

    if lives:
        assert result is not None
        assert (result['status'], result['job_id'], result['job_status'], reason) == ('running', 'job-1', 'queued', '')
    else:
        assert (result, reason) == (None, 'handover_void')
