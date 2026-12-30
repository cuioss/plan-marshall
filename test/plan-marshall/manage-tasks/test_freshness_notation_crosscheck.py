#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the notation cross-check on ``pre-commit-verify-freshness``."""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path

import _freshness_crosscheck as crosscheck
import file_ops
import pytest
from _freshness_notation_crosscheck_fixtures import (
    _CURRENT_SHA,
    _GRADLE,
    _MAVEN,
    _NPM,
    _OTHER_SHA,
    _PYPROJECT,
    _args_for,
    _build_entry,
    _build_is_necessary,
    _FakeQueryModule,
    _freshness_mod,
    _outcome_for,
    _required,
    _run,
    _stub_expected,
    _stub_required,
    _write_ledger,
    _write_status,
    cmd_pre_commit_verify_freshness,
)
from _pre_commit_verify_freshness_fixtures import (
    _py_footprint_requirement,
    _run_gate_over_rows,
    _same_sha_row,
    _stub_verdict,
)
from _resolve_project_dir_fixtures import worktree_query_result

from conftest import PROJECT_ROOT


@pytest.fixture(autouse=True)
def _stub_resolver_seam(monkeypatch):
    """Keep worktree-root resolution hermetic (no ``manage-status`` subprocess).

    The return value is built by ``worktree_query_result`` rather than written
    as a tuple here, so this stub speaks the same state vocabulary the producer
    publishes and cannot encode a pairing the producer never emits.
    """
    monkeypatch.setattr(
        file_ops,
        '_query_worktree_path',
        lambda _plan_id: worktree_query_result(True, str(Path.cwd())),
    )


# =============================================================================
# The record names its evidence
# =============================================================================


def test_fresh_record_names_the_matched_row(plan_context, monkeypatch, tmp_path) -> None:
    """Every field a reader needs to find the satisfying row is in the record."""
    _stub_expected(monkeypatch, {_PYPROJECT})
    result = _run(
        plan_context,
        monkeypatch,
        tmp_path,
        [
            _build_entry(worktree_sha=_OTHER_SHA),
            _build_entry(status='error'),
            _build_entry(notation=_PYPROJECT, plan_id='some-other-plan', timestamp_iso='2026-06-11T13:00:00Z'),
        ],
        'crosscheck-audit',
    )

    assert result['status'] == 'fresh', result
    assert result['matched_notation'] == _PYPROJECT
    assert result['matched_entry_index'] == 2
    assert result['matched_plan_id'] == 'some-other-plan'
    assert result['timestamp_iso'] == '2026-06-11T13:00:00Z'
    assert result['expected_notations'] == [_PYPROJECT]


def test_matched_index_addresses_the_parsed_row_not_the_file_line(plan_context, monkeypatch, tmp_path) -> None:
    """``matched_entry_index`` indexes PARSED entries, which malformed lines shift.

    ``read_entries`` skips unparseable lines, so the parsed index and the
    physical line number diverge on a corrupted ledger. The parsed index is the
    one that addresses the row the gate actually read.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    plan_dir = plan_context.plan_dir_for('crosscheck-malformed')
    _write_status(plan_dir)
    monkeypatch.setattr(_freshness_mod, 'compute_worktree_sha', lambda _root: _CURRENT_SHA)
    ledger_path = tmp_path / 'change-ledger.jsonl'
    ledger_path.write_text(
        'not json at all\n' + json.dumps(_build_entry(), sort_keys=True) + '\n',
        encoding='utf-8',
    )
    monkeypatch.setattr(_freshness_mod, 'resolve_ledger_path', lambda: ledger_path)

    result = cmd_pre_commit_verify_freshness(Namespace(plan_id='crosscheck-malformed'))

    assert result['status'] == 'fresh', result
    # Physical line 2, parsed entry 0 — the malformed line is not an entry.
    assert result['matched_entry_index'] == 0


# =============================================================================
# The structural-stale case must remain stale
# =============================================================================


def test_mutated_worktree_stays_stale_with_its_own_reason(plan_context, monkeypatch, tmp_path) -> None:
    """A tree mutated after its build is still ``worktree_mutated``, not a notation refusal.

    This verdict is structural and CORRECT: the chain verifies and stamps, a
    later commit changes the tree, the gate compares and reports stale. The
    cross-check must not reach it at all — there is no candidate to check — and
    must not relabel it, or the next reader silences a true positive along with
    the false ones.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    result = _run(
        plan_context,
        monkeypatch,
        tmp_path,
        [_build_entry(worktree_sha=_OTHER_SHA)],
        'crosscheck-mutated',
    )

    assert result['status'] == 'stale', result
    assert result['reason'] == 'worktree_mutated'
    assert 'notation_cross_check' not in result


def test_failed_build_for_current_sha_keeps_its_build_status_reason(plan_context, monkeypatch, tmp_path) -> None:
    """A red build against the current tree still reports ``build_error``.

    The cross-check runs only on rows that already passed ``status == 'success'``,
    so a failing build's own remedy sentence is never displaced by a notation
    message.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    result = _run(
        plan_context,
        monkeypatch,
        tmp_path,
        [_build_entry(status='error')],
        'crosscheck-error',
    )

    assert result['status'] == 'stale', result
    assert result['reason'] == 'build_error'
    assert 'notation_cross_check' not in result


# =============================================================================
# resolve_expected_notations — the three outcomes, directly
# =============================================================================


def test_resolver_reports_a_non_empty_set_with_no_reason(monkeypatch) -> None:
    """A resolver that finds notations returns them with ``reason is None``."""
    monkeypatch.setitem(
        __import__('sys').modules,
        '_cmd_client_query',
        _FakeQueryModule(frozenset({_PYPROJECT})),
    )
    notations, reason = crosscheck.resolve_expected_notations('.')

    assert notations == frozenset({_PYPROJECT})
    assert reason is None


def test_resolver_reports_an_unimportable_resolver_apart_from_a_failing_one(monkeypatch) -> None:
    """An unimportable resolver gets its OWN reason, not the running-failure one.

    Both pass the gate — neither is a refutation — so the distinction buys
    nothing at the gate and everything to a reader asking why the cross-check
    never corroborates anything. An unimportable resolver means THIS CHECK IS
    BROKEN and will report ``unverified`` on every row forever; an un-crawled
    project is a legitimate quiet pass.
    """
    import builtins

    real_import = builtins.__import__

    def _refuse_query_module(name, *args, **kwargs):
        if name == '_cmd_client_query':
            raise ImportError('no module named _cmd_client_query')
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(__import__('sys').modules, '_cmd_client_query', raising=False)
    monkeypatch.setattr(builtins, '__import__', _refuse_query_module)

    notations, reason = crosscheck.resolve_expected_notations('.')

    assert notations == frozenset()
    assert reason == crosscheck.REASON_RESOLVER_UNIMPORTABLE
    assert reason != crosscheck.REASON_RESOLUTION_FAILED


def test_resolver_reports_an_empty_set_as_an_inability(monkeypatch) -> None:
    """An empty resolution is 'I do not know', carrying its own reason.

    It is NOT returned as a refutation-grade answer: an un-crawled project
    resolves nothing, and treating that as 'this project builds with nothing'
    would refuse every real build row it holds.
    """
    monkeypatch.setitem(__import__('sys').modules, '_cmd_client_query', _FakeQueryModule(frozenset()))
    notations, reason = crosscheck.resolve_expected_notations('.')

    assert notations == frozenset()
    assert reason == crosscheck.REASON_NO_NOTATIONS_RESOLVED


def test_resolver_reports_a_raising_crawl_as_an_inability(monkeypatch) -> None:
    """A resolver that raises is an inability, never a refutation."""
    monkeypatch.setitem(__import__('sys').modules, '_cmd_client_query', _FakeQueryModule(RuntimeError('crawl blew up')))
    notations, reason = crosscheck.resolve_expected_notations('.')

    assert notations == frozenset()
    assert reason == crosscheck.REASON_RESOLUTION_FAILED


def test_resolver_reports_a_non_import_error_import_fault_as_unimportable(monkeypatch) -> None:
    """The import guard is ``except Exception``, not ``except ImportError`` -- and must be.

    Importing another skill's module executes that module's BODY, and a body can
    raise anything -- the module docstring names a real case: ``_cmd_client_build``
    resolves its bundles root at module scope via ``marketplace_paths
    .resolve_bundles_root``, which raises ``RuntimeError`` by design. A narrower
    ``except ImportError`` would let that escape uncaught, past this guard,
    straight into the gate's caller as a traceback instead of a stated
    ``REASON_RESOLVER_UNIMPORTABLE`` -- so the injected fault here is deliberately
    NOT an ``ImportError``.
    """
    import builtins

    real_import = builtins.__import__

    def _misconfigured_import(name, *args, **kwargs):
        if name == '_cmd_client_query':
            raise RuntimeError('bundles root misconfigured')
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(__import__('sys').modules, '_cmd_client_query', raising=False)
    monkeypatch.setattr(builtins, '__import__', _misconfigured_import)

    notations, reason = crosscheck.resolve_expected_notations('.')

    assert notations == frozenset()
    assert reason == crosscheck.REASON_RESOLVER_UNIMPORTABLE


def test_resolver_reports_a_non_container_return_as_a_resolution_failure(monkeypatch) -> None:
    """A resolver handing back something that is not a set/frozenset is an inability.

    Defence against a FUTURE resolver: today ``resolve_project_build_notations``
    has a single ``return frozenset(...)``, so it cannot hand back a non-container
    -- but a second return that could would otherwise pass the truthiness check
    below it and then raise ``TypeError`` from the ``in`` comparison in
    ``cross_check_candidates``, OUTSIDE this function and past the gate boundary.
    A non-empty, truthy list is the sharper fixture than an empty one: it is the
    shape that would slip past a bare ``if not notations`` check were the
    ``isinstance`` guard removed.
    """
    monkeypatch.setitem(__import__('sys').modules, '_cmd_client_query', _FakeQueryModule(['not', 'a', 'set']))
    notations, reason = crosscheck.resolve_expected_notations('.')

    assert notations == frozenset()
    assert reason == crosscheck.REASON_RESOLUTION_FAILED


# =============================================================================
# gate-level: the resolver's faults never escape the gate boundary
# =============================================================================


def test_gate_never_raises_when_the_resolver_import_faults_with_a_non_import_error(
    plan_context, monkeypatch, tmp_path
) -> None:
    """The SAME non-ImportError fault, driven through the full gate, never raises.

    ``resolve_expected_notations``'s own return-pair contract is pinned directly
    above; this exercises the identical fault through
    ``cmd_pre_commit_verify_freshness`` end to end (the resolver seam is NOT
    stubbed here), so a caller that never inspects the resolver in isolation is
    still protected -- the gate must render a stated ``unverified`` cross-check
    in its decision record, never propagate the exception past its own boundary.
    """
    import builtins

    real_import = builtins.__import__

    def _misconfigured_import(name, *args, **kwargs):
        if name == '_cmd_client_query':
            raise RuntimeError('bundles root misconfigured')
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(__import__('sys').modules, '_cmd_client_query', raising=False)
    monkeypatch.setattr(builtins, '__import__', _misconfigured_import)

    result = _run(plan_context, monkeypatch, tmp_path, [_build_entry()], 'crosscheck-nonimporterror')

    assert result['status'] == 'fresh', result
    assert result['notation_cross_check'] == crosscheck.UNVERIFIED
    assert result['notation_cross_check_reason'] == crosscheck.REASON_RESOLVER_UNIMPORTABLE


# =============================================================================
# cross_check_candidates preconditions
# =============================================================================


def test_an_empty_candidate_list_is_a_precondition_violation() -> None:
    """Zero candidates has no honest verdict, so it fails fast rather than guessing.

    Both answers the code could otherwise reach are wrong: ``refuted`` would
    assert "no row carries a notation" about zero rows, and ``unverified`` would
    hand the caller a ``contributing`` list addressing nothing. The caller routes
    the no-candidate case to ``stale`` before reaching here, so arriving with an
    empty list is a programming error and is reported as one.
    """
    with pytest.raises(ValueError, match='at least one candidate'):
        crosscheck.cross_check_candidates([], '.')


def test_the_contributing_positions_index_the_list_it_was_given(monkeypatch) -> None:
    """``contributing`` holds positions, not row objects — the caller maps them back itself.

    Returning the dicts instead would force the caller to recover each row's ledger
    index by ``id()``, which is sound only while this function returns the very
    objects it was handed — not a property its signature promises.

    The resolver is pinned so a failure here is attributable to the position
    contract and not to the live architecture; the real path has its own case.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(notation=_NPM), _build_entry(notation=_PYPROJECT)],
        '/nonexistent-project-dir',
    )
    assert outcome['contributing'] == [1]
    assert 'entry' not in outcome


