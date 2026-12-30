#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``build_server cancel`` ends one build of a real server and leaves every other one as it is."""

from __future__ import annotations

import os
import time
from argparse import Namespace
from pathlib import Path
from typing import Any

import _build_queue_slot
import marshalld
import pytest
from _build_daemon_fixtures import Server
from _build_directory_state import process_identity
from _machine_config import write_max_slots
from _poll_until import poll_until
from _real_server import NOTATION, Site, gone

from conftest import load_script_module, parse_ns

client = load_script_module('plan-marshall', 'build-server-client', 'build_server.py', register=False)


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


def _cancel(job_id: str, tree: Path, *flags: str) -> dict[str, Any]:
    args = parse_ns(
        'plan-marshall',
        'build-server-client',
        'build_server.py',
        'cancel',
        '--job-id',
        job_id,
        '--project-path',
        str(tree),
        *flags,
        register=False,
    )
    result: dict[str, Any] = client.run_cancel(args)
    return result


def _waited(job_id: str) -> dict[str, Any]:
    waited: dict[str, Any] = client.run_wait(Namespace(job_id=job_id, plan_id=None, bound=20))
    return waited


def _running_and_queued(site: Site) -> tuple[str, str]:
    running = site.submit('one')
    site.processes('one')
    return running, site.submit('two:brief')


@pytest.mark.parametrize('state', ['queued', 'running'])
def test_a_cancelled_build_ends_as_killed_with_the_reason_and_no_session_builds_it(site, state):
    """A queued build leaves the queue unstarted, a running one ends with its child, and the other goes on."""
    site.start()
    running, queued = _running_and_queued(site)
    processes = site.processes('one')
    cancelled, other = (queued, running) if state == 'queued' else (running, queued)

    result = _cancel(cancelled, site.tree)

    assert (result['status'], result['cancelled'], result['job_status']) == ('success', True, state)
    # A running build is only told to end, and the message names what says that it has.
    assert ('`wait`' in result['message']) is (state == 'running')
    waited = _waited(cancelled)
    assert (waited['status'], waited['job_status'], waited['reason']) == ('success', 'killed', 'cancelled')
    assert 'cancelled' in waited['message']
    # A cancel whose first answer was lost is sent again, and still reads what ended the build.
    again = _cancel(cancelled, site.tree)
    assert (again['cancelled'], 'already ended (killed: cancelled)' in again['message']) == (False, True)
    poll_until(lambda: site.settled(cancelled), timeout_seconds=20, description='the cancelled build to settle')
    assert site.fates()[cancelled] == 'killed'
    if state == 'queued':
        assert (site.runs('two'), site.record(other)['status'], gone(processes)) == (0, 'running', False)
    else:
        poll_until(lambda: gone(processes), timeout_seconds=10, description='the build and its child to end')
        poll_until(lambda: site.record(other)['status'] == 'success', timeout_seconds=20, description='the next build')
    assert [line['job_id'] for line in site.daemon_log() if line['event'] == 'job_cancelled'] == [cancelled]


def test_of_two_running_and_one_queued_build_only_the_named_one_ends(site):
    """The place of the cancelled build goes to the queued one, and the other running build is not touched."""
    write_max_slots(2)
    site.start()
    named = site.submit('one', tree=site.add_tree('a'))
    other = site.submit('two', tree=site.add_tree('b'))
    queued = site.submit('three:held')
    ended, kept = site.processes('one'), site.processes('two')
    assert (site.record(queued)['status'], site.runs('three')) == ('queued', 0)

    result = _cancel(named, site.home / 'a')

    assert (result['status'], result['cancelled'], result['job_status']) == ('success', True, 'running')
    waited = _waited(named)
    assert (waited['status'], waited['job_status'], waited['reason']) == ('success', 'killed', 'cancelled')
    poll_until(lambda: site.started('three'), timeout_seconds=20, description='the queued build to run')
    assert (gone(ended), gone(kept)) == (True, False)
    assert [site.record(job)['status'] for job in (other, queued)] == ['running', 'running']
    assert [site.runs(name) for name in ('one', 'two', 'three')] == [1, 1, 1]


