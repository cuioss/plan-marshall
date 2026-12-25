#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for ``asciidoc validate --baseline-ref``: only the findings absent at the ref are reported."""

import subprocess
from pathlib import Path

import pytest

from conftest import get_script_path, parse_ns, run_script

SCRIPT_PATH = get_script_path('pm-documents', 'ref-asciidoc', 'asciidoc.py')

HEADER = """= Page
:toc: left
:toclevels: 3
:toc-title: Table of Contents
:sectnums:
:source-highlighter: highlight.js

"""
CLEAN = HEADER + 'A paragraph.\n'
OLD = 'Old intro:\n* old item\n\nText.\n\n'
NEW = 'New intro:\n* new item\n\nText.\n\n'
OLD_XREF = 'See <<old.adoc>>.\n\n'
NEW_XREF = 'See <<new.adoc>>.\n\n'
LONG_LEAD = 'A leading line that is longer than fifty characters and ends in '

GIT_CONFIG = (
    '-c',
    'user.name=t',
    '-c',
    'user.email=t@example.invalid',
    '-c',
    'commit.gpgsign=false',
    '-c',
    'core.hooksPath=/dev/null',
    '-c',
    'core.autocrlf=false',
)


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ['git', '-C', str(repo), *GIT_CONFIG, *args], capture_output=True, text=True, check=True, timeout=30
    )
    return result.stdout.strip()


def _commit(repo: Path, message: str = 'state') -> None:
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-q', '-m', message)


@pytest.fixture
def repo(tmp_path):
    """Return an empty git repository whose HEAD holds one unrelated file."""
    root = tmp_path / 'repo'
    root.mkdir()
    _git(root, 'init', '-q')
    (root / 'README.txt').write_text('x\n', encoding='utf-8')
    _commit(root)
    return root


def _validate(path: Path, ref: str | None = 'HEAD') -> dict:
    """Run the verb the parser binds, so option, default and handler are the real ones."""
    option = [] if ref is None else [f'--baseline-ref={ref}']
    args = parse_ns(
        'pm-documents', 'ref-asciidoc', 'asciidoc.py', 'validate', '--path', str(path), *option, register=False
    )
    return args.func(args)


def _reported(result: dict) -> list[str]:
    """What each reported finding names: a list's lead line, an attribute or a reference."""
    return [
        issue.get('context') or issue.get('attribute') or issue.get('reference')
        for entry in result['files']
        for issue in entry['issues']
    ]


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
    _commit(repo)
    page.write_text(now, encoding='utf-8')

    result = _validate(repo)

    assert _reported(result) == expected_new
    assert result['summary']['total_findings'] == expected_total
    assert result['summary']['new_findings'] == len(expected_new)
    assert result['summary']['undecided_findings'] == 0
    assert result['status'] == ('non_compliant' if expected_new else 'success')
    assert result['unreadable_at_ref'] == []


def test_a_new_finding_carries_its_current_line(repo):
    """A reported finding is addressed in the file as it stands, not as it stood at the ref."""
    page = repo / 'page.adoc'
    page.write_text(HEADER + OLD, encoding='utf-8')
    _commit(repo)
    page.write_text(HEADER + OLD + NEW + NEW_XREF, encoding='utf-8')

    result = _validate(page)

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
    _commit(repo)
    page.write_bytes((HEADER + OLD).replace('\n', ending_now).encode())

    result = _validate(page)

    assert result['summary']['total_findings'] == 1
    assert _reported(result) == []


# =============================================================================
# The file is part of the match
# =============================================================================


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
        _commit(repo)
        at_ref.unlink()
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')

    result = _validate(repo)

    assert result['summary']['total_findings'] == 1
    assert result['summary']['new_findings'] == expected_new
    assert result['unreadable_at_ref'] == [], 'an absent file is not an unreadable one'


def test_a_relative_path_below_the_repository_root_finds_its_baseline(repo, monkeypatch):
    """The ref is read at the repository path, whatever directory the call was made from."""
    page = repo / 'docs' / 'guide' / 'page ü.adoc'
    page.parent.mkdir(parents=True)
    page.write_text(HEADER + OLD, encoding='utf-8')
    _commit(repo)
    page.write_text(HEADER + OLD + NEW, encoding='utf-8')
    monkeypatch.chdir(repo / 'docs')

    result = _validate(Path('guide'))

    assert _reported(result) == ['New intro:']


# =============================================================================
# A file that cannot be read at the ref
# =============================================================================


def _commit_non_utf8(repo: Path, page: Path) -> None:
    page.write_bytes(HEADER.encode() + b'\xff\xfe\n')
    _commit(repo)


def _commit_symlink(repo: Path, page: Path) -> None:
    page.symlink_to('README.txt')
    _commit(repo)
    page.unlink()


def _commit_then_lose_the_blob(repo: Path, page: Path) -> None:
    page.write_text(HEADER + OLD + 'lost\n', encoding='utf-8')
    _commit(repo)
    blob = _git(repo, 'rev-parse', f'HEAD:{page.relative_to(repo).as_posix()}')
    (repo / '.git' / 'objects' / blob[:2] / blob[2:]).unlink()


