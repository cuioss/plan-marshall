#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A server that could not end its handover starts no job of it whose start it cannot store.

The record of such a job would say ``queued`` while it builds. A server that starts after a
kill finds the handover and that record, and sends the session to build the job again.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import marshalld
import pytest
from _build_daemon_fixtures import Server

DISK_FULL = OSError(28, 'No space left on device')

#: The two ways in which a handover stays, and the control in which it is ended.
STAYS = ['note', 'removal']
ENDED = 'ended'


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


def _refuse(*_args: Any, **_kwargs: Any) -> None:
    raise DISK_FULL


def _handover_voids(server: Server) -> list[dict[str, Any]]:
    log = server.home / 'marshalld' / 'daemon.log'
    lines = log.read_text(encoding='utf-8').splitlines() if log.exists() else []
    return [event for event in map(json.loads, lines) if event['event'] == 'handover_void']


async def _next_server_with_a_job_of_the_handover(server: Server, monkeypatch, handover: str) -> str:
    """Start the next server over a handover of one job; return the job, which its directory still holds back."""
    assert server.in_process('a/w1')
    job = await server.submit('a/w1', waits_through=True)
    await server.upgrade()
    server.hand_over()
    if handover == 'note':
        monkeypatch.setattr(marshalld, 'note_taken_jobs', _refuse)
    elif handover == 'removal':
        monkeypatch.setattr(marshalld, 'clear_handover', lambda: False)
    assert server.next_server(3) == {job}
    return job


def _let_no_start_be_stored(server: Server, monkeypatch, unstorable, *, record_is_missing: bool = False) -> None:
    stored = server.daemon._journal.record_status

    def record_status(job_id: str, status: str) -> Any:
        if unstorable(job_id):
            if record_is_missing:
                return None
            raise DISK_FULL
        return stored(job_id, status)

    monkeypatch.setattr(server.daemon._journal, 'record_status', record_status)


async def _free_the_directory(server: Server) -> None:
    server.in_process_done('a/w1')
    server.daemon._admit_ready()
    await asyncio.sleep(0.01)


@pytest.mark.parametrize(
    ('handover', 'of_the_handover', 'storable', 'starts'),
    [
        ('note', True, False, False),
        ('removal', True, False, False),
        (ENDED, True, False, True),
        ('note', True, True, True),
        ('removal', True, True, True),
        ('note', False, False, True),
        ('removal', False, False, True),
    ],
    ids=[
        'the-note-cannot-be-written',
        'the-file-cannot-be-removed-for-certain',
        'control-the-handover-was-ended',
        'control-the-start-is-stored-below-a-note-that-fails',
        'control-the-start-is-stored-below-a-file-that-stays',
        'control-a-normal-submit-below-a-note-that-fails',
        'control-a-normal-submit-below-a-file-that-stays',
    ],
)
def test_only_a_job_of_a_handover_that_stays_does_not_start_when_its_start_cannot_be_stored(
    server, monkeypatch, handover, of_the_handover, storable, starts
):
    """The controls differ in one variable each: the handover, where the job came from, the store."""

    async def scenario(server):
        taken = await _next_server_with_a_job_of_the_handover(server, monkeypatch, handover)
        _let_no_start_be_stored(
            server, monkeypatch, lambda job_id: not storable and (job_id == taken) is of_the_handover
        )
        job = taken if of_the_handover else await server.submit('b/w1')
        await _free_the_directory(server)

        reply = await server.status(job)

        assert (reply['status'], reply.get('reason'), job in server.job_env) == (
            ('running', None, True) if starts else ('killed', 'handover_void', False)
        )

    server.run(scenario)


@pytest.mark.parametrize('handover', [*STAYS, ENDED], ids=['note', 'removal', 'control-the-handover-was-ended'])
def test_a_job_of_which_the_journal_holds_no_record_does_not_start_below_a_handover_that_stays(
    server, monkeypatch, handover
):
    """A journal that answers with no record has stored no start. The control ends the handover."""

    async def scenario(server):
        job = await _next_server_with_a_job_of_the_handover(server, monkeypatch, handover)
        _let_no_start_be_stored(server, monkeypatch, lambda job_id: job_id == job, record_is_missing=True)
        before = len(_handover_voids(server))

        await _free_the_directory(server)

        reply = await server.status(job)
        starts = handover == ENDED
        assert (reply['status'], reply.get('reason'), job in server.job_env) == (
            ('running', None, True) if starts else ('killed', 'handover_void', False)
        )
        assert [event['reason'] for event in _handover_voids(server)[before:]] == (
            [] if starts else ['start_not_stored']
        )

    server.run(scenario)


