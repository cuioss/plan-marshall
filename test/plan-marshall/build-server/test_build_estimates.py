#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""What the daemon estimates for a build, driven through its request surface.

An estimate is the median of the recent successful runs of the same command in
the same repository. Every test here runs jobs through ``handle_request`` and
reads the estimate back from a ``wait``, so it pins the behaviour a session sees
and not the shape of the history file.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import marshalld
import pytest
from _build_server_protocol import JobSpec, make_job_spec
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

NOTATION = 'plan-marshall:build-pyproject:pyproject_build'
OTHER_NOTATION = 'plan-marshall:build-maven:maven'
_RUN_JOB = marshalld.run_job


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path / 'home'))
    return tmp_path / 'home'


@pytest.fixture
def bench(home, tmp_path, monkeypatch):
    return _Bench(tmp_path, monkeypatch)


def build_spec(tree, args: str, *extra: str, notation: str = NOTATION, plan_id: str = 'p') -> JobSpec:
    """A routed ``run`` submission of ``args`` in ``tree``, as the wrapper builds it."""
    tree = str(tree)
    command = ['python3', f'{tree}/.plan/execute-script.py', notation, 'run', '--command-args', args, *extra]
    return make_job_spec(command, tree, tree, plan_id)


class _Bench:
    """Runs jobs with stated outcomes and reads the estimate of a live one."""

    def __init__(self, tmp_path, monkeypatch) -> None:
        self._tmp_path = tmp_path
        self._monkeypatch = monkeypatch
        self.root = '/repo-a'

    def _patch(self, payload=None, gate=None) -> None:
        async def fake_run_job(_command, _project_path, **_kwargs):
            if gate is not None:
                await gate.wait()
            return dict(payload)

        run_job = _RUN_JOB if payload is None else fake_run_job
        outcome = SimpleNamespace(accepted=True, record={'canonical_root': self.root})
        self._monkeypatch.setattr(marshalld, 'run_job', run_job)
        self._monkeypatch.setattr(marshalld, 'read_registry', lambda: {})
        self._monkeypatch.setattr(marshalld, 'verify_submit', lambda *_a, **_k: outcome)

    def daemon(self):
        return marshalld.Daemon(
            scheduler=Scheduler(max_slots=2), journal=Journal(), log_dir=self._tmp_path / 'job-logs'
        )

    def finish(self, spec, seconds, *, status: str = 'success', root: str = '/repo-a') -> None:
        """Run ``spec`` to its end with the given outcome; ``seconds=None`` states no duration."""
        payload = {'status': status, 'exit_code': 0, 'log_file': ''}
        if seconds is not None:
            payload['duration_seconds'] = seconds
        self.root = root
        self._patch(payload)
        self._run_to_its_end(spec)

    def finish_child(self, spec, output: str) -> None:
        """Run ``spec`` as a real child whose build prints ``output`` as its result."""
        executor = Path(spec.command[1])
        executor.parent.mkdir(parents=True)
        executor.write_text(f'print({output!r})', encoding='utf-8')
        self._patch()
        self._run_to_its_end(spec)

    def _run_to_its_end(self, spec) -> None:
        async def _drive():
            daemon = self.daemon()
            await daemon.handle_request({'op': 'submit', 'job': spec.to_dict()})
            await asyncio.gather(*list(daemon._tasks.values()))

        asyncio.run(_drive())

    def eta(self, spec, *, root: str = '/repo-a'):
        """Start ``spec`` and return the ``eta`` a zero-bound wait reports for it."""
        self.root = root

        async def _drive():
            gate = asyncio.Event()
            self._patch({'status': 'success', 'exit_code': 0, 'duration_seconds': 1, 'log_file': ''}, gate)
            daemon = self.daemon()
            job = await daemon.handle_request({'op': 'submit', 'job': spec.to_dict()})
            waited = await daemon.handle_request({'op': 'wait', 'job_id': job['job_id'], 'bound': 0})
            tasks = list(daemon._tasks.values())
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            return waited['eta']

        return asyncio.run(_drive())


