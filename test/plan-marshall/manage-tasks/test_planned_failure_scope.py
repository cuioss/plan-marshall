#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The planned-failure exception applies wherever it is due, and only to a complete result.

Two halves of one contract. The document half checks that the conditions have
one home, that every other document refers to it, and that each passage states
its part. The behaviour half decides each edge with the rules the shipped
documents state: a rule the documents do not state is not applied, so an edge
whose rule is missing is decided the old way and its test fails. What follows
from a decision runs through the real task records, the real findings store and
the real build parsers.

Each document detector runs over the shipped text and over the same text with
one element removed, so a detector that stopped discriminating fails here too.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass

import pytest
from _build_parse import Issue
from _build_shared import _store_build_findings
from _findings_core import query_findings, resolve_finding
from _manage_tasks_fixtures import (
    _finalize_step_ns,
    _next_ns,
    _read_ns,
    add_basic_task,
    cmd_finalize_step,
    cmd_loop_exit_guard,
    cmd_next,
    cmd_read,
)

from conftest import MARKETPLACE_ROOT, PROJECT_ROOT, load_script_module, parse_ns

# Loaded without registration: other test modules load these parsers by file
# under the same stems, and a plain import here would collide with that copy.
_maven_cmd_parse = load_script_module('plan-marshall', 'build-maven', '_maven_cmd_parse.py', register=False)
_pyproject_cmd_parse = load_script_module('plan-marshall', 'build-pyproject', '_pyproject_cmd_parse.py', register=False)

_SKILLS = MARKETPLACE_ROOT / 'plan-marshall' / 'skills'
_EXECUTION_MD = _SKILLS / 'plan-marshall' / 'workflow' / 'execution.md'
_FEEDBACK_MD = _SKILLS / 'plan-marshall' / 'workflow' / 'verification-feedback.md'
_TRIAGE_MD = _SKILLS / 'plan-marshall' / 'workflow' / 'triage.md'
_SPLIT_MD = _SKILLS / 'phase-4-plan' / 'standards' / 'breaking-refactor-task-split.md'
_EXECUTE_TASK = _SKILLS / 'execute-task' / 'SKILL.md'
_PHASE_5 = _SKILLS / 'phase-5-execute' / 'SKILL.md'
_MAVEN_LOGS = PROJECT_ROOT / 'test' / 'plan-marshall' / 'build-maven' / 'fixtures' / 'log-test-data'
_MAVEN_FAIL_AT_END_LOG = _MAVEN_LOGS / 'maven4-failure-epilogue.log'

_SPLIT_FILE = 'breaking-refactor-task-split.md'
_EXCEPTION_TITLE = '(c) The phase-5-execute planned-failure exception'
_PROCEDURE_HEADING = '#### Closing an owed task on a planned failure'
_TRIAGE_RULE_HEADING = '## Planned failures'
_TRIAGE_RULE_TITLE = '§ "Planned failures"'
_LEAF_HEADING = '#### Planned-failure exception (breaking-refactor task split)'
_FIELD = '`planned_tests`'
_ONE_OWED_TASK = 'also when only one task is owed'

#: The sentences of the conditions the decisions below are made with.
_SUBSET_RULE = 'must be a subset of the tests enumerated'
_FILES_RULE = 'every file it names is a test file that the test-contract task lists'
_SKIPPED_MODULE = 'Reactor Summary reports them as `SKIPPED`'
_FAILURE_LIMIT = '`stopping after`'
_NARROW_UNIT_EXCEPTION = 'unless it fails only as planned'
_SETS_ASIDE = 'allocate no fix task'

#: What the conditions' one home must say beyond what it said before.
_CONDITION_ELEMENTS = {
    'requires a complete result': 'The result must be complete',
    'says what complete means': 'ran every module and every test',
    'excludes a build that stopped early': 'stopped early gives no complete failing set',
    'names the skipped module': _SKIPPED_MODULE,
    'names the failure limit': _FAILURE_LIMIT,
    'sends the evaluator to the raw log': 'the evaluator reads the raw log',
    'counts a stop nothing shows as not established': 'the set counts as not established',
    'keeps the subset rule': _SUBSET_RULE,
    'judges a failure without a test by its files': _FILES_RULE,
    'names the compile and the import error': 'a compile error, or an import error raised while the tests are collected',
    'refuses another file or none': 'one that names another file, or none, does not match',
    'names the leaf for a narrow unit': 'for a narrow unit',
    'leaves a covered unit unrepaired': 'is not repaired',
}

