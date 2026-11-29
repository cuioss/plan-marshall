#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the ``loop_back_cause`` field of ``mark-step-done``.

The cause is the channel the dispatcher reads to choose WHICH loop-back budget a
round is spent from, so the properties pinned here are the ones that make that
reading honest:

* an ``await`` cause is persisted beside ``loop_back_target``, and an omitted one
  is normalized to ``fix`` rather than left absent;
* a cause outside the closed set is refused before anything is written;
* a cause supplied on a non-``loop_back`` outcome is refused, exactly as a stray
  ``loop_back_target`` is;
* a re-fire that changes the cause is recorded as a change, not read as an
  unchanged re-call.

Each test uses its own ``plan_id`` so no test reads another's status document.
"""

from argparse import Namespace

import pytest

from conftest import load_script_module

_lifecycle = load_script_module('plan-marshall', 'manage-status', '_cmd_lifecycle.py', '_loop_back_cause_lifecycle')
_mark_step = load_script_module('plan-marshall', 'manage-status', '_cmd_mark_step.py', '_loop_back_cause_mark_step')
_status_core = load_script_module('plan-marshall', 'manage-status', '_status_core.py', '_loop_back_cause_status_core')

cmd_create = _lifecycle.cmd_create
cmd_mark_step_done = _mark_step.cmd_mark_step_done
read_status = _status_core.read_status

_STEP = 'automatic-review'


def _make_plan(plan_id: str) -> None:
    cmd_create(
        Namespace(
            plan_id=plan_id,
            title='Loop-back Cause Test',
            phases='1-init,2-refine,3-outline,4-plan,5-execute,6-finalize',
            force=False,
        )
    )


def _record(
    plan_id: str,
    outcome: str = 'loop_back',
    *,
    loop_back_target: str | None = '6-finalize',
    loop_back_cause: str | None = None,
    display_detail: str = 'loop-back iteration 1 (target=6-finalize)',
) -> dict:
    result = cmd_mark_step_done(
        Namespace(
            plan_id=plan_id,
            phase='6-finalize',
            step=_STEP,
            outcome=outcome,
            force=False,
            display_detail=display_detail,
            head_at_completion=None,
            loop_back_target=loop_back_target,
            loop_back_cause=loop_back_cause,
            fact=None,
        )
    )
    assert result is not None
    return dict(result)


def _persisted(plan_id: str) -> dict:
    return dict(read_status(plan_id)['metadata']['phase_steps']['6-finalize'][_STEP])


def test_an_await_cause_is_persisted_beside_the_target(plan_context):
    """The dispatcher reads the cause to select the wait budget and its ceiling."""
    plan_id = 'loop-back-cause-await'
    _make_plan(plan_id)

    result = _record(plan_id, loop_back_cause='await')

    assert result['status'] == 'success'
    entry = _persisted(plan_id)
    assert entry['outcome'] == 'loop_back'
    assert entry['loop_back_target'] == '6-finalize'
    assert entry['loop_back_cause'] == 'await'
    assert result['loop_back_cause'] == 'await'


def test_an_omitted_cause_reads_as_fix(plan_context):
    """Every call site that predates the flag keeps the fix-and-recheck reading."""
    plan_id = 'loop-back-cause-default'
    _make_plan(plan_id)

    _record(plan_id)

    assert _persisted(plan_id)['loop_back_cause'] == 'fix'


def test_an_unknown_cause_is_refused_and_writes_nothing(plan_context):
    """A value outside the closed set names no budget, so the record is not written."""
    plan_id = 'loop-back-cause-invalid'
    _make_plan(plan_id)
    before = read_status(plan_id)

    result = _record(plan_id, loop_back_cause='someday', display_detail='a round of some kind')

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_loop_back_cause'
    assert read_status(plan_id) == before


@pytest.mark.parametrize('outcome', ['done', 'failed', 'skipped'])
def test_a_cause_on_a_non_loop_back_outcome_is_refused(plan_context, outcome):
    """The flag is control for a loop-back; on any other outcome it contradicts the write."""
    plan_id = f'loop-back-cause-unexpected-{outcome}'
    _make_plan(plan_id)
    before = read_status(plan_id)

    result = _record(
        plan_id,
        outcome=outcome,
        loop_back_target=None,
        loop_back_cause='await',
        display_detail='a completed step',
    )

    assert result['status'] == 'error'
    assert result['error'] == 'unexpected_loop_back_cause'
    assert read_status(plan_id) == before


def test_a_changed_cause_is_a_recorded_change_not_an_unchanged_re_call(plan_context):
    """Re-recording with the other cause is a re-fire, so the trail keeps the old one."""
    plan_id = 'loop-back-cause-changed'
    _make_plan(plan_id)
    _record(plan_id, loop_back_cause='fix', display_detail='loop-back iteration 1 (target=6-finalize)')

    result = _record(plan_id, loop_back_cause='await', display_detail='loop-back iteration 1 (target=6-finalize)')

    assert result['status'] == 'success'
    assert result['changed'] is True
    assert result['previous_loop_back_cause'] == 'fix'
    entry = _persisted(plan_id)
    assert entry['loop_back_cause'] == 'await'
    assert entry['prior_firings'][-1]['loop_back_cause'] == 'fix'


def test_a_legacy_record_without_a_cause_is_still_idempotent(plan_context):
    """A record written before the field existed must not read as changed.

    The request normalizes an omitted cause to ``fix``; the stored record carries no
    cause at all. Comparing the two raw would manufacture a re-fire — a second
    firing appended and a second completion marker emitted for a record nothing
    about which moved.
    """
    plan_id = 'loop-back-cause-legacy-idempotent'
    _make_plan(plan_id)
    _record(plan_id, loop_back_cause='fix', display_detail='one round')

    # Rewrite the stored row into the pre-field shape.
    status = read_status(plan_id)
    status['metadata']['phase_steps']['6-finalize'][_STEP].pop('loop_back_cause')
    _status_core.write_status(plan_id, status)

    again = _record(plan_id, loop_back_cause='fix', display_detail='one round')

    assert again['status'] == 'success'
    assert again['changed'] is False
    assert 'firing_count' not in _persisted(plan_id)
