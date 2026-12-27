#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The step that settles an unclear change type tells the leaf only what it can do.

``phase-3-outline`` runs as a dispatched leaf, and a leaf cannot dispatch. Its
Step 4 therefore has the leaf follow ``detect-change-type.md`` itself. The
detector runs over the shipped step and over the dispatch wording it replaced,
so a detector that stopped discriminating fails here too.
"""

from __future__ import annotations

import re

import pytest

from conftest import MARKETPLACE_ROOT

_OUTLINE = MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'phase-3-outline'
_SKILL = _OUTLINE / 'SKILL.md'
_DETAIL = _OUTLINE / 'standards' / 'outline-workflow-detail.md'
_WORKFLOW = _OUTLINE / 'workflow' / 'detect-change-type.md'

#: An instruction to start another agent: a dispatch block, its target resolve, or the verb.
_DISPATCH_RE = re.compile(
    r'Task: plan-marshall:|effort resolve-target|\bSpawn\b|(?<!not )(?<!never )\b[Dd]ispatch(?:es)? (?:the|via|it)\b'
)

#: What each Step 4 passage must say.
_ELEMENTS = {
    'names the workflow': 'detect-change-type.md',
    'has the leaf follow it': 'yourself',
    'gives the reason': 'a leaf cannot dispatch',
}


def _section(text: str, heading: str) -> str:
    """Return the body under ``heading``, up to the next heading of its level or above."""
    level = len(heading) - len(heading.lstrip('#'))
    assert f'{heading}\n' in text, f'section {heading!r} not found'
    body = text.split(f'{heading}\n', 1)[1]
    stops = [body.find(f'\n{"#" * depth} ') for depth in range(1, level + 1)]
    return body[: min((stop for stop in stops if stop >= 0), default=len(body))]


def _passage(name: str) -> str:
    passages = {
        'skill-step-4': lambda: _section(_SKILL.read_text(encoding='utf-8'), '## Step 4: Detect Change Type'),
        'detail-step-4': lambda: _section(
            _DETAIL.read_text(encoding='utf-8'), '## Step 4: Detect Change Type (Detail)'
        ),
    }
    return passages[name]()


def _dispatch_instructions(text: str) -> list[str]:
    return _DISPATCH_RE.findall(text)


@pytest.mark.parametrize('passage', ['skill-step-4', 'detail-step-4'])
def test_step_4_has_the_leaf_follow_the_workflow_itself(passage):
    text = ' '.join(_passage(passage).split())

    assert [name for name, phrase in _ELEMENTS.items() if phrase not in text] == []
    assert _dispatch_instructions(text) == []


def test_the_skill_overview_no_longer_announces_a_dispatch_for_the_change_type():
    overview = _section(_SKILL.read_text(encoding='utf-8'), '## Dispatched workflows vs inline steps')

    assert 'dispatches via `effort read --default` when ambiguous' not in overview
    assert 'detect-change-type.md' in overview


def test_the_workflow_the_leaf_follows_exists_and_persists_the_change_type():
    workflow = _WORKFLOW.read_text(encoding='utf-8')

    assert '--set --field change_type' in workflow
    assert _dispatch_instructions(workflow) == []


@pytest.mark.parametrize(
    ('text', 'found'),
    [
        ('Dispatch the `detect-change-type` workflow via `execution-context-{level}` resolved from `effort`.', True),
        ('### Spawn Detection Agent', True),
        ('Task: plan-marshall:{target}', True),
        ('manage-config effort resolve-target --default --workflow x', True),
        ('heuristic-first, dispatches via `effort read --default` when ambiguous', True),
        ('Follow `workflow/detect-change-type.md` yourself. Do not dispatch it: a leaf cannot dispatch.', False),
        ('Skip the workflow when Step 4a resolved without ambiguity.', False),
    ],
    ids=['dispatch-sentence', 'spawn-heading', 'task-block', 'target-resolve', 'overview', 'the-new-step', 'skip'],
)
def test_the_detector_tells_a_dispatch_instruction_from_a_prohibition(text, found):
    assert bool(_dispatch_instructions(text)) is found
