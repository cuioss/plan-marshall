#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``update --envelope-id`` raises the manifest's envelope count, and nothing else.

The recovery of an overfull task gives each replacement an envelope of its own.
The orchestrator dispatches exactly ``phase_5.envelope_count`` groups, so an id
above that number must raise it. The raise is the one-line rewrite a new task
already uses: every other byte of the manifest — the step list, the records of
the steps that ran, ``commit_and_push`` — stays as it was. The recovery document
names this call and no longer the manifest's ``compose``.
"""

from __future__ import annotations

import _tasks_crud
import pytest
from _manage_tasks_fixtures import _update_ns, add_basic_task, cmd_update

from conftest import MARKETPLACE_ROOT

_PLAN_ID = 'envelope-count-update'
_RECOVERY_MD = MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'phase-5-execute' / 'standards' / 'recovery.md'

#: A manifest of a plan that must not push: no ``push`` step, and records of steps that ran.
_MANIFEST = """\
manifest_version: 1
plan_id: envelope-count-update
phase_5:
  early_terminate: false
  envelope_count: 2
  verification_steps[2]:
    - quality-gate
    - module-tests
phase_6:
  commit_and_push: false
  steps[2]:
    - commit
    - lessons-capture
  step_records[1]{step,outcome,head}:
    commit,done,0123456789abcdef0123456789abcdef01234567
"""


def _manifest_path():
    return _tasks_crud.get_plan_dir(_PLAN_ID) / 'execution.toon'


def _write_manifest(text: str = _MANIFEST) -> None:
    path = _manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _add_task() -> None:
    add_basic_task(plan_id=_PLAN_ID, title='Batch', deliverable=1, steps=['src/Main.py'])


def _assign(envelope_id: int) -> dict:
    namespace = _update_ns(plan_id=_PLAN_ID, number=1)
    namespace.envelope_id = envelope_id
    result: dict = cmd_update(namespace)
    return result


def test_an_id_above_the_number_raises_it_and_changes_no_other_byte(plan_context):
    """The plan must not push: its step list and its records stay byte for byte."""
    _add_task()
    _write_manifest()

    result = _assign(3)

    assert result['status'] == 'success'
    assert result['task']['envelope_id'] == 3
    assert result['envelope_assignment'] == {
        'envelope_id': 3,
        'manifest_updated': True,
        'manifest_reason': None,
        'previous_envelope_count': 2,
        'envelope_count': 3,
    }
    assert _manifest_path().read_text(encoding='utf-8') == _MANIFEST.replace('envelope_count: 2', 'envelope_count: 3')


@pytest.mark.parametrize('envelope_id', [1, 2], ids=['below', 'equal'])
def test_an_id_the_number_already_covers_leaves_the_manifest_alone(plan_context, envelope_id):
    """Control: the same call with an id the number covers writes no manifest byte."""
    _add_task()
    _write_manifest()

    result = _assign(envelope_id)

    assert result['task']['envelope_id'] == envelope_id
    assert result['envelope_assignment']['manifest_updated'] is False
    assert result['envelope_assignment']['manifest_reason'] == 'already_covers'
    assert _manifest_path().read_text(encoding='utf-8') == _MANIFEST


def test_a_gap_in_the_ids_raises_the_number_to_the_id(plan_context):
    """The number covers the highest id; the groups between stay empty and are dispatched as such."""
    _add_task()
    _write_manifest()

    result = _assign(5)

    assert result['envelope_assignment']['envelope_count'] == 5
    assert '  envelope_count: 5\n' in _manifest_path().read_text(encoding='utf-8')


def test_a_missing_manifest_is_reported_and_the_task_keeps_its_id(plan_context):
    _add_task()

    result = _assign(3)

    assert result['status'] == 'success'
    assert result['task']['envelope_id'] == 3
    assert result['envelope_assignment']['manifest_updated'] is False
    assert result['envelope_assignment']['manifest_reason'] == 'manifest_missing'
    assert not _manifest_path().exists()


def test_a_manifest_without_a_number_is_reported_and_not_rewritten(plan_context):
    _add_task()
    without = _MANIFEST.replace('  envelope_count: 2\n', '')
    _write_manifest(without)

    result = _assign(3)

    assert result['task']['envelope_id'] == 3
    assert result['envelope_assignment']['manifest_updated'] is False
    assert result['envelope_assignment']['manifest_reason'] == 'envelope_count_absent'
    assert _manifest_path().read_text(encoding='utf-8') == without


@pytest.mark.parametrize(
    ('manifest', 'warned'),
    [(None, False), (_MANIFEST.replace('  envelope_count: 2\n', ''), True)],
    ids=['missing-manifest-is-ordinary', 'manifest-without-a-number-is-logged'],
)
def test_only_a_manifest_that_exists_and_was_not_raised_is_logged_as_a_warning(
    plan_context, monkeypatch, manifest, warned
):
    """A missing manifest is the plan phase's ordinary state; one that could not be raised is not."""
    _add_task()
    if manifest is not None:
        _write_manifest(manifest)
    logged: list[tuple] = []
    # Patched in the namespace the call itself runs in, whichever copy of the script that is.
    monkeypatch.setitem(cmd_update.__globals__, 'log_entry', lambda *entry: logged.append(entry))

    _assign(3)

    warnings = [entry for entry in logged if 'WARNING' in entry]
    assert bool(warnings) is warned, logged


def test_an_update_without_an_id_reports_no_assignment(plan_context):
    """Pin: a call that sets no envelope id does not touch or report the manifest."""
    _add_task()
    _write_manifest()

    result: dict = cmd_update(_update_ns(plan_id=_PLAN_ID, number=1, title='Renamed'))

    assert 'envelope_assignment' not in result
    assert _manifest_path().read_text(encoding='utf-8') == _MANIFEST


def test_a_refused_id_writes_neither_the_task_nor_the_manifest(plan_context):
    _add_task()
    _write_manifest()

    result = _assign(0)

    assert result['status'] == 'error'
    assert _manifest_path().read_text(encoding='utf-8') == _MANIFEST


# --- the recovery document -----------------------------------------------------


def _recovery_section() -> str:
    text = _RECOVERY_MD.read_text(encoding='utf-8')
    section = text.split('## Symptom: a task over a large file exhausts its envelope', 1)[1]
    return ' '.join(section.split())


def test_the_recovery_does_not_run_compose():
    assert 'compose' not in _recovery_section()


def test_the_recovery_says_that_the_update_raises_the_number():
    section = _recovery_section()

    assert 'the same call raises the manifest' in section
    assert '`envelope_assignment`' in section
