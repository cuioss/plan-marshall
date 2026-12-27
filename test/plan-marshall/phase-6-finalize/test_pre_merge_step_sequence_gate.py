#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The merge barrier refuses while a manifest step ordered before it has no record.

``branch-cleanup`` (order 70) is the merge gate, but nothing until now asked
whether the steps the manifest orders BELOW it actually ran. A step skipped late
in a hand-driven final round, for example ``adr-propose`` (order 62), surfaced
only at the tail — after the merge and the worktree removal — through the
end-of-phase ``phase_steps_complete`` handshake.

``pre_merge_gate merge`` therefore sweeps ``phase_6.steps`` up to the
``branch-cleanup`` entry and asks the existing step-record assertion about each
of those steps. The load-bearing property under test is NEGATIVE: with any one
of them lacking a terminal record, the injected merge runner is NEVER invoked —
with the positive controls that a fully recorded sequence reaches it exactly
once, that a step the manifest never selected is not consulted at all, and that
a re-entry after the record lands admits the merge.
"""

from __future__ import annotations

import subprocess
import sys

import pytest
from toon_parser import serialize_toon

from conftest import load_script_module

gate = load_script_module('plan-marshall', 'phase-6-finalize', 'pre_merge_gate.py', register=False)

# Both route-parametrized cases bind gate.ROUTES, so an empty route set would turn
# each of them into a silent skip rather than a failure. Pin it non-empty at
# collection time (the harness-shape R5 non-vacuity guard).
assert len(gate.ROUTES) >= 1, 'pre_merge_gate.ROUTES is empty; the route-parametrized cases would vanish'

_PLAN_ID = 'lb157-plan'
_HEAD = 'c' * 40
_BRANCH_CLEANUP = 'default:branch-cleanup'

#: A phase-6 record that survives ``assert-step-recorded --require-terminal``.
_RECORDED = {'status': 'success', 'recorded': True, 'firing_count': 1}

_PARTICIPATION_COMPLETE = {
    'status': 'success',
    'participation_complete': True,
    'roster_read': True,
    'required_bots': ['coderabbit'],
    'optional_bots': [],
    'unproven_bots': [],
    'bot_states': [{'bot_kind': 'coderabbit', 'state': 'participated'}],
}

_NO_AUTHORIZATION = {
    'status': 'success',
    'any_authorized': False,
    'any_admissible': False,
    'authorized_kinds': [],
    'inadmissible_kinds': [],
    'lapsed_kinds': [],
}


@pytest.fixture(autouse=True)
def _merge_mutex_held(monkeypatch: pytest.MonkeyPatch) -> None:
    """Autouse: stand in for the merge-mutex reader, answering "held by this plan".

    Every case here is about the step sequence, so each one needs the mutex proof
    satisfied and none of them should depend on whether the machine running the
    suite happens to hold the real repository's ``.plan/local/merge.lock``. The
    proof itself has its own module (``test_pre_merge_gate_merge_lock_proof.py``).
    """
    monkeypatch.setattr(
        gate,
        '_merge_lock_holder_read',
        lambda: {'state': 'held', 'holder': _PLAN_ID, 'lock_path': '<test>'},
    )


class _Runner:
    """Recording merge-runner seam: returns a canned verb payload and logs every call."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, ci_args: list[str]) -> dict:
        self.calls.append(list(ci_args))
        return {'status': 'success', 'merged': True}


class _Spy:
    """Recording step-record seam: answers from a step -> verdict map, logging queries."""

    def __init__(self, records: dict[str, dict]) -> None:
        self.records = records
        self.asked: list[str] = []

    def __call__(self, step: str) -> dict:
        self.asked.append(step)
        verdict = self.records.get(step)
        if verdict is None:
            return _missing_record(step)
        return dict(verdict)


class _SpendingClock:
    """A monotonic stand-in the sweep reads, which a stubbed verb advances.

    The sweep's budget is real time it cannot wait out in a test, so the case
    substitutes this clock and has each stubbed verb spend the bound it was handed.
    ``spend`` is what makes a roster longer than the budget observable at once.
    """

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def spend(self, seconds: float) -> None:
        self.now += seconds


class _BudgetSpy(_Spy):
    """Step-record seam that spends one per-verb bound of budget on every query."""

    def __init__(self, records: dict[str, dict], clock: _SpendingClock) -> None:
        super().__init__(records)
        self.clock = clock

    def __call__(self, step: str) -> dict:
        self.clock.spend(gate._STEP_SEQUENCE_VERB_TIMEOUT_SECONDS)
        return super().__call__(step)