#: What the handed-back build table's `error` row must say about the new rules.
_ERROR_ROW_ELEMENTS = {
    'judges a failure without a test by its files': 'judged by the files it names',
    'triages a build that stopped early': 'stopped early',
    'names the planned tests to the triage': _FIELD,
}

#: What the row's procedure must say about them.
_PROCEDURE_ELEMENTS = {
    'reads the early stop from the raw log': 'stopped early',
    'cites the completeness condition': 'condition 4',
    'reads the files of a failure without a test': 'the files it names',
    'tells the triage': _FIELD,
    'tells it for one owed task too': _ONE_OWED_TASK,
    'cites the dispatch': '§ "Verification-feedback triage"',
}

#: What the triage dispatch must say.
_DISPATCH_ELEMENTS = {
    'carries the field': 'planned_tests[',
    'names it only from a complete result': 'complete result',
    'tells it for one owed task too': _ONE_OWED_TASK,
    'takes the list of the leaf': 'from the leaf',
    'omits the line when there is none': 'omit the line',
    'cites the owner of the conditions': _SPLIT_FILE,
    'cites the triage rule': _TRIAGE_RULE_TITLE,
}

#: What the input table of the feedback workflow must say.
_FEEDBACK_INPUT_ELEMENTS = {
    'has the field': f'| {_FIELD} |',
    'cites the triage rule': _TRIAGE_RULE_TITLE,
    'creates no fix task': 'no fix task',
}

#: What the input table of the triage workflow must say.
_TRIAGE_INPUT_ELEMENTS = {'has the field': f'| {_FIELD} |', 'cites the rule': _TRIAGE_RULE_TITLE}

#: What the triage rule must say.
_TRIAGE_RULE_ELEMENTS = {
    'reads the field': _FIELD,
    'creates no fix task': _SETS_ASIDE,
    'leaves the finding unresolved': 'do not resolve it',
    'leaves the finding pending': 'stays `pending`',
    'asks for no replay': 'raises no `loop_back`',
    'triages every other finding': 'Every other finding is triaged as usual',
    'cites the owner of the conditions': _SPLIT_FILE,
}

#: What the breakable-test gate must say about a red narrow unit.
_NARROW_UNIT_ELEMENTS = {
    'keeps the rule': 'A red narrow unit is a failure of this gate',
    'knows the exception': _NARROW_UNIT_EXCEPTION,
    'cites the owning document': _SPLIT_FILE,
    'cites the owning section': _EXCEPTION_TITLE,
    'does not repair a planned failure': 'do not repair it',
    'still fails on another test': 'a planned and another test',
}

#: What the leaf's own passage must say.
_LEAF_ELEMENTS = {
    'cites the owning document': f'../phase-4-plan/standards/{_SPLIT_FILE}',
    'cites the owning section': _EXCEPTION_TITLE,
    'restates nothing': 'not restated here',
    'reads the raw log': 'raw log',
    'covers a narrow unit': 'narrow unit',
    'names the planned tests in its return': '`planned_tests[]`',
    'logs the decision': 'Planned-failure exception applied',
}

#: A sentence of a condition. It stands in the conditions' home and nowhere else.
_CONDITION_SENTENCES = ('subset of the tests enumerated', 'declared at planning time', _FILES_RULE, _FAILURE_LIMIT)

_DOCS = sorted(MARKETPLACE_ROOT.rglob('*.md'))

assert _DOCS, f'No markdown document found under {MARKETPLACE_ROOT} — the sweep would pass over an empty population'


# --- the passages -------------------------------------------------------------


def _section(text: str, heading: str) -> str:
    """Return the body under ``heading``, up to the next heading of its level or above, or nothing."""
    if f'{heading}\n' not in text:
        return ''
    level = len(heading) - len(heading.lstrip('#'))
    body = text.split(f'{heading}\n', 1)[1]
    stops = [body.find(f'\n{"#" * depth} ') for depth in range(1, level + 1)]
    return body[: min((stop for stop in stops if stop >= 0), default=len(body))]


