# SPDX-License-Identifier: FSL-1.1-ALv2
"""The build-verdict tie on ``mark-step-done``.

A completion claim — ``done`` or ``skipped`` — on a build-gated phase-6 step says
the tree passed its build gate, so the handler reads the change-ledger's
``kind=build`` rows stamped against the plan worktree's CURRENT currency hash and
applies ONE supersession rule: a readable row is superseded only by a later row of
the same arm, scope and goal set, an unreadable row only by a later readable success
of the SAME ARM that covers the whole tree, and every row not superseded must carry
a readable
``success``. The row is selected by the tree it observed, the arm it ran, the scope
it claimed and the goals it ran: a green narrower arm at the same tree is not a green
gate, a gate scoped to one module is not a green whole tree, and ``clean compile`` is
not ``clean test`` (the one evidence-shape exception is the honest-degradation shape
a project whose whole-tree arm cannot run leaves behind — no whole-tree gate row
anywhere, where each scope's per-bundle row is its own evidence, judged by the same
rule). An unreadable ledger, an absent row, no gate arm among the rows, a row for
another tree, a row whose tree is unrecorded and an unresolvable tree hash are each a
refusal with its own code, as is every unsuperseded non-success status. The
operator's explicit ``--build-verdict-override`` admits the write, is recorded on the
entry, and requires a RECORDED operator answer on the step's answered halt — the
label alone mints nothing. The item-5f re-stamp admits an anchor move over a tree no
build observed only when this plan's newest gate evidence row is green and every own
observation the tie reads — EVERY own row, including one before the newest gate
evidence row — not superseded by a later own row of the same arm, scope and goal set
is green.

The ledger is pinned in memory and the current-tree hash is a fixed literal, so
these tests exercise the verdict logic rather than the machine they run on.
"""

import re
from pathlib import Path
from typing import Any

from _mark_step_done_fixtures import (
    CURRENT_TREE_SHA,
    _answer_via_production,
    _args,
    _build_row,
    _make_plan,
    _mark_step,
    _real_head,
    _record_override_answer,
    _seed_build_rows,
    _tmp_repo_two_heads,
    cmd_mark_step_done,
    read_status,
    write_status,
)

_GATED_STEP = 'pre-push-quality-gate'
_PLAN = 'mark-step-build-verdict'
_OTHER_TREE_SHA = 'd' * 64
#: The tree an anchor has moved past: a row at the pinned CURRENT tree is "older".
_MOVED_TREE_SHA = 'e' * 64
_MAVEN = 'plan-marshall:build-maven:maven'
#: A gate canonical the scope reader cannot parse: the row names no readable arm.
_UNREADABLE_GATE_ARGS = 'quality-gate --fix'

#: One operator-selection pair: the answer IS the option label the operator was
#: shown, which is what the merge-authorization grant's comparison requires.
_OVERRIDE_ANSWER = 'Override the build verdict (record reason)'
_OVERRIDE_LABEL = 'Override the build verdict (record reason)'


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
    _record_override_answer(plan_id)

    result = _mark(
        plan_id,
        build_verdict_override='known flaky test, re-run green manually',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert result['status'] == 'success', result
    persisted = _persisted_step(plan_id)
    assert persisted['outcome'] == 'done'
    assert persisted['build_verdict_override'] == {
        'reason': 'known flaky test, re-run green manually',
        'refused': 'build_verdict_not_success',
        'worktree_sha': CURRENT_TREE_SHA,
        'build_status': 'error',
        'operator_answer': _OVERRIDE_ANSWER,
        'answered_at': '2025-01-01T00:00:00+00:00',
    }


def test_an_override_without_a_recorded_operator_answer_is_refused(plan_context, monkeypatch):
    """A reason alone is free text, not a recorded selection: the override mints nothing."""
    plan_id = 'mark-step-build-override-no-provenance'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])

    result = _mark(plan_id, build_verdict_override='known flaky test, re-run green manually')

    assert result['status'] == 'error'
    assert result['error'] == 'build_verdict_override_provenance_required'
    assert _persisted_step(plan_id) is None


def test_the_published_label_alone_does_not_mint_an_override(plan_context, monkeypatch):
    """The label is public; printing it is not a selection the operator made."""
    plan_id = 'mark-step-build-override-label-only'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])

    result = _mark(
        plan_id,
        build_verdict_override='known flaky test, re-run green manually',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert result['status'] == 'error'
    assert result['error'] == 'build_verdict_override_provenance_required'
    assert _persisted_step(plan_id) is None


def test_an_open_escalation_is_not_an_answer(plan_context, monkeypatch):
    """A halt that asked the operator but records no answer is still unanswered."""
    plan_id = 'mark-step-build-override-open'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id, answered=False)

    result = _mark(plan_id, build_verdict_override='known flaky test, re-run green manually')

    assert result['status'] == 'error'
    assert result['error'] == 'escalation_unanswered'
    assert _persisted_step(plan_id) is None


def test_an_override_with_only_one_provenance_half_is_refused(plan_context, monkeypatch):
    """An answer with no option to compare it against proves nothing."""
    plan_id = 'mark-step-build-override-half-provenance'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)

    result = _mark(
        plan_id,
        build_verdict_override='known flaky test, re-run green manually',
        operator_answer=_OVERRIDE_ANSWER,
    )

    assert result['status'] == 'error'
    assert result['error'] == 'operator_answer_incomplete'
    assert _persisted_step(plan_id) is None


def test_an_override_answer_that_is_not_the_recorded_selection_is_refused(plan_context, monkeypatch):
    """A supplied pair that disagrees with the record cannot ride the record."""
    plan_id = 'mark-step-build-override-mismatch'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)

    result = _mark(
        plan_id,
        build_verdict_override='known flaky test, re-run green manually',
        operator_answer='yes, go ahead',
        override_label=_OVERRIDE_LABEL,
    )

    assert result['status'] == 'error'
    assert result['error'] == 'operator_answer_not_the_override_option'
    assert result['operator_answer'] == 'yes, go ahead'
    assert _persisted_step(plan_id) is None


