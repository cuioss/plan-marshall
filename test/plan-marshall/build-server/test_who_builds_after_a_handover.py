#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A handed-over job is built once: by the new server, or by the session that gave the wait up.

Both say so in the same file, and the first one decides. The new server is run up to the
bind of its socket, which fails here on purpose: everything a start does before it serves
has happened then.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import _build_server_handover as handover
import marshalld
import pytest
from _build_daemon_fixtures import Server
from _build_directory_state import process_identity, record_is_live
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler


class _Bound(Exception):
    """Raised in place of the bind of the socket."""


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


async def _hand_over(server: Server, *names: str) -> list[str]:
    """Queue a job per name behind a build of its directory, and hand them over."""
    jobs = []
    for name in names:
        assert server.in_process(name)
        jobs.append(await server.submit(name, waits_through=True))
    await server.upgrade()
    answer = server.answer({'op': 'handover', 'carrier': process_identity(os.getpid())})
    assert answer['handed_over'] == jobs
    return jobs


async def _start_next(server: Server, monkeypatch) -> tuple[marshalld.Daemon, str]:
    """Start the next server up to its bind; return it and the state of the handover at that moment."""
    daemon = marshalld.Daemon(
        scheduler=Scheduler(max_slots=1), journal=Journal(), log_dir=server.home / 'job-logs', poll_interval=0.01
    )
    states: list[str] = []

    async def bind(*_args: Any, **_kwargs: Any) -> None:
        states.append(str((handover.read_handover() or {}).get('state', '')))
        raise _Bound

    monkeypatch.setattr(marshalld.asyncio, 'start_unix_server', bind)
    with pytest.raises(_Bound):
        await daemon._serve_bound()
    return daemon, states[0]


def _fate(daemon: marshalld.Daemon, job: str) -> tuple[str, str | None]:
    record = daemon._journal.get(job)
    assert record is not None
    return record['status'], (record.get('result') or {}).get('reason')


def _queued(daemon: marshalld.Daemon) -> list[str]:
    return [entry.job_id for entry in daemon._scheduler.queued()]


def _no_time_left(monkeypatch) -> None:
    monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 0.0)


@pytest.mark.parametrize('given_up', [True, False], ids=['a-session-gave-up-first', 'control-the-server-was-first'])
def test_a_session_that_gave_up_while_the_server_started_keeps_the_job(server, monkeypatch, given_up):
    """The server took the queue in time and served late; the job then ends there and runs in the session."""

    async def scenario(server):
        [job] = await _hand_over(server, 'a/w1')
        replay = Journal.replay_on_restart

        def slow_start(journal: Journal, **kwargs: Any) -> list[str]:
            if given_up:
                _no_time_left(monkeypatch)
                assert handover.give_up_handover()['state'] == handover.STATE_VOID
            return list(replay(journal, **kwargs))

        monkeypatch.setattr(Journal, 'replay_on_restart', slow_start)

        daemon, state = await _start_next(server, monkeypatch)

        if given_up:
            assert (_queued(daemon), _fate(daemon, job)) == ([], ('killed', 'handover_void'))
            return
        assert (_queued(daemon), _fate(daemon, job)) == ([job], ('queued', None))
        _no_time_left(monkeypatch)
        found = handover.give_up_handover()
        assert (state, found['state']) == (handover.STATE_SERVED, handover.STATE_SERVED)
        assert record_is_live(found['server'])

    server.run(scenario)


@pytest.mark.parametrize('full', [True, False], ids=['the-disk-is-full-for-a-moment', 'control-it-is-not'])
def test_a_session_that_cannot_write_that_it_gave_up_leaves_the_job_to_the_server(server, monkeypatch, full):
    """The server took the queue and can write again when it says that it builds the jobs."""

    async def scenario(server):
        [job] = await _hand_over(server, 'a/w1')
        replay = Journal.replay_on_restart
        states: list[str] = []

        def refuse(_payload: dict[str, Any]) -> None:
            raise OSError('disk full')

        def slow_start(journal: Journal, **kwargs: Any) -> list[str]:
            with monkeypatch.context() as moment:
                moment.setattr(handover, 'HANDOVER_WAIT_SECONDS', 0.0)
                if full:
                    moment.setattr(handover, 'write_handover', refuse)
                states.append(handover.give_up_handover()['state'])
            return list(replay(journal, **kwargs))

        monkeypatch.setattr(Journal, 'replay_on_restart', slow_start)

        daemon, _state = await _start_next(server, monkeypatch)

        if full:
            assert (states, _queued(daemon)) == ([handover.STATE_TAKEN], [job])
        else:
            assert (states, _queued(daemon)) == ([handover.STATE_VOID], [])

    server.run(scenario)


