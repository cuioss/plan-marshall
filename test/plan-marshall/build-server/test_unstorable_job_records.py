#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A job whose record the build server cannot store holds up no other build."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
import time
from argparse import Namespace
from pathlib import Path

import _build_queue_slot
import marshalld
import pytest
from _build_daemon_fixtures import Server
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

DISK_FULL = OSError(28, 'No space left on device')


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


def refuse(*_args, **_kwargs):
    raise DISK_FULL


def daemon_log_events(server) -> list[dict]:
    log = server.home / 'marshalld' / 'daemon.log'
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding='utf-8').splitlines()]


def break_store(server, monkeypatch, store: str) -> None:
    """Let one of the three stores a finished job is written to refuse the write."""
    daemon = server.daemon
    if store == 'result':
        monkeypatch.setattr(daemon._journal, 'record_result', refuse)
    elif store == 'fate':
        monkeypatch.setattr(daemon._interaction_audit, 'record_job_fate', refuse)
    elif store == 'duration':
        monkeypatch.setattr(daemon._history, 'record', refuse)


STORES = pytest.mark.parametrize('store', ['result', 'fate', 'duration', 'none'])


@STORES
def test_a_job_that_ran_alone_frees_the_machine_when_a_store_refuses(server, monkeypatch, store):
    """The control is ``none``: the same run with every store working."""

    async def scenario(server):
        lone = await server.submit('a/w1', '--no-parallel')
        later = await server.submit('b/w1')
        assert (await server.status(later))['status'] == 'queued'
        break_store(server, monkeypatch, store)

        await server.finish('a/w1')

        assert (await server.status(later))['status'] == 'running'
        assert (await server.status(lone))['status'] == 'success'
        assert server.in_process('x/w1')

    server.run(scenario)


@STORES
def test_a_flagged_job_behind_a_job_whose_store_refuses_starts(server, monkeypatch, store):
    async def scenario(server):
        ordinary = await server.submit('a/w1')
        lone = await server.submit('b/w1', '--no-parallel')
        break_store(server, monkeypatch, store)

        await server.finish('a/w1')

        assert (await server.status(lone))['status'] == 'running'
        assert (await server.status(ordinary))['status'] == 'success'

    server.run(scenario)


@pytest.mark.parametrize(('store', 'named'), [('result', True), ('none', False)], ids=['refused', 'control-stored'])
def test_a_waiting_client_is_told_that_the_result_was_not_stored(server, monkeypatch, store, named):
    async def scenario(server):
        job = await server.submit('a/w1')
        break_store(server, monkeypatch, store)
        await server.finish('a/w1')

        reply = await server.status(job)

        assert reply['status'] == 'success'
        assert ('store_fault' in reply) is named
        if named:
            assert 'No space left on device' in reply['store_fault']

    server.run(scenario)


@pytest.mark.parametrize(
    ('store', 'event'),
    [
        ('result', 'job_result_not_stored'),
        ('fate', 'job_fate_not_stored'),
        ('duration', 'job_duration_not_stored'),
    ],
)
def test_the_daemon_log_names_the_store_that_refused(server, monkeypatch, store, event):
    """The control is the log before the job ended, which holds no such line."""

    async def scenario(server):
        job = await server.submit('a/w1')
        break_store(server, monkeypatch, store)
        assert [line for line in daemon_log_events(server) if line['event'] == event] == []

        await server.finish('a/w1')

        lines = [line for line in daemon_log_events(server) if line['event'] == event]
        assert [(line['job_id'], 'No space left on device' in line['error']) for line in lines] == [(job, True)]

    server.run(scenario)


def test_a_result_is_stored_once_the_fault_is_over(server, monkeypatch):
    """Builds go on without a restart, and the record of the lost result is written late."""

    async def scenario(server):
        first = await server.submit('a/w1', '--no-parallel')
        second = await server.submit('b/w1')
        with monkeypatch.context() as fault:
            fault.setattr(server.daemon._journal, 'record_result', refuse)
            await server.finish('a/w1')
            assert server.daemon._journal.get(first)['status'] == 'running'

        await server.finish('b/w1')

        assert (await server.status(second))['status'] == 'success'
        assert 'store_fault' not in await server.status(second)
        assert (await server.status(first))['status'] == 'success'
        assert server.daemon._journal.get(first)['status'] == 'success'

    server.run(scenario)


