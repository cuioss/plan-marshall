#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``stop`` and ``drain`` signal a build server and never another program.

The pidfile of a server that died can name a process id the system gave to another
program since. Each test starts a process of its own, writes its id into the pidfile
and looks whether the process still runs after the verb.
"""

from __future__ import annotations

import subprocess
import sys
import threading

import pytest

from conftest import load_script_module, parse_ns

control = load_script_module('plan-marshall', 'manage-build-server', 'manage_build_server.py', register=False)

_ARGS = {
    'stop': parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'stop', register=False),
    'drain': parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'drain', register=False),
}
_VERBS = {'stop': control.run_stop, 'drain': control.run_drain}
_SERVER = ['/usr/bin/python3', control.marshalld.__file__, 'run']


@pytest.fixture
def process(tmp_path, monkeypatch):
    """A process the test started, named by the pidfile of a home of its own."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    started = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)'])
    control.marshalld.ensure_daemon_dir()
    control.marshalld.pidfile_path().write_text(f'{started.pid}\n', encoding='utf-8')
    control.marshalld.socket_path().touch()
    # The process is this test's child, so it is gone only once its end has been collected.
    collected = threading.Thread(target=started.wait, daemon=True)
    collected.start()
    try:
        yield started
    finally:
        started.kill()
        collected.join()


@pytest.mark.parametrize('verb', ['stop', 'drain'])
@pytest.mark.parametrize(
    'is_a_server', [False, True], ids=['the-pid-of-another-program', 'control-the-pid-of-a-server']
)
def test_only_a_build_server_is_signalled(process, monkeypatch, verb, is_a_server):
    """A pid that is another program gets no signal: its files are removed and it is reported as stale."""
    if is_a_server:
        monkeypatch.setattr(control, '_read_process_argv', lambda _pid: _SERVER)

    result = _VERBS[verb](_ARGS[verb])

    assert control.marshalld.pid_alive(process.pid) is not is_a_server
    assert (result['was_running'], result.get('reason')) == ((True, None) if is_a_server else (False, 'stale_pid'))
    assert not control.marshalld.pidfile_path().exists()
    assert not control.marshalld.socket_path().exists()
