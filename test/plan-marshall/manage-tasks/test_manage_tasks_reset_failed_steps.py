#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A reset reopens every failed step, so the task can close as done after a green run.

``update --status pending`` reopens each ``failed`` step beside the last one,
and reopens a failed step even when another step is open. The result names
every reopened step in ``reopened_steps``.
"""

from __future__ import annotations

import pytest
from _manage_tasks_fixtures import _core, _finalize_step_ns, add_basic_task, cmd_finalize_step, cmd_update

from conftest import parse_ns

_FILES = ['src/main/java/A.java', 'src/main/java/B.java', 'src/main/java/C.java']


def _record(plan_id: str) -> dict:
    path = _core.find_task_file(_core.get_tasks_dir(plan_id), 1)
    assert path is not None, f'TASK-1 not found in {plan_id}'
    record: dict = _core.parse_task_file(path.read_text(encoding='utf-8'))
    return record


def _statuses(plan_id: str) -> list[str]:
    return [step['status'] for step in _record(plan_id)['steps']]


def _task(plan_id: str, outcomes: list[str | None]) -> None:
    """Add a task and finalize each step with its outcome; ``None`` leaves the step open."""
    add_basic_task(plan_id=plan_id, title='Reset Task', deliverable=1, steps=_FILES[: len(outcomes)])
    for number, outcome in enumerate(outcomes, 1):
        if outcome is not None:
            cmd_finalize_step(_finalize_step_ns(plan_id=plan_id, task=1, step=number, outcome=outcome))


def _reset(plan_id: str) -> dict:
    args = parse_ns(
        'plan-marshall',
        'manage-tasks',
        'manage-tasks.py',
        'update',
        '--plan-id',
        plan_id,
        '--task-number',
        '1',
        '--status',
        'pending',
        register=False,
    )
    result: dict = cmd_update(args)
    return result


def _run_green(plan_id: str) -> str:
    """Finish every open step in order and return the status the task ends in."""
    result: dict = {}
    for step in _record(plan_id)['steps']:
        if step['status'] == 'pending':
            result = cmd_finalize_step(_finalize_step_ns(plan_id=plan_id, task=1, step=step['number'], outcome='done'))
    status: str = result['task_status']
    return status


def _numbers(steps: list[dict]) -> list[int]:
    return [step['number'] for step in steps]


@pytest.mark.parametrize(
    ('outcomes', 'reopened', 'current_step'),
    [
        (['failed', 'done'], [1, 2], 1),
        (['done', 'failed', 'done'], [2, 3], 2),
        (['failed', None], [1], 1),
        (['done', 'failed', None], [2], 2),
    ],
    ids=['failed-before-finished-last', 'failed-in-the-middle', 'failed-beside-open', 'failed-between-done-and-open'],
)
def test_a_reset_reopens_every_failed_step_and_the_task_closes_after_a_green_run(
    plan_context, outcomes, reopened, current_step
):
    """Without the failed step reopened, the green run would end in ``failed`` again."""
    plan_id = f'reset-failed-{len(outcomes)}-{outcomes.index("failed")}-{"open" if None in outcomes else "closed"}'
    _task(plan_id, outcomes)

    result = _reset(plan_id)
    after = _record(plan_id)
    closed_as = _run_green(plan_id)

    assert _numbers(result['reopened_steps']) == reopened
    assert result['reopened_step'] == result['reopened_steps'][-1]
    assert 'failed' not in [step['status'] for step in after['steps']]
    assert after['current_step'] == current_step
    assert closed_as == 'done'


def test_a_reset_without_a_failed_step_reopens_the_last_step_alone(plan_context):
    """Control: the finished earlier step stays, and the one reopened step is named in both fields."""
    plan_id = 'reset-no-failed'
    _task(plan_id, ['done', 'done'])

    result = _reset(plan_id)

    assert _numbers(result['reopened_steps']) == [2]
    assert result['reopened_step'] == {'number': 2, 'target': _FILES[1]}
    assert _statuses(plan_id) == ['done', 'pending']


def test_a_reset_with_an_open_step_and_no_failed_one_reopens_nothing(plan_context):
    """Control: the same open task without a failed step keeps its finished step."""
    plan_id = 'reset-open-no-failed'
    _task(plan_id, ['done', None])

    result = _reset(plan_id)

    assert 'reopened_steps' not in result
    assert 'reopened_step' not in result
    assert _statuses(plan_id) == ['done', 'pending']


def test_a_skipped_step_is_not_reopened_with_the_failed_one(plan_context):
    """Only ``failed`` keeps a task from closing as done; a skipped step stays skipped."""
    plan_id = 'reset-skipped'
    _task(plan_id, ['skipped', 'failed', 'done'])

    result = _reset(plan_id)

    assert _numbers(result['reopened_steps']) == [2, 3]
    assert _statuses(plan_id) == ['skipped', 'pending', 'pending']
