#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A task reset to ``pending`` is selectable again, and ``next`` never hides one.

``update --status pending`` on a task with no open step reopens its last step
and drops the owed marker and the stored reversal verdict in the same write.
``next`` passes over a pending task that has no open step, and names it with the
way out when nothing else can run.
"""

from __future__ import annotations

import pytest
from _manage_tasks_fixtures import (
    _add_step_ns,
    _core,
    _finalize_step_ns,
    _next_ns,
    _next_tasks_ns,
    add_basic_task,
    cmd_add_step,
    cmd_finalize_step,
    cmd_next,
    cmd_next_tasks,
    cmd_update,
)

from conftest import get_skill_dir, parse_ns

_FILES = ['src/main/java/A.java', 'src/main/java/B.java']
_COMPLETED = 'All tasks completed'


def _record_path(plan_id: str, number: int):
    path = _core.find_task_file(_core.get_tasks_dir(plan_id), number)
    assert path is not None, f'TASK-{number} not found in {plan_id}'
    return path


def _record(plan_id: str, number: int = 1) -> dict:
    record: dict = _core.parse_task_file(_record_path(plan_id, number).read_text(encoding='utf-8'))
    return record


def _store(plan_id: str, record: dict) -> None:
    _record_path(plan_id, record['number']).write_text(_core.format_task_file(record), encoding='utf-8')


def _update(plan_id: str, *argv: str, number: int = 1) -> dict:
    """Run ``update`` with arguments built by the real parser."""
    args = parse_ns(
        'plan-marshall',
        'manage-tasks',
        'manage-tasks.py',
        'update',
        '--plan-id',
        plan_id,
        '--task-number',
        str(number),
        *argv,
        register=False,
    )
    result: dict = cmd_update(args)
    return result


def _owed_task(plan_id: str, *, steps: list[str] | None = None) -> None:
    """Add a task and finish every step, the last one owed to an orchestrator-tier build."""
    targets = steps or _FILES
    add_basic_task(plan_id=plan_id, title='Owed Task', deliverable=1, steps=targets)
    for number in range(1, len(targets) + 1):
        call = _finalize_step_ns(plan_id=plan_id, task=1, step=number, outcome='done')
        call.verification_owed = number == len(targets)
        cmd_finalize_step(call)
    assert _record(plan_id)['verification_owed'] is True


def _legacy_reset(plan_id: str, number: int = 1) -> None:
    """Persist the shape a reset left behind before it reopened a step: pending, every step finished."""
    record = _record(plan_id, number)
    record['status'] = 'pending'
    for step in record['steps']:
        step['status'] = 'done'
    record.pop('verification_owed', None)
    _store(plan_id, record)


def _selected(plan_id: str) -> tuple[int, int] | None:
    chosen = cmd_next(_next_ns(plan_id=plan_id))['next']
    return None if chosen is None else (chosen['task_number'], chosen['step_number'])


# --- the reset -------------------------------------------------------------


def test_a_reset_owed_task_runs_after_its_fix_and_before_later_tasks(plan_context):
    """The red-build route: fix task, then the reset task, then the later task."""
    plan_id = 'reset-order'
    _owed_task(plan_id)
    add_basic_task(plan_id=plan_id, title='Later Task', deliverable=2, steps=['src/main/java/C.java'])
    add_basic_task(plan_id=plan_id, title='Fix Task', deliverable=1, steps=['src/main/java/D.java'], origin='fix')

    _update(plan_id, '--status', 'pending')
    order = []
    while (chosen := _selected(plan_id)) is not None:
        order.append(chosen)
        assert len(order) <= 3, f'next keeps returning tasks: {order}'
        cmd_finalize_step(_finalize_step_ns(plan_id=plan_id, task=chosen[0], step=chosen[1], outcome='done'))

    assert order == [(3, 1), (1, 2), (2, 1)]
    assert cmd_next(_next_ns(plan_id=plan_id))['context']['message'] == _COMPLETED


def test_the_reset_reopens_only_the_last_step_and_drops_what_the_old_run_proved(plan_context):
    """One write reopens the last step, drops marker and verdict, and keeps the rest."""
    plan_id = 'reset-record'
    _owed_task(plan_id)
    before = _record(plan_id)
    assert isinstance(before['reversal_verdict'], dict)

    result = _update(plan_id, '--status', 'pending')

    after = _record(plan_id)
    assert result['reopened_step'] == {'number': 2, 'target': _FILES[1]}
    assert [step['status'] for step in after['steps']] == ['done', 'pending']
    assert after['status'] == 'pending'
    assert after['current_step'] == 2
    assert 'verification_owed' not in after
    assert 'reversal_verdict' not in after
    assert after['task_start_sha'] == before['task_start_sha']


def test_a_done_task_is_reset_the_same_way(plan_context):
    """A run whose verification did not hold is repeated although the task had closed."""
    plan_id = 'reset-done'
    add_basic_task(plan_id=plan_id, title='Closed Task', deliverable=1, steps=_FILES)
    for number in (1, 2):
        cmd_finalize_step(_finalize_step_ns(plan_id=plan_id, task=1, step=number, outcome='done'))
    assert _record(plan_id)['status'] == 'done'

    result = _update(plan_id, '--status', 'pending')

    assert result['reopened_step']['number'] == 2
    assert 'reversal_verdict' not in _record(plan_id)
    assert _selected(plan_id) == (1, 2)


@pytest.mark.parametrize('status', ['blocked', 'in_progress'])
def test_only_the_reset_to_pending_reopens_a_step(plan_context, status):
    """Control: the same owed task moved to another status keeps its steps, marker and verdict."""
    plan_id = f'reset-other-{status.replace("_", "-")}'
    _owed_task(plan_id)
    before = _record(plan_id)

    result = _update(plan_id, '--status', status)

    after = _record(plan_id)
    assert 'reopened_step' not in result
    assert after['steps'] == before['steps']
    assert after['verification_owed'] is True
    assert after['reversal_verdict'] == before['reversal_verdict']


def test_a_reset_task_with_an_open_step_reopens_nothing(plan_context):
    """An added step is open already, so the finished steps, marker and verdict stay."""
    plan_id = 'reset-open-step'
    _owed_task(plan_id)
    cmd_add_step(_add_step_ns(plan_id=plan_id, task=1, target='src/main/java/E.java'))
    before = _record(plan_id)

    result = _update(plan_id, '--status', 'pending')

    after = _record(plan_id)
    assert 'reopened_step' not in result
    assert after['steps'] == before['steps']
    assert after['verification_owed'] is True
    assert after['reversal_verdict'] == before['reversal_verdict']
    assert _selected(plan_id) == (1, 3)


def test_a_refused_update_reopens_nothing(plan_context):
    """The reset is one write: another field that is refused leaves the record as it was."""
    plan_id = 'reset-refused'
    _owed_task(plan_id)
    before = _record_path(plan_id, 1).read_bytes()

    result = _update(plan_id, '--status', 'pending', '--envelope-id', '0')

    assert result['status'] == 'error'
    assert _record_path(plan_id, 1).read_bytes() == before


def test_a_reset_task_waits_for_its_unmet_dependency(plan_context):
    """The reopened step does not lift the dependency; the control closes that dependency."""
    plan_id = 'reset-unmet-dep'
    _owed_task(plan_id)
    add_basic_task(plan_id=plan_id, title='Fix Task', deliverable=1, steps=['src/main/java/D.java'], origin='fix')
    _update(plan_id, '--status', 'pending', '--depends-on', 'TASK-2')
    fix = _record(plan_id, 2)
    fix['status'] = 'blocked'
    _store(plan_id, fix)

    waiting = cmd_next(_next_ns(plan_id=plan_id))
    fix['status'] = 'done'
    _store(plan_id, fix)

    assert waiting['next'] is None
    assert waiting['blocked_tasks'] == [{'number': 1, 'title': 'Owed Task', 'waiting_for': 'TASK-2'}]
    assert 'tasks_without_open_step' not in waiting
    assert _selected(plan_id) == (1, 2)


# --- next over a pending task that has no open step -------------------------


def test_next_passes_over_a_pending_task_without_an_open_step(plan_context):
    """The later task runs; the control is the same queue whose first task has an open step."""
    for plan_id in ('stuck-hides', 'stuck-control'):
        _owed_task(plan_id)
        add_basic_task(plan_id=plan_id, title='Later Task', deliverable=2, steps=['src/main/java/C.java'])
        _legacy_reset(plan_id)
    control = _record('stuck-control')
    control['steps'][-1]['status'] = 'pending'
    _store('stuck-control', control)

    assert _selected('stuck-hides') == (2, 1)
    assert _selected('stuck-control') == (1, 2)


def test_next_tasks_lists_only_tasks_that_can_run_as_ready(plan_context):
    """``next-tasks`` and ``next`` apply one rule; following the way out makes the task ready."""
    plan_id = 'stuck-ready'
    _owed_task(plan_id)
    add_basic_task(plan_id=plan_id, title='Later Task', deliverable=2, steps=['src/main/java/C.java'])
    _legacy_reset(plan_id)

    stuck = cmd_next_tasks(_next_tasks_ns(plan_id=plan_id))
    _update(plan_id, '--status', 'pending')
    reset = cmd_next_tasks(_next_tasks_ns(plan_id=plan_id))

    assert [task['number'] for task in stuck['ready_tasks']] == [2]
    assert stuck['ready_count'] == 1
    assert [task['number'] for task in stuck['tasks_without_open_step']] == [1]
    assert '--status pending' in stuck['tasks_without_open_step'][0]['way_out']
    assert [task['number'] for task in reset['ready_tasks']] == [1, 2]
    assert reset['tasks_without_open_step'] == []


def test_next_names_the_last_pending_task_without_an_open_step_and_its_way_out(plan_context):
    """The answer is not a finished queue; following the named way out makes the task run."""
    plan_id = 'stuck-only'
    _owed_task(plan_id)
    _legacy_reset(plan_id)

    result = cmd_next(_next_ns(plan_id=plan_id))

    assert result['next'] is None
    [stuck] = result['tasks_without_open_step']
    assert (stuck['number'], stuck['title']) == (1, 'Owed Task')
    assert 'TASK-1' in result['context']['message']
    assert _COMPLETED not in result['context']['message']
    way_out = stuck['way_out']
    assert way_out.startswith('python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks update ')
    _update(plan_id, *way_out.split(f'--plan-id {plan_id} --task-number 1 ', 1)[1].split())
    assert _selected(plan_id) == (1, 2)


def test_a_pending_task_without_any_step_is_sent_to_add_step(plan_context):
    """A reset has no step to reopen there, so the way out adds one."""
    plan_id = 'stuck-no-steps'
    add_basic_task(plan_id=plan_id, title='Empty Task', deliverable=1, steps=_FILES)
    record = _record(plan_id)
    record['steps'] = []
    _store(plan_id, record)

    reset = _update(plan_id, '--status', 'pending')
    result = cmd_next(_next_ns(plan_id=plan_id))

    assert reset['status'] == 'success'
    assert 'reopened_step' not in reset
    assert result['next'] is None
    assert _COMPLETED not in result['context']['message']
    assert ' add-step ' in result['tasks_without_open_step'][0]['way_out']


def test_a_task_waiting_on_a_stuck_task_is_reported_beside_it(plan_context):
    """Neither list hides the other when the queue holds both."""
    plan_id = 'stuck-and-blocked'
    _owed_task(plan_id)
    add_basic_task(
        plan_id=plan_id, title='Dependent', deliverable=2, steps=['src/main/java/C.java'], depends_on='TASK-1'
    )
    _legacy_reset(plan_id)

    result = cmd_next(_next_ns(plan_id=plan_id))

    assert result['next'] is None
    assert [task['number'] for task in result['tasks_without_open_step']] == [1]
    assert [task['number'] for task in result['blocked_tasks']] == [2]
    assert 'TASK-1' in result['context']['message']


def test_a_drifted_in_progress_task_is_still_selected_but_not_reported_as_completion(plan_context):
    """An unmarked all-finished task keeps its null answer; a pending task behind it is named.

    The control is the same record alone: with nothing pending the message is unchanged.
    """
    for plan_id in ('drift-pending', 'drift-alone'):
        add_basic_task(plan_id=plan_id, title='Drifted', deliverable=1, steps=['src/main/java/A.java'])
        record = _record(plan_id)
        record['status'] = 'in_progress'
        record['steps'][0]['status'] = 'done'
        _store(plan_id, record)
    add_basic_task(plan_id='drift-pending', title='Waiting', deliverable=2, steps=['src/main/java/C.java'])

    behind = cmd_next(_next_ns(plan_id='drift-pending'))
    alone = cmd_next(_next_ns(plan_id='drift-alone'))

    assert behind['next'] is None
    assert _COMPLETED not in behind['context']['message']
    assert 'TASK-1' in behind['context']['message']
    assert alone['next'] is None
    assert alone['context']['message'] == _COMPLETED


def test_the_execute_document_follows_the_way_out_before_it_calls_a_null_answer_fatal():
    """The drift section must not send a run that ``next`` told how to continue into an abort."""
    text = (get_skill_dir('plan-marshall', 'phase-5-execute') / 'SKILL.md').read_text(encoding='utf-8')
    section = text.split('### Pending-task drift (fatal)', 1)[1].split('\n### ', 1)[0]

    assert 'way_out' in section
    assert section.index('way_out') < section.index('treat it as a fatal error')
