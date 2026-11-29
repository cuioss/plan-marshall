# SPDX-License-Identifier: FSL-1.1-ALv2
"""The build-verdict tie on ``mark-step-done``.

A ``done`` resolution on a build-gated phase-6 step is a claim that the tree
passed its build gate, so the handler reads the change-ledger's ``kind=build``
rows and requires the last row stamped against the plan worktree's CURRENT
currency hash to carry ``status: success``. The row is selected by the tree it
observed, never by the plan that ran the build. Every unknown — an absent row, an
unreadable row, a row for another tree, an unresolvable tree hash — and every
non-success status is refused, each with its own code. The operator's explicit
``--build-verdict-override`` admits the write and is recorded on the entry.

The ledger is pinned in memory and the current-tree hash is a fixed literal, so
these tests exercise the verdict logic rather than the machine they run on.
"""

from typing import Any

from _mark_step_done_fixtures import (
    CURRENT_TREE_SHA,
    _args,
    _build_row,
    _make_plan,
    _mark_step,
    _real_head,
    _seed_build_rows,
    cmd_mark_step_done,
    read_status,
)

_GATED_STEP = 'pre-push-quality-gate'
_PLAN = 'mark-step-build-verdict'
_OTHER_TREE_SHA = 'd' * 64


def _mark(plan_id: str = _PLAN, **overrides: Any):
    """Mark the build-gated step ``done`` with the arguments every case shares."""
    kwargs: dict[str, Any] = {
        'display_detail': 'gate green',
        'head_at_completion': _real_head(),
    }
    kwargs.update(overrides)
    return cmd_mark_step_done(_args(plan_id, '6-finalize', _GATED_STEP, 'done', **kwargs))


def _persisted_step(plan_id: str = _PLAN, step: str = _GATED_STEP):
    metadata = read_status(plan_id).get('metadata') or {}
    phase_steps = metadata.get('phase_steps') or {}
    return (phase_steps.get('6-finalize') or {}).get(step)


def test_done_over_a_red_build_row_is_refused(plan_context, monkeypatch):
    """A ``status: error`` row for the current tree refuses the completion."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN, status='error')])

    result = _mark()

    assert result['status'] == 'error'
    assert result['error'] == 'build_verdict_not_success'
    assert result['build_status'] == 'error'
    assert result['step'] == _GATED_STEP
    assert _persisted_step() is None


def test_done_over_a_green_row_for_the_current_tree_succeeds(plan_context, monkeypatch):
    """The measured ``success`` row for this tree admits the completion."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN)])

    result = _mark()

    assert result['status'] == 'success', result
    assert result['changed'] is True
    assert result['outcome'] == 'done'
    assert 'build_verdict_override' not in result
    assert _persisted_step()['outcome'] == 'done'


def test_done_over_a_green_row_for_another_tree_is_refused(plan_context, monkeypatch):
    """A green row stamped against a different tree never admits this completion."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN, worktree_sha=_OTHER_TREE_SHA)])

    result = _mark()

    assert result['status'] == 'error'
    assert result['error'] == 'build_verdict_other_head'
    assert result['recorded_worktree_sha'] == _OTHER_TREE_SHA
    assert _persisted_step() is None


def test_done_with_no_build_row_at_all_is_refused(plan_context, monkeypatch):
    """An absent row is a refusal, never a pass."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [])

    result = _mark()

    assert result['status'] == 'error'
    assert result['error'] == 'build_verdict_absent'
    assert _persisted_step() is None


def test_done_over_a_row_with_no_readable_status_is_refused(plan_context, monkeypatch):
    """A row for this tree whose status cannot be read is not a green verdict."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN, status=None)])

    result = _mark()

    assert result['status'] == 'error'
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step() is None


def test_done_with_an_unresolvable_tree_hash_is_refused(plan_context, monkeypatch):
    """Nothing can be matched to a tree whose currency hash is undefined."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN)])
    monkeypatch.setattr(_mark_step, 'compute_worktree_sha', lambda _root: None)

    result = _mark()

    assert result['status'] == 'error'
    assert result['error'] == 'build_worktree_sha_unresolvable'
    assert _persisted_step() is None


