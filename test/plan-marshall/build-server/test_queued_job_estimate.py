#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A queued job's live status states when it is expected to start and to end."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import marshalld
import pytest
from _build_server_protocol import make_job_spec
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

NOTATION = 'plan-marshall:build-pyproject:pyproject_build'


def _spec(tree: str, args: str):
    command = ['python3', f'{tree}/.plan/execute-script.py', NOTATION, 'run', '--command-args', args]
    return make_job_spec(command, tree, tree, 'p')


def test_a_queued_job_states_its_expected_start_and_end(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path / 'home'))
    outcome = SimpleNamespace(accepted=True, record={'canonical_root': '/repo-a'})
    monkeypatch.setattr(marshalld, 'read_registry', lambda: {})
    monkeypatch.setattr(marshalld, 'verify_submit', lambda *_a, **_k: outcome)
    tree = str(tmp_path / 'main')

    async def _drive():
        gate = asyncio.Event()
        gate.set()

        async def fake_run_job(_command, _project_path, **_kwargs):
            await gate.wait()
            return {'status': 'success', 'exit_code': 0, 'duration_seconds': 100, 'log_file': ''}

        monkeypatch.setattr(marshalld, 'run_job', fake_run_job)
        daemon = marshalld.Daemon(scheduler=Scheduler(max_slots=2), journal=Journal(), log_dir=tmp_path / 'job-logs')
        for args in ('verify', 'compile'):
            await daemon.handle_request({'op': 'submit', 'job': _spec(tree, args).to_dict()})
            await asyncio.gather(*list(daemon._tasks.values()))
        gate.clear()
        await daemon.handle_request({'op': 'submit', 'job': _spec(tree, 'verify').to_dict()})
        queued = await daemon.handle_request({'op': 'submit', 'job': _spec(tree, 'compile').to_dict()})
        waited = await daemon.handle_request({'op': 'wait', 'job_id': queued['job_id'], 'bound': 0})
        gate.set()
        while daemon._tasks:
            await asyncio.gather(*list(daemon._tasks.values()))
        return waited

    waited = asyncio.run(_drive())

    assert waited['status'] == 'queued'
    assert waited['expected_start_seconds'] == pytest.approx(100, abs=2)
    assert waited['expected_end_seconds'] == pytest.approx(200, abs=2)
