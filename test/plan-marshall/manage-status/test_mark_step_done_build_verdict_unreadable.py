# SPDX-License-Identifier: FSL-1.1-ALv2
"""Unreadable build rows, the degraded re-stamp read, and the shared rule's pins.

A ``kind=build`` row whose command arguments name no readable arm or scope is
UNREADABLE, and it is cleared only by a later READABLE success of the SAME ARM
that covers the WHOLE TREE — a narrower, different-arm or unknown-arm row never
clears it. The ordinary reader and the honest-degradation reader apply that one
rule, so a stray unreadable row is judged the same way in both. The cases live in
their own module so the long build-verdict module stays focused on the original
tie; each defect case carries its matched positive control where a control
applies.
"""

from pathlib import Path
from typing import Any

import _mark_step_done_fixtures as _fixtures
import pytest
from _mark_step_done_fixtures import (
    _args,
    _build_row,
    _make_plan,
    _real_head,
    _record_override_answer,
    _seed_build_rows,
    cmd_mark_step_done,
    read_status,
)

import conftest

_GATED_STEP = 'pre-push-quality-gate'
_MOVED_TREE_SHA = 'e' * 64
#: A gate canonical a build tool can flag, so the scope reader cannot parse it: the
#: row names no readable arm and no readable scope.
_UNREADABLE_GATE_ARGS = 'quality-gate --fix'
#: Maven records tool-native goals in ``command_args``; the reader drops them from the
#: scope, so they must survive in the row identity or ``clean test`` and ``clean
#: compile`` collapse into one observation.
_MAVEN = 'plan-marshall:build-maven:maven'


def _mark(plan_id: str, **overrides: Any):
    """Mark the build-gated step ``done`` with the arguments every case shares."""
    kwargs: dict[str, Any] = {'display_detail': 'gate green', 'head_at_completion': _real_head()}
    kwargs.update(overrides)
    return cmd_mark_step_done(_args(plan_id, '6-finalize', _GATED_STEP, 'done', **kwargs))


def _persisted_step(plan_id: str):
    metadata = read_status(plan_id).get('metadata') or {}
    phase_steps = metadata.get('phase_steps') or {}
    return (phase_steps.get('6-finalize') or {}).get(_GATED_STEP)


