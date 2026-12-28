#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""When a server hands its queue over, what it hands over, and what the next server takes.

Both servers run in this process over the same job records, and their builds run until the
test lets them finish. The next server does what a start does before it serves.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import _build_server_handover as handover
import marshalld
import pytest
from _build_daemon_fixtures import Server
from _build_directory_state import process_identity
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


def _ask_handover(server: Server, pid: int | None = None) -> dict[str, Any]:
    return server.answer({'op': 'handover', 'carrier': process_identity(os.getpid() if pid is None else pid)})


def _status(server: Server, job_id: str) -> str:
    record = server.daemon._journal.get(job_id)
    assert record is not None
    return str(record['status'])


def _next_server(server: Server, slots: int, *, serves: bool = True) -> set[str]:
    """Start the next server over the same records and return the ids of the jobs it took.

    One that does not serve was killed between its take of the queue and its first answer.
    """
    daemon = marshalld.Daemon(
        scheduler=Scheduler(max_slots=slots),
        journal=Journal(),
        log_dir=server.home / 'job-logs',
        poll_interval=0.01,
    )
    taken: set[str] = daemon._take_handover()
    daemon._journal.replay_on_restart(keep=taken)
    daemon._claim_queue(taken)
    if serves:
        daemon._end_handover()
    server.daemon = daemon
    return taken


async def _finish_all(server: Server, names: dict[str, str]) -> list[str]:
    """End the running build again and again; return the names of the builds in their starting order."""
    await asyncio.sleep(0.05)
    while len(server.job_env) < len(names):
        started = len(server.job_env)
        await server.finish(names[server.job_env[-1]])
        # The next job is started by a poll or by the end of the one before it.
        server.daemon._admit_ready()
        await asyncio.sleep(0.05)
        assert len(server.job_env) > started, 'no build started after the one before it had ended'
    return [names[job_id] for job_id in server.job_env]


def test_the_handover_waits_for_every_running_build_and_starts_no_queued_one(server):
    """Two builds run and one waits: it is handed over when both have ended, and not after the first."""

    async def scenario(server):
        one, two = await server.submit('a/w1', waits_through=True), await server.submit('b/w1', waits_through=True)
        queued = await server.submit('c/w1', waits_through=True)

        assert (await server.upgrade())['waits_for'] == [one, two]
        await server.finish('a/w1')
        early = _ask_handover(server)
        await server.finish('b/w1')

        assert (early['status'], early['reason'], early['waits_for']) == ('refused', 'builds_open', [two])
        assert _ask_handover(server) == {'status': 'ok', 'handed_over': [queued]}
        assert server.job_env == [one, two]
        assert [_status(server, job) for job in (one, two, queued)] == ['success', 'success', 'queued']

    server.run(scenario, slots=2)


def test_a_server_that_only_holds_queued_builds_hands_them_over_at_once(server):
    """No build of the server runs, because a build outside it holds the directory: nothing is waited for."""

    async def scenario(server):
        assert server.in_process('a/w1')
        queued = await server.submit('a/w1', waits_through=True)

        assert (await server.upgrade())['waits_for'] == []

        assert _ask_handover(server)['handed_over'] == [queued]

    server.run(scenario)


def test_an_empty_queue_is_handed_over_and_the_next_server_takes_nothing(server):
    async def scenario(server):
        running = await server.submit('a/w1', waits_through=True)
        await server.upgrade()
        await server.finish('a/w1')

        assert _ask_handover(server) == {'status': 'ok', 'handed_over': []}
        assert _next_server(server, 1) == set()
        assert _status(server, running) == 'success'
        assert not handover.handover_path().exists()

    server.run(scenario)