def _missing_record(step: str) -> dict:
    """The assertion's own refusal payload for a step with no terminal record."""
    return {
        'status': 'error',
        'error': 'step_record_missing',
        'phase': '6-finalize',
        'step': step,
        'recorded': False,
        'outcome': None,
        'message': f'No terminal record for step {step!r} in phase 6-finalize.',
    }


def _record(outcome: str) -> dict:
    """A terminal record with ``outcome`` (done / skipped / loop_back / failed)."""
    return {**_RECORDED, 'outcome': outcome}


def _manifest(*steps: str, status: str = 'success') -> dict:
    """A manifest read payload whose ``phase_6.steps`` is ``steps``, in order."""
    if status != 'success':
        return {'status': status, 'error': 'file_not_found', 'message': 'no manifest'}
    return {'status': 'success', 'plan_id': _PLAN_ID, 'phase_6': {'steps': list(steps)}}


def _merge(
    *,
    manifest: dict,
    records: dict[str, dict],
    route: str = 'safe-merge',
    clock: _SpendingClock | None = None,
):
    """Drive ``merge`` with the step-sequence sweep delegated to the production code.

    The sweep itself is stubbed through ``step_sequence_check`` — the merge-path
    seam — while the delegation runs the REAL :func:`pre_merge_gate._step_sequence_refusal`
    over stubbed manifest and step-record readers. That is what makes these cases
    exercise the production sweep rather than an assembled verdict, without a
    manifest file or a status document on disk.

    ``clock`` substitutes the sweep's budget clock; the step-record spy then spends
    one per-verb bound per query, which is how a roster outlasts the budget.
    """
    runner = _Runner()
    spy: _Spy = _BudgetSpy(records, clock) if clock is not None else _Spy(records)
    budget_kwargs = {'clock': clock} if clock is not None else {}
    result = gate.merge(
        _PLAN_ID,
        route=route,
        pr_number=42,
        project_dir='/abs/worktree',
        strategy='squash' if route == 'safe-merge' else None,
        findings_check=lambda _plan_id: {'status': 'success', 'blocking_count': 0},
        merge_runner=runner,
        head_reader=lambda _project_dir: _HEAD,
        status_reader=lambda _plan_id: None,
        # The pull request sits at the local head: its comparison is another gate's subject.
        participation_check=lambda _plan_id, _pr, _project_dir: {
            **_PARTICIPATION_COMPLETE,
            'merge_candidate_sha': _HEAD,
        },
        authorization_check=lambda _plan_id, _head, _required: dict(_NO_AUTHORIZATION),
        step_sequence_check=lambda plan_id: gate._step_sequence_refusal(
            plan_id,
            manifest_reader=lambda _plan_id: manifest,
            step_record_check=spy,
            **budget_kwargs,
        ),
    )
    return result, runner, spy


# --------------------------------------------------------------------------- #
# The four cases the spec enumerates
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize('route', gate.ROUTES)
def test_one_unrecorded_earlier_step_refuses_the_merge(route: str) -> None:
    """A skipped earlier step refuses the merge and names the step it names."""
    result, runner, _spy = _merge(
        manifest=_manifest(
            'default:pre-push-quality-gate',
            'default:create-pr',
            _BRANCH_CLEANUP,
            'default:record-metrics',
        ),
        records={
            # default:create-pr never landed a terminal record — the skip this plan catches.
            'default:pre-push-quality-gate': _record('done'),
        },
        route=route,
    )

    assert runner.calls == [], f'the merge runner was invoked over an unrecorded step: {runner.calls}'
    assert result['status'] == 'error'
    assert result['dispatched'] is False
    assert result['error'] == gate.MERGE_EARLIER_STEP_UNRECORDED
    assert [row['step'] for row in result['steps']] == ['default:create-pr'], result['steps']
    assert result['steps'][0]['reason'] == 'step_record_missing'
    assert 'default:create-pr' in result['message']
    # The step-gap branch's message names the very remedy its ``remedy`` field names.
    assert result['remedy'] == 'dispatcher'
    assert 'return control to the finalize dispatcher' in result['message']
    assert 'findings_gate' not in result


