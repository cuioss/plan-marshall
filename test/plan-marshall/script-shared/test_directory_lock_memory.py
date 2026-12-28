#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""What ``directory_lock`` does with a build that memory holds back.

The acquire is a stand-in that answers what the test scripts, so no test waits and
none depends on the memory of the machine.
"""

from __future__ import annotations

import _build_queue_slot
import pytest

# The lock itself is under test; its acquire and release are stand-ins, so no shared file is touched.
pytestmark = pytest.mark.real_directory_lock

MEMORY = {
    'status': 'success',
    'admission': 'blocked',
    'waiting_reason': 'memory',
    'waiting_on': {},
    'memory': {'available_mb': 900, 'required_mb': 1000},
}
DIRECTORY = {
    'status': 'success',
    'admission': 'blocked',
    'waiting_reason': 'directory',
    'waiting_on': {'plan_id': 'other', 'pid': 1, 'held_seconds': 5, 'command': 'verify'},
}
ADMITTED = {'status': 'success', 'admission': 'admitted', 'waiting_reason': '', 'waiting_on': {}}


class _Lock:
    """A per-directory lock that answers a memory wait until it is asked without the rule."""

    def __init__(self, monkeypatch, *, without_the_rule: dict, with_the_rule: dict = MEMORY) -> None:
        self.asked: list[bool] = []
        self.released = 0
        self._answers = {True: without_the_rule, False: with_the_rule}
        monkeypatch.setattr(_build_queue_slot, '_directory_acquire', self._acquire)
        monkeypatch.setattr(_build_queue_slot, '_directory_release', self._release)
        monkeypatch.setattr(_build_queue_slot, '_DIRECTORY_POLL_SECONDS', 0)

    def _acquire(self, *_args, ignore_memory: bool = False, **_build) -> dict:
        self.asked.append(ignore_memory)
        return dict(self._answers[ignore_memory])

    def _release(self, *_args) -> None:
        self.released += 1


def test_a_build_starts_when_its_wait_bound_ends_on_memory_alone(monkeypatch, tmp_path, capsys):
    lock = _Lock(monkeypatch, without_the_rule=ADMITTED)

    with _build_queue_slot.directory_lock(str(tmp_path), timeout_seconds=0):
        started = True

    assert started
    assert lock.asked == [False, True]
    assert 'the wait for memory ran out' in capsys.readouterr().err


def test_within_its_bound_the_build_keeps_waiting_and_names_memory_once(monkeypatch, tmp_path, capsys):
    """The control of the bound: the rule is asked again until memory is back.

    The available amount is another one at every ask, and is no reason to say it again.
    """
    lock = _Lock(monkeypatch, without_the_rule=ADMITTED)
    later = {**MEMORY, 'memory': {'available_mb': 901, 'required_mb': 1000}}
    answers = iter([MEMORY, later, ADMITTED])
    monkeypatch.setattr(
        _build_queue_slot,
        '_directory_acquire',
        lambda *_a, **build: lock.asked.append(build['ignore_memory']) or next(answers),
    )

    with _build_queue_slot.directory_lock(str(tmp_path), timeout_seconds=60):
        pass

    assert lock.asked == [False, False, False]
    noted = capsys.readouterr().err
    assert noted.count('[BUILD-QUEUE] waiting (memory)') == 1
    assert '[BUILD-QUEUE] waiting (memory): available 900 MiB, required more than 1000 MiB' in noted


def test_a_build_that_its_directory_holds_back_too_still_fails_at_the_bound(monkeypatch, tmp_path):
    lock = _Lock(monkeypatch, without_the_rule=DIRECTORY)

    with pytest.raises(_build_queue_slot.DirectoryBusy) as raised:
        with _build_queue_slot.directory_lock(str(tmp_path), timeout_seconds=0):
            pass

    assert raised.value.reason == 'directory'
    assert lock.asked == [False, True]
    assert lock.released == 1
