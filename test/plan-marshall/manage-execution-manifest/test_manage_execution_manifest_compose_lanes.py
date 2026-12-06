# SPDX-License-Identifier: FSL-1.1-ALv2

import json

from _manage_execution_manifest_manage_execution_manifest_compose_fixtures import (
    _LANE_STEPS,
    NO_STEP_CRITERION,
    _apply_lane_resolution,
    _compose_ns,
    _dropped_steps,
    _lanes_preview_ns,
    _mem,
    _patch_element_lane,
    _write_criteria_snapshot,
    _write_status_metadata,
    cmd_compose,
    cmd_lanes_preview,
    read_manifest,
)


def _compose_with_posture(plan_context, plan_id, posture):
    """Compose the canned lane steps under ``posture`` through the compose entry point."""
    _write_status_metadata(plan_context, plan_id, {'execution_profile': posture})
    return cmd_compose(
        _compose_ns(
            plan_id=plan_id,
            change_type='feature',
            scope_estimate='multi_module',
            affected_files_count=5,
            phase_6_steps=','.join(_LANE_STEPS),
        )
    )


def test_lanes_preview_resolves_all_three_postures(plan_context, monkeypatch):
    """lanes preview returns the minimal/standard/full step MEMBERSHIP + cost sums in one result."""
    _patch_element_lane(monkeypatch)
    result = cmd_lanes_preview(_lanes_preview_ns('lanes-preview', _LANE_STEPS))

    assert result is not None and result['status'] == 'success'
    lanes = result['lanes']
    # Membership is asserted as a set: the preview now applies the composer's
    # frontmatter-order sort (see the ordering test below), so the emitted
    # sequence is the sorted one, not the candidate-list sequence.
    assert set(lanes['full']['phase_6_steps']) == set(_LANE_STEPS)
    assert set(lanes['minimal']['phase_6_steps']) == {
        'push',
        'archive-plan',
        'project:finalize-step-deploy-target',
    }
    assert set(lanes['standard']['phase_6_steps']) == {
        'push',
        'archive-plan',
        'sonar-roundtrip',
        'project:finalize-step-deploy-target',
    }
    # Cost sums are order-independent: XS=5K, L=130K → full=405K, standard=145K, minimal=15K.
    assert lanes['full']['cost_sum_tokens'] == 405000
    assert lanes['standard']['cost_sum_tokens'] == 145000
    assert lanes['minimal']['cost_sum_tokens'] == 15000


def test_lanes_preview_membership_agrees_with_apply_lane_resolution(plan_context, monkeypatch):
    """The preview MEMBERSHIP is the same projection compose applies.

    The preview shares ``_apply_lane_resolution`` with the composer, so for every
    posture it keeps exactly the same set of steps. The preview additionally
    applies the composer's ordering authority — asserted separately below — so
    this agreement is stated over membership, not sequence.
    """
    _patch_element_lane(monkeypatch)
    result = cmd_lanes_preview(_lanes_preview_ns('lanes-agree', _LANE_STEPS))
    assert result is not None

    for posture in ('minimal', 'standard', 'full'):
        kept, _dropped, _warnings = _apply_lane_resolution(_LANE_STEPS, posture, None)
        assert set(result['lanes'][posture]['phase_6_steps']) == set(kept)


def test_lanes_preview_applies_the_composer_ordering_authority(plan_context, monkeypatch):
    """The preview emits each posture in the composer's frontmatter-order sequence.

    Preview/compose agreement covers ORDER, not just membership: ``cmd_compose``
    sorts its final ``phase_6.steps`` via ``_sort_steps_by_frontmatter_order``, so
    an unsorted preview would report a different sequence for an identical
    membership — the divergence this reconciliation closes. The candidate list is
    deliberately fed in its unsorted fixture order.
    """
    _patch_element_lane(monkeypatch)
    result = cmd_lanes_preview(_lanes_preview_ns('lanes-order', _LANE_STEPS))
    assert result is not None

    for posture in ('minimal', 'standard', 'full'):
        kept, _dropped, _warnings = _apply_lane_resolution(_LANE_STEPS, posture, None)
        assert result['lanes'][posture]['phase_6_steps'] == _mem._sort_steps_by_frontmatter_order(kept)

    # Concretely, for the full posture the sort places the order-resolvable steps
    # ascending — deploy-target (81) before archive-plan (1100) — where the
    # candidate list had archive-plan second.
    full_steps = result['lanes']['full']['phase_6_steps']
    assert full_steps.index('project:finalize-step-deploy-target') < full_steps.index('archive-plan')


