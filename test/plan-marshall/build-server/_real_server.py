#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""One real build server under its own home, and builds that run until they are ended.

The server is started the way an operator starts it, so it is no child of the test and
its exit is seen as an operator sees it. A build is a stand-in for the executor of the
registered tree: it starts a child of its own, writes both process ids down and stays.
Everything the site started is ended when the site is closed.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import signal
import socket
import tempfile
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

import marshalld
from _build_directory_state import SERVER_JOBS_FIELD
from _build_server_protocol import LIVE_STATUSES, FrameError, make_job_spec, recv_frame, send_frame
from _build_server_registry import register_project
from _poll_until import poll_until

from conftest import load_script_module, parse_ns

NOTATION = 'plan-marshall:build-pyproject:pyproject_build'

control = load_script_module('plan-marshall', 'manage-build-server', 'manage_build_server.py', register=False)

START_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'start', register=False)

#: The reply a client has when the server closed the connection without an answer.
NO_ANSWER = {'status': 'no_answer'}

#: The executor of the tree: ``name`` stays, ``name:stubborn`` ignores SIGTERM, ``name:brief`` ends at once,
#: and ``name:held`` ends with success once the site released it. Every start is counted.
BUILD = """\
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

name, _, mode = sys.argv[sys.argv.index('--command-args') + 1].partition(':')
pids = Path(__file__).resolve().parent.parent / 'pids'
with open(pids / f'{name}.runs', 'a', encoding='utf-8') as runs:
    runs.write(f'{time.time()}\\n')
if mode == 'brief':
    sys.exit(0)
if mode == 'held':
    (pids / f'{name}.pid').write_text(str(os.getpid()))
    while not (pids / f'{name}.end').exists():
        time.sleep(0.05)
    sys.exit(0)
if mode == 'stubborn':
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)', str(pids)])
(pids / f'{name}.child').write_text(str(child.pid))
(pids / f'{name}.pid').write_text(str(os.getpid()))
time.sleep(300)
"""


