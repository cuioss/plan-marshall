#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the relocation fields the ``cleanup`` report carries.

``compact`` measures the ledger record; the ``cleanup`` report is what an operator
reads. The two halves are pinned here because a measurement nobody reports is the
same under-delivery one level up: a pass that relocated nothing and found no
candidate must read differently from a pass that never looked, and the report is
where that difference has to survive.

The script-side cases pin the two states the report copies — ``examined`` with a
population, and ``not_examined`` with the refusal that stopped it — and the
document-side cases pin that ``workflow/cleanup.md`` actually names the fields it
promises to carry.
"""

from pathlib import Path

from _ledger_fixtures import write_ledger

from conftest import load_script_module, parse_ns

_ORCH_BUNDLE = 'plan-marshall'
_ORCH_SKILL = 'plan-orchestrator'
_ORCH_SCRIPT = 'orchestrator.py'

_orch = load_script_module(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'orchestrator_cleanup_report_script')

cmd_compact = _orch.cmd_compact

SLUG = 'fixture-cleanup-report-epic'
FIXED_TIMESTAMP = '2020-01-01T00:00:00Z'

_COMPACT_ARGS = parse_ns(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'compact', '--slug', SLUG, register=False)

_CLEANUP_DOC = Path(_orch.__file__).resolve().parent.parent / 'workflow' / 'cleanup.md'

#: The field names the report must carry, each stated in the Output fence AND in
#: Step 8 — the fence is the shape, Step 8 is the obligation that produces it.
_RELOCATION_FIELDS = (
    'compaction_epic_md_bytes',
    'compaction_relocation_archive_state',
    'compaction_relocation_archive_unreadable_count',
    'compaction_relocation_candidate_count',
    'compaction_relocation_unclassified_count',
    'compaction_relocation_population',
    'compaction_relocation_candidates',
    'relocation_scan',
    'relocation_scan_reason',
)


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
            'title': 'Fixture Cleanup Report Epic',
            'phase': 'orchestrating',
            'workstreams': ['WS-01'],
            'plans': rows,
            'resume_anchor': 'await nothing',
            'metadata': {},
            'created': FIXED_TIMESTAMP,
        },
    )
    return root


def _write_spec(plan_context, plan_id: str) -> Path:
    path = _epic_dir(plan_context) / 'plans' / f'{plan_id}-fixture.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'# {plan_id}: Fixture spec\n\n## Claim Labels\n\n- OBSERVED: a claim\n', encoding='utf-8')
    return path


def _write_epic(plan_context, open_defects: tuple[str, ...] = (), watches: tuple[str, ...] = ()) -> Path:
    path = _epic_dir(plan_context) / 'epic.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '\n'.join(
            [
                '# Epic: Fixture Cleanup Report Epic',
                '',
                f'slug: {SLUG}',
                '',
                '## Vision',
                '',
                'A fixture epic exercising the cleanup report fields.',
                '',
                '## Open Defects',
                '',
                *open_defects,
                '',
                '## Watches',
                '',
                *watches,
                '',
            ]
        )
        + '\n',
        encoding='utf-8',
    )
    return path


def _live_epic(plan_context, *, rows: list[dict] | None = None, **epic_kwargs) -> Path:
    rows = rows if rows is not None else [_row('PLAN-01')]
    _write_ledger(plan_context, rows)
    for row in rows:
        _write_spec(plan_context, str(row['id']))
    return _write_epic(plan_context, **epic_kwargs)


def _run() -> dict:
    result: dict = cmd_compact(_COMPACT_ARGS)
    return result


# =============================================================================
# The two scan states the report copies
# =============================================================================


class TestScanStates:
    def test_a_zero_candidate_run_reports_examined_with_a_non_zero_population(self, plan_context):
        # Nothing qualifies (the entry names no plan id) and nothing was relocated.
        # That is a measured empty candidate set, NOT a pass that did not look —
        # the population is what tells the two apart.
        _live_epic(plan_context, open_defects=('- a defect no plan owns — source: observation',))

        result = _run()

        assert result['relocation_scan'] == 'examined'
        assert result['relocation_scan_reason'] == ''
        assert result['relocation_candidates'] == []
        assert result['relocation_candidate_count'] == 0
        population = {row['section']: row for row in result['relocation_population']}
        assert population['Open Defects']['entries_examined'] == 1
        assert population['Open Defects']['candidates'] == 0

    def test_a_run_that_could_not_read_epic_md_reports_not_examined(self, plan_context):
        _write_ledger(plan_context, [_row('PLAN-01')])
        _write_spec(plan_context, 'PLAN-01')

        result = _run()

        assert result['relocation_scan'] == 'not_examined'
        assert result['relocation_scan_reason'] == 'file_not_found'
        assert 'relocation_candidates' not in result, 'a pass that did not look must not carry a candidate list'


# =============================================================================
# The candidate count is the under-delivery signal alone
# =============================================================================


class TestCandidateCount:
    def test_only_unacted_candidates_are_counted(self, plan_context):
        kept = '- **PLAN-01 settled but owed** — the PR link appears nowhere else\n[keep: owed_outside — carried in the report only]'
        unacted = '- **PLAN-02 settled and unrelocated** — nothing names it'
        _live_epic(
            plan_context,
            rows=[_row('PLAN-01', 'shipped'), _row('PLAN-02', 'shipped')],
            open_defects=(kept,),
            watches=(unacted,),
        )

        result = _run()

        assert result['relocation_candidate_count'] == 1
        assert {row['disposition'] for row in result['relocation_candidates']} == {'kept', 'candidate'}

    def test_unclassified_rows_are_counted_apart_from_candidates(self, plan_context):
        # An unreadable marker is a DIFFERENT defect from an unperformed relocation,
        # so it is its own number: folding it into the candidate count would make a
        # marker to repair read as a relocation to perform.
        unreadable = '- **PLAN-01 settled** — a marker nobody can read\n[keep: because]'
        _live_epic(plan_context, rows=[_row('PLAN-01', 'shipped')], open_defects=(unreadable,))

        result = _run()

        assert result['relocation_candidate_count'] == 0
        assert result['relocation_unclassified_count'] == 1


# =============================================================================
# The report document names what it carries
# =============================================================================


class TestCleanupDocument:
    def _step_8(self) -> str:
        text = _CLEANUP_DOC.read_text(encoding='utf-8')
        start = text.index('### Step 8')
        return text[start : text.index('### Step 9', start)]

    def _output_fence(self) -> str:
        text = _CLEANUP_DOC.read_text(encoding='utf-8')
        start = text.index('## Output')
        fence_start = text.index('```toon', start)
        return text[fence_start : text.index('```', fence_start + len('```toon'))]

    def test_the_output_block_names_every_relocation_field(self):
        fence = self._output_fence()

        for field in _RELOCATION_FIELDS:
            assert field in fence, f'the cleanup Output block never names {field!r}'

    def test_step_8_carries_the_detector_output(self):
        step = self._step_8()

        for field in _RELOCATION_FIELDS:
            assert field in step, f'cleanup Step 8 never names {field!r}'

    def test_step_8_states_the_examined_versus_not_examined_rule(self):
        step = self._step_8()

        assert 'examined' in step
        assert 'not_examined' in step
        # The two states must be stated as a rule, not left to a reader's guess.
        assert 'population' in step
