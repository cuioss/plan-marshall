#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Workers that need the generated target trees at once start one generation.

``target/`` is build output every worker of a checkout shares, and each worker
that runs a test of the freshness module establishes the precondition through
``_ensure_target_trees``. One worker generates; the others wait for it and use
its result. A failed generation fails every worker of the run with the
generator's output, and a generation whose worker died is never trusted.

The workers are real threads and real processes driving the real entry point.
Only the generator command is replaced, by a stub that counts its calls and
holds until the test releases it.
"""

from __future__ import annotations

import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_target_tree_foundational_skill_freshness as freshness

#: How long a worker is given to pile into a running generation before the test
#: reads whether it is still waiting.
_GRACE_SECONDS = 0.3
_WAIT_SECONDS = 30
_WORKERS = 5

_HELPER_DIR = Path(__file__).resolve().parent

#: A worker process that takes the generation and then either dies inside it or
#: holds it until the test creates the release file.
_DRIVER = """
import os
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from _target_tree_generation import GenerationOutcome, ensure_generated

target_root = Path(sys.argv[2])
mode = sys.argv[3]
tree_names = sys.argv[4].split(',')


def generate(lock_fd):
    for name in tree_names:
        body = target_root / name / 'b' / 'skills' / 's' / 'SKILL.md'
        body.parent.mkdir(parents=True, exist_ok=True)
        body.write_text('# skill', encoding='utf-8')
    (target_root / 'driver-started').write_text('', encoding='utf-8')
    if mode == 'die':
        os.kill(os.getpid(), signal.SIGKILL)
    deadline = time.monotonic() + 30
    while not (target_root / 'driver-release').exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    return GenerationOutcome(0, 'driver output')


ensure_generated(target_root, is_complete=lambda: False, generate=generate)
"""


def _write_trees(target_root: Path) -> None:
    """Write a skill body for every registered target, so the tree set reads as complete."""
    for name in freshness.registered_target_names():
        body = target_root / name / 'b' / 'skills' / 's' / 'SKILL.md'
        body.parent.mkdir(parents=True, exist_ok=True)
        body.write_text('# skill', encoding='utf-8')


class _CountingGenerator:
    """Stand-in for the generator command: counts its runs and holds until released."""

    def __init__(
        self, target_root: Path, *, returncode: int = 0, writes_trees: bool = True, times_out: bool = False
    ) -> None:
        self.target_root = target_root
        self.returncode = returncode
        self.writes_trees = writes_trees
        self.times_out = times_out
        self.calls = 0
        self.kwargs: list[dict] = []
        self.started = threading.Event()
        self.release = threading.Event()
        self._guard = threading.Lock()

    def run(self, argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        with self._guard:
            self.calls += 1
            self.kwargs.append(kwargs)
        self.started.set()
        assert self.release.wait(_WAIT_SECONDS), 'the test never released the generator'
        if self.times_out:
            raise subprocess.TimeoutExpired(argv, 1200, output='generator stdout', stderr='generator stderr')
        if self.writes_trees:
            _write_trees(self.target_root)
        return subprocess.CompletedProcess(argv, self.returncode, stdout='generator stdout', stderr='generator stderr')


class _Worker(threading.Thread):
    """One worker establishing the precondition; keeps the failure it ended with."""

    def __init__(self, barrier: threading.Barrier | None = None) -> None:
        super().__init__(daemon=True)
        self.barrier = barrier
        self.failure: BaseException | None = None

    def run(self) -> None:
        try:
            if self.barrier is not None:
                self.barrier.wait(_WAIT_SECONDS)
            freshness._ensure_target_trees()
        except BaseException as exc:  # the worker's outcome is the assertion subject; nothing is swallowed
            self.failure = exc


def _run_workers_together(generator: _CountingGenerator, count: int = _WORKERS) -> list[_Worker]:
    """Start *count* workers at once, let them pile in, release the generator, join them."""
    barrier = threading.Barrier(count)
    workers = [_Worker(barrier) for _ in range(count)]
    for worker in workers:
        worker.start()
    assert generator.started.wait(_WAIT_SECONDS), 'no worker started a generation'
    time.sleep(_GRACE_SECONDS)
    generator.release.set()
    for worker in workers:
        worker.join(_WAIT_SECONDS)
        assert not worker.is_alive(), 'a worker never returned'
    return workers


@pytest.fixture
def target_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A target root of the test's own, inside one named test run."""
    root = tmp_path / 'target'
    monkeypatch.setattr(freshness, 'TARGET_ROOT', root)
    monkeypatch.setenv('PYTEST_XDIST_TESTRUNUID', 'run-1')
    return root