@pytest.mark.parametrize(
    ('obstacle', 'reason'),
    [('another-tree', 'other_working_tree'), ('a-second-submit', 'several_submits'), ('none', None)],
    ids=['a-build-of-another-working-tree', 'a-build-two-submits-wait-for', 'control-its-own-single-submit'],
)
@pytest.mark.parametrize('state', ['queued', 'running'])
def test_a_build_of_another_tree_or_of_two_submits_is_cancelled_only_when_forced(site, state, obstacle, reason):
    """Each refusal has its own reason and changes nothing; ``--force`` cancels the same build."""
    other_tree = site.add_tree('other')
    site.start()
    running, queued = _running_and_queued(site)
    job, name = (queued, 'two:brief') if state == 'queued' else (running, 'one')
    if obstacle == 'a-second-submit':
        assert site.submit(name) == job
    asking = other_tree if obstacle == 'another-tree' else site.tree
    before = (site.record(running), site.record(queued), site.fates(), site.runs('two'))

    result = _cancel(job, asking)

    if reason is None:
        assert (result['status'], result['cancelled']) == ('success', True)
        return
    assert (result['status'], result['reason']) == ('refused', reason)
    assert '--force' in result['message']
    assert (site.record(running), site.record(queued), site.fates(), site.runs('two')) == before
    assert not gone(site.processes('one'))
    forced = _cancel(job, asking, '--force')
    assert (forced['status'], forced['cancelled']) == ('success', True)
    assert _waited(job)['reason'] == 'cancelled'


@pytest.mark.parametrize('known', [True, False], ids=['a-build-that-has-ended', 'an-id-nobody-knows'])
def test_a_cancel_of_a_build_that_is_not_open_changes_nothing(site, known):
    """An ended build keeps its result, also after a second cancel; an unknown id is an error."""
    site.start()
    job = site.submit('two:brief')
    poll_until(lambda: site.settled(job), timeout_seconds=20, description='the build to end')
    before = (site.record(job), site.fates())

    results = [_cancel(job if known else 'no-such-job', site.tree) for _ in range(2)]

    for result in results:
        if known:
            assert (result['status'], result['cancelled'], result['job_status']) == ('success', False, 'success')
        else:
            assert (result['status'], result['error']) == ('error', 'job_not_found')
    assert (site.record(job), site.fates()) == before


@pytest.mark.parametrize('cancelled', [True, False], ids=['while-it-is-ended', 'control-while-it-runs'])
def test_an_identical_submit_gets_a_job_of_its_own_while_the_cancelled_build_ends(site, cancelled):
    """Nobody joins a build that is being ended; a second cancel of it changes nothing."""
    site.start()
    job = site.submit('one:stubborn')
    site.processes('one')
    if cancelled:
        assert _cancel(job, site.tree)['cancelled'] is True

    again = site.submit('one:stubborn')

    assert (again != job) is cancelled
    if cancelled:
        second = _cancel(job, site.tree)
        assert (second['status'], second['cancelled']) == ('success', False)
        assert _waited(job)['reason'] == 'cancelled'
        assert site.record(again)['status'] in ('queued', 'running')


@pytest.mark.parametrize('cancelled', [True, False], ids=['it-is-cancelled', 'control-it-still-waits'])
def test_a_build_cancelled_while_its_child_waits_for_the_directory_holds_nobody_back(site, cancelled):
    """The place of the ended child in the queue for the directory counts no longer."""
    site.start()
    job = site.submit('one')
    processes = site.processes('one')
    queue = _build_queue_slot._load_build_queue()

    def ask(ticket: str, pid: int, job_id: str = '') -> bool:
        asked = Namespace(
            directory=str(site.tree),
            plan_id=f'plan-{ticket}',
            command='verify',
            pid=pid,
            ticket=ticket,
            no_parallel=False,
            job_id=job_id,
        )
        return bool(queue.run_directory_acquire(asked)['admission'] == 'admitted')

    assert ask('outside', os.getpid())
    assert not ask('child', processes[0], job)
    if cancelled:
        assert _cancel(job, site.tree)['cancelled'] is True
        assert _waited(job)['reason'] == 'cancelled'
        poll_until(lambda: gone(processes), timeout_seconds=10, description='the build and its child to end')
    queue.run_directory_release(Namespace(directory=str(site.tree), ticket='outside'))

    assert ask('later', os.getpid()) is cancelled


@pytest.mark.parametrize('cancelled', [True, False], ids=['its-last-build-is-cancelled', 'control-it-still-runs'])
def test_a_pending_upgrade_goes_on_when_the_last_running_build_is_cancelled(site, cancelled):
    """The server hands its queue over once the cancelled build has ended, and not before."""
    site.start()
    job = site.submit('one', waits_through=True)
    site.processes('one')
    me = process_identity(os.getpid())
    assert site.request({'op': 'upgrade', 'carrier': me})['status'] == 'pending'
    if cancelled:
        assert _cancel(job, site.tree)['cancelled'] is True
        poll_until(lambda: site.record(job)['status'] == 'killed', timeout_seconds=20, description='the build to end')

    answer = site.request({'op': 'handover', 'carrier': me})

    assert (answer['status'], answer.get('reason')) == (('ok', None) if cancelled else ('refused', 'builds_open'))
    assert site.record(job)['status'] == ('killed' if cancelled else 'running')


