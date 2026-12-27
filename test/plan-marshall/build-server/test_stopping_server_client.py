#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""What the build wrapper does with the answers of a build server that stops.

A stopping server refuses a submit with the reason ``daemon_stopping`` and ends a job
it already has as ``killed`` with the reason ``daemon_shutdown``. The wrapper builds in
process and records the reason when the server was only preferred, fails with the
reason when the server was required, and hands a job the stop ended to its caller as
``killed`` with that reason.
"""

from __future__ import annotations

import sys
from argparse import Namespace

import _build_execute_factory as factory
import pytest
from _build_execute import CaptureStrategy
from _build_extension_fixtures import execute_config
from _build_server_protocol import MARSHALLD_JOB_ENV

_REFUSED = {'status': 'refused', 'reason': 'daemon_stopping', 'message': 'the build server is stopping'}
_QUEUED = {'status': 'success', 'job_id': 'JOB-1'}


class _Client:
    """A build server client whose server answers a submit with ``submit``."""

    def __init__(self, submit: dict) -> None:
        self._submit = submit

    def run_preflight(self, _args) -> dict:
        return {'status': 'success', 'preflight': 'ready'}

    def run_submit(self, _args) -> dict:
        return dict(self._submit)

    def run_wait(self, _args) -> dict:
        return {'status': 'success', 'job_status': 'success', 'duration_seconds': 1, 'log_file': 'job.log'}


class _Run:
    """One ``cmd_run`` against a scripted server; records how the build was resolved."""

    def __init__(self, monkeypatch, tmp_path, submit: dict) -> None:
        self.resolved: list[tuple] = []
        self.required: list[str] = []
        self.rendered: list[dict] = []
        self._tree = str(tmp_path)
        monkeypatch.delenv(MARSHALLD_JOB_ENV, raising=False)
        monkeypatch.setattr(sys, 'argv', ['pyproject_build.py', 'run', '--command-args', 'verify'])
        monkeypatch.setattr(factory, '_load_build_server', lambda: _Client(submit))
        monkeypatch.setattr(factory, '_record_resolution', lambda *resolved: self.resolved.append(resolved[:3]))
        monkeypatch.setattr(factory, '_emit_daemon_required', self._daemon_required)
        monkeypatch.setattr(factory, '_append_gate_build_row', lambda **_row: None)
        monkeypatch.setattr(factory, 'cmd_run_common', self._render)
        built = {'status': 'success', 'exit_code': 0, 'duration_seconds': 1, 'log_file': '', 'command': 'verify'}
        monkeypatch.setattr(factory, 'execute_direct_base', lambda *_args, **_kwargs: dict(built))
        config = execute_config(factory, CaptureStrategy.STDOUT_REDIRECT, tool_name='python')
        _, self._cmd_run = factory.create_execute_handlers(config, parse_log_fn=lambda *_a: None)

    def _daemon_required(self, _tool, _args, _format, reason, *_rest) -> int:
        self.required.append(reason)
        return 1

    def _render(self, **rendered) -> int:
        self.rendered.append(rendered['result'])
        return 0

    def run(self, mode: str) -> int:
        args = {'command_args': 'verify', 'project_dir': self._tree, 'plan_id': None, 'format': 'toon'}
        code: int = self._cmd_run(Namespace(**args, mode='actionable', timeout=None, execution_mode=mode))
        return code


@pytest.mark.parametrize(
    ('submit', 'resolved'),
    [(_REFUSED, ('auto', 'in_process', 'daemon_stopping')), (_QUEUED, ('auto', 'routed', None))],
    ids=['a-stopping-server', 'control-a-serving-server'],
)
def test_a_build_that_prefers_the_server_runs_in_process_when_the_server_stops(monkeypatch, tmp_path, submit, resolved):
    """In ``auto`` mode a refused submit leads to an in-process build, and the reason is recorded."""
    run = _Run(monkeypatch, tmp_path, submit)

    run.run('auto')

    assert run.resolved == [resolved]
    assert run.required == []
    assert len(run.rendered) == 1


@pytest.mark.parametrize(
    ('submit', 'required', 'resolved'),
    [(_REFUSED, ['daemon_stopping'], []), (_QUEUED, [], [('daemon', 'routed', None)])],
    ids=['a-stopping-server', 'control-a-serving-server'],
)
def test_a_build_that_requires_the_server_fails_with_the_reason_when_the_server_stops(
    monkeypatch, tmp_path, submit, required, resolved
):
    """In ``daemon`` mode a refused submit is an error that names the reason; no build runs in process."""
    run = _Run(monkeypatch, tmp_path, submit)

    code = run.run('daemon')

    assert (run.required, run.resolved) == (required, resolved)
    assert (code != 0) is bool(required)


@pytest.mark.parametrize('reason', ['daemon_shutdown', None], ids=['ended-by-the-stop', 'control-killed-otherwise'])
def test_a_job_the_stopping_server_ended_reaches_the_caller_as_killed_with_the_reason(reason):
    """The reason of a ``killed`` job travels with the result; a kill without one states none."""
    waited = {'status': 'success', 'job_status': 'killed', 'duration_seconds': 3, 'log_file': 'job.log'}
    if reason:
        waited['reason'] = reason

    result = factory._daemon_result_to_direct(waited, 'the command', 'python:verify')

    assert (result['status'], result.get('reason')) == ('killed', reason)