def test_a_green_row_for_this_tree_admits_it_whatever_plan_ran_the_build(plan_context, monkeypatch):
    """One shared ledger: a build row is evidence about the tree it observed.

    Selection is by ``worktree_sha`` — the same predicate the push freshness gate
    applies — so a green build of this exact tree recorded under another plan is
    still an observation of this tree, not a foreign fact.
    """
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row('some-other-plan')])

    result = _mark()

    assert result['status'] == 'success', result
    assert _persisted_step()['outcome'] == 'done'


def test_operator_override_admits_a_red_row_and_is_recorded(plan_context, monkeypatch):
    """The explicit override waives the refusal and is visibly on the record."""
    plan_id = 'mark-step-build-override'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])

    result = _mark(plan_id, build_verdict_override='known flaky test, re-run green manually')

    assert result['status'] == 'success', result
    persisted = _persisted_step(plan_id)
    assert persisted['outcome'] == 'done'
    assert persisted['build_verdict_override'] == {
        'reason': 'known flaky test, re-run green manually',
        'refused': 'build_verdict_not_success',
        'worktree_sha': result['build_verdict_override']['worktree_sha'],
        'build_status': 'error',
    }


def test_blank_override_is_refused(plan_context, monkeypatch):
    """An override with no stated reason records no decision and is refused."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN, status='error')])

    result = _mark(build_verdict_override='   ')

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_build_verdict_override'
    assert _persisted_step() is None


def test_a_step_outside_the_build_gated_set_is_unchanged(plan_context, monkeypatch):
    """A non-gated step keeps its historical behaviour with no ledger at all."""
    plan_id = 'mark-step-not-gated'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [])

    result = cmd_mark_step_done(
        _args(
            plan_id,
            '6-finalize',
            'ci-verify',
            'done',
            display_detail='CI green on the head',
            head_at_completion=_real_head(),
        )
    )

    assert result['status'] == 'success', result
    assert result['outcome'] == 'done'
    assert result['changed'] is True
    assert _persisted_step(plan_id, 'ci-verify')['outcome'] == 'done'


def test_the_last_row_for_the_tree_decides_not_the_first(plan_context, monkeypatch):
    """File order is write order, so a later red build re-stales an earlier green one."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN), _build_row(_PLAN, status='error')])

    result = _mark()

    assert result['status'] == 'error'
    assert result['error'] == 'build_verdict_not_success'
    assert result['build_status'] == 'error'


def test_a_treeless_routing_row_never_matches_and_never_aborts_the_read(plan_context, monkeypatch):
    """The routing seam's aux rows carry no tree hash; the tree-scoped row still decides."""
    _make_plan(_PLAN)
    _seed_build_rows(
        monkeypatch,
        [_build_row(_PLAN), _build_row(_PLAN, worktree_sha=None, status='error')],
    )

    result = _mark()

    assert result['status'] == 'success', result


