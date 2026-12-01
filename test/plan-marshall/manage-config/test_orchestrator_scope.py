#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the ``orchestrator`` effort scope + scalar-knob surface in manage-config.

Covers the sibling ``orchestrator`` block (a peer of ``plan``), added by this plan:

- ``effort read``/``resolve-target --role orchestrator.{surface}`` per-surface
  precedence: surface override -> ``orchestrator.effort.default`` -> ``plan.effort``
  -> ``inherit``.
- The ``orchestrator.effort.max`` uplift ceiling: it clamps a higher resolved
  per-surface level on the ordinal ladder; an unset ``max`` is a no-op.
- The unset-everywhere == today invariant: with no ``orchestrator`` config, every
  surface resolves to ``plan.effort`` exactly as ``effort read --default`` does.
- ``effort set --scope orchestrator[.{surface}|.max]`` round-trips, including the
  scalar-``effort``-string -> object normalisation on a per-surface write.
- ``orchestrator get/set --field parallelization_scope``: round-trip, the
  fail-closed unknown-field rejection, and the int >= 1 validation.
"""

# ruff: noqa: I001

from pathlib import Path
import json
from argparse import Namespace

from conftest import load_script_module

_cmd_effort_mod = load_script_module(
    'plan-marshall', 'manage-config', '_cmd_effort.py', module_name='_cmd_effort_for_orchestrator_scope_test'
)
_cmd_orchestrator_mod = load_script_module(
    'plan-marshall',
    'manage-config',
    '_cmd_orchestrator.py',
    module_name='_cmd_orchestrator_for_orchestrator_scope_test',
)
_config_defaults_mod = load_script_module(
    'plan-marshall', 'manage-config', '_config_defaults.py', module_name='_config_defaults_for_orchestrator_scope_test'
)

cmd_effort = _cmd_effort_mod.cmd_effort
cmd_effort_resolve_target = _cmd_effort_mod.cmd_effort_resolve_target
cmd_effort_set = _cmd_effort_mod.cmd_effort_set
cmd_orchestrator_get = _cmd_orchestrator_mod.cmd_orchestrator_get
cmd_orchestrator_set = _cmd_orchestrator_mod.cmd_orchestrator_set
get_default_config = _config_defaults_mod.get_default_config


def _write_marshal(fixture_dir: Path, config: dict) -> Path:
    marshal_path = fixture_dir / 'marshal.json'
    marshal_path.parent.mkdir(parents=True, exist_ok=True)
    marshal_path.write_text(json.dumps(config, indent=2), encoding='utf-8')
    return marshal_path


def _read_marshal(fixture_dir: Path) -> dict:
    data: dict = json.loads((fixture_dir / 'marshal.json').read_text(encoding='utf-8'))
    return data


def _read_role(role: str) -> dict:
    result: dict = cmd_effort(Namespace(role=role, phase=None, default=False))
    return result


# =============================================================================
# Per-surface precedence: surface -> default -> plan.effort -> inherit
# =============================================================================


def test_surface_override_wins_over_default(plan_context):
    """A per-surface override wins over the in-block ``default`` slot."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'analyze': 'level-6', 'default': 'level-4'}}, 'plan': {'effort': 'level-2'}},
    )

    result = _read_role('orchestrator.analyze')

    assert result['status'] == 'success'
    assert result['level'] == 'level-6'
    assert result['source'] == 'orchestrator.effort.analyze'
    assert result['role'] == 'orchestrator.analyze'


def test_surface_absent_walks_to_default_slot(plan_context):
    """A surface with no override walks to the ``default`` slot."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'analyze': 'level-6', 'default': 'level-4'}}, 'plan': {'effort': 'level-2'}},
    )

    for surface in ('decompose', 'reader'):
        result = _read_role(f'orchestrator.{surface}')
        assert result['status'] == 'success'
        assert result['level'] == 'level-4', f'{surface} should resolve to the default slot'
        assert result['source'] == 'orchestrator.effort.default'


def test_bare_orchestrator_resolves_default_slot(plan_context):
    """A bare ``--role orchestrator`` lookup resolves via the ``default`` slot."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'default': 'level-4'}}, 'plan': {'effort': 'level-2'}},
    )

    result = _read_role('orchestrator')

    assert result['status'] == 'success'
    assert result['level'] == 'level-4'
    assert result['source'] == 'orchestrator.effort.default'
    assert result['role'] == 'orchestrator'


