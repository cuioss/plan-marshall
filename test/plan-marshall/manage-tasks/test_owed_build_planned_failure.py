#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""An owed build that fails only as planned closes its task and frees the test task.

Two halves of one contract. The document half: the ``error`` row of the
handed-back build table in ``execution.md`` tests the planned-failure exception
before it triages, names the owed close, and keeps triage for every other
failure; the exception's own section names both evaluators and says that a build
closed this way is not a green gate. The behaviour half: that close is what
makes the dependent test task selectable in ``manage-tasks next``.

Each document detector runs over the shipped text and over the same text with
one element removed, so a detector that stopped discriminating fails here too.
"""

from __future__ import annotations

import pytest
from _manage_tasks_fixtures import (
    _finalize_step_ns,
    _next_ns,
    add_basic_task,
    cmd_finalize_step,
    cmd_next,
)

from conftest import PROJECT_ROOT

_SKILLS = PROJECT_ROOT / 'marketplace' / 'bundles' / 'plan-marshall' / 'skills'
_EXECUTION_MD = _SKILLS / 'plan-marshall' / 'workflow' / 'execution.md'
_SPLIT_MD = _SKILLS / 'phase-4-plan' / 'standards' / 'breaking-refactor-task-split.md'

_HANDLER_HEADING = '### Orchestrator-tier phase-5 verification (await-long-running)'
_PROCEDURE_HEADING = '#### Closing an owed task on a planned failure'
_EXCEPTION_TITLE = '(c) The phase-5-execute planned-failure exception'
_EXCEPTION_LINK = '../../phase-4-plan/standards/breaking-refactor-task-split.md'
_TRIAGE = 'verification-feedback'

#: What the ``error`` row must say, keyed by the part of the contract it carries.
_ERROR_ROW_ELEMENTS = {
    'cites the owning document': _EXCEPTION_LINK,
    'cites the owning section': _EXCEPTION_TITLE,
    'names the closing verb': 'finalize-step',
    'names the owed close': '--verification-complete',
    'names the reversal verdict': 'reversal verdict',
    'logs the decision': 'Planned-failure exception applied',
    'triages when a condition fails': 'any condition does not hold',
    'triages a failure with no test identity': 'no test identity',
    'judges the complete failing set': 'complete failing set',
    'triages an incomplete failing set': 'cannot be read in full',
    'keeps the triage route': _TRIAGE,
}

#: What the row's procedure must say for the close to succeed and stay not-green.
_PROCEDURE_ELEMENTS = {
    'reads the raw log, not the capped rows': 'raw test log',
    'finds the owed tasks': 'owed_ids',
    'runs a fresh reversal check': 'always runs a fresh reversal check',
    'passes the fresh verdict': '--reversal-verdict-file',
    'records no executed step': 'Write no `record-step --outcome executed` row',
    'keeps the ordinary queue peek': 'Pre-dispatch queue peek',
}

#: What the exception's own section must say about who applies it and what it proves.
_SECTION_ELEMENTS = {
    'names the leaf': 'the phase-5-execute leaf',
    'names the orchestrator': 'the orchestrator',
    'links the orchestrator half': '../../plan-marshall/workflow/execution.md',
    'is not a green gate': 'not a green gate',
    'keeps the test task run': 'must produce a green test run',
    'keeps the end-of-phase gate': 'end-of-phase gate',
}


def _section(text: str, heading: str) -> str:
    """Return the body under ``heading``, up to the next heading of its level or above."""
    level = len(heading) - len(heading.lstrip('#'))
    body = text.split(f'{heading}\n', 1)[1]
    stops = [body.find(f'\n{"#" * depth} ') for depth in range(1, level + 1)]
    return body[: min((stop for stop in stops if stop >= 0), default=len(body))]


def _status_row(status: str) -> str:
    """Return the handed-back build table's row for one build ``status``."""
    section = _section(_EXECUTION_MD.read_text(encoding='utf-8'), _HANDLER_HEADING)
    rows = [line.strip() for line in section.splitlines() if line.strip().startswith(f'| `{status}` |')]
    assert len(rows) == 1, f'expected exactly one `{status}` row in the handed-back build table, found {len(rows)}'
    return rows[0]


def _procedure() -> str:
    return _section(_EXECUTION_MD.read_text(encoding='utf-8'), _PROCEDURE_HEADING)


def _owns_section(text: str, title: str) -> bool:
    """Report whether ``text`` carries a second-level section with exactly this title."""
    return f'## {title}\n' in text


def _exception_section() -> str:
    return _section(_SPLIT_MD.read_text(encoding='utf-8'), f'## {_EXCEPTION_TITLE}')


def _missing(text: str, elements: dict[str, str]) -> list[str]:
    """Name every contract element ``text`` does not state."""
    return [name for name, phrase in elements.items() if phrase not in text]


def _tests_exception_before_triage(row: str) -> bool:
    """Report whether the row reaches the exception ahead of its first triage route."""
    return 0 <= row.find(_EXCEPTION_TITLE) < row.find(_TRIAGE)


# --- the orchestrator's half: the `error` row -----------------------------


def test_error_row_states_the_whole_planned_failure_branch():
    assert _missing(_status_row('error'), _ERROR_ROW_ELEMENTS) == []


