#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The queue facts in what the build wrapper prints, as TOON and as JSON, on both routes."""

from __future__ import annotations

import json
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

import _build_execute_factory as factory
import pytest
from _build_execute import CaptureStrategy
from _build_extension_fixtures import execute_config
from _build_server_protocol import MARSHALLD_JOB_ENV
from toon_parser import parse_toon

from conftest import parse_ns

_FORMATS = pytest.mark.parametrize('output_format', ['toon', 'json'])
_FLAG = pytest.mark.parametrize(('flags', 'alone'), [(['--no-parallel'], True), ([], False)], ids=['flagged', 'control'])

#: What a queued job's wait reply states about its place in the queue.
_VIEW = {
    'no_parallel': False,
    'waiting_on': 'JOB-A',
    'waiting_reason': 'no_parallel',
    'overdue': False,
    'eta': 'n/a',
    'expected_start_seconds': 60,
    'expected_start_at': '2030-01-01 10:01:00',
    'expected_end_seconds': 160,
    'expected_end_at': '2030-01-01 10:02:40',
    'latest_end_seconds': 1860,
    'latest_end_at': '2030-01-01 10:31:00',
}


class _Client:
    """A build client whose job answers every wait with one reply."""

    def __init__(self, waited: dict[str, Any]) -> None:
        self._waited = waited

    def run_preflight(self, _args):
        return {'preflight': 'ready'}

    def run_submit(self, _args):
        return {'status': 'success', 'job_id': 'JOB-1', **_VIEW}

    def run_wait(self, _args):
        return {'status': 'success', **self._waited}


@pytest.fixture
def printed(monkeypatch, capsys, tmp_path):
    """Return a function that runs one build through ``cmd_run`` and returns what it prints."""
    monkeypatch.delenv(MARSHALLD_JOB_ENV, raising=False)
    monkeypatch.setattr(factory, '_append_gate_build_row', lambda **_kwargs: None)
    monkeypatch.setattr(factory, '_record_resolution', lambda *_args: None)

    def run(output_format: str, flags: list[str], waited: dict[str, Any] | None = None) -> dict[str, Any]:
        argv = ['run', '--command-args', 'verify', '--format', output_format, *flags]
        args = parse_ns('plan-marshall', 'build-pyproject', 'pyproject_build.py', *argv, register=False)
        args.project_dir = str(tmp_path)
        if waited is None:
            args.execution_mode = 'in_process'
        monkeypatch.setattr(factory, '_load_build_server', lambda: _Client(waited or {}))
        config = execute_config(factory, CaptureStrategy.STDOUT_REDIRECT, tool_name='python')
        _, cmd_run = factory.create_execute_handlers(config, parse_log_fn=lambda *_args: ([], None, 'SUCCESS'))
        cmd_run(args)
        out = capsys.readouterr().out
        result: dict[str, Any] = json.loads(out) if output_format == 'json' else parse_toon(out)
        return result

    return run


@pytest.fixture
def in_process(monkeypatch):
    """Let the in-process build of the test end with the given result."""

    @contextmanager
    def _free(*_args, **_kwargs):
        yield SimpleNamespace(waited_seconds=0.0)

    def end_with(**result: Any) -> None:
        ended = {'exit_code': 0, 'duration_seconds': 1, 'log_file': '', 'command': 'c', **result}
        monkeypatch.setattr(factory, 'directory_lock', _free)
        monkeypatch.setattr(factory, 'execute_direct_base', lambda **_kwargs: ended)

    return end_with


def _expire(monkeypatch, *, after_a_wait: bool) -> None:
    """Script the clock so that the wait bound ends right after a wait, or before the next one."""
    ticks = iter([1000.0, 1000.0, 1000.06 if after_a_wait else 1000.04])
    monkeypatch.setattr(factory, 'time', SimpleNamespace(monotonic=lambda: next(ticks, 1000.06), time=lambda: 0.0))
    monkeypatch.setattr(factory, '_DAEMON_WAIT_BOUND_SECONDS', 0.05)


@_FORMATS
@pytest.mark.parametrize('after_a_wait', [True, False], ids=['after-a-wait', 'before-the-next-wait'])
def test_the_running_hand_back_states_the_place_in_the_queue(printed, monkeypatch, output_format, after_a_wait):
    _expire(monkeypatch, after_a_wait=after_a_wait)

    result = printed(output_format, [], {'job_status': 'queued', 'queued_seconds': 12, **_VIEW})

    assert (result['status'], result['job_status'], result['queued_seconds']) == ('running', 'queued', 12)
    assert {name: result.get(name) for name in _VIEW} == _VIEW


@_FORMATS
def test_a_hand_back_of_an_older_daemon_states_no_time(printed, monkeypatch, output_format):
    """The control: a value the daemon did not send is not made up."""
    _expire(monkeypatch, after_a_wait=True)

    result = printed(output_format, [], {'job_status': 'queued', 'queued_seconds': 12, 'waiting_on': 'JOB-A'})

    assert {name: result[name] for name in _VIEW if name in result} == {
        'no_parallel': 'unknown',
        'waiting_on': 'JOB-A',
    }


@_FORMATS
@_FLAG
@pytest.mark.parametrize('job_status', ['success', 'failure', 'timeout', 'killed'])
def test_a_routed_result_says_whether_the_build_ran_alone(printed, output_format, flags, alone, job_status):
    ended = {'job_status': job_status, 'exit_code': 0 if job_status == 'success' else 1, 'no_parallel': alone}

    assert printed(output_format, flags, ended)['no_parallel'] is alone


@_FORMATS
def test_a_routed_result_of_an_older_daemon_reads_unknown(printed, output_format):
    """That daemon ran the build without the flag's guarantee, whatever the caller asked for."""
    result = printed(output_format, ['--no-parallel'], {'job_status': 'success', 'exit_code': 0})

    assert result['no_parallel'] == 'unknown'


@_FORMATS
@_FLAG
@pytest.mark.parametrize('status', ['success', 'error', 'timeout', 'killed'])
def test_an_in_process_result_says_whether_the_build_ran_alone(
    printed, in_process, output_format, flags, alone, status
):
    in_process(status=status, exit_code=0 if status == 'success' else 1)

    assert printed(output_format, flags)['no_parallel'] is alone
