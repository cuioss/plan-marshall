# SPDX-License-Identifier: FSL-1.1-ALv2
"""The re-fire trail: a re-fired step always logs its ``Executing step`` line.

The defect this module pins: the dispatcher's resumable re-entry check (Step 3
item 1) DECIDES whether a step runs, and its RE-FIRE branches said only
"dispatch as fresh run". Read as a jump to the dispatch, that leaves the step's
``Executing step`` line — emitted by item 2, which comes after item 1 — never
written, so a step closed over a red build was indistinguishable in the log from
one that ran: the incident that produced this work logged ``Completed
(outcome=done)`` for ``finalize-step-simplify`` and ``pre-push-quality-gate`` one
second apart, in the same second a build ended in BUILD FAILURE, and the
re-fired steps logged no ``Executing step`` line at all.

The contract is asserted per BRANCH, not per phrase: every continuation that
dispatches — RE-FIRE and RETRY, whatever words follow the label — must state in
its own statement that it continues at item 2. A branch is bounded by the next
branch, so a neighbouring branch's obligation can never satisfy it, and the
predicate does not depend on how a branch describes the dispatch.
"""

from __future__ import annotations

from pathlib import Path

from conftest import MARKETPLACE_ROOT

_SKILL = Path(MARKETPLACE_ROOT) / 'plan-marshall' / 'skills' / 'phase-6-finalize' / 'SKILL.md'

#: The item-1 re-entry block: every per-step decision lives between these two
#: markers, and item 2 is the step-start emitter the block must point at.
_REENTRY_START = '1. Resumable re-entry check:'
_REENTRY_END = '2. Log step start:'

#: The line prefixes that open a branch inside the re-entry block.
_BRANCH_PREFIXES = ('- IF ', '- `barrier_action', '- `status:')

#: The two continuation labels that dispatch a step.
_DISPATCH_CONTINUATIONS = ('RE-FIRE', 'RETRY')

#: The obligation every dispatching continuation must carry.
_STEP_START = 'item 2'


def _skill_lines() -> list[str]:
    text: str = _SKILL.read_text(encoding='utf-8')
    return text.splitlines()


def _reentry_block(lines: list[str]) -> list[str]:
    start = next(index for index, line in enumerate(lines) if _REENTRY_START in line)
    end = next(index for index, line in enumerate(lines) if index > start and _REENTRY_END in line)
    return lines[start:end]


def _branches(block: list[str]) -> list[str]:
    """Group the block into one statement per branch, continuation lines included."""
    branches: list[str] = []
    current: list[str] | None = None
    for line in block:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(_BRANCH_PREFIXES):
            current = [stripped]
            branches.append(' '.join(current))
            continue
        if current is not None:
            current.append(stripped)
            branches[-1] = ' '.join(current)
    return branches


def test_every_dispatching_reentry_branch_names_the_step_start_item() -> None:
    """Each RE-FIRE/RETRY branch states that it continues at item 2, in its own words."""
    branches = _branches(_reentry_block(_skill_lines()))
    dispatching = [branch for branch in branches if any(label in branch for label in _DISPATCH_CONTINUATIONS)]

    # Non-vacuity: the population must be derived AND populated, and the push
    # step's `status: error` branch — the one the dispatch-wording selector used
    # to miss — must be among it. A detector that passes over an empty (or
    # silently shrunk) population proves nothing.
    assert dispatching, 'no dispatching branch was found in the re-entry block'
    assert any(branch.startswith('- `status: error`') for branch in dispatching), (
        'the push step\'s `status: error` RE-FIRE branch is not in the checked population'
    )

    unbound = [branch for branch in dispatching if _STEP_START not in branch]

    assert not unbound, (
        'a re-fire/retry branch dispatches without naming the step-start item (item 2), so the '
        f'step would be closed with no "Executing step" line: {unbound}'
    )


def test_both_resumability_tables_carry_the_obligation() -> None:
    """The two re-entry tables repeat the same rule for their re-fire rows."""
    rows = [
        line
        for line in _skill_lines()
        if line.lstrip().startswith('|') and any(label in line for label in ('Re-fire', 'RE-FIRE', 'Retry', 'RETRY'))
    ]

    assert rows, 'the Resumability section no longer carries a re-fire row'
    unbound = [row for row in rows if _STEP_START not in row]
    assert not unbound, f'a re-fire table row omits the step-start item: {unbound}'


def test_item_one_states_that_it_never_dispatches_by_itself() -> None:
    """The re-entry check owns the decision, never the dispatch."""
    text = _SKILL.read_text(encoding='utf-8')

    assert 'Every RE-FIRE and RETRY continues at item 2' in text
    assert 'item 1 never dispatches a step itself' in text


def test_only_a_skip_branch_omits_the_line() -> None:
    """The omission is attributed to SKIP, which performs no dispatch."""
    text = _SKILL.read_text(encoding='utf-8')

    assert 'Only a SKIP branch omits that line' in text
