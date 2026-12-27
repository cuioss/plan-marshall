#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The build server removes the record of an ended job after seven days, off the request path."""

from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
import threading
import time
from pathlib import Path

import _marshalld_history
import marshalld
import pytest
from _build_daemon_fixtures import NOTATION, Server
from _marshalld_audit import InteractionAudit
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

DAY = 24 * 3600


@pytest.fixture
def bench(monkeypatch):
    # A Unix socket path is limited to about 104 bytes, which tmp_path can exceed.
    home = Path(tempfile.mkdtemp(prefix='mld-'))
    yield Server(home, monkeypatch)
    shutil.rmtree(home, ignore_errors=True)


def write_record(journal: Journal, job_id: str, *, age_days: float, status: str = 'success', tree: str = '/x') -> Path:
    """Write the record of a job that reached ``status`` ``age_days`` ago."""
    journal.ensure_dir()
    at = time.time() - age_days * DAY
    spec = {'command': ['python3', f'{tree}/.plan/execute-script.py', NOTATION, 'run', '--command-args', 'verify']}
    entry = {
        'job_id': job_id,
        'spec': {**spec, 'project_path': tree},
        'status': status,
        'result': {'status': status, 'duration_seconds': 42} if status == 'success' else None,
        'created_epoch': at,
        'updated_epoch': at,
    }
    path = journal.directory / f'{job_id}.json'
    path.write_text(json.dumps(entry), encoding='utf-8')
    return path


async def serve(bench, scenario) -> None:
    """Run ``scenario(daemon)`` against a daemon that serves on its socket."""
    bench.daemon = marshalld.Daemon(
        scheduler=Scheduler(), journal=Journal(), log_dir=bench.home / 'logs', poll_interval=0.01
    )
    serving = asyncio.create_task(bench.daemon.serve())
    try:
        while not marshalld.pidfile_path().exists():
            await asyncio.sleep(0.01)
        await scenario(bench.daemon)
    finally:
        serving.cancel()
        await asyncio.gather(serving, return_exceptions=True)
        # This process is the daemon, so its pidfile would defend the socket at the next start.
        marshalld.socket_path().unlink(missing_ok=True)
        marshalld.pidfile_path().unlink(missing_ok=True)


def run(bench, scenario) -> None:
    asyncio.run(asyncio.wait_for(serve(bench, scenario), timeout=60))


async def until(condition, tries: int = 500) -> bool:
    for _ in range(tries):
        if condition():
            return True
        await asyncio.sleep(0.01)
    return False


# -- the pass itself -------------------------------------------------------------


@pytest.mark.parametrize(('age_days', 'kept'), [(6, True), (8, False)], ids=['six-days', 'control-eight-days'])
def test_the_record_of_an_ended_job_is_removed_after_seven_days(bench, age_days, kept):
    journal = Journal()
    path = write_record(journal, 'job', age_days=age_days)

    removed = journal.gc()

    assert (path.exists(), removed) == (kept, [] if kept else ['job'])


@pytest.mark.parametrize('status', ['queued', 'running'])
def test_a_job_that_has_not_ended_keeps_its_record_at_any_age(bench, status):
    journal = Journal()
    path = write_record(journal, 'job', age_days=400, status=status)

    assert (journal.gc(), path.exists()) == ([], True)


def test_a_job_that_ends_while_the_pass_runs_keeps_its_record(bench):
    """Its record is old and says ``running`` until the result is stored."""
    journal = Journal()
    path = write_record(journal, 'job', age_days=400, status='running')
    journal.record_result('job', {'status': 'success'})

    assert (journal.gc(), path.exists()) == ([], True)


def test_a_record_that_cannot_be_read_is_left_alone_and_the_pass_goes_on(bench):
    journal = Journal()
    old = [write_record(journal, name, age_days=8) for name in ('a', 'z')]
    torn = journal.directory / 'm.json'
    torn.write_text('{"job_id": "m", "status": "succ', encoding='utf-8')
    not_a_record = journal.directory / 'n.json'
    not_a_record.write_text('[1, 2]', encoding='utf-8')

    removed = journal.gc()

    assert sorted(removed) == ['a', 'z']
    assert [path.exists() for path in (*old, torn, not_a_record)] == [False, False, True, True]


def test_the_pass_removes_nothing_outside_the_job_records(bench):
    journal = Journal()
    write_record(journal, 'job', age_days=8)
    kept = [journal.directory / 'job.log', journal.directory.parent / 'daemon.log', bench.home / 'job.json']
    for path in kept:
        path.write_text('{"job_id": "job", "status": "success", "updated_epoch": 0}', encoding='utf-8')

    journal.gc()

    assert [path.exists() for path in kept] == [True, True, True]


def test_a_wait_for_a_removed_job_answers_not_found(bench):
    async def scenario(server):
        write_record(server.daemon._journal, 'job', age_days=8)
        assert (await server.status('job'))['status'] == 'success'

        server.daemon._journal.gc()

        assert (await server.status('job'))['status'] == 'not_found'

    bench.run(scenario)


