#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""No shipped document tells a caller to close a task through ``update``.

``update --status done`` is refused, so a document that names it as the way to
close a task sends its reader into an error — or, on a script that accepted it,
around the verification-owed hold. The document population is derived from the
tree: every ``*.md`` under ``marketplace/bundles/``. A document states the
refusal without spelling the call as one command.

The execute documents carry two further obligations: the step that handles a
green verification names the closing ``finalize-step``, and the execution tier
is resolved before the step that closes the task.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import MARKETPLACE_ROOT

_SKILLS = MARKETPLACE_ROOT / 'plan-marshall' / 'skills'
_EXECUTE_TASK = _SKILLS / 'execute-task' / 'SKILL.md'
_EXECUTE_TASK_SKILLS = _SKILLS / 'ref-workflow-architecture' / 'standards' / 'execute-task-skills.md'

_TIER_HEADING = '### Step: Resolve the Execution Tier'
_CLOSE_HEADING = '### Step: Mark Step Complete'

_CLOSE_THROUGH_UPDATE_RE = re.compile(r'\bupdate\b[^`|]*--status[ =]+["\']?done\b')
_LINE_CONTINUATION_RE = re.compile(r'\\\n\s*')
_INLINE_CODE_RE = re.compile(r'(?<!`)`([^`]+)`(?!`)')

_DOCS = sorted(MARKETPLACE_ROOT.rglob('*.md'))

assert _DOCS, f'No markdown document found under {MARKETPLACE_ROOT} — the sweep would pass over an empty population'


def _closes_through_update(text: str) -> list[str]:
    """Return every command in ``text`` that sets a task done through ``update``.

    A command is one line after shell continuations are joined, or one inline
    code span whatever its line wrapping.
    """
    joined = _LINE_CONTINUATION_RE.sub(' ', text)
    spans = [' '.join(span.split()) for span in _INLINE_CODE_RE.findall(joined)]
    return [chunk for chunk in [*joined.splitlines(), *spans] if _CLOSE_THROUGH_UPDATE_RE.search(chunk)]


def _section(text: str, heading: str) -> str:
    """Return the body of the section that starts at ``heading``."""
    assert heading in text, f'section {heading!r} not found'
    body = text.split(heading, 1)[1]
    return re.split(r'\n#{2,3} ', body, maxsplit=1)[0]


def _tier_precedes_close(text: str) -> bool:
    """Report whether the tier step stands before the step that closes the task."""
    tier, close = text.find(_TIER_HEADING), text.find(_CLOSE_HEADING)
    return -1 < tier < close


def test_no_shipped_document_closes_a_task_through_update():
    """The bypass is named nowhere in the shipped documents."""
    offenders = {
        path.relative_to(MARKETPLACE_ROOT).as_posix(): hits
        for path in _DOCS
        if (hits := _closes_through_update(path.read_text(encoding='utf-8')))
    }

    assert not offenders, f'{len(_DOCS)} documents swept; these close a task through update: {offenders}'


@pytest.mark.parametrize(
    'text',
    [
        'Mark task done via `manage-tasks update --status done`.',
        'Mark task done via `manage-tasks update\n  --status done`.',
        '```bash\nmanage-tasks update \\\n  --plan-id {plan_id} \\\n  --status done\n```\n',
        'manage-tasks update --task-number 1 --status=done',
    ],
    ids=['inline', 'wrapped-inline', 'fenced-continuation', 'equals-form'],
)
def test_the_detector_fires_on_each_form_of_the_bypass(text):
    """A document can spell the call in any of these forms."""
    assert _closes_through_update(text)


@pytest.mark.parametrize(
    'text',
    [
        'Mark task done via `manage-tasks update --status blocked`.',
        '```bash\nmanage-tasks update \\\n  --plan-id {plan_id} \\\n  --status infeasible\n```\n',
        '| `update` | `--status done` is refused |',
        '```bash\nmanage-tasks update --title X\nmanage-tasks list --status done\n```\n',
        'manage-tasks finalize-step --task-number 1 --step 1 --outcome done',
    ],
    ids=['other-status', 'fenced-other-status', 'refusal-statement', 'list-after-update', 'closing-call'],
)
def test_the_detector_stays_silent_on_everything_else(text):
    """Other statuses, the refusal itself and other verbs are not the bypass."""
    assert not _closes_through_update(text)


@pytest.mark.parametrize(
    ('path', 'heading'),
    [
        (_EXECUTE_TASK, '### Step: Handle Verification Results'),
        (_EXECUTE_TASK_SKILLS, '### Handle Verification Results'),
    ],
    ids=['execute-task', 'execute-task-skills'],
)
def test_a_green_verification_closes_through_finalize_step(path: Path, heading: str):
    """The step that reads the verification result names the call that closes the task."""
    assert 'finalize-step' in _section(path.read_text(encoding='utf-8'), heading)


def test_the_tier_is_resolved_before_the_task_closing_step():
    """The leaf knows whether to pass ``--verification-owed`` when it closes.

    The control is the same document with the two headings exchanged.
    """
    text = _EXECUTE_TASK.read_text(encoding='utf-8')
    exchanged = text.replace(_TIER_HEADING, '\0').replace(_CLOSE_HEADING, _TIER_HEADING).replace('\0', _CLOSE_HEADING)

    assert _tier_precedes_close(text)
    assert not _tier_precedes_close(exchanged)


def test_the_closing_step_does_not_accept_a_pass_at_an_earlier_head():
    """An owed gate is discharged by a run on the current HEAD only."""
    closing = ' '.join(_section(_EXECUTE_TASK.read_text(encoding='utf-8'), _CLOSE_HEADING).split())

    assert 'A pass observed at a HEAD before the current one does not discharge an owed gate' in closing
