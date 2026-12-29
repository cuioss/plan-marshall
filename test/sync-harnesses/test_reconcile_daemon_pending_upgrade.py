#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The reconcile of a busy stale server: it asks for the upgrade that ends no build.

A server is stale when its path differs from the resolved one, and also when the code
at its own path changed after it started. Each case has a control that differs in the
one field the decision reads.
"""

from __future__ import annotations

import pytest

from marketplace.targets.claude import reconcile_daemon as rd

_PATH = '/repo/marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py'
NOW = '2000-01-01T00:00:00Z'


def _status(**overrides) -> dict:
    """The status of an idle server at the resolved path whose code did not change."""
    return {
        'status': 'success',
        'running': True,
        'registered': True,
        'running_binary_path': _PATH,
        'resolved_binary_path': _PATH,
        'binary_diverges': False,
        'code_changed': False,
        'upgrade': 'none',
        'in_flight': 0,
        'queued': 0,
        **overrides,
    }


def _pending_result() -> dict:
    return {'status': 'success', 'upgrade': 'pending', 'running': True, 'in_flight': 1, 'queued': 2, 'waits_for': ['j']}


class _Runner:
    def __init__(self, result: dict):
        self.calls: list[str] = []
        self._result = result

    def __call__(self, action: str) -> dict:
        self.calls.append(action)
        return self._result


@pytest.fixture
def marker(tmp_path):
    return tmp_path / rd.RECONCILE_MARKER_FILENAME


@pytest.mark.parametrize(
    ('fields', 'expected'),
    [
        ({'code_changed': True}, (rd.ACTION_UPGRADE, 'idle_and_stale')),
        ({'code_changed': 'true'}, (rd.ACTION_UPGRADE, 'idle_and_stale')),
        ({'code_changed': True, 'in_flight': 1}, (rd.ACTION_UPGRADE, 'busy_and_stale')),
        ({'code_changed': False}, (rd.ACTION_NOOP, 'already_current')),
        ({'code_changed': 'unknown'}, (rd.ACTION_DEFER, 'age_unknown')),
        ({'code_changed': 'unknown', 'binary_diverges': True}, (rd.ACTION_UPGRADE, 'idle_and_stale')),
        ({'code_changed': True, 'in_flight': 'unknown'}, (rd.ACTION_DEFER, 'counts_unknown')),
        ({'code_changed': True, 'upgrade': 'pending', 'in_flight': 1}, (rd.ACTION_DEFER, 'upgrade_pending')),
    ],
    ids=[
        'changed-code',
        'changed-code-as-text',
        'changed-code-busy',
        'control-same-code',
        'no-digest',
        'no-digest-other-path',
        'changed-code-counts-unknown',
        'upgrade-already-pending',
    ],
)
def test_the_decision_reads_the_changed_code_and_the_pending_upgrade(fields, expected):
    decision = rd.decide(_status(**fields))

    assert (decision.action, decision.reason) == expected


def test_a_status_without_the_field_reads_as_it_did_before():
    status = _status()
    del status['code_changed']

    assert rd.decide(status) == rd.ReconcileDecision(rd.ACTION_NOOP, 'already_current')


def test_a_busy_stale_server_is_asked_and_the_pending_upgrade_is_deferred(marker):
    runner = _Runner(_pending_result())

    summary = rd.reconcile(
        status_reader=lambda: _status(code_changed=True, in_flight=1, queued=2),
        action_runner=runner,
        marker=marker,
        now=NOW,
    )

    stored = rd.read_marker(marker)
    assert runner.calls == ['upgrade']
    assert (summary['reconcile_result'], summary['reason'], summary['owed']) == ('deferred', 'upgrade_pending', True)
    assert stored is not None
    assert (stored['reason'], stored['in_flight'], stored['queued']) == ('upgrade_pending', 1, 2)
    assert 'no build was ended' in summary['display_detail']


def test_a_second_reconcile_during_the_pending_upgrade_asks_for_nothing(marker):
    runner = _Runner(_pending_result())
    busy = _status(code_changed=True, in_flight=1)
    rd.reconcile(status_reader=lambda: busy, action_runner=runner, marker=marker, now=NOW)

    summary = rd.reconcile(
        status_reader=lambda: {**busy, 'upgrade': 'pending'}, action_runner=runner, marker=marker, now=NOW
    )

    stored = rd.read_marker(marker)
    assert runner.calls == ['upgrade']
    assert (summary['action'], summary['reason']) == (rd.ACTION_DEFER, 'upgrade_pending')
    assert stored is not None
    assert (stored['reason'], stored['defer_count']) == ('upgrade_pending', 2)


def test_the_marker_goes_away_when_a_later_read_shows_the_new_version(marker):
    runner = _Runner(_pending_result())
    rd.reconcile(
        status_reader=lambda: _status(code_changed=True, in_flight=1), action_runner=runner, marker=marker, now=NOW
    )

    summary = rd.reconcile(status_reader=_status, action_runner=runner, marker=marker, now=NOW)

    assert runner.calls == ['upgrade']
    assert (summary['action'], summary.get('owed_cleared')) == (rd.ACTION_NOOP, True)
    assert not marker.exists()


def test_a_server_of_unknown_age_is_left_alone_and_named(marker):
    runner = _Runner(_pending_result())

    summary = rd.reconcile(
        status_reader=lambda: _status(code_changed='unknown'), action_runner=runner, marker=marker, now=NOW
    )

    assert runner.calls == []
    assert (summary['reason'], summary['owed']) == ('age_unknown', True)
    assert 'age is unknown' in summary['display_detail']
