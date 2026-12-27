# SPDX-License-Identifier: FSL-1.1-ALv2
"""``github_pr.cmd_fetch_findings`` reports the head commit of the pull request.

The merge gate compares that commit with the local head its other checks use, so
the read must hand back the commit itself and not only whether it could be read.
"""

from __future__ import annotations

import argparse

import pytest

from conftest import load_script_module

github_pr = load_script_module('plan-marshall', 'workflow-integration-github', 'github_pr.py', 'github_pr')

_PLAN_ID = 'gh-pr-merge-candidate-head'
_PR_HEAD = 'c0ffee' + '1' * 34


def _fetch(monkeypatch: pytest.MonkeyPatch, head_sha: str) -> dict:
    """Run the FIND verb over a pull request with no comment and the given head."""
    from file_ops import get_base_dir  # resolved per call, after the sandbox fixture

    (get_base_dir() / 'plans' / _PLAN_ID).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(github_pr._github, 'check_auth', lambda: (True, ''))
    monkeypatch.setattr(github_pr._github, 'fetch_pr_head_committed_at', lambda pr_number: '')
    monkeypatch.setattr(github_pr._github, 'fetch_pr_head_sha', lambda pr_number: head_sha)
    monkeypatch.setattr(
        github_pr._github,
        'fetch_pr_comments_data',
        lambda pr_number, unresolved_only=False: {
            'status': 'success',
            'provider': 'github',
            'comments': [],
            'total': 0,
            'unresolved': 0,
        },
    )
    result = github_pr.cmd_fetch_findings(argparse.Namespace(pr_number=7, plan_id=_PLAN_ID))
    assert isinstance(result, dict)
    return result


def test_the_read_returns_the_head_commit_of_the_pull_request(plan_context, monkeypatch):
    """A readable head travels as the commit itself, beside the flag that it was read."""
    result = _fetch(monkeypatch, _PR_HEAD)

    assert result['status'] == 'success'
    assert result['merge_candidate_sha'] == _PR_HEAD
    assert result['merge_candidate_sha_resolved'] is True


def test_an_unreadable_head_is_reported_as_no_commit(plan_context, monkeypatch):
    """An unreadable head is the empty string, never a guessed or stale commit."""
    result = _fetch(monkeypatch, '')

    assert result['status'] == 'success'
    assert result['merge_candidate_sha'] == ''
    assert result['merge_candidate_sha_resolved'] is False
