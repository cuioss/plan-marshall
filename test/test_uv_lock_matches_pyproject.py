#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``uv.lock`` records the requirements ``pyproject.toml`` declares.

``uv run`` re-locks a stale ``uv.lock`` in place, so a run from a checkout whose
lock is behind its ``pyproject.toml`` rewrites a tracked file. The lock is
therefore compared with the declaration twice: as the two files stand in the
checkout, and as git tracks them — the second read is the one a re-lock during
the run cannot repair.
"""

from __future__ import annotations

import subprocess
import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version

from conftest import PROJECT_ROOT

_PYPROJECT = 'pyproject.toml'
_LOCK = 'uv.lock'

#: The group name the comparison files the ``[project].dependencies`` under.
_RUNTIME = 'dependencies'

_AGREEING_PYPROJECT = """
[project]
name = "sample"
dependencies = ["PyYAML>=6.0.5"]

[dependency-groups]
dev = ["ruff>=0.17.8"]
"""

_AGREEING_LOCK = """
[[package]]
name = "sample"

[package.metadata]
requires-dist = [{ name = "pyyaml", specifier = ">=6.0.5" }]

[package.metadata.requires-dev]
dev = [{ name = "ruff", specifier = ">=0.17.8" }]

[[package]]
name = "pyyaml"
version = "6.0.5"

[[package]]
name = "ruff"
version = "0.17.8"
"""


def declared_requirements(pyproject: dict) -> dict[str, dict[str, SpecifierSet]]:
    """Return the specifier ``pyproject.toml`` declares per group and distribution.

    An entry that is not a requirement string (a PEP 735 ``include-group``
    table) declares no specifier of its own and is left out.
    """
    groups: dict[str, list] = {_RUNTIME: pyproject.get('project', {}).get('dependencies', [])}
    groups.update(pyproject.get('dependency-groups', {}))
    declared: dict[str, dict[str, SpecifierSet]] = {}
    for group, entries in groups.items():
        requirements = [Requirement(entry) for entry in entries if isinstance(entry, str)]
        declared[group] = {canonicalize_name(item.name): item.specifier for item in requirements}
    return declared


def locked_requirements(lock: dict, project_name: str) -> dict[str, dict[str, SpecifierSet]]:
    """Return the specifier ``uv.lock`` records per group and distribution for the project."""
    project = canonicalize_name(project_name)
    for package in lock.get('package', []):
        if canonicalize_name(package.get('name', '')) == project:
            metadata = package.get('metadata', {})
            groups = {_RUNTIME: metadata.get('requires-dist', []), **metadata.get('requires-dev', {})}
            return {
                group: {canonicalize_name(item['name']): SpecifierSet(item.get('specifier', '')) for item in entries}
                for group, entries in groups.items()
            }
    raise AssertionError(f'{_LOCK} carries no package entry for the project {project_name!r}')


def locked_versions(lock: dict) -> dict[str, Version]:
    """Return the version ``uv.lock`` pins per distribution."""
    return {
        canonicalize_name(package['name']): Version(package['version'])
        for package in lock.get('package', [])
        if 'version' in package
    }


def lock_mismatches(pyproject_text: str, lock_text: str) -> list[str]:
    """Return one line per requirement the lock records differently from the declaration."""
    pyproject = tomllib.loads(pyproject_text)
    lock = tomllib.loads(lock_text)
    declared = declared_requirements(pyproject)
    locked = locked_requirements(lock, pyproject['project']['name'])
    versions = locked_versions(lock)
    found: list[str] = []
    for group in sorted(set(declared) | set(locked)):
        wanted, recorded = declared.get(group, {}), locked.get(group, {})
        for name in sorted(set(wanted) | set(recorded)):
            if wanted.get(name) != recorded.get(name):
                found.append(
                    f'{group}: {name} is declared as {str(wanted.get(name))!r} '
                    f'and locked as {str(recorded.get(name))!r}'
                )
            elif name not in versions:
                found.append(f'{group}: {name} has no locked version')
            elif not wanted[name].contains(versions[name], prereleases=True):
                found.append(f'{group}: {name} is locked at {versions[name]}, outside {str(wanted[name])!r}')
    return found


def _staged(name: str) -> str | None:
    """Return *name* as the git index carries it, or ``None`` outside a git checkout.

    The index equals the commit under test in a fresh checkout, and it follows a
    ``git add`` — so a lock that was re-generated and staged reads as fixed
    before it is committed.
    """
    try:
        completed = subprocess.run(
            ['git', '-C', str(PROJECT_ROOT), 'show', f':{name}'],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return completed.stdout if completed.returncode == 0 else None


class TestTheLockMatchesTheDeclaration:
    def test_the_checkout_files_agree(self) -> None:
        pyproject = (Path(PROJECT_ROOT) / _PYPROJECT).read_text(encoding='utf-8')
        lock = (Path(PROJECT_ROOT) / _LOCK).read_text(encoding='utf-8')

        assert lock_mismatches(pyproject, lock) == [], f'run `./pw lock` and commit {_LOCK}'

    def test_the_tracked_files_agree(self) -> None:
        """A change of the declaration is tracked together with the lock that matches it.

        The checkout read above cannot see this: ``uv run`` has already
        re-locked the file the test would read by the time the test runs.
        """
        pyproject, lock = _staged(_PYPROJECT), _staged(_LOCK)
        if pyproject is None or lock is None:
            pytest.skip('not a git checkout: there is no tracked pair to compare')

        assert lock_mismatches(pyproject, lock) == [], (
            f'the tracked {_LOCK} is behind the tracked {_PYPROJECT}: run `./pw lock`, then stage or commit {_LOCK}'
        )


class TestTheComparison:
    def test_an_agreeing_pair_reports_nothing(self) -> None:
        assert lock_mismatches(_AGREEING_PYPROJECT, _AGREEING_LOCK) == []

    @pytest.mark.parametrize(
        ('pyproject', 'lock', 'expected'),
        [
            (
                _AGREEING_PYPROJECT.replace('ruff>=0.17.8', 'ruff>=0.17.9'),
                _AGREEING_LOCK,
                ["dev: ruff is declared as '>=0.17.9' and locked as '>=0.17.8'"],
            ),
            (
                _AGREEING_PYPROJECT.replace('PyYAML>=6.0.5', 'PyYAML>=6.0.6'),
                _AGREEING_LOCK,
                ["dependencies: pyyaml is declared as '>=6.0.6' and locked as '>=6.0.5'"],
            ),
            (
                _AGREEING_PYPROJECT.replace('dev = ["ruff>=0.17.8"]', 'dev = ["ruff>=0.17.8", "mypy>=2.4.1"]'),
                _AGREEING_LOCK,
                ["dev: mypy is declared as '>=2.4.1' and locked as 'None'"],
            ),
            (
                _AGREEING_PYPROJECT,
                _AGREEING_LOCK.replace('version = "0.17.8"', 'version = "0.17.7"'),
                ["dev: ruff is locked at 0.17.7, outside '>=0.17.8'"],
            ),
        ],
        ids=['dev-specifier', 'runtime-specifier', 'requirement-missing-from-lock', 'locked-version-outside'],
    )
    def test_a_difference_is_reported(self, pyproject: str, lock: str, expected: list[str]) -> None:
        assert lock_mismatches(pyproject, lock) == expected
