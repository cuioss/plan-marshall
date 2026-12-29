#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""What ``ping`` and ``queue`` say while an upgrade is pending.

A job is kept for the next server when its session waits through the change of
servers. Each expected time has a control that differs in the upgrade alone.
"""

from __future__ import annotations

import marshalld
import pytest
from _build_daemon_fixtures import Server, near
from _build_server_protocol import NOT_AVAILABLE


@pytest.fixture
def server(tmp_path, monkeypatch):
    return Server(tmp_path, monkeypatch)


async def _row(server, job_id: str) -> dict:
    found: dict = next(row for row in (await server.queue())['builds'] if row['job_id'] == job_id)
    return found


def test_ping_and_queue_name_the_pending_upgrade_and_the_builds_it_waits_for(server):
    async def scenario(server):
        running = await server.submit('a/w1', waits_through=True)
        await server.submit('b/w1', waits_through=True)
        before = [server.answer({'op': 'ping'}), await server.queue()]

        await server.upgrade()

        after = [server.answer({'op': 'ping'}), await server.queue()]
        assert [(reply['upgrade'], reply.get('upgrade_waits_for')) for reply in before] == [('none', None)] * 2
        assert [(reply['upgrade'], reply['upgrade_waits_for']) for reply in after] == [('pending', [running])] * 2

    server.run(scenario, slots=1)


@pytest.mark.parametrize(
    ('pending', 'expected'),
    [(True, ('queued', 100, 150)), (False, ('running', 0, 50))],
    ids=['upgrade-pending', 'control-no-upgrade'],
)
def test_a_kept_job_is_expected_when_the_builds_the_upgrade_waits_for_have_ended(server, pending, expected):
    async def scenario(server):
        server.learn('a', 100)
        server.learn('b', 50)
        await server.submit('a/w1', waits_through=True)
        if pending:
            await server.upgrade()

        kept = await _row(server, await server.submit('b/w1', waits_through=True))

        stated = (kept['state'], kept['expected_start_seconds'], kept['expected_end_seconds'])
        assert stated == tuple(near(value) for value in expected)

    server.run(scenario, slots=2)


def test_a_job_that_must_run_here_starts_during_the_pause_and_is_waited_for(server):
    async def scenario(server):
        server.learn('a', 100)
        server.learn('b', 50)
        running = await server.submit('a/w1', waits_through=True)
        await server.upgrade()

        here = await server.submit('b/w1')
        kept = await _row(server, await server.submit('a/w2', waits_through=True))

        assert (await _row(server, here))['state'] == 'running'
        assert (await server.queue())['upgrade_waits_for'] == [running, here]
        assert (kept['state'], kept['expected_start_seconds']) == ('queued', near(100))

    server.run(scenario, slots=3)


def test_a_kept_job_behind_a_build_without_history_states_no_start(server):
    async def scenario(server):
        server.learn('b', 50)
        await server.submit('a/w1', waits_through=True)
        await server.upgrade()

        kept = await _row(server, await server.submit('b/w1', waits_through=True))

        assert (kept['state'], kept['expected_start_seconds']) == ('queued', NOT_AVAILABLE)

    server.run(scenario, slots=2)


def test_ping_carries_the_digest_of_the_code_the_server_started_with(server):
    async def scenario(server):
        answer = server.answer({'op': 'ping'})
        assert answer[marshalld.CODE_DIGEST_FIELD] == marshalld.code_digest()
        assert answer['code_directories'] == [str(path) for path in marshalld.code_directories()]

    server.run(scenario)


def test_a_server_that_could_not_read_its_code_sends_no_digest(server, monkeypatch):
    monkeypatch.setattr(marshalld, 'code_digest', lambda: '')

    async def scenario(server):
        assert marshalld.CODE_DIGEST_FIELD not in server.answer({'op': 'ping'})

    server.run(scenario)


def _write(directory, **files: str):
    directory.mkdir(exist_ok=True)
    for name, content in files.items():
        (directory / name).write_text(content, encoding='utf-8')
    return directory


@pytest.mark.parametrize(
    ('change', 'changes_digest'),
    [
        ({'a.py': 'x = 2\n'}, True),
        ({'c.py': ''}, True),
        ({'a.py': 'x = 1\n'}, False),
        ({'notes.md': 'text'}, False),
    ],
    ids=['changed-file', 'added-file', 'control-same-content-rewritten', 'control-other-file-type'],
)
def test_the_digest_follows_the_python_files_of_the_directories(tmp_path, change, changes_digest):
    directories = [_write(tmp_path / 'own', **{'a.py': 'x = 1\n'}), _write(tmp_path / 'shared', **{'b.py': 'y = 1\n'})]
    before = marshalld.code_digest(directories)

    _write(tmp_path / 'own', **change)

    assert (marshalld.code_digest(directories) != before) == changes_digest


def test_a_removed_file_changes_the_digest(tmp_path):
    directories = [_write(tmp_path / 'own', **{'a.py': 'x = 1\n', 'b.py': ''})]
    before = marshalld.code_digest(directories)

    (tmp_path / 'own' / 'b.py').unlink()

    assert marshalld.code_digest(directories) != before


def test_the_own_code_is_the_directory_of_the_server_and_of_the_shared_build_modules():
    names = [{path.name for path in directory.glob('*.py')} for directory in marshalld.code_directories()]

    assert 'marshalld.py' in names[0]
    assert '_build_memory.py' in names[1]
