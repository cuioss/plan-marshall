#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A Maven row that activates a profile is readable when it declares the quality gate.

``verify -Ppre-commit`` is what a Maven project's quality gate resolves to. The
profile flag alone may mean anything, so the row is read only when its recorded
``args`` declare ``--canonical quality-gate``; every other unknown flag, and the
same row without that declaration, stays unreadable.
"""

from __future__ import annotations

import shlex
from pathlib import Path

import _freshness_crosscheck as crosscheck
import file_ops
import pytest
from _freshness_notation_crosscheck_fixtures import (
    _GRADLE,
    _MAVEN,
    _NPM,
    _PYPROJECT,
    _build_entry,
    _build_is_necessary,
    _outcome_for,
    _required,
    _run,
    _stub_expected,
    _stub_required,
)
from _resolve_project_dir_fixtures import worktree_query_result

from conftest import load_script_module

_maven_discover = load_script_module(
    'plan-marshall', 'build-maven', '_maven_cmd_discover.py', '_maven_cmd_discover_profile_row', register=False
)

_GATE_PAYLOAD = 'verify -Ppre-commit'


@pytest.fixture(autouse=True)
def _stub_resolver_seam(monkeypatch):
    """Keep worktree-root resolution hermetic (no ``manage-status`` subprocess)."""
    monkeypatch.setattr(
        file_ops,
        '_query_worktree_path',
        lambda _plan_id: worktree_query_result(True, str(Path.cwd())),
    )


def _row(payload: str, *, declared: str | None = 'quality-gate', notation: str | None = _MAVEN, **overrides) -> dict:
    """A row as the dispatch boundary records it; ``declared=None`` omits ``--canonical``."""
    suffix = '' if declared is None else f' --canonical {declared}'
    fields = {'args': f'run --command-args {payload}{suffix}', 'command_args': payload, **overrides}
    return _build_entry(notation=notation, **fields)


def _parsed(payload: str, **kwargs) -> crosscheck.RowScope:
    parsed = crosscheck.parse_row_scope(_row(payload, **kwargs))
    assert parsed is not None, payload
    return parsed


# =============================================================================
# What the reader accepts
# =============================================================================


@pytest.mark.parametrize(
    'payload',
    [
        'verify -Ppre-commit',
        'verify -P pre-commit',
        'verify -P=pre-commit',
        'verify --activate-profiles pre-commit',
        'verify --activate-profiles=pre-commit',
        '-Ppre-commit verify',
    ],
)
def test_every_spelling_of_a_declared_profile_gate_reads_as_one_whole_tree_verify(payload) -> None:
    """The canonical is the payload's own ``verify``, the scope is whole-tree."""
    parsed = _parsed(payload)

    assert (parsed.canonical, parsed.scope_tokens) == ('verify', ())
    assert parsed == _parsed(_GATE_PAYLOAD)


def test_the_joined_canonical_spelling_is_the_same_declaration() -> None:
    row = _row(_GATE_PAYLOAD, args=f'run --canonical=quality-gate --command-args {_GATE_PAYLOAD}')

    assert crosscheck.parse_row_scope(row) == _parsed(_GATE_PAYLOAD)


@pytest.mark.parametrize('relative_path', ['.', 'core-api'], ids=['root', 'module'])
def test_the_command_the_architecture_builds_for_the_gate_is_readable(relative_path) -> None:
    """The real Maven command builder emits the declaration this reader rests on."""
    commands = _maven_discover._build_commands(
        module_name='m',
        packaging='jar',
        has_sources=True,
        has_tests=True,
        profiles=[{'id': 'pre-commit', 'canonical': 'quality-gate'}],
        relative_path=relative_path,
    )
    argv = shlex.split(commands['quality-gate'])
    script_args = argv[argv.index(_MAVEN) + 1 :]
    payload = script_args[script_args.index('--command-args') + 1]
    assert '-Ppre-commit' in payload.split()

    parsed = crosscheck.parse_row_scope(_build_entry(notation=_MAVEN, args=' '.join(script_args), command_args=payload))

    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == ('verify', () if relative_path == '.' else ('core-api',))


def test_a_module_selector_beside_the_profile_scopes_the_row() -> None:
    parsed = _parsed('verify -Ppre-commit -pl core-api -am')

    assert (parsed.canonical, parsed.scope_tokens) == ('verify', ('core-api',))
    assert crosscheck._scope_adequate(parsed, _required(whole_tree=True)) is False


# =============================================================================
# The profile is part of the row's identity
# =============================================================================


def test_rows_with_different_profiles_are_different_observations() -> None:
    plain = _parsed('verify', declared=None)
    pre_commit = _parsed('verify -Ppre-commit')
    release = _parsed('verify -Prelease')
    both = _parsed('verify -Ppre-commit,release')

    assert len({plain, pre_commit, release, both}) == 4


def test_one_profile_set_is_one_observation_whatever_its_order_or_spelling() -> None:
    assert _parsed('verify -Pa,b') == _parsed('verify -P b -P a') == _parsed('verify -Pb,a,b')


def test_the_goals_beside_a_profile_stay_part_of_the_row() -> None:
    assert _parsed('verify site -Ppre-commit') != _parsed(_GATE_PAYLOAD)


# =============================================================================
# What stays unreadable
# =============================================================================


@pytest.mark.parametrize(
    'declared',
    [None, 'verify', 'module-tests', 'integration-tests', 'coverage', 'quality-gate-x'],
)
def test_a_profile_row_that_does_not_declare_the_quality_gate_is_unreadable(declared) -> None:
    assert crosscheck.parse_row_scope(_row(_GATE_PAYLOAD, declared=declared)) is None


