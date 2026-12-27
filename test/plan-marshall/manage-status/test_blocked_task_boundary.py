#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The 5-execute → 6-finalize boundary refuses while a task is blocked.

``cmd_transition`` asks ``_invariants.read_blocked_task_ids`` before it verifies
anything else: a blocked task refuses with ``blocked_tasks_hold_phase``, and a
task store that neither ``loop-exit-guard`` nor the ``list --status blocked``
fallback can read refuses with ``blocked_tasks_unreadable``. Both write nothing.
Once the operator's decision is recorded on the task it is no longer blocked,
and the boundary lets the phase end.

Each refusal has a matched control that differs in the one variable: what the
task store answers.
"""

import json
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

# PLAIN imports: the stubs must patch the module objects the production path reads.
import _handshake_commands as _cmds
import _invariants as _inv
import pytest
from toon_parser import serialize_toon

from conftest import load_script_module

_lifecycle = load_script_module('plan-marshall', 'manage-status', '_cmd_lifecycle.py', '_status_cmd_lifecycle_blocked')
_query = load_script_module('plan-marshall', 'manage-status', '_status_query.py', '_status_query_blocked')

cmd_transition = _lifecycle.cmd_transition

_TASKS = 'plan-marshall:manage-tasks:manage-tasks'
_HOLD = 'blocked_tasks_hold_phase'
_UNREADABLE = 'blocked_tasks_unreadable'


def test_the_invariants_module_is_the_instance_the_production_path_resolves():
    assert sys.modules['_invariants'] is _inv
    assert sys.modules['_handshake_commands'] is _cmds


def _guard_answer(blocked: list[int]) -> str:
    """The guard's result as the real serializer prints it."""
    answer: str = serialize_toon(
        {
            'plan_id': 'p',
            'pending_count': 0,
            'pending_ids': [],
            'in_progress_count': 0,
            'in_progress_ids': [],
            'blocked_count': len(blocked),
            'blocked_ids': blocked,
            'status': 'blocked' if blocked else 'success',
        }
    )
    return answer


def _list_answer(blocked: list[int]) -> str:
    answer: str = serialize_toon(
        {
            'status': 'success',
            'plan_id': 'p',
            'tasks_table': [{'number': number, 'title': f'T{number}', 'status': 'blocked'} for number in blocked],
        }
    )
    return answer


@pytest.fixture
def task_store(monkeypatch):
    """Answer the two manage-tasks reads of the boundary; every other script call is the real one.

    ``guard`` and ``listing`` hold what each read prints, ``None`` for a call
    that cannot be made. ``calls`` records the verbs asked, in order.
    """
    store: dict = {'guard': _guard_answer([]), 'listing': _list_answer([]), 'calls': []}
    real = _inv._run_script

    def _stub(args: list[str]):
        if args[0] != _TASKS:
            return real(args)
        store['calls'].append(args[1])
        if args[1] == 'loop-exit-guard':
            return store['guard']
        if args[1] == 'list' and args[args.index('--status') + 1] == 'blocked':
            return store['listing']
        return None

    monkeypatch.setattr(_inv, '_run_script', _stub)
    return store


# --- the read -----------------------------------------------------------------


def test_the_read_names_the_blocked_tasks_the_guard_reports(task_store):
    task_store['guard'] = _guard_answer([2, 5])

    assert _inv.read_blocked_task_ids('p') == [2, 5]
    assert task_store['calls'] == ['loop-exit-guard']


def test_the_read_of_a_queue_without_a_blocked_task_is_empty_not_unreadable(task_store):
    assert _inv.read_blocked_task_ids('p') == []


@pytest.mark.parametrize(
    'guard',
    [None, 'not toon at all {', serialize_toon({'status': 'success', 'pending_count': 0})],
    ids=['unreachable', 'unparsable', 'without-the-field'],
)
def test_the_read_falls_back_to_the_list_when_the_guard_does_not_answer(task_store, guard):
    """A guard that cannot be called, or answers without the field, is not an empty answer."""
    task_store['guard'] = guard
    task_store['listing'] = _list_answer([3])

    assert _inv.read_blocked_task_ids('p') == [3]
    assert task_store['calls'] == ['loop-exit-guard', 'list']


def test_the_read_is_unreadable_when_neither_call_answers(task_store):
    task_store['guard'] = None
    task_store['listing'] = None

    assert _inv.read_blocked_task_ids('p') is None


# --- the boundary -------------------------------------------------------------


@pytest.fixture
def _stubbed_invariants(monkeypatch):
    """A registry that never drifts, so the blocked-task check is the only variable."""
    state = {'main_sha': 'abc123', 'task_state_hash': 'hash-tasks', 'unfinished_tasks_count': 0}
    stubbed = [(name, lambda _pid, _md: True, lambda _pid, _md, _phase, name=name: state[name]) for name in state]
    monkeypatch.setattr(_inv, 'INVARIANTS', stubbed)
    monkeypatch.setattr(_cmds, 'INVARIANTS', stubbed)
    monkeypatch.setattr(_cmds, '_load_status_metadata', lambda _pid: {})


