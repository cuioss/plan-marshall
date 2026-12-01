#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the sync-defaults command in manage-config.

Covers the non-destructive deep-merge contract:
- empty marshal.json gains all defaults
- user-set keys are preserved while missing ones are added
- deeply-nested missing sub-keys are added (including the keyed-map step structure)
- idempotency (re-running adds nothing)
- TOON output enumerates added dotted paths correctly

and the verb's DECLARED SURFACE: ``sync-defaults`` consumes no plan identifier,
so it declares none. Every namespace here is produced by the script's own
parser (see :func:`_sync_ns`), which is what keeps that claim honest — a
hand-built namespace can carry an attribute the CLI never supplies, and did.
"""

# ruff: noqa: I001

from pathlib import Path
import copy
import json
from argparse import Namespace
from functools import cache
from typing import cast

import _config_core
import pytest

from conftest import load_script_module, parse_ns

_MANAGE_CONFIG = ('plan-marshall', 'manage-config')
_SCRIPT = (*_MANAGE_CONFIG, 'manage-config.py')

_sync_mod = load_script_module(
    'plan-marshall', 'manage-config', '_cmd_sync_defaults.py', module_name='_cmd_sync_defaults_for_sync_test'
)
_config_defaults_mod = load_script_module(
    'plan-marshall', 'manage-config', '_config_defaults.py', module_name='_config_defaults_for_sync_provisioning_test'
)

cmd_sync_defaults = _sync_mod.cmd_sync_defaults

_cmd_quality_phases_mod = load_script_module(
    'plan-marshall', 'manage-config', '_cmd_quality_phases.py', module_name='_cmd_quality_phases_for_sync_flow'
)
_cmd_system_plan_mod = load_script_module(
    'plan-marshall', 'manage-config', '_cmd_system_plan.py', module_name='_cmd_system_plan_for_sync_flow'
)

cmd_plan = _cmd_system_plan_mod.cmd_plan


# The namespace the real ``sync-defaults`` parser produces, built ONCE (parse_ns
# re-executes the script module on every call) and copied per test.
_SYNC_NS_TEMPLATE: Namespace = parse_ns(*_SCRIPT, 'sync-defaults', register=False)


def _sync_ns() -> Namespace:
    """Args for ``manage-config sync-defaults``, built by the script's own parser.

    Every call here used to hand-build ``Namespace(audit_plan_id=None)``. That
    namespace named a flag the verb does not declare and the handler never reads
    — ``cmd_sync_defaults`` takes no plan identifier at all — so the tests kept
    describing an attribution channel that did not exist, and would have gone on
    doing so after the declaration was retired. Driving the production parser
    makes the namespace BE the declared surface: an argument the CLI does not
    accept cannot be smuggled in, and a flag added or removed is reflected here
    with no test edit.
    """
    return copy.copy(_SYNC_NS_TEMPLATE)


# =============================================================================
# Keyed-map serial-form helpers
# =============================================================================
#
# `plan.phase-6-finalize.steps` and `plan.phase-5-execute.verification_steps`
# serialize on disk as the canonical keyed map: an id-keyed object
# `{step_id: {params}}` (`{}` for a config-less step). The default seed is
# therefore a dict, which the deep-merge recurses into: a present step key keeps
# its value while missing sibling step keys (and missing per-step params) are
# back-filled from the default keyed map.


def _params_for(steps_map: dict, step_id: str):
    """Return a step's params from a keyed-map steps object.

    Returns the step's nested param object (``{}`` for a config-less step).
    Raises ``KeyError`` when the step id is absent.
    """
    return steps_map[step_id]


def _write_marshal(fixture_dir: Path, config: dict) -> Path:
    marshal_path = fixture_dir / 'marshal.json'
    marshal_path.parent.mkdir(parents=True, exist_ok=True)
    marshal_path.write_text(json.dumps(config, indent=2), encoding='utf-8')
    return marshal_path


def _read_marshal(fixture_dir: Path) -> dict:
    data: dict = json.loads((fixture_dir / 'marshal.json').read_text(encoding='utf-8'))
    return data


def test_sync_defaults_errors_when_uninitialized(plan_context):
    """sync-defaults fails cleanly when marshal.json does not exist."""
    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'error'
    assert 'marshal.json' in result['error'].lower()


def test_sync_defaults_empty_marshal_gains_all_defaults(plan_context):
    """An empty marshal.json gains every key present in get_default_config()."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    assert result['added_count'] > 0
    config = _read_marshal(plan_context.fixture_dir)
    # the steps default is the keyed-map form; auto_rebase_threshold nests in
    # the nested param object for default:branch-cleanup
    steps = config['plan']['phase-6-finalize']['steps']
    assert isinstance(steps, dict)
    branch_cleanup = _params_for(steps, 'default:branch-cleanup')
    assert branch_cleanup['auto_rebase_threshold'] == 'no_overlap_only'
    assert config['project']['default_base_branch'] == 'main'
    # Top-level default keys are added
    assert 'plan' in result['added']
    assert 'project' in result['added']


def test_sync_defaults_backfills_orchestrator_block(plan_context):
    """A config lacking the ``orchestrator`` block gains the fully-seeded block on sync.

    ``get_default_config()`` seeds ``orchestrator`` with every settable knob at its
    effective default (``auto_emit`` False, ``effort`` empty ``{}``,
    ``parallelization_scope`` 1, ``use_worktree`` False; a sibling of ``plan``), so
    the non-destructive deep-merge back-fills the whole block into a config that
    predates it, and reports the ``orchestrator`` top-level path in ``added``.
    """
    _write_marshal(plan_context.fixture_dir, {'plan': {'effort': 'level-3'}})

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    assert config['orchestrator'] == {
        'auto_emit': False,
        'decision_confidence_threshold': 90,
        'effort': {},
        'epic_md_warn_bytes': 80000,
        'parallelization_scope': 1,
        'use_worktree': False,
    }, 'the fully-seeded orchestrator block must be back-filled'
    assert 'orchestrator' in result['added']


def test_sync_defaults_backfills_new_knobs_into_legacy_block(plan_context):
    """A genuine legacy ``{auto_emit: false}`` block gains every missing knob on sync.

    ``{'auto_emit': False}`` is the exact block a pre-materialisation ``init`` wrote.
    The non-destructive deep-merge back-fills the seeded ``effort: {}``,
    ``parallelization_scope: 1`` and ``use_worktree: false`` into it while preserving
    the operator's existing ``auto_emit`` — an existing consumer's file stays valid
    and simply gains the now-discoverable knobs. Only the missing sub-keys are
    reported as added (not the ``orchestrator`` root, which was already present).
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'auto_emit': False}, 'plan': {'effort': 'level-3'}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    assert config['orchestrator'] == {
        'auto_emit': False,
        'decision_confidence_threshold': 90,
        'effort': {},
        'epic_md_warn_bytes': 80000,
        'parallelization_scope': 1,
        'use_worktree': False,
    }
    assert 'orchestrator.effort' in result['added']
    assert 'orchestrator.parallelization_scope' in result['added']
    assert 'orchestrator.use_worktree' in result['added']
    assert 'orchestrator.decision_confidence_threshold' in result['added']
    assert 'orchestrator.epic_md_warn_bytes' in result['added']
    # the pre-existing root is not re-reported as newly added
    assert 'orchestrator' not in result['added']


def test_sync_defaults_backfills_the_threshold_without_overwriting_a_set_value(plan_context):
    """An operator-set ``decision_confidence_threshold`` survives a back-fill verbatim.

    Two arms, and both are needed: a block that LACKS the key gains the seeded
    figure, and a block that CARRIES an operator value keeps it — the deep-merge
    only adds MISSING keys, so a reconcile is how an existing ``marshal.json``
    gains the field without silently re-tuning it.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'orchestrator': {'decision_confidence_threshold': 100, 'parallelization_scope': 2}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    assert config['orchestrator']['decision_confidence_threshold'] == 100, (
        'the back-fill overwrote an operator-set threshold'
    )
    assert 'orchestrator.decision_confidence_threshold' not in result['added']
    # the sibling knobs the block lacked ARE back-filled, so the arm above is a
    # preservation rather than a sync that did nothing at all
    assert config['orchestrator']['auto_emit'] is False
    assert config['orchestrator']['effort'] == {}


