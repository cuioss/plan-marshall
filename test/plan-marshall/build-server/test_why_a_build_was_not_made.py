#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A session is told why its build was not made: the handover was unreadable, or its job was not taken over.

The old and the new server run in this process over the same job records. The client asks
them without a socket.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

import _build_server_handover as handover
import marshalld
import pytest
from _build_daemon_fixtures import Server

from conftest import load_script_module, parse_ns

_CLIENT = ('plan-marshall', 'build-server-client', 'build_server.py')

client = load_script_module(*_CLIENT, register=False)

_WAIT_ARGS = parse_ns(*_CLIENT, 'wait', '--job-id', 'job-1', '--bound', '0', register=False)


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
    monkeypatch.setattr(client, '_job_row', lambda _job_id: None)
    monkeypatch.setattr(client, '_handshake', lambda _path: ({}, None))
    return Server(tmp_path, monkeypatch)


def _wait(monkeypatch, answer: Any, job_id: str = 'job-1') -> dict[str, Any]:
    """Ask for a job as a session does; ``answer`` is the server's side of the connection."""
    monkeypatch.setattr(client, '_call_daemon', lambda request, *, timeout: answer(request))
    args = copy.copy(_WAIT_ARGS)
    args.job_id = job_id
    result: dict[str, Any] = client.run_wait(args)
    return result


