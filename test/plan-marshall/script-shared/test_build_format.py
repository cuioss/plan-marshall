#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for build_format.py module."""

import json

import _build_format as _build_format_mod
import _build_parse as _build_parse_mod
import pytest
from toon_parser import parse_toon

CORE_FIELDS = _build_format_mod.CORE_FIELDS
EXTRA_FIELDS = _build_format_mod.EXTRA_FIELDS
format_json = _build_format_mod.format_json
format_toon = _build_format_mod.format_toon

POPULATION_UNMEASURED = _build_parse_mod.POPULATION_UNMEASURED
SEVERITY_ERROR = _build_parse_mod.SEVERITY_ERROR
SEVERITY_WARNING = _build_parse_mod.SEVERITY_WARNING
Issue = _build_parse_mod.Issue
UnitTestSummary = _build_parse_mod.UnitTestSummary

#: The log path the success rendering asserts verbatim, so the table and the
#: expected fragment cannot drift apart.
SUCCESS_LOG_FILE = '.plan/local/plans/my-plan/build-results/default/maven.log'


def _result(**overrides) -> dict:
    """A failed-build result carrying the five core fields, plus any overrides.

    Every rendering case starts from the same core envelope and states only what
    it varies, so a row reads as the difference it is about rather than as a
    twentieth copy of the same five keys.
    """
    return {
        'status': 'error',
        'exit_code': 1,
        'duration_seconds': 23,
        'log_file': '/path/to/log',
        'command': './mvnw clean verify',
        **overrides,
    }


def _success_result(**overrides) -> dict:
    """A green-build result: the same envelope with a zero exit and a longer run."""
    return _result(status='success', exit_code=0, duration_seconds=45, **overrides)


def test_core_fields_order():
    """CORE_FIELDS has expected fields in order."""
    expected = ['status', 'exit_code', 'duration_seconds', 'log_file', 'command']
    assert CORE_FIELDS == expected


def test_extra_fields():
    """EXTRA_FIELDS contains expected fields."""
    assert 'error' in EXTRA_FIELDS
    assert 'timeout_used_seconds' in EXTRA_FIELDS


def test_a_structured_section_renders_as_a_nested_block():
    """A dict-valued section is rendered structurally, not dropped by the whitelist.

    This is the behaviour the old ``STRUCTURED_FIELDS`` literal only claimed: the
    formatter must actually emit every structured section it handles, which the
    nested-block round trip proves.
    """
    from _build_format import format_toon
    from toon_parser import parse_toon

    rendered = format_toon(
        {'status': 'error', 'findings_bound': {'cap': 50, 'grouped_issues': 2, 'suppressed_issues': 1}}
    )
    parsed = parse_toon(rendered)

    assert parsed['findings_bound']['grouped_issues'] == 2


#: The applied-bound triple a ``timeout`` or ``killed`` result carries: the bound
#: the run was measured against, where that bound came from, and the key a
#: learned bound is stored under. The key holds a colon on purpose — it is the
#: shape every real command key has, and the one a naive serializer mangles.
_APPLIED_BOUND_FIELDS = {
    'timeout_used_seconds': 1800,
    'timeout_source': 'daemon_default',
    'command_key': 'python:module_tests',
}

_NON_FINISH_STATUSES = ['timeout', 'killed']


def test_applied_bound_fields_are_whitelisted_for_toon():
    """``EXTRA_FIELDS`` is a whitelist and omission is silent, so each is pinned."""
    for field in _APPLIED_BOUND_FIELDS:
        assert field in EXTRA_FIELDS, f'{field} is dropped from TOON output unless it is whitelisted'


@pytest.mark.parametrize('status', _NON_FINISH_STATUSES)
def test_applied_bound_fields_survive_toon_and_agree_with_json(status):
    """The triple reaches a TOON consumer with the values the JSON path carries."""
    result = _result(status=status, exit_code=-1, error=status, **_APPLIED_BOUND_FIELDS)

    from_toon = parse_toon(format_toon(result))
    from_json = json.loads(format_json(result))

    for field, expected in _APPLIED_BOUND_FIELDS.items():
        assert from_toon[field] == expected
        assert from_json[field] == expected


