#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Four things the view of the queue promises, each against what really happens.

The order is compared with the starts of the same daemon, a clock time with its seconds,
the operator's status with the daemon's own reply, and a request with the same request
of a daemon whose view works.
"""

from __future__ import annotations

import os
import time
from datetime import datetime

import marshalld
import pytest
from _build_daemon_fixtures import Server, near

from conftest import load_script_module, parse_ns

control = load_script_module('plan-marshall', 'manage-build-server', 'manage_build_server.py', register=False)

_STATUS_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'status', register=False)


@pytest.fixture
def server(tmp_path, monkeypatch) -> Server:
    return Server(tmp_path, monkeypatch)


@pytest.fixture
def zone(request):
    """Let the process keep its clock in the zone the test names, and put it back."""
    before = os.environ.get('TZ')
    os.environ['TZ'] = request.param
    time.tzset()
    try:
        yield request.param
    finally:
        if before is None:
            del os.environ['TZ']
        else:
            os.environ['TZ'] = before
        time.tzset()


@pytest.mark.parametrize(
    ('a_round_has_passed', 'waiting'),
    [(True, ['b/w1', 'c/w1', 'a/w3']), (False, ['a/w2', 'b/w1', 'c/w1'])],
    ids=['a-later-projects-turn', 'control-the-first-projects-turn'],
)
def test_the_list_is_the_order_of_the_starts_whichever_project_has_the_turn(server, a_round_has_passed, waiting):
    """After one round the turn is at the second project, although the first has a job waiting."""

    async def scenario(server):
        jobs = {await server.submit(name): name for name in ('a/w1', 'b/w1', 'c/w1', 'a/w2')}
        if a_round_has_passed:
            await server.finish('a/w1')
            jobs[await server.submit('a/w3')] = 'a/w3'

        listed = [row['job_id'] for row in (await server.queue())['builds']]

        assert [jobs[job] for job in listed[1:]] == waiting
        for job in listed:
            await server.finish(jobs[job])
        assert server.job_env[-len(listed) :] == listed

    server.run(scenario, slots=1)


@pytest.mark.parametrize('zone', ['NPT-5:45', 'UTC0'], ids=['a-zone-off-utc', 'control-utc'], indirect=True)
def test_each_clock_time_is_the_local_time_its_seconds_lead_to(server, zone):
    """A reader of the clock time and a reader of the seconds expect the same moment."""

    async def scenario(server):
        server.learn('a', 100)
        server.learn('b', 50)
        await server.submit('a/w1')
        second = await server.submit('b/w1')

        asked = time.time()
        row = next(row for row in (await server.queue())['builds'] if row['job_id'] == second)

        assert [row[f'{name}_seconds'] for name in ('expected_start', 'expected_end')] == [near(100), near(150)]
        for name in ('expected_start', 'expected_end', 'latest_end'):
            stated = datetime.strptime(row[f'{name}_at'], '%Y-%m-%d %H:%M:%S')
            local = datetime(*time.localtime(asked + row[f'{name}_seconds'])[:6])
            assert abs((stated - local).total_seconds()) <= 2, name

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    ('content', 'in_process'),
    [('{ not json', 'unknown'), ('{}', 'listed')],
    ids=['a-queue-file-that-cannot-be-read', 'control-a-readable-queue-file'],
)
def test_status_says_when_the_builds_outside_the_server_are_not_known(server, monkeypatch, content, in_process):
    """The jobs of the server are listed either way; an unread file is not an empty one."""
    monkeypatch.setattr(control, '_ask', lambda op, **_kwargs: server.answer({'op': op}))

    async def scenario(server):
        job = await server.submit('a/w1')
        server.queue_file.write_text(content, encoding='utf-8')

        status = control.run_status(_STATUS_ARGS)

        assert (status['running'], status['queue_view'], status['in_process']) == (True, 'listed', in_process)
        assert [row['job_id'] for row in status['builds']] == [job]

    server.run(scenario)


@pytest.mark.parametrize('fails', [True, False], ids=['a-view-that-fails', 'control-a-view-that-works'])
def test_a_view_that_fails_fails_neither_the_submit_nor_the_wait(server, monkeypatch, fails):
    """The job is submitted, reported and ended as with a view that works; only its times are missing."""

    def broken(*_args, **_kwargs):
        raise RuntimeError('no view today')

    async def scenario(server):
        server.learn('a', 100)
        if fails:
            monkeypatch.setattr(marshalld, 'queue_rows', broken)

        submitted = await server.submit_reply('a/w1', '--no-parallel')
        waited = await server.status(submitted['job_id'])
        await server.finish('a/w1')
        ended = await server.status(submitted['job_id'])

        assert (submitted['status'], waited['status'], ended['status']) == ('queued', 'running', 'success')
        for reply in (submitted, waited):
            assert reply['expected_end_seconds'] == ('n/a' if fails else near(100))
            assert reply['no_parallel'] is True

    server.run(scenario)
