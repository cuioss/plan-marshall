#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A wait whose job stays with a server that does not answer says so, and why.

The two daemon seams of the client (``_handshake`` and ``_call_daemon``) are replaced; no
socket is opened. The process that has the job is this one.
"""

from __future__ import annotations

import copy
import os
import time
from pathlib import Path
from typing import Any

import _build_server_handover as handover
import _ledger_core as ledger_core
import pytest
from _build_directory_state import process_identity

from conftest import load_script_module, parse_ns

_BUNDLE = 'plan-marshall'
_SKILL = 'build-server-client'
_SCRIPT = 'build_server.py'

client = load_script_module(_BUNDLE, _SKILL, _SCRIPT, register=False)

_WAIT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'wait', '--job-id', 'job-1', register=False)


@pytest.fixture(autouse=True)
def _own_home(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    monkeypatch.setattr(ledger_core, 'resolve_ledger_path', lambda: Path(tmp_path) / 'change-ledger.jsonl')
    monkeypatch.setattr(client, '_audit_log', lambda *_a, **_k: None)
    monkeypatch.setattr(client, 'HANDOVER_RETRY_SECONDS', 0.02)
    handover.handover_path().parent.mkdir(mode=0o700, parents=True)


def _wait() -> dict[str, Any]:
    args = copy.copy(_WAIT_ARGS)
    args.bound = 0.1
    result: dict[str, Any] = client.run_wait(args)
    return result


@pytest.mark.parametrize(
    ('reason', 'remedy'),
    [
        ('version_mismatch', 'manage_build_server upgrade'),
        ('impostor_socket', 'manage_build_server status'),
        ('unreachable', 'manage_build_server status'),
        ('socket_absent', 'manage_build_server status'),
    ],
)
def test_a_wait_says_why_the_server_that_has_the_job_did_not_answer(monkeypatch, reason, remedy):
    """The job may have ended there long ago, so a plain ``queued`` would be asked for without end."""
    handover.note_taken_jobs(process_identity(os.getpid()), ['job-1'])
    monkeypatch.setattr(client, '_handshake', lambda _path: (None, reason))

    result = _wait()

    assert (result['status'], result['job_status'], result['job_id']) == ('success', 'queued', 'job-1')
    assert result['unanswered'] == reason
    assert reason in result['message'] and remedy in result['message']


@pytest.mark.parametrize('answers', [True, False], ids=['the-server-answers', 'the-change-is-still-announced'])
def test_a_wait_for_a_job_that_is_only_queued_names_no_trouble(monkeypatch, answers):
    """Nothing is wrong with a server that has not started the job, or with one that is starting."""
    if not answers:
        server = process_identity(os.getpid())
        handover.write_handover({'state': handover.STATE_TAKEN, 'written_epoch': time.time(), 'server': server})
    monkeypatch.setattr(client, '_handshake', lambda _path: ({}, None) if answers else (None, 'socket_absent'))
    monkeypatch.setattr(client, '_call_daemon', lambda _request, *, timeout: {'status': 'queued', 'job_id': 'job-1'})

    result = _wait()

    assert (result['status'], result['job_status']) == ('success', 'queued')
    assert 'unanswered' not in result and 'message' not in result
