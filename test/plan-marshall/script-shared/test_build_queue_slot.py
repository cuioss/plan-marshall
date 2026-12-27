# SPDX-License-Identifier: FSL-1.1-ALv2
# ruff: noqa: I001
#!/usr/bin/env python3
"""Tests for ``script-shared/scripts/build/_build_queue_slot.py`` (D6).

The build-queue slot wrapper is a pure concurrency limiter: it participates in
the cluster build queue ONLY when ``plan_id`` names a REAL plan, and writes no
terminal-title state. For a plan-less id — falsy OR the ``NO_PLAN`` sentinel —
it is a pure no-op passthrough so plan-less builds run completely unchanged.
These tests cover:

* **No-op passthrough** — a falsy plan_id AND the truthy ``NO_PLAN`` sentinel
  each yield immediately with ZERO queue interaction (the
  backward-compatibility guarantee), while a real plan id still acquires.
* **Admit-immediately** — an ``admitted`` acquire runs the body and releases the
  slot in the ``finally``.
* **Block-then-admit** — a ``blocked`` acquire sleeps (mocked to 0), re-polls,
  and admits on a later poll.
* **Retries exhausted** — staying ``blocked`` past ``max_retries`` releases the
  queued id and raises :class:`BuildQueueTimeout`.
* **Always-release** — the slot is released even when the wrapped body raises.
* **No title-token machinery** — the queue exposes none of the
  ``_set_title_token`` / ``_clear_title_token`` / ``_push_title_token`` symbols.
* **max_retries resolution** — read from marshal.json with a 10 fallback.
* **_emit_queue_timeout** — renders a structured ``queue_saturated`` error.
* **Queue warnings reach BOTH sinks, exactly once per invocation** — each
  ``acquire`` warning is surfaced to stderr AND the plan work log, deduplicated
  by ``code`` across the blocked re-polls, so a build that waits does not repeat
  the identical warning once per poll. Two distinct codes are both surfaced (the
  matched control proving the collapse is per-code, not "at most one"), an empty
  or absent ``warnings`` key surfaces nothing, a plan-less build writes no
  work-log line, a malformed entry is skipped rather than raised on, and a
  warning never blocks the build.
* **A raising stderr sink cannot leak an admitted slot** — the sink is
  best-effort by the emitter's own stated contract, asserted against the REAL
  machine-global queue (staged under ``tmp_path``) because the leak is a state
  leak in ``build-queue.json`` that a mocked acquire/release seam cannot see. The
  guard is ``Exception``-scoped, so a ``KeyboardInterrupt`` from the same sink
  still propagates and aborts the build — and it still leaves NO entry behind,
  because the cleanup scope releases and re-raises rather than swallowing. The
  in-loop call site is covered too: both surfacing sites sit inside that scope,
  so which one raises no longer decides whether the entry leaks.

The queue acquire/release seam (``_acquire`` / ``_release_raw``) is mocked
directly, so the tests are independent of whether the queue is reached by a
file-path import or the executor. Every wait-loop test patches ``time.sleep`` to
a no-op so the 60s wait is never slept.

The end-to-end ``cmd_run`` saturation case leaves ``execution_mode`` at its
``auto`` default and depends on the autouse ``_neutralize_daemon_routing``
fixture in ``test/conftest.py`` to hold the D5 ``_route_to_daemon`` seam at its
non-routing outcome — without it, a host with marshalld registered and ready
would route the build away before ``build_queue_slot`` is ever reached.
"""

from __future__ import annotations

import argparse
import json
import os
import threading
import time
from pathlib import Path

import pytest

import _build_queue_slot as bqs
from _build_queue_slot import BuildQueueTimeout, build_queue_slot
from _poll_until import poll_until
from _resolve_project_dir_fixtures import NO_PLAN_SENTINEL


class _QueueDouble:
    """Scriptable acquire/release double installed over the ``_acquire`` and
    ``_release_raw`` seams. Acquire responses are popped left-to-right (the last
    repeats); every release is recorded."""

    def __init__(self, acquire_responses: list[dict]):
        self._acquire_responses = list(acquire_responses)
        self.acquire_calls: list[str] = []
        self.acquire_tokens: list[str | None] = []
        self.release_calls: list[tuple[str, str]] = []

    def acquire(self, plan_id: str, token: str | None = None) -> dict:
        self.acquire_calls.append(plan_id)
        self.acquire_tokens.append(token)
        if not self._acquire_responses:
            return {'status': 'error', 'error': 'no scripted acquire response'}
        return self._acquire_responses.pop(0) if len(self._acquire_responses) > 1 else self._acquire_responses[0]

    def release(self, plan_id: str, admission_id: str) -> dict:
        self.release_calls.append((plan_id, admission_id))
        return {'status': 'success', 'action': 'released'}

    @property
    def released_ids(self) -> list[str]:
        return [aid for _plan, aid in self.release_calls]


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch):
    """Never actually sleep 60s in a unit test — patch time.sleep to a no-op."""
    monkeypatch.setattr(bqs.time, 'sleep', lambda _s: None)


def _install_queue(monkeypatch: pytest.MonkeyPatch, double: _QueueDouble) -> None:
    monkeypatch.setattr(bqs, '_acquire', double.acquire)
    monkeypatch.setattr(bqs, '_release_raw', double.release)


#: The three shapes a plan-less build's ``plan_id`` arrives in. The ids are
#: stated rather than left to pytest: the empty-string row generates no readable
#: id of its own, so the report would name it only by position.
_PLAN_LESS_PLAN_IDS = [None, '', NO_PLAN_SENTINEL]

_PLAN_LESS_PLAN_ID_IDS = [
    'no-plan-id-attribute-value-at-all',
    'an-empty-plan-id',
    'the-explicit-no-plan-sentinel',
]


