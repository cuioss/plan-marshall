#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for marshalld's ``daemon.log`` author and death records (deliverable 3).

The daemon writes its own exit / uncaught-exception record to ``daemon.log`` and
a matching lifecycle-audit action, so a clean SIGTERM exit and a crash are
distinguishable from an external SIGKILL (which no handler can observe, and which
the CONTROL verbs record when they clean the dead daemon's state). These tests
drive ``main()`` with a stubbed daemon for the deterministic exit paths, and run
a real foreground daemon for the SIGTERM path.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import marshalld
import pytest
from _poll_until import poll_until

from conftest import _MARKETPLACE_SCRIPT_DIRS, get_script_path

_SCRIPT_PATH = get_script_path('plan-marshall', 'manage-build-server', 'marshalld.py')


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    """Point the machine-global home root at an isolated tmp dir."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    return Path(tmp_path)


def _lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line]


def _lifecycle_path() -> Path:
    return marshalld.daemon_dir() / marshalld.LIFECYCLE_AUDIT_FILENAME


def test_write_daemon_log_records_the_line_shape(home):
    # The daemon.log line shape is `{timestamp, event, ...detail}`; a reader can
    # tell a start from a signal from an exit from an uncaught exception.
    marshalld.write_daemon_log('started', pid=1234, version=marshalld.VERSION)

    entry = _lines(marshalld.log_path())[-1]
    assert entry['event'] == 'started'
    assert entry['pid'] == 1234
    assert entry['timestamp']
    assert (marshalld.log_path().stat().st_mode & 0o777) == 0o600


def test_write_lifecycle_audit_records_action_and_detail(home):
    marshalld.write_lifecycle_audit('daemon_exit', pid=1, reason='signal')

    entry = _lines(_lifecycle_path())[-1]
    assert entry['action'] == 'daemon_exit'
    assert entry['reason'] == 'signal'


def test_main_logs_a_clean_exit(home, monkeypatch):
    class _FakeDaemon:
        async def serve(self) -> None:
            return None

    monkeypatch.setattr(marshalld, 'build_daemon', lambda: _FakeDaemon())

    assert marshalld.main(['run', '--foreground']) == 0

    events = [entry['event'] for entry in _lines(marshalld.log_path())]
    assert events[0] == 'started'
    assert events[-1] == 'exit'
    lifecycle = _lines(_lifecycle_path())
    assert lifecycle[-1]['action'] == 'daemon_exit'
    assert lifecycle[-1]['reason'] == 'signal'


def test_main_logs_an_uncaught_exception(home, monkeypatch):
    class _FakeDaemon:
        async def serve(self) -> None:
            raise ValueError('boom')

    monkeypatch.setattr(marshalld, 'build_daemon', lambda: _FakeDaemon())

    with pytest.raises(ValueError, match='boom'):
        marshalld.main(['run', '--foreground'])

    events = [entry['event'] for entry in _lines(marshalld.log_path())]
    assert 'uncaught_exception' in events
    assert 'ValueError: boom' in marshalld.log_path().read_text(encoding='utf-8')
    lifecycle = _lines(_lifecycle_path())
    assert lifecycle[-1]['action'] == 'daemon_uncaught_exception'


def test_main_logs_a_start_refusal(home, monkeypatch):
    class _FakeDaemon:
        async def serve(self) -> None:
            raise marshalld.DaemonAlreadyRunning(4242)

    monkeypatch.setattr(marshalld, 'build_daemon', lambda: _FakeDaemon())

    assert marshalld.main(['run', '--foreground']) == 1

    events = [entry['event'] for entry in _lines(marshalld.log_path())]
    assert events[-1] == 'start_refused'
    lifecycle = _lines(_lifecycle_path())
    assert lifecycle[-1]['action'] == 'daemon_start_refused'


def test_sigterm_leaves_a_signal_and_exit_record(monkeypatch):
    """A real foreground daemon records the signal it exited on (clean SIGTERM)."""
    # A Unix-domain socket path is capped at ~104 bytes, and pytest's tmp_path can
    # exceed it. A short temp home keeps the socket path legal.
    short_home = Path(tempfile.mkdtemp(prefix='mld-'))
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(short_home))
    env = dict(os.environ)
    env['PLAN_MARSHALL_HOME'] = str(short_home)
    inherited_pythonpath = env.get('PYTHONPATH', '')
    subprocess_dirs = os.pathsep.join(_MARKETPLACE_SCRIPT_DIRS)
    env['PYTHONPATH'] = subprocess_dirs + os.pathsep + inherited_pythonpath if inherited_pythonpath else subprocess_dirs

    proc = subprocess.Popen([sys.executable, str(_SCRIPT_PATH), 'run', '--foreground'], env=env)
    try:
        poll_until(
            lambda: marshalld.socket_path().exists(),
            timeout_seconds=15,
            description='foreground daemon to bind its socket',
        )
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=15)
        # Read the records BEFORE the temp home is removed.
        events = [entry['event'] for entry in _lines(marshalld.log_path())]
        lifecycle_actions = [entry['action'] for entry in _lines(_lifecycle_path())]
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        shutil.rmtree(short_home, ignore_errors=True)

    assert 'signal' in events
    assert events[-1] == 'exit'
    assert 'daemon_exit' in lifecycle_actions
