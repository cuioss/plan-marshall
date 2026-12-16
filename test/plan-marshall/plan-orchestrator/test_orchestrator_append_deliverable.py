#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for ``corpus append-deliverable`` — the one-deliverable append verb.

The verb reads a deliverable from a staged JSON file, numbers it, unions its
surface paths into ``## Expected Surface``, appends its Done-when clause and
writes the spec in one atomic replace. The group pins:

- the append itself: the new ``deliverable_count``, the new numbered item, the
  added surface bullets and the extended Done-when clause;
- renumbering: the new item is ``N + 1`` for a spec already carrying N items;
- idempotence of the surface union: an already-declared path is reported, not
  duplicated;
- the reported shared-file figure against in-flight work;
- every refusal code, each proven NOT to write (the spec file is byte-identical
  afterwards): a launched/running row, an archived and an absent spec, an
  ambiguous plan id, an absent/unreadable Deliverables section, an absent
  Expected Surface section, and a malformed staged file.

Fixtures build a SCAFFOLDED FIXTURE EPIC under ``PLAN_BASE_DIR`` isolation and
never touch the live orchestrator store.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

import pytest
from _ledger_fixtures import write_ledger

from conftest import get_script_path, load_script_module, parse_ns

_ORCH_BUNDLE = 'plan-marshall'
_ORCH_SKILL = 'plan-orchestrator'
_ORCH_SCRIPT = 'orchestrator.py'

SCRIPT_PATH = get_script_path(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT)
_orch = load_script_module(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'orchestrator_append_deliverable_script')

cmd_append = _orch.cmd_corpus_append_deliverable

SLUG = 'append-epic'
FIXED_TIMESTAMP = '2020-01-01T00:00:00Z'
EXISTING_PATH = 'marketplace/bundles/demo/SKILL.md'
ADDED_PATH = 'marketplace/bundles/demo/README.md'

_APPEND_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'corpus',
    'append-deliverable',
    '--slug',
    SLUG,
    '--plan',
    'PLAN-01',
    '--file',
    '/tmp/deliverable.json',
    register=False,
)


_ENUMERATE_ARGS = parse_ns(
    _ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'corpus', 'enumerate', '--slug', SLUG, register=False
)
_SURFACES_ARGS = parse_ns(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'corpus', 'surfaces', '--slug', SLUG, register=False)


def _variant(base: argparse.Namespace, **overrides: Any) -> argparse.Namespace:
    derived = copy.copy(base)
    for field, value in overrides.items():
        setattr(derived, field, value)
    return derived


def _epic_dir(plan_context) -> Path:
    return Path(plan_context.fixture_dir) / 'orchestrator' / SLUG


def _row(plan_id: str, status: str = 'staged') -> dict:
    return {
        'id': plan_id,
        'slug': plan_id.lower(),
        'workstream': 'WS-01',
        'status': status,
        'plan_marshall_plan_id': '',
        'pr': '',
        'landing': '',
    }


def _seed(plan_context, rows: list[dict]) -> Path:
    root = _epic_dir(plan_context)
    write_ledger(
        root,
        {
            'kind': 'orchestrator',
            'title': 'Append Epic',
            'phase': 'orchestrating',
            'workstreams': ['WS-01'],
            'plans': rows,
            'resume_anchor': '',
            'metadata': {},
            'created': FIXED_TIMESTAMP,
        },
    )
    return root


_SPEC_BODY = f"""# PLAN-01: Fixture

## Deliverables

1. first deliverable
   - Skills: plan-marshall:ref-code-quality
   - Persona: implementer

Done when: the first clause holds.

## Expected Surface

- OBSERVED: `{EXISTING_PATH}`

## Dependencies and Sequencing

- Depends on: none
"""


def _write_spec(plan_context, name: str = 'PLAN-01-own.md', body: str = _SPEC_BODY) -> Path:
    path = _epic_dir(plan_context) / 'plans' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding='utf-8')
    return path