def _install(monkeypatch: pytest.MonkeyPatch, generator: _CountingGenerator) -> _CountingGenerator:
    monkeypatch.setattr(freshness, 'subprocess', SimpleNamespace(run=generator.run))
    return generator


def _start_driver(tmp_path: Path, target_root: Path, mode: str) -> subprocess.Popen[str]:
    driver = tmp_path / 'driver.py'
    driver.write_text(_DRIVER, encoding='utf-8')
    names = ','.join(freshness.registered_target_names())
    return subprocess.Popen(
        [sys.executable, str(driver), str(_HELPER_DIR), str(target_root), mode, names],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _wait_until_generating(driver: subprocess.Popen[str], started: Path) -> None:
    deadline = time.monotonic() + _WAIT_SECONDS
    while not started.exists():
        assert driver.poll() is None, f'the worker process ended before it generated: {driver.communicate()[1]}'
        assert time.monotonic() < deadline, 'the worker process never started generating'
        time.sleep(0.01)


class TestWorkersShareOneGeneration:
    def test_workers_that_arrive_together_start_one_generation(self, target_root, monkeypatch) -> None:
        generator = _install(monkeypatch, _CountingGenerator(target_root))

        workers = _run_workers_together(generator)

        assert [worker.failure for worker in workers] == [None] * _WORKERS
        assert generator.calls == 1

    def test_a_worker_that_arrives_while_the_generation_runs_waits_and_uses_its_result(
        self, target_root, monkeypatch
    ) -> None:
        generator = _install(monkeypatch, _CountingGenerator(target_root))
        first, late = _Worker(), _Worker()
        first.start()
        assert generator.started.wait(_WAIT_SECONDS)

        late.start()
        late.join(_GRACE_SECONDS)
        waited = late.is_alive()
        generator.release.set()
        first.join(_WAIT_SECONDS)
        late.join(_WAIT_SECONDS)

        assert waited, 'the late worker returned while the generation was still running'
        assert (first.failure, late.failure) == (None, None)
        assert generator.calls == 1

    def test_a_worker_that_arrives_after_the_generation_finished_uses_its_result(
        self, target_root, monkeypatch
    ) -> None:
        generator = _install(monkeypatch, _CountingGenerator(target_root))
        generator.release.set()

        freshness._ensure_target_trees()
        freshness._ensure_target_trees()

        assert generator.calls == 1

    def test_complete_trees_nobody_is_generating_are_used_as_they_are(self, target_root, monkeypatch) -> None:
        """Matched control of the dead-worker case: the same trees, with no generation left open."""
        generator = _install(monkeypatch, _CountingGenerator(target_root))
        generator.release.set()
        _write_trees(target_root)

        freshness._ensure_target_trees()

        assert generator.calls == 0

    def test_the_generator_command_inherits_the_lock(self, target_root, monkeypatch) -> None:
        """The lock outlives a worker that dies: the generator it started still holds it."""
        generator = _install(monkeypatch, _CountingGenerator(target_root))
        generator.release.set()

        freshness._ensure_target_trees()

        (inherited,) = generator.kwargs[0].get('pass_fds', (None,))
        assert inherited is not None, 'the generator command was started without the lock'


class TestAFailedGeneration:
    def test_every_worker_fails_with_the_generators_output_after_one_generation(self, target_root, monkeypatch) -> None:
        generator = _install(monkeypatch, _CountingGenerator(target_root, returncode=3, writes_trees=False))

        workers = _run_workers_together(generator)

        messages = [str(worker.failure) for worker in workers]
        assert all(isinstance(worker.failure, pytest.fail.Exception) for worker in workers), messages
        assert all('exit 3' in text and 'generator stdout' in text and 'generator stderr' in text for text in messages)
        assert generator.calls == 1

    def test_a_generator_stopped_at_its_bound_fails_every_worker_after_one_generation(
        self, target_root, monkeypatch
    ) -> None:
        generator = _install(monkeypatch, _CountingGenerator(target_root, times_out=True))

        workers = _run_workers_together(generator)

        messages = [str(worker.failure) for worker in workers]
        assert all(isinstance(worker.failure, pytest.fail.Exception) for worker in workers), messages
        assert all('timed out' in text and 'generator stderr' in text for text in messages)
        assert generator.calls == 1

    def test_a_later_run_generates_again(self, target_root, monkeypatch) -> None:
        failing = _install(monkeypatch, _CountingGenerator(target_root, returncode=3, writes_trees=False))
        failing.release.set()
        with pytest.raises(pytest.fail.Exception):
            freshness._ensure_target_trees()
        monkeypatch.setenv('PYTEST_XDIST_TESTRUNUID', 'run-2')
        passing = _install(monkeypatch, _CountingGenerator(target_root))
        passing.release.set()

        freshness._ensure_target_trees()

        assert passing.calls == 1

    def test_the_trees_a_failed_generation_left_are_not_trusted(self, target_root, monkeypatch) -> None:
        failing = _install(monkeypatch, _CountingGenerator(target_root, returncode=3, writes_trees=True))
        failing.release.set()
        with pytest.raises(pytest.fail.Exception):
            freshness._ensure_target_trees()
        monkeypatch.setenv('PYTEST_XDIST_TESTRUNUID', 'run-2')
        passing = _install(monkeypatch, _CountingGenerator(target_root))
        passing.release.set()

        freshness._ensure_target_trees()

        assert passing.calls == 1


class TestAnotherWorkerProcess:
    def test_a_worker_waits_for_the_generation_another_process_runs(self, target_root, tmp_path, monkeypatch) -> None:
        generator = _install(monkeypatch, _CountingGenerator(target_root))
        generator.release.set()
        waiting = _Worker()
        with _start_driver(tmp_path, target_root, 'hold') as driver:
            _wait_until_generating(driver, target_root / 'driver-started')

            waiting.start()
            waiting.join(_GRACE_SECONDS)
            waited = waiting.is_alive()
            (target_root / 'driver-release').write_text('', encoding='utf-8')
            _, stderr = driver.communicate(timeout=_WAIT_SECONDS)
            waiting.join(_WAIT_SECONDS)

        assert driver.returncode == 0, stderr
        assert waited, 'the worker returned while another process was still generating'
        assert waiting.failure is None
        assert generator.calls == 0

    def test_the_tree_of_a_worker_that_died_while_generating_is_regenerated(
        self, target_root, tmp_path, monkeypatch
    ) -> None:
        """The dead worker left trees that read as complete; they are half-written all the same."""
        generator = _install(monkeypatch, _CountingGenerator(target_root))
        generator.release.set()
        with _start_driver(tmp_path, target_root, 'die') as driver:
            _, stderr = driver.communicate(timeout=_WAIT_SECONDS)
        assert driver.returncode == -signal.SIGKILL, stderr
        assert freshness.unevaluated_targets(freshness.discover_target_trees()) == []

        freshness._ensure_target_trees()

        assert generator.calls == 1
