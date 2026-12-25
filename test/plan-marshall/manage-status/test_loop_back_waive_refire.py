#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the ``loop-back waive-refire`` verb of manage-status.

The verb records one operator decision and nothing else, so the properties pinned
here are the ones that keep it that narrow:

* a step completed at an earlier head gains ``refire_waiver = {head, basis}`` and
  its record is otherwise unchanged; no finding is resolved and no step is closed;
* every input is validated before the first write, and a list with one step that
  cannot be waived is refused as a whole;
* the head must be the full SHA of the plan worktree's current HEAD, and a HEAD
  that cannot be read refuses rather than admits;
* a repeated call changes nothing, and a stamp that could not be taken is reported
  with nothing written.

Every call is built by the script's own parser, and each test uses its own
``plan_id`` so no test reads another's status document.
"""

from __future__ import annotations

import copy
import importlib
import sys
from argparse import Namespace
from types import SimpleNamespace
from typing import Any, cast

import pytest
from _mark_step_done_fixtures import _tmp_repo_two_heads

from conftest import load_script_module, parse_ns

_lifecycle = load_script_module('plan-marshall', 'manage-status', '_cmd_lifecycle.py', '_waive_refire_lifecycle')
_status_core = load_script_module('plan-marshall', 'manage-status', '_status_core.py', '_waive_refire_status_core')

read_status = _status_core.read_status
write_status = _status_core.write_status

_PHASE = '6-finalize'
_STEP = 'functional-review'
_OTHER_STEP = 'pre-push-quality-gate'
_RATIONALE = 'the last commit only rewords a comment'
_LOG_MARKER = 'loop-back-waive-refire'


def _done_record(head: str) -> dict[str, Any]:
    """A completed record carrying every optional key a waiver must leave alone."""
    return {
        'outcome': 'done',
        'display_detail': 'review closed with no blocking finding',
        'head_at_completion': head,
        'facts': {'may_close': 'yes', 'acceptance': 'accepted'},
        'firing_count': 2,
        'prior_firings': [{'outcome': 'loop_back', 'loop_back_target': _PHASE, 'loop_back_cause': 'fix'}],
    }


def _parse(plan_id: str, steps: list[str], head: str, rationale: str = _RATIONALE) -> Namespace:
    step_args = [token for step in steps for token in ('--step', step)]
    return parse_ns(
        'plan-marshall',
        'manage-status',
        'manage-status.py',
        'loop-back',
        'waive-refire',
        '--plan-id',
        plan_id,
        *step_args,
        '--head',
        head,
        '--rationale',
        rationale,
        register=False,
    )


def _handler() -> Any:
    """The module the parsed command dispatches into, where its seams are bound."""
    return importlib.import_module('_cmd_loop_back')


def _call(args: Namespace) -> dict[str, Any]:
    result = args.func(args)
    assert result is not None
    return cast(dict[str, Any], result)


@pytest.fixture
def heads(tmp_path, monkeypatch) -> SimpleNamespace:
    """A real repository at ``current``, with ``earlier`` as its previous commit."""
    current, earlier = _tmp_repo_two_heads(tmp_path, monkeypatch)
    return SimpleNamespace(current=current, earlier=earlier, repo=tmp_path / 'two-heads-repo')


@pytest.fixture
def waive(plan_context, heads, monkeypatch):
    """Call the verb with the plan's worktree pinned to the real repository."""

    def _waive(plan_id: str, steps: list[str], head: str | None = None, rationale: str = _RATIONALE) -> dict[str, Any]:
        args = _parse(plan_id, steps, heads.current if head is None else head, rationale)
        monkeypatch.setattr(
            _handler(),
            'resolve_plan_context',
            lambda _plan_id, *, ensure=True: SimpleNamespace(worktree_path=str(heads.repo)),
            raising=False,
        )
        return _call(args)

    return _waive