@pytest.mark.parametrize('outcome', ['done', 'skipped'])
def test_a_narrower_green_never_clears_an_unreadable_red(plan_context, monkeypatch, outcome):
    """The unreadable row could be the whole-tree gate, so a scoped green cannot clear it.

    The matched control runs in the same case: the same ledger with the trailing green
    replaced by a whole-tree gate success admits.
    """
    plan_id = f'mark-step-unreadable-narrow-{outcome}'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='error'),
            _build_row(plan_id, command_args='module-tests bundle-a'),
        ],
    )

    result = cmd_mark_step_done(
        _args(
            plan_id,
            '6-finalize',
            _GATED_STEP,
            outcome,
            display_detail='gate green',
            head_at_completion=_real_head(),
        )
    )

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None

    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='error'),
            # REWRITTEN (PLAN-LB-215 D5): the clearing row must be the SAME arm
            # (``quality-gate``), not ``verify``; another arm's whole-tree success
            # no longer supersedes an unreadable row.
            _build_row(plan_id, command_args='quality-gate'),
        ],
    )

    admitted = _mark(plan_id)

    assert admitted['status'] == 'success', admitted
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_a_different_arm_whole_tree_success_does_not_clear_an_unreadable_row(plan_context, monkeypatch):
    """Only a same-arm whole-tree success supersedes an unreadable row."""
    plan_id = 'mark-step-unreadable-different-arm'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='error'),
            _build_row(plan_id, command_args='verify'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None


def test_a_same_arm_whole_tree_success_clears_an_unreadable_row(plan_context, monkeypatch):
    """Control: the matching ``quality-gate`` whole-tree success admits the completion."""
    plan_id = 'mark-step-unreadable-same-arm'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='error'),
            _build_row(plan_id, command_args='quality-gate'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_every_row_unreadable_refuses(plan_context, monkeypatch):
    """When no row carries a readable arm or scope, the completion is refused."""
    plan_id = 'mark-step-unreadable-every-row'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='error'),
            _build_row(plan_id, command_args='module-tests --fix', status='error'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_no_gate_arm'
    assert _persisted_step(plan_id) is None


def test_the_degraded_reader_refuses_an_unreadable_row_with_a_different_arm_success(plan_context, monkeypatch):
    """The degraded shape changes which rows are evidence, never how they are judged.

    REWRITTEN (PLAN-LB-215 D5): the ledger holds no whole-tree gate row, so the
    per-bundle row is the gate's evidence. A stray unreadable row of the
    ``module-tests`` arm is NOT cleared by a later whole-tree success of another
    arm (``test-compile``) — the same-arm rule applies in the degraded shape too.
    The matched positive control below clears it with the same-arm success.
    """
    plan_id = 'mark-step-unreadable-degraded-stray-different-arm'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate bundle-a'),
            _build_row(plan_id, command_args='module-tests --fix', status='error'),
            _build_row(plan_id, command_args='test-compile'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None


def test_the_degraded_reader_clears_an_unreadable_row_with_a_same_arm_success(plan_context, monkeypatch):
    """Matched control: the SAME arm's whole-tree success clears the unreadable row."""
    plan_id = 'mark-step-unreadable-degraded-stray-same-arm'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate bundle-a'),
            _build_row(plan_id, command_args='module-tests --fix', status='error'),
            _build_row(plan_id, command_args='module-tests'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_an_unreadable_row_carrying_a_readable_success_is_not_a_failure(plan_context, monkeypatch):
    """An unreadable ARM beside a readable ``success`` vouches for its own row.

    In the degraded shape the row is still an observation of the tree, but the success
    is readable, so nothing about it conceals a failed build.
    """
    plan_id = 'mark-step-unreadable-degraded-success'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate bundle-a'),
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_the_degraded_restamp_refuses_an_earlier_scopes_red(plan_context, monkeypatch):
    """An earlier bundle's red is not hidden by a later bundle's green.

    Both rows are at the earlier tree, no whole-tree gate row exists, and the current
    tree holds none: the anchor move must read every bundle's newest row, not only the
    rows after the newest gate row.
    """
    plan_id = 'mark-step-unreadable-degraded-restamp'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate bundle-a', status='error'),
            _build_row(plan_id, command_args='quality-gate bundle-b', status='success'),
        ],
        current_sha=_MOVED_TREE_SHA,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_restamp_not_success'
    assert _persisted_step(plan_id)['display_detail'] == 'gate green'


def test_the_degraded_restamp_refuses_a_red_at_another_earlier_tree(plan_context, monkeypatch):
    """A bundle's red at one earlier tree is not cleared by another bundle's green at a second.

    The degraded shape reads every own row, so spreading the bundles across trees cannot
    hide one bundle's red behind another's green — the same facts first completion
    refuses at the red bundle's tree.
    """
    plan_id = 'mark-step-unreadable-degraded-restamp-cross-tree'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate bundle-a', status='error', worktree_sha='1' * 64),
            _build_row(plan_id, command_args='quality-gate bundle-b', status='success', worktree_sha='2' * 64),
        ],
        current_sha=_MOVED_TREE_SHA,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_restamp_not_success'


def test_the_whole_tree_restamp_reads_every_own_row(plan_context, monkeypatch):
    """REWRITTEN (PLAN-LB-215 D5): the re-stamp reads every own row, not only rows after the gate.

    With a whole-tree gate row present, the re-stamp reads EVERY own row, so a
    red narrower arm recorded before the gate row refuses the anchor move exactly
    as first completion refuses it. The old case pinned the narrower read set
    that hid that earlier red.
    """
    plan_id = 'mark-step-unreadable-whole-tree-restamp'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='module-tests', status='error'),
            _build_row(plan_id, command_args='quality-gate', status='success'),
        ],
        current_sha=_MOVED_TREE_SHA,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_restamp_not_success'
    assert _persisted_step(plan_id)['display_detail'] == 'gate green'