def test_lanes_preview_names_plan_input_dependent_steps(plan_context, monkeypatch):
    """The preview refuses diagnosably for steps whose fate needs plan inputs.

    ``finalize-step-security-audit`` survives the lane cutoff at the ``full``
    posture, but its membership in a composed manifest is decided by the
    ``security_class_inactive`` pre-filter, which reads ``affected_files_count``
    and the live footprint — inputs that do not exist at preview time. (The gate
    reads no ``change_type`` at all, but the two surface signals it does read are
    equally unavailable here.) The preview names it rather than implying the
    composer will agree.
    """
    _patch_element_lane(monkeypatch)
    result = cmd_lanes_preview(_lanes_preview_ns('lanes-plan-input', _LANE_STEPS))

    assert result is not None
    assert 'finalize-step-security-audit' in result['plan_input_dependent_steps']
    # ``push`` is named too: its final compose-time membership is decided by the
    # ``commit_and_push`` PLAN INPUT (via ``_apply_commit_push_disabled``), not by
    # marshal config alone — exactly the class of step the advisory exists to name.
    assert 'push' in result['plan_input_dependent_steps']
    # Steps whose fate marshal config alone decides are NOT named — naming them
    # would make the advisory meaningless.
    assert 'archive-plan' not in result['plan_input_dependent_steps']
    assert 'sonar-roundtrip' not in result['plan_input_dependent_steps']


def test_lanes_preview_reports_empty_advisory_when_nothing_is_plan_input_dependent(plan_context, monkeypatch):
    """An empty ``plan_input_dependent_steps`` means preview and compose agree outright.

    The fixture deliberately excludes ``push``: its membership IS plan-input
    dependent (``commit_and_push``), so including it would make this the
    something-is-plan-input-dependent scenario the sibling test already covers.
    """
    steps = ['archive-plan']
    _patch_element_lane(monkeypatch)
    result = cmd_lanes_preview(_lanes_preview_ns('lanes-no-advisory', steps))

    assert result is not None
    assert result['plan_input_dependent_steps'] == []


def test_lanes_preview_surfaces_each_postures_drops_beside_its_kept_set(plan_context, monkeypatch):
    """Each posture reports what it dropped, not only what it kept.

    A step missing from a lane is then diagnosable from this one payload — with
    the per-step reason the resolver already produces — instead of requiring the
    consumer to re-derive the difference against the candidate list and guess why.
    """
    _patch_element_lane(monkeypatch)

    result = cmd_lanes_preview(_lanes_preview_ns('lanes-dropped', _LANE_STEPS))

    assert result is not None
    minimal = result['lanes']['minimal']
    assert _dropped_steps(minimal['dropped']) == {
        'sonar-roundtrip',
        'finalize-step-security-audit',
        'plan-marshall:plan-retrospective',
    }
    # Kept and dropped partition the candidate set — nothing falls out unreported.
    assert set(minimal['phase_6_steps']) | _dropped_steps(minimal['dropped']) == set(_LANE_STEPS)
    for record in minimal['dropped']:
        assert record['reason']
    # The full posture prunes nothing, so its drop list is empty rather than absent.
    assert result['lanes']['full']['dropped'] == []