@pytest.mark.parametrize('record', ['gone', 'there'], ids=['no-record', 'control-a-record'])
def test_a_result_for_a_job_without_a_record_is_kept_and_named(server, record):
    """A journal that holds no record of the job has stored nothing, so the result is kept for its client."""

    async def scenario(server):
        job = await server.submit('a/w1')
        if record == 'gone':
            (server.daemon._journal.directory / f'{job}.json').unlink()

        await server.finish('a/w1')

        reply = await server.status(job)
        assert reply['status'] == 'success'
        assert ('store_fault' in reply) is (record == 'gone')
        assert (job in server.daemon._kept_results) is (record == 'gone')
        lines = [line for line in daemon_log_events(server) if line['event'] == 'job_result_not_stored']
        named = [(line['job_id'], line['reason']) for line in lines]
        assert named == ([(job, 'no_record')] if record == 'gone' else [])

    server.run(scenario)


@pytest.mark.parametrize('record', ['gone', 'there'], ids=['no-record', 'control-a-record'])
def test_a_job_without_a_record_holds_back_no_result_that_is_stored_late(server, monkeypatch, record):
    """The result behind it is stored when the fault is over, although its own can never be."""

    async def scenario(server):
        first = await server.submit('a/w1')
        second = await server.submit('b/w1')
        await server.submit('c/w1')
        if record == 'gone':
            (server.daemon._journal.directory / f'{first}.json').unlink()
        await server.finish('a/w1')
        with monkeypatch.context() as fault:
            fault.setattr(server.daemon._journal, 'record_result', refuse)
            await server.finish('b/w1')
            assert server.daemon._journal.get(second)['status'] == 'running'

        await server.finish('c/w1')

        assert server.daemon._journal.get(second)['status'] == 'success'
        assert list(server.daemon._kept_results) == ([first] if record == 'gone' else [])

    server.run(scenario)


@pytest.mark.parametrize('refused', [True, False], ids=['one-refused', 'control-all-stored'])
def test_every_job_admitted_in_one_pass_starts_when_one_start_cannot_be_stored(server, monkeypatch, refused):
    async def scenario(server):
        assert server.in_process('x/w1', alone=True)
        jobs = [await server.submit(name) for name in ('a/w1', 'b/w1', 'c/w1')]
        assert {(await server.status(job))['status'] for job in jobs} == {'queued'}
        stored = server.daemon._journal.record_status

        def record_status(job_id, status):
            if refused and job_id == jobs[1]:
                raise DISK_FULL
            return stored(job_id, status)

        monkeypatch.setattr(server.daemon._journal, 'record_status', record_status)
        server.in_process_done('x/w1')

        assert [(await server.status(job))['status'] for job in jobs] == ['running'] * 3
        await asyncio.sleep(0.01)
        assert sorted(server.job_env) == sorted(jobs)
        named = [line['job_id'] for line in daemon_log_events(server) if line['event'] == 'job_start_not_stored']
        assert named == ([jobs[1]] if refused else [])

        await server.finish('b/w1')
        assert (await server.status(jobs[1]))['status'] == 'success'

    server.run(scenario)


@pytest.mark.parametrize('refused', [True, False], ids=['one-refused', 'control-all-stored'])
def test_later_builds_on_both_routes_start_after_a_start_that_could_not_be_stored(server, monkeypatch, refused):
    """After the refused status a later job of the server and a later in-process build both start."""

    async def scenario(server):
        assert server.in_process('x/w1', alone=True)
        jobs = [await server.submit(name) for name in ('a/w1', 'b/w1', 'c/w1')]
        stored = server.daemon._journal.record_status

        def record_status(job_id, status):
            if refused and job_id == jobs[1]:
                raise DISK_FULL
            return stored(job_id, status)

        monkeypatch.setattr(server.daemon._journal, 'record_status', record_status)
        server.in_process_done('x/w1')
        assert [(await server.status(job))['status'] for job in jobs] == ['running'] * 3

        later = await server.submit('d/w1')

        assert (await server.status(later))['status'] == 'running'
        assert server.in_process('y/w1')
        await server.finish('b/w1')
        assert (await server.status(jobs[1]))['status'] == 'success'

    server.run(scenario, slots=5)