def test_sync_defaults_preserves_populated_orchestrator_block(plan_context):
    """A pre-existing populated ``orchestrator`` block survives sync non-destructively.

    The deep-merge only adds MISSING keys, so an operator-populated orchestrator
    block (effort surfaces + parallelization_scope + an explicit ``use_worktree:
    true``) is preserved verbatim; the only change is the non-destructive back-fill
    of the seeded ``auto_emit`` default (a sub-key the pre-auto_emit block lacked),
    reported as the nested ``orchestrator.auto_emit`` path — the ``orchestrator``
    top-level path itself is NOT re-reported as added, and the explicit
    ``use_worktree`` value is not overwritten by its ``false`` default.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {
            'orchestrator': {
                'effort': {'analyze': 'level-6', 'max': 'level-5'},
                'parallelization_scope': 3,
                'use_worktree': True,
            },
            'plan': {'effort': 'level-3'},
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    # the populated surfaces survive verbatim; auto_emit is back-filled to its default
    assert config['orchestrator'] == {
        'effort': {'analyze': 'level-6', 'max': 'level-5'},
        'parallelization_scope': 3,
        'use_worktree': True,
        'auto_emit': False,
        'decision_confidence_threshold': 90,
        'epic_md_warn_bytes': 80000,
    }
    assert 'orchestrator.use_worktree' not in result['added']
    # the present block is not re-reported as an added top-level path
    assert 'orchestrator' not in result['added']


def test_sync_defaults_orchestrator_backfill_is_idempotent(plan_context):
    """A second sync after back-filling the orchestrator block adds nothing further."""
    _write_marshal(plan_context.fixture_dir, {'plan': {'effort': 'level-3'}})

    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'
    assert 'orchestrator' in first['added']

    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    assert 'orchestrator' not in second['added']


def test_sync_defaults_preserves_user_set_param_in_keyed_map(plan_context):
    """A user-set per-step param survives the sync; missing siblings are back-filled.

    The steps default is the keyed map, which the deep-merge recurses into: a
    present step key keeps its pinned param, while missing sibling params (and
    missing sibling steps) are back-filled from the default keyed map.
    """
    # user pinned pr_merge_strategy on the branch-cleanup step
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:branch-cleanup': {'pr_merge_strategy': 'merge'}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert isinstance(steps, dict)
    branch_cleanup = _params_for(steps, 'default:branch-cleanup')
    # the user's pinned param survives the deep-merge
    assert branch_cleanup['pr_merge_strategy'] == 'merge'
    # the missing sibling param is back-filled from the default keyed map
    assert branch_cleanup['auto_rebase_threshold'] == 'no_overlap_only'
    # the per-step dotted path is reported for the back-filled sibling
    assert 'plan.phase-6-finalize.steps.default:branch-cleanup.auto_rebase_threshold' in result['added']


def test_sync_defaults_preserves_user_set_false_in_keyed_map(plan_context):
    """A user-set False survives even though the default value is True (keyed-map merge).

    final_merge_without_asking is a nested param of default:branch-cleanup in the
    keyed map. The deep-merge preserves the present param key, so an explicit False
    survives the True default. The polarity is deliberate: asserting the user value
    that MATCHES the default would pass whether or not the merge preserved anything.
    """
    # user explicitly opted out of merge-without-asking (default is True)
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:branch-cleanup': {'final_merge_without_asking': False}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the user's False override survives the deep-merge
    assert _params_for(steps, 'default:branch-cleanup')['final_merge_without_asking'] is False
    # the present param key is not re-added
    assert 'plan.phase-6-finalize.steps.default:branch-cleanup.final_merge_without_asking' not in result['added']


def test_sync_defaults_deep_merges_missing_siblings_into_keyed_map_steps(plan_context):
    """The default keyed map deep-merges missing siblings into a present user keyed map.

    Under the keyed-map merge, a user `steps` map that omits a sibling param gets
    it back-filled from the default — the merge recurses into the keyed map. This
    pins the behavioral consequence of restoring the keyed-map form (the LIST
    atomic-merge is gone).
    """
    # the branch-cleanup step is present but lacks auto_rebase_threshold
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:branch-cleanup': {'pr_merge_strategy': 'squash'}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    branch_cleanup = _params_for(steps, 'default:branch-cleanup')
    assert branch_cleanup['pr_merge_strategy'] == 'squash'
    # the missing sibling IS back-filled — the keyed map recurses per-step
    assert branch_cleanup['auto_rebase_threshold'] == 'no_overlap_only'
    assert 'plan.phase-6-finalize.steps.default:branch-cleanup.auto_rebase_threshold' in result['added']


def test_sync_defaults_backfills_missing_steps_into_pruned_keyed_map(plan_context):
    """A user's pruned single-entry steps map is NOT expanded — missing ids are held for ask.

    Operator step-map atomicity (D1): a present map is never expanded with
    missing step ids, whether the gap comes from an explicit ``remove-step``
    or from a curated map that simply never included the id. Each missing id
    is held for the ask-before-add gate instead of auto-added.
    """
    # user pruned the finalize steps to a single config-less entry
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert isinstance(steps, dict)
    # the user's pruned entry survives
    assert 'default:push' in steps
    # a missing default step is NOT back-filled — it is held for ask
    assert 'default:archive-plan' not in steps
    assert 'plan.phase-6-finalize.steps.default:archive-plan' not in result['added']
    assert 'plan.phase-6-finalize.steps.default:archive-plan' in result['held_for_ask']


def test_sync_defaults_is_idempotent(plan_context):
    """Re-running sync-defaults immediately produces an empty added list."""
    _write_marshal(plan_context.fixture_dir, {})
    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'
    assert first['added_count'] > 0

    # second run
    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    assert second['added'] == []
    assert second['added_count'] == 0


def test_sync_defaults_reports_added_paths_sorted(plan_context):
    """The TOON report enumerates added dotted paths in sorted order."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    assert result['added'] == sorted(result['added'])
    assert result['added_count'] == len(result['added'])


# =============================================================================
# Keyed-map back-fill on sync (steps / verification_steps copied as a keyed map)
# =============================================================================
#
# The steps / verification_steps defaults are the keyed-map form (`{}` for
# config-less steps, a non-empty param object for param-owning steps). When the
# whole `plan` block is absent, the default keyed map is copied wholesale under
# the top-level `plan` path. Config-less steps land as `{}`; param-owning steps
# land with their nested param object.


def test_sync_defaults_backfills_verification_steps_as_keyed_map(plan_context):
    """Syncing an empty marshal.json back-fills verification_steps as a keyed map of {}."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    verification_steps = config['plan']['phase-5-execute']['verification_steps']
    # the whole keyed map is copied; config-less verify steps map to {}
    assert isinstance(verification_steps, dict)
    assert verification_steps, 'verification_steps backfill should not be empty'
    assert all(params == {} for params in verification_steps.values()), (
        f'config-less verify steps must map to {{}}, got {verification_steps!r}'
    )


def test_sync_defaults_materializes_all_finalize_steps_as_keyed_map_form(plan_context):
    """Syncing an empty marshal.json materializes EVERY finalize-step implementor.

    D1 changed `_seed_finalize_steps` to materialize every discovered built-in
    implementor (no `default_on` filter): exclusion is expressed as a `lane: off`
    override, never absence, and the two adversarial infra elements
    (`default:sonar-roundtrip` / `plan-marshall:automatic-review`) seed a
    `lane: ask` override. The five ceremony gates (qgate / functional_review /
    code_review / simplify / security_audit) ride no run-at-all param —
    `finalize-step-simplify`, `finalize-step-security-audit`, `functional-review`
    and `code-review` are all config-less.
    """
    from extension_discovery import find_implementors

    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert isinstance(steps, dict)
    assert steps, 'finalize steps backfill should not be empty'

    # Every step value is a dict (the keyed-map shape).
    for _step_id, params in steps.items():
        assert isinstance(params, dict), f'every step value must be a dict; got {params!r}'

    # Materialize-all: every discovered built-in implementor is present in the seed.
    implementors = [
        rec
        for rec in find_implementors(_config_defaults_mod.FINALIZE_STEP_EXT_POINT)
        if rec.get('source') == 'built-in' and rec.get('name')
    ]
    built_in_names = {rec['name'] for rec in implementors}
    assert built_in_names <= set(steps), (
        f'materialize-all seed must carry every built-in implementor; missing: {built_in_names - set(steps)!r}'
    )

    infra = {'default:sonar-roundtrip', 'plan-marshall:automatic-review'}
    # The two adversarial infra elements seed `lane: ask`.
    for name in infra:
        assert steps[name].get('lane') == 'ask', f'{name} must seed lane:ask, got {steps[name]!r}'

    # Every non-infra `default_on: false` step seeds `lane: off` (exclusion as
    # lane:off, never absence); infra elements are exempt (they seed lane:ask).
    for rec in implementors:
        name = rec['name']
        if name in infra or rec.get('default_on'):
            continue
        assert steps[name].get('lane') == 'off', (
            f'default_on:false step {name!r} must seed lane:off, got {steps[name]!r}'
        )

    # The retired ceremony run-at-all params are gone from their owning steps, and
    # neither review step carries its gate name as a param — each carries at most
    # the materialized `lane` override.
    assert 'simplify' not in steps.get('default:finalize-step-simplify', {})
    assert 'security_audit' not in steps.get('default:finalize-step-security-audit', {})
    assert set(steps['default:functional-review']) <= {'lane'}
    assert set(steps['default:code-review']) <= {'lane'}


def test_sync_defaults_preserves_present_steps_map_untouched(plan_context):
    """A present `steps` map's existing keys are preserved; missing ids are held, never back-filled.

    Atomic-once-present (D1): a user-supplied step key is preserved verbatim,
    while every missing default step key is held for the ask-before-add gate
    instead of back-filled.
    """
    # a marshal.json whose finalize steps already carry a pruned keyed map
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:create-pr': {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the pre-existing entry is preserved
    assert 'default:create-pr' in steps
    # the present step key is NOT reported as added
    assert 'plan.phase-6-finalize.steps.default:create-pr' not in result['added']
    # a missing default step key is NOT back-filled — it is held for ask
    assert 'default:archive-plan' not in steps
    assert 'plan.phase-6-finalize.steps.default:archive-plan' in result['held_for_ask']


def test_sync_defaults_is_idempotent_against_keyed_map_steps(plan_context):
    """A second sync adds nothing — the keyed-map back-fill is idempotent.

    The first sync copies the default keyed map; the second observes the
    `steps` / `verification_steps` keys already present and re-adds nothing,
    proving the merge is stable against the keyed map it just wrote.
    """
    _write_marshal(plan_context.fixture_dir, {})
    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'

    # second run observes the back-filled keyed map and adds nothing
    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    assert second['added'] == []
    assert second['added_count'] == 0
    # the verify steps remain the keyed map of {} after the idempotent re-sync
    config = _read_marshal(plan_context.fixture_dir)
    verification_steps = config['plan']['phase-5-execute']['verification_steps']
    assert isinstance(verification_steps, dict)
    assert all(params == {} for params in verification_steps.values())


def test_sync_defaults_seeds_auto_route_recipe_knobs_into_legacy_config(plan_context):
    """A legacy phase-1-init block lacking the recipe-match knobs gains them non-destructively.

    The deep-merge back-fills `auto_route_recipe` (True) and
    `auto_route_recipe_threshold` (0.6) into a phase-1-init block that predates the
    knobs, while preserving the user's existing siblings. This pins the
    sync-defaults seeding contract for the recipe-match auto-route gate.
    """
    # legacy phase-1-init block present but missing the recipe-match knobs
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-1-init': {'branch_strategy': 'feature', 'deep_lane': 'auto'}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    init_block = config['plan']['phase-1-init']
    # the user's existing siblings survive
    assert init_block['branch_strategy'] == 'feature'
    assert init_block['deep_lane'] == 'auto'
    # the missing recipe-match knobs are back-filled with their defaults
    assert init_block['auto_route_recipe'] is True
    assert init_block['auto_route_recipe_threshold'] == 0.6
    assert 'plan.phase-1-init.auto_route_recipe' in result['added']
    assert 'plan.phase-1-init.auto_route_recipe_threshold' in result['added']


# =============================================================================
# Provisioning-stamp refresh on the reconcile path
# =============================================================================
#
# sync-defaults is the deep-merge reconcile marshall-steward invokes. Beyond
# back-filling missing default keys, it REFRESHES the two runtime provisioning
# stamps (system.provisioned_version / system.config_seed_fingerprint) so a stamp
# that predates a default-config change is re-derived — the deep-merge alone
# never touches an already-present key.


def test_sync_defaults_stamps_provisioning_fields(plan_context):
    """sync-defaults stamps the provisioning fields into a config that lacks them."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    system = config['system']
    assert 'provisioned_version' in system, 'sync-defaults must stamp system.provisioned_version'
    assert 'config_seed_fingerprint' in system, 'sync-defaults must stamp system.config_seed_fingerprint'
    # the stamped fingerprint matches the current seed fingerprint
    assert system['config_seed_fingerprint'] == _config_defaults_mod.compute_config_seed_fingerprint()


