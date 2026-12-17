# SPDX-License-Identifier: FSL-1.1-ALv2
"""Who answered a halt: the recorded `answered_by` and the gate's verdict.

The platform-runtime seam has no operation or signal that tells a dispatched
leaf from the main context, so `halt answer` records `answered_by: unknown`
rather than guessing `main`; the resolution gate reports that it cannot enforce
the answer's source for an unknown context, refuses a leaf-sourced answer, and
reads an answer recorded before the field existed as `unknown`, never as `main`.
"""

from typing import Any

import pytest
from _mark_step_done_fixtures import (
    _args,
    _halt,
    _make_plan,
    read_status,
    write_status,
)

import conftest
from conftest import load_script_module

_mark_step = load_script_module('plan-marshall', 'manage-status', '_cmd_mark_step.py', '_mark_step_answer_source')

_STEP = 'lessons-capture'
_SELECTED = 'Proceed'
_ANSWERED_AT = '2026-12-16T00:00:00+00:00'


def _record_escalation(plan_id: str) -> None:
    status = read_status(plan_id)
    _halt.record_halt(
        status,
        '6-finalize',
        _STEP,
        outcome='halted',
        reason='needs the operator decision',
        escalate_ask=True,
        options=[_SELECTED],
    )
    write_status(plan_id, status)


def _answer_via_production(plan_id: str) -> Any:
    args = conftest.parse_ns(
        'plan-marshall',
        'manage-status',
        'manage-status.py',
        'halt',
        'answer',
        '--plan-id',
        plan_id,
        '--phase',
        '6-finalize',
        '--step',
        _STEP,
        '--selected',
        _SELECTED,
        register=False,
    )
    return _halt.cmd_halt_answer(args)


def _set_answer(plan_id: str, answer: dict) -> None:
    status = read_status(plan_id)
    status['metadata']['halts']['6-finalize'][_STEP]['answer'] = answer
    write_status(plan_id, status)


def _stored_answer(plan_id: str) -> Any:
    status = read_status(plan_id)
    return status['metadata']['halts']['6-finalize'][_STEP]['answer']


def _recorded_step(plan_id: str):
    metadata = read_status(plan_id).get('metadata') or {}
    return ((metadata.get('phase_steps') or {}).get('6-finalize') or {}).get(_STEP)


def _mark_done(plan_id: str) -> Any:
    return _mark_step.cmd_mark_step_done(_args(plan_id, '6-finalize', _STEP, 'done', display_detail='step complete'))


class TestHaltAnswerRecordsAnsweredBy:
    def test_answer_records_unknown_when_the_seam_cannot_distinguish(self) -> None:
        plan_id = 'halt-answered-by-recorded'
        _make_plan(plan_id)
        _record_escalation(plan_id)

        result = _answer_via_production(plan_id)

        assert result['status'] == 'success', result
        assert result['answered_by'] == 'unknown'
        assert _stored_answer(plan_id)['answered_by'] == 'unknown'

    def test_answer_still_records_selected_and_answered_at(self) -> None:
        plan_id = 'halt-answered-by-keeps-fields'
        _make_plan(plan_id)
        _record_escalation(plan_id)

        _answer_via_production(plan_id)

        stored = _stored_answer(plan_id)
        assert stored['selected'] == _SELECTED
        assert stored['answered_at']


class TestHaltGateAnswerSource:
    @pytest.mark.parametrize('answered_by', ['main'])
    def test_main_context_answer_is_admitted_without_a_warning(self, answered_by: str) -> None:
        plan_id = 'halt-gate-main-answer'
        _make_plan(plan_id)
        _record_escalation(plan_id)
        _set_answer(
            plan_id,
            {'selected': _SELECTED, 'answered_at': _ANSWERED_AT, 'answered_by': answered_by},
        )

        result = _mark_done(plan_id)

        assert result['status'] == 'success', result
        assert 'cannot enforce' not in result.get('warning', '')
        assert _recorded_step(plan_id)['outcome'] == 'done'

    def test_unknown_context_answer_is_admitted_with_an_unenforceable_flag(self) -> None:
        plan_id = 'halt-gate-unknown-answer'
        _make_plan(plan_id)
        _record_escalation(plan_id)
        _set_answer(
            plan_id,
            {'selected': _SELECTED, 'answered_at': _ANSWERED_AT, 'answered_by': 'unknown'},
        )

        result = _mark_done(plan_id)

        assert result['status'] == 'success', result
        assert 'cannot enforce' in result['warning']
        assert _recorded_step(plan_id)['outcome'] == 'done'

    def test_leaf_sourced_answer_is_refused(self) -> None:
        plan_id = 'halt-gate-leaf-answer'
        _make_plan(plan_id)
        _record_escalation(plan_id)
        _set_answer(
            plan_id,
            {'selected': _SELECTED, 'answered_at': _ANSWERED_AT, 'answered_by': 'leaf'},
        )

        result = _mark_done(plan_id)

        assert result['status'] == 'error', result
        assert result['error'] == 'halt_answer_leaf_sourced'
        assert _recorded_step(plan_id) is None

    def test_legacy_answer_without_the_field_reads_as_unknown_never_main(self) -> None:
        plan_id = 'halt-gate-legacy-answer'
        _make_plan(plan_id)
        _record_escalation(plan_id)
        _set_answer(plan_id, {'selected': _SELECTED, 'answered_at': _ANSWERED_AT})

        result = _mark_done(plan_id)

        assert result['status'] == 'success', result
        assert 'cannot enforce' in result['warning']
        assert _recorded_step(plan_id)['outcome'] == 'done'

    @pytest.mark.parametrize(
        'answered_by',
        ['bogus-context', '', 42, None],
        ids=['unknown-token', 'blank', 'non-string', 'null'],
    )
    def test_unreadable_answer_context_is_refused(self, answered_by: object, request: pytest.FixtureRequest) -> None:
        plan_id = f'halt-gate-unreadable-{request.node.callspec.id}'
        _make_plan(plan_id)
        _record_escalation(plan_id)
        _set_answer(
            plan_id,
            {'selected': _SELECTED, 'answered_at': _ANSWERED_AT, 'answered_by': answered_by},
        )

        result = _mark_done(plan_id)

        assert result['status'] == 'error', result
        assert result['error'] == 'halt_answer_context_unreadable'
        assert _recorded_step(plan_id) is None
