#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared imports, helpers, and Namespace builders for manage-tasks tests.

Sibling of the split test_manage_tasks_*.py files. Imported explicitly per
the persona-module-tester _fixtures.py / _manage_tasks_fixtures.py convention.
"""

import json
import os
import re
import uuid
from argparse import Namespace
from pathlib import Path

from decision_check import VERDICT_RECORD_SCHEMA, build_verdict_record

from conftest import get_script_path, load_script_module

# Matches a trailing parenthesized step-intent marker, e.g. ``path (write-new)``.
_STEP_INTENT_SUFFIX_RE = re.compile(r'\([a-z-]+\)\s*$')


def _with_intent(step, default_intent='write-replace'):
    """Return a step string carrying a trailing ``(intent)`` marker.

    Test fixtures pass bare step strings (file paths or verification commands);
    the required per-step intent marker is appended here so call sites stay
    terse. A step that already carries an explicit ``(intent)`` suffix is
    returned unchanged, letting individual tests pin a specific intent.
    """
    text = str(step).strip()
    if _STEP_INTENT_SUFFIX_RE.search(text):
        return text
    return f'{text} ({default_intent})'


# Script path for subprocess (CLI plumbing) tests
SCRIPT_PATH = get_script_path('plan-marshall', 'manage-tasks', 'manage-tasks.py')


_crud = load_script_module('plan-marshall', 'manage-tasks', '_tasks_crud.py', '_tasks_cmd_crud')
_query = load_script_module('plan-marshall', 'manage-tasks', '_tasks_query.py', '_tasks_cmd_query')
_step = load_script_module('plan-marshall', 'manage-tasks', '_cmd_step.py', '_tasks_cmd_step')
_core = load_script_module('plan-marshall', 'manage-tasks', '_tasks_core.py', '_tasks_cmd_core')

parse_stdin_task = _core.parse_stdin_task

cmd_prepare_add = _crud.cmd_prepare_add
cmd_commit_add = _crud.cmd_commit_add
cmd_remove = _crud.cmd_remove
cmd_update = _crud.cmd_update

cmd_read = _query.cmd_read
cmd_list = _query.cmd_list
cmd_next = _query.cmd_next
cmd_exists = _query.cmd_exists
cmd_loop_exit_guard = _query.cmd_loop_exit_guard
cmd_next_tasks = _query.cmd_next_tasks

step_module = _step
cmd_add_step = _step.cmd_add_step
cmd_finalize_step = _step.cmd_finalize_step
cmd_remove_step = _step.cmd_remove_step
cmd_update_step = _step.cmd_update_step


# =============================================================================
# Test Helpers
# =============================================================================


def build_task_toon(
    title='Test task',
    deliverable=None,
    domain='java',
    description='Task description',
    steps=None,
    depends_on='none',
    verification_commands=None,
    verification_criteria='',
    origin=None,
):
    """Build TOON content for task definition via stdin.

    Steps MUST be file paths per task contract (plan-type-api/standards/task-contract.md).
    """
    if deliverable is None:
        deliverable = 1
    if steps is None:
        steps = ['src/main/java/TestFile.java']
    if verification_commands is None:
        verification_commands = []

    lines = [
        f'title: {title}',
        f'deliverable: {deliverable}',
        f'domain: {domain}',
        f'description: {description}',
        'steps:',
    ]

    if origin is not None:
        lines.insert(3, f'origin: {origin}')

    for step in steps:
        lines.append(f'  - {_with_intent(step)}')

    lines.append(f'depends_on: {depends_on}')

    if verification_commands or verification_criteria:
        lines.append('verification:')
        if verification_commands:
            lines.append('  commands:')
            for cmd in verification_commands:
                lines.append(f'    - {cmd}')
        if verification_criteria:
            lines.append(f'  criteria: {verification_criteria}')

    return '\n'.join(lines)


def _add_ns(plan_id='test-plan', content=''):
    """Compatibility Namespace for legacy `cmd_add` call shape."""
    return Namespace(plan_id=plan_id, content=content)


def _prepare_add_ns(plan_id='test-plan', slot=None):
    return Namespace(plan_id=plan_id, slot=slot)


def _commit_add_ns(plan_id='test-plan', slot=None):
    return Namespace(plan_id=plan_id, slot=slot)


def _add_task(plan_id, toon_text, slot=None):
    """Run the three-step add flow end-to-end and return the commit result."""
    prep = cmd_prepare_add(_prepare_add_ns(plan_id=plan_id, slot=slot))
    if prep.get('status') != 'success':
        return prep
    Path(prep['path']).write_text(toon_text, encoding='utf-8')
    return cmd_commit_add(_commit_add_ns(plan_id=plan_id, slot=slot))


def _add_task_empty(plan_id, slot=None):
    """Run prepare-add and commit-add with an empty scratch file."""
    prep = cmd_prepare_add(_prepare_add_ns(plan_id=plan_id, slot=slot))
    if prep.get('status') != 'success':
        return prep
    Path(prep['path']).write_text('', encoding='utf-8')
    return cmd_commit_add(_commit_add_ns(plan_id=plan_id, slot=slot))


def cmd_add(ns):
    """Test shim: drive the three-step path-allocate add flow."""
    text = (ns.content or '').replace('\\n', '\n')
    if not text.strip():
        return _add_task_empty(ns.plan_id)
    return _add_task(ns.plan_id, text)


def _read_ns(plan_id='test-plan', number=1):
    return Namespace(plan_id=plan_id, task_number=number)


def _exists_ns(plan_id='test-plan', number=1):
    return Namespace(plan_id=plan_id, task_number=number)


def _list_ns(plan_id='test-plan', status='all', deliverable=None, ready=False, domain=None, profile=None):
    return Namespace(
        plan_id=plan_id, status=status, deliverable=deliverable, ready=ready, domain=domain, profile=profile
    )


def _next_ns(plan_id='test-plan', include_context=False, ignore_deps=False):
    return Namespace(plan_id=plan_id, include_context=include_context, ignore_deps=ignore_deps)


def _update_ns(
    plan_id='test-plan',
    number=1,
    title=None,
    description=None,
    depends_on=None,
    status=None,
    domain=None,
    profile=None,
    skills=None,
    deliverable=None,
    cost_size=None,
    predicted_cost_tokens=None,
    envelope_id=None,
):
    return Namespace(
        plan_id=plan_id,
        task_number=number,
        title=title,
        description=description,
        depends_on=depends_on,
        status=status,
        domain=domain,
        profile=profile,
        skills=skills,
        deliverable=deliverable,
        cost_size=cost_size,
        predicted_cost_tokens=predicted_cost_tokens,
        envelope_id=envelope_id,
    )


def _remove_ns(plan_id='test-plan', number=1):
    return Namespace(plan_id=plan_id, task_number=number)


_AUTO_DIGEST = object()


def _current_worktree_digest(plan_id, task=1, step=1):
    """Compute the worktree digest a closing verdict would carry for this task."""
    try:
        import _task_artifacts as artifacts

        base_dir = os.environ.get('PLAN_BASE_DIR')
        if not base_dir:
            return None
        path = Path(base_dir) / 'plans' / plan_id / 'tasks' / f'TASK-{task:03d}.json'
        record = json.loads(path.read_text(encoding='utf-8'))
        base = record.get(artifacts.TASK_START_SHA_FIELD)
        if not isinstance(base, str) or not artifacts.is_object_id(base):
            head = artifacts._git(artifacts._checkout_root(), 'rev-parse', 'HEAD')
            base = head.strip() if head else None
        if not isinstance(base, str) or not artifacts.is_object_id(base):
            return None
        return artifacts.current_worktree_state_digest(base)
    except Exception:
        return None


def _current_diff_digest(plan_id, task=1, step=1):
    """Compute the pinned-flag live diff digest a closing verdict must carry."""
    try:
        import _task_artifacts as artifacts

        base_dir = os.environ.get('PLAN_BASE_DIR')
        if not base_dir:
            return None
        path = Path(base_dir) / 'plans' / plan_id / 'tasks' / f'TASK-{task:03d}.json'
        record = json.loads(path.read_text(encoding='utf-8'))
        base = record.get(artifacts.TASK_START_SHA_FIELD)
        if not isinstance(base, str) or not artifacts.is_object_id(base):
            head = artifacts._git(artifacts._checkout_root(), 'rev-parse', 'HEAD')
            base = head.strip() if head else None
        if not isinstance(base, str) or not artifacts.is_object_id(base):
            return None
        return artifacts.current_diff_digest(base)
    except Exception:
        return None


def _write_verdict_record(
    plan_id,
    *,
    status,
    reversal_count,
    not_checkable,
    confirmed_reading,
    decision_ids,
    decision_bindings=None,
    worktree_digest,
    diff_digest,
):
    """Write a signed verdict record fixture and return its path."""
    ids = [item.strip() for item in (decision_ids or '').split(',') if item.strip()]
    record = build_verdict_record(
        {
            'schema': VERDICT_RECORD_SCHEMA,
            'status': status,
            'reversal_count': reversal_count if reversal_count is not None else 0,
            'not_checkable': [item.strip() for item in (not_checkable or '').split(',') if item.strip()],
            'confirmed_by_reading': [item.strip() for item in (confirmed_reading or '').split(',') if item.strip()],
            'decisions_count': len(ids),
            'decision_ids': ids,
            'decision_bindings': list(decision_bindings or []),
            'base_ref': 'a' * 40,
            'worktree_digest': worktree_digest,
            'diff_digest': diff_digest,
            'decisions_digest': '1' * 64,
        }
    )
    base = Path(os.environ.get('PLAN_BASE_DIR') or '.plan')
    target = base / 'temp' / 'verdict-records' / f'{plan_id}-{uuid.uuid4().hex}.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=2, sort_keys=True), encoding='utf-8')
    return str(target)


def _finalize_step_ns(
    plan_id='test-plan',
    task=1,
    step=1,
    outcome='done',
    reason=None,
    reversal_status='clean',
    reversal_count=0,
    reversal_not_checkable=None,
    reversal_confirmed_reading=None,
    reversal_worktree_digest=_AUTO_DIGEST,
    reversal_diff_digest=_AUTO_DIGEST,
    reversal_decision_ids=None,
    reversal_decision_bindings=None,
    reversal_verdict_file=_AUTO_DIGEST,
):
    if reversal_verdict_file is _AUTO_DIGEST:
        if reversal_status is None:
            reversal_verdict_file = None
        else:
            if reversal_worktree_digest is _AUTO_DIGEST:
                reversal_worktree_digest = _current_worktree_digest(plan_id, task, step)
            if reversal_diff_digest is _AUTO_DIGEST:
                reversal_diff_digest = _current_diff_digest(plan_id, task, step)
            reversal_verdict_file = _write_verdict_record(
                plan_id,
                status=reversal_status,
                reversal_count=reversal_count,
                not_checkable=reversal_not_checkable,
                confirmed_reading=reversal_confirmed_reading,
                decision_ids=reversal_decision_ids,
                decision_bindings=reversal_decision_bindings,
                worktree_digest=reversal_worktree_digest,
                diff_digest=reversal_diff_digest,
            )
    return Namespace(
        plan_id=plan_id,
        task_number=task,
        step=step,
        outcome=outcome,
        reason=reason,
        reversal_verdict_file=reversal_verdict_file,
    )


def _add_step_ns(plan_id='test-plan', task=1, target='New Step', after=None, intent='write-replace'):
    return Namespace(plan_id=plan_id, task_number=task, target=target, after=after, intent=intent)


def _remove_step_ns(plan_id='test-plan', task=1, step=1):
    return Namespace(plan_id=plan_id, task_number=task, step=step)


def _update_step_ns(
    plan_id='test-plan', task=1, step_number=1, intent='write-replace', reason='because', finding_id=None
):
    return Namespace(
        plan_id=plan_id,
        task_number=task,
        step_number=step_number,
        intent=intent,
        reason=reason,
        finding_id=finding_id,
    )


def _next_tasks_ns(plan_id='test-plan'):
    return Namespace(plan_id=plan_id)


def add_basic_task(
    plan_id='test-plan',
    title='Test task',
    deliverable=1,
    domain='java',
    description='Task description',
    steps=None,
    depends_on='none',
    origin=None,
):
    """Helper to add a task with minimal required params via direct import."""
    toon = build_task_toon(
        title=title,
        deliverable=deliverable,
        domain=domain,
        description=description,
        steps=steps,
        depends_on=depends_on,
        origin=origin,
    )
    return cmd_add(_add_ns(plan_id=plan_id, content=toon.replace('\n', '\\n')))
