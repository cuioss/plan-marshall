#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Which runs an estimate rests on when a build names a working directory or an environment.

The same script in two packages of one repository is two builds, and so is the same
script under two environments. Every test runs jobs through ``handle_request`` and reads
the estimate back from a ``wait``, or reads the history file the daemon wrote.
"""

from __future__ import annotations

import asyncio
import json
import time
from types import SimpleNamespace
from typing import Any

import marshalld
import pytest
from _build_server_protocol import JobSpec, make_job_spec
from _marshalld_history import samples_from_records
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

NOTATION = 'plan-marshall:build-npm:npm'
ROOT = '/repo-a'
SECRET = 's3cr3t-token-value'


def build_spec(tree, *flags: str, args: str = 'run test') -> JobSpec:
    """A ``run`` submission of ``args`` in ``tree`` with the given flags."""
    tree = str(tree)
    command = ['python3', f'{tree}/.plan/execute-script.py', NOTATION, 'run', '--command-args', args, *flags]
    return make_job_spec(command, tree, tree, 'p')


class _Bench:
    """Runs jobs that take a stated time and reads the estimate of a live one."""

    def __init__(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path / 'home'))
        self.home = tmp_path / 'home'
        self._log_dir = tmp_path / 'job-logs'
        self._seconds = 1
        self._gate: asyncio.Event | None = None

        async def run_job(_command, _project_path, **_kwargs):
            if self._gate is not None:
                await self._gate.wait()
            return {'status': 'success', 'exit_code': 0, 'duration_seconds': self._seconds, 'log_file': ''}

        outcome = SimpleNamespace(accepted=True, record={'canonical_root': ROOT})
        monkeypatch.setattr(marshalld, 'run_job', run_job)
        monkeypatch.setattr(marshalld, 'read_registry', lambda: {})
        monkeypatch.setattr(marshalld, 'verify_submit', lambda *_a, **_k: outcome)

    def _daemon(self):
        return marshalld.Daemon(scheduler=Scheduler(max_slots=2), journal=Journal(), log_dir=self._log_dir)

    def finish(self, spec: JobSpec, seconds: int) -> None:
        """Run ``spec`` to a successful end that took ``seconds``."""

        async def _drive():
            self._seconds, self._gate = seconds, None
            daemon = self._daemon()
            await daemon.handle_request({'op': 'submit', 'job': spec.to_dict()})
            await asyncio.gather(*list(daemon._tasks.values()))

        asyncio.run(_drive())

    def eta(self, spec: JobSpec) -> Any:
        """Start ``spec`` and return the ``eta`` a zero-bound wait reports for it."""

        async def _drive():
            self._gate = asyncio.Event()
            daemon = self._daemon()
            job = await daemon.handle_request({'op': 'submit', 'job': spec.to_dict()})
            waited = await daemon.handle_request({'op': 'wait', 'job_id': job['job_id'], 'bound': 0})
            tasks = list(daemon._tasks.values())
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            return waited['eta']

        return asyncio.run(_drive())

    def history_keys(self) -> list[str]:
        stored = json.loads((self.home / 'marshalld' / 'build-history.json').read_text(encoding='utf-8'))
        return list(stored['builds'])


@pytest.fixture
def bench(tmp_path, monkeypatch) -> _Bench:
    return _Bench(tmp_path, monkeypatch)


@pytest.mark.parametrize(
    ('learned', 'asked', 'known'),
    [
        pytest.param(['--working-dir', 'packages/a'], ['--working-dir', 'packages/b'], False, id='two-packages'),
        pytest.param(['--working-dir', 'packages/a'], [], False, id='package-and-repository'),
        pytest.param([], ['--working-dir=packages/a'], False, id='repository-and-package'),
        pytest.param(['--working-dir', 'packages/a'], ['--working-dir=packages/a'], True, id='control-one-package'),
        pytest.param([], [], True, id='control-no-package'),
    ],
)
def test_the_same_script_in_two_packages_has_two_estimates(bench, tmp_path, learned, asked, known):
    """A run in one working directory tells nothing about the run in another."""
    bench.finish(build_spec(tmp_path / 'main', *learned), 100)

    eta = bench.eta(build_spec(tmp_path / 'main', *asked))

    assert eta == (pytest.approx(100, abs=2) if known else 'n/a')


@pytest.mark.parametrize(
    ('learned', 'asked', 'known'),
    [
        pytest.param('NODE_ENV=test CI=true', 'NODE_ENV=production CI=true', False, id='another-value'),
        pytest.param('NODE_ENV=test CI=true', 'NODE_ENV=test', False, id='one-variable-less'),
        pytest.param('NODE_ENV=test', None, False, id='no-environment'),
        pytest.param('NODE_ENV=test CI=true', 'CI=true NODE_ENV=test', True, id='control-another-order'),
        pytest.param('NODE_ENV=test CI=true', 'NODE_ENV=test CI=true', True, id='control-same-environment'),
    ],
)
def test_the_same_script_under_two_environments_has_two_estimates(bench, tmp_path, learned, asked, known):
    """The order in which the variables are named makes no second build."""
    bench.finish(build_spec(tmp_path / 'main', '--env', learned), 100)

    eta = bench.eta(build_spec(tmp_path / 'main', *([] if asked is None else ['--env', asked])))

    assert eta == (pytest.approx(100, abs=2) if known else 'n/a')


def test_a_build_without_a_working_directory_or_an_environment_keeps_its_key(bench, tmp_path):
    """The history such a build has collected stays the history it is estimated from."""
    bench.finish(build_spec(tmp_path / 'main', '--timeout', '900', '--no-parallel', args='verify'), 100)

    assert bench.history_keys() == [f'["{NOTATION}", "{ROOT}", "verify"]']


@pytest.mark.parametrize('flag', ['--env', '--env='], ids=['two-tokens', 'one-token'])
def test_the_value_of_an_environment_variable_is_not_in_the_history_file(bench, tmp_path, flag):
    """An environment can hold a secret, and the file outlives the build."""
    flags = [f'{flag}TOKEN={SECRET}'] if flag.endswith('=') else [flag, f'TOKEN={SECRET} CI=true']
    bench.finish(build_spec(tmp_path / 'main', *flags), 100)

    stored = (bench.home / 'marshalld' / 'build-history.json').read_text(encoding='utf-8')

    assert len(bench.history_keys()) == 1
    assert SECRET not in stored
    assert 'TOKEN' not in stored


@pytest.mark.parametrize(
    ('second', 'builds'),
    [
        pytest.param(['--working-dir', 'packages/b'], 2, id='two-packages'),
        pytest.param(['--env', 'CI=false'], 2, id='another-environment'),
        pytest.param(['--working-dir', 'packages/a'], 1, id='control-one-package'),
    ],
)
def test_the_history_filled_from_the_job_records_keeps_the_builds_apart(tmp_path, second, builds):
    """The records of two packages are the samples of two builds, as their live runs are."""
    tree = str(tmp_path / 'main')
    for number, flags in enumerate((['--working-dir', 'packages/a'], second)):
        record = {
            'status': 'success',
            'updated_epoch': 1000.0 + number,
            'spec': build_spec(tree, *flags).to_dict(),
            'result': {'status': 'success', 'duration_seconds': 40},
        }
        (tmp_path / f'job-{number}.json').write_text(json.dumps(record), encoding='utf-8')

    found = samples_from_records(tmp_path, lambda _path: ROOT, before=2000.0)

    assert sorted(len(samples) for samples in found.values()) == ([1, 1] if builds == 2 else [2])


@pytest.mark.parametrize(
    'flags',
    [[], ['--working-dir', 'packages/a'], ['--env', 'CI=true'], ['--working-dir', 'packages/a', '--env', 'CI=true']],
    ids=['plain', 'working-dir', 'env', 'both'],
)
def test_a_record_and_its_live_run_are_one_build(bench, tmp_path, flags):
    """A daemon that fills its history from the records finds the key the run was stored under."""
    bench.finish(build_spec(tmp_path / 'main', *flags), 100)

    found = samples_from_records(bench.home / 'marshalld' / 'journal', lambda _path: ROOT, before=time.time() + 60)

    assert list(found) == bench.history_keys()