def test_sync_defaults_refreshes_stale_provisioning_fields(plan_context):
    """sync-defaults REFRESHES a stale config_seed_fingerprint even when it is already present.

    The deep-merge only adds MISSING keys, so a pre-existing (stale) stamp would
    otherwise survive untouched. The reconcile path re-stamps unconditionally, so
    a stale fingerprint is re-derived to the current seed hash.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'system': {'provisioned_version': '0.0.0', 'config_seed_fingerprint': 'staaaale'}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    system = config['system']
    # the stale fingerprint is refreshed to the current seed fingerprint
    assert system['config_seed_fingerprint'] == _config_defaults_mod.compute_config_seed_fingerprint()
    assert system['config_seed_fingerprint'] != 'staaaale', 'the stale stamp must be refreshed, not preserved'


# =============================================================================
# Retired step-key rename migration
# =============================================================================
#
# sync-defaults migrates retired step keys to their canonicals BEFORE the
# deep-merge, across the two keyed-map step containers
# (plan.phase-6-finalize.steps and plan.phase-5-execute.verification_steps). The
# first (and currently only) rename maps both the built-in-prefixed and the bare
# legacy review-step forms — default:automated-review / automated-review — to the
# promoted bundle:skill canonical plan-marshall:automatic-review. The migration
# preserves each step's nested knob block byte-identically and its insertion
# order, drops a retired duplicate when the canonical is already present, and is
# idempotent.

_CANONICAL_REVIEW = 'plan-marshall:automatic-review'


def test_sync_defaults_migrates_retired_review_key_preserving_knob_block(plan_context):
    """default:automated-review migrates to the canonical with its knob block preserved.

    The retired key carries a populated knob block with custom values; after the
    migration the canonical carries those exact values, the retired key is gone,
    and the migration is reported in renamed[].
    """
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {
                        'default:push': {},
                        'default:automated-review': {
                            'required_bots': 'coderabbit',
                            'review_bot_buffer_seconds': 42,
                        },
                        'default:archive-plan': {},
                    }
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the retired key is gone and the canonical is present
    assert 'default:automated-review' not in steps
    assert 'automated-review' not in steps
    assert _CANONICAL_REVIEW in steps
    # the user's custom knob values survive byte-identically (no double step)
    canonical_params = _params_for(steps, _CANONICAL_REVIEW)
    assert canonical_params['required_bots'] == 'coderabbit'
    assert canonical_params['review_bot_buffer_seconds'] == 42
    # the migration is reported
    assert result['renamed_count'] == 1
    assert any('default:automated-review' in entry and _CANONICAL_REVIEW in entry for entry in result['renamed'])


def test_sync_defaults_migrates_bare_retired_review_key(plan_context):
    """The bare legacy form automated-review also migrates to the canonical."""
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {
                        'automated-review': {'required_bots': 'sourcery'},
                    }
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert 'automated-review' not in steps
    assert _CANONICAL_REVIEW in steps
    assert _params_for(steps, _CANONICAL_REVIEW)['required_bots'] == 'sourcery'
    assert result['renamed_count'] == 1


def test_sync_defaults_retired_key_migration_preserves_position(plan_context):
    """The canonical takes the retired key's insertion position (order preserved).

    The retired key sits between default:push and default:archive-plan; after
    migration the canonical occupies that same middle slot (the deep-merge only
    appends the remaining default steps AFTER the present ones).
    """
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {
                        'default:push': {},
                        'default:automated-review': {'required_bots': 'coderabbit'},
                        'default:archive-plan': {},
                    }
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    ordered = list(config['plan']['phase-6-finalize']['steps'])
    # the canonical sits where the retired key was — between push and archive-plan
    assert ordered.index(_CANONICAL_REVIEW) == 1
    assert ordered[0] == 'default:push'
    assert ordered[2] == 'default:archive-plan'


def test_sync_defaults_drops_retired_duplicate_when_canonical_present(plan_context):
    """A config carrying BOTH the retired and canonical keys drops the retired duplicate.

    The canonical's own knob block wins; the retired duplicate is removed so no
    double review step survives.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {
                        'default:automated-review': {'required_bots': 'RETIRED'},
                        _CANONICAL_REVIEW: {'required_bots': 'CANONICAL'},
                    }
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the retired duplicate is dropped; the canonical's own block wins
    assert 'default:automated-review' not in steps
    assert _params_for(steps, _CANONICAL_REVIEW)['required_bots'] == 'CANONICAL'
    # the drop is reported as a rename entry
    assert result['renamed_count'] == 1
    assert any('dropped duplicate' in entry for entry in result['renamed'])


def test_sync_defaults_retired_key_migration_is_idempotent(plan_context):
    """A second sync after migrating a retired key reports no further renames."""
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {
                        'default:automated-review': {'required_bots': 'coderabbit'},
                    }
                }
            }
        },
    )

    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'
    assert first['renamed_count'] == 1

    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    # the retired key is already migrated — the second run renames nothing
    assert second['renamed'] == []
    assert second['renamed_count'] == 0


