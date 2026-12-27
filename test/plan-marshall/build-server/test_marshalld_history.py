#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for _marshalld_history: its bounds, its file, and its one-time fill."""

from __future__ import annotations

import asyncio
import contextlib
import json
import shutil
import tempfile
import threading
import time
from pathlib import Path

import _marshalld_history as history_mod
import marshalld
import pytest
from _build_server_protocol import describe_command, read_frame, write_frame
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

NOTATION = 'plan-marshall:build-pyproject:pyproject_build'
BUILD = (NOTATION, '/repo-a', 'verify')


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path / 'home'))
    return Path(tmp_path / 'home')


def _command(tree: str, args: str = 'verify') -> list[str]:
    return ['python3', f'{tree}/.plan/execute-script.py', NOTATION, 'run', '--command-args', args]


def _record(
    journal: Journal, job_id: str, tree: str, seconds, *, status: str = 'success', args: str = 'verify'
) -> None:
    """Write one finished job's record, as the daemon does."""
    journal.record_spec(job_id, {'command': _command(tree, args), 'project_path': tree, 'plan_id': 'p'})
    journal.record_result(job_id, {'status': status, 'duration_seconds': seconds})


def _root_of(project_path: str) -> str:
    return '/repo-a' if project_path.startswith('/repo-a') else ''


# -- samples, bounds and the file --------------------------------------------


def test_an_even_number_of_samples_gives_the_middle_of_the_two_middle_ones(home):
    history = history_mod.BuildHistory()
    for seconds in (10, 20, 40, 1000):
        history.record(*BUILD, seconds)

    assert history.estimate(*BUILD) == history_mod.Estimate(seconds=30, samples=4)


def test_an_unknown_build_has_no_estimate(home):
    assert history_mod.BuildHistory().estimate(*BUILD) is None


def test_only_the_most_recent_samples_are_kept(home):
    history = history_mod.BuildHistory(max_samples=3)
    for seconds in (900, 900, 900, 900, 1, 2, 3):
        history.record(*BUILD, seconds)

    assert history.estimate(*BUILD) == history_mod.Estimate(seconds=2, samples=3)


def test_the_build_not_run_for_longest_is_dropped_first(home):
    history = history_mod.BuildHistory(max_keys=2)
    for args in ('one', 'two', 'one', 'three'):
        history.record(NOTATION, '/repo-a', args, 10)

    kept = [args for args in ('one', 'two', 'three') if history.estimate(NOTATION, '/repo-a', args)]
    assert kept == ['one', 'three']


@pytest.mark.parametrize('seconds', [None, 0, -5, 'x', True, float('nan'), float('inf')])
def test_a_value_that_is_no_duration_is_not_recorded(home, seconds):
    history = history_mod.BuildHistory()

    assert history.record(*BUILD, seconds) is False
    assert history.estimate(*BUILD) is None


def test_the_history_survives_a_restart_in_a_private_file(home):
    history = history_mod.BuildHistory()
    history.record(*BUILD, 42)

    assert history_mod.BuildHistory().estimate(*BUILD) == history_mod.Estimate(seconds=42, samples=1)
    assert history.path.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize(
    'content',
    ['', '{ not json', '[]', '{"builds": []}', '{"builds": {"k": "x"}}', '{"builds": {"k": [[1], [1, "x"], 3]}}'],
)
def test_a_damaged_file_reads_as_no_history_and_is_replaced(home, content):
    path = history_mod.BuildHistory().path
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding='utf-8')

    history = history_mod.BuildHistory()

    assert history.estimate(*BUILD) is None
    assert history.record(*BUILD, 5) is True
    assert history_mod.BuildHistory().estimate(*BUILD) == history_mod.Estimate(seconds=5, samples=1)


def test_a_file_that_cannot_be_written_keeps_the_sample_in_memory(home, monkeypatch):
    def _refuse(*_args, **_kwargs):
        raise OSError('read-only')

    monkeypatch.setattr(history_mod, 'atomic_write_file', _refuse)
    history = history_mod.BuildHistory()

    assert history.record(*BUILD, 5) is True
    assert history.estimate(*BUILD) == history_mod.Estimate(seconds=5, samples=1)


# -- what a command builds ---------------------------------------------------


@pytest.mark.parametrize(
    ('tail', 'arguments', 'no_parallel'),
    [
        pytest.param(['run', '--command-args', 'verify x'], 'verify x', False, id='value-follows'),
        pytest.param(['run', '--command-args=verify x'], 'verify x', False, id='value-joined'),
        pytest.param(['run', '--no-parallel', '--command-args', 'verify'], 'verify', True, id='flag'),
        pytest.param(['run', '--command-args', '--no-parallel'], '--no-parallel', False, id='flag-as-a-value'),
        pytest.param(['run', '--plan-id', '--no-parallel', '--x'], 'run --x', False, id='flag-as-a-skipped-value'),
        pytest.param(
            ['run', '--plan-id=p', '--project-dir', '/t', '--timeout', '9', '--x', 'y'], 'run --x y', False, id='rest'
        ),
        pytest.param([], '', False, id='no-arguments'),
    ],
)
def test_a_command_is_described_without_who_and_where(tail, arguments, no_parallel):
    build = describe_command(['python3', '/t/.plan/execute-script.py', NOTATION, *tail])

    assert (build.notation, build.arguments, build.no_parallel) == (NOTATION, arguments, no_parallel)