def _commit_directory_as_submodule(repo: Path, page: Path) -> None:
    head = _git(repo, 'rev-parse', 'HEAD')
    _git(repo, 'update-index', '--add', '--cacheinfo', f'160000,{head},{page.parent.name}')
    _git(repo, 'commit', '-q', '-m', 'gitlink')


def _commit_directory_as_symlink(repo: Path, page: Path) -> None:
    page.parent.rmdir()
    page.parent.symlink_to('.')
    _commit(repo)
    page.parent.unlink()
    page.parent.mkdir()


UNREADABLE_AT_REF = pytest.mark.parametrize(
    'make_unreadable',
    [
        _commit_non_utf8,
        _commit_symlink,
        _commit_then_lose_the_blob,
        _commit_directory_as_submodule,
        _commit_directory_as_symlink,
    ],
    ids=['non-utf8', 'symlink', 'lost-object', 'inside-a-submodule', 'below-a-symlink'],
)


@pytest.fixture
def page(repo):
    """Return the path of a page in a subdirectory; the file itself does not exist yet."""
    (repo / 'docs').mkdir()
    return repo / 'docs' / 'page.adoc'


@UNREADABLE_AT_REF
def test_findings_of_a_file_unreadable_at_the_ref_are_undecided(repo, page, make_unreadable):
    """Such a file is named and its findings are kept, as neither new nor clean."""
    make_unreadable(repo, page)
    page.write_text(HEADER + OLD, encoding='utf-8')

    result = _validate(repo)

    assert result['status'] == 'undecided'
    assert [row['file'] for row in result['unreadable_at_ref']] == [str(page)]
    assert result['unreadable_at_ref'][0]['reason']
    assert result['files'] == []
    assert [(entry['file'], entry['warnings']) for entry in result['undecided_files']] == [(str(page), 1)]
    assert result['undecided_files'][0]['issues'][0]['context'] == 'Old intro:'
    counts = {key: result['summary'][key] for key in ('total_findings', 'new_findings', 'undecided_findings')}
    assert counts == {'total_findings': 1, 'new_findings': 0, 'undecided_findings': 1}


def test_findings_of_a_file_readable_at_the_ref_are_decided(repo, page):
    """The matched control: the same page over a readable blob decides its finding."""
    page.write_text(HEADER + OLD, encoding='utf-8')
    _commit(repo)

    result = _validate(repo)

    assert result['status'] == 'success'
    assert result['unreadable_at_ref'] == []
    assert result['undecided_files'] == []


def test_an_unreadable_file_without_findings_is_still_named(repo, page):
    """The comparison did not happen for that file, so the answer is not clean."""
    _commit_non_utf8(repo, page)
    page.write_text(CLEAN, encoding='utf-8')

    result = _validate(repo)

    assert result['status'] == 'undecided'
    assert [row['file'] for row in result['unreadable_at_ref']] == [str(page)]
    assert result['undecided_files'] == []


def test_a_new_finding_outranks_an_undecided_file(repo, page):
    """A new finding decides the status; the unreadable file stays named beside it."""
    _commit_non_utf8(repo, page)
    page.write_text(HEADER + OLD, encoding='utf-8')
    (repo / 'added.adoc').write_text(HEADER + NEW, encoding='utf-8')

    result = _validate(repo)

    assert result['status'] == 'non_compliant'
    assert _reported(result) == ['New intro:']
    assert [row['file'] for row in result['unreadable_at_ref']] == [str(page)]
    assert result['summary']['undecided_findings'] == 1


# =============================================================================
# Errors report nothing
# =============================================================================


@pytest.mark.parametrize(
    'ref',
    ['no-such-ref', '', '--all', '--help', '^HEAD', 'HEAD..HEAD', 'HEAD:page.adoc'],
    ids=['unknown', 'empty', 'option', 'help-option', 'negated', 'range', 'blob'],
)
def test_a_ref_that_names_no_commit_is_an_error(repo, ref):
    """Anything but one commit is refused, an option-like value included."""
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')
    _commit(repo)

    result = _validate(repo, ref)

    assert set(result) == {'status', 'error', 'message'}, 'an error reports no finding and no count'
    assert (result['status'], result['error']) == ('error', 'unknown_baseline_ref')


@pytest.mark.parametrize('ref', ['HEAD', 'v1', 'side'], ids=['head', 'annotated-tag', 'branch'])
def test_a_ref_that_names_a_commit_is_compared(repo, ref):
    """The matched control: a tag and a branch resolve to their commit, which the result names."""
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')
    _commit(repo)
    _git(repo, 'tag', '-a', 'v1', '-m', 'v1')
    _git(repo, 'branch', 'side')

    result = _validate(repo, ref)

    assert result['status'] == 'success'
    assert (result['baseline_ref'], result['baseline_commit']) == (ref, _git(repo, 'rev-parse', 'HEAD'))