def test_every_earlier_step_recorded_admits_the_merge() -> None:
    """With every earlier step terminal, the routed merge verb is issued once."""
    result, runner, spy = _merge(
        manifest=_manifest('default:create-pr', 'default:adr-propose', _BRANCH_CLEANUP),
        records={
            'default:create-pr': _record('done'),
            'default:adr-propose': _record('skipped'),
        },
    )

    assert result['dispatched'] is True, result
    assert result['findings_gate'] == 'clean'
    assert len(runner.calls) == 1
    # Non-vacuity: both earlier steps really were consulted.
    assert spy.asked == ['default:create-pr', 'default:adr-propose']


def test_adr_propose_absent_from_the_manifest_admits_the_merge() -> None:
    """A step the manifest never selected (``adr-propose``, ``default_on: false``) cannot block.

    Applicability is the manifest's own answer: a step excluded by its
    ``default_on`` / lane resolution is absent from ``phase_6.steps``, so the sweep
    has no record to demand and must not invent one.
    """
    result, runner, spy = _merge(
        manifest=_manifest('default:create-pr', _BRANCH_CLEANUP),
        records={'default:create-pr': _record('done')},
    )

    assert result['dispatched'] is True, result
    assert len(runner.calls) == 1
    assert spy.asked == ['default:create-pr'], spy.asked
    assert 'default:adr-propose' not in spy.asked


def test_re_entry_after_the_step_is_recorded_admits_the_merge() -> None:
    """The refusal is a re-entry, not a dead end: once the step runs, the merge proceeds."""
    manifest = _manifest('default:create-pr', 'default:adr-propose', _BRANCH_CLEANUP)
    records: dict[str, dict] = {'default:create-pr': _record('done')}

    first, first_runner, _spy = _merge(manifest=manifest, records=records)

    assert first['dispatched'] is False
    assert [row['step'] for row in first['steps']] == ['default:adr-propose']
    assert first_runner.calls == []

    # The dispatcher re-entered finalize and adr-propose landed its terminal record.
    records['default:adr-propose'] = _record('done')

    second, second_runner, _spy2 = _merge(manifest=manifest, records=records)

    assert second['dispatched'] is True, second
    assert len(second_runner.calls) == 1


# --------------------------------------------------------------------------- #
# The boundary of the sweep: which steps it asks about, and which outcomes admit
# --------------------------------------------------------------------------- #


def test_steps_ordered_after_branch_cleanup_are_not_checked() -> None:
    """The sweep stops at ``branch-cleanup``: post-merge steps have not run yet."""
    result, runner, spy = _merge(
        manifest=_manifest(
            'default:create-pr',
            _BRANCH_CLEANUP,
            'default:record-metrics',
            'default:archive-plan',
        ),
        records={'default:create-pr': _record('done')},
    )

    assert result['dispatched'] is True, result
    assert len(runner.calls) == 1
    assert spy.asked == ['default:create-pr'], spy.asked


@pytest.mark.parametrize('outcome', ['done', 'skipped', 'loop_back'])
def test_a_terminal_non_failure_outcome_does_not_block(outcome: str) -> None:
    """``done`` / ``skipped`` / ``loop_back`` are the outcomes the spec admits.

    Every ``6-finalize`` record carries a ``display_detail`` by construction
    (mark-step-done refuses one without it) and every ``loop_back`` carries a
    ``loop_back_target``, so "with a reason" is satisfied by the record's own shape
    rather than by a second field read here.
    """
    result, runner, _spy = _merge(
        manifest=_manifest('default:adr-propose', _BRANCH_CLEANUP),
        records={'default:adr-propose': _record(outcome)},
    )

    assert result['dispatched'] is True, result
    assert len(runner.calls) == 1