@pytest.mark.parametrize('command', [None, 'text', [], ['python3', 'x']])
def test_a_value_that_is_no_command_describes_nothing(command):
    build = describe_command(command)

    assert (build.notation, build.arguments, build.no_parallel) == ('', '', False)


# -- the one-time fill from the job records -----------------------------------


def test_the_records_of_successful_runs_become_samples(home):
    journal = Journal()
    _record(journal, 'a', '/repo-a', 100)
    _record(journal, 'b', '/repo-a/worktree', 120)
    _record(journal, 'failed', '/repo-a', 900, status='failure')
    _record(journal, 'no-duration', '/repo-a', None)
    _record(journal, 'unknown-repository', '/elsewhere', 900)
    journal.record_spec('running', {'command': _command('/repo-a'), 'project_path': '/repo-a'}, status='running')
    (journal.directory / 'eta-history.json').write_text(json.dumps({NOTATION: [700.0]}), encoding='utf-8')
    (journal.directory / 'broken.json').write_text('{', encoding='utf-8')
    now = time.time() + 1

    history = history_mod.BuildHistory()
    history.merge_records(history_mod.samples_from_records(journal.directory, _root_of, now), now)

    assert history.estimate(*BUILD) == history_mod.Estimate(seconds=110, samples=2)
    assert history_mod.BuildHistory().records_merged is True


@pytest.mark.parametrize(
    ('measured', 'seconds'),
    [({'build_seconds': 40}, 40), ({'build_seconds': 0}, 1), ({}, 100)],
    ids=['build', 'build-below-a-second', 'control-job-only'],
)
def test_a_record_that_states_what_the_build_took_gives_that(home, measured, seconds):
    journal = Journal()
    _record(journal, 'a', '/repo-a', 100)
    journal.record_result('a', {'status': 'success', 'duration_seconds': 100, **measured})
    now = time.time() + 1

    history = history_mod.BuildHistory()
    history.merge_records(history_mod.samples_from_records(journal.directory, _root_of, now), now)

    assert history.estimate(*BUILD) == history_mod.Estimate(seconds=seconds, samples=1)


def test_a_run_that_has_a_sample_and_a_record_counts_once(home):
    journal = Journal()
    history = history_mod.BuildHistory()
    _record(journal, 'before', '/repo-a', 100)
    history.record(*BUILD, 100)
    start = time.time()
    _record(journal, 'after', '/repo-a', 300)
    history.record(*BUILD, 300)

    history.merge_records(history_mod.samples_from_records(journal.directory, _root_of, start), start)

    assert history.estimate(*BUILD) == history_mod.Estimate(seconds=200, samples=2)


def test_the_daemon_fills_the_history_once(home, monkeypatch):
    registry = {'projects': {'/repo-a': {'canonical_root': '/repo-a', 'worktree_containers': ['/repo-a/trees']}}}
    monkeypatch.setattr(marshalld, 'read_registry', lambda: registry)
    journal = Journal()
    _record(journal, 'a', '/repo-a', 100)
    _record(journal, 'b', '/repo-a/trees/removed', 200)

    asyncio.run(marshalld.Daemon(scheduler=Scheduler(), journal=journal)._fill_history(time.time() + 1))
    _record(journal, 'later', '/repo-a', 900)
    asyncio.run(marshalld.Daemon(scheduler=Scheduler(), journal=journal)._fill_history(time.time() + 1))

    assert history_mod.BuildHistory().estimate(*BUILD) == history_mod.Estimate(seconds=150, samples=2)


def test_requests_are_answered_while_the_records_are_read(monkeypatch):
    """The fill holds up neither the socket nor a request, however long it takes."""
    # A Unix socket path is limited to about 104 bytes, which tmp_path can exceed.
    short_home = Path(tempfile.mkdtemp(prefix='mld-'))
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(short_home))
    reading, release = threading.Event(), threading.Event()

    def _slow_read(*_args):
        reading.set()
        release.wait(timeout=30)
        return {}

    monkeypatch.setattr(marshalld, 'samples_from_records', _slow_read)

    async def _drive():
        daemon = marshalld.Daemon(scheduler=Scheduler(), journal=Journal())
        serving = asyncio.create_task(daemon.serve())
        try:
            assert await asyncio.to_thread(reading.wait, 15), 'the fill never started'
            reader, writer = await asyncio.open_unix_connection(str(marshalld.socket_path()))
            await write_frame(writer, {'op': 'ping'})
            answer = await asyncio.wait_for(read_frame(reader), timeout=10)
            writer.close()
            merged_early = daemon._history.records_merged
            release.set()
            await asyncio.wait_for(daemon._history_task, timeout=10)
            return answer, merged_early, daemon._history.records_merged
        finally:
            release.set()
            serving.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await serving

    try:
        answer, merged_early, merged = asyncio.run(_drive())
    finally:
        shutil.rmtree(short_home, ignore_errors=True)

    assert answer['status'] == 'ok'
    assert (merged_early, merged) == (False, True)
