#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""How the build server admits jobs while the machine is short of memory.

The reading is given to the server, and the reserve is set to 1 000 MiB. In-process builds
take the real per-directory lock on the same file.
"""

from __future__ import annotations

import asyncio
import json

import marshalld
import pytest
from _build_daemon_fixtures import NOTATION, Server
from _build_server_protocol import make_job_spec

SHORT, AMPLE = 900, 9000


@pytest.fixture
def server(tmp_path, monkeypatch):
    server = Server(tmp_path, monkeypatch)
    server.configure(memory_reserve_mb=1000)
    return server


async def _one_runs(server: Server) -> str:
    """Start one job and let it have run for so long that it has its memory."""
    job = await server.submit('a/w1')
    _age(server, job)
    return job


def _age(server, job: str) -> None:
    """Let a running job have been admitted three minutes earlier than it was."""
    server.daemon._scheduler.entry(job).admitted_at -= 180


async def _settle(server) -> None:
    """Give the daemon's own timer a few passes."""
    await asyncio.sleep(0.1)


@pytest.mark.parametrize(('available', 'expected'), [(SHORT, 'queued'), (AMPLE, 'running')], ids=['short', 'control'])
def test_a_job_does_not_start_beside_another_while_memory_is_short(server, available, expected):
    async def scenario(server):
        await _one_runs(server)
        server.memory(available)

        job = await server.submit('b/w1')

        assert (await server.status(job))['status'] == expected

    server.run(scenario)


def test_a_waiting_session_is_told_memory_with_both_amounts(server):
    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)

        reply = await server.status(await server.submit('b/w1'))

        assert reply['waiting_reason'] == 'memory'
        assert reply['waiting_on'] == 'available 900 MiB, required more than 1000 MiB'
        assert (reply['expected_start_seconds'], reply['expected_end_seconds']) == ('n/a', 'n/a')

    server.run(scenario)


def test_a_job_starts_at_once_when_no_other_build_runs(server):
    """The control is the second job, held back by the same reading."""

    async def scenario(server):
        server.memory(1)

        first = await server.submit('a/w1')
        second = await server.submit('b/w1')

        assert (await server.status(first))['status'] == 'running'
        assert (await server.status(second))['status'] == 'queued'

    server.run(scenario)


def test_a_job_that_runs_alone_never_waits_for_memory(server):
    """It waits for the running build and no longer; the ordinary job behind it is the control."""

    async def scenario(server):
        await _one_runs(server)
        server.memory(1)
        lone = await server.submit('b/w1', '--no-parallel')
        assert (await server.status(lone))['status'] == 'queued'
        assert (await server.status(lone))['waiting_reason'] != 'memory'

        await server.finish('a/w1')
        ordinary = await server.submit('c/w1')

        assert [(await server.status(job))['status'] for job in (lone, ordinary)] == ['running', 'queued']

    server.run(scenario)


def test_a_held_job_starts_when_memory_comes_back_without_a_waiting_client(server):
    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)
        job = await server.submit('b/w1')
        await _settle(server)
        assert server.daemon._scheduler.entry(job).admitted_at == 0

        server.memory(AMPLE)
        await _settle(server)

        assert server.daemon._scheduler.entry(job).admitted_at > 0

    server.run(scenario)


def test_a_held_job_starts_when_the_other_build_has_ended(server):
    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)
        job = await server.submit('b/w1')

        await server.finish('a/w1')

        assert (await server.status(job))['status'] == 'running'

    server.run(scenario)


def test_jobs_that_arrive_together_do_not_all_start_on_one_reading(server):
    """Each job that just started adds one reserve: 3 500 MiB is room for three more."""

    async def scenario(server):
        await _one_runs(server)
        server.memory(3500)

        jobs = [await server.submit(f'{name}/w1') for name in 'bcdef']

        statuses = [(await server.status(job))['status'] for job in jobs]
        assert statuses == ['running', 'running', 'running', 'queued', 'queued']

    server.run(scenario, slots=10)


def test_the_jobs_start_in_their_order_once_memory_is_back(server):
    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)
        jobs = [await server.submit(f'{name}/w1') for name in 'bcd']

        server.memory(AMPLE)
        await _settle(server)

        assert server.job_env[1:] == jobs

    server.run(scenario, slots=10)


def test_no_later_job_passes_the_one_that_memory_holds_back(server):
    """Every job behind it names memory too; the control is the same queue with memory to spare."""

    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)
        held = await server.submit('b/w1')
        later = await server.submit('c/w1')

        assert [(await server.status(job))['waiting_reason'] for job in (held, later)] == ['memory', 'memory']
        server.memory(AMPLE)
        assert [(await server.status(job))['status'] for job in (held, later)] == ['running', 'running']

    server.run(scenario, slots=10)


@pytest.mark.parametrize(('available', 'started'), [(SHORT, False), (AMPLE, True)], ids=['short', 'control-ample'])
def test_an_in_process_build_waits_beside_a_running_job(server, available, started):
    async def scenario(server):
        await _one_runs(server)
        server.memory(available)

        assert server.in_process('x/w1') is started

    server.run(scenario)


def test_a_job_and_an_in_process_build_start_in_their_order(server):
    """The job came first, so the in-process build does not start before it."""

    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)
        job = await server.submit('b/w1')
        assert not server.in_process('x/w1')

        server.memory(1500)
        assert not server.in_process('x/w1')
        assert (await server.status(job))['status'] == 'running'

        # The job has just started and adds one reserve of its own.
        assert not server.in_process('x/w1')
        server.memory(2500)
        assert server.in_process('x/w1')

    server.run(scenario)