@pytest.fixture
def boundary_plan(plan_context, _stubbed_invariants, tmp_path: Path) -> tuple[str, Path]:
    """A plan at 5-execute with a captured row, a clean worktree and a readable branch start."""
    repo = tmp_path / 'wt'
    repo.mkdir()
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(repo)], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 't@t.test'], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Test'], check=True)
    (repo / '.gitignore').write_text('.plan/\n')
    (repo / 'src.py').write_text('x = 1\n')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-m', 'init'], check=True)

    plan_id = 'blocked-boundary'
    _lifecycle.cmd_create(
        Namespace(
            plan_id=plan_id,
            title='Blocked Boundary',
            phases='1-init,2-refine,3-outline,4-plan,5-execute,6-finalize',
            force=False,
        )
    )
    for phase in ('1-init', '2-refine', '3-outline', '4-plan'):
        _query.cmd_update_phase(Namespace(plan_id=plan_id, phase=phase, status='done'))
    _query.cmd_set_phase(Namespace(plan_id=plan_id, phase='5-execute'))
    plan_dir: Path = plan_context.plan_dir_for(plan_id)
    status_path = plan_dir / 'status.json'
    status = json.loads(status_path.read_text(encoding='utf-8'))
    status['metadata'] = {'use_worktree': True, 'worktree_path': str(repo)}
    status_path.write_text(json.dumps(status), encoding='utf-8')
    (plan_dir / 'references.json').write_text(json.dumps({'base_branch': 'main'}), encoding='utf-8')
    _cmds.cmd_capture(Namespace(plan_id=plan_id, phase='5-execute', override=False, reason=None, strict=False))
    return plan_id, status_path


def _transition(plan_id: str) -> dict:
    result: dict = cmd_transition(Namespace(plan_id=plan_id, completed='5-execute'))
    return result


def test_the_boundary_refuses_while_a_task_is_blocked_and_writes_nothing(boundary_plan, task_store):
    plan_id, status_path = boundary_plan
    task_store['guard'] = _guard_answer([4])
    before = status_path.read_bytes()

    result = _transition(plan_id)

    assert (result['status'], result['error']) == ('error', _HOLD)
    assert result['blocked_ids'] == [4]
    assert 'TASK-4' in result['message']
    assert '--status infeasible' in result['message']
    assert status_path.read_bytes() == before


def test_the_boundary_lets_the_phase_end_without_a_blocked_task(boundary_plan, task_store):
    """Control, and the state after the operator's decision: the store names no blocked task."""
    plan_id, status_path = boundary_plan

    result = _transition(plan_id)

    assert result['status'] == 'success', result
    assert json.loads(status_path.read_text(encoding='utf-8'))['current_phase'] == '6-finalize'


def test_the_boundary_refuses_through_the_fallback_when_the_guard_cannot_be_called(boundary_plan, task_store):
    plan_id, status_path = boundary_plan
    task_store['guard'] = None
    task_store['listing'] = _list_answer([7])
    before = status_path.read_bytes()

    result = _transition(plan_id)

    assert (result['error'], result['blocked_ids']) == (_HOLD, [7])
    assert status_path.read_bytes() == before


def test_the_boundary_refuses_a_task_store_it_cannot_read_and_writes_nothing(boundary_plan, task_store):
    """A store nobody read is not a store without a blocked task; it names no task."""
    plan_id, status_path = boundary_plan
    task_store['guard'] = None
    task_store['listing'] = None
    before = status_path.read_bytes()

    result = _transition(plan_id)

    assert (result['status'], result['error']) == ('error', _UNREADABLE)
    assert 'blocked_ids' not in result
    assert status_path.read_bytes() == before


def test_both_refusals_block_the_transition_at_the_command_line():
    """The CLI exits non-zero on exactly the codes of this set."""
    assert {_HOLD, _UNREADABLE} <= _lifecycle.VERIFY_REFUSAL_ERRORS
    assert _lifecycle.verify_blocks_transition({'status': 'error', 'error': _HOLD})
    assert _lifecycle.verify_blocks_transition({'status': 'error', 'error': _UNREADABLE})


def test_a_caller_that_forces_the_gates_is_refused_all_the_same(boundary_plan, task_store):
    """The transition takes no flag that passes a blocked task: an extra attribute changes nothing."""
    plan_id, status_path = boundary_plan
    task_store['guard'] = _guard_answer([4])
    before = status_path.read_bytes()

    result: dict = cmd_transition(Namespace(plan_id=plan_id, completed='5-execute', force=True))

    assert result['error'] == _HOLD
    assert status_path.read_bytes() == before