@pytest.mark.parametrize('handover', [*STAYS, ENDED], ids=['note', 'removal', 'control-the-handover-was-ended'])
def test_the_end_of_a_job_that_did_not_start_stores_the_results_kept_in_memory(server, monkeypatch, handover):
    """The control ends the handover: the job starts, no job ends, and the kept result stays in memory."""

    async def scenario(server):
        job = await _next_server_with_a_job_of_the_handover(server, monkeypatch, handover)
        earlier = await server.submit('b/w1')
        server.daemon._kept_results[earlier] = {'status': 'success', 'exit_code': 0, 'store_fault': str(DISK_FULL)}
        _let_no_start_be_stored(server, monkeypatch, lambda job_id: job_id == job)

        await _free_the_directory(server)

        assert (earlier in server.daemon._kept_results) is (handover == ENDED)

    server.run(scenario)


@pytest.mark.parametrize('handover', [*STAYS, ENDED], ids=['note', 'removal', 'control-the-handover-was-ended'])
def test_a_job_that_did_not_start_frees_its_directory_and_its_slot(server, monkeypatch, handover):
    """The control ends the handover: the job then builds in its directory, and the same submit joins it."""

    async def scenario(server):
        job = await _next_server_with_a_job_of_the_handover(server, monkeypatch, handover)
        _let_no_start_be_stored(server, monkeypatch, lambda job_id: job_id == job)
        server.configure_slots(1)
        await _free_the_directory(server)

        later = await server.submit('a/w1')
        await asyncio.sleep(0.01)

        freed = handover != ENDED
        assert (await server.status(later))['status'] == 'running'
        assert (later != job) is freed
        assert server.job_env == ([later] if freed else [job])
        assert (server.daemon._scheduler.entry(job) is None) is freed

    server.run(scenario)


@pytest.mark.parametrize('handover', [*STAYS, ENDED], ids=['note', 'removal', 'control-the-handover-was-ended'])
def test_the_daemon_log_names_the_job_that_did_not_start_and_the_cause(server, monkeypatch, handover):
    """The control ends the handover: the job starts, and no line says that it did not."""

    async def scenario(server):
        job = await _next_server_with_a_job_of_the_handover(server, monkeypatch, handover)
        before = len(_handover_voids(server))
        _let_no_start_be_stored(server, monkeypatch, lambda job_id: job_id == job)

        await _free_the_directory(server)

        named = _handover_voids(server)[before:]
        expected = [] if handover == ENDED else [('start_not_stored', [job], f'OSError: {DISK_FULL}')]
        assert [(event['reason'], event['job_ids'], event['error']) for event in named] == expected

    server.run(scenario)


@pytest.mark.parametrize(
    ('marked_void', 'reply'),
    [(True, ('killed', 'handover_void')), (False, ('killed', None))],
    ids=['the-handover-is-marked-void', 'the-handover-cannot-be-marked-void'],
)
def test_a_job_whose_end_cannot_be_stored_either_is_sent_to_its_session_only_below_a_void_handover(
    server, monkeypatch, marked_void, reply
):
    """The only variable is whether the handover could be marked void, so that no later server builds the job."""

    async def scenario(server):
        job = await _next_server_with_a_job_of_the_handover(server, monkeypatch, 'removal')
        _let_no_start_be_stored(server, monkeypatch, lambda job_id: job_id == job)
        monkeypatch.setattr(server.daemon._journal, 'record_result', _refuse)
        monkeypatch.setattr(marshalld, 'void_handover', lambda: marked_void)

        await _free_the_directory(server)

        answer = await server.status(job)
        assert (answer['status'], answer.get('reason'), job in server.job_env) == (*reply, False)

    server.run(scenario)


@pytest.mark.parametrize('handover', [*STAYS, ENDED], ids=['note', 'removal', 'control-the-handover-was-ended'])
def test_a_server_that_starts_after_a_kill_sends_no_session_to_build_a_job_that_was_built(
    server, monkeypatch, handover
):
    """A job is built by a server or, once, by its session, and never by both.

    The control ends the handover: the job then starts without a stored start, and the server
    after the kill finds no handover that names it.
    """

    async def scenario(server):
        job = await _next_server_with_a_job_of_the_handover(server, monkeypatch, handover)
        _let_no_start_be_stored(server, monkeypatch, lambda job_id: job_id == job)
        await _free_the_directory(server)
        killed = server.daemon
        for task in killed._tasks.values():
            task.cancel()

        server.next_server(3)

        built_by_a_server = job in server.job_env
        sent_to_its_session = (await server.status(job)).get('reason') == 'handover_void'
        assert (built_by_a_server, sent_to_its_session) == ((True, False) if handover == ENDED else (False, True))

    server.run(scenario)