@pytest.mark.parametrize('element', _ERROR_ROW_ELEMENTS)
def test_error_row_losing_one_element_is_reported(element):
    """Control: the shipped row with a single element removed is no longer complete."""
    damaged = _status_row('error').replace(_ERROR_ROW_ELEMENTS[element], '')

    assert element in _missing(damaged, _ERROR_ROW_ELEMENTS)


def test_the_procedure_states_every_step_the_close_depends_on():
    """The row points to the procedure, and the procedure is complete."""
    assert _PROCEDURE_HEADING.lstrip('# ') in _status_row('error')
    assert _missing(_procedure(), _PROCEDURE_ELEMENTS) == []


@pytest.mark.parametrize('element', _PROCEDURE_ELEMENTS)
def test_the_procedure_losing_one_element_is_reported(element):
    """Control: the shipped procedure with a single element removed is no longer complete."""
    damaged = _procedure().replace(_PROCEDURE_ELEMENTS[element], '')

    assert element in _missing(damaged, _PROCEDURE_ELEMENTS)


def test_error_row_tests_the_exception_before_it_triages():
    """The order is the contract; the control is the same row with triage put first."""
    row = _status_row('error')

    assert _tests_exception_before_triage(row), 'the exception must be tested before the triage route is named'
    assert not _tests_exception_before_triage(f'{_TRIAGE} {row}')


@pytest.mark.parametrize('status', ['timeout', 'killed', 'indeterminate', 'running'])
def test_a_build_that_did_not_finish_never_reaches_the_exception(status):
    """Only a finished red build can be a planned failure; the `error` row is the control."""
    assert '--verification-complete' not in _status_row(status)
    assert _EXCEPTION_TITLE not in _status_row(status)
    assert '--verification-complete' in _status_row('error')


def test_the_cited_document_resolves_and_owns_the_cited_section():
    """The link lands on the owning section; the control is that document with the section renamed."""
    cited = (_EXECUTION_MD.parent / _EXCEPTION_LINK).resolve()
    text = cited.read_text(encoding='utf-8')

    assert cited == _SPLIT_MD.resolve()
    assert _owns_section(text, _EXCEPTION_TITLE)
    assert not _owns_section(text.replace(_EXCEPTION_TITLE, '(c) Renamed'), _EXCEPTION_TITLE)


# --- the exception's own half ---------------------------------------------


def test_exception_section_names_both_evaluators_and_denies_a_green_gate():
    assert _missing(_exception_section(), _SECTION_ELEMENTS) == []


@pytest.mark.parametrize('element', _SECTION_ELEMENTS)
def test_exception_section_losing_one_element_is_reported(element):
    """Control: the shipped section with a single element removed is no longer complete."""
    damaged = _exception_section().replace(_SECTION_ELEMENTS[element], '')

    assert element in _missing(damaged, _SECTION_ELEMENTS)


# --- the behaviour both halves rely on -------------------------------------


def _finalize_owed(plan_id: str, *, complete: bool) -> dict:
    """Finalize the implementation task's only step as owed, with or without the close flag."""
    ns = _finalize_step_ns(plan_id=plan_id, task=1, step=1, outcome='done')
    ns.verification_owed = True
    ns.verification_complete = complete
    result: dict = cmd_finalize_step(ns)
    return result


def _plan_with_owed_implementation(plan_id: str, *, test_task_depends_on: str = 'TASK-1') -> None:
    """Compose an implementation task held open by its owed build, then its test task."""
    add_basic_task(plan_id=plan_id, title='Change the contract', deliverable=1, steps=['src/main/java/A.java'])
    add_basic_task(
        plan_id=plan_id,
        title='Rewrite the pinned tests',
        deliverable=1,
        steps=['src/test/java/ATest.java'],
        depends_on=test_task_depends_on,
    )
    assert _finalize_owed(plan_id, complete=False)['verification_owed'] is True


def test_the_dependent_task_waits_while_the_build_is_owed(plan_context):
    """The hold blocks the dependent; the control differs only in the dependency edge."""
    _plan_with_owed_implementation('owed-holds-dependent')
    _plan_with_owed_implementation('owed-no-edge', test_task_depends_on='none')

    held = cmd_next(_next_ns(plan_id='owed-holds-dependent'))
    unlinked = cmd_next(_next_ns(plan_id='owed-no-edge'))

    assert held['next'] is None
    assert [task['number'] for task in held['blocked_tasks']] == [2]
    assert unlinked['next']['task_number'] == 2


def test_the_owed_close_releases_the_dependent_task(plan_context):
    """`--verification-complete` frees the dependent; the control differs only in that flag."""
    _plan_with_owed_implementation('owed-closed')
    _plan_with_owed_implementation('owed-still-held')

    closed = _finalize_owed('owed-closed', complete=True)
    still_held = _finalize_owed('owed-still-held', complete=False)

    assert closed['task_status'] == 'done'
    assert cmd_next(_next_ns(plan_id='owed-closed'))['next']['task_number'] == 2
    assert still_held['task_status'] == 'in_progress'
    assert cmd_next(_next_ns(plan_id='owed-still-held'))['next'] is None
