#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""An upgrade leaves a busy server and its builds running, unless it is forced."""

from __future__ import annotations

import copy

import pytest
from _poll_until import poll_until
from _real_server import Site, control, gone

from conftest import parse_ns

_UPGRADE_ARGS = parse_ns('plan-marshall', 'manage-build-server', 'manage_build_server.py', 'upgrade', register=False)


@pytest.fixture
def site(monkeypatch):
    site = Site(monkeypatch)
    try:
        yield site
    finally:
        site.close()


def _upgrade(force: bool) -> dict:
    args = copy.copy(_UPGRADE_ARGS)
    args.force = force
    result: dict = control.run_upgrade(args)
    return result


@pytest.mark.parametrize('busy', [True, False], ids=['a-running-build', 'control-an-idle-server'])
def test_an_upgrade_leaves_a_busy_server_and_its_build_as_they_are(site, busy):
    """Without ``--force`` only an idle server is replaced at once; a busy one keeps serving until its build ended."""
    old = site.start()
    job = site.submit('one') if busy else ''
    processes = site.processes('one') if busy else []
    before = site.lifecycle()

    result = _upgrade(force=False)

    serving = site.serving()
    if not busy:
        assert (result['status'], serving != old) == ('success', True)
        return
    assert (result['status'], result['upgrade'], result['serving']) == ('success', 'pending', 'old')
    assert [(build['job_id'], build['worktree'], build['command']) for build in result['builds']] == [
        (job, str(site.tree), 'one')
    ]
    assert result['waits_for'] == [job]
    assert '--force' in result['message']
    assert serving == old
    assert not gone(processes)
    assert site.record(job)['status'] == 'running'
    assert [line['action'] for line in site.lifecycle()[len(before) :]] == ['upgrade_pending']


@pytest.mark.parametrize('force', [True, False], ids=['forced', 'not-forced'])
def test_a_forced_upgrade_ends_the_builds_and_a_new_server_answers(site, force):
    """``--force`` ends the builds of a busy server, answers their clients and starts the new server."""
    old = site.start()
    job = site.submit('one')
    processes = site.processes('one')
    answer = site.wait(job)

    result = _upgrade(force=force)

    serving = site.serving()
    assert (result['status'], result['serving'], serving != old) == (
        ('success', 'new', True) if force else ('success', 'old', False)
    )
    assert result.get('upgrade') == (None if force else 'pending')
    if force:
        poll_until(lambda: gone(processes), timeout_seconds=5, description='the build and its child to end')
        assert (answer.result(timeout=10)['status'], site.record(job)['status']) == ('killed', 'killed')
        assert result['ended_builds'] == [job]
    else:
        assert not gone(processes)
        assert not answer.done()
