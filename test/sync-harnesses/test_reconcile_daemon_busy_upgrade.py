#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""An upgrade that the server refused because it builds is a deferred reconcile, not a failed one."""

from __future__ import annotations

import pytest

from marketplace.targets.claude import reconcile_daemon as rd

_STALE = {
    'status': 'success',
    'running': True,
    'registered': True,
    'running_binary_path': '/cache/old/marshalld.py',
    'resolved_binary_path': '/cache/new/marshalld.py',
    'binary_diverges': True,
    'in_flight': 0,
    'queued': 0,
}


def _refused(reason: str) -> dict:
    return {'status': 'error', 'action': 'upgrade', 'reason': reason, 'error': reason, 'message': reason}


@pytest.mark.parametrize(
    ('reason', 'result', 'marker_reason'),
    [('builds_in_flight', 'deferred', 'busy'), ('drain_did_not_exit', 'failed', 'reconcile_failed')],
    ids=['the-server-builds', 'control-the-drain-did-not-exit'],
)
def test_an_upgrade_refused_for_its_builds_is_deferred(tmp_path, reason, result, marker_reason):
    """A build that arrived after the status was read defers the reconcile; any other refusal still fails it."""
    marker = tmp_path / rd.RECONCILE_MARKER_FILENAME

    summary = rd.reconcile(
        status_reader=lambda: dict(_STALE),
        action_runner=lambda _action: _refused(reason),
        marker=marker,
        now='2000-01-01T00:00:00Z',
    )

    stored = rd.read_marker(marker)
    assert stored is not None
    assert (summary['reconcile_result'], summary['owed'], stored['reason']) == (result, True, marker_reason)
    assert ('failure_reason' in summary, 'FAILED' in summary['display_detail']) == (
        (False, False) if result == 'deferred' else (True, True)
    )