def test_an_unreadable_own_row_before_the_gate_refuses_the_restamp(plan_context, monkeypatch):
    """A row unreadable at the re-stamp, before the gate row, refuses the anchor move."""
    plan_id = 'mark-step-unreadable-restamp-before-gate'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='module-tests --fix', status='error'),
            _build_row(plan_id, command_args='quality-gate', status='success'),
        ],
        current_sha=_MOVED_TREE_SHA,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_restamp_unreadable'
    assert _persisted_step(plan_id)['display_detail'] == 'gate green'


def test_first_completion_and_the_restamp_refuse_the_same_ledger(plan_context, monkeypatch):
    """One predicate judges the same rows, whichever reader asks.

    First completion reads the rows at the current tree; the re-stamp reads the same
    rows once the tree has moved. Both refuse, and both name the same offending row.
    """
    restamp_plan = 'mark-step-unreadable-parity-restamp'
    first_plan = 'mark-step-unreadable-parity-first'
    _make_plan(restamp_plan)
    _make_plan(first_plan)
    _seed_build_rows(monkeypatch, [_build_row(restamp_plan)])
    assert _mark(restamp_plan)['status'] == 'success'

    ledger = [
        _build_row(restamp_plan, command_args='quality-gate bundle-a', status='error', log_file='.plan/temp/a.log'),
        _build_row(restamp_plan, command_args='quality-gate bundle-b', status='success'),
    ]
    _seed_build_rows(monkeypatch, ledger)
    first = _mark(first_plan)

    _seed_build_rows(monkeypatch, ledger, current_sha=_MOVED_TREE_SHA)
    restamp = _mark(restamp_plan, display_detail='gate green at the committed head')

    assert first['status'] == 'error', first
    assert first['error'] == 'build_verdict_not_success'
    assert restamp['status'] == 'error', restamp
    assert restamp['error'] == 'build_verdict_restamp_not_success'
    assert first['build_status'] == restamp['build_status'] == 'error'
    assert first['log_file'] == restamp['log_file'] == '.plan/temp/a.log'


def test_rows_of_different_goal_sets_do_not_supersede_each_other(plan_context, monkeypatch):
    """``clean test`` and ``clean compile`` share a canonical but observed different work.

    Both parse to ``clean`` with an empty scope, so the goals they ran are what tells
    them apart; without that, a compile-only success would clear a failed test run. The
    matched control runs in the same case: a rerun of the SAME goals supersedes the red.
    """
    plan_id = 'mark-step-unreadable-goal-sets'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean test', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean compile', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'

    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean test', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean test', status='success'),
        ],
    )

    admitted = _mark(plan_id)

    assert admitted['status'] == 'success', admitted


def test_the_unchanged_decision_is_delegated_to_the_shared_comparison(plan_context, monkeypatch):
    """``changed: false`` is decided by ``_completion_is_unchanged``, not a second copy.

    Forcing that one function to report a difference must turn an identical re-call
    into a re-fire; a field added to the function therefore changes both the unchanged
    path and the replay exception at once.
    """
    plan_id = 'mark-step-unreadable-shared-comparison'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    first = _mark(plan_id)
    assert first['status'] == 'success', first

    monkeypatch.setattr(_fixtures._mark_step, '_completion_is_unchanged', lambda *args, **kwargs: False)
    second = _mark(plan_id)

    assert second['status'] == 'success', second
    assert second['changed'] is True, 'the unchanged-entry decision did not consult the shared comparison'


