#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The builds beside the build server in the reply to the ``queue`` request.

They are read from the per-directory locks, which the tests take through the real lock
code on a queue file of their own.
"""

from __future__ import annotations

import json
import os

import pytest
from _build_daemon_fixtures import NOTATION, Server, near

BUILD = {'notation': NOTATION, 'build_timeout_seconds': 600}


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


def edit_holder(server, name: str, change) -> None:
    """Apply ``change`` to the lock record of ``name``."""
    state = json.loads(server.queue_file.read_text(encoding='utf-8'))
    change(state['directory_locks'][server.tree(name)])
    server.queue_file.write_text(json.dumps(state), encoding='utf-8')


def test_an_in_process_build_is_listed_once_and_marked(server):
    async def scenario(server):
        server.register('x')
        server.learn('x', 100)
        assert server.in_process('x/w1', **BUILD)
        edit_holder(server, 'x/w1', lambda holder: holder.update(acquired_at=holder['acquired_at'] - 40))

        reply = await server.queue()

        [row] = reply['builds']
        expected = {
            'job_id': '',
            'state': 'running',
            'route': 'in_process',
            'pid': os.getpid(),
            'repository': server.tree('x'),
            'worktree': server.tree('x/w1'),
            'plan_id': 'inproc-w1',
            'command': 'verify',
            'no_parallel': False,
            'overdue': False,
        }
        assert {name: row[name] for name in expected} == expected
        assert (row['elapsed'], row['eta'], row['expected_end_seconds']) == (near(40), near(60), near(60))
        assert row['latest_end_seconds'] == near(560)
        assert (reply['in_process'], reply['in_flight']) == ('listed', 0)

    server.run(scenario)


def test_a_job_whose_child_holds_the_lock_is_listed_once_as_a_job(server):
    async def scenario(server):
        job = await server.submit('a/w1')
        assert server.in_process('a/w1', job_id=job, **BUILD)

        [row] = (await server.queue())['builds']

        assert (row['job_id'], row['route']) == (job, 'server')

    server.run(scenario)


@pytest.mark.parametrize(
    ('holder', 'state', 'start'),
    [('a/w1', 'queued', 100), ('a/w2', 'running', 0)],
    ids=['same-directory', 'control-another-directory'],
)
def test_a_job_waits_for_the_in_process_holder_of_its_directory(server, holder, state, start):
    async def scenario(server):
        server.register('a')
        server.learn('a', 100)
        assert server.in_process(holder, **BUILD)
        job = await server.submit('a/w1')

        row = next(row for row in (await server.queue())['builds'] if row['job_id'] == job)

        assert (row['state'], row['expected_start_seconds']) == (state, near(start))
        if state == 'queued':
            assert (row['waiting_on'], row['waiting_reason']) == (f'inproc-w1 (pid {os.getpid()})', 'directory')

    server.run(scenario)


@pytest.mark.parametrize('alone', [True, False], ids=['runs-alone', 'control-ordinary'])
def test_a_flagged_in_process_build_holds_back_the_jobs(server, alone):
    async def scenario(server):
        server.register('x')
        server.learn('x', 100)
        assert server.in_process('x/w1', alone=alone, **BUILD)
        job = await server.submit('a/w1')

        reply = await server.queue()
        rows = {row['route']: row for row in reply['builds']}

        assert rows['in_process']['no_parallel'] is alone
        assert (rows['server']['job_id'], rows['server']['expected_start_seconds']) == (job, near(100 if alone else 0))
        assert rows['server']['waiting_reason'] == ('no_parallel' if alone else '')
        assert (reply['no_parallel_state'], reply['no_parallel_build']) == (
            ('running', f'inproc-w1 (pid {os.getpid()})') if alone else ('none', '')
        )

    server.run(scenario)


def test_waiting_in_process_builds_are_listed_in_their_order(server):
    async def scenario(server):
        server.register('x')
        server.learn('x', 100)
        assert server.in_process('x/w1', **BUILD)
        assert not server.in_process('x/w1', ticket='second', **BUILD)
        assert not server.in_process('x/w1', ticket='third', **BUILD)

        rows = (await server.queue())['builds']

        assert [row['state'] for row in rows] == ['running', 'queued', 'queued']
        assert [row['expected_start_seconds'] for row in rows] == [near(at) for at in (0, 100, 200)]
        assert {row['waiting_reason'] for row in rows[1:]} == {'directory'}
        assert {row['route'] for row in rows} == {'in_process'}

    server.run(scenario)


@pytest.mark.parametrize(
    ('slot', 'state', 'elapsed', 'queued', 'reason', 'end'),
    [
        pytest.param('waiting', 'queued', 0, 40, 'slot', 'n/a', id='waits-for-a-slot'),
        pytest.param('active', 'running', 10, 'n/a', '', 90, id='got-its-slot-later'),
        pytest.param(None, 'running', 40, 'n/a', '', 60, id='control-needs-no-slot'),
    ],
)
def test_a_build_that_holds_its_directory_runs_from_its_slot_on(
    server, slot, state, elapsed, queued, reason, end
):
    """It took its directory 40 seconds ago; the entry of its slot carries its lock ticket."""

    async def scenario(server):
        server.register('x')
        server.learn('x', 100)
        assert server.in_process('x/w1', **BUILD)
        content = json.loads(server.queue_file.read_text(encoding='utf-8'))
        holder = content['directory_locks'][server.tree('x/w1')]
        holder['acquired_at'] -= 40
        if slot:
            since = holder['acquired_at'] + 30
            entry = {'id': 'p:1', 'plan_id': 'p', 'token': holder['ticket'], 'ts': since, 'active_since': since}
            content[slot] = [{'id': 'p:0', 'plan_id': 'p', 'token': 'of-another-build'}, entry]
        server.queue_file.write_text(json.dumps(content), encoding='utf-8')
        if slot == 'waiting':  # every slot is taken by a build that no lock record names
            server.slot('active', 'unlisted-1', 'unlisted-2', 'unlisted-3')
        behind = await server.submit('x/w1')

        rows = {row['job_id']: row for row in (await server.queue())['builds']}

        row = rows['']
        assert (row['state'], row['waiting_reason']) == (state, reason)
        assert (row['elapsed'], row['queued_seconds']) == (near(elapsed), near(queued))
        assert (row['expected_end_seconds'], row['eta']) == (near(end), near(end))
        assert row['latest_end_seconds'] == ('n/a' if reason else near(600 - elapsed))
        assert row['expected_start_seconds'] == ('n/a' if reason else near(-elapsed))
        assert (rows[behind]['waiting_reason'], rows[behind]['expected_start_seconds']) == ('directory', near(end))

    server.run(scenario)


@pytest.mark.parametrize('job_id', [['x'], {'x': 1}, 7, ''], ids=['list', 'object', 'number', 'control-none'])
def test_a_record_with_a_malformed_job_id_costs_no_request(server, job_id):
    async def scenario(server):
        assert server.in_process('x/w1', **BUILD)
        edit_holder(server, 'x/w1', lambda holder: holder.update(job_id=job_id))
        job = await server.submit('a/w1')

        rows = (await server.queue())['builds']

        assert len(rows) == 2
        assert (await server.status(job))['status'] == 'running'

    server.run(scenario)


def test_a_record_that_states_less_has_no_estimate(server):
    """An older install writes neither the build tool, nor the bound, nor the flag."""

    def as_older_install(holder):
        for name in ('notation', 'build_timeout_seconds', 'no_parallel'):
            del holder[name]

    async def scenario(server):
        server.register('x')
        server.learn('x', 100)
        assert server.in_process('x/w1', **BUILD)
        edit_holder(server, 'x/w1', as_older_install)

        [row] = (await server.queue())['builds']

        assert (row['eta'], row['estimate_seconds'], row['latest_end_seconds']) == ('n/a', 'n/a', 'n/a')
        assert (row['no_parallel'], row['command']) == ('unknown', 'verify')

    server.run(scenario)


@pytest.mark.parametrize(
    ('content', 'in_process'),
    [
        pytest.param('{ not json', 'unknown', id='no-json'),
        pytest.param('[]', 'unknown', id='no-object'),
        pytest.param('{}', 'listed', id='control-readable'),
        pytest.param(None, 'listed', id='control-no-file'),
    ],
)
def test_an_unreadable_lock_file_leaves_the_jobs_and_says_what_is_unknown(server, content, in_process):
    async def scenario(server):
        job = await server.submit('a/w1')
        if content is None:
            server.queue_file.unlink()
        else:
            server.queue_file.write_text(content, encoding='utf-8')

        reply = await server.queue()

        assert [row['job_id'] for row in reply['builds']] == [job]
        assert (reply['status'], reply['in_process']) == ('ok', in_process)

    server.run(scenario)


def test_text_of_another_checkout_cannot_break_out_of_its_field(server):
    async def scenario(server):
        assert server.in_process('a/w1', **BUILD)
        edit_holder(server, 'a/w1', lambda holder: holder.update(plan_id='p\nstatus: x', command='c\nstatus: x'))
        await server.submit('a/w1')

        rows = (await server.queue())['builds']

        assert len(rows) == 2
        assert not [value for row in rows for value in row.values() if '\n' in str(value)]

    server.run(scenario)
