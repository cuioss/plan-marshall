#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""An upgrade of a busy server ends no build: the queue goes to the new server.

A real server under its own home runs one build and holds others. The sessions that
wait for them use the real client, so a build in process would show as ``degraded``.
"""

from __future__ import annotations

import copy
import os
import shutil
import signal
from argparse import Namespace
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

import _build_server_handover as handover
import pytest
from _build_directory_state import process_identity
from _build_server_protocol import LIVE_STATUSES
from _build_server_registry import unregister_project
from _machine_config import write_max_slots
from _poll_until import poll_until
from _real_server import Site, control

from conftest import load_script_module, parse_ns

client = load_script_module('plan-marshall', 'build-server-client', 'build_server.py', register=False)

_UPGRADE_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'upgrade', register=False)


@pytest.fixture
def site(monkeypatch):
    """A server that runs one build at a time, and a client that writes nothing outside the home."""
    site = Site(monkeypatch)
    write_max_slots(1)
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
    monkeypatch.setattr(client, '_job_row', lambda _job_id: None)
    try:
        yield site
    finally:
        site.close()


@pytest.fixture
def sessions():
    pool = ThreadPoolExecutor(max_workers=6)
    try:
        yield pool
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _session(job_id: str) -> dict[str, Any]:
    """Wait for a job as a session does: until it has an end state, or the client gives the server up."""
    while True:
        waited: dict[str, Any] = client.run_wait(Namespace(job_id=job_id, plan_id=None, bound=2))
        if waited.get('status') != 'success' or waited.get('job_status') not in LIVE_STATUSES:
            return waited


def _upgrade(force: bool = False) -> dict[str, Any]:
    args = copy.copy(_UPGRADE_ARGS)
    args.force = force
    result: dict[str, Any] = control.run_upgrade(args)
    return result


def _hand_over(site: Site, running: str, job_id: str) -> dict[str, Any]:
    """Make the server hand its queue over with this test as the process that carries the upgrade out.

    The upgrade is asked for while the build ``running`` still runs, so that what is queued stays queued.
    """
    me = process_identity(os.getpid())
    assert site.request({'op': 'upgrade', 'carrier': me})['status'] == 'pending'
    site.release(running)
    poll_until(lambda: site.record(job_id)['status'] == 'success', timeout_seconds=20, description='the build to end')
    granted: dict[str, Any] = {}

    def asked() -> bool:
        granted.update(site.request({'op': 'handover', 'carrier': me}))
        return granted.get('status') == 'ok'

    poll_until(asked, timeout_seconds=20, description='the server to hand its queue over')
    return granted


def _new_server(site: Site, old: int) -> int:
    poll_until(
        lambda: site.request({'op': 'ping'}).get('pid') not in (None, old),
        timeout_seconds=40,
        description='the new server to answer',
    )
    return site.serving()


def _started_at(site: Site, name: str) -> float:
    path = next(tree / 'pids' / f'{name}.runs' for tree in site._trees if (tree / 'pids' / f'{name}.runs').exists())
    return float(path.read_text(encoding='utf-8').split()[0])


def test_an_upgrade_returns_at_once_and_every_build_runs_once_on_its_server(site, sessions):
    """The running build ends with its own result, and the queued ones keep their ids and their order."""
    tree_a, tree_b = site.add_tree('a'), site.add_tree('b')
    old = site.start()
    one = site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the first build to run')
    two = site.submit('two:held', tree=tree_a, waits_through=True)
    three = site.submit('three:held', tree=tree_b, waits_through=True)
    waiting: list[Future[dict[str, Any]]] = [sessions.submit(_session, job) for job in (one, two, three)]

    result = _upgrade()

    assert (result['status'], result.get('upgrade'), result['serving']) == ('success', 'pending', 'old')
    assert result['waits_for'] == [one]
    assert (site.record(one)['status'], site.serving()) == ('running', old)
    four = site.submit('four:held', tree=tree_a, waits_through=True)
    assert site.request({'op': 'ping'})['upgrade'] == 'pending'
    assert (site.runs('two'), site.runs('three'), site.runs('four')) == (0, 0, 0)
    for name in ('one', 'two', 'three', 'four'):
        site.release(name)
    new = _new_server(site, old)

    answers = [future.result(timeout=60) for future in waiting]
    assert [(answer['status'], answer.get('job_status')) for answer in answers] == [('success', 'success')] * 3
    assert _session(four)['job_status'] == 'success'
    assert new != old
    assert [site.runs(name) for name in ('one', 'two', 'three', 'four')] == [1, 1, 1, 1]
    assert _started_at(site, 'two') < _started_at(site, 'three') < _started_at(site, 'four')
    assert not handover.handover_path().exists()
    assert [line['reason'] for line in site.lifecycle() if line['action'] == 'daemon_exit'] == ['handover']


@pytest.mark.parametrize('carrier_stays', [False, True], ids=['its-process-is-killed', 'control-its-process-lives'])
def test_a_pending_upgrade_whose_process_is_gone_is_taken_back(site, carrier_stays):
    """Without the process that would start the new version the old server runs its queue on and says so."""
    old = site.start()
    site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the first build to run')
    queued = site.submit('two:brief', waits_through=True)
    result = _upgrade()
    assert result.get('upgrade') == 'pending'

    if not carrier_stays:
        os.kill(result['carrier_pid'], signal.SIGKILL)
        poll_until(
            lambda: site.request({'op': 'ping'}).get('upgrade') == 'none',
            timeout_seconds=20,
            description='the server to take the upgrade back',
        )
    site.release('one')
    poll_until(lambda: site.record(queued)['status'] == 'success', timeout_seconds=40, description='the queued build')

    events = [line['event'] for line in site.daemon_log()]
    assert ('upgrade_cancelled' in events) is (not carrier_stays)
    assert site.runs('two') == 1
    if carrier_stays:
        assert _new_server(site, old) != old
    else:
        assert site.serving() == old


@pytest.mark.parametrize('missing', [True, False], ids=['the-new-version-is-missing', 'control-it-is-there'])
def test_a_busy_server_is_not_asked_to_leave_for_a_version_that_cannot_start(site, monkeypatch, missing):
    """An upgrade to a version that is not there changes nothing; the server builds on and runs its queue."""
    old = site.start()
    job = site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the build to run')
    queued = site.submit('two:brief', waits_through=True)
    if missing:
        resolved = control._resolve_daemon_command()
        monkeypatch.setattr(
            control, '_resolve_daemon_command', lambda: (resolved[0], resolved[1], '/nowhere/marshalld')
        )
    before = site.lifecycle()

    result = _upgrade()

    if missing:
        assert (result['status'], result['reason'], result['serving']) == ('error', 'new_version_cannot_start', 'old')
        assert site.lifecycle() == before
        assert site.request({'op': 'ping'})['upgrade'] == 'none'
    else:
        assert result.get('upgrade') == 'pending'
    assert (site.serving(), site.record(job)['status']) == (old, 'running')
    site.release('one')
    if not missing:
        assert _new_server(site, old) != old
    poll_until(lambda: site.record(queued)['status'] == 'success', timeout_seconds=40, description='the queued build')
    assert (site.serving() == old, site.runs('two')) == (missing, 1)


@pytest.mark.parametrize('answers', [False, True], ids=['a-server-that-does-not-answer', 'control-one-that-answers'])
def test_a_live_server_that_does_not_answer_keeps_its_builds_until_forced(site, answers):
    """A server that says nothing may be building, so only ``--force`` replaces it."""
    old = site.start()
    job = site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the build to run')
    before = site.lifecycle()
    if not answers:
        os.kill(old, signal.SIGSTOP)

    try:
        result = _upgrade()
    finally:
        os.kill(old, signal.SIGCONT)

    if answers:
        assert result.get('upgrade') == 'pending'
    else:
        assert (result['status'], result['reason'], result['serving']) == ('error', 'server_state_unknown', 'old')
        assert '--force' in result['message']
        assert site.lifecycle() == before
    assert (site.serving(), site.record(job)['status'], site.runs('one')) == (old, 'running', 1)


@pytest.mark.parametrize('taken', [True, False], ids=['a-server-starts-in-time', 'no-server-takes-it'])
def test_a_handover_nobody_takes_is_void_and_its_session_builds_in_process(site, monkeypatch, sessions, taken):
    """A job that no server took is built by its session alone; a server started later runs none of it."""
    monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 30.0 if taken else 4.0)
    old = site.start()
    one = site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the first build to run')
    queued = site.submit('two:brief', waits_through=True)
    waiting = sessions.submit(_session, queued)

    assert _hand_over(site, 'one', one)['handed_over'] == [queued]
    poll_until(lambda: not control.marshalld.pid_alive(old), timeout_seconds=20, description='the old server to exit')
    if taken:
        site.start()
        answer = waiting.result(timeout=40)
        assert (answer['status'], answer.get('job_status'), site.runs('two')) == ('success', 'success', 1)
        return
    answer = waiting.result(timeout=40)
    assert (answer['status'], answer['fallback']) == ('degraded', 'in_process')
    written = handover.read_handover()
    assert written is not None
    handover.write_handover({**written, 'written_epoch': written['written_epoch'] - 3600})
    site.start()

    record = site.record(queued)
    assert (record['status'], record['result']['reason'], site.runs('two')) == ('killed', 'handover_void', 0)
    late = _session(queued)
    assert (late['status'], late['reason']) == ('degraded', 'handover_void')


@pytest.mark.parametrize(
    'lost',
    ['registration', 'tree', ''],
    ids=['its-registration-is-gone', 'its-tree-is-gone', 'control-both-are-there'],
)
def test_a_handed_over_job_is_checked_against_the_registration_again(site, lost):
    """A job whose project is no longer registered, or whose tree is gone, ends with a named reason."""
    tree_b = site.add_tree('b')
    old = site.start()
    one = site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the first build to run')
    kept = site.submit('two:brief', waits_through=True)
    other = site.submit('three:brief', tree=tree_b, waits_through=True)
    assert sorted(_hand_over(site, 'one', one)['handed_over']) == sorted([kept, other])
    poll_until(lambda: not control.marshalld.pid_alive(old), timeout_seconds=20, description='the old server to exit')
    if lost == 'registration':
        unregister_project(str(tree_b))
    elif lost == 'tree':
        shutil.rmtree(tree_b)

    site.start()

    poll_until(lambda: site.record(kept)['status'] == 'success', timeout_seconds=40, description='the kept build')
    if not lost:
        poll_until(lambda: site.record(other)['status'] == 'success', timeout_seconds=40, description='the other')
    else:
        record = site.record(other)
        assert (record['status'], record['result']['reason']) == ('killed', 'not_taken_over')
        assert record['result']['refusal']
        assert (record['result']['refusal'] == 'project_path_missing') is (lost == 'tree')
        told = _session(other)
        assert (told['status'], told['job_status'], told['refusal']) == (
            'success',
            'killed',
            record['result']['refusal'],
        )
        assert 'externally killed' not in told['message']
    assert (site.runs('two'), site.runs('three')) == (1, 0 if lost else 1)


@pytest.mark.parametrize('handed_over', [False, True], ids=['a-killed-server', 'control-a-server-that-handed-over'])
def test_only_jobs_that_were_handed_over_are_taken(site, handed_over):
    """After a kill every open job is ``killed`` and none is taken up, as before."""
    old = site.start()
    one = site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the first build to run')
    queued = site.submit('two:brief', waits_through=True)
    if handed_over:
        _hand_over(site, 'one', one)
    else:
        os.kill(old, signal.SIGKILL)
    poll_until(lambda: not control.marshalld.pid_alive(old), timeout_seconds=20, description='the old server to exit')

    site.start()

    if handed_over:
        poll_until(
            lambda: site.record(queued)['status'] == 'success', timeout_seconds=40, description='the queued build'
        )
    else:
        assert (site.record(queued)['status'], site.record(one)['status']) == ('killed', 'killed')
    assert site.runs('two') == (1 if handed_over else 0)