def test_surface_and_default_absent_falls_through_to_plan_effort(plan_context):
    """A surface absent AND no default slot falls through to ``plan.effort``."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'decompose': 'level-5'}}, 'plan': {'effort': 'level-2'}},
    )

    result = _read_role('orchestrator.analyze')

    assert result['status'] == 'success'
    assert result['level'] == 'level-2'
    assert result['source'] == 'plan.effort'
    # the configured surface still resolves to its own value
    other = _read_role('orchestrator.decompose')
    assert other['level'] == 'level-5'
    assert other['source'] == 'orchestrator.effort.decompose'


def test_string_shorthand_applies_to_every_surface(plan_context):
    """A scalar ``orchestrator.effort`` string applies to every surface."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': 'level-6'}, 'plan': {'effort': 'level-2'}},
    )

    for surface in ('analyze', 'decompose', 'reader'):
        result = _read_role(f'orchestrator.{surface}')
        assert result['status'] == 'success'
        assert result['level'] == 'level-6'
        assert result['source'] == 'orchestrator.effort'


def test_no_plan_effort_resolves_inherit(plan_context):
    """With no orchestrator config AND no plan.effort, a surface resolves to inherit."""
    _write_marshal(plan_context.fixture_dir, {})

    result = _read_role('orchestrator.analyze')

    assert result['status'] == 'success'
    assert result['level'] == 'inherit'
    assert result['source'] == 'implicit_default'


def test_unknown_surface_is_rejected(plan_context):
    """An unregistered orchestrator surface is rejected."""
    _write_marshal(plan_context.fixture_dir, {'orchestrator': {'effort': {'default': 'level-4'}}})

    result = _read_role('orchestrator.bogus')

    assert result['status'] == 'error'
    assert 'bogus' in result['error']


# =============================================================================
# max ceiling clamp
# =============================================================================


def test_max_clamps_a_higher_surface_level(plan_context):
    """``max`` clamps a resolved per-surface level that exceeds the ceiling."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'analyze': 'level-7', 'max': 'level-4'}}},
    )

    result = _read_role('orchestrator.analyze')

    assert result['status'] == 'success'
    assert result['level'] == 'level-4', 'level-7 must clamp down to the level-4 ceiling'
    assert result['source'] == 'orchestrator.effort.max (clamp)'


def test_max_clamps_the_default_slot_resolution(plan_context):
    """The clamp applies to a value resolved through the default slot too."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'default': 'level-7', 'max': 'level-3'}}},
    )

    result = _read_role('orchestrator.decompose')

    assert result['status'] == 'success'
    assert result['level'] == 'level-3'
    assert result['source'] == 'orchestrator.effort.max (clamp)'


def test_max_is_a_noop_when_resolved_below_ceiling(plan_context):
    """``max`` does not raise a level that already sits below the ceiling."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'analyze': 'level-2', 'max': 'level-5'}}},
    )

    result = _read_role('orchestrator.analyze')

    assert result['status'] == 'success'
    assert result['level'] == 'level-2', 'a level below the ceiling is unchanged'
    assert result['source'] == 'orchestrator.effort.analyze'


def test_unset_max_is_a_noop(plan_context):
    """With ``max`` unset, a high per-surface level is returned unclamped."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'analyze': 'level-7'}}},
    )

    result = _read_role('orchestrator.analyze')

    assert result['status'] == 'success'
    assert result['level'] == 'level-7'
    assert result['source'] == 'orchestrator.effort.analyze'


def test_invalid_max_level_is_rejected(plan_context):
    """An invalid ``max`` level keyword surfaces as an error."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'analyze': 'level-5', 'max': 'level-99'}}},
    )

    result = _read_role('orchestrator.analyze')

    assert result['status'] == 'error'
    assert 'orchestrator.effort.max' in result['error']


# =============================================================================
# unset-everywhere == today invariant
# =============================================================================


def test_unset_orchestrator_resolves_identically_to_default(plan_context):
    """With ``orchestrator`` unset, every surface resolves to ``plan.effort`` == today.

    The `effort read --default` short-circuit is exactly what the three
    orchestrator dispatch surfaces used before this plan; the unset invariant is
    that each surface now resolves to the same level.
    """
    _write_marshal(plan_context.fixture_dir, {'plan': {'effort': 'level-3'}})

    default_result = cmd_effort(Namespace(role=None, phase=None, default=True))
    assert default_result['level'] == 'level-3'

    for surface in ('analyze', 'decompose', 'reader'):
        result = _read_role(f'orchestrator.{surface}')
        assert result['status'] == 'success'
        assert result['level'] == default_result['level']
        assert result['source'] == 'plan.effort'


def test_empty_orchestrator_block_falls_through_to_plan_effort(plan_context):
    """An explicit empty ``orchestrator: {}`` block is inert — falls through to plan.effort."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {}, 'plan': {'effort': 'level-3'}},
    )

    result = _read_role('orchestrator.reader')

    assert result['status'] == 'success'
    assert result['level'] == 'level-3'
    assert result['source'] == 'plan.effort'