@pytest.mark.parametrize('status', _NON_FINISH_STATUSES)
def test_absent_applied_bound_fields_are_rendered_by_neither_format(status):
    """CONTROL: an unknown bound stays absent rather than rendering as a value."""
    result = _result(status=status, exit_code=-1, error=status)

    from_toon = parse_toon(format_toon(result))
    from_json = json.loads(format_json(result))

    for field in _APPLIED_BOUND_FIELDS:
        assert field not in from_toon
        assert field not in from_json


#: ``(result, the fragments the rendering must contain)``. The Issue / summary
#: rows sit beside their plain-dict twins on purpose: the formatter accepts both
#: shapes, and a row for only one of them would leave the object path uncovered.
_TOON_RENDERING_CASES = [
    (
        _success_result(log_file=SUCCESS_LOG_FILE),
        [
            'status: success',
            'exit_code: 0',
            'duration_seconds: 45',
            f'log_file: {SUCCESS_LOG_FILE}',
            'command: ./mvnw clean verify',
        ],
    ),
    (_success_result(wrapper='./mvnw'), ['wrapper: ./mvnw']),
    (_result(error='build_failed'), ['status: error', 'error: build_failed']),
    (
        _result(
            error='build_failed',
            errors=[
                {
                    'file': 'src/Main.java',
                    'line': 15,
                    'message': 'cannot find symbol',
                    'category': 'compilation',
                },
                {
                    'file': 'src/Test.java',
                    'line': 42,
                    'message': 'test failed',
                    'category': 'test_failure',
                },
            ],
        ),
        [
            'errors[2]{file,line,message,category}:',
            '  src/Main.java,15,cannot find symbol,compilation',
            '  src/Test.java,42,test failed,test_failure',
        ],
    ),
    (
        _result(
            errors=[
                Issue(
                    file='src/Main.java',
                    line=15,
                    message='cannot find symbol',
                    severity=SEVERITY_ERROR,
                    category='compilation',
                ),
            ]
        ),
        [
            'errors[1]{file,line,message,category}:',
            '  src/Main.java,15,cannot find symbol,compilation',
        ],
    ),
    (
        _result(
            errors=[
                {
                    'file': 'pom.xml',
                    'line': None,
                    'message': 'dependency error',
                    'category': 'dependency',
                },
            ]
        ),
        ['  pom.xml,-,dependency error,dependency'],
    ),
    (
        _result(warnings=[{'file': 'pom.xml', 'line': None, 'message': 'deprecated version'}]),
        ['warnings[1]{file,line,message}:', '  pom.xml,-,deprecated version'],
    ),
    (
        _result(
            warnings=[
                {
                    'file': 'pom.xml',
                    'line': None,
                    'message': 'deprecated version',
                    'accepted': False,
                },
                {
                    'file': 'src/Util.java',
                    'line': 10,
                    'message': 'unchecked cast',
                    'accepted': True,
                },
            ]
        ),
        [
            'warnings[2]{file,line,message,accepted}:',
            '  pom.xml,-,deprecated version,',
            '  src/Util.java,10,unchecked cast,[accepted]',
        ],
    ),
    (
        _result(
            warnings=[
                Issue(
                    file='pom.xml',
                    line=None,
                    message='deprecated version',
                    severity=SEVERITY_WARNING,
                    accepted=True,
                ),
            ]
        ),
        ['warnings[1]{file,line,message,accepted}:', '[accepted]'],
    ),
    (
        _result(tests={'passed': 10, 'failed': 2, 'skipped': 1}),
        ['tests:', '  passed: 10', '  failed: 2', '  skipped: 1'],
    ),
    (
        _result(tests=UnitTestSummary(passed=10, failed=2, skipped=1, total=13)),
        ['tests:', '  passed: 10', '  failed: 2', '  skipped: 1'],
    ),
    (
        _result(
            status='timeout',
            exit_code=-1,
            duration_seconds=300,
            error='timeout',
            timeout_used_seconds=300,
        ),
        ['status: timeout', 'error: timeout', 'timeout_used_seconds: 300'],
    ),
]