def _between(text: str, start: str, end: str) -> str:
    assert text.count(start) == 1, f'expected {start!r} once, found {text.count(start)}'
    return text.split(start, 1)[1].split(end, 1)[0]


def _error_row(execution: str) -> str:
    rows = [
        line for line in execution.splitlines() if line.strip().startswith('| `error` | **Test the planned-failure')
    ]
    assert len(rows) == 1, f'expected one `error` row in the handed-back build table, found {len(rows)}'
    return rows[0]


def _passage(name: str, *, collapse: bool = True) -> str:
    """Return one passage of the contract, whitespace collapsed unless its blocks are wanted."""
    execution = _EXECUTION_MD.read_text(encoding='utf-8')
    passages = {
        'conditions': lambda: _section(_SPLIT_MD.read_text(encoding='utf-8'), f'## {_EXCEPTION_TITLE}'),
        'error-row': lambda: _error_row(execution),
        'procedure': lambda: _section(execution, _PROCEDURE_HEADING),
        'dispatch': lambda: _between(
            execution, '2. **Dispatch `verification-feedback`**', '3. **Consume the triage return**'
        ),
        'feedback-inputs': lambda: _section(_FEEDBACK_MD.read_text(encoding='utf-8'), '## Inputs'),
        'triage-inputs': lambda: _section(_TRIAGE_MD.read_text(encoding='utf-8'), '## Inputs'),
        'triage-rule': lambda: _section(_TRIAGE_MD.read_text(encoding='utf-8'), _TRIAGE_RULE_HEADING),
        'narrow-unit': lambda: _between(
            _EXECUTE_TASK.read_text(encoding='utf-8'),
            '2. **Run every narrow unit that resolves `per_task`, inline.**',
            '3. **Hand back only the wider run',
        ),
        'leaf': lambda: _between(
            _PHASE_5.read_text(encoding='utf-8'), f'{_LEAF_HEADING}\n', '**For infeasible blocks**'
        ),
    }
    text = passages[name]()
    return ' '.join(text.split()) if collapse else text


def _missing(text: str, elements: dict[str, str]) -> list[str]:
    """Name every contract element ``text`` does not state."""
    return [name for name, phrase in elements.items() if phrase not in text]


_CONTRACT = {
    'conditions': _CONDITION_ELEMENTS,
    'error-row': _ERROR_ROW_ELEMENTS,
    'procedure': _PROCEDURE_ELEMENTS,
    'dispatch': _DISPATCH_ELEMENTS,
    'feedback-inputs': _FEEDBACK_INPUT_ELEMENTS,
    'triage-inputs': _TRIAGE_INPUT_ELEMENTS,
    'triage-rule': _TRIAGE_RULE_ELEMENTS,
    'narrow-unit': _NARROW_UNIT_ELEMENTS,
    'leaf': _LEAF_ELEMENTS,
}

_CONTRACT_ELEMENTS = [(passage, element) for passage, elements in _CONTRACT.items() for element in elements]

assert _CONTRACT_ELEMENTS, 'No contract element listed — the damaged-passage control would run no case'


@pytest.mark.parametrize('passage', _CONTRACT)
def test_each_passage_states_its_whole_part_of_the_contract(passage):
    assert _missing(_passage(passage), _CONTRACT[passage]) == []


@pytest.mark.parametrize(('passage', 'element'), _CONTRACT_ELEMENTS)
def test_a_passage_losing_one_element_is_reported(passage, element):
    """Control: the shipped passage with a single element removed is no longer complete."""
    damaged = _passage(passage).replace(_CONTRACT[passage][element], '')

    assert element in _missing(damaged, _CONTRACT[passage])


def _homes(sentence: str, texts: dict[str, str]) -> list[str]:
    """Name every document that states ``sentence``."""
    return sorted(name for name, text in texts.items() if sentence in ' '.join(text.split()))