def _payload(tmp_path: Path, **overrides: Any) -> Path:
    data: dict[str, Any] = {
        'title': 'a new deliverable',
        'surface': [ADDED_PATH],
        'done_when': 'the appended clause holds at the merge head',
        'skills': ['plan-marshall:ref-code-quality'],
        'persona': 'implementer',
    }
    data.update(overrides)
    path = tmp_path / 'deliverable.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    return path


def _args(tmp_path: Path, **overrides: Any) -> argparse.Namespace:
    file_override = overrides.pop('file', None)
    return _variant(_APPEND_ARGS, file=file_override or str(_payload(tmp_path)), **overrides)


# ---------------------------------------------------------------------------
# The append
# ---------------------------------------------------------------------------


def test_append_numbers_the_item_after_the_existing_count(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)

    result = cmd_append(_args(tmp_path))

    assert result['deliverable_count'] == 2
    assert result['items_added'] == 1
    assert '2. a new deliverable' in spec.read_text(encoding='utf-8')


def test_append_unions_the_surface_paths(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)

    result = cmd_append(_args(tmp_path))

    assert result['entries_added'] == [ADDED_PATH]
    text = spec.read_text(encoding='utf-8')
    surface = text.split('## Expected Surface', 1)[1].split('##', 1)[0]
    assert f'`{ADDED_PATH}`' in surface
    assert f'`{EXISTING_PATH}`' in surface


