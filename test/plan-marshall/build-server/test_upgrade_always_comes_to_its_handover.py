#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A pending upgrade ends in a handover whatever waits, and the handover is announced until the next server serves."""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any

import _build_server_handover as handover
import marshalld
import pytest
from _build_daemon_fixtures import Server
from _build_directory_state import process_identity
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


def _ask_handover(server: Server) -> dict[str, Any]:
    return server.answer({'op': 'handover', 'carrier': process_identity(os.getpid())})


def _after(server: Server) -> marshalld.Daemon:
    """Return the next server over the same records, before it does anything."""
    return marshalld.Daemon(
        scheduler=Scheduler(max_slots=1), journal=Journal(), log_dir=server.home / 'job-logs', poll_interval=0.01
    )


@pytest.mark.parametrize(
    ('kept_alone', 'older_alone'),
    [(True, False), (False, True), (False, False)],
    ids=['the-kept-job-runs-alone', 'the-other-job-runs-alone', 'control-neither-runs-alone'],
)
def test_a_kept_job_holds_back_no_job_the_upgrade_waits_for(server, kept_alone, older_alone):
    """The job of an older client runs here before the exit, also when an earlier kept job may not start."""

    async def scenario(server):
        flags = {True: ('--no-parallel',), False: ()}
        running = await server.submit('a/w1', waits_through=True)
        kept = await server.submit('b/w1', *flags[kept_alone], waits_through=True)
        older = await server.submit('c/w1', *flags[older_alone])
        assert (await server.upgrade())['waits_for'] == [running, older]

        await server.finish('a/w1')

        assert server.job_env == [running, older]
        await server.finish('c/w1')
        assert _ask_handover(server)['handed_over'] == [kept]

    server.run(scenario, slots=1)


@pytest.mark.parametrize('pending', [True, False], ids=['an-upgrade-is-pending', 'control-no-upgrade'])
def test_a_build_outside_the_server_that_waits_for_a_kept_job_does_not_stop_the_upgrade(server, pending):
    """It waits for the kept job and the older client's job for it: only a running build may hold that job back."""

    async def scenario(server):
        running = await server.submit('a/w1', waits_through=True)
        kept = await server.submit('b/w1', waits_through=True)
        assert not server.in_process('d/w1', alone=True)
        older = await server.submit('c/w1')
        if pending:
            await server.upgrade()

        await server.finish('a/w1')

        assert server.job_env == [running, older if pending else kept]

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    ('running_alone', 'later_alone'),
    [(False, True), (True, False), (False, False)],
    ids=['the-later-job-runs-alone', 'the-running-job-runs-alone', 'control-neither-runs-alone'],
)
def test_a_running_job_keeps_the_run_alone_rule_while_an_upgrade_is_pending(server, running_alone, later_alone):
    """Only a queued job is kept for the next server; a running one still counts as a build."""

    async def scenario(server):
        flags = {True: ('--no-parallel',), False: ()}
        running = await server.submit('a/w1', *flags[running_alone], waits_through=True)
        await server.upgrade()
        later = await server.submit('c/w1', *flags[later_alone])
        held_back = running_alone or later_alone
        assert (await server.status(later))['status'] == ('queued' if held_back else 'running')

        await server.finish('a/w1')

        assert server.job_env == [running, later]

    server.run(scenario)


@pytest.mark.parametrize('stopping', [True, False], ids=['it-is-told-to-stop', 'control-it-is-not'])
def test_a_server_that_is_told_to_stop_hands_nothing_over(server, stopping):
    """``stop`` and ``drain`` end the queue; no handover may bring a new server up after them."""

    async def scenario(server):
        assert server.in_process('a/w1')
        queued = await server.submit('a/w1', waits_through=True)
        await server.upgrade()
        if stopping:
            server.daemon.stop_admitting()

        answer = _ask_handover(server)

        if stopping:
            assert (answer['status'], answer['reason']) == ('refused', 'daemon_stopping')
            assert not handover.handover_path().exists()
        else:
            assert answer['handed_over'] == [queued]

    server.run(scenario)