@pytest.mark.parametrize('sentence', _CONDITION_SENTENCES)
def test_each_condition_is_stated_in_its_home_and_nowhere_else(sentence):
    """Control: the same documents with the sentence copied into a second one name two homes."""
    texts = {path.relative_to(MARKETPLACE_ROOT).as_posix(): path.read_text(encoding='utf-8') for path in _DOCS}
    home = _SPLIT_MD.relative_to(MARKETPLACE_ROOT).as_posix()
    other = _PHASE_5.relative_to(MARKETPLACE_ROOT).as_posix()

    assert _homes(sentence, texts) == [home], f'{len(texts)} documents swept'
    copied = {**texts, other: f'{texts[other]}\n{sentence}\n'}
    assert _homes(sentence, copied) == sorted([home, other])


def _printed_commands(text: str, notation: str) -> list[list[str]]:
    """Return the arguments of every call to ``notation`` that a fenced block of ``text`` prints."""
    commands = []
    for block in re.findall(r'```bash\n(.*?)```', text, flags=re.DOTALL):
        for line in re.sub(r'\\\n\s*', ' ', block).splitlines():
            if notation in line:
                arguments = shlex.split(line.split(notation, 1)[1])
                commands.append([re.sub(r'\{plan_id\}', 'planned-failure', argument) for argument in arguments])
    return commands


@pytest.mark.parametrize('passage', ['procedure', 'leaf'])
def test_each_logging_command_a_changed_passage_prints_is_one_the_parser_takes(passage):
    """Both passages print the decision line, and the real parser reads it as written."""
    commands = _printed_commands(_passage(passage, collapse=False), 'plan-marshall:manage-logging:manage-logging')

    assert commands, f'the {passage} passage prints no logging command'
    for arguments in commands:
        parsed = parse_ns('plan-marshall', 'manage-logging', 'manage-logging.py', *arguments, register=False)
        assert parsed.plan_id == 'planned-failure'
        assert 'Planned-failure exception applied' in parsed.message


@pytest.mark.parametrize('passage', ['procedure', 'narrow-unit', 'dispatch', 'leaf'])
def test_no_changed_passage_prints_a_task_command_the_parser_refuses(passage):
    """Every `manage-tasks` call a changed passage prints is read by the real parser."""
    for arguments in _printed_commands(_passage(passage, collapse=False), 'plan-marshall:manage-tasks:manage-tasks'):
        filled = [re.sub(r'\{\w+\}', '1', argument) for argument in arguments]
        parsed = parse_ns('plan-marshall', 'manage-tasks', 'manage-tasks.py', *filled, register=False)
        assert parsed.plan_id == 'planned-failure'


# --- the decision, made with the rules the documents state ---------------------

_PLANNED_FILE = 'test/test_contract.py'
_PLANNED_TESTS = frozenset({f'{_PLANNED_FILE}::test_old_shape', f'{_PLANNED_FILE}::test_old_error'})
_PLANNED_FILES = frozenset({_PLANNED_FILE})
_OTHER_FILE = 'test/test_other.py'
_OTHER_TEST = f'{_OTHER_FILE}::test_unrelated'
_PRODUCTION_FILE = 'src/contract.py'

#: How a raw log shows each early stop, keyed by the sentence of the conditions that names it.
_EARLY_STOPS = {
    _SKIPPED_MODULE: re.compile(r'^\[(?:INFO|ERROR)\] \S.* \.{3,} SKIPPED\s*$', re.MULTILINE),
    _FAILURE_LIMIT: re.compile(r'^!+ .*stopping after \d+ failures? !+\s*$', re.MULTILINE),
}


@dataclass(frozen=True)
class _Result:
    """What an evaluator reads off a red build or a red narrow unit."""

    failing_tests: frozenset[str] = frozenset()
    #: The files each failure without a test names: a compile error, an import error at collection.
    unnamed_failures: tuple[frozenset[str], ...] = ()
    raw_log: str = ''


def _stopped_early(raw_log: str) -> bool:
    """Report an early stop the shipped conditions name and the raw log shows."""
    conditions = _passage('conditions')
    return any(mark.search(raw_log) for sentence, mark in _EARLY_STOPS.items() if sentence in conditions)


def _covered(result: _Result) -> bool:
    """Decide whether the exception covers ``result``, by the conditions as shipped."""
    conditions = _passage('conditions')
    assert _SUBSET_RULE in conditions, 'the conditions no longer state the subset rule'
    if _stopped_early(result.raw_log):
        return False
    if not result.failing_tests <= _PLANNED_TESTS:
        return False
    judged_by_files = _FILES_RULE in conditions
    return all(judged_by_files and files and files <= _PLANNED_FILES for files in result.unnamed_failures)