def test_the_answer_helper_builds_its_namespace_with_the_real_parser(plan_context, monkeypatch):
    """The fixture drives ``halt answer`` through the script's own parser.

    A hand-built ``Namespace`` carries only the attributes its author remembered; the
    production parser's namespace carries every default the CLI applies.
    """
    plan_id = 'mark-step-unreadable-fixture-parser'
    _make_plan(plan_id)
    _record_override_answer(plan_id)
    calls: list[tuple] = []

    def _spy(*args, **kwargs):
        calls.append(args)
        return conftest.parse_ns(*args, **kwargs)

    monkeypatch.setattr(_fixtures, 'parse_ns', _spy, raising=False)

    assert _fixtures._answer_via_production(plan_id) is not None
    assert calls, 'the answer helper must build its namespace through the project parser'
    assert calls[0][:4] == ('plan-marshall', 'manage-status', 'manage-status.py', 'halt')


def test_the_tie_is_stated_once_and_the_others_link():
    """The owner states the rule once; the two restating documents link to it.

    A restated rule drifts from the owner silently, so the documents that describe the
    degraded completion and the re-anchor name the gate evidence rows and point at the
    owner instead of repeating its supersession rule.
    """
    repo_root = Path(__file__).parents[3]
    owner = (repo_root / 'marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md').read_text(encoding='utf-8')
    restating = [
        repo_root / 'marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md',
        repo_root / 'marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md',
    ]

    # REWRITTEN (PLAN-LB-215 D5): the owner's rule now names the SAME ARM a
    # whole-tree success must share to supersede an unreadable row.
    assert owner.count('only by a later READABLE success of the SAME ARM that covers the WHOLE TREE') == 1
    for doc in restating:
        text = doc.read_text(encoding='utf-8')
        assert 'gate evidence row' in text, f'{doc.name} no longer names the gate evidence rows it reads'
        assert 'manage-status/SKILL.md' in text, f'{doc.name} does not link to the owner'
        assert 'not superseded by a later row of the same arm and scope' not in text, (
            f'{doc.name} restates the supersession rule instead of linking to it'
        )
        assert 'newest whole-tree gate row is green' not in text, f'{doc.name} restates the re-anchor rule'


def test_a_plain_verify_success_does_not_clear_a_profile_specific_unreadable_row(plan_context, monkeypatch):
    """REWRITTEN (PLAN-LB-219 D7): a plain ``verify`` does NOT clear ``verify -Ppre-commit``.

    The previous assertion pinned token-level supersession by the first positional
    alone; the operator decided fail closed for this family (handle-open
    2026-12-16, proposal 1), so the arm now includes the profile and ``-D``
    arguments and only a success of the SAME whole arm clears the row. The paired
    control is in the test below.
    """
    plan_id = 'mark-step-unreadable-pl-scope-flag'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, command_args='-pl module-a verify -Ppre-commit', status='error'),
            _build_row(plan_id, command_args='verify'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None


def test_a_same_arm_profile_success_clears_the_profile_specific_unreadable_row(plan_context, monkeypatch):
    """Matched control: the SAME whole Maven arm (``verify -Ppre-commit``) clears the unreadable row."""
    plan_id = 'mark-step-unreadable-pl-scope-flag-control'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -Ppre-commit', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -Ppre-commit'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_a_different_profile_does_not_clear_an_unreadable_row(plan_context, monkeypatch):
    """A success of another profile is another arm and leaves the unreadable row standing."""
    plan_id = 'mark-step-unreadable-different-profile'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -Ppre-commit', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -Prelease'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'


def test_a_different_define_argument_does_not_clear_an_unreadable_row(plan_context, monkeypatch):
    """A success with a different ``-D`` argument is another arm and does not clear the row."""
    plan_id = 'mark-step-unreadable-different-define'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -DskipTests=true', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -DskipTests=false'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -DskipTests=true', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -DskipTests=true'),
        ],
    )
    admitted = _mark(plan_id)
    assert admitted['status'] == 'success', admitted
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_different_goals_with_the_same_profile_do_not_clear_an_unreadable_maven_row(plan_context, monkeypatch):
    """An unreadable ``clean test -Ppre-commit`` failure is not cleared by ``clean compile -Ppre-commit``."""
    plan_id = 'mark-step-unreadable-maven-goals-profile'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean test -Ppre-commit', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean compile -Ppre-commit', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None