_TOON_RENDERING_IDS = [
    'success-core-fields',
    'extra-field-after-the-core-fields',
    'error-field-on-an-error-result',
    'errors-list-of-dicts',
    'errors-list-of-issue-objects',
    'error-row-with-a-null-line-renders-a-dash',
    'warnings-actionable-mode-has-no-accepted-column',
    'warnings-structured-mode-carries-the-accepted-column',
    'warnings-list-of-issue-objects',
    'tests-summary-as-a-dict',
    'tests-summary-as-a-unit-test-summary-object',
    'timeout-result',
]


@pytest.mark.parametrize('result,fragments', _TOON_RENDERING_CASES, ids=_TOON_RENDERING_IDS)
def test_format_toon_renders(result: dict, fragments: list[str]):
    output = format_toon(result)

    for fragment in fragments:
        assert fragment in output, output


def test_format_toon_success_field_order():
    """Fields appear in correct order."""
    result = {
        'command': './mvnw clean verify',
        'status': 'success',
        'log_file': SUCCESS_LOG_FILE,
        'exit_code': 0,
        'duration_seconds': 45,
    }
    output = format_toon(result)
    lines = output.split('\n')

    assert lines[0].startswith('status: ')
    assert lines[1].startswith('exit_code: ')
    assert lines[2].startswith('duration_seconds: ')
    assert lines[3].startswith('log_file: ')
    assert lines[4].startswith('command: ')


#: ``(empty section payload, the token that must NOT appear)``. An empty section
#: is omitted rather than rendered as a zero-length block, so the assertion is an
#: absence in each row.
_EMPTY_SECTION_CASES = [
    ({'errors': []}, 'errors'),
    ({'warnings': []}, 'warnings'),
    ({'tests': {}}, 'tests:'),
]

_EMPTY_SECTION_IDS = ['empty-errors-list', 'empty-warnings-list', 'empty-tests-dict']


@pytest.mark.parametrize('section,absent', _EMPTY_SECTION_CASES, ids=_EMPTY_SECTION_IDS)
def test_format_toon_omits_an_empty_section(section: dict, absent: str):
    output = format_toon(_success_result(**section))

    assert absent not in output, output


#: ``(summary, the tests block a TOON consumer must read back)``. Each row sets
#: one optional summary field the JSON path has always carried; the TOON block
#: must carry it too, or the default output withholds what the parser computed.
_OPTIONAL_TESTS_FIELD_CASES = [
    (
        UnitTestSummary(passed=724, failed=1, skipped=2, total=727, by_runner={'surefire': 718, 'failsafe': 7}),
        {'passed': 724, 'failed': 1, 'skipped': 2, 'by_runner': {'surefire': 718, 'failsafe': 7}},
    ),
    (
        UnitTestSummary(passed=339, failed=1, skipped=0, total=340, population=POPULATION_UNMEASURED),
        {'passed': 339, 'failed': 1, 'skipped': 0, 'population': POPULATION_UNMEASURED},
    ),
]

_OPTIONAL_TESTS_FIELD_IDS = ['by-runner-breakdown', 'unmeasured-population']


@pytest.mark.parametrize('summary,expected', _OPTIONAL_TESTS_FIELD_CASES, ids=_OPTIONAL_TESTS_FIELD_IDS)
def test_optional_tests_fields_survive_toon_and_agree_with_json(summary, expected):
    """An optional summary field reaches a TOON consumer with the JSON path's value."""
    result = _result(error='build_failed', tests=summary)

    from_toon = parse_toon(format_toon(result))['tests']
    from_json = json.loads(format_json(result))['tests']

    assert from_toon == expected
    for field, value in expected.items():
        assert from_json[field] == value