def test_append_extends_the_done_when_clause(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert 'Done when: the first clause holds; the appended clause holds at the merge head' in text


def test_append_reports_an_already_declared_path_without_duplicating_it(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)

    result = cmd_append(_args(tmp_path, **{'file': str(_payload(tmp_path, surface=[EXISTING_PATH]))}))

    assert result['entries_added'] == []
    assert result['entries_already_declared'] == [EXISTING_PATH]
    assert spec.read_text(encoding='utf-8').count(f'`{EXISTING_PATH}`') == 1


def test_append_reports_the_shared_file_figure(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01'), _row('PLAN-02', status='launched')])
    _write_spec(plan_context)
    _write_spec(
        plan_context,
        'PLAN-02-other.md',
        f'# PLAN-02\n\n## Deliverables\n\n1. first\n\n## Expected Surface\n\n- OBSERVED: `{ADDED_PATH}`\n',
    )

    result = cmd_append(_args(tmp_path))

    assert result['max_shared_file_count'] == 1.0
    assert result['overlap_prompt_required'] is False


def test_append_creates_a_done_when_when_the_spec_carries_none(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    body = _SPEC_BODY.replace('Done when: the first clause holds.\n\n', '')
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    assert 'Done when: the appended clause holds at the merge head' in spec.read_text(encoding='utf-8')


def test_append_round_trips_an_append_intent(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)

    cmd_append(_args(tmp_path, **{'file': str(_payload(tmp_path, surface=[{'path': ADDED_PATH, 'intent': 'append'}]))}))

    surface = spec.read_text(encoding='utf-8').split('## Expected Surface', 1)[1].split('##', 1)[0]
    assert f'`{ADDED_PATH}` [append]' in surface


def test_a_duplicate_payload_path_keeps_the_more_cautious_intent(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)
    surface = [
        {'path': ADDED_PATH, 'intent': 'append'},
        {'path': ADDED_PATH, 'intent': 'rewrite'},
    ]

    cmd_append(_args(tmp_path, **{'file': str(_payload(tmp_path, surface=surface))}))

    text = spec.read_text(encoding='utf-8')
    assert text.count(f'`{ADDED_PATH}`') == 1
    assert f'`{ADDED_PATH}` [append]' not in text


def test_a_backtick_in_a_surface_path_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)

    result = cmd_append(_args(tmp_path, **{'file': str(_payload(tmp_path, surface=['marketplace/bundles/demo/`x`']))}))

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_deliverable_file'
    assert spec.read_bytes() == _SPEC_BODY.encode()


def test_a_path_the_reader_cannot_resolve_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)

    result = cmd_append(
        _args(tmp_path, **{'file': str(_payload(tmp_path, surface=['marketplace/bundles/demo/user guide.md']))})
    )

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_deliverable_file'
    assert spec.read_bytes() == _SPEC_BODY.encode()


def test_an_append_claim_the_new_item_rewrites_is_upgraded(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    body = _SPEC_BODY.replace(f'- OBSERVED: `{EXISTING_PATH}`', f'- OBSERVED: `{EXISTING_PATH}` [append]')
    spec = _write_spec(plan_context, body=body)

    result = cmd_append(
        _args(tmp_path, **{'file': str(_payload(tmp_path, surface=[{'path': EXISTING_PATH, 'intent': 'rewrite'}]))})
    )

    assert result['entries_upgraded'] == [EXISTING_PATH]
    surface = spec.read_text(encoding='utf-8').split('## Expected Surface', 1)[1].split('##', 1)[0]
    assert f'`{EXISTING_PATH}` [append]' not in surface


def test_insert_after_a_child_block_separated_by_a_blank(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    body = (
        '# PLAN-01: Fixture\n\n'
        '## Deliverables\n\n'
        '1. existing\n\n'
        '   - Skills: none\n\n'
        '## Expected Surface\n\n'
        f'- OBSERVED: `{EXISTING_PATH}`\n'
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert text.index('2. a new deliverable') > text.index('- Skills: none')


def test_a_fenced_done_when_block_is_never_edited(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    body = (
        '# PLAN-01: Fixture\n\n'
        '## Deliverables\n\n'
        '1. existing\n\n'
        '## Expected Surface\n\n'
        f'- OBSERVED: `{EXISTING_PATH}`\n\n'
        '## Done when\n\n'
        '```text\n'
        'example output\n'
        '```\n'
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert 'example output' in text
    assert text.count('```') == 2
    assert '```\n;' not in text
    _seed(plan_context, [_row('PLAN-01')])
    body = f'# PLAN-01: Fixture\n\n## Deliverables\n\n## Expected Surface\n\n- OBSERVED: `{EXISTING_PATH}`\n'
    spec = _write_spec(plan_context, body=body)

    result = cmd_append(_args(tmp_path))

    assert result['deliverable_count'] == 1
    text = spec.read_text(encoding='utf-8')
    assert '1. a new deliverable' in text
    assert 'Done when: the appended clause holds at the merge head' in text
    # The item comes first, its Done-when after it, and no double blank line.
    assert text.index('1. a new deliverable') < text.index('Done when:')
    assert '\n\n\n' not in text


def test_append_to_an_empty_deliverables_section_at_eof(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    body = f'# PLAN-01: Fixture\n\n## Expected Surface\n\n- OBSERVED: `{EXISTING_PATH}`\n\n## Deliverables\n'
    spec = _write_spec(plan_context, body=body)

    result = cmd_append(_args(tmp_path))

    assert result['deliverable_count'] == 1
    text = spec.read_text(encoding='utf-8')
    assert text.index('1. a new deliverable') < text.index('Done when:')
    assert '\n\n\n' not in text


def test_a_new_done_when_is_separated_from_the_item_by_a_blank(plan_context, tmp_path):
    # Non-empty section, no existing Done-when: the created Done-when must not be
    # a lazy continuation of the item's last child line.
    _seed(plan_context, [_row('PLAN-01')])
    body = (
        f'# PLAN-01: Fixture\n\n## Deliverables\n\n1. first\n\n## Expected Surface\n\n- OBSERVED: `{EXISTING_PATH}`\n'
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert '\n\nDone when: the appended clause' in text
    assert '\n\n\n' not in text


def test_append_does_not_change_the_spec_mode(plan_context, tmp_path):
    # The atomic writer must preserve the target's permission bits; a mkstemp
    # rename would silently drop them to 0600.
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)
    spec.chmod(0o644)

    cmd_append(_args(tmp_path))

    assert spec.stat().st_mode & 0o777 == 0o644


def test_append_is_visible_to_enumerate_and_surfaces(plan_context, tmp_path):
    # The spec's Done-when: the appended spec's `corpus enumerate` row reports
    # N+1 and its `corpus surfaces` row claims the added paths — both re-read
    # through the production verbs after the write.
    _seed(plan_context, [_row('PLAN-01')])
    _write_spec(plan_context)

    cmd_append(_args(tmp_path))

    enumerate_result = _orch.cmd_corpus_enumerate(_ENUMERATE_ARGS)
    row = next(entry for entry in enumerate_result['rows'] if entry['id'] == 'PLAN-01')
    assert row['deliverable_count'] == 2
    surfaces = _orch.cmd_corpus_surfaces(_SURFACES_ARGS)
    claimed = {entry['path'] for entry in surfaces['claimed'] if entry['plan_id'] == 'PLAN-01'}
    assert ADDED_PATH in claimed
    assert EXISTING_PATH in claimed


# ---------------------------------------------------------------------------
# Refusals — each proven not to write
# ---------------------------------------------------------------------------


def _assert_refused_and_unchanged(plan_context, tmp_path, *, code: str, spec: Path | None = None) -> None:
    before = None if spec is None else spec.read_bytes()

    result = cmd_append(_args(tmp_path))

    assert result['status'] == 'error'
    assert result['error'] == code
    if spec is not None and before is not None:
        assert spec.read_bytes() == before


def test_a_launched_row_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01', status='launched')])
    spec = _write_spec(plan_context)

    _assert_refused_and_unchanged(plan_context, tmp_path, code='row_in_flight', spec=spec)


def test_a_running_row_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01', status='running')])
    spec = _write_spec(plan_context)

    _assert_refused_and_unchanged(plan_context, tmp_path, code='row_in_flight', spec=spec)


def test_an_absent_spec_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])

    _assert_refused_and_unchanged(plan_context, tmp_path, code='spec_not_found')


def test_an_archived_spec_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    archived = _epic_dir(plan_context) / 'plans' / 'archive' / 'PLAN-01-own.md'
    archived.parent.mkdir(parents=True, exist_ok=True)
    archived.write_text(_SPEC_BODY, encoding='utf-8')

    result = cmd_append(_args(tmp_path))

    assert result['status'] == 'error'
    assert result['error'] == 'spec_archived'
    assert archived.read_text(encoding='utf-8') == _SPEC_BODY


def test_an_ambiguous_plan_id_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    _write_spec(plan_context, 'PLAN-01-a.md')
    _write_spec(plan_context, 'PLAN-01-b.md')

    result = cmd_append(_args(tmp_path))

    assert result['status'] == 'error'
    assert result['error'] == 'ambiguous_spec'


def test_a_spec_with_no_queue_row_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-99')])
    spec = _write_spec(plan_context)

    _assert_refused_and_unchanged(plan_context, tmp_path, code='row_absent', spec=spec)


def test_a_terminal_row_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01', status='shipped')])
    spec = _write_spec(plan_context)

    _assert_refused_and_unchanged(plan_context, tmp_path, code='row_terminal', spec=spec)


def test_a_parked_row_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01', status='parked')])
    spec = _write_spec(plan_context)

    _assert_refused_and_unchanged(plan_context, tmp_path, code='row_not_staged', spec=spec)


def test_an_absent_deliverables_section_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    body = '# PLAN-01\n\n## Expected Surface\n\n- OBSERVED: `marketplace/bundles/demo/SKILL.md`\n'
    spec = _write_spec(plan_context, body=body)

    _assert_refused_and_unchanged(plan_context, tmp_path, code='deliverables_absent', spec=spec)


def test_an_unreadable_deliverables_section_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    body = _SPEC_BODY.replace('1. first deliverable', 'A prose paragraph.')
    spec = _write_spec(plan_context, body=body)

    _assert_refused_and_unchanged(plan_context, tmp_path, code='deliverables_unreadable', spec=spec)


def test_an_absent_surface_section_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    body = '# PLAN-01\n\n## Deliverables\n\n1. first\n\nDone when: holds.\n'
    spec = _write_spec(plan_context, body=body)

    _assert_refused_and_unchanged(plan_context, tmp_path, code='surface_absent', spec=spec)


def test_a_malformed_staged_file_is_refused(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)
    bad = tmp_path / 'bad.json'
    bad.write_text('{"title": ""}', encoding='utf-8')

    result = cmd_append(_variant(_APPEND_ARGS, file=str(bad)))

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_deliverable_file'
    assert spec.read_bytes() == _SPEC_BODY.encode()


def test_a_newline_in_persona_is_refused_and_leaves_the_spec_identical(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)
    before = spec.read_bytes()
    payload = _payload(tmp_path, persona='implementer\n## Dependencies and Sequencing')

    result = cmd_append(_variant(_APPEND_ARGS, file=str(payload)))

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_deliverable_file'
    assert 'invalid_persona' in result['message']
    assert spec.read_bytes() == before


def test_a_newline_in_a_skills_entry_is_refused_and_leaves_the_spec_identical(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)
    before = spec.read_bytes()
    payload = _payload(tmp_path, skills=['plan-marshall:ref-code-quality\n## Dependencies and Sequencing'])

    result = cmd_append(_variant(_APPEND_ARGS, file=str(payload)))

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_deliverable_file'
    assert 'invalid_skills' in result['message']
    assert spec.read_bytes() == before


def test_a_u2028_separator_in_persona_is_refused_and_leaves_the_spec_identical(plan_context, tmp_path):
    # ``str.splitlines`` breaks on U+2028 too, so a separator that is not CR/LF
    # must be refused by the same guard rather than slip into the item line.
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)
    before = spec.read_bytes()
    payload = _payload(tmp_path, persona='implementer\u2028## Dependencies and Sequencing')

    result = cmd_append(_variant(_APPEND_ARGS, file=str(payload)))

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_deliverable_file'
    assert 'invalid_persona' in result['message']
    assert spec.read_bytes() == before


def test_a_u2028_separator_in_a_skills_entry_is_refused_and_leaves_the_spec_identical(plan_context, tmp_path):
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)
    before = spec.read_bytes()
    payload = _payload(tmp_path, skills=['plan-marshall:ref-code-quality\u2028## Dependencies and Sequencing'])

    result = cmd_append(_variant(_APPEND_ARGS, file=str(payload)))

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_deliverable_file'
    assert 'invalid_skills' in result['message']
    assert spec.read_bytes() == before


def test_an_accepted_persona_and_skills_stay_on_the_item_lines(plan_context, tmp_path):
    # The guard is what makes this true: with no line separator in either value
    # the interpolation cannot open a second list block or a new heading. The
    # values differ from the pre-existing item so the assertion cannot pass on
    # the spec's own lines.
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context)
    payload = _payload(tmp_path, skills=['plan-marshall:ref-toon-format'], persona='reviewer')

    result = cmd_append(_variant(_APPEND_ARGS, file=str(payload)))

    assert result['status'] == 'success'
    text = spec.read_text(encoding='utf-8')
    assert '2. a new deliverable\n   - Skills: plan-marshall:ref-toon-format\n   - Persona: reviewer\n' in text
    assert text.count('## Dependencies and Sequencing') == 1


_MALFORMED_PAYLOADS: dict[str, dict[str, Any]] = {
    'missing_title': {'title': '', 'surface': [ADDED_PATH], 'done_when': 'x'},
    'missing_surface': {'title': 't', 'surface': [], 'done_when': 'x'},
    'missing_done_when': {'title': 't', 'surface': [ADDED_PATH], 'done_when': ''},
    'invalid_intent': {'title': 't', 'surface': [{'path': ADDED_PATH, 'intent': 'sideways'}], 'done_when': 'x'},
    'invalid_title': {'title': 'x\n## Expected Surface', 'surface': [ADDED_PATH], 'done_when': 'x'},
    'invalid_done_when': {'title': 't', 'surface': [ADDED_PATH], 'done_when': 'x\ny'},
    'invalid_skills': {'title': 't', 'surface': [ADDED_PATH], 'done_when': 'x', 'skills': None},
}


@pytest.mark.parametrize(('reason', 'payload'), sorted(_MALFORMED_PAYLOADS.items()))
def test_each_malformed_payload_shape_is_named(plan_context, tmp_path, reason, payload):
    _seed(plan_context, [_row('PLAN-01')])
    _write_spec(plan_context)
    path = tmp_path / 'payload.json'
    path.write_text(json.dumps(payload), encoding='utf-8')

    result = cmd_append(_variant(_APPEND_ARGS, file=str(path)))

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_deliverable_file'
    assert reason in result['message']


# ---------------------------------------------------------------------------
# Bulleted Done-when blocks: follow the block's own form
# ---------------------------------------------------------------------------

_TEMPLATE_BODY = f"""# PLAN-01: Fixture

## Deliverables

1. first deliverable
   - Skills: plan-marshall:ref-code-quality
   - Persona: implementer

**Done when:**

- the first clause holds
- the second clause holds

## Expected Surface

- OBSERVED: `{EXISTING_PATH}`

## Dependencies and Sequencing

- Depends on: none
"""


def test_append_to_a_template_bulleted_done_when_adds_a_bullet_after_the_last_bullet(plan_context, tmp_path):
    """A label, blank line, then bullets gains `- clause` after the last bullet, never on the label."""
    _seed(plan_context, [_row('PLAN-01')])
    spec = _write_spec(plan_context, body=_TEMPLATE_BODY)

    result = cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert result['status'] == 'success'
    assert result['deliverable_count'] == 2
    assert '- the appended clause holds at the merge head' in text
    assert text.index('- the second clause holds') < text.index('- the appended clause holds at the merge head')
    assert '**Done when:**;' not in text
    assert '**Done when:**\n\n- the first clause holds\n- the second clause holds\n' in text
    assert result['entries_added'] == [ADDED_PATH]


def test_append_to_label_plus_bullets_without_a_blank_line_adds_a_bullet(plan_context, tmp_path):
    """Label immediately followed by bullets gains a bullet; the bullets are not glued to."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _TEMPLATE_BODY.replace('**Done when:**\n\n- the first', '**Done when:**\n- the first')
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert '**Done when:**\n- the first clause holds\n- the second clause holds\n- the appended clause' in text
    assert '; the appended clause' not in text


def test_append_after_a_bullet_continuation_line_lands_after_the_continuation(plan_context, tmp_path):
    """A wrapped last bullet keeps its continuation; the new bullet follows the whole bullet."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _TEMPLATE_BODY.replace('- the second clause holds\n', '- the second clause\n  holds on every head\n')
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert 'holds on every head\n- the appended clause holds at the merge head' in text


def test_append_to_a_prose_done_when_joins_with_a_semicolon(plan_context, tmp_path):
    """Matched control: a single prose sentence is joined with ``; ``, unchanged."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _SPEC_BODY.replace('Done when: the first clause holds.', '**Done when:** the first clause holds.')
    spec = _write_spec(plan_context, body=body)

    result = cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert result['deliverable_count'] == 2
    assert '**Done when:** the first clause holds; the appended clause holds at the merge head' in text
    assert '\n- the appended clause' not in text


def test_append_to_a_heading_form_bulleted_block_adds_a_bullet(plan_context, tmp_path):
    """A heading-form block written as bullets gains a bullet after its last bullet."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _TEMPLATE_BODY.replace(
        '**Done when:**\n\n- the first clause holds\n- the second clause holds\n',
        '## Done when\n\n- the first clause holds\n- the second clause holds\n',
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert '- the second clause holds\n- the appended clause holds at the merge head' in text


def test_append_to_a_heading_form_prose_block_joins_with_a_semicolon(plan_context, tmp_path):
    """A heading-form prose block keeps the ``; `` join on its last prose line."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _TEMPLATE_BODY.replace(
        '**Done when:**\n\n- the first clause holds\n- the second clause holds\n',
        '## Done when\n\nThe first clause holds.\n',
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert 'The first clause holds; the appended clause holds at the merge head' in text


def test_append_to_a_bulleted_done_when_does_not_swallow_an_indented_heading(plan_context, tmp_path):
    """An indented heading after the bullets ends the block; the clause stays in Done-when."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _TEMPLATE_BODY.replace(
        '- the second clause holds\n\n## Expected Surface',
        '- the second clause holds\n\n  ## Expected Surface',
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert '- the second clause holds\n- the appended clause holds at the merge head\n\n  ## Expected Surface' in text
    done_section = text.split('## Expected Surface', 1)[0]
    assert 'the appended clause holds at the merge head' in done_section


def test_append_keeps_the_opening_list_indentation_after_a_nested_bullet(plan_context, tmp_path):
    """A nested bullet is content of the outer bullet; the new bullet keeps the outer indent."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _TEMPLATE_BODY.replace(
        '- the first clause holds\n- the second clause holds\n',
        '- the first clause holds\n- the second clause holds\n  - its detail\n',
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert '- the second clause holds\n  - its detail\n- the appended clause holds at the merge head\n' in text


def test_append_keeps_a_lazy_continuation_with_its_bullet(plan_context, tmp_path):
    """An unindented continuation line stays with its bullet, before the new bullet."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _TEMPLATE_BODY.replace(
        '- the second clause holds\n',
        '- the second clause holds\nholds on every head\n',
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert '- the second clause holds\nholds on every head\n- the appended clause holds at the merge head\n' in text


def test_append_keeps_an_indented_fence_with_its_existing_bullet(plan_context, tmp_path):
    """A fenced block indented under a bullet stays with that bullet; the new bullet follows it."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _TEMPLATE_BODY.replace(
        '- the first clause holds\n- the second clause holds\n',
        '- the first clause holds\n- the second clause holds\n  ```text\n  example\n  ```\n',
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert (
        '- the second clause holds\n  ```text\n  example\n  ```\n- the appended clause holds at the merge head\n'
        in text
    )


def test_append_stops_the_bulleted_walk_at_a_thematic_break(plan_context, tmp_path):
    """A thematic break right after the bullets interrupts the list; the clause lands before it."""
    _seed(plan_context, [_row('PLAN-01')])
    body = _TEMPLATE_BODY.replace(
        '- the first clause holds\n- the second clause holds\n',
        '- the first clause holds\n- the second clause holds\n---\n',
    )
    spec = _write_spec(plan_context, body=body)

    cmd_append(_args(tmp_path))

    text = spec.read_text(encoding='utf-8')
    assert '- the second clause holds\n- the appended clause holds at the merge head\n---\n' in text


def test_append_to_an_empty_done_when_heading_does_not_crash(plan_context, tmp_path):
    """A spec ending right after ``## Done when`` still appends instead of raising."""
    _seed(plan_context, [_row('PLAN-01')])
    body = (
        '# PLAN-01: Fixture\n\n'
        '## Deliverables\n\n'
        '1. first deliverable\n'
        '   - Skills: plan-marshall:ref-code-quality\n'
        '   - Persona: implementer\n\n'
        '## Expected Surface\n\n'
        f'- OBSERVED: `{EXISTING_PATH}`\n\n'
        '## Done when\n'
    )
    spec = _write_spec(plan_context, body=body)

    result = cmd_append(_args(tmp_path))

    assert result['status'] == 'success'
    text = spec.read_text(encoding='utf-8')
    assert 'the appended clause holds at the merge head' in text
