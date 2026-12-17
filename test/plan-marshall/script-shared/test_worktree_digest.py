#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for ``worktree_digest.worktree_state_digest``.

The digest binds a closing verdict to the working-tree state. A submodule the
checkout has not initialized (the empty directory ``git worktree add`` leaves)
must contribute its recorded gitlink object id as a stable token instead of
recursing into a directory that has no repository of its own.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from worktree_digest import worktree_state_digest


def _env() -> dict[str, str]:
    inherited = {
        'GIT_DIR',
        'GIT_WORK_TREE',
        'GIT_INDEX_FILE',
        'GIT_COMMON_DIR',
        'GIT_OBJECT_DIRECTORY',
        'GIT_ALTERNATE_OBJECT_DIRECTORIES',
    }
    env = {key: value for key, value in os.environ.items() if key not in inherited}
    env.update({'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_SYSTEM': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'})
    return env


def _git(repo: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ['git', '-C', str(repo), *arguments],
        check=True,
        capture_output=True,
        text=True,
        env=_env(),
    )
    return completed.stdout


def _init_repo(repo: Path, files: dict[str, str]) -> str:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, 'init', '-q')
    _git(repo, 'config', 'user.email', 'test@example.com')
    _git(repo, 'config', 'user.name', 'Test')
    for relative, content in files.items():
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-q', '-m', 'base')
    return _git(repo, 'rev-parse', 'HEAD').strip()


def _repo_with_submodule(tmp_path: Path, *, initialize: bool) -> tuple[Path, str, Path]:
    sub = tmp_path / 'subrepo'
    _init_repo(sub, {'file.txt': 'one\n'})
    parent = tmp_path / 'parent'
    _init_repo(parent, {'root.txt': 'root\n'})
    _git(parent, '-c', 'protocol.file.allow=always', 'submodule', 'add', '-q', str(sub), 'sub')
    _git(parent, 'commit', '-q', '-m', 'add submodule')
    if initialize:
        _git(parent, '-c', 'protocol.file.allow=always', 'submodule', 'update', '--init', '--recursive')
    head = _git(parent, 'rev-parse', 'HEAD').strip()
    return parent, head, parent / 'sub'


def test_initialized_unmodified_submodule_yields_stable_digest(tmp_path: Path) -> None:
    parent, head, _sub = _repo_with_submodule(tmp_path, initialize=True)

    first = worktree_state_digest(parent, head)
    second = worktree_state_digest(parent, head)

    assert first is not None
    assert first == second


def test_initialized_modified_submodule_changes_digest(tmp_path: Path) -> None:
    parent, head, _sub = _repo_with_submodule(tmp_path, initialize=True)
    before = worktree_state_digest(parent, head)

    (parent / 'sub' / 'file.txt').write_text('two\n', encoding='utf-8')
    after = worktree_state_digest(parent, head)

    assert before is not None
    assert after is not None
    assert after != before


def test_uninitialized_empty_submodule_directory_yields_stable_non_none_digest(tmp_path: Path) -> None:
    parent, head, _sub = _repo_with_submodule(tmp_path, initialize=False)
    worktree = tmp_path / 'worktree'
    _git(parent, 'worktree', 'add', '-q', str(worktree), head)

    assert (worktree / 'sub').is_dir()
    assert not (worktree / 'sub' / '.git').exists()
    first = worktree_state_digest(worktree, head)
    second = worktree_state_digest(worktree, head)

    assert first is not None
    assert first == second


def test_nonempty_directory_without_git_metadata_fails_closed(tmp_path: Path) -> None:
    """A non-empty uninitialized submodule directory holds unattributable content and digests ``None``."""
    parent, head, _sub = _repo_with_submodule(tmp_path, initialize=False)
    worktree = tmp_path / 'worktree'
    _git(parent, 'worktree', 'add', '-q', str(worktree), head)
    (worktree / 'sub' / 'stray.txt').write_text('content\n', encoding='utf-8')

    assert worktree_state_digest(worktree, head) is None


def test_changed_gitlink_changes_digest(tmp_path: Path) -> None:
    parent, head, sub = _repo_with_submodule(tmp_path, initialize=True)
    before = worktree_state_digest(parent, head)

    (sub / 'file.txt').write_text('updated in submodule\n', encoding='utf-8')
    _git(sub, 'config', 'user.email', 'test@example.com')
    _git(sub, 'config', 'user.name', 'Test')
    _git(sub, 'commit', '-q', '-am', 'update')
    assert _git(parent, 'diff', '--ignore-submodules=none', head).strip(), (
        'control: the commit change must show in the parent diff'
    )
    after = worktree_state_digest(parent, head)

    assert before is not None
    assert after is not None
    assert after != before


def test_deleted_submodule_yields_stable_non_none_digest(tmp_path: Path) -> None:
    parent, head, _sub = _repo_with_submodule(tmp_path, initialize=True)
    _git(parent, 'rm', '-q', '-f', 'sub')

    digest = worktree_state_digest(parent, head)

    assert digest is not None