def _make_plan(plan_id: str, records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Create a plan holding ``records`` and return its status document."""
    _lifecycle.cmd_create(
        Namespace(
            plan_id=plan_id,
            title='Waive Re-fire Test',
            phases='1-init,2-refine,3-outline,4-plan,5-execute,6-finalize',
            force=False,
        )
    )
    status = read_status(plan_id)
    status.setdefault('metadata', {})['phase_steps'] = {_PHASE: copy.deepcopy(records)}
    write_status(plan_id, status)
    return cast(dict[str, Any], read_status(plan_id))


def _records(plan_id: str) -> dict[str, Any]:
    return cast(dict[str, Any], read_status(plan_id)['metadata']['phase_steps'][_PHASE])


def _status_bytes(plan_id: str) -> bytes:
    return cast(bytes, _status_core.get_status_path(plan_id).read_bytes())


def _waiver_lines(plan_id: str) -> list[str]:
    """The decision-log messages the verb wrote for ``plan_id``."""
    logging = sys.modules[_handler().log_decision.__module__]
    logged = logging.read_decision_log(plan_id)
    assert logged['status'] == 'success', logged
    return [entry['message'] for entry in logged['entries'] if _LOG_MARKER in entry['message']]


# =============================================================================
# The waiver itself
# =============================================================================


def test_a_step_validated_at_an_earlier_head_is_waived_and_only_the_waiver_is_added(waive, heads):
    """One call stamps the waiver at the current head and changes nothing else in the document."""
    plan_id = 'waive-refire-earlier-head'
    before = _make_plan(plan_id, {_STEP: _done_record(heads.earlier), _OTHER_STEP: _done_record(heads.earlier)})

    result = waive(plan_id, [_STEP])

    assert result['status'] == 'success', result
    assert result['waived_steps'] == [_STEP]
    assert result['head'] == heads.current
    assert _RATIONALE in result['basis']
    assert result['changed'] is True
    after = read_status(plan_id)
    waiver = after['metadata']['phase_steps'][_PHASE][_STEP].pop('refire_waiver')
    assert waiver == {'head': heads.current, 'basis': result['basis']}
    # The unnamed step gained no waiver, and no other key of the document moved.
    for document in (before, after):
        document.pop('updated', None)
    assert after == before


def test_a_close_at_the_same_unvalidated_head_is_still_refused(plan_context, heads):
    """Matched control: the same step at the same head, asked for through a close."""
    plan_id = 'waive-refire-close-control'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier), _OTHER_STEP: _done_record(heads.earlier)})
    before = _status_bytes(plan_id)
    args = parse_ns(
        'plan-marshall',
        'manage-status',
        'manage-status.py',
        'loop-back',
        'close',
        '--plan-id',
        plan_id,
        '--step',
        _STEP,
        '--head',
        heads.current,
        '--rationale',
        _RATIONALE,
        '--waive-refire',
        _OTHER_STEP,
        register=False,
    )

    result = _call(args)

    assert result['error'] == 'close_head_not_validated', result
    assert _status_bytes(plan_id) == before


def test_a_waiver_leaves_a_pending_finding_pending(waive, heads):
    """The verb accepts nothing: the step's own state finding is not resolved either."""
    plan_id = 'waive-refire-finding-stays'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier)})
    import _findings_core as findings

    filed = findings.add_qgate_finding(
        plan_id, _PHASE, 'qgate', 'bug', 'state finding', 'detail', severity='warning', rule=f'{_STEP}-state'
    )
    assert filed['status'] == 'success', filed

    assert waive(plan_id, [_STEP])['status'] == 'success'

    pending = findings.query_qgate_findings(plan_id, _PHASE, resolution='pending')
    assert [finding['hash_id'] for finding in pending['findings']] == [filed['hash_id']]


def test_a_prefixed_and_a_repeated_step_name_are_one_waiver(waive, heads):
    """Both spellings of one step reach its record once, under the canonical key."""
    plan_id = 'waive-refire-canonical'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier)})

    result = waive(plan_id, [f'default:{_STEP}', _STEP])

    assert result['waived_steps'] == [_STEP]
    assert list(_records(plan_id)) == [_STEP]


