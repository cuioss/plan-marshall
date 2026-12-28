#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The control verbs and the reconcile on a real server that has an upgrade pending or needs one."""

from __future__ import annotations

import copy
import os
import shutil
import signal
from argparse import Namespace
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from _machine_config import write_max_slots
from _poll_until import poll_until
from _real_server import NO_ANSWER, Site, control, gone

from conftest import parse_ns
from marketplace.targets.claude import reconcile_daemon as rd

_UPGRADE_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'upgrade', register=False)
_NOW = '2000-01-01T00:00:00Z'


@pytest.fixture
def site(monkeypatch):
    """A server that runs one build at a time."""
    site = Site(monkeypatch)
    write_max_slots(1)
    try:
        yield site
    finally:
        site.close()


def _upgrade(force: bool = False) -> dict[str, Any]:
    args = copy.copy(_UPGRADE_ARGS)
    args.force = force
    result: dict[str, Any] = control.run_upgrade(args)
    return result


def _running_and_queued(site: Site) -> tuple[str, str]:
    running = site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the first build to run')
    return running, site.submit('two:brief', waits_through=True)


def _new_server(site: Site, old: int) -> int:
    poll_until(
        lambda: site.request({'op': 'ping'}).get('pid') not in (None, old),
        timeout_seconds=40,
        description='the new server to answer',
    )
    return site.serving()


def _carriers_ended() -> bool:
    return all(carrier.poll() is not None for carrier in control._CARRIERS)


def _starts(site: Site) -> int:
    return len([line for line in site.daemon_log() if line['event'] == 'started'])


_VERBS: dict[str, Callable[[], dict[str, Any]]] = {
    'stop': lambda: control.run_stop(Namespace()),
    'drain': lambda: control.run_drain(Namespace()),
    'upgrade --force': lambda: _upgrade(force=True),
}


@pytest.mark.parametrize('verb', list(_VERBS))
def test_a_control_verb_ends_the_builds_and_the_pending_upgrade_as_it_does_without_one(site, verb):
    """The process that waits to start the new version starts none: a stopped server stays stopped."""
    old = site.start()
    running, queued = _running_and_queued(site)
    assert _upgrade().get('upgrade') == 'pending'

    result = _VERBS[verb]()

    poll_until(_carriers_ended, timeout_seconds=20, description='the process of the pending upgrade to end')
    assert result['status'] == 'success'
    assert [site.record(job)['status'] for job in (running, queued)] == ['killed', 'killed']
    assert site.runs('two') == 0
    if verb == 'upgrade --force':
        assert (result['serving'], site.serving() != old, _starts(site)) == ('new', True, 2)
    else:
        assert (site.request({'op': 'ping'}), _starts(site)) == (NO_ANSWER, 1)


def test_a_second_upgrade_replaces_the_pending_one_and_one_new_server_starts(site):
    old = site.start()
    running, queued = _running_and_queued(site)
    first, second = _upgrade(), _upgrade()
    assert [result['replaced_pending_upgrade'] for result in (first, second)] == [False, True]

    site.release('one')
    new = _new_server(site, old)

    poll_until(lambda: site.record(queued)['status'] == 'success', timeout_seconds=40, description='the queued build')
    poll_until(_carriers_ended, timeout_seconds=20, description='both upgrade processes to end')
    assert (site.serving(), _starts(site)) == (new, 2)
    assert (site.record(running)['status'], site.runs('one'), site.runs('two')) == ('success', 1, 1)


@pytest.mark.parametrize('changes', [True, False], ids=['another-server-came-meanwhile', 'control-the-same-server'])
def test_an_upgrade_is_carried_out_on_the_server_that_accepted_it(site, monkeypatch, changes):
    """The server changes between the question whether it builds and the request: a new one still follows."""
    first = site.start()
    site.submit('one:held', waits_through=True)
    poll_until(lambda: site.started('one'), timeout_seconds=20, description='the first build to run')
    looked: list[int] = []

    def look() -> str:
        if changes and not looked:
            os.kill(first, signal.SIGKILL)
            poll_until(lambda: gone([first]), timeout_seconds=10, description='the first server to be gone')
            site.start()
            site.submit('two:held', waits_through=True)
            poll_until(lambda: site.started('two'), timeout_seconds=20, description='the second build to run')
        looked.append(1)
        return ''

    monkeypatch.setattr(control, '_new_version_problem', look)

    result = _upgrade()

    asked = site.serving()
    assert (result.get('upgrade'), result['pid'], asked != first) == ('pending', asked, changes)
    site.release('one')
    site.release('two')
    assert _new_server(site, asked) not in (first, asked)


