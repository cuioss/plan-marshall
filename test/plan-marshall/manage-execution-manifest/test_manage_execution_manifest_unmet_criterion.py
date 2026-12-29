# SPDX-License-Identifier: FSL-1.1-ALv2

"""``compose`` names the plan criterion that a finalize step's explicit ``off`` leaves unmet.

The operator's ``off`` outranks the criterion, so the step stays out of the composed list. The
compose result and the decision log say which criterion is unmet, whatever pass removed the step.
"""

import json
import sys

import pytest
from _manage_execution_manifest_manage_execution_manifest_compose_fixtures import (
    _LANE_BLOCKS,
    _LANE_STEPS,
    NO_STEP_CRITERION,
    _capture_decision_log,
    _compose_ns,
    _lanes_preview_ns,
    _patch_element_lane,
    _write_criteria_snapshot,
    _write_status_metadata,
    cmd_compose,
    cmd_lanes_preview,
    read_manifest,
)

_POSTURES = list(sys.modules['_manifest_lanes'].LANE_TIERS)
_CEREMONY_STEPS = [step for _forms, step in sys.modules['_manifest_rules']._CEREMONY_FINALIZE_STEP_MAP.values()]
assert _POSTURES and _CEREMONY_STEPS, 'the tests below would have no case'
_BLOCKS = {
    **{step: {'class': 'adversarial', 'tier': 'minimal', 'cost_size': 'S'} for step in _CEREMONY_STEPS},
    **_LANE_BLOCKS,
}
_STEPS = [*_LANE_STEPS, *(step for step in _CEREMONY_STEPS if step not in _LANE_STEPS)]


@pytest.fixture(autouse=True)
def _canned_lanes(monkeypatch):
    _patch_element_lane(monkeypatch, _BLOCKS)


def _names(step):
    return f'the {step} step passes before the push'


def _seed_marshal(*off):
    from file_ops import get_marshal_path

    steps = {step: ({'lane': 'off'} if step in off else None) for step in _STEPS}
    path = get_marshal_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'plan': {'phase-6-finalize': {'steps': steps}}}), encoding='utf-8')


def _compose(plan_context, plan_id, posture, *, off=(), criteria=None, metadata=None, **compose_args):
    """Compose ``_STEPS`` with the steps in ``off`` switched off; ``criteria=None`` freezes none."""
    _seed_marshal(*off)
    _write_status_metadata(plan_context, plan_id, {'execution_profile': posture, **(metadata or {})})
    if criteria is not None:
        _write_criteria_snapshot(plan_context, plan_id, criteria=criteria)
    result = cmd_compose(_compose_ns(plan_id=plan_id, **compose_args))
    assert result is not None and result['status'] == 'success', result
    return result


def _warnings(result, step):
    return [entry['warning'] for entry in result['lane_warnings'] if entry['step'] == step]


def _composed(plan_id):
    return read_manifest(plan_id)['phase_6']['steps']


@pytest.mark.parametrize('posture', _POSTURES)
@pytest.mark.parametrize('step', _CEREMONY_STEPS)
def test_an_off_ceremony_step_names_the_criterion_it_leaves_unmet(plan_context, step, posture):
    """The control changes the criterion alone, to one that names no step."""
    named = _compose(plan_context, 'unmet-named', posture, off=[step], criteria=[_names(step)])
    unnamed = _compose(plan_context, 'unmet-unnamed', posture, off=[step], criteria=[NO_STEP_CRITERION])

    warnings = _warnings(named, step)
    assert len(warnings) == 1, named['lane_warnings']
    assert "'off'" in warnings[0] and _names(step) in warnings[0]
    assert _warnings(unnamed, step) == []
    assert step not in _composed('unmet-named')
    assert step not in _composed('unmet-unnamed')


@pytest.mark.parametrize('posture', ['minimal', 'standard'])
def test_an_off_step_that_no_ceremony_gate_owns_names_the_criterion(plan_context, posture):
    step = 'sonar-roundtrip'
    result = _compose(plan_context, 'unmet-no-gate', posture, off=[step], criteria=[_names(step)])

    assert [_names(step) in warning for warning in _warnings(result, step)] == [True]
    assert step not in _composed('unmet-no-gate')


def test_an_off_step_that_the_full_posture_keeps_leaves_nothing_unmet(plan_context):
    """No ceremony gate owns the step, and ``full`` prunes nothing, so it runs."""
    step = 'sonar-roundtrip'
    result = _compose(plan_context, 'unmet-kept', 'full', off=[step], criteria=[_names(step)])

    assert step in _composed('unmet-kept')
    assert result['lane_warnings'] == []


