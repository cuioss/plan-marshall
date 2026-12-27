# SPDX-License-Identifier: FSL-1.1-ALv2
"""The merge gate merges only the commit its other checks looked at.

Every other check of ``pre_merge_gate merge`` reads the local head. The pull
request is what the provider merges, so the gate compares the head the provider
read returned with that local head and refuses, with a reason of its own, when
the two differ or when either cannot be read.
"""

from __future__ import annotations

import subprocess
from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from conftest import load_script_module

gate = load_script_module('plan-marshall', 'phase-6-finalize', 'pre_merge_gate.py', register=False)

_PLAN_ID = 'pr-head-plan'
_LOCAL_HEAD = 'a' * 40
_OTHER_HEAD = 'b' * 40

#: Both dispatch routes with the flags each one requires.
_ROUTES = [
    pytest.param({'route': 'safe-merge', 'strategy': 'squash'}, id='direct'),
    pytest.param({'route': 'merge-queue'}, id='merge-queue'),
]


@pytest.fixture(autouse=True)
def _merge_mutex_held(monkeypatch: pytest.MonkeyPatch) -> None:
    """Answer the merge-mutex proof "held by this plan"; it is another gate's subject."""
    monkeypatch.setattr(
        gate,
        '_merge_lock_holder_read',
        lambda: {'state': 'held', 'holder': _PLAN_ID, 'lock_path': '<test>'},
    )


def _participation(**overrides: Any) -> dict[str, Any]:
    """A complete participation verdict; ``overrides`` set or replace single fields."""
    verdict: dict[str, Any] = {
        'status': 'success',
        'participation_complete': True,
        'roster_read': True,
        'required_bots': ['coderabbit'],
        'unproven_bots': [],
        'bot_states': [{'bot_kind': 'coderabbit', 'state': 'participated'}],
    }
    verdict.update(overrides)
    return verdict


def _merge(route: dict[str, Any], verdict: dict[str, Any], **seams: Any) -> tuple[dict[str, Any], list[list[str]]]:
    """Run the gate with every other check admitting; return the result and the dispatches."""
    dispatched: list[list[str]] = []

    def _runner(ci_args: list[str]) -> dict[str, Any]:
        dispatched.append(list(ci_args))
        return {'status': 'success', 'merged': True}

    flags: dict[str, Any] = {
        'project_dir': '/tmp/does-not-matter',
        'head_reader': lambda _dir: _LOCAL_HEAD,
        'status_reader': lambda _pid: {'metadata': {'phase_steps': {'6-finalize': {}}}},
        'participation_check': lambda _pid, _pr, _project_dir: verdict,
        'step_sequence_check': lambda _pid: None,
    }
    flags.update(seams)
    result = gate.merge(
        _PLAN_ID,
        pr_number=7,
        findings_check=lambda _pid: {'status': 'success', 'blocking_count': 0},
        merge_runner=_runner,
        **route,
        **flags,
    )
    assert isinstance(result, dict)
    return result, dispatched


@pytest.mark.parametrize('route', _ROUTES)
def test_a_pull_request_head_equal_to_the_local_head_is_merged(route):
    """Matched control: the same call with the two heads equal is dispatched."""
    result, dispatched = _merge(route, _participation(merge_candidate_sha=_LOCAL_HEAD))

    assert result['dispatched'] is True, result
    assert len(dispatched) == 1


@pytest.mark.parametrize('route', _ROUTES)
def test_a_pull_request_head_that_differs_from_the_local_head_is_refused(route):
    """The refusal has its own code, names both commits and dispatches nothing."""
    result, dispatched = _merge(route, _participation(merge_candidate_sha=_OTHER_HEAD))

    assert result['status'] == 'error'
    assert result['error'] == gate.MERGE_PR_HEAD_MISMATCH
    assert result['dispatched'] is False
    assert result['local_head'] == _LOCAL_HEAD
    assert result['pr_head'] == _OTHER_HEAD
    assert _LOCAL_HEAD in result['message']
    assert _OTHER_HEAD in result['message']
    assert dispatched == []


@pytest.mark.parametrize('route', _ROUTES)
@pytest.mark.parametrize(
    'verdict',
    [_participation(), _participation(merge_candidate_sha=''), _participation(merge_candidate_sha=None)],
    ids=['field-absent', 'empty', 'none'],
)
def test_a_pull_request_head_that_cannot_be_read_is_refused(route, verdict):
    """A complete participation verdict without a readable head merges nothing."""
    result, dispatched = _merge(route, verdict)

    assert result['error'] == gate.MERGE_PR_HEAD_MISMATCH
    assert result['reason'] == 'pr_head_unreadable'
    assert result['dispatched'] is False
    assert _LOCAL_HEAD in result['message']
    assert dispatched == []