@pytest.mark.parametrize('late', [True, False], ids=['its-time-passes-meanwhile', 'control-it-does-not'])
def test_a_server_that_pauses_before_it_takes_the_queue_takes_none_that_is_too_old(server, monkeypatch, late):
    """A session may build the jobs by then without having been able to write it."""

    async def scenario(server):
        [job] = await _hand_over(server, 'a/w1')
        look = marshalld.may_be_taken

        def look_and_pause(payload: dict[str, Any] | None) -> bool:
            found = bool(look(payload))
            if late:
                monkeypatch.setattr(handover, 'HANDOVER_TAKE_SECONDS', -1.0)
            return found

        monkeypatch.setattr(marshalld, 'may_be_taken', look_and_pause)

        daemon, _state = await _start_next(server, monkeypatch)

        assert _fate(daemon, job) == (('killed', 'handover_void') if late else ('queued', None))

    server.run(scenario)


@pytest.mark.parametrize('late', [True, False], ids=['it-pauses-before-it-writes', 'control-it-does-not'])
def test_a_take_that_is_written_too_late_is_none(server, monkeypatch, late):
    """A session that cannot open the lock reads a queue nobody took, too old to be taken, and builds."""

    async def scenario(server):
        [job] = await _hand_over(server, 'a/w1')
        write = handover.write_handover
        states: list[str] = []

        def pause_and_write(payload: dict[str, Any]) -> None:
            if late and payload['state'] == handover.STATE_TAKEN:
                _no_time_left(monkeypatch)
                monkeypatch.setattr(handover, 'HANDOVER_TAKE_SECONDS', -1.0)
                with monkeypatch.context() as moment:
                    moment.setattr(handover, '_LOCK_FILENAME', 'no-such-directory/handover.lock')
                    states.append(handover.give_up_handover()['state'])
            write(payload)

        monkeypatch.setattr(handover, 'write_handover', pause_and_write)

        daemon, _state = await _start_next(server, monkeypatch)

        if late:
            assert (states, _queued(daemon)) == ([handover.STATE_VOID], [])
            assert _fate(daemon, job) == ('killed', 'handover_void')
        else:
            assert (states, _queued(daemon)) == ([], [job])

    server.run(scenario)


def test_a_server_that_cannot_say_that_it_builds_the_jobs_builds_none(server, monkeypatch):
    """A session could still take them, so they end here and their sessions build them."""

    async def scenario(server):
        [job] = await _hand_over(server, 'a/w1')
        write = handover.write_handover

        def fail_the_second_time(payload: dict[str, Any]) -> None:
            if payload['state'] != handover.STATE_TAKEN:
                raise OSError('disk full')
            write(payload)

        monkeypatch.setattr(handover, 'write_handover', fail_the_second_time)

        daemon, _state = await _start_next(server, monkeypatch)

        assert (_queued(daemon), _fate(daemon, job)) == ([], ('killed', 'handover_void'))

    server.run(scenario)


@pytest.mark.parametrize('late', [True, False], ids=['its-time-has-passed', 'control-it-is-announced'])
def test_a_session_gives_up_only_when_the_time_has_passed(server, monkeypatch, late):
    """After it gave up no server takes the jobs any more."""

    async def scenario(server):
        [job] = await _hand_over(server, 'a/w1')
        if late:
            _no_time_left(monkeypatch)

        state = handover.give_up_handover()['state']
        daemon, _state = await _start_next(server, monkeypatch)

        assert state == (handover.STATE_VOID if late else handover.STATE_HANDED_OVER)
        assert _fate(daemon, job) == (('killed', 'handover_void') if late else ('queued', None))

    server.run(scenario)


def test_there_is_nothing_to_give_up_without_a_handover(server):
    assert handover.give_up_handover() == {}
    assert not handover.handover_path().exists()


@pytest.mark.parametrize('fails', [True, False], ids=['the-second-job-fails', 'control-none-fails'])
def test_a_take_that_breaks_off_leaves_no_job_without_an_end_or_a_place(server, monkeypatch, fails):
    """The job that was queued before the fault stays; a session builds every other one itself."""

    async def scenario(server):
        first, second = await _hand_over(server, 'a/w1', 'b/w1')
        restore = marshalld.Daemon._restore_job

        def restore_job(daemon: marshalld.Daemon, job_id: str, *args: Any) -> str:
            if fails and job_id == second:
                raise RuntimeError('a fault of its own')
            return str(restore(daemon, job_id, *args))

        monkeypatch.setattr(marshalld.Daemon, '_restore_job', restore_job)

        daemon, _state = await _start_next(server, monkeypatch)

        assert _fate(daemon, first) == ('queued', None)
        assert _fate(daemon, second) == (('killed', 'handover_void') if fails else ('queued', None))
        assert _queued(daemon) == ([first] if fails else [first, second])

    server.run(scenario)


def test_two_changes_of_the_handover_do_not_cross(server, monkeypatch):
    """The one that comes second reads what the first one wrote, or gives up after a moment."""

    async def scenario(server):
        await _hand_over(server, 'a/w1')
        monkeypatch.setattr(handover, '_LOCK_WAIT_SECONDS', 0.05)
        taker = process_identity(os.getpid())

        with handover._alone():
            assert not await asyncio.to_thread(handover.mark_taken, taker)

        assert handover.mark_taken(taker)
        assert not handover.mark_taken(taker)

    server.run(scenario)
