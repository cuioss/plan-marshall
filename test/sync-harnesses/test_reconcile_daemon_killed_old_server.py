#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""An upgrade that ended an old server by force and started the new one is a reconcile that worked."""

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


def _upgraded(old_daemon_killed: bool) -> dict:
    return {
        'status': 'success',
        'action': 'upgrade',
        'already_running': False,
        'running': True,
        'drain_exited': False,
        'old_daemon_killed': old_daemon_killed,
        'serving': 'new',
    }


@pytest.mark.parametrize(
    ('old_daemon_killed', 'failed'),
    [(True, False), (False, True)],
    ids=['the-old-server-was-ended-by-force', 'control-the-old-server-was-left'],
)
def test_an_old_server_ended_by_force_is_no_failed_drain(tmp_path, old_daemon_killed, failed):
    """A drain that did not end is a failure only while the old server was not ended another way."""
    marker = tmp_path / rd.RECONCILE_MARKER_FILENAME

    summary = rd.reconcile(
        status_reader=lambda: dict(_STALE),
        action_runner=lambda _action: _upgraded(old_daemon_killed),
        marker=marker,
        now='2000-01-01T00:00:00Z',
    )

    assert (summary['reconcile_result'] == 'failed', rd.read_marker(marker) is not None) == (failed, failed)