def test_a_job_waits_for_an_in_process_build_that_memory_holds_back(server):
    """The control is the same job with no build waiting ahead of it."""

    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)
        assert not server.in_process('x/w1')
        server.memory(1500)

        job = await server.submit('b/w1')
        assert (await server.status(job))['status'] == 'queued'

        assert server.in_process('x/w1')
        server.memory(AMPLE)
        assert (await server.status(job))['status'] == 'running'

    server.run(scenario)


@pytest.mark.parametrize('short', [True, False], ids=['memory-holds-it-back', 'control-it-takes-the-directory'])
def test_an_admitted_job_does_not_wait_for_a_build_of_its_directory_that_memory_holds_back(server, short):
    """That build waits for the job to end, so the job's child passes it although it came first."""

    async def scenario(server):
        await _one_runs(server)
        server.memory(AMPLE)
        assert server.in_process('b/w1')
        assert not server.in_process('b/w1', ticket='first')
        job = await server.submit('b/w1')
        server.in_process_done('b/w1')
        await _settle(server)
        assert not server.in_process('b/w1', job_id=job, ticket='child')
        server.memory(SHORT if short else AMPLE)
        assert server.in_process('b/w1', ticket='first') is not short

        [row] = [row for row in (await server.queue())['builds'] if row['job_id'] == job]

        assert (row['state'], row['waiting_reason']) == (('running', '') if short else ('queued', 'directory'))
        assert server.in_process('b/w1', job_id=job, ticket='child') is short

    server.run(scenario)


def test_the_queue_names_the_reason_and_gives_no_start_to_a_waiting_build(server):
    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)
        await server.submit('b/w1')
        assert not server.in_process('x/w1')

        reply = await server.queue()

        waiting = [row for row in reply['builds'] if row['state'] == 'queued']
        assert [row['waiting_reason'] for row in waiting] == ['memory', 'memory']
        assert {row['waiting_on'] for row in waiting} == {'available 900 MiB, required more than 1000 MiB'}
        assert {row['expected_start_seconds'] for row in waiting} == {'n/a'}
        assert (reply['memory_rule'], reply['memory_reserve_mb'], reply['memory_available_mb']) == (
            'in_effect',
            1000,
            900,
        )

    server.run(scenario)


def test_a_machine_without_a_reading_holds_nothing_back_and_says_so(server):
    async def scenario(server):
        await _one_runs(server)
        server.memory(None)

        job = await server.submit('b/w1')

        assert (await server.status(job))['status'] == 'running'
        ping = await server.daemon.handle_request({'op': 'ping'})
        assert (ping['memory_rule'], ping['memory_available_mb']) == ('not_in_effect', 'unknown')

    server.run(scenario)


def test_a_changed_reserve_applies_without_a_restart(server):
    """The control is the same job, held back under the reserve set before."""

    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)
        job = await server.submit('b/w1')
        assert (await server.status(job))['status'] == 'queued'

        server.configure(memory_reserve_mb=0)
        await _settle(server)

        assert (await server.status(job))['status'] == 'running'
        assert (await server.daemon.handle_request({'op': 'ping'}))['memory_rule'] == 'off'

    server.run(scenario)


def test_the_file_says_which_job_waits_for_memory_and_is_not_written_on_every_pass(server):
    async def scenario(server):
        running = await _one_runs(server)
        server.memory(SHORT)
        held = await server.submit('b/w1')
        later = await server.submit('c/w1')
        await _settle(server)
        before = server.queue_file.stat().st_mtime_ns

        await _settle(server)

        jobs = json.loads(server.queue_file.read_text(encoding='utf-8'))['server_jobs']
        assert {job['job_id']: job.get('waits_for') for job in jobs} == {running: None, held: 'memory', later: None}
        assert server.queue_file.stat().st_mtime_ns == before

    server.run(scenario, slots=10)


def test_a_queue_file_that_cannot_be_written_stops_no_job_and_keeps_the_rule(server, monkeypatch):
    def broken(_update):
        raise TimeoutError('guard is taken')

    async def scenario(server):
        monkeypatch.setattr(marshalld, 'exchange_server_jobs', broken)
        server.memory(SHORT)

        first = await server.submit('a/w1')
        second = await server.submit('b/w1')
        await _settle(server)

        assert (await server.status(first))['status'] == 'running'
        assert (await server.status(second))['waiting_reason'] == 'memory'

    server.run(scenario)


def test_a_job_that_a_pending_upgrade_keeps_does_not_say_memory(server):
    """It is kept for the next server, so it keeps no in-process build waiting for memory."""

    async def scenario(server):
        await _one_runs(server)
        server.memory(SHORT)
        kept = (await server.daemon.handle_request(_submit_through_a_change(server, 'b/w1')))['job_id']
        assert (await server.status(kept))['waiting_reason'] == 'memory'

        server.daemon._upgrade = {'pid': 1}
        server.daemon._jobs_changed = True
        await _settle(server)

        jobs = json.loads(server.queue_file.read_text(encoding='utf-8'))['server_jobs']
        assert [job.get('waits_for') for job in jobs] == [None, None]
        assert (await server.status(kept))['waiting_reason'] != 'memory'

    server.run(scenario)


def _submit_through_a_change(server, name: str) -> dict:
    """Return the submit of a session that waits through a change of servers."""
    tree = server.tree(name)
    command = ['python3', f'{tree}/.plan/execute-script.py', NOTATION, 'run', '--command-args', 'verify']
    return {'op': 'submit', 'job': make_job_spec(command, tree, tree, 'plan-w1').to_dict(), 'handover': True}
