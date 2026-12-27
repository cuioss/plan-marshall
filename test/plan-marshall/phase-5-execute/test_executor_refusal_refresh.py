#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A script or verb the plan itself adds, refused by the executor, has a named way out.

The executor of a worktree carries the script map it was generated with, so it
refuses a script or verb the plan's own branch adds. ``phase-5-execute`` names
``worktree-executor-refresh`` for that case. The check runs over the shipped
section and over the section with one element removed.
"""

from __future__ import annotations

import pytest

from conftest import MARKETPLACE_ROOT

_SKILL = MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'phase-5-execute' / 'SKILL.md'
_HEADING = '### Script Failure (Lessons-Learned Capture)'

_ELEMENTS = {
    'names the case': 'a script or a verb that the plan itself adds',
    'names both refusals': '`unknown_verb`',
    'names the verb': 'worktree-executor-refresh',
    'names the call': 'plan-marshall:workflow-integration-git:git-workflow worktree-executor-refresh --plan-id {plan_id}',
    'reads the result': '`executor_regenerated`',
    'repeats the refused call': 'repeat the refused call',
    'forbids the direct generator call': 'generate_executor.py',
    'refers to the contract': '§ "worktree-executor-refresh"',
    'keeps other refusals a failure': 'the plan does not add',
}


def _section() -> str:
    text = _SKILL.read_text(encoding='utf-8')
    assert f'{_HEADING}\n' in text
    body = text.split(f'{_HEADING}\n', 1)[1].split('\n### ', 1)[0]
    return ' '.join(body.replace('\\\n', ' ').split())


def _missing(section: str) -> list[str]:
    return [name for name, phrase in _ELEMENTS.items() if phrase not in section]


def test_the_script_failure_section_names_the_executor_refresh():
    assert _missing(_section()) == []


@pytest.mark.parametrize('element', _ELEMENTS)
def test_a_section_losing_one_element_is_reported(element):
    """Control: the shipped section with a single element removed is no longer complete."""
    damaged = _section().replace(_ELEMENTS[element], '')

    assert element in _missing(damaged)
