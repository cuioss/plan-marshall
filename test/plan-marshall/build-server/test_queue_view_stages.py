#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""What an admitted build still waits for, in the reply to the ``queue`` request.

The child of a server job takes its directory after the admission, and a build of a plan
takes a slot of the machine after its directory. The list states the start of the build
itself, so it plays these waits forward too.
"""

from __future__ import annotations

import asyncio
import os

import pytest
from _build_daemon_fixtures import NOTATION, Server, near

BUILD = {'notation': NOTATION, 'build_timeout_seconds': 600}
HOLDER = f'inproc-w1 (pid {os.getpid()})'

#: The longest time a build waits before it builds: for its directory, and for a slot.
WAIT_ALLOWANCE = 2405


@pytest.fixture
def server(tmp_path, monkeypatch):
    bench = Server(tmp_path, monkeypatch)
    for repository in ('a', 'b', 'x'):
        bench.register(repository)
    return bench


async def row_of(server, *, job_id: str = '', worktree: str = '') -> dict:
    rows = (await server.queue())['builds']
    found: dict = next(row for row in rows if row['job_id'] == job_id and row['worktree'].endswith(worktree))
    return found


@pytest.mark.parametrize(
    ('second', 'start'), [('x/w1', 200), ('x/w2', 100)], ids=['same-directory', 'control-another-directory']
)
def test_an_in_process_build_that_waits_for_the_directory_goes_before_a_later_job(server, second, start):
    async def scenario(server):
        server.learn('x', 100)
        server.in_process('x/w1', **BUILD)
        server.in_process(second, ticket='second', **BUILD)
        job = await server.submit('x/w1')

        rows = (await server.queue())['builds']

        assert [row['job_id'] for row in rows] == ['', '', job]
        assert (rows[-1]['expected_start_seconds'], rows[-1]['expected_end_seconds']) == (
            near(start),
            near(start + 100),
        )
        assert (await server.status(job))['expected_end_seconds'] == near(start + 100)

    server.run(scenario)


@pytest.mark.parametrize(('slots', 'start'), [(1, 300), (2, 120)], ids=['keeps-the-only-slot', 'control-another-slot'])
def test_a_job_that_waits_for_its_directory_keeps_its_slot_from_the_others(server, slots, start):
    """The daemon admits the job of ``x/w1`` when the first build there ends, at 100.

    The build that waited there runs first, so the job runs from 200 to 300. The directory
    of the other job is free at 120.
    """

    async def scenario(server):
        server.learn('x', 100)
        server.learn('b', 120)
        server.in_process('x/w1', plan_id='NO_PLAN', **BUILD)
        server.in_process('x/w1', plan_id='NO_PLAN', ticket='second', **BUILD)
        server.in_process('b/w1', plan_id='NO_PLAN', **BUILD)
        await server.submit('x/w1')
        other = await server.submit('b/w1')

        assert (await row_of(server, job_id=other))['expected_start_seconds'] == near(start)

    server.run(scenario, slots=slots)


@pytest.mark.parametrize('behind', [True, False], ids=['behind-another-build', 'control-alone'])
def test_a_job_whose_child_waits_for_its_directory_does_not_run_yet(server, behind):
    async def scenario(server):
        server.learn('x', 100)
        server.in_process('x/w1', **BUILD)
        if behind:
            server.in_process('x/w1', ticket='second', **BUILD)
        job = await server.submit('x/w1')
        server.in_process_done('x/w1')
        await asyncio.sleep(0.05)
        assert server.job_env == [job], 'the daemon has admitted the job'
        assert server.in_process('x/w1', job_id=job, ticket='child', **BUILD) is not behind
        if behind:
            assert server.in_process('x/w1', ticket='second', **BUILD)

        row = await row_of(server, job_id=job)

        assert row['state'] == ('queued' if behind else 'running')
        assert (row['waiting_on'], row['waiting_reason']) == ((HOLDER, 'directory') if behind else ('', ''))
        assert (row['expected_start_seconds'], row['elapsed']) == (near(100 if behind else 0), near(0))
        assert row['eta'] == ('n/a' if behind else near(100))

    server.run(scenario)


@pytest.mark.parametrize('asked_again', [False, True], ids=['has-not-asked-again', 'control-has-its-directory'])
def test_a_job_is_not_overdue_before_its_child_builds(server, asked_again):
    """The build ahead is gone. The child asks for its directory at intervals, so it does not hold it at once."""

    async def scenario(server):
        server.learn('x', 100)
        server.in_process('x/w1', **BUILD)
        server.in_process('x/w1', ticket='second', **BUILD)
        job = await server.submit('x/w1')
        server.in_process_done('x/w1')
        await asyncio.sleep(0.05)
        assert not server.in_process('x/w1', job_id=job, ticket='child', **BUILD)
        assert server.in_process('x/w1', ticket='second', **BUILD)
        server.age(job, 500)
        server.in_process_done('x/w1', ticket='second')
        if asked_again:
            assert server.in_process('x/w1', job_id=job, ticket='child', **BUILD)

        row = await row_of(server, job_id=job)

        assert (row['overdue'], row['elapsed'], row['expected_end_seconds']) == (False, near(0), near(100))

    server.run(scenario)


@pytest.mark.parametrize(
    ('waited', 'lost'),
    [(WAIT_ALLOWANCE + 100, 100), (100, 0), (0, 0)],
    ids=['waited-longer-than-the-allowance', 'waited-within-the-allowance', 'control-built-at-once'],
)
def test_the_latest_end_of_a_job_counts_only_a_wait_beyond_the_allowance(server, waited, lost):
    """A build has its whole limit from the moment it runs. The server ends a job when
    its bound and the allowance for the waits have passed since the admission."""

    async def scenario(server):
        job = await server.submit('x/w1')
        await asyncio.sleep(0)
        server.age(job, waited)
        assert server.in_process('x/w1', job_id=job, ticket='child', **BUILD)

        row = await row_of(server, job_id=job)

        assert (row['state'], row['elapsed']) == ('running', near(0))
        assert row['latest_end_seconds'] == near(server.job_timeouts[job] - lost)

    server.run(scenario)


@pytest.mark.parametrize('behind', [True, False], ids=['child-waits', 'control-child-builds'])
def test_the_latest_end_of_a_job_does_not_move_with_the_builds_its_child_waits_for(server, behind):
    async def scenario(server):
        server.in_process('x/w1', **BUILD)
        if behind:
            server.in_process('x/w1', ticket='second', **BUILD)
        job = await server.submit('x/w1')
        server.in_process_done('x/w1')
        await asyncio.sleep(0.05)
        assert server.in_process('x/w1', job_id=job, ticket='child', **BUILD) is not behind
        if behind:
            assert server.in_process('x/w1', ticket='second', **BUILD)

        row = await row_of(server, job_id=job)

        assert row['state'] == ('queued' if behind else 'running')
        assert row['latest_end_seconds'] == near(server.job_timeouts[job])

    server.run(scenario)


@pytest.mark.parametrize('alone', [True, False], ids=['runs-alone', 'control-ordinary'])
def test_a_job_whose_child_waits_for_a_build_that_runs_alone_does_not_run_yet(server, alone):
    """The admission did not see that build: the queue file could not be read or written."""

    async def scenario(server):
        server.learn('x', 100)
        server.in_process('x/w1', alone=alone, **BUILD)
        readable = server.queue_file.read_text(encoding='utf-8')
        server.queue_file.write_text('{}', encoding='utf-8')
        job = await server.submit('a/w1')
        server.queue_file.write_text(readable, encoding='utf-8')
        assert server.in_process('a/w1', job_id=job, ticket='child', **BUILD) is not alone

        row = await row_of(server, job_id=job)

        assert row['state'] == ('queued' if alone else 'running')
        assert (row['waiting_on'], row['waiting_reason']) == ((HOLDER, 'no_parallel') if alone else ('', ''))
        assert row['expected_start_seconds'] == near(100 if alone else 0)

    server.run(scenario)


@pytest.mark.parametrize(
    ('slot', 'state', 'reason', 'start'),
    [('waiting', 'queued', 'slot', 500), ('active', 'running', '', 0)],
    ids=['waits-for-a-slot', 'control-has-a-slot'],
)
def test_a_job_whose_child_waits_for_a_slot_does_not_run_yet(server, slot, state, reason, start):
    async def scenario(server):
        server.learn('a', 500)
        server.learn('b', 100)
        server.in_process('a/w1', **BUILD)
        server.slot('active', 't-a/w1')
        job = await server.submit('b/w1')
        server.in_process('b/w1', job_id=job, **BUILD)
        server.slot(slot, 't-b/w1')

        row = await row_of(server, job_id=job)

        assert (row['state'], row['waiting_reason']) == (state, reason)
        assert (row['expected_start_seconds'], row['expected_end_seconds']) == (near(start), near(start + 100))
        assert row['eta'] == ('n/a' if reason else near(100))

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    ('waiting', 'starts'),
    [(('t-x/w1', 't-b/w1'), (530, 500)), (('t-b/w1', 't-x/w1'), (500, 600))],
    ids=['in-process-asked-first', 'control-job-asked-first'],
)
def test_the_builds_that_wait_for_a_slot_get_it_in_the_order_they_asked(server, waiting, starts):
    async def scenario(server):
        for repository, seconds in (('a', 500), ('b', 100), ('x', 30)):
            server.learn(repository, seconds)
        server.in_process('a/w1', **BUILD)
        server.slot('active', 't-a/w1')
        job = await server.submit('b/w1')
        server.in_process('b/w1', job_id=job, **BUILD)
        server.in_process('x/w1', **BUILD)
        for ticket in waiting:
            server.slot('waiting', ticket)

        rows = [await row_of(server, job_id=job), await row_of(server, worktree='x/w1')]

        assert [row['waiting_reason'] for row in rows] == ['slot', 'slot']
        assert [row['expected_start_seconds'] for row in rows] == [near(start) for start in starts]

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    ('plan_id', 'start'), [('plan-of-c', 500), ('NO_PLAN', 50)], ids=['needs-a-slot', 'control-needs-none']
)
def test_a_waiting_in_process_build_of_a_plan_starts_when_a_slot_is_free(server, plan_id, start):
    async def scenario(server):
        server.learn('a', 500)
        server.learn('b', 50)
        server.in_process('a/w1', **BUILD)
        server.slot('active', 't-a/w1')
        server.in_process('b/w2', plan_id='NO_PLAN', **BUILD)
        server.in_process('b/w2', plan_id=plan_id, ticket='second', **BUILD)

        [waiting] = [row for row in (await server.queue())['builds'] if row['state'] == 'queued']

        assert (waiting['plan_id'], waiting['waiting_reason']) == (plan_id, 'directory')
        assert waiting['expected_start_seconds'] == near(start)

    server.run(scenario, slots=1)