def test_an_underivable_gate_set_is_refused_rather_than_skipped(plan_context, monkeypatch):
    """No step can be shown to be outside the gate, so the completion is refused."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN)])
    monkeypatch.setattr(
        _mark_step,
        '_build_gated_step_set',
        lambda: (None, 'the phase-6 build-evidence step set could not be read (boom)'),
    )

    result = _mark()

    assert result['status'] == 'error'
    assert result['error'] == 'build_gate_set_unreadable'
    assert 'boom' in result['message']
    assert _persisted_step() is None


def test_a_restamp_of_a_recorded_done_moves_the_anchor_over_an_unbuilt_tree(plan_context, monkeypatch):
    """The item-5f re-anchor: the anchor moves past the vetted tree, no build observed the new one.

    The dispatcher commits the gate's own auto-fixes, which advances HEAD past the
    tree the passing build observed. The new tree has NO build row, which is the
    only fact the exemption rests on.
    """
    plan_id = 'mark-step-build-restamp'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    first = _mark(plan_id)
    assert first['status'] == 'success', first

    moved_tree = 'e' * 64
    _seed_build_rows(monkeypatch, [_build_row(plan_id)], current_sha=moved_tree)
    second = _mark(plan_id, display_detail='gate green at the committed head')

    assert second['status'] == 'success', second
    assert second['changed'] is True
    assert second['previous_outcome'] == 'done'
    assert 'build_verdict_override' not in second
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_a_refire_that_built_red_on_the_new_tree_is_refused(plan_context, monkeypatch):
    """A stored ``done`` never excuses a row that says the new tree went red."""
    plan_id = 'mark-step-build-refire-red'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    first = _mark(plan_id)
    assert first['status'] == 'success', first

    moved_tree = 'e' * 64
    _seed_build_rows(
        monkeypatch,
        [_build_row(plan_id), _build_row(plan_id, worktree_sha=moved_tree, status='error')],
        current_sha=moved_tree,
    )
    second = _mark(plan_id, display_detail='gate green after the re-fire')

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_not_success'
    assert _persisted_step(plan_id)['display_detail'] == 'gate green'


def test_an_admitted_anchor_move_preserves_the_recorded_waiver(plan_context, monkeypatch):
    """The operator's reason survives the re-anchor instead of being dropped."""
    plan_id = 'mark-step-build-restamp-waiver'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    first = _mark(plan_id, build_verdict_override='flaky arm, re-run green by hand')
    assert first['status'] == 'success', first

    moved_tree = 'e' * 64
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')], current_sha=moved_tree)
    second = _mark(plan_id, display_detail='gate green at the committed head')

    assert second['status'] == 'success', second
    assert _persisted_step(plan_id)['build_verdict_override'] == {
        'reason': 'flaky arm, re-run green by hand',
        'refused': 'build_verdict_not_success',
        'worktree_sha': CURRENT_TREE_SHA,
        'build_status': 'error',
    }


def test_done_with_an_unresolvable_plan_worktree_is_refused(plan_context, monkeypatch):
    """The gate never falls back to the caller's checkout for its evidence."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN)])

    def _unresolvable(_plan_id, *, ensure=False):
        raise _mark_step.WorktreeResolutionError('worktree_unresolved')

    monkeypatch.setattr(_mark_step, 'resolve_plan_context', _unresolvable)

    result = _mark()

    assert result['status'] == 'error'
    assert result['error'] == 'build_worktree_sha_unresolvable'
    assert _persisted_step() is None


def test_an_unreadable_ledger_is_refused_rather_than_read_as_a_prefix(plan_context, monkeypatch):
    """A failed mid-read must not be read as the whole file (a later red row would vanish)."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN)])

    def _partial_read():
        raise _mark_step.LedgerReadError('the ledger could not be read whole')

    monkeypatch.setattr(_mark_step, 'read_entries_strict', _partial_read)

    result = _mark()

    assert result['status'] == 'error'
    assert result['error'] == 'build_ledger_unreadable'
    assert _persisted_step() is None


def test_the_override_waives_an_underivable_gate_set(plan_context, monkeypatch):
    """The documented recovery path works for the set-unreadable refusal too."""
    plan_id = 'mark-step-build-set-override'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [])
    monkeypatch.setattr(
        _mark_step,
        '_build_gated_step_set',
        lambda: (None, 'the phase-6 build-evidence step set could not be read (boom)'),
    )

    result = _mark(plan_id, build_verdict_override='the declaration is broken, gate re-run manually')

    assert result['status'] == 'success', result
    persisted = _persisted_step(plan_id)
    assert persisted['build_verdict_override'] == {
        'reason': 'the declaration is broken, gate re-run manually',
        'refused': 'build_gate_set_unreadable',
        'worktree_sha': None,
        'build_status': None,
    }


def test_a_loop_back_on_a_gated_step_is_not_gated_on_the_build_verdict(plan_context, monkeypatch):
    """Only ``done`` is a completion claim; a loop-back records further trouble."""
    plan_id = 'mark-step-build-loop-back'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [])

    result = cmd_mark_step_done(
        _args(
            plan_id,
            '6-finalize',
            _GATED_STEP,
            'loop_back',
            display_detail='gate reports a red module-tests arm',
            loop_back_target='6-finalize',
        )
    )

    assert result['status'] == 'success', result
    assert result['outcome'] == 'loop_back'