@pytest.mark.parametrize('plan_id', _PLAN_LESS_PLAN_IDS, ids=_PLAN_LESS_PLAN_ID_IDS)
def test_no_plan_id_is_pure_noop(monkeypatch, plan_id):
    """A plan-less id yields with ZERO queue interaction — plan-less builds run
    completely unchanged.

    ``NO_PLAN`` is the case that matters and the reason "falsy is the only
    no-op" is no longer the rule: ``build_main`` now resolves every absent
    ``--plan-id`` to that sentinel, and the sentinel is TRUTHY. A falsiness-only
    guard would therefore enrol every ad-hoc CLI build in the shared
    machine-global queue and serialize work that has always run free.
    """
    double = _QueueDouble([])
    _install_queue(monkeypatch, double)

    ran = False
    with build_queue_slot(plan_id):
        ran = True

    assert ran is True
    assert double.acquire_calls == []
    assert double.release_calls == []


def test_a_real_plan_id_still_acquires_a_slot(monkeypatch):
    """The sentinel carve-out is narrow: a REAL plan id still queues.

    Without this counter-case a guard that skipped the queue unconditionally
    would satisfy every no-op assertion above while silently disabling the
    concurrency limiter for every plan-scoped build.
    """
    double = _QueueDouble([{'status': 'success', 'admission': 'admitted', 'id': 'P:uuid-real'}])
    _install_queue(monkeypatch, double)

    with build_queue_slot('a-real-plan'):
        pass

    assert double.acquire_calls == ['a-real-plan']
    assert double.released_ids == ['P:uuid-real']


def test_queue_exposes_no_title_token_symbols():
    """The build queue is a pure concurrency limiter and writes no terminal-title
    state — none of the title-token seams exist on the module."""
    assert not hasattr(bqs, '_set_title_token')
    assert not hasattr(bqs, '_push_title_token')
    assert not hasattr(bqs, '_clear_title_token')


def test_admitted_runs_body_and_releases(monkeypatch):
    """An ``admitted`` acquire runs the body, then releases the slot in the
    finally."""
    double = _QueueDouble([{'status': 'success', 'admission': 'admitted', 'id': 'P:uuid-1'}])
    _install_queue(monkeypatch, double)

    ran = False
    with build_queue_slot('P'):
        ran = True

    assert ran is True
    assert 'P:uuid-1' in double.released_ids


def test_blocked_then_admitted_polls_and_runs(monkeypatch):
    """A blocked acquire sleeps (mocked), re-polls WITHOUT releasing, and admits
    on the second poll."""
    double = _QueueDouble(
        [
            {'status': 'success', 'admission': 'blocked', 'id': 'P:uuid-A'},
            {'status': 'success', 'admission': 'admitted', 'id': 'P:uuid-B'},
        ]
    )
    _install_queue(monkeypatch, double)

    ran = False
    with build_queue_slot('P'):
        ran = True

    assert ran is True
    # The blocked id is NOT released before re-polling — re-poll is idempotent so
    # the plan keeps its FIFO position. Only the final admitted id is released in
    # the finally.
    assert 'P:uuid-A' not in double.released_ids
    assert double.released_ids == ['P:uuid-B']


def test_blocked_poll_loop_never_releases_to_preserve_fifo(monkeypatch):
    """FIFO-preservation across retries: while blocked, the wrapper re-polls
    acquire WITHOUT ever releasing the queued id, so the plan's waiting entry
    keeps its FIFO position. The release-in-loop (which shuffled the plan to the
    back of the queue on every poll) is gone — only the FINAL queued id is
    released, in the finally / exhaustion path."""
    double = _QueueDouble(
        [
            {'status': 'success', 'admission': 'blocked', 'id': 'P:uuid-A'},
            {'status': 'success', 'admission': 'blocked', 'id': 'P:uuid-A'},
            {'status': 'success', 'admission': 'blocked', 'id': 'P:uuid-A'},
            {'status': 'success', 'admission': 'admitted', 'id': 'P:uuid-A'},
        ]
    )
    _install_queue(monkeypatch, double)

    with build_queue_slot('P'):
        pass

    # Three blocked re-polls before admission, but ZERO releases happened inside
    # the loop — the plan never gave up its queue position. The only release is
    # the final cleanup of the admitted id in the finally.
    assert double.released_ids == ['P:uuid-A']
    # Four acquire calls total (initial + three retries) all for the same plan,
    # and all carrying ONE per-invocation token: the token is what identifies this
    # invocation across the re-polls now that identity is per invocation, not per
    # plan.
    assert double.acquire_calls == ['P', 'P', 'P', 'P']
    assert len(set(double.acquire_tokens)) == 1
    assert double.acquire_tokens[0] is not None


def test_sleep_called_once_per_retry(monkeypatch):
    """time.sleep fires exactly once between each blocked poll and the re-poll."""
    sleeps: list[int] = []
    monkeypatch.setattr(bqs.time, 'sleep', lambda s: sleeps.append(s))
    double = _QueueDouble(
        [
            {'status': 'success', 'admission': 'blocked', 'id': 'P:uuid-A'},
            {'status': 'success', 'admission': 'blocked', 'id': 'P:uuid-B'},
            {'status': 'success', 'admission': 'admitted', 'id': 'P:uuid-C'},
        ]
    )
    _install_queue(monkeypatch, double)

    with build_queue_slot('P'):
        pass

    # Two blocked polls before admission → two sleeps, each the 60s constant.
    assert sleeps == [bqs._WAIT_SECONDS, bqs._WAIT_SECONDS]


