#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""One in-memory build server for the suites that drive it through its requests.

The jobs go through ``handle_request`` and their child is a stand-in that runs until
the test lets it finish. In-process builds take the real per-directory lock on the
same machine-global file, so both routes decide on one state.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from argparse import Namespace
from types import SimpleNamespace
from typing import Any

import _build_memory
import _build_queue_slot
import marshalld
import pytest
from _build_directory_state import process_identity
from _build_server_handover import HANDOVER_SUBMIT_FLAG
from _build_server_protocol import make_job_spec
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

NOTATION = 'plan-marshall:build-pyproject:pyproject_build'


def near(expected: Any) -> Any:
    """Match a time in seconds, give or take what the test itself takes; other values exactly."""
    return pytest.approx(expected, abs=2) if isinstance(expected, (int, float)) else expected


class Clock:
    """The time of the given modules, which passes only while one of them sleeps.

    How fast the machine is then decides nothing. It starts at the real time, so a record
    that was written before it is not from the future.
    """

    def __init__(self, monkeypatch, *modules: Any) -> None:
        self.now = time.time()
        for module in modules:
            monkeypatch.setattr(module, 'time', self)

    def time(self) -> float:
        return self.now

    monotonic = time

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class Server:
    """One daemon whose jobs run until :meth:`finish`, and the builds beside it.

    A build is named ``{repository}/{worktree}``: ``a/w1`` belongs to repository ``a``.
    """

    def __init__(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path / 'home'))
        (tmp_path / 'home' / 'marshalld').mkdir(parents=True)
        self._tmp_path = tmp_path
        self._gates: dict[str, asyncio.Event] = {}
        self._registry: dict[str, Any] = {'projects': {}}
        self.home = tmp_path / 'home'
        self.queue_file = self.home / 'build-queue.json'
        #: The ids of the jobs in the order in which they started.
        self.job_env: list[str] = []
        #: The timeout each job was started with, by its id.
        self.job_timeouts: dict[str, int] = {}

        async def run_job(_command, project_path, *, job_id, timeout, **_kwargs):
            self.job_env.append(job_id)
            self.job_timeouts[job_id] = timeout
            await self._gates.setdefault(project_path, asyncio.Event()).wait()
            return {'status': 'success', 'exit_code': 0, 'duration_seconds': 1, 'log_file': ''}

        def verify(spec, *_args, **_kwargs):
            return SimpleNamespace(accepted=True, record={'canonical_root': os.path.dirname(spec.project_path)})

        monkeypatch.setattr(marshalld, 'run_job', run_job)
        monkeypatch.setattr(marshalld, 'read_registry', lambda: self._registry)
        monkeypatch.setattr(marshalld, 'verify_submit', verify)
        self._monkeypatch = monkeypatch
        self.memory(None)

    def memory(self, available_mb: int | None, *, total_mb: int = 10_000) -> None:
        """Give the reading of the machine's memory; ``None`` is a machine that offers none.

        No verdict depends on the memory of the machine that runs the tests.
        """
        mib = 1024 * 1024
        reading = None if available_mb is None else _build_memory.MemoryReading(available_mb * mib, total_mb * mib)
        self._monkeypatch.setattr(_build_memory, 'read_memory', lambda _path=None: reading)

    def run(self, scenario, *, slots: int = 3) -> None:
        """Run ``scenario(self)`` against a fresh daemon and end every job it left."""
        self.configure_slots(slots)

        async def _drive():
            self.daemon = marshalld.Daemon(
                scheduler=Scheduler(max_slots=slots),
                journal=Journal(),
                log_dir=self._tmp_path / 'job-logs',
                poll_interval=0.01,
            )
            try:
                await scenario(self)
            finally:
                tasks = [*self.daemon._tasks.values(), *filter(None, [self.daemon._admission_task])]
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

        asyncio.run(_drive())

    def configure_slots(self, slots: int) -> None:
        """Set the machine's slot cap, which the daemon reads at the next submit."""
        self.configure(max_slots=slots)

    def configure(self, **settings: Any) -> None:
        """Set keys of ``build.queue`` in the machine's config and keep the others."""
        path = self.home / 'marshalld' / 'machine-config.json'
        config: dict[str, Any] = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'version': 1}
        config.setdefault('build', {}).setdefault('queue', {}).update(settings)
        path.write_text(json.dumps(config), encoding='utf-8')

    def tree(self, name: str) -> str:
        return str(self._tmp_path / name)

    def register(self, repository: str) -> None:
        """Register a repository, so that a directory below it is known to be its worktree."""
        root = self.tree(repository)
        self._registry['projects'][root] = {'canonical_root': root, 'worktree_containers': [root]}

    def learn(self, repository: str, seconds: float, args: str = 'verify') -> None:
        """Let the daemon know one successful run of ``args`` in ``repository``."""
        self.daemon._history.record(NOTATION, self.tree(repository), args, seconds)

    async def submit(
        self, name: str, *extra: str, args: str = 'verify', timeout: int | None = None, waits_through: bool = False
    ) -> str:
        reply = await self.submit_reply(name, *extra, args=args, timeout=timeout, waits_through=waits_through)
        return str(reply['job_id'])

    async def submit_reply(
        self,
        name: str,
        *extra: str,
        args: str = 'verify',
        timeout: int | None = None,
        waits_through: bool = False,
        submit_id: Any = None,
        first_sent: Any = None,
    ) -> dict[str, Any]:
        """Submit a build; ``waits_through`` is a session that waits through a change of servers.

        A session that sends the same submit again sends the same ``submit_id``, and states
        when it sent it the first time.
        """
        tree = self.tree(name)
        os.makedirs(tree, exist_ok=True)
        command = ['python3', f'{tree}/.plan/execute-script.py', NOTATION, 'run', '--command-args', args, *extra]
        spec = make_job_spec(command, tree, tree, f'plan-{os.path.basename(name)}', timeout=timeout)
        request = {'op': 'submit', 'job': spec.to_dict(), **({HANDOVER_SUBMIT_FLAG: True} if waits_through else {})}
        if submit_id is not None:
            request['submit_id'] = submit_id
        if first_sent is not None:
            request['submit_first_sent'] = first_sent
        reply: dict[str, Any] = await self.daemon.handle_request(request)
        return reply

    def hand_over(self) -> dict[str, Any]:
        """Ask for the handover of the upgrade that :meth:`upgrade` made pending."""
        return self.answer({'op': 'handover', 'carrier': process_identity(os.getpid())})

    def next_server(self, slots: int, *, serves: bool = True) -> set[str]:
        """Start the next server over the same records and return the ids of the jobs it took.

        One that does not serve was killed between its take of the queue and its first answer.
        """
        daemon = marshalld.Daemon(
            scheduler=Scheduler(max_slots=slots),
            journal=Journal(),
            log_dir=self._tmp_path / 'job-logs',
            poll_interval=0.01,
        )
        taken: set[str] = daemon._take_handover()
        daemon._journal.replay_on_restart(keep=taken)
        daemon._claim_queue(taken)
        if serves:
            daemon._end_handover()
        self.daemon = daemon
        return taken

    async def upgrade(self) -> dict[str, Any]:
        """Ask for an upgrade that this test process would carry out."""
        carrier = process_identity(os.getpid())
        reply: dict[str, Any] = await self.daemon.handle_request({'op': 'upgrade', 'carrier': carrier})
        return reply

    async def status(self, job_id: str) -> dict[str, Any]:
        reply: dict[str, Any] = await self.daemon.handle_request({'op': 'wait', 'job_id': job_id, 'bound': 0})
        return reply

    async def queue(self) -> dict[str, Any]:
        reply: dict[str, Any] = await self.daemon.handle_request({'op': 'queue'})
        return reply

    def answer(self, request: dict[str, Any], **_kwargs: Any) -> dict[str, Any]:
        """Answer one request as a caller on the other end of the socket gets it.

        For a caller that is not a coroutine. It holds for a request the daemon answers
        without waiting: a submit, a ping, a queue, a zero-bound wait, and the wait for a
        job that has ended.
        """
        handling = self.daemon.handle_request(json.loads(json.dumps(request)))
        try:
            handling.send(None)
        except StopIteration as answered:
            reply: dict[str, Any] = json.loads(json.dumps(answered.value))
            return reply
        handling.close()
        raise AssertionError(f'the daemon waits before it answers {request}')

    async def finish(self, name: str) -> None:
        """End the job that runs in ``name``; the next one there runs until its own finish."""
        await asyncio.sleep(0)
        self._gates.pop(self.tree(name), asyncio.Event()).set()
        await asyncio.sleep(0.05)

    def age(self, job_id: str, seconds: float) -> None:
        """Let a running job have started ``seconds`` earlier than it did."""
        self.daemon._progress[job_id].start -= seconds

    def in_process(
        self, name: str, *, alone: bool = False, job_id: str = '', ticket: str = '', plan_id: str = '', **record: Any
    ) -> bool:
        """Let an in-process build ask for its directory; tell whether it may start."""
        reply = _build_queue_slot._load_build_queue().run_directory_acquire(
            Namespace(
                directory=self.tree(name),
                plan_id=plan_id or f'inproc-{os.path.basename(name)}',
                command='verify',
                pid=os.getpid(),
                ticket=ticket or f't-{name}',
                no_parallel=alone,
                job_id=job_id,
                **record,
            )
        )
        return bool(reply['admission'] == 'admitted')

    def slot(self, state: str, *tickets: str) -> None:
        """State the slots of the plans: these builds have one (``active``) or wait for one."""
        content = json.loads(self.queue_file.read_text(encoding='utf-8'))
        now = time.time()
        content.setdefault(state, []).extend(
            {'id': f'p:{ticket}', 'plan_id': 'p', 'token': ticket, 'ts': now, 'active_since': now} for ticket in tickets
        )
        self.queue_file.write_text(json.dumps(content), encoding='utf-8')

    def in_process_done(self, name: str, *, ticket: str = '') -> None:
        _build_queue_slot._load_build_queue().run_directory_release(
            Namespace(directory=self.tree(name), ticket=ticket or f't-{name}')
        )