def _narrow_unit_is_repaired(result: _Result) -> bool:
    """Decide whether the leaf repairs a red narrow unit, by the gate as shipped."""
    gate = _passage('narrow-unit')
    refers = _NARROW_UNIT_EXCEPTION in gate and _SPLIT_FILE in gate and _EXCEPTION_TITLE in gate
    return not (refers and _covered(result))


def _finalize_owed(plan_id: str, *, complete: bool) -> dict:
    call = _finalize_step_ns(plan_id=plan_id, task=1, step=1, outcome='done')
    call.verification_owed = True
    call.verification_complete = complete
    result: dict = cmd_finalize_step(call)
    return result


def _plan_with_owed_implementation(plan_id: str) -> None:
    """Compose an implementation task held open by its owed build, then its test task."""
    add_basic_task(plan_id=plan_id, title='Change the contract', deliverable=1, steps=[_PRODUCTION_FILE])
    add_basic_task(
        plan_id=plan_id, title='Rewrite the pinned tests', deliverable=1, steps=[_PLANNED_FILE], depends_on='TASK-1'
    )
    assert _finalize_owed(plan_id, complete=False)['verification_owed'] is True


def _error_row_outcome(plan_id: str, result: _Result) -> str:
    """Run the `error` row for one owed task: the owed close when covered, otherwise triage."""
    _plan_with_owed_implementation(plan_id)
    if not _covered(result):
        return 'triage'
    assert _finalize_owed(plan_id, complete=True)['task_status'] == 'done'
    return 'closed'


def _still_owed(plan_id: str) -> bool:
    """Report whether the implementation task is still held open by its owed build."""
    args = parse_ns(
        'plan-marshall', 'manage-tasks', 'manage-tasks.py', 'loop-exit-guard', '--plan-id', plan_id, register=False
    )
    status = cmd_read(_read_ns(plan_id=plan_id, number=1))['task']['status']
    return status == 'in_progress' and list(cmd_loop_exit_guard(args)['owed_ids']) == [1]


def _released(plan_id: str) -> bool:
    """Report whether the test task can run."""
    chosen = cmd_next(_next_ns(plan_id=plan_id))['next']
    return chosen is not None and chosen['task_number'] == 2


# --- a build that stopped early -------------------------------------------------


def _maven_logs() -> tuple[str, str]:
    """A fail-at-end reactor log, and the same log with its last module skipped."""
    complete = _MAVEN_FAIL_AT_END_LOG.read_text(encoding='utf-8')
    row = '[ERROR] c .................................................. FAILURE [  0.388 s]'
    assert complete.count(row) == 1
    skipped = complete.replace(row, '[INFO] c .................................................. SKIPPED')
    return complete, skipped


def _maven_result(log: str, tmp_path) -> tuple[list[str], object, str]:
    path = tmp_path / 'maven.log'
    path.write_text(log, encoding='utf-8')
    issues, summary, status = _maven_cmd_parse.parse_log(path)
    return [issue.message for issue in issues], summary, status


def test_a_build_with_a_skipped_module_does_not_close_an_owed_task_as_planned(plan_context, tmp_path):
    """The control is the same log with that module built: its task closes and the test task is free."""
    complete, skipped = _maven_logs()

    closed = _error_row_outcome('reactor-complete', _Result(failing_tests=_PLANNED_TESTS, raw_log=complete))
    held = _error_row_outcome('reactor-skipped', _Result(failing_tests=_PLANNED_TESTS, raw_log=skipped))

    assert closed == 'closed'
    assert _released('reactor-complete')
    assert held == 'triage'
    assert _still_owed('reactor-skipped')
    assert not _still_owed('reactor-complete')
    assert not _released('reactor-skipped')


def test_the_maven_result_does_not_show_a_skipped_module(tmp_path):
    """Why the evaluator reads the raw log: the parsed result of both logs is the same."""
    complete, skipped = _maven_logs()

    assert _maven_result(skipped, tmp_path) == _maven_result(complete, tmp_path)
    assert _EARLY_STOPS[_SKIPPED_MODULE].search(skipped)
    assert not _EARLY_STOPS[_SKIPPED_MODULE].search(complete)