@pytest.mark.parametrize(
    ('answer', 'error'),
    [({'status': 'error', 'error': 'unknown_op', 'op': 'cancel'}, 'cancel_not_supported'), (None, 'build_server_down')],
    ids=['a-server-that-does-not-know-cancel', 'no-server'],
)
def test_a_cancel_that_reaches_no_server_that_knows_it_says_so(monkeypatch, tmp_path, answer, error):
    """An older server and a missing one are named, and the caller reads that nothing was cancelled."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    sent: list[dict[str, Any]] = []

    def call(request, **_kwargs):
        sent.append(request)
        return answer

    monkeypatch.setattr(client, '_handshake', lambda _path: ({}, None) if answer else (None, 'socket_absent'))
    monkeypatch.setattr(client, '_call_daemon', call)

    result = _cancel('j1', tmp_path)

    assert (result['status'], result['error']) == ('error', error)
    assert 'nothing was cancelled' in result['message']
    # A server that answers `unknown_op` has done nothing, and nothing else is asked of it.
    assert [request['op'] for request in sent] == (['cancel'] if answer else [])
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('in_process', [True, False], ids=['a-build-in-its-own-session', 'control-an-id-nobody-knows'])
def test_a_build_that_runs_in_its_own_session_is_refused_by_name(tmp_path, monkeypatch, in_process):
    """The server ends only its own jobs; a build beside it is named as one it does not end."""
    server = Server(tmp_path, monkeypatch)

    async def scenario(server: Server) -> None:
        assert server.in_process('a/w1')
        job = await server.submit('b/w1')
        name = f'inproc-w1 (pid {os.getpid()})' if in_process else 'nobody'
        before = server.queue_file.read_bytes()

        answer = await server.daemon.handle_request(
            {'op': 'cancel', 'job_id': name, 'project_path': server.tree('a/w1'), 'force': True}
        )

        expected = ('refused', 'in_process_build') if in_process else ('not_found', None)
        assert (answer['status'], answer.get('reason')) == expected
        assert server.queue_file.read_bytes() == before
        assert (await server.status(job))['status'] == 'running'

    server.run(scenario)


@pytest.mark.parametrize('stored', [False, True], ids=['its-result-could-not-be-stored', 'control-it-was-stored'])
def test_a_cancel_of_an_ended_build_names_its_end_state_and_is_audited_for_the_asking_tree(
    tmp_path, monkeypatch, stored
):
    """The record of a build whose result the disk refused still says running; its result does not."""
    server = Server(tmp_path, monkeypatch)

    def refuse(*_args, **_kwargs):
        raise OSError(28, 'No space left on device')

    async def scenario(server: Server) -> None:
        job = await server.submit('a/w1')
        if not stored:
            monkeypatch.setattr(server.daemon._journal, 'record_result', refuse)
        await server.finish('a/w1')

        answer = await server.daemon.handle_request(
            {'op': 'cancel', 'job_id': job, 'project_path': server.tree('a/w1')}
        )

        assert (answer['cancelled'], answer['job_status']) == (False, 'success')
        rows = [row for row in server.daemon._interaction_audit.read_all() if row.get('op') == 'cancel']
        assert [(row['job_id'], row['project_root']) for row in rows] == [(job, server.tree('a/w1'))]

    server.run(scenario)


@pytest.mark.parametrize('ended_by', ['a-cancel', 'itself'])
def test_a_cancelled_build_adds_nothing_to_the_learned_times(site, ended_by):
    """Only a build that ended by itself is a sample of how long it takes."""
    site.start()
    job = site.submit('one:held')
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the build to run')
    # A build of less than a second is no sample, so both builds last longer than that.
    since = time.monotonic()
    poll_until(lambda: time.monotonic() - since > 2.2, timeout_seconds=10, description='the build to have run a while')

    if ended_by == 'a-cancel':
        _cancel(job, site.tree)
    else:
        site.release('one')
    poll_until(lambda: site.settled(job), timeout_seconds=20, description='the build to end')

    learned = marshalld.BuildHistory().estimate(NOTATION, str(site.tree), 'one:held')
    assert (learned is None) is (ended_by == 'a-cancel')
