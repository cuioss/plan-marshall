#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A verification-owed task closes as done only through ``--verification-complete``.

``finalize-step`` on a task that carries the ``verification_owed`` marker
refuses a call that would close it as done without that flag, writes nothing
and names the call that closes it. Keeping the hold and recording a failed step
stay possible. ``update --status done`` names the call that helps for the shape
the task is in: every open step, or the reset when a step failed.
"""

from __future__ import annotations

import re
import shlex

import pytest
from _manage_tasks_fixtures import (
    _add_step_ns,
    _core,
    _finalize_step_ns,
    add_basic_task,
    cmd_add_step,
    cmd_finalize_step,
    cmd_update,
)

from conftest import parse_ns

_FILES = ['src/main/java/A.java', 'src/main/java/B.java']
_MANAGE_TASKS = 'python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks '
_OWED_CLOSE_REFUSED = 'verification_owed_close_requires_complete'
_CLOSE_THROUGH_UPDATE_REFUSED = 'task_close_requires_finalize_step'


def _record_path(plan_id: str):
    path = _core.find_task_file(_core.get_tasks_dir(plan_id), 1)
    assert path is not None, f'TASK-1 not found in {plan_id}'
    return path


def _record(plan_id: str) -> dict:
    record: dict = _core.parse_task_file(_record_path(plan_id).read_text(encoding='utf-8'))
    return record


def _parse(*argv: str):
    return parse_ns('plan-marshall', 'manage-tasks', 'manage-tasks.py', *argv, register=False)


def _finalize(plan_id: str, step: int, *flags: str, outcome: str = 'done') -> dict:
    """Run ``finalize-step`` through the real parser with a verdict for the current tree."""
    verdict = _finalize_step_ns(plan_id=plan_id, task=1, step=step, outcome=outcome).reversal_verdict_file
    args = _parse(
        'finalize-step',
        '--plan-id',
        plan_id,
        '--task-number',
        '1',
        '--step',
        str(step),
        '--outcome',
        outcome,
        '--reversal-verdict-file',
        verdict,
        *flags,
    )
    result: dict = cmd_finalize_step(args)
    return result


def _update(plan_id: str, *argv: str) -> dict:
    result: dict = cmd_update(_parse('update', '--plan-id', plan_id, '--task-number', '1', *argv))
    return result


def _task(plan_id: str, *, owed: bool, steps: list[str] | None = None) -> None:
    """Add a task and finish every step; the last call holds the task owed when ``owed``."""
    targets = steps or _FILES
    add_basic_task(plan_id=plan_id, title='Close Task', deliverable=1, steps=targets)
    for number in range(1, len(targets)):
        _finalize(plan_id, number)
    if owed:
        _finalize(plan_id, len(targets), '--verification-owed')
        assert _record(plan_id)['verification_owed'] is True


def _named_calls(message: str, verb: str) -> list[list[str]]:
    """The arguments of every ``manage-tasks {verb}`` command a message names."""
    found = re.findall(re.escape(_MANAGE_TASKS) + re.escape(verb) + r' ([^`]+)`', message)
    return [shlex.split(arguments) for arguments in found]


# --- the owed close --------------------------------------------------------


@pytest.mark.parametrize('outcome', ['done', 'skipped'])
def test_an_owed_task_is_not_closed_as_done_with_neither_flag(plan_context, outcome):
    """The refusal carries its own code and leaves the record byte-identical."""
    plan_id = f'owed-neither-{outcome}'
    _task(plan_id, owed=True)
    before = _record_path(plan_id).read_bytes()

    result = _finalize(plan_id, 2, outcome=outcome)

    assert (result['status'], result['error']) == ('error', _OWED_CLOSE_REFUSED)
    assert _record_path(plan_id).read_bytes() == before


def test_the_same_close_of_a_task_that_is_not_owed_is_accepted(plan_context):
    """Control: without the marker the call with neither flag closes the task."""
    plan_id = 'owed-control'
    _task(plan_id, owed=False)

    result = _finalize(plan_id, 2)

    assert (result['status'], result['task_status']) == ('success', 'done')


def test_the_refusal_names_the_call_that_closes_the_task(plan_context):
    """Following the named call, with the verdict record in place of PATH, closes the task."""
    plan_id = 'owed-named-call'
    _task(plan_id, owed=True)

    message = _finalize(plan_id, 2)['message']
    [named] = _named_calls(message, 'finalize-step')
    verdict = _finalize_step_ns(plan_id=plan_id, task=1, step=2).reversal_verdict_file
    closed = cmd_finalize_step(_parse('finalize-step', *[verdict if token == 'PATH' else token for token in named]))

    assert '--verification-complete' in named
    assert (closed['status'], closed['task_status']) == ('success', 'done')
    assert 'verification_owed' not in _record(plan_id)


def test_a_repeated_owed_call_keeps_the_hold(plan_context):
    """Pin: the leaf's own call may be repeated without closing the task."""
    plan_id = 'owed-repeated'
    _task(plan_id, owed=True)

    result = _finalize(plan_id, 2, '--verification-owed')

    assert (result['status'], result['task_status'], result['verification_owed']) == ('success', 'in_progress', True)