def test_a_same_arm_define_success_clears_the_define_specific_unreadable_row(plan_context, monkeypatch):
    """A success of the SAME arm including its ``-D`` argument clears the unreadable row."""
    plan_id = 'mark-step-unreadable-same-define'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -DskipTests=true', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -DskipTests=true'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_repeated_define_arguments_keep_effective_order(plan_context, monkeypatch):
    """Reversed repeated ``-D`` assignments are a different arm and do not clear the failure."""
    plan_id = 'mark-step-unreadable-define-order'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(
                plan_id, notation=_MAVEN, command_args='verify -DskipTests=true -DskipTests=false', status='error'
            ),
            _build_row(
                plan_id, notation=_MAVEN, command_args='verify -DskipTests=false -DskipTests=true', status='success'
            ),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'


def test_a_gradle_module_scoped_run_with_a_profile_flag_does_not_clear(plan_context, monkeypatch):
    """A non-Maven row carrying ``-P`` never gains whole-tree coverage from the Maven exception."""
    plan_id = 'mark-step-unreadable-gradle-profile'
    _make_plan(plan_id)
    gradle = 'plan-marshall:build-gradle:gradle'
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=gradle, command_args=':core:test -Pfoo=bar', status='error'),
            _build_row(plan_id, notation=gradle, command_args=':core:test -Pfoo=bar', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'


def test_readable_row_supersession_is_not_affected_by_the_arm_widening(plan_context, monkeypatch):
    """Readable rows keep their same-identity supersession rule."""
    plan_id = 'mark-step-readable-unaffected'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, command_args='quality-gate'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_a_goal_difference_in_the_unreadable_arm_does_not_clear(plan_context, monkeypatch):
    """``clean test -Ppre-commit`` and ``clean compile -Ppre-commit`` are different arms."""
    plan_id = 'mark-step-unreadable-goal-difference'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean test -Ppre-commit', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean compile -Ppre-commit', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean test -Ppre-commit', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='clean test -Ppre-commit', status='success'),
        ],
    )
    admitted = _mark(plan_id)
    assert admitted['status'] == 'success', admitted


def test_a_maven_resume_option_spelled_with_equals_does_not_clear(plan_context, monkeypatch):
    """``--resume-from=module-a`` in both rows is a narrowed run, not whole-tree evidence."""
    plan_id = 'mark-step-unreadable-resume-equals'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(
                plan_id, notation=_MAVEN, command_args='verify -Ppre-commit --resume-from=module-a', status='error'
            ),
            _build_row(
                plan_id, notation=_MAVEN, command_args='verify -Ppre-commit --resume-from=module-a', status='success'
            ),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'


def test_a_maven_resume_option_in_the_clearing_row_does_not_clear(plan_context, monkeypatch):
    """A row carrying ``-rf module-a`` may cover only part of the reactor and cannot clear."""
    plan_id = 'mark-step-unreadable-resume-narrow'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -Ppre-commit', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -Ppre-commit -rf module-a', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'


def test_different_build_notation_with_the_same_args_does_not_clear(plan_context, monkeypatch):
    """A Gradle failure is not cleared by a Maven success carrying the same tokens."""
    plan_id = 'mark-step-unreadable-notation-diff'
    _make_plan(plan_id)
    gradle = 'plan-marshall:build-gradle:gradle'
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=gradle, command_args='test -Pfoo=bar', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='test -Pfoo=bar', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'


