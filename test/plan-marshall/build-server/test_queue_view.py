#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The ``queue`` request: every job of the build server in expected start order.

Each expected time is compared with what the scheduler of the same daemon does, or
with a control that differs in the one thing the test is about.
"""

from __future__ import annotations

import asyncio

import pytest
from _build_daemon_fixtures import Server, near


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


async def rows_by_id(server) -> dict:
    return {row['job_id']: row for row in (await server.queue())['builds']}


def test_all_builds_are_listed_in_the_order_in_which_they_really_start(server):
    """Two run and three wait, of two projects; the caller submitted none of them."""

    async def scenario(server):
        server.learn('a', 100)
        server.learn('b', 250)
        jobs = {await server.submit(name): name for name in ('a/w1', 'b/w1', 'a/w2', 'a/w3', 'b/w2')}

        listed = (await server.queue())['builds']

        assert [jobs[row['job_id']] for row in listed] == ['a/w1', 'b/w1', 'a/w2', 'b/w2', 'a/w3']
        assert [row['state'] for row in listed] == ['running', 'running', 'queued', 'queued', 'queued']
        assert [row['expected_start_seconds'] for row in listed] == [near(at) for at in (0, 0, 100, 200, 250)]
        assert [row['expected_end_seconds'] for row in listed] == [near(at) for at in (100, 250, 200, 450, 350)]

        for row in sorted(listed, key=lambda row: row['expected_end_seconds']):
            await server.finish(jobs[row['job_id']])
        assert server.job_env == [row['job_id'] for row in listed]

    server.run(scenario, slots=2)


@pytest.mark.parametrize(
    'builds',
    [
        pytest.param([('a/w1', 'verify'), ('a/w1', 'compile'), ('a/w2', 'verify'), ('b/w1', 'verify')], id='directory'),
        pytest.param(
            [('a/w1', 'verify'), ('b/w1', 'verify'), ('c/w1', 'verify', '--no-parallel'), ('a/w2', 'compile')],
            id='runs-alone',
        ),
        pytest.param([('a/w1', 'verify'), ('a/w2', 'compile'), ('a/w3', 'verify'), ('b/w1', 'verify')], id='turns'),
    ],
)
def test_the_scheduler_admits_the_queue_as_listed(server, builds):
    async def scenario(server):
        for repository, seconds in (('a', 100), ('b', 270), ('c', 500)):
            server.learn(repository, seconds)
        server.learn('a', 30, 'compile')
        jobs = {await server.submit(name, *extra, args=args): name for name, args, *extra in builds}

        listed = (await server.queue())['builds']
        for row in sorted(listed, key=lambda row: row['expected_end_seconds']):
            await server.finish(jobs[row['job_id']])

        assert len(listed) == len(builds)
        assert server.job_env == [row['job_id'] for row in listed]

    server.run(scenario, slots=2)


def test_a_row_names_the_build(server):
    async def scenario(server):
        server.learn('a', 100)
        job = await server.submit('a/w1')
        server.age(job, 40)

        row = (await server.queue())['builds'][0]

        expected = {
            'job_id': job,
            'state': 'running',
            'route': 'server',
            'repository': server.tree('a'),
            'worktree': server.tree('a/w1'),
            'plan_id': 'plan-w1',
            'command': 'verify',
            'no_parallel': False,
            'waiting_on': '',
            'waiting_reason': '',
            'samples': 1,
            'overdue': False,
        }
        assert {name: row[name] for name in expected} == expected
        assert (row['elapsed'], row['queued_seconds'], row['estimate_seconds']) == (near(40), 0, 100)
        assert (row['eta'], row['expected_end_seconds']) == (near(60), near(60))
        assert row['expected_start_seconds'] == near(-40)

    server.run(scenario)


def test_an_empty_queue_is_an_empty_list(server):
    async def scenario(server):
        reply = await server.queue()

        assert (reply['status'], reply['builds'], reply['in_process']) == ('ok', [], 'listed')
        assert (reply['in_flight'], reply['queued'], reply['max_slots']) == (0, 0, 3)
        assert (reply['no_parallel_state'], reply['no_parallel_build']) == ('none', '')

    server.run(scenario)


@pytest.mark.parametrize(
    ('second', 'state', 'start', 'reason'),
    [('a/w1', 'queued', 100, 'directory'), ('a/w2', 'running', 0, '')],
    ids=['one-directory', 'control-two-directories'],
)
def test_two_jobs_of_one_directory_follow_each_other_although_slots_are_free(server, second, state, start, reason):
    async def scenario(server):
        server.learn('a', 100)
        first = await server.submit('a/w1')
        other = await server.submit(second, '--canonical', 'verify')

        row = (await rows_by_id(server))[other]

        assert (row['state'], row['expected_start_seconds'], row['waiting_reason']) == (state, near(start), reason)
        assert row['waiting_on'] == (first if reason else '')

    server.run(scenario)


@pytest.mark.parametrize(
    ('history', 'start', 'end'), [(True, 100, 150), (False, 'n/a', 'n/a')], ids=['control-history', 'no-history']
)
def test_a_start_after_a_job_without_history_is_not_stated(server, history, start, end):
    """The latest end is stated either way: it comes from the bounds and not from a guess."""

    async def scenario(server):
        server.learn('b', 50)
        if history:
            server.learn('a', 100)
        first, second = await server.submit('a/w1'), await server.submit('b/w1')

        rows = await rows_by_id(server)

        assert rows[first]['eta'] == rows[first]['expected_end_seconds'] == near(start)
        assert (rows[first]['overdue'], rows[first]['samples']) == (False, int(history))
        assert (rows[second]['expected_start_seconds'], rows[second]['expected_end_seconds']) == (
            near(start),
            near(end),
        )
        assert (rows[first]['latest_end_seconds'], rows[second]['latest_end_seconds']) == (near(1800), near(3600))

    server.run(scenario, slots=1)


def test_a_queued_job_without_history_has_a_start_and_no_end(server):
    async def scenario(server):
        server.learn('a', 100)
        await server.submit('a/w1')
        second = await server.submit('b/w1')

        row = (await rows_by_id(server))[second]

        assert (row['expected_start_seconds'], row['expected_end_seconds']) == (near(100), 'n/a')
        assert (row['estimate_seconds'], row['eta'], row['overdue']) == ('n/a', 'n/a', False)

    server.run(scenario, slots=1)


def test_a_start_that_does_not_depend_on_the_job_without_history_is_stated(server):
    async def scenario(server):
        server.learn('a', 100)
        await server.submit('b/w1')
        await server.submit('a/w1')
        behind = await server.submit('a/w1', '--canonical', 'verify')

        assert (await rows_by_id(server))[behind]['expected_start_seconds'] == near(100)

    server.run(scenario, slots=3)


@pytest.mark.parametrize('history', [True, False], ids=['control-history', 'no-history'])
def test_a_start_that_an_end_in_between_would_move_is_not_stated(server, history):
    """``a/w1`` ends at 90, or at an unknown time.

    The second job of ``b/w1`` would start at 100 if ``a/w1`` ended at once and also if it
    never did, but at 130 if it ends at 90: the turn then goes to other projects first.
    """

    async def scenario(server):
        for repository, seconds in (('b', 100), ('c', 40), ('e', 200)):
            server.learn(repository, seconds)
        if history:
            server.learn('a', 90)
        await server.submit('b/w1')
        await server.submit('a/w1')
        behind = await server.submit('b/w1', '--canonical', 'verify')
        others = [await server.submit('c/w1'), await server.submit('e/w1')]

        listed = (await server.queue())['builds']

        assert [row['job_id'] for row in listed[2:]] == [*others, behind]
        starts = [row['expected_start_seconds'] for row in listed[2:]]
        assert starts == ([near(90), near(100), near(130)] if history else ['n/a'] * 3)

    server.run(scenario, slots=2)


def test_the_order_is_listed_although_no_start_is_known(server):
    async def scenario(server):
        jobs = {await server.submit(name): name for name in ('a/w1', 'a/w2', 'a/w3', 'b/w1')}

        listed = [row['job_id'] for row in (await server.queue())['builds']]

        for job in listed:
            await server.finish(jobs[job])
        assert server.job_env == listed

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    ('age', 'eta', 'overdue'), [(50, 50, False), (150, 'n/a', True)], ids=['control-in-time', 'past-its-estimate']
)
def test_a_job_past_its_estimate_is_overdue_and_states_no_remaining_time(server, age, eta, overdue):
    async def scenario(server):
        server.learn('a', 100)
        server.learn('b', 10)
        first, second = await server.submit('a/w1'), await server.submit('b/w1')
        server.age(first, age)

        rows = await rows_by_id(server)

        assert (rows[first]['eta'], rows[first]['overdue']) == (near(eta), overdue)
        assert rows[first]['expected_end_seconds'] == near(eta)
        assert rows[second]['expected_start_seconds'] == near(eta)
        assert rows[first]['latest_end_seconds'] == near(1800 - age)

    server.run(scenario, slots=1)


@pytest.mark.parametrize(('cap', 'start'), [(1, 300), (3, 100)], ids=['lowered', 'control-unchanged'])
def test_a_cap_below_the_running_count_waits_for_enough_builds_to_end(server, cap, start):
    async def scenario(server):
        for repository, seconds in (('a', 100), ('b', 200), ('c', 300)):
            server.learn(repository, seconds)
            await server.submit(f'{repository}/w1')
        server.configure_slots(cap)
        queued = await server.submit('d/w1')

        row = (await rows_by_id(server))[queued]

        assert (row['expected_start_seconds'], row['waiting_reason']) == (near(start), 'slot')

    server.run(scenario, slots=3)


@pytest.mark.parametrize(
    ('timeout', 'latest'), [(None, 1800), (3000, 3030)], ids=['control-default-bound', 'explicit-bound']
)
def test_the_latest_end_follows_the_bound_of_the_job(server, timeout, latest):
    async def scenario(server):
        job = await server.submit('a/w1', timeout=timeout)

        assert (await rows_by_id(server))[job]['latest_end_seconds'] == near(latest)

    server.run(scenario)


@pytest.mark.parametrize('flag', [['--no-parallel'], []], ids=['alone', 'control-ordinary'])
def test_the_builds_around_a_flagged_one_start_one_after_the_other(server, flag):
    async def scenario(server):
        for repository, seconds in (('a', 100), ('b', 50), ('c', 10)):
            server.learn(repository, seconds)
        first = await server.submit('a/w1')
        lone = await server.submit('b/w1', *flag)
        later = await server.submit('c/w1')

        reply = await server.queue()
        rows = {row['job_id']: row for row in reply['builds']}

        starts = [rows[job]['expected_start_seconds'] for job in (first, lone, later)]
        assert starts == [near(at) for at in ((0, 100, 150) if flag else (0, 0, 0))]
        assert [rows[job]['no_parallel'] for job in (first, lone, later)] == [False, bool(flag), False]
        if flag:
            assert (rows[lone]['waiting_on'], rows[lone]['waiting_reason']) == (first, 'run_alone')
            assert (rows[later]['waiting_on'], rows[later]['waiting_reason']) == (lone, 'no_parallel')
        assert reply['no_parallel_state'] == ('next' if flag else 'none')
        assert reply['no_parallel_build'] == (lone if flag else '')

    server.run(scenario)


def test_the_reply_says_where_the_flagged_build_stands(server):
    async def scenario(server):
        await server.submit('a/w1')
        await server.submit('b/w1')
        lone = await server.submit('c/w1', '--no-parallel')
        states = [await server.queue()]
        for finished in ('a/w1', 'b/w1'):
            await server.finish(finished)
            states.append(await server.queue())

        assert [reply['no_parallel_state'] for reply in states] == ['waiting', 'next', 'running']
        assert {reply['no_parallel_build'] for reply in states} == {lone}

    server.run(scenario, slots=1)


def test_the_request_admits_nothing_and_reads_no_job_record(server):
    """The job may start at once; the control is the ``wait``, which does start it."""

    async def scenario(server):
        assert server.in_process('a/w1')
        job = await server.submit('a/w1')
        server.in_process_done('a/w1')
        journal, server.daemon._journal = server.daemon._journal, None

        row = (await rows_by_id(server))[job]

        server.daemon._journal = journal
        assert (row['state'], row['expected_start_seconds']) == ('queued', near(0))
        assert server.daemon._scheduler.running_count == 0
        assert (await server.status(job))['status'] == 'running'

    server.run(scenario)


def test_the_commands_are_in_the_reply_and_in_no_log(server):
    async def scenario(server):
        await server.submit('a/w1', args='verify secret-target')

        assert (await server.queue())['builds'][0]['command'] == 'verify secret-target'
        logs = [path.read_text(encoding='utf-8') for path in (server.home / 'marshalld').glob('*.log')]
        assert '"op": "queue"' in ''.join(logs)
        assert 'secret-target' not in ''.join(logs)

    server.run(scenario)


@pytest.mark.parametrize('fault', ['estimate', 'projection', None], ids=['estimate', 'projection', 'control-no-fault'])
def test_a_fault_in_the_estimates_costs_the_times_and_not_the_request(server, monkeypatch, fault):
    def broken(*_args, **_kwargs):
        raise RuntimeError('no estimate today')

    async def scenario(server):
        server.learn('a', 100)
        if fault == 'estimate':
            monkeypatch.setattr(server.daemon._history, 'estimate', broken)
        elif fault == 'projection':
            monkeypatch.setattr('_marshalld_queue_view.project', broken)
        first, second = await server.submit('a/w1'), await server.submit('b/w1')
        await asyncio.sleep(0)

        rows = await rows_by_id(server)

        assert (rows[first]['state'], rows[second]['state']) == ('running', 'queued')
        assert rows[second]['expected_start_seconds'] == ('n/a' if fault else near(100))
        assert (await server.status(second))['status'] == 'queued'

    server.run(scenario, slots=1)