def test_a_free_text_provenance_pair_is_refused(plan_context, monkeypatch):
    """An identical free-text pair names no option the operator selected, so it mints nothing."""
    plan_id = 'mark-step-build-override-free-text-pair'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)

    result = _mark(
        plan_id,
        build_verdict_override='known flaky test, re-run green manually',
        operator_answer='yes',
        override_label='yes',
    )

    assert result['status'] == 'error'
    assert result['error'] == 'operator_answer_not_the_override_option'
    assert result['accepted_options'] == ['Override the build verdict (record reason)']
    assert _persisted_step(plan_id) is None


def test_an_override_on_a_green_verdict_waives_nothing_and_records_nothing(plan_context, monkeypatch):
    """The provenance is read only where the override waives a refusal."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN)])

    result = _mark(
        build_verdict_override='left over from a refused call',
        operator_answer='not a real answer',
        override_label='not a real label',
    )

    assert result['status'] == 'success', result
    assert 'build_verdict_override' not in result
    assert 'build_verdict_override' not in _persisted_step()


def test_an_override_on_a_step_outside_the_build_gated_set_is_ignored(plan_context, monkeypatch):
    """A step outside the gate keeps its behaviour: the flag is not read, so it records nothing."""
    plan_id = 'mark-step-build-override-not-gated'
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
            build_verdict_override='left over from a copy-pasted call',
        )
    )

    assert result['status'] == 'success', result
    assert 'build_verdict_override' not in _persisted_step(plan_id, 'ci-verify')


def test_override_provenance_is_compared_case_and_whitespace_insensitively(plan_context, monkeypatch):
    """The shared normalization decides the match, not byte equality."""
    plan_id = 'mark-step-build-override-normalised'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)

    result = _mark(
        plan_id,
        build_verdict_override='known flaky test, re-run green manually',
        operator_answer='  override   the BUILD verdict (record reason) ',
        override_label=_OVERRIDE_LABEL,
    )

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['build_verdict_override']['operator_answer'] == _OVERRIDE_LABEL


def _halt_answer(plan_id: str) -> dict:
    """The halt's recorded answer for the gated step, or an empty mapping."""
    metadata = read_status(plan_id).get('metadata') or {}
    record = (metadata.get('halts') or {}).get('6-finalize', {}).get(_GATED_STEP) or {}
    return record.get('answer') or {}


