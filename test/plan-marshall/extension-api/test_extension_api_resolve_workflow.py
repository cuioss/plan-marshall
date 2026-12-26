#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for ``extension_api resolve-workflow``.

The verb gives a dispatched leaf ONE resolution path for a workflow notation:
the worktree's own ``marketplace/bundles`` copy when it exists, otherwise the
installed copy through the shared bundle-cache resolver. A consumer repository
has no ``marketplace/bundles`` tree, so the installed leg is the one that serves
it; a bundle-owning checkout resolves to the code the worktree actually carries.
"""

from __future__ import annotations

from pathlib import Path

import extension_api
import pytest

from conftest import get_script_path, run_script

#: The two notations of a skill's own document. The explicit form is the matched
#: control of the bare one: the two cases differ in the notation alone.
SKILL_FORMS = pytest.mark.parametrize('notation', ['b:s', 'b:s/SKILL.md'], ids=['bare', 'explicit'])


def _write(path: Path, text: str = 'body\n') -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path


# =============================================================================
# Resolution order
# =============================================================================


def test_worktree_copy_wins_when_it_exists(tmp_path: Path) -> None:
    worktree = tmp_path / 'checkout'
    worktree_file = _write(worktree / 'marketplace' / 'bundles' / 'b' / 'skills' / 's' / 'workflow' / 'x.md')
    installed = tmp_path / 'cache'
    _write(installed / 'b' / '0.1.1' / 'skills' / 's' / 'workflow' / 'x.md')

    result = extension_api.resolve_workflow('b:s/workflow/x.md', str(worktree), cache_roots=(str(installed),))

    assert result['status'] == 'success'
    assert result['source'] == 'worktree'
    assert result['path'] == str(worktree_file.resolve())


def test_installed_copy_serves_a_consumer_repository(tmp_path: Path) -> None:
    worktree = tmp_path / 'consumer'
    worktree.mkdir()
    installed = tmp_path / 'cache'
    installed_file = _write(installed / 'b' / '0.1.7' / 'skills' / 's' / 'workflow' / 'x.md')

    result = extension_api.resolve_workflow('b:s/workflow/x.md', str(worktree), cache_roots=(str(installed),))

    assert result['status'] == 'success'
    assert result['source'] == 'installed'
    assert result['path'] == str(installed_file.resolve())


def test_newest_eligible_version_directory_wins(tmp_path: Path) -> None:
    worktree = tmp_path / 'consumer'
    worktree.mkdir()
    installed = tmp_path / 'cache'
    _write(installed / 'b' / '0.1.9' / 'skills' / 's' / 'workflow' / 'x.md')
    newest = _write(installed / 'b' / '0.1.10' / 'skills' / 's' / 'workflow' / 'x.md')
    # An older version that does NOT carry the file is never a candidate.
    (installed / 'b' / '0.1.11' / 'skills' / 's').mkdir(parents=True)

    result = extension_api.resolve_workflow('b:s/workflow/x.md', str(worktree), cache_roots=(str(installed),))

    assert result['status'] == 'success'
    assert result['path'] == str(newest.resolve())


def test_flat_layout_root_resolves(tmp_path: Path) -> None:
    worktree = tmp_path / 'consumer'
    worktree.mkdir()
    flat_root = tmp_path / 'flat'
    flat_file = _write(flat_root / 'skills' / 'b-s' / 'standards' / 'n.md')

    result = extension_api.resolve_workflow('b:s/standards/n.md', str(worktree), cache_roots=(str(flat_root),))

    assert result['status'] == 'success'
    assert result['source'] == 'installed'
    assert result['path'] == str(flat_file.resolve())


@SKILL_FORMS
def test_skill_forms_resolve_from_the_worktree(tmp_path: Path, notation: str) -> None:
    """Both forms answer the worktree copy although an installed copy exists."""
    worktree = tmp_path / 'checkout'
    skill_md = _write(worktree / 'marketplace' / 'bundles' / 'b' / 'skills' / 's' / 'SKILL.md')
    installed = tmp_path / 'cache'
    _write(installed / 'b' / '0.1.1' / 'skills' / 's' / 'SKILL.md')

    result = extension_api.resolve_workflow(notation, str(worktree), cache_roots=(str(installed),))

    assert result == {
        'status': 'success',
        'notation': notation,
        'path': str(skill_md.resolve()),
        'source': 'worktree',
        'worktree_probe': str(worktree.resolve() / 'marketplace' / 'bundles' / 'b' / 'skills' / 's' / 'SKILL.md'),
        'installed_probes': [],
    }


@SKILL_FORMS
def test_skill_forms_resolve_from_the_installed_copy(tmp_path: Path, notation: str) -> None:
    worktree = tmp_path / 'consumer'
    worktree.mkdir()
    installed = tmp_path / 'cache'
    skill_md = _write(installed / 'b' / '0.1.7' / 'skills' / 's' / 'SKILL.md')

    result = extension_api.resolve_workflow(notation, str(worktree), cache_roots=(str(installed),))

    assert result == {
        'status': 'success',
        'notation': notation,
        'path': str(skill_md.resolve()),
        'source': 'installed',
        'worktree_probe': str(worktree.resolve() / 'marketplace' / 'bundles' / 'b' / 'skills' / 's' / 'SKILL.md'),
        'installed_probes': [str(skill_md)],
    }


@SKILL_FORMS
def test_skill_forms_of_a_missing_skill_name_the_probes(tmp_path: Path, notation: str) -> None:
    """The bundle exists on both legs and carries another skill, so only the skill is missing."""
    worktree = tmp_path / 'checkout'
    _write(worktree / 'marketplace' / 'bundles' / 'b' / 'skills' / 'other' / 'SKILL.md')
    installed = tmp_path / 'cache'
    _write(installed / 'b' / '0.1.1' / 'skills' / 'other' / 'SKILL.md')

    result = extension_api.resolve_workflow(notation, str(worktree), cache_roots=(str(installed),))

    assert result['status'] == 'error'
    assert result['error'] == 'workflow_not_found'
    assert result['notation'] == notation
    assert result['worktree_probe'].endswith('marketplace/bundles/b/skills/s/SKILL.md')
    assert len(result['installed_probes']) == 1
    assert result['installed_probes'][0].endswith('skills/s/SKILL.md')
    assert result['probed'] == [result['worktree_probe'], *result['installed_probes']]
    assert 'detail' not in result, 'a well-formed notation must not be reported as malformed'


@SKILL_FORMS
def test_skill_forms_reach_no_other_document(tmp_path: Path, notation: str) -> None:
    """A skill without a SKILL.md is not found, whatever other documents it carries."""
    skill_dir = tmp_path / 'marketplace' / 'bundles' / 'b' / 'skills' / 's'
    _write(skill_dir / 'workflow' / 's.md')
    _write(skill_dir / 'references' / 's.md')

    result = extension_api.resolve_workflow(notation, str(tmp_path), cache_roots=())

    assert result['error'] == 'workflow_not_found'
    assert result['probed'] == [str(tmp_path.resolve() / 'marketplace/bundles/b/skills/s/SKILL.md')]


def test_not_found_names_both_probes(tmp_path: Path) -> None:
    worktree = tmp_path / 'consumer'
    worktree.mkdir()
    installed = tmp_path / 'cache'
    (installed / 'b' / '0.1.1' / 'skills' / 's').mkdir(parents=True)

    result = extension_api.resolve_workflow('b:s/workflow/x.md', str(worktree), cache_roots=(str(installed),))

    assert result['status'] == 'error'
    assert result['error'] == 'workflow_not_found'
    assert result['worktree_probe'].endswith('marketplace/bundles/b/skills/s/workflow/x.md')
    assert result['installed_probes']
    assert result['probed'][0] == result['worktree_probe']
    assert result['probed'][1] == result['installed_probes'][0]


@pytest.mark.parametrize(
    'notation',
    [
        'b',
        'b:',
        'b:.',
        'b:..',
        'b:s/',
        ':s',
        '..:s',
        '/abs:s',
        'b:s/no-suffix',
        'b:s/../x.md',
        '/abs:s/x.md',
        '/etc:passwd/standards/x.md',
        'b:/x.md',
        'b:../skills/standards/x.md',
        'b:s/references/n.md',
    ],
)
def test_malformed_notation_is_refused_before_any_probe(tmp_path: Path, notation: str) -> None:
    """A malformed notation reaches no probe.

    A bare ``b:s`` is absent from the list because it is well-formed: it names the
    skill's own SKILL.md, and a skill that does not exist is a probed miss.
    """
    result = extension_api.resolve_workflow(notation, str(tmp_path))

    assert result['status'] == 'error'
    assert result['error'] == 'workflow_not_found'
    assert result['probed'] == []


def test_malformed_detail_names_both_accepted_forms(tmp_path: Path) -> None:
    detail = extension_api.resolve_workflow('b:', str(tmp_path))['detail']

    assert '{bundle}:{skill}/{relative path}.md' in detail
    assert 'the bare {bundle}:{skill}' in detail


def test_flat_layout_runtime_skill_root_resolves(tmp_path: Path) -> None:
    """The runtime returns ``{config}/skills`` as the root, not its parent."""
    worktree = tmp_path / 'consumer'
    worktree.mkdir()
    skill_root = tmp_path / 'flat' / 'skills'
    flat_file = _write(skill_root / 'b-s' / 'standards' / 'n.md')

    result = extension_api.resolve_workflow('b:s/standards/n.md', str(worktree), cache_roots=(str(skill_root),))

    assert result['status'] == 'success'
    assert result['source'] == 'installed'
    assert result['path'] == str(flat_file.resolve())


# =============================================================================
# CLI surface
# =============================================================================


def test_cli_resolves_a_worktree_document(tmp_path: Path) -> None:
    worktree = tmp_path / 'checkout'
    worktree_file = _write(worktree / 'marketplace' / 'bundles' / 'b' / 'skills' / 's' / 'workflow' / 'x.md')

    result = run_script(
        get_script_path('plan-marshall', 'extension-api', 'extension_api.py'),
        'resolve-workflow',
        '--notation',
        'b:s/workflow/x.md',
        '--worktree',
        str(worktree),
    )

    assert result.success, result.stderr
    assert 'status: success' in result.stdout
    assert f'path: {worktree_file.resolve()}' in result.stdout
    assert 'source: worktree' in result.stdout


def test_cli_reports_workflow_not_found(tmp_path: Path) -> None:
    result = run_script(
        get_script_path('plan-marshall', 'extension-api', 'extension_api.py'),
        'resolve-workflow',
        '--notation',
        'b:s/workflow/missing.md',
        '--worktree',
        str(tmp_path),
    )

    assert result.success, result.stderr
    assert 'error: workflow_not_found' in result.stdout
    assert 'worktree_probe:' in result.stdout
