#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Whatever happens to the server, the build of a session runs once: on a server or in process.

A real server under its own home, and sessions that use the real client. A session does
what the build wrapper does: preflight, submit and wait, and a build of its own when one of
them sends it back. Each build counts its starts.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from argparse import Namespace
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import _build_server_handover as handover
import _ledger_core as ledger_core
import marshalld
import pytest
from _build_directory_state import process_identity
from _build_server_protocol import LIVE_STATUSES
from _machine_config import write_max_slots
from _poll_until import poll_until
from _real_server import NOTATION, Site, control

from conftest import load_script_module

client = load_script_module('plan-marshall', 'build-server-client', 'build_server.py', register=False)


@pytest.fixture
def site(monkeypatch):
    """A server that runs one build at a time, and a client that writes nothing outside the home."""
    site = Site(monkeypatch)
    write_max_slots(1)
    monkeypatch.setattr(ledger_core, 'resolve_ledger_path', lambda: site.home / 'change-ledger.jsonl')
    monkeypatch.setattr(client, 'compute_worktree_sha', lambda _path: 'test-sha')
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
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


def _session(tree: Path, name: str) -> str:
    """Build ``name`` as a session does; return ``server``, or why the session built in process."""
    root = str(tree)
    ready = client.run_preflight(Namespace(project_path=root))
    if ready['preflight'] != 'ready':
        return _in_process(tree, name, ready.get('reason', ready['preflight']))
    submitted = client.run_submit(
        Namespace(
            command=json.dumps(['python3', *_command(tree, name)]),
            exec_path=root,
            project_path=root,
            plan_id=f'plan-{name.partition(":")[0]}',
            timeout=None,
        )
    )
    if submitted['status'] != 'success':
        return _in_process(tree, name, submitted['reason'])
    return _wait_for(tree, name, submitted['job_id'])


def _command(tree: Path, name: str) -> list[str]:
    return [f'{tree}/.plan/execute-script.py', NOTATION, 'run', '--command-args', name]


def _in_process(tree: Path, name: str, reason: str) -> str:
    subprocess.run([sys.executable, *_command(tree, name)], check=True, timeout=30)
    return reason


def _wait_for(tree: Path, name: str, job_id: str) -> str:
    """Wait for the job of a session, and build in process when the client sends the session back."""
    while True:
        waited = client.run_wait(Namespace(job_id=job_id, plan_id=None, bound=2))
        if waited['status'] != 'success':
            return _in_process(tree, name, waited['reason'])
        if waited['job_status'] not in LIVE_STATUSES:
            return 'server' if waited['job_status'] == 'success' else str(waited)


def _queued(site: Site) -> int:
    return int(site.request({'op': 'ping'}).get('queued', 0))


def _leave(site: Site, server: int) -> None:
    """Let the server hand its queue over and exit, with this test as the process that carries the upgrade out."""
    me = process_identity(os.getpid())
    assert site.request({'op': 'upgrade', 'carrier': me})['status'] == 'pending'
    site.release('one')
    poll_until(
        lambda: site.request({'op': 'handover', 'carrier': me}).get('status') == 'ok',
        timeout_seconds=20,
        description='the server to hand its queue over',
    )
    poll_until(lambda: not marshalld.pid_alive(server), timeout_seconds=20, description='the old server to exit')


@pytest.mark.parametrize('comes', [True, False], ids=['a-new-server-comes', 'no-server-comes'])
def test_every_session_of_a_changed_server_gets_its_build_once(site, sessions, monkeypatch, comes):
    """Two sessions wait for queued builds and one starts its build between the two servers.

    The new server runs all three. When none comes, each session builds in process, and a
    server that is started later runs none of them.
    """
    monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 60.0)
    asking: set[int] = set()
    handshake = client._handshake

    def noted(path: Path) -> Any:
        asking.add(threading.get_ident())
        return handshake(path)

    monkeypatch.setattr(client, '_handshake', noted)
    trees = [site.add_tree(name) for name in ('a', 'b', 'c')]
    old = site.start()
    site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the first build to run')
    waiting = [sessions.submit(_session, trees[0], 'two:brief'), sessions.submit(_session, trees[1], 'three:brief')]
    poll_until(lambda: _queued(site) == 2, timeout_seconds=20, description='both builds to be queued')
    _leave(site, old)

    asking.clear()
    between = sessions.submit(_session, trees[2], 'four:brief')

    if comes:
        site.start()
    else:
        poll_until(lambda: len(asking) == 3, timeout_seconds=20, description='every session to look for the new server')
        monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', 0.0)
    fates = [session.result(timeout=60) for session in (*waiting, between)]
    if not comes:
        # The sessions' wait is ended above and the server's own limit is not: age the file past it.
        written = handover.read_handover()
        assert written is not None
        handover.write_handover({**written, 'written_epoch': written['written_epoch'] - 3600})
        site.start()
        poll_until(lambda: _queued(site) == 0, timeout_seconds=20, description='the late server to have no queue')
    assert fates == ['server' if comes else 'handover_void'] * 3
    assert [site.runs(name) for name in ('two', 'three', 'four')] == [1, 1, 1]


@pytest.mark.parametrize('damaged', [True, False], ids=['the-handover-is-cut-off', 'control-it-is-whole'])
def test_the_build_of_an_unreadable_handover_runs_once(site, damaged):
    """The new server cannot read whose jobs it has, so the session that asks for its job builds it."""
    old = site.start()
    site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the first build to run')
    job = site.submit('two:brief', waits_through=True)
    _leave(site, old)
    if damaged:
        written = handover.handover_path().read_text(encoding='utf-8')
        handover.handover_path().write_text(written[:40], encoding='utf-8')
    site.start()

    fate = _wait_for(site.tree, 'two:brief', job)

    assert (fate, site.runs('two')) == ('handover_void' if damaged else 'server', 1)
    void = [line.get('reason') for line in site.daemon_log() if line['event'] == 'handover_void']
    assert void == (['unreadable'] if damaged else [])


@pytest.mark.parametrize('stored', [False, True], ids=['its-record-cannot-be-written', 'control-it-can'])
def test_a_submit_whose_record_cannot_be_written_is_built_once_by_its_session(site, stored):
    """The server refuses it and keeps nothing of it; the session builds."""
    site.start()
    journal = marshalld.daemon_dir() / 'journal'
    if not stored:
        # A file in the place of the directory refuses the write to every user, root included.
        if journal.exists():
            journal.rename(journal.with_name('journal-aside'))
        journal.write_text('', encoding='utf-8')

    fate = _session(site.tree, 'two:brief')

    assert fate == ('server' if stored else 'job_record_not_stored')
    ping = site.request({'op': 'ping'})
    assert (site.runs('two'), ping['in_flight'], ping['queued']) == (1, 0, 0)
    assert control.marshalld.pid_alive(ping['pid'])