# =============================================================================
# Required-step immunity (`criteria_state` / `required-step immunity`)
#
# The posture cutoff must not remove a phase-6 step the plan's own criteria or
# Done-when text requires. Compose reads the frozen criteria snapshot, matches a
# step to a criterion by its REGISTERED step identity (never a free-text guess),
# and keeps the step at its class-default tier when the cutoff would drop it —
# reported on the same `lane_warnings` channel the floor immunity uses. An
# unreadable criteria set fails closed: a step is kept rather than treated as
# unnamed. Every case below runs through the compose entry point.
# =============================================================================

_MINIMAL_DROPPED = {'sonar-roundtrip', 'finalize-step-security-audit', 'plan-marshall:plan-retrospective'}


def test_criterion_named_step_is_kept_against_the_posture_cutoff(plan_context, monkeypatch):
    """A criterion naming a step the minimal posture would drop keeps that step.

    The kept step list is the consumer-visible surface: the step appears in the
    persisted ``phase_6.steps``, it is absent from ``lane_dropped``, and the
    neutralised drop is reported on ``lane_warnings`` with the criterion named.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-kept'
    criterion = 'the finalize-step-security-audit pass runs over the change surface before the push barrier'
    _write_criteria_snapshot(plan_context, plan_id, criteria=(criterion,))

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result is not None and result['status'] == 'success'
    assert result['criteria_state'] == 'readable'
    assert 'finalize-step-security-audit' in read_manifest(plan_id)['phase_6']['steps']

    dropped = _dropped_steps(result['lane_dropped'])
    assert 'finalize-step-security-audit' not in dropped
    assert set(dropped) == _MINIMAL_DROPPED - {'finalize-step-security-audit'}

    warned = {entry['step']: entry['warning'] for entry in result['lane_warnings']}
    assert warned['finalize-step-security-audit']
    assert 'required-step immunity' in warned['finalize-step-security-audit']
    assert criterion in warned['finalize-step-security-audit']
    # "Kept at its class-default tier": adversarial defaults to standard, while the
    # element's declared tier is full — the message names the tier it runs at.
    assert "class-default tier 'standard'" in warned['finalize-step-security-audit']


def test_criterion_named_step_the_profile_already_keeps_records_no_neutralisation(plan_context, monkeypatch):
    """A criterion naming a step the posture already keeps changes nothing and warns nothing.

    There is no drop to neutralise, so the warning channel stays empty: a
    ``lane_warnings`` entry here would claim an immunity did work it did not do.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-already-kept'
    _write_criteria_snapshot(plan_context, plan_id, criteria=('push must land on the base branch',))

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'readable'
    assert 'push' in read_manifest(plan_id)['phase_6']['steps']
    assert result['lane_warnings'] == []
    assert _dropped_steps(result['lane_dropped']) == _MINIMAL_DROPPED


def test_unnamed_step_is_still_dropped(plan_context, monkeypatch):
    """With readable criteria that name no step, the posture cutoff keeps pruning.

    The matched negative for the immunity: without these drops the two cases above
    would pass against a pass that had simply stopped dropping anything.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-unnamed'
    _write_criteria_snapshot(plan_context, plan_id, criteria=(NO_STEP_CRITERION,))

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'readable'
    assert _dropped_steps(result['lane_dropped']) == _MINIMAL_DROPPED
    assert result['lane_warnings'] == []
    assert set(read_manifest(plan_id)['phase_6']['steps']) == set(_LANE_STEPS) - _MINIMAL_DROPPED


def test_a_free_text_variant_of_the_step_title_does_not_name_it(plan_context, monkeypatch):
    """Matching is by REGISTERED identity — a description-like phrase names nothing.

    A substring or word-overlap heuristic would let "a security audit … is
    required" keep ``finalize-step-security-audit`` it never named. The Standing
    Constraints forbid that guess, so the step is still pruned here.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-free-text'
    _write_criteria_snapshot(plan_context, plan_id, criteria=('a security audit of the change surface is required',))

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'readable'
    assert 'finalize-step-security-audit' in _dropped_steps(result['lane_dropped'])
    assert result['lane_warnings'] == []


