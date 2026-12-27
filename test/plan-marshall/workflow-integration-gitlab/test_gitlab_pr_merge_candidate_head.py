# SPDX-License-Identifier: FSL-1.1-ALv2
"""``gitlab_pr.cmd_fetch_findings`` reports the head commit of the merge request.

The field pair is the GitHub producer's own — ``merge_candidate_sha`` and
``merge_candidate_sha_resolved`` — so a consumer reads one shape from both
providers.
"""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from conftest import load_script_module

gitlab_pr = load_script_module('plan-marshall', 'workflow-integration-gitlab', 'gitlab_pr.py')

_PLAN_ID = 'gl-mr-merge-candidate-head'
_MR_HEAD = 'feedbeef' + '2' * 32


class _Args:
    pr_number = 300
    plan_id = _PLAN_ID


def _fetch(glab_answer: tuple[int, str, str]) -> tuple[dict, list[list[str]]]:
    """Run the FIND verb over a merge request with no comment; return it and the glab calls."""
    calls: list[list[str]] = []

    def _fake_run_glab(argv: list[str]) -> tuple[int, str, str]:
        calls.append(list(argv))
        return glab_answer

    with (
        patch('gitlab_pr._gitlab.check_auth', return_value=(True, '')),
        patch('gitlab_pr._gitlab.run_glab', side_effect=_fake_run_glab),
        patch(
            'gitlab_pr._gitlab.fetch_pr_comments_data',
            return_value={'status': 'success', 'provider': 'gitlab', 'comments': [], 'total': 0, 'unresolved': 0},
        ),
    ):
        result = gitlab_pr.cmd_fetch_findings(_Args())
    assert isinstance(result, dict)
    return result, calls


def test_the_read_returns_the_head_commit_of_the_merge_request(plan_context):
    """A readable head travels as the commit itself, read from the merge request asked about."""
    plan_context.plan_dir_for(_PLAN_ID)

    result, calls = _fetch((0, json.dumps({'iid': 300, 'sha': _MR_HEAD}), ''))

    assert result['status'] == 'success'
    assert result['merge_candidate_sha'] == _MR_HEAD
    assert result['merge_candidate_sha_resolved'] is True
    assert calls == [['mr', 'view', '300', '--output', 'json']]


@pytest.mark.parametrize(
    'glab_answer',
    [
        (1, '', 'boom'),
        (0, 'not json', ''),
        (0, json.dumps({'iid': 300}), ''),
        (0, json.dumps([1, 2]), ''),
    ],
    ids=['glab-failed', 'not-json', 'no-sha', 'not-an-object'],
)
def test_an_unreadable_head_is_reported_as_no_commit(plan_context, glab_answer):
    """Every failed read is the empty string and a false flag; the fetch itself still succeeds."""
    plan_context.plan_dir_for(_PLAN_ID)

    result, _calls = _fetch(glab_answer)

    assert result['status'] == 'success'
    assert result['merge_candidate_sha'] == ''
    assert result['merge_candidate_sha_resolved'] is False
