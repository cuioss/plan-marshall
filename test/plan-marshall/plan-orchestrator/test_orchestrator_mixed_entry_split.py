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
pointer stays at the origin.

The split is the ORCHESTRATOR's inline prose act — no code performs it — so the
fixture below performs the rule and these tests read the resulting shape through
``compact``, the one production reader of the origin. Each case is paired with the
unsplit control, so a detector that stopped reading the act — for example one that
graded every entry ``relocated`` — fails here instead of passing on a shape the
fixture wrote. The rule's DOCUMENTATION is pinned beside the other report-document
cases in ``test_cleanup_relocation_report.py``: those read documents and cannot be
red against a code change, so they do not belong in this module.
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

#: The settled half of the mixed entry, WITH its bold lead: the landing's own
#: narrative, which relocates VERBATIM. It names the merge commit so a reader can
#: follow it back.
SETTLED_FRAGMENT = (
    '**PLAN-01 landed and shipped** — the landing merged at be59e6a75, the row was stamped and the pair was archived.'
)

#: The owed half, with its own connective prose: a fact that appears nowhere else
#: and is still owed outside the ledger. Moving it into the verbatim history would
#: bury it.
OWED_FRAGMENT = 'Owes: the base-evidence worktree lb-179-review-quota-wait-budget-base is still on disk'

#: The mixed entry as ``epic.md`` carried it BEFORE the split. Its body is exactly
#: the two fragments and the single space between them, so a split that loses or
#: duplicates any part of the entry fails below — there is no third fragment.
ORIGINAL_ENTRY = f'- {SETTLED_FRAGMENT} {OWED_FRAGMENT}'

#: The destination heading the settled half relocates under. It carries the plan id,
#: which keeps the origin inside the detector's population.
HISTORY_HEADING = 'PLAN-01 landing residue'

#: The pointer the split leaves at the origin. It names the destination heading in
#: double quotes so `relocated_pointer_reachable` resolves it, and it still carries
#: the plan id, which is what keeps the entry inside the detector's population.
POINTER = (
    f'> ↪ Archived to history.md § "{HISTORY_HEADING}" — settled narrative moved verbatim; '
    'the owed fact is one row of owner-register.md'
)

_COMPACT_ARGS = parse_ns(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'compact', '--slug', SLUG, register=False)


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


def _split_entry(plan_context) -> None:
    """Perform the documented split on :data:`ORIGINAL_ENTRY`, in its three moves.

    This is the act the rule prescribes for the orchestrator: append the settled half
    verbatim to the end of ``history.md``, make the owed half one row of
    ``owner-register.md``, and leave a pointer at the origin.
    """
    history = _epic_dir(plan_context) / 'history.md'
    existing = history.read_text(encoding='utf-8') if history.is_file() else '# History\n\n## Preamble\n'
    history.write_text(f'{existing}\n## {HISTORY_HEADING}\n\n{SETTLED_FRAGMENT}\n', encoding='utf-8')

    register = _epic_dir(plan_context) / 'owner-register.md'
    register.write_text(
        '# Owner Register\n\n'
        'One row per fact still owed outside this epic ledger.\n\n'
        '| Fact | Owner | Source |\n'
        '|------|-------|--------|\n'
        f'| {OWED_FRAGMENT} | the operator | `epic.md` § Open Defects, relocated to '
        f'`history.md` § {HISTORY_HEADING} |\n',
        encoding='utf-8',
    )

    _write_epic(plan_context, (POINTER,))


def _epic_text(plan_context) -> str:
    return (_epic_dir(plan_context) / 'epic.md').read_text(encoding='utf-8')


def _run() -> dict:
    result: dict = cmd_compact(_COMPACT_ARGS)
    return result


# =============================================================================
# The split PARTITIONS the text, and the detector reads the result
# =============================================================================


class TestMixedEntrySplit:
    """Every case reads the origin through ``compact`` and pairs it with a control.

    The control is the same text with the split NOT performed: the two readings
    must differ, or the detector is not reading the act at all.
    """

    def _dispositions(self) -> list[str]:
        result = _run()
        assert result['status'] == 'success'
        return [row['disposition'] for row in result['relocation_candidates']]

    def test_the_whole_entry_body_is_the_two_fragments_and_reads_candidate(self, plan_context):
        # Non-vacuity guard for the partition claim rolled into the detector read:
        # if the entry carried a third fragment, a split could drop it and the
        # shape assertions below would still pass. This case is also the unsplit
        # CONTROL for every split case below: the same entry with the act NOT
        # performed reads `candidate`, so a detector that reported `relocated` for
        # both would be reading the plan id alone.
        _write_ledger(plan_context, [_row('PLAN-01', 'shipped')])
        _write_epic(plan_context, (ORIGINAL_ENTRY,))

        dispositions = self._dispositions()

        assert ORIGINAL_ENTRY[2:] == f'{SETTLED_FRAGMENT} {OWED_FRAGMENT}'
        assert dispositions == ['candidate']

    def test_the_split_entry_reads_relocated_and_the_unsplit_one_reads_candidate(self, plan_context):
        _write_ledger(plan_context, [_row('PLAN-01', 'shipped')])
        _write_epic(plan_context, (ORIGINAL_ENTRY,))
        _split_entry(plan_context)

        result = _run()

        assert [row['disposition'] for row in result['relocation_candidates']] == ['relocated']
        # The split origin's pointer must RESOLVE against the history.md the fixture
        # wrote, so the split shape is not just read as `relocated` but reachable.
        assert {row['invariant']: row['verdict'] for row in result['invariants']} == {
            'queue_spec_bidirectional': 'ok',
            'relocated_pointer_reachable': 'ok',
        }

        assert ORIGINAL_ENTRY not in _epic_text(plan_context), 'the pre-split entry is still at the origin'

        _write_epic(plan_context, (ORIGINAL_ENTRY,))

        assert self._dispositions() == ['candidate']

    def test_the_owed_fact_leaves_the_origin_the_split_created(self, plan_context):
        _write_ledger(plan_context, [_row('PLAN-01', 'shipped')])
        _write_epic(plan_context, (ORIGINAL_ENTRY,))
        _split_entry(plan_context)

        result = _run()
        rows = result['relocation_candidates']

        assert [row['disposition'] for row in rows] == ['relocated']
        assert rows[0]['plan_ids'] == 'PLAN-01'
        # The origin ITSELF is the evidence: the report's `entry` label is capped at
        # 160 characters, so an absence checked there would prove nothing beyond the
        # cap.
        assert OWED_FRAGMENT not in _epic_text(plan_context), 'the owed half is still inside the origin'
        assert result['relocation_candidate_count'] == 0

        # The control still carries the entry BODY at the origin, and it reads as a
        # candidate — so the pointer-only origin above is the split's effect.
        _write_epic(plan_context, (ORIGINAL_ENTRY,))

        unsplit = _run()['relocation_candidates']

        assert [row['disposition'] for row in unsplit] == ['candidate']
        assert unsplit[0]['entry'].startswith('**PLAN-01 landed'), 'the control origin is not carrying the entry body'
