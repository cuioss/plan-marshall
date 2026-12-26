#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Read files as they stood at a git ref, from the object store only.

Every git call here is a read-only plumbing command, so neither the working
tree nor the index is touched. The ref is untrusted input: it reaches exactly
one command, behind ``--end-of-options``, and every later command names the
object ids git itself reported.
"""

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

GIT_TIMEOUT_SECONDS = 60

# Variables a git hook exports for ITS repository. They override ``-C``, so a
# call that keeps them reads another repository than the one holding the path.
_REPOSITORY_ENV = frozenset({'GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR', 'GIT_PREFIX'})

_OBJECT_ID = re.compile(r'[0-9a-f]{40,64}')
_SYMLINK_MODE = '120000'
_SUBMODULE_TYPE = 'commit'


class BaselineError(Exception):
    """The baseline cannot be used at all: no git, no repository, no such commit, no readable tree.

    The message quotes git's stderr, and the TOON output prints a string as it
    is, so a line break in it would add lines to the caller's envelope. The
    message is therefore kept on one line.
    """

    def __init__(self, code: str, message: str):
        super().__init__(' '.join(message.split()))
        self.code = code


class UnreadableAtRef(Exception):
    """One file cannot be read at the ref; the message is the reason."""


@dataclass(frozen=True)
class _TreeEntry:
    mode: str
    object_type: str
    object_id: str


def _run_git(directory: Path, *args: str) -> tuple[int, bytes, str]:
    """Run ``git`` in ``directory`` and return its exit code, raw stdout and stderr text.

    Raises:
        BaselineError: When git gave no answer at all, so there is no exit code to read.
    """
    env = {key: value for key, value in os.environ.items() if key not in _REPOSITORY_ENV}
    try:
        result = subprocess.run(
            ['git', '-C', str(directory), *args],
            capture_output=True,
            check=False,
            env=env,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise BaselineError('git_failed', f'git timed out after {GIT_TIMEOUT_SECONDS} seconds') from error
    except OSError as error:
        raise BaselineError('git_failed', f'git could not be run: {error}') from error
    return result.returncode, result.stdout, result.stderr.decode('utf-8', errors='replace').strip()


class GitBaseline:
    """The files of one commit, addressed by their path in the working tree."""

    def __init__(self, directory: Path, ref: str):
        """Resolve ``ref`` in the repository holding ``directory``.

        Args:
            directory: An existing directory inside the repository's working tree.
            ref: A branch, a tag, a commit id or an expression such as ``HEAD~1``.

        Raises:
            BaselineError: When git cannot be run, there is no repository or no
                such commit, or the commit's tree cannot be listed.
        """
        self._directory = directory
        self._root = self._resolve_root()
        self.commit = self._resolve_commit(ref)
        self._entries = self._list_tree()

    def _resolve_root(self) -> Path:
        code, stdout, stderr = _run_git(self._directory, 'rev-parse', '--show-toplevel')
        if code != 0:
            raise BaselineError(
                'not_a_git_repository', f"'{self._directory}' is not in a git working tree: {stderr or 'no output'}"
            )
        return Path(os.fsdecode(stdout.removesuffix(b'\n'))).resolve()

    def _resolve_commit(self, ref: str) -> str:
        # The result echoes the ref, so a control character in it is refused
        # before git sees it: a line break would forge lines of the output.
        if not ref.isprintable():
            raise BaselineError('unknown_baseline_ref', f'Baseline ref {ref!r} holds a non-printable character')
        code, stdout, stderr = _run_git(
            self._directory, 'rev-parse', '--verify', '--end-of-options', f'{ref}^{{commit}}'
        )
        commit = stdout.decode('ascii', errors='replace').strip()
        if code != 0 or not _OBJECT_ID.fullmatch(commit):
            raise BaselineError(
                'unknown_baseline_ref', f"Baseline ref '{ref}' does not name a commit: {stderr or commit}"
            )
        return commit

    def _list_tree(self) -> dict[str, _TreeEntry]:
        code, stdout, stderr = _run_git(self._directory, 'ls-tree', '-r', '-z', '--full-tree', self.commit)
        if code != 0:
            raise BaselineError('baseline_unreadable', f'The tree of {self.commit} cannot be listed: {stderr}')
        entries: dict[str, _TreeEntry] = {}
        for record in stdout.split(b'\0'):
            if record:
                meta, _, name = record.partition(b'\t')
                entries[os.fsdecode(name)] = _TreeEntry(*meta.decode('ascii').split())
        return entries

    def read_text(self, file_path: Path) -> str | None:
        """Return the file's text at the ref, with line endings as ``Path.read_text`` gives them.

        Args:
            file_path: A file in the working tree; it need not exist at the ref.

        Returns:
            The text, or ``None`` when the ref holds no file at that path.

        Raises:
            UnreadableAtRef: When the ref holds something at that path that
                cannot be read as UTF-8 text.
        """
        # Only the parent is resolved: a file that is itself a symlink is
        # compared at its own path, not at its target's.
        relative = (file_path.parent.resolve() / file_path.name).relative_to(self._root)
        for ancestor in relative.parents:
            above = self._entries.get(ancestor.as_posix())
            if above and (above.object_type == _SUBMODULE_TYPE or above.mode == _SYMLINK_MODE):
                kind = 'submodule' if above.object_type == _SUBMODULE_TYPE else 'symbolic link'
                raise UnreadableAtRef(f"'{ancestor.as_posix()}' is a {kind} at the ref")

        entry = self._entries.get(relative.as_posix())
        if entry is None:
            return None
        if entry.object_type != 'blob' or entry.mode == _SYMLINK_MODE:
            raise UnreadableAtRef('the path is not a regular file at the ref')

        try:
            code, content, stderr = _run_git(self._directory, 'cat-file', 'blob', entry.object_id)
        except BaselineError as error:
            raise UnreadableAtRef(str(error)) from error
        if code != 0:
            raise UnreadableAtRef(f'git cannot read the file: {stderr}')
        try:
            text = content.decode('utf-8')
        except UnicodeDecodeError as error:
            raise UnreadableAtRef(f'the file is not UTF-8 text: {error}') from error
        return text.replace('\r\n', '\n').replace('\r', '\n')