# =============================================================================
# Materialised-default == unset behavioural equivalence (D5b, load-bearing)
# =============================================================================


def test_materialised_effort_resolves_identically_to_unset(plan_context):
    """The seeded ``effort: {}`` resolves every surface identically to a legacy block.

    Effort half of the no-behaviour-change invariant. A NON-DEFAULT ``plan.effort``
    (``level-5``) is used deliberately: it proves the empty effort object preserves
    the fall-through COUPLING to ``plan.effort``. A materialisation that baked in
    concrete effort leaves (e.g. ``default: level-3``) would resolve to those leaves
    instead and diverge here.
    """
    seeded = get_default_config()['orchestrator']  # auto_emit + effort:{} + scope:1
    legacy = {'auto_emit': False}  # genuine pre-materialisation shape (no effort key)

    resolutions: dict[str, list] = {}
    for label, block in (('seeded', seeded), ('legacy', legacy)):
        _write_marshal(
            plan_context.fixture_dir,
            {'orchestrator': block, 'plan': {'effort': 'level-5'}},
        )
        per_surface = []
        for surface in ('analyze', 'decompose', 'reader'):
            r = _read_role(f'orchestrator.{surface}')
            assert r['status'] == 'success'
            per_surface.append((r['level'], r['source']))
        resolutions[label] = per_surface

    # identical resolution for every surface, and each follows plan.effort
    assert resolutions['seeded'] == resolutions['legacy']
    assert resolutions['seeded'] == [('level-5', 'plan.effort')] * 3


def test_materialised_scope_resolves_identically_to_unset(plan_context):
    """The seeded ``parallelization_scope: 1`` yields the same effective ask pre-fill.

    Scope half of the invariant. The ask pre-fill contract (plan-orchestrator
    init Step 4) is ``value if set else 1``: a legacy block returns ``set: False``
    and the ask keeps its hard-coded ``1``; the seeded block returns
    ``set: True, value: 1`` and the ask uses that same ``1``. Both worlds pre-fill
    ``1``.
    """

    def _effective_prefill() -> int:
        result = cmd_orchestrator_get(Namespace(field='parallelization_scope'))
        assert result['status'] == 'success'
        return result['value'] if result['set'] else 1

    _write_marshal(plan_context.fixture_dir, {'orchestrator': get_default_config()['orchestrator']})
    seeded_prefill = _effective_prefill()

    _write_marshal(plan_context.fixture_dir, {'orchestrator': {'auto_emit': False}})
    legacy_prefill = _effective_prefill()

    assert seeded_prefill == legacy_prefill == 1


# =============================================================================
# resolve-target
# =============================================================================


def test_resolve_target_returns_variant_name(plan_context):
    """``resolve-target --role orchestrator.analyze`` returns the level variant."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'analyze': 'level-5'}}},
    )

    result = cmd_effort_resolve_target(Namespace(role='orchestrator.analyze', phase=None, default=False))

    assert result['status'] == 'success'
    assert result['level'] == 'level-5'
    assert result['target'] == 'execution-context-level-5'


def test_resolve_target_inherit_returns_canonical(plan_context):
    """A surface resolving to inherit maps to the canonical execution-context."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_effort_resolve_target(Namespace(role='orchestrator.decompose', phase=None, default=False))

    assert result['status'] == 'success'
    assert result['level'] == 'inherit'
    assert result['target'] == 'execution-context'


# =============================================================================
# effort set --scope orchestrator[.{surface}|.max]
# =============================================================================


def test_set_scope_orchestrator_scalar_shorthand(plan_context):
    """``--scope orchestrator`` writes the scalar shorthand ``orchestrator.effort``."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_effort_set(Namespace(scope='orchestrator', level='level-4'))

    assert result['status'] == 'success'
    assert result['target'] == 'orchestrator.effort'
    config = _read_marshal(plan_context.fixture_dir)
    assert config['orchestrator']['effort'] == 'level-4'


def test_set_scope_orchestrator_surface_creates_object(plan_context):
    """``--scope orchestrator.analyze`` creates the effort object with the surface key."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_effort_set(Namespace(scope='orchestrator.analyze', level='level-5'))

    assert result['status'] == 'success'
    assert result['target'] == 'orchestrator.effort.analyze'
    config = _read_marshal(plan_context.fixture_dir)
    assert config['orchestrator']['effort'] == {'analyze': 'level-5'}