class Site:
    """A home of its own with one registered tree and the server that serves it."""

    def __init__(self, monkeypatch) -> None:
        # A Unix socket path is short, so the home is not below pytest's own directory.
        self.home = Path(tempfile.mkdtemp(prefix='mld-'))
        monkeypatch.setenv('PLAN_MARSHALL_HOME', str(self.home))
        # The server is a process of its own and reads the memory of the machine that runs
        # the tests, so the rule over it is off here: no verdict depends on that reading.
        (self.home / 'marshalld').mkdir(mode=0o700)
        (self.home / 'marshalld' / 'machine-config.json').write_text(
            json.dumps({'version': 1, 'build': {'queue': {'memory_reserve_mb': 0}}}), encoding='utf-8'
        )
        self._trees: list[Path] = []
        self.tree = self.add_tree('repo')
        self._servers: set[int] = set()
        self._clients = ThreadPoolExecutor(max_workers=4)

    def add_tree(self, name: str) -> Path:
        """Register one more tree, a project of its own, and return it."""
        tree = self.home / name
        (tree / '.plan').mkdir(parents=True)
        (tree / 'pids').mkdir()
        (tree / '.plan' / 'execute-script.py').write_text(BUILD, encoding='utf-8')
        register_project(str(tree), worktree_containers=[], notation_allowlist=[NOTATION])
        self._trees.append(tree)
        return tree

    def start(self) -> int:
        """Start the server and return its process id."""
        started = control.run_start(START_ARGS)
        assert started['running'] is True, started
        return self.serving()

    def serving(self) -> int:
        """Return the process id of the server that answers a ping, and remember it."""
        reply = self.request({'op': 'ping'})
        assert reply.get('status') == 'ok', reply
        self._servers.add(int(reply['pid']))
        return int(reply['pid'])

    def request(self, payload: dict[str, Any], timeout: float = 5.0) -> dict[str, Any]:
        """Send one request; a connection that ends without an answer is ``NO_ANSWER``."""
        try:
            return self._answer(self._ask(payload, timeout))
        except OSError:
            return dict(NO_ANSWER)

    @staticmethod
    def _ask(payload: dict[str, Any], timeout: float) -> socket.socket:
        """Connect and send one request, and return the connection its answer comes on."""
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            sock.connect(str(marshalld.socket_path()))
            send_frame(sock, payload)
        except OSError:
            sock.close()
            raise
        return sock

    @staticmethod
    def _answer(sock: socket.socket) -> dict[str, Any]:
        try:
            reply: dict[str, Any] = recv_frame(sock)
            return reply
        except (OSError, FrameError):
            return dict(NO_ANSWER)
        finally:
            sock.close()

    def submit(self, name: str, *extra: str, tree: Path | None = None, waits_through: bool = False) -> str:
        """Submit the build ``name`` for ``tree`` (the first one by default) and return its job id.

        ``waits_through`` says that the session waits through a change of servers, as a current client does.
        """
        reply = self.request(self.submit_request(name, *extra, tree=tree, waits_through=waits_through))
        assert reply.get('status') == 'queued', reply
        return str(reply['job_id'])

    def submit_request(
        self, name: str, *extra: str, tree: Path | None = None, waits_through: bool = False
    ) -> dict[str, Any]:
        """Return the request that submits the build ``name``."""
        root = str(tree or self.tree)
        command = ['python3', f'{root}/.plan/execute-script.py', NOTATION, 'run', '--command-args', name, *extra]
        spec = make_job_spec(command, root, root, f'plan-{name.partition(":")[0]}')
        return {'op': 'submit', 'job': spec.to_dict(), **({'handover': True} if waits_through else {})}

    def release(self, name: str) -> None:
        """Let the ``held`` build ``name`` end with success, wherever it runs or will run."""
        for tree in self._trees:
            (tree / 'pids' / f'{name}.end').write_text('', encoding='utf-8')

    def runs(self, name: str) -> int:
        """Return how often the build ``name`` was started."""
        counted = [tree / 'pids' / f'{name}.runs' for tree in self._trees]
        return sum(len(path.read_text(encoding='utf-8').splitlines()) for path in counted if path.exists())

    def wait(self, job_id: str) -> Future[dict[str, Any]]:
        """Let a client wait for ``job_id`` and return what it is answered.

        The request is with the server when this returns: the server takes its connections
        in their order, and it has answered two later ones.
        """
        asked = self._ask({'op': 'wait', 'job_id': job_id, 'bound': 40}, 45.0)
        self.serving()
        self.serving()
        return self._clients.submit(self._answer, asked)

    def _pids_of(self, name: str) -> Path | None:
        """Return the directory in which the build ``name`` wrote its process ids, if it runs."""
        return next((tree / 'pids' for tree in self._trees if (tree / 'pids' / f'{name}.pid').exists()), None)

    def started(self, name: str) -> bool:
        return self._pids_of(name) is not None

    def processes(self, name: str) -> list[int]:
        """Return the process ids of the build ``name`` and of its child, once it runs."""
        poll_until(lambda: self.started(name), timeout_seconds=20, description=f'the build {name} to run')
        pids = self._pids_of(name)
        assert pids is not None
        return [int((pids / f'{name}.{kind}').read_text()) for kind in ('pid', 'child')]

    def daemon_log(self) -> list[dict[str, Any]]:
        """Return the lines of the server's own log."""
        path = marshalld.log_path()
        lines = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
        return [json.loads(line) for line in lines if line]

    def record(self, job_id: str) -> dict[str, Any]:
        """Return the stored record of one job."""
        path = marshalld.daemon_dir() / 'journal' / f'{job_id}.json'
        stored: dict[str, Any] = json.loads(path.read_text(encoding='utf-8'))
        return stored

    def fates(self) -> dict[str, str]:
        """Return the audited fate of every job that has one."""
        path = marshalld.daemon_dir() / 'interaction-audit.log'
        lines = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
        records = [json.loads(line) for line in lines if line]
        return {record['job_id']: record['fate'] for record in records if record.get('kind') == 'job_fate'}

    def queued_jobs(self) -> set[str]:
        """Return the ids of the jobs the server still holds in the machine-global queue."""
        path = marshalld.home_root() / 'build-queue.json'
        if not path.exists():
            return set()
        state = json.loads(path.read_text(encoding='utf-8'))
        return {str(job.get('job_id', '')) for job in state.get(SERVER_JOBS_FIELD, [])}

    def settled(self, job_id: str) -> bool:
        """Tell whether the server has finished with the job: every record is written and it left the queue.

        The server stores the result, writes the job's fate, records the duration and only
        then takes the job out of the queue. Waiting for this sign reads every record that
        follows the result, and shows that a record that must not appear did not.
        """
        try:
            record = self.record(job_id)
        except FileNotFoundError:
            return False
        return record.get('status') not in LIVE_STATUSES and job_id not in self.queued_jobs()

    def lifecycle(self) -> list[dict[str, Any]]:
        """Return the lines of the lifecycle audit."""
        path = marshalld.daemon_dir() / marshalld.LIFECYCLE_AUDIT_FILENAME
        lines = path.read_text(encoding='utf-8').splitlines() if path.exists() else []
        return [json.loads(line) for line in lines if line]

    def close(self) -> None:
        """End every server and every build this site started, and remove the home."""
        recorded = marshalld.read_pid(marshalld.pidfile_path())
        servers = [pid for pid in (*self._servers, *filter(None, [recorded])) if self._is_a(pid, 'marshalld.py')]
        builds = [
            int(path.read_text())
            for tree in self._trees
            for path in (tree / 'pids').glob('*')
            if path.read_text().isdigit()
        ]
        for pid in (*servers, *(pid for pid in builds if self._is_a(pid, str(self.home)))):
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.kill(pid, signal.SIGKILL)
        # The processes the control script started here to carry an upgrade out.
        for carrier in getattr(control, '_CARRIERS', []):
            with contextlib.suppress(OSError):
                carrier.kill()
            carrier.wait(timeout=5)
        getattr(control, '_CARRIERS', []).clear()
        self._clients.shutdown(wait=False, cancel_futures=True)
        shutil.rmtree(self.home, ignore_errors=True)

    @staticmethod
    def _is_a(pid: int, mark: str) -> bool:
        """Tell whether ``pid`` is still the process this site started: its command line names ``mark``."""
        return any(mark in token for token in control._read_process_argv(pid) or [])


def gone(pids: list[int]) -> bool:
    """Tell whether none of ``pids`` is a process any more."""
    return not any(marshalld.pid_alive(pid) for pid in pids)
