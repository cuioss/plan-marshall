#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the split of a mixed ``epic.md`` entry.

Some entries mix a settled landing narrative with a fact that is still owed
OUTSIDE the ledger — an operator action, a tree on disk, a promise to another
repository. Relocating such an entry wholesale would move the only record of the
owed fact into the verbatim history, where nobody watching for owed work reads it;
keeping it whole leaves settled narrative in the forward-facing file. The rule is
therefore to SPLIT it: the settled narrative relocates verbatim to the end of
``history.md``, the owed fact becomes one row of ``owner-register.md``, and a
pointer stays at the origin. No text is lost.

These tests pin the RESULT shape the rule prescribes, and that the detector reads
that result as ``relocated`` rather than as an unrelocated candidate.
"""

from pathlib import Path

from _ledger_fixtures import write_ledger

from conftest import load_script_module, parse_ns

_ORCH_BUNDLE = 'plan-marshall'
_ORCH_SKILL = 'plan-orchestrator'
_ORCH_SCRIPT = 'orchestrator.py'

_orch = load_script_module(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'orchestrator_mixed_entry_split_script')

cmd_compact = _orch.cmd_compact

SLUG = 'fixture-mixed-entry-epic'
FIXED_TIMESTAMP = '2020-01-01T00:00:00Z'

#: The settled half of the mixed entry: the landing's own narrative, which relocates
#: VERBATIM. It names the merge commit so a reader can follow it back.
SETTLED_NARRATIVE = 'The landing merged at be59e6a75, the row was stamped and the pair was archived.'

#: The owed half: a fact that appears nowhere else and is still owed outside the
#: ledger. Moving it into the verbatim history would bury it.
OWED_FACT = 'the base-evidence worktree lb-179-review-quota-wait-budget-base is still on disk'

#: The pointer the split leaves at the origin. It names the destination heading in
#: double quotes so `relocated_pointer_reachable` resolves it, and it still carries
#: the plan id, which is what keeps the entry inside the detector's population.
POINTER = (
    '> ↪ Archived to history.md § "PLAN-01 landing residue" — settled narrative moved verbatim; '
    'the owed fact is one row of owner-register.md'
)

_COMPACT_ARGS = parse_ns(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'compact', '--slug', SLUG, register=False)

_SKILL_DIR = Path(_orch.__file__).resolve().parent.parent
_CLEANUP_DOC = _SKILL_DIR / 'workflow' / 'cleanup.md'
_MODEL_DOC = _SKILL_DIR.parent / 'persona-plan-orchestrator' / 'standards' / 'orchestration-model.md'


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
            'title': 'Fixture Mixed Entry Epic',
            'phase': 'orchestrating',
            'workstreams': ['WS-01'],
            'plans': rows,
            'resume_anchor': 'await nothing',
            'metadata': {},
            'created': FIXED_TIMESTAMP,
        },
    )
    path = root / 'plans' / 'PLAN-01-fixture.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('# PLAN-01: Fixture spec\n\n## Claim Labels\n\n- OBSERVED: a claim\n', encoding='utf-8')
    return root


def _write_epic(plan_context, open_defects: tuple[str, ...]) -> Path:
    path = _epic_dir(plan_context) / 'epic.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '\n'.join(
            [
                '# Epic: Fixture Mixed Entry Epic',
                '',
                f'slug: {SLUG}',
                '',
                '## Vision',
                '',
                'A fixture epic exercising the mixed-entry split.',
                '',
                '## Open Defects',
                '',
                *open_defects,
                '',
                '## Watches',
                '',
                '',
            ]
        )
        + '\n',
        encoding='utf-8',
    )
    return path


def _write_history(plan_context) -> Path:
    """``history.md`` as the split leaves it: the settled narrative verbatim, appended."""
    path = _epic_dir(plan_context) / 'history.md'
    path.write_text(
        f'# History\n\nThe verbatim record of this epic.\n\n## PLAN-01 landing residue\n\n{SETTLED_NARRATIVE}\n',
        encoding='utf-8',
    )
    return path


def _write_register(plan_context) -> Path:
    """``owner-register.md`` as the split leaves it: ONE row carrying the owed fact."""
    path = _epic_dir(plan_context) / 'owner-register.md'
    path.write_text(
        '# Owner Register\n\n'
        'One row per fact still owed outside this epic ledger.\n\n'
        '| Fact | Owner | Source |\n'
        '|------|-------|--------|\n'
        f'| {OWED_FACT} | the operator | `epic.md` § Open Defects, relocated to `history.md` § PLAN-01 landing residue |\n',
        encoding='utf-8',
    )
    return path


def _register_rows(text: str) -> list[str]:
    """The table's BODY rows — the header and its separator are not rows."""
    rows = [line for line in text.split('\n') if line.strip().startswith('|')]
    return rows[2:]