@pytest.mark.parametrize('route', _ROUTES)
def test_an_unreadable_local_head_is_refused_beside_a_readable_pull_request_head(route):
    """With no local head there is nothing the pull request head could be compared with."""
    result, dispatched = _merge(route, _participation(merge_candidate_sha=_OTHER_HEAD), head_reader=lambda _dir: None)

    assert result['error'] == gate.MERGE_PR_HEAD_MISMATCH
    assert result['reason'] == 'local_head_unreadable'
    assert _OTHER_HEAD in result['message']
    assert dispatched == []


def test_a_differing_head_is_named_before_a_participation_gap_and_asks_for_no_grant():
    """The head refusal wins over an open review gap, and no authorization is read for it."""
    grants: list[str] = []

    def _authorization(_pid: str, head: str, _ids: list[str]) -> dict[str, Any]:
        grants.append(head)
        return {'status': 'success', 'any_admissible': True, 'admissible_kinds': ['operator'], 'records': []}

    gap = _participation(participation_complete=False, unproven_bots=['coderabbit'], merge_candidate_sha=_OTHER_HEAD)
    result, dispatched = _merge({'route': 'merge-queue'}, gap, authorization_check=_authorization)

    assert result['error'] == gate.MERGE_PR_HEAD_MISMATCH
    assert grants == []
    assert dispatched == []


def test_a_participation_gap_at_the_checked_head_keeps_its_own_refusal():
    """Matched control: the same gap with equal heads is the participation refusal."""
    gap = _participation(participation_complete=False, unproven_bots=['coderabbit'], merge_candidate_sha=_LOCAL_HEAD)
    result, dispatched = _merge(
        {'route': 'merge-queue'},
        gap,
        authorization_check=lambda _pid, _head, _ids: {'status': 'success', 'any_admissible': False},
    )

    assert result['error'] == gate.MERGE_PARTICIPATION_UNPROVEN
    assert dispatched == []


# ---------------------------------------------------------------------------
# The two ways the heads come apart, on a real checkout
# ---------------------------------------------------------------------------


def _git(repo: Path, *argv: str) -> str:
    completed = subprocess.run(['git', *argv], cwd=repo, capture_output=True, text=True, timeout=30, check=True)
    return completed.stdout.strip()


def _commit(repo: Path, text: str) -> str:
    (repo / 'f.txt').write_text(text, encoding='utf-8')
    _git(repo, 'add', '.')
    _git(repo, 'commit', '-m', text)
    return _git(repo, 'rev-parse', 'HEAD')


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / 'candidate-repo'
    root.mkdir()
    _git(root, 'init', '-q', '-b', 'feature/x')
    _git(root, 'config', 'user.email', 'fixture@example.test')
    _git(root, 'config', 'user.name', 'fixture')
    _git(root, 'config', 'commit.gpgsign', 'false')
    return root


def _merge_in(repo: Path, pr_head: str) -> tuple[dict[str, Any], list[list[str]]]:
    return _merge(
        {'route': 'safe-merge', 'strategy': 'squash'},
        _participation(merge_candidate_sha=pr_head),
        project_dir=str(repo),
        head_reader=None,
    )


def test_a_local_commit_that_was_not_pushed_is_refused_with_the_push_as_the_way_on(repo):
    """The pull request head is an ancestor of the local head: the way on is the push."""
    pushed = _commit(repo, 'pushed')
    local = _commit(repo, 'local only')

    result, dispatched = _merge_in(repo, pushed)

    assert result['error'] == gate.MERGE_PR_HEAD_MISMATCH
    assert result['reason'] == 'local_commit_not_pushed'
    assert (result['local_head'], result['pr_head']) == (local, pushed)
    assert 'push' in result['message'].lower()
    assert dispatched == []
    assert _git(repo, 'rev-parse', 'HEAD') == local
    assert _git(repo, 'status', '--porcelain') == ''


def test_a_commit_someone_else_pushed_is_refused_with_the_update_as_the_way_on(repo):
    """The pull request head is not in the local history: the way on is to take it in."""
    local = _commit(repo, 'reviewed here')

    result, dispatched = _merge_in(repo, _OTHER_HEAD)

    assert result['error'] == gate.MERGE_PR_HEAD_MISMATCH
    assert result['reason'] == 'pr_head_not_local'
    assert (result['local_head'], result['pr_head']) == (local, _OTHER_HEAD)
    assert 'pull' in result['message'].lower()
    assert dispatched == []
    assert _git(repo, 'rev-parse', 'HEAD') == local


def test_the_real_checkout_at_the_pull_request_head_is_merged(repo):
    """Matched control: the same checkout with the pull request at its head is dispatched."""
    local = _commit(repo, 'reviewed here')

    result, dispatched = _merge_in(repo, local)

    assert result['dispatched'] is True, result
    assert len(dispatched) == 1


# ---------------------------------------------------------------------------
# The refusal writes nothing to the plan's own status
# ---------------------------------------------------------------------------

