#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A server that is stopped ends its builds, records them and answers their clients."""

from __future__ import annotations

import time

import pytest
from _poll_until import poll_until
from _real_server import Site, control, gone

from conftest import parse_ns

_STOP_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'stop', register=False)
_DRAIN_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'drain', register=False)

_ENDED_BY_THE_STOP = 'daemon_shutdown'


@pytest.fixture
def site(monkeypatch):
    site = Site(monkeypatch)
    try:
        yield site
    finally:
        site.close()


@pytest.mark.parametrize(
    ('running', 'queued', 'flags', 'clients'),
    [
        ('one', None, (), False),
        ('one', None, (), True),
        ('one', 'two', (), True),
        ('one', None, ('--no-parallel',), True),
        ('one:stubborn', None, (), True),
        (None, None, (), False),
    ],
    ids=[
        'a-running-build',
        'a-running-build-with-a-client',
        'a-build-queued-behind-a-running-one',
        'a-build-that-runs-alone',
        'a-build-that-ignores-the-first-signal',
        'control-an-idle-server',
    ],
)
def test_a_stopped_server_exits_in_time_and_leaves_no_build(site, running, queued, flags, clients):
    """A stop ends every build with its whole process tree, as ``killed``, within the window of ``stop``."""
    server = site.start()
    jobs, processes = [], []
    if running:
        jobs.append(site.submit(running, *flags))
        processes = site.processes(running.partition(':')[0])
    if queued:
        jobs.append(site.submit(queued))
    answers = [site.wait(job) for job in jobs] if clients else []

    asked = time.monotonic()
    stopped = control.run_stop(_STOP_ARGS)
    took = time.monotonic() - asked

    assert (stopped['was_running'], stopped['forced']) == (True, False)
    assert took < control._STOP_GRACE_SECONDS
    assert gone([server])
    poll_until(lambda: gone(processes), timeout_seconds=5, description='the build and its child to end')
    assert not (queued and site.started(queued))
    replies = [answer.result(timeout=10) for answer in answers]
    assert [(reply['status'], reply.get('reason')) for reply in replies] == [('killed', _ENDED_BY_THE_STOP)] * len(
        replies
    )
    assert [site.record(job)['status'] for job in jobs] == ['killed'] * len(jobs)
    assert [site.fates().get(job) for job in jobs] == ['killed'] * len(jobs)
    assert [line['action'] for line in site.lifecycle()][-2:] == ['daemon_exit', 'stop']


@pytest.mark.parametrize('busy', [True, False], ids=['a-running-build', 'control-an-idle-server'])
def test_a_drained_server_exits_in_time_and_leaves_no_build(site, busy):
    """A drain ends the builds as a stop does and needs no second signal."""
    server = site.start()
    processes = (site.submit('one'), site.processes('one'))[1] if busy else []

    drained = control.run_drain(_DRAIN_ARGS)

    assert (drained['was_running'], drained['exited']) == (True, True)
    assert gone([server])
    poll_until(lambda: gone(processes), timeout_seconds=5, description='the build and its child to end')
