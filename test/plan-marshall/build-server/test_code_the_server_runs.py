#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Which changed files make a server stale: those of the code it runs, and no others.

Each test has a copy of the plan-marshall scripts, in both layouts an install can have, and
takes the digest of a server that starts from that copy.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
from pathlib import Path

import pytest

from conftest import load_script_module, parse_ns

_SCRIPT = ('plan-marshall', 'manage-build-server', 'manage_build_server.py')

mbs = load_script_module(*_SCRIPT, register=False)

STATUS = parse_ns(*_SCRIPT, 'status', register=False)
SKILLS = Path(mbs.__file__).resolve().parents[2]

SERVER = 'manage-build-server/scripts/marshalld.py'
SERVER_HELPER = 'manage-build-server/scripts/_marshalld_journal.py'
SHARED_BUILD = 'script-shared/scripts/build/_build_memory.py'
QUEUE = 'manage-locks/scripts/build_queue.py'
QUEUE_HELPERS = [
    'manage-locks/scripts/_locks_core.py',
    'tools-file-ops/scripts/file_ops.py',
    'script-shared/scripts/workflow/triage_helpers.py',
    'script-shared/scripts/marketplace_paths.py',
]
NOT_RUN = [
    'manage-locks/scripts/merge_lock.py',
    'script-shared/scripts/epic_spec_parser.py',
    'script-shared/scripts/query/query-config.py',
    'manage-tasks/scripts/manage-tasks.py',
]


class Install:
    """A copy of the scripts, and the answer of a server that started from it."""

    def __init__(self, root: Path, layout: str, monkeypatch) -> None:
        self._prefix = 'plan-marshall-' if layout == 'flat' else ''
        self._skills = root / 'skills'
        self._monkeypatch = monkeypatch
        for scripts in SKILLS.glob('*/scripts'):
            shutil.copytree(
                scripts,
                self._skills / f'{self._prefix}{scripts.parent.name}' / 'scripts',
                ignore=shutil.ignore_patterns('__pycache__'),
            )
        manifest = root / ('plugin.json' if layout == 'flat' else '.claude-plugin/plugin.json')
        manifest.parent.mkdir(exist_ok=True)
        manifest.write_text('{}', encoding='utf-8')
        code_directories = mbs.marshalld.code_directories
        monkeypatch.setitem(code_directories.__globals__, '__file__', str(self.path(SERVER)))
        monkeypatch.setattr(sys.modules['_build_memory'], '__file__', str(self.path(SHARED_BUILD)))
        monkeypatch.setattr(mbs, '_running_binary_path', lambda _pid: mbs._resolve_daemon_command()[2])

    def path(self, name: str) -> Path:
        return self._skills / f'{self._prefix}{name}'

    def start(self, directories: list[Path] | None = None) -> None:
        """Take the answer a server gives that starts now."""
        covered = mbs.marshalld.code_directories() if directories is None else directories
        answer = {
            'status': 'ok',
            'pid': 1,
            'version': '1',
            'code_directories': [str(directory) for directory in covered],
            'code_digest': mbs.marshalld.code_digest(covered),
        }
        self._monkeypatch.setattr(mbs, '_ping', lambda: answer)

    def age(self) -> tuple[bool | str, bool | str]:
        """Return ``code_changed`` and ``stale`` of the ``status`` verb."""
        report = mbs.run_status(STATUS)
        return report['code_changed'], report['stale']

    def change(self, name: str) -> None:
        path = self.path(name)
        path.write_text(f'{path.read_text(encoding="utf-8")}\n# changed\n', encoding='utf-8')


@pytest.fixture(params=['nested', 'flat'])
def install(request, tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path / 'home'))
    return Install(tmp_path / 'install', request.param, monkeypatch)


@pytest.mark.parametrize('name', [SERVER, SHARED_BUILD, QUEUE, *QUEUE_HELPERS])
def test_a_changed_file_that_the_server_runs_makes_it_stale(install, name):
    install.start()
    assert install.age() == (False, False)

    install.change(name)

    assert install.age() == (True, True)


@pytest.mark.parametrize('name', NOT_RUN)
def test_a_changed_file_that_the_server_does_not_run_leaves_it_current(install, name):
    install.start()

    install.change(name)

    assert install.age() == (False, False)