def test_set_scope_orchestrator_max(plan_context):
    """``--scope orchestrator.max`` writes the uplift ceiling."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_effort_set(Namespace(scope='orchestrator.max', level='level-4'))

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    assert config['orchestrator']['effort'] == {'max': 'level-4'}


def test_set_scope_orchestrator_surface_normalises_scalar_into_object(plan_context):
    """A per-surface write normalises a pre-existing scalar effort into an object.

    The prior scalar value is seeded into the ``default`` slot so the write does
    not silently drop it, and sibling sub-keys survive.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': 'level-3'}},
    )

    result = cmd_effort_set(Namespace(scope='orchestrator.analyze', level='level-6'))

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    assert config['orchestrator']['effort'] == {'default': 'level-3', 'analyze': 'level-6'}


def test_set_scope_orchestrator_surface_preserves_siblings(plan_context):
    """A per-surface write preserves sibling sub-keys already in the object."""
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'effort': {'analyze': 'level-6', 'max': 'level-7'}}},
    )

    result = cmd_effort_set(Namespace(scope='orchestrator.decompose', level='level-5'))

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    assert config['orchestrator']['effort'] == {
        'analyze': 'level-6',
        'max': 'level-7',
        'decompose': 'level-5',
    }


def test_set_scope_orchestrator_unknown_subkey_rejected(plan_context):
    """An unwritable ``orchestrator.<key>`` scope is rejected."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_effort_set(Namespace(scope='orchestrator.bogus', level='level-5'))

    assert result['status'] == 'error'
    assert 'bogus' in result['error']


def test_set_scope_orchestrator_invalid_level_rejected(plan_context):
    """An invalid level keyword is rejected on an orchestrator write."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_effort_set(Namespace(scope='orchestrator.analyze', level='level-99'))

    assert result['status'] == 'error'


def test_set_scope_orchestrator_round_trips_through_read(plan_context):
    """A written surface override reads back at the same level."""
    _write_marshal(plan_context.fixture_dir, {})

    set_result = cmd_effort_set(Namespace(scope='orchestrator.reader', level='level-5'))
    assert set_result['status'] == 'success'

    read_result = _read_role('orchestrator.reader')
    assert read_result['status'] == 'success'
    assert read_result['level'] == 'level-5'


# =============================================================================
# orchestrator get/set --field parallelization_scope
# =============================================================================


def test_orchestrator_set_parallelization_scope_round_trips(plan_context):
    """``orchestrator set --field parallelization_scope`` persists an int >= 1."""
    _write_marshal(plan_context.fixture_dir, {})

    set_result = cmd_orchestrator_set(Namespace(field='parallelization_scope', value='3'))

    assert set_result['status'] == 'success'
    assert set_result['value'] == 3
    config = _read_marshal(plan_context.fixture_dir)
    assert config['orchestrator']['parallelization_scope'] == 3

    get_result = cmd_orchestrator_get(Namespace(field='parallelization_scope'))
    assert get_result['status'] == 'success'
    assert get_result['value'] == 3
    assert get_result['set'] is True


def test_orchestrator_get_unset_reports_canonical_default(plan_context):
    """``orchestrator get`` on an unset field reports the canonical default, set False.

    Now that ``parallelization_scope`` is seeded into ``DEFAULT_ORCHESTRATOR``, the
    unset fallback ``value`` is its canonical default ``1`` (not ``None``) — a more
    truthful signal. The load-bearing ``set: False`` flag is unchanged, so a caller
    (the ask pre-fill) that keys off ``set`` still applies its own default; the
    reported value flip is behaviourally inert.
    """
    _write_marshal(plan_context.fixture_dir, {})

    get_result = cmd_orchestrator_get(Namespace(field='parallelization_scope'))

    assert get_result['status'] == 'success'
    assert get_result['value'] == 1
    assert get_result['set'] is False


def test_orchestrator_set_unknown_field_is_rejected(plan_context):
    """An unknown scalar field fails closed rather than persisting silently."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_orchestrator_set(Namespace(field='bogus_knob', value='1'))

    assert result['status'] == 'error'
    assert result.get('error_type') == 'unknown_field'
    # nothing was persisted
    config = _read_marshal(plan_context.fixture_dir)
    assert 'orchestrator' not in config or 'bogus_knob' not in config.get('orchestrator', {})


def test_orchestrator_get_unknown_field_is_rejected(plan_context):
    """``orchestrator get`` on an unknown field also fails closed."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_orchestrator_get(Namespace(field='bogus_knob'))

    assert result['status'] == 'error'
    assert result.get('error_type') == 'unknown_field'


def test_orchestrator_set_parallelization_scope_rejects_zero(plan_context):
    """``parallelization_scope`` must be >= 1 — zero is rejected."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_orchestrator_set(Namespace(field='parallelization_scope', value='0'))

    assert result['status'] == 'error'


def test_orchestrator_set_parallelization_scope_rejects_negative(plan_context):
    """A negative ``parallelization_scope`` is rejected."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_orchestrator_set(Namespace(field='parallelization_scope', value='-2'))

    assert result['status'] == 'error'


