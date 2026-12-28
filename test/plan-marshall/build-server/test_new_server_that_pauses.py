#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A session never builds a job that a living server has said it builds, however long that one pauses.

The handover is the one a new server leaves between its claim and its first answer. The two
daemon seams of the client (``_handshake`` and ``_call_daemon``) are replaced; no socket is
opened. The process that claimed the jobs is this one, or one that does not exist.
"""

from __future__ import annotations

import copy
import os
import time
from pathlib import Path
from typing import Any

import _build_execute_factory as factory
import _build_server_handover as handover
import _ledger_core as ledger_core
import pytest
from _build_directory_state import process_identity
from _build_execute import CaptureStrategy
from _build_extension_fixtures import execute_config
from _build_server_protocol import MARSHALLD_JOB_ENV
from _build_server_registry import register_project

from conftest import load_script_module, parse_ns

_BUNDLE = 'plan-marshall'
_SKILL = 'build-server-client'
_SCRIPT = 'build_server.py'

client = load_script_module(_BUNDLE, _SKILL, _SCRIPT, register=False)

_WAIT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'wait', '--job-id', 'job-1', '--bound', '1', register=False)
_READY = {'status': 'ok'}
_QUEUED = {'status': 'queued', 'job_id': 'job-1'}
_ENDED = {'status': 'success', 'job_id': 'job-1', 'exit_code': 0, 'duration_seconds': 1, 'log_file': ''}

_LIVES = pytest.mark.parametrize('lives', [True, False], ids=['it-lives', 'control-it-is-gone'])


@pytest.fixture(autouse=True)
def _own_home(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    monkeypatch.setattr(ledger_core, 'resolve_ledger_path', lambda: Path(tmp_path) / 'change-ledger.jsonl')
    monkeypatch.setattr(client, 'compute_worktree_sha', lambda _path: 'test-sha')
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
    monkeypatch.setattr(client, 'HANDOVER_RETRY_SECONDS', 0.05)


def _claimed(*, lives: bool) -> None:
    """Write the handover of a server that has said that it builds the jobs, long after it was written."""
    handover.handover_path().parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    server = process_identity(os.getpid()) if lives else {'pid': 0}
    handover.write_handover(
        {'state': handover.STATE_SERVED, 'written_epoch': time.time() - 3600, 'server': server},
    )


def _server_answers(monkeypatch, *answers: dict[str, Any] | None) -> None:
    """Serve one answer per try, in order; ``None``, and every try after the last, finds no server."""
    pending = list(answers)
    state: dict[str, Any] = {}

    def handshake(_path: Path) -> tuple[dict[str, Any] | None, str | None]:
        state['answer'] = pending.pop(0) if pending else None
        return (_READY, None) if state['answer'] is not None else (None, 'socket_absent')

    monkeypatch.setattr(client, '_handshake', handshake)
    monkeypatch.setattr(client, '_call_daemon', lambda _request, *, timeout: state['answer'])


def _wait() -> dict[str, Any]:
    result: dict[str, Any] = client.run_wait(copy.copy(_WAIT_ARGS))
    return result


@_LIVES
def test_a_session_asks_on_until_the_server_answers_or_is_gone(monkeypatch, lives):
    """Its waiting time is over, but the job is the server's."""
    _claimed(lives=lives)
    _server_answers(monkeypatch, None, None, None, _ENDED)

    result = _wait()

    assert (result['status'], result.get('reason')) == (('success', None) if lives else ('degraded', 'handover_void'))


@_LIVES
def test_a_wait_that_ends_during_the_pause_says_that_the_job_is_queued(monkeypatch, lives):
    """The session asks again and gets the result once the server goes on; it is not told to build."""
    _claimed(lives=lives)
    _server_answers(monkeypatch)

    result = _wait()

    if not lives:
        assert (result['status'], result['reason']) == ('degraded', 'handover_void')
        return
    assert (result['status'], result['job_status'], result['job_id']) == ('success', 'queued', 'job-1')
    _server_answers(monkeypatch, _ENDED)
    assert (_wait()['job_status'], (handover.read_handover() or {})['state']) == ('success', handover.STATE_SERVED)


@_LIVES
def test_a_routed_build_is_handed_back_and_not_built_during_the_pause(tmp_path, monkeypatch, lives):
    """The build wrapper returns the job to wait for; only without the server does it build in process."""
    monkeypatch.delenv(MARSHALLD_JOB_ENV, raising=False)
    monkeypatch.setattr(factory, '_load_build_server', lambda: client)
    monkeypatch.setattr(factory, '_DAEMON_WAIT_BOUND_SECONDS', 1)
    register_project(str(tmp_path), worktree_containers=[], notation_allowlist=[])
    _claimed(lives=lives)
    _server_answers(monkeypatch, _READY, _QUEUED)

    config = execute_config(factory, CaptureStrategy.TOOL_LOG_FLAG)
    result, reason = factory._route_to_daemon(config, str(tmp_path), 'plan-x')

    if lives:
        assert result is not None
        assert (result['status'], result['job_id'], result['job_status'], reason) == ('running', 'job-1', 'queued', '')
    else:
        assert (result, reason) == (None, 'handover_void')
