#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
# ruff: noqa: I001
"""Tests for the ``update --status done`` refusal of manage-tasks.

A task closes only through its closing ``finalize-step``: that call carries the
verification-owed hold and the reversal-verdict gate. ``update --status done``
is therefore refused as a whole, whatever state the task is in and whatever
other field the call carries, and the task record stays byte-identical.
"""

import json

import pytest

from conftest import parse_ns

from _manage_tasks_fixtures import (
    _finalize_step_ns,
    add_basic_task,
    cmd_finalize_step,
    cmd_update,
)

REFUSAL_CODE = 'task_close_requires_finalize_step'
PLAN_ID = 'upd-done-refused'
ONE_STEP = ['src/main/java/A.java']


def _update(*argv):
    """Run ``update`` on TASK-1 with a namespace built by the script's own parser."""
    ns = parse_ns(
        'plan-marshall',
        'manage-tasks',
        'manage-tasks.py',
        'update',
        '--plan-id',
        PLAN_ID,
        '--task-number',
        '1',
        *argv,
        register=False,
    )
    return cmd_update(ns)


def _open_with_pending_step():
    """Leave the task as created: ``pending``, its only step not run."""


def _hold_as_owed():
    """Finalize the last step with ``--verification-owed``, so the task stays open."""
    ns = _finalize_step_ns(plan_id=PLAN_ID, task=1, step=1, outcome='done')
    ns.verification_owed = True
    assert cmd_finalize_step(ns)['verification_owed'] is True


def _close():
    """Close the task the sanctioned way."""
    assert cmd_finalize_step(_finalize_step_ns(plan_id=PLAN_ID, task=1, step=1))['task_status'] == 'done'


@pytest.fixture
def task_file(plan_context):
    """Create a one-step task and return the path of its record."""
    add_basic_task(plan_id=PLAN_ID, title='Task', deliverable=1, steps=ONE_STEP)
    return plan_context.plan_dir_for(PLAN_ID) / 'tasks' / 'TASK-001.json'


TASK_STATES = pytest.mark.parametrize(
    'arrange',
    [_open_with_pending_step, _hold_as_owed, _close],
    ids=['pending-steps', 'verification-owed', 'already-done'],
)


@TASK_STATES
def test_update_to_done_is_refused_with_the_stated_code(task_file, arrange):
    """The refusal carries its own error code in every task state."""
    arrange()

    result = _update('--status', 'done')

    assert result['status'] == 'error'
    assert result['error'] == REFUSAL_CODE


@TASK_STATES
def test_the_refusal_names_the_closing_finalize_step(task_file, arrange):
    """The message gives the call that closes this task; an unknown status is answered without it."""
    arrange()

    refused = _update('--status', 'done')
    unknown = _update('--status', 'finished')

    assert f'finalize-step --plan-id {PLAN_ID} --task-number 1 ' in refused['message']
    assert '--reversal-verdict-file' in refused['message']
    assert unknown['status'] == 'error'
    assert 'finalize-step' not in unknown['message']


def test_the_refusal_of_an_owed_task_names_the_owed_close(task_file):
    """An owed task is pointed at the close that waits for the build, no other task is."""
    open_message = _update('--status', 'done')['message']
    _hold_as_owed()

    owed_message = _update('--status', 'done')['message']

    assert '--verification-complete' in owed_message
    assert '--verification-complete' not in open_message


@TASK_STATES
def test_a_refused_update_leaves_the_record_byte_identical(task_file, arrange):
    """Nothing is written, so an owed task is still owed and a pending one still pending."""
    arrange()
    before = task_file.read_bytes()

    result = _update('--status', 'done')

    assert result['status'] == 'error'
    assert task_file.read_bytes() == before


def test_the_refusal_states_the_status_the_task_keeps(task_file):
    """An already-closed task is answered as such, not as a task that still has to close."""
    open_message = _update('--status', 'done')['message']
    _close()

    closed_message = _update('--status', 'done')['message']

    assert 'already done' in closed_message
    assert 'already done' not in open_message


@pytest.mark.parametrize(
    'other_field',
    [('--title', 'New title'), ('--description', 'New text'), ('--cost-size', 'M'), ('--domain', 'python')],
    ids=['title', 'description', 'cost-size', 'domain'],
)
def test_a_field_beside_the_done_status_is_refused_with_it(task_file, other_field):
    """The call is refused as a whole; the same field without ``--status done`` is written."""
    before = task_file.read_bytes()

    refused = _update(*other_field, '--status', 'done')

    assert refused['error'] == REFUSAL_CODE
    assert task_file.read_bytes() == before

    accepted = _update(*other_field)

    assert accepted['status'] == 'success'
    assert task_file.read_bytes() != before


@pytest.mark.parametrize('status', ['pending', 'in_progress', 'blocked', 'infeasible'])
def test_every_other_status_is_written_to_an_owed_task(task_file, status):
    """The matched control: only the value ``done`` is refused, on the same owed task."""
    _hold_as_owed()

    result = _update('--status', status)

    assert result['status'] == 'success'
    assert json.loads(task_file.read_text(encoding='utf-8'))['status'] == status


def test_an_absent_task_is_reported_as_absent_not_as_a_refused_close(plan_context):
    """The refusal concerns an existing task, so a wrong number keeps its own answer."""
    plan_context.plan_dir_for(PLAN_ID)

    result = _update('--status', 'done')

    assert result['status'] == 'error'
    assert 'not found' in result['message']
    assert result['error'] != REFUSAL_CODE
