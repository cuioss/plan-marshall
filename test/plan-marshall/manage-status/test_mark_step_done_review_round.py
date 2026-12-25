#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A review step is ``done`` only at a head its own closing round graded.

``mark-step-done --outcome done`` on the two finalize review steps reads the round
``review_support validate`` recorded for that review kind. Each refusal here is
paired with a control that differs in the one variable the refusal is about, and
every refused call is checked to leave ``status.json`` byte-identical.

The command lines run through the script's own parser, so a flag a caller can pass
is a flag these tests can pass. The operator close is the one route that rests on no
closing round, and it is driven through its own handler.
"""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path
from typing import Any

import _criteria_snapshot
import _review_support_attribution
import pytest
import review_support
from _mark_step_done_fixtures import _args, _make_plan, _tmp_repo_two_heads, cmd_mark_step_done, read_status

from conftest import load_script_module, parse_ns

_loop_back = load_script_module('plan-marshall', 'manage-status', '_cmd_loop_back.py', '_review_round_loop_back')

PLAN_ID = 'review-round-plan'
PHASE = '6-finalize'
FUNCTIONAL = 'functional-review'
CODE = 'code-review'
#: Each review step with its review kind and the key its round is recorded under.
ROUND_KEYS = {
    FUNCTIONAL: ('functional', 'review_round_functional'),
    CODE: ('code', 'review_round_code'),
}
BOTH_STEPS = pytest.mark.parametrize('step', [FUNCTIONAL, CODE])
DIGEST = 'd' * 64
OVERRIDE_FACTS = ('--fact', 'may_close=operator_override', '--fact', 'acceptance=operator_override')


class Heads:
    """The plan's two real commits: the current head and the one before it."""

    def __init__(self, new: str, old: str, status_path: Path) -> None:
        self.new, self.old, self.status_path = new, old, status_path


