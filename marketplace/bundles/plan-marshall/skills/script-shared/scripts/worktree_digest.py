#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The worktree-state digest one task baseline and one verdict are bound to.

The digest hashes the documented diff of the working tree against the task
baseline, every untracked path's name and representation, and each submodule's
own worktree state against the gitlink its base records. A state that cannot be
observed (a malformed baseline, a failed git call, an unreadable untracked file)
returns ``None`` so a gate fails closed instead of comparing a fabricated value.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
from pathlib import Path

_OBJECT_ID_RE = re.compile(r'\A[0-9a-fA-F]{7,64}\Z')

_DIFF_FLAGS = (
    'diff',
    '--no-renames',
    '--no-ext-diff',
    '--no-textconv',
    '--full-index',
    '--submodule=short',
    '--ignore-submodules=none',
    '--no-color',
    '--src-prefix=a/',
    '--dst-prefix=b/',
)


def is_object_id(value: object) -> bool:
    """Return True when ``value`` is a well-formed git object id."""
    return isinstance(value, str) and bool(_OBJECT_ID_RE.match(value.strip()))


def _run_git(root: Path, arguments: list[str], *, timeout: int = 60) -> bytes | None:
    """Run one git command under ``root`` and return raw stdout, or ``None``."""
    try:
        completed = subprocess.run(
            ['git', '-C', str(root), *arguments],
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout


def _submodule_paths(root: Path, base_sha: str) -> list[tuple[str, str]] | None:
    """Return ``(path, gitlink_sha)`` for each submodule the base tree carries."""
    output = _run_git(root, ['ls-tree', '-r', '-z', base_sha])
    if output is None:
        return None
    submodules: list[tuple[str, str]] = []
    for entry in (item for item in output.decode('utf-8', 'surrogateescape').split('\0') if item):
        header, _, path = entry.partition('\t')
        fields = header.split()
        if len(fields) >= 3 and fields[0] == '160000' and fields[1] == 'commit':
            submodules.append((path, fields[2]))
    return submodules


def worktree_state_digest(root: Path, base_sha: str) -> str | None:
    """Return a SHA-256 of the worktree state against ``base_sha``, or ``None``.

    Untracked symlinks hash their target string and are never opened; other
    non-regular entries use a fixed marker so a FIFO cannot block the read.
    Regular untracked files hash their exact bytes, and an unreadable path
    returns ``None`` (fail closed) rather than a constant placeholder.
    """
    if not is_object_id(base_sha):
        return None
    diff = _run_git(root, [*_DIFF_FLAGS, base_sha])
    if diff is None:
        return None
    digest = hashlib.sha256()
    digest.update(diff)

    untracked_bytes = _run_git(root, ['ls-files', '--others', '--exclude-standard', '-z'])
    if untracked_bytes is None:
        return None
    untracked = untracked_bytes.decode('utf-8', 'surrogateescape')
    for relative in (item for item in untracked.split('\0') if item):
        digest.update(b'\0untracked\0')
        digest.update(relative.encode('utf-8', 'surrogateescape'))
        target = root / relative
        try:
            mode = target.lstat().st_mode
            if stat.S_ISLNK(mode):
                digest.update(os.readlink(target).encode('utf-8', 'surrogateescape'))
            elif stat.S_ISREG(mode):
                digest.update(target.read_bytes())
            else:
                digest.update(b'<non-regular>')
        except OSError:
            return None

    submodules = _submodule_paths(root, base_sha)
    if submodules is None:
        return None
    for path, gitlink_sha in submodules:
        sub_root = root / path
        if not sub_root.is_dir():
            return None
        sub_digest = worktree_state_digest(sub_root, gitlink_sha)
        if sub_digest is None:
            return None
        digest.update(b'\0submodule\0')
        digest.update(path.encode('utf-8', 'surrogateescape'))
        digest.update(sub_digest.encode('ascii'))
    return digest.hexdigest()


def current_worktree_state_digest(root: Path, base_sha: str) -> str | None:
    """Return the state digest for ``base_sha`` in ``root``, or ``None``."""
    if not is_object_id(base_sha):
        return None
    return worktree_state_digest(root, base_sha)
