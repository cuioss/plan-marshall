#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""An already-opened task without a baseline is recovered at the start of the plan's branch.

``update --task-start-sha`` accepts a commit the plan's branch started from, or
an earlier one, and refuses every commit that would hide a change the task has
committed. A state it cannot read is refused as such, never guessed.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

import _task_artifacts as _artifacts
import pytest
from _manage_tasks_fixtures import _finalize_step_ns, add_basic_task, cmd_finalize_step, cmd_update, step_module
from toon_parser import parse_toon

from conftest import get_skill_dir, load_script_module, parse_ns

_PLAN = 'baseline-recovery'
_MANAGE_TASKS = 'python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks '
_KEPT_LINE = {'kind': 'line_preserved', 'path': 'src/a.py', 'value': 'keep'}
_MALFORMED = {'task_start_sha': '--output=/tmp/diff'}

_reversal_check = load_script_module(
    'plan-marshall', 'phase-5-execute', 'reversal_check.py', module_name='_baseline_recovery_reversal_check'
)


def _git(root: Path, *argv: str) -> str:
    env = {**os.environ, 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1'}
    identity = ('-c', 'user.name=Test', '-c', 'user.email=test@example.com')
    completed = subprocess.run(
        ['git', '-C', str(root), *identity, *argv], check=True, capture_output=True, text=True, env=env
    )
    return completed.stdout.strip()


def _commit(root: Path, name: str, content: str) -> str:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    _git(root, 'add', '--', name)
    _git(root, 'commit', '-q', '-m', f'write {name}')
    return _git(root, 'rev-parse', 'HEAD')


@dataclass
class _PlanRepo:
    """A plan branch that has committed a reversal while its base branch moved on."""

    root: Path
    plan_dir: Path
    commits: dict[str, str]

    @property
    def task_file(self) -> Path:
        return self.plan_dir / 'tasks' / 'TASK-001.json'

    def record(self) -> dict:
        record: dict = json.loads(self.task_file.read_text(encoding='utf-8'))
        return record

    def store(self, **fields: object) -> None:
        self.task_file.write_text(json.dumps({**self.record(), **fields}, indent=2), encoding='utf-8')

    def finish_steps(self) -> None:
        self.store(steps=[{**step, 'status': 'done'} for step in self.record()['steps']])

    def references(self, text: str) -> None:
        (self.plan_dir / 'references.json').write_text(text, encoding='utf-8')


@pytest.fixture
def plan_repo(plan_context, tmp_path, monkeypatch) -> _PlanRepo:
    """An opened task that carries no baseline, on a branch that already committed its change."""
    root = tmp_path / 'plan-repo'
    root.mkdir()
    _git(root, 'init', '-q', '-b', 'main')
    commits = {'first': _commit(root, 'src/a.py', 'keep\nx\n'), 'start': _commit(root, 'notes.txt', 'base\n')}
    _git(root, 'switch', '-q', '-c', 'fix/plan')
    commits['reversal'] = _commit(root, 'src/a.py', 'x\n')
    _git(root, 'switch', '-q', 'main')
    commits['base_ahead'] = _commit(root, 'notes.txt', 'base moved on\n')
    _git(root, 'switch', '-q', 'fix/plan')
    commits['head'] = _commit(root, 'src/b.py', 'b\n')
    commits['missing'] = 'a' * 40
    monkeypatch.setattr(_artifacts, 'cwd_checkout_root', lambda: str(root))
    monkeypatch.setattr(step_module, 'cwd_checkout_root', lambda: str(root))

    add_basic_task(plan_id=_PLAN, title='No Baseline', deliverable=1, steps=['src/a.py'])
    repo = _PlanRepo(root=root, plan_dir=plan_context.plan_dir_for(_PLAN), commits=commits)
    repo.references(json.dumps({'base_branch': 'main'}))
    repo.store(status='in_progress')
    assert 'task_start_sha' not in repo.record()
    return repo


def _update(*argv: str) -> dict:
    """Run ``update`` with arguments built by the real parser."""
    result: dict = cmd_update(
        parse_ns('plan-marshall', 'manage-tasks', 'manage-tasks.py', 'update', *argv, register=False)
    )
    return result


def _record_baseline(sha: str, *extra: str) -> dict:
    return _update('--plan-id', _PLAN, '--task-number', '1', '--task-start-sha', sha, *extra)


def _close_refusal() -> str:
    """The message the close of the baseline-less task answers with."""
    refused = cmd_finalize_step(
        _finalize_step_ns(plan_id=_PLAN, task=1, step=1, outcome='done', reversal_worktree_digest='digest')
    )
    assert refused['error'] == 'reversal_verdict_unobserved'
    message: str = refused['message']
    return message


def _named_update(message: str) -> list[str]:
    """The arguments of the ``update`` command a message names."""
    match = re.search(re.escape(_MANAGE_TASKS) + r'update ([^`]+)', message)
    assert match is not None, message
    return shlex.split(match.group(1))


def _check_verdict(repo: _PlanRepo, base: str, tmp_path: Path, capsys) -> str:
    """Run the check the documented way: produce the diff against ``base``, then compare."""
    decisions, diff = tmp_path / 'decisions.json', tmp_path / 'task.diff'
    decisions.write_text(
        json.dumps({'decisions': [{'id': 'd1', 'statement': 'keep the line', 'check': _KEPT_LINE}]}), encoding='utf-8'
    )
    tree = ['--base-ref', base, '--repo-root', str(repo.root)]
    assert _reversal_check.main(['diff', *tree, '--output', str(diff)]) == 0
    capsys.readouterr()
    assert _reversal_check.main(['check', '--decisions', str(decisions), '--diff', str(diff), *tree]) == 0
    verdict: str = parse_toon(capsys.readouterr().out)['verdict']
    return verdict


# --- the recovery ----------------------------------------------------------


@pytest.mark.parametrize('stored', [{}, _MALFORMED], ids=['absent', 'malformed'])
def test_the_named_recovery_makes_the_check_report_a_committed_reversal(plan_repo, tmp_path, capsys, stored):
    """Following the refusal's command records the branch start, and the check sees the reversal.

    The control differs in the base alone: against HEAD the same tree reads clean.
    """
    plan_repo.store(**stored)
    recovered = _update(*_named_update(_close_refusal()))

    baseline = plan_repo.record()['task_start_sha']
    assert recovered['status'] == 'success'
    assert baseline == plan_repo.commits['start']
    assert _check_verdict(plan_repo, baseline, tmp_path, capsys) == 'reversal'
    assert _check_verdict(plan_repo, plan_repo.commits['head'], tmp_path, capsys) == 'clean'


def test_an_unreadable_branch_start_leaves_the_commit_to_the_reader(plan_repo):
    """Without a readable base branch the message names the merge base instead of inventing a commit."""
    plan_repo.references('{}')

    message = _close_refusal()

    assert _named_update(message)[-2:] == ['--task-start-sha', '<start-commit-sha>']
    assert 'git merge-base HEAD' in message


@pytest.mark.parametrize('commit', ['start', 'first'])
def test_the_branch_start_or_an_earlier_commit_is_recorded(plan_repo, commit):
    """An earlier commit widens the diff to the task's changes, it never narrows it."""
    result = _record_baseline(plan_repo.commits[commit])

    assert result['status'] == 'success'
    assert plan_repo.record()['task_start_sha'] == plan_repo.commits[commit]


def test_an_abbreviated_commit_is_recorded_in_full(plan_repo):
    """The stored baseline stays unambiguous when the repository grows."""
    result = _record_baseline(plan_repo.commits['start'][:10])

    assert result['status'] == 'success'
    assert plan_repo.record()['task_start_sha'] == plan_repo.commits['start']


def test_opening_a_task_captures_head_unless_the_call_names_a_baseline(plan_repo):
    """An explicit baseline in the opening call is applied; without one the capture stays HEAD."""
    plan_repo.store(status='pending')
    opened = _record_baseline(plan_repo.commits['start'], '--status', 'in_progress')
    named = plan_repo.record()

    fresh = plan_repo.record()
    del fresh['task_start_sha']
    plan_repo.task_file.write_text(json.dumps({**fresh, 'status': 'pending'}, indent=2), encoding='utf-8')
    _update('--plan-id', _PLAN, '--task-number', '1', '--status', 'in_progress')

    assert opened['status'] == 'success', opened
    assert (named['status'], named['task_start_sha']) == ('in_progress', plan_repo.commits['start'])
    assert plan_repo.record()['task_start_sha'] == plan_repo.commits['head']


# --- running an opened task again -------------------------------------------


@pytest.mark.parametrize(
    ('status', 'finished', 'target'),
    [
        ('in_progress', True, 'pending'),
        ('pending', True, 'pending'),
        ('in_progress', False, 'pending'),
        ('done', True, 'in_progress'),
        ('in_progress', False, 'blocked'),
    ],
    ids=['owed', 'stuck', 'open-step', 'reopened', 'blocked-midway'],
)
def test_running_an_opened_task_again_records_the_branch_start(plan_repo, tmp_path, capsys, status, finished, target):
    """The repeated run opens the task again; without the record it would take HEAD and read clean."""
    plan_repo.store(status=status)
    if finished:
        plan_repo.finish_steps()

    reset = _update('--plan-id', _PLAN, '--task-number', '1', '--status', target)
    _update('--plan-id', _PLAN, '--task-number', '1', '--status', 'in_progress')

    baseline = plan_repo.record()['task_start_sha']
    assert reset['task']['task_start_sha'] == baseline == plan_repo.commits['start']
    assert _check_verdict(plan_repo, baseline, tmp_path, capsys) == 'reversal'


@pytest.mark.parametrize('commit', [None, 'first'], ids=['malformed', 'well-formed'])
@pytest.mark.parametrize(
    ('status', 'target'), [('in_progress', 'pending'), ('blocked', 'pending'), ('blocked', 'in_progress')]
)
def test_a_status_change_replaces_a_baseline_only_when_it_is_malformed(plan_repo, status, target, commit):
    """No diff can be read against a malformed value; a well-formed one is kept."""
    baseline = _MALFORMED if commit is None else {'task_start_sha': plan_repo.commits[commit]}
    plan_repo.store(status=status, **baseline)

    _update('--plan-id', _PLAN, '--task-number', '1', '--status', target)

    assert plan_repo.record()['task_start_sha'] == plan_repo.commits[commit or 'start']


def test_a_task_that_never_ran_still_opens_at_head(plan_repo):
    """Control: the same reset of a task blocked before its first step records nothing."""
    plan_repo.store(status='blocked')

    _update('--plan-id', _PLAN, '--task-number', '1', '--status', 'pending')
    waiting = plan_repo.record()
    _update('--plan-id', _PLAN, '--task-number', '1', '--status', 'in_progress')

    assert 'task_start_sha' not in waiting
    assert plan_repo.record()['task_start_sha'] == plan_repo.commits['head']


@pytest.mark.parametrize('target', ['pending', 'blocked'])
def test_a_status_change_that_cannot_read_the_branch_start_is_refused(plan_repo, target):
    """Going on without a baseline would let the next opening take HEAD, so nothing is written."""
    plan_repo.finish_steps()
    plan_repo.references('{}')
    before = plan_repo.task_file.read_bytes()

    result = _update('--plan-id', _PLAN, '--task-number', '1', '--status', target)

    assert (result['status'], result['error']) == ('error', 'task_start_state_unreadable')
    assert plan_repo.task_file.read_bytes() == before


def test_a_finished_step_shows_that_a_pending_task_has_run(plan_repo):
    """Closing such a task takes no baseline at HEAD: the close is refused with the recovery."""
    plan_repo.store(status='pending')
    plan_repo.finish_steps()

    assert _named_update(_close_refusal())[-1] == plan_repo.commits['start']
    assert 'task_start_sha' not in plan_repo.record()


# --- the refusals ----------------------------------------------------------


@pytest.mark.parametrize(
    ('commit', 'code'),
    [
        ('missing', 'task_start_sha_not_found'),
        ('base_ahead', 'task_start_sha_not_ancestor'),
        ('reversal', 'task_start_sha_after_branch_start'),
        ('head', 'task_start_sha_after_branch_start'),
    ],
)
def test_a_commit_that_cannot_be_the_baseline_is_refused_as_a_whole(plan_repo, commit, code):
    """Each refusal carries its own code and drops the other fields of the call too."""
    before = plan_repo.task_file.read_bytes()

    result = _record_baseline(plan_repo.commits[commit], '--title', 'Renamed')

    assert (result['status'], result['error']) == ('error', code)
    assert plan_repo.commits[commit] in result['message']
    assert plan_repo.task_file.read_bytes() == before


@pytest.mark.parametrize(
    'references',
    ['{not json', '[]', '{}', '{"base_branch": "  "}', '{"base_branch": 7}', '{"base_branch": "no-such-branch"}'],
)
def test_an_unreadable_base_branch_is_refused_not_guessed(plan_repo, references):
    """The commit itself is valid; only the base branch it is measured against cannot be read."""
    plan_repo.references(references)
    before = plan_repo.task_file.read_bytes()

    result = _record_baseline(plan_repo.commits['start'])

    assert (result['status'], result['error']) == ('error', 'task_start_state_unreadable')
    assert plan_repo.task_file.read_bytes() == before


def test_missing_references_are_refused(plan_repo):
    """A plan without a references file names no base branch."""
    (plan_repo.plan_dir / 'references.json').unlink()
    before = plan_repo.task_file.read_bytes()

    result = _record_baseline(plan_repo.commits['start'])

    assert (result['status'], result['error']) == ('error', 'task_start_state_unreadable')
    assert plan_repo.task_file.read_bytes() == before


def test_a_checkout_git_cannot_read_is_refused(plan_repo, monkeypatch):
    """An unreadable checkout is not reported as a commit that does not exist."""
    monkeypatch.setattr(_artifacts, 'cwd_checkout_root', lambda: str(plan_repo.root / 'gone'))
    before = plan_repo.task_file.read_bytes()

    result = _record_baseline(plan_repo.commits['start'])

    assert (result['status'], result['error']) == ('error', 'task_start_state_unreadable')
    assert plan_repo.task_file.read_bytes() == before


def test_a_base_branch_with_unrelated_history_is_refused(plan_repo):
    """Without a common commit the branch has no start to measure against."""
    _git(plan_repo.root, 'switch', '-q', '--orphan', 'unrelated')
    _commit(plan_repo.root, 'other.txt', 'other\n')
    _git(plan_repo.root, 'switch', '-q', 'fix/plan')
    plan_repo.references('{"base_branch": "unrelated"}')
    before = plan_repo.task_file.read_bytes()

    result = _record_baseline(plan_repo.commits['start'])

    assert (result['status'], result['error']) == ('error', 'task_start_state_unreadable')
    assert plan_repo.task_file.read_bytes() == before


def test_the_upstream_base_branch_decides_over_a_moved_local_one(plan_repo):
    """A local base branch that was moved onto the plan's work does not move the branch start.

    The control is the same local branch without an upstream one.
    """
    head = plan_repo.commits['head']
    _git(plan_repo.root, 'branch', '-f', 'main', head)
    _git(plan_repo.root, 'update-ref', 'refs/remotes/origin/main', plan_repo.commits['base_ahead'])

    with_upstream = _record_baseline(head)
    _git(plan_repo.root, 'update-ref', '-d', 'refs/remotes/origin/main')
    local_only = _record_baseline(head)

    assert with_upstream['error'] == 'task_start_sha_after_branch_start'
    assert local_only['status'] == 'success'


def test_an_existing_baseline_is_never_overwritten(plan_repo):
    """Even the branch start does not replace a baseline the task already records."""
    plan_repo.store(task_start_sha=plan_repo.commits['head'])
    before = plan_repo.task_file.read_bytes()

    result = _record_baseline(plan_repo.commits['start'])

    assert result['status'] == 'error'
    assert plan_repo.task_file.read_bytes() == before


# --- the documents ---------------------------------------------------------


@pytest.mark.parametrize(
    ('skill', 'document'), [('phase-5-execute', 'standards/workflow.md'), ('manage-tasks', 'SKILL.md')]
)
def test_the_documents_name_the_same_recovery(skill, document):
    """Both name the merge base as the baseline to record, and neither lets HEAD stand in."""
    text = (get_skill_dir('plan-marshall', skill) / document).read_text(encoding='utf-8')

    assert '--task-start-sha <start-commit-sha>' in text
    assert 'merge-base HEAD origin/{base_branch}' in text
    assert 'git rev-parse HEAD' not in text