# -- when the daemon runs it -----------------------------------------------------


@pytest.mark.parametrize('filled', [True, False], ids=['history-filled', 'control-fill-failed'])
def test_a_daemon_start_removes_old_records_only_after_the_history_is_filled(bench, monkeypatch, filled):
    bench.register('a')
    path = write_record(Journal(), 'job', age_days=8, tree=bench.tree('a/w1'))
    if not filled:
        monkeypatch.setattr(marshalld, 'samples_from_records', lambda *_args: 1 / 0)

    async def scenario(daemon):
        gone = await until(lambda: not path.exists(), tries=500 if filled else 30)
        estimate = daemon._history.estimate(NOTATION, bench.tree('a'), 'verify')

        assert (gone, daemon._history.records_merged) == (filled, filled)
        assert (estimate.seconds if estimate else None) == (42 if filled else None)

    run(bench, scenario)


def test_a_history_that_is_not_filled_yet_keeps_every_record(bench, monkeypatch):
    """The fill reads the records in a thread; until it is merged the pass removes nothing."""
    path = write_record(Journal(), 'job', age_days=8)
    reading = threading.Event()
    release = threading.Event()
    found = marshalld.samples_from_records

    def slow_fill(*args):
        reading.set()
        release.wait(20)
        return found(*args)

    monkeypatch.setattr(marshalld, 'samples_from_records', slow_fill)

    async def scenario(daemon):
        assert await until(reading.is_set)
        await asyncio.sleep(0.2)
        still_there = path.exists()
        release.set()

        assert (still_there, await until(lambda: not path.exists())) == (True, True)

    try:
        run(bench, scenario)
    finally:
        release.set()


@pytest.mark.parametrize('store', [Journal, InteractionAudit], ids=['job-records', 'request-audit'])
def test_a_retention_pass_does_not_run_before_the_socket_is_bound(bench, monkeypatch, store):
    bound_at_the_pass = []
    monkeypatch.setattr(
        store,
        'gc',
        lambda _self, now=None: bound_at_the_pass.append(
            marshalld.socket_path().exists() and marshalld.pidfile_path().exists()
        ),
    )
    (bench.home / 'marshalld' / 'interaction-audit.log').write_text('', encoding='utf-8')

    async def scenario(_daemon):
        await until(lambda: bound_at_the_pass)

    run(bench, scenario)

    assert bound_at_the_pass == [True]


def test_requests_are_answered_while_the_first_pass_removes_twenty_thousand_records(bench, monkeypatch):
    journal = Journal()
    journal.ensure_dir()
    at = time.time() - 8 * DAY
    for number in range(20_001):
        record = {'job_id': f'j{number}', 'status': 'failure', 'updated_epoch': at}
        (journal.directory / f'j{number}.json').write_text(json.dumps(record), encoding='utf-8')
    started = threading.Event()
    release = threading.Event()
    threads = []
    removing = Journal.gc

    def held_pass(self, now=None):
        threads.append(threading.current_thread())
        started.set()
        release.wait(20)
        return removing(self, now)

    monkeypatch.setattr(Journal, 'gc', held_pass)

    async def scenario(daemon):
        assert await until(started.is_set)
        answered = await daemon.handle_request({'op': 'ping'})
        left_meanwhile = sum(1 for _ in journal.directory.glob('*.json'))
        release.set()

        assert (answered['status'], left_meanwhile) == ('ok', 20_001)
        assert await until(lambda: not any(journal.directory.glob('*.json')), tries=3000)
        assert threads[0] is not threading.main_thread()

    try:
        run(bench, scenario)
    finally:
        release.set()


@pytest.mark.parametrize('interval', [0.05, DAY], ids=['next-pass-due', 'control-not-due'])
def test_a_daemon_that_keeps_running_removes_old_records_again(bench, monkeypatch, interval):
    monkeypatch.setattr(marshalld, '_RECORD_RETENTION_INTERVAL_SECONDS', interval, raising=False)
    passes = []
    removing = Journal.gc

    def counted(self, now=None):
        passes.append(1)
        return removing(self, now)

    monkeypatch.setattr(Journal, 'gc', counted)

    async def scenario(daemon):
        assert await until(lambda: passes)
        path = write_record(daemon._journal, 'late', age_days=8)

        assert await until(lambda: not path.exists(), tries=100) is (interval < DAY)

    run(bench, scenario)


def test_the_history_fill_does_not_count_a_removed_record_twice(bench):
    """The estimates rest on the history file, so they are the same after the records are gone."""
    bench.register('a')
    path = write_record(Journal(), 'job', age_days=8, tree=bench.tree('a/w1'))
    seen = []

    async def scenario(daemon):
        await until(lambda: not path.exists())
        seen.append(daemon._history.estimate(NOTATION, bench.tree('a'), 'verify'))

    run(bench, scenario)
    run(bench, scenario)

    assert [(estimate.seconds, estimate.samples) for estimate in seen] == [(42, 1), (42, 1)]
    assert _marshalld_history.BuildHistory().records_merged