def test_spec_done_when_clause_is_read_as_criteria_text(plan_context, monkeypatch):
    """The reader reaches the spec deliverable's OWN Done-when clause, not just outline criteria.

    The snapshot freezes three sources; a plan whose requirement lives in the
    staged spec's Done-when text must be immune exactly as an outline criterion is.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-spec-done-when'
    clause = 'the `plan-marshall:plan-retrospective` step reports the outcome to the epic inbox'
    _write_criteria_snapshot(plan_context, plan_id, spec_done_when=(clause,))

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'readable'
    assert 'plan-marshall:plan-retrospective' in read_manifest(plan_id)['phase_6']['steps']
    assert 'plan-marshall:plan-retrospective' not in _dropped_steps(result['lane_dropped'])
    warned = {entry['step']: entry['warning'] for entry in result['lane_warnings']}
    assert clause in warned['plan-marshall:plan-retrospective']


def test_absent_criteria_fail_closed_and_keep_the_dropped_steps(plan_context, monkeypatch):
    """No criteria at all fails CLOSED: "unreadable" is not "names nothing".

    Every step the posture would drop is kept and warned about, so a plan whose
    criteria were never frozen cannot lose a required gate to the cutoff.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-criteria-absent'

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'absent'
    assert result['lane_dropped'] == []
    assert set(read_manifest(plan_id)['phase_6']['steps']) == set(_LANE_STEPS)
    warned = {entry['step']: entry['warning'] for entry in result['lane_warnings']}
    for step in _MINIMAL_DROPPED:
        assert 'fail closed' in warned[step]
        assert 'absent' in warned[step]


def test_unreadable_criteria_fail_closed_and_keep_the_dropped_steps(plan_context, monkeypatch):
    """A malformed snapshot is UNREADABLE, and fails closed exactly as an absent one does.

    The two states are distinct facts, but neither may be read as an empty
    criteria set: both keep the steps the cutoff would have dropped.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-criteria-unreadable'
    work = plan_context.plan_dir_for(plan_id) / 'work'
    work.mkdir(parents=True, exist_ok=True)
    (work / 'criteria-snapshot.json').write_text('{not json', encoding='utf-8')

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'unreadable'
    assert result['lane_dropped'] == []
    assert set(read_manifest(plan_id)['phase_6']['steps']) == set(_LANE_STEPS)
    warned = {entry['step']: entry['warning'] for entry in result['lane_warnings']}
    for step in _MINIMAL_DROPPED:
        assert 'fail closed' in warned[step]
        assert 'unreadable' in warned[step]


def test_explicit_off_opt_out_is_not_overturned_by_a_criterion(plan_context, monkeypatch):
    """The immunity neutralises the POSTURE CUTOFF, never the operator's `off` opt-out.

    An explicit per-element ``off`` is the operator stating that this step must not
    run; the plan's objective is the broad-brush posture cutoff, so the opt-out
    still drops the step and reports it as an opt-out rather than an immunity.
    """
    from file_ops import get_marshal_path

    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-explicit-off'
    marshal = {
        'plan': {
            'phase-6-finalize': {
                'steps': {step: ({'lane': 'off'} if step == 'sonar-roundtrip' else None) for step in _LANE_STEPS}
            }
        },
        'build': {'map': {'python': [{'glob': '**/*.py', 'role': 'production', 'build_class': 'compile'}]}},
    }
    marshal_path = get_marshal_path()
    marshal_path.parent.mkdir(parents=True, exist_ok=True)
    marshal_path.write_text(json.dumps(marshal, indent=2), encoding='utf-8')
    _write_criteria_snapshot(plan_context, plan_id, criteria=('the sonar-roundtrip step reports the head it read',))

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'readable'
    dropped = {record['step']: record['reason'] for record in result['lane_dropped']}
    assert 'sonar-roundtrip' in dropped
    assert "'off'" in dropped['sonar-roundtrip']
    warned = {entry['step']: entry['warning'] for entry in result['lane_warnings']}
    assert 'sonar-roundtrip' not in warned
