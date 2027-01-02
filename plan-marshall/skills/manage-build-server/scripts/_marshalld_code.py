#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Which files are the code of the build server, and the digest that tells whether they changed.

A server runs the files it loaded, so a change on disk makes it an old one although its path
is the same. It takes the digest when it starts and reports it together with the directories
it was taken of; ``status`` takes the digest of those directories again and compares.

Two directories count as a whole: the one of the server and the one of the shared build
modules. Of the other skills only the modules count that the server reaches by its imports,
from its own module and from the queue code, which it loads by path and only at its first
use. So queue code that is not loaded yet counts too, and a file the server never runs does
not make it stale.
"""

from __future__ import annotations

import ast
import hashlib
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path

import _build_memory
import deployed_layout
from _build_queue_slot import BUILD_QUEUE_MODULE
from marketplace_bundles import resolve_skills_root

_ENTRY_MODULES = ('marshalld', BUILD_QUEUE_MODULE)
"""Where the imports are followed from: the server, and the queue code it loads by path."""

_WHOLE_DIRECTORIES = 2
"""How many entries of :func:`code_directories` count with every Python file they hold."""


def code_directories() -> list[Path]:
    """Return where the server's code is, in the order :func:`code_digest` takes it.

    They are the directory of the server, the one of the shared build modules, and the
    directory that holds the skills. The last one is that of the shared build modules,
    because they load the queue code from beside their own skill.
    """
    shared = Path(_build_memory.__file__).resolve()
    return [Path(__file__).resolve().parent, shared.parent, resolve_skills_root(shared)]


def code_digest(directories: Sequence[Path] | None = None) -> str:
    """Return a digest of the server's code, or ``''`` when some of it cannot be read.

    The digest covers the name and the content of each file, in the order of the
    directories and of the names, so a changed, an added and a removed file all change it
    and a rewritten file with the same content does not. A directory that is gone holds no
    file; one that cannot be opened may still hold them, so it cannot be read.

    Args:
        directories: What :func:`code_directories` returned to the server that is asked
            about; its present result when omitted. A list of two is that of a server that
            covers no other skill, and is taken as that server took it.
    """
    stated = code_directories() if directories is None else directories
    whole = stated[:_WHOLE_DIRECTORIES]
    digest = hashlib.sha256()
    try:
        files = [path for directory in whole for path in _python_files(directory)]
        for skills in stated[_WHOLE_DIRECTORIES:]:
            files.extend(_other_modules_run(skills, whole))
        for path in files:
            content = path.read_bytes()
            digest.update(f'{path.name}\0{len(content)}\0'.encode())
            digest.update(content)
    except OSError:
        return ''
    return digest.hexdigest()


def _entries(directory: Path) -> list[Path]:
    """Return what ``directory`` holds, sorted; nothing when it is gone or is a file.

    ``Path.glob`` answers the same for a directory that cannot be opened, so it is not used.

    Raises:
        OSError: when the directory is there and cannot be opened.
    """
    try:
        return sorted(directory.iterdir())
    except (FileNotFoundError, NotADirectoryError):
        return []


def _python_files(directory: Path) -> list[Path]:
    """Return the Python files of ``directory``, sorted; :func:`_entries` says what it raises."""
    return [path for path in _entries(directory) if path.suffix == '.py']


def _other_modules_run(skills: Path, whole: Sequence[Path]) -> list[Path]:
    """Return the modules below ``skills``, outside ``whole``, that the server's imports reach.

    An import inside a function counts, because the server may still run it. A name that
    ``whole`` has is the module there, and one that no skill has is of the standard library.
    """
    places = {path.stem: [path] for directory in whole for path in _python_files(directory)}
    own = set(places)
    for directory in _script_directories(skills):
        for path in _python_files(directory):
            if path.stem not in own:
                places.setdefault(path.stem, []).append(path)
    known = set(_ENTRY_MODULES)
    pending = list(_ENTRY_MODULES)
    run: list[Path] = []
    while pending:
        name = pending.pop()
        for path in places.get(name, []):
            if name not in own:
                run.append(path)
            names = _imported_names(path.read_bytes()) - known
            known |= names
            pending.extend(names)
    return sorted(run)


def _script_directories(skills: Path) -> list[Path]:
    """Return the directories of the plan-marshall skills that an import can name a module of.

    A flat install keeps the skills of every bundle in one directory, where the name of a
    skill starts with that of its bundle.
    """
    flat = deployed_layout.is_flat_skill_root(skills)
    bundle = deployed_layout.flat_skill_dir_name('plan-marshall', '') if flat else ''
    scripts = [skill / 'scripts' for skill in _entries(skills) if skill.name.startswith(bundle)]
    return [*scripts, *(child for directory in scripts for child in _entries(directory) if child.is_dir())]


@lru_cache(maxsize=256)
def _imported_names(content: bytes) -> frozenset[str]:
    """Return the first part of every module name that ``content`` imports.

    A file that is no valid Python names none: its content still counts in the digest.
    """
    try:
        nodes = list(ast.walk(ast.parse(content)))
    except (SyntaxError, ValueError):
        return frozenset()
    names = [alias.name for node in nodes if isinstance(node, ast.Import) for alias in node.names]
    names += [node.module for node in nodes if isinstance(node, ast.ImportFrom) and node.module]
    return frozenset(name.partition('.')[0] for name in names)