def test_orchestrator_set_parallelization_scope_rejects_non_int(plan_context):
    """A non-integer ``parallelization_scope`` is rejected."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_orchestrator_set(Namespace(field='parallelization_scope', value='abc'))

    assert result['status'] == 'error'


def test_orchestrator_set_parallelization_scope_accepts_one(plan_context):
    """The minimum valid ``parallelization_scope`` (1) is accepted."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_orchestrator_set(Namespace(field='parallelization_scope', value='1'))

    assert result['status'] == 'success'
    assert result['value'] == 1


# =============================================================================
# Effort-pin independence: a pinned surface does not track plan.effort
# =============================================================================
#
# The existing coverage above walks the precedence, the default slot, the
# fall-through, the string shorthand, the `max` clamp, and the unset-equals-today
# invariant — but NONE of it varies ``plan.effort`` while a pin is held, which is
# the single property an explicit per-surface pin exists to provide.
#
# The two arms below are a MATCHED PAIR and neither stands alone. The positive arm
# holds a pin while ``plan.effort`` moves and asserts the resolution does not move;
# on its own that is satisfied by a resolver which ignores ``plan.effort``
# altogether. The negative arm removes the pin, changes nothing else, and asserts
# the resolution DOES move — which is what makes the positive arm evidence rather
# than a tautology.

#: Two distinct plan-wide fallbacks the pin is held against. Both differ from
#: _PINNED_LEVEL, so a resolution that equals the pin cannot be a coincidental
#: read of either fallback.
_PLAN_EFFORT_ARM_A = 'level-2'
_PLAN_EFFORT_ARM_B = 'level-4'

#: The pinned per-surface level. Deliberately distinct from BOTH fallbacks above.
_PINNED_LEVEL = 'level-6'


def _resolve_under_plan_effort(fixture_dir: Path, orchestrator_block: dict, plan_effort: str, surface: str) -> tuple:
    """Resolve one surface under one ``plan.effort`` value; return (level, source)."""
    _write_marshal(
        fixture_dir,
        {'orchestrator': orchestrator_block, 'plan': {'effort': plan_effort}},
    )
    result = _read_role(f'orchestrator.{surface}')
    assert result['status'] == 'success', f'{surface} failed to resolve: {result}'
    return result['level'], result['source']


def test_a_pinned_surface_does_not_move_when_plan_effort_moves(plan_context):
    """Positive arm — a pinned surface is independent of the plan-wide fallback.

    Asserted on the ``source`` as well as the ``level``, and that is not belt-and-
    braces: a surface whose pinned level happens to EQUAL the inherited level
    resolves to an identical ``level`` whether or not the pin landed, so ``level``
    alone cannot witness the pin. ``source`` is the field that can.
    """
    assert _cmd_effort_mod.ORCHESTRATOR_SURFACES, (
        'ORCHESTRATOR_SURFACES is empty — the loop below would iterate zero times and this test '
        'would pass vacuously without exercising a single surface'
    )
    for surface in _cmd_effort_mod.ORCHESTRATOR_SURFACES:
        pinned = {'effort': {surface: _PINNED_LEVEL}}

        arm_a = _resolve_under_plan_effort(plan_context.fixture_dir, pinned, _PLAN_EFFORT_ARM_A, surface)
        arm_b = _resolve_under_plan_effort(plan_context.fixture_dir, pinned, _PLAN_EFFORT_ARM_B, surface)

        assert arm_a == arm_b, (
            f'pinned surface {surface} resolved differently across two plan.effort values: '
            f'{_PLAN_EFFORT_ARM_A} -> {arm_a} versus {_PLAN_EFFORT_ARM_B} -> {arm_b}. '
            'A pinned surface must not track the plan-wide fallback.'
        )
        assert arm_a == (_PINNED_LEVEL, f'orchestrator.effort.{surface}'), (
            f'pinned surface {surface} resolved to {arm_a}, expected the pinned level '
            f'{_PINNED_LEVEL} with source orchestrator.effort.{surface}. A returned source of '
            'plan.effort means the pin is not in force at all.'
        )