def _run() -> dict:
    result: dict = cmd_compact(_COMPACT_ARGS)
    return result


# =============================================================================
# The split's result shape
# =============================================================================


class TestMixedEntrySplit:
    def test_a_split_entry_is_relocated_and_compact_stays_green(self, plan_context):
        _write_ledger(plan_context, [_row('PLAN-01', 'shipped')])
        _write_epic(plan_context, (POINTER,))
        _write_history(plan_context)
        _write_register(plan_context)

        result = _run()

        assert [row['disposition'] for row in result['relocation_candidates']] == ['relocated']
        assert {row['invariant']: row['verdict'] for row in result['invariants']} == {
            'queue_spec_bidirectional': 'ok',
            'relocated_pointer_reachable': 'ok',
        }

    def test_no_text_is_lost_across_the_two_destinations(self, plan_context):
        _write_ledger(plan_context, [_row('PLAN-01', 'shipped')])
        _write_epic(plan_context, (POINTER,))
        _write_history(plan_context)
        _write_register(plan_context)

        _run()

        history = (_epic_dir(plan_context) / 'history.md').read_text(encoding='utf-8')
        register = (_epic_dir(plan_context) / 'owner-register.md').read_text(encoding='utf-8')

        assert SETTLED_NARRATIVE in history, 'the settled half did not relocate verbatim'
        assert OWED_FACT in register, 'the owed fact did not land in the register'
        assert len(_register_rows(register)) == 1, 'the owed fact must be exactly ONE register row'

    def test_the_unsplit_entry_is_the_under_delivery_signal(self, plan_context):
        # The matched negative control: the same entry with the split NOT performed
        # reads as a candidate. A detector that reported `relocated` for both would
        # be reading the plan id alone, not the act.
        unsplit = f'- **PLAN-01 landed and shipped** — {SETTLED_NARRATIVE} The owed part: {OWED_FACT}.'
        _write_ledger(plan_context, [_row('PLAN-01', 'shipped')])
        _write_epic(plan_context, (unsplit,))

        result = _run()

        assert [row['disposition'] for row in result['relocation_candidates']] == ['candidate']


# =============================================================================
# The rule is stated where the orchestrator performs it
# =============================================================================


class TestSplitRuleDocumented:
    def _cleanup_step_8(self) -> str:
        text = _CLEANUP_DOC.read_text(encoding='utf-8')
        start = text.index('### Step 8')
        return text[start : text.index('### Step 9', start)]

    def _layout_section(self) -> str:
        text = _MODEL_DOC.read_text(encoding='utf-8')
        start = text.index('## Directory Layout')
        return text[start : text.index('### Shared ledger worktree', start)]

    def _compaction_section(self) -> str:
        text = _MODEL_DOC.read_text(encoding='utf-8')
        start = text.index('### Ledger-Compaction Stage')
        return text[start : text.index('## Handle-Open Contract', start)]

    def test_cleanup_step_8_states_the_split(self):
        step = self._cleanup_step_8()

        assert 'owner-register.md' in step
        assert 'split' in step.lower()

    def test_the_compaction_stage_states_the_split(self):
        section = self._compaction_section()

        assert 'owner-register.md' in section
        assert 'split' in section.lower()

    def test_the_register_is_registered_in_the_layout(self):
        layout = self._layout_section()

        assert 'owner-register.md' in layout
