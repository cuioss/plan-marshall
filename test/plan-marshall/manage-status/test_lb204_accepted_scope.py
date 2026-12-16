#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""PLAN-LB-204 D1 — an operator acceptance of an ``unrequested_change`` finding records scope.

The operator close is the owning writer of the accepted-scope set: accepting an
``unrequested_change`` finding records the file's path plus a content hash of the
file at acceptance, so the same unchanged file is not raised as blocking again at
a later head.
"""

from __future__ import annotations

import json
import os
import subprocess
from argparse import Namespace
from pathlib import Path
from typing import Any

import _cmd_loop_back as _loop_back
import _criteria_snapshot as _snap
import _findings_core
import _review_support_attribution as _attr
import _review_support_integrity as _integrity
import review_support

from conftest import load_script_module

PLAN_ID = 'lb204-accepted-scope-d1'

_lifecycle = load_script_module('plan-marshall', 'manage-status', '_cmd_lifecycle.py', '_lb204_lifecycle')

CRITERIA = ['parser accepts input']


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / 'repo'
    repo.mkdir()
    for args in (('init', '--quiet'), ('symbolic-ref', 'HEAD', 'refs/heads/main')):
        _git(repo, *args)
    for key, value in (('user.email', 't@example.invalid'), ('user.name', 'T'), ('commit.gpgsign', 'false')):
        _git(repo, 'config', key, value)
    return repo


def _commit(repo: Path, files: dict[str, str], message: str = 'commit') -> str:
    for relative, body in files.items():
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding='utf-8')
        _git(repo, 'add', relative)
    subprocess.run(
        ['git', '-C', str(repo), 'commit', '--quiet', '--message', message],
        capture_output=True,
        text=True,
        check=True,
        env={
            **os.environ,
            'GIT_COMMITTER_DATE': '2020-01-01T00:00:00+00:00',
            'GIT_AUTHOR_DATE': '2020-01-01T00:00:00+00:00',
        },
    )
    return _git(repo, 'rev-parse', 'HEAD')


def _plan(plan_context: Any) -> Path:
    plan_dir = Path(plan_context.plan_dir_for(PLAN_ID))
    (plan_dir / 'references.json').write_text(json.dumps({'base_branch': 'main'}), encoding='utf-8')
    (plan_dir / 'solution_outline.md').write_text(
        '# Solution: accepted scope\n\n## Deliverables\n\n### 1. Deliver the change\n\n'
        '**Affected files:**\n- `src/parser.py` (write-new)\n\n'
        '**Success Criteria:**\n- parser accepts input\n',
        encoding='utf-8',
    )
    return plan_dir


def _create_plan(plan_context: Any) -> Path:
    """Create the plan and return its directory, leaving the review unmarked."""
    _lifecycle.cmd_create(
        Namespace(
            plan_id=PLAN_ID,
            title='Accepted scope',
            phases='1-init,2-refine,3-outline,4-plan,5-execute,6-finalize',
            force=False,
        )
    )
    plan_dir = _plan(plan_context)
    status = json.loads((plan_dir / 'status.json').read_text(encoding='utf-8'))
    status.setdefault('metadata', {})['use_worktree'] = False
    (plan_dir / 'status.json').write_text(json.dumps(status), encoding='utf-8')
    return plan_dir


def _file_finding(path: str) -> str:
    filed = _findings_core.add_qgate_finding(
        PLAN_ID,
        '6-finalize',
        'qgate',
        'bug',
        f'unrequested_change at {path}',
        'nobody asked for this file [fix_kind implementation]',
        rule='functional-review',
    )
    assert filed['status'] == 'success', filed
    return str(filed['hash_id'])


def _prepare(plan_context: Any, repo: Path, path: str) -> tuple[str, str]:
    """Create the plan, mark the review looped back at head A, and file the finding."""
    _create_plan(plan_context)
    head = _git(repo, 'rev-parse', 'HEAD')
    marked = _loop_back.cmd_mark_step_done(
        Namespace(
            plan_id=PLAN_ID,
            phase='6-finalize',
            step=_loop_back.FUNCTIONAL_REVIEW_STEP,
            outcome='loop_back',
            display_detail='functional review found 1 blocking, 0 advisory',
            head_at_completion=head,
            loop_back_target='6-finalize',
            fact=None,
            force=False,
            no_completion_log=False,
        )
    )
    assert marked is not None and marked['status'] == 'success', marked
    return head, _file_finding(path)


def _close(head: str, *hash_ids: str) -> dict[str, Any]:
    closed = _loop_back.cmd_loop_back_close(
        Namespace(
            plan_id=PLAN_ID,
            step=_loop_back.FUNCTIONAL_REVIEW_STEP,
            head=head,
            accept=list(hash_ids),
            rationale='the operator asked for this file',
            waive_refire=[],
        )
    )
    assert closed is not None and closed['status'] == 'success', closed
    return closed


def test_an_accepted_unrequested_change_records_its_path_and_content_hash(plan_context, tmp_path, monkeypatch) -> None:
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')

    closed = _close(head, hash_id)

    digest = _snap.file_content_hash(repo, 'scripts/extra.sh')
    assert closed['accepted_scope'] == [{'path': 'scripts/extra.sh', 'content_hash': digest}]
    assert closed['accepted_scope_recorded'] is True
    assert _snap.accepted_unrequested_changes(PLAN_ID) == [{'path': 'scripts/extra.sh', 'content_hash': digest}]


def test_the_accepted_scope_makes_the_later_round_raise_no_blocking_finding(
    plan_context, tmp_path, monkeypatch
) -> None:
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')
    _close(head, hash_id)
    verdict = {
        'deliverables': [
            {
                'number': 1,
                'verdict': 'met',
                'criteria': [{'criterion': CRITERIA[0], 'status': 'met', 'evidence': ['pyproject.toml:1']}],
            }
        ],
        'unrequested_changes': [
            {'path': 'scripts/extra.sh', 'consequential': True, 'reason': 'accepted earlier', 'fix_kind': 'correction'}
        ],
        'self_reports': [],
        'files_read': ['pyproject.toml'],
    }
    verdict_file = tmp_path / 'verdict.json'
    verdict_file.write_text(json.dumps(verdict), encoding='utf-8')

    payload = review_support.run_validate(PLAN_ID, 'functional', str(verdict_file), None)

    assert payload['status'] == 'success', payload
    assert [f for f in payload['findings'] if f['kind'] == 'unrequested_change'] == []
    assert payload['accepted_unrequested_changes'] == [
        {'path': 'scripts/extra.sh', 'content_hash': _snap.file_content_hash(repo, 'scripts/extra.sh')}
    ]


def test_an_acceptance_with_no_review_validated_head_is_refused(plan_context, tmp_path, monkeypatch) -> None:
    """The acceptance is bound to content the REVIEW graded; without a reviewed head it is refused."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    _create_plan(plan_context)
    hash_id = _file_finding('scripts/extra.sh')
    head = _git(repo, 'rev-parse', 'HEAD')

    closed = _loop_back.cmd_loop_back_close(
        Namespace(
            plan_id=PLAN_ID,
            step=_loop_back.FUNCTIONAL_REVIEW_STEP,
            head=head,
            accept=[hash_id],
            rationale='the operator asked for this file',
            waive_refire=[],
        )
    )

    assert closed is not None
    assert (closed['status'], closed['error']) == ('error', 'accepted_scope_head_unvalidated')
    assert _snap.accepted_unrequested_changes(PLAN_ID) == []


