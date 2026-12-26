#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A counted reset raises the task's round counter and stops at the configured limit.

``update --status pending --count-verification-round`` resets a task and counts
one verification round in the same write. The limit is
``plan.phase-5-execute.max_iterations``. Once it is spent, the call blocks the
task and reopens nothing. The same reset without the option counts nothing and
has no limit. Every refused call leaves the record byte for byte as it was.
"""

from __future__ import annotations

import json
from pathlib import Path

import _config_core
import pytest
from _config_defaults import DEFAULT_PLAN_EXECUTE
from _manage_tasks_fixtures import (
    _core,
    _finalize_step_ns,
    _next_ns,
    add_basic_task,
    cmd_finalize_step,
    cmd_next,
    cmd_update,
)

from conftest import parse_ns

_PLAN_ID = 'verification-rounds'
_FILES = ['src/main/java/A.java', 'src/main/java/B.java']
_COUNTED = ('--status', 'pending', '--count-verification-round')
_LIMIT = 3


@pytest.fixture
def marshal_path(tmp_path, monkeypatch) -> Path:
    """Point the marshal.json reader at a file that allows ``_LIMIT`` rounds."""
    path: Path = tmp_path / 'marshal.json'
    monkeypatch.setattr(_config_core, 'MARSHAL_PATH', path)
    _write_limit(path, _LIMIT)
    return path


@pytest.fixture
def owed(plan_context, marshal_path) -> str:
    """A plan whose only task finished every step and is verification-owed."""
    add_basic_task(plan_id=_PLAN_ID, title='Owed Task', deliverable=1, steps=_FILES)
    _finish(1)
    _finish(2, owed=True)
    return _PLAN_ID


def _write_limit(path: Path, value: object) -> None:
    path.write_text(json.dumps({'plan': {'phase-5-execute': {'max_iterations': value}}}), encoding='utf-8')


def _finish(step: int, *, owed: bool = False) -> None:
    call = _finalize_step_ns(plan_id=_PLAN_ID, task=1, step=step, outcome='done')
    call.verification_owed = owed
    assert cmd_finalize_step(call)['status'] == 'success'


def _record_path() -> Path:
    path = _core.find_task_file(_core.get_tasks_dir(_PLAN_ID), 1)
    assert path is not None
    return Path(path)


def _record() -> dict:
    record: dict = _core.parse_task_file(_record_path().read_text(encoding='utf-8'))
    return record


def _set(**fields: object) -> None:
    """Change fields of the record, written with the trailing newline the script writes."""
    _record_path().write_text(_core.format_task_file({**_record(), **fields}).rstrip('\n') + '\n', encoding='utf-8')


def _update(*argv: str) -> dict:
    """Run ``update`` on the task with arguments built by the real parser."""
    args = parse_ns(
        'plan-marshall',
        'manage-tasks',
        'manage-tasks.py',
        'update',
        '--plan-id',
        _PLAN_ID,
        '--task-number',
        '1',
        *argv,
        register=False,
    )
    result: dict = cmd_update(args)
    return result


def _selected() -> tuple[int, int] | None:
    chosen = cmd_next(_next_ns(plan_id=_PLAN_ID))['next']
    return None if chosen is None else (chosen['task_number'], chosen['step_number'])


# --- rounds within the limit --------------------------------------------------


def test_the_first_counted_reset_of_a_task_without_a_counter_is_round_one(owed):
    """One write raises the counter and makes the task runnable again."""
    assert 'verification_rounds' not in _record()

    result = _update(*_COUNTED)

    assert result['status'] == 'success'
    assert result['verification_round'] == {'count': 1, 'limit': _LIMIT, 'limit_spent': False}
    assert result['reopened_step'] == {'number': 2, 'target': _FILES[1]}
    assert _record()['verification_rounds'] == 1
    assert _selected() == (1, 2)


def test_the_last_allowed_round_still_resets_the_task(owed):
    """The round that reaches the limit runs; only the one after it is refused."""
    _set(verification_rounds=_LIMIT - 1)

    result = _update(*_COUNTED)

    assert result['verification_round'] == {'count': _LIMIT, 'limit': _LIMIT, 'limit_spent': False}
    assert result['task']['status'] == 'pending'
    assert _selected() == (1, 2)


@pytest.mark.parametrize('limit', [0, 1, 3])
def test_the_task_is_blocked_after_exactly_the_configured_number_of_rounds(owed, marshal_path, limit):
    """Every round runs the task until it is owed again; ``next`` then stops returning it."""
    _write_limit(marshal_path, limit)
    rounds = 0
    while _update(*_COUNTED)['task']['status'] == 'pending':
        rounds += 1
        assert rounds <= limit, 'the counted reset passed its limit'
        assert _selected() == (1, 2)
        _finish(2, owed=True)

    assert rounds == limit
    assert _record()['status'] == 'blocked'
    assert _selected() is None


def test_a_missing_key_allows_the_default_number_of_rounds(owed, marshal_path):
    """A readable marshal.json without the key means the shipped default, as it does for manage-config."""
    marshal_path.write_text('{}', encoding='utf-8')

    result = _update(*_COUNTED)

    assert result['verification_round']['limit'] == DEFAULT_PLAN_EXECUTE['max_iterations']


# --- the limit is spent -------------------------------------------------------


def test_the_first_refused_round_blocks_the_task_and_reopens_nothing(owed):
    """Steps, owed marker, verdict and counter stay; only the status changes."""
    _set(verification_rounds=_LIMIT)
    before = _record()

    result = _update(*_COUNTED)

    assert result['status'] == 'success'
    assert result['verification_round'] == {'count': _LIMIT, 'limit': _LIMIT, 'limit_spent': True}
    assert result['task']['status'] == 'blocked'
    assert 'reopened_step' not in result
    assert _record() == {**before, 'status': 'blocked'}


def test_a_task_blocked_at_its_limit_stays_as_it_is(owed):
    """Repeating the refused call changes nothing."""
    _set(verification_rounds=_LIMIT, status='blocked')
    before = _record_path().read_bytes()

    result = _update(*_COUNTED)

    assert result['verification_round']['limit_spent'] is True
    assert result['task']['status'] == 'blocked'
    assert _record_path().read_bytes() == before


def test_a_task_blocked_with_rounds_left_runs_again(owed):
    """Being blocked is not what spends the limit: the control above differs in the counter alone."""
    _set(verification_rounds=_LIMIT - 1, status='blocked')

    result = _update(*_COUNTED)

    assert result['verification_round'] == {'count': _LIMIT, 'limit': _LIMIT, 'limit_spent': False}
    assert _selected() == (1, 2)


# --- the reset without the option ---------------------------------------------


@pytest.mark.parametrize('rounds', [None, 1, _LIMIT])
def test_a_reset_without_the_option_counts_nothing_and_has_no_limit(owed, rounds):
    """An operator can run a task again whatever its counter says."""
    if rounds is not None:
        _set(verification_rounds=rounds, status='blocked')

    result = _update('--status', 'pending')

    assert 'verification_round' not in result
    assert _record().get('verification_rounds') == rounds
    assert _selected() == (1, 2)


@pytest.mark.parametrize('broken', ['counter', 'limit'])
def test_a_reset_without_the_option_reads_neither_counter_nor_limit(owed, marshal_path, broken):
    """What stops a counted reset does not stop the plain one."""
    if broken == 'counter':
        _set(verification_rounds='two')
    else:
        marshal_path.unlink()

    assert _update('--status', 'pending')['status'] == 'success'
    assert _selected() == (1, 2)


# --- refusals: an error, and nothing written ----------------------------------


@pytest.mark.parametrize('counter', ['2', 'two', 1.5, True, None, -1, [1]])
def test_a_counter_that_is_not_a_count_is_refused(owed, counter):
    """A counter nobody can read never becomes round one."""
    _set(verification_rounds=counter)
    before = _record_path().read_bytes()

    result = _update(*_COUNTED)

    assert result['status'] == 'error'
    assert result['error'] == 'verification_rounds_unreadable'
    assert _record_path().read_bytes() == before


@pytest.mark.parametrize(
    'content',
    [
        pytest.param(None, id='no_marshal_json'),
        pytest.param('{ not json', id='malformed_json'),
        pytest.param('[]', id='top_level_not_an_object'),
        pytest.param('{"plan": []}', id='plan_not_an_object'),
        pytest.param('{"plan": {"phase-5-execute": 7}}', id='phase_not_an_object'),
        pytest.param('{"plan": {"phase-5-execute": {"max_iterations": "5"}}}', id='value_is_a_string'),
        pytest.param('{"plan": {"phase-5-execute": {"max_iterations": true}}}', id='value_is_a_boolean'),
        pytest.param('{"plan": {"phase-5-execute": {"max_iterations": null}}}', id='value_is_null'),
        pytest.param('{"plan": {"phase-5-execute": {"max_iterations": -1}}}', id='value_is_negative'),
    ],
)
def test_a_limit_that_cannot_be_read_is_refused(owed, marshal_path, content):
    """An unreadable limit is neither the default nor no limit."""
    if content is None:
        marshal_path.unlink()
    else:
        marshal_path.write_text(content, encoding='utf-8')
    before = _record_path().read_bytes()

    result = _update(*_COUNTED)

    assert result['status'] == 'error'
    assert result['error'] == 'verification_round_limit_unreadable'
    assert _record_path().read_bytes() == before


@pytest.mark.parametrize(
    'argv',
    [('--status', 'in_progress'), ('--status', 'blocked'), ('--status', 'infeasible'), ('--title', 'New Title')],
    ids=['in_progress', 'blocked', 'infeasible', 'no-status'],
)
def test_the_option_is_refused_without_a_reset_to_pending(owed, argv):
    """The control is the same call without the option, which is written."""
    _set(status='pending')
    before = _record_path().read_bytes()

    refused = _update(*argv, '--count-verification-round')
    unchanged = _record_path().read_bytes() == before
    control = _update(*argv)

    assert refused['status'] == 'error'
    assert refused['error'] == 'verification_round_requires_reset'
    assert unchanged
    assert control['status'] == 'success'
    assert _record_path().read_bytes() != before


@pytest.mark.parametrize(
    ('stored', 'status', 'code'),
    [
        ('in_progress', 'done', 'task_close_requires_finalize_step'),
        ('infeasible', 'pending', 'task_infeasible_is_terminal'),
    ],
)
def test_the_option_lifts_no_refusal_of_update(owed, stored, status, code):
    """Closing through ``update`` and reviving an infeasible task stay refused."""
    _set(status=stored)
    before = _record_path().read_bytes()

    result = _update('--status', status, '--count-verification-round')

    assert result['error'] == code
    assert _record_path().read_bytes() == before


def test_a_round_is_not_counted_when_another_field_is_refused(owed):
    """Counter, reset and the other fields are one write."""
    before = _record_path().read_bytes()

    result = _update(*_COUNTED, '--envelope-id', '0')

    assert result['status'] == 'error'
    assert _record_path().read_bytes() == before
