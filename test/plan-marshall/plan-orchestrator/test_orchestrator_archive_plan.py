#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the plan-level archive: ``archive-plan``, its readers, and the follow-ups.

The epic ledger keeps its LIVE surface flat — ``queue/`` and ``plans/`` are
listed non-recursively — so a terminal plan's row and spec are relocated into
``queue/archive/`` and ``plans/archive/`` once its landing is reconciled. This
module pins the whole contract of that move. The failing evidence is the
base-tree run recorded in the PR body — the module was authored alongside the
implementation, so nothing here claims a ``test-first`` order:

- the per-landing form moves the row and its spec together, and ``--dry-run``
  moves nothing while reporting exactly what the apply then moves;
- a pair is never split (``half_archived``);
- a live status is never touched;
- a sweep refuses a row it must not strand (``shipped_unstamped``,
  ``landing_message_pending``) and still moves its siblings;
- a charter moves in the call that empties its workstream, and not before;
- a second run is a no-op, and an existing archive file is never overwritten;
- ``--restore`` puts the pair back and the invariants hold;
- the readers stay correct: no silently re-staged archived id or slug, no
  regressed ``seq``, ``plan_archived`` for a mutation, and the duplicate-work
  read still sees an archived spec;
- the view and the summary carry the archived count;
- ``compact`` resolves a ``history.md`` pointer and still resolves a
  ``settled.md`` one;
- ``restart-check`` reads its worktree signal from the STORE checkout, never the
  session's primary one, and reports an unreadable store checkout as
  ``indeterminate``;