@pytest.mark.parametrize(
    ('ref', 'expected_new'), [('HEAD~1', ['New intro:']), ('HEAD', [])], ids=['older-commit', 'newest-commit']
)
def test_the_comparison_reads_the_named_commit(repo, ref, expected_new):
    """A finding committed after the ref is new against it, and old against the commit that added it."""
    page = repo / 'page.adoc'
    page.write_text(HEADER + OLD, encoding='utf-8')
    _commit(repo)
    page.write_text(HEADER + OLD + NEW, encoding='utf-8')
    _commit(repo)

    result = _validate(repo, ref)

    assert _reported(result) == expected_new


@pytest.mark.parametrize('ref', ['x\nstatus: success\ny', 'no-such-ref'], ids=['line-break', 'plain'])
def test_a_refused_ref_prints_an_error_whatever_it_contains(repo, ref):
    """The ref is untrusted, so a line break in it cannot add a status line to the printed result."""
    result = run_script(SCRIPT_PATH, 'validate', '--path', str(repo), f'--baseline-ref={ref}')

    assert result.returncode == 0, result.stderr
    data = result.toon()
    assert set(data) == {'status', 'error', 'message'}
    assert (data['status'], data['error']) == ('error', 'unknown_baseline_ref')


def test_a_commit_whose_tree_is_lost_is_an_error(repo):
    """Without the tree no file can be compared, and an empty tree would make every finding new."""
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')
    _commit(repo)
    tree = _git(repo, 'rev-parse', 'HEAD^{tree}')
    (repo / '.git' / 'objects' / tree[:2] / tree[2:]).unlink()

    result = _validate(repo)

    assert set(result) == {'status', 'error', 'message'}
    assert (result['status'], result['error']) == ('error', 'baseline_unreadable')
    assert '\n' not in result['message']


def test_git_that_cannot_be_run_is_its_own_error(repo, tmp_path, monkeypatch):
    """A missing git says nothing about the path or the ref, so neither is blamed."""
    monkeypatch.setenv('PATH', str(tmp_path / 'no-programs-here'))

    result = _validate(repo)

    assert (result['status'], result['error']) == ('error', 'git_failed')


def test_a_path_outside_a_git_repository_is_an_error(outside_repo_dir):
    """There is no ref to compare with, so nothing is reported; inside a repository it is."""
    page = outside_repo_dir / 'page.adoc'
    page.write_text(HEADER + OLD, encoding='utf-8')

    outside = _validate(page)
    _git(outside_repo_dir, 'init', '-q')
    _commit(outside_repo_dir)
    inside = _validate(page)

    assert set(outside) == {'status', 'error', 'message'}
    assert (outside['status'], outside['error']) == ('error', 'not_a_git_repository')
    assert inside['status'] == 'success'


def test_the_path_decides_the_repository_not_the_environment(repo, tmp_path, monkeypatch):
    """A git hook exports GIT_DIR for its own repository; the baseline is that of the path."""
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')
    _commit(repo)
    expected = _git(repo, 'rev-parse', 'HEAD')
    other = tmp_path / 'other'
    other.mkdir()
    _git(other, 'init', '-q')
    monkeypatch.setenv('GIT_DIR', str(other / '.git'))

    result = _validate(repo)

    assert result.get('baseline_commit') == expected


# =============================================================================
# Side effects, the unchanged default, and the command line
# =============================================================================


def test_the_comparison_leaves_working_tree_and_index_alone(repo):
    """The old content is read from the object store; staged and unstaged edits both survive."""
    page = repo / 'page.adoc'
    page.write_text(CLEAN, encoding='utf-8')
    _commit(repo)
    page.write_text(HEADER + OLD, encoding='utf-8')
    _git(repo, 'add', '-A')
    page.write_text(HEADER + OLD + NEW, encoding='utf-8')
    index = repo / '.git' / 'index'
    before = (index.read_bytes(), page.read_bytes(), sorted(repo.iterdir()))

    result = _validate(repo)

    assert result['summary']['new_findings'] == 2
    assert (index.read_bytes(), page.read_bytes(), sorted(repo.iterdir())) == before


def test_without_the_option_every_finding_is_reported_in_the_plain_shape(repo):
    """The default output is a literal contract: no baseline field, and old findings listed."""
    page = repo / 'page.adoc'
    page.write_text(HEADER.replace(':sectnums:\n', '') + OLD + OLD_XREF, encoding='utf-8')
    _commit(repo)

    result = _validate(page, ref=None)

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
    _commit(repo)
    page.write_text(HEADER + OLD + NEW, encoding='utf-8')

    result = run_script(SCRIPT_PATH, 'validate', '--path', str(repo), '--baseline-ref', 'HEAD')

    assert result.returncode == 0, result.stderr
    data = result.toon()
    assert data['status'] == 'non_compliant'
    assert (data['summary']['total_findings'], data['summary']['new_findings']) == (2, 1)
    assert 'New intro:' in result.stdout
    assert 'Old intro:' not in result.stdout
