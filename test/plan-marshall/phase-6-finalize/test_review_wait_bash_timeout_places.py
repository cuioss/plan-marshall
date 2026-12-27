#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Every document that shows a review wait names the Bash timeout the call is issued with.

A review wait is a call that holds until a reviewer has answered: ``ci pr
wait-for-comments``, the ``github_re_review re-review`` await, and ``bot_completion`` with
``--wait-seconds``. The population is derived from each document's fenced executor calls,
and the statement each site needs is the one ``test_review_wait_bash_timeout_statement``
defines; this module applies it to the documents and to the third wait verb.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from test_review_wait_bash_timeout_statement import (
    _EXEC_MARKER,
    _blocks_with_following_paragraph,
    _violations,
)

from conftest import get_skill_dir

#: The documents that show a review wait as a fenced executor call.
_DOCS = {
    'automatic-review': get_skill_dir('plan-marshall', 'automatic-review') / 'SKILL.md',
    'branch-cleanup': get_skill_dir('plan-marshall', 'phase-6-finalize') / 'standards' / 'branch-cleanup.md',
    'branch-cleanup-rereview': (
        get_skill_dir('plan-marshall', 'phase-6-finalize') / 'standards' / 'branch-cleanup-rereview.md'
    ),
    'pr-review-operations': (
        get_skill_dir('plan-marshall', 'tools-integration-ci') / 'standards' / 'pr-review-operations.md'
    ),
    'automated-review-lifecycle': (
        get_skill_dir('plan-marshall', 'workflow-pr-doctor') / 'standards' / 'automated-review-lifecycle.md'
    ),
}

#: A review wait, read off one executor call. ``bot_completion`` waits only with its budget
#: flag; without it the verb is a single read that returns at once.
_REVIEW_WAIT = re.compile(
    r'\bgithub_re_review\s+re-review\b|\bpr\s+wait-for-comments\b|\bbot_completion\b.*--wait-seconds\b'
)

#: The wait's own budget, in either spelling a review wait passes it.
_BUDGET_ARG = re.compile(r'--(?:timeout|wait-seconds)\s+(?P<value>\S+)')


def _calls(block: str) -> list[str]:
    """The executor calls of one fenced block, continuations folded and log messages cut."""
    folded = re.sub(r'\\\s*\n\s*', ' ', block)
    starts = [match.start() for match in re.finditer(re.escape(_EXEC_MARKER), folded)]
    ends = [*starts[1:], len(folded)] if starts else []
    return [folded[start:end].split(' --message ', 1)[0] for start, end in zip(starts, ends, strict=True)]


def _sites(text: str) -> list[tuple[tuple[str, ...], str]]:
    """Return ``(budget values, following paragraph)`` per fenced block that waits for a review.

    The values are empty when any wait call of the block passes no budget.
    """
    sites: list[tuple[tuple[str, ...], str]] = []
    for block, paragraph in _blocks_with_following_paragraph(text):
        waits = [call for call in _calls(block) if _REVIEW_WAIT.search(call)]
        if not waits:
            continue
        budgets = [_BUDGET_ARG.search(call) for call in waits]
        values = tuple(budget.group('value') for budget in budgets if budget is not None)
        sites.append((values if len(values) == len(waits) else (), paragraph))
    return sites


def _wait_lines(text: str) -> list[int]:
    """The line numbers at which a review wait call starts, for the failure message."""
    lines = text.splitlines()
    found: list[int] = []
    for number, line in enumerate(lines, 1):
        if _EXEC_MARKER not in line:
            continue
        call, cursor = line, number
        while call.rstrip().endswith('\\') and cursor < len(lines):
            call = call.rstrip()[:-1] + ' ' + lines[cursor].strip()
            cursor += 1
        if _REVIEW_WAIT.search(call.split(' --message ', 1)[0]):
            found.append(number)
    return found


_CALL = 'python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_pr bot_completion'
_STATEMENT = (
    '**Bash tool timeout**: `{wait}` — sized against the foreground window '
    '(§ "Result-bearing wait calls and the Bash timeout").'
)


@pytest.mark.parametrize(
    ('flags', 'sites'),
    [('--pr-number 7 --bot-kind coderabbit --wait-seconds {wait}', 1), ('--pr-number 7 --bot-kind coderabbit', 0)],
    ids=['with-a-wait-budget', 'single-read'],
)
def test_a_completion_read_is_a_review_wait_only_with_its_wait_budget(flags: str, sites: int) -> None:
    """The only variable is the wait budget the call passes."""
    text = f'```bash\n{_CALL} \\\n  {flags}\n```\n\n{_STATEMENT}\n'

    read = _sites(text)

    assert len(read) == sites, read
    assert _violations(read) == []


@pytest.mark.parametrize('statement', [_STATEMENT, 'Read `completed` from the result.'], ids=['stated', 'bare'])
def test_a_completion_wait_needs_the_statement_every_review_wait_needs(statement: str) -> None:
    """The only variable is the paragraph that follows the call."""
    text = f'```bash\n{_CALL} --pr-number 7 --bot-kind coderabbit --wait-seconds {{wait}}\n```\n\n{statement}\n'

    violations = _violations(_sites(text))

    assert bool(violations) is (statement != _STATEMENT), violations


@pytest.mark.parametrize('name', sorted(_DOCS))
def test_each_document_shows_a_review_wait(name: str) -> None:
    """A document that shows no review wait would be swept over nothing."""
    text = Path(_DOCS[name]).read_text(encoding='utf-8')

    assert _sites(text), (
        f'no fenced review wait call read from {_DOCS[name]} '
        f'(lines that start a review wait call: {_wait_lines(text)})'
    )


@pytest.mark.parametrize('name', sorted(_DOCS))
def test_every_review_wait_of_a_document_states_its_bash_timeout(name: str) -> None:
    """Each fenced review wait call is followed by the statement of its Bash timeout."""
    text = Path(_DOCS[name]).read_text(encoding='utf-8')

    violations = _violations(_sites(text))

    assert not violations, (
        f'{_DOCS[name]} shows a review wait without its Bash timeout statement '
        f'(review wait calls start at lines {_wait_lines(text)}):\n' + '\n'.join(violations)
    )
