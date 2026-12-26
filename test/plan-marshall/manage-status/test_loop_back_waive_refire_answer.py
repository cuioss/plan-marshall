#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``loop-back waive-refire`` records a waiver only on a recorded operator answer.

The answer is the option stored on the merge step's halt. It holds for exactly the
steps and exactly the head its label names; every other state of that halt refuses
the call before anything is written.
"""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest
from _mark_step_done_fixtures import _tmp_repo_two_heads
from _waive_refire_fixtures import (
    OTHER_STEP,
    PHASE,
    QUESTION_STEP,
    RATIONALE,
    STEP,
    answer,
    ask,
    call,
    done_record,
    make_plan,
    option,
    parse,
    pin_worktree,
    read_status,
    records,
    run,
    status_bytes,
    waiver_lines,
    write_status,
)

_BOTH = [STEP, OTHER_STEP]
Prepare = Callable[[str, SimpleNamespace], None]


@pytest.fixture
def heads(plan_context, tmp_path, monkeypatch) -> SimpleNamespace:
    """The plan's worktree at ``current``, with ``earlier`` as its previous commit."""
    current, earlier = _tmp_repo_two_heads(tmp_path, monkeypatch)
    pin_worktree(monkeypatch, tmp_path / 'two-heads-repo')
    return SimpleNamespace(current=current, earlier=earlier)


def _waive(plan_id: str, steps: list[str], head: str, rationale: str = RATIONALE) -> dict[str, Any]:
    return call(parse('waive-refire', plan_id, steps, head, rationale))


def _plan(plan_id: str, heads: SimpleNamespace) -> None:
    make_plan(plan_id, {step: done_record(heads.earlier) for step in _BOTH})


def _answered(steps: list[str]) -> Prepare:
    return lambda plan_id, heads: answer(plan_id, steps, heads.current)


def _answered_by(source: Any) -> Prepare:
    """The matching answer, recorded as given by ``source``."""

    def _prepare(plan_id: str, heads: SimpleNamespace) -> None:
        answer(plan_id, _BOTH, heads.current)
        status = read_status(plan_id)
        status['metadata']['halts'][PHASE][QUESTION_STEP]['answer']['answered_by'] = source
        write_status(plan_id, status)

    return _prepare


def _corrupt_halt(plan_id: str, heads: SimpleNamespace) -> None:
    answer(plan_id, _BOTH, heads.current)
    status = read_status(plan_id)
    status['metadata']['halts'][PHASE][QUESTION_STEP] = 'not a record'
    write_status(plan_id, status)


@pytest.mark.parametrize(
    ('prepare', 'code'),
    [
        pytest.param(lambda plan_id, heads: None, 'waiver_answer_required', id='never-asked'),
        pytest.param(
            lambda plan_id, heads: ask(plan_id, option(_BOTH, heads.current)), 'waiver_answer_required', id='unanswered'
        ),
        pytest.param(lambda plan_id, heads: ask(plan_id), 'waiver_answer_required', id='halt-asked-nothing'),
        pytest.param(_corrupt_halt, 'halt_unreadable', id='unreadable-halt'),
        pytest.param(_answered_by('leaf'), 'halt_answer_leaf_sourced', id='leaf-sourced'),
        pytest.param(_answered_by(7), 'halt_answer_context_unreadable', id='unreadable-source'),
        pytest.param(_answered([STEP]), 'waiver_answer_mismatch', id='answered-for-fewer-steps'),
        pytest.param(_answered([*_BOTH, 'code-review']), 'waiver_answer_mismatch', id='answered-for-more-steps'),
        pytest.param(
            lambda plan_id, heads: answer(plan_id, _BOTH, heads.earlier), 'waiver_answer_mismatch', id='another-head'
        ),
    ],
)
def test_a_waiver_without_the_matching_answer_is_refused_and_nothing_is_written(heads, request, prepare, code):
    """The call is the same in every case and in the control below; only the halt differs."""
    plan_id = f'waive-answer-{request.node.callspec.id}'
    _plan(plan_id, heads)
    prepare(plan_id, heads)
    before = status_bytes(plan_id)

    result = _waive(plan_id, _BOTH, heads.current)

    assert result['status'] == 'error', result
    assert result['error'] == code
    assert result['waived_steps'] == []
    assert status_bytes(plan_id) == before
    assert waiver_lines(plan_id) == []


@pytest.mark.parametrize(('source', 'warned'), [('unknown', True), ('main', False)])
def test_the_matching_answer_admits_the_waiver_and_an_unplaced_source_is_reported(heads, source, warned):
    """Matched control of every refusal above: the same call over the matching answer lands."""
    plan_id = f'waive-answer-control-{source}'
    _plan(plan_id, heads)
    _answered_by(source)(plan_id, heads)

    result = _waive(plan_id, _BOTH, heads.current)

    assert result['status'] == 'success', result
    assert all(record['refire_waiver']['head'] == heads.current for record in records(plan_id).values())
    assert ('answered_by=unknown' in result.get('warning', '')) is warned


def test_the_same_steps_in_another_order_are_the_same_answer(heads):
    """Order, repeats and the ``default:`` prefix are spellings of one step list."""
    plan_id = 'waive-answer-order'
    _plan(plan_id, heads)
    answer(plan_id, _BOTH, heads.current)

    result = _waive(plan_id, [OTHER_STEP, f'default:{STEP}', OTHER_STEP], heads.current)

    assert result['status'] == 'success', result
    assert sorted(result['waived_steps']) == sorted(_BOTH)


@pytest.mark.parametrize('closed', [True, False], ids=['declined-and-closed', 'control-left-open'])
def test_a_declined_question_can_be_closed_without_admitting_the_waiver(heads, closed):
    """The replacing halt asks nothing, so nothing stays open and nothing is answered."""
    plan_id = f'waive-answer-declined-{str(closed).lower()}'
    _plan(plan_id, heads)
    ask(plan_id, option(_BOTH, heads.current))
    where = [f'--plan-id={plan_id}', f'--phase={PHASE}', f'--step={QUESTION_STEP}']
    if closed:
        replaced = run('halt', 'record', *where, '--outcome=halted', '--replace-escalation', '--reason=re-run them')
        assert replaced['status'] == 'success', replaced

    assert run('halt', 'read', *where)['escalation_unanswered'] is not closed
    assert _waive(plan_id, _BOTH, heads.current)['error'] == 'waiver_answer_required'


@pytest.mark.parametrize(
    ('rationale', 'refused'),
    [('{rationale}', True), (' {the reason} ', True), ('<rationale>', True), ('rationale', False)],
    ids=['as-printed', 'padded', 'angle-brackets', 'control-no-braces'],
)
def test_a_rationale_left_as_a_placeholder_is_refused(heads, request, rationale, refused):
    """A printed call run without filling in the reason records no reason."""
    plan_id = f'waive-placeholder-{request.node.callspec.id}'
    _plan(plan_id, heads)
    answer(plan_id, _BOTH, heads.current)
    before = status_bytes(plan_id)

    result = _waive(plan_id, _BOTH, heads.current, rationale)

    assert (result.get('error') == 'placeholder_rationale') is refused, result
    assert (status_bytes(plan_id) == before) is refused
    assert len(waiver_lines(plan_id)) == (0 if refused else 1)
