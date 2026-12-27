#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The limit a build is stopped at leaves twice its learned time.

A build on a busy machine takes longer than it did when its time was learned. The
limit therefore leaves twice the learned time, at most the documented maximum and
never less than the learned time scaled by the factor of the run configuration. An
explicit limit stays as given, the value the run configuration hands to its other
readers keeps its figure, and the time a build waits for its directory is no part of
the limit.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from types import SimpleNamespace

import _build_execute
import _build_queue_slot
import pytest
from _build_execute import MAX_TIMEOUT, MIN_TIMEOUT, CaptureStrategy, execute_direct_base, resolve_build_timeout

#: The run configuration the build wrapper itself reads, whichever copy a test loaded.
_RUN_CONFIG = _build_execute.timeout_resolve.__globals__

_KEY = 'test:limit'
_DEFAULT = 300


@pytest.fixture
def learn(tmp_path, monkeypatch):
    """Give the run configuration a file of its own; the returned call stores a learned time."""
    path = tmp_path / 'run-configuration.json'
    monkeypatch.setitem(_RUN_CONFIG, 'get_run_config_path', lambda project_dir=None: path)
    monkeypatch.setattr(_build_execute, 'create_log_file', lambda *_a, **_k: str(tmp_path / 'build.log'))

    def _learn(seconds: int) -> None:
        path.write_text(json.dumps({'version': 1, 'commands': {_KEY: {'timeout_seconds': seconds}}}), encoding='utf-8')

    return _learn


def _limit(explicit: int | None = None, min_timeout: int = MIN_TIMEOUT) -> tuple[int, str]:
    return resolve_build_timeout(_KEY, _DEFAULT, '.', explicit, min_timeout)


@pytest.mark.parametrize(
    ('learned', 'limit', 'source'),
    [
        (400, 800, 'learned'),
        (1000, MAX_TIMEOUT, 'learned'),
        (1500, 1875, 'learned'),
        (40, 120, 'floor'),
    ],
    ids=[
        'twice-the-learned-time',
        'close-to-the-maximum-stops-at-it',
        'control-beyond-the-maximum-keeps-the-scaled-value',
        'control-a-small-value-keeps-the-floor',
    ],
)
def test_the_limit_leaves_twice_the_learned_time(learn, learned, limit, source):
    """The limit is twice the learned time, capped at the maximum, and never below the scaled value."""
    learn(learned)

    assert _limit() == (limit, source)


def test_a_build_without_a_learned_value_runs_under_the_default(learn):
    """Nothing learned leaves the default of the build tool as the limit."""
    assert _limit() == (_DEFAULT, 'default')


@pytest.mark.parametrize('explicit', [200, 900], ids=['below-the-learned-time', 'above-twice-the-learned-time'])
def test_an_explicit_limit_stays_exactly_as_given(learn, explicit):
    """An explicit limit is the limit, whatever was learned."""
    learn(400)

    assert _limit(explicit) == (explicit, 'explicit')


def test_the_run_configuration_hands_out_the_figures_it_always_did(learn):
    """The stored time, its factor and the value other readers get do not follow the build's limit."""
    learn(400)

    assert _RUN_CONFIG['SAFETY_MARGIN'] == 1.25
    assert _RUN_CONFIG['timeout_measured'](_KEY) == 400
    assert _RUN_CONFIG['timeout_get'](_KEY, _DEFAULT) == 500
    assert _RUN_CONFIG['timeout_resolve'](_KEY, _DEFAULT) == (500, 'learned')


class _Clock:
    """A clock the stand-ins move, so a long build and a long wait cost the test no time."""

    def __init__(self) -> None:
        self.now = 1000.0

    def read(self) -> float:
        return self.now


class _Build:
    """A build child that ends ``takes`` seconds after its start on the test's clock."""

    def __init__(self, clock: _Clock, takes: float) -> None:
        self.pid = 0
        self._clock = clock
        self._ends = clock.now + takes
        self.stopped = False

    def stop(self, _pgid: int, _signum: int) -> None:
        self.stopped = True

    def wait(self, timeout: float | None = None) -> int:
        if self.stopped:
            return -15
        if timeout is not None and self._clock.now + timeout < self._ends:
            self._clock.now += timeout
            raise subprocess.TimeoutExpired('build', timeout)
        self._clock.now = max(self._clock.now, self._ends)
        return 0