_PYTEST_LOG = """============================= test session starts ==============================
collected 3 items

test/test_contract.py F

=================================== FAILURES ===================================
________________________________ test_old_shape ________________________________

    def test_old_shape():
>       assert shape() == 'old'
E       AssertionError: assert 'new' == 'old'

test/test_contract.py:7: AssertionError
=========================== short test summary info ============================
FAILED test/test_contract.py::test_old_shape - AssertionError: assert 'new' == 'old'
{stop}============================== 1 failed in 0.12s ===============================
"""
_PYTEST_STOP = '!!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!!!\n'


def _pytest_result(log: str, tmp_path) -> _Result:
    """Read the failing set of a test log with the real parser."""
    path = tmp_path / 'pytest.log'
    path.write_text(log, encoding='utf-8')
    sliced = _pyproject_cmd_parse.slice_failure_details(path, failures_detail=True)
    assert sliced['status'] == 'success'
    failing = frozenset(f'{failure["file"]}::{failure["test"]}' for failure in sliced['failures'])
    assert failing, 'the parser read no failing test out of the log'
    return _Result(failing_tests=failing, raw_log=log)


def test_a_test_run_ended_by_its_failure_limit_does_not_close_an_owed_task_as_planned(plan_context, tmp_path):
    """The control is the same run without the limit: the parser reads the same failing test from both."""
    whole = _pytest_result(_PYTEST_LOG.format(stop=''), tmp_path)
    limited = _pytest_result(_PYTEST_LOG.format(stop=_PYTEST_STOP), tmp_path)
    assert limited.failing_tests == whole.failing_tests

    assert _error_row_outcome('run-whole', whole) == 'closed'
    assert _error_row_outcome('run-limited', limited) == 'triage'
    assert _still_owed('run-limited')


def test_the_python_result_does_not_show_a_failure_limit(tmp_path):
    """Why the evaluator reads the raw log: the parser returns the same result with and without the stop."""
    results = []
    for stop in ('', _PYTEST_STOP):
        path = tmp_path / 'pytest.log'
        path.write_text(_PYTEST_LOG.format(stop=stop), encoding='utf-8')
        issues, summary, status = _pyproject_cmd_parse.parse_log(path)
        results.append(([issue.message for issue in issues], summary, status))

    assert results[0] == results[1]
    assert results[0][0], 'the parser read no failure out of the log'


# --- a failure that names no test ----------------------------------------------


def test_a_compile_error_in_a_planned_test_file_closes_the_owed_task_as_planned(plan_context):
    """The control names a production file beside the test file: it goes to triage and the task stays owed."""
    planned_only = _Result(unnamed_failures=(frozenset({_PLANNED_FILE}),))
    with_production = _Result(unnamed_failures=(frozenset({_PLANNED_FILE, _PRODUCTION_FILE}),))

    assert _error_row_outcome('compile-planned', planned_only) == 'closed'
    assert _released('compile-planned')
    assert _error_row_outcome('compile-production', with_production) == 'triage'
    assert _still_owed('compile-production')
    assert not _released('compile-production')


@pytest.mark.parametrize(
    'files',
    [frozenset(), frozenset({_OTHER_FILE}), frozenset({_PRODUCTION_FILE})],
    ids=['no-file', 'another-test-file', 'a-production-file'],
)
def test_a_failure_without_a_test_that_names_another_file_or_none_goes_to_triage(files):
    """A pin: these went to triage before the files were read, and they still do."""
    assert not _covered(_Result(unnamed_failures=(files,)))


# --- a narrow unit the leaf runs itself ----------------------------------------


def test_a_narrow_unit_red_on_planned_tests_only_is_not_repaired():
    """The control is the same unit with one further failing test, which the leaf repairs."""
    planned_only = _Result(failing_tests=frozenset(sorted(_PLANNED_TESTS)[:1]))
    with_another = _Result(failing_tests=planned_only.failing_tests | {_OTHER_TEST})

    assert not _narrow_unit_is_repaired(planned_only)
    assert _narrow_unit_is_repaired(with_another)


