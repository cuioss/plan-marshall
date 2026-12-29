# SPDX-License-Identifier: FSL-1.1-ALv2

import json

from _manage_execution_manifest_manage_execution_manifest_compose_fixtures import (
    _LANE_BLOCKS,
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


def _compose_with_posture(plan_context, plan_id, posture, *, steps=None):
    """Compose the canned lane steps under ``posture`` through the compose entry point."""
    _write_status_metadata(plan_context, plan_id, {'execution_profile': posture})
    return cmd_compose(
        _compose_ns(
            plan_id=plan_id,
            change_type='feature',
            scope_estimate='multi_module',
            affected_files_count=5,
            phase_6_steps=','.join(steps or _LANE_STEPS),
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
    # element's declared tier is full — the message names the tier as the decision
    # basis and does not claim a runtime assignment the manifest cannot carry.
    assert "its class-default tier is 'standard'" in warned['finalize-step-security-audit']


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
    warned = [entry['warning'] for entry in result['lane_warnings'] if entry['step'] == 'sonar-roundtrip']
    assert ['required-step immunity' in warning for warning in warned] == [False]


def test_declared_name_scalar_is_a_registered_identity(plan_context, monkeypatch):
    """The ``name`` a source doc declares is an identity (``default:…`` spelling too).

    A criterion that writes the registered ``name`` - ``default:finalize-step-simplify``
    - names the step whose canonical id is ``finalize-step-simplify``. This is the one
    leg a canonical-id-only matcher would miss.
    """
    blocks = {**_LANE_BLOCKS, 'finalize-step-simplify': {'class': 'prunable', 'tier': 'standard', 'cost_size': 'S'}}
    _patch_element_lane(monkeypatch, blocks)
    plan_id = 'required-step-declared-name'
    _write_criteria_snapshot(
        plan_context, plan_id, criteria=('The default:finalize-step-simplify pass runs over the change surface.',)
    )

    result = _compose_with_posture(plan_context, plan_id, 'minimal', steps=[*_LANE_STEPS, 'finalize-step-simplify'])

    assert result['criteria_state'] == 'readable'
    assert 'finalize-step-simplify' in read_manifest(plan_id)['phase_6']['steps']


def test_a_token_containing_the_identity_does_not_name_it(plan_context, monkeypatch):
    """A longer token that CONTAINS the identity is a different token, not a name.

    Substring matching would read ``x-finalize-step-security-audit`` as naming
    ``finalize-step-security-audit``; whole-token matching does not.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-token-boundary'
    _write_criteria_snapshot(
        plan_context, plan_id, criteria=('the x-finalize-step-security-audit variant is unrelated',)
    )

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'readable'
    assert 'finalize-step-security-audit' in _dropped_steps(result['lane_dropped'])


def test_request_done_when_clause_is_read_as_criteria_text(plan_context, monkeypatch):
    """The request's Done-when clause is criteria text, and a readable read is not fail-closed.

    The second assertion is what catches a lost ``request.done_when`` leg: with the
    leg gone the reader would report ``absent``, fail closed, and keep a step this
    criterion does not name.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-request-done-when'
    _write_criteria_snapshot(
        plan_context, plan_id, done_when=('the finalize-step-security-audit pass runs before the push',)
    )

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'readable'
    assert 'finalize-step-security-audit' in read_manifest(plan_id)['phase_6']['steps']
    assert 'plan-marshall:plan-retrospective' in _dropped_steps(result['lane_dropped'])


def test_skill_name_segment_names_an_external_step(plan_context, monkeypatch):
    """An external step's registered id is also named by its own skill-name segment.

    ``plan-retrospective`` is how the registered id ``plan-marshall:plan-retrospective``
    spells its skill name, so a criterion naming it names the step. Without that
    segment the qualified id would be the only identity and the step would be
    pruned - an under-keep in the direction this rule exists to prevent.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-skill-segment'
    _write_criteria_snapshot(
        plan_context, plan_id, criteria=('the plan-retrospective step reports the outcome to the epic inbox',)
    )

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'readable'
    assert 'plan-marshall:plan-retrospective' in read_manifest(plan_id)['phase_6']['steps']


def test_full_posture_reports_criteria_not_applied(plan_context, monkeypatch):
    """Under ``full`` no criteria are consulted, and the result says so rather than 'readable'."""
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-full-posture'
    _write_criteria_snapshot(plan_context, plan_id, criteria=('the finalize-step-security-audit pass runs',))

    result = _compose_with_posture(plan_context, plan_id, 'full')

    assert result['criteria_state'] == 'not_applied'
    assert set(read_manifest(plan_id)['phase_6']['steps']) == set(_LANE_STEPS)


def test_absent_criteria_fail_closed_under_standard_too(plan_context, monkeypatch):
    """Fail-closed is posture-independent: under ``standard`` the full-tier steps an absent read cannot rule out are kept too."""
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-criteria-absent-standard'

    result = _compose_with_posture(plan_context, plan_id, 'standard')

    assert result['criteria_state'] == 'absent'
    assert result['lane_dropped'] == []
    composed = read_manifest(plan_id)['phase_6']['steps']
    assert {'finalize-step-security-audit', 'plan-marshall:plan-retrospective'} <= set(composed)


def test_tampered_snapshot_is_unreadable_and_fails_closed(plan_context, monkeypatch):
    """A frozen snapshot whose bytes no longer match its digest is REFUSED, then fails closed.

    Trusting a tampered artifact would let an in-place edit that deletes a naming
    criterion restore the pruned step silently - the exact direction this rule
    exists to close, using the artifact the freeze machinery protects.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-criteria-tampered'
    _write_status_metadata(
        plan_context,
        plan_id,
        {
            'execution_profile': 'minimal',
            'criteria_integrity': {'snapshot_frozen': True, 'snapshot_digest': '0' * 64},
        },
    )
    _write_criteria_snapshot(plan_context, plan_id, criteria=(NO_STEP_CRITERION,))

    result = cmd_compose(
        _compose_ns(
            plan_id=plan_id,
            change_type='feature',
            scope_estimate='multi_module',
            affected_files_count=5,
            phase_6_steps=','.join(_LANE_STEPS),
        )
    )

    assert result is not None and result['status'] == 'success'
    assert result['criteria_state'] == 'unreadable'
    assert result['lane_dropped'] == []
    assert set(read_manifest(plan_id)['phase_6']['steps']) == set(_LANE_STEPS)


# --- lanes preview: the same keep, and its own state report ------------------


def test_lanes_preview_applies_readable_criteria(plan_context, monkeypatch):
    """A plan-scoped preview with readable criteria keeps the step a criterion names."""
    _patch_element_lane(monkeypatch)
    plan_id = 'lanes-preview-criteria'
    _write_criteria_snapshot(plan_context, plan_id, criteria=('the finalize-step-security-audit pass runs',))

    result = cmd_lanes_preview(_lanes_preview_ns(plan_id, _LANE_STEPS))

    assert result is not None
    assert result['criteria_state'] == 'readable'
    assert 'finalize-step-security-audit' in result['lanes']['minimal']['phase_6_steps']


def test_lanes_preview_reports_absent_criteria_beside_the_configuration_projection(plan_context, monkeypatch):
    """With no criteria the preview shows the config projection AND names the state.

    Compose fails closed in this state and keeps more, so the preview says so
    rather than presenting its drops as the composed result.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'lanes-preview-absent'

    result = cmd_lanes_preview(_lanes_preview_ns(plan_id, _LANE_STEPS))

    assert result is not None
    assert result['criteria_state'] == 'absent'
    assert 'finalize-step-security-audit' not in result['lanes']['minimal']['phase_6_steps']


def test_lane_report_keeps_the_criteria_keep_out_of_binds_and_reason(plan_context, monkeypatch):
    """The criteria keep is a separate column, never a declaration neutralisation.

    Two shapes that a shared `reason` channel would corrupt: a criterion-named step
    with no declaration must not read as "neutralised" (there was nothing to
    neutralise), and a criterion-named step whose stored override IS in force must
    not lose `binds`.
    """
    from file_ops import get_marshal_path

    _patch_element_lane(monkeypatch)
    plan_id = 'lanes-preview-lane-report'
    marshal = {
        'plan': {
            'phase-6-finalize': {
                'steps': {step: ({'lane': 'full'} if step == 'sonar-roundtrip' else None) for step in _LANE_STEPS}
            }
        },
        'build': {'map': {'python': [{'glob': '**/*.py', 'role': 'production', 'build_class': 'compile'}]}},
    }
    marshal_path = get_marshal_path()
    marshal_path.parent.mkdir(parents=True, exist_ok=True)
    marshal_path.write_text(json.dumps(marshal, indent=2), encoding='utf-8')
    _write_criteria_snapshot(
        plan_context,
        plan_id,
        criteria=(
            'the finalize-step-security-audit pass runs before the push barrier',
            'the sonar-roundtrip step reports the head it read',
        ),
    )

    result = cmd_lanes_preview(_lanes_preview_ns(plan_id, _LANE_STEPS))

    assert result is not None
    rows = {row['step']: row for row in result['lane_report']}
    # No declaration, named by a criterion → nothing was neutralised.
    assert rows['finalize-step-security-audit']['declared'] == '-'
    assert rows['finalize-step-security-audit']['reason'] == ''
    assert rows['finalize-step-security-audit']['kept_by_criteria'] is True
    # A declaration that IS in force stays binding even though the criteria keep
    # the step the cutoff would otherwise drop.
    assert rows['sonar-roundtrip']['declared'] == 'full'
    assert rows['sonar-roundtrip']['binds'] is True
    assert rows['sonar-roundtrip']['reason'] == ''
    assert rows['sonar-roundtrip']['kept_by_criteria'] is True


def test_kept_by_criteria_is_false_where_the_rule_changed_nothing(plan_context, monkeypatch):
    """The column reports an actual keep, not a mention.

    Two shapes where a criterion names the step but the immunity fired no keep: an
    explicit ``off`` opt-out (the operator wins, the step is dropped from every
    lane) and a step no posture drops (``push`` is core/minimal, kept everywhere).
    A `true` here would tell the operator the rule saved a step it never touched.
    """
    from file_ops import get_marshal_path

    _patch_element_lane(monkeypatch)
    plan_id = 'lanes-preview-kept-by-criteria-false'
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
    _write_criteria_snapshot(
        plan_context,
        plan_id,
        criteria=(
            'the sonar-roundtrip step reports the head it read',
            'push must land on the base branch',
        ),
    )

    result = cmd_lanes_preview(_lanes_preview_ns(plan_id, _LANE_STEPS))

    assert result is not None
    # Non-vacuity guard: every assertion below also holds on a criteria read that
    # never happened, so the read itself must be shown to have produced the names.
    assert result['criteria_state'] == 'readable'
    rows = {row['step']: row for row in result['lane_report']}
    # A criterion-named step the operator opted out stays dropped and is not a keep.
    assert rows['sonar-roundtrip']['binds'] is True
    assert rows['sonar-roundtrip']['kept_by_criteria'] is False
    assert 'sonar-roundtrip' not in result['lanes']['minimal']['phase_6_steps']
    # A criterion-named step no posture drops needed no keep.
    assert rows['push']['kept_by_criteria'] is False


def test_a_deeply_nested_snapshot_fails_closed_instead_of_raising(plan_context, monkeypatch):
    """A document that exhausts the parser's recursion is a parse failure, not a crash.

    ``json.loads`` raises ``RecursionError`` on deep nesting rather than the usual
    ``ValueError``; escaping compose with it would turn a malformed artifact into an
    outage instead of the documented fail-closed keep.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-criteria-deep-json'
    work = plan_context.plan_dir_for(plan_id) / 'work'
    work.mkdir(parents=True, exist_ok=True)
    (work / 'criteria-snapshot.json').write_text('[' * 5000 + ']' * 5000, encoding='utf-8')

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result is not None and result['status'] == 'success'
    assert result['criteria_state'] == 'unreadable'
    assert result['lane_dropped'] == []


def test_a_trailing_prose_colon_after_the_identity_still_names_the_step(plan_context, monkeypatch):
    """A prose colon at a clause boundary is punctuation, not part of the id.

    ``finalize-step-security-audit: passes before release`` names the step; a
    tokeniser that keeps the colon would drop a required gate.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-prose-colon'
    _write_criteria_snapshot(
        plan_context, plan_id, criteria=('the finalize-step-security-audit: passes before release',)
    )

    result = _compose_with_posture(plan_context, plan_id, 'minimal')

    assert result['criteria_state'] == 'readable'
    assert 'finalize-step-security-audit' in read_manifest(plan_id)['phase_6']['steps']


def test_a_frozen_record_without_a_digest_is_unreadable(plan_context, monkeypatch):
    """A freeze that records no digest is not a binding: the artifact is refused.

    ``snapshot_state`` already calls this shape ``tampered``; the reader must agree,
    or a status record that lost its digest would let the cutoff prune unchecked.
    """
    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-criteria-frozen-no-digest'
    _write_status_metadata(
        plan_context,
        plan_id,
        {'execution_profile': 'minimal', 'criteria_integrity': {'snapshot_frozen': True}},
    )
    _write_criteria_snapshot(plan_context, plan_id, criteria=(NO_STEP_CRITERION,))

    result = cmd_compose(
        _compose_ns(
            plan_id=plan_id,
            change_type='feature',
            scope_estimate='multi_module',
            affected_files_count=5,
            phase_6_steps=','.join(_LANE_STEPS),
        )
    )

    assert result is not None and result['status'] == 'success'
    assert result['criteria_state'] == 'unreadable'
    assert result['lane_dropped'] == []


def test_a_frozen_snapshot_that_does_not_parse_is_unreadable(plan_context, monkeypatch):
    """A digest-matching snapshot this reader cannot parse is ``unreadable``, never ``absent``.

    Both states fail closed; the distinction is the label the operator sees, and
    the module contract says "does not parse" is unreadable.
    """
    import hashlib

    _patch_element_lane(monkeypatch)
    plan_id = 'required-step-criteria-frozen-unparsed'
    body = b'{not json'
    work = plan_context.plan_dir_for(plan_id) / 'work'
    work.mkdir(parents=True, exist_ok=True)
    (work / 'criteria-snapshot.json').write_bytes(body)
    _write_status_metadata(
        plan_context,
        plan_id,
        {
            'execution_profile': 'minimal',
            'criteria_integrity': {
                'snapshot_frozen': True,
                'snapshot_digest': hashlib.sha256(body).hexdigest(),
            },
        },
    )

    result = cmd_compose(
        _compose_ns(
            plan_id=plan_id,
            change_type='feature',
            scope_estimate='multi_module',
            affected_files_count=5,
            phase_6_steps=','.join(_LANE_STEPS),
        )
    )

    assert result is not None and result['status'] == 'success'
    assert result['criteria_state'] == 'unreadable'
    assert result['lane_dropped'] == []
