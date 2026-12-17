#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the retired self-review step migration in ``sync-defaults``.

``plan.phase-6-finalize.steps`` carrying the retired
``default:pre-submission-self-review`` step (or its bare form) is expanded onto
both ``default:functional-review`` and ``default:code-review``: each canonical
takes the retired key's position and its ``lane`` knob verbatim, the retired key
is dropped, a canonical already present is kept without duplication, and a
re-run reports nothing further.
"""

from __future__ import annotations

import copy
import json
from argparse import Namespace
from pathlib import Path

import pytest

from conftest import load_script_module, parse_ns

_MANAGE_CONFIG = ('plan-marshall', 'manage-config')
_SCRIPT = (*_MANAGE_CONFIG, 'manage-config.py')
_sync_mod = load_script_module(
    'plan-marshall', 'manage-config', '_cmd_sync_defaults.py', module_name='_cmd_sync_defaults_for_review_step_test'
)
cmd_sync_defaults = _sync_mod.cmd_sync_defaults
_SYNC_NS_TEMPLATE: Namespace = parse_ns(*_SCRIPT, 'sync-defaults', register=False)

_LEGACY = 'default:pre-submission-self-review'
_LEGACY_BARE = 'pre-submission-self-review'
_FUNCTIONAL = 'default:functional-review'
_CODE = 'default:code-review'
_REMOVED_KEY = 'removed_steps'
_PREFIX = 'plan.phase-6-finalize.steps'


def _mapped(legacy: str, target: str) -> str:
    return f'{_PREFIX}.{legacy} -> {target}'


def _dropped(legacy: str, target: str) -> str:
    return f'{_PREFIX}.{legacy} (dropped duplicate of {target})'


def _sync_ns() -> Namespace:
    return copy.copy(_SYNC_NS_TEMPLATE)


def _write_marshal(fixture_dir: Path, config: dict) -> Path:
    marshal_path = fixture_dir / 'marshal.json'
    marshal_path.parent.mkdir(parents=True, exist_ok=True)
    marshal_path.write_text(json.dumps(config, indent=2), encoding='utf-8')
    return marshal_path


def _read_steps(fixture_dir: Path) -> dict:
    data: dict = json.loads((fixture_dir / 'marshal.json').read_text(encoding='utf-8'))
    steps: dict = data['plan']['phase-6-finalize']['steps']
    return steps


def _migrate(steps: dict, removed: list[str] | None = None) -> tuple[dict, list[str]]:
    section: dict = {'steps': copy.deepcopy(steps)}
    if removed is not None:
        section[_REMOVED_KEY] = list(removed)
    live = {'plan': {'phase-6-finalize': section}}
    renamed: list[str] = []
    _sync_mod._migrate_retired_step_keys(live, renamed)
    return live['plan']['phase-6-finalize']['steps'], renamed


@pytest.mark.parametrize('legacy_key', [_LEGACY, _LEGACY_BARE], ids=['default-prefixed', 'bare'])
def test_retired_self_review_expands_onto_both_reviews_in_place(legacy_key):
    """Both canonicals take the retired position and lane; the retired key is dropped and reported."""
    control_steps, control_report = _migrate(
        {'default:push': {'lane': 'minimal'}, 'default:archive-plan': {'lane': 'minimal'}}
    )
    steps, report = _migrate(
        {
            'default:push': {'lane': 'minimal'},
            legacy_key: {'lane': 'standard'},
            'default:archive-plan': {'lane': 'minimal'},
        }
    )

    assert control_report == []
    assert control_steps == {'default:push': {'lane': 'minimal'}, 'default:archive-plan': {'lane': 'minimal'}}
    assert list(steps) == ['default:push', _FUNCTIONAL, _CODE, 'default:archive-plan']
    assert steps[_FUNCTIONAL] == {'lane': 'standard'}
    assert steps[_CODE] == {'lane': 'standard'}
    assert legacy_key not in steps
    assert report == [_mapped(legacy_key, _FUNCTIONAL), _mapped(legacy_key, _CODE)]


def test_retired_self_review_beside_one_canonical_adds_only_the_missing_one():
    """An existing canonical keeps its block and is not duplicated; the missing one is added."""
    control_steps, control_report = _migrate({_FUNCTIONAL: {'lane': 'full'}})
    steps, report = _migrate({_FUNCTIONAL: {'lane': 'full'}, _LEGACY: {'lane': 'off'}})

    assert control_report == []
    assert control_steps == {_FUNCTIONAL: {'lane': 'full'}}
    assert list(steps) == [_FUNCTIONAL, _CODE]
    assert steps[_FUNCTIONAL] == {'lane': 'full'}
    assert steps[_CODE] == {'lane': 'off'}
    assert report == [_dropped(_LEGACY, _FUNCTIONAL), _mapped(_LEGACY, _CODE)]


def test_retired_self_review_with_both_canonicals_present_is_dropped():
    """With both canonicals configured the retired key is dropped and neither canonical changes."""
    control_steps, control_report = _migrate({_FUNCTIONAL: {'lane': 'full'}, _CODE: {'lane': 'minimal'}})
    steps, report = _migrate({_FUNCTIONAL: {'lane': 'full'}, _CODE: {'lane': 'minimal'}, _LEGACY: {'lane': 'off'}})

    assert control_report == []
    assert steps == control_steps
    assert list(steps) == [_FUNCTIONAL, _CODE]
    assert _LEGACY not in steps
    assert report == [_dropped(_LEGACY, _FUNCTIONAL), _dropped(_LEGACY, _CODE)]


def test_retired_self_review_absent_leaves_steps_untouched_and_report_empty():
    """Control for the migration pair: a config naming no retired step is untouched."""
    base = {'default:push': {'lane': 'minimal'}}
    migrated, migrated_report = _migrate({**base, _LEGACY: {'lane': 'off'}})
    control, control_report = _migrate(base)

    assert migrated_report == [_mapped(_LEGACY, _FUNCTIONAL), _mapped(_LEGACY, _CODE)]
    assert migrated != base
    assert control == base
    assert control_report == []


def test_retired_self_review_migration_is_idempotent():
    """A re-run over the migrated config reports nothing further and changes nothing."""
    first_steps, first_report = _migrate({_LEGACY: {'lane': 'standard'}})
    second_steps, second_report = _migrate(first_steps)

    assert first_report == [_mapped(_LEGACY, _FUNCTIONAL), _mapped(_LEGACY, _CODE)]
    assert second_report == []
    assert second_steps == first_steps


def test_retired_self_review_without_knob_block_adds_both_canonicals_bare():
    """A retired entry with no knob block yields two bare canonicals; the control carries its lane."""
    control_steps, _ = _migrate({_LEGACY: {'lane': 'off'}})
    steps, report = _migrate({_LEGACY: {}})

    assert steps == {_FUNCTIONAL: {}, _CODE: {}}
    assert control_steps == {_FUNCTIONAL: {'lane': 'off'}, _CODE: {'lane': 'off'}}
    assert report == [_mapped(_LEGACY, _FUNCTIONAL), _mapped(_LEGACY, _CODE)]


def test_retired_self_review_carries_only_the_lane_not_retired_params():
    """The knob block carried verbatim is the lane; other retired params are not carried onto the canonicals."""
    control_steps, _ = _migrate({_LEGACY: {'lane': 'minimal'}})
    steps, _ = _migrate({_LEGACY: {'lane': 'minimal', 'self_review': 'never', 'drop_review_on_scope_gate': False}})

    assert control_steps == {_FUNCTIONAL: {'lane': 'minimal'}, _CODE: {'lane': 'minimal'}}
    assert steps == control_steps


def test_expansion_honors_a_bare_canonical_removal_record():
    """A removal recorded under the bare canonical key also blocks the default-prefixed successor."""
    control, _ = _migrate({_LEGACY: {'lane': 'standard'}})
    steps, report = _migrate({_LEGACY: {'lane': 'standard'}}, removed=['functional-review'])

    assert control == {_FUNCTIONAL: {'lane': 'standard'}, _CODE: {'lane': 'standard'}}
    assert steps == {_CODE: {'lane': 'standard'}}
    assert report == [
        f'{_PREFIX}.{_LEGACY} (kept operator removal of {_FUNCTIONAL})',
        _mapped(_LEGACY, _CODE),
    ]


def test_expansion_keeps_a_bare_canonical_already_present_without_duplication():
    """A bare canonical key counts as the canonical present, so the expansion adds no duplicate."""
    control, _ = _migrate({_LEGACY: {'lane': 'off'}})
    steps, report = _migrate({'functional-review': {'lane': 'full'}, _LEGACY: {'lane': 'off'}})

    assert control == {_FUNCTIONAL: {'lane': 'off'}, _CODE: {'lane': 'off'}}
    assert list(steps) == ['functional-review', _CODE]
    assert steps['functional-review'] == {'lane': 'full'}
    assert steps[_CODE] == {'lane': 'off'}
    assert report == [f'{_PREFIX}.{_LEGACY} (dropped duplicate of {_FUNCTIONAL})', _mapped(_LEGACY, _CODE)]


def test_retired_removal_migration_does_not_record_a_successor_already_present():
    """A successor already selected before migration keeps no new removal record; its sibling keeps its removal."""
    control = {'plan': {'phase-6-finalize': {_REMOVED_KEY: [_LEGACY_BARE]}}}
    live = {
        'plan': {
            'phase-6-finalize': {
                'steps': {_FUNCTIONAL: {'lane': 'full'}},
                _REMOVED_KEY: [_LEGACY_BARE],
            }
        }
    }
    control_report: list[str] = []
    report: list[str] = []

    _sync_mod._migrate_retired_step_keys(control, control_report)
    _sync_mod._migrate_retired_step_keys(live, report)

    assert control['plan']['phase-6-finalize'][_REMOVED_KEY] == [_FUNCTIONAL, _CODE]
    assert live['plan']['phase-6-finalize'][_REMOVED_KEY] == [_CODE]
    assert report == [f'plan.phase-6-finalize.{_REMOVED_KEY}.{_LEGACY_BARE} -> {_CODE}']


def test_expansion_does_not_restore_a_canonical_the_operator_removed():
    """A canonical in ``removed_steps`` is not restored from the retired entry; the operator removal wins."""
    control_steps, _ = _migrate({_LEGACY: {'lane': 'standard'}})
    steps, report = _migrate({_LEGACY: {'lane': 'standard'}}, removed=[_FUNCTIONAL])

    assert control_steps == {_FUNCTIONAL: {'lane': 'standard'}, _CODE: {'lane': 'standard'}}
    assert steps == {_CODE: {'lane': 'standard'}}
    assert report == [
        f'{_PREFIX}.{_LEGACY} (kept operator removal of {_FUNCTIONAL})',
        _mapped(_LEGACY, _CODE),
    ]


def test_retired_self_review_in_removed_steps_is_rewritten_by_the_pass():
    """The pass rewrites a retired id in ``removed_steps`` onto both canonicals and reports the change."""
    control = {'plan': {'phase-6-finalize': {_REMOVED_KEY: ['default:adr-propose']}}}
    live = {
        'plan': {
            'phase-6-finalize': {
                'steps': {'default:push': {'lane': 'minimal'}},
                _REMOVED_KEY: ['default:adr-propose', _LEGACY_BARE],
            }
        }
    }
    control_report: list[str] = []
    report: list[str] = []

    _sync_mod._migrate_retired_step_keys(control, control_report)
    _sync_mod._migrate_retired_step_keys(live, report)

    assert control['plan']['phase-6-finalize'][_REMOVED_KEY] == ['default:adr-propose']
    assert control_report == []
    assert live['plan']['phase-6-finalize'][_REMOVED_KEY] == ['default:adr-propose', _FUNCTIONAL, _CODE]
    assert report == [f'plan.phase-6-finalize.{_REMOVED_KEY}.{_LEGACY_BARE} -> {_FUNCTIONAL}, {_CODE}']


def test_retired_self_review_in_removed_steps_without_a_steps_map_is_rewritten():
    """A phase carrying removed_steps but no steps map still rewrites the retired id and reports it."""
    control = {'plan': {'phase-6-finalize': {_REMOVED_KEY: ['default:adr-propose']}}}
    live = {'plan': {'phase-6-finalize': {_REMOVED_KEY: [_LEGACY_BARE]}}}
    control_report: list[str] = []
    report: list[str] = []

    _sync_mod._migrate_retired_step_keys(control, control_report)
    _sync_mod._migrate_retired_step_keys(live, report)

    assert control['plan']['phase-6-finalize'][_REMOVED_KEY] == ['default:adr-propose']
    assert control_report == []
    assert live['plan']['phase-6-finalize'][_REMOVED_KEY] == [_FUNCTIONAL, _CODE]
    assert report == [f'plan.phase-6-finalize.{_REMOVED_KEY}.{_LEGACY_BARE} -> {_FUNCTIONAL}, {_CODE}']


def test_sync_defaults_end_to_end_migrates_retired_self_review_and_reports_it(plan_context):
    """The full pass migrates the keys and reports them; a re-run reports nothing."""
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {
                        'default:push': {'lane': 'minimal'},
                        _LEGACY: {'lane': 'off'},
                        'default:archive-plan': {'lane': 'minimal'},
                    }
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    steps = _read_steps(plan_context.fixture_dir)
    assert list(steps) == ['default:push', _FUNCTIONAL, _CODE, 'default:archive-plan']
    assert steps[_FUNCTIONAL] == {'lane': 'off'}
    assert steps[_CODE] == {'lane': 'off'}
    assert _LEGACY not in steps
    assert result['renamed'] == sorted([_mapped(_LEGACY, _FUNCTIONAL), _mapped(_LEGACY, _CODE)])
    assert result['retired'] == []

    rerun = cmd_sync_defaults(_sync_ns())

    assert rerun['renamed'] == []
    assert rerun['retired'] == []
    assert _read_steps(plan_context.fixture_dir) == steps


def test_sync_defaults_end_to_end_keeps_configured_canonical_when_expanding(plan_context):
    """The configured canonical keeps its own block; the other canonical is added with the retired lane."""
    _write_marshal(
        plan_context.fixture_dir,
        {
            'plan': {
                'phase-6-finalize': {
                    'steps': {_FUNCTIONAL: {'lane': 'full'}, _LEGACY: {'lane': 'off'}},
                }
            }
        },
    )

    result = cmd_sync_defaults(_sync_ns())

    steps = _read_steps(plan_context.fixture_dir)
    assert result['status'] == 'success'
    assert steps[_FUNCTIONAL] == {'lane': 'full'}
    assert steps[_CODE] == {'lane': 'off'}
    assert list(steps) == [_FUNCTIONAL, _CODE]
    assert _LEGACY not in steps


def test_sync_defaults_end_to_end_leaves_config_without_retired_id_alone(plan_context):
    """A config naming no retired id keeps its steps and reports no rename."""
    initial = {'default:push': {'lane': 'minimal'}}
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': copy.deepcopy(initial)}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    assert result['status'] == 'success'
    assert result['renamed'] == []
    assert result['retired'] == []
    assert _read_steps(plan_context.fixture_dir) == initial


def test_sync_defaults_end_to_end_materializes_lanes_on_a_bare_retired_migration(plan_context):
    """A bare retired entry migrates without carrying knobs; the later lane pass fills the effective lane."""
    _write_marshal(
        plan_context.fixture_dir,
        {'plan': {'phase-6-finalize': {'steps': {_LEGACY: {}}}}},
    )

    result = cmd_sync_defaults(_sync_ns())

    steps = _read_steps(plan_context.fixture_dir)
    assert result['status'] == 'success'
    assert steps == {_FUNCTIONAL: {'lane': 'standard'}, _CODE: {'lane': 'standard'}}
    assert _LEGACY not in steps


def test_sync_defaults_persists_a_removal_only_rewrite(plan_context):
    """A removal-only rewrite is reported and saved even with current stamps and no other pending change."""
    _write_marshal(plan_context.fixture_dir, {})
    assert cmd_sync_defaults(_sync_ns())['status'] == 'success'
    marshal = plan_context.fixture_dir / 'marshal.json'
    config = json.loads(marshal.read_text(encoding='utf-8'))
    section = config['plan']['phase-6-finalize']
    for step_id in (_FUNCTIONAL, _CODE):
        section['steps'].pop(step_id)
    section[_REMOVED_KEY] = [_LEGACY_BARE]
    marshal.write_text(json.dumps(config, indent=2), encoding='utf-8')

    result = cmd_sync_defaults(_sync_ns())

    written = json.loads(marshal.read_text(encoding='utf-8'))
    persisted = written['plan']['phase-6-finalize']
    assert result['status'] == 'success'
    assert result['renamed'] == [f'plan.phase-6-finalize.{_REMOVED_KEY}.{_LEGACY_BARE} -> {_FUNCTIONAL}, {_CODE}']
    assert persisted[_REMOVED_KEY] == [_FUNCTIONAL, _CODE]
    assert _FUNCTIONAL not in persisted['steps']
    assert _CODE not in persisted['steps']
    assert cmd_sync_defaults(_sync_ns())['renamed'] == []


def test_sync_defaults_refuses_an_unreadable_config_without_writing(plan_context):
    """Matched pair: a valid config succeeds; a corrupt one is refused and left byte-identical."""
    marshal = _write_marshal(plan_context.fixture_dir, {'plan': {}})
    assert cmd_sync_defaults(_sync_ns())['status'] == 'success'
    marshal.write_text('{not valid json', encoding='utf-8')
    before = marshal.read_bytes()

    with pytest.raises(ValueError, match='Invalid JSON'):
        cmd_sync_defaults(_sync_ns())

    assert marshal.read_bytes() == before
