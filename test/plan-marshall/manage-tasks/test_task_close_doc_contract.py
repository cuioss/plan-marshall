#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""No shipped document tells a caller to close a task through ``update``.

``update --status done`` is refused, so a document that names it as the way to
close a task sends its reader into an error — or, on a script that accepted it,
around the verification-owed hold. The document population is derived from the
tree: every ``*.md`` under ``marketplace/bundles/``. A document states the
refusal without spelling the call as one command.

The documents that walk a leaf through a task carry further obligations: they
keep the last open step for the call that closes the task, the step that reads
a green verification names that call, and the execution tier is resolved before
it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import MARKETPLACE_ROOT

_SKILLS = MARKETPLACE_ROOT / 'plan-marshall' / 'skills'
_EXECUTE_TASK = _SKILLS / 'execute-task' / 'SKILL.md'
_EXECUTE_TASK_SKILLS = _SKILLS / 'ref-workflow-architecture' / 'standards' / 'execute-task-skills.md'
_PHASE_5 = _SKILLS / 'phase-5-execute' / 'SKILL.md'
_PHASE_5_WORKFLOW = _SKILLS / 'phase-5-execute' / 'standards' / 'workflow.md'
_PLUGIN_IMPLEMENT = MARKETPLACE_ROOT / 'pm-plugin-development' / 'skills' / 'plugin-plan-implement' / 'SKILL.md'

_TIER_HEADING = '### Step: Resolve the Execution Tier'
_CLOSE_HEADING = '### Step: Mark Step Complete'

_CLOSING_CALL = 'close the task with the closing `finalize-step`'
_LAST_STEP_KEPT = 'except the last open one'
_STALE_PASS_RULE = 'A pass observed at a HEAD before the current one does not discharge an owed gate'

_CLOSE_THROUGH_UPDATE_RE = re.compile(r'\bupdate(?![-\w])[^`|]*--status[ =]+(?:["\']?done\b|\{[^}]*\bdone\b)')
_SPLIT_SPANS_RE = re.compile(r'`[^`]*\bupdate`\s+(?:with|using|and)\s+`--status[ =]+done`')
_LINE_CONTINUATION_RE = re.compile(r'\\\n\s*')
_INLINE_CODE_RE = re.compile(r'(?<!`)`([^`]+)`(?!`)')

_DOCS = sorted(MARKETPLACE_ROOT.rglob('*.md'))

assert _DOCS, f'No markdown document found under {MARKETPLACE_ROOT} — the sweep would pass over an empty population'


def _closes_through_update(text: str) -> list[str]:
    """Return every command in ``text`` that sets a task done through ``update``.

    A command is one line after shell continuations are joined, one inline code
    span whatever its line wrapping, or a verb span joined to a flag span by
    ``with``, ``using`` or ``and``. A value set that lists ``done`` counts too.
    """
    joined = _LINE_CONTINUATION_RE.sub(' ', text)
    spans = [' '.join(span.split()) for span in _INLINE_CODE_RE.findall(joined)]
    commands = [chunk for chunk in [*joined.splitlines(), *spans] if _CLOSE_THROUGH_UPDATE_RE.search(chunk)]
    return [*commands, *_SPLIT_SPANS_RE.findall(joined)]


def _section(path: Path, heading: str) -> str:
    """Return the section of ``path`` that starts at ``heading``, whitespace collapsed."""
    text = path.read_text(encoding='utf-8')
    assert heading in text, f'section {heading!r} not found in {path}'
    body = text.split(heading, 1)[1]
    return ' '.join(re.split(r'\n#{2,3} ', body, maxsplit=1)[0].split())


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
        'Mark task done: `manage-tasks update` with\n`--status done`.',
        'manage-tasks update \\\n  --plan-id PLAN_ID \\\n  [--status {pending|done|blocked}]',
    ],
    ids=['inline', 'wrapped-inline', 'fenced-continuation', 'equals-form', 'split-spans', 'value-set'],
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
        'Mark task blocked: `manage-tasks update` with\n`--status blocked`.',
        'manage-tasks update \\\n  --plan-id PLAN_ID \\\n  [--status {pending|blocked}]',
        'manage-status update-phase --plan-id PLAN_ID --phase PHASE --status {pending|done}',
    ],
    ids=[
        'other-status',
        'fenced-other-status',
        'refusal-statement',
        'list-after-update',
        'closing-call',
        'split-spans-other-status',
        'value-set-without-done',
        'phase-status',
    ],
)
def test_the_detector_stays_silent_on_everything_else(text):
    """Other statuses, the refusal itself and other verbs are not the bypass."""
    assert not _closes_through_update(text)


@pytest.mark.parametrize(
    ('path', 'heading', 'rule'),
    [
        (_EXECUTE_TASK, '### Step: Handle Verification Results', _CLOSING_CALL),
        (_EXECUTE_TASK_SKILLS, '### Handle Verification Results', _CLOSING_CALL),
        (_EXECUTE_TASK, _CLOSE_HEADING, _LAST_STEP_KEPT),
        (_EXECUTE_TASK_SKILLS, '### Mark Step Complete', _LAST_STEP_KEPT),
        (_PHASE_5, '### Step 6: Execute Steps', _LAST_STEP_KEPT),
        (_PHASE_5_WORKFLOW, '### Progress Update', _LAST_STEP_KEPT),
        (_PLUGIN_IMPLEMENT, '#### 4c. Finalize Step', _LAST_STEP_KEPT),
        (_PLUGIN_IMPLEMENT, '### Step 6: Run Verification', _CLOSING_CALL),
        (_EXECUTE_TASK, _CLOSE_HEADING, _STALE_PASS_RULE),
    ],
    ids=[
        'execute-task-green-run',
        'execute-task-skills-green-run',
        'execute-task-last-step',
        'execute-task-skills-last-step',
        'phase-5-last-step',
        'phase-5-workflow-last-step',
        'plugin-implement-last-step',
        'plugin-implement-green-run',
        'execute-task-pass-at-another-head',
    ],
)
def test_the_section_states_the_closing_rule_once(path: Path, heading: str, rule: str):
    """Each section a leaf reads on its way to the close states its rule.

    The control is the same section without that one phrase: nothing else in
    the section satisfies the check, so a mere mention of ``finalize-step``
    does not.
    """
    section = _section(path, heading)

    assert rule in section
    assert rule not in section.replace(rule, '', 1)


def test_the_tier_is_resolved_before_the_task_closing_step():
    """The leaf knows whether to pass ``--verification-owed`` when it closes.

    The control is the same document with the two headings exchanged.
    """
    text = _EXECUTE_TASK.read_text(encoding='utf-8')
    exchanged = text.replace(_TIER_HEADING, '\0').replace(_CLOSE_HEADING, _TIER_HEADING).replace('\0', _CLOSE_HEADING)

    assert _tier_precedes_close(text)
    assert not _tier_precedes_close(exchanged)
