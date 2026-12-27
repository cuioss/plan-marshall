#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The view of the queue estimates an in-process build from the runs of the same build.

The same arguments under another working directory or environment are another build
with a history of its own. The lock record of an in-process build states that variant,
and its row in the view is estimated from the runs that carry it.
"""

from __future__ import annotations

import pytest
from _build_daemon_fixtures import NOTATION, Server

_IN_A_SUBDIRECTORY = 'working-dir=sub'


@pytest.fixture
def server(tmp_path, monkeypatch) -> Server:
    return Server(tmp_path, monkeypatch)


@pytest.mark.parametrize(
    ('record', 'estimate'),
    [({'variant': _IN_A_SUBDIRECTORY}, 50), ({'variant': ''}, 20), ({}, 20)],
    ids=['a-build-in-a-subdirectory', 'control-the-plain-build', 'control-a-record-without-a-variant'],
)
def test_an_in_process_build_is_estimated_from_the_runs_of_its_own_variant(server, record, estimate):
    """A lock record that states a variant is estimated from that variant's runs, any other from the plain ones."""

    async def scenario(server):
        server.register('a')
        server.daemon._history.record(NOTATION, server.tree('a'), 'verify', 20)
        server.daemon._history.record(NOTATION, server.tree('a'), 'verify', 50, _IN_A_SUBDIRECTORY)

        assert server.in_process('a/w1', notation=NOTATION, **record)
        rows = (await server.queue())['builds']

        assert [row['estimate_seconds'] for row in rows] == [estimate]

    server.run(scenario)