@pytest.fixture
def heads(plan_context: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Heads:
    new, old = _tmp_repo_two_heads(tmp_path, monkeypatch)
    _make_plan(PLAN_ID)
    return Heads(new, old, plan_context.plan_dir_for(PLAN_ID) / 'status.json')


def _round(step: str, head: str, **overrides: Any) -> dict[str, Any]:
    record = {'kind': ROUND_KEYS[step][0], 'head': head, 'may_close': True, 'digest': DIGEST}
    record.update(overrides)
    return record


def _record(step: str, record: Any) -> None:
    """Store ``record`` as the step's round through the status record's own guarded writer."""
    assert _criteria_snapshot.record_integrity(PLAN_ID, **{ROUND_KEYS[step][1]: record})


def _mark(step: str, head: str, *extra: str, outcome: str = 'done', phase: str = PHASE) -> dict[str, Any]:
    result = cmd_mark_step_done(
        parse_ns(
            'plan-marshall',
            'manage-status',
            'manage-status.py',
            'mark-step-done',
            '--plan-id',
            PLAN_ID,
            '--phase',
            phase,
            '--step',
            step,
            '--outcome',
            outcome,
            '--display-detail',
            'review round finished',
            '--head-at-completion',
            head,
            *extra,
            register=False,
        )
    )
    assert result is not None
    return dict(result)


def _step_record(step: str, phase: str = PHASE) -> dict[str, Any]:
    record: dict[str, Any] = read_status(PLAN_ID)['metadata']['phase_steps'][phase][step]
    return record


def _assert_refused(result: dict[str, Any], code: str, claimed: str, recorded: str) -> None:
    assert (result['status'], result.get('error')) == ('error', code), result
    assert (result['claimed_head'], result['recorded_head']) == (claimed, recorded)
    assert claimed in result['message']
    assert recorded in result['message']


# --- the round decides the first completion ------------------------------------------------


@BOTH_STEPS
def test_a_closing_round_at_the_claimed_head_is_accepted(heads: Heads, step: str) -> None:
    _record(step, _round(step, heads.new))

    result = _mark(step, heads.new)

    assert result['status'] == 'success', result
    assert _step_record(step)['head_at_completion'] == heads.new


@BOTH_STEPS
def test_a_round_at_an_earlier_head_is_refused_naming_both_heads(heads: Heads, step: str) -> None:
    _record(step, _round(step, heads.old))
    before = heads.status_path.read_bytes()

    result = _mark(step, heads.new)

    _assert_refused(result, 'review_round_other_head', heads.new, heads.old)
    assert heads.status_path.read_bytes() == before


@BOTH_STEPS
def test_a_non_closing_round_at_the_claimed_head_is_refused(heads: Heads, step: str) -> None:
    _record(step, _round(step, heads.new, may_close=False))
    before = heads.status_path.read_bytes()

    result = _mark(step, heads.new)

    _assert_refused(result, 'review_round_not_closing', heads.new, heads.new)
    assert heads.status_path.read_bytes() == before


@BOTH_STEPS
def test_no_recorded_round_is_refused_and_names_the_next_round_as_the_remedy(heads: Heads, step: str) -> None:
    before = heads.status_path.read_bytes()

    result = _mark(step, heads.new)

    _assert_refused(result, 'review_round_absent', heads.new, 'none')
    assert 'next review round' in result['message']
    assert heads.status_path.read_bytes() == before


@pytest.mark.parametrize(('step', 'other'), [(FUNCTIONAL, CODE), (CODE, FUNCTIONAL)])
def test_the_other_kinds_closing_round_does_not_stand_in(heads: Heads, step: str, other: str) -> None:
    _record(other, _round(other, heads.new))
    before = heads.status_path.read_bytes()

    assert _mark(step, heads.new)['error'] == 'review_round_absent'
    assert heads.status_path.read_bytes() == before
    assert _mark(other, heads.new)['status'] == 'success'


def test_a_round_whose_head_was_unresolvable_never_matches(heads: Heads) -> None:
    _record(FUNCTIONAL, _round(FUNCTIONAL, 'unknown'))
    before = heads.status_path.read_bytes()

    result = _mark(FUNCTIONAL, heads.new)

    _assert_refused(result, 'review_round_other_head', heads.new, 'unknown')
    assert heads.status_path.read_bytes() == before


@BOTH_STEPS
def test_the_prefixed_step_name_rests_on_the_same_round(heads: Heads, step: str) -> None:
    """The workflows name a built-in step ``default:{step}``; the prefix is no way around the round."""
    before = heads.status_path.read_bytes()

    assert _mark(f'default:{step}', heads.new)['error'] == 'review_round_absent'
    assert heads.status_path.read_bytes() == before

    _record(step, _round(step, heads.new))
    assert _mark(f'default:{step}', heads.new)['status'] == 'success'


# --- an unreadable record is unobserved, never a round -------------------------------------


@pytest.mark.parametrize(
    'damage',
    [
        pytest.param({'head': None}, id='head-null'),
        pytest.param({'head': ''}, id='head-blank'),
        pytest.param({'may_close': 'true'}, id='may-close-is-text'),
        pytest.param({'may_close': None}, id='may-close-null'),
        pytest.param({'kind': 'code'}, id='other-kind'),
    ],
)
def test_a_record_with_an_unreadable_field_is_refused_as_unobserved(heads: Heads, damage: dict[str, Any]) -> None:
    _record(FUNCTIONAL, {**_round(FUNCTIONAL, heads.new), **damage})
    before = heads.status_path.read_bytes()

    result = _mark(FUNCTIONAL, heads.new)

    assert result.get('error') == 'review_round_unreadable', result
    assert result['claimed_head'] == heads.new
    assert heads.status_path.read_bytes() == before


@pytest.mark.parametrize(
    'block', ['text', ['list'], {ROUND_KEYS[FUNCTIONAL][1]: 'text'}], ids=['str', 'list', 'record']
)
def test_a_store_of_the_wrong_shape_is_refused_as_unobserved(heads: Heads, block: Any) -> None:
    status = json.loads(heads.status_path.read_text(encoding='utf-8'))
    status.setdefault('metadata', {})['criteria_integrity'] = block
    heads.status_path.write_text(json.dumps(status), encoding='utf-8')
    before = heads.status_path.read_bytes()

    result = _mark(FUNCTIONAL, heads.new)

    _assert_refused(result, 'review_round_unreadable', heads.new, 'unknown')
    assert heads.status_path.read_bytes() == before


# --- a re-stamp and a forced write rest on the same round ----------------------------------


@BOTH_STEPS
def test_a_done_record_is_not_re_stamped_at_a_head_without_a_round(heads: Heads, step: str) -> None:
    _record(step, _round(step, heads.old))
    assert _mark(step, heads.old)['status'] == 'success'
    before = heads.status_path.read_bytes()

    refused = _mark(step, heads.new, '--no-completion-log')

    _assert_refused(refused, 'review_round_other_head', heads.new, heads.old)
    assert heads.status_path.read_bytes() == before

    _record(step, _round(step, heads.new))
    assert _mark(step, heads.new, '--no-completion-log')['status'] == 'success'
    assert _step_record(step)['head_at_completion'] == heads.new


@BOTH_STEPS
def test_force_does_not_waive_the_round(heads: Heads, step: str) -> None:
    before = heads.status_path.read_bytes()

    assert _mark(step, heads.new, '--force')['error'] == 'review_round_absent'
    assert heads.status_path.read_bytes() == before

    _record(step, _round(step, heads.new))
    assert _mark(step, heads.new, '--force')['status'] == 'success'


# --- every other outcome, step and phase is untouched --------------------------------------


@BOTH_STEPS
@pytest.mark.parametrize(
    ('outcome', 'extra'),
    [('failed', ()), ('skipped', ()), ('loop_back', ('--loop-back-target', '6-finalize'))],
)
def test_another_outcome_needs_no_round(heads: Heads, step: str, outcome: str, extra: tuple[str, ...]) -> None:
    assert _mark(step, heads.new, *extra, outcome=outcome)['status'] == 'success'
    assert _step_record(step)['outcome'] == outcome


def test_another_step_and_another_phase_need_no_round(heads: Heads) -> None:
    assert _mark('push', heads.new)['status'] == 'success'
    assert _mark(FUNCTIONAL, heads.new, phase='5-execute')['status'] == 'success'


# --- the operator close is exempt by its route ---------------------------------------------


@BOTH_STEPS
def test_the_operator_close_records_done_without_a_closing_round(heads: Heads, step: str) -> None:
    _record(step, _round(step, heads.new, may_close=False))
    looped = _mark(step, heads.new, '--loop-back-target', '6-finalize', outcome='loop_back')
    assert looped['status'] == 'success'
    before = heads.status_path.read_bytes()
    assert _mark(step, heads.new)['error'] == 'review_round_not_closing'
    assert heads.status_path.read_bytes() == before

    closed = _loop_back.cmd_loop_back_close(
        Namespace(
            plan_id=PLAN_ID,
            step=step,
            head=heads.new,
            rationale='the operator accepts the residual findings',
            accept=None,
            waive_refire=None,
        )
    )

    assert closed is not None
    assert closed['status'] == 'success', closed
    assert _step_record(step)['facts']['may_close'] == 'operator_override'


@BOTH_STEPS
def test_no_command_line_reaches_the_close_exemption(heads: Heads, step: str) -> None:
    """From the state the operator close succeeds in, its facts typed beside every flag are refused."""
    _record(step, _round(step, heads.new, may_close=False))
    assert _mark(step, heads.new, '--loop-back-target', '6-finalize', outcome='loop_back')['status'] == 'success'
    before = heads.status_path.read_bytes()

    result = _mark(
        step,
        heads.new,
        *OVERRIDE_FACTS,
        '--fact',
        'work_performed=true',
        '--force',
        '--no-completion-log',
        '--build-verdict-override',
        'operator decided',
        '--operator-answer',
        'close',
        '--override-label',
        'close',
    )

    assert result['error'] == 'review_round_not_closing'
    assert heads.status_path.read_bytes() == before


def test_an_in_process_call_without_the_override_facts_is_not_exempt(heads: Heads) -> None:
    before = heads.status_path.read_bytes()

    result = cmd_mark_step_done(
        _args(PLAN_ID, PHASE, FUNCTIONAL, 'done', display_detail='review finished', head_at_completion=heads.new)
    )

    assert result is not None
    assert result['error'] == 'review_round_absent'
    assert heads.status_path.read_bytes() == before


# --- the validator's record is the one the completion reads --------------------------------


@pytest.mark.parametrize('verified', [True, False], ids=['verified', 'no-verifier'])
def test_the_validators_own_record_decides_the_completion(
    heads: Heads, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verified: bool
) -> None:
    """The writer and the reader agree on the record; only a verified round admits the step."""
    monkeypatch.setattr(_review_support_attribution, 'resolve_live_worktree', lambda _plan_id: Path.cwd())
    monkeypatch.setattr(
        review_support, 'compute_test_integrity', lambda *_a, **_k: {'status': 'success', 'findings': []}
    )
    findings = tmp_path / 'findings.json'
    findings.write_text(
        json.dumps({'findings': [], 'domains_reviewed': ['python'], 'files_read': ['f.txt']}), encoding='utf-8'
    )
    verifier = tmp_path / 'verifier.json'
    verifier.write_text(json.dumps({'grading_supported': True, 'may_close': True, 'reason': 'ok'}), encoding='utf-8')
    answer = review_support.run_validate(PLAN_ID, 'code', str(findings), str(verifier) if verified else None)
    assert answer['may_close'] is verified
    before = heads.status_path.read_bytes()

    result = _mark(CODE, heads.new)

    if verified:
        assert result['status'] == 'success', result
    else:
        _assert_refused(result, 'review_round_not_closing', heads.new, heads.new)
        assert heads.status_path.read_bytes() == before