def _run_from_a_copy(site: Site, monkeypatch, name: str) -> Path:
    """Let the control script, and every server it starts from now on, run from a copy of their code."""
    code: Path = site.home / name
    shutil.copytree(
        Path(control.marshalld.__file__).resolve().parent, code, ignore=shutil.ignore_patterns('__pycache__')
    )
    monkeypatch.setattr(control.marshalld, '__file__', str(code / 'marshalld.py'))
    monkeypatch.setattr(control, '__file__', str(code / 'manage_build_server.py'))
    return code


@pytest.mark.parametrize('newer', [True, False], ids=['a-newer-version-asks-later', 'control-only-one-asks'])
def test_the_version_of_the_newest_upgrade_is_the_one_that_starts(site, monkeypatch, newer):
    """Each upgrade is asked for by the control script of its own version, as after two installs."""
    old = site.start()
    _running_and_queued(site)
    expected = _run_from_a_copy(site, monkeypatch, 'version-1')
    assert _upgrade().get('upgrade') == 'pending'
    if newer:
        expected = _run_from_a_copy(site, monkeypatch, 'version-2')
        assert _upgrade()['replaced_pending_upgrade'] is True

    site.release('one')

    assert control._running_binary_path(_new_server(site, old)) == str(expected / 'marshalld.py')


@pytest.fixture
def own_code(site, monkeypatch) -> Path:
    """Let the control script and the server run from a copy of their code that a test may change."""
    monkeypatch.setattr(control, 'main_checkout_root', lambda: site.tree)
    return _run_from_a_copy(site, monkeypatch, 'code')


@pytest.mark.parametrize('changed', [True, False], ids=['its-code-changed', 'control-its-code-is-the-same'])
def test_a_reconcile_brings_a_busy_server_with_old_code_to_the_new_one_and_ends_no_build(site, own_code, changed):
    """The path of the server stays the same: only the content of its files tells that it is old."""
    asked: list[str] = []

    def act(action: str) -> dict[str, Any]:
        asked.append(action)
        assert action == 'upgrade'
        return _upgrade()

    def reconcile() -> dict[str, Any]:
        summary: dict[str, Any] = rd.reconcile(
            status_reader=lambda: control.run_status(Namespace()),
            action_runner=act,
            marker=site.home / rd.RECONCILE_MARKER_FILENAME,
            now=_NOW,
        )
        return summary

    old = site.start()
    running, queued = _running_and_queued(site)
    if changed:
        module = own_code / '_marshalld_history.py'
        module.write_text(module.read_text(encoding='utf-8') + '\n# changed\n', encoding='utf-8')

    status = control.run_status(Namespace())
    summary = reconcile()

    assert (status['stale'], status['code_changed'], status['binary_diverges']) == (changed, changed, False)
    assert (site.serving(), site.record(running)['status']) == (old, 'running')
    if not changed:
        assert (summary['action'], asked) == (rd.ACTION_NOOP, [])
        return
    assert (summary['reason'], summary['owed'], asked) == ('upgrade_pending', True, ['upgrade'])
    site.release('one')
    assert _new_server(site, old) != old
    poll_until(lambda: site.record(queued)['status'] == 'success', timeout_seconds=40, description='the queued build')
    assert (site.record(running)['status'], site.runs('one'), site.runs('two')) == ('success', 1, 1)
    after = reconcile()
    assert (after['action'], after.get('owed_cleared'), asked) == (rd.ACTION_NOOP, True, ['upgrade'])
