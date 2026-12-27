#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The freshness refusal of an undeclared Maven gate row says what makes it readable.

A Maven row that activates a profile is readable only when it declares the
quality gate. The refusal of a whole-tree change over such a row names that
declaration as the remedy, and names it nowhere else.
"""

from __future__ import annotations

from pathlib import Path

import _freshness_crosscheck as crosscheck
import file_ops
import pytest
from _pre_commit_verify_freshness_fixtures import (
    _build_is_necessary,
    _expected_notations_resolve,
    _py_footprint_requirement,
    _run_gate_over_rows,
    _same_sha_row,
)
from _resolve_project_dir_fixtures import worktree_query_result

_MAVEN = 'plan-marshall:build-maven:maven'
_DECLARATION = '--canonical quality-gate'
_UNREADABLE_FOR_WHOLE_TREE = 'build_scope_unreadable_for_whole_tree_change'


@pytest.fixture(autouse=True)
def _stub_resolver_seam(monkeypatch):
    """Keep worktree-root resolution hermetic (no ``manage-status`` subprocess)."""
    monkeypatch.setattr(
        file_ops,
        '_query_worktree_path',
        lambda _plan_id: worktree_query_result(True, str(Path.cwd())),
    )


def _row(command_args: str, *, notation: str = _MAVEN, declared: bool = False) -> dict:
    """A successful row recording ``command_args`` as its own field, as the executor writes it."""
    row = _same_sha_row(command_args, notation=notation)
    row['command_args'] = command_args
    if declared:
        row['args'] = f'{row["args"]} {_DECLARATION}'
    return row


def _refusal(plan_context, monkeypatch, tmp_path, row: dict, plan_id: str) -> dict:
    return _run_gate_over_rows(
        plan_context, monkeypatch, tmp_path, [row], required=_py_footprint_requirement(), plan_id=plan_id
    )


def test_the_refusal_of_an_undeclared_gate_row_names_the_declaration(plan_context, monkeypatch, tmp_path):
    """The remedy names the flag, and adding that flag to the row is what makes it readable."""
    row = _row('verify -Ppre-commit')

    result = _refusal(plan_context, monkeypatch, tmp_path, row, 'gate-undeclared')

    assert result['reason'] == _UNREADABLE_FOR_WHOLE_TREE
    assert _DECLARATION in result['message']
    assert crosscheck.parse_row_scope(row) is None
    assert crosscheck.parse_row_scope({**row, 'args': f'{row["args"]} {_DECLARATION}'}) is not None


@pytest.mark.parametrize(
    ('command_args', 'notation'),
    [('module-tests -k foo', 'plan-marshall:build-pyproject:pyproject_build'), ('verify -Dskip=true', _MAVEN)],
    ids=['another-tool', 'no-profile'],
)
def test_a_row_the_declaration_would_not_make_readable_is_not_sent_to_it(
    plan_context, monkeypatch, tmp_path, command_args, notation
):
    """Control: the same refusal over a row with another unread flag keeps the general remedy."""
    row = _row(command_args, notation=notation)

    result = _refusal(plan_context, monkeypatch, tmp_path, row, f'gate-other-{notation.rsplit(":", 1)[1]}')

    assert result['reason'] == _UNREADABLE_FOR_WHOLE_TREE
    assert _DECLARATION not in result['message']
    assert 'Re-run a build whose canonical and scope cover this change.' in result['message']


def test_a_declared_gate_row_is_read_and_needs_no_remedy(plan_context, monkeypatch, tmp_path):
    """Control: the same row with the declaration is judged on what it ran, not refused as unreadable."""
    result = _refusal(plan_context, monkeypatch, tmp_path, _row('verify -Ppre-commit', declared=True), 'gate-declared')

    assert result.get('reason') != _UNREADABLE_FOR_WHOLE_TREE
    assert _DECLARATION not in result.get('message', '')
