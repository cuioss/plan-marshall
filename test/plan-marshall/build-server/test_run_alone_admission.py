#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""How the build server admits jobs around one called with ``--no-parallel``.

The jobs go through ``handle_request`` and their child is a stand-in that runs until
the test lets it finish. In-process builds take the real per-directory lock on the
same machine-global file, so both routes decide on one state.
"""

from __future__ import annotations

import asyncio
import json
import os
from argparse import Namespace
from types import SimpleNamespace

import _build_queue_slot
import marshalld
import pytest
from _build_server_protocol import make_job_spec
from _marshalld_journal import Journal
from _marshalld_scheduler import Scheduler

NOTATION = 'plan-marshall:build-pyproject:pyproject_build'


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path / 'home'))
    (tmp_path / 'home').mkdir()
    return _Server(tmp_path, monkeypatch)


class _Server:
    """One daemon whose jobs run until :meth:`finish`, and the builds beside it."""

    def __init__(self, tmp_path, monkeypatch) -> None:
        self._tmp_path = tmp_path
        self._monkeypatch = monkeypatch
        self._gates: dict[str, asyncio.Event] = {}
        self.queue_file = tmp_path / 'home' / 'build-queue.json'
        self.job_env: list[str] = []

        async def run_job(_command, project_path, *, job_id, **_kwargs):
            self.job_env.append(job_id)
            await self._gates.setdefault(project_path, asyncio.Event()).wait()
            return {'status': 'success', 'exit_code': 0, 'duration_seconds': 1, 'log_file': ''}

        def verify(spec, *_args, **_kwargs):
            # The first path component names the repository: `a/w1` belongs to `a`.
            return SimpleNamespace(accepted=True, record={'canonical_root': os.path.dirname(spec.project_path)})

        monkeypatch.setattr(marshalld, 'run_job', run_job)
        monkeypatch.setattr(marshalld, 'read_registry', lambda: {})
        monkeypatch.setattr(marshalld, 'verify_submit', verify)

    def run(self, scenario, *, slots: int = 3) -> None:
        """Run ``scenario(self)`` against a fresh daemon and end every job it left."""
        config = self._tmp_path / 'home' / 'marshalld' / 'machine-config.json'
        config.parent.mkdir(exist_ok=True)
        config.write_text(json.dumps({'version': 1, 'build': {'queue': {'max_slots': slots}}}), encoding='utf-8')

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

    def tree(self, name: str) -> str:
        return str(self._tmp_path / name)

    async def submit(self, name: str, *extra: str) -> str:
        tree = self.tree(name)
        command = ['python3', f'{tree}/.plan/execute-script.py', NOTATION, 'run', '--command-args', 'verify', *extra]
        spec = make_job_spec(command, tree, tree, f'plan-{os.path.basename(name)}')
        reply = await self.daemon.handle_request({'op': 'submit', 'job': spec.to_dict()})
        return str(reply['job_id'])

    async def status(self, job_id: str) -> dict:
        reply: dict = await self.daemon.handle_request({'op': 'wait', 'job_id': job_id, 'bound': 0})
        return reply

    async def finish(self, name: str) -> None:
        self._gates.setdefault(self.tree(name), asyncio.Event()).set()
        await asyncio.sleep(0.05)

    def in_process(self, name: str, *, alone: bool = False, job_id: str = '') -> bool:
        """Let an in-process build ask for its directory; tell whether it may start."""
        reply = _build_queue_slot._load_build_queue().run_directory_acquire(
            Namespace(
                directory=self.tree(name),
                plan_id=f'inproc-{os.path.basename(name)}',
                command='verify',
                pid=os.getpid(),
                ticket=f't-{name}',
                no_parallel=alone,
                job_id=job_id,
            )
        )
        return bool(reply['admission'] == 'admitted')

    def in_process_done(self, name: str) -> None:
        _build_queue_slot._load_build_queue().run_directory_release(
            Namespace(directory=self.tree(name), ticket=f't-{name}')
        )


ALONE_OR_NOT = pytest.mark.parametrize(
    ('flag', 'expected'), [(['--no-parallel'], 'queued'), ([], 'running')], ids=['alone', 'control-ordinary']
)


@ALONE_OR_NOT
def test_a_flagged_job_waits_for_two_running_jobs(server, flag, expected):
    async def scenario(server):
        await server.submit('a/w1')
        await server.submit('b/w1')
        lone = await server.submit('c/w1', *flag)

        assert (await server.status(lone))['status'] == expected

        await server.finish('a/w1')
        assert (await server.status(lone))['status'] == expected
        await server.finish('b/w1')
        assert (await server.status(lone))['status'] == 'running'

    server.run(scenario)


@ALONE_OR_NOT
def test_free_slots_stay_free_while_a_flagged_job_runs(server, flag, expected):
    async def scenario(server):
        lone = await server.submit('a/w1', *flag)
        other = await server.submit('b/w1')

        assert (await server.status(lone))['status'] == 'running'
        assert (await server.status(other))['status'] == expected

        await server.finish('a/w1')
        assert (await server.status(other))['status'] == 'running'

    server.run(scenario)


@ALONE_OR_NOT
def test_a_later_job_does_not_pass_a_waiting_flagged_job(server, flag, expected):
    async def scenario(server):
        await server.submit('a/w1')
        await server.submit('a/w1', '--canonical', 'verify', *flag)
        later = await server.submit('b/w1')

        assert (await server.status(later))['status'] == expected

    server.run(scenario)


def test_an_earlier_queued_job_goes_before_the_flagged_one(server):
    async def scenario(server):
        await server.submit('a/w1')
        earlier = await server.submit('b/w1')
        lone = await server.submit('c/w1', '--no-parallel')

        await server.finish('a/w1')

        assert (await server.status(earlier))['status'] == 'running'
        assert (await server.status(lone))['status'] == 'queued'

    server.run(scenario, slots=1)


def test_two_flagged_jobs_of_two_repositories_take_turns(server):
    async def scenario(server):
        first = await server.submit('a/w1', '--no-parallel')
        second = await server.submit('b/w1', '--no-parallel')

        assert (await server.status(first))['status'] == 'running'
        assert (await server.status(second))['status'] == 'queued'
        await server.finish('a/w1')
        assert (await server.status(second))['status'] == 'running'

    server.run(scenario)


def test_the_same_build_with_and_without_the_flag_is_two_jobs(server):
    """The control is the same submission twice, which attaches to one job."""

    async def scenario(server):
        ordinary = await server.submit('a/w1')

        assert await server.submit('a/w1') == ordinary
        assert await server.submit('a/w1', '--no-parallel') != ordinary

    server.run(scenario)


def test_a_waiting_job_names_what_it_waits_for_and_why(server):
    async def scenario(server):
        running = await server.submit('a/w1')
        lone = await server.submit('c/w1', '--no-parallel')
        later = await server.submit('b/w1')

        reply = await server.status(lone)
        assert (reply['waiting_on'], reply['waiting_reason']) == (running, 'run_alone')
        reply = await server.status(later)
        assert (reply['waiting_on'], reply['waiting_reason']) == (lone, 'no_parallel')

    server.run(scenario)


def test_the_other_waits_keep_their_own_reasons(server):
    async def scenario(server):
        running = await server.submit('a/w1')
        same_directory = await server.submit('a/w1', '--canonical', 'verify')
        reply = await server.status(same_directory)
        assert (reply['waiting_on'], reply['waiting_reason']) == (running, 'directory')

        await server.submit('b/w1')
        no_slot = await server.submit('c/w1')
        reply = await server.status(no_slot)
        assert (reply['waiting_on'], reply['waiting_reason']) == ('', 'slot')

    server.run(scenario, slots=2)


@pytest.mark.parametrize(
    ('in_process_alone', 'flag', 'expected'),
    [
        pytest.param(True, [], 'queued', id='flagged-in-process'),
        pytest.param(False, ['--no-parallel'], 'queued', id='flagged-job'),
        pytest.param(False, [], 'running', id='control-ordinary'),
    ],
)
def test_a_job_and_an_in_process_build_do_not_overlap_when_one_runs_alone(server, in_process_alone, flag, expected):
    async def scenario(server):
        assert server.in_process('x/w1', alone=in_process_alone)
        job = await server.submit('a/w1', *flag)

        reply = await server.status(job)
        assert reply['status'] == expected
        if expected == 'queued':
            assert reply['waiting_on'] == f'inproc-w1 (pid {os.getpid()})'
        server.in_process_done('x/w1')
        assert (await server.status(job))['status'] == 'running'

    server.run(scenario)


@ALONE_OR_NOT
def test_an_in_process_build_waits_for_a_flagged_job(server, flag, expected):
    async def scenario(server):
        await server.submit('a/w1', *flag)

        assert server.in_process('x/w1') is (expected == 'running')
        await server.finish('a/w1')
        assert server.in_process('y/w1' if expected == 'running' else 'x/w1')

    server.run(scenario)


def test_the_child_of_a_job_admitted_earlier_gets_its_directory(server):
    """The flagged in-process build waits for the job, so the child must not wait for it."""

    async def scenario(server):
        job = await server.submit('a/w1')
        assert not server.in_process('a/w1', alone=True)

        reply = _build_queue_slot._load_build_queue().run_directory_acquire(
            Namespace(
                directory=server.tree('a/w1'), plan_id='p', command='verify', pid=os.getpid(), ticket='c', job_id=job
            )
        )
        assert reply['admission'] == 'admitted'

    server.run(scenario)


def test_a_child_is_told_its_job_id(server):
    async def scenario(server):
        job = await server.submit('a/w1')
        await asyncio.sleep(0.01)

        assert server.job_env == [job]

    server.run(scenario)


def test_a_queued_flagged_job_starts_without_a_waiting_client(server):
    """Its client may be gone, and until its turn it holds back the whole machine."""

    async def scenario(server):
        assert server.in_process('x/w1')
        await server.submit('a/w1', '--no-parallel')
        server.in_process_done('x/w1')

        for _ in range(200):
            await asyncio.sleep(0.01)
            if server.daemon._scheduler.running_count:
                break
        assert server.daemon._scheduler.running_count == 1

    server.run(scenario)


def test_the_file_forgets_a_finished_job(server):
    async def scenario(server):
        await server.submit('a/w1')
        assert len(json.loads(server.queue_file.read_text(encoding='utf-8'))['server_jobs']) == 1

        await server.finish('a/w1')
        assert json.loads(server.queue_file.read_text(encoding='utf-8'))['server_jobs'] == []

    server.run(scenario)


def test_a_poll_that_changes_nothing_does_not_write_the_file(server):
    async def scenario(server):
        await server.submit('a/w1')
        queued = await server.submit('a/w1', '--canonical', 'verify')
        before = server.queue_file.stat().st_mtime_ns
        await server.status(queued)
        await asyncio.sleep(0.05)

        assert server.queue_file.stat().st_mtime_ns == before

    server.run(scenario)


def test_a_queue_file_that_cannot_be_written_stops_no_job(server, monkeypatch):
    """The rule still holds among the server's own jobs, and the next pass publishes."""

    def broken(_update):
        raise TimeoutError('guard is taken')

    async def scenario(server):
        with monkeypatch.context() as patch:
            patch.setattr(marshalld, 'exchange_server_jobs', broken)
            running = await server.submit('a/w1')
            lone = await server.submit('b/w1', '--no-parallel')
            assert (await server.status(running))['status'] == 'running'
            assert (await server.status(lone))['status'] == 'queued'

        await asyncio.sleep(0.05)
        jobs = json.loads(server.queue_file.read_text(encoding='utf-8'))['server_jobs']
        assert [job['job_id'] for job in jobs] == [running, lone]

    server.run(scenario)


def test_the_order_is_unchanged_without_a_flagged_build():
    """Round-robin over projects, the first job with a free directory within one."""
    order = []
    scheduler = Scheduler(max_slots=1)
    for project, directory in (('a', 'a1'), ('a', 'a1'), ('a', 'a2'), ('b', 'b1')):
        spec = {'project_path': directory, 'command': ['python3', 'x', NOTATION, 'run']}
        scheduler.submit(spec, project)
    while (entry := scheduler.admit_next()) is not None:
        order.append(entry.directory)
        scheduler.complete(entry.job_id)

    assert order == ['a1', 'b1', 'a1', 'a2']
