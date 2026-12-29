#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A server that is killed leaves no build behind, and no process it cannot identify is touched."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys

import marshalld
import pytest
from _poll_until import poll_until
from _real_server import Site, control, gone

from conftest import parse_ns

_STOP_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'stop', register=False)
_FORCED_UPGRADE_ARGS = parse_ns(
    'plan-marshall', 'manage-build-server', 'manage_build_server.py', 'upgrade', '--force', register=False
)

_LEFT_RUNNING = 'build_left_running'
_ENDED_AFTER_KILL = 'builds_ended_after_kill'


@pytest.fixture
def site(monkeypatch):
    site = Site(monkeypatch)
    try:
        yield site
    finally:
        site.close()


@pytest.fixture
def bystander():
    """A build that runs in process beside the server: a process group of its own that no job record names."""
    process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)'], start_new_session=True)
    try:
        yield process
    finally:
        process.kill()
        process.wait()


def _run_builds(site: Site, names: list[str]) -> tuple[list[str], list[int]]:
    """Submit one build per name, each for a tree of its own, and return the jobs and their processes."""
    jobs = [site.submit(name, tree=site.add_tree(f'tree-{index}')) for index, name in enumerate(names)]
    processes = [pid for name in names for pid in site.processes(name.partition(':')[0])]
    return jobs, processes


def _let_the_server_hang(monkeypatch, server: int) -> None:
    """Stop the server's process, so that it answers no signal but the last, and shorten the waits."""
    monkeypatch.setattr(control, '_STOP_GRACE_SECONDS', 1.0)
    monkeypatch.setattr(control, '_DRAIN_GRACE_SECONDS', 1.0)
    monkeypatch.setattr('_marshalld_orphans.GROUP_GRACE_SECONDS', 1.0)
    os.kill(server, signal.SIGSTOP)


def _rewrite_record(site: Site, job_id: str, change) -> None:
    path = marshalld.daemon_dir() / 'journal' / f'{job_id}.json'
    record = site.record(job_id)
    change(record)
    path.write_text(json.dumps(record), encoding='utf-8')


def _events(site: Site, event: str) -> list[dict]:
    return [line for line in site.daemon_log() if line.get('event') == event]


@pytest.mark.parametrize(
    'names',
    [['one'], ['one', 'two'], ['one:stubborn']],
    ids=['one-running-build', 'several-running-builds', 'a-build-that-ignores-the-first-signal'],
)
def test_a_hanging_server_that_stop_kills_leaves_no_build(site, monkeypatch, bystander, names):
    """``stop`` ends the process groups of the server it had to kill and names their jobs."""
    server = site.start()
    jobs, processes = _run_builds(site, names)
    _let_the_server_hang(monkeypatch, server)

    stopped = control.run_stop(_STOP_ARGS)

    assert stopped['forced'] is True
    assert sorted(stopped['killed_builds']) == sorted(jobs)
    poll_until(lambda: gone(processes), timeout_seconds=10, description='the builds and their children to end')
    assert bystander.poll() is None


def test_a_server_that_stop_does_not_kill_names_no_killed_build(site):
    """Control: a server that exits on the first signal ended its builds itself."""
    site.start()
    _run_builds(site, ['one'])

    stopped = control.run_stop(_STOP_ARGS)

    assert (stopped['forced'], stopped['killed_builds']) == (False, [])


def test_a_hanging_server_that_a_forced_upgrade_kills_leaves_no_build(site, monkeypatch):
    """``upgrade --force`` ends the builds of the old server it had to kill, and names them."""
    server = site.start()
    jobs, processes = _run_builds(site, ['one'])
    _let_the_server_hang(monkeypatch, server)

    upgraded = control.run_upgrade(_FORCED_UPGRADE_ARGS)

    assert (upgraded['old_daemon_killed'], upgraded['serving']) == (True, 'new')
    assert upgraded['killed_builds'] == jobs
    poll_until(lambda: gone(processes), timeout_seconds=10, description='the build and its child to end')
    site.serving()


def _another_start_time(record: dict) -> None:
    record['process']['pid_started'] += 1


def _no_process(record: dict) -> None:
    del record['process']


@pytest.mark.parametrize(
    ('change', 'ended', 'doubt'),
    [
        (None, True, None),
        (_another_start_time, False, 'pid_reused'),
        (_no_process, False, 'process_not_recorded'),
    ],
    ids=['the-recorded-process', 'a-pid-given-to-another-program', 'a-process-never-recorded'],
)
def test_a_started_server_ends_only_the_builds_it_can_identify(site, change, ended, doubt):
    """A start after a kill ends a build whose pid and start time match, and names any other in the log."""
    server = site.start()
    (job,), processes = _run_builds(site, ['one'])
    os.kill(server, signal.SIGKILL)
    poll_until(lambda: gone([server]), timeout_seconds=10, description='the killed server to be gone')
    assert not gone(processes)
    if change is not None:
        _rewrite_record(site, job, change)

    site.start()

    assert site.record(job)['status'] == 'killed'
    if ended:
        poll_until(lambda: gone(processes), timeout_seconds=10, description='the build and its child to end')
        assert [line['job_ids'] for line in _events(site, _ENDED_AFTER_KILL)] == [[job]]
        assert _events(site, _LEFT_RUNNING) == []
    else:
        assert not gone(processes)
        assert [(line['job_id'], line['reason']) for line in _events(site, _LEFT_RUNNING)] == [(job, doubt)]
        assert _events(site, _ENDED_AFTER_KILL) == []


def test_the_child_of_a_build_whose_own_process_is_gone_is_named_and_left(site):
    """Without the recorded process nothing tells whose the group is, so it is not ended and the log says so.

    The control is the test below, where the whole group is gone.
    """
    server = site.start()
    (job,), (leader, child) = _run_builds(site, ['one'])
    os.kill(server, signal.SIGKILL)
    poll_until(lambda: gone([server]), timeout_seconds=10, description='the killed server to be gone')
    os.kill(leader, signal.SIGKILL)
    poll_until(lambda: gone([leader]), timeout_seconds=10, description='the process of the build to be gone')

    site.start()

    assert site.record(job)['status'] == 'killed'
    assert [(line['job_id'], line['reason']) for line in _events(site, _LEFT_RUNNING)] == [(job, 'leader_gone')]
    assert _events(site, _ENDED_AFTER_KILL) == []
    assert not gone([child])


def test_a_build_that_had_just_ended_is_neither_ended_nor_doubted(site):
    """A recorded process that is gone is no build any more: nothing is signalled and nothing is logged."""
    server = site.start()
    (job,), processes = _run_builds(site, ['one'])
    os.kill(server, signal.SIGKILL)
    poll_until(lambda: gone([server]), timeout_seconds=10, description='the killed server to be gone')
    os.killpg(processes[0], signal.SIGKILL)
    poll_until(lambda: gone(processes), timeout_seconds=10, description='the build to be gone')

    site.start()

    assert site.record(job)['status'] == 'killed'
    assert _events(site, _ENDED_AFTER_KILL) == _events(site, _LEFT_RUNNING) == []