@pytest.mark.parametrize('name', [SERVER_HELPER, SHARED_BUILD, QUEUE, *QUEUE_HELPERS])
def test_a_removed_file_makes_the_server_stale(install, name):
    install.start()

    install.path(name).unlink()

    assert install.age() == (True, True)


@pytest.mark.parametrize('name', [SERVER_HELPER, SHARED_BUILD, QUEUE, *QUEUE_HELPERS])
def test_an_added_file_makes_the_server_stale(install, name):
    path = install.path(name)
    content = path.read_bytes()
    path.unlink()
    install.start()
    assert install.age() == (False, False)

    path.write_bytes(content)

    assert install.age() == (True, True)


def test_an_added_file_that_no_module_of_the_server_imports_leaves_it_current(install):
    install.start()

    install.path('manage-locks/scripts/unused.py').write_text('x = 1\n', encoding='utf-8')

    assert install.age() == (False, False)


@pytest.mark.parametrize('name', [QUEUE, QUEUE_HELPERS[0]])
@pytest.mark.parametrize('when', ['at-the-start', 'now'])
def test_a_file_that_cannot_be_read_leaves_the_age_unknown(install, monkeypatch, name, when):
    blocked = install.path(name).resolve()
    read_bytes = Path.read_bytes

    def refuse(path: Path) -> bytes:
        if path.resolve() == blocked:
            raise PermissionError(path)
        content: bytes = read_bytes(path)
        return content

    if when == 'at-the-start':
        monkeypatch.setattr(Path, 'read_bytes', refuse)
    install.start()
    monkeypatch.setattr(Path, 'read_bytes', refuse)

    assert install.age() == ('unknown', 'unknown')


COVERED_DIRECTORIES = ['manage-locks', *sorted({str(Path(name).parent) for name in (SERVER, SHARED_BUILD, QUEUE)})]


@pytest.mark.parametrize('name', COVERED_DIRECTORIES)
def test_a_directory_that_cannot_be_opened_leaves_the_age_unknown(install, name):
    """It may still hold the files the server runs, which is no change of them."""
    directory = install.path(name)
    install.start()
    directory.chmod(0)
    try:
        if os.access(directory, os.R_OK):
            pytest.skip('this user may read every directory')
        assert install.age() == ('unknown', 'unknown')
    finally:
        directory.chmod(0o755)


@pytest.mark.parametrize('name', COVERED_DIRECTORIES)
def test_a_directory_that_is_gone_makes_the_server_stale(install, name):
    install.start()

    shutil.rmtree(install.path(name))

    assert install.age() == (True, True)


def test_the_queue_code_is_followed_from_the_module_its_loader_names(install):
    slot = sys.modules['_build_queue_slot']

    assert slot.BUILD_QUEUE_MODULE == Path(QUEUE).stem
    assert slot.BUILD_QUEUE_MODULE in mbs.marshalld.code_directories.__globals__['_ENTRY_MODULES']


@pytest.mark.parametrize(
    ('name', 'expected'),
    [(SERVER, (True, True)), (SHARED_BUILD, (True, True)), (QUEUE, (False, False))],
    ids=['own', 'shared-build', 'queue-code-it-did-not-report'],
)
def test_a_server_that_reports_two_directories_is_judged_by_those(install, name, expected):
    install.start([install.path(SERVER).parent, install.path(SHARED_BUILD).parent])

    install.change(name)

    assert install.age() == expected


def test_the_digest_of_two_directories_is_the_one_older_servers_send(install):
    directories = [install.path(SERVER).parent, install.path(SHARED_BUILD).parent]
    expected = hashlib.sha256()
    for directory in directories:
        for path in sorted(directory.glob('*.py')):
            content = path.read_bytes()
            expected.update(f'{path.name}\0{len(content)}\0'.encode() + content)

    assert mbs.marshalld.code_digest(directories) == expected.hexdigest()


def test_a_module_of_the_same_name_in_another_bundle_is_not_the_server_s(tmp_path, monkeypatch):
    install = Install(tmp_path / 'install', 'flat', monkeypatch)
    other = tmp_path / 'install' / 'skills' / 'pm-other-tools' / 'scripts'
    other.mkdir(parents=True)
    install.start()

    (other / 'file_ops.py').write_text('', encoding='utf-8')

    assert install.age() == (False, False)