def test_retries_exhausted_raises_and_releases(monkeypatch):
    """Staying blocked past max_retries releases the queued id and raises
    BuildQueueTimeout — the body never runs."""
    monkeypatch.setattr(bqs, '_resolve_max_retries', lambda: 2)
    double = _QueueDouble([{'status': 'success', 'admission': 'blocked', 'id': 'P:uuid-X'}])
    _install_queue(monkeypatch, double)

    ran = False
    with pytest.raises(BuildQueueTimeout) as excinfo:
        with build_queue_slot('P'):
            ran = True

    assert ran is False
    assert excinfo.value.plan_id == 'P'
    assert excinfo.value.max_retries == 2
    # The final queued id was released as cleanup.
    assert 'P:uuid-X' in double.released_ids


def test_acquire_error_is_hard_failure(monkeypatch):
    """An acquire that cannot reach the queue is a hard failure (not best-effort)
    — the build must never silently bypass the concurrency limiter."""
    double = _QueueDouble([{'status': 'error', 'error': 'queue unreachable'}])
    _install_queue(monkeypatch, double)

    with pytest.raises(RuntimeError, match='queue unreachable'):
        with build_queue_slot('P'):
            pass


def test_acquire_error_mid_wait_releases_queued_id(monkeypatch):
    """A hard acquire failure DURING the retry loop releases the already-queued
    admission id instead of leaking it. The wait runs OUTSIDE build_queue_slot's
    finally, so _wait_for_admission must release the queued waiting entry itself
    on any non-return exit — otherwise the slot leaks until reaped."""
    monkeypatch.setattr(bqs, '_resolve_max_retries', lambda: 3)
    double = _QueueDouble(
        [
            {'status': 'success', 'admission': 'blocked', 'id': 'P:uuid-Q'},
            {'status': 'error', 'error': 'queue vanished mid-wait'},
        ]
    )
    _install_queue(monkeypatch, double)

    with pytest.raises(RuntimeError, match='queue vanished mid-wait'):
        with build_queue_slot('P'):
            pass

    # The queued waiting entry from the initial blocked acquire was released as
    # cleanup before the RuntimeError propagated — no leaked waiting slot.
    assert 'P:uuid-Q' in double.released_ids


def test_body_exception_still_releases(monkeypatch):
    """A body that raises still releases the slot in the finally."""
    double = _QueueDouble([{'status': 'success', 'admission': 'admitted', 'id': 'P:uuid-1'}])
    _install_queue(monkeypatch, double)

    with pytest.raises(ValueError, match='boom'):
        with build_queue_slot('P'):
            raise ValueError('boom')

    assert 'P:uuid-1' in double.released_ids


def test_release_failure_is_logged_not_raised(monkeypatch):
    """A release that fails is logged at WARNING but never raises — the build
    has already finished."""
    double = _QueueDouble([{'status': 'success', 'admission': 'admitted', 'id': 'P:uuid-1'}])
    _install_queue(monkeypatch, double)
    monkeypatch.setattr(bqs, '_release_raw', lambda _p, _i: {'status': 'error', 'error': 'queue gone'})

    # The release error is logged at WARNING, never raised — entering and exiting
    # the slot without an exception is the assertion.
    with build_queue_slot('P'):
        pass


# =============================================================================
# Queue warnings reach BOTH sinks, exactly once per invocation
# =============================================================================

#: The demoted-key warning the queue attaches to every acquire result while the
#: caller's marshal.json still carries the inert key.
_DEMOTION_WARNING = {
    'code': 'per_repo_max_slots_not_in_effect',
    'message': 'marshal.json sets build.queue.max_slots=1, which is NOT in effect',
}

_OTHER_WARNING = {'code': 'some_other_condition', 'message': 'a different condition entirely'}


def _admitted(warnings: list[dict] | None = None, entry_id: str = 'P:uuid-1') -> dict:
    """Build an ``admitted`` acquire result, optionally carrying ``warnings``."""
    result: dict = {'status': 'success', 'admission': 'admitted', 'id': entry_id}
    if warnings is not None:
        result['warnings'] = warnings
    return result


def _blocked(warnings: list[dict] | None = None, entry_id: str = 'P:uuid-1') -> dict:
    """Build a ``blocked`` acquire result, optionally carrying ``warnings``."""
    result: dict = {'status': 'success', 'admission': 'blocked', 'id': entry_id}
    if warnings is not None:
        result['warnings'] = warnings
    return result