def test_alternate_pom_failure_is_not_cleared_by_a_root_success(plan_context, monkeypatch):
    """``-f standalone/pom.xml`` retains its identity in the unreadable arm signature."""
    plan_id = 'mark-step-unreadable-alternate-pom'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(
                plan_id,
                notation=_MAVEN,
                command_args='verify -f standalone/pom.xml -Ppre-commit',
                status='error',
            ),
            _build_row(plan_id, notation=_MAVEN, command_args='verify -Ppre-commit', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'


def test_scope_flag_row_arm_control_a_different_arm_does_not_clear(plan_context, monkeypatch):
    """Matched control: the same row is not cleared by a different whole-tree arm."""
    plan_id = 'mark-step-unreadable-pl-scope-flag-control'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='-pl module-a verify -Ppre-commit', status='error'),
            _build_row(plan_id, command_args='quality-gate'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None


def _routing_row(plan_id: str, route_args: str, *, status: str) -> dict:
    """A terminal-route ``kind=build`` row as ``_append_gate_build_row`` writes it.

    Those rows record ``args = '{command_args} [route={route}]'`` and carry NO
    ``command_args`` field; the re-stamp must still be able to read the arm and scope.
    """
    row = _build_row(plan_id, status=status, args=route_args, outcome={'route': 'in_process'})
    row.pop('command_args', None)
    return row


def test_a_failed_in_process_routing_row_is_cleared_by_a_same_arm_whole_tree_success(plan_context, monkeypatch):
    """Pre-field routing row: a later readable whole-tree success supersedes it."""
    plan_id = 'mark-step-routing-row-cleared'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _routing_row(plan_id, 'quality-gate [route=in_process]', status='error'),
            _build_row(plan_id, command_args='quality-gate'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_a_failed_routing_row_does_not_block_the_restamp_when_the_same_arm_recovered(plan_context, monkeypatch):
    """The re-stamp reads every own row; a superseded routing failure is not an open red."""
    plan_id = 'mark-step-routing-row-restamp-cleared'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    _seed_build_rows(
        monkeypatch,
        [
            _routing_row(plan_id, 'quality-gate [route=in_process]', status='error'),
            _build_row(plan_id, command_args='quality-gate'),
        ],
        current_sha=_MOVED_TREE_SHA,
    )

    result = _mark(plan_id, display_detail='gate green at the moved head')

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['display_detail'] == 'gate green at the moved head'


def test_a_scoped_routing_row_failure_keeps_its_scoped_supersession_rule(plan_context, monkeypatch):
    """A whole-tree green never supersedes a scoped routing failure."""
    plan_id = 'mark-step-routing-row-scoped-failure'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _routing_row(plan_id, 'quality-gate bundle-a [route=in_process]', status='error'),
            _build_row(plan_id, command_args='quality-gate'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert _persisted_step(plan_id) is None


def test_a_routing_row_without_a_payload_is_cleared_by_nothing(plan_context, monkeypatch):
    """A routing row naming no command args has no readable arm and is never superseded."""
    plan_id = 'mark-step-routing-row-no-payload'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _routing_row(plan_id, '[route=in_process]', status='error'),
            _build_row(plan_id, command_args='quality-gate'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None


def test_an_unknown_flag_value_before_the_arm_never_manufactures_the_arm(plan_context, monkeypatch):
    """``-P verify quality-gate`` fails closed on the arm instead of reading ``verify``."""
    plan_id = 'mark-step-unknown-flag-before-arm'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='-P verify quality-gate', status='error'),
            _build_row(plan_id, command_args='verify'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None


def test_a_maven_lax_checksums_boolean_does_not_misread_the_goal_as_its_value(plan_context, monkeypatch):
    """``-c verify test-compile`` must not treat ``verify`` as a value of ``-c``."""
    plan_id = 'mark-step-maven-lax-checksums-arm'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='-c verify test-compile', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='test-compile'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None


def test_a_maven_value_taking_option_before_the_arm_keeps_its_profile_in_the_arm(plan_context, monkeypatch):
    """REWRITTEN (PLAN-LB-219 D7): ``-P pre-commit verify`` keeps its profile in the arm.

    The previous assertion expected a later plain ``verify`` to clear the row; the
    operator decided fail closed (handle-open 2026-12-16, proposal 1) so the arm
    includes the profile, and only the SAME whole arm's success clears it.
    """
    plan_id = 'mark-step-maven-option-before-arm'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='-P pre-commit verify', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='verify'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='-P pre-commit verify', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='-P pre-commit verify'),
        ],
    )
    admitted = _mark(plan_id)
    assert admitted['status'] == 'success', admitted
    assert _persisted_step(plan_id)['outcome'] == 'done'