def test_an_unpinned_surface_tracks_plan_effort(plan_context):
    """Negative arm — with the pin removed and nothing else changed, the level MOVES.

    Without this arm the positive arm above is a tautology: a resolver that never
    consulted ``plan.effort`` would satisfy it. Here the same two fallback values
    must produce two DIFFERENT resolutions, each sourced from ``plan.effort``.
    """
    assert _cmd_effort_mod.ORCHESTRATOR_SURFACES, (
        'ORCHESTRATOR_SURFACES is empty — the loop below would iterate zero times and this test '
        'would pass vacuously without exercising a single surface'
    )
    for surface in _cmd_effort_mod.ORCHESTRATOR_SURFACES:
        unpinned: dict = {'effort': {}}  # the pin removed; the block itself unchanged

        arm_a = _resolve_under_plan_effort(plan_context.fixture_dir, unpinned, _PLAN_EFFORT_ARM_A, surface)
        arm_b = _resolve_under_plan_effort(plan_context.fixture_dir, unpinned, _PLAN_EFFORT_ARM_B, surface)

        assert arm_a == (_PLAN_EFFORT_ARM_A, 'plan.effort'), (
            f'unpinned surface {surface} resolved to {arm_a} under plan.effort='
            f'{_PLAN_EFFORT_ARM_A}, expected it to track the fallback'
        )
        assert arm_b == (_PLAN_EFFORT_ARM_B, 'plan.effort'), (
            f'unpinned surface {surface} resolved to {arm_b} under plan.effort='
            f'{_PLAN_EFFORT_ARM_B}, expected it to track the fallback'
        )
        assert arm_a != arm_b, (
            f'unpinned surface {surface} resolved identically ({arm_a}) under two different '
            'plan.effort values, so the resolver is not reading the fallback at all and the '
            'pinned arm above proves nothing'
        )


# =============================================================================
# orchestrator get/set --field decision_confidence_threshold
# =============================================================================
#
# The `handle-open` verb's decide-vs-present boundary. Its contract is
# "an integer 0..100, strictly-greater semantics" — so the bounds are inclusive
# at BOTH ends, a bool is not an int here, and a float is refused rather than
# truncated (a silently rounded 90.5 would read as a deliberate 90).

_THRESHOLD_FIELD = 'decision_confidence_threshold'


def test_threshold_set_accepts_both_endpoints_and_reads_back(plan_context):
    """`--value 0` and `--value 100` both persist and read back unchanged."""
    for value in ('0', '100'):
        _write_marshal(plan_context.fixture_dir, {})

        set_result = cmd_orchestrator_set(Namespace(field=_THRESHOLD_FIELD, value=value))

        assert set_result['status'] == 'success', f'--value {value} was refused: {set_result}'
        assert set_result['value'] == int(value)
        assert _read_marshal(plan_context.fixture_dir)['orchestrator'][_THRESHOLD_FIELD] == int(value)

        get_result = cmd_orchestrator_get(Namespace(field=_THRESHOLD_FIELD))

        assert get_result['status'] == 'success'
        assert get_result['value'] == int(value)
        assert get_result['set'] is True