@pytest.fixture
def work_log(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    """Capture ``log_entry`` calls instead of writing to a real plan work log."""
    calls: list[tuple] = []
    monkeypatch.setattr(bqs, 'log_entry', lambda *args: calls.append(args))
    return calls


def test_a_warning_reaches_stderr_and_the_work_log(monkeypatch, capsys, work_log):
    """Both sinks, because neither alone is sufficient.

    stderr is the only sink a build subprocess has without a configured logging
    handler; the work log is the PERSISTENT record a later "why was my cap
    ignored?" scan reads. Emitting to one only would either lose the warning
    from the live run or lose it from the audit trail.
    """
    _install_queue(monkeypatch, _QueueDouble([_admitted([_DEMOTION_WARNING])]))

    with build_queue_slot('P'):
        pass

    assert _DEMOTION_WARNING['message'] in capsys.readouterr().err
    assert len(work_log) == 1
    assert work_log[0][0] == 'work'
    assert work_log[0][1] == 'P'
    assert work_log[0][2] == 'WARNING'
    assert _DEMOTION_WARNING['message'] in work_log[0][3]


def test_a_warning_is_surfaced_exactly_once_across_blocked_re_polls(monkeypatch, capsys, work_log):
    """Four acquires carrying the SAME warning produce ONE line in each sink.

    This is the deduplication assertion and the reason it is keyed on ``code``:
    a blocked build re-polls once per wait interval, so a per-acquire emission
    would repeat the identical warning for the whole wait and bury the rest of
    the build output under it.
    """
    monkeypatch.setattr(bqs, '_resolve_max_retries', lambda: 5)
    _install_queue(
        monkeypatch,
        _QueueDouble(
            [
                _blocked([_DEMOTION_WARNING]),
                _blocked([_DEMOTION_WARNING]),
                _blocked([_DEMOTION_WARNING]),
                _admitted([_DEMOTION_WARNING]),
            ]
        ),
    )

    with build_queue_slot('P'):
        pass

    assert capsys.readouterr().err.count(_DEMOTION_WARNING['message']) == 1
    assert len(work_log) == 1


def test_two_distinct_codes_are_both_surfaced(monkeypatch, capsys, work_log):
    """The matched control for the dedup test: it collapses by CODE, not to one.

    Without this, the assertion above would pass equally against an
    implementation that emitted at most one warning ever — which would silently
    swallow every condition after the first.
    """
    _install_queue(monkeypatch, _QueueDouble([_admitted([_DEMOTION_WARNING, _OTHER_WARNING])]))

    with build_queue_slot('P'):
        pass

    err = capsys.readouterr().err
    assert _DEMOTION_WARNING['message'] in err
    assert _OTHER_WARNING['message'] in err
    assert len(work_log) == 2


def test_an_empty_warnings_list_surfaces_nothing(monkeypatch, capsys, work_log):
    """A migrated repository gets no noise — the common case must stay silent."""
    _install_queue(monkeypatch, _QueueDouble([_admitted([])]))

    with build_queue_slot('P'):
        pass

    assert capsys.readouterr().err == ''
    assert work_log == []


def test_an_absent_warnings_key_surfaces_nothing(monkeypatch, capsys, work_log):
    """A result predating the ``warnings`` field must not crash the build.

    The queue always sends the key now, so this is the defensive boundary for a
    stale in-process copy — a warning is a report, and failing a legitimately
    admitted build over a missing report field would be the wrong trade.
    """
    _install_queue(monkeypatch, _QueueDouble([_admitted()]))

    with build_queue_slot('P'):
        pass

    assert capsys.readouterr().err == ''
    assert work_log == []


@pytest.mark.parametrize('plan_id', _PLAN_LESS_PLAN_IDS, ids=_PLAN_LESS_PLAN_ID_IDS)
def test_a_plan_less_build_writes_no_work_log_line(monkeypatch, capsys, work_log, plan_id):
    """A plan-less build has no plan work log to write to, and writes none.

    It never reaches the queue at all (the no-op passthrough), so there is no
    acquire result to carry a warning — the backward-compatibility guarantee
    covers the reporting surface too, not just the slot.
    """
    _install_queue(monkeypatch, _QueueDouble([_admitted([_DEMOTION_WARNING])]))

    with build_queue_slot(plan_id):
        pass

    assert work_log == []
    assert capsys.readouterr().err == ''


def test_a_warning_never_blocks_the_build(monkeypatch, work_log):
    """Reporting is not gating: the body still runs and the slot still releases."""
    double = _QueueDouble([_admitted([_DEMOTION_WARNING])])
    _install_queue(monkeypatch, double)

    ran = False
    with build_queue_slot('P'):
        ran = True

    assert ran is True
    assert double.released_ids == ['P:uuid-1']


@pytest.mark.parametrize(
    'malformed',
    [
        pytest.param(['not-a-dict'], id='entry-is-not-a-mapping'),
        pytest.param([{'message': 'no code'}], id='entry-has-no-code'),
        pytest.param([{'code': 'no_message'}], id='entry-has-no-message'),
        pytest.param([{'code': 1, 'message': 2}], id='entry-fields-are-not-strings'),
    ],
)
def test_a_malformed_warning_entry_is_skipped_not_raised(monkeypatch, capsys, work_log, malformed):
    """A queue result that fails to describe itself must not fail the build."""
    _install_queue(monkeypatch, _QueueDouble([_admitted(malformed)]))

    ran = False
    with build_queue_slot('P'):
        ran = True

    assert ran is True
    assert work_log == []


# =============================================================================
# A raising stderr sink cannot leak an admitted slot
# =============================================================================

#: A valid kebab-case plan id for the real-queue tests. It must satisfy
#: ``input_validation.is_valid_plan_id`` because the queue's liveness predicates
#: reject anything else before they look at the filesystem.
_REAL_QUEUE_PLAN_ID = 'build-queue-slot-sink-probe'


def _print_raising_oserror(*_args, **_kwargs) -> None:
    """Stand in for ``print`` and fail the way a closed or full stderr fails."""
    raise OSError('stderr is gone')


def _print_raising_keyboard_interrupt(*_args, **_kwargs) -> None:
    """Stand in for ``print`` and fail the way an interrupt mid-write fails."""
    raise KeyboardInterrupt


@pytest.fixture
def real_queue(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Drive the REAL ``build_queue`` against an isolated machine-global home.

    The ``_QueueDouble`` used everywhere above replaces the acquire/release seam,
    so it can observe the CALLS but not the persisted state — and the leak these
    tests pin is a leaked ``active`` entry in ``build-queue.json``. Asserting that
    the file holds no surviving entry therefore needs the real reader/writer.

    Every path the queue resolves is redirected under ``tmp_path`` so the suite
    never touches the developer's real ``~/.plan-marshall/build-queue.json`` and
    stays safe under ``-n auto``: ``PLAN_MARSHALL_HOME`` moves the queue file and
    the machine-global cap, ``PLAN_BASE_DIR`` moves holder liveness, the
    ``main_checkout_root`` pin moves the stamped ``project_root``, and the staged
    ``marshal.json`` replaces the caller's own repository config. The plan dir is
    created so the holder reads as ALIVE — without it the dead-holder prune would
    reclaim the entry and the release would report a no-op, which would satisfy
    the "nothing survives" assertion for the wrong reason.

    That staged ``marshal.json`` carries the demoted ``build.queue.max_slots``
    key deliberately: it is what makes the acquire result arrive WITH a warning.
    Without one, ``_surface_warnings`` never reaches the sink at all and the
    guard under test is never executed.

    Returns:
        The path to the isolated ``build-queue.json``.
    """
    main_repo = tmp_path / 'main'
    base = main_repo / '.plan' / 'local'
    (base / 'plans' / _REAL_QUEUE_PLAN_ID).mkdir(parents=True)
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(home))
    monkeypatch.setenv('PLAN_BASE_DIR', str(base))

    marshal_path = tmp_path / 'marshal.json'
    marshal_path.write_text(json.dumps({'build': {'queue': {'max_slots': 1}}}), encoding='utf-8')

    build_queue = bqs._load_build_queue()
    monkeypatch.setattr(build_queue, 'main_checkout_root', lambda: main_repo)
    monkeypatch.setattr(build_queue, 'get_marshal_path', lambda: marshal_path)

    return home / 'build-queue.json'


def test_a_raising_stderr_sink_does_not_leak_the_admitted_slot(monkeypatch, real_queue, work_log):
    """A report that cannot be written must not take down an admitted build.

    The exposure is the FIRST ``_surface_warnings`` call, before the wait loop:
    it runs outside ``_wait_for_admission``'s own ``except BaseException`` arm AND
    outside ``build_queue_slot``'s release ``finally``, so an unguarded raise
    there escapes with the slot already ADMITTED and no release path in scope —
    leaking an active entry on the machine-global queue every other checkout on
    the host contends for.

    ``print`` is replaced through the module namespace rather than by swapping
    ``sys.stderr`` for a raising stream: the module global shadows the builtin at
    exactly the guarded call site and nowhere else, whereas ``sys.stderr`` is
    process-wide and logging's last-resort handler writes to it, so a raising
    stream would also blow up an unrelated release-failure log line and the test
    could no longer say which write it had broken.
    """
    monkeypatch.setattr(bqs, 'print', _print_raising_oserror, raising=False)

    ran = False
    with build_queue_slot(_REAL_QUEUE_PLAN_ID):
        ran = True

    assert ran is True
    state = json.loads(real_queue.read_text(encoding='utf-8'))
    # No leaked slot: neither an active holder nor a waiting entry survives.
    assert state['active'] == []
    assert state['waiting'] == []
    # Released exactly once — the run_log gets one entry per REAL release, so a
    # single row is both "it was released" and "it was released once".
    assert [row['plan_id'] for row in state['run_log']] == [_REAL_QUEUE_PLAN_ID]
    # The matched control: the guard covers the stderr sink ONLY. The work-log
    # sink still received the warning, so the guard did not swallow the whole
    # emission — and its presence also proves a warning was there to surface,
    # without which this test would pass vacuously.
    assert len(work_log) == 1


def test_a_keyboardinterrupt_from_the_sink_still_propagates(monkeypatch, real_queue, work_log):
    """An interrupt still aborts the build AND still leaves no slot behind.

    Two claims, and the pairing is the whole point. The sink guard stays
    ``Exception``-scoped, so a ``Ctrl-C`` landing during warning output
    propagates: swallowing it there would make an interrupt silently unkillable
    and the build would carry on as though the operator had never asked it to
    stop. But propagating is not the same as leaking — the interrupt travels out
    through ``_wait_for_admission``'s ``except BaseException`` arm, which
    RELEASES the admitted entry and RE-RAISES.

    The queue-state assertions are what make that second claim testable. This
    test previously asserted the propagation and nothing about the queue, so the
    leak it now pins was invisible to the suite: the entry survived on the
    machine-global ``build-queue.json``, where nothing ever reclaims it, and
    every other checkout on the host contended for one slot fewer.

    Releasing-and-re-raising is distinguished from a swallow by the body
    assertion: a swallow would have let the wrapped build RUN.
    """
    monkeypatch.setattr(bqs, 'print', _print_raising_keyboard_interrupt, raising=False)

    ran = False
    with pytest.raises(KeyboardInterrupt):
        with build_queue_slot(_REAL_QUEUE_PLAN_ID):
            ran = True

    # The interrupt fired before the yield, so the build never started. This is
    # the matched control against a swallow, which would have run the body.
    assert ran is False
    state = json.loads(real_queue.read_text(encoding='utf-8'))
    # No leaked entry: neither an active holder nor a waiting entry survives.
    assert state['active'] == []
    assert state['waiting'] == []
    # Released exactly once — one run_log row per REAL release, so a single row
    # is both "it was released" and "it was released once".
    assert [row['plan_id'] for row in state['run_log']] == [_REAL_QUEUE_PLAN_ID]
    # Nothing reached the work-log sink: ``print`` raises ahead of it, and unlike
    # the Exception case above the guard does not swallow, so the emission stops
    # there. The raise itself is what proves a warning was present to surface —
    # without one the sink is never reached and this test could not fail.
    assert work_log == []


def test_a_baseexception_from_an_in_loop_repoll_releases_the_queued_entry(monkeypatch, work_log):
    """The in-loop call site gets the same cleanup — the asymmetry is closed.

    The pre-loop and in-loop ``_surface_warnings`` calls are the same call on the
    same data; only where the ``try`` happened to start ever made one of them
    safe. This covers the second site: a ``BaseException`` from a re-poll's
    warning surfacing releases the QUEUED waiting entry rather than abandoning it
    on the machine-global queue.

    Two DISTINCT warning codes are scripted because the surfacing is deduplicated
    by ``code`` across re-polls — with one code the in-loop call would skip the
    sink entirely, no interrupt would ever be raised, and the test would pass
    while exercising nothing.

    Both blocked responses carry the SAME id, mirroring the real queue: a
    re-acquire for an already-waiting plan reuses its entry in place (that is what
    preserves FIFO), so the id read before the poll is the id that must be
    released.
    """
    double = _QueueDouble(
        [
            _blocked([_DEMOTION_WARNING], entry_id='P:uuid-waiting'),
            _blocked([_OTHER_WARNING], entry_id='P:uuid-waiting'),
        ]
    )
    _install_queue(monkeypatch, double)
    printed: list[str] = []

    def _print_raising_on_the_second_line(line: object = None, *_args, **_kwargs) -> None:
        printed.append(str(line))
        if len(printed) > 1:
            raise KeyboardInterrupt

    monkeypatch.setattr(bqs, 'print', _print_raising_on_the_second_line, raising=False)

    ran = False
    with pytest.raises(KeyboardInterrupt):
        with build_queue_slot('P'):
            ran = True

    assert ran is False
    # The raise really did come from the IN-LOOP call: two lines were attempted,
    # so the pre-loop surfacing completed and the re-poll's is what failed.
    assert len(printed) == 2
    assert _DEMOTION_WARNING['message'] in printed[0]
    assert _OTHER_WARNING['message'] in printed[1]
    # The queued entry is released rather than abandoned on the shared queue.
    assert double.released_ids == ['P:uuid-waiting']
    # Only the first warning reached the work log: the interrupt stopped the
    # second emission at its stderr sink, before the log call.
    assert len(work_log) == 1


#: ``(the marshal.json body ``read_json`` returns, resolved max_retries)``. Only
#: one row configures a usable value; every other shape — a missing block, a
#: non-positive count, a bool (an int SUBCLASS, so it would pass a naive
#: isinstance check), and two non-mapping bodies — must resolve to the default
#: rather than to whatever the malformed value happens to coerce to.
_MAX_RETRIES_CASES = [
    ({}, bqs._DEFAULT_MAX_RETRIES),
    ({'build': {'queue': {'max_retries': 7}}}, 7),
    ({'build': {'queue': {'max_retries': 0}}}, bqs._DEFAULT_MAX_RETRIES),
    ({'build': {'queue': {'max_retries': True}}}, bqs._DEFAULT_MAX_RETRIES),
    (['not', 'a', 'dict'], bqs._DEFAULT_MAX_RETRIES),
    ({'build': 'not-a-dict'}, bqs._DEFAULT_MAX_RETRIES),
]

_MAX_RETRIES_IDS = [
    'no-build-block-at-all',
    'configured-positive-count',
    'non-positive-count',
    'bool-is-not-a-count',
    'config-body-is-not-a-mapping',
    'build-block-is-not-a-mapping',
]


class TestResolveMaxRetries:
    @pytest.mark.parametrize('config,expected', _MAX_RETRIES_CASES, ids=_MAX_RETRIES_IDS)
    def test_max_retries_resolution(self, monkeypatch, config, expected):
        monkeypatch.setattr(bqs, 'read_json', lambda *_a, **_k: config)

        assert bqs._resolve_max_retries() == expected


def test_emit_queue_timeout_renders_structured_error(capsys):
    """The factory's queue-timeout emitter prints a structured queue_saturated
    error and returns a non-zero exit code (the build did not run)."""
    from _build_execute_factory import ERROR_QUEUE_SATURATED, _emit_queue_timeout

    exc = BuildQueueTimeout('P', 10)
    rc = _emit_queue_timeout('python', 'module-tests plan-marshall', 'toon', exc)

    assert rc == 1
    out = capsys.readouterr().out
    assert ERROR_QUEUE_SATURATED in out
    assert 'try again later' in out
    assert 'P' in out


def test_factory_cmd_run_emits_timeout_on_saturation(monkeypatch, capsys):
    """End-to-end through the factory cmd_run: a saturated queue yields the
    structured queue_saturated error without ever running execute_direct."""
    import _build_execute_factory as factory
    from _build_execute import CaptureStrategy

    config = factory.ExecuteConfig(
        tool_name='python',
        unix_wrapper='pw',
        windows_wrapper='pw.bat',
        system_fallback='pwx',
        capture_strategy=CaptureStrategy.STDOUT_REDIRECT,
        build_command_fn=factory.default_build_command_fn,
        scope_fn=lambda a: 'default',
        command_key_fn=factory.default_command_key_fn,
    )

    def _fake_parse_log(_log):  # pragma: no cover - never reached on saturation
        return ([], None, 'SUCCESS')

    _execute_direct, cmd_run = factory.create_execute_handlers(config, _fake_parse_log)

    def _saturated(plan_id, *, token):
        from contextlib import contextmanager

        @contextmanager
        def _cm():
            raise factory.BuildQueueTimeout(plan_id, 10)
            yield  # pragma: no cover

        return _cm()

    monkeypatch.setattr(factory, 'build_queue_slot', _saturated)

    args = argparse.Namespace(command_args='module-tests', plan_id='P', format='toon')
    rc = cmd_run(args)

    assert rc == 1
    assert factory.ERROR_QUEUE_SATURATED in capsys.readouterr().out


# =============================================================================
# D3: every in-process build holds a per-directory lock
# =============================================================================
# The hazard is the shared ``target/``, not the slot budget: two builds of one
# directory must never overlap, and a plan-less build (``NO_PLAN``, which every
# ``--project-dir`` lane build is) takes the lock even though it takes no slot.
# These tests drive the REAL lock against an isolated machine-global store; a
# stubbed acquire would pass at HEAD, where no such lock exists at all.


def _directory_key(directory: Path) -> str:
    return str(directory.resolve())


@pytest.fixture
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate the machine-global queue file and shrink the re-poll interval."""
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('PLAN_MARSHALL_HOME', str(home))
    monkeypatch.setattr(bqs, '_DIRECTORY_POLL_SECONDS', 0.01)
    return home


def _stage_directory_holder(home: Path, directory: Path, **fields) -> None:
    """Stage one in-process holder record in the machine-global queue file."""
    record = {
        'plan_id': 'other-plan',
        'command': 'module-tests',
        'pid': os.getpid(),
        'acquired_at': time.time(),
        **fields,
    }
    (home / 'build-queue.json').write_text(
        json.dumps({'directory_locks': {_directory_key(directory): record}}), encoding='utf-8'
    )


@pytest.mark.real_directory_lock
def test_two_plan_less_builds_of_one_directory_do_not_overlap(tmp_path, isolated_home):
    """Two concurrent NO_PLAN builds of one directory serialise, and the second
    reports the wait it paid.

    The second build asks only once the first holds the directory, and the first ends
    only once the second is recorded as waiting, so the second always waits. The
    first then stays for a moment, in which a second build that was let in starts.
    """
    directory = tmp_path / 'W1'
    directory.mkdir()
    events: list[tuple] = []
    first_holds = threading.Event()
    second_started = threading.Event()
    queue_file = isolated_home / 'build-queue.json'

    def _second_waits() -> bool:
        try:
            state = json.loads(queue_file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return False
        return bool(state.get('directory_waiters'))

    def _build(tag: str) -> None:
        if tag == 'b':
            first_holds.wait(timeout=10)
        with bqs.directory_lock(str(directory), plan_id=NO_PLAN_SENTINEL, command=tag, timeout_seconds=10) as lease:
            events.append(('start', tag, lease.waited_seconds))
            if tag == 'a':
                first_holds.set()
                poll_until(_second_waits, timeout_seconds=10, description='the second build to wait')
                second_started.wait(timeout=0.3)
            else:
                second_started.set()
            events.append(('end', tag))

    threads = [threading.Thread(target=_build, args=(tag,)) for tag in ('a', 'b')]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
        assert not thread.is_alive(), 'a build waited forever — the lock is not re-polled'

    kinds = [event[0] for event in events]
    assert kinds == ['start', 'end', 'start', 'end'], f'builds overlapped: {events}'
    assert [event[1] for event in events] == ['a', 'a', 'b', 'b'], f'the second build ran first: {events}'
    assert events[2][2] > 0, 'the second build never reported its wait'


@pytest.mark.real_directory_lock
def test_a_dead_pid_holder_is_reclaimed(tmp_path, isolated_home):
    """A holder whose process is gone cannot block a directory forever."""
    directory = tmp_path / 'W1'
    directory.mkdir()
    _stage_directory_holder(isolated_home, directory, pid=999_999)

    with bqs.directory_lock(str(directory), plan_id=NO_PLAN_SENTINEL, command='x', timeout_seconds=1) as lease:
        assert lease.waited_seconds >= 0
        # While the lease is held, the record names THIS process — the dead
        # holder was reclaimed and replaced, not kept beside it.
        state = json.loads((isolated_home / 'build-queue.json').read_text(encoding='utf-8'))
        assert state['directory_locks'][_directory_key(directory)]['pid'] == os.getpid()


@pytest.mark.real_directory_lock
def test_an_exhausted_bound_raises_directory_busy_naming_the_holder(tmp_path, isolated_home):
    """A bound that runs out refuses the build BY NAME and never spawns it."""
    directory = tmp_path / 'W1'
    directory.mkdir()
    _stage_directory_holder(isolated_home, directory, acquired_at=time.time() - 30)

    ran = False
    with pytest.raises(bqs.DirectoryBusy) as excinfo:
        with bqs.directory_lock(str(directory), plan_id=NO_PLAN_SENTINEL, command='x', timeout_seconds=0.05):
            ran = True

    assert ran is False, 'the build must never run while its directory is held'
    busy = excinfo.value
    assert busy.holder_plan_id == 'other-plan'
    assert busy.holder_command == 'module-tests'
    assert busy.holder_pid == os.getpid()
    assert busy.holder_seconds >= 30
    # The refused build left NO waiting entry behind: a leaked waiter keeps its
    # FIFO place with a live pid, so the very next build would queue behind a
    # ghost of the one that gave up.
    state = json.loads((isolated_home / 'build-queue.json').read_text(encoding='utf-8'))
    assert state.get('directory_waiters', []) == []
    assert _directory_key(directory) in state['directory_locks'], "the other build's lease is untouched"


@pytest.mark.real_directory_lock
@pytest.mark.parametrize(
    ('holder_alone', 'build_alone', 'reason'), [(True, False, 'no_parallel'), (False, True, 'run_alone')]
)
def test_an_exhausted_run_alone_wait_names_the_build_it_waited_for(
    tmp_path, isolated_home, capsys, holder_alone, build_alone, reason
):
    """The other build works in another directory, and is named once while waiting."""
    _stage_directory_holder(isolated_home, tmp_path / 'elsewhere', no_parallel=holder_alone, job_id='')

    with pytest.raises(bqs.DirectoryBusy) as excinfo:
        with bqs.directory_lock(
            str(tmp_path / 'W1'), plan_id='mine', command='x', timeout_seconds=0.05, no_parallel=build_alone
        ):
            raise AssertionError('the build must not run')  # pragma: no cover

    assert excinfo.value.reason == reason
    assert excinfo.value.holder_plan_id == 'other-plan'
    notes = [line for line in capsys.readouterr().err.splitlines() if line.startswith('[BUILD-QUEUE]')]
    assert len(notes) == 1
    assert 'other-plan' in notes[0]
    assert 'module-tests' not in notes[0], 'a command appears in no log'
    state = json.loads((isolated_home / 'build-queue.json').read_text(encoding='utf-8'))
    assert state['directory_waiters'] == []


@pytest.mark.real_directory_lock
@pytest.mark.parametrize(
    ('job_state', 'said'),
    [('queued', "to run 'module-tests'"), ('running', "is running 'module-tests'")],
    ids=['queued', 'control-running'],
)
def test_a_build_that_still_waits_is_not_said_to_run(tmp_path, isolated_home, job_state, said):
    job = {'job_id': 'J', 'state': job_state, 'directory': '/elsewhere', 'plan_id': 'other-plan', 'pid': os.getpid()}
    job |= {'command': 'module-tests', 'no_parallel': True, 'ts': time.time() - 30}
    (isolated_home / 'build-queue.json').write_text(json.dumps({'server_jobs': [job]}), encoding='utf-8')

    with pytest.raises(bqs.DirectoryBusy) as excinfo:
        with bqs.directory_lock(str(tmp_path / 'W1'), plan_id='mine', command='x', timeout_seconds=0.05):
            raise AssertionError('the build must not run')  # pragma: no cover

    assert said in str(excinfo.value)
    assert ('is running' in str(excinfo.value)) is (job_state == 'running')


@pytest.mark.real_directory_lock
def test_the_lease_states_the_ticket_of_the_lock_record(tmp_path, isolated_home):
    with bqs.directory_lock(str(tmp_path / 'W1'), plan_id=NO_PLAN_SENTINEL, command='x') as lease:
        state = json.loads((isolated_home / 'build-queue.json').read_text(encoding='utf-8'))
        assert state['directory_locks'][_directory_key(tmp_path / 'W1')]['ticket'] == lease.ticket


@pytest.mark.parametrize(('given', 'same'), [({'token': 'TICKET'}, True), ({}, False)], ids=['given', 'control'])
def test_a_slot_is_asked_for_under_the_given_token(monkeypatch, given, same):
    double = _QueueDouble([{'status': 'success', 'admission': 'admitted', 'id': 'P:1'}])
    _install_queue(monkeypatch, double)

    with build_queue_slot('a-real-plan', **given):
        pass

    assert (double.acquire_tokens == ['TICKET']) is same
    assert all(double.acquire_tokens)


@pytest.mark.real_directory_lock
def test_an_interrupt_during_the_wait_drops_the_waiter(tmp_path, isolated_home, monkeypatch):
    """A reap mid-wait must not leave a waiter pinning the directory.

    A leaked waiter holds a FIFO place with a live pid, and the FIFO rule admits
    nobody ahead of it — so the leak would block every later build of that
    directory. The release therefore sits in a ``BaseException`` scope.
    """
    directory = tmp_path / 'W1'
    directory.mkdir()
    _stage_directory_holder(isolated_home, directory)

    def _interrupt(_seconds):
        raise KeyboardInterrupt

    monkeypatch.setattr(bqs.time, 'sleep', _interrupt)

    with pytest.raises(KeyboardInterrupt):
        with bqs.directory_lock(str(directory), plan_id=NO_PLAN_SENTINEL, command='x', timeout_seconds=10):
            raise AssertionError('the body must not run')  # pragma: no cover

    state = json.loads((isolated_home / 'build-queue.json').read_text(encoding='utf-8'))
    assert state.get('directory_waiters', []) == [], 'the waiter was released on the interrupt path'
    assert _directory_key(directory) in state['directory_locks'], "the other build's lease is untouched"


@pytest.mark.real_directory_lock
def test_a_directory_holder_waiting_on_a_slot_does_not_deadlock(tmp_path, isolated_home, monkeypatch):
    """Directory-then-slot never deadlocks — and the spec's cross-order shape IS
    reachable across processes, so this states what is actually true.

    Within ONE process the order is fixed (directory before slot), so that shape
    cannot be built there. Across the daemon/child pair it can: the daemon's
    scheduler spends a machine slot at admission, the child then takes the
    directory, and an in-process build holding the directory while it waits for a
    slot is the mirror image. That cycle is BROKEN, not absent — the in-process
    build's slot retry budget runs out and it releases the directory first, so the
    pair stalls within that budget rather than deadlocking.

    This test constructs the reachable worst case that fits in one process: a
    directory holder blocks on someone else's slot and proceeds the moment that
    slot is released, with no cycle.
    """
    base = tmp_path / 'main' / '.plan' / 'local'
    for plan_id in ('slot-holder', 'directory-waiter'):
        (base / 'plans' / plan_id).mkdir(parents=True)
    monkeypatch.setenv('PLAN_BASE_DIR', str(base))
    config_dir = isolated_home / 'marshalld'
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / 'machine-config.json').write_text(
        json.dumps({'version': 1, 'build': {'queue': {'max_slots': 1}}}), encoding='utf-8'
    )
    queue_module = bqs._load_build_queue()
    monkeypatch.setattr(queue_module, 'main_checkout_root', lambda: tmp_path / 'main')
    monkeypatch.setattr(queue_module, 'log_lock_event', lambda *a, **k: None)
    monkeypatch.setattr(bqs, '_WAIT_SECONDS', 0.02)
    # A generous retry budget: the point of this test is that the waiter PROCEEDS
    # once the slot frees, not that it survives a short budget. With the default 10
    # polls the 0.2 s hold could outlast the budget under a loaded runner, turning
    # a scheduling delay into a spurious saturation failure.
    monkeypatch.setattr(bqs, '_resolve_max_retries', lambda: 200)

    directory = tmp_path / 'W1'
    directory.mkdir()
    done: list[str] = []

    def _hold_slot() -> None:
        with build_queue_slot('slot-holder'):
            time.sleep(0.2)
        done.append('slot-holder')

    def _take_directory_then_slot() -> None:
        with bqs.directory_lock(str(directory), plan_id='directory-waiter', command='x', timeout_seconds=10):
            with build_queue_slot('directory-waiter'):
                done.append('directory-waiter')

    holder = threading.Thread(target=_hold_slot)
    holder.start()
    time.sleep(0.05)
    waiter = threading.Thread(target=_take_directory_then_slot)
    waiter.start()
    waiter.join(timeout=15)
    holder.join(timeout=15)

    assert not waiter.is_alive(), 'deadlock: the directory holder never got its slot'
    assert set(done) == {'slot-holder', 'directory-waiter'}