def _run_a_build_that_takes(monkeypatch, tmp_path, clock: _Clock, seconds: float) -> dict:
    """Run one build through the wrapper; the child and the clock are stand-ins."""

    def _start(*_args, **_kwargs) -> _Build:
        build = _Build(clock, seconds)
        monkeypatch.setattr(_build_execute, '_signal_build_group', build.stop)
        return build

    process = SimpleNamespace(Popen=_start, TimeoutExpired=subprocess.TimeoutExpired, STDOUT=subprocess.STDOUT)
    monkeypatch.setattr(_build_execute, 'subprocess', process)
    monkeypatch.setattr(_build_execute, 'time', SimpleNamespace(monotonic=clock.read, time=clock.read))
    return dict(
        execute_direct_base(
            args='verify',
            command_key=_KEY,
            default_timeout=_DEFAULT,
            project_dir=str(tmp_path),
            tool_name='test',
            build_command_fn=lambda wrapper, args, _log: ([wrapper, args], f'{wrapper} {args}'),
            wrapper='tool',
            plan_id='NO_PLAN',
            capture_strategy=CaptureStrategy.STDOUT_REDIRECT,
        )
    )


@pytest.mark.parametrize(
    ('times_the_learned', 'status'),
    [(1.8, 'success'), (2.5, 'timeout')],
    ids=['1.8-times-its-learned-time', 'control-longer-than-twice'],
)
def test_a_build_is_not_stopped_before_twice_its_learned_time(learn, monkeypatch, tmp_path, times_the_learned, status):
    """A build that takes 1.8 times its learned time ends as a success; one beyond twice is stopped."""
    learn(400)

    result = _run_a_build_that_takes(monkeypatch, tmp_path, _Clock(), 400 * times_the_learned)

    assert result['status'] == status


@pytest.mark.real_directory_lock
@pytest.mark.parametrize(
    ('build_takes', 'status'),
    [(450, 'success'), (2000, 'timeout')],
    ids=['a-build-inside-its-limit', 'control-a-build-beyond-it'],
)
def test_the_wait_for_the_directory_is_no_part_of_the_limit(learn, monkeypatch, tmp_path, build_takes, status):
    """A build that waited for its directory longer than its own limit runs under the whole limit."""
    learn(400)
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path / 'home'))
    clock = _Clock()
    directory = str(tmp_path.resolve())
    other = {'no_parallel': False, 'job_id': '', 'notation': '', 'build_timeout_seconds': None}
    held = _build_queue_slot._directory_acquire(directory, 'NO_PLAN', 'another build', 'other', **other)
    assert held.get('admission') == 'admitted', held

    def _the_other_build_ends(_seconds: float) -> None:
        clock.now += 1000
        _build_queue_slot._directory_release(directory, 'other')

    monkeypatch.setattr(_build_queue_slot, 'time', SimpleNamespace(monotonic=clock.read, sleep=_the_other_build_ends))

    with _build_queue_slot.directory_lock(directory, command='verify') as lease:
        result = _run_a_build_that_takes(monkeypatch, tmp_path, clock, build_takes)

    assert lease.waited_seconds >= 1000 > result['timeout_used_seconds']
    assert result['status'] == status


@pytest.mark.parametrize('hangs', [True, False], ids=['a-build-that-hangs', 'control-a-build-that-ends'])
def test_a_build_that_hangs_is_stopped_and_reported_by_the_build_itself(learn, monkeypatch, tmp_path, hangs):
    """A child that never ends is stopped at the limit; the wrapper reports ``timeout`` and what it measured against."""
    learn(2)
    monkeypatch.setitem(_RUN_CONFIG, 'MINIMUM_TIMEOUT_SECONDS', 0)
    limit = _limit(min_timeout=0)
    pidfile = tmp_path / 'pid'
    body = f'import os, time; open({str(pidfile)!r}, "w").write(str(os.getpid())); time.sleep({300 if hangs else 0})'

    result = execute_direct_base(
        args='verify',
        command_key=_KEY,
        default_timeout=_DEFAULT,
        project_dir=str(tmp_path),
        tool_name='test',
        build_command_fn=lambda wrapper, _args, _log: ([wrapper, '-c', body], 'stand-in build'),
        wrapper=sys.executable,
        plan_id='NO_PLAN',
        capture_strategy=CaptureStrategy.STDOUT_REDIRECT,
        min_timeout=0,
    )

    assert (result['status'], result['timeout_used_seconds']) == ('timeout' if hangs else 'success', limit[0])
    if hangs:
        assert (result['timeout_source'], result['command_key']) == (limit[1], _KEY)
        with pytest.raises(ProcessLookupError):
            os.kill(int(pidfile.read_text()), 0)