def test_sync_defaults_migrates_retired_key_in_verification_steps_container(plan_context):
    """The phase-5-execute.verification_steps keyed map is also walked by the migration.

    The rename table applies to both step containers; a retired key placed in
    verification_steps is migrated exactly as in the finalize steps map, proving
    _STEP_MAP_LOCATIONS covers both.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-5-execute': {
                    'verification_steps': {
                        'default:automated-review': {'required_bots': 'coderabbit'},
                    }
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    verification_steps = config['plan']['phase-5-execute']['verification_steps']
    assert 'default:automated-review' not in verification_steps
    assert _CANONICAL_REVIEW in verification_steps
    assert result['renamed_count'] == 1
    assert any('phase-5-execute.verification_steps' in entry for entry in result['renamed'])


def test_sync_defaults_no_renames_reported_for_clean_config(plan_context):
    """An empty marshal.json sync reports zero renames (no retired keys present)."""
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    assert result['renamed'] == []
    assert result['renamed_count'] == 0


# =============================================================================
# Finalize-lane materialization
# =============================================================================
#
# sync-defaults materializes an explicit `lane` on every lane-less
# `plan.phase-6-finalize.steps` entry AFTER the deep-merge and BEFORE the
# provisioning re-stamp. The fill rule is provenance-driven:
#   - a PRE-EXISTING lane-less step (not in `added`) is filled with its
#     frontmatter-class effective lane (a semantic no-op: `core` /
#     `derived-state` → `minimal`, `adversarial` / `prunable` → `standard`);
#   - a FRESHLY deep-merged default row (in `added`) that lacks a lane is filled
#     with `lane: off` (opt-in) — but ONLY when its element class is not immune
#     to a weakening `off`. A freshly-merged row on a `core` / `derived-state`
#     floor class takes the effective-lane fill instead, because an `off` there
#     is one the composer is guaranteed to ignore: the row would read as a
#     disabled step that in fact runs on every plan;
#   - a step already carrying an explicit `lane` is left untouched (idempotent);
#   - a pre-existing step whose frontmatter lane is unresolvable is left
#     lane-less and NOT reported.
# Scope is `plan.phase-6-finalize.steps` ONLY. Each materialized step is reported
# as an annotated dotted-path string in `materialized` / `materialized_count`.

# Frontmatter-class anchors (pinned to the real phase-6-finalize step docs):
#   default:push                        → class core       → effective minimal (IMMUNE)
#   default:functional-review           → class adversarial → effective standard (not immune)
#   default:archive-plan                → class core       → effective minimal (IMMUNE)
_CORE_STEP = 'default:push'
_ADVERSARIAL_STEP = 'default:functional-review'

_lanes_mod = load_script_module(
    'plan-marshall', 'manage-execution-manifest', '_manifest_lanes.py', module_name='_manifest_lanes_for_sync'
)


def _resolved_class(step_id: str) -> str | None:
    """The element class the materializer itself resolves for ``step_id``."""
    lane = _sync_mod._resolve_finalize_step_lane(step_id)
    value = lane.get('class') if lane else None
    return value if isinstance(value, str) else None


def test_the_materialization_anchors_straddle_the_immune_set():
    """Anti-vacuity: the two anchors sit on OPPOSITE sides of the immune set.

    Every fresh-row expectation below turns on that split. Taking it from the
    comment above rather than from the resolver would let the fills be asserted
    against a classification the code no longer makes.
    """
    assert _resolved_class(_CORE_STEP) in _lanes_mod._IMMUNE_TO_OFF_CLASSES
    assert _resolved_class('default:archive-plan') in _lanes_mod._IMMUNE_TO_OFF_CLASSES
    assert _resolved_class(_ADVERSARIAL_STEP) not in _lanes_mod._IMMUNE_TO_OFF_CLASSES


def _materialized_entry(step_id: str, lane: str) -> str:
    """Render the expected `materialized` report string for a step + fill value."""
    return f'plan.phase-6-finalize.steps.{step_id} -> lane={lane}'


def test_sync_defaults_materializes_preexisting_steps_to_effective_lane(plan_context):
    """A pre-existing lane-less core / adversarial step gets its frontmatter-class effective lane.

    `default:push` (class core) materializes to `minimal`; the pre-existing
    `default:functional-review` (class adversarial) materializes to
    `standard`. Both are pre-existing (present in the input, not freshly merged), so
    the fill surfaces the composer's own default — a semantic no-op — never `off`.
    Both are reported in `materialized`.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {_CORE_STEP: {}, _ADVERSARIAL_STEP: {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # pre-existing core → minimal (a no-op surfacing of the class default)
    assert steps[_CORE_STEP]['lane'] == 'minimal'
    # pre-existing adversarial → standard (never off, because it pre-existed)
    assert steps[_ADVERSARIAL_STEP]['lane'] == 'standard'
    # both are reported with their annotated dotted-path fill entry
    assert _materialized_entry(_CORE_STEP, 'minimal') in result['materialized']
    assert _materialized_entry(_ADVERSARIAL_STEP, 'standard') in result['materialized']
    assert result['materialized_count'] == len(result['materialized'])


def test_sync_defaults_materializes_freshly_merged_default_step_to_off(plan_context):
    """A present map is NOT expanded, so there is no freshly-merged row to materialize.

    Atomic-once-present (D1) supersedes the former opt-in fill for this shape:
    `default:functional-review` is absent from the sparse input config,
    so the deep-merge HOLDS it for ask (its dotted path lands in `held_for_ask`,
    never in `added`) and the materializer never sees it. Only the pre-existing
    core step materializes — to its effective lane, never `off`.
    """
    # sparse input: one pre-existing step; every other default step is held
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {_CORE_STEP: {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the absent NON-immune default step is held for ask, never merged
    assert _ADVERSARIAL_STEP not in steps
    assert f'plan.phase-6-finalize.steps.{_ADVERSARIAL_STEP}' in result['held_for_ask']
    assert f'plan.phase-6-finalize.steps.{_ADVERSARIAL_STEP}' not in result['added']
    # the pre-existing core step still materializes to its effective lane, not off
    assert steps[_CORE_STEP]['lane'] == 'minimal'


def test_sync_defaults_materializes_freshly_merged_immune_step_to_its_effective_lane(plan_context):
    """MATCHED PAIR with the test above: a held IMMUNE row is equally absent.

    `default:archive-plan` is equally held for ask (its class is on the
    mandatory floor, but holding precedes any fill decision — a held id is
    never written, so no fill applies). The former effective-lane fill for a
    freshly-merged immune row now applies only to the wholesale-seed shape
    (map wholly absent), covered by the wholesale test below.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {_CORE_STEP: {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # The row is held — the precondition the old opt-in rule keyed on no longer occurs here.
    assert 'plan.phase-6-finalize.steps.default:archive-plan' in result['held_for_ask']
    assert 'plan.phase-6-finalize.steps.default:archive-plan' not in result['added']
    # …so no fill is written for it at all.
    assert 'default:archive-plan' not in steps


def test_sync_defaults_materializes_wholesale_copied_steps_subtree_to_off(plan_context):
    """A wholesale-copied default `steps` subtree materializes each new step to `off`.

    When a live config's
    `phase-6-finalize` dict has NO `steps` key at all, the deep-merge copies the
    entire default `steps` map in ONE shot (the ancestor-added-subtree case,
    distinct from the per-step recursion the sibling test exercises). The prior
    `_deep_merge_missing` recorded only the subtree ROOT
    (`plan.phase-6-finalize.steps`) in `added`, never the per-step leaf paths, so
    `_materialize_finalize_lanes` misclassified every wholesale-copied row as
    pre-existing and filled it with its frontmatter-class effective lane instead
    of the required `lane: off`, violating the "infra steps must be opt-in"
    principle. With the per-descendant recording fix (`_record_added_paths`),
    each freshly-copied config-less step is recognised as newly-added.

    The opt-in fill then applies to the rows where an `off` can actually take
    effect: the adversarial step is filled with `off`, while the two floor-class
    rows take their class-effective lane, since an `off` on an immune class is
    one the composer ignores.
    """
    # phase-6-finalize present but with NO `steps` key -> the whole default
    # `steps` map is copied wholesale (the ancestor-added-subtree case).
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'max_iterations': 3}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the config-less adversarial step is freshly-copied and NOT immune, so the
    # opt-in fill applies: `off`, not its effective `standard` lane.
    assert steps[_ADVERSARIAL_STEP]['lane'] == 'off'
    # the two floor-class rows are equally freshly-copied, and take the
    # class-effective fill instead — an `off` there could never opt them out.
    assert steps[_CORE_STEP]['lane'] == 'minimal'
    assert steps['default:archive-plan']['lane'] == 'minimal'
    # the per-step leaf dotted path was recorded in `added` (the fix) — not just
    # the subtree root — for BOTH sides of that split, so the difference above is
    # attributable to the class and not to one row having been missed.
    assert f'plan.phase-6-finalize.steps.{_CORE_STEP}' in result['added']
    assert f'plan.phase-6-finalize.steps.{_ADVERSARIAL_STEP}' in result['added']
    assert _materialized_entry(_ADVERSARIAL_STEP, 'off') in result['materialized']
    assert _materialized_entry(_CORE_STEP, 'minimal') in result['materialized']


def test_sync_defaults_preserves_explicit_lane_untouched(plan_context):
    """A step carrying an explicit `lane` is preserved byte-identically and NOT reported.

    An explicit `ask` on the infra review gate and an explicit resolved tier
    (`full`) on a core step both survive the materialization pass untouched, and
    neither is reported in `materialized`.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {
                        'plan-marshall:automatic-review': {'lane': 'ask'},
                        _CORE_STEP: {'lane': 'full'},
                    }
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the explicit lanes survive untouched
    assert steps['plan-marshall:automatic-review']['lane'] == 'ask'
    assert steps[_CORE_STEP]['lane'] == 'full'
    # neither explicit-lane step is reported as materialized
    assert not any('plan-marshall:automatic-review' in entry for entry in result['materialized'])
    assert not any(_CORE_STEP in entry for entry in result['materialized'])


def test_sync_defaults_lane_materialization_is_idempotent(plan_context):
    """A second sync materializes nothing — every step already carries an explicit lane.

    The first sync fills a lane on every lane-less finalize step; the second
    observes them all explicit and reports `materialized == []`.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {_CORE_STEP: {}, _ADVERSARIAL_STEP: {}}}}},
    )

    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'
    assert first['materialized_count'] > 0

    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    assert second['materialized'] == []
    assert second['materialized_count'] == 0


# =============================================================================
# Declared surface
# =============================================================================
#
# `sync-defaults` consumes NO plan identifier: it reads and rewrites the live
# marshal.json and reports what it changed. The verb nevertheless declared an
# `--audit-plan-id` flag that no code path read, so the CLI advertised an
# attribution channel that did not exist. These two tests pin the declaration
# and its handler against each other, as a matched pair: one shows the retired
# flag is rejected, the other shows the verb still parses without it.


def test_sync_defaults_parser_rejects_the_retired_audit_plan_id_flag():
    """``sync-defaults --audit-plan-id X`` is rejected by the real parser."""
    with pytest.raises(SystemExit) as excinfo:
        parse_ns(*_SCRIPT, 'sync-defaults', '--audit-plan-id', 'my-plan', register=False)

    assert excinfo.value.code == 2


def test_sync_defaults_declares_no_plan_identifier():
    """The bare verb parses, and carries no plan-identifier attribute at all.

    Matched control for the rejection above: on its own, a rejection is also
    what a wholly broken sub-parser would produce. Together they say the flag is
    gone and only the flag is gone. Both spellings are asserted absent, so
    re-adding either under the other's name would fail here.
    """
    ns = _sync_ns()

    assert ns.noun == 'sync-defaults'
    assert not hasattr(ns, 'audit_plan_id')
    assert not hasattr(ns, 'plan_id')


def test_sync_defaults_handler_reads_no_plan_identifier(plan_context):
    """The handler runs on the parser's own namespace — no attribute injection.

    The declaration and the handler are checked against the SAME object the CLI
    would build, so a handler that started reading a plan identifier the parser
    does not declare would fail here rather than silently working only for the
    hand-built namespaces a test supplied.
    """
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    assert result['added_count'] > 0


def test_sync_defaults_leaves_unresolvable_frontmatter_step_lane_less(plan_context):
    """A pre-existing step whose frontmatter lane is unresolvable is left lane-less and unreported.

    An external `bundle:skill` step has no project-local source doc, so its
    frontmatter lane cannot be resolved to a concrete lattice tier. The
    materializer leaves it untouched (materializing a value it cannot resolve
    would not be a no-op) and does NOT report it.
    """
    unresolvable = 'external-bundle:custom-finalize-step'
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {unresolvable: {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the unresolvable external step is left lane-less
    assert 'lane' not in steps[unresolvable]
    # and is NOT reported in materialized
    assert not any(unresolvable in entry for entry in result['materialized'])
    # and is NOT removed as a dead step id
    assert not any(unresolvable in entry for entry in result['dead_removed'])


# =============================================================================
# Fresh-wizard Step 16 materialization
# =============================================================================
#
# The first-run wizard's Step 16 now runs `sync-defaults` BEFORE `steps-sort`, so
# a fresh wizard leaves EVERY plan.phase-6-finalize.steps entry with an explicit
# lane — the lane-less seeded steps included, not just the ask-tier infra steps the
# wizard seeds with a lane. These tests simulate the fresh-wizard config (the
# lane-less seeded steps present but lane-less, the ask-tier steps carrying a lane)
# and assert sync-defaults materializes every step's lane and is idempotent.
#
# Both populations are DERIVED from the production seed rather than listed. A
# hardcoded tuple standing in for `_seed_finalize_steps()`'s output is a
# set-guarding detector that cannot see the member it never enumerated: a new
# lane-less production step would be omitted from BOTH the fresh-wizard fixture
# and the per-step sweep, and the sweep would stay green while never checking it.


@cache
def _seeded_finalize_steps() -> dict:
    """The production finalize-step seed, materialized once.

    `_seed_finalize_steps` runs a full extension-discovery sweep, so the result is
    cached — every population below is a view over this one materialization.
    """
    return cast(dict, _config_defaults_mod._seed_finalize_steps())


def _lane_less_seeded_steps() -> tuple[str, ...]:
    """The seeded steps a fresh wizard leaves LANE-LESS — derived, never listed.

    `_seed_finalize_steps` folds a `lane` override into exactly two kinds of row
    (`ask` for the infra elements, `off` for `default_on: false`), so the lane-less
    remainder IS the population sync-defaults has to fill. A step added to the
    production seed joins this tuple with no test edit.
    """
    return tuple(step_id for step_id, params in _seeded_finalize_steps().items() if 'lane' not in (params or {}))


def _ask_tier_seeded_steps() -> tuple[str, ...]:
    """The seeded steps carrying an explicit `lane: ask` — derived the same way."""
    return tuple(step_id for step_id, params in _seeded_finalize_steps().items() if (params or {}).get('lane') == 'ask')


def _effective_lane_of(step_id: str) -> str | None:
    """The class-effective lane the materializer fills a PRE-EXISTING step with.

    Derived through the same two helpers the materializer itself composes
    (`_resolve_finalize_step_lane` ▸ `_effective_lane_tier` with no override), so
    the expectation cannot encode a class a step no longer declares. Each seeded
    step's own frontmatter decides its fill; a step whose class changes is
    reflected here with no test edit.
    """
    lane = _sync_mod._resolve_finalize_step_lane(step_id)
    if not lane:
        return None
    effective, _is_off = _lanes_mod._effective_lane_tier(lane, None)
    return effective if isinstance(effective, str) else None


def _fresh_wizard_finalize_steps() -> dict:
    """Return a fresh-wizard-shaped phase-6 steps map.

    The lane-less seeded steps are present but lane-less (`{}`); only the ask-tier
    infra steps carry an explicit `lane: ask` — the state a first-run wizard's
    finalize-step seeding leaves before Step 16's sync-defaults pass runs. Both
    populations come from the production seed, so a step added there is simulated
    here rather than silently left out of the fixture.
    """
    steps: dict = {step: {} for step in _lane_less_seeded_steps()}
    for infra in _ask_tier_seeded_steps():
        steps[infra] = {'lane': 'ask'}
    return steps


def test_sync_defaults_fresh_wizard_materializes_every_finalize_step_lane(plan_context):
    """After the wizard Step 16 sync-defaults pass, every finalize step carries an explicit lane.

    Simulate the fresh-wizard config: the production seed's lane-less steps present
    but lane-less, and only its ask-tier infra steps carrying a lane. sync-defaults
    materializes an explicit lane on every lane-less step, so each seeded step gains
    its frontmatter-class effective lane while the ask-tier steps keep `ask`. The
    result is a fully explicit finalize step-set with no lane-less entry. Neither
    population is named or counted here — both are read off the seed, so this
    description cannot go stale as the seed grows.

    The per-step expectation is DERIVED from each step's own frontmatter rather
    than pinned to one literal: the seeded set is not uniform in class (a step
    reclassified off the floor resolves to `standard`, not `minimal`), so a single
    hardcoded value would assert the wrong thing for whichever member moved. The
    POPULATION each sweep runs over is derived from the production seed for the
    same reason, and each sweep publishes its population size before running, so
    an empty one cannot pass as a clean zero.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': _fresh_wizard_finalize_steps()}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # EVERY finalize step now carries an explicit lane — no entry is lane-less.
    lane_less = [step_id for step_id, params in steps.items() if 'lane' not in params]
    assert lane_less == [], f'every finalize step must carry an explicit lane; lane-less: {lane_less!r}'
    # each seeded step materializes to its OWN frontmatter-class effective lane
    lane_less_seeded = _lane_less_seeded_steps()
    assert lane_less_seeded, (
        'the production seed carries no lane-less step, so the per-step sweep below '
        'would examine an empty population and pass without checking anything.'
    )
    for seeded in lane_less_seeded:
        expected = _effective_lane_of(seeded)
        assert expected is not None, f'{seeded} resolves no effective lane, so this expectation is vacuous'
        assert steps[seeded]['lane'] == expected, (
            f'{seeded} must materialize to its effective lane {expected}, got {steps[seeded]!r}'
        )
    # the ask-tier infra steps keep their explicit `ask` lane untouched
    ask_tier_seeded = _ask_tier_seeded_steps()
    assert ask_tier_seeded, 'the production seed carries no ask-tier step, so the ask-tier sweep below is vacuous.'
    for infra in ask_tier_seeded:
        assert steps[infra]['lane'] == 'ask', f'{infra} must keep lane:ask, got {steps[infra]!r}'


def test_sync_defaults_fresh_wizard_materialization_is_idempotent(plan_context):
    """A re-run of the wizard Step 16 sync-defaults pass materializes nothing.

    After the first pass fills a lane on every finalize step, a second pass
    observes them all explicit and reports `materialized == []` — the Step 16
    sequencing is safe to re-run.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': _fresh_wizard_finalize_steps()}}},
    )

    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'
    assert first['materialized_count'] > 0

    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    assert second['materialized'] == []
    assert second['materialized_count'] == 0


# =============================================================================
# D3 regression + positive controls (PLAN-TRUTH-168)
# =============================================================================
#
# Remove-then-sync-absent regression plus genuine-new-default held positive
# control, for both `verification_steps` and finalize `steps`, including the
# re-add vs new-default report distinction.


def test_sync_defaults_remove_then_sync_keeps_verification_step_absent(plan_context):
    """D3 remove-absent: a real `remove-step` survives sync and is reported as re-add."""
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-5-execute': {
                    'verification_steps': {
                        'default:verify:quality-gate': {},
                        'default:verify:module-tests': {},
                        'default:verify:coverage': {},
                    },
                }
            }
        },
    )

    removed = cmd_plan(
        Namespace(
            sub_noun='phase-5-execute',
            verb='remove-step',
            step='default:verify:coverage',
        )
    )
    assert removed['status'] == 'success'

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    verification_steps = config['plan']['phase-5-execute']['verification_steps']
    assert 'default:verify:coverage' not in verification_steps
    assert 'default:verify:quality-gate' in verification_steps
    expected = 'plan.phase-5-execute.verification_steps.default:verify:coverage (crosses operator removal)'
    assert expected in result['re_added']
    assert not any('default:verify:coverage' in entry for entry in result['added'])


def test_sync_defaults_remove_then_sync_keeps_finalize_step_absent(plan_context):
    """D3 remove-absent: a real `remove-step` survives sync and is reported as re-add."""
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {
                        'default:push': {},
                        'default:code-review': {},
                        'default:archive-plan': {},
                    },
                }
            }
        },
    )

    removed = cmd_plan(
        Namespace(
            sub_noun='phase-6-finalize',
            verb='remove-step',
            step='default:code-review',
        )
    )
    assert removed['status'] == 'success'

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert 'default:code-review' not in steps
    assert 'default:push' in steps
    expected = 'plan.phase-6-finalize.steps.default:code-review (crosses operator removal)'
    assert expected in result['re_added']


def test_sync_defaults_curated_map_without_step_is_held_not_expanded(plan_context):
    """D3 curated-map: a pre-existing map that never included a step is not expanded without consent."""
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-5-execute': {'verification_steps': {'default:verify:quality-gate': {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    verification_steps = config['plan']['phase-5-execute']['verification_steps']
    assert 'default:verify:module-tests' not in verification_steps
    assert 'plan.phase-5-execute.verification_steps.default:verify:module-tests' in result['held_for_ask']
    assert result['re_added'] == []
    assert result['re_added_count'] == 0


def test_sync_defaults_genuine_new_default_is_held_for_ask_never_auto_added(plan_context):
    """D3 positive control: a genuine new default in a present map is held for ask, never auto-added."""
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert 'default:archive-plan' not in steps
    assert 'plan.phase-6-finalize.steps.default:archive-plan' in result['held_for_ask']
    assert 'plan.phase-6-finalize.steps.default:archive-plan' not in result['added']


def test_sync_defaults_retired_removal_id_matches_canonical_step(plan_context):
    """D2 retired-id removal: a removal recorded under a retired id constrains the canonical step.

    The retired-key migration canonicalizes the record, so the held
    canonical id lands in `re_added` — not in `held_for_ask` as a routine
    new default.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {'default:push': {}},
                    'removed_steps': ['default:automated-review'],
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert 'plan-marshall:automatic-review' not in steps
    expected = 'plan.phase-6-finalize.steps.plan-marshall:automatic-review (crosses operator removal)'
    assert expected in result['re_added']
    assert not any('automatic-review' in entry for entry in result['held_for_ask'])


def test_sync_defaults_re_added_entries_name_the_crossed_decision(plan_context):
    """D3 report distinction: every re_added entry names the crossed operator removal."""
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-5-execute': {
                    'verification_steps': {'default:verify:quality-gate': {}},
                    'removed_steps': ['default:verify:coverage'],
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    assert result['re_added_count'] == len(result['re_added'])
    assert result['re_added_count'] >= 1
    for entry in result['re_added']:
        assert 'crosses operator removal' in entry
    assert result['added'] == sorted(result['added'])
    assert result['held_for_ask'] == sorted(result['held_for_ask'])
    assert result['re_added'] == sorted(result['re_added'])


# =============================================================================
# Retired unconsumed keys + step-lane repair + nested-key reporting (D2)
# =============================================================================
#
# sync-defaults retires the pinned unconsumed-key list hosted in
# `_config_defaults.RETIRED_UNCONSUMED_KEYS` and repairs un-storable step lanes
# (`lane: auto` removed; a lane outside VALID_LANE_OVERRIDE removed and
# reported, never carried) BEFORE the deep-merge; `normalize-keys`
# additionally reports below-top-level stray keys instead of only top-level
# ones.

# The pinned retired-key list, stated once here as the test-side oracle. The
# entries are `<phase>.<key>` dotted paths (without the `plan.` prefix) into
# the live config's `plan` block.
_PINNED_RETIRED_KEYS = (
    'phase-6-finalize.self_review',
    'phase-6-finalize.simplify',
    'phase-6-finalize.drop_review_on_scope_gate',
    'phase-3-outline.qgate',
    'phase-5-execute.per_task_budget_reserve_tokens',
)


def _marshal_with_all_pinned_retired_keys() -> dict:
    """Return a config carrying every pinned retired key with a legacy value."""
    return {
        'plan': {
            'phase-6-finalize': {
                'self_review': 'always',
                'simplify': 'never',
                'drop_review_on_scope_gate': True,
                'steps': {'default:push': {}},
            },
            'phase-3-outline': {'qgate': 'auto'},
            'phase-5-execute': {
                'per_task_budget_reserve_tokens': 1000,
                'verification_steps': {'default:verify:quality-gate': {}},
            },
        },
    }


def test_retired_unconsumed_keys_list_is_pinned_and_hosted_in_defaults():
    """The reconcile consumes the pinned list the defaults module hosts — never a restatement.

    Both the defaults host and the reconcile's import carry exactly the five
    pinned `<phase>.<key>` entries. The population below is derived from the
    hosted constant, so a newly retired knob joins the retirement sweep with no
    test edit — while a silently restated literal in the reconcile would carry a
    different object the value comparison still catches.
    """
    assert tuple(_config_defaults_mod.RETIRED_UNCONSUMED_KEYS) == _PINNED_RETIRED_KEYS
    assert tuple(_sync_mod.RETIRED_UNCONSUMED_KEYS) == _PINNED_RETIRED_KEYS


def test_sync_defaults_retires_all_pinned_unconsumed_keys(plan_context):
    """Every pinned retired key is removed from the live config and reported.

    A fixture carrying all five legacy knobs syncs to a config holding none of
    them; each removal is reported as an annotated dotted-path entry in
    `retired` / `retired_count`. The retired population is read off the hosted
    constant, so the sweep is checked against what the reconcile actually
    consumes rather than a hardcoded headcount that could miss a new row.
    """
    _write_marshal(plan_context.fixture_dir, _marshal_with_all_pinned_retired_keys())

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    plan = config['plan']
    assert 'self_review' not in plan['phase-6-finalize']
    assert 'simplify' not in plan['phase-6-finalize']
    assert 'drop_review_on_scope_gate' not in plan['phase-6-finalize']
    assert 'qgate' not in plan['phase-3-outline']
    assert 'per_task_budget_reserve_tokens' not in plan['phase-5-execute']
    # every hosted entry was retired and reported — none silently kept
    assert result['retired_count'] == len(_PINNED_RETIRED_KEYS)
    assert result['retired_count'] > 0, 'the pinned list is empty, so this sweep checked nothing'
    for dotted in _PINNED_RETIRED_KEYS:
        assert f'plan.{dotted} (retired unconsumed key, removed)' in result['retired']
    assert result['retired'] == sorted(result['retired'])
    assert result['retired_count'] == len(result['retired'])


def test_sync_defaults_retired_unconsumed_keys_are_idempotent(plan_context):
    """A second sync after retiring the pinned keys reports no further retirements."""
    _write_marshal(plan_context.fixture_dir, _marshal_with_all_pinned_retired_keys())

    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'
    assert first['retired_count'] == len(_PINNED_RETIRED_KEYS)

    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    assert second['retired'] == []
    assert second['retired_count'] == 0


def test_sync_defaults_reports_no_retirements_for_clean_config(plan_context):
    """A config carrying no pinned key reports an empty retirement bucket.

    Matched control for the retirement sweep above: on its own, an empty
    `retired` list is also what a wholly broken retire pass would produce.
    Together they say listed keys are removed and only listed keys are.
    """
    _write_marshal(plan_context.fixture_dir, {})

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    assert result['retired'] == []
    assert result['retired_count'] == 0


def test_sync_defaults_removes_stored_lane_auto(plan_context):
    """A stored `lane: auto` is removed and reported — it is never a stored override.

    `auto` is a prompt posture (the `lane_selection` / gate-mode vocabulary),
    never a per-element stored value, so a persisted `auto` could never resolve.
    The repair removes it before the merge; the materializer then fills the
    lane-less step with its effective lane.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {'lane': 'auto'}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the un-storable value is gone; the step takes its effective lane instead
    assert steps['default:push']['lane'] == 'minimal'
    assert (
        'plan.phase-6-finalize.steps.default:push.lane=auto (removed: auto is not a stored lane)'
        in result['lane_reports']
    )
    assert result['lane_reports_count'] == len(result['lane_reports'])


def test_sync_defaults_reports_non_member_lane_and_never_carries_it(plan_context):
    """A lane outside VALID_LANE_OVERRIDE is removed, reported, and never carried.

    The bogus value is dropped before the merge (so no downstream reader ever
    observes it) and named in `lane_reports`; a neighbouring valid override is
    preserved byte-identically and never reported.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {
                        'default:push': {'lane': 'turbo'},
                        'default:archive-plan': {'lane': 'off'},
                    }
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # the non-member value is gone — the step is re-filled, never carried
    assert steps['default:push']['lane'] == 'minimal'
    assert any(
        'plan.phase-6-finalize.steps.default:push.lane=turbo' in entry and 'VALID_LANE_OVERRIDE' in entry
        for entry in result['lane_reports']
    )
    # the valid neighbour survives untouched and unreported
    assert steps['default:archive-plan']['lane'] == 'off'
    assert not any('default:archive-plan' in entry for entry in result['lane_reports'])


def test_sync_defaults_lane_repair_is_idempotent(plan_context):
    """A second sync after a lane repair reports no further lane repairs."""
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {'lane': 'auto'}}}}},
    )

    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'
    assert first['lane_reports_count'] == 1

    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    assert second['lane_reports'] == []
    assert second['lane_reports_count'] == 0