def test_a_failed_earlier_step_refuses_the_merge() -> None:
    """``failed`` is terminal but not a completion, so the merge is refused."""
    result, runner, _spy = _merge(
        manifest=_manifest('default:pre-push-quality-gate', _BRANCH_CLEANUP),
        records={'default:pre-push-quality-gate': _record('failed')},
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['error'] == gate.MERGE_EARLIER_STEP_UNRECORDED
    assert result['steps'] == [
        {'step': 'default:pre-push-quality-gate', 'reason': 'step_record_failed', 'outcome': 'failed'}
    ]


def test_a_mis_keyed_orphan_record_refuses_the_merge() -> None:
    """A record under the wrong key is not a record for this step."""
    result, runner, _spy = _merge(
        manifest=_manifest('default:adr-propose', _BRANCH_CLEANUP),
        records={
            'default:adr-propose': {
                'status': 'error',
                'error': 'step_record_mismatched_key',
                'phase': '6-finalize',
                'step': 'default:adr-propose',
                'recorded': False,
                'outcome': None,
                'orphan_key': 'adr-propose',
                'orphan_outcome': 'done',
            }
        },
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['steps'][0]['reason'] == 'step_record_mismatched_key'


def test_an_unreadable_manifest_refuses_the_merge() -> None:
    """An unreadable manifest is a refusal, never a vacuous empty sequence."""
    result, runner, spy = _merge(manifest=_manifest(_BRANCH_CLEANUP, status='error'), records={})

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['error'] == gate.MERGE_EARLIER_STEP_UNRECORDED
    assert result['reason'] == 'manifest_unreadable'
    assert spy.asked == [], 'the sweep demanded records from an unreadable manifest'


def test_a_manifest_without_branch_cleanup_refuses_the_merge() -> None:
    """No ``branch-cleanup`` entry means there is no sequence to stand on: fail closed."""
    result, runner, _spy = _merge(
        manifest=_manifest('default:create-pr', 'default:record-metrics'),
        records={'default:create-pr': _record('done')},
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['reason'] == 'branch_cleanup_absent_from_manifest'


def test_a_manifest_whose_steps_are_not_a_list_refuses_the_merge() -> None:
    """A ``phase_6`` block with no step list is a read fault, not an empty sequence."""
    result, runner, spy = _merge(
        manifest={'status': 'success', 'plan_id': _PLAN_ID, 'phase_6': {'steps': 'default:push'}},
        records={},
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['reason'] == 'manifest_steps_unreadable'
    assert spy.asked == []


def test_a_blank_step_entry_refuses_the_merge() -> None:
    """A blank entry is a corrupt array — dropped, it would silently narrow the prefix."""
    result, runner, spy = _merge(
        manifest=_manifest(' ', _BRANCH_CLEANUP),
        records={},
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['reason'] == 'manifest_steps_unreadable'
    assert spy.asked == [], 'no record was demanded from an array that is not a step list'
    assert result['remedy'] == 'stop'


def test_a_non_string_step_entry_refuses_the_merge() -> None:
    """``str()`` would launder a non-string entry into an id the prefix could walk past."""
    result, runner, spy = _merge(
        manifest={'status': 'success', 'plan_id': _PLAN_ID, 'phase_6': {'steps': [None, _BRANCH_CLEANUP]}},
        records={},
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['reason'] == 'manifest_steps_unreadable'
    assert spy.asked == []
    assert result['remedy'] == 'stop'


def test_an_unimportable_canonicalizer_refuses_the_merge(monkeypatch) -> None:
    """A resolver fault reaches the merge as a named refusal, never an admitted sequence."""
    monkeypatch.setitem(sys.modules, '_step_key_canonical', None)

    result, runner, spy = _merge(
        manifest=_manifest('default:push', _BRANCH_CLEANUP),
        records={'default:push': _record('done')},
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['reason'] == 'step_identity_unreadable'
    assert result['remedy'] == 'stop'
    assert spy.asked == []


def test_an_unconfirmed_record_refuses_the_merge() -> None:
    """An answer that is neither a terminal outcome nor a named refusal is not an admission."""
    result, runner, _spy = _merge(
        manifest=_manifest('default:adr-propose', _BRANCH_CLEANUP),
        records={
            'default:adr-propose': {
                'status': 'success',
                'recorded': False,
                'outcome': None,
                'step': 'default:adr-propose',
            }
        },
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['steps'][0]['reason'] == 'step_record_unconfirmed'


def test_an_unreadable_record_refuses_the_merge() -> None:
    """An assertion that could not answer is never read as a recorded step."""
    result, runner, _spy = _merge(
        manifest=_manifest('default:adr-propose', _BRANCH_CLEANUP),
        records={
            'default:adr-propose': {
                'status': 'error',
                'error': 'step_record_unreadable',
                'message': 'the verb produced no output (exit_code=1)',
            }
        },
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['steps'][0]['reason'] == 'step_record_unreadable'
    # A read fault, not a step gap: no re-entry can clear it.
    assert result['remedy'] == 'stop'
    # …and the human-facing message must not instruct the re-entry the remedy forbids,
    # nor repeat the blocked-sequence detail it could not establish.
    assert 'could not be READ' in result['message']
    assert 'return control to the finalize dispatcher' not in result['message']
    assert 'hold no terminal record' not in result['message']
    assert result['detail'], 'the payload still carries the read fault detail'


def test_an_unlisted_assertion_error_is_folded_into_the_read_fault_reason() -> None:
    """An error code outside the closed vocabulary is a read fault, never a step gap.

    ``assert-step-recorded`` answers ``file_not_found`` when the plan status cannot
    be resolved. Forwarded verbatim it would sit in a ``steps[]`` row the disposition
    treats as a nameable gap, and the loop-back it earns cannot repair a read. Its
    OWN diagnostic must survive into the row and the payload detail, so the operator
    can tell a missing status file from a wedged executor.
    """
    result, runner, _spy = _merge(
        manifest=_manifest('default:adr-propose', _BRANCH_CLEANUP),
        records={
            'default:adr-propose': {
                'status': 'error',
                'error': 'file_not_found',
                'message': 'status.json not found for plan',
            }
        },
    )

    assert runner.calls == []
    assert result['steps'][0]['reason'] == 'step_record_unreadable'
    assert result['remedy'] == 'stop'
    assert result['steps'][0]['detail'] == 'file_not_found: status.json not found for plan'
    assert 'file_not_found' in result['detail']
    assert 'status.json not found for plan' in result['detail']
    assert 'hold no terminal record' not in result['detail']


@pytest.mark.parametrize(
    ('record', 'expected_remedy'),
    [
        pytest.param(None, 'dispatcher', id='missing-record'),
        pytest.param(_record('failed'), 'dispatcher', id='failed-record'),
        pytest.param({'status': 'success', 'recorded': False, 'outcome': None}, 'dispatcher', id='unconfirmed'),
        pytest.param(
            {'status': 'error', 'error': 'step_record_unreadable', 'message': 'silent verb'},
            'stop',
            id='unreadable-record',
        ),
    ],
)
def test_the_remedy_discriminator_separates_step_gaps_from_read_faults(
    record: dict | None, expected_remedy: str
) -> None:
    """``remedy`` is the disposition's branch: a runnable gap loops back, a read stops."""
    records = {} if record is None else {'default:adr-propose': record}

    result, runner, _spy = _merge(
        manifest=_manifest('default:adr-propose', _BRANCH_CLEANUP),
        records=records,
    )

    assert runner.calls == []
    assert result['remedy'] == expected_remedy, result


def test_a_mixed_sequence_loops_back_on_its_nameable_gap() -> None:
    """One runnable gap is enough to earn the dispatcher remedy, even beside a read fault."""
    result, runner, _spy = _merge(
        manifest=_manifest('default:adr-propose', 'default:create-pr', _BRANCH_CLEANUP),
        records={
            'default:adr-propose': {'status': 'error', 'error': 'file_not_found', 'message': 'unresolvable'},
        },
    )

    assert runner.calls == []
    assert result['remedy'] == 'dispatcher'
    assert [(row['step'], row['reason']) for row in result['steps']] == [
        ('default:adr-propose', 'step_record_unreadable'),
        ('default:create-pr', 'step_record_missing'),
    ]


def test_a_project_step_sharing_the_merge_step_basename_cannot_shorten_the_prefix() -> None:
    """A ``project:branch-cleanup`` entry is a step to CHECK, not a place the prefix ends.

    Matching the merge step by basename would truncate the prefix at that entry and
    admit the merge without checking what follows it — a bypass dressed as ordering.
    """
    result, runner, spy = _merge(
        manifest=_manifest('project:branch-cleanup', 'default:ci-verify', _BRANCH_CLEANUP),
        records={'project:branch-cleanup': _record('done')},
    )

    assert runner.calls == []
    assert result['dispatched'] is False
    assert result['remedy'] == 'dispatcher'
    assert [row['step'] for row in result['steps']] == ['default:ci-verify'], result['steps']
    assert spy.asked == ['project:branch-cleanup', 'default:ci-verify'], spy.asked


def test_the_assertion_gap_codes_come_from_their_owner() -> None:
    """The classifier derives the assertion's codes rather than restating them.

    A code the verb adds or renames must reach this gate's step-gap set, or a
    nameable gap would be filed as an unreadable state and take the stop remedy.
    """
    from _cmd_assert_step_recorded import ASSERTION_STEP_GAP_CODES

    assert gate._assertion_step_gap_codes() == tuple(ASSERTION_STEP_GAP_CODES)
    assert set(ASSERTION_STEP_GAP_CODES) <= gate._step_gap_reasons()
    assert {'step_record_failed', 'step_record_unconfirmed'} <= gate._step_gap_reasons()
    assert 'step_record_unreadable' not in gate._step_gap_reasons()


def test_the_refusal_is_a_distinct_merge_gate_code() -> None:
    """The new refusal joins the gate's vocabulary without reusing a sibling's code."""
    assert gate.MERGE_EARLIER_STEP_UNRECORDED == 'merge_earlier_step_unrecorded'
    assert gate.MERGE_EARLIER_STEP_UNRECORDED not in {
        gate.MERGE_LOCK_NOT_HELD,
        gate.MERGE_HEAD_NOT_GATED,
        gate.MERGE_PARTICIPATION_UNPROVEN,
        'blocking_findings_present',
        'query_failed',
    }
    assert 'MERGE_EARLIER_STEP_UNRECORDED' in gate.__all__


@pytest.mark.parametrize('route', gate.ROUTES)
def test_the_refusal_carries_no_invocation_category(route: str) -> None:
    """It is a gate verdict, not a malformed call: the category field stays absent."""
    result, _runner, _spy = _merge(
        manifest=_manifest('default:create-pr', _BRANCH_CLEANUP),
        records={},
        route=route,
    )

    assert result['dispatched'] is False
    assert gate.REFUSAL_CATEGORY_FIELD not in result, result


# --------------------------------------------------------------------------- #
# The production seams — the two verbs the sweep cannot work without
# --------------------------------------------------------------------------- #


def _patch_subprocess(monkeypatch, tmp_path, payloads):
    """Pin the executor path and answer ``subprocess.run`` from ``payloads`` in order.

    ``payloads`` is a list of ``(stdout, returncode)`` pairs, consumed once per call,
    so one case can answer the manifest read and then the per-step assertions.
    Returns ``(executor, calls)`` where each call is ``(argv, kwargs)``.
    """
    executor = tmp_path / 'execute-script.py'
    calls: list[tuple[list[str], dict]] = []
    remaining = list(payloads)

    def fake_run(argv, **kwargs):
        calls.append((list(argv), kwargs))
        stdout, returncode = remaining.pop(0) if remaining else ('', 0)
        return subprocess.CompletedProcess(argv, returncode, stdout=stdout, stderr='')

    monkeypatch.setattr(gate, 'get_executor_path', lambda: executor)
    monkeypatch.setattr(gate.subprocess, 'run', fake_run)
    return executor, calls


def test_the_production_sweep_spawns_the_manifest_read_then_one_assertion_per_step(monkeypatch, tmp_path) -> None:
    """The un-stubbed seams reach the two real verbs, with the argv their CLIs take.

    Every other case in this module injects both readers, so this is the only place
    the CONTRACT is asserted: a renamed flag or a missing ``--require-terminal``
    would refuse every merge in the fleet while the rest of the suite stayed green.
    The manifest and assertion payloads are rendered by the same serializer the
    verbs emit, so the case also proves the sweep parses the real TOON shape.
    """
    manifest_stdout = serialize_toon(
        {
            'status': 'success',
            'plan_id': _PLAN_ID,
            'phase_6': {'steps': ['default:create-pr', _BRANCH_CLEANUP]},
        }
    )
    recorded_stdout = serialize_toon({'status': 'success', 'recorded': True, 'outcome': 'done', 'firing_count': 1})
    executor, calls = _patch_subprocess(
        monkeypatch,
        tmp_path,
        [(manifest_stdout, 0), (recorded_stdout, 0)],
    )

    verdict = gate._step_sequence_refusal(_PLAN_ID)

    assert verdict is None, verdict
    # The POPULATION is pinned: an extra verb — a second assertion for a step after
    # ``branch-cleanup``, a per-step manifest re-read, a duplicate — would otherwise
    # leave both argv assertions matching.
    assert len(calls) == 2, calls
    assert calls[0][0] == [
        sys.executable,
        str(executor),
        'plan-marshall:manage-execution-manifest:manage-execution-manifest',
        'read',
        '--plan-id',
        _PLAN_ID,
    ]
    assert calls[1][0] == [
        sys.executable,
        str(executor),
        'plan-marshall:manage-status:manage-status',
        'assert-step-recorded',
        '--plan-id',
        _PLAN_ID,
        '--phase',
        '6-finalize',
        '--step',
        'default:create-pr',
        '--require-terminal',
    ]
    # Both are BOUNDED: a wedged local verb must not pin the held merge mutex.
    assert all(kwargs.get('timeout') for _argv, kwargs in calls), calls


@pytest.mark.parametrize(
    ('steps', 'expected'),
    [
        pytest.param(['default:push', 'default:branch-cleanup'], ['default:push'], id='prefixed-entries'),
        pytest.param(['push', 'branch-cleanup', 'default:record-metrics'], ['push'], id='bare-entries'),
        pytest.param(
            ['bundle:skill', 'default:adr-propose', 'default:branch-cleanup'],
            ['bundle:skill', 'default:adr-propose'],
            id='mixed-entries',
        ),
        pytest.param(
            ['project:branch-cleanup', 'default:push', 'default:branch-cleanup'],
            ['project:branch-cleanup', 'default:push'],
            id='project-step-sharing-the-basename',
        ),
    ],
)
def test_the_sweep_stops_at_the_branch_cleanup_entry(steps: list[str], expected: list[str]) -> None:
    """The prefix is taken around the ``branch-cleanup`` entry however the manifest spells it.

    Canonical identity, not basename: ``project:branch-cleanup`` is a DIFFERENT step
    that merely shares the suffix, so it is an entry the sweep must CHECK rather than
    a place the prefix may end — otherwise such a manifest would truncate the prefix
    and admit the merge over everything after it.
    """
    prefix, fault = gate._earlier_manifest_steps(steps)

    assert fault is None
    assert prefix == expected


def test_the_sweep_answers_none_when_the_entry_is_absent() -> None:
    """No ``branch-cleanup`` entry is a malformed read, never an empty prefix."""
    prefix, fault = gate._earlier_manifest_steps(['default:push', 'default:record-metrics'])

    assert fault is None
    assert prefix is None


def test_an_unimportable_canonicalizer_is_a_read_fault_not_a_literal_fallback(monkeypatch) -> None:
    """Identity has ONE owner: no canonicalizer means a fault, never restated spellings."""
    monkeypatch.setitem(sys.modules, '_step_key_canonical', None)

    prefix, fault = gate._earlier_manifest_steps(['default:push', 'default:branch-cleanup'])

    assert prefix is None, 'a literal fallback would have matched default:branch-cleanup here'
    assert fault is not None
    assert 'canonicalizer' in fault


# --------------------------------------------------------------------------- #
# The budget: the walk is bounded by ONE ceiling, not by the roster length
# --------------------------------------------------------------------------- #


def test_the_sweep_budget_is_named_and_within_its_ceiling() -> None:
    """One constant bounds the whole walk, and it is no greater than 180 s.

    A budget that grew with the roster — or that was spelled as a per-verb bound
    times a count — would leave a wedged executor pinning the held merge mutex for
    the length of the manifest.
    """
    assert gate._STEP_SEQUENCE_TOTAL_BUDGET_SECONDS <= 180
    assert gate._STEP_SEQUENCE_VERB_TIMEOUT_SECONDS < gate._STEP_SEQUENCE_TOTAL_BUDGET_SECONDS


def test_a_roster_longer_than_the_budget_allows_stops_at_the_budget() -> None:
    """A roster the sweep cannot read inside its budget is refused with ``remedy: stop``.

    Each stubbed verb consumes its whole per-verb bound, so five earlier steps need
    300 s against the 180 s budget. The sweep must stop READING rather than extend
    the hold, refuse the merge, and name the steps it never reached as read faults —
    never admit them, and never report them as unrecorded steps.
    """
    clock = _SpendingClock()
    earlier = [f'default:step-{n}' for n in range(1, 6)]

    result, runner, spy = _merge(
        manifest=_manifest(*earlier, _BRANCH_CLEANUP),
        records={step: _record('done') for step in earlier},
        clock=clock,
    )

    assert runner.calls == [], f'the merge runner was invoked over an unread roster: {runner.calls}'
    assert result['status'] == 'error'
    assert result['dispatched'] is False
    assert result['error'] == gate.MERGE_EARLIER_STEP_UNRECORDED
    assert result['remedy'] == 'stop', 'a spent budget is not a re-entry: it must stop'
    assert [row['step'] for row in result['steps']] == ['default:step-4', 'default:step-5'], result['steps']
    assert {row['reason'] for row in result['steps']} == {'step_record_unreadable'}, result['steps']
    # Non-vacuity: the sweep really did read the three steps the budget allowed and
    # left the last two untouched, so this is a stop in mid-walk, not a short roster.
    assert spy.asked == ['default:step-1', 'default:step-2', 'default:step-3'], spy.asked
    # The message names the steps it never reached — and only those, so the three it
    # did read are never reported as unread.
    assert 'not read: default:step-4, default:step-5' in result['message'], result['message']
    assert 'not read: default:step-1' not in result['message'], result['message']
    # Whatever the roster length, the whole sweep finished inside the budget plus
    # the one bound the last admitted verb was handed.
    assert clock.now <= gate._STEP_SEQUENCE_TOTAL_BUDGET_SECONDS + gate._STEP_SEQUENCE_VERB_TIMEOUT_SECONDS


def test_a_gap_found_before_the_budget_runs_out_still_stops_at_the_budget() -> None:
    """A spent budget answers ``stop`` even when an earlier row names a step gap.

    The row set alone cannot decide the remedy here: step 2 is a nameable gap a
    re-entry could run, but the walk never finished, so no re-entry can be trusted
    to clear the sequence. The message must name only the unread step.
    """
    clock = _SpendingClock()
    earlier = [f'default:step-{n}' for n in range(1, 5)]

    result, runner, _spy = _merge(
        manifest=_manifest(*earlier, _BRANCH_CLEANUP),
        records={'default:step-1': _record('done'), 'default:step-3': _record('done')},
        clock=clock,
    )

    assert runner.calls == []
    assert result['remedy'] == 'stop', result
    assert [(row['step'], row['reason']) for row in result['steps']] == [
        ('default:step-2', 'step_record_missing'),
        ('default:step-4', 'step_record_unreadable'),
    ], result['steps']
    assert 'not read: default:step-4' in result['message'], result['message']
    assert 'not read: default:step-2' not in result['message'], result['message']


def test_a_roster_that_fits_keeps_every_existing_verdict() -> None:
    """Inside the budget the sweep's verdicts are unchanged, and the merge admits.

    The budget bounds the WAIT; it does not re-classify an outcome, so a fully
    recorded roster still reaches the routed merge verb exactly once.
    """
    clock = _SpendingClock()
    result, runner, spy = _merge(
        manifest=_manifest('default:create-pr', 'default:adr-propose', _BRANCH_CLEANUP),
        records={'default:create-pr': _record('done'), 'default:adr-propose': _record('skipped')},
        clock=clock,
    )

    assert result['dispatched'] is True, result
    assert len(runner.calls) == 1
    assert spy.asked == ['default:create-pr', 'default:adr-propose'], spy.asked


def test_each_verb_receives_the_lesser_of_its_bound_and_the_budget_left(monkeypatch, tmp_path) -> None:
    """The per-verb timeout shrinks to the budget still remaining.

    Both verbs are bounded, but the SECOND must not be handed the full per-verb
    bound when the first already spent most of the budget: the bound that reaches
    ``subprocess.run`` is the lesser of the two, which is what keeps the walk inside
    one ceiling however many steps the manifest lists.
    """
    clock = _SpendingClock()
    executor = tmp_path / 'execute-script.py'
    payloads = [
        serialize_toon(
            {
                'status': 'success',
                'plan_id': _PLAN_ID,
                'phase_6': {'steps': ['default:create-pr', 'default:adr-propose', _BRANCH_CLEANUP]},
            }
        ),
        serialize_toon({'status': 'success', 'recorded': True, 'outcome': 'done', 'firing_count': 1}),
    ]
    timeouts: list[float | None] = []

    def fake_run(argv, **kwargs):
        timeouts.append(kwargs.get('timeout'))
        clock.spend(gate._STEP_SEQUENCE_TOTAL_BUDGET_SECONDS - 30)
        stdout = payloads.pop(0)
        return subprocess.CompletedProcess(argv, 0, stdout=stdout, stderr='')

    monkeypatch.setattr(gate, 'get_executor_path', lambda: executor)
    monkeypatch.setattr(gate.subprocess, 'run', fake_run)

    verdict = gate._step_sequence_refusal(_PLAN_ID, clock=clock)

    # The manifest read takes the full per-verb bound; the next verb takes only the
    # 30 s the budget still has left, and the one after it is not run at all.
    assert timeouts == [gate._STEP_SEQUENCE_VERB_TIMEOUT_SECONDS, 30], timeouts
    assert verdict is not None
    assert verdict['remedy'] == 'stop'
    assert [row['step'] for row in verdict['steps']] == ['default:adr-propose'], verdict['steps']
