#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A job that is cancelled ends with its whole process tree, wherever the cancellation lands."""

from __future__ import annotations

import asyncio
import os
import signal
import sys
import time

import marshalld
import pytest
from _build_daemon_fixtures import NOTATION
from _poll_until import poll_until
from _real_server import BUILD, control, gone

#: The supervisor the daemon itself runs its jobs with, so a bound set here is the one it reads.
supervisor = marshalld._marshalld_supervisor


@pytest.mark.parametrize(
    ('lands', 'cancelled'),
    [('in-the-grace', True), ('while-it-runs', True), ('in-the-grace', False)],
    ids=['cancelled-in-the-grace-after-its-bound', 'cancelled-while-it-runs', 'control-not-cancelled'],
)
def test_a_cancelled_job_leaves_no_process_of_its_build(tmp_path, monkeypatch, lands, cancelled):
    """A build that ignores SIGTERM is killed with its child when the task of its job is cancelled.

    The control passes its bound as well and is left alone: the grace ends and the job reports a timeout.
    """
    monkeypatch.setattr(supervisor, '_JOB_KILL_GRACE_SECONDS', 2)
    (tmp_path / '.plan').mkdir()
    (tmp_path / 'pids').mkdir()
    script = tmp_path / '.plan' / 'execute-script.py'
    script.write_text(BUILD, encoding='utf-8')
    command = [sys.executable, str(script), NOTATION, 'run', '--command-args', 'one:stubborn']
    written = [tmp_path / 'pids' / f'one.{kind}' for kind in ('pid', 'child')]
    sent: list[int] = []
    signal_group = supervisor._signal_job_group

    def runs() -> bool:
        return all(path.exists() and path.read_text().isdigit() for path in written)

    def record(pgid: int, signum: int) -> None:
        sent.append(signum)
        signal_group(pgid, signum)

    async def the_bound_passes_once_the_build_runs(_proc, _timeout, *_stops) -> bool:
        while not runs():
            await asyncio.sleep(0.02)
        raise TimeoutError

    monkeypatch.setattr(supervisor, '_signal_job_group', record)
    if lands == 'in-the-grace':
        monkeypatch.setattr(supervisor, '_stopped_before_exit', the_bound_passes_once_the_build_runs)

    def reached() -> bool:
        return signal.SIGTERM in sent if lands == 'in-the-grace' else runs()

    async def scenario():
        job = asyncio.ensure_future(
            supervisor.run_job(command, str(tmp_path), timeout=60, log_file=str(tmp_path / 'job.log'))
        )
        deadline = time.monotonic() + 20
        while not reached() and time.monotonic() < deadline:
            await asyncio.sleep(0.02)
        if cancelled:
            job.cancel()
        await asyncio.wait({job}, timeout=10)
        ended = job.done()
        job.cancel()
        outcome = (await asyncio.gather(job, return_exceptions=True))[0]
        return ended, outcome

    try:
        ended, outcome = asyncio.run(scenario())
        assert reached()
        processes = [int(path.read_text()) for path in written]
        poll_until(lambda: gone(processes), timeout_seconds=5, description='the build and its child to end')
        assert ended
        if cancelled:
            assert isinstance(outcome, asyncio.CancelledError)
        else:
            assert outcome['status'] == 'timeout'
    finally:
        for pid in [int(path.read_text()) for path in written if path.exists() and path.read_text().isdigit()]:
            # Only a process that still names this test's directory is one of its own.
            if any(str(tmp_path) in token for token in control._read_process_argv(pid) or []):
                os.kill(pid, signal.SIGKILL)