def test_normalize_keys_reports_below_top_level_stray_key(plan_context):
    """`normalize-keys` names a below-top-level stray key and downgrades to warning.

    A legacy `phase-3-outline.qgate` knob the reconcile would retire is still
    REPORTED here when the reconcile has not run: the verb preserves it (a
    hygiene verb never drops) and names its dotted path in
    `unrecognized_nested_keys`.
    """
    _write_marshal(plan_context.fixture_dir, {'plan': {'phase-3-outline': {'qgate': 'auto'}}})

    result = _config_core.normalize_keys()

    assert result['status'] == 'warning'
    assert result['unrecognized_nested_keys'] == ['plan.phase-3-outline.qgate']
    # the stray key is reported, never dropped
    config = _read_marshal(plan_context.fixture_dir)
    assert config['plan']['phase-3-outline']['qgate'] == 'auto'


def test_normalize_keys_is_clean_without_stray_nested_keys(plan_context):
    """A config with no stray nested key reports an empty nested bucket.

    Matched control for the stray-key report above: on its own, a populated
    bucket is also what an over-eager diff would produce on every config.
    Together they say stray keys are named and only stray keys are.
    """
    _write_marshal(plan_context.fixture_dir, {'plan': {'phase-3-outline': {'q_gate_validation': 'once'}}})

    result = _config_core.normalize_keys()

    assert result['status'] == 'success'
    assert result['unrecognized_nested_keys'] == []
    assert result['unrecognized_keys'] == []