# =============================================================================
# Positive control: the WHOLE real path, no seam stubbed
# =============================================================================


def test_the_real_resolution_path_refuses_and_corroborates_against_this_repository(
    plan_context, monkeypatch, tmp_path
) -> None:
    """Anti-vacuity for every case above: the unstubbed check still discriminates.

    Every other gate case here pins ``resolve_expected_notations``. If the real
    resolver could not be imported at runtime, or resolved nothing against a real
    tree, the cross-check would collapse to a permanent ``unverified`` pass — and
    all of those cases would stay green, because none of them uses it. This one
    drives the gate with NO seam stubbed but the ledger and the sha, so an import
    path or a crawl that stopped working is a test failure rather than a silent
    no-op.

    ⛔ That claim is only true because of the ``sys.modules`` eviction below, and
    it was FALSE without it. ``resolve_expected_notations`` imports the resolver
    BY NAME, and a by-name import consults ``sys.modules`` before any finder — so
    any earlier collected module that published ``_cmd_client_query`` under that
    name (a sibling loading it by absolute path, say) satisfies the import
    whether or not the resolver is reachable on ``sys.path`` at all. Evicting the
    name for the duration of this case is what makes the import path the thing
    under test rather than whatever collection order happened to leave behind.

    Both directions are asserted in one case on purpose: a refusal alone would
    also be produced by a resolver that resolves the empty set and (wrongly)
    treated it as a refutation, so the corroboration is what proves the set was
    really populated.
    """
    monkeypatch.delitem(__import__('sys').modules, '_cmd_client_query', raising=False)
    monkeypatch.setattr(
        file_ops,
        '_query_worktree_path',
        lambda _plan_id: worktree_query_result(True, str(PROJECT_ROOT)),
    )
    plan_dir = plan_context.plan_dir_for('crosscheck-live')
    _write_status(plan_dir)
    monkeypatch.setattr(_freshness_mod, 'compute_worktree_sha', lambda _root: _CURRENT_SHA)

    unrelated = _write_ledger(tmp_path, [_build_entry(notation=_NPM)])
    monkeypatch.setattr(_freshness_mod, 'resolve_ledger_path', lambda: unrelated)
    refused = cmd_pre_commit_verify_freshness(Namespace(plan_id='crosscheck-live'))

    related = tmp_path / 'related.jsonl'
    related.write_text(json.dumps(_build_entry(notation=_PYPROJECT), sort_keys=True) + '\n', encoding='utf-8')
    monkeypatch.setattr(_freshness_mod, 'resolve_ledger_path', lambda: related)
    permitted = cmd_pre_commit_verify_freshness(Namespace(plan_id='crosscheck-live'))

    assert refused['status'] == 'stale', refused
    assert refused['reason'] == crosscheck.REASON_NOTATION_UNRELATED
    assert permitted['status'] == 'fresh', permitted
    assert permitted['notation_cross_check'] == crosscheck.CORROBORATED
    assert _PYPROJECT in permitted['expected_notations']


# =============================================================================
# The scope cross-check — the observed 858061bc false-green, and its control
# =============================================================================
#
# Every case in this section is a PAIR or is half of one, deliberately. The
# notation cross-check above was shipped one-directional once already, and this
# epic has repeatedly turned a false green into a false red; a scope check that
# refuses everything is exactly as wrong as one that accepts everything. So each
# refusal below is stated against a matched row that must still pass.


def test_the_observed_three_row_ledger_no_longer_certifies_a_whole_tree_change(
    plan_context, monkeypatch, tmp_path
) -> None:
    """The 858061bc state: three rows for one tree, and the narrowest one passed.

    Reproduces the observed ledger exactly — a whole-tree ``module-tests`` that
    TIMED OUT, a module-scoped ``module-tests`` that FAILED, and a
    single-directory 573-test run that SUCCEEDED. Only the third clears the
    primary predicate, and before the scope dimension the gate cited it as
    ``corroborated`` evidence for a whole-tree change: every ``pyproject_build``
    invocation carries the identical notation, so the attribution dimension
    cannot tell 573 tests in one directory from a whole-tree ``verify``.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    _stub_required(monkeypatch, _required())
    result = _run(
        plan_context,
        monkeypatch,
        tmp_path,
        [
            _build_entry(status='timeout', args=_args_for('module-tests')),
            _build_entry(status='error', args=_args_for('module-tests plan-marshall')),
            _build_entry(
                args=_args_for('module-tests plan-marshall/manage-findings'),
                outcome=_outcome_for(573),
            ),
        ],
        'scope-observed-state',
    )

    assert result['status'] == 'stale', result
    assert result['reason'] == crosscheck.REASON_SCOPE_NARROW
    assert result['scope_cross_check'] == crosscheck.NARROW
    # The refusal names WHAT the row ran, not merely that something was narrow.
    assert result['row_scopes'] == ['module-tests plan-marshall/manage-findings: ' + crosscheck.ROW_SCOPE_TOO_NARROW]


def test_a_whole_tree_verify_row_still_certifies_the_same_change(plan_context, monkeypatch, tmp_path) -> None:
    """MATCHED POSITIVE CONTROL for the case above — load-bearing, not optional.

    Same sha, same requirement, same ledger shape; only the surviving row's
    canonical and scope differ. Without this the refusal above is satisfied by a
    gate that refuses every row, which is the inverse defect.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    _stub_required(monkeypatch, _required())
    result = _run(
        plan_context,
        monkeypatch,
        tmp_path,
        [
            _build_entry(status='timeout', args=_args_for('module-tests')),
            _build_entry(status='error', args=_args_for('module-tests plan-marshall')),
            _build_entry(args=_args_for('verify'), outcome=_outcome_for(19007)),
        ],
        'scope-adequate-control',
    )

    assert result['status'] == 'fresh', result
    assert result['scope_cross_check'] == crosscheck.COVERED
    assert result['notation_cross_check'] == crosscheck.CORROBORATED
    assert result['matched_entry_index'] == 2
    # A pass on evidence audited on BOTH dimensions carries neither reason field.
    assert 'scope_cross_check_reason' not in result
    assert 'notation_cross_check_reason' not in result