def test_a_failed_step_can_still_be_recorded_on_an_owed_task(plan_context):
    """Pin: the refusal covers the close as done only."""
    plan_id = 'owed-failed'
    _task(plan_id, owed=True)

    result = _finalize(plan_id, 2, outcome='failed')

    assert (result['status'], result['task_status']) == ('success', 'failed')


def test_an_owed_task_that_gained_a_step_is_refused_the_same_way(plan_context):
    """Finishing the added step would close the task as done, so the marker still decides."""
    plan_id = 'owed-added-step'
    _task(plan_id, owed=True)
    cmd_add_step(_add_step_ns(plan_id=plan_id, task=1, target='src/main/java/C.java'))
    before = _record_path(plan_id).read_bytes()

    refused = _finalize(plan_id, 3)
    unchanged = _record_path(plan_id).read_bytes()
    held = _finalize(plan_id, 3, '--verification-owed')

    assert refused['error'] == _OWED_CLOSE_REFUSED
    assert unchanged == before
    assert (held['status'], held['verification_owed']) == ('success', True)


# --- update --status done names the call that helps -------------------------


def test_the_update_refusal_names_a_call_for_every_open_step(plan_context):
    """Each named call parses, and together they name the open steps in order."""
    plan_id = 'close-open-steps'
    add_basic_task(plan_id=plan_id, title='Open Task', deliverable=1, steps=[*_FILES, 'src/main/java/C.java'])
    _finalize(plan_id, 1)
    before = _record_path(plan_id).read_bytes()

    result = _update(plan_id, '--status', 'done')

    calls = [_parse('finalize-step', *named) for named in _named_calls(result['message'], 'finalize-step')]
    assert result['error'] == _CLOSE_THROUGH_UPDATE_REFUSED
    assert [(call.step, call.outcome) for call in calls] == [(2, 'done'), (3, 'done')]
    assert calls[-1].reversal_verdict_file == 'PATH'
    assert _record_path(plan_id).read_bytes() == before


def test_the_update_refusal_sends_a_task_with_a_failed_step_to_the_reset(plan_context):
    """No closing call can close such a task as done; the named reset reopens the failed step."""
    plan_id = 'close-failed-step'
    add_basic_task(plan_id=plan_id, title='Failed Task', deliverable=1, steps=_FILES)
    _finalize(plan_id, 1, outcome='failed')
    _finalize(plan_id, 2)
    before = _record_path(plan_id).read_bytes()

    result = _update(plan_id, '--status', 'done')
    unchanged = _record_path(plan_id).read_bytes()
    [named] = _named_calls(result['message'], 'update')
    reset = cmd_update(_parse('update', *named))

    assert result['error'] == _CLOSE_THROUGH_UPDATE_REFUSED
    assert unchanged == before
    assert reset['status'] == 'success'
    assert [step['status'] for step in _record(plan_id)['steps']] == ['pending', 'pending']


def test_the_update_refusal_of_a_finished_task_names_its_last_step(plan_context):
    """With no open and no failed step the one closing call is named, on the last step, and it parses."""
    plan_id = 'close-owed'
    _task(plan_id, owed=True)

    result = _update(plan_id, '--status', 'done')

    [named] = _named_calls(result['message'], 'finalize-step')
    call = _parse('finalize-step', *named)
    assert (call.step, call.verification_complete) == (2, True)