# --- a triage beside planned failures ------------------------------------------

_TRIAGE_PLAN = 'planned-beside-regression'


def _file_failures(*files: str) -> None:
    issues = [
        Issue(file=file, line=7, message=f'AssertionError in {file}', severity='error', category='test_failure')
        for file in files
    ]
    stored = _store_build_findings(plan_id=_TRIAGE_PLAN, tool_name='python', issues=issues, command_str='verify')
    assert stored[2] == []


def _pending() -> list[dict]:
    result = query_findings(_TRIAGE_PLAN, resolution='pending')
    assert result['status'] == 'success'
    return list(result['findings'])


def _owed_count() -> int:
    args = parse_ns(
        'plan-marshall', 'manage-tasks', 'manage-tasks.py', 'loop-exit-guard', '--plan-id', _TRIAGE_PLAN, register=False
    )
    return len(cmd_loop_exit_guard(args)['owed_ids'])


def _planned_files_told() -> frozenset[str] | None:
    """Return what the dispatch tells the triage, by the procedure as shipped."""
    procedure = _passage('procedure')
    if _ONE_OWED_TASK in procedure or _owed_count() > 1:
        return _PLANNED_FILES
    assert 'another owed task of the same build' in procedure, 'the procedure states no rule for the planned tests'
    return None


def _triage(told: frozenset[str] | None, *, next_task: int) -> list[str]:
    """Triage every pending finding as FIX, except those the shipped rule sets aside; return the files fixed."""
    rule = _passage('triage-rule')
    set_aside = told if told is not None and _FIELD in rule and _SETS_ASIDE in rule else frozenset()
    fixed = []
    for finding in _pending():
        if finding['file_path'] in set_aside:
            continue
        file = finding['file_path']
        add_basic_task(plan_id=_TRIAGE_PLAN, title=f'Fix {file}', deliverable=0, steps=[file], origin='fix')
        resolved = resolve_finding(
            _TRIAGE_PLAN, str(finding['hash_id']), 'fixed', detail=f'TASK-{next_task}', fix_task_number=next_task
        )
        assert resolved['status'] == 'success'
        fixed.append(finding['file_path'])
        next_task += 1
    return fixed


@pytest.fixture
def one_owed_task(plan_context) -> str:
    """One owed implementation task whose red build holds a planned failure and a regression."""
    plan_context.plan_dir_for(_TRIAGE_PLAN)
    add_basic_task(plan_id=_TRIAGE_PLAN, title='Change the contract', deliverable=1, steps=[_PRODUCTION_FILE])
    add_basic_task(
        plan_id=_TRIAGE_PLAN,
        title='Rewrite the pinned tests',
        deliverable=1,
        steps=[_PLANNED_FILE],
        depends_on='TASK-1',
    )
    call = _finalize_step_ns(plan_id=_TRIAGE_PLAN, task=1, step=1, outcome='done')
    call.verification_owed = True
    assert cmd_finalize_step(call)['verification_owed'] is True
    _file_failures(_PLANNED_FILE, _OTHER_FILE)
    assert sorted(finding['file_path'] for finding in _pending()) == [_PLANNED_FILE, _OTHER_FILE]
    return _TRIAGE_PLAN


def test_a_triage_over_planned_failures_and_one_regression_creates_one_fix_task(one_owed_task):
    """One task is owed. The fix task is the regression's, and the planned finding stays pending."""
    assert _owed_count() == 1
    result = _Result(failing_tests=frozenset(sorted(_PLANNED_TESTS)[:1]) | {_OTHER_TEST})
    assert not _covered(result), 'a regression beside the planned failures must reach triage'

    fixed = _triage(_planned_files_told(), next_task=3)

    assert fixed == [_OTHER_FILE]
    assert [finding['file_path'] for finding in _pending()] == [_PLANNED_FILE]
    assert _pending()[0].get('fix_task_number') is None


def test_a_triage_that_is_told_nothing_fixes_the_planned_failure_too(one_owed_task):
    """Control: the same findings without the list get a fix task each."""
    fixed = _triage(None, next_task=3)

    assert sorted(fixed) == [_PLANNED_FILE, _OTHER_FILE]
    assert _pending() == []
