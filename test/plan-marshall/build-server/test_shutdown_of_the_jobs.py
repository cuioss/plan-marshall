#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""What a stopping server does with its jobs: none is admitted, none starts, each is ended."""

from __future__ import annotations

import asyncio
import os
import signal
import sys
import time

import _build_execute
import marshalld
import pytest
from _build_daemon_fixtures import NOTATION, Server
from _build_server_protocol import LIVE_STATUSES
from _poll_until import poll_until
from _real_server import BUILD, control, gone

#: The supervisor the daemon itself runs its jobs with, so a bound set here is the one it reads.
supervisor = marshalld._marshalld_supervisor

_ENDED_BY_THE_STOP = 'daemon_shutdown'


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


@pytest.fixture
def jobs(monkeypatch):
    """Let each job run until the server stops it or the test ends it; tell which jobs started."""
    started: list[str] = []
    ended = asyncio.Event()

    async def run_job(_command, _project_path, *, job_id, stop=None, **_kwargs):
        started.append(job_id)
        waits = [asyncio.ensure_future(event.wait()) for event in (ended, stop) if event is not None]
        await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        for wait in waits:
            wait.cancel()
        if ended.is_set():
            return {'status': 'success', 'exit_code': 0, 'duration_seconds': 1, 'log_file': ''}
        return {
            'status': 'killed',
            'reason': _ENDED_BY_THE_STOP,
            'exit_code': -15,
            'duration_seconds': 1,
            'log_file': '',
        }

    monkeypatch.setattr(marshalld, 'run_job', run_job)
    return started, ended


async def _replies_once_ended(server: Server, *job_ids: str, bound_seconds: float = 30.0) -> list[dict]:
    """Return the status of each job once every one has ended; fail with a message at the bound.

    The jobs end one after the other on one slot, so how long that takes depends on the machine.
    """
    deadline = time.monotonic() + bound_seconds
    while True:
        replies = [await server.status(job_id) for job_id in job_ids]
        open_jobs = [reply['status'] for reply in replies if reply['status'] in LIVE_STATUSES]
        if not open_jobs:
            return replies
        if time.monotonic() >= deadline:
            states = ', '.join(str(reply['status']) for reply in replies)
            pytest.fail(f'not every job ended within {bound_seconds} seconds: {states}')
        await asyncio.sleep(0.01)


@pytest.mark.parametrize('stopping', [True, False], ids=['after-the-stop-signal', 'control-before-it'])
def test_a_stopping_server_admits_nothing_more(server, jobs, stopping):
    """A submit that reaches a stopping server is refused with a reason and leaves no job."""

    async def scenario(server):
        await server.submit('a/w1')
        if stopping:
            server.daemon.stop_admitting()
        reply = await server.submit_reply('a/w2')
        records = len(list(server.daemon._journal.directory.glob('*.json')))
        assert (reply['status'], reply.get('reason'), records) == (
            ('refused', 'daemon_stopping', 1) if stopping else ('queued', None, 2)
        )

    server.run(scenario)


@pytest.mark.parametrize('stopped', [True, False], ids=['a-shutdown', 'control-the-running-job-ends'])
def test_no_queued_job_starts_during_the_shutdown(server, jobs, stopped):
    """A shutdown ends the running job and the queued one as ``killed``; the queued one never starts."""
    started, ended = jobs

    async def scenario(server):
        first = await server.submit('a/w1')
        second = await server.submit('b/w1')
        if stopped:
            server.daemon.stop_admitting()
            await server.daemon.end_jobs()
            replies = [await server.status(job) for job in (first, second)]
        else:
            ended.set()
            replies = await _replies_once_ended(server, first, second)
        assert started == ([first] if stopped else [first, second])
        assert [(reply['status'], reply.get('reason')) for reply in replies] == (
            [('killed', _ENDED_BY_THE_STOP)] * 2 if stopped else [('success', None)] * 2
        )
        if stopped:
            assert server.daemon._scheduler.entries() == []

    server.run(scenario, slots=1)