#: ``(summary, the exact trailing tests block)``. Summaries that set neither
#: ``by_runner`` nor ``population`` — every Gradle, npm and pytest summary, and a
#: measured Maven one — must render exactly the block they rendered before those
#: fields existed. An empty ``by_runner`` attributes nothing and is not rendered.
_UNCHANGED_TESTS_BLOCK_CASES = [
    (
        UnitTestSummary(passed=10, failed=2, skipped=1, total=13),
        'tests:\n  passed: 10\n  failed: 2\n  skipped: 1',
    ),
    (
        UnitTestSummary(passed=10, failed=0, skipped=4, total=14, duration_seconds=412.87),
        'tests:\n  passed: 10\n  failed: 0\n  skipped: 4\n  duration_seconds: 412.87',
    ),
    (
        UnitTestSummary(passed=10, failed=2, skipped=1, total=13, by_runner={}),
        'tests:\n  passed: 10\n  failed: 2\n  skipped: 1',
    ),
]

_UNCHANGED_TESTS_BLOCK_IDS = ['three-count-summary', 'summary-with-a-tool-duration', 'empty-by-runner']


@pytest.mark.parametrize('summary,block', _UNCHANGED_TESTS_BLOCK_CASES, ids=_UNCHANGED_TESTS_BLOCK_IDS)
def test_control_summary_without_optional_fields_renders_unchanged(summary, block):
    output = format_toon(_result(error='build_failed', tests=summary))

    assert output.endswith(f'\n{block}'), output
    assert 'by_runner' not in output
    assert 'population' not in output


def test_format_json_success_basic():
    """Formats success result as JSON."""
    parsed = json.loads(format_json(_success_result()))

    assert parsed['status'] == 'success'
    assert parsed['exit_code'] == 0
    assert parsed['duration_seconds'] == 45


def test_format_json_with_errors():
    """Formats error result with errors list."""
    result = _result(errors=[{'file': 'src/Main.java', 'line': 15, 'message': 'cannot find symbol'}])

    parsed = json.loads(format_json(result))

    assert len(parsed['errors']) == 1
    assert parsed['errors'][0]['file'] == 'src/Main.java'


def test_format_json_with_issue_objects():
    """Converts Issue objects to dicts."""
    result = _result(
        errors=[
            Issue(
                file='src/Main.java',
                line=15,
                message='cannot find symbol',
                severity=SEVERITY_ERROR,
                category='compilation',
            ),
        ]
    )

    parsed = json.loads(format_json(result))

    assert parsed['errors'][0]['file'] == 'src/Main.java'
    assert parsed['errors'][0]['severity'] == 'error'
    assert parsed['errors'][0]['category'] == 'compilation'


def test_format_json_with_testsummary_object():
    """Converts UnitTestSummary object to dict."""
    result = _result(tests=UnitTestSummary(passed=10, failed=2, skipped=1, total=13))

    parsed = json.loads(format_json(result))

    assert parsed['tests']['passed'] == 10
    assert parsed['tests']['failed'] == 2
    assert parsed['tests']['skipped'] == 1
    assert parsed['tests']['total'] == 13


def test_format_json_indentation():
    """Produces indented JSON."""
    output = format_json({'status': 'success', 'exit_code': 0}, indent=2)

    assert '\n' in output
    assert '  ' in output


def test_format_json_valid():
    """Output is valid JSON."""
    result = _result(
        error='build_failed',
        errors=[
            Issue(
                file='src/Main.java',
                line=15,
                message='cannot find symbol',
                severity=SEVERITY_ERROR,
                category='compilation',
            ),
        ],
        warnings=[
            Issue(
                file='pom.xml',
                line=None,
                message='deprecated',
                severity=SEVERITY_WARNING,
                accepted=True,
            ),
        ],
        tests=UnitTestSummary(passed=10, failed=2, skipped=1, total=13),
    )

    parsed = json.loads(format_json(result))

    assert isinstance(parsed, dict)