def test_normalize_keys_ignores_dynamic_step_ids(plan_context):
    """Operator-chosen step ids are entries, not stray knobs — never reported.

    A custom `bundle:skill` step id in the finalize steps map is absent from
    the defaults by design; the nested diff skips dynamic-identifier subtrees,
    so it stays silent instead of flagging every operator-added step.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'custom-bundle:custom-step': {}}}}},
    )

    result = _config_core.normalize_keys()

    assert result['unrecognized_nested_keys'] == []
    nested = _config_core.unrecognized_nested_keys(_read_marshal(plan_context.fixture_dir))
    assert nested == []


def test_normalize_keys_is_clean_after_a_dead_step_removal_recorded_by_sync(plan_context, monkeypatch):
    """The product-written dead-removal record is a dynamic subtree, never stray.

    End to end: the reconcile records the dead id (with its params and origin)
    under `plan.phase-6-finalize.dead_removed_steps`; a later `normalize-keys`
    must not name that product-written record as an unrecognized knob.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}, 'default:stale-step': {'lane': 'off'}}}}},
    )
    monkeypatch.setattr(
        _sync_mod,
        '_find_dead_step_ids',
        lambda steps, phase: [
            {'step': step, 'reason': f"Step '{step}' has no resolved order in {phase}.", 'outcome': 'dead'}
            for step in steps
            if step == 'default:stale-step'
        ],
    )
    assert cmd_sync_defaults(_sync_ns())['status'] == 'success'
    assert 'dead_removed_steps' in _read_marshal(plan_context.fixture_dir)['plan']['phase-6-finalize']

    result = _config_core.normalize_keys()

    assert result['unrecognized_nested_keys'] == []