- ``handle-open``'s analysis leaf is its own read-only document.
"""

import argparse
import copy
import json
from pathlib import Path
from typing import Any

from _ledger_fixtures import read_rows, write_ledger

from conftest import MARKETPLACE_ROOT, load_script_module, parse_ns

_BUNDLE = 'plan-marshall'
_SKILL = 'plan-orchestrator'
_SCRIPT = 'orchestrator.py'

_orch = load_script_module(_BUNDLE, _SKILL, _SCRIPT, 'orchestrator_archive_plan_script')

cmd_archive_plan = _orch.cmd_archive_plan
cmd_queue = _orch.cmd_queue
cmd_resume_summary = _orch.cmd_resume_summary
cmd_regenerate_view = _orch.cmd_regenerate_view
cmd_compact = _orch.cmd_compact
cmd_cleanup_restart_check = _orch.cmd_cleanup_restart_check
cmd_corpus_enumerate = _orch.cmd_corpus_enumerate
cmd_corpus_cross_check = _orch.cmd_corpus_cross_check
READY = _orch.READY
NOT_READY = _orch.NOT_READY
INDETERMINATE = _orch.READINESS_INDETERMINATE

_WORKFLOW_DIR = MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / _SKILL / 'workflow'
_STANDARDS_DIR = MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / _SKILL / 'standards'

FIXED_TIMESTAMP = '2020-01-01T00:00:00Z'

#: A declared surface entry that exists in this repository, so a fixture spec's
#: ``## Expected Surface`` resolves declarative through the shared reader.
_SURFACE_PATH = 'marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py'

_BASE_SLUG = 'archive-plan-epic'


def _variant(base: argparse.Namespace, **overrides: Any) -> argparse.Namespace:
    """A namespace derived from a hoisted parser-derived base (parser defaults kept)."""
    derived = copy.copy(base)
    for field, value in overrides.items():
        setattr(derived, field, value)
    return derived


_ARCHIVE_PLAN_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'archive-plan', '--slug', _BASE_SLUG, register=False)
_QUEUE_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'queue', '--slug', _BASE_SLUG, register=False)
_RESUME_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'resume-summary', '--slug', _BASE_SLUG, register=False)
_VIEW_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'regenerate-view', '--slug', _BASE_SLUG, register=False)
_COMPACT_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'compact', '--slug', _BASE_SLUG, register=False)
_RESTART_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'cleanup', 'restart-check', '--slug', _BASE_SLUG, register=False)
_ENUMERATE_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'corpus', 'enumerate', '--slug', _BASE_SLUG, register=False)
_CROSS_CHECK_ARGS = parse_ns(_BUNDLE, _SKILL, _SCRIPT, 'corpus', 'cross-check', '--slug', _BASE_SLUG, register=False)


def _epic_dir(plan_context, slug: str) -> Path:
    base: Path = Path(plan_context.fixture_dir)
    return base / 'orchestrator' / slug


def _plan(
    plan_id: str,
    *,
    status: str = 'shipped',
    workstream: str = 'WS-01',
    slug: str | None = None,
    pr: str = '#1',
    landing: str | None = None,
    lane: str = 'plan-marshall',
) -> dict[str, Any]:
    """One seeded queue row, stamped enough for a shipped row to be archivable."""
    return {
        'id': plan_id,
        'slug': slug if slug is not None else plan_id.lower(),
        'workstream': workstream,
        'status': status,
        'lane': lane,
        'plan_marshall_plan_id': '',
        'pr': pr,
        'landing': landing if landing is not None else f'landings/{plan_id}.md',
    }


def _seed(plan_context, slug: str, plans: list[dict[str, Any]], *, charters: tuple[str, ...] = ('WS-01',)) -> Path:
    """Materialise an epic ledger, one spec per row, and the named charters."""
    epic = _epic_dir(plan_context, slug)
    write_ledger(
        epic,
        {
            'kind': 'orchestrator',
            'title': slug,
            'phase': 'orchestrating',
            'workstreams': list(charters),
            'plans': plans,
            'resume_anchor': 'fixture',
            'metadata': {},
            'created': FIXED_TIMESTAMP,
        },
    )
    plans_dir = epic / 'plans'
    plans_dir.mkdir(parents=True, exist_ok=True)
    for plan in plans:
        body = [
            f'# {plan["id"]}: Fixture',
            '',
            '## Objective',
            '',
            'Fixture objective.',
            '',
            '## Claim Labels',
            '',
            '- OBSERVED: a claim — read at `a.py` § `f`',
            '',
            '## Expected Surface',
            '',
            f'- OBSERVED: `{_SURFACE_PATH}`',
        ]
        (plans_dir / f'{plan["id"]}-{plan["slug"]}.md').write_text('\n'.join(body) + '\n', encoding='utf-8')
    workstreams = epic / 'workstreams'
    workstreams.mkdir(parents=True, exist_ok=True)
    for workstream in charters:
        (workstreams / f'{workstream}-charter.md').write_text(f'# {workstream}\n\nfixture charter\n', encoding='utf-8')
    (epic / 'epic.md').write_text('# Fixture epic\n\n## Vision\n\nfixture\n', encoding='utf-8')
    return epic


def _archive(slug: str, **overrides: Any) -> dict[str, Any]:
    result: dict[str, Any] = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, **overrides))
    return result


def _moved(result: dict[str, Any]) -> set[tuple[str, str]]:
    return {(entry['kind'], Path(entry['source']).name) for entry in result['moved']}


# =============================================================================
# The per-landing form
# =============================================================================


class TestPerPlanForm:
    def test_should_move_the_row_and_its_spec_together(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])

        result = _archive('epic', plan_id='PLAN-01')

        assert result['status'] == 'success'
        assert result['mode'] == 'plan'
        assert result['dry_run'] is False
        assert not (epic / 'queue' / 'PLAN-01.json').exists()
        assert (epic / 'queue' / 'archive' / 'PLAN-01.json').is_file()
        assert not (epic / 'plans' / 'PLAN-01-plan-01.md').exists()
        assert (epic / 'plans' / 'archive' / 'PLAN-01-plan-01.md').is_file()

    def test_dry_run_moves_nothing_and_reports_exactly_what_the_apply_moves(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])

        preview = _archive('epic', plan_id='PLAN-01', dry_run=True)

        assert preview['dry_run'] is True
        assert (epic / 'queue' / 'PLAN-01.json').is_file()
        assert (epic / 'plans' / 'PLAN-01-plan-01.md').is_file()
        assert not (epic / 'queue' / 'archive').exists()

        applied = _archive('epic', plan_id='PLAN-01')

        assert _moved(preview) == _moved(applied)
        assert {entry['destination'] for entry in preview['moved']} == {
            entry['destination'] for entry in applied['moved']
        }


# =============================================================================
# The pair invariant
# =============================================================================


class TestPairInvariant:
    def test_refuses_an_ambiguous_spec_rather_than_guessing(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        # A second spec matching the same prefix: the pair cannot be resolved.
        (epic / 'plans' / 'PLAN-01-a.md').write_text('# PLAN-01: other\n', encoding='utf-8')

        result = _archive('epic', plan_id='PLAN-01')

        assert [row['reason'] for row in result['skipped']] == ['ambiguous_spec']
        assert (epic / 'queue' / 'PLAN-01.json').is_file()

    def test_refuses_a_closed_epic(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        header = json.loads((epic / 'status.json').read_text(encoding='utf-8'))
        header['phase'] = 'closed'
        (epic / 'status.json').write_text(json.dumps(header), encoding='utf-8')

        result = _archive('epic', plan_id='PLAN-01')

        assert result['status'] == 'error'
        assert result['error'] == 'refused_closed'
        assert (epic / 'queue' / 'PLAN-01.json').is_file()

    def test_refuses_a_row_whose_spec_is_absent(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        (epic / 'plans' / 'PLAN-01-plan-01.md').unlink()

        result = _archive('epic', plan_id='PLAN-01')

        assert result['skipped'][0]['reason'] == 'half_archived'
        assert (epic / 'queue' / 'PLAN-01.json').is_file()

    def test_refuses_a_live_row_whose_spec_is_already_archived(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        archived_dir = epic / 'plans' / 'archive'
        archived_dir.mkdir(parents=True)
        (epic / 'plans' / 'PLAN-01-plan-01.md').replace(archived_dir / 'PLAN-01-plan-01.md')

        result = _archive('epic', plan_id='PLAN-01')

        assert result['skipped'][0]['reason'] == 'half_archived'
        assert (epic / 'queue' / 'PLAN-01.json').is_file()


# =============================================================================
# Live rows are never touched
# =============================================================================


class TestLiveRowsStay:
    def test_a_staged_running_and_parked_row_and_its_spec_stay(self, plan_context):
        epic = _seed(
            plan_context,
            'epic',
            [
                _plan('PLAN-01', status='staged', pr='', landing=''),
                _plan('PLAN-02', status='running', pr='', landing=''),
                _plan('PLAN-03', status='parked', pr='', landing=''),
                _plan('PLAN-04'),
            ],
        )

        result = _archive('epic', sweep=True, apply=True)

        moved = {entry['plan'] for entry in result['moved'] if entry.get('plan')}
        assert moved == {'PLAN-04'}
        for plan_id in ('PLAN-01', 'PLAN-02', 'PLAN-03'):
            assert (epic / 'queue' / f'{plan_id}.json').is_file()
        stayed = {entry['plan'] for entry in result['stayed_live']}
        assert stayed == {'PLAN-01', 'PLAN-02', 'PLAN-03'}

    def test_an_unknown_status_stays_live_and_is_named(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01', status='mystery')])

        result = _archive('epic', sweep=True, apply=True)

        assert (epic / 'queue' / 'PLAN-01.json').is_file()
        assert result['stayed_live'] == [{'plan': 'PLAN-01', 'status': 'mystery'}]

    def test_the_per_plan_form_refuses_a_live_row(self, plan_context):
        # The per-plan form names one plan directly, so the status guard must run
        # on THAT arm too — otherwise a running plan's spec can be moved out from
        # under it and the verb's headline promise is false.
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01', status='running', pr='', landing='')])

        result = _archive('epic', plan_id='PLAN-01')

        assert result['moved'] == []
        assert [row['reason'] for row in result['skipped']] == ['live_row']
        assert (epic / 'queue' / 'PLAN-01.json').is_file()
        assert (epic / 'plans' / 'PLAN-01-plan-01.md').is_file()

    def test_a_bare_sweep_is_a_dry_run(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])

        result = _archive('epic', sweep=True)

        assert result['dry_run'] is True
        assert result['moved'][0]['outcome'] == 'would_move'
        assert (epic / 'queue' / 'PLAN-01.json').is_file()

    def test_an_out_of_grammar_plan_id_is_refused_not_crashed(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01')])

        result = _archive('epic', plan_id='plan-01')

        assert result['status'] == 'error'
        assert result['error'] == 'invalid_plan_id'

    def test_dry_run_beside_a_sweep_is_refused(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01')])

        result = _archive('epic', sweep=True, apply=True, dry_run=True)

        assert result['status'] == 'error'
        assert result['error'] == 'wrong_parameters'

    def test_an_unreadable_inbox_refuses_the_move(self, plan_context, monkeypatch):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        monkeypatch.setattr(
            _orch,
            'cmd_inbox_list',
            lambda _args: {'status': 'error', 'error': 'not_found', 'message': 'inbox tree absent'},
        )

        result = _archive('epic', plan_id='PLAN-01')

        assert [row['reason'] for row in result['skipped']] == ['inbox_unreadable']
        assert (epic / 'queue' / 'PLAN-01.json').is_file()


# =============================================================================
# The sweep's refusals
# =============================================================================


class TestSweepRefusals:
    def test_refuses_an_unstamped_shipped_row_and_still_moves_its_sibling(self, plan_context):
        epic = _seed(
            plan_context,
            'epic',
            [_plan('PLAN-01', pr=''), _plan('PLAN-02')],
        )

        result = _archive('epic', sweep=True, apply=True)

        assert [row['reason'] for row in result['skipped']] == ['shipped_unstamped']
        assert (epic / 'queue' / 'PLAN-01.json').is_file()
        assert (epic / 'queue' / 'archive' / 'PLAN-02.json').is_file()

    def test_refuses_a_row_with_a_queued_landing_message(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01'), _plan('PLAN-02')])
        inbox = epic / 'inbox'
        inbox.mkdir(parents=True)
        (inbox / 'PLAN-01-001.md').write_text(
            'envelope_version=1\n'
            'sender_type=plan\n'
            'sender_id=PLAN-01\n'
            'epic=epic\n'
            'kind=landing\n'
            f'created={FIXED_TIMESTAMP}\n'
            '\n'
            'a landing still waiting for its drain\n',
            encoding='utf-8',
        )

        result = _archive('epic', sweep=True, apply=True)

        assert [row['reason'] for row in result['skipped']] == ['landing_message_pending']
        assert (epic / 'queue' / 'PLAN-01.json').is_file()
        assert (epic / 'queue' / 'archive' / 'PLAN-02.json').is_file()


# =============================================================================
# The charter move
# =============================================================================


class TestCharterMove:
    def test_charter_moves_in_the_call_that_empties_its_workstream(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01', workstream='WS-01')], charters=('WS-01',))

        result = _archive('epic', plan_id='PLAN-01')

        assert ('charter', 'WS-01-charter.md') in _moved(result)
        assert not (epic / 'workstreams' / 'WS-01-charter.md').exists()
        assert (epic / 'workstreams' / 'archive' / 'WS-01-charter.md').is_file()

    def test_charter_stays_while_a_live_row_remains(self, plan_context):
        epic = _seed(
            plan_context,
            'epic',
            [_plan('PLAN-01', workstream='WS-01'), _plan('PLAN-02', status='staged', workstream='WS-01')],
            charters=('WS-01',),
        )

        result = _archive('epic', plan_id='PLAN-01')

        assert ('charter', 'WS-01-charter.md') not in _moved(result)
        assert (epic / 'workstreams' / 'WS-01-charter.md').is_file()

    def test_a_workstream_that_never_had_a_row_keeps_its_charter(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01', workstream='WS-01')], charters=('WS-02',))

        result = _archive('epic', sweep=True, apply=True)

        assert ('charter', 'WS-02-charter.md') not in _moved(result)
        assert (epic / 'workstreams' / 'WS-02-charter.md').is_file()


# =============================================================================
# Idempotence and conflicts
# =============================================================================


class TestIdempotenceAndConflicts:
    def test_a_second_run_is_a_no_op(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01')])

        first = _archive('epic', plan_id='PLAN-01')
        second = _archive('epic', plan_id='PLAN-01')

        assert first['status'] == 'success'
        assert second['status'] == 'success'
        assert second['moved'] == []
        assert second['already_archived'] == [{'plan': 'PLAN-01', 'reason': 'already_archived'}]

    def test_a_second_sweep_moves_nothing(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01')])

        _archive('epic', sweep=True, apply=True)
        second = _archive('epic', sweep=True, apply=True)

        assert second['moved'] == []

    def test_an_existing_archive_file_is_never_overwritten(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        archive = epic / 'queue' / 'archive'
        archive.mkdir(parents=True)
        (archive / 'PLAN-01.json').write_text('{"id": "PLAN-01", "sentinel": true}\n', encoding='utf-8')

        result = _archive('epic', plan_id='PLAN-01')

        assert result['skipped'][0]['reason'] == 'archive_conflict'
        assert 'sentinel' in (archive / 'PLAN-01.json').read_text(encoding='utf-8')
        assert (epic / 'queue' / 'PLAN-01.json').is_file()


# =============================================================================
# Restore, and the invariants after a move
# =============================================================================


class TestRestore:
    def test_restore_puts_the_pair_back(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01'), _plan('PLAN-02', status='staged')])
        _archive('epic', plan_id='PLAN-01')

        result = _archive('epic', restore=True, plan_id='PLAN-01')

        assert result['status'] == 'success'
        assert result['mode'] == 'restore'
        assert (epic / 'queue' / 'PLAN-01.json').is_file()
        assert (epic / 'plans' / 'PLAN-01-plan-01.md').is_file()
        assert not (epic / 'queue' / 'archive' / 'PLAN-01.json').exists()
        assert not (epic / 'plans' / 'archive' / 'PLAN-01-plan-01.md').exists()
        enumerate_result = cmd_corpus_enumerate(_variant(_ENUMERATE_ARGS, slug='epic'))
        assert enumerate_result['rows_without_spec'] == []
        assert enumerate_result['specs_without_row'] == []

    def test_restore_refuses_an_unreadable_archived_row_before_moving_anything(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        _archive('epic', plan_id='PLAN-01')
        archived_row = epic / 'queue' / 'archive' / 'PLAN-01.json'
        archived_row.write_text('not json at all\n', encoding='utf-8')

        result = _archive('epic', restore=True, plan_id='PLAN-01')

        assert [row['reason'] for row in result['skipped']] == ['row_unreadable']
        assert not (epic / 'queue' / 'PLAN-01.json').exists()
        assert (epic / 'plans' / 'archive' / 'PLAN-01-plan-01.md').is_file()

    def test_a_repeat_call_finishes_a_charter_move_the_first_left_behind(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        _archive('epic', plan_id='PLAN-01')
        # Simulate the interrupted call: the pair moved, the charter did not.
        (epic / 'workstreams' / 'archive' / 'WS-01-charter.md').replace(epic / 'workstreams' / 'WS-01-charter.md')

        again = _archive('epic', plan_id='PLAN-01')

        assert again['already_archived'] == [{'plan': 'PLAN-01', 'reason': 'already_archived'}]
        assert [entry['kind'] for entry in again['moved']] == ['charter']
        assert (epic / 'workstreams' / 'archive' / 'WS-01-charter.md').is_file()

    def test_restore_repairs_an_interrupted_half_move(self, plan_context):
        # The forward move puts the spec before the row; an interruption leaves a
        # live row with an archived spec, which the archive verb refuses forever.
        # `--restore` is the sanctioned repair, so it must move that one side back.
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        archived_dir = epic / 'plans' / 'archive'
        archived_dir.mkdir(parents=True)
        (epic / 'plans' / 'PLAN-01-plan-01.md').replace(archived_dir / 'PLAN-01-plan-01.md')

        result = _archive('epic', restore=True, plan_id='PLAN-01')

        assert result['status'] == 'success'
        assert [row['outcome'] for row in result['moved']] == ['repaired']
        assert (epic / 'plans' / 'PLAN-01-plan-01.md').is_file()
        assert not (archived_dir / 'PLAN-01-plan-01.md').exists()
        assert (epic / 'queue' / 'PLAN-01.json').is_file()

    def test_the_invariants_hold_after_a_move(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01'), _plan('PLAN-02', status='staged')])
        _archive('epic', plan_id='PLAN-01')

        enumerate_result = cmd_corpus_enumerate(_variant(_ENUMERATE_ARGS, slug='epic'))

        assert enumerate_result['rows_without_spec'] == []
        assert enumerate_result['specs_without_row'] == []
        assert {row['id'] for row in read_rows(epic)} == {'PLAN-02'}
        compact = cmd_compact(_variant(_COMPACT_ARGS, slug='epic'))
        verdicts = {row['invariant']: row['verdict'] for row in compact['invariants']}
        assert verdicts['queue_spec_bidirectional'] == 'ok'


# =============================================================================
# The readers stay correct
# =============================================================================


class TestReaders:
    def test_add_row_of_an_archived_id_is_refused(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01')])
        _archive('epic', plan_id='PLAN-01')

        result = cmd_queue(
            _variant(
                _QUEUE_ARGS,
                slug='epic',
                add_row='PLAN-01',
                slug_value='new-one',
                workstream='WS-01',
                status='staged',
                lane=None,
            )
        )

        assert result['status'] == 'error'
        assert result['error'] == 'plan_id_archived'
        assert '--restore' in result['message']

    def test_add_row_of_an_archived_slug_is_refused(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01')])
        _archive('epic', plan_id='PLAN-01')

        result = cmd_queue(
            _variant(
                _QUEUE_ARGS,
                slug='epic',
                add_row='PLAN-09',
                slug_value='plan-01',
                workstream='WS-01',
                status='staged',
                lane=None,
            )
        )

        assert result['status'] == 'error'
        assert result['error'] == 'plan_slug_archived'

    def test_seq_stays_above_the_archived_maximum(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01')])
        # The archived row carries seq 41, well above the single live row.
        archive = epic / 'queue' / 'archive'
        archive.mkdir(parents=True)
        archived_row = {**_plan('PLAN-40'), 'seq': 41}
        (archive / 'PLAN-40.json').write_text(json.dumps(archived_row), encoding='utf-8')

        result = cmd_queue(
            _variant(
                _QUEUE_ARGS,
                slug='epic',
                add_row='PLAN-77',
                slug_value='plan-77',
                workstream='WS-01',
                status='staged',
                lane=None,
            )
        )

        assert result['status'] == 'success'
        assert result['row']['seq'] == 42

    def test_set_row_of_an_archived_row_answers_plan_archived(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01')])
        _archive('epic', plan_id='PLAN-01')

        result = cmd_queue(
            _variant(_QUEUE_ARGS, slug='epic', set_row='PLAN-01', field='pr', value='#9', transition=None, status=None)
        )

        assert result['status'] == 'error'
        assert result['error'] == 'plan_archived'
        assert 'archive' in result['archived_path']

    def test_transition_of_an_archived_row_answers_plan_archived(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01')])
        _archive('epic', plan_id='PLAN-01')

        result = cmd_queue(
            _variant(
                _QUEUE_ARGS, slug='epic', transition='PLAN-01', status='retired', set_row=None, field=None, value=None
            )
        )

        assert result['status'] == 'error'
        assert result['error'] == 'plan_archived'

    def test_the_duplicate_work_read_sees_an_archived_spec(self, plan_context):
        epic = _seed(plan_context, 'epic', [_plan('PLAN-01'), _plan('PLAN-02', status='staged')])
        _archive('epic', plan_id='PLAN-01')

        result = cmd_corpus_cross_check(_variant(_CROSS_CHECK_ARGS, slug='epic'))

        assert result['archived_specs_total'] == 1
        candidates = {row['candidate'] for row in result['file_overlap_matches']}
        assert 'plans/archive/PLAN-01-plan-01.md' in candidates
        assert (epic / 'plans' / 'archive' / 'PLAN-01-plan-01.md').is_file()


# =============================================================================
# The view and the summary carry the archived count
# =============================================================================


class TestArchivedCount:
    def test_the_report_reconciles_per_directory_and_in_its_population(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01'), _plan('PLAN-02', status='staged')])

        result = _archive('epic', plan_id='PLAN-01')

        for row in result['directories']:
            assert row['moved'] + row['skipped'] + row['stayed_live'] == row['population'], row
        population = result['population']
        # Counts are asserted against THIS fixture, never against each other: one
        # plan's pair is one moved plan and two moved files.
        assert population['plans_moved'] == 1
        assert population['files_moved'] == 2
        assert population['plans_skipped'] == 0
        assert population['stayed_live'] == 0
        assert population['plans_reported'] == (
            population['plans_moved'] + population['plans_skipped'] + population['stayed_live']
        )
        assert population['archived_rows_before'] == 0
        assert population['archived_rows_after'] == 1
        assert population['archived_specs_after'] == 1

    def test_the_summary_and_the_view_carry_the_archived_population(self, plan_context):
        _seed(plan_context, 'epic', [_plan('PLAN-01'), _plan('PLAN-02', status='staged')])
        archived = _archive('epic', plan_id='PLAN-01')
        # The verb regenerates the view itself, so the move and the view it
        # describes land together.
        assert archived['view_written'] is True

        summary = cmd_resume_summary(_variant(_RESUME_ARGS, slug='epic'))
        assert '**Archived**: 1 rows in queue/archive/' in summary['summary']
        assert '1 files in plans/archive/' in summary['summary']

        again = cmd_regenerate_view(_variant(_VIEW_ARGS, slug='epic'))
        assert again['written'] is False
        view = (Path(plan_context.fixture_dir) / 'orchestrator' / 'epic' / 'queue-view.md').read_text(encoding='utf-8')
        assert '**Archived**: 1 rows in queue/archive/' in view


# =============================================================================
# compact resolves a history.md pointer
# =============================================================================


class TestCompactPointerTargets:
    def _write_epic(self, plan_context, slug: str, body: str) -> Path:
        epic = _seed(plan_context, slug, [_plan('PLAN-01', status='staged', pr='', landing='')])
        (epic / 'epic.md').write_text(body, encoding='utf-8')
        return epic

    def test_a_history_pointer_resolves_against_a_history_heading(self, plan_context):
        epic = self._write_epic(
            plan_context,
            'epic',
            '# Epic\n\n## Decisions\n\n> ↪ Archived to history.md § "Old Subject" — settled\n',
        )
        (epic / 'history.md').write_text('# History\n\n## Old Subject\n\nbody\n', encoding='utf-8')

        result = cmd_compact(_variant(_COMPACT_ARGS, slug='epic'))

        verdicts = {row['invariant']: row['verdict'] for row in result['invariants']}
        assert verdicts['relocated_pointer_reachable'] == 'ok'

    def test_a_missing_history_heading_is_violated(self, plan_context):
        epic = self._write_epic(
            plan_context,
            'epic',
            '# Epic\n\n## Decisions\n\n> ↪ Archived to history.md § "Gone" — settled\n',
        )
        (epic / 'history.md').write_text('# History\n\n## Something Else\n', encoding='utf-8')

        result = cmd_compact(_variant(_COMPACT_ARGS, slug='epic'))

        verdicts = {row['invariant']: row['verdict'] for row in result['invariants']}
        assert verdicts['relocated_pointer_reachable'] == 'violated'

    def test_a_settled_pointer_still_resolves(self, plan_context):
        epic = self._write_epic(
            plan_context,
            'epic',
            '# Epic\n\n## Decisions\n\n> ↪ Relocated to `settled.md` § "Legacy" — settled\n',
        )
        (epic / 'settled.md').write_text('# Settled\n\n## Legacy\n\nbody\n', encoding='utf-8')

        result = cmd_compact(_variant(_COMPACT_ARGS, slug='epic'))

        verdicts = {row['invariant']: row['verdict'] for row in result['invariants']}
        assert verdicts['relocated_pointer_reachable'] == 'ok'


# =============================================================================
# restart-check reads the STORE checkout
# =============================================================================


class TestRestartCheckStoreCheckout:
    def test_reads_the_worktree_signal_from_the_store_checkout(self, plan_context, tmp_path, monkeypatch):
        _seed(plan_context, 'epic', [_plan('PLAN-01', status='staged', pr='', landing='')])
        ledger_checkout = tmp_path / 'ledger-checkout'
        ledger_checkout.mkdir()
        seen: list[Any] = []

        def _read(operation: str, *, directory=None):
            seen.append(directory)
            if operation == 'head-sha':
                return 'abc1234', ''
            return ' M orchestrator/epic/queue/PLAN-01.json', ''

        monkeypatch.setattr(_orch, '_git_read', _read)
        monkeypatch.setattr(_orch, 'get_orchestrator_store_root', lambda: ledger_checkout / 'orchestrator')

        result = cmd_cleanup_restart_check(_variant(_RESTART_ARGS, slug='epic'))

        row = next(row for row in result['signals'] if row['signal'] == 'worktree')
        assert seen and all(directory == ledger_checkout for directory in seen)
        assert row['verdict'] == NOT_READY
        assert str(ledger_checkout) in row['population']

    def test_an_unreadable_store_checkout_is_indeterminate(self, plan_context, tmp_path, monkeypatch):
        _seed(plan_context, 'epic', [_plan('PLAN-01', status='staged', pr='', landing='')])
        missing = tmp_path / 'absent-checkout'
        monkeypatch.setattr(_orch, 'get_orchestrator_store_root', lambda: missing / 'orchestrator')

        result = cmd_cleanup_restart_check(_variant(_RESTART_ARGS, slug='epic'))

        row = next(row for row in result['signals'] if row['signal'] == 'worktree')
        assert row['verdict'] == INDETERMINATE


# =============================================================================
# handle-open's analysis leaf is its own read-only document
# =============================================================================


class TestHandleOpenLeafSplit:
    def test_the_leaf_document_exists_and_carries_no_write_step(self):
        leaf = _STANDARDS_DIR / 'handle-open-leaf.md'
        assert leaf.is_file(), 'the handle-open analysis leaf has no document of its own'
        text = leaf.read_text(encoding='utf-8')
        # The claim is about EXECUTABLE instructions the leaf could receive, not
        # about backticks: a fenced block or a runnable executor invocation is a
        # write step; naming a verb in order to prohibit it is the opposite.
        assert '```' not in text, 'the leaf document carries a fenced command block'
        assert 'execute-script.py' not in text, 'the leaf document carries a runnable executor command'
        for forbidden in ('`Write`', '`Edit`'):
            assert forbidden not in text, f'the leaf document carries a file-tool write step: {forbidden}'
        assert 'manage-status' in text, 'the leaf document does not state the ledger-write prohibition'

    def test_the_verb_document_points_to_the_leaf(self):
        verb = (_WORKFLOW_DIR / 'handle-open.md').read_text(encoding='utf-8')
        assert 'standards/handle-open-leaf.md' in verb, 'the verb document never names the leaf document'


class TestCondenseLeafSplit:
    def test_the_leaf_document_exists_and_carries_no_write_step(self):
        leaf = _STANDARDS_DIR / 'condense-leaf.md'
        assert leaf.is_file(), 'the condense analysis leaf has no document of its own'
        text = leaf.read_text(encoding='utf-8')
        assert '```' not in text, 'the leaf document carries a fenced command block'
        assert 'execute-script.py' not in text, 'the leaf document carries a runnable executor command'
        for forbidden in ('`Write`', '`Edit`'):
            assert forbidden not in text, f'the leaf document carries a file-tool write step: {forbidden}'
        assert 'manage-status' in text, 'the leaf document does not state the ledger-write prohibition'

    def test_the_dispatch_names_the_leaf_document_and_not_the_verb_document(self):
        verb = (_WORKFLOW_DIR / 'condense.md').read_text(encoding='utf-8')
        assert 'plan-marshall:plan-orchestrator/standards/condense-leaf.md' in verb, (
            'the condense dispatch does not pass the leaf document as --workflow'
        )
        assert '--workflow plan-marshall:plan-orchestrator/workflow/condense.md' not in verb, (
            'the condense dispatch still hands the read-only leaf the verb document'
        )

    def test_both_leaf_documents_declare_the_dispatch_target_contract(self):
        for name in ('handle-open-leaf.md', 'condense-leaf.md'):
            text = (_STANDARDS_DIR / name).read_text(encoding='utf-8')
            assert text.startswith('---\n'), f'{name} carries no frontmatter'
            assert 'implements: plan-marshall:extension-api/standards/ext-point-execution-context-workflow' in text, (
                f'{name} does not declare the execution-context workflow ext-point'
            )
            assert 'status: success | error' in text, f'{name} states no status return field'
            assert 'display_detail:' in text, f'{name} states no display_detail return field'


# =============================================================================
# archive-plan and ledger correctness minors
# =============================================================================


class TestArchivePlanCorrectnessMinors:
    def test_a_dry_run_sweep_previews_the_charter_move_the_apply_makes(self, plan_context):
        """The preview computes the charter against the live set the APPLY would leave."""
        slug = 'archive-plan-minors-dry-charter'
        _seed(plan_context, slug, [_plan('PLAN-01'), _plan('PLAN-02')])

        preview = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, sweep=True))
        preview_charters = [row for row in preview['moved'] if row['kind'] == 'charter']
        assert preview_charters, 'the dry run under-reported the charter move the apply makes'
        assert [row['outcome'] for row in preview_charters] == ['would_move']

        applied = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, sweep=True, apply=True))
        applied_charters = [row for row in applied['moved'] if row['kind'] == 'charter']
        assert [row['outcome'] for row in applied_charters] == ['moved']
        assert [row['destination'] for row in preview_charters] == [row['destination'] for row in applied_charters]

    def test_a_failed_spec_rollback_is_reported_rather_than_called_returned(self, plan_context, monkeypatch):
        """A rollback that itself fails is a half state, not a clean return."""
        slug = 'archive-plan-minors-rollback'
        _seed(plan_context, slug, [_plan('PLAN-01')])
        calls = {'count': 0}

        def _move(source, destination):
            calls['count'] += 1
            if calls['count'] == 1:
                Path(destination).parent.mkdir(parents=True, exist_ok=True)
                Path(source).rename(destination)  # the spec move succeeds
                return False
            raise OSError('row move denied')

        monkeypatch.setattr(_orch, '_move_ledger_file', _move)

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, plan_id='PLAN-01'))

        assert [row['reason'] for row in result['skipped']] == ['move_failed']
        detail = result['skipped'][0]['detail']
        assert 'rollback ALSO failed' in detail, detail
        assert 'the spec was returned' not in detail

    def test_a_row_move_conflict_whose_rollback_fails_is_reported(self, plan_context, monkeypatch):
        """The conflict rollback is checked; a raise must not become an uncaught crash."""
        slug = 'archive-plan-minors-conflict-rollback'
        _seed(plan_context, slug, [_plan('PLAN-01')])
        calls = {'count': 0}

        def _move(source, destination):
            calls['count'] += 1
            if calls['count'] == 1:
                Path(destination).parent.mkdir(parents=True, exist_ok=True)
                Path(source).rename(destination)  # the spec move succeeds
                return False
            if calls['count'] == 2:
                return 'archive_conflict'  # the row move conflicts
            raise OSError('rollback denied')

        monkeypatch.setattr(_orch, '_move_ledger_file', _move)

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, plan_id='PLAN-01'))

        assert [row['reason'] for row in result['skipped']] == ['archive_conflict']
        assert 'spec rollback ALSO failed' in result['skipped'][0]['detail']

    def test_a_restore_that_raises_is_reported_as_a_half_state(self, plan_context, monkeypatch):
        """A restore failure between its moves is reported, never an uncaught crash."""
        slug = 'archive-plan-minors-restore-crash'
        _seed(plan_context, slug, [_plan('PLAN-01')])

        def _boom(root, plan_id):
            raise OSError('restore denied')

        monkeypatch.setattr(_orch, '_restore_one_plan', _boom)

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, restore=True, plan_id='PLAN-01'))

        assert [row['reason'] for row in result['skipped']] == ['move_failed']
        assert 'half-restored' in result['skipped'][0]['detail']

    def test_mutate_row_takes_the_queue_guard_archive_plan_holds(self, plan_context, monkeypatch):
        """A transition/set-row excludes the archive on the SAME queue guard."""
        slug = 'archive-plan-minors-queue-guard'
        epic = _seed(plan_context, slug, [_plan('PLAN-01')])
        ledger = load_script_module(
            'plan-marshall', 'manage-status', '_orchestrator_ledger.py', 'archive_plan_minors_ledger'
        )
        seen: list[Path] = []
        real_guard = ledger.held_guard

        def _spy(path):
            seen.append(Path(path))
            return real_guard(path)

        monkeypatch.setattr(ledger, 'held_guard', _spy)

        outcome = ledger.mutate_row(epic, 'PLAN-01', lambda row: {**row, 'pr': '#2'})

        assert 'result' in outcome, outcome
        assert seen == [epic / ledger.QUEUE_GUARD_FILE], 'mutate_row did not take the archive-plan queue guard'

    def test_a_repeat_call_does_not_move_the_charter_over_an_unreadable_row(self, plan_context):
        """The already-archived retry applies the same unreadable-row guard."""
        slug = 'archive-plan-minors-retry-guard'
        epic = _seed(plan_context, slug, [])
        archived = epic / 'queue' / 'archive'
        archived.mkdir(parents=True, exist_ok=True)
        (archived / 'PLAN-01.json').write_text(json.dumps(_plan('PLAN-01')), encoding='utf-8')
        archived_plans = epic / 'plans' / 'archive'
        archived_plans.mkdir(parents=True, exist_ok=True)
        (archived_plans / 'PLAN-01-plan-01.md').write_text('# PLAN-01\n', encoding='utf-8')
        (epic / 'queue' / 'PLAN-02.json').write_text('{not json', encoding='utf-8')

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, plan_id='PLAN-01'))

        assert result['status'] == 'success', result
        assert [row['reason'] for row in result['already_archived']] == ['already_archived']
        assert (epic / 'workstreams' / 'WS-01-charter.md').exists(), 'the charter moved over a row nobody could read'
        assert not (epic / 'workstreams' / 'archive' / 'WS-01-charter.md').exists()

    def test_a_row_moved_inside_the_guard_is_reported_archived_not_resurrected(self, plan_context, monkeypatch):
        """The existence check runs INSIDE the guard, so a moved row is never rebuilt."""
        slug = 'archive-plan-minors-resurrection'
        epic = _seed(plan_context, slug, [_plan('PLAN-01')])
        ledger = load_script_module(
            'plan-marshall', 'manage-status', '_orchestrator_ledger.py', 'archive_plan_minors_ledger_race'
        )
        live = epic / 'queue' / 'PLAN-01.json'
        archived = epic / 'queue' / 'archive'
        archived.mkdir(parents=True, exist_ok=True)
        real_guard = ledger.held_guard

        def _racer(path):
            class _Guard:
                def __enter__(self):
                    self._ctx = real_guard(path)
                    self._ctx.__enter__()
                    if live.exists():
                        live.rename(archived / 'PLAN-01.json')
                    return self

                def __exit__(self, *exc):
                    return self._ctx.__exit__(*exc)

            return _Guard()

        monkeypatch.setattr(ledger, 'held_guard', _racer)

        outcome = ledger.mutate_row(epic, 'PLAN-01', lambda row: {**row, 'pr': '#2'})

        assert 'archived' in outcome, outcome
        assert not live.exists(), 'the stale pre-guard row was written back at the live path'

    def test_a_dry_run_sweep_previews_no_charter_over_an_unreadable_row(self, plan_context):
        """The deferred preview keeps the unreadable-row guard the apply applies."""
        slug = 'archive-plan-minors-preview-guard'
        epic = _seed(plan_context, slug, [_plan('PLAN-01')])
        (epic / 'queue' / 'PLAN-02.json').write_text('{not json', encoding='utf-8')

        preview = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, sweep=True))

        assert [row for row in preview['moved'] if row['kind'] == 'charter'] == []

    def test_a_refused_rollback_is_named_not_reported_as_returned(self, plan_context, monkeypatch):
        """A rollback refused by an occupied destination is a half state, not a clean return."""
        slug = 'archive-plan-minors-rollback-refused'
        _seed(plan_context, slug, [_plan('PLAN-01')])
        calls = {'count': 0}

        def _move(source, destination):
            calls['count'] += 1
            if calls['count'] == 1:
                Path(destination).parent.mkdir(parents=True, exist_ok=True)
                Path(source).rename(destination)
                return False
            if calls['count'] == 2:
                return 'archive_conflict'
            return 'archive_conflict'

        monkeypatch.setattr(_orch, '_move_ledger_file', _move)

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, plan_id='PLAN-01'))

        assert [row['reason'] for row in result['skipped']] == ['archive_conflict']
        assert 'spec rollback was refused' in result['skipped'][0]['detail']
        spec_moves = [row for row in result['moved'] if row['kind'] == 'spec']
        assert len(spec_moves) == 1, result['moved']
        assert result['population']['files_moved'] == 1

    def test_the_charter_retry_takes_the_queue_guard(self, plan_context, monkeypatch):
        """The already-archived retry decides membership under the queue guard."""
        slug = 'archive-plan-minors-retry-guard-queue'
        epic = _seed(plan_context, slug, [])
        archived = epic / 'queue' / 'archive'
        archived.mkdir(parents=True, exist_ok=True)
        (archived / 'PLAN-01.json').write_text(json.dumps(_plan('PLAN-01')), encoding='utf-8')
        archived_plans = epic / 'plans' / 'archive'
        archived_plans.mkdir(parents=True, exist_ok=True)
        (archived_plans / 'PLAN-01-plan-01.md').write_text('# PLAN-01\n', encoding='utf-8')
        seen: list[Path] = []
        real_guard = _orch.held_guard

        def _spy(path):
            seen.append(Path(path))
            return real_guard(path)

        monkeypatch.setattr(_orch, 'held_guard', _spy)

        cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, plan_id='PLAN-01'))

        assert epic / _orch.QUEUE_GUARD_FILE in seen, 'the charter retry did not take the queue guard'

    def test_a_charter_move_failure_on_restore_keeps_the_completed_moves(self, plan_context, monkeypatch):
        """A charter failure after both pair moves is reported and the moves are kept."""
        slug = 'archive-plan-minors-restore-charter'
        epic = _seed(plan_context, slug, [])
        archived = epic / 'queue' / 'archive'
        archived.mkdir(parents=True, exist_ok=True)
        (archived / 'PLAN-01.json').write_text(json.dumps(_plan('PLAN-01')), encoding='utf-8')
        archived_plans = epic / 'plans' / 'archive'
        archived_plans.mkdir(parents=True, exist_ok=True)
        (archived_plans / 'PLAN-01-plan-01.md').write_text('# PLAN-01\n', encoding='utf-8')
        charters = epic / 'workstreams' / 'archive'
        charters.mkdir(parents=True, exist_ok=True)
        (charters / 'WS-01-charter.md').write_text('# WS-01\n', encoding='utf-8')
        (epic / 'workstreams' / 'WS-01-charter.md').unlink()
        calls = {'count': 0}

        def _move(source, destination):
            calls['count'] += 1
            if calls['count'] <= 2:
                Path(destination).parent.mkdir(parents=True, exist_ok=True)
                Path(source).rename(destination)
                return False
            raise OSError('charter restore denied')

        monkeypatch.setattr(_orch, '_move_ledger_file', _move)

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, restore=True, plan_id='PLAN-01'))

        assert [row['kind'] for row in result['moved']] == ['spec', 'row', 'charter'], result['moved']
        assert result['population']['files_moved'] == 2
        assert [row['reason'] for row in result['skipped']] == ['move_failed']
        assert 'charter remains archived' in result['skipped'][0]['detail']

    def test_a_failed_charter_move_is_counted_as_skipped(self):
        """A charter row that did not move is never counted as moved."""
        rows = _orch._archive_directory_report(
            [
                {
                    'kind': 'charter',
                    'plan': '',
                    'workstream': 'WS-01',
                    'outcome': _orch.ARCHIVE_SKIP_MOVE_FAILED,
                    'detail': 'boom',
                }
            ],
            [],
            [],
        )

        charter_row = next(row for row in rows if row['directory'].endswith('workstreams/archive'))
        assert charter_row['moved'] == 0
        assert charter_row['skipped'] == 1

    def test_a_restore_failure_keeps_the_completed_spec_move(self, plan_context, monkeypatch):
        """A row-move failure after the spec move reports both, and counts the move."""
        slug = 'archive-plan-minors-restore-partial'
        epic = _seed(plan_context, slug, [])
        archived = epic / 'queue' / 'archive'
        archived.mkdir(parents=True, exist_ok=True)
        (archived / 'PLAN-01.json').write_text(json.dumps(_plan('PLAN-01')), encoding='utf-8')
        archived_plans = epic / 'plans' / 'archive'
        archived_plans.mkdir(parents=True, exist_ok=True)
        (archived_plans / 'PLAN-01-plan-01.md').write_text('# PLAN-01\n', encoding='utf-8')
        calls = {'count': 0}

        def _move(source, destination):
            calls['count'] += 1
            if calls['count'] == 1:
                Path(destination).parent.mkdir(parents=True, exist_ok=True)
                Path(source).rename(destination)
                return False
            raise OSError('row restore denied')

        monkeypatch.setattr(_orch, '_move_ledger_file', _move)

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, restore=True, plan_id='PLAN-01'))

        restored = [row for row in result['moved'] if row['kind'] == 'spec']
        assert len(restored) == 1, result['moved']
        assert restored[0]['outcome'] == 'restored'
        assert result['population']['files_moved'] == 1
        assert [row['reason'] for row in result['skipped']] == ['move_failed']
        assert 'the spec was restored' in result['skipped'][0]['detail']

    def test_a_raising_spec_rollback_on_restore_is_reported_not_raised(self, plan_context, monkeypatch):
        """The restore-side conflict rollback runs in a handler: a raising rollback
        must be refused in the report, never propagated over the half state."""
        slug = 'archive-plan-minors-restore-rollback-raise'
        epic = _seed(plan_context, slug, [])
        archived = epic / 'queue' / 'archive'
        archived.mkdir(parents=True, exist_ok=True)
        (archived / 'PLAN-01.json').write_text(json.dumps(_plan('PLAN-01')), encoding='utf-8')
        archived_plans = epic / 'plans' / 'archive'
        archived_plans.mkdir(parents=True, exist_ok=True)
        (archived_plans / 'PLAN-01-plan-01.md').write_text('# PLAN-01\n', encoding='utf-8')
        calls = {'count': 0}

        def _move(source, destination):
            calls['count'] += 1
            if calls['count'] == 1:
                Path(destination).parent.mkdir(parents=True, exist_ok=True)
                Path(source).rename(destination)
                return False
            if calls['count'] == 2:
                return 'archive_conflict'
            raise OSError('rollback denied')

        monkeypatch.setattr(_orch, '_move_ledger_file', _move)

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, restore=True, plan_id='PLAN-01'))

        assert [row['reason'] for row in result['skipped']] == ['move_failed'], result['skipped']
        assert 'rollback raised OSError' in result['skipped'][0]['detail']
        spec_moves = [row for row in result['moved'] if row['kind'] == 'spec']
        assert len(spec_moves) == 1, 'the completed spec move was dropped from the report'
        assert result['population']['files_moved'] == 1

    def test_a_refused_spec_rollback_on_restore_keeps_the_completed_move(self, plan_context, monkeypatch):
        """A refused rollback leaves the same half state a raising one does.

        The spec IS live either way, so the report keeps the completed move on both
        paths; returning an empty list here undercounted ``files_moved``.
        """
        slug = 'archive-plan-minors-restore-rollback-refused'
        epic = _seed(plan_context, slug, [])
        archived = epic / 'queue' / 'archive'
        archived.mkdir(parents=True, exist_ok=True)
        (archived / 'PLAN-01.json').write_text(json.dumps(_plan('PLAN-01')), encoding='utf-8')
        archived_plans = epic / 'plans' / 'archive'
        archived_plans.mkdir(parents=True, exist_ok=True)
        (archived_plans / 'PLAN-01-plan-01.md').write_text('# PLAN-01\n', encoding='utf-8')
        calls = {'count': 0}

        def _move(source, destination):
            calls['count'] += 1
            if calls['count'] == 1:
                Path(destination).parent.mkdir(parents=True, exist_ok=True)
                Path(source).rename(destination)
                return False
            return 'archive_conflict'

        monkeypatch.setattr(_orch, '_move_ledger_file', _move)

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, restore=True, plan_id='PLAN-01'))

        spec_moves = [row for row in result['moved'] if row['kind'] == 'spec']
        assert len(spec_moves) == 1, 'the completed spec move was dropped from the report'
        assert result['population']['files_moved'] == 1
        assert [row['reason'] for row in result['skipped']] == ['archive_conflict']
        assert 'spec rollback was refused' in result['skipped'][0]['detail']

    def test_a_successful_spec_rollback_on_restore_reports_no_move(self, plan_context, monkeypatch):
        """A rollback that puts the spec back leaves nothing moved, so nothing is counted."""
        slug = 'archive-plan-minors-restore-rollback-returned'
        epic = _seed(plan_context, slug, [])
        archived = epic / 'queue' / 'archive'
        archived.mkdir(parents=True, exist_ok=True)
        (archived / 'PLAN-01.json').write_text(json.dumps(_plan('PLAN-01')), encoding='utf-8')
        archived_plans = epic / 'plans' / 'archive'
        archived_plans.mkdir(parents=True, exist_ok=True)
        (archived_plans / 'PLAN-01-plan-01.md').write_text('# PLAN-01\n', encoding='utf-8')
        calls = {'count': 0}

        def _move(source, destination):
            calls['count'] += 1
            if calls['count'] == 2:
                return 'archive_conflict'
            Path(destination).parent.mkdir(parents=True, exist_ok=True)
            Path(source).rename(destination)
            return False

        monkeypatch.setattr(_orch, '_move_ledger_file', _move)

        result = cmd_archive_plan(_variant(_ARCHIVE_PLAN_ARGS, slug=slug, restore=True, plan_id='PLAN-01'))

        assert result['moved'] == [], 'a returned spec was still reported as moved'
        assert result['population']['files_moved'] == 0
        assert [row['reason'] for row in result['skipped']] == ['archive_conflict']
        assert 'the spec was returned' in result['skipped'][0]['detail']

    def test_the_refusal_lists_name_every_archive_refusal(self):
        """The skill names every refusal the script can emit, derived from its constants."""
        expected = {
            value for name, value in vars(_orch).items() if name.startswith('ARCHIVE_SKIP_') and isinstance(value, str)
        }
        # `row_unreadable` is emitted as a literal at several sites rather than
        # through an ARCHIVE_SKIP_ constant, so the constant sweep cannot see it.
        expected.add('row_unreadable')
        assert expected, 'no ARCHIVE_SKIP_* constants were found — the sweep would be vacuous'
        skill = (_STANDARDS_DIR.parent / 'SKILL.md').read_text(encoding='utf-8')
        for code in sorted(expected):
            assert code in skill, f'the plan-orchestrator skill does not name {code}'
        for name in ('cleanup.md', 'handle-open.md', 'decompose.md', 'analyze.md'):
            text = (_WORKFLOW_DIR / name).read_text(encoding='utf-8')
            for code in ('ambiguous_spec', 'archive_unlistable', 'move_failed', 'row_unreadable', 'already_live'):
                assert code in text, f'{name} does not name the {code} refusal'
        condense = (_WORKFLOW_DIR / 'condense.md').read_text(encoding='utf-8')
        for code in ('ambiguous_spec', 'archive_unlistable', 'move_failed', 'row_unreadable'):
            assert code in condense, f'condense.md does not name the {code} refusal'