def test_an_acceptance_whose_file_cannot_be_hashed_reports_scope_not_recorded(
    plan_context, tmp_path, monkeypatch
) -> None:
    """A named file the tree does not carry is reported, never read as a recorded set."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head, hash_id = _prepare(plan_context, repo, 'scripts/absent.sh')

    closed = _close(head, hash_id)

    assert closed['accepted_scope'] == []
    assert closed['accepted_scope_recorded'] is False
    assert 'accepted_scope_warning' in closed
    assert _snap.accepted_unrequested_changes(PLAN_ID) == []


def test_an_acceptance_closed_at_a_head_the_review_never_graded_is_refused(plan_context, tmp_path, monkeypatch) -> None:
    """Closing another step at a later head must not bind the acceptance to unreviewed content."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head_a, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')
    head_b = _commit(repo, {'doc/seen.md': 'later\n'})
    marked = _loop_back.cmd_mark_step_done(
        Namespace(
            plan_id=PLAN_ID,
            phase='6-finalize',
            step='default:code-review',
            outcome='loop_back',
            display_detail='code review found 1 blocking',
            head_at_completion=head_b,
            loop_back_target='6-finalize',
            fact=None,
            force=False,
            no_completion_log=False,
        )
    )
    assert marked is not None and marked['status'] == 'success', marked

    closed = _loop_back.cmd_loop_back_close(
        Namespace(
            plan_id=PLAN_ID,
            step='default:code-review',
            head=head_b,
            accept=[hash_id],
            rationale='the operator asked for this file',
            waive_refire=[],
        )
    )

    assert closed is not None
    assert (closed['status'], closed['error']) == ('error', 'accepted_scope_head_not_reviewed')
    assert closed['review_validated_head'] == head_a
    assert _snap.accepted_unrequested_changes(PLAN_ID) == []