_lifecycle = load_script_module('plan-marshall', 'manage-status', '_cmd_lifecycle.py', '_pr_head_lifecycle')
_status_core = load_script_module('plan-marshall', 'manage-status', '_status_core.py', '_pr_head_status_core')


def _plan_files(head: str) -> dict[str, bytes]:
    """Create the plan with both review steps completed at ``head``; return its files' bytes."""
    _lifecycle.cmd_create(
        Namespace(
            plan_id=_PLAN_ID,
            title='Pull Request Head Test',
            phases='1-init,2-refine,3-outline,4-plan,5-execute,6-finalize',
            force=False,
        )
    )
    status = _status_core.read_status(_PLAN_ID)
    status.setdefault('metadata', {})['phase_steps'] = {
        '6-finalize': {
            step: {'outcome': 'done', 'display_detail': 'recorded', 'head_at_completion': head}
            for step in ('code-review', 'functional-review')
        }
    }
    _status_core.write_status(_PLAN_ID, status)
    return _read_plan_files()


def _read_plan_files() -> dict[str, bytes]:
    plan_dir = _status_core.get_status_path(_PLAN_ID).parent
    return {path.name: path.read_bytes() for path in sorted(plan_dir.iterdir()) if path.is_file()}


@pytest.mark.parametrize('route', _ROUTES)
def test_the_refusal_leaves_every_file_of_the_plan_as_it_was(plan_context, repo, route):
    """Read through the real status store: the plan's files hold the same bytes afterwards."""
    local = _commit(repo, 'reviewed here')
    before = _plan_files(local)
    assert _status_core.get_status_path(_PLAN_ID).name in before

    result, dispatched = _merge(
        route,
        _participation(merge_candidate_sha=_OTHER_HEAD),
        project_dir=str(repo),
        head_reader=None,
        status_reader=None,
    )

    assert result['error'] == gate.MERGE_PR_HEAD_MISMATCH
    assert dispatched == []
    assert _read_plan_files() == before
    assert _git(repo, 'rev-parse', 'HEAD') == local
    assert _git(repo, 'status', '--porcelain') == ''


@pytest.mark.parametrize('route', _ROUTES)
def test_the_same_plan_at_the_pull_request_head_is_merged(plan_context, repo, route):
    """Matched control: the same stored plan with the pull request at the local head is dispatched."""
    local = _commit(repo, 'reviewed here')
    _plan_files(local)

    result, dispatched = _merge(
        route,
        _participation(merge_candidate_sha=local),
        project_dir=str(repo),
        head_reader=None,
        status_reader=None,
    )

    assert result['dispatched'] is True, result
    assert len(dispatched) == 1


# ---------------------------------------------------------------------------
# The production participation read carries the head it was handed
# ---------------------------------------------------------------------------


def _production_chain(monkeypatch: pytest.MonkeyPatch, fetched_head: str) -> None:
    """Stub the roster, the provider and both verbs; the producer reports ``fetched_head``."""
    monkeypatch.setattr(
        gate,
        '_read_roster',
        lambda _pid: {'read': True, 'required_bots': ['coderabbit'], 'optional_bots': [], 'reason': None},
    )
    monkeypatch.setattr(
        gate, '_provider_pr_notation', lambda _dir: 'plan-marshall:workflow-integration-github:github_pr'
    )

    def _run_verb(_notation: str, argv: list[str], **_kwargs: Any) -> dict[str, Any]:
        if 'fetch_findings' in argv:
            return {
                'status': 'success',
                'fetch_complete': True,
                'participated_bots': [{'bot_kind': 'coderabbit', 'evidence_kind': 'review_body'}],
                'merge_candidate_sha_resolved': True,
                'merge_candidate_sha': fetched_head,
            }
        return {'status': 'success', 'participation_complete': True, 'unproven_bots': [], 'bot_states': []}

    monkeypatch.setattr(gate, '_run_verb', _run_verb)


@pytest.mark.parametrize('route', _ROUTES)
def test_the_production_read_refuses_the_head_the_provider_reported(route, monkeypatch):
    """Through the real participation chain, a provider head other than the local one is refused."""
    _production_chain(monkeypatch, _OTHER_HEAD)

    result, dispatched = _merge(route, {}, participation_check=None)

    assert result['error'] == gate.MERGE_PR_HEAD_MISMATCH
    assert result['pr_head'] == _OTHER_HEAD
    assert dispatched == []


@pytest.mark.parametrize('route', _ROUTES)
def test_the_production_read_merges_the_head_the_provider_reported(route, monkeypatch):
    """Matched control: the same chain with the provider at the local head is dispatched."""
    _production_chain(monkeypatch, _LOCAL_HEAD)

    result, dispatched = _merge(route, {}, participation_check=None)

    assert result['dispatched'] is True, result
    assert len(dispatched) == 1