# =============================================================================
# Dead phase-6 step-id detection during reconcile
# =============================================================================
#
# A configured phase-6 step id with no resolvable order (absent from discovery
# or carrying a non-int order) is dead: the next `add-step` would fail with
# `missing_order` for that id even though the new step is fine. The reconcile
# runs the shared `_find_dead_step_ids` resolver over the live map and removes
# each dead id with its reason, so a later `add-step` no longer fails for it.


def test_sync_defaults_removes_dead_step_id_and_reports_reason(plan_context, monkeypatch):
    """A dead phase-6 step id is removed during the reconcile and reported."""
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}, 'default:stale-step': {}}}}},
    )
    monkeypatch.setattr(
        _sync_mod,
        '_find_dead_step_ids',
        lambda steps, phase: [
            {'step': step, 'reason': f"Step '{step}' has no resolved order in {phase}."}
            for step in steps
            if step == 'default:stale-step'
        ],
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert 'default:stale-step' not in steps
    assert 'default:push' in steps
    assert result['dead_removed_count'] == 1
    assert any('default:stale-step' in entry for entry in result['dead_removed'])


def test_sync_defaults_dead_step_removal_is_idempotent(plan_context, monkeypatch):
    """A second sync after dead-id removal reports no further dead ids."""
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}, 'default:stale-step': {}}}}},
    )
    monkeypatch.setattr(
        _sync_mod,
        '_find_dead_step_ids',
        lambda steps, phase: [
            {'step': step, 'reason': f"Step '{step}' has no resolved order in {phase}."}
            for step in steps
            if step == 'default:stale-step'
        ],
    )

    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'
    assert first['dead_removed_count'] == 1

    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    assert second['dead_removed'] == []
    assert second['dead_removed_count'] == 0


