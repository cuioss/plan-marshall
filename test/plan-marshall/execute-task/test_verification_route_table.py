#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The table that chooses how a task is verified has a row for every outcome of the resolve.

Besides the three tiers a resolve can name, a task can have no build at all, and
a ``resolve`` can fail. Each has its own row in ``execute-task`` § "Step: Resolve
the Execution Tier". The check runs over the shipped table and over the table
with one row taken away.
"""

from __future__ import annotations

import pytest

from conftest import MARKETPLACE_ROOT

_SKILL = MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'execute-task' / 'SKILL.md'
_HEADING = '### Step: Resolve the Execution Tier'
_COLUMNS = ['Live `execution_tier`', 'Verification', 'Task-closing `finalize-step`']

#: The phrase in the first cell that identifies a row, and what its other cells must say.
_ROUTES = {
    'per-task': ('`per_task` for every build', ['Runs inline'], ['without `--verification-owed`']),
    'orchestrator': ('`orchestrator` for a build', ['Handed back'], ['with `--verification-owed`']),
    'deferred': ('`verification.owed_rung: deferred`', ['Not handed back'], ['without `--verification-owed`']),
    'no-build': ('the task has no build', ['Nothing runs'], ['without `--verification-owed`']),
    'resolve-fails': (
        'a `resolve` returns `status: error`',
        ['Not run inline and not handed back', '`status: error`'],
        ['the task stays open'],
    ),
}


def _table() -> list[list[str]]:
    """Return the rows of the first table under the heading, header and rule line included."""
    text = _SKILL.read_text(encoding='utf-8')
    assert f'{_HEADING}\n' in text
    body = text.split(f'{_HEADING}\n', 1)[1].split('\n### ', 1)[0]
    lines = [line for line in body.splitlines() if line.startswith('|')]
    return [[cell.strip() for cell in line.strip('|').split('|')] for line in lines]


def _missing(rows: list[list[str]]) -> list[str]:
    """Name every route the table does not state completely."""
    missing = []
    for name, (key, verification, close) in _ROUTES.items():
        matching = [row for row in rows if key in row[0]]
        complete = (
            len(matching) == 1
            and len(matching[0]) == len(_COLUMNS)
            and all(phrase in matching[0][1] for phrase in verification)
            and all(phrase in matching[0][2] for phrase in close)
        )
        if not complete:
            missing.append(name)
    return missing


def test_the_table_has_a_row_for_every_route():
    rows = _table()

    assert rows[0] == _COLUMNS
    assert _missing(rows) == []
    assert len(rows) == len(_ROUTES) + 2, 'header, rule line and one row per route'


@pytest.mark.parametrize('route', _ROUTES)
def test_a_table_without_one_row_is_reported(route):
    """Control: the shipped table with a single row removed is no longer complete."""
    key = _ROUTES[route][0]
    without = [row for row in _table() if key not in row[0]]

    assert route in _missing(without)


def test_the_failed_resolve_row_does_not_close_the_task():
    """A resolve that failed read no tier, so the row allows neither close."""
    row = next(row for row in _table() if _ROUTES['resolve-fails'][0] in row[0])

    assert '`--verification-owed`' not in row[2]
    assert 'blocked' not in ' '.join(row)
