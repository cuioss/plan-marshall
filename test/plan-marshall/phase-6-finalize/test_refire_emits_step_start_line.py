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

The contract these assertions pin is one sentence, so it is asserted as one:
every re-entry branch that dispatches a step — RE-FIRE and RETRY alike — names
the step-start item it continues at, and item 1 states in prose that it never
dispatches by itself. A SKIP branch is the only path that legitimately emits no
line, and it is not a re-fire.
"""

from __future__ import annotations

import re
from pathlib import Path

from conftest import MARKETPLACE_ROOT

_SKILL = Path(MARKETPLACE_ROOT) / 'plan-marshall' / 'skills' / 'phase-6-finalize' / 'SKILL.md'

#: A dispatch of a fresh run, however the branch words it: the step is named
#: ("dispatch the push step as a fresh run") or omitted ("dispatch as a fresh
#: run"). Matching the shape rather than one literal keeps the push branch and
#: the general re-entry branches under the same obligation.
_FRESH_RUN_RE = re.compile(r'dispatch (?:the [\w:-]+ step )?as a fresh run')

#: The two re-entry branch labels that dispatch a step, in the vocabulary the
#: re-entry check uses.
_DISPATCH_CONTINUATIONS = ('RE-FIRE', 'RETRY')

#: How many lines back an occurrence's own statement may have wrapped. The
#: branches wrap at the document's prose width, so the obligation can sit one or
#: two lines above the phrase it governs — never further.
_STATEMENT_WINDOW = 2


def _skill_lines() -> list[str]:
    text: str = _SKILL.read_text(encoding='utf-8')
    return text.splitlines()


def test_every_dispatch_branch_names_the_step_start_item() -> None:
    """Each RE-FIRE/RETRY branch that dispatches a fresh run names item 2."""
    lines = _skill_lines()
    unbound = [
        (number, line.strip())
        for number, line in enumerate(lines, start=1)
        if _FRESH_RUN_RE.search(line)
        and any(
            marker in ' '.join(lines[max(0, number - 1 - _STATEMENT_WINDOW) : number])
            for marker in _DISPATCH_CONTINUATIONS
        )
        and 'item 2' not in ' '.join(lines[max(0, number - 1 - _STATEMENT_WINDOW) : number])
    ]

    assert not unbound, (
        'a re-fire/retry branch dispatches a fresh run without naming the step-start item '
        f'(item 2), so the step would be closed with no "Executing step" line: {unbound}'
    )


def test_item_one_states_that_it_never_dispatches_by_itself() -> None:
    """The re-entry check owns the decision, never the dispatch."""
    text = _SKILL.read_text(encoding='utf-8')

    assert 'Every RE-FIRE and RETRY continues at item 2' in text
    assert 'item 1 never dispatches a step itself' in text


def test_only_a_skip_branch_omits_the_line() -> None:
    """The omission is attributed to SKIP, which performs no dispatch."""
    text = _SKILL.read_text(encoding='utf-8')

    assert 'Only a SKIP branch omits that line' in text
