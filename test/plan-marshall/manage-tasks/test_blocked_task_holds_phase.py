#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A blocked task holds the execute phase until the operator decides.

``loop-exit-guard`` reports the blocked tasks and answers ``status: blocked``
while one exists: neither ``continue``, because a dispatch would run nothing for
the task, nor ``success``, because the queue is not finished. The operator's
decision to go on without the task is one call, ``update --status infeasible``,
and after it the guard lets the phase end. A ``failed`` task keeps its
treatment: the guard does not count it.

The documents that route on the guard are checked for the same contract: each
element a passage must state is paired with the control that the passage
without it is reported.
"""

from __future__ import annotations

import re
from argparse import Namespace

import _invariants
import pytest
from _manage_tasks_fixtures import (
    _finalize_step_ns,
    _update_ns,
    add_basic_task,
    cmd_finalize_step,
    cmd_loop_exit_guard,
    cmd_update,
)
from toon_parser import serialize_toon

from conftest import MARKETPLACE_ROOT, parse_ns

_PLAN_ID = 'blocked-holds-phase'
_SKILLS = MARKETPLACE_ROOT / 'plan-marshall' / 'skills'
_EXECUTION_MD = _SKILLS / 'plan-marshall' / 'workflow' / 'execution.md'
_PHASE_5 = _SKILLS / 'phase-5-execute' / 'SKILL.md'
_MANAGE_TASKS = _SKILLS / 'manage-tasks' / 'SKILL.md'
_TASK_CONTRACT = _SKILLS / 'manage-tasks' / 'standards' / 'task-contract.md'

_CLEAN_EXIT = 'clean exit permitted'
_RELEASE_CALL = '--task-number {N} --status infeasible'
_REFUSAL_CODE = '`blocked_tasks_hold_phase`'
_END_TITLE = '§ "Ending the rounds of a task"'


def _guard() -> dict:
    result: dict = cmd_loop_exit_guard(Namespace(plan_id=_PLAN_ID))
    return result


def _add(title: str) -> None:
    add_basic_task(plan_id=_PLAN_ID, title=title, deliverable=1, steps=['src/Main.py'])


def _set(task: int, status: str) -> dict:
    result: dict = cmd_update(_update_ns(plan_id=_PLAN_ID, number=task, status=status))
    return result


# --- the guard ----------------------------------------------------------------


def test_a_blocked_task_alone_is_no_clean_exit_and_no_dispatch(plan_context):
    """The control is the same task not blocked: finished, and the exit is clean."""
    _add('Only')
    assert _set(1, 'blocked')['status'] == 'success'

    held = _guard()

    assert held['status'] == 'blocked'
    assert (held['blocked_count'], held['blocked_ids']) == (1, [1])
    assert _CLEAN_EXIT not in held['message']
    assert 'TASK-1' in held['message']


def test_a_finished_queue_without_a_blocked_task_exits_cleanly(plan_context):
    """Control: one variable differs — the task was finished instead of blocked."""
    _add('Only')
    cmd_finalize_step(_finalize_step_ns(plan_id=_PLAN_ID, task=1, step=1, outcome='done'))

    clean = _guard()

    assert clean['status'] == 'success'
    assert (clean['blocked_count'], clean['blocked_ids']) == (0, [])
    assert _CLEAN_EXIT in clean['message']


def test_a_blocked_task_beside_a_pending_one_is_not_answered_with_continue(plan_context):
    """The pending task is still reported, and the answer is the blocked one.

    The control is the same queue with the blocked task pending again, which is
    answered with ``continue``.
    """
    _add('Blocked')
    _add('Pending')
    _set(1, 'blocked')

    held = _guard()

    assert held['status'] == 'blocked'
    assert held['blocked_ids'] == [1]
    assert (held['pending_count'], held['pending_ids']) == (1, [2])

    _set(1, 'pending')
    assert _guard()['status'] == 'continue'


def test_the_recorded_decision_of_the_operator_lets_the_phase_end(plan_context):
    """One call records it on the task, and the guard no longer holds the phase."""
    _add('Blocked')
    _set(1, 'blocked')
    assert _guard()['status'] == 'blocked'

    released = _set(1, 'infeasible')

    assert released['status'] == 'success'
    after = _guard()
    assert after['status'] == 'success'
    assert (after['blocked_count'], after['blocked_ids']) == (0, [])


def test_a_failed_task_keeps_its_treatment(plan_context):
    """Pin: the guard does not count a failed task, with or without the change."""
    _add('Failed')
    cmd_finalize_step(_finalize_step_ns(plan_id=_PLAN_ID, task=1, step=1, outcome='failed', reason='intentional'))

    result = _guard()

    assert result['status'] == 'success'
    assert result['blocked_ids'] == []


def test_the_message_of_the_blocked_answer_names_calls_the_parser_takes(plan_context):
    """Both ways on are named as commands, and the real parser reads each."""
    _add('Blocked')
    _set(1, 'blocked')

    named = re.findall(r'manage-tasks (update [^`]+)`', _guard()['message'])

    assert [call.split()[-1] for call in named] == ['pending', 'infeasible']
    for call in named:
        parsed = parse_ns('plan-marshall', 'manage-tasks', 'manage-tasks.py', *call.split(), register=False)
        assert (parsed.plan_id, parsed.task_number) == (_PLAN_ID, 1)


# --- the guard's answer, as the phase boundary reads it ------------------------


def test_the_boundary_read_takes_the_blocked_tasks_from_the_real_guard_answer(plan_context, monkeypatch):
    """The read the 5-execute boundary makes is fed what the real guard prints.

    Only the process hop is replaced: the guard runs in-process over the real
    task store and its result is serialized as the script prints it. The
    control is the same store after the operator's recorded decision.
    """
    _add('Blocked')
    _add('Done')
    cmd_finalize_step(_finalize_step_ns(plan_id=_PLAN_ID, task=2, step=1, outcome='done'))
    _set(1, 'blocked')

    def _run(args: list[str]) -> str | None:
        if args[1] != 'loop-exit-guard':
            return None
        printed: str = serialize_toon(cmd_loop_exit_guard(Namespace(plan_id=args[args.index('--plan-id') + 1])))
        return printed

    monkeypatch.setattr(_invariants, '_run_script', _run)

    assert _invariants.read_blocked_task_ids(_PLAN_ID) == [1]

    _set(1, 'infeasible')

    assert _invariants.read_blocked_task_ids(_PLAN_ID) == []


# --- the documents that route on the guard ------------------------------------


def _between(text: str, start: str, end: str) -> str:
    assert start in text, f'start marker {start!r} not found'
    tail = text.split(start, 1)[1]
    assert end in tail, f'end marker {end!r} not found after {start!r}'
    return ' '.join(tail.split(end, 1)[0].split())


def _passage(name: str) -> str:
    execution = _EXECUTION_MD.read_text(encoding='utf-8')
    phase_5 = _PHASE_5.read_text(encoding='utf-8')
    manage_tasks = _MANAGE_TASKS.read_text(encoding='utf-8')
    contract = _TASK_CONTRACT.read_text(encoding='utf-8')
    passages = {
        'end': lambda: _between(execution, '#### Ending the rounds of a task', '\n### '),
        'peek': lambda: _between(execution, 'Inspect the returned TOON:', '- **`status: continue`**'),
        'fence': lambda: _between(
            execution, '**Boundary-call fence** — the existing', '### Verification-feedback triage'
        ),
        'completion': lambda: _between(
            execution,
            '**Phase handshake**: Capture invariants for the just-completed `5-execute` phase',
            '**Recovery branch — `worktree_unreadable_at_boundary`**',
        ),
        'step-12a': lambda: _between(phase_5, '**Combine the two verdicts.**', '**If EITHER gate refused**'),
        'force': lambda: _between(phase_5, '**`--force` escape**', '\n### '),
        'guard-skill': lambda: _between(manage_tasks, '### Loop-Exit Guard (`loop-exit-guard`)', '\n### '),
        'state-machine': lambda: _between(contract, '## Task State Machine', '\n## '),
    }
    return passages[name]()


_CONTRACT = {
    'end': {
        'names the answer of the guard': 'answers `status: blocked`',
        'names the refusal of the boundary': _REFUSAL_CODE,
        'records the decision on the task': 'record the decision on the task',
        'names the one call': _RELEASE_CALL,
        'lets the phase end after it': 'the guard and the boundary let the phase end',
        'keeps the failed task as it was': 'a pending finding is owned by a `failed` or `infeasible` task',
    },
    'peek': {
        'branches on the blocked answer': '**`status: blocked`**',
        'does not dispatch': 'a dispatch would run nothing for it',
        'does not end the phase': 'do NOT go to Execute Phase Completion',
        'names the end of the rounds': _END_TITLE,
    },
    'fence': {'follows the guard': 'a `status: blocked` answer is never a clean exit'},
    'completion': {'names the refusal': _REFUSAL_CODE, 'names where it is resolved': _END_TITLE},
    'step-12a': {
        'asks the guard': 'answers `status: blocked`',
        'names the refusal of the boundary': _REFUSAL_CODE,
        'does not advance the phase': 'do NOT call `manage-status transition`, whatever the two gates say',
        'names the end of the rounds': _END_TITLE,
    },
    'force': {'does not pass a blocked task': '`--force` does not pass a `blocked` task'},
    'guard-skill': {
        'lists the status': 'status: continue | blocked | success',
        'lists the fields': '`blocked_ids`',
        'says why it is not continue': 'a dispatch would run nothing',
        'names the one call': '--status infeasible',
    },
    'state-machine': {'allows the release': '| `blocked` | `pending`, `in_progress`, `infeasible` ('},
}

#: The prose conditions that searched the logs for a blocked task; the guard replaced them.
_REMOVED = (
    'A task that a `Verification rounds ended` line in the work log names is still `blocked`',
    'no later decision-log line records',
    'does not count a `blocked`, `failed` or `infeasible` task',
    'While a condition in step 3',
    'while a condition in step 3',
)

_ELEMENTS = [(passage, element) for passage, elements in _CONTRACT.items() for element in elements]
assert _ELEMENTS, 'the contract names no element to remove'


def _missing(passage: str, elements: dict[str, str]) -> list[str]:
    return [name for name, phrase in elements.items() if phrase not in passage]


@pytest.mark.parametrize('passage', sorted(_CONTRACT))
def test_each_passage_follows_the_guard(passage):
    assert _missing(_passage(passage), _CONTRACT[passage]) == []


@pytest.mark.parametrize(('passage', 'element'), _ELEMENTS, ids=[f'{p}:{e}' for p, e in _ELEMENTS])
def test_a_passage_without_one_element_is_reported(passage, element):
    """Control: the shipped passage with that one phrase taken out."""
    elements = _CONTRACT[passage]
    damaged = _passage(passage).replace(elements[element], '')

    assert _missing(damaged, elements) == [element]


def test_no_document_decides_a_blocked_task_by_searching_the_logs():
    """The log-searching conditions are gone from both documents."""
    text = _EXECUTION_MD.read_text(encoding='utf-8') + _PHASE_5.read_text(encoding='utf-8')
    collapsed = ' '.join(text.split())

    assert [phrase for phrase in _REMOVED if phrase in collapsed] == []


def test_the_call_that_records_the_decision_is_one_the_parser_takes():
    """The section prints the call in a fenced block, and the real parser reads it."""
    section = _EXECUTION_MD.read_text(encoding='utf-8').split('#### Ending the rounds of a task', 1)[1]
    notation = 'plan-marshall:manage-tasks:manage-tasks'
    calls = []
    for block in re.findall(r'```bash\n(.*?)```', section.split('\n### ', 1)[0], flags=re.DOTALL):
        for line in re.sub(r'\\\n\s*', ' ', block).splitlines():
            if notation in line:
                arguments = line.split(notation, 1)[1].split()
                calls.append([a.replace('{plan_id}', _PLAN_ID).replace('{N}', '1') for a in arguments])

    assert ['update', '--plan-id', _PLAN_ID, '--task-number', '1', '--status', 'infeasible'] in calls
    for arguments in calls:
        parsed = parse_ns('plan-marshall', 'manage-tasks', 'manage-tasks.py', *arguments, register=False)
        assert parsed.plan_id == _PLAN_ID
