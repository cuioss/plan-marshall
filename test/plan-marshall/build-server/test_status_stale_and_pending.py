#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``status`` on a server whose code changed at its own path, and on one with a pending upgrade.

Every test has a home of its own and is given the answer of the server.
"""

from __future__ import annotations

import pytest

from conftest import load_script_module, parse_ns

_SCRIPT = ('plan-marshall', 'manage-build-server', 'manage_build_server.py')

mbs = load_script_module(*_SCRIPT, register=False)

STATUS = parse_ns(*_SCRIPT, 'status', register=False)
OTHER_DIGEST = 'f' * 64


@pytest.fixture
def status_of(tmp_path, monkeypatch):
    """Return the status of a server at the resolved path that answers a ping with the given fields."""
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(tmp_path))
    monkeypatch.setattr(mbs, '_running_binary_path', lambda _pid: mbs._resolve_daemon_command()[2])

    own_code = [str(path) for path in mbs.marshalld.code_directories()]

    def report(**fields) -> dict:
        answer = {'status': 'ok', 'pid': 1, 'version': '1', 'code_directories': own_code, **fields}
        monkeypatch.setattr(mbs, '_ping', lambda: answer)
        return dict(mbs.run_status(STATUS))

    return report


def _present_digest() -> str:
    return str(mbs.marshalld.code_digest())


@pytest.mark.parametrize(
    ('digest', 'expected'),
    [(OTHER_DIGEST, (True, True)), (None, ('unknown', 'unknown')), ('', ('unknown', 'unknown'))],
    ids=['changed-code', 'no-digest', 'empty-digest'],
)
def test_a_server_whose_code_is_not_the_present_one_is_not_called_current(status_of, digest, expected):
    report = status_of(**({} if digest is None else {'code_digest': digest}))

    assert (report['code_changed'], report['stale']) == expected
    assert report['binary_diverges'] is False
    assert 'upgrade' in report['note']


def test_a_server_that_runs_the_present_code_is_current(status_of):
    report = status_of(code_digest=_present_digest())

    assert (report['code_changed'], report['stale']) == (False, False)
    assert 'note' not in report


@pytest.mark.parametrize('changed', [True, False], ids=['changed', 'control-as-it-was'])
def test_the_code_is_compared_where_the_server_runs_it(status_of, tmp_path, changed):
    """The control script may come from another copy, whose files say nothing about the server's."""
    code = tmp_path / 'code'
    code.mkdir()
    (code / 'a.py').write_text('x = 1\n', encoding='utf-8')
    digest = mbs.marshalld.code_digest([code])
    if changed:
        (code / 'a.py').write_text('x = 2\n', encoding='utf-8')

    assert status_of(code_digest=digest, code_directories=[str(code)])['code_changed'] is changed


@pytest.mark.parametrize('stated', [None, [], 'text', [1], ['']], ids=['none', 'empty', 'no-list', 'no-text', 'blank'])
def test_a_server_that_does_not_say_where_its_code_is_leaves_the_age_unknown(status_of, stated):
    assert status_of(code_digest=_present_digest(), code_directories=stated)['code_changed'] == 'unknown'


def test_another_path_is_stale_whatever_the_digest_says(status_of, monkeypatch):
    monkeypatch.setattr(mbs, '_running_binary_path', lambda _pid: '/elsewhere/marshalld.py')

    report = status_of(code_digest=_present_digest())

    assert (report['binary_diverges'], report['code_changed'], report['stale']) == (True, False, True)


def test_files_that_cannot_be_read_now_leave_the_age_unknown(status_of, monkeypatch):
    digest = _present_digest()
    monkeypatch.setattr(mbs.marshalld, 'code_digest', lambda _directories: '')

    report = status_of(code_digest=digest)

    assert (report['code_changed'], report['stale']) == ('unknown', 'unknown')


def test_status_names_the_pending_upgrade_and_its_builds(status_of):
    report = status_of(code_digest=OTHER_DIGEST, upgrade='pending', upgrade_waits_for=['job-1', 'job-2'], in_flight=2)

    assert (report['upgrade'], report['upgrade_waits_for']) == ('pending', ['job-1', 'job-2'])
    assert 'upgrade_waits_for' in report['upgrade_note']


def test_status_without_a_pending_upgrade_names_none(status_of):
    report = status_of(code_digest=_present_digest(), upgrade='none')

    assert report['upgrade'] == 'none'
    assert 'upgrade_waits_for' not in report
    assert 'upgrade_note' not in report


def test_status_of_an_older_server_says_unknown_and_names_no_builds(status_of):
    report = status_of()

    assert report['upgrade'] == 'unknown'
    assert 'upgrade_waits_for' not in report
    assert 'upgrade_note' not in report