def test_threshold_set_accepts_an_integer_inside_the_range(plan_context):
    """A mid-range value round-trips as an int, not as the string it arrived as."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_orchestrator_set(Namespace(field=_THRESHOLD_FIELD, value=' 42 '))

    assert result['status'] == 'success'
    assert result['value'] == 42
    assert isinstance(result['value'], int)


def test_threshold_get_unset_returns_the_seeded_default_with_set_false(plan_context):
    """On a block that does not carry the key, `get` reports the seeded figure and `set: false`.

    The unset case is the one the Done-when's `set: false` clause describes; a
    freshly seeded block materialises the key, so there the same figure reads back
    with `set: true` (see `test_config_defaults.py`).
    """
    _write_marshal(plan_context.fixture_dir, {})

    get_result = cmd_orchestrator_get(Namespace(field=_THRESHOLD_FIELD))

    assert get_result['status'] == 'success'
    assert get_result['value'] == _config_defaults_mod.DEFAULT_ORCHESTRATOR[_THRESHOLD_FIELD]
    assert get_result['set'] is False


def test_threshold_set_refuses_every_invalid_value_and_writes_nothing(plan_context):
    """`101`, `-1`, `true`, `90.5` and `ninety` are refused with no write."""
    for value in ('101', '-1', 'true', '90.5', 'ninety'):
        _write_marshal(plan_context.fixture_dir, {})

        result = cmd_orchestrator_set(Namespace(field=_THRESHOLD_FIELD, value=value))

        assert result['status'] == 'error', f'--value {value!r} was accepted: {result}'
        assert _THRESHOLD_FIELD not in _read_marshal(plan_context.fixture_dir).get('orchestrator', {}), (
            f'--value {value!r} was refused but still written'
        )


def test_threshold_set_refuses_a_real_bool_and_a_real_float(plan_context):
    """A bool and a float pass the CLI as objects too; both are refused, not coerced."""
    for value in (True, 90.5):
        _write_marshal(plan_context.fixture_dir, {})

        result = cmd_orchestrator_set(Namespace(field=_THRESHOLD_FIELD, value=value))

        assert result['status'] == 'error', f'{value!r} was accepted: {result}'
        assert _THRESHOLD_FIELD not in _read_marshal(plan_context.fixture_dir).get('orchestrator', {})


def test_epic_md_warn_bytes_set_coerces_to_an_int_and_refuses_a_bad_count(plan_context):
    """The knob is a byte count: an int >= 1, coerced from the CLI string.

    A byte count is compared against a measured file size, so a stored string would
    make every comparison a type error the reader has to guess about — and a
    silently truncated float would read as a deliberate threshold.
    """
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_orchestrator_set(Namespace(field='epic_md_warn_bytes', value=' 90000 '))

    assert result['status'] == 'success', f'the byte count was refused: {result}'
    assert result['value'] == 90_000
    assert isinstance(result['value'], int)
    assert _read_marshal(plan_context.fixture_dir)['orchestrator']['epic_md_warn_bytes'] == 90_000

    for value in ('0', '-1', 'true', '90000.5', 'many', True, 0):
        _write_marshal(plan_context.fixture_dir, {})

        refused = cmd_orchestrator_set(Namespace(field='epic_md_warn_bytes', value=value))

        assert refused['status'] == 'error', f'--value {value!r} was accepted: {refused}'
        assert 'epic_md_warn_bytes' not in _read_marshal(plan_context.fixture_dir).get('orchestrator', {})


def test_threshold_typo_is_refused_as_an_unknown_field(plan_context):
    """`decision_confidence_thresholds` is a typo, refused by the whitelist."""
    _write_marshal(plan_context.fixture_dir, {})

    set_result = cmd_orchestrator_set(Namespace(field='decision_confidence_thresholds', value='90'))
    get_result = cmd_orchestrator_get(Namespace(field='decision_confidence_thresholds'))

    assert set_result['status'] == 'error'
    assert set_result.get('error_type') == 'unknown_field'
    assert get_result['status'] == 'error'
    assert get_result.get('error_type') == 'unknown_field'
    assert 'decision_confidence_thresholds' not in _read_marshal(plan_context.fixture_dir).get('orchestrator', {})


def test_threshold_get_refuses_a_stored_out_of_range_value(plan_context):
    """A hand-edited out-of-range value fails the READ closed, not open.

    `set` never writes one, but `marshal.json` is a file an operator can edit.
    Returning `-1` as a successful read would let every item whose confidence is
    at least zero exceed the threshold, and the verb cannot tell that from a
    deliberate setting — so the read refuses and the caller's fail-closed
    fallback (`100`) applies.
    """
    for stored in (-1, 101):
        _write_marshal(plan_context.fixture_dir, {'orchestrator': {_THRESHOLD_FIELD: stored}})

        get_result = cmd_orchestrator_get(Namespace(field=_THRESHOLD_FIELD))

        assert get_result['status'] == 'error', f'a stored {stored} was read as valid: {get_result}'
        assert _THRESHOLD_FIELD in get_result['error']


def test_threshold_get_refuses_a_stored_string_value(plan_context):
    """A stored `"42"` is refused: `set` normalises, so a string was never written by it."""
    _write_marshal(plan_context.fixture_dir, {'orchestrator': {_THRESHOLD_FIELD: '42'}})

    get_result = cmd_orchestrator_get(Namespace(field=_THRESHOLD_FIELD))

    assert get_result['status'] == 'error', f'a stored string was read as valid: {get_result}'
    assert 'integer 0 to 100' in get_result['error']


def test_orchestrator_get_refuses_a_malformed_block_instead_of_defaulting(plan_context):
    """A PRESENT non-dict `orchestrator` block fails closed rather than reading as unset.

    Falling back to the seeded default here would answer `success` with a value
    no reader wrote — and for the threshold that means 90 instead of the
    contract's fail-closed 100.
    """
    _write_marshal(plan_context.fixture_dir, {'orchestrator': []})

    get_result = cmd_orchestrator_get(Namespace(field=_THRESHOLD_FIELD))

    assert get_result['status'] == 'error'
    assert 'not a dictionary' in get_result['error']


# =============================================================================
# The three block states `get` must tell apart: null, absent and non-dict
# =============================================================================


def test_orchestrator_get_refuses_a_json_null_block_instead_of_defaulting(plan_context):
    """An explicit JSON `null` is a malformed file, never an unset knob.

    `null` parses to `None`, which is not a dictionary, so it takes the same
    refusal as any other malformed block. Reading it as "unset" would answer
    `success` with a value no reader wrote — for the threshold, the seeded `90`
    instead of the contract's fail-closed `100`.
    """
    _write_marshal(plan_context.fixture_dir, {'orchestrator': None})

    get_result = cmd_orchestrator_get(Namespace(field=_THRESHOLD_FIELD))

    assert get_result['status'] == 'error', f'a null block was read as success: {get_result}'
    assert 'not a dictionary' in get_result['error']


def test_orchestrator_get_reads_an_absent_block_as_the_seeded_default(plan_context):
    """An ABSENT block is the one case that takes the seeded default, with `set: false`.

    The three cases are one rule read three ways: absent falls through to the
    seed, while a present-but-malformed block (null or a non-dict) is refused.
    An absent block must never be refused, because a project that has not yet
    written the block is exactly the un-configured state the seed exists for.
    """
    _write_marshal(plan_context.fixture_dir, {})

    fields = [field for field in _cmd_orchestrator_mod.ORCHESTRATOR_SCALAR_FIELDS if field != 'use_worktree']
    assert fields, 'the scalar whitelist resolved no ordinary field — the absent-block check would be vacuous'
    for field in fields:
        get_result = cmd_orchestrator_get(Namespace(field=field))

        assert get_result['status'] == 'success', f'{field} was refused on an absent block: {get_result}'
        assert get_result['value'] == _config_defaults_mod.DEFAULT_ORCHESTRATOR.get(field)
        assert get_result['set'] is False


def test_orchestrator_get_never_answers_a_malformed_block_from_the_seed(plan_context):
    """The two malformed shapes and the absent shape stay distinguishable in ONE table.

    Pinned as a table rather than three scattered asserts so a future change that
    collapses two states into one has to rewrite the table that says they differ.
    """
    cases = (
        ('absent', {}, 'success'),
        ('null', {'orchestrator': None}, 'error'),
        ('non-dict', {'orchestrator': []}, 'error'),
    )
    observed = {}
    for name, config, _expected in cases:
        _write_marshal(plan_context.fixture_dir, config)
        observed[name] = cmd_orchestrator_get(Namespace(field=_THRESHOLD_FIELD))['status']

    assert observed == {name: expected for name, _config, expected in cases}, (
        f'the three block states were not told apart: {observed}'
    )


def test_a_malformed_callers_file_answers_the_documented_reason(plan_context):
    """The caller's OWN file answers the specific reason the documentation promises.

    `unreadable` collapsed "not valid JSON" and "not a JSON object" into one answer
    for every field but `use_worktree`, whose knob-file path already told them apart.
    """
    cases = (('{not json', 'invalid_json'), ('["not", "an", "object"]', 'not_object'))
    observed = {}
    for content, _reason in cases:
        (plan_context.fixture_dir / 'marshal.json').write_text(content, encoding='utf-8')
        observed[content] = cmd_orchestrator_get(Namespace(field=_THRESHOLD_FIELD)).get('reason')

    assert observed == dict(cases), observed


def test_invalid_json_in_the_local_marshal_never_answers_a_seeded_default(plan_context):
    """An unreadable `marshal.json` never turns into a passing read.

    `load_config` raises on invalid JSON and `main()` catches only
    `ConcurrentConfigModificationError`, so today the failure surfaces as an
    exception. The pin is the CONTRACT, not the exception type: whatever shape the
    failure takes — a raise, a process exit, or a later `error_exit` — it must never
    answer `success` with the seeded figure, which is the fail-open direction. A
    future conversion to `error_exit` is an improvement and keeps this green.
    """
    (plan_context.fixture_dir / 'marshal.json').write_text('{not json', encoding='utf-8')

    try:
        get_result = cmd_orchestrator_get(Namespace(field=_THRESHOLD_FIELD))
    except SystemExit as exc:
        assert exc.code not in (0, None), 'a malformed file exited successfully'
        return
    except ValueError:
        return

    assert get_result['status'] != 'success', f'a malformed file answered success: {get_result}'
    assert get_result.get('value') != _config_defaults_mod.DEFAULT_ORCHESTRATOR[_THRESHOLD_FIELD]


def test_the_scalar_whitelist_is_derived_from_the_known_keys(plan_context):
    """The scalar whitelist IS the authoritative key set minus `effort`.

    Pinned explicitly so a future key cannot be added to the block's known set and
    seeded while the `orchestrator get/set` verb silently keeps rejecting it.
    """
    known = set(_config_defaults_mod.ORCHESTRATOR_KNOWN_KEYS)
    scalar = set(_cmd_orchestrator_mod.ORCHESTRATOR_SCALAR_FIELDS)

    assert known, 'ORCHESTRATOR_KNOWN_KEYS is empty — the derivation would be vacuous'
    assert scalar == known - {'effort'}