def test_a_module_scoped_verify_covers_its_own_module_but_not_a_tree_wide_change(
    monkeypatch,
) -> None:
    """The scope half, as a matched pair over ONE row and two requirements.

    Holding the row fixed and varying only what the change needs is what isolates
    the scope dimension from the canonical one: the same ``verify plan-marshall``
    row is adequate for a change confined to ``plan-marshall`` and inadequate for
    one whose blast radius is the whole tree.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    row = _build_entry(args=_args_for('verify plan-marshall'), outcome=_outcome_for(19007))

    confined = crosscheck.cross_check_candidates(
        [row], '/nonexistent-project-dir', _required(whole_tree=False, modules={'plan-marshall'})
    )
    tree_wide = crosscheck.cross_check_candidates([row], '/nonexistent-project-dir', _required(whole_tree=True))

    assert confined['scope_verdict'] == crosscheck.COVERED, confined
    assert confined['contributing'] == [0]
    assert tree_wide['scope_verdict'] == crosscheck.NARROW, tree_wide
    assert tree_wide['contributing'] == []
    assert tree_wide['row_scopes'] == ['verify plan-marshall: ' + crosscheck.ROW_SCOPE_TOO_NARROW]


def test_a_module_scoped_row_does_not_cover_a_different_module(monkeypatch) -> None:
    """Scope adequacy is set containment, not "was scoped at all".

    A row scoped to some module is not evidence for a change in another one, and
    a check that only asked "does this row name a module?" would accept it.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for('verify pm-dev-java'), outcome=_outcome_for(400))],
        '/nonexistent-project-dir',
        _required(whole_tree=False, modules={'plan-marshall'}),
    )

    assert outcome['scope_verdict'] == crosscheck.NARROW, outcome
    assert outcome['contributing'] == []


def test_a_zero_test_compile_row_does_not_certify_a_tree_that_needs_tests(
    monkeypatch,
) -> None:
    """The canonical half: a green ``compile`` says nothing about the test dimension.

    ``compile`` performs only the translation analysis, so it cannot reach a
    change the test suite can break — and a zero-test row satisfying the gate
    exactly as a full ``verify`` would is the second half of the observed defect.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for('compile'), outcome=_outcome_for(0))],
        '/nonexistent-project-dir',
        _required(),
    )

    assert outcome['scope_verdict'] == crosscheck.NARROW, outcome
    assert outcome['row_scopes'] == ['compile: ' + crosscheck.ROW_CANONICAL_TOO_WEAK]


def test_a_measured_zero_test_run_is_refused_but_an_unmeasured_one_is_not(
    monkeypatch,
) -> None:
    """A MEASURED zero refutes; an unknown count does not — the pair proves it.

    Both rows are whole-tree ``verify`` and differ only in their wrapper payload.
    Reading an absent or unparseable test summary as zero would refuse a
    legitimate run for having an unreadable payload, which is the false-red this
    asymmetry exists to avoid.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    measured_zero = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for('verify'), outcome=_outcome_for(0))],
        '/nonexistent-project-dir',
        _required(),
    )
    unmeasured = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for('verify'), outcome=_outcome_for(None, population='unknown'))],
        '/nonexistent-project-dir',
        _required(),
    )

    assert measured_zero['scope_verdict'] == crosscheck.NARROW, measured_zero
    assert measured_zero['row_scopes'] == ['verify: ' + crosscheck.ROW_TESTS_EXECUTED_ZERO]
    assert unmeasured['scope_verdict'] == crosscheck.COVERED, unmeasured


def test_selection_is_joint_so_an_attributable_narrow_row_is_never_cited(
    monkeypatch,
) -> None:
    """Neither dimension refuses, yet nothing is citable — the disjoint case.

    Per-dimension selection is the actual mechanism behind the observed
    false-green: the narrow row was attributable, and nothing asked whether it
    covered the change. Here the attributable row is narrow and the covering row
    is unattributable, so both dimensions find SOMETHING acceptable while no
    single row is acceptable to both. That state carries its own reason rather
    than borrowing either dimension's.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [
            _build_entry(notation=_PYPROJECT, args=_args_for('compile')),
            _build_entry(notation=_NPM, args=_args_for('verify'), outcome=_outcome_for(500)),
        ],
        '/nonexistent-project-dir',
        _required(),
    )

    assert outcome['verdict'] == crosscheck.CORROBORATED, outcome
    assert outcome['scope_verdict'] == crosscheck.COVERED, outcome
    assert outcome['contributing'] == []
    assert outcome['joint_reason'] == crosscheck.REASON_NO_ADMISSIBLE_ROW


def test_the_notation_property_survives_the_scope_widening(monkeypatch) -> None:
    """The pre-existing guarantee still holds after the second dimension lands.

    A row naming a build this project never runs cannot prove freshness, no
    matter how adequate its recorded canonical and scope are. Widening a gate is
    the classic moment for an older guarantee to be lost, so it is re-asserted
    here against a row that is deliberately perfect on the NEW dimension.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(notation=_NPM, args=_args_for('verify'), outcome=_outcome_for(19007))],
        '/nonexistent-project-dir',
        _required(),
    )

    assert outcome['verdict'] == crosscheck.REFUTED, outcome
    assert outcome['scope_verdict'] == crosscheck.COVERED
    assert outcome['contributing'] == []
    assert outcome['joint_reason'] == crosscheck.REASON_NOTATION_UNRELATED


# =============================================================================
# A READABLE scope is judged before the canonical vocabulary
# =============================================================================


@pytest.mark.parametrize('canonical', ['test', 'package'])
def test_a_maven_row_outside_the_vocabulary_is_narrow_before_it_is_unknown(monkeypatch, canonical) -> None:
    """A READ row that built one module refutes a whole-tree change.

    ``test`` and ``package`` are deliberately outside ``CANONICAL_ANALYSES``, and
    the canonical-unknown route is an INABILITY: it passes with the inability
    recorded. Judged in that order, a ``{canonical} -pl core-api -am`` row — which
    measurably built one module — certified a whole-tree change. The scope is
    readable and decisive, so the row is refuted rather than unknown; the
    vocabulary's documented partiality must not outrank positive knowledge.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for(f'{canonical} -pl core-api -am'))],
        '/nonexistent-project-dir',
        _required(),
    )

    assert outcome['scope_verdict'] == crosscheck.NARROW, outcome
    assert outcome['scope_reason'] == crosscheck.REASON_SCOPE_NARROW
    assert outcome['row_scopes'] == [f'{canonical} core-api: ' + crosscheck.ROW_SCOPE_TOO_NARROW]
    assert outcome['contributing'] == []


def test_a_vocabulary_canonical_at_the_same_scope_is_still_narrow(monkeypatch) -> None:
    """Control: the reordering does not change a canonical the vocabulary knows.

    The same row and the same whole-tree change, with ``verify`` in place of the
    unmapped canonical, must reach the identical scope refusal — the reordering
    removes a mask, it does not widen or narrow the vocabulary branch.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for('verify -pl core-api -am'))],
        '/nonexistent-project-dir',
        _required(),
    )

    assert outcome['scope_verdict'] == crosscheck.NARROW, outcome
    assert outcome['row_scopes'] == ['verify core-api: ' + crosscheck.ROW_SCOPE_TOO_NARROW]


def test_a_whole_tree_vocabulary_row_stays_covered(monkeypatch) -> None:
    """Control: a row that names no scope still certifies the whole tree."""
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for('verify'), outcome=_outcome_for(19007))],
        '/nonexistent-project-dir',
        _required(),
    )

    assert outcome['scope_verdict'] == crosscheck.COVERED, outcome
    assert outcome['contributing'] == [0]


