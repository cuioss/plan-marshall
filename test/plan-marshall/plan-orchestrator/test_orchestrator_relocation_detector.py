#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the relocation-candidate detector of the ``compact`` verb.

The ledger-compaction stage relocates a settled narrative entry to the end of
``history.md``, and until the detector existed nothing measured whether a pass
delivered that: an entry whose referenced plan ids are all terminal could sit in
``epic.md`` for months with no report naming it. The detector is the read-only
half of the stage — it measures ``epic.md`` and enumerates the entries that
qualify for relocation, each with a disposition:

- ``relocated`` — the entry carries a relocation pointer.
- ``kept`` — the entry carries the orchestrator's own keep marker, with a reason
  from a closed vocabulary.
- ``candidate`` — neither: the under-delivery signal, an entry that qualified and
  was not acted on.
- ``unclassified`` — a row the detector cannot grade: a keep marker it cannot
  read through (or a readable one that contradicts the qualification), an id with
  no row, a row at an unknown status, an id left unplaced by an unreadable
  archive, or a carrier spec that is ambiguous or unreadable. Never
  ``kept``: no disposition is inferred from silence, and the row's
  ``unclassified_reason`` says which state stopped it.

Everything runs against a SCAFFOLDED FIXTURE EPIC under ``PLAN_BASE_DIR``
isolation — never a live epic tree.
"""

import argparse
import copy
from pathlib import Path
from typing import Any

import pytest
from _ledger_fixtures import write_ledger, write_legacy_status

from conftest import get_script_path, load_script_module, parse_ns, run_script

#: The orchestrator script's address, as module-level string constants so the
#: ``parse_ns`` call below stays statically resolvable.
_ORCH_BUNDLE = 'plan-marshall'
_ORCH_SKILL = 'plan-orchestrator'
_ORCH_SCRIPT = 'orchestrator.py'

SCRIPT_PATH = get_script_path(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT)

_orch = load_script_module(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'orchestrator_relocation_detector_script')

cmd_compact = _orch.cmd_compact

SLUG = 'fixture-relocation-epic'
FIXED_TIMESTAMP = '2020-01-01T00:00:00Z'

#: A settled landing record: the residue of a shipped plan, which is exactly what
#: ``cleanup`` Phase B relocates. It names one plan id and nothing else.
SETTLED_ENTRY = '- **PLAN-01 landed and shipped** — the residue this entry records.'

#: The relocation pointer ``cleanup`` leaves at an origin it relocated, naming the
#: destination heading in double quotes so the reachability invariant resolves it.
POINTER = '> ↪ Archived to history.md § "PLAN-01 residue" — the subject is closed'

_COMPACT_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'compact',
    '--slug',
    SLUG,
    register=False,
)


def _variant(base: argparse.Namespace, **overrides: Any) -> argparse.Namespace:
    """Derive a namespace from the hoisted parser-derived base."""
    derived = copy.copy(base)
    for field, value in overrides.items():
        setattr(derived, field, value)
    return derived


# =============================================================================
# Fixture builders
# =============================================================================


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


def _write_ledger(plan_context, rows: list[dict]) -> Path:
    root = _epic_dir(plan_context)
    write_ledger(
        root,
        {
            'kind': 'orchestrator',
            'title': 'Fixture Relocation Epic',
            'phase': 'orchestrating',
            'workstreams': ['WS-01'],
            'plans': rows,
            'resume_anchor': 'await nothing',
            'metadata': {},
            'created': FIXED_TIMESTAMP,
        },
    )
    return root


def _write_spec(plan_context, plan_id: str, body: str = '') -> Path:
    """Write one staged spec named ``{plan_id}-fixture.md``, carrying ``body``."""
    path = _epic_dir(plan_context) / 'plans' / f'{plan_id}-fixture.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'# {plan_id}: Fixture spec\n\n## Claim Labels\n\n- OBSERVED: a claim\n{body}', encoding='utf-8')
    return path


def _epic_md(
    *,
    open_defects: tuple[str, ...] = (),
    watches: tuple[str, ...] = (),
    omit_watches: bool = False,
    extra_sections: str = '',
) -> str:
    """A narrative-only ``epic.md`` whose two examined sections hold ``open_defects`` / ``watches``."""
    lines = [
        '# Epic: Fixture Relocation Epic',
        '',
        f'slug: {SLUG}',
        '',
        '## Vision',
        '',
        'A fixture epic exercising the relocation detector.',
        '',
        '## Open Defects',
        '',
        *open_defects,
        '',
    ]
    if not omit_watches:
        lines.extend(['## Watches', '', *watches, ''])
    if extra_sections:
        lines.append(extra_sections)
    return '\n'.join(lines) + '\n'


def _write_epic(plan_context, **kwargs) -> Path:
    path = _epic_dir(plan_context) / 'epic.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_epic_md(**kwargs), encoding='utf-8')
    return path


def _live_epic(
    plan_context,
    *,
    rows: list[dict] | None = None,
    spec_bodies: dict[str, str] | None = None,
    **epic_kwargs,
) -> Path:
    """Materialize a live epic: one spec per row, then the narrative ``epic.md``."""
    rows = rows if rows is not None else [_row('PLAN-01')]
    _write_ledger(plan_context, rows)
    bodies = spec_bodies or {}
    for row in rows:
        _write_spec(plan_context, str(row['id']), bodies.get(str(row['id']), ''))
    return _write_epic(plan_context, **epic_kwargs)


def _run() -> dict:
    result: dict = cmd_compact(_COMPACT_ARGS)
    return result


def _candidates(result: dict) -> list[dict]:
    return [dict(row) for row in result['relocation_candidates']]


def _population(result: dict, section: str) -> dict:
    rows = [row for row in result['relocation_population'] if row['section'] == section]
    assert len(rows) == 1, f'expected exactly one {section!r} population row, got {rows}'
    return dict(rows[0])


# =============================================================================
# The measurement and the scan state
# =============================================================================


class TestScanState:
    def test_a_successful_pass_reports_the_scan_as_examined(self, plan_context):
        _live_epic(plan_context, open_defects=(SETTLED_ENTRY,))

        result = _run()

        assert result['status'] == 'success'
        assert result['relocation_scan'] == 'examined'
        assert result['relocation_scan_reason'] == ''

    def test_an_absent_epic_md_reports_not_examined_with_its_reason(self, plan_context):
        _write_ledger(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01')

        result = _run()

        assert result['status'] == 'error'
        assert result['error'] == 'file_not_found'
        assert result['relocation_scan'] == 'not_examined'
        assert result['relocation_scan_reason'] == 'file_not_found'

    def test_a_closed_epic_reports_not_examined(self, plan_context):
        _live_epic(plan_context, open_defects=(SETTLED_ENTRY,))
        header = _epic_dir(plan_context) / 'status.json'
        header.write_text(header.read_text(encoding='utf-8').replace('orchestrating', 'closed'), encoding='utf-8')

        result = _run()

        assert result['error'] == 'refused_closed'
        assert result['relocation_scan'] == 'not_examined'
        assert result['relocation_scan_reason'] == 'refused_closed'

    def test_a_missing_store_tree_reports_not_examined(self, plan_context):
        result = cmd_compact(_variant(_COMPACT_ARGS, slug='absent-relocation-epic'))

        assert result['error'] == 'not_found'
        assert result['relocation_scan'] == 'not_examined'
        assert result['relocation_scan_reason'] == 'not_found'

    def test_an_invalid_slug_reports_not_examined(self):
        result = cmd_compact(_variant(_COMPACT_ARGS, slug='../evil'))

        assert result['error'] == 'invalid_slug'
        assert result['relocation_scan'] == 'not_examined'
        assert result['relocation_scan_reason'] == 'invalid_slug'

    def test_a_legacy_layout_ledger_reports_not_examined(self, plan_context):
        write_legacy_status(
            _epic_dir(plan_context),
            {
                'kind': 'orchestrator',
                'title': 'Fixture Relocation Epic',
                'phase': 'orchestrating',
                'workstreams': ['WS-01'],
                'plans': [],
                'resume_anchor': 'await nothing',
                'metadata': {},
                'created': FIXED_TIMESTAMP,
                'updated': FIXED_TIMESTAMP,
            },
        )
        _write_epic(plan_context, open_defects=(SETTLED_ENTRY,))

        result = _run()

        assert result['error'] == 'legacy_layout'
        assert result['relocation_scan'] == 'not_examined'
        assert result['relocation_scan_reason'] == 'legacy_layout'

    def test_an_undecodable_epic_md_reports_not_examined(self, plan_context):
        # An unreadable file is refused, not raised: the scan state is stamped like
        # every other refusal.
        _write_ledger(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01')
        (_epic_dir(plan_context) / 'epic.md').write_bytes(b'\xff\xfe not utf-8 \xff')

        result = _run()

        assert result['status'] == 'error'
        assert result['error'] == 'epic_unreadable'
        assert 'UTF-8' in result['message']
        assert result['relocation_scan'] == 'not_examined'
        assert result['relocation_scan_reason'] == 'epic_unreadable'

    def test_an_oserror_reading_epic_md_names_its_class_and_not_utf8(self, plan_context, monkeypatch):
        # An I/O failure is a different cause from a decode failure: naming it as a
        # UTF-8 problem hides a permission or filesystem fault behind the wrong fix.
        # The failure is injected at the read seam so the case is the same whoever the
        # test runs as — a chmod-000 file reads fine for root.
        _write_ledger(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01')
        _write_epic(plan_context)
        real_read_text = Path.read_text

        def _denied(self, *args, **kwargs):
            if self.name == 'epic.md':
                raise PermissionError(13, 'Permission denied', str(self))
            return real_read_text(self, *args, **kwargs)

        monkeypatch.setattr(Path, 'read_text', _denied)

        result = _run()

        assert result['status'] == 'error'
        assert result['error'] == 'epic_unreadable'
        assert 'PermissionError' in result['message']
        assert 'UTF-8' not in result['message']
        assert result['relocation_scan'] == 'not_examined'

    def test_epic_md_bytes_is_the_file_length(self, plan_context):
        epic_path = _live_epic(plan_context, open_defects=(SETTLED_ENTRY,))

        result = _run()

        assert result['epic_md_bytes'] == len(epic_path.read_bytes())


# =============================================================================
# The dispositions
# =============================================================================


class TestDispositions:
    def test_a_settled_landing_record_is_a_candidate(self, plan_context):
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(SETTLED_ENTRY,))

        result = _run()

        rows = _candidates(result)
        assert len(rows) == 1
        assert rows[0]['section'] == 'Open Defects'
        assert rows[0]['disposition'] == 'candidate'
        assert rows[0]['keep_reason'] == ''
        assert rows[0]['plan_ids'] == 'PLAN-01'
        assert rows[0]['line'] == 11

    def test_a_relocated_record_reports_relocated_and_compact_stays_green(self, plan_context):
        # A relocated origin keeps a pointer and nothing else: the entry body moved
        # to `history.md`, so the column-0 pointer line IS the origin entry.
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(POINTER,))
        (_epic_dir(plan_context) / 'history.md').write_text(
            '# History\n\n## PLAN-01 residue\n\nThe residue, verbatim.\n', encoding='utf-8'
        )

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['relocated']
        assert {row['invariant']: row['verdict'] for row in result['invariants']} == {
            'queue_spec_bidirectional': 'ok',
            'relocated_pointer_reachable': 'ok',
        }

    @pytest.mark.parametrize('reason', ['open_item', 'owed_outside', 'live_plan_not_carrying'])
    def test_a_keep_marker_reports_kept_with_its_reason(self, plan_context, reason):
        entry = f'{SETTLED_ENTRY}\n[keep: {reason} — the entry carries a fact that appears nowhere else]'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['kept']
        assert rows[0]['keep_reason'] == reason

    def test_a_pointer_wins_over_a_marker(self, plan_context):
        # An entry can carry BOTH — a relocated origin the orchestrator also marked.
        # The relocation is the fact the detector reports: the marker is a decision
        # not to relocate, which a pointer beside it contradicts. The test's name
        # states the ORDER it pins: the pointer wins.
        entry = f'{POINTER}\n[keep: open_item — contradictory]'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))
        (_epic_dir(plan_context) / 'history.md').write_text(
            '# History\n\n## PLAN-01 residue\n\nThe residue, verbatim.\n', encoding='utf-8'
        )

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['relocated']

    def test_the_same_marker_is_kept_when_the_ids_are_terminal(self, plan_context):
        # The matched control: the marker is only contradictory for a CARRIER-ONLY
        # qualification. With terminal ids the reason is ordinary and reads `kept`.
        entry = f'{SETTLED_ENTRY}\n[keep: live_plan_not_carrying — the successor has not absorbed it]'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['kept']
        # A terminal id still qualifies it, so the population counts it even though
        # the disposition is `kept`.
        assert _population(result, 'Open Defects')['candidates'] == 1

    def test_a_pointer_only_origin_after_a_blank_line_is_its_own_entry(self, plan_context):
        # A blank line is a POSSIBLE boundary: an unrelocated bullet above it must not
        # swallow the next origin's pointer, which would report the bullet as
        # relocated and lose the pointer's own entry entirely.
        bullet = '- **PLAN-01 settled** — nothing was moved for this one'
        pointer = '> ↪ Archived to history.md § "PLAN-02 residue" — the settled narrative'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped')],
            open_defects=(f'{bullet}\n\n{pointer}',),
        )
        (_epic_dir(plan_context) / 'history.md').write_text(
            '# History\n\n## PLAN-02 residue\n\nThe residue, verbatim.\n', encoding='utf-8'
        )

        result = _run()

        dispositions = [row['disposition'] for row in _candidates(result)]
        assert dispositions == ['candidate', 'relocated']
        assert result['relocation_candidate_count'] == 1

    def test_an_indented_marker_after_a_blank_line_belongs_to_its_entry(self, plan_context):
        # The other half of the boundary rule: an INDENTED line below a blank line is
        # still the entry's continuation, so a marker written that way is read.
        entry = f'{SETTLED_ENTRY}\n\n  [keep: owed_outside — the action remains]'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['kept']
        assert rows[0]['keep_reason'] == 'owed_outside'

    def test_a_level_one_heading_ends_the_section(self, plan_context):
        # An appendix is not a continuation of `## Open Defects`, so its bullets are
        # not that section's entries.
        appendix = '- **PLAN-02 landed and shipped** — an appendix bullet'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped')],
            open_defects=(SETTLED_ENTRY,),
            extra_sections=f'\n# Appendix\n\n{appendix}\n',
        )

        result = _run()

        rows = _candidates(result)
        assert [row['plan_ids'] for row in rows] == ['PLAN-01']
        assert _population(result, 'Open Defects')['entries_examined'] == 1


# =============================================================================
# Which entries qualify
# =============================================================================


class TestQualification:
    def test_all_referenced_plan_ids_terminal_qualifies(self, plan_context):
        entry = '- **PLAN-01 and PLAN-02 landed** — two shipped residues'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'retired')],
            open_defects=(entry,),
        )

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['candidate']

    def test_a_live_plan_whose_spec_names_the_entry_makes_it_a_candidate(self, plan_context):
        entry = '- **PLAN-02 carries this residue** — it also names PLAN-03'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-02'), _row('PLAN-03')],
            spec_bodies={'PLAN-03': '\n## Objective\n\nAbsorbs the PLAN-02 residue.\n'},
            open_defects=(entry,),
        )

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['candidate']

    def test_a_live_plan_that_does_not_name_the_entry_leaves_it_out(self, plan_context):
        # The matched negative control: the same entry shape, the same live plans,
        # and only the carrier sentence removed. A qualification that fired on both
        # would be reading the presence of a live plan id, not the carrier.
        entry = '- **PLAN-02 carries this residue** — it also names PLAN-03'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-02'), _row('PLAN-03')],
            spec_bodies={'PLAN-03': '\n## Objective\n\nAbsorbs nothing in particular.\n'},
            open_defects=(entry,),
        )

        result = _run()

        assert _candidates(result) == []
        assert _population(result, 'Open Defects')['entries_examined'] == 1
        # Placeable is not qualified: the live plan names the entry nowhere, so the
        # entry is in neither the array nor the population — the two are not the
        # same set, and this pins the difference the report documents.
        assert _population(result, 'Open Defects')['candidates'] == 0

    def test_a_longer_plan_id_in_the_carrier_spec_is_not_the_entrys_id(self, plan_context):
        # `PLAN-02` must not be "carried" by a spec that only mentions `PLAN-021`:
        # a raw substring test would read the longer id as a mention of the shorter.
        entry = '- **PLAN-02 carries this residue** — it also names PLAN-03'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-02'), _row('PLAN-03')],
            spec_bodies={'PLAN-03': '\n## Objective\n\nAbsorbs PLAN-021 and nothing else.\n'},
            open_defects=(entry,),
        )

        result = _run()

        assert _candidates(result) == []

    def test_an_entry_with_no_plan_id_is_examined_but_never_a_candidate(self, plan_context):
        _live_epic(plan_context, open_defects=('- a defect no plan owns — source: observation',))

        result = _run()

        assert _candidates(result) == []
        assert _population(result, 'Open Defects')['entries_examined'] == 1

    def test_a_nested_bullet_is_part_of_the_entry_above_it(self, plan_context):
        # Both ids are terminal, so the entry qualifies either way; what the single
        # candidate row pins is that the indented bullet was folded INTO the entry
        # rather than counted as an entry of its own.
        entry = f'{SETTLED_ENTRY}\n  - PLAN-02: a nested note naming another id'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert len(rows) == 1
        assert rows[0]['plan_ids'] == 'PLAN-01; PLAN-02'

    def test_an_entry_inside_a_fenced_block_is_not_examined(self, plan_context):
        fenced = f'```text\n{SETTLED_ENTRY}\n```'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(fenced,))

        result = _run()

        assert _candidates(result) == []
        assert _population(result, 'Open Defects')['entries_examined'] == 0


# =============================================================================
# The entries the detector cannot classify are REPORTED, never dropped
# =============================================================================


class TestUnclassifiableEntries:
    """An entry the detector cannot place is ``unclassified`` with its reason.

    ADR-019's rule is that a result the detector could not reach is reported, never
    silently out: an entry whose plan id has no row, whose row sits at an unknown
    status, or whose carrier spec cannot be read is exactly the case a silent skip
    would hide — the subject may be settled, and the pass would report nothing.
    """

    def test_an_id_with_neither_a_live_nor_an_archived_row_is_unclassified(self, plan_context):
        entry = '- **PLAN-09 settled somewhere else** — an id this ledger never held'
        _live_epic(plan_context, rows=[_row('PLAN-01')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['unclassified']
        assert rows[0]['unclassified_reason'] == 'no_row'
        assert result['relocation_unclassified_count'] == 1
        assert result['relocation_candidate_count'] == 0

    def test_a_row_at_an_unknown_status_is_status_unknown(self, plan_context):
        # The ledger vocabulary admits no row at this status, so the detector is
        # called directly with one: what is pinned is the CLASSIFICATION — an id
        # whose row exists but sits in neither set is not "no row".
        root = _epic_dir(plan_context)
        root.mkdir(parents=True, exist_ok=True)
        epic = '## Open Defects\n\n- **PLAN-02 settled** — a row nobody can grade\n'
        rows = [
            {'id': 'PLAN-01', 'slug': 'plan-01', 'workstream': 'WS-01', 'status': 'staged'},
            {'id': 'PLAN-02', 'slug': 'plan-02', 'workstream': 'WS-01', 'status': 'in-limbo'},
        ]

        candidates, population = _orch._relocation_candidates(epic, root, rows, _orch.QueueRead(state='absent'))

        assert [row['disposition'] for row in candidates] == ['unclassified']
        assert candidates[0]['unclassified_reason'] == 'status_unknown'
        assert population[0]['candidates'] == 0

    def test_an_id_the_unlisted_archive_could_hold_is_not_no_row(self, plan_context, monkeypatch):
        # An id absent from the rows the detector could read is NOT an id known to
        # have no row: with the archive unlistable the affirmative `no_row` would be
        # a fact nobody observed, so the row says which state stopped it instead.
        entry = '- **PLAN-09 settled somewhere else** — an id this run cannot rule out'
        _live_epic(plan_context, rows=[_row('PLAN-01')], open_defects=(entry,))
        monkeypatch.setattr(_orch, 'read_archived_rows', lambda root: _orch.QueueRead(state=_orch.QUEUE_UNLISTABLE))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['unclassified']
        assert rows[0]['unclassified_reason'] == 'archive_unlisted'
        assert result['relocation_archive_state'] == 'unlistable'

    def test_an_unreadable_archived_row_also_leaves_an_id_unplaced(self, plan_context, monkeypatch):
        # A PRESENT archive carrying a row that could not be read is the other half
        # of `archive_complete`: the id may be in the row nobody decoded, so it is
        # `archive_unlisted`, never the affirmative `no_row`.
        entry = '- **PLAN-09 settled somewhere else** — an id this run cannot rule out'
        _live_epic(plan_context, rows=[_row('PLAN-01')], open_defects=(entry,))
        monkeypatch.setattr(
            _orch,
            'read_archived_rows',
            lambda root: _orch.QueueRead(
                state='present', unreadable_rows=({'file': 'PLAN-09.json', 'reason': 'unreadable'},)
            ),
        )

        result = _run()

        rows = _candidates(result)
        assert [row['unclassified_reason'] for row in rows] == ['archive_unlisted']
        assert result['relocation_archive_unreadable_count'] == 1

    def test_an_ambiguous_carrier_spec_is_unclassified(self, plan_context):
        entry = '- **PLAN-02 residue** — it also names PLAN-03'
        _live_epic(plan_context, rows=[_row('PLAN-02'), _row('PLAN-03')], open_defects=(entry,))
        # A second spec file matching the same id makes the carrier signature
        # ambiguous: more than one spec could be the carrier, so none is.
        _write_spec(plan_context, 'PLAN-03')
        second = _epic_dir(plan_context) / 'plans' / 'PLAN-03-fixture-again.md'
        second.write_text('# PLAN-03: Second spec\n', encoding='utf-8')

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['unclassified']
        assert rows[0]['unclassified_reason'] == 'carrier_ambiguous'
        assert result['relocation_unclassified_count'] == 1

    def test_an_unreadable_carrier_spec_is_unclassified(self, plan_context):
        # The live successor's spec is the only thing that could carry the entry,
        # and it is not on disk: an unobserved spec is not a carrier, and it is not
        # a silent "not carried" either.
        entry = '- **PLAN-02 residue** — it also names PLAN-03'
        _write_ledger(plan_context, [_row('PLAN-02'), _row('PLAN-03')])
        _write_spec(plan_context, 'PLAN-02')
        _write_epic(plan_context, open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['unclassified']
        assert rows[0]['unclassified_reason'] == 'carrier_unreadable'
        assert result['relocation_unclassified_count'] == 1

    def test_a_keep_marker_with_an_unknown_reason_is_unclassified(self, plan_context):
        entry = f'{SETTLED_ENTRY}\n[keep: because the operator said so]'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['unclassified']
        assert rows[0]['unclassified_reason'] == 'keep_marker_unreadable'
        assert rows[0]['keep_reason'] == ''

    def test_a_carrier_only_entry_cannot_be_kept_for_an_uncarried_plan(self, plan_context):
        # The marker says the live plan has NOT absorbed it; the qualification says it
        # HAS. `kept` would hide a relocation the carrier already performed, so the
        # contradiction resolves to `unclassified`.
        entry = (
            '- **PLAN-02 carries this residue** — it also names PLAN-03\n[keep: live_plan_not_carrying — contradictory]'
        )
        _live_epic(
            plan_context,
            rows=[_row('PLAN-02'), _row('PLAN-03')],
            spec_bodies={'PLAN-03': '\n## Objective\n\nAbsorbs the PLAN-02 residue.\n'},
            open_defects=(entry,),
        )

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['unclassified']
        assert rows[0]['unclassified_reason'] == 'keep_marker_contradictory'

    def test_more_than_one_live_carrier_is_ambiguous(self, plan_context):
        # Two live plans that both name the entry carry it twice, which the detector
        # cannot grade. The branch already answered so before this plan; the case
        # exists because it had no test at all.
        entry = '- **PLAN-01 residue** — carried by PLAN-02 and PLAN-03'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01'), _row('PLAN-02'), _row('PLAN-03')],
            spec_bodies={
                'PLAN-02': '\n## Objective\n\nAbsorbs the PLAN-01 residue.\n',
                'PLAN-03': '\n## Objective\n\nAlso absorbs the PLAN-01 residue.\n',
            },
            open_defects=(entry,),
        )

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['unclassified']
        assert rows[0]['unclassified_reason'] == 'carrier_ambiguous'
        assert result['relocation_unclassified_count'] == 1

    def test_a_read_carrier_beside_an_unreadable_spec_is_unclassified(self, plan_context):
        # One spec that names the entry does not discharge a second spec nobody
        # could read: that spec could be the second carrier, so `carried` would be
        # an answer the detector cannot support.
        entry = '- **PLAN-01 residue** — it also names PLAN-02 and PLAN-03'
        _write_ledger(plan_context, [_row('PLAN-01'), _row('PLAN-02'), _row('PLAN-03')])
        _write_spec(plan_context, 'PLAN-01')
        _write_spec(plan_context, 'PLAN-02', body='\n## Objective\n\nAbsorbs the PLAN-01 residue.\n')
        _write_epic(plan_context, open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['unclassified']
        assert rows[0]['unclassified_reason'] == 'carrier_unreadable'
        assert result['relocation_unclassified_count'] == 1

    def test_no_relocated_or_unclassified_row_carries_a_keep_reason(self, plan_context):
        # `cleanup.md` says the field is empty unless the disposition is `kept`.
        # An entry carrying both a pointer and a marker, and one carrying an
        # unreadable marker, must not leak the marker's text into the report.
        relocated = f'{POINTER}\n[keep: open_item — contradictory]'
        unreadable = '- **PLAN-02 settled** — a marker nobody can read\n[keep: because]'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped')],
            open_defects=(relocated, unreadable),
        )
        (_epic_dir(plan_context) / 'history.md').write_text(
            '# History\n\n## PLAN-01 residue\n\nThe residue, verbatim.\n', encoding='utf-8'
        )

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['relocated', 'unclassified']
        assert [row['keep_reason'] for row in rows] == ['', '']


# =============================================================================
# The entry boundaries and the two quoted forms are read as written
# =============================================================================


class TestEntryBoundaries:
    def test_every_bullet_marker_and_an_ordered_item_opens_an_entry(self, plan_context):
        # The same three subjects written with the other markers `epic.md` may be
        # authored in: a marker the splitter does not know would report zero
        # entries examined, which reads exactly like a clean pass.
        entries = (
            '* **PLAN-01 landed** — a star item',
            '+ **PLAN-02 landed** — a plus item',
            '1. **PLAN-03 landed** — an ordered item',
        )
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped'), _row('PLAN-03', 'shipped')],
            open_defects=entries,
        )

        result = _run()

        assert _population(result, 'Open Defects')['entries_examined'] == 3
        assert [row['disposition'] for row in _candidates(result)] == ['candidate', 'candidate', 'candidate']

    def test_a_pointer_line_directly_after_a_bullet_leaves_that_entry_unrelocated(self, plan_context):
        # Observed on the live epic: without a blank line the pointer was absorbed
        # into the bullet above it, which then reported `relocated` with the
        # pointer's ids merged in.
        bullet = '- **PLAN-01 settled** — nothing was moved for this one'
        pointer = '> ↪ Archived to history.md § "PLAN-02 residue" — the settled narrative'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped')],
            open_defects=(f'{bullet}\n{pointer}',),
        )
        (_epic_dir(plan_context) / 'history.md').write_text(
            '# History\n\n## PLAN-02 residue\n\nThe residue, verbatim.\n', encoding='utf-8'
        )

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['candidate', 'relocated']
        assert [row['plan_ids'] for row in rows] == ['PLAN-01', 'PLAN-02']
        assert result['relocation_candidate_count'] == 1

    def test_a_pointer_or_a_marker_quoted_inside_prose_does_not_change_the_disposition(self, plan_context):
        # Both shapes are quoted MID-SENTENCE, which is how an entry discusses
        # them. A matcher reading anywhere in the text would read the quotation as
        # the orchestrator's own act.
        entry = (
            '- **PLAN-01 settled** — written as `[keep: owed_outside — why]` beside a pointer '
            '`> ↪ Archived to history.md § "PLAN-01 residue"`'
        )
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['candidate']
        assert rows[0]['keep_reason'] == ''

    def test_a_markdown_link_shaped_marker_is_not_a_keep_marker(self, plan_context):
        # `[keep: owed_outside](url)` at the start of a line is a LINK, not the
        # orchestrator's decision: the bracket that closes the label is followed
        # directly by `(`, which no marker's own closing bracket is.
        entry = f'{SETTLED_ENTRY}\n[keep: owed_outside](https://example.invalid/why)'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['candidate']
        assert rows[0]['keep_reason'] == ''

    def test_a_column_zero_marker_after_a_blank_line_belongs_to_its_entry(self, plan_context):
        # The marker is written under its bullet even when a blank line separates
        # them; reading it as a new entry dropped the decision entirely.
        entry = f'{SETTLED_ENTRY}\n\n[keep: owed_outside — the action remains]'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['kept']
        assert rows[0]['keep_reason'] == 'owed_outside'

    def test_a_quoted_line_below_a_pointer_belongs_to_the_pointer_entry(self, plan_context):
        # A multi-line blockquote is ONE origin. Its second line names a shipped
        # plan id, so opening an entry per quoted line adds a false `candidate` row
        # and inflates `entries_examined`.
        pointer = '> ↪ Archived to history.md § "PLAN-01 residue"'
        quoted = '> the owed fact now lives in owner-register.md (PLAN-02)'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped')],
            open_defects=(f'{pointer}\n{quoted}',),
        )
        (_epic_dir(plan_context) / 'history.md').write_text(
            '# History\n\n## PLAN-01 residue\n\nThe residue, verbatim.\n', encoding='utf-8'
        )

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['relocated']
        assert rows[0]['plan_ids'] == 'PLAN-01; PLAN-02'
        assert _population(result, 'Open Defects')['entries_examined'] == 1
        assert result['relocation_candidate_count'] == 0

    def test_a_bare_quote_spacer_opens_no_entry(self, plan_context):
        # A `>` spacer inside a quote is not a subject: opening an entry for it
        # counted a line that holds nothing.
        pointer = '> ↪ Archived to history.md § "PLAN-01 residue"'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped')],
            open_defects=(f'{pointer}\n>\n> the residue, verbatim',),
        )
        (_epic_dir(plan_context) / 'history.md').write_text(
            '# History\n\n## PLAN-01 residue\n\nThe residue, verbatim.\n', encoding='utf-8'
        )

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['relocated']
        assert _population(result, 'Open Defects')['entries_examined'] == 1

    def test_a_tab_led_item_opens_an_entry_of_its_own(self, plan_context):
        # CommonMark accepts a tab after the marker. A space-only pattern drops the
        # item with no row and no count.
        entry = '-\t**PLAN-01 landed and shipped** — a tab-led item'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['candidate']
        assert _population(result, 'Open Defects')['entries_examined'] == 1

    def test_a_pointer_written_as_a_list_item_is_checked_for_reachability(self, plan_context):
        # The pointer written as a list item is the same act, so a dangling one
        # must report `violated` rather than `ok`.
        pointer = '- ↪ Archived to history.md § "PLAN-01 residue the fixture never wrote"'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(pointer,))
        (_epic_dir(plan_context) / 'history.md').write_text('# History\n\n## Something else\n', encoding='utf-8')

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['relocated']
        verdicts = {row['invariant']: row['verdict'] for row in result['invariants']}
        assert verdicts['relocated_pointer_reachable'] == 'violated'

    def test_a_marker_inside_a_quoted_fence_is_an_example(self, plan_context):
        # A quoted fenced block is a FENCE, so the marker in it is an example the
        # entry quotes, not the orchestrator's decision.
        entry = f'{SETTLED_ENTRY}\n  > ~~~\n  > [keep: owed_outside — example]\n  > ~~~'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['candidate']
        assert rows[0]['keep_reason'] == ''

    def test_a_quoted_delimiter_inside_a_plain_fence_is_code(self, plan_context):
        # Inside a plain fence `> ~~~` is literal code. Reading it as a delimiter
        # would close the fence early and turn the example marker below into the
        # entry's decision — the marker after the real closing delimiter is the one
        # that counts.
        entry = (
            f'{SETTLED_ENTRY}\n'
            '  ~~~\n'
            '  > ~~~\n'
            '  > [keep: open_item — example]\n'
            '  ~~~\n'
            '[keep: owed_outside — the real marker]'
        )
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['kept']
        assert rows[0]['keep_reason'] == 'owed_outside'

    def test_a_quoted_fence_ends_where_its_quote_does(self, plan_context):
        # A quoted fence left open must not mask the heading and every entry after
        # it: the block quote, and with it the fence, ends at the next unquoted
        # non-blank line.
        first = '- **PLAN-01 settled** — residue one\n  > ~~~\n  > literal code'
        second = '- **PLAN-02 landed and shipped** — residue two'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped')],
            open_defects=(first, second),
        )

        result = _run()

        assert _population(result, 'Open Defects')['entries_examined'] == 2
        assert [row['disposition'] for row in _candidates(result)] == ['candidate', 'candidate']

    def test_a_section_that_opens_with_a_quote_still_reports_it(self, plan_context):
        # A quoted line with no entry above it opens one, so a plan id written in a
        # leading quote is reported rather than dropped without a row.
        entry = '> a quoted residue naming PLAN-01'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['candidate']
        assert _population(result, 'Open Defects')['entries_examined'] == 1

    def test_a_link_shaped_marker_with_a_trailing_bracket_is_still_a_link(self, plan_context):
        # The label's own closing bracket is followed by `(`, so the line is a link
        # however many brackets follow it — a later `]` must not be read as the
        # marker's.
        entry = f'{SETTLED_ENTRY}\n[keep: owed_outside](https://example.invalid/why) [see]'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['candidate']
        assert rows[0]['keep_reason'] == ''

    @pytest.mark.parametrize(
        ('marker_line', 'reason'),
        [
            ('[keep: open_item — see [PR](https://example.invalid/u)]', 'open_item'),
            ('[keep: owed_outside — the action remains] trailing prose', 'owed_outside'),
            ('[keep: owed_outside — see the [operator]', 'owed_outside'),
            ('  - [keep: owed_outside — the action remains]', 'owed_outside'),
            ('> [keep: owed_outside — the action remains]', 'owed_outside'),
        ],
        ids=['bracket-in-why', 'trailing-text', 'unbalanced-bracket', 'nested-bullet', 'quoted'],
    )
    def test_a_marker_written_in_a_legal_shape_is_read(self, plan_context, marker_line, reason):
        # The prose after the em dash is free text, so a why that holds a bracket, a
        # marker beside trailing prose, one in a nested bullet and one inside a quote
        # are all the orchestrator's decision — not silence.
        entry = f'{SETTLED_ENTRY}\n{marker_line}'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['kept']
        assert rows[0]['keep_reason'] == reason


# =============================================================================
# A disposition settles an entry whose ids this ledger cannot place
# =============================================================================


class TestSettledForeignId:
    """A pointer or a marker settles an entry naming an id another repository owns.

    That id has no row here and never will, so grading it before the disposition
    left the entry `unclassified/no_row` however it was settled — and the count
    could never return to zero without a manual discount.
    """

    FOREIGN = 'PLAN-V2-224'

    @classmethod
    def _entry(cls, tail: str) -> str:
        return f'- **PLAN-01 landed and shipped** — it also cites {cls.FOREIGN}\n{tail}'

    def test_a_keep_marker_clears_an_entry_naming_a_foreign_id(self, plan_context):
        entry = self._entry('[keep: owed_outside — the citation belongs to another repository]')
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['disposition'] for row in rows] == ['kept']
        assert rows[0]['keep_reason'] == 'owed_outside'
        assert result['relocation_unclassified_count'] == 0
        # The foreign id places nowhere, so the settled entry is reported but the
        # population does not count it.
        assert _population(result, 'Open Defects')['candidates'] == 0

    def test_a_pointer_clears_an_entry_naming_a_foreign_id(self, plan_context):
        # The pointer is written INSIDE the entry (an indented continuation line), so
        # it is the entry's own disposition rather than an origin of its own.
        entry = self._entry('  ↪ Archived to history.md § "PLAN-01 residue"')
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))
        (_epic_dir(plan_context) / 'history.md').write_text(
            '# History\n\n## PLAN-01 residue\n\nThe residue, verbatim.\n', encoding='utf-8'
        )

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['relocated']
        assert result['relocation_unclassified_count'] == 0

    def test_an_unsettled_entry_naming_a_foreign_id_is_still_no_row(self, plan_context):
        # The matched control: the same entry with no disposition still fails closed.
        entry = self._entry('')
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(entry,))

        result = _run()

        rows = _candidates(result)
        assert [row['unclassified_reason'] for row in rows] == ['no_row']
        assert result['relocation_unclassified_count'] == 1

    def test_an_entry_citing_only_terminal_rows_still_reads_candidate(self, plan_context):
        entry = '- **PLAN-01 and PLAN-02 landed** — two shipped residues'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped')],
            open_defects=(entry,),
        )

        result = _run()

        assert [row['disposition'] for row in _candidates(result)] == ['candidate']


# =============================================================================
# One derivation of the carried-only contradiction
# =============================================================================


class TestSharedContradictionPredicate:
    """The carried-only contradiction is derived once and read by both graders.

    The disposition and its unclassified reason must agree on the same predicate.
    Patching the one shared helper is what proves they READ it: a grader that
    re-derives the predicate inline ignores the patch and answers the other way.
    """

    def test_both_graders_read_the_one_predicate(self, monkeypatch):
        entry = f'{SETTLED_ENTRY}\n[keep: live_plan_not_carrying — the successor has not absorbed it]'

        assert _orch._marker_contradicts_qualification(entry, carried_only=True) is True
        assert _orch._disposition(entry, carried_only=True) == 'unclassified'
        assert _orch._unclassified_reason(entry, carried_only=True) == 'keep_marker_contradictory'

        monkeypatch.setattr(_orch, '_marker_contradicts_qualification', lambda text, *, carried_only: False)

        assert _orch._disposition(entry, carried_only=True) == 'kept'
        assert _orch._unclassified_reason(entry, carried_only=True) == 'keep_marker_unreadable'


# =============================================================================
# The population
# =============================================================================


class TestPopulation:
    def test_both_examined_sections_report_a_population(self, plan_context):
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped')],
            open_defects=(SETTLED_ENTRY, '- a defect no plan owns'),
            watches=('- **PLAN-01 watch** — a second settled record',),
        )

        result = _run()

        assert {row['section'] for row in result['relocation_population']} == {'Open Defects', 'Watches'}
        assert _population(result, 'Open Defects')['entries_examined'] == 2
        assert _population(result, 'Open Defects')['candidates'] == 1
        assert _population(result, 'Watches')['entries_examined'] == 1
        assert _population(result, 'Watches')['candidates'] == 1
        assert _population(result, 'Watches')['section_present'] is True

    def test_an_absent_section_reports_section_present_false(self, plan_context):
        _live_epic(plan_context, open_defects=(SETTLED_ENTRY,), omit_watches=True)

        result = _run()

        assert _population(result, 'Watches')['section_present'] is False
        assert _population(result, 'Watches')['entries_examined'] == 0
        assert _population(result, 'Open Defects')['section_present'] is True

    def test_the_archive_state_rides_beside_the_population(self, plan_context):
        _live_epic(plan_context, open_defects=(SETTLED_ENTRY,))

        result = _run()

        assert result['relocation_archive_state'] == 'absent'

    def test_an_unlistable_archive_reports_its_own_state(self, plan_context, monkeypatch):
        # The state that decides whether archived ids can rule an entry out: an
        # archive that could not be listed is NOT an empty one, and the report says
        # which it was.
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(SETTLED_ENTRY,))
        monkeypatch.setattr(_orch, 'read_archived_rows', lambda root: _orch.QueueRead(state=_orch.QUEUE_UNLISTABLE))

        result = _run()

        assert result['relocation_archive_state'] == 'unlistable'

    def test_an_unreadable_archived_row_is_counted(self, plan_context, monkeypatch):
        # One row at a time, the same fact the archive state reports in bulk: an id
        # that could not be resolved is not an id that was ruled out.
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(SETTLED_ENTRY,))
        monkeypatch.setattr(
            _orch,
            'read_archived_rows',
            lambda root: _orch.QueueRead(
                state='present', unreadable_rows=({'file': 'PLAN-09.json', 'reason': 'unreadable'},)
            ),
        )

        result = _run()

        assert result['relocation_archive_unreadable_count'] == 1

    def test_an_archived_row_is_terminal(self, plan_context):
        # An archived row lives in queue/archive/ and carries no live status at
        # all, so the detector reads the archive too rather than calling the id
        # unknown.
        _live_epic(plan_context, rows=[_row('PLAN-02')], open_defects=(SETTLED_ENTRY,))
        archive = _epic_dir(plan_context) / 'queue' / 'archive'
        archive.mkdir(parents=True, exist_ok=True)
        (archive / 'PLAN-01.json').write_text(
            '{"id": "PLAN-01", "slug": "plan-01", "workstream": "WS-01", "status": "shipped", '
            '"lane": "plan-marshall", "plan_marshall_plan_id": "", "pr": "1", "landing": '
            '"landings/PLAN-01.md", "seq": 1}',
            encoding='utf-8',
        )

        result = _run()

        assert result['relocation_archive_state'] == 'present'
        assert [row['disposition'] for row in _candidates(result)] == ['candidate']


# =============================================================================
# CLI boundary
# =============================================================================


class TestDetectorCli:
    def test_reports_the_detector_fields_through_cli(self, plan_context):
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(SETTLED_ENTRY,))
        env = {'PLAN_BASE_DIR': str(plan_context.fixture_dir)}

        result = run_script(SCRIPT_PATH, 'compact', '--slug', SLUG, env_overrides=env)

        assert result.returncode == 0
        assert 'relocation_scan: examined' in result.stdout
        assert 'epic_md_bytes:' in result.stdout
        assert 'relocation_candidates[1]' in result.stdout


# =============================================================================
# The keep-marker encoding is documented where the orchestrator writes it
# =============================================================================

_CLEANUP_DOC = Path(_orch.__file__).resolve().parent.parent / 'workflow' / 'cleanup.md'
_MODEL_DOC = (
    Path(_orch.__file__).resolve().parent.parent.parent
    / 'persona-plan-orchestrator'
    / 'standards'
    / 'orchestration-model.md'
)


class TestKeepMarkerDocumented:
    """The marker is a WRITE the orchestrator performs, so its encoding is stated.

    A detector reading a marker no document defines would be reading a private
    convention; the two documents below are where the orchestrator looks when it
    decides to keep an entry.
    """

    @pytest.mark.parametrize('document', [_CLEANUP_DOC, _MODEL_DOC], ids=['cleanup', 'orchestration-model'])
    def test_the_marker_and_its_reasons_are_stated(self, document):
        text = document.read_text(encoding='utf-8')

        assert '[keep:' in text
        for reason in _orch.KEEP_REASONS:
            assert reason in text, f'{document.name} never names the {reason!r} keep reason'

    def test_the_marker_grammar_matches_the_documented_one(self):
        # The documented form is `[keep: {reason} — {why}]`; this pins that the
        # parser accepts it rather than some other shape the prose does not show.
        entry = '- an entry\n[keep: owed_outside — the PR link appears nowhere else]'

        assert _orch._keep_reason(entry) == 'owed_outside'