@pytest.mark.parametrize('second_ends', [False, True], ids=['the-second-job-never-ends', 'control-both-end'])
def test_the_wait_for_the_end_of_the_jobs_fails_with_a_message_at_its_bound(server, monkeypatch, second_ends):
    """The only variable is whether the second job ends."""
    never = asyncio.Event()

    async def run_job(_command, project_path, **_kwargs):
        if project_path.endswith('b/w1') and not second_ends:
            await never.wait()
        return {'status': 'success', 'exit_code': 0, 'duration_seconds': 1, 'log_file': ''}

    monkeypatch.setattr(marshalld, 'run_job', run_job)

    async def scenario(server):
        jobs = [await server.submit(name) for name in ('a/w1', 'b/w1')]
        if second_ends:
            assert [reply['status'] for reply in await _replies_once_ended(server, *jobs)] == ['success'] * 2
            return
        await _replies_once_ended(server, jobs[0])
        with pytest.raises(pytest.fail.Exception, match=r'not every job ended within 0\.2 seconds: success, '):
            await _replies_once_ended(server, *jobs, bound_seconds=0.2)

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    ('build', 'stopped', 'status', 'exit_code'),
    [('one', True, 'killed', -15), ('one:stubborn', True, 'killed', -9), ('one:brief', False, 'success', 0)],
    ids=['a-build', 'a-build-that-ignores-the-first-signal', 'control-no-stop'],
)
def test_a_stop_ends_a_job_with_its_whole_process_tree(tmp_path, monkeypatch, build, stopped, status, exit_code):
    """A job that is stopped ends with every process below it: on SIGTERM, or on SIGKILL after the grace."""
    monkeypatch.setattr(supervisor, '_SHUTDOWN_KILL_GRACE_SECONDS', 0.5, raising=False)
    (tmp_path / '.plan').mkdir()
    (tmp_path / 'pids').mkdir()
    script = tmp_path / '.plan' / 'execute-script.py'
    script.write_text(BUILD, encoding='utf-8')
    command = [sys.executable, str(script), NOTATION, 'run', '--command-args', build]
    written = [tmp_path / 'pids' / f'one.{kind}' for kind in ('pid', 'child')]

    async def scenario():
        stop = asyncio.Event()
        bound = {'timeout': 60, 'log_file': str(tmp_path / 'job.log'), **({'stop': stop} if stopped else {})}
        running = asyncio.ensure_future(supervisor.run_job(command, str(tmp_path), **bound))
        deadline = time.monotonic() + 20
        while stopped and not all(path.exists() for path in written) and time.monotonic() < deadline:
            await asyncio.sleep(0.02)
        stop.set()
        return await asyncio.wait_for(running, timeout=20)

    try:
        payload = asyncio.run(scenario())
        processes = [int(path.read_text()) for path in written if path.exists()]
        assert (payload['status'], payload.get('exit_code'), payload.get('reason')) == (
            status,
            exit_code,
            _ENDED_BY_THE_STOP if stopped else None,
        )
        # A killed process is a process until its parent has collected it, which takes a moment.
        poll_until(lambda: gone(processes), timeout_seconds=10, description='every process of the job to be gone')
    finally:
        for pid in [int(path.read_text()) for path in written if path.exists()]:
            # Only a process that still names this test's directory is one of its own.
            if any(str(tmp_path) in token for token in control._read_process_argv(pid) or []):
                os.kill(pid, signal.SIGKILL)


@pytest.mark.parametrize(
    'ends_on_the_stop',
    [False, True],
    ids=['a-job-that-outlives-the-grace', 'control-a-job-that-ends-on-the-stop'],
)
def test_a_waiting_client_is_answered_when_its_job_outlives_the_grace(server, monkeypatch, ends_on_the_stop):
    """A job that the shutdown has to cancel is recorded as ``killed``, and its client is told so."""
    monkeypatch.setattr(supervisor, '_SHUTDOWN_KILL_GRACE_SECONDS', 0.2)
    monkeypatch.setattr(marshalld, '_SHUTDOWN_REAP_SECONDS', 0.1)
    cancelled: list[str] = []

    async def run_job(_command, _project_path, *, job_id, stop, **_kwargs):
        try:
            await (stop if ends_on_the_stop else asyncio.Event()).wait()
        except asyncio.CancelledError:
            cancelled.append(job_id)
            raise
        return {
            'status': 'killed',
            'reason': _ENDED_BY_THE_STOP,
            'exit_code': -15,
            'duration_seconds': 1,
            'log_file': '',
        }

    monkeypatch.setattr(marshalld, 'run_job', run_job)

    async def scenario(server):
        job = await server.submit('a/w1')
        client = asyncio.ensure_future(server.daemon.handle_request({'op': 'wait', 'job_id': job, 'bound': 30}))
        await asyncio.sleep(0.05)

        await server.daemon.end_jobs()
        await asyncio.wait({client}, timeout=2)

        answered = client.done()
        client.cancel()
        reply = (await asyncio.gather(client, return_exceptions=True))[0]
        assert answered
        assert (reply['status'], reply.get('reason')) == ('killed', _ENDED_BY_THE_STOP)
        assert cancelled == ([] if ends_on_the_stop else [job])
        assert server.daemon._journal.get(job)['status'] == 'killed'
        fates = [
            record['fate']
            for record in server.daemon._interaction_audit.read_all()
            if record.get('kind') == 'job_fate' and record['job_id'] == job
        ]
        assert fates == ['killed']
        assert server.daemon._scheduler.entries() == []

    server.run(scenario)


def test_the_longest_shutdown_ends_two_seconds_before_stop_would_kill_the_server():
    """The wrapper ends its build before the server kills it, and the server is gone before ``stop`` kills the server.

    The longest shutdown is the grace of the jobs, the wait for them and for the cancelled
    ones, and the wait for the answers and for the connections that are closed.
    """
    grace = supervisor._SHUTDOWN_KILL_GRACE_SECONDS
    after_the_grace = 2 * marshalld._SHUTDOWN_REAP_SECONDS + 2 * marshalld._SHUTDOWN_ANSWER_SECONDS

    assert _build_execute._GROUP_KILL_GRACE_SECONDS < grace
    assert grace + after_the_grace <= control._STOP_GRACE_SECONDS - 2