def test_a_confined_change_is_not_refused_by_a_vocabulary_silent_row(monkeypatch) -> None:
    """Control: with an adequate scope, the canonical-unknown route stays an inability.

    Nothing about that route changed for a change the row's recorded scope really
    covers: the canonical is still outside the vocabulary, so the row is
    undetermined and passes rather than being refused.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for('test -pl core-api -am'))],
        '/nonexistent-project-dir',
        _required(whole_tree=False, modules={'core-api'}),
    )

    assert outcome['scope_verdict'] == crosscheck.UNDETERMINED, outcome
    assert outcome['scope_reason'] == crosscheck.REASON_SCOPE_UNREADABLE
    assert outcome['contributing'] == [0]


def test_a_whole_tree_vocabulary_silent_row_stays_undetermined(monkeypatch) -> None:
    """Control: a whole-tree row names no scope, so the scope does not decide.

    With nothing scoped there is no scope refusal to reach first, and the row
    keeps the absence-of-knowledge verdict it has always had.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for('test'))],
        '/nonexistent-project-dir',
        _required(),
    )

    assert outcome['scope_verdict'] == crosscheck.UNDETERMINED, outcome
    assert outcome['scope_reason'] == crosscheck.REASON_SCOPE_UNREADABLE
    assert outcome['contributing'] == [0]


# =============================================================================
# The recorded command payload — the row's own field beats the joined argv
# =============================================================================


@pytest.mark.parametrize(
    ('command_args', 'expected'),
    [
        ('verify', ('verify', ())),
        ('verify plan-marshall', ('verify', ('plan-marshall',))),
        ('test -pl core-api -am', ('test', ('core-api',))),
        ('module-tests -k foo', None),
        ('verify --timeout 900', None),
        ('', None),
    ],
)
def test_parse_row_scope_prefers_the_recorded_command_payload(command_args, expected) -> None:
    """The field is the payload the joined ``args`` cannot recover.

    ``--command-args`` receives one argv element, so the executor can record the
    executor/payload boundary the unquoted join loses. A flag INSIDE that value
    is still unreadable: the reader must not guess whether it narrows the run.
    An empty value is unreadable too, never whole-tree.
    """
    row = _build_entry(args='run --command-args verify --timeout 900', command_args=command_args)

    parsed = crosscheck.parse_row_scope(row)

    if expected is None:
        assert parsed is None
    else:
        assert parsed is not None
        assert (parsed.canonical, parsed.scope_tokens) == expected


def test_a_row_recording_the_command_payload_certifies_a_whole_tree_change(monkeypatch) -> None:
    """The executor's own trailing flag no longer blocks a measured whole-tree run.

    The row below is exactly the documented call shape ``run --command-args
    verify --timeout 900``. The joined ``args`` cannot say whether ``--timeout``
    sat inside the payload's quoting or after it; the recorded field can, and it
    says the payload is a bare ``verify``.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    row = _build_entry(
        args='run --command-args verify --timeout 900',
        command_args='verify',
        outcome=_outcome_for(19007),
    )

    outcome = crosscheck.cross_check_candidates([row], '/nonexistent-project-dir', _required())

    assert outcome['scope_verdict'] == crosscheck.COVERED, outcome
    assert outcome['contributing'] == [0]


def test_a_payload_flag_inside_the_recorded_value_stays_unreadable(monkeypatch) -> None:
    """CONTROL: the field does not bless a narrowing filter.

    ``-k foo`` is the payload's own flag. Recording the payload does not make it
    readable, because the reader still cannot say how much of the suite ran.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    row = _build_entry(args='run --command-args module-tests -k foo', command_args='module-tests -k foo')

    outcome = crosscheck.cross_check_candidates([row], '/nonexistent-project-dir', _required())

    assert outcome['scope_verdict'] == crosscheck.UNDETERMINED, outcome
    assert outcome['joint_reason'] == crosscheck.REASON_SCOPE_UNREADABLE_WHOLE_TREE


def test_a_recorded_payload_with_no_flag_stays_whole_tree(monkeypatch) -> None:
    """CONTROL: a flagless payload covers whole-tree exactly as before."""
    _stub_expected(monkeypatch, {_PYPROJECT})
    row = _build_entry(args='run --command-args verify', command_args='verify', outcome=_outcome_for(19007))

    outcome = crosscheck.cross_check_candidates([row], '/nonexistent-project-dir', _required())

    assert outcome['scope_verdict'] == crosscheck.COVERED, outcome
    assert outcome['contributing'] == [0]


def test_a_legacy_unreadable_row_names_the_flag_placement_remedy(plan_context, monkeypatch, tmp_path) -> None:
    """An old row's refusal names the ONE remedy that makes it readable.

    A row written before the field existed keeps today's unreadable reading, and
    the generic "re-run a build" advice loops: the re-run writes the same shape.
    The message therefore names the two changes that work — record the payload as
    its own field (a regenerated executor does), or move the executor's own flag
    before ``--command-args`` / drop it.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    _stub_required(monkeypatch, _required())
    result = _run(
        plan_context,
        monkeypatch,
        tmp_path,
        [_build_entry(args='run --command-args verify --timeout 900', outcome=_outcome_for(19007))],
        'scope-legacy-flag',
    )

    assert result['status'] == 'stale', result
    assert result['reason'] == crosscheck.REASON_SCOPE_UNREADABLE_WHOLE_TREE
    assert 'before --command-args' in result['message']
    assert 'Re-run a build whose canonical and scope cover this change.' not in result['message']


# =============================================================================
# An unreadable scope's inability passes for a narrow change, and refuses a
# whole-tree one
# =============================================================================


def test_an_unreadable_row_blocks_a_whole_tree_change_and_names_the_inability(
    plan_context, monkeypatch, tmp_path
) -> None:
    """A row whose ``args`` carries no ``--command-args`` cannot certify a whole tree.

    ⛔ An unreadable row must NOT be read as whole-tree (which would manufacture
    the false-green) and must NOT be read as narrow (which would claim a blast
    radius nobody measured). It is an absence of knowledge, and an absence must
    not stand in for evidence exactly where the claim is widest: a whole-tree
    change is refused with the inability named, while a change that needs less
    still passes on the same row
    (``test_an_unreadable_row_still_passes_a_change_that_does_not_need_whole_tree``).
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    _stub_required(monkeypatch, _required())
    result = _run(plan_context, monkeypatch, tmp_path, [_build_entry(args='run')], 'scope-unreadable')

    assert result['status'] == 'stale', result
    assert result['reason'] == crosscheck.REASON_SCOPE_UNREADABLE_WHOLE_TREE
    assert result['scope_cross_check'] == crosscheck.UNDETERMINED
    assert result['missing_analyses'] == [], 'a row nobody read names no missing analysis'


def test_an_underivable_requirement_passes_and_names_the_inability(plan_context, monkeypatch, tmp_path) -> None:
    """An unresolvable footprint is an inability, never an empty requirement.

    Rendering it as "the change requires nothing" would make every row cover it
    — re-opening the exact false-green this dimension closes — so the consumer
    returns ``None`` and the check reports ``undetermined`` instead.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    _stub_required(monkeypatch, None, reason=crosscheck.REASON_REQUIRED_COVERAGE_UNKNOWN)
    result = _run(
        plan_context,
        monkeypatch,
        tmp_path,
        [_build_entry(args=_args_for('compile'))],
        'scope-underivable',
    )

    assert result['status'] == 'fresh', result
    assert result['scope_cross_check'] == crosscheck.UNDETERMINED
    assert result['scope_cross_check_reason'] == crosscheck.REASON_REQUIRED_COVERAGE_UNKNOWN


def test_a_canonical_outside_the_vocabulary_is_undetermined_not_refuted(
    monkeypatch,
) -> None:
    """``CANONICAL_ANALYSES`` is PARTIAL by design, so a miss means unknown.

    ``clean`` and friends are deliberately unmapped because no analysis set
    honestly describes them. Treating an unmapped canonical as "performs nothing"
    would convert that documented partiality into a refusal.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    outcome = crosscheck.cross_check_candidates(
        [_build_entry(args=_args_for('clean'))], '/nonexistent-project-dir', _required()
    )

    assert outcome['scope_verdict'] == crosscheck.UNDETERMINED, outcome
    assert outcome['scope_reason'] == crosscheck.REASON_SCOPE_UNREADABLE
    assert outcome['contributing'] == [0]


# =============================================================================
# The two pure derivations the dimension rests on
# =============================================================================


