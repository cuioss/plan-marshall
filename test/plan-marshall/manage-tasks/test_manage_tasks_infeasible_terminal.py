#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""An ``infeasible`` task is terminal: no call takes it back into work.

Its record does not say whether the task has run, so a task that came back would
open at the current HEAD and hide what it had committed. The matched control of
every refusal is the same record with the recoverable status ``blocked``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from _manage_tasks_fixtures import _finalize_step_ns, add_basic_task, cmd_finalize_step, cmd_update

from conftest import parse_ns

_PLAN = 'infeasible-terminal'
_REFUSAL = 'task_infeasible_is_terminal'


@pytest.fixture
def task_file(plan_context) -> Path:
    """A two-step task whose first step is open, so finishing it does not close the task."""
    add_basic_task(plan_id=_PLAN, title='Task', deliverable=1, steps=['src/A.java', 'src/B.java'])
    path: Path = plan_context.plan_dir_for(_PLAN) / 'tasks' / 'TASK-001.json'
    return path


def _stored(task_file: Path, status: str) -> bytes:
    record = json.loads(task_file.read_text(encoding='utf-8'))
    task_file.write_text(json.dumps({**record, 'status': status}, indent=2), encoding='utf-8')
    return task_file.read_bytes()


def _update(*argv: str) -> dict:
    """Run ``update`` with arguments built by the real parser."""
    target = ('--plan-id', _PLAN, '--task-number', '1')
    result: dict = cmd_update(
        parse_ns('plan-marshall', 'manage-tasks', 'manage-tasks.py', 'update', *target, *argv, register=False)
    )
    return result


@pytest.mark.parametrize('status', ['pending', 'in_progress', 'blocked'])
def test_update_does_not_take_an_infeasible_task_back(task_file, status):
    """The refusal drops the other fields of the call too and names the replacement."""
    before = _stored(task_file, 'infeasible')

    refused = _update('--status', status, '--title', 'Renamed')

    assert (refused['status'], refused['error']) == ('error', _REFUSAL)
    assert 'commit-add' in refused['message']
    assert task_file.read_bytes() == before

    _stored(task_file, 'blocked')
    assert _update('--status', status, '--title', 'Renamed')['task']['status'] == status


def test_a_close_through_update_is_refused_without_naming_a_close_that_is_refused_too(task_file):
    """``--status done`` points a recoverable task at ``finalize-step``, an infeasible one at its replacement."""
    before = _stored(task_file, 'infeasible')

    refused = _update('--status', 'done')

    assert refused['error'] == _REFUSAL
    assert 'finalize-step' not in refused['message']
    assert task_file.read_bytes() == before

    _stored(task_file, 'blocked')
    assert _update('--status', 'done')['error'] == 'task_close_requires_finalize_step'


@pytest.mark.parametrize('outcome', ['done', 'skipped', 'failed'])
def test_finalize_step_does_not_take_an_infeasible_task_back(task_file, outcome):
    """Finishing a step would open the task again and give it a baseline at HEAD."""
    before = _stored(task_file, 'infeasible')

    refused = cmd_finalize_step(_finalize_step_ns(plan_id=_PLAN, task=1, step=1, outcome=outcome))

    assert (refused['status'], refused['error']) == ('error', _REFUSAL)
    assert task_file.read_bytes() == before

    _stored(task_file, 'blocked')
    finished = cmd_finalize_step(_finalize_step_ns(plan_id=_PLAN, task=1, step=1, outcome=outcome))
    assert finished['task_status'] == 'in_progress'


@pytest.mark.parametrize('argv', [('--status', 'infeasible'), ('--title', 'Renamed')], ids=['repeated', 'title'])
def test_a_call_that_keeps_the_status_is_accepted(task_file, argv):
    """Marking the task again and correcting its metadata do not take it back."""
    _stored(task_file, 'infeasible')

    result = _update(*argv)

    assert result['status'] == 'success'
    assert result['task']['status'] == 'infeasible'