def test_an_override_answer_does_not_carry_to_a_later_tree(plan_context, monkeypatch):
    """One operator decision waives one refusal: it is spent at the tree it answered."""
    plan_id = 'mark-step-build-override-consumed'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)

    first = _mark(
        plan_id,
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [_build_row(plan_id, worktree_sha=moved_tree, status='error')],
        current_sha=moved_tree,
    )
    second = _mark(
        plan_id,
        display_detail='gate green at the committed head',
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_override_answer_consumed'
    assert second['consumed_for'] == {'refused': 'build_verdict_not_success', 'worktree_sha': CURRENT_TREE_SHA}


def test_the_admitted_override_spends_the_answer(plan_context, monkeypatch):
    """The answer itself carries the refusal it waived, which is what binds it."""
    plan_id = 'mark-step-build-override-spends-answer'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)
    assert 'consumed' not in _halt_answer(plan_id)

    result = _mark(
        plan_id,
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert result['status'] == 'success', result
    assert _halt_answer(plan_id)['consumed'] == {
        'refused': 'build_verdict_not_success',
        'worktree_sha': CURRENT_TREE_SHA,
    }


def test_a_fresh_answer_admits_the_next_refusal(plan_context, monkeypatch):
    """A re-recorded answer is a new decision, so it is not spent by the earlier one.

    The second answer is written through ``cmd_halt_answer`` — the PRODUCTION path that
    replaces the answer wholesale and so clears the earlier ``consumed`` marking — not
    through a fixture that writes the answer dict itself. What releases the second
    override is that fresh answer, not a clock reading.
    """
    plan_id = 'mark-step-build-override-fresh-answer'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)
    first = _mark(
        plan_id,
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first
    assert _halt_answer(plan_id)['consumed'] == {
        'refused': 'build_verdict_not_success',
        'worktree_sha': CURRENT_TREE_SHA,
    }

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [_build_row(plan_id, worktree_sha=moved_tree, status='error')],
        current_sha=moved_tree,
    )
    answered = _answer_via_production(plan_id)
    assert answered['status'] == 'success', answered
    assert 'consumed' not in _halt_answer(plan_id)
    second = _mark(
        plan_id,
        display_detail='gate green at the committed head',
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert second['status'] == 'success', second
    assert _persisted_step(plan_id)['build_verdict_override']['worktree_sha'] == moved_tree


def test_a_store_refusal_answer_is_bound_to_its_tree(plan_context, monkeypatch):
    """A row-less refusal now names the tree too, so its answer cannot be spent twice."""
    plan_id = 'mark-step-build-override-consumed-absent'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [])
    _record_override_answer(plan_id)

    first = _mark(
        plan_id,
        build_verdict_override='the ledger was not written, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first
    assert _persisted_step(plan_id)['build_verdict_override']['worktree_sha'] == CURRENT_TREE_SHA

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(monkeypatch, [], current_sha=moved_tree)
    second = _mark(
        plan_id,
        display_detail='gate green at the committed head',
        build_verdict_override='the ledger was not written, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_override_answer_consumed'
    assert second['consumed_for'] == {'refused': 'build_verdict_absent', 'worktree_sha': CURRENT_TREE_SHA}


def test_a_ledger_refusal_answer_is_bound_to_its_tree(plan_context, monkeypatch):
    """A ledger that cannot be read still names its tree, so its answer is spent once."""
    plan_id = 'mark-step-build-override-consumed-ledger'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [])

    def _partial_read():
        raise _mark_step.LedgerReadError('the ledger could not be read whole')

    monkeypatch.setattr(_mark_step, 'read_entries_strict', _partial_read)
    _record_override_answer(plan_id)

    first = _mark(
        plan_id,
        build_verdict_override='the ledger is being repaired, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first
    assert _persisted_step(plan_id)['build_verdict_override']['worktree_sha'] == CURRENT_TREE_SHA

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(monkeypatch, [], current_sha=moved_tree)
    monkeypatch.setattr(_mark_step, 'read_entries_strict', _partial_read)
    second = _mark(
        plan_id,
        display_detail='gate green at the committed head',
        build_verdict_override='the ledger is being repaired, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_override_answer_consumed'
    assert second['consumed_for'] == {'refused': 'build_ledger_unreadable', 'worktree_sha': CURRENT_TREE_SHA}


def test_the_unchanged_replay_persists_a_new_consumption_mark(plan_context, monkeypatch):
    """An identical re-call writes the marking it added, even though the entry did not move.

    A record written before the marking existed (or one restored by another writer)
    leaves the answer reusable; the replay is the one call that can still stamp it.
    """
    plan_id = 'mark-step-build-override-consumed-replay'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)
    first = _mark(
        plan_id,
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first
    assert first['changed'] is True

    # Simulate a pre-marking record: the answer is stored without `consumed`.
    status = read_status(plan_id)
    del status['metadata']['halts']['6-finalize'][_GATED_STEP]['answer']['consumed']
    write_status(plan_id, status)

    replay = _mark(
        plan_id,
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert replay['status'] == 'success', replay
    assert replay['changed'] is False
    assert _halt_answer(plan_id)['consumed'] == {
        'refused': 'build_verdict_not_success',
        'worktree_sha': CURRENT_TREE_SHA,
    }


def test_an_identical_replay_over_an_existing_consumption_is_admitted(plan_context, monkeypatch):
    """The idempotent re-call survives even when the answer is already spent.

    The complement of the pre-marking test above: here the answer already carries its
    ``consumed`` marking, and the byte-identical re-call still reports ``changed: false``.
    """
    plan_id = 'mark-step-build-override-replay-spent'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)

    first = _mark(
        plan_id,
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first
    assert _halt_answer(plan_id)['consumed'] == {
        'refused': 'build_verdict_not_success',
        'worktree_sha': CURRENT_TREE_SHA,
    }

    replay = _mark(
        plan_id,
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert replay['status'] == 'success', replay
    assert replay['changed'] is False
    assert _halt_answer(plan_id)['consumed'] == {
        'refused': 'build_verdict_not_success',
        'worktree_sha': CURRENT_TREE_SHA,
    }


def test_a_different_refusal_code_at_the_same_tree_is_refused(plan_context, monkeypatch):
    """The consumption binds the CODE too: a different refusal at the same tree is spent."""
    plan_id = 'mark-step-build-override-consumed-same-tree-new-code'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)

    first = _mark(
        plan_id,
        build_verdict_override='known flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first

    # The same current tree, but the ledger now answers with a DIFFERENT refusal code.
    _seed_build_rows(monkeypatch, [])
    second = _mark(
        plan_id,
        display_detail='gate green at the committed head',
        build_verdict_override='the ledger was wiped, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_override_answer_consumed'
    assert second['consumed_for'] == {'refused': 'build_verdict_not_success', 'worktree_sha': CURRENT_TREE_SHA}


def test_an_unresolved_tree_is_never_the_same_tree(plan_context, monkeypatch):
    """``None == None`` is not "the same tree": an unknown tree asserts no blast radius.

    An answer consumed on a refusal that recorded no tree cannot admit a second
    override while the tree stays unresolvable — the operator answered for a tree
    nobody could name, so a later refusal on the same code is a new decision.
    """
    plan_id = 'mark-step-build-override-unresolved-tree'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    monkeypatch.setattr(_mark_step, 'compute_worktree_sha', lambda _root: None)
    _record_override_answer(plan_id)

    first = _mark(
        plan_id,
        build_verdict_override='the worktree cannot be hashed, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first
    assert _persisted_step(plan_id)['build_verdict_override']['worktree_sha'] is None

    second = _mark(
        plan_id,
        display_detail='gate green at the committed head',
        build_verdict_override='a second, later decision the operator never made',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_override_answer_consumed'
    assert second['consumed_for'] == {'refused': 'build_worktree_sha_unresolvable', 'worktree_sha': None}


def test_an_identical_replay_at_an_unresolved_tree_is_still_admitted(plan_context, monkeypatch):
    """The idempotent re-call survives an unresolved tree: the exact same override is a replay."""
    plan_id = 'mark-step-build-override-unresolved-replay'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    monkeypatch.setattr(_mark_step, 'compute_worktree_sha', lambda _root: None)
    _record_override_answer(plan_id)

    first = _mark(
        plan_id,
        build_verdict_override='the worktree cannot be hashed, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first

    replay = _mark(
        plan_id,
        build_verdict_override='the worktree cannot be hashed, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert replay['status'] == 'success', replay
    assert replay['changed'] is False


def test_an_unresolved_tree_replay_with_a_new_anchor_is_refused(plan_context, monkeypatch, tmp_path):
    """The unresolved-tree replay exception needs the WHOLE completion unchanged.

    The override identity alone cannot tell one unresolved tree from another, so the
    replay is a re-call of the SAME completion. Repeating the override values with a
    different valid ``--head-at-completion`` is a NEW completion, not an idempotent
    re-call, and the spent answer cannot admit it without a fresh operator answer.
    """
    plan_id = 'mark-step-build-override-unresolved-new-anchor'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    monkeypatch.setattr(_mark_step, 'compute_worktree_sha', lambda _root: None)
    _record_override_answer(plan_id)
    new_sha, old_sha = _tmp_repo_two_heads(tmp_path, monkeypatch)

    first = _mark(
        plan_id,
        head_at_completion=old_sha,
        build_verdict_override='the worktree cannot be hashed, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first

    replay = _mark(
        plan_id,
        head_at_completion=new_sha,
        build_verdict_override='the worktree cannot be hashed, gate re-run by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert replay['status'] == 'error', replay
    assert replay['error'] == 'build_verdict_override_answer_consumed'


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
    tree the passing build observed. The new tree has NO build row, and the ledger's
    newest row is green — the two facts the exemption rests on.
    """
    plan_id = 'mark-step-build-restamp'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    first = _mark(plan_id)
    assert first['status'] == 'success', first

    moved_tree = _MOVED_TREE_SHA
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

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [_build_row(plan_id), _build_row(plan_id, worktree_sha=moved_tree, status='error')],
        current_sha=moved_tree,
    )
    second = _mark(plan_id, display_detail='gate green after the re-fire')

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_not_success'
    assert _persisted_step(plan_id)['display_detail'] == 'gate green'


def test_a_restamp_over_a_red_newest_row_at_another_tree_is_refused(plan_context, monkeypatch):
    """The exemption never admits an anchor move over a red newest row.

    This is the reported trigger: the step already holds ``done``, the ledger's
    newest row says the build went red, the tree moved (so no row matches it), and
    a re-stamp with no override must refuse instead of recording completion.
    """
    plan_id = 'mark-step-build-restamp-red'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    first = _mark(plan_id)
    assert first['status'] == 'success', first

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')], current_sha=moved_tree)
    second = _mark(plan_id, display_detail='gate green at the committed head')

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_restamp_not_success'
    assert second['build_status'] == 'error'
    assert second['requested_outcome'] == 'done'
    stored = _persisted_step(plan_id)
    assert stored['outcome'] == 'done'
    assert stored['display_detail'] == 'gate green'


def test_a_restamp_over_a_status_less_newest_row_is_refused(plan_context, monkeypatch):
    """An unreadable newest row is unknown, never a green it cannot substantiate."""
    plan_id = 'mark-step-build-restamp-unreadable'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    first = _mark(plan_id)
    assert first['status'] == 'success', first

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status=None)], current_sha=moved_tree)
    second = _mark(plan_id, display_detail='gate green at the committed head')

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_restamp_unreadable'
    assert _persisted_step(plan_id)['display_detail'] == 'gate green'


def test_a_restamp_over_a_hashless_newest_row_is_refused(plan_context, monkeypatch):
    """An unrecorded tree is unknown: an earlier green row may not stand in for it."""
    plan_id = 'mark-step-build-restamp-hashless'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    first = _mark(plan_id)
    assert first['status'] == 'success', first

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [_build_row(plan_id), _build_row(plan_id, worktree_sha=None, status='error')],
        current_sha=moved_tree,
    )
    second = _mark(plan_id, display_detail='gate green at the committed head')

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_newest_row_unhashed'
    assert second['build_status'] == 'error'
    assert second['recorded_worktree_sha'] is None


def test_skipped_over_a_red_build_row_is_refused_like_done(plan_context, monkeypatch):
    """``skipped`` is a completion claim: the push gate passes it without a verdict."""
    plan_id = 'mark-step-build-skip-red'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])

    result = cmd_mark_step_done(
        _args(plan_id, '6-finalize', _GATED_STEP, 'skipped', display_detail='gate arms did not run')
    )

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert result['requested_outcome'] == 'skipped'
    assert _persisted_step(plan_id) is None


def test_skipped_over_a_green_build_row_is_recorded(plan_context, monkeypatch):
    """The positive control: a green row admits the skip exactly as it admits a done."""
    plan_id = 'mark-step-build-skip-green'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])

    result = cmd_mark_step_done(
        _args(plan_id, '6-finalize', _GATED_STEP, 'skipped', display_detail='gate arms did not run')
    )

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'skipped'


def test_an_admitted_anchor_move_preserves_the_recorded_waiver(plan_context, monkeypatch):
    """The operator's reason survives the re-anchor instead of being dropped."""
    plan_id = 'mark-step-build-restamp-waiver'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)
    first = _mark(
        plan_id,
        build_verdict_override='flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first

    moved_tree = _MOVED_TREE_SHA
    # The newest own gate row is green, so the anchor move is admitted and the
    # prior waiver rides it rather than being dropped from the record.
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='success')], current_sha=moved_tree)
    second = _mark(plan_id, display_detail='gate green at the committed head')

    assert second['status'] == 'success', second
    assert _persisted_step(plan_id)['build_verdict_override'] == {
        'reason': 'flaky arm, re-run green by hand',
        'refused': 'build_verdict_not_success',
        'worktree_sha': CURRENT_TREE_SHA,
        'build_status': 'error',
        'operator_answer': _OVERRIDE_ANSWER,
        'answered_at': '2025-01-01T00:00:00+00:00',
    }


def test_a_recorded_waiver_does_not_admit_a_red_newest_row_restamp(plan_context, monkeypatch):
    """A prior waiver is the record's history, not a standing licence for a red row."""
    plan_id = 'mark-step-build-restamp-waiver-red'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')])
    _record_override_answer(plan_id)
    first = _mark(
        plan_id,
        build_verdict_override='flaky arm, re-run green by hand',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(monkeypatch, [_build_row(plan_id, status='error')], current_sha=moved_tree)
    second = _mark(plan_id, display_detail='gate green at the committed head')

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_restamp_not_success'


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


def test_the_other_head_diagnostic_carries_the_newest_rows_log_file(plan_context, monkeypatch):
    """The payload and the narrative both name the build log the newest row recorded."""
    plan_id = 'mark-step-build-other-head-log'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [_build_row(plan_id, worktree_sha=_OTHER_TREE_SHA, status='error')],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_other_head'
    assert result['log_file'] == '.plan/temp/build-logs/verify.log'
    assert '.plan/temp/build-logs/verify.log' in result['message']


def test_a_non_utf8_ledger_byte_is_refused_as_unreadable(plan_context, monkeypatch, tmp_path):
    """A byte that is not valid UTF-8 is a failed read, not a crashed interpreter."""
    _make_plan(_PLAN)
    ledger = tmp_path / 'change-ledger.jsonl'
    ledger.write_bytes(b'{"kind": "build", "status": "success"}\n\xff\xfe\n')

    # The handler's own imported reader is the one whose LedgerReadError the handler
    # catches, so the real function is captured before the seam is repointed at the
    # on-disk fixture rather than loading a second copy of the module.
    real_read_entries_strict = _mark_step.read_entries_strict
    monkeypatch.setattr(_mark_step, 'read_entries_strict', lambda: real_read_entries_strict(ledger))

    result = _mark()

    assert result['status'] == 'error', result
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
    _record_override_answer(plan_id)

    result = _mark(
        plan_id,
        build_verdict_override='the declaration is broken, gate re-run manually',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert result['status'] == 'success', result
    persisted = _persisted_step(plan_id)
    assert persisted['build_verdict_override'] == {
        'reason': 'the declaration is broken, gate re-run manually',
        'refused': 'build_gate_set_unreadable',
        'worktree_sha': CURRENT_TREE_SHA,
        'build_status': None,
        'operator_answer': _OVERRIDE_ANSWER,
        'answered_at': '2025-01-01T00:00:00+00:00',
    }


def test_the_gate_set_refusal_answer_is_bound_to_its_tree(plan_context, monkeypatch):
    """A store-shaped refusal names the tree too, so its answer is spent where it was used."""
    plan_id = 'mark-step-build-set-override-consumed'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [])
    monkeypatch.setattr(
        _mark_step,
        '_build_gated_step_set',
        lambda: (None, 'the phase-6 build-evidence step set could not be read (boom)'),
    )
    _record_override_answer(plan_id)

    first = _mark(
        plan_id,
        build_verdict_override='the declaration is broken, gate re-run manually',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )
    assert first['status'] == 'success', first

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(monkeypatch, [], current_sha=moved_tree)
    second = _mark(
        plan_id,
        display_detail='gate green at the committed head',
        build_verdict_override='the declaration is broken, gate re-run manually',
        operator_answer=_OVERRIDE_ANSWER,
        override_label=_OVERRIDE_LABEL,
    )

    assert second['status'] == 'error', second
    assert second['error'] == 'build_verdict_override_answer_consumed'
    assert second['consumed_for'] == {'refused': 'build_gate_set_unreadable', 'worktree_sha': CURRENT_TREE_SHA}


_OVERRIDE_ARGUMENT = re.compile(r'--(?:operator-answer|override-label|option|selected)\s+"([^"]+)"')

#: A ``build_*`` code named in prose, in backticks.
_BUILD_CODE = re.compile(r'`(build_[a-z0-9_]+)`')

#: A first cell of the manage-status error-code table, whose second cell is the exit code.
_TABLE_ROW_CODE = re.compile(r'^\| `([a-z][a-z0-9_]+)` \| 0 \|', re.MULTILINE)


def test_the_documented_override_label_matches_the_accepted_population():
    """EVERY documented occurrence of the override option is the accepted label.

    One substring is not enough: the example's argument values are what a caller
    copies, and the gate's own prose is what an operator reads. A drift costs a
    refused completion at the gate, so each documented occurrence is compared with
    `BUILD_OVERRIDE_LABELS` rather than merely being present.
    """
    repo_root = Path(__file__).parents[3]
    label = _mark_step.BUILD_OVERRIDE_LABELS[0]

    skill = (repo_root / 'marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md').read_text(encoding='utf-8')
    block = skill.split('The override sequence:', 1)[1].split('```', 2)[1]
    documented = _OVERRIDE_ARGUMENT.findall(block)
    assert documented, 'the mark-step-done override example shows no recorded-answer argument'
    assert set(documented) == {label}, (
        f'the override example documents {documented!r}, not the accepted label {label!r}'
    )

    gate = (
        repo_root / 'marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md'
    ).read_text(encoding='utf-8')
    assert label in gate, f'pre-push-quality-gate.md does not name the override label {label!r}'


def test_the_phase6_restamp_refusal_list_names_every_table_code():
    """The re-stamp refusal list and the error-code table cannot drift apart.

    The list at ``phase-6-finalize/SKILL.md`` names the codes a re-stamp can refuse
    with when no override is supplied; the manage-status error-code table is the single
    declaration of those codes. A code the table declares but the list omits is exactly
    the omission that dropped ``build_gate_set_unreadable``, so every such table code
    must appear in the list, and the list may name no code the table does not declare.
    """
    repo_root = Path(__file__).parents[3]
    phase_6 = (repo_root / 'marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md').read_text(
        encoding='utf-8'
    )
    start = phase_6.index('The re-stamp can be REFUSED.')
    end = phase_6.index('(c) IF the porcelain output is empty', start)
    listed = set(_BUILD_CODE.findall(phase_6[start:end]))

    skill = (repo_root / 'marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md').read_text(encoding='utf-8')
    table_codes = set(_TABLE_ROW_CODE.findall(skill))
    # `build_verdict_other_head` is the re-anchor TRIGGER, not a refusal, and the
    # override codes only appear when an override is supplied, so neither belongs to
    # the no-override re-stamp refusal list.
    population = {
        code
        for code in table_codes
        if code.startswith('build_')
        and code != 'build_verdict_other_head'
        and not code.startswith('build_verdict_override_')
    }
    assert 'build_gate_set_unreadable' in listed, 'the re-stamp refusal list omits build_gate_set_unreadable'
    assert population <= listed, (
        f'codes the error-code table declares but the re-stamp refusal list omits: {sorted(population - listed)}'
    )
    assert listed <= population, (
        f'the re-stamp refusal list names codes the error-code table does not declare: {sorted(listed - population)}'
    )


def test_no_document_states_the_superseded_scope_or_tree_rules():
    """The decided rules replace the old sentences, and the owner states them once.

    No document may say the newest row at the tree decides across scopes, nor that every
    refusal but one carries its tree. The per-scope and unknown-tree rules now live once
    in the manage-status tie section; the other documents cross-reference it.
    """
    repo_root = Path(__file__).parents[3]
    superseded = (
        'the newest one at the tree decides',
        'every waivable refusal except `build_worktree_sha_unresolvable`',
    )
    docs = [
        repo_root / 'marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md',
        repo_root / 'marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md',
        repo_root / 'marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md',
    ]
    for doc in docs:
        text = doc.read_text(encoding='utf-8').lower()
        for claim in superseded:
            assert claim.lower() not in text, f'{doc.name} still states the superseded rule: {claim!r}'

    owner = docs[0].read_text(encoding='utf-8')
    assert 'newest row of EVERY distinct scope' in owner
    assert 'An unknown tree is never the same tree' in owner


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


def test_a_green_narrower_arm_does_not_override_a_red_gate_row(plan_context, monkeypatch):
    """A green ``module-tests`` row at the same tree is not a green gate."""
    _make_plan(_PLAN)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(_PLAN, command_args='quality-gate', status='error'),
            _build_row(_PLAN, command_args='module-tests', status='success'),
        ],
    )

    result = _mark()

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert result['build_status'] == 'error'
    assert _persisted_step() is None


def test_a_newer_red_narrower_arm_refuses_a_green_gate_row(plan_context, monkeypatch):
    """A later red ``module-tests`` row still describes the tree."""
    _make_plan(_PLAN)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(_PLAN, command_args='quality-gate', status='success'),
            _build_row(_PLAN, command_args='module-tests', status='error'),
        ],
    )

    result = _mark()

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert result['build_status'] == 'error'
    assert _persisted_step() is None


def test_a_newer_row_with_an_unreadable_arm_refuses(plan_context, monkeypatch):
    """A newest row whose arm cannot be parsed and whose status is red conceals a red."""
    _make_plan(_PLAN)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(_PLAN, command_args='quality-gate', status='success'),
            _build_row(_PLAN, command_args=_UNREADABLE_GATE_ARGS, status='error'),
        ],
    )

    result = _mark()

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert result['build_status'] == 'error'
    assert _persisted_step() is None


def test_a_scoped_red_behind_a_newer_narrower_green_still_refuses(plan_context, monkeypatch):
    """A scoped gate red is not hidden by a newer green of a different arm and scope.

    Rows at T: `quality-gate` green (whole tree), `quality-gate plan-marshall` red, then
    `module-tests` green. The newer narrower green has a different arm and scope, so it
    never supersedes the scoped red, and first completion refuses.
    """
    plan_id = 'mark-step-build-verdict-hidden-scoped-red'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args='quality-gate plan-marshall', status='error'),
            _build_row(plan_id, command_args='module-tests', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert result['build_status'] == 'error'
    assert _persisted_step(plan_id) is None


def test_a_module_scoped_green_gate_does_not_override_a_red_whole_tree_gate(plan_context, monkeypatch):
    """A green ``quality-gate {module}`` row is a scoped green, not the whole-tree gate."""
    plan_id = 'mark-step-build-verdict-scoped-gate'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='error'),
            _build_row(plan_id, command_args='quality-gate plan-marshall', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert result['build_status'] == 'error'
    assert _persisted_step(plan_id) is None


def test_a_module_scoped_green_gate_does_not_admit_a_skipped(plan_context, monkeypatch):
    """``skipped`` is a completion claim, so the scoped green is judged the same way."""
    plan_id = 'mark-step-build-verdict-scoped-gate-skip'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='error'),
            _build_row(plan_id, command_args='quality-gate plan-marshall', status='success'),
        ],
    )

    result = cmd_mark_step_done(
        _args(plan_id, '6-finalize', _GATED_STEP, 'skipped', display_detail='gate arms did not run')
    )

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert result['requested_outcome'] == 'skipped'
    assert _persisted_step(plan_id) is None


def test_a_green_whole_tree_gate_admits_beside_a_scoped_row(plan_context, monkeypatch):
    """The scoped row narrows nothing: the whole-tree gate row is the verdict."""
    plan_id = 'mark-step-build-verdict-scoped-then-whole'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate plan-marshall', status='success'),
            _build_row(plan_id, command_args='quality-gate', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_a_scoped_gate_row_admits_where_the_ledger_holds_no_whole_tree_gate_row(plan_context, monkeypatch):
    """The honest-degradation shape: per-bundle rows ARE the gate where no whole-tree arm can run.

    ``pre-push-quality-gate`` completes the step on its per-bundle ``quality-gate``
    rows when the whole-tree invocation cannot run in the project, so a ledger whose
    only gate rows are scoped ones must still admit the completion — the shape has no
    whole-tree row to be narrower than.
    """
    plan_id = 'mark-step-build-verdict-degraded-gate'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate plan-marshall', status='success'),
            _build_row(plan_id, command_args='module-tests', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_a_scoped_red_gate_row_refuses_in_the_degraded_shape(plan_context, monkeypatch):
    """The negative control: the degradation exception is not a green, it is a reader."""
    plan_id = 'mark-step-build-verdict-degraded-red'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id, command_args='quality-gate plan-marshall', status='error')])

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert _persisted_step(plan_id) is None