def test_an_acceptance_on_a_file_with_uncommitted_changes_is_refused(plan_context, tmp_path, monkeypatch) -> None:
    """The acceptance is bound to the reviewed bytes; a dirty file is not those bytes."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')
    (repo / 'scripts/extra.sh').write_text('echo edited after the review\n', encoding='utf-8')

    closed = _loop_back.cmd_loop_back_close(
        Namespace(
            plan_id=PLAN_ID,
            step=_loop_back.FUNCTIONAL_REVIEW_STEP,
            head=head,
            accept=[hash_id],
            rationale='the operator asked for this file',
            waive_refire=[],
        )
    )

    assert closed is not None
    assert (closed['status'], closed['error']) == ('error', 'accepted_scope_worktree_dirty')
    assert closed['dirty_paths'] == ['scripts/extra.sh']
    assert _snap.accepted_unrequested_changes(PLAN_ID) == []


def test_a_partial_scope_record_is_reported_as_not_recorded(plan_context, tmp_path, monkeypatch) -> None:
    """The entries that landed are kept, and the field does not claim the whole set did."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head, recorded = _prepare(plan_context, repo, 'scripts/extra.sh')
    missing = _file_finding('scripts/absent.sh')

    closed = _close(head, recorded, missing)

    assert [entry['path'] for entry in closed['accepted_scope']] == ['scripts/extra.sh']
    assert closed['accepted_scope_recorded'] is False
    assert 'accepted_scope_warning' in closed
    assert [entry['path'] for entry in _snap.accepted_unrequested_changes(PLAN_ID)] == ['scripts/extra.sh']


def _attempt_close(head: str, *hash_ids: str) -> dict[str, Any]:
    closed = _loop_back.cmd_loop_back_close(
        Namespace(
            plan_id=PLAN_ID,
            step=_loop_back.FUNCTIONAL_REVIEW_STEP,
            head=head,
            accept=list(hash_ids),
            rationale='the operator asked for this file',
            waive_refire=[],
        )
    )
    assert closed is not None
    return closed