def test_contradicting_declarations_leave_the_row_unreadable() -> None:
    row = _row(_GATE_PAYLOAD, args=f'run --canonical coverage --command-args {_GATE_PAYLOAD} --canonical quality-gate')

    assert crosscheck.parse_row_scope(row) is None


@pytest.mark.parametrize(
    'tail',
    ['-Dtest=FooTest', '-DskipTests', '-D skipTests', '-rf core', '-N', '-pl', '-am'],
)
def test_another_flag_beside_the_declared_profile_keeps_the_row_unreadable(tail) -> None:
    """The declaration vouches for the profile only, never for a flag that may narrow."""
    assert crosscheck.parse_row_scope(_row(f'{_GATE_PAYLOAD} {tail}')) is None


@pytest.mark.parametrize(
    'flag',
    ['-P !x', '-P!x', '-P -x', '-P-x', '-P=!x', '-Ppre-commit,!x', '-Ppre-commit,-x', '-P ?x', '-P', '-P=', '-P,'],
)
def test_a_deactivated_optional_or_empty_profile_is_unreadable(flag) -> None:
    """Deactivating a profile can switch part of the gate off, so it is never read."""
    assert crosscheck.parse_row_scope(_row(f'verify {flag}')) is None


@pytest.mark.parametrize('notation', [_PYPROJECT, _GRADLE, _NPM, 'plan-marshall:build-unknown:tool', None])
def test_a_profile_flag_on_a_non_maven_row_is_unreadable(notation) -> None:
    assert crosscheck.parse_row_scope(_row(_GATE_PAYLOAD, notation=notation)) is None


# =============================================================================
# Rows recorded without the command_args field
# =============================================================================


def test_a_row_without_the_payload_field_is_read_when_the_declaration_precedes_the_payload() -> None:
    row = _build_entry(notation=_MAVEN, args=f'run --canonical quality-gate --command-args {_GATE_PAYLOAD}')

    assert crosscheck.parse_row_scope(row) == _parsed(_GATE_PAYLOAD)


def test_a_row_without_the_payload_field_stays_unreadable_when_the_declaration_follows() -> None:
    """The joined ``args`` cannot place that flag; the hint names the fix that works."""
    row = _build_entry(notation=_MAVEN, args=f'run --command-args {_GATE_PAYLOAD} --canonical quality-gate')

    assert crosscheck.parse_row_scope(row) is None
    assert crosscheck.row_scope_remedy_hint(row) == crosscheck.LEGACY_ROW_SCOPE_REMEDY


# =============================================================================
# The freshness gate over a whole-tree change
# =============================================================================


@pytest.mark.parametrize(
    ('payload', 'declared', 'tests_run', 'status', 'reason'),
    [
        (_GATE_PAYLOAD, 'quality-gate', 120, 'fresh', None),
        (_GATE_PAYLOAD, None, 120, 'stale', crosscheck.REASON_SCOPE_UNREADABLE_WHOLE_TREE),
        (f'{_GATE_PAYLOAD} -Dtest=Foo', 'quality-gate', 120, 'stale', crosscheck.REASON_SCOPE_UNREADABLE_WHOLE_TREE),
        (f'{_GATE_PAYLOAD} -pl core-api', 'quality-gate', 120, 'stale', crosscheck.REASON_SCOPE_NARROW),
        (_GATE_PAYLOAD, 'quality-gate', 0, 'stale', crosscheck.REASON_SCOPE_NARROW),
        (_GATE_PAYLOAD, 'quality-gate', None, 'stale', crosscheck.REASON_SCOPE_NARROW),
        ('verify', 'quality-gate', None, 'fresh', None),
    ],
    ids=[
        'declared',
        'undeclared',
        'define',
        'module',
        'profile-ran-no-test',
        'profile-tests-unmeasured',
        'no-profile-tests-unmeasured',
    ],
)
def test_the_freshness_answer_over_a_profile_row(
    plan_context, monkeypatch, tmp_path, payload, declared, tests_run, status, reason
) -> None:
    """Each refusal differs from a fresh row in the one named variable; ``None`` tests is unmeasured."""
    _stub_expected(monkeypatch, {_MAVEN})
    _stub_required(monkeypatch, _required())
    outcome = _outcome_for(tests_run, population='unmeasured' if tests_run is None else 'measured')
    row = _row(payload, declared=declared, outcome=outcome)

    result = _run(plan_context, monkeypatch, tmp_path, [row], 'maven-profile-row')

    assert result['status'] == status, result
    assert result.get('reason') == reason
    if status == 'fresh':
        assert result['scope_cross_check'] == crosscheck.COVERED
        assert [(r['canonical'], r['scope']) for r in result['contributing_rows']] == [('verify', 'whole-tree')]


def test_a_profile_row_with_unmeasured_tests_still_lends_its_other_analyses(plan_context, monkeypatch, tmp_path) -> None:
    """A separate test run supplies the one analysis the profile row cannot show."""
    _stub_expected(monkeypatch, {_MAVEN})
    _stub_required(monkeypatch, _required())
    gate = _row(_GATE_PAYLOAD, outcome=_outcome_for(None, population='unmeasured'))
    tests = _row('module-tests', declared='module-tests', outcome=_outcome_for(120))

    result = _run(plan_context, monkeypatch, tmp_path, [gate, tests], 'maven-profile-union')

    assert result['status'] == 'fresh', result
    assert [row['canonical'] for row in result['contributing_rows']] == ['verify', 'module-tests']
