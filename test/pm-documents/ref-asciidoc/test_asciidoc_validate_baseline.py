#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for ``asciidoc validate --baseline-ref``: only the findings absent at the ref are reported.

``test_asciidoc_validate_baseline_unusable.py`` covers a ref, or a file at the ref, that cannot be used.
"""

from pathlib import Path

import pytest
from _validate_baseline_fixtures import (
    CLEAN,
    HEADER,
    NEW,
    OLD,
    SCRIPT_PATH,
    commit,
    git,
    repo,
    reported,
    validate,
)

from conftest import run_script

OLD_XREF = 'See <<old.adoc>>.\n\n'
NEW_XREF = 'See <<new.adoc>>.\n\n'
LONG_LEAD = 'A leading line that is longer than fifty characters and ends in '


# =============================================================================
# The matching rule: file, type and content, matched by count
# =============================================================================


@pytest.mark.parametrize(
    ('at_ref', 'now', 'expected_new', 'expected_total'),
    [
        (HEADER + OLD, HEADER + OLD, [], 1),
        (HEADER + OLD, HEADER + OLD + NEW, ['New intro:'], 2),
        (HEADER + OLD, HEADER + 'Inserted.\n\nMore.\n\n' + OLD, [], 1),
        (HEADER + OLD, HEADER + NEW + OLD, ['New intro:'], 2),
        (HEADER + OLD, HEADER + OLD + OLD, ['Old intro:'], 2),
        (HEADER + OLD + OLD, HEADER + OLD + OLD, [], 2),
        (HEADER + OLD + OLD, HEADER + OLD, [], 1),
        (HEADER + OLD, HEADER + NEW, ['New intro:'], 1),
        (HEADER + OLD, HEADER + OLD.replace('old item', 'edited item'), ['Old intro:'], 1),
        (
            HEADER + LONG_LEAD + 'one:\n* item\n',
            HEADER + LONG_LEAD + 'two:\n* item\n',
            [LONG_LEAD[:50]],
            1,
        ),
        (HEADER + OLD_XREF, HEADER + 'Inserted.\n\n' + OLD_XREF, [], 1),
        (HEADER + OLD_XREF, HEADER + OLD_XREF + NEW_XREF, ['<<new.adoc>>'], 2),
        (HEADER + OLD_XREF, HEADER + NEW_XREF, ['<<new.adoc>>'], 1),
        (CLEAN.replace(':sectnums:\n', ''), CLEAN.replace(':sectnums:\n', ''), [], 1),
        (CLEAN, CLEAN.replace(':sectnums:\n', ''), [':sectnums:'], 1),
        (CLEAN, CLEAN, [], 0),
    ],
    ids=[
        'an-old-finding-is-not-new',
        'a-finding-added-beside-an-old-one-is-new',
        'an-old-finding-moved-by-an-insertion-is-not-new',
        'an-inserted-finding-is-new-while-the-one-it-moved-is-not',
        'a-second-copy-of-an-old-finding-is-new',
        'two-copies-at-the-ref-cover-two-copies-now',
        'a-removed-copy-reports-nothing',
        'a-replaced-finding-is-new-at-an-unchanged-count',
        'an-edited-list-line-is-new-content',
        'a-difference-behind-the-context-cut-is-new-content',
        'an-old-reference-moved-by-an-insertion-is-not-new',
        'a-reference-added-beside-an-old-one-is-new',
        'a-replaced-reference-is-new-at-an-unchanged-count',
        'an-attribute-missing-at-the-ref-too-is-not-new',
        'an-attribute-dropped-since-the-ref-is-new',
        'a-clean-file-reports-nothing',
    ],
)
def test_only_findings_absent_at_the_ref_are_reported(repo, at_ref, now, expected_new, expected_total):
    """The reported findings, the counts and the status all follow from what the ref already held."""
    page = repo / 'page.adoc'
    page.write_text(at_ref, encoding='utf-8')
    commit(repo)
    page.write_text(now, encoding='utf-8')

    result = validate(repo)

    assert reported(result) == expected_new
    assert result['summary']['total_findings'] == expected_total
    assert result['summary']['new_findings'] == len(expected_new)
    assert result['summary']['undecided_findings'] == 0
    assert result['status'] == ('non_compliant' if expected_new else 'success')
    assert result['unreadable_at_ref'] == []


def test_a_new_finding_carries_its_current_line(repo):
    """A reported finding is addressed in the file as it stands, not as it stood at the ref."""
    page = repo / 'page.adoc'
    page.write_text(HEADER + OLD, encoding='utf-8')
    commit(repo)
    page.write_text(HEADER + OLD + NEW + NEW_XREF, encoding='utf-8')

    result = validate(page)

    lines = page.read_text(encoding='utf-8').split('\n')
    assert result['files'] == [
        {
            'file': str(page),
            'errors': 0,
            'warnings': 2,
            'issues': [
                {
                    'type': 'list_formatting',
                    'severity': 'warning',
                    'line': lines.index('* new item') + 1,
                    'list_type': 'unordered',
                    'context': 'New intro:',
                },
                {
                    'type': 'deprecated_xref',
                    'severity': 'warning',
                    'line': lines.index('See <<new.adoc>>.') + 1,
                    'reference': '<<new.adoc>>',
                },
            ],
        }
    ]


@pytest.mark.parametrize(
    ('ending_at_ref', 'ending_now'),
    [('\n', '\r\n'), ('\r\n', '\n'), ('\n', '\n')],
    ids=['converted-on-checkout', 'converted-in-the-blob', 'same'],
)
def test_a_line_ending_difference_is_not_a_content_difference(repo, ending_at_ref, ending_now):
    """A checkout may convert line endings, so the blob and the file compare by line content."""
    page = repo / 'page.adoc'
    page.write_bytes((HEADER + OLD).replace('\n', ending_at_ref).encode())
    commit(repo)
    page.write_bytes((HEADER + OLD).replace('\n', ending_now).encode())

    result = validate(page)

    assert result['summary']['total_findings'] == 1
    assert reported(result) == []


# =============================================================================
# What the comparison reads: the named commit, the same path, that repository
# =============================================================================


@pytest.mark.parametrize(
    ('ref', 'expected_new'), [('HEAD~1', ['New intro:']), ('HEAD', [])], ids=['older-commit', 'newest-commit']
)
def test_the_comparison_reads_the_named_commit(repo, ref, expected_new):
    """A finding committed after the ref is new against it, and old against the commit that added it."""
    page = repo / 'page.adoc'
    page.write_text(HEADER + OLD, encoding='utf-8')
    commit(repo)
    page.write_text(HEADER + OLD + NEW, encoding='utf-8')
    commit(repo)

    result = validate(repo, ref)

    assert reported(result) == expected_new


@pytest.mark.parametrize(
    ('path_at_ref', 'expected_new'),
    [('page.adoc', 0), (None, 1), ('before.adoc', 1), ('other/page.adoc', 1)],
    ids=['same-path', 'new-file', 'renamed-file', 'same-name-in-another-directory'],
)
def test_a_file_the_ref_does_not_hold_has_only_new_findings(repo, path_at_ref, expected_new):
    """The path is compared as it is, so a rename makes every finding of the file new."""
    if path_at_ref:
        at_ref = repo / path_at_ref
        at_ref.parent.mkdir(exist_ok=True)
        at_ref.write_text(HEADER + OLD, encoding='utf-8')
        commit(repo)
        at_ref.unlink()
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')

    result = validate(repo)

    assert result['summary']['total_findings'] == 1
    assert result['summary']['new_findings'] == expected_new
    assert result['unreadable_at_ref'] == [], 'an absent file is not an unreadable one'


def test_a_relative_path_below_the_repository_root_finds_its_baseline(repo, monkeypatch):
    """The ref is read at the repository path, whatever directory the call was made from."""
    page = repo / 'docs' / 'guide' / 'page ü.adoc'
    page.parent.mkdir(parents=True)
    page.write_text(HEADER + OLD, encoding='utf-8')
    commit(repo)
    page.write_text(HEADER + OLD + NEW, encoding='utf-8')
    monkeypatch.chdir(repo / 'docs')

    result = validate(Path('guide'))

    assert reported(result) == ['New intro:']


def test_the_path_decides_the_repository_not_the_environment(repo, tmp_path, monkeypatch):
    """A git hook exports GIT_DIR for its own repository; the baseline is that of the path."""
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')
    commit(repo)
    expected = git(repo, 'rev-parse', 'HEAD')
    other = tmp_path / 'other'
    other.mkdir()
    git(other, 'init', '-q')
    monkeypatch.setenv('GIT_DIR', str(other / '.git'))

    result = validate(repo)

    assert result.get('baseline_commit') == expected


# =============================================================================
# Side effects, the unchanged default, and the command line
# =============================================================================


def test_the_comparison_leaves_working_tree_and_index_alone(repo):
    """The old content is read from the object store; staged and unstaged edits both survive."""
    page = repo / 'page.adoc'
    page.write_text(CLEAN, encoding='utf-8')
    commit(repo)
    page.write_text(HEADER + OLD, encoding='utf-8')
    git(repo, 'add', '-A')
    page.write_text(HEADER + OLD + NEW, encoding='utf-8')
    index = repo / '.git' / 'index'
    before = (index.read_bytes(), page.read_bytes(), sorted(repo.iterdir()))

    result = validate(repo)

    assert result['summary']['new_findings'] == 2
    assert (index.read_bytes(), page.read_bytes(), sorted(repo.iterdir())) == before


def test_without_the_option_every_finding_is_reported_in_the_plain_shape(repo):
    """The default output is a literal contract: no baseline field, and old findings listed."""
    page = repo / 'page.adoc'
    page.write_text(HEADER.replace(':sectnums:\n', '') + OLD + OLD_XREF, encoding='utf-8')
    commit(repo)

    result = validate(page, ref=None)

    assert result.pop('timestamp')
    assert result == {
        'status': 'non_compliant',
        'directory': str(page),
        'summary': {
            'total_files': 1,
            'non_compliant_files': 1,
            'compliant_files': 0,
            'total_errors': 1,
            'total_warnings': 2,
        },
        'files': [
            {
                'file': str(page),
                'compliant': False,
                'errors': 1,
                'warnings': 2,
                'issues': [
                    {'type': 'missing_header', 'severity': 'error', 'attribute': ':sectnums:'},
                    {
                        'type': 'list_formatting',
                        'severity': 'warning',
                        'line': 8,
                        'list_type': 'unordered',
                        'context': 'Old intro:',
                    },
                    {'type': 'deprecated_xref', 'severity': 'warning', 'count': 1},
                ],
                'missing_attrs': [':sectnums:'],
                'list_issues': [(8, 'unordered', 'Old intro:')],
                'xref_count': 1,
            }
        ],
    }


def test_the_option_reaches_the_command_line(repo):
    """The entry point accepts the option and prints the counts and the new finding."""
    page = repo / 'page.adoc'
    page.write_text(HEADER + OLD, encoding='utf-8')
    commit(repo)
    page.write_text(HEADER + OLD + NEW, encoding='utf-8')

    result = run_script(SCRIPT_PATH, 'validate', '--path', str(repo), '--baseline-ref', 'HEAD')

    assert result.returncode == 0, result.stderr
    data = result.toon()
    assert data['status'] == 'non_compliant'
    assert (data['summary']['total_findings'], data['summary']['new_findings']) == (2, 1)
    assert 'New intro:' in result.stdout
    assert 'Old intro:' not in result.stdout
