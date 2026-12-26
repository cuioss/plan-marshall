#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for ``asciidoc validate --baseline-ref`` when the ref, or one file at the ref, cannot be used."""

import subprocess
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

from conftest import load_script_module, run_script

_baseline_mod = load_script_module('pm-documents', 'ref-asciidoc', '_git_baseline.py', register=False)

ERROR_FIELDS = {'status', 'error', 'message'}


# =============================================================================
# One file cannot be read at the ref
# =============================================================================


def _commit_non_utf8(repo: Path, page: Path) -> None:
    page.write_bytes(HEADER.encode() + b'\xff\xfe\n')
    commit(repo)


def _commit_symlink(repo: Path, page: Path) -> None:
    page.symlink_to('README.txt')
    commit(repo)
    page.unlink()


def _commit_then_lose_the_blob(repo: Path, page: Path) -> None:
    page.write_text(HEADER + OLD + 'lost\n', encoding='utf-8')
    commit(repo)
    blob = git(repo, 'rev-parse', f'HEAD:{page.relative_to(repo).as_posix()}')
    (repo / '.git' / 'objects' / blob[:2] / blob[2:]).unlink()


def _commit_directory_as_submodule(repo: Path, page: Path) -> None:
    head = git(repo, 'rev-parse', 'HEAD')
    git(repo, 'update-index', '--add', '--cacheinfo', f'160000,{head},{page.parent.name}')
    git(repo, 'commit', '-q', '-m', 'gitlink')


def _commit_directory_as_symlink(repo: Path, page: Path) -> None:
    page.parent.rmdir()
    page.parent.symlink_to('.')
    commit(repo)
    page.parent.unlink()
    page.parent.mkdir()


@pytest.fixture
def page(repo):
    """Return the path of a page in a subdirectory; the file itself does not exist yet."""
    (repo / 'docs').mkdir()
    return repo / 'docs' / 'page.adoc'