def test_a_build_that_times_out_during_the_pause_ends_as_usual_and_the_handover_follows(server, monkeypatch):
    """The pause changes nothing about a build's own limit, and the queued build is not lost with it."""
    run_job = marshalld.run_job

    async def timed_out(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {**await run_job(*args, **kwargs), 'status': 'timeout', 'exit_code': -1}

    monkeypatch.setattr(marshalld, 'run_job', timed_out)

    async def scenario(server):
        running = await server.submit('a/w1', waits_through=True)
        queued = await server.submit('b/w1', waits_through=True)
        await server.upgrade()

        await server.finish('a/w1')

        assert (await server.status(running))['status'] == 'timeout'
        assert _ask_handover(server)['handed_over'] == [queued]

    server.run(scenario, slots=1)


def test_a_submit_during_the_pause_joins_the_same_build_that_runs(server):
    """The second session gets the result of the running build, and no build is queued for it."""

    async def scenario(server):
        running = await server.submit('a/w1', waits_through=True)
        await server.upgrade()

        joined = await server.submit_reply('a/w1', waits_through=True)
        await server.finish('a/w1')

        assert (joined['job_id'], joined['attached']) == (running, True)
        assert (await server.status(running))['status'] == 'success'
        assert _ask_handover(server)['handed_over'] == []

    server.run(scenario)


@pytest.mark.parametrize('cancelled', [True, False], ids=['it-was-cancelled', 'control-it-was-not'])
def test_a_queued_build_that_was_cancelled_is_not_handed_over(server, cancelled):
    """The other queued build is handed over all the same, and the counts say how many are left."""

    async def scenario(server):
        await server.submit('a/w1', waits_through=True)
        one, two = await server.submit('b/w1', waits_through=True), await server.submit('c/w1', waits_through=True)
        assert (await server.upgrade())['queued'] == 2
        if cancelled:
            request = {'op': 'cancel', 'job_id': one, 'project_path': server.tree('b/w1')}
            assert server.answer(request)['cancelled'] is True

        assert server.answer({'op': 'ping'})['queued'] == (1 if cancelled else 2)
        await server.finish('a/w1')

        assert _ask_handover(server)['handed_over'] == ([two] if cancelled else [one, two])
        assert _status(server, one) == ('killed' if cancelled else 'queued')

    server.run(scenario, slots=1)


@pytest.mark.parametrize('replaced', [True, False], ids=['a-later-upgrade', 'control-the-only-upgrade'])
def test_only_the_process_of_the_newest_upgrade_gets_the_queue(server, replaced):
    """The process of an upgrade that a later one replaced is refused by name, and nothing changes for it."""

    async def scenario(server):
        first, second = os.getppid(), os.getpid()
        queued = await server.submit('b/w1', waits_through=True) if server.in_process('b/w1') else ''
        assert server.answer({'op': 'upgrade', 'carrier': process_identity(first)})['replaced'] is False
        if replaced:
            assert (await server.upgrade())['replaced'] is True

        answer = _ask_handover(server, first)

        if replaced:
            assert (answer['status'], answer['reason']) == ('refused', 'upgrade_superseded')
            assert not handover.handover_path().exists()
            assert server.answer({'op': 'ping'})['upgrade'] == 'pending'
            assert _ask_handover(server, second)['handed_over'] == [queued]
        else:
            assert answer['handed_over'] == [queued]

    server.run(scenario)


@pytest.mark.parametrize('stored', [False, True], ids=['its-record-cannot-be-written', 'control-it-can'])
def test_a_submit_whose_record_cannot_be_written_is_refused_and_leaves_no_job(server, monkeypatch, stored):
    """Without a record the job could not be handed over: the caller is told, and builds it itself."""

    async def scenario(server):
        def fail(*_args: Any) -> None:
            raise OSError('disk full')

        if not stored:
            monkeypatch.setattr(server.daemon._journal, 'record_spec', fail)

        reply = await server.submit_reply('a/w1', waits_through=True)
        await asyncio.sleep(0.05)

        if stored:
            assert (reply['status'], server.job_env) == ('queued', [reply['job_id']])
            return
        assert (reply['status'], reply['reason']) == ('refused', 'job_record_not_stored')
        ping = server.answer({'op': 'ping'})
        assert (ping['in_flight'], ping['queued'], server.job_env) == (0, 0, [])

    server.run(scenario)


@pytest.mark.parametrize('written', [False, True], ids=['the-handover-cannot-be-written', 'control-it-can'])
def test_a_handover_that_cannot_be_written_ends_the_upgrade_and_not_the_queue(server, monkeypatch, written):
    """The server keeps its queue, says that no upgrade is pending any more, and builds on."""

    def fail(_payload: dict[str, Any]) -> None:
        raise OSError('disk full')

    if not written:
        monkeypatch.setattr(marshalld, 'write_handover', fail)

    async def scenario(server):
        await server.submit('a/w1', waits_through=True)
        queued = await server.submit('b/w1', waits_through=True)
        await server.upgrade()
        await server.finish('a/w1')

        answer = _ask_handover(server)
        await asyncio.sleep(0.05)

        if written:
            assert (answer['status'], _status(server, queued)) == ('ok', 'queued')
            return
        assert (answer['status'], answer['reason']) == ('refused', 'handover_not_written')
        assert server.answer({'op': 'ping'})['upgrade'] == 'none'
        assert (server.job_env[-1], _status(server, queued)) == (queued, 'running')

    server.run(scenario, slots=1)


def _unreadable() -> None:
    handover.handover_path().write_text('{"state": "handed_over", "jobs": [', encoding='utf-8')


def _of_another_version() -> None:
    handover.write_handover({**(handover.read_handover() or {}), 'version': 'another'})


def _too_old() -> None:
    written = handover.read_handover() or {}
    handover.write_handover({**written, 'written_epoch': written['written_epoch'] - 3600})


@pytest.mark.parametrize(
    ('spoil', 'reason'),
    [(_unreadable, None), (_of_another_version, 'handover_void'), (_too_old, 'handover_void'), (None, None)],
    ids=['unreadable', 'of-another-version', 'too-old', 'control-as-it-was-written'],
)
def test_a_handover_that_cannot_be_taken_starts_no_build(server, spoil, reason):
    """Its jobs end as ``killed``, so no session waits for a build that nobody runs."""

    async def scenario(server):
        await server.submit('a/w1', waits_through=True)
        queued = await server.submit('b/w1', waits_through=True)
        await server.upgrade()
        await server.finish('a/w1')
        assert _ask_handover(server)['status'] == 'ok'
        if spoil is not None:
            spoil()

        taken = _next_server(server, 1)
        server.daemon._admit_ready()
        await asyncio.sleep(0.05)

        assert not handover.handover_path().exists()
        if spoil is None:
            assert (taken, _status(server, queued), server.job_env[-1]) == ({queued}, 'running', queued)
            return
        assert (taken, _status(server, queued), queued in server.job_env) == (set(), 'killed', False)
        if reason:
            assert (await server.status(queued))['reason'] == reason

    server.run(scenario, slots=1)


@pytest.mark.parametrize('served', [True, False], ids=['after-it-served', 'before-it-served'])
def test_a_second_start_does_not_take_the_same_handover_again(server, served):
    """The server that took the queue is killed: the one after it runs none of it."""

    async def scenario(server):
        await server.submit('a/w1', waits_through=True)
        queued = await server.submit('b/w1', waits_through=True)
        await server.upgrade()
        await server.finish('a/w1')
        _ask_handover(server)

        assert _next_server(server, 1, serves=served) == {queued}
        assert handover.handover_path().exists() is (not served)
        assert _next_server(server, 1) == set()
        server.daemon._admit_ready()

        assert (_status(server, queued), queued in server.job_env) == ('killed', False)

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    ('left', 'first'),
    [('ac', 'c'), ('a', 'a'), ('abc', 'b')],
    ids=['the-one-after-it', 'control-the-first-again', 'control-it-has-a-build'],
)
def test_the_turn_of_a_project_without_a_build_goes_to_the_next_one(left, first):
    """It was the turn of ``b`` in the order a, b, c when the queue was handed over."""
    scheduler = Scheduler(max_slots=1)
    for project in left:
        scheduler.restore(f'job-{project}', {'project_path': f'/{project}'}, project, f'/{project}', 1.0)

    scheduler.restore_rotation(['a', 'b', 'c'], 'b')

    assert scheduler.next_project() == first


@pytest.mark.parametrize(
    'ended',
    [1, 2, None],
    ids=['while-the-first-project-is-next', 'while-the-second-project-is-next', 'control-one-server'],
)
def test_the_builds_of_two_projects_start_in_the_order_they_would_have_had(server, ended):
    """The turn of the projects and the order within each go to the next server with the jobs.

    ``ended`` builds have ended at the handover, which decides whose turn is next.
    """
    names = ('a/w1', 'a/w2', 'a/w3', 'b/w1', 'b/w2')
    order: list[str] = []

    async def scenario(server):
        jobs = {await server.submit(name, waits_through=True): name for name in names}
        if ended is not None:
            for name in names[: ended - 1]:
                await server.finish(name)
            await server.upgrade()
            await server.finish(names[ended - 1])
            assert len(_ask_handover(server)['handed_over']) == len(names) - ended
            assert len(_next_server(server, 1)) == len(names) - ended
            server.daemon._admit_ready()
            await asyncio.sleep(0.05)
        order.extend(await _finish_all(server, jobs))

    server.run(scenario, slots=1)

    assert order == ['a/w1', 'a/w2', 'b/w1', 'a/w3', 'b/w2']