# =============================================================================
# Refusals — validated before the first write
# =============================================================================


@pytest.mark.parametrize('outcome', [None, 'loop_back', 'failed', 'skipped'])
def test_a_step_with_no_done_record_is_refused(waive, heads, outcome):
    """There is no completion to keep, so there is no re-fire to waive."""
    plan_id = f'waive-refire-no-done-{str(outcome).replace("_", "-").lower()}'
    record = {**_done_record(heads.earlier), 'outcome': outcome}
    _make_plan(plan_id, {_STEP: record} if outcome else {})
    before = _status_bytes(plan_id)

    result = waive(plan_id, [_STEP])

    assert result['error'] == 'step_not_waivable', result
    assert result['not_waivable'] == [_STEP]
    assert _status_bytes(plan_id) == before


@pytest.mark.parametrize(
    ('other_outcome', 'waived'),
    [('loop_back', []), ('done', [_STEP, _OTHER_STEP])],
    ids=['mixed-refused', 'control-both-done'],
)
def test_a_list_is_waived_whole_or_not_at_all(waive, heads, other_outcome, waived):
    """One step that cannot be waived refuses the list; the same list of done steps lands."""
    plan_id = f'waive-refire-list-{other_outcome.replace("_", "-")}'
    other = {**_done_record(heads.earlier), 'outcome': other_outcome}
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier), _OTHER_STEP: other})
    before = _status_bytes(plan_id)

    result = waive(plan_id, [_STEP, _OTHER_STEP])

    stamped = [step for step, record in _records(plan_id).items() if 'refire_waiver' in record]
    assert stamped == waived
    if waived:
        assert result['waived_steps'] == waived
    else:
        assert result['error'] == 'step_not_waivable', result
        assert result['not_waivable'] == [_OTHER_STEP]
        assert _status_bytes(plan_id) == before


@pytest.mark.parametrize(
    ('spell', 'code'),
    [
        (lambda heads: heads.current[:9], 'invalid_head'),
        (lambda heads: 'HEAD', 'invalid_head'),
        (lambda heads: heads.earlier, 'head_not_current'),
    ],
    ids=['abbreviated', 'symbolic', 'full-sha-of-another-commit'],
)
def test_a_head_that_is_not_the_current_full_sha_is_refused(waive, heads, spell, code):
    """A waiver at any other head would be void the moment it was read."""
    plan_id = f'waive-refire-head-{code.replace("_", "-")}-{len(spell(heads))}'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier)})
    before = _status_bytes(plan_id)

    result = waive(plan_id, [_STEP], head=spell(heads))

    assert result['error'] == code, result
    assert _status_bytes(plan_id) == before


def test_an_unreadable_worktree_head_is_refused_not_assumed_current(waive, heads, tmp_path):
    """With no HEAD to compare against, the named head is unproven and nothing is written."""
    plan_id = 'waive-refire-head-unreadable'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier)})
    before = _status_bytes(plan_id)
    heads.repo = tmp_path / 'no-such-worktree'

    result = waive(plan_id, [_STEP])

    assert result['error'] == 'worktree_head_unreadable', result
    assert _status_bytes(plan_id) == before


@pytest.mark.parametrize('blank', ['', '   ', '\t\n'])
def test_a_blank_rationale_is_refused(waive, heads, blank):
    """A waiver nobody can explain is not a recorded decision."""
    plan_id = f'waive-refire-blank-{len(blank)}'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier)})
    before = _status_bytes(plan_id)

    result = waive(plan_id, [_STEP], rationale=blank)

    assert result['error'] == 'blank_rationale', result
    assert _status_bytes(plan_id) == before
    assert _waiver_lines(plan_id) == []


# =============================================================================
# Repeats, contention and the decision log
# =============================================================================