@pytest.mark.parametrize(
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
def test_findings_of_a_file_unreadable_at_the_ref_are_undecided(repo, page, make_unreadable):
    """Such a file is named and its findings are kept, as neither new nor clean."""
    make_unreadable(repo, page)
    page.write_text(HEADER + OLD, encoding='utf-8')

    result = validate(repo)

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
    commit(repo)

    result = validate(repo)

    assert result['status'] == 'success'
    assert result['unreadable_at_ref'] == []
    assert result['undecided_files'] == []


def test_an_unreadable_file_without_findings_is_still_named(repo, page):
    """The comparison did not happen for that file, so the answer is not clean."""
    _commit_non_utf8(repo, page)
    page.write_text(CLEAN, encoding='utf-8')

    result = validate(repo)

    assert result['status'] == 'undecided'
    assert [row['file'] for row in result['unreadable_at_ref']] == [str(page)]
    assert result['undecided_files'] == []


def test_a_new_finding_outranks_an_undecided_file(repo, page):
    """A new finding decides the status; the unreadable file stays named beside it."""
    _commit_non_utf8(repo, page)
    page.write_text(HEADER + OLD, encoding='utf-8')
    (repo / 'added.adoc').write_text(HEADER + NEW, encoding='utf-8')

    result = validate(repo)

    assert result['status'] == 'non_compliant'
    assert reported(result) == ['New intro:']
    assert [row['file'] for row in result['unreadable_at_ref']] == [str(page)]
    assert result['summary']['undecided_findings'] == 1


# =============================================================================
# The whole baseline cannot be used: an error reports nothing
# =============================================================================


@pytest.mark.parametrize(
    'ref',
    ['no-such-ref', '', '--all', '--help', '^HEAD', 'HEAD..HEAD', 'HEAD:page.adoc'],
    ids=['unknown', 'empty', 'option', 'help-option', 'negated', 'range', 'blob'],
)
def test_a_ref_that_names_no_commit_is_an_error(repo, ref):
    """Anything but one commit is refused, an option-like value included."""
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')
    commit(repo)

    result = validate(repo, ref)

    assert set(result) == ERROR_FIELDS, 'an error reports no finding and no count'
    assert (result['status'], result['error']) == ('error', 'unknown_baseline_ref')


@pytest.mark.parametrize('ref', ['HEAD', 'v1', 'side'], ids=['head', 'annotated-tag', 'branch'])
def test_a_ref_that_names_a_commit_is_compared(repo, ref):
    """The matched control: a tag and a branch resolve to their commit, which the result names."""
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')
    commit(repo)
    git(repo, 'tag', '-a', 'v1', '-m', 'v1')
    git(repo, 'branch', 'side')

    result = validate(repo, ref)

    assert result['status'] == 'success'
    assert (result['baseline_ref'], result['baseline_commit']) == (ref, git(repo, 'rev-parse', 'HEAD'))


@pytest.mark.parametrize('ref', ['x\nstatus: success\ny', 'no-such-ref'], ids=['line-break', 'plain'])
def test_a_refused_ref_prints_an_error_whatever_it_contains(repo, ref):
    """The ref is untrusted, so a line break in it cannot add a status line to the printed result."""
    result = run_script(SCRIPT_PATH, 'validate', '--path', str(repo), f'--baseline-ref={ref}')

    assert result.returncode == 0, result.stderr
    data = result.toon()
    assert set(data) == ERROR_FIELDS
    assert (data['status'], data['error']) == ('error', 'unknown_baseline_ref')


def test_a_commit_whose_tree_is_lost_is_an_error(repo):
    """Without the tree no file can be compared, and an empty tree would make every finding new."""
    (repo / 'page.adoc').write_text(HEADER + OLD, encoding='utf-8')
    commit(repo)
    tree = git(repo, 'rev-parse', 'HEAD^{tree}')
    (repo / '.git' / 'objects' / tree[:2] / tree[2:]).unlink()

    result = validate(repo)

    assert set(result) == ERROR_FIELDS
    assert (result['status'], result['error']) == ('error', 'baseline_unreadable')
    assert '\n' not in result['message']


def test_git_that_cannot_be_run_is_its_own_error(repo, tmp_path, monkeypatch):
    """A missing git says nothing about the path or the ref, so neither is blamed."""
    monkeypatch.setenv('PATH', str(tmp_path / 'no-programs-here'))

    result = validate(repo)

    assert set(result) == ERROR_FIELDS
    assert (result['status'], result['error']) == ('error', 'git_failed')


def _time_out(*_args, **_kwargs):
    raise subprocess.TimeoutExpired('git', 1)


def test_git_that_times_out_is_its_own_error(repo, monkeypatch):
    """No answer about the repository is not the answer that there is none."""
    monkeypatch.setattr(_baseline_mod.subprocess, 'run', _time_out)

    with pytest.raises(_baseline_mod.BaselineError, match='timed out') as raised:
        _baseline_mod.GitBaseline(repo, 'HEAD')

    assert raised.value.code == 'git_failed'


def test_a_timeout_while_reading_one_file_makes_that_file_unreadable(repo, page, monkeypatch):
    """The baseline itself resolved, so the failure belongs to the file and not to the run."""
    page.write_text(HEADER + OLD, encoding='utf-8')
    commit(repo)
    baseline = _baseline_mod.GitBaseline(repo, 'HEAD')
    assert baseline.read_text(page) == HEADER + OLD
    monkeypatch.setattr(_baseline_mod.subprocess, 'run', _time_out)

    with pytest.raises(_baseline_mod.UnreadableAtRef, match='timed out'):
        baseline.read_text(page)


def test_an_error_message_stays_on_one_line():
    """Git's stderr is quoted in the message, and a line of its own would read as an output field."""
    error = _baseline_mod.BaselineError('git_failed', 'fatal: first\nstatus: success')

    assert str(error) == 'fatal: first status: success'


def test_a_path_outside_a_git_repository_is_an_error(outside_repo_dir):
    """There is no ref to compare with, so nothing is reported; inside a repository there is."""
    page = outside_repo_dir / 'page.adoc'
    page.write_text(HEADER + OLD, encoding='utf-8')

    outside = validate(page)
    git(outside_repo_dir, 'init', '-q')
    commit(outside_repo_dir)
    inside = validate(page)

    assert set(outside) == ERROR_FIELDS
    assert (outside['status'], outside['error']) == ('error', 'not_a_git_repository')
    assert inside['status'] == 'success'
