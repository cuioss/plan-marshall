#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A stored baseline that names no commit of the repository counts as missing.

A reset and ``update --task-start-sha`` replace it like a malformed one, and the
close that cannot read a diff against it names the recovery. A repository that
cannot be read is refused instead: nothing shows that the commit is gone.
"""

from __future__ import annotations

import _task_artifacts as _artifacts
import pytest
from _manage_tasks_fixtures import _finalize_step_ns, cmd_finalize_step, cmd_update
from test_manage_tasks_baseline_recovery import (
    _PLAN,
    _close_refusal,
    _named_update,
    _record_baseline,
    _update,
    plan_repo,
)

_RESET = ('--plan-id', _PLAN, '--task-number', '1', '--status', 'pending')
_UNREADABLE = 'task_start_state_unreadable'


def _opened_with(plan_repo, commit: str) -> None:
    """Store the baseline ``commit`` on the opened task and finish its steps."""
    plan_repo.store(status='in_progress', task_start_sha=plan_repo.commits[commit])
    plan_repo.finish_steps()


def _lose_the_checkout(plan_repo, monkeypatch) -> None:
    monkeypatch.setattr(_artifacts, 'cwd_checkout_root', lambda: str(plan_repo.root / 'gone'))


# --- the reset -------------------------------------------------------------


@pytest.mark.parametrize(
    ('commit', 'kept'), [('missing', 'start'), ('first', 'first')], ids=['pruned-replaced', 'existing-kept']
)
def test_a_reset_replaces_a_baseline_only_when_its_commit_is_gone(plan_repo, commit, kept):
    """The control differs in the one variable: the stored commit exists."""
    _opened_with(plan_repo, commit)

    result = _update(*_RESET)

    assert result['status'] == 'success'
    assert plan_repo.record()['task_start_sha'] == plan_repo.commits[kept]


def test_a_task_with_a_pruned_baseline_closes_as_done_after_a_reset_and_a_green_run(plan_repo):
    """The reset records the branch start, and the repeated last step closes against it."""
    _opened_with(plan_repo, 'missing')

    reset = _update(*_RESET)
    closed = cmd_finalize_step(_finalize_step_ns(plan_id=_PLAN, task=1, step=1, outcome='done'))

    assert reset['reopened_step']['number'] == 1
    assert (closed['status'], closed['task_status']) == ('success', 'done')


@pytest.mark.parametrize('commit', ['missing', 'first'], ids=['pruned', 'existing'])
def test_a_reset_in_a_checkout_git_cannot_read_is_refused(plan_repo, monkeypatch, commit):
    """An unreadable repository does not show that the commit is gone, so nothing is replaced."""
    _opened_with(plan_repo, commit)
    _lose_the_checkout(plan_repo, monkeypatch)
    before = plan_repo.task_file.read_bytes()

    result = _update(*_RESET)

    assert (result['status'], result['error']) == ('error', _UNREADABLE)
    assert plan_repo.task_file.read_bytes() == before


@pytest.mark.parametrize('counted', [True, False], ids=['counted', 'uncounted'])
def test_the_refused_reset_names_the_call_as_it_was_made(plan_repo, monkeypatch, counted):
    """The call to repeat counts the round exactly when the refused one did."""
    _opened_with(plan_repo, 'first')
    _lose_the_checkout(plan_repo, monkeypatch)
    # Patched in the namespace the reset itself runs in, whichever copy of the script that is.
    monkeypatch.setitem(
        cmd_update.__globals__, 'count_round', lambda _task: {'count': 1, 'limit': 5, 'limit_spent': False}
    )
    before = plan_repo.task_file.read_bytes()

    result = _update(*_RESET, *(['--count-verification-round'] if counted else []))

    assert result['error'] == _UNREADABLE
    assert ('--count-verification-round`' in result['message']) is counted
    assert plan_repo.task_file.read_bytes() == before


# --- update --task-start-sha -------------------------------------------------


def test_the_recovery_replaces_a_baseline_whose_commit_is_gone(plan_repo):
    """The control, an existing baseline that is never overwritten, differs in the stored commit alone."""
    plan_repo.store(task_start_sha=plan_repo.commits['missing'])
    replaced = _record_baseline(plan_repo.commits['start'])
    recorded = plan_repo.record()['task_start_sha']

    plan_repo.store(task_start_sha=plan_repo.commits['head'])
    before = plan_repo.task_file.read_bytes()
    kept = _record_baseline(plan_repo.commits['start'])

    assert (replaced['status'], recorded) == ('success', plan_repo.commits['start'])
    assert kept['status'] == 'error'
    assert plan_repo.task_file.read_bytes() == before


def test_the_recovery_in_a_checkout_git_cannot_read_is_refused(plan_repo, monkeypatch):
    """Whether the stored commit exists cannot be told, so it is neither kept as proven nor replaced."""
    plan_repo.store(task_start_sha=plan_repo.commits['missing'])
    _lose_the_checkout(plan_repo, monkeypatch)
    before = plan_repo.task_file.read_bytes()

    result = _record_baseline(plan_repo.commits['start'])

    assert (result['status'], result['error']) == ('error', _UNREADABLE)
    assert plan_repo.task_file.read_bytes() == before


@pytest.mark.parametrize('commit', ['missing', 'base_ahead', 'head'], ids=['not-found', 'not-ancestor', 'too-late'])
def test_a_refused_baseline_names_the_call_that_records_the_branch_start(plan_repo, commit):
    """Following the named call records the start of the plan's branch."""
    before = plan_repo.task_file.read_bytes()

    result = _record_baseline(plan_repo.commits[commit])
    unchanged = plan_repo.task_file.read_bytes()
    followed = _update(*_named_update(result['message']))

    assert unchanged == before
    assert followed['status'] == 'success'
    assert plan_repo.record()['task_start_sha'] == plan_repo.commits['start']


# --- the close --------------------------------------------------------------


def test_the_close_against_a_pruned_baseline_names_the_recovery(plan_repo):
    """Following the named call records the branch start; the refusal itself writes nothing."""
    _opened_with(plan_repo, 'missing')
    before = plan_repo.task_file.read_bytes()

    message = _close_refusal()
    unchanged = plan_repo.task_file.read_bytes()
    recovered = _update(*_named_update(message))

    assert unchanged == before
    assert plan_repo.commits['missing'] in message
    assert recovered['status'] == 'success'
    assert plan_repo.record()['task_start_sha'] == plan_repo.commits['start']


def test_the_close_against_a_baseline_that_cannot_be_read_names_the_call_that_helps(
    plan_repo,
    monkeypatch,
):
    """The named reset reports why the repository cannot be read; neither call writes."""
    _opened_with(plan_repo, 'first')
    _lose_the_checkout(plan_repo, monkeypatch)
    before = plan_repo.task_file.read_bytes()

    message = _close_refusal()
    unchanged = plan_repo.task_file.read_bytes()
    named = _update(*_named_update(message))

    assert unchanged == before
    assert named['error'] == _UNREADABLE
    assert plan_repo.task_file.read_bytes() == before


def test_a_refused_status_change_names_the_call_that_records_the_baseline(plan_repo):
    """With no readable base branch the refusal still names the recovery, the commit left to the reader."""
    plan_repo.finish_steps()
    plan_repo.references('{}')
    before = plan_repo.task_file.read_bytes()

    result = _update(*_RESET)

    assert result['error'] == _UNREADABLE
    assert _named_update(result['message'])[-2:] == ['--task-start-sha', '<start-commit-sha>']
    assert plan_repo.task_file.read_bytes() == before