def test_the_degraded_reader_requires_each_scopes_newest_row_to_be_green(plan_context, monkeypatch):
    """No whole-tree gate row: one scope's green never admits another scope's red.

    Rows `quality-gate bundle-a` red then `quality-gate bundle-b` green at tree T must
    refuse both completion claims — the degraded reader reads the newest row of EACH
    distinct scope, not the newest row across scopes.
    """
    plan_id = 'mark-step-build-verdict-degraded-two-bundles'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate bundle-a', status='error'),
            _build_row(plan_id, command_args='quality-gate bundle-b', status='success'),
        ],
    )

    done = _mark(plan_id)
    assert done['status'] == 'error', done
    assert done['error'] == 'build_verdict_not_success'
    assert done['build_status'] == 'error'
    assert _persisted_step(plan_id) is None

    skipped = cmd_mark_step_done(
        _args(plan_id, '6-finalize', _GATED_STEP, 'skipped', display_detail='gate arms did not run')
    )
    assert skipped['status'] == 'error', skipped
    assert skipped['error'] == 'build_verdict_not_success'
    assert _persisted_step(plan_id) is None


def test_the_degraded_reader_admits_a_same_scope_rerun_and_another_scope(plan_context, monkeypatch):
    """The newer row of a scope decides that scope: a red then green rerun is superseded."""
    plan_id = 'mark-step-build-verdict-degraded-rerun'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate bundle-a', status='error'),
            _build_row(plan_id, command_args='quality-gate bundle-a', status='success'),
            _build_row(plan_id, command_args='quality-gate bundle-b', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_the_degraded_reader_refuses_over_an_unreadable_arm_row(plan_context, monkeypatch):
    """In the degraded shape a row whose arm does not parse still blocks when scoped.

    There the reader goes looking for a whole-tree gate row among scoped ones, so a row
    whose arm does not parse may be that very run: a newer scoped green does not step
    over it. Only a later readable whole-tree success of the same arm clears it.
    """
    plan_id = 'mark-step-build-verdict-degraded-unreadable'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='error'),
            _build_row(plan_id, command_args='quality-gate plan-marshall', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    assert _persisted_step(plan_id) is None


def test_a_tree_observed_only_by_a_narrower_arm_is_refused(plan_context, monkeypatch):
    """A scoped observation of the tree is not a whole-tree gate verdict for it."""
    plan_id = 'mark-step-build-verdict-narrow-only'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success', worktree_sha=_OTHER_TREE_SHA),
            _build_row(plan_id, command_args='module-tests', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_no_whole_tree_gate_row'
    assert _persisted_step(plan_id) is None


def test_a_restamp_over_a_tree_observed_only_narrowly_is_refused(plan_context, monkeypatch):
    """The re-stamp path refuses the same state: a narrower observation is not the gate."""
    plan_id = 'mark-step-build-restamp-narrow-only'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args='module-tests', status='success', worktree_sha=moved_tree),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_no_whole_tree_gate_row'


def test_an_older_unreadable_arm_row_does_not_block_a_later_same_arm_gate_row(plan_context, monkeypatch):
    """A later success of the SAME WHOLE arm clears the old unparseable row.

    REWRITTEN (PLAN-LB-219 D7): the arm now includes profile and ``-D``
    arguments, so a plain ``quality-gate`` success no longer clears an
    unreadable ``quality-gate -Ppre-commit`` row (the profile difference keeps
    it standing); only a success of the same whole arm clears it. The matched
    control below shows the same-whole-arm success admitting the step.
    """
    plan_id = 'mark-step-build-verdict-old-unreadable'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='quality-gate -Ppre-commit', status='error'),
            _build_row(plan_id, command_args='quality-gate', status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_unreadable'
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate'),
            _build_row(plan_id, notation=_MAVEN, command_args='quality-gate -Ppre-commit', status='error'),
            _build_row(plan_id, notation=_MAVEN, command_args='quality-gate -Ppre-commit', status='success'),
        ],
    )
    admitted = _mark(plan_id)
    assert admitted['status'] == 'success', admitted
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_an_unreadable_arm_beside_a_green_status_admits(plan_context, monkeypatch):
    """A rejected canonical beside ``success`` is vouched for by that status.

    The unknown arm could be the gate, a scoped gate or a narrower arm; every one of
    those is green at this tree, so refusing would refuse a tree nothing contradicts.
    """
    plan_id = 'mark-step-build-verdict-unreadable-arm-green'
    _make_plan(plan_id)
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='success'),
        ],
    )

    result = _mark(plan_id)

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_a_green_verify_row_admits_the_gate(plan_context, monkeypatch):
    """``verify`` chains the quality gate, so a green whole-tree run is the gate."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN, command_args='verify')])

    result = _mark()

    assert result['status'] == 'success', result
    assert _persisted_step()['outcome'] == 'done'


def test_a_ledger_with_only_a_narrower_arm_is_refused(plan_context, monkeypatch):
    """No gate row at all means no row can be read as the gate's verdict."""
    _make_plan(_PLAN)
    _seed_build_rows(monkeypatch, [_build_row(_PLAN, command_args='module-tests')])

    result = _mark()

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_no_gate_arm'
    assert _persisted_step() is None


