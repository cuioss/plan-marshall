#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A client whose request finds no server waits for an announced new one, and only then.

The home is the test's own, so no socket exists and the real handshake answers
``socket_absent``. Where a server is needed, the two daemon seams of the client
(``_handshake`` and ``_call_daemon``) are replaced; no socket is opened.
"""

from __future__ import annotations

import copy
import json
import time
from argparse import Namespace
from pathlib import Path
from typing import Any

import _build_server_handover as handover
import _ledger_core as ledger_core
import pytest

from conftest import load_script_module, parse_ns

_BUNDLE = 'plan-marshall'
_SKILL = 'build-server-client'
_SCRIPT = 'build_server.py'

client = load_script_module(_BUNDLE, _SKILL, _SCRIPT, register=False)

_SUBMIT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'submit', '--command', '[]', register=False)
_WAIT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'wait', '--job-id', 'job-1', register=False)
_COMMAND = json.dumps(
    ['python3', '/tree/.plan/execute-script.py', 'plan-marshall:build-pyproject:pyproject_build', 'run']
)
_ANNOUNCED_SECONDS = 0.6
_QUEUED = {'status': 'queued', 'job_id': 'job-1'}
_LEAVING = {'status': 'refused', 'reason': handover.REFUSE_HANDOVER, handover.HANDOVER_SUBMIT_FLAG: True}


@pytest.fixture(autouse=True)
def _own_home(tmp_path, monkeypatch) -> None:
    """Keep the socket, the handover and the ledger in the test's own directory, and the waits short."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    monkeypatch.setattr(ledger_core, 'resolve_ledger_path', lambda: Path(tmp_path) / 'change-ledger.jsonl')
    monkeypatch.setattr(client, 'compute_worktree_sha', lambda _path: 'test-sha')
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
    monkeypatch.setattr(client, 'HANDOVER_RETRY_SECONDS', 0.05)
    monkeypatch.setattr(handover, 'HANDOVER_WAIT_SECONDS', _ANNOUNCED_SECONDS)


def _announce() -> None:
    """Write the handover a leaving server writes, as of now."""
    handover.handover_path().parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    handover.write_handover({'state': handover.STATE_HANDED_OVER, 'written_epoch': time.time()})


def _submit(tmp_path: Path) -> dict[str, Any]:
    args: Namespace = copy.copy(_SUBMIT_ARGS)
    args.command = _COMMAND
    args.project_path = str(tmp_path)
    result: dict[str, Any] = client.run_submit(args)
    return result


def _wait() -> dict[str, Any]:
    result: dict[str, Any] = client.run_wait(copy.copy(_WAIT_ARGS))
    return result


def _server_after(monkeypatch, answers: list[dict[str, Any] | None]) -> list[dict[str, Any]]:
    """Serve one answer per try, in order; ``None`` is a try that finds no server. Returns the requests sent."""
    pending = list(answers)
    sent: list[dict[str, Any]] = []
    state: dict[str, Any] = {}

    def handshake(_path: Path) -> tuple[dict[str, Any] | None, str | None]:
        state['answer'] = pending.pop(0) if pending else None
        return ({'status': 'ok'}, None) if state['answer'] is not None else (None, 'socket_absent')

    def call(request: dict[str, Any], *, timeout: float) -> dict[str, Any]:
        sent.append(request)
        answer: dict[str, Any] = state['answer']
        return answer

    monkeypatch.setattr(client, '_handshake', handshake)
    monkeypatch.setattr(client, '_call_daemon', call)
    return sent


def test_a_submit_without_an_announced_server_falls_back_at_once(tmp_path):
    """CONTROL: a server that is only down costs the session no time and is a degraded build."""
    began = time.monotonic()

    result = _submit(tmp_path)

    assert (result['status'], result['reason'], result['fallback']) == ('degraded', 'socket_absent', 'in_process')
    assert time.monotonic() - began < _ANNOUNCED_SECONDS / 2


@pytest.mark.parametrize('verb', ['submit', 'wait'])
def test_a_request_waits_for_the_announced_server_and_then_builds_in_process(tmp_path, verb):
    """No server came in the announced time: the session builds itself, and no server is called down."""
    _announce()
    began = time.monotonic()

    result = _submit(tmp_path) if verb == 'submit' else _wait()

    assert (result['status'], result['reason'], result['fallback']) == ('degraded', 'handover_void', 'in_process')
    assert time.monotonic() - began >= _ANNOUNCED_SECONDS / 2


def test_a_submit_goes_to_the_new_server_as_soon_as_it_answers(tmp_path, monkeypatch):
    """Two tries find no server and the third finds the new one: the job is queued there once."""
    _announce()
    sent = _server_after(monkeypatch, [None, None, _QUEUED])

    result = _submit(tmp_path)

    assert (result['status'], result['job_status'], result['job_id']) == ('success', 'queued', 'job-1')
    assert [request['op'] for request in sent] == ['submit']
    assert sent[0][handover.HANDOVER_SUBMIT_FLAG] is True


def test_a_submit_the_leaving_server_refuses_is_sent_again_to_the_new_one(tmp_path, monkeypatch):
    """The old server still answers between its handover and its exit; its refusal is not the result."""
    _announce()
    sent = _server_after(monkeypatch, [_LEAVING, None, _QUEUED])

    result = _submit(tmp_path)

    assert (result['status'], result['job_id']) == ('success', 'job-1')
    assert len(sent) == 2


def test_the_refusal_of_a_leaving_server_stands_when_nothing_is_announced(tmp_path, monkeypatch):
    """CONTROL: without an announced handover the same answer is given back and nothing is tried twice."""
    sent = _server_after(monkeypatch, [_LEAVING, _QUEUED])

    result = _submit(tmp_path)

    assert (result['status'], result['reason']) == ('refused', handover.REFUSE_HANDOVER)
    assert len(sent) == 1


def test_a_handover_whose_time_has_passed_is_no_announcement(tmp_path):
    """CONTROL: an old handover file makes no session wait."""
    _announce()
    written = handover.read_handover()
    assert written is not None
    handover.write_handover({**written, 'written_epoch': written['written_epoch'] - 3600})

    result = _submit(tmp_path)

    assert (result['status'], result['reason']) == ('degraded', 'socket_absent')