def _cut_off() -> None:
    text = handover.handover_path().read_text(encoding='utf-8')
    handover.handover_path().write_text(text[: len(text) // 2], encoding='utf-8')


def _no_object() -> None:
    handover.handover_path().write_text('["handed_over"]', encoding='utf-8')


def _empty() -> None:
    handover.handover_path().write_text('', encoding='utf-8')


def _no_text() -> None:
    handover.handover_path().write_bytes(b'\xff\xfe\x00')


def _cannot_be_opened() -> None:
    """A link to itself is refused to every user, root included."""
    handover.handover_path().unlink()
    os.symlink(handover.handover_path(), handover.handover_path())


def _leads_nowhere() -> None:
    handover.handover_path().unlink()
    os.symlink(handover.handover_path().with_name('gone.json'), handover.handover_path())


def _missing() -> None:
    handover.handover_path().unlink()


def _log(event: str) -> list[dict[str, Any]]:
    path = marshalld.log_path()
    lines = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    return [record for record in map(json.loads, lines) if record['event'] == event]


async def _replace(server: Server, spoil: Any, *, serves: bool = True) -> tuple[str, str, set[str]]:
    """Hand one queued build over and start the next server; return an ended job, the queued one and what it took."""
    ended = await server.submit('a/w1', waits_through=True)
    queued = await server.submit('b/w1', waits_through=True)
    await server.upgrade()
    await server.finish('a/w1')
    assert server.hand_over()['handed_over'] == [queued]
    if spoil is not None:
        spoil()
    return ended, queued, server.next_server(1, serves=serves)


@pytest.mark.parametrize(
    'spoil',
    [_cut_off, _no_object, _empty, _no_text, _cannot_be_opened, _leads_nowhere],
    ids=['cut-off', 'no-object', 'empty', 'no-text', 'cannot-be-opened', 'link-that-leads-nowhere'],
)
def test_the_jobs_of_an_unreadable_handover_are_built_by_their_sessions(server, monkeypatch, spoil):
    """Nobody built them, so the session is sent to build in process, and ``daemon.log`` names the file."""

    async def scenario(server):
        ended, queued, taken = await _replace(server, spoil)

        assert taken == set()
        [line] = _log('handover_void')
        assert (line['reason'], line['file']) == ('unreadable', 'handover.json')
        stored = await server.status(queued)
        assert (stored['status'], stored['reason']) == ('killed', 'handover_void')
        assert (await server.status(ended))['status'] == 'success'
        assert not os.path.lexists(handover.handover_path())

        waited = _wait(monkeypatch, server.answer, queued)
        assert (waited['status'], waited['reason'], waited['fallback']) == ('degraded', 'handover_void', 'in_process')

    server.run(scenario, slots=1)


def test_a_build_that_ran_without_its_record_is_not_built_again(server, monkeypatch):
    """No write to the records succeeds, so the build that ran is still recorded as queued. It left no log either.

    The control is the other job of the same queue, which waited and never started.
    """

    async def scenario(server):
        for write in ('record_status', 'record_result'):
            monkeypatch.setattr(server.daemon._journal, write, _fail)
        ran, waited, _taken = await _replace(server, _cut_off)

        assert server.job_env == [ran]
        assert _wait(monkeypatch, server.answer, waited)['reason'] == 'handover_void'
        _assert_not_built_again(_wait(monkeypatch, server.answer, ran))

    server.run(scenario, slots=1)


def _fail(*_args: Any, **_kwargs: Any) -> None:
    raise OSError('disk full')


def _assert_not_built_again(answer: dict[str, Any]) -> None:
    assert (answer['status'], answer['job_status']) == ('success', 'killed')
    assert 'fallback' not in answer and 'reason' not in answer


def _waiting_jobs_file() -> Path:
    return handover.handover_path().with_name('handover-waiting.json')


@pytest.mark.parametrize(
    'spoil_list',
    [lambda path: path.unlink(), lambda path: path.write_text('{"jobs": [', encoding='utf-8')],
    ids=['gone', 'cut-off'],
)
def test_no_session_builds_when_nobody_can_say_what_was_waiting(server, monkeypatch, spoil_list):
    """Without the list of the waiting jobs, a job of an unreadable handover may have run."""

    def spoil() -> None:
        _cut_off()
        spoil_list(_waiting_jobs_file())

    async def scenario(server):
        _ended, queued, _taken = await _replace(server, spoil)

        _assert_not_built_again(_wait(monkeypatch, server.answer, queued))

    server.run(scenario, slots=1)


def test_the_list_of_the_waiting_jobs_ends_when_a_server_takes_them(server, monkeypatch):
    """That server may start them, so a later one cannot tell from the list that nobody did."""

    async def scenario(server):
        _ended, queued, taken = await _replace(server, None, serves=False)
        assert taken == {queued}
        assert not _waiting_jobs_file().exists()

        _cut_off()
        server.next_server(1)

        _assert_not_built_again(_wait(monkeypatch, server.answer, queued))

    server.run(scenario, slots=1)


def test_a_server_that_cannot_remove_the_list_takes_no_job(server, monkeypatch):
    unlink = Path.unlink

    def refuse(path: Path, *args: Any, **kwargs: Any) -> None:
        if path == _waiting_jobs_file():
            raise PermissionError('not removable')
        unlink(path, *args, **kwargs)

    async def scenario(server):
        _ended, queued, taken = await _replace(server, lambda: monkeypatch.setattr(Path, 'unlink', refuse))

        assert taken == set()
        assert _wait(monkeypatch, server.answer, queued)['reason'] == 'handover_void'

    server.run(scenario, slots=1)


@pytest.mark.parametrize('stays', ['handover-waiting.json', 'handover.json', None], ids=['list', 'handover', 'control'])
def test_a_failed_handover_that_cannot_be_removed_leaves_its_jobs_to_their_sessions(server, monkeypatch, stays):
    """A later server may read from what stays that nobody started the jobs, so this one starts none.

    The control removes both files, and the server builds its queue as before.
    """
    unlink, write = Path.unlink, handover.write_handover

    def refuse(path: Path, *args: Any, **kwargs: Any) -> None:
        if path.name == stays:
            raise PermissionError('not removable')
        unlink(path, *args, **kwargs)

    def write_and_fail(payload: dict[str, Any]) -> None:
        write(payload)
        _fail()

    async def scenario(server):
        ran = await server.submit('a/w1', waits_through=True)
        queued = await server.submit('b/w1', waits_through=True)
        await server.upgrade()
        await server.finish('a/w1')
        with monkeypatch.context() as patch:
            patch.setattr(handover, 'write_handover', write_and_fail)
            patch.setattr(Path, 'unlink', refuse)
            assert server.hand_over()['reason'] == 'handover_not_written'

        if stays is None:
            assert (await server.status(queued))['status'] == 'running'
            return
        assert _wait(monkeypatch, server.answer, queued)['reason'] == 'handover_void'
        later = await server.submit('c/w1')
        await server.finish('b/w1')
        assert server.job_env == [ran, later]

    server.run(scenario, slots=1)


def _refuse_to_remove(patch: pytest.MonkeyPatch, *names: str) -> None:
    unlink = Path.unlink

    def refuse(path: Path, *args: Any, **kwargs: Any) -> None:
        if path.name in names:
            raise PermissionError('not removable')
        unlink(path, *args, **kwargs)

    patch.setattr(Path, 'unlink', refuse)


@pytest.mark.parametrize('voided', [True, False], ids=['it-can-be-voided', 'it-cannot-be-voided'])
def test_a_job_whose_result_is_not_stored_has_one_builder_after_a_restart(server, monkeypatch, voided):
    """The failed handover stays readable, and the record of the job still says that it is queued.

    The session builds it when no later server can take it, and is not sent to build otherwise.
    """
    write = handover.write_handover
    written: list[str] = []

    def write_and_fail_once(payload: dict[str, Any]) -> None:
        if not written or voided:
            write(payload)
        written.append(payload['state'])
        if len(written) == 1 or not voided:
            _fail()

    async def scenario(server):
        await server.submit('a/w1', waits_through=True)
        queued = await server.submit('b/w1', waits_through=True)
        await server.upgrade()
        await server.finish('a/w1')
        with monkeypatch.context() as patch:
            patch.setattr(handover, 'write_handover', write_and_fail_once)
            patch.setattr(marshalld.Journal, 'record_result', _fail)
            _refuse_to_remove(patch, 'handover.json')
            assert server.hand_over()['reason'] == 'handover_not_written'
            told = _wait(monkeypatch, server.answer, queued)

        taken = server.next_server(1)
        assert ('fallback' in told, taken) == ((True, set()) if voided else (False, {queued}))
        if not voided:
            _assert_not_built_again(told)
        assert written == ['handed_over', 'void']

    server.run(scenario, slots=1)


def test_a_start_that_can_store_nothing_leaves_no_job_for_the_next_one(server, monkeypatch):
    """The start sends the session to build, so a start after it must not take the same job."""

    async def scenario(server):
        with monkeypatch.context() as patch:

            def spoil() -> None:
                for write in ('record_result', 'replay_on_restart'):
                    patch.setattr(marshalld.Journal, write, _fail)
                _refuse_to_remove(patch, 'handover.json', 'handover-waiting.json')

            _ended, queued, taken = await _replace(server, spoil)
            assert taken == set()
            assert _wait(monkeypatch, server.answer, queued)['reason'] == 'handover_void'

        assert server.next_server(1) == set()

    server.run(scenario, slots=1)


@pytest.mark.parametrize('failures', [1, 0], ids=['the-first-write-fails', 'control-none-fails'])
def test_the_reason_outlives_a_result_that_could_not_be_written_at_first(server, monkeypatch, failures):
    """The start that ends the open jobs writes the reason too, so the server after it still states it."""
    record_result = marshalld.Journal.record_result
    left = [None] * failures

    def fail_first(*args: Any) -> Any:
        if left:
            left.pop()
            _fail()
        return record_result(*args)

    async def scenario(server):
        _ended, queued, _taken = await _replace(
            server, lambda: (_cut_off(), monkeypatch.setattr(marshalld.Journal, 'record_result', fail_first))
        )
        assert not left
        assert _wait(monkeypatch, server.answer, queued)['reason'] == 'handover_void'

        server.next_server(1)

        assert _wait(monkeypatch, server.answer, queued)['reason'] == 'handover_void'

    server.run(scenario, slots=1)


def test_a_server_that_cannot_write_the_list_hands_nothing_over(server, monkeypatch):
    """The handover would have no list beside it, so the server keeps its queue and builds it."""
    write = handover.atomic_write_file

    def refuse(path: Path, *args: Any, **kwargs: Any) -> None:
        if path == _waiting_jobs_file():
            _fail()
        write(path, *args, **kwargs)

    async def scenario(server):
        await server.submit('a/w1', waits_through=True)
        queued = await server.submit('b/w1', waits_through=True)
        await server.upgrade()
        await server.finish('a/w1')
        monkeypatch.setattr(handover, 'atomic_write_file', refuse)

        assert server.hand_over()['reason'] == 'handover_not_written'
        assert not handover.handover_path().exists()
        assert (await server.status(queued))['status'] == 'running'

    server.run(scenario, slots=1)


@pytest.mark.parametrize('there', [False, True], ids=['no-handover-file', 'control-a-readable-one'])
def test_a_missing_handover_is_no_unreadable_one(server, monkeypatch, there):
    """A server that was killed left no file: its queued job ends as before, and no line speaks of a handover."""

    async def scenario(server):
        _ended, queued, taken = await _replace(server, None if there else _missing)

        assert _log('handover_void') == []
        assert len(_log('handover_taken')) == int(there)
        assert taken == ({queued} if there else set())
        waited = _wait(monkeypatch, server.answer, queued)
        assert (waited['status'], waited['job_status']) == ('success', 'running' if there else 'killed')
        assert 'reason' not in waited

    server.run(scenario, slots=1)


_NOT_TAKEN_OVER = {'reason': 'not_taken_over'}


@pytest.mark.parametrize('refusal', ['project_path_missing', 'not_registered'])
def test_a_wait_names_the_cause_of_a_job_that_was_not_taken_over(server, monkeypatch, refusal):
    """Nobody killed the build from outside, so the message does not say so."""
    answer = {'status': 'killed', 'job_id': 'job-1', **_NOT_TAKEN_OVER, 'refusal': refusal}

    waited = _wait(monkeypatch, lambda _request: answer)

    assert (waited['status'], waited['job_status'], waited['reason']) == ('success', 'killed', 'not_taken_over')
    assert waited['refusal'] == refusal
    assert 'not taken over' in waited['message'] and refusal in waited['message']
    assert 'externally killed' not in waited['message']


@pytest.mark.parametrize(
    ('stated', 'externally'),
    [(_NOT_TAKEN_OVER, False), ({}, True), ({'reason': 'daemon_shutdown'}, True)],
    ids=['not-taken-over-without-a-cause', 'no-reason', 'another-reason'],
)
def test_a_wait_invents_no_cause(server, monkeypatch, stated, externally):
    """A server that states no ``refusal`` gets none, and every other killed job reads as before."""
    waited = _wait(monkeypatch, lambda _request: {'status': 'killed', 'job_id': 'job-1', **stated})

    assert 'refusal' not in waited
    assert ('externally killed' in waited['message']) is externally
    assert 'None' not in waited['message'] and '()' not in waited['message']