def test_the_restamp_ignores_another_plans_newest_gate_row(plan_context, monkeypatch):
    """Another plan's red gate row says nothing about this plan's own gate."""
    plan_id = 'mark-step-build-restamp-foreign-row'
    other_plan = 'some-other-plan'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, status='success'),
            _build_row(other_plan, status='error'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_the_restamp_refuses_when_this_plans_own_gate_row_is_red(plan_context, monkeypatch):
    """A foreign green row cannot stand in for this plan's own red gate row."""
    plan_id = 'mark-step-build-restamp-own-red'
    other_plan = 'some-other-plan'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, status='error'),
            _build_row(other_plan, status='success'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_restamp_not_success'
    assert result['build_status'] == 'error'


def test_the_restamp_reads_this_plans_newest_narrower_arm_row(plan_context, monkeypatch):
    """A newer red narrower arm of this plan refuses the anchor move.

    The re-stamp applies the same rule as first completion: a row is superseded only by
    a later row of the same arm, scope and goal set, and every row in the read set not
    superseded must carry a readable ``success``. A newer red ``module-tests`` row is
    unsuperseded, so
    the anchor move is refused and the record keeps its earlier detail.
    """
    plan_id = 'mark-step-build-restamp-narrow-arm'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args='module-tests', status='error'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_restamp_not_success'
    assert result['build_status'] == 'error'
    assert _persisted_step(plan_id)['display_detail'] == 'gate green'


def test_the_restamp_admits_when_the_later_own_observation_is_green(plan_context, monkeypatch):
    """The positive control: a newer green narrower arm is not a red, so it blocks nothing."""
    plan_id = 'mark-step-build-restamp-narrow-arm-green'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args='module-tests', status='success'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_the_restamp_admits_a_red_superseded_by_a_later_green_of_the_same_arm(plan_context, monkeypatch):
    """A red that a later green of the SAME arm and scope supersedes does not refuse.

    Own rows after the gate row: `module-tests` red then `module-tests` green. The
    newer row of that scope decides, and the re-stamp applies the same rule rather than
    refusing on the superseded red.
    """
    plan_id = 'mark-step-build-restamp-superseded-red'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args='module-tests', status='error'),
            _build_row(plan_id, command_args='module-tests', status='success'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['display_detail'] == 'gate green at the committed head'


def test_the_restamp_supersedes_a_rerun_with_reordered_modules(plan_context, monkeypatch):
    """The scope is a SET: `-pl a,b` and `-pl b,a` name the same module scope.

    A red ``module-tests -pl a,b`` followed by a green ``module-tests -pl b,a`` is the
    same-scope rerun the newer row decides, so the re-stamp must not refuse on it.
    """
    plan_id = 'mark-step-build-restamp-module-order'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args='module-tests -pl a,b', status='error'),
            _build_row(plan_id, command_args='module-tests -pl b,a', status='success'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'success', result


def test_the_restamp_refuses_when_the_later_observation_is_a_red_scoped_gate(plan_context, monkeypatch):
    """A later module-scoped gate row is an observation too: a red one refuses the move."""
    plan_id = 'mark-step-build-restamp-scoped-red'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args='quality-gate plan-marshall', status='error'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_restamp_not_success'


def test_the_restamp_refuses_a_red_row_whose_arm_cannot_be_read(plan_context, monkeypatch):
    """An unreadable arm beside a non-success status conceals a failed build.

    A green status with no readable arm vouches for itself (see the companion test
    below), but an unreadable arm whose status is red names no arm and no success, so
    the anchor move is refused exactly as the completion reader refuses it.
    """
    plan_id = 'mark-step-build-restamp-unreadable-arm'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='error'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_restamp_unreadable'


def test_the_restamp_admits_a_green_row_whose_arm_cannot_be_read(plan_context, monkeypatch):
    """A readable ``success`` with an unreadable arm vouches for itself, at the re-stamp too.

    The re-stamp shares the first-completion predicate: a row is superseded only by a
    later same-identity row, and every row in the read set not superseded must carry a
    readable
    ``success``. A green ``quality-gate --fix`` row is a success whichever arm it ran,
    so it admits exactly where first completion admits.
    """
    plan_id = 'mark-step-build-restamp-unreadable-arm-green'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args=_UNREADABLE_GATE_ARGS, status='success'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


def test_a_later_green_observation_does_not_clear_an_earlier_red_one(plan_context, monkeypatch):
    """The refusal names the non-green observation even when a green row follows it.

    Switching arms does not supersede a failure: the red row is still this plan's newest
    non-green observation, so the anchor move is refused and the payload names that row.
    """
    plan_id = 'mark-step-build-restamp-red-then-green'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])
    assert _mark(plan_id)['status'] == 'success'

    moved_tree = _MOVED_TREE_SHA
    _seed_build_rows(
        monkeypatch,
        [
            _build_row(plan_id, command_args='quality-gate', status='success'),
            _build_row(plan_id, command_args='module-tests', status='error', log_file='.plan/temp/red.log'),
            _build_row(plan_id, command_args='coverage', status='success'),
        ],
        current_sha=moved_tree,
    )

    result = _mark(plan_id, display_detail='gate green at the committed head')

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_restamp_not_success'
    assert result['build_status'] == 'error'
    assert result['log_file'] == '.plan/temp/red.log'
    assert 'newest non-green own build observation' in result['message']


def test_the_verdict_refuses_when_this_plan_has_no_gate_row(plan_context, monkeypatch):
    """Without an own gate observation, neither a completion nor a re-anchor rests on anything."""
    plan_id = 'mark-step-build-restamp-no-own'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row('some-other-plan', worktree_sha=_OTHER_TREE_SHA)])

    result = _mark(plan_id)

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_no_own_gate_row'
    assert _persisted_step(plan_id) is None