@pytest.mark.parametrize(
    ('args', 'expected'),
    [
        ('run', None),
        ('run --plan-id p', None),
        ('run --command-args', None),
        ('run --command-args --timeout 900', None),
        ('run --command-args verify', ('verify', ())),
        # An EXECUTOR flag after the payload is not scope: the joined argv cannot
        # say whether it sat inside the quoted command or after it. The row is
        # therefore unreadable, which at the gate blocks a whole-tree change and
        # passes a change that needs less.
        ('run --command-args verify --timeout 900', None),
        ('run --command-args=verify', ('verify', ())),
        ('run --command-args verify plan-marshall', ('verify', ('plan-marshall',))),
        ('run --command-args=verify plan-marshall', ('verify', ('plan-marshall',))),
        # A KNOWN scope-bearing flag carries the module set instead of dropping it.
        ('run --command-args module-tests -pl mod-a', ('module-tests', ('mod-a',))),
        ('run --command-args module-tests --projects mod-a,mod-b', ('module-tests', ('mod-a', 'mod-b'))),
        ('run --command-args module-tests -pl=mod-a', ('module-tests', ('mod-a',))),
        ('run --command-args verify plan-marshall -pl mod-a', ('verify', ('plan-marshall', 'mod-a'))),
        # The KNOWN non-narrowing companion maven emits beside ``-pl`` is ignored,
        # so the resolved module row stays scoped instead of unreadable.
        ('run --command-args package -pl consumer -am', ('package', ('consumer',))),
        ('run --command-args package -pl consumer --also-make', ('package', ('consumer',))),
        # A neutral companion with NO scope of any kind is not a whole-tree claim.
        ('run --command-args package -am', None),
        ('run --command-args package --also-make', None),
        # An UNKNOWN flag is neither whole-tree nor a scope: it is unreadable.
        ('run --command-args module-tests -k foo', None),
        # The executor's OWN flags, in the documented call shapes, land in the same
        # unquoted stream and are therefore indistinguishable from the payload's.
        ('run --command-args verify --format json', None),
        ('run --command-args verify --mode errors --format json', None),
        ('run --command-args verify -Ppre-commit -pl core-api', None),
        ('run --command-args module-tests -pl', None),
        ('run --command-args module-tests -pl=,', None),
    ],
)
def test_parse_row_scope_never_reads_an_unreadable_row_as_whole_tree(args, expected) -> None:
    """``None`` and an empty scope tuple are different answers, never interchangeable.

    An empty ``scope_tokens`` ASSERTS whole-tree — the widest coverage claim
    available — so every shape that carries no readable ``--command-args`` must
    return ``None`` instead. Both argparse spellings are accepted because the
    ledger stamps whichever the caller used.

    A trailing flag is ambiguous in the unquoted ledger argv — it could have sat
    inside the quoted command (narrowing the build) or after it — so every flag
    that is not a known scope-bearing one makes the row unreadable rather than
    letting it read as whole-tree.
    """
    parsed = crosscheck.parse_row_scope(_build_entry(args=args))

    if expected is None:
        assert parsed is None
    else:
        assert parsed is not None
        assert (parsed.canonical, parsed.scope_tokens) == expected


def test_parse_row_scope_rejects_a_row_whose_args_is_not_a_string() -> None:
    """An absent or non-string ``args`` is unreadable, not an empty command line."""
    assert crosscheck.parse_row_scope({'kind': 'build'}) is None
    assert crosscheck.parse_row_scope({'kind': 'build', 'args': None}) is None
    assert crosscheck.parse_row_scope({'kind': 'build', 'args': ['run']}) is None


def test_required_coverage_is_derived_from_the_footprint_not_fixed() -> None:
    """What the change needs varies with the change — the non-inverting property.

    A gate that demanded a whole-tree ``verify`` of every footprint would be the
    mirror-image false signal, so the requirement is derived: the test dimension
    for any non-empty footprint (bundle markdown is a build input here), the
    type-check dimensions only for a source-bearing one, and nothing at all for
    an empty footprint.
    """
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason

    empty = crosscheck.required_coverage([], (), False, vocabulary)
    docs_only = crosscheck.required_coverage(
        ['marketplace/bundles/plan-marshall/skills/manage-tasks/SKILL.md'],
        ('plan-marshall',),
        False,
        vocabulary,
    )
    with_source = crosscheck.required_coverage(
        ['marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/x.py'],
        ('plan-marshall',),
        True,
        vocabulary,
    )

    assert empty.analyses == frozenset()
    assert empty.whole_tree is False
    assert docs_only.analyses == frozenset({vocabulary.test})
    assert docs_only.whole_tree is False
    assert docs_only.modules == frozenset({'plan-marshall'})
    assert with_source.analyses == frozenset({vocabulary.compile, vocabulary.lint, vocabulary.test})
    # ``divergence_possible`` is taken verbatim — this dimension does not re-derive it.
    assert with_source.whole_tree is True


# =============================================================================
# A narrowing expressed as a flag inside ``--command-args``
# =============================================================================
#
# ``parse_row_scope`` collects scope at a flag after the canonical command, so a
# Maven row stamped ``--command-args module-tests -pl mod-a`` reads as scope
# ``mod-a`` rather than as no scope at all — which the coverage dimension reads as
# whole-tree, the false-green direction. These three cases are the refusal, its
# unknown-flag sibling, and the matched control.


def test_a_scope_bearing_flag_narrows_the_row_and_is_refused_for_a_whole_tree_change(monkeypatch) -> None:
    """(a) ``-pl mod-a`` is the row's scope, so a whole-tree change is not covered."""
    _stub_expected(monkeypatch, {_PYPROJECT})
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    row = _build_entry(args=_args_for('module-tests -pl mod-a'), outcome=_outcome_for(120))

    parsed = crosscheck.parse_row_scope(row)
    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == ('module-tests', ('mod-a',))

    outcome = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses={vocabulary.test}, whole_tree=True),
    )

    assert outcome['scope_verdict'] == crosscheck.NARROW, outcome
    assert outcome['contributing'] == []
    assert outcome['row_scopes'] == ['module-tests mod-a: ' + crosscheck.ROW_SCOPE_TOO_NARROW]