def test_the_estimate_is_the_median_of_the_same_command_in_the_same_repository(bench, tmp_path):
    """One slow outlier does not move the estimate, as it would move a mean."""
    spec = build_spec(tmp_path / 'main', 'verify')
    for seconds in (100, 110, 900):
        bench.finish(spec, seconds)

    assert bench.eta(spec) == pytest.approx(110, abs=2)


@pytest.mark.parametrize(
    'noise',
    [
        pytest.param({'status': 'failure'}, id='a-failed-run'),
        pytest.param({'status': 'timeout'}, id='a-timed-out-run'),
        pytest.param({'root': '/repo-b'}, id='another-repository'),
        pytest.param({'args': 'quality-gate'}, id='another-command'),
        pytest.param({'notation': OTHER_NOTATION}, id='another-build-tool'),
        pytest.param({'seconds': None}, id='a-run-with-no-duration'),
    ],
)
def test_a_run_of_something_else_does_not_change_the_estimate(bench, tmp_path, noise):
    """The control is the same second run without the difference: it does change it."""
    tree = tmp_path / 'main'
    bench.finish(build_spec(tree, 'verify'), 100)
    other = build_spec(tree, noise.get('args', 'verify'), notation=noise.get('notation', NOTATION))
    bench.finish(
        other,
        noise.get('seconds', 500),
        status=noise.get('status', 'success'),
        root=noise.get('root', '/repo-a'),
    )

    assert bench.eta(build_spec(tree, 'verify')) == pytest.approx(100, abs=2)


def test_a_second_successful_run_of_the_same_command_does_change_the_estimate(bench, tmp_path):
    spec = build_spec(tmp_path / 'main', 'verify')
    bench.finish(spec, 100)
    bench.finish(spec, 500)

    assert bench.eta(spec) == pytest.approx(300, abs=2)


def test_a_command_seen_only_in_failed_runs_has_no_estimate(bench, tmp_path):
    spec = build_spec(tmp_path / 'main', 'verify')
    bench.finish(spec, 100, status='failure')

    assert bench.eta(spec) == 'n/a'


def test_two_worktrees_plans_and_timeouts_of_one_repository_share_the_history(bench, tmp_path):
    bench.finish(build_spec(tmp_path / 'main', 'verify', '--timeout', '900', plan_id='one'), 100)

    other = build_spec(
        tmp_path / 'worktree', 'verify', '--project-dir', str(tmp_path / 'worktree'), '--no-parallel', plan_id='two'
    )
    assert bench.eta(other) == pytest.approx(100, abs=2)


@pytest.mark.parametrize(
    ('output', 'stated'),
    [
        pytest.param('status: success\nexit_code: 0\nduration_seconds: 40', True, id='toon'),
        pytest.param('{"status": "success", "exit_code": 0, "duration_seconds": 40}', True, id='json'),
        pytest.param('status: success\nexit_code: 0', False, id='control-not-stated'),
        pytest.param('status: success\nexit_code: 0\nduration_seconds: -40', False, id='control-no-duration'),
    ],
)
def test_the_estimate_rests_on_what_the_build_took_and_not_on_what_its_job_took(bench, tmp_path, output, stated):
    """A job lasts longer than its build when the child waits. This job lasts a moment."""
    spec = build_spec(tmp_path / 'main', 'verify')
    bench.finish_child(spec, output)

    assert (bench.eta(spec) == pytest.approx(40, abs=2)) is stated


def test_an_unreadable_history_costs_the_estimate_and_not_the_request(bench, tmp_path, home):
    spec = build_spec(tmp_path / 'main', 'verify')
    bench.finish(spec, 100)
    (home / 'marshalld' / 'build-history.json').write_text('{ not json', encoding='utf-8')

    assert bench.eta(spec) == 'n/a'


def test_samples_of_the_per_tool_history_are_never_used(bench, tmp_path, home):
    journal = home / 'marshalld' / 'journal'
    journal.mkdir(parents=True)
    (journal / 'eta-history.json').write_text(f'{{"{NOTATION}": [700.0, 700.0]}}', encoding='utf-8')

    assert bench.eta(build_spec(tmp_path / 'main', 'verify')) == 'n/a'