def test_the_same_process_gets_the_same_answer_when_it_asks_for_the_handover_again(server):
    """Its first answer may be lost on the way; the queue is written once."""

    async def scenario(server):
        assert server.in_process('a/w1')
        queued = await server.submit('a/w1', waits_through=True)
        await server.upgrade()

        first = _ask_handover(server)
        written = handover.read_handover()

        assert _ask_handover(server) == first == {'status': 'ok', 'handed_over': [queued]}
        assert handover.read_handover() == written

    server.run(scenario)


@pytest.mark.parametrize(
    ('asked', 'refusal'),
    [
        ({'op': 'upgrade'}, 'invalid_carrier'),
        ({'op': 'upgrade', 'carrier': {'pid': 'x'}}, 'invalid_carrier'),
        ({'op': 'upgrade', 'carrier': None, 'server_pid': 1}, 'other_server'),
        ({'op': 'handover', 'carrier': None}, 'upgrade_not_pending'),
        ({'op': 'upgrade', 'carrier': None, 'server_pid': None}, ''),
    ],
    ids=[
        'an-upgrade-nobody-carries',
        'an-upgrade-of-a-carrier-without-a-pid',
        'an-upgrade-meant-for-another-server',
        'a-handover-without-an-upgrade',
        'control-an-upgrade-of-this-server',
    ],
)
def test_a_refused_request_makes_no_upgrade_pending(server, asked, refusal):
    """Each refusal has its own name, and the server goes on as if it had not been asked."""

    async def scenario(server):
        assert server.in_process('a/w1')
        await server.submit('a/w1', waits_through=True)
        me = {'carrier': process_identity(os.getpid()), 'server_pid': os.getpid()}

        answer = server.answer({name: me[name] if value is None else value for name, value in asked.items()})

        assert (answer.get('reason') or answer.get('error') or '') == refusal
        assert server.answer({'op': 'ping'})['upgrade'] == ('none' if refusal else 'pending')
        assert not handover.handover_path().exists()

    server.run(scenario)


@pytest.mark.parametrize('in_place', [True, False], ids=['after-the-file-is-there', 'before-it-is-there'])
def test_a_handover_that_fails_leaves_no_file_a_server_could_take(server, monkeypatch, in_place):
    """The server keeps its queue, so nothing may announce or offer it."""
    write = handover.write_handover

    def fail(payload: dict[str, Any]) -> None:
        if in_place:
            write(payload)
        raise OSError('disk full')

    monkeypatch.setattr(marshalld, 'write_handover', fail)

    async def scenario(server):
        assert server.in_process('a/w1')
        await server.submit('a/w1', waits_through=True)
        await server.upgrade()

        assert _ask_handover(server)['reason'] == 'handover_not_written'

        assert not handover.handover_path().exists()
        assert handover.announced_until() is None

    server.run(scenario)


@pytest.mark.parametrize('version', ['', 'another'], ids=['it-takes-the-queue', 'the-handover-is-void-for-it'])
def test_the_change_of_servers_is_announced_until_the_new_one_serves(server, version):
    """A client that finds no socket while the new server starts still reads that one is coming."""

    async def scenario(server):
        assert server.in_process('a/w1')
        queued = await server.submit('a/w1', waits_through=True)
        await server.upgrade()
        _ask_handover(server)
        if version:
            handover.write_handover({**(handover.read_handover() or {}), 'version': version})
        until = handover.announced_until()

        taken = _after(server)._take_handover()

        assert taken == (set() if version else {queued})
        assert until is not None and handover.announced_until() == until

    server.run(scenario)


def test_a_handover_that_cannot_be_marked_as_taken_is_void(server, monkeypatch):
    """A second start could take the same jobs, so nobody builds them here and their sessions do it."""

    async def scenario(server):
        assert server.in_process('a/w1')
        queued = await server.submit('a/w1', waits_through=True)
        await server.upgrade()
        _ask_handover(server)

        def fail(_payload: dict[str, Any]) -> None:
            raise OSError('disk full')

        monkeypatch.setattr(handover, 'write_handover', fail)
        daemon = _after(server)

        assert daemon._take_handover() == set()

        record = daemon._journal.get(queued)
        assert record is not None
        assert (record['status'], record['result']['reason']) == ('killed', 'handover_void')
        assert _after(server)._take_handover() == set()

    server.run(scenario)