@pytest.mark.parametrize('posture', ['minimal', 'standard'])
def test_a_floor_step_whose_off_is_ignored_leaves_nothing_unmet(plan_context, posture):
    result = _compose(plan_context, 'unmet-floor', posture, off=['push'], criteria=[_names('push')])

    assert 'push' in _composed('unmet-floor')
    assert ['immune' in warning for warning in _warnings(result, 'push')] == [True]


def test_a_step_that_a_pre_filter_removed_before_is_named_once(plan_context):
    """The control takes the ``off`` away, and the pre-filter alone is named."""
    step = 'finalize-step-simplify'
    inactive = {'change_type': 'analysis', 'affected_files_count': 5}

    off = _compose(plan_context, 'unmet-prefilter', 'full', off=[step], criteria=[_names(step)], **inactive)
    on = _compose(plan_context, 'unmet-prefilter-on', 'full', criteria=[_names(step)], **inactive)

    assert off['simplify_omitted'] is on['simplify_omitted'] is True
    assert [_names(step) in warning for warning in _warnings(off, step)] == [True]
    assert ['ceremony pre-filter' in warning for warning in _warnings(on, step)] == [True]


def test_the_first_of_two_criteria_is_named(plan_context):
    first, second = _names('code-review'), 'the code-review step reports no finding'

    result = _compose(plan_context, 'unmet-two', 'standard', off=['code-review'], criteria=[first, second])
    swapped = _compose(plan_context, 'unmet-swapped', 'standard', off=['code-review'], criteria=[second, first])

    assert [(first in w, second in w) for w in _warnings(result, 'code-review')] == [(True, False)]
    assert [(first in w, second in w) for w in _warnings(swapped, 'code-review')] == [(False, True)]


@pytest.mark.parametrize('posture', _POSTURES)
def test_criteria_that_do_not_exist_yet_leave_nothing_unmet(plan_context, posture):
    result = _compose(plan_context, 'unmet-absent', posture, off=['code-review'])

    assert 'code-review' not in _composed('unmet-absent')
    assert _warnings(result, 'code-review') == []


@pytest.mark.parametrize('posture', _POSTURES)
def test_criteria_that_cannot_be_read_are_reported_for_an_off_step(plan_context, posture):
    """The control leaves the step on, so nothing about it is unchecked."""
    broken = {'criteria_integrity': {'snapshot_frozen': True, 'snapshot_digest': '0' * 64}}
    criteria = [NO_STEP_CRITERION]

    off = _compose(plan_context, 'unmet-broken', posture, off=['code-review'], criteria=criteria, metadata=broken)
    on = _compose(plan_context, 'unmet-broken-on', posture, criteria=criteria, metadata=broken)

    assert 'code-review' not in _composed('unmet-broken')
    warnings = _warnings(off, 'code-review')
    assert ["'off'" in w and 'could not be checked' in w for w in warnings] == [True], off['lane_warnings']
    assert _warnings(on, 'code-review') == []


def test_an_off_that_only_the_plan_declares_names_the_criterion(plan_context):
    result = _compose(
        plan_context,
        'unmet-plan-local',
        'full',
        criteria=[_names('code-review')],
        metadata={'finalize_step_overrides': {'code-review': {'lane': 'off'}}},
    )

    assert 'code-review' not in _composed('unmet-plan-local')
    assert [_names('code-review') in warning for warning in _warnings(result, 'code-review')] == [True]


def test_the_decision_log_carries_the_line(plan_context):
    with _capture_decision_log() as captured:
        _compose(plan_context, 'unmet-log', 'full', off=['code-review'], criteria=[_names('code-review')])

    lines = [message for _plan, message in captured if _names('code-review') in message]
    assert len(lines) == 1, captured
    assert 'lane_resolution warning — code-review:' in lines[0] and "'off'" in lines[0]


@pytest.mark.parametrize('step', ['sonar-roundtrip', 'code-review'])
def test_lanes_preview_reports_the_off_as_a_declaration_in_force(plan_context, step):
    _seed_marshal(step)
    _write_criteria_snapshot(plan_context, 'unmet-preview', criteria=[_names(step)])

    result = cmd_lanes_preview(_lanes_preview_ns('unmet-preview', _STEPS))

    assert result is not None and result['criteria_state'] == 'readable'
    assert [row for row in result['lane_report'] if row['step'] == step] == [
        {
            'step': step,
            'declared': 'off',
            'effective': 'off',
            'binds': True,
            'kept_by_criteria': False,
            'reason': '',
        }
    ]
