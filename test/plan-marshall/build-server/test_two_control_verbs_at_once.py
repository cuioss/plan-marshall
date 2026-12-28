#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A verb that kills a server and ends its builds does so only while no other verb can start one.

The server is a real one that hangs, so it has to be killed. The other verb is the start
lock, held by the test.
"""

from __future__ import annotations

import os
import signal
import time
from argparse import Namespace
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from _real_server import Site, control, gone


@pytest.fixture
def site(monkeypatch):
    site = Site(monkeypatch)
    try:
        yield site
    finally:
        site.close()


@pytest.fixture
def signals(monkeypatch) -> list[int]:
    """The signals the verb under test sent, which still reach the server."""
    sent: list[int] = []
    send = control._signal

    def note(pid: int, signum: int) -> Any:
        sent.append(signum)
        return send(pid, signum)

    monkeypatch.setattr(control, '_signal', note)
    return sent


@pytest.mark.parametrize('busy', [True, False], ids=['another-verb-has-the-lock', 'control-none-has'])
@pytest.mark.parametrize('verb', ['stop', 'upgrade'])
def test_a_hanging_server_is_left_alone_while_another_verb_may_start_one(site, monkeypatch, signals, verb, busy):
    """The builds that are ended after the kill could be those of the server the other verb starts."""
    monkeypatch.setattr(control, '_START_LOCK_WAIT_SECONDS', 0.2)
    monkeypatch.setattr(control, '_DRAIN_GRACE_SECONDS', 0.5)
    monkeypatch.setattr(control, '_STOP_GRACE_SECONDS', 2.0)
    old = site.start()
    os.kill(old, signal.SIGSTOP)
    lock = control._acquire_start_lock() if busy else None
    try:
        result = getattr(control, f'run_{verb}')(Namespace(force=True))
    finally:
        control._release_start_lock(lock)

    if busy:
        assert (result['status'], result['reason'], result['error']) == ('error', *['server_changing'] * 2)
        assert (result['pid'], signals) == (old, [])
        os.kill(old, signal.SIGCONT)
        assert site.serving() == old
    else:
        assert (result['status'], signals, gone([old])) == ('success', [signal.SIGTERM, signal.SIGKILL], True)


def test_a_stop_waits_until_the_other_verb_is_done(site, signals):
    """Its answer is then the ordinary one, and nothing was signalled before."""
    old = site.start()
    lock = control._acquire_start_lock()
    seen: list[list[int]] = []

    def finish() -> None:
        time.sleep(0.5)
        seen.append(list(signals))
        control._release_start_lock(lock)

    with ThreadPoolExecutor(max_workers=1) as other:
        done = other.submit(finish)
        result = control.run_stop(Namespace())
        done.result(timeout=5)

    assert (result['status'], result['was_running'], result['pid']) == ('success', True, old)
    assert (seen, signals[0], gone([old])) == ([[]], signal.SIGTERM, True)