def test_an_unknown_flag_contributes_no_coverage_and_is_never_labelled_whole_tree(monkeypatch) -> None:
    """(b) ``-k foo`` is not a known scope flag: the row is unreadable, not whole-tree.

    An unreadable row is refused for a whole-tree change, because it cannot show
    the coverage that change needs. The inversion is deliberate: this case used to
    assert that the row passes with nothing credited to it, which is exactly the
    pass a narrow row with a trailing executor flag was getting.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    row = _build_entry(args=_args_for('module-tests -k foo'), outcome=_outcome_for(120))

    assert crosscheck.parse_row_scope(row) is None

    outcome = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses={vocabulary.test}, whole_tree=True),
    )

    assert outcome['scope_verdict'] == crosscheck.UNDETERMINED, outcome
    assert outcome['scope_reason'] == crosscheck.REASON_SCOPE_UNREADABLE
    # Nothing is credited to the row: "could not read" is not "covered it".
    assert outcome['contributing'] == []
    assert outcome['contributing_analyses'] == []
    assert outcome['joint_reason'] == crosscheck.REASON_SCOPE_UNREADABLE_WHOLE_TREE
    assert outcome['row_scopes'] == ['unreadable: ' + crosscheck.ROW_ARGS_UNREADABLE]


def test_the_matched_control_row_with_no_scope_is_still_whole_tree_and_adequate(monkeypatch) -> None:
    """(c) MATCHED CONTROL: ``module-tests`` with no scope tokens is genuinely whole-tree."""
    _stub_expected(monkeypatch, {_PYPROJECT})
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    row = _build_entry(args=_args_for('module-tests'), outcome=_outcome_for(19007))

    parsed = crosscheck.parse_row_scope(row)
    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == ('module-tests', ())

    outcome = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses={vocabulary.test}, whole_tree=True),
    )

    assert outcome['scope_verdict'] == crosscheck.COVERED, outcome
    assert outcome['contributing'] == [0]
    assert outcome['contributing_analyses'] == [[vocabulary.test]]
    assert outcome['row_scopes'] == ['module-tests: ' + crosscheck.COVERED]


def test_the_scope_flag_registry_names_the_flags_each_build_tool_carries() -> None:
    """The registry is explicit, so a flag cannot become "scope" by accident.

    Maven's ``-pl`` / ``--projects`` is the minimum the plan names; npm's
    ``--workspace`` selects the same blast radius. The neutral set holds only
    flags that provably cannot narrow. Asserting both exact sets keeps an
    accidental addition — a pytest ``-p`` plugin flag, a test filter, a verbosity
    flag — from being read as a module scope, and keeps the neutral set from
    growing into a hole.
    """
    assert crosscheck._SCOPE_FLAGS == {
        '-pl': 1,
        '--projects': 1,
        '--workspace': 1,
    }
    assert crosscheck._SCOPE_NEUTRAL_FLAGS == frozenset({'-am', '--also-make'})


def test_the_executor_run_flag_registry_names_the_flags_after_the_payload() -> None:
    """The hint's flag set is derived from the parsers, so parser drift fails here.

    The set is every flag the ``run`` subparser accepts after the payload: the
    shared declaration plus the tool-local extras npm and pyproject declare.
    ``--command-args`` is excluded because it is the marker the payload is read
    FROM, and argparse's own ``-h`` / ``--help`` pair because it is declared by the
    parser, not by the subcommand.

    The expected option-to-arity map is DERIVED from the actual parser
    declarations — shared, plus each tool's ``extra_args_fn`` — rather than
    compared against a second literal copy, so a flag that is added, removed or
    given another arity fails this test instead of leaving the remedy quietly
    wrong. The non-vacuity guard keeps an empty derivation from passing.
    """
    import argparse

    import _build_cli
    import npm
    import pyproject_build

    def declared(extra_args_fn) -> dict[str, int]:
        root = argparse.ArgumentParser()
        run_parser = _build_cli.add_run_subparser(root.add_subparsers(), extra_args_fn=extra_args_fn)
        mapping: dict[str, int] = {}
        for action in run_parser._actions:
            for option in action.option_strings:
                if option in {'--command-args', '-h', '--help'}:
                    continue
                # ``nargs is None`` is argparse's "exactly one value" and 0 is a
                # switch; anything else (``?``, ``*``, ``+``, a larger count) is an
                # arity this reader does not model, so the test refuses rather than
                # guessing.
                assert action.nargs in (None, 0, 1), (option, action.nargs)
                mapping[option] = 1 if action.nargs is None else action.nargs
        return mapping

    derived = declared(None)
    derived.update(declared(npm._npm_extra_args))
    derived.update(declared(pyproject_build._pyproject_extra_args))

    assert derived, 'the derivation must not be vacuous'
    assert crosscheck._EXECUTOR_RUN_FLAGS == derived


def test_a_single_task_gradle_submodule_row_reads_as_a_narrow_scoped_row(monkeypatch) -> None:
    """A lone ``:core:test`` is a SCOPED row of ``core``, not a whole-tree claim.

    A subproject task names the subproject whether it is dispatched alone or with
    its companions: the discoverer builds every task as ``:{module}:{task}``, so the
    head token is the canonical and the path derived from the task token is the
    scope — exactly as for the two-task shape. Its blast radius is therefore the
    subproject it names, which is why the whole-tree joint selection cannot admit a
    run that built one subproject.
    """
    _stub_expected(monkeypatch, {_GRADLE})
    row = _build_entry(notation=_GRADLE, args=_args_for(':core:test'), outcome=_outcome_for(120))

    parsed = crosscheck.parse_row_scope(row)
    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == (':core:test', ('core',))

    outcome = crosscheck.cross_check_candidates([row], '/nonexistent-project-dir', _required())

    assert outcome['scope_verdict'] == crosscheck.NARROW
    assert outcome['joint_reason'] == crosscheck.REASON_SCOPE_NARROW
    assert outcome['row_scopes'] == [f':core:test core: {crosscheck.ROW_SCOPE_TOO_NARROW}']

    # ... and it is ADEQUATE for a change confined to that same subproject, which
    # is the reading the scope exists for.
    own_module = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(whole_tree=False, modules={'core'}),
    )
    assert own_module['scope_verdict'] != crosscheck.NARROW, own_module
    assert own_module['contributing'] == [0], own_module


def test_a_root_project_task_names_no_subproject(monkeypatch) -> None:
    """A ``:``-prefixed task with no INNER colon is a root task, never a module.

    The stripped path of ``:test`` is the task itself, so deriving a subproject from
    it credited the row with a blast radius nobody built — a change confined to a
    module named ``test`` would have been judged covered — and refused a whole-tree
    change on a name that names nothing. It contributes no module, so a lone one
    leaves the row unreadable rather than whole-tree.
    """
    _stub_expected(monkeypatch, {_GRADLE})
    row = _build_entry(notation=_GRADLE, args=_args_for(':test'), outcome=_outcome_for(120))

    assert crosscheck.parse_row_scope(row) is None


def test_a_payload_that_derives_no_subproject_is_unreadable_not_whole_tree(monkeypatch) -> None:
    """``: :`` carries no subproject path, so the row is unreadable, never whole-tree.

    The derivation is what makes a lone task row narrow; when it produces nothing,
    the second fail-open of this function is to read the empty scope as "the whole
    tree". An unreadable row is the fail-closed answer.
    """
    _stub_expected(monkeypatch, {_GRADLE})
    row = _build_entry(notation=_GRADLE, args=_args_for(': :'), outcome=_outcome_for(120))

    assert crosscheck.parse_row_scope(row) is None


def test_a_multi_task_gradle_submodule_row_reads_as_a_narrow_scoped_row(monkeypatch) -> None:
    """``:core:test :core:jacocoTestReport`` is a coverage run of ``core`` alone, so it stays narrow.

    The submodule tasks name one subproject, so the row is a scoped row — not a
    whole-tree one, and not an unreadable one.
    """
    _stub_expected(monkeypatch, {_GRADLE})
    row = _build_entry(
        notation=_GRADLE,
        args=_args_for(':core:test :core:jacocoTestReport'),
        outcome=_outcome_for(120),
    )

    parsed = crosscheck.parse_row_scope(row)
    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == (':core:test', ('core',))

    outcome = crosscheck.cross_check_candidates([row], '/nonexistent-project-dir', _required())

    assert outcome['scope_verdict'] == crosscheck.NARROW
    assert outcome['joint_reason'] == crosscheck.REASON_SCOPE_NARROW

    # The derived subproject path makes the row adequate for a change of ITS OWN module,
    # so it is no longer "narrow against everything".
    own_module = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(whole_tree=False, modules={'core'}),
    )
    assert own_module['scope_verdict'] != crosscheck.NARROW, own_module
    assert crosscheck.ROW_SCOPE_TOO_NARROW not in own_module['row_scopes']


def _whole_tree_submodule_ledger() -> list[dict]:
    """A root ``build`` row beside a single-task ``:core:test`` row, at one sha."""
    return [
        _build_entry(notation=_GRADLE, args=_args_for('build'), outcome=_outcome_for(120)),
        _build_entry(notation=_GRADLE, args=_args_for(':core:test'), outcome=_outcome_for(120)),
    ]


def test_the_freshness_gate_over_a_lone_submodule_row_is_stale_narrow(plan_context, monkeypatch, tmp_path) -> None:
    """The gate over a ledger whose ONLY same-sha row is ``:core:test`` is refused.

    The Done-when names this exact combination: one narrow row, no companion, a
    whole-tree change. The gate delegates the reason to the cross-check, so the
    case is pinned at the gate to show the delegation cannot quietly drop it.
    """
    _stub_expected(monkeypatch, {_GRADLE})
    _stub_required(monkeypatch, _required())
    rows = [_build_entry(notation=_GRADLE, args=_args_for(':core:test'), outcome=_outcome_for(120))]

    result = _run(plan_context, monkeypatch, tmp_path, rows, 'probe-gradle-lone')

    assert result['status'] == 'stale', result
    assert result['reason'] == crosscheck.REASON_SCOPE_NARROW, result


def test_a_root_and_a_single_submodule_row_are_refused_for_a_whole_tree_change(monkeypatch) -> None:
    """A root row beside a lone submodule row: the set is refused as NARROW.

    A lone ``:core:test`` row asserts the blunt fact "one subproject was built", so
    a whole-tree change cannot rest on it — and a set carrying any narrow row is
    refused as narrow rather than credited for the rows beside it.
    """
    _stub_expected(monkeypatch, {_GRADLE})
    rows = _whole_tree_submodule_ledger()

    outcome = crosscheck.cross_check_candidates(rows, '/nonexistent-project-dir', _required())

    assert outcome['joint_reason'] == crosscheck.REASON_SCOPE_NARROW
    assert outcome['contributing'] == []


def test_a_rerun_that_appends_another_root_row_leaves_the_verdict_unchanged(monkeypatch) -> None:
    """A re-run appends a fresh root ``build`` row; the verdict must not flip."""
    _stub_expected(monkeypatch, {_GRADLE})
    rows = _whole_tree_submodule_ledger()
    first = crosscheck.cross_check_candidates(rows, '/nonexistent-project-dir', _required())

    rerun = [*rows, _build_entry(notation=_GRADLE, args=_args_for('build'), outcome=_outcome_for(120))]
    again = crosscheck.cross_check_candidates(rerun, '/nonexistent-project-dir', _required())

    for key in ('verdict', 'scope_verdict', 'scope_reason', 'joint_reason', 'contributing', 'missing_analyses'):
        assert again[key] == first[key], (key, first, again)


def test_the_freshness_gate_over_the_submodule_ledger_is_stale_narrow(plan_context, monkeypatch, tmp_path) -> None:
    """The gate over the same ledger is stale, and names the narrow scope."""
    _stub_expected(monkeypatch, {_GRADLE})
    _stub_required(monkeypatch, _required())

    result = _run(plan_context, monkeypatch, tmp_path, _whole_tree_submodule_ledger(), 'scope-gradle-submodule')

    assert result['status'] == 'stale', result
    assert result['reason'] == crosscheck.REASON_SCOPE_NARROW, result


def test_a_resolved_maven_module_row_is_read_as_a_narrow_scope() -> None:
    """A resolver-shaped Maven module row is scoped, not whole-tree.

    ``_maven_cmd_discover`` emits the module in a flag after the canonical goal —
    ``package -pl {module} -am`` for a reactor-test-artifact consumer, and
    ``test -pl {module} -am`` otherwise (``_maven_cmd_discover.py`` L917,
    L940-943). This case pins the parser against that shape; the fixture-resolved
    executable itself is recorded in the PR body (``test_cmd_resolve`` resolves the
    ``reactor-test-artifact-project`` consumer to
    ``... run --command-args "package -pl consumer -am"``).
    """
    row = _build_entry(args=_args_for('package -pl consumer -am'), outcome=_outcome_for(120))

    parsed = crosscheck.parse_row_scope(row)

    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == ('package', ('consumer',))
    assert crosscheck._scope_adequate(parsed, _required(whole_tree=True)) is False


# =============================================================================
# An unreadable row is an inability, and an inability is not a coverage credit
# =============================================================================
#
# The executor's own flags sit in the same unquoted ``args`` token stream as the
# payload's, so a row carrying one after the canonical command cannot be read for
# scope. Reading that as a pass would let a narrow row — ``verify plan-marshall
# --format json`` — certify a whole-tree change. The decision: an unreadable row
# BLOCKS a change that needs whole-tree coverage and still passes a change that
# does not, because only the former claims more than the row can show.


def test_a_whole_tree_change_is_not_certified_by_an_unreadable_row(monkeypatch):
    """A narrow row whose trailing executor flag hides its scope does not pass."""
    _stub_expected(monkeypatch, {_PYPROJECT})
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    row = _build_entry(args=_args_for('verify plan-marshall --format json'), outcome=_outcome_for(19007))

    assert crosscheck.parse_row_scope(row) is None

    outcome = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses={vocabulary.test}, whole_tree=True),
    )

    assert outcome['contributing'] == []
    assert outcome['scope_verdict'] == crosscheck.UNDETERMINED
    assert outcome['joint_reason'] == crosscheck.REASON_SCOPE_UNREADABLE_WHOLE_TREE
    assert outcome['missing_analyses'] == [], 'nothing is known to be missing about a row nobody read'


def test_the_documented_profile_and_module_row_is_unreadable_and_blocks_a_whole_tree_change(monkeypatch):
    """``verify -Ppre-commit -pl core-api`` cannot be placed, so it fails closed.

    The flag sequence may narrow the run (``-pl core-api``) or may not, and the
    ledger keeps no record of where the payload's quoting ended — so the row is an
    inability. An inability blocks a change that needs whole-tree coverage, which
    is the direction this gate must never guess in.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    row = _build_entry(args=_args_for('verify -Ppre-commit -pl core-api'), outcome=_outcome_for(19007))

    assert crosscheck.parse_row_scope(row) is None

    outcome = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses={vocabulary.test}, whole_tree=True),
    )

    assert outcome['contributing'] == []
    assert outcome['joint_reason'] == crosscheck.REASON_SCOPE_UNREADABLE_WHOLE_TREE