def test_a_server_that_starts_removes_the_handover_once_it_serves(server):
    """The file of a queue that was taken is announced for no session of a server that answers."""

    async def scenario(server):
        assert server.in_process('a/w1')
        await server.submit('a/w1', waits_through=True)
        await server.upgrade()
        _ask_handover(server)
        daemon = _after(server)
        daemon._take_handover()

        daemon._end_handover()

        assert not handover.handover_path().exists()

    server.run(scenario)


@pytest.mark.parametrize('cancelled', [True, False], ids=['it-was-cancelled', 'control-it-was-not'])
def test_a_build_that_exits_while_it_is_cancelled_ends_as_cancelled(server, cancelled):
    """The caller was told that the build was cancelled, so its session must not read another result."""

    async def scenario(server):
        job = await server.submit('a/w1')
        if cancelled:
            request = {'op': 'cancel', 'job_id': job, 'project_path': server.tree('a/w1')}
            assert server.answer(request)['cancelled'] is True

        await server.finish('a/w1')

        answer = await server.status(job)
        assert (answer['status'], answer.get('reason')) == (('killed', 'cancelled') if cancelled else ('success', None))

    server.run(scenario)


@pytest.mark.parametrize(
    ('stated', 'cancelled', 'read'),
    [('', True, 'cancelled'), ('daemon_shutdown', True, 'daemon_shutdown'), ('', False, None)],
    ids=['killed-from-outside', 'ended-by-the-shutdown', 'control-killed-and-not-cancelled'],
)
def test_a_killed_build_names_the_cancel_unless_another_reason_is_stated(server, monkeypatch, stated, cancelled, read):
    async def scenario(server):
        ended = asyncio.Event()

        async def run_job(*_args, **_kwargs):
            await ended.wait()
            return {'status': 'killed', 'exit_code': -1, **({'reason': stated} if stated else {})}

        monkeypatch.setattr(marshalld, 'run_job', run_job)
        job = await server.submit('a/w1')
        if cancelled:
            request = {'op': 'cancel', 'job_id': job, 'project_path': server.tree('a/w1')}
            assert server.answer(request)['cancelled'] is True

        ended.set()
        await asyncio.sleep(0.05)

        answer = await server.status(job)
        assert (answer['status'], answer.get('reason')) == ('killed', read)

    server.run(scenario)


@pytest.mark.parametrize('handed_over', [True, False], ids=['after-the-handover', 'control-before-it'])
def test_a_cancel_between_the_two_servers_is_sent_to_the_next_one(server, handed_over):
    """The old server no longer has the job, so it says that the servers change and ends nothing."""

    async def scenario(server):
        assert server.in_process('a/w1')
        queued = await server.submit('a/w1', waits_through=True)
        await server.upgrade()
        if handed_over:
            _ask_handover(server)

        answer = server.answer({'op': 'cancel', 'job_id': queued, 'project_path': server.tree('a/w1')})

        record = server.daemon._journal.get(queued)
        assert record is not None
        if handed_over:
            assert (answer['status'], answer['reason'], answer['handover']) == ('refused', 'server_changing', True)
            assert record['status'] == 'queued'
        else:
            assert (answer['cancelled'], record['status']) == (True, 'killed')

    server.run(scenario)


def test_the_audit_names_the_job_of_a_cancel(server):
    async def scenario(server):
        job = await server.submit('a/w1')

        server.answer({'op': 'cancel', 'job_id': job, 'project_path': server.tree('a/w1')})

        log = (marshalld.daemon_dir() / 'interaction-audit.log').read_text(encoding='utf-8')
        lines = [json.loads(line) for line in log.splitlines()]
        assert [line['job_id'] for line in lines if line.get('op') == 'cancel'] == [job]

    server.run(scenario)