def test_a_daemon_start_after_a_lost_result_ends_the_job_and_builds_go_on(server, monkeypatch):
    """Unchanged behaviour: the record of the lost result still says ``running``."""
    lost = []

    async def first_daemon(server):
        lost.append(await server.submit('a/w1', '--no-parallel'))
        monkeypatch.setattr(server.daemon._journal, 'record_result', refuse)
        await server.finish('a/w1')

    async def second_daemon(server):
        assert server.daemon._journal.replay_on_restart() == lost
        assert (await server.status(lost[0]))['status'] == 'killed'
        assert (await server.status(await server.submit('b/w1')))['status'] == 'running'

    server.run(first_daemon)
    server.run(second_daemon)


@pytest.mark.parametrize(
    ('child_of_job', 'admission'), [(True, 'admitted'), (False, 'blocked')], ids=['child', 'control-in-process']
)
def test_the_child_of_a_job_passes_over_an_earlier_build_that_only_waits(server, child_of_job, admission):
    """The earlier flagged build waits for the job itself, so the child must not wait for it."""

    async def scenario(server):
        job = await server.submit('a/w1')
        assert not server.in_process('x/w1', alone=True)
        content = json.loads(server.queue_file.read_text(encoding='utf-8'))
        content['directory_waiters'][0]['ts'] = time.time() - 3600
        server.queue_file.write_text(json.dumps(content), encoding='utf-8')

        reply = _build_queue_slot._load_build_queue().run_directory_acquire(
            Namespace(
                directory=server.tree('a/w1' if child_of_job else 'b/w1'),
                plan_id='p',
                command='verify',
                pid=os.getpid(),
                ticket='c',
                job_id=job if child_of_job else '',
            )
        )

        assert reply['admission'] == admission

    server.run(scenario)


@pytest.mark.parametrize('daemon_starts', [True, False], ids=['start', 'control-no-start'])
def test_a_daemon_start_drops_the_job_records_of_the_previous_daemon(monkeypatch, daemon_starts):
    """The process id of the previous daemon may meanwhile belong to another live process."""
    # A Unix socket path is limited to about 104 bytes, which tmp_path can exceed.
    home = Path(tempfile.mkdtemp(prefix='mld-'))
    bench = Server(home, monkeypatch)
    left = [{'job_id': 'old', 'state': 'running', 'directory': '/x', 'pid': os.getppid(), 'ts': time.time()}]
    bench.queue_file.write_text(json.dumps({'server_jobs': left}), encoding='utf-8')

    def jobs_in_file():
        return json.loads(bench.queue_file.read_text(encoding='utf-8'))['server_jobs']

    remaining = []

    async def scenario():
        daemon = marshalld.Daemon(scheduler=Scheduler(), journal=Journal(), log_dir=home / 'logs', poll_interval=0.01)
        if not daemon_starts:
            remaining.extend(jobs_in_file())
            return
        serving = asyncio.create_task(daemon.serve())
        try:
            # Read while the daemon serves: a daemon that stops empties the file as well.
            for _ in range(200):
                if marshalld.pidfile_path().exists() and not jobs_in_file():
                    break
                await asyncio.sleep(0.01)
            remaining.extend(jobs_in_file())
        finally:
            serving.cancel()
            await asyncio.gather(serving, return_exceptions=True)

    try:
        asyncio.run(asyncio.wait_for(scenario(), timeout=20))
    finally:
        shutil.rmtree(home, ignore_errors=True)

    assert [job['job_id'] for job in remaining] == ([] if daemon_starts else ['old'])