def test_an_unreadable_row_still_passes_a_change_that_does_not_need_whole_tree(monkeypatch):
    """MATCHED CONTROL: the narrower change keeps the recorded inability."""
    _stub_expected(monkeypatch, {_PYPROJECT})
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    row = _build_entry(args=_args_for('verify plan-marshall --format json'), outcome=_outcome_for(19007))

    outcome = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses={vocabulary.test}, whole_tree=False, modules={'plan-marshall'}),
    )

    assert outcome['contributing'] == [0], 'an inability must not become a refusal for a narrow change'
    assert outcome['contributing_analyses'] == [[]]
    assert outcome['scope_verdict'] == crosscheck.UNDETERMINED
    assert outcome['joint_reason'] is None


@pytest.mark.parametrize(
    ('command_args', 'canonical'),
    [
        ('verify -pl core-api -am', 'verify'),
        ('package -pl core-api -am', 'package'),
        ('test -pl core-api -am', 'test'),
    ],
    ids=['verify-narrow', 'package-canonical-unknown', 'test-canonical-unknown'],
)
def test_each_resolved_maven_row_shape_is_refused_by_its_recorded_scope(monkeypatch, command_args, canonical):
    """Every module row ``_maven_cmd_discover`` emits is scoped, and refutes.

    ``verify`` is in the analysis vocabulary while ``package`` and ``test`` are
    outside it by design (the vocabulary maps what an analysis examines, and
    neither maps). All three record exactly one module for a whole-tree change, so
    the scope refutes them before the canonical is consulted — the documented
    partiality of the vocabulary cannot turn a measured one-module build into a
    coverage credit.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    row = _build_entry(args=_args_for(command_args), outcome=_outcome_for(19007))

    outcome = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses={vocabulary.test}, whole_tree=True),
    )

    assert outcome['scope_verdict'] == crosscheck.NARROW, outcome
    assert outcome['contributing'] == [], outcome
    assert outcome['row_scopes'] == [f'{canonical} core-api: ' + crosscheck.ROW_SCOPE_TOO_NARROW]


def test_the_control_row_with_no_extra_flag_is_still_whole_tree_and_adequate(monkeypatch):
    """CONTROL: ``verify`` with nothing after it reads as whole-tree and covers."""
    _stub_expected(monkeypatch, {_PYPROJECT})
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    row = _build_entry(args=_args_for('verify'), outcome=_outcome_for(19007))

    outcome = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses={vocabulary.test}, whole_tree=True),
    )

    assert outcome['scope_verdict'] == crosscheck.COVERED, outcome
    assert outcome['contributing'] == [0]


def test_a_broken_vocabulary_stays_visible_beside_an_unreadable_row(monkeypatch):
    """A deployment fault is never relabelled as a property of the rows.

    ``analysis_vocabulary_unimportable`` says THIS CHECK IS BROKEN. The whole-tree
    refusal is about rows nobody could place, so when the vocabulary itself could
    not be loaded the loud token must survive — the row is unreadable either way,
    and blaming it would hide a broken deployment behind an ordinary refusal.
    """
    _stub_expected(monkeypatch, {_PYPROJECT})
    monkeypatch.setattr(
        crosscheck,
        'load_analysis_vocabulary',
        lambda: (None, crosscheck.REASON_VOCABULARY_UNIMPORTABLE),
    )
    row = _build_entry(args=_args_for('verify plan-marshall --format json'), outcome=_outcome_for(19007))
    # Built literally: ``_required()`` loads the vocabulary this case has just
    # broken, and the requirement is an input to the check, not its subject.
    required = crosscheck.RequiredCoverage(analyses=frozenset({'test'}), whole_tree=True, modules=frozenset())

    outcome = crosscheck.cross_check_candidates([row], '/nonexistent-project-dir', required)

    assert outcome['scope_verdict'] == crosscheck.UNDETERMINED
    assert outcome['scope_reason'] == crosscheck.REASON_VOCABULARY_UNIMPORTABLE
    assert outcome['joint_reason'] is None, 'the broken-check token must stay the stated reason'


# =============================================================================
# Positional tokens are module scope only for the tool whose positionals are
# modules
# =============================================================================
#
# The npm, Maven and Gradle discoverers emit tool-native goals, tasks and script
# names after the canonical — ``run test``, ``clean install``,
# ``spotlessCheck check``. Reading those as a module scope turned a whole-tree
# change into ``build_scope_narrow`` where it used to be an unmapped canonical,
# an inability that passed. The reader therefore keys the positional reading on
# the row's own ``notation``, the only field that says what its positionals mean.

_GOAL_POSITIONAL_ROWS = [
    (_NPM, 'run test', 'run'),
    (_MAVEN, 'clean install', 'clean'),
    (_GRADLE, 'spotlessCheck check', 'spotlessCheck'),
    (_GRADLE, 'test jacocoTestReport', 'test'),
]


@pytest.mark.parametrize(('notation', 'command_args', 'canonical'), _GOAL_POSITIONAL_ROWS)
def test_a_goal_positional_row_is_undetermined_rather_than_narrow(
    monkeypatch, notation, command_args, canonical
) -> None:
    """A tool-native goal is not a module, so the row cannot narrow the change.

    The goal-positional tools must not read as unreadable either: an unreadable
    row refuses every whole-tree change, which is the same false red by another
    route. The row is readable, names its canonical, and that canonical is
    outside the vocabulary — an INABILITY that passes with its reason recorded.
    """
    _stub_expected(monkeypatch, {notation})

    row = _build_entry(notation=notation, args=_args_for(command_args))
    outcome = crosscheck.cross_check_candidates([row], '/nonexistent-project-dir', _required())

    assert outcome['scope_verdict'] == crosscheck.UNDETERMINED, outcome
    assert outcome['scope_reason'] == crosscheck.REASON_SCOPE_UNREADABLE
    assert outcome['contributing'] == [0], outcome
    assert outcome['joint_reason'] is None, outcome
    assert outcome['row_scopes'] == [f'{canonical}: {crosscheck.ROW_CANONICAL_UNKNOWN}'], outcome


def test_the_npm_goal_row_parses_to_its_canonical_with_no_scope() -> None:
    """``run test`` is a GOAL and its task, not a canonical and a module."""
    parsed = crosscheck.parse_row_scope(_build_entry(notation=_NPM, args=_args_for('run test')))

    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == ('run', ())


def test_parse_row_scope_reads_an_npm_workspace_row_as_scoped() -> None:
    """npm's ``--workspace`` is its module selector, so it IS the row's scope."""
    parsed = crosscheck.parse_row_scope(_build_entry(notation=_NPM, args='run --command-args test --workspace=pkg-a'))

    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == ('test', ('pkg-a',))


def test_two_positional_tokens_under_an_unknown_notation_are_unreadable() -> None:
    """The reader cannot tell a module from a goal, so it refuses to guess."""
    assert crosscheck.parse_row_scope(_build_entry(notation=None, args=_args_for('run test'))) is None
    assert (
        crosscheck.parse_row_scope(
            _build_entry(notation='plan-marshall:build-unknown:tool', args=_args_for('run test'))
        )
        is None
    )


def test_an_npm_workspace_row_still_narrows_by_its_workspace_selector(monkeypatch) -> None:
    """MATCHED CONTROL: the module flag still names the one module the row built.

    Held fixed and varied only by what the change needs, exactly as the
    pyproject pair above does for positional scope.
    """
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    _stub_expected(monkeypatch, {_NPM})
    row = _build_entry(notation=_NPM, args=_args_for('run test --workspace=pkg-a'), outcome=_outcome_for(120))
    test_only = {vocabulary.test}

    whole_tree = crosscheck.cross_check_candidates(
        [row], '/nonexistent-project-dir', _required(analyses=test_only, whole_tree=True)
    )
    other_module = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses=test_only, whole_tree=False, modules={'pkg-b'}),
    )
    own_module = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses=test_only, whole_tree=False, modules={'pkg-a'}),
    )

    assert whole_tree['scope_verdict'] == crosscheck.NARROW, whole_tree
    assert other_module['scope_verdict'] == crosscheck.NARROW, other_module
    assert own_module['scope_verdict'] == crosscheck.UNDETERMINED, own_module
    assert own_module['contributing'] == [0], own_module


def test_an_npm_colon_script_name_keeps_its_workspace_scope(monkeypatch) -> None:
    """An npm script may start with a colon; that is a name, not a project path.

    The ``:module:`` guard is Gradle's shape. Applying it to npm would discard the
    row's real scope and turn a correctly refused change into an inability.
    """
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    _stub_expected(monkeypatch, {_NPM})
    row = _build_entry(notation=_NPM, args=_args_for('run :check --workspace=pkg-a'), outcome=_outcome_for(120))
    test_only = {vocabulary.test}

    parsed = crosscheck.parse_row_scope(row)
    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == ('run', ('pkg-a',))

    other_module = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses=test_only, whole_tree=False, modules={'pkg-b'}),
    )
    own_module = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses=test_only, whole_tree=False, modules={'pkg-a'}),
    )

    assert other_module['scope_verdict'] == crosscheck.NARROW, other_module
    assert own_module['scope_verdict'] == crosscheck.UNDETERMINED, own_module


def test_a_maven_goal_row_with_a_module_flag_is_narrow(monkeypatch) -> None:
    """``clean install -pl core-api -am`` built one module, whatever the goals say.

    The module comes from the flag, so the dropped goals leave the refusal exactly
    where it was for a Maven row that really was scoped.
    """
    vocabulary, reason = crosscheck.load_analysis_vocabulary()
    assert vocabulary is not None, reason
    _stub_expected(monkeypatch, {_MAVEN})
    row = _build_entry(notation=_MAVEN, args=_args_for('clean install -pl core-api -am'), outcome=_outcome_for(120))

    outcome = crosscheck.cross_check_candidates(
        [row],
        '/nonexistent-project-dir',
        _required(analyses={vocabulary.test}, whole_tree=True),
    )

    assert outcome['scope_verdict'] == crosscheck.NARROW, outcome
    assert outcome['contributing'] == []
    assert outcome['row_scopes'] == ['clean core-api: ' + crosscheck.ROW_SCOPE_TOO_NARROW], outcome


def test_a_whole_tree_npm_goal_row_passes_the_gate_with_the_inability_recorded(
    plan_context, monkeypatch, tmp_path
) -> None:
    """Gate level: a bare npm ``run test`` row no longer refutes a whole-tree change.

    Against the unfixed reader this ledger returned ``stale`` /
    ``build_scope_narrow``. The goals are not scope, so the row is whole-tree,
    its canonical is outside the vocabulary, and the inability passes with its
    reason recorded on the decision record.
    """
    _stub_expected(monkeypatch, {_NPM})
    _stub_verdict(monkeypatch, {'decision': 'build'})

    result = _run_gate_over_rows(
        plan_context,
        monkeypatch,
        tmp_path,
        [_same_sha_row('run test', notation=_NPM)],
        required=_py_footprint_requirement(whole_tree=True),
        plan_id='scope-npm-goal-positional',
    )

    assert result['status'] == 'fresh', result
    assert result['scope_cross_check'] == crosscheck.UNDETERMINED
    assert result['scope_cross_check_reason'] == crosscheck.REASON_SCOPE_UNREADABLE
    assert result['row_scopes'] == ['run: ' + crosscheck.ROW_CANONICAL_UNKNOWN]


# =============================================================================
# The remedy hint fires only for a row an executor flag actually broke
# =============================================================================
#
# ``row_scope_remedy_hint`` used to return the legacy hint for EVERY legacy row
# with payload tokens that did not parse, telling the operator to move an
# executor flag that does not exist — ``module-tests -k foo`` has no such flag.
# The hint now requires that the unreadable tail really carries one of the
# ``run`` subparser's own flags and that removing it makes the payload parse.


@pytest.mark.parametrize(
    'args',
    [
        'run --command-args module-tests -k foo',
        'run --command-args package -am',
        'run --command-args module-tests -pl=,',
        'run --command-args ',
    ],
)
def test_a_legacy_row_with_no_executor_flag_after_the_payload_gets_no_remedy_hint(args) -> None:
    """The remedy must fit the row: none of these carries an executor flag to move."""
    assert crosscheck.row_scope_remedy_hint(_build_entry(args=args)) is None


def test_a_legacy_row_whose_executor_flag_explains_the_unreadability_keeps_the_hint() -> None:
    """MATCHED CONTROL: with one of the ``run`` flags present, the hint applies.

    ``--timeout 900`` is the executor's own flag, so moving it before
    ``--command-args`` is a remedy that actually makes this row readable.
    """
    row = _build_entry(args='run --command-args verify --timeout 900')

    assert crosscheck.row_scope_remedy_hint(row) == crosscheck.LEGACY_ROW_SCOPE_REMEDY


@pytest.mark.parametrize(
    ('tokens', 'payload'),
    [
        pytest.param(['verify', '--no-parallel'], ['verify'], id='switch-at-the-end'),
        pytest.param(['verify', '--no-parallel', 'mod-a'], ['verify', 'mod-a'], id='switch-before-a-scope'),
        pytest.param(['verify', '--timeout', 'mod-a'], ['verify'], id='control-flag-with-a-value'),
    ],
)
def test_a_switch_is_stripped_without_the_token_after_it(tokens, payload) -> None:
    """``--no-parallel`` takes no value, so what follows it still belongs to the payload."""
    assert crosscheck._payload_without_executor_run_flags(tokens) == payload


@pytest.mark.parametrize(
    ('args', 'tokens'),
    [
        ('run --command-args module-tests --env A=1 B=2', ['module-tests', '--env', 'A=1', 'B=2']),
        ('run --command-args module-tests --env=A=1 B=2', ['module-tests', '--env=A=1', 'B=2']),
    ],
)
def test_a_multi_token_env_value_is_stripped_with_its_flag(args, tokens) -> None:
    """``--env`` takes a space-separated list, so the join left residue behind.

    Both tokens belong to the flag, not to the payload: stripping only the first
    would leave ``B=2`` to be read as payload scope, and the remedy would then be
    aimed at a payload the row never had.
    """
    assert crosscheck._payload_without_executor_run_flags(tokens) == ['module-tests']
    assert crosscheck.row_scope_remedy_hint(_build_entry(args=args)) == crosscheck.LEGACY_ROW_SCOPE_REMEDY


@pytest.mark.parametrize('with_field', [True, False], ids=['with-command-args', 'without-command-args'])
@pytest.mark.parametrize(
    ('plain_value', 'masked_value'),
    [
        ('TOKEN=SECRET', 'TOKEN=***'),
        ('TOKEN=SECRET CI=true', 'TOKEN=*** CI=***'),
    ],
    ids=['one-pair', 'two-pairs'],
)
def test_a_masked_env_value_reads_like_the_plain_one(with_field, plain_value, masked_value) -> None:
    """The freshness reader gives the same answer for a masked row and its plain form."""
    plain_args = f'run --command-args verify --env {plain_value}'
    masked_args = f'run --command-args verify --env {masked_value}'
    if with_field:
        plain = crosscheck.parse_row_scope(_build_entry(args=plain_args, command_args='verify'))
        masked = crosscheck.parse_row_scope(_build_entry(args=masked_args, command_args='verify'))
    else:
        plain = crosscheck.parse_row_scope(_build_entry(args=plain_args))
        masked = crosscheck.parse_row_scope(_build_entry(args=masked_args))

    assert masked == plain
    if with_field:
        assert plain is not None
        assert (plain.canonical, plain.scope_tokens) == ('verify', ())
    else:
        assert plain is None and masked is None


def test_an_old_row_without_the_recorded_payload_still_reads() -> None:
    """The control: a legacy row carrying no --env option is still read."""
    parsed = crosscheck.parse_row_scope(_build_entry(args='run --command-args verify'))

    assert parsed is not None
    assert (parsed.canonical, parsed.scope_tokens) == ('verify', ())