def test_an_acceptance_with_the_checkout_at_a_later_commit_is_refused(plan_context, tmp_path, monkeypatch) -> None:
    """A commit after the review is content the review never graded: refuse the close."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head_a, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')
    head_b = _commit(repo, {'doc/after-review.md': 'committed after the review\n'})

    closed = _attempt_close(head_a, hash_id)

    assert (closed['status'], closed['error']) == ('error', 'accepted_scope_head_mismatch')
    assert closed['checkout_head'] == head_b
    assert closed['closing_head'] == head_a
    assert _snap.accepted_unrequested_changes(PLAN_ID) == []


def test_an_acceptance_with_the_checkout_detached_at_the_reviewed_head_is_allowed(
    plan_context, tmp_path, monkeypatch
) -> None:
    """A detached checkout AT the reviewed head still carries the reviewed content."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head_a, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')
    _git(repo, 'checkout', '--quiet', '--detach', head_a)

    closed = _attempt_close(head_a, hash_id)

    assert closed['status'] == 'success', closed
    assert closed['head'] == head_a
    digest = _snap.file_content_hash(repo, 'scripts/extra.sh')
    assert closed['accepted_scope'] == [{'path': 'scripts/extra.sh', 'content_hash': digest}]


def test_an_acceptance_with_the_checkout_detached_at_another_commit_is_refused(
    plan_context, tmp_path, monkeypatch
) -> None:
    """A detached checkout elsewhere is not the reviewed head either."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head_a, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')
    head_b = _commit(repo, {'doc/after-review.md': 'committed after the review\n'})
    _git(repo, 'checkout', '--quiet', '--detach', head_b)

    closed = _attempt_close(head_a, hash_id)

    assert (closed['status'], closed['error']) == ('error', 'accepted_scope_head_mismatch')
    assert closed['checkout_head'] == head_b
    assert closed['closing_head'] == head_a
    assert _snap.accepted_unrequested_changes(PLAN_ID) == []


def test_an_acceptance_with_an_unreadable_checkout_head_is_refused(plan_context, tmp_path, monkeypatch) -> None:
    """An unreadable checkout HEAD fails closed: the acceptance is not recorded."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head_a, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')
    monkeypatch.setattr(_integrity, '_rev_parse', lambda root, ref: None)

    closed = _attempt_close(head_a, hash_id)

    assert (closed['status'], closed['error']) == ('error', 'accepted_scope_head_unreadable')
    assert _snap.accepted_unrequested_changes(PLAN_ID) == []


def test_an_acceptance_with_a_raising_checkout_head_read_is_refused(plan_context, tmp_path, monkeypatch) -> None:
    """A checkout HEAD read that raises fails closed through the same refusal."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head_a, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')

    def _raising_rev_parse(root, ref):
        raise RuntimeError('git rev-parse failed')

    monkeypatch.setattr(_integrity, '_rev_parse', _raising_rev_parse)

    closed = _attempt_close(head_a, hash_id)

    assert (closed['status'], closed['error']) == ('error', 'accepted_scope_head_unreadable')
    assert _snap.accepted_unrequested_changes(PLAN_ID) == []


def test_an_acceptance_with_a_raising_evidence_root_resolution_is_refused(plan_context, tmp_path, monkeypatch) -> None:
    """An evidence-root lookup that raises fails closed before any HEAD read."""
    repo = _repo(tmp_path)
    _commit(repo, {'README.md': 'readme\n'})
    _commit(repo, {'scripts/extra.sh': 'echo hi\n'})
    _git(repo, 'checkout', '--quiet', '-b', 'feature')
    monkeypatch.setattr(_integrity, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.setattr(_attr, 'resolve_live_worktree', lambda _plan_id: repo)
    monkeypatch.chdir(repo)
    head_a, hash_id = _prepare(plan_context, repo, 'scripts/extra.sh')

    def _raising_evidence_root(_plan_id):
        raise RuntimeError('git evidence root failed')

    monkeypatch.setattr(_integrity, '_evidence_root', _raising_evidence_root)

    closed = _attempt_close(head_a, hash_id)

    assert (closed['status'], closed['error']) == ('error', 'accepted_scope_tree_unreadable')
    assert _snap.accepted_unrequested_changes(PLAN_ID) == []