@pytest.mark.parametrize(
    ('second_rationale', 'changed'),
    [(_RATIONALE, False), ('a second look changed the reason', True)],
    ids=['identical-call', 'control-new-rationale'],
)
def test_a_repeated_call_is_idempotent(waive, heads, second_rationale, changed):
    """The identical call writes and logs nothing; one that says something new does both."""
    plan_id = f'waive-refire-repeat-{str(changed).lower()}'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier)})
    assert waive(plan_id, [_STEP])['changed'] is True
    before = _status_bytes(plan_id)

    result = waive(plan_id, [_STEP], rationale=second_rationale)

    assert result['status'] == 'success', result
    assert result['waived_steps'] == [_STEP]
    assert result['changed'] is changed
    assert (_status_bytes(plan_id) != before) is changed
    assert second_rationale in _records(plan_id)[_STEP]['refire_waiver']['basis']
    assert len(_waiver_lines(plan_id)) == (2 if changed else 1)


def test_a_status_guard_that_times_out_is_reported_and_nothing_is_written(waive, heads, monkeypatch):
    """A stamp that could not take the guard is an error naming every step it owed."""
    plan_id = 'waive-refire-guard-timeout'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier), _OTHER_STEP: _done_record(heads.earlier)})
    before = _status_bytes(plan_id)

    def _guard_never_frees(_path: Any, _mutate: Any) -> Any:
        raise TimeoutError('the status guard is held')

    monkeypatch.setattr(_handler(), 'rmw_json', _guard_never_frees)

    result = waive(plan_id, [_STEP, _OTHER_STEP])

    assert result['error'] == 'waiver_not_recorded', result
    assert result['waived_steps'] == []
    assert len(result['waiver_refusals']) == 2
    assert all('the status guard is held' in refusal for refusal in result['waiver_refusals'])
    assert _status_bytes(plan_id) == before
    assert _waiver_lines(plan_id) == []


def test_a_step_re_fired_before_the_stamp_refuses_the_whole_list(waive, heads, monkeypatch):
    """The list is judged again under the guard, so a late re-fire leaves no partial waiver."""
    plan_id = 'waive-refire-late-refire'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier), _OTHER_STEP: _done_record(heads.earlier)})
    handler = _handler()
    real_rmw_json = handler.rmw_json

    def _re_fire_then_update(path: Any, mutate: Any) -> Any:
        status = read_status(plan_id)
        status['metadata']['phase_steps'][_PHASE][_OTHER_STEP]['outcome'] = 'loop_back'
        write_status(plan_id, status)
        return real_rmw_json(path, mutate)

    monkeypatch.setattr(handler, 'rmw_json', _re_fire_then_update)

    result = waive(plan_id, [_STEP, _OTHER_STEP])

    assert result['error'] == 'waiver_not_recorded', result
    assert len(result['waiver_refusals']) == 1 and _OTHER_STEP in result['waiver_refusals'][0]
    assert all('refire_waiver' not in record for record in _records(plan_id).values())


def test_a_waiver_writes_one_decision_line_naming_the_steps_the_head_and_the_reason(waive, heads):
    """The operator's decision is in the decision log, not only on the record."""
    plan_id = 'waive-refire-decision-line'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier), _OTHER_STEP: _done_record(heads.earlier)})

    result = waive(plan_id, [_STEP, _OTHER_STEP])

    assert result['decision_logged'] is True
    lines = _waiver_lines(plan_id)
    assert len(lines) == 1, lines
    for fact in (_STEP, _OTHER_STEP, heads.current, _RATIONALE):
        assert fact in lines[0]


def test_a_log_write_that_fails_leaves_the_waiver_in_place_and_is_reported(waive, heads, monkeypatch):
    """The waiver is persisted before the line is written, and survives its failure."""
    plan_id = 'waive-refire-log-raises'
    _make_plan(plan_id, {_STEP: _done_record(heads.earlier)})

    def _raise(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise OSError('decision log is not writable')

    monkeypatch.setattr(_handler(), 'log_decision', _raise)

    result = waive(plan_id, [_STEP])

    assert result['status'] == 'success', result
    assert result['decision_logged'] is False
    assert 'decision log is not writable' in result['decision_log_error']
    assert _records(plan_id)[_STEP]['refire_waiver']['head'] == heads.current