def test_sync_defaults_unresolved_discovery_deletes_no_step(plan_context, monkeypatch):
    """An unresolved (empty) discovery deletes NOTHING — the fail-closed contract.

    Models the bug shape: a discovery surface that returns ``[]`` because it
    could not run (its directory was absent), reported as ``unknown`` for every
    configured id. The reconcile must keep every step, report the sweep as
    ``unknown`` with the reason, and report no removal.
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}, 'default:stale-step': {}}}}},
    )
    monkeypatch.setattr(
        _sync_mod,
        '_find_dead_step_ids',
        lambda steps, phase: [
            {'step': step, 'reason': f'discovery did not resolve in {phase}', 'outcome': 'unknown'} for step in steps
        ],
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert 'default:push' in steps
    assert 'default:stale-step' in steps
    assert result['dead_removed'] == []
    assert result['dead_removed_count'] == 0
    # the sweep says so explicitly, never as a bare `dead_removed: []`
    assert result['dead_sweep'] == 'unknown'
    assert result['dead_sweep_reason'] == 'discovery did not resolve in phase-6-finalize'
    # nothing was recorded as removed either
    assert 'default:stale-step' not in config['plan']['phase-6-finalize'].get('removed_steps', [])


def test_sync_defaults_dead_default_id_removal_record_carries_params_and_dead_step_origin(plan_context, monkeypatch):
    """A genuinely dead ``default:`` id is removed and recorded with its params + a ``dead_step`` origin.

    The record must be DISTINGUISHABLE from an operator removal: it is stored
    under the phase's dedicated dead-removal map (never in the operator
    ``removed_steps`` list), carrying the removed row's nested params so a later
    consumer can tell a product sweep from an operator decision.
    """
    params = {'lane': 'off', 'max_iterations': 2}
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}, 'default:stale-step': dict(params)}}}},
    )
    monkeypatch.setattr(
        _sync_mod,
        '_find_dead_step_ids',
        lambda steps, phase: [
            {'step': step, 'reason': f"Step '{step}' has no resolved order in {phase}.", 'outcome': 'dead'}
            for step in steps
            if step == 'default:stale-step'
        ],
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    section = config['plan']['phase-6-finalize']
    assert 'default:stale-step' not in section['steps']
    assert 'default:push' in section['steps']
    # Distinguishable from an operator removal: NOT in the operator list ...
    assert 'default:stale-step' not in section.get('removed_steps', [])
    # ... but recorded with its params and a `dead_step` origin.
    record = section['dead_removed_steps']['default:stale-step']
    assert record['origin'] == 'dead_step'
    assert record['params'] == params
    # ... and reported
    assert result['dead_removed_count'] == 1
    assert any('default:stale-step' in entry for entry in result['dead_removed'])


def test_sync_defaults_dead_removed_id_later_backfill_does_not_read_as_operator_removal(plan_context, monkeypatch):
    """A later back-fill of a dead-removed id is a routine hold, not an operator crossing.

    Full sequence: sweep-one removes ``default:branch-cleanup`` as dead; the
    sweep-two resolver answers again and the id is absent from the live map, so
    the merge attempts a back-fill. Because the dead removal was recorded
    distinguishably — not as an operator removal — the back-fill must read as
    ``held_for_ask``, never as ``re_added`` ("crosses operator removal").
    """
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}, 'default:branch-cleanup': {}}}}},
    )
    monkeypatch.setattr(
        _sync_mod,
        '_find_dead_step_ids',
        lambda steps, phase: [
            {'step': step, 'reason': f"Step '{step}' has no resolved order in {phase}.", 'outcome': 'dead'}
            for step in steps
            if step == 'default:branch-cleanup'
        ],
    )

    first = cmd_sync_defaults(_sync_ns())
    assert first['status'] == 'success'
    steps = _read_marshal(plan_context.fixture_dir)['plan']['phase-6-finalize']['steps']
    assert 'default:branch-cleanup' not in steps

    # The sweep answers again on the second run and the id is back in defaults.
    monkeypatch.setattr(_sync_mod, '_find_dead_step_ids', lambda steps, phase: [])
    second = cmd_sync_defaults(_sync_ns())

    assert second['status'] == 'success'
    assert 'plan.phase-6-finalize.steps.default:branch-cleanup' in second['held_for_ask']
    assert second['re_added'] == []
    assert second['re_added_count'] == 0


def test_sync_defaults_partial_phase6_scan_keeps_steps_and_reports_unknown_sweep(plan_context, monkeypatch, tmp_path):
    """A partial phase-6 scan (dir without ``workflow/``) is ``unknown`` — it deletes nothing.

    The real chain runs end to end: the fixture phase-6 skill directory has a
    readable ``standards/`` (carrying a live step doc — the scan finds it) but no
    ``workflow/``, where ``default:push`` and ``default:create-pr`` live. The
    steps must be kept (their liveness is unknown, not established as dead), and
    the sweep must say so explicitly instead of reporting ``dead_removed: []``.
    """
    import configurable_contract as cc

    skill_dir = tmp_path / 'phase-6-finalize'
    (skill_dir / 'standards').mkdir(parents=True)
    (skill_dir / 'standards' / 'partial-live-step.md').write_text(
        '---\n'
        'name: default:partial-live-step\n'
        'order: 10\n'
        'implements: plan-marshall:extension-api/standards/ext-point-finalize-step\n'
        '---\n\n'
        '# Partial live step\n',
        encoding='utf-8',
    )
    monkeypatch.setattr(cc, '_phase_6_skill_dir', lambda: skill_dir)

    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}, 'default:create-pr': {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert 'default:push' in steps
    assert 'default:create-pr' in steps
    assert result['dead_removed'] == []
    assert result['dead_removed_count'] == 0
    # The unresolved sweep is reported explicitly, with the reason ...
    assert result['dead_sweep'] == 'unknown'
    assert 'default:push' in result['dead_sweep_reason']
    # ... and nothing was recorded as an operator removal either.
    assert config['plan']['phase-6-finalize'].get('removed_steps', []) == []


def test_sync_defaults_resolved_sweep_reports_resolved(plan_context, monkeypatch):
    """Positive control: a sweep with no unknown entry reports ``dead_sweep: resolved``."""
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {'default:push': {}}}}},
    )
    monkeypatch.setattr(_sync_mod, '_find_dead_step_ids', lambda steps, phase: [])

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    assert result['dead_sweep'] == 'resolved'
    assert result['dead_sweep_reason'] == ''


def test_sync_defaults_project_step_without_implements_is_reported_and_kept(plan_context, monkeypatch):
    """A ``project:`` step discovery cannot order (its SKILL.md lacks ``implements:``) is kept and reported."""
    unresolvable = 'project:finalize-step-custom'
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {unresolvable: {}}}}},
    )
    monkeypatch.setattr(
        _sync_mod,
        '_find_dead_step_ids',
        lambda steps, phase: [
            {'step': step, 'reason': f"Step '{step}' has no resolved order in {phase}.", 'outcome': 'dead'}
            for step in steps
            if step == unresolvable
        ],
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    # kept (never deleted) ...
    assert unresolvable in steps
    # ... never reported as removed ...
    assert not any(unresolvable in entry for entry in result['dead_removed'])
    # ... and reported as kept on the dedicated surface instead
    assert any(unresolvable in entry for entry in result['dead_kept'])


# =============================================================================
# Roster back-fill is OPT-IN (upgrade-only)
# =============================================================================
#
# `_backfill_standard_roster` mutates the merged config after the deep merge, but
# ONLY when the caller opts in. A plain `sync-defaults` (the wizard's silent
# materialize step, the re-run remediation pass) never seeds a roster the operator
# has not answered — it may re-materialize the EMPTY configurable defaults through
# the deep merge, but it must not write the standard roster. Only the
# marshall-steward upgrade's Stage-2 reconcile passes `--backfill-bot-roster`. When
# the opted-in back-fill runs it records `bot_lists_provenance: migrated`, so the
# seeded value stays distinguishable from a never-asked placeholder and from an
# operator answer.

_ROSTER_STEP = 'plan-marshall:automatic-review'


def _clear_roster_keys(params: dict) -> None:
    """Simulate a never-answered roster on an otherwise synced step block."""
    params.pop('required_bots', None)
    params.pop('optional_bots', None)
    params.pop('bot_lists_provenance', None)


def test_sync_defaults_plain_run_leaves_never_answered_roster_empty(plan_context):
    """A plain sync-defaults never seeds the standard roster an operator has not answered."""
    _write_marshal(plan_context.fixture_dir, {})
    assert cmd_sync_defaults(_sync_ns())['status'] == 'success'

    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    assert _ROSTER_STEP in steps, 'the synced config must carry the roster step'
    _clear_roster_keys(steps[_ROSTER_STEP])
    _write_marshal(plan_context.fixture_dir, config)

    assert cmd_sync_defaults(_sync_ns())['status'] == 'success'

    roster = _read_marshal(plan_context.fixture_dir)['plan']['phase-6-finalize']['steps'][_ROSTER_STEP]
    # The deep merge may re-materialize the EMPTY configurable defaults, but the
    # standard roster must NOT be seeded and no provenance may be recorded.
    assert roster.get('required_bots', '') == ''
    assert roster.get('optional_bots', '') == ''
    assert 'bot_lists_provenance' not in roster


def test_sync_defaults_backfill_bot_roster_flag_seeds_roster_and_records_migrated(plan_context):
    """The opt-in path seeds the standard roster and records provenance `migrated`."""
    _write_marshal(plan_context.fixture_dir, {})
    assert cmd_sync_defaults(_sync_ns())['status'] == 'success'

    config = _read_marshal(plan_context.fixture_dir)
    steps = config['plan']['phase-6-finalize']['steps']
    _clear_roster_keys(steps[_ROSTER_STEP])
    _write_marshal(plan_context.fixture_dir, config)

    opted_in = parse_ns(*_SCRIPT, 'sync-defaults', '--backfill-bot-roster', register=False)
    assert cmd_sync_defaults(opted_in)['status'] == 'success'

    roster = _read_marshal(plan_context.fixture_dir)['plan']['phase-6-finalize']['steps'][_ROSTER_STEP]
    assert roster.get('required_bots') == _sync_mod._STANDARD_REQUIRED_BOTS
    assert roster.get('optional_bots') == _sync_mod._STANDARD_OPTIONAL_BOTS
    assert roster.get('bot_lists_provenance') == _sync_mod.BOT_LISTS_PROVENANCE_MIGRATED


def test_backfill_standard_roster_gate_is_off_by_default():
    """`_backfill_standard_roster` is a no-op unless the caller opts in."""
    merged: dict = {
        'plan': {'phase-6-finalize': {'steps': {_ROSTER_STEP: {}}}},
    }

    assert _sync_mod._backfill_standard_roster(merged, enabled=False) is False
    params = merged['plan']['phase-6-finalize']['steps'][_ROSTER_STEP]
    assert 'required_bots' not in params
    assert 'optional_bots' not in params
    assert 'bot_lists_provenance' not in params


def test_backfill_standard_roster_records_migrated_provenance():
    """An opted-in fill records provenance `migrated`, not an operator answer."""
    merged: dict = {
        'plan': {'phase-6-finalize': {'steps': {_ROSTER_STEP: {}}}},
    }

    assert _sync_mod._backfill_standard_roster(merged, enabled=True) is True
    params = merged['plan']['phase-6-finalize']['steps'][_ROSTER_STEP]
    assert params['required_bots'] == _sync_mod._STANDARD_REQUIRED_BOTS
    assert params['optional_bots'] == _sync_mod._STANDARD_OPTIONAL_BOTS
    assert params['bot_lists_provenance'] == _sync_mod.BOT_LISTS_PROVENANCE_MIGRATED


def test_backfill_standard_roster_never_clobbers_an_operator_answer():
    """An answered provenance is left untouched even when opted in."""
    merged: dict = {
        'plan': {'phase-6-finalize': {'steps': {_ROSTER_STEP: {'bot_lists_provenance': 'answered'}}}},
    }

    assert _sync_mod._backfill_standard_roster(merged, enabled=True) is False
    params = merged['plan']['phase-6-finalize']['steps'][_ROSTER_STEP]
    assert 'required_bots' not in params


def test_backfill_standard_roster_reports_changed():
    """The helper returns True only when it fills a roster key."""
    merged: dict = {
        'plan': {
            'phase-6-finalize': {
                'steps': {
                    'plan-marshall:automatic-review': {},
                },
            },
        },
    }

    assert _sync_mod._backfill_standard_roster(merged, enabled=True) is True
    # A second call observes the filled roster and reports no change.
    assert _sync_mod._backfill_standard_roster(merged, enabled=True) is False


def test_backfill_standard_roster_skips_when_legacy_enabled_bots_present():
    """A present legacy key defers to the migrate-bot-lists sub-step."""
    merged: dict = {
        'plan': {
            'phase-6-finalize': {
                'steps': {
                    'plan-marshall:automatic-review': {
                        'enabled_bots': 'coderabbit',
                    },
                },
            },
        },
    }

    assert _sync_mod._backfill_standard_roster(merged, enabled=True) is False
    params = merged['plan']['phase-6-finalize']['steps']['plan-marshall:automatic-review']
    assert 'required_bots' not in params
    assert 'optional_bots' not in params
