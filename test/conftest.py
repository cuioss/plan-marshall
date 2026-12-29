#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Shared test infrastructure for plan-marshall marketplace scripts.

This module provides base classes, fixtures, and utilities for testing
Python scripts in the marketplace bundles. Uses only Python stdlib.

Usage:
    from conftest import run_script, create_temp_file

See test/README.md for the tree layout, what this module owns and deliberately
does not, and the rule for where a new helper belongs.
"""

import argparse
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, Literal, overload
from unittest import mock

# Strip ambient platform env signals so host harness environment (e.g. Antigravity/Claude CLI)
# does not poison top-level conftest imports or process-level caches.
#
# The signal NAMES are DERIVED from their authoritative declarations — the detector's
# ``TARGET_ENV_SIGNALS`` plus the OpenCode session variable the runtime-info model probe
# reads — never restated here. That derivation has to happen at this point in the module,
# BEFORE ``_ensure_executor_present()`` runs its generator subprocess, so the two modules
# are brought onto ``sys.path`` temporarily. Those entries are REMOVED again immediately:
# ``_setup_marketplace_pythonpath()`` below only publishes the directories it actually
# added, so leaving them present would drop them from the ``PYTHONPATH`` every
# subprocessed script receives.
_MARKETPLACE_BUNDLES = Path(__file__).resolve().parent.parent / 'marketplace' / 'bundles'
_BOOTSTRAP_LIB_DIRS = (
    _MARKETPLACE_BUNDLES / 'plan-marshall' / 'skills' / 'script-shared' / 'scripts',
    _MARKETPLACE_BUNDLES / 'plan-marshall' / 'skills' / 'platform-runtime' / 'scripts',
    _MARKETPLACE_BUNDLES / 'plan-marshall' / 'skills' / 'ref-toon-format' / 'scripts',
)
_TEMPORARY_SYS_PATH: list[str] = []
for _lib_dir in _BOOTSTRAP_LIB_DIRS:
    if str(_lib_dir) not in sys.path:
        sys.path.insert(0, str(_lib_dir))
        _TEMPORARY_SYS_PATH.append(str(_lib_dir))
import runtime_info as _runtime_info  # noqa: E402
import target_context as _target_context  # noqa: E402

for _temporary in _TEMPORARY_SYS_PATH:
    sys.path.remove(_temporary)

_PLATFORM_ENV_SIGNALS: tuple[str, ...] = (
    *(_name for _name, _target in _target_context.TARGET_ENV_SIGNALS),
    _runtime_info.OPENCODE_SESSION_ID_ENV,
)
for _sig in _PLATFORM_ENV_SIGNALS:
    os.environ.pop(_sig, None)
os.environ.setdefault('PLAN_MARSHALL_NON_INTERACTIVE', '1')

# =============================================================================
# Path Constants
# =============================================================================

TEST_ROOT = Path(__file__).parent
PROJECT_ROOT = TEST_ROOT.parent
MARKETPLACE_ROOT = PROJECT_ROOT / 'marketplace' / 'bundles'
PLAN_DIR_NAME = '.plan'  # Tracked config sub-directory inside the repo.
# Standalone test fixtures live under the repo-local .plan/temp/scratch/ so each
# worktree keeps its own isolated fixture tree and the existing
# ``Edit(.plan/**)`` permission keeps covering them. The scratch subtree is
# distinct from the pytest-owned ``.plan/temp/pytest-*`` prefix the suite owns
# (see ``pm-dev-python:pytest-testing`` § "Pytest basetemp coexistence" and
# ``build.py:PYTEST_BASETEMP_ROOT``): standalone fixtures never live under the
# pytest-owned prefix, and per-session basetemp dirs never live under scratch.
TEST_FIXTURE_BASE = PROJECT_ROOT / PLAN_DIR_NAME / 'temp' / 'scratch' / 'test-fixture'

# Pytest coexistence: the suite owns only .plan/temp/pytest-* (the per-session
# basetemp roots build.py creates); standalone fixtures live under
# .plan/temp/scratch/ and never under the pytest-owned prefix. Pinned at import
# time so a relocation of either prefix fails fast rather than colliding at
# runtime.
assert 'scratch' in TEST_FIXTURE_BASE.parts
assert not any(part.startswith('pytest-') for part in TEST_FIXTURE_BASE.parts)

# Scoped temp-root pruning discipline: a per-test guard over the shared temp
# tree walks only the test's own footprint with a depth limit and prunes heavy
# subtrees via ``os.walk`` ``dirnames`` pruning — never a recursive walk from
# TEST_FIXTURE_BASE or the pytest basetemp root. A recursive glob cannot prune
# as it walks, so filtering its results still pays the full traversal cost. See
# ``pm-dev-python:pytest-testing`` § "Scoped temp-root pruning" and the
# ``r7_unbounded_shared_temp_walk`` guard in ``test/test_harness_shape_guards.py``.


# =============================================================================
# Pytest Collection Configuration
# =============================================================================

# Real-tree smoke tests — each spawns a scanner against the actual
# marketplace/bundles/ tree or the live executor, so they are slow and
# environment-coupled. They are excluded from default collection; the
# equivalent per-shape coverage lives in the in-process synthetic units named
# beside each entry.
collect_ignore = [
    # Real-tree smoke that walks the actual marketplace/bundles/ tree — kept out
    # of the default module-tests run so it uses only the in-process synthetic
    # units in tools-marketplace-inventory/test_scan_marketplace_inventory.py.
    'pm-plugin-development/tools-marketplace-inventory/integration/test_scan_marketplace_inventory_smoke.py',
    # Real-tree planning-scan smoke — the planning scanner spawns
    # scan-marketplace-inventory.py against the real tree. The per-filter /
    # statistics coverage lives in the in-process synthetic units in
    # tools-marketplace-inventory/test_scan_planning_inventory.py.
    'pm-plugin-development/tools-marketplace-inventory/integration/test_scan_planning_inventory_smoke.py',
    # Real-tree dependency-graph smokes — build a dependency index over the
    # actual marketplace/bundles/ tree (full validate + a real shipped chain).
    # The per-subcommand / per-filter / output-format coverage lives in the
    # in-process synthetic-graph units in
    # tools-marketplace-inventory/test_resolve_dependencies.py.
    'pm-plugin-development/tools-marketplace-inventory/integration/test_resolve_dependencies_smoke.py',
]


# =============================================================================
# Executor Bootstrap (CI session setup)
# =============================================================================


class ExecutorBootstrapError(RuntimeError):
    """The suite's executor substrate could not be brought into existence.

    Raised by :func:`_ensure_executor_present` at conftest-import time, which
    aborts the run. That is the point. The bootstrap used to print a warning and
    return, which meant a broken substrate produced a green run over a smaller
    suite: the tests that subprocess to the executor either skipped themselves or
    failed far from the cause, and nothing in the summary said the substrate was
    the reason.
    """


#: The stdout token a generation failure carries. ``generate_executor.main()``
#: ends ``print(serialize_toon(result)); return 0`` with no branch on
#: ``result['status']``, so an expected error is announced in the PAYLOAD and
#: never in the exit code. Named as a constant so the bootstrap and the test
#: that drives it through the subprocess boundary read the same token.
EXECUTOR_GENERATION_ERROR_TOKEN = 'status: error'

#: The base-directory overrides the executor bootstrap must NOT hand its child.
#: Both outrank the cwd walk in the generator's own target resolution, so an
#: inherited value — the suite's autouse sandbox exports ``PLAN_BASE_DIR`` —
#: writes the executor into whatever checkout that variable names. The AUTHORITY
#: is ``file_ops.TRACKED_CONFIG_ENV_OVERRIDES`` (the resolver's own list); this
#: bootstrap runs before the conftest's sys.path setup, so it cannot import the
#: resolver here, and ``test_generate_executor_bootstrap`` asserts the two lists
#: stay identical.
INHERITED_BASE_DIR_OVERRIDES = ('PLAN_TRACKED_CONFIG_DIR', 'PLAN_BASE_DIR')


def _ensure_executor_present(
    project_root: Path | None = None,
    generator: Path | None = None,
) -> None:
    """Generate ``.plan/execute-script.py`` if missing, or fail the run.

    The executor is gitignored, so a fresh checkout (CI runner, ephemeral
    container) doesn't have it. Several script-under-test invocations
    (e.g., ``tools-input-validation``'s lesson-ID anchor) subprocess to
    ``python3 .plan/execute-script.py ...``, and the real-tree
    argument-naming corpus asserts the substrate is present rather than
    skipping when it is not — so its verdict rests on this bootstrap.

    Idempotent: re-runs are no-ops if the executor is already present.

    ``project_root`` and ``generator`` default to the real checkout and the real
    generator. They are parameters so a test can drive this bootstrap against a
    stub generator THROUGH THE SUBPROCESS BOUNDARY — an in-process monkeypatch
    is invisible to ``subprocess.run``, so the failure-detection branch below
    could otherwise only be read, never exercised.

    **Failure detection is on the payload, not on the exit code.** The removed
    ``check=True`` could not fire on ANY expected generation error: the
    generator reports template-not-found, each of its five write guards, and an
    unresolvable base path as ``status: error`` at exit ``0``. Trusting the exit
    code alone therefore left this bootstrap returning having written nothing and
    raised nothing. Six refusal paths are reachable this way; the fail-open guard
    is NOT among them, because this bootstrap returns early when the executor
    already exists, so the previous-surfaces map it compares against is always
    empty here.

    **The write is confined to the checkout it was asked to prepare.** The
    generator's target is derived from its environment and cwd, not from this
    call, so the bootstrap removes the two inherited base-dir overrides and
    materialises this checkout's own ``.plan/local`` boundary before spawning it.
    An environment variable or an enclosing checkout can then no longer redirect
    the write: the file lands at ``project_root/.plan/execute-script.py`` or the
    post-check raises naming the path.

    Raises:
        ExecutorBootstrapError: when the generator is missing, when running it
            raises, or when it did not produce an executor — the last covering
            both an expected refusal announced in the payload at exit ``0`` and a
            run that claimed success while writing nothing. Every one is a
            broken-environment condition rather than an environment the suite
            does not apply to, so every one stops the run and names what went
            wrong.
    """
    if project_root is None:
        project_root = PROJECT_ROOT
    executor_path = project_root / PLAN_DIR_NAME / 'execute-script.py'
    if executor_path.exists():
        return

    if generator is None:
        generator = (
            MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'tools-script-executor' / 'scripts' / 'generate_executor.py'
        )
    if not generator.exists():
        raise ExecutorBootstrapError(
            f'Cannot bootstrap the executor: the generator is missing at {generator}. '
            f'The suite subprocesses to {executor_path} and asserts its presence, so a '
            f'run without it would cover less than it reports.'
        )

    # Pin the generator's output to THIS checkout. It writes to
    # ``get_tracked_config_dir()/execute-script.py``, which reads an inherited
    # ``PLAN_BASE_DIR`` / ``PLAN_TRACKED_CONFIG_DIR`` FIRST and otherwise walks up
    # from its cwd to the nearest ancestor holding ``.plan/local``. Either input
    # can name another checkout: this suite's own autouse sandbox exports
    # ``PLAN_BASE_DIR``, and a clone under another checkout's ``.plan/temp/`` is
    # nested inside that tree, so the walk reaches it — which replaced the main
    # checkout's executor with the clone's script surface. The bootstrap therefore
    # supplies BOTH inputs: the two overrides are removed from the child's
    # environment, and the ``.plan/local`` boundary is created in this checkout so
    # the walk cannot pass it. The post-check below still proves the file landed
    # where it was asked to.
    try:
        plan_dir = project_root / PLAN_DIR_NAME
        if plan_dir.is_symlink():
            raise ExecutorBootstrapError(
                f'Executor bootstrap refuses to prepare {plan_dir}: it is a symlink, so the '
                f'{PLAN_DIR_NAME}/local boundary and the executor written through it can land '
                f'outside {project_root}.'
            )
        plan_local = plan_dir / 'local'
        plan_local.mkdir(parents=True, exist_ok=True)
        if plan_local.is_symlink() or not plan_local.resolve().is_relative_to(project_root.resolve()):
            raise ExecutorBootstrapError(
                f'Executor bootstrap refuses to pin its output to {project_root}: {plan_local} '
                f'resolves to {plan_local.resolve()}, outside the checkout.'
            )
    except OSError as exc:
        raise ExecutorBootstrapError(
            f'Executor bootstrap cannot pin its output to {project_root}: '
            f'creating {PLAN_DIR_NAME}/local failed ({exc}). Without that boundary the '
            f'generator resolves the nearest ancestor checkout instead.'
        ) from exc
    child_env = {key: value for key, value in os.environ.items() if key not in INHERITED_BASE_DIR_OVERRIDES}

    try:
        result = subprocess.run(
            ['python3', str(generator), 'generate'],
            cwd=project_root,
            env=child_env,
            capture_output=True,
            text=True,
            # COUPLED to ``generate_executor._DEFAULT_SURFACE_BUDGET_SECONDS``,
            # whose value is 180.0 seconds. That budget bounds accept-set
            # derivation ALONE — discovery, probe writing and the atomic write
            # all run after it is spent — so this timeout must stay strictly
            # above it with margin. The retired value of 120 sat BELOW the
            # budget and could kill a generation the generator itself still
            # considered within budget. The mirror comment at that constant
            # names this 300, so moving either number without the other leaves
            # one of the two comments wrong.
            timeout=300,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        detail = getattr(exc, 'stderr', None) or ''
        raise ExecutorBootstrapError(
            f'Executor bootstrap failed while running {generator}: {exc}. {detail}'.rstrip()
        ) from exc

    # Three independent readings of "the generation did not succeed", because no
    # single one covers the whole space: a crash shows in the exit code, an
    # expected refusal only in the payload, and a silent no-write only on disk.
    # All three raise rather than warn — a warning let the run continue over a
    # broken substrate and report green on a smaller suite, which is the failure
    # this bootstrap is closed against.
    wrote_executor = executor_path.exists()
    if result.returncode != 0 or EXECUTOR_GENERATION_ERROR_TOKEN in result.stdout or not wrote_executor:
        raise ExecutorBootstrapError(
            f'Executor bootstrap failed while running {generator}: '
            f'exit={result.returncode} executor_written={wrote_executor} '
            f'stdout={result.stdout.strip()} stderr={result.stderr.strip()}'
        )


_ensure_executor_present()


# =============================================================================
# Cross-Skill Import Setup (mirrors executor PYTHONPATH)
# =============================================================================


def _setup_marketplace_pythonpath() -> list[str]:
    """
    Set up sys.path for cross-skill imports, mirroring executor behavior.

    The executor (.plan/execute-script.py) builds PYTHONPATH from all script
    directories so scripts can import from any skill. This function does the
    same for tests.

    Returns:
        List of directories added to sys.path
    """
    script_dirs = set()

    # Scan marketplace for all scripts/ directories and their immediate subdirectories
    for bundle_dir in MARKETPLACE_ROOT.iterdir():
        if not bundle_dir.is_dir():
            continue
        skills_dir = bundle_dir / 'skills'
        if not skills_dir.exists():
            continue
        for skill_dir in skills_dir.iterdir():
            if not skill_dir.is_dir():
                continue
            scripts_dir = skill_dir / 'scripts'
            if scripts_dir.exists():
                script_dirs.add(str(scripts_dir))
                # Scan immediate subdirectories (supports organized layouts
                # like script-shared/scripts/build/, scripts/extension/)
                for child in scripts_dir.iterdir():
                    if child.is_dir() and not child.name.startswith('.') and child.name != '__pycache__':
                        script_dirs.add(str(child))

    # Add to sys.path (avoid duplicates)
    added = []
    for script_dir in sorted(script_dirs):
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
            added.append(script_dir)

    return added


# Set up PYTHONPATH immediately on import
_MARKETPLACE_SCRIPT_DIRS = _setup_marketplace_pythonpath()

# Import the cross-skill modules the suite shares HERE, at root-conftest import
# time, which is before any test module is imported. That ordering is the whole
# point: whichever import runs first is the one that binds the name in
# ``sys.modules``, and every later importer gets that object. Binding them from
# the root conftest makes the real modules the ones every test sees, rather than
# leaving the binding to whichever test module happened to be collected first.
import plan_logging as _plan_logging  # noqa: E402
import run_config as _run_config  # noqa: E402

# Add test subdirectories with shared helpers to sys.path so tests can
# import them without manual sys.path manipulation
_TEST_HELPER_DIRS = [
    str(TEST_ROOT / 'plan-marshall'),
    str(TEST_ROOT / 'pm-plugin-development'),
    str(TEST_ROOT / '_shared'),
]
for _helper_dir in _TEST_HELPER_DIRS:
    if _helper_dir not in sys.path:
        sys.path.insert(0, _helper_dir)

# The registered-teardown helper every long-lived system temp root in the test
# tree goes through (see ``test/_shared/_system_temp.py``). Bound here, before any
# test module imports it, so the drain below and the creating module share one
# registry object.
import _system_temp  # noqa: E402

# Shared isolation fixtures live directly in this root conftest rather than
# in bundle-scoped ``_fixtures.py`` modules: the production modules they
# redirect (``_providers_core``, ``_config_core``) live in the plan-marshall
# bundle but are used by tests across every bundle, so a single root-level
# fixture avoids duplication. Bundle-scoped fixture modules via
# ``pytest_plugins`` are still the right pattern for anything genuinely
# bundle-specific.


# =============================================================================
# Script Runner
# =============================================================================


class ScriptResult:
    """Result from running a script."""

    def __init__(self, returncode: int, stdout: str, stderr: str):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr

    @property
    def success(self) -> bool:
        """True if script exited with code 0."""
        return self.returncode == 0

    def json(self) -> dict[str, Any]:
        """Parse stdout as JSON. Raises ValueError if invalid."""
        if not self.stdout.strip():
            raise ValueError(f'Empty stdout. stderr: {self.stderr}')
        data: dict[str, Any] = json.loads(self.stdout)
        return data

    def toon(self) -> dict[str, Any]:
        """Parse stdout as TOON. Raises ValueError if invalid."""
        from toon_parser import parse_toon

        if not self.stdout.strip():
            raise ValueError(f'Empty stdout. stderr: {self.stderr}')
        data: dict[str, Any] = parse_toon(self.stdout)
        return data

    def json_or_error(self) -> dict[str, Any]:
        """Parse stdout as JSON, or stderr if stdout is empty."""
        if self.stdout.strip():
            data: dict[str, Any] = json.loads(self.stdout)
            return data
        if self.stderr.strip():
            error_data: dict[str, Any] = json.loads(self.stderr)
            return error_data
        return {'error': 'No output'}

    def toon_or_error(self) -> dict[str, Any]:
        """Parse stdout as TOON, or stderr if stdout is empty."""
        from toon_parser import parse_toon

        if self.stdout.strip():
            data: dict[str, Any] = parse_toon(self.stdout)
            return data
        if self.stderr.strip():
            data = parse_toon(self.stderr)
            return data
        return {'error': 'No output'}

    def __repr__(self) -> str:
        return f'ScriptResult(returncode={self.returncode}, stdout={len(self.stdout)}b, stderr={len(self.stderr)}b)'


@overload
def run_clean_python_subprocess(
    args: Sequence[str | Path],
    *,
    input: str | bytes | None = None,
    text: Literal[False] = False,
    timeout: int = 30,
    env_overrides: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]: ...


@overload
def run_clean_python_subprocess(
    args: Sequence[str | Path],
    *,
    input: str | bytes | None = None,
    text: Literal[True],
    timeout: int = 30,
    env_overrides: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]: ...


def run_clean_python_subprocess(
    args: Sequence[str | Path],
    *,
    input: str | bytes | None = None,
    text: bool = False,
    timeout: int = 30,
    env_overrides: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[Any]:
    """Run Python without inheriting ``PYTHONPATH`` and return the raw result.

    Tests that exercise import bootstraps need a genuinely clean interpreter.
    Keeping the scrub in the shared harness prevents each test from rebuilding the
    same environment independently.
    """
    env = {key: value for key, value in os.environ.items() if key != 'PYTHONPATH'}
    if env_overrides:
        env.update(env_overrides)
    argv = [sys.executable, *(str(arg) for arg in args)]
    return subprocess.run(
        argv,
        input=input,
        capture_output=True,
        text=text,
        timeout=timeout,
        env=env,
    )


def run_script(
    script_path: str | Path,
    *args: str,
    input_data: str | None = None,
    cwd: str | Path | None = None,
    timeout: int = 30,
    env_overrides: dict[str, str] | None = None,
) -> ScriptResult:
    """
    Run a Python script and capture its output.

    Args:
        script_path: Path to the script to run
        *args: Command line arguments to pass
        input_data: Optional stdin input
        cwd: Working directory (defaults to current)
        timeout: Timeout in seconds (default 30)

    Returns:
        ScriptResult with returncode, stdout, stderr

    Example:
        result = run_script(SCRIPT_PATH, '--mode', 'structured', input_data=content)
        assert result.success
        data = result.json()
    """
    # Build environment with PYTHONPATH for cross-skill imports
    env = os.environ.copy()
    pythonpath = os.pathsep.join(_MARKETPLACE_SCRIPT_DIRS)
    if 'PYTHONPATH' in env:
        pythonpath = pythonpath + os.pathsep + env['PYTHONPATH']
    env['PYTHONPATH'] = pythonpath

    if env_overrides:
        env.update(env_overrides)

    result = subprocess.run(
        [sys.executable, str(script_path)] + list(args),
        capture_output=True,
        text=True,
        input=input_data,
        cwd=cwd,
        timeout=timeout,
        env=env,
    )
    return ScriptResult(result.returncode, result.stdout, result.stderr)


def get_script_path(bundle: str, skill: str, script: str) -> Path:
    """
    Get the path to a marketplace script.

    Args:
        bundle: Bundle name (e.g., 'plan-marshall')
        skill: Skill name (e.g., 'plan-files')
        script: Script filename (e.g., 'parse-plan.py')

    Returns:
        Absolute path to the script

    Raises:
        FileNotFoundError: If script doesn't exist
    """
    path = MARKETPLACE_ROOT / bundle / 'skills' / skill / 'scripts' / script
    if not path.exists():
        raise FileNotFoundError(f'Script not found: {path}')
    return path


def get_scripts_dir(bundle: str, skill: str) -> Path:
    """Return the ``scripts/`` directory for a marketplace skill.

    Centralizes the scripts-dir resolution that test files previously open-coded
    as a per-test ``_SCRIPTS_DIR = PROJECT_ROOT / 'marketplace' / 'bundles' /
    ... / 'scripts'`` constant. Resolution anchors on :data:`MARKETPLACE_ROOT`
    (the marketplace-bundles layout) — no per-test ``Path(__file__).parents[N]``
    arithmetic.

    Args:
        bundle: Bundle name (e.g., ``'plan-marshall'``).
        skill: Skill name (e.g., ``'plugin-doctor'``).

    Returns:
        Absolute path to ``<bundle>/skills/<skill>/scripts``.

    Raises:
        FileNotFoundError: when the resolved scripts directory does not exist.
    """
    scripts_dir = MARKETPLACE_ROOT / bundle / 'skills' / skill / 'scripts'
    if not scripts_dir.is_dir():
        raise FileNotFoundError(f'Scripts dir not found: {scripts_dir}')
    return scripts_dir


def get_skill_dir(bundle: str, skill: str) -> Path:
    """Return the root directory for a marketplace skill.

    The anchor for every file a skill ships, wherever it lives. :func:`get_scripts_dir`
    is the narrower accessor for the ``scripts/`` subtree and raises for a skill that
    has none; this one resolves the skill itself, so a module at the skill ROOT is
    addressable. The bundle ``plan-marshall-plugin`` skills are the shape that needs
    it: each ships a root-level ``extension.py``, and most of them ship no ``scripts/``
    directory at all for the scripts-relative accessor to resolve against.

    Args:
        bundle: Bundle name (e.g. ``'pm-dev-python'``).
        skill: Skill name (e.g. ``'plan-marshall-plugin'``).

    Returns:
        Absolute path to ``<bundle>/skills/<skill>``.

    Raises:
        FileNotFoundError: when the resolved skill directory does not exist.
    """
    skill_dir = MARKETPLACE_ROOT / bundle / 'skills' / skill
    if not skill_dir.is_dir():
        raise FileNotFoundError(f'Skill dir not found: {skill_dir}')
    return skill_dir


def add_skill_scripts_to_path(bundle: str, skill: str) -> Path:
    """Put a skill's ``scripts/`` directory on ``sys.path`` (idempotent).

    The narrow escape hatch for helper modules that :func:`load_script_module`
    cannot serve: a cluster of sibling scripts that reference **each other by
    bare name at import time**. Loading such a module by file location leaves
    its siblings unresolvable, so the directory itself must be importable.

    Prefer :func:`load_script_module` everywhere else — it needs no path
    mutation and keeps resolution keyed to ``(bundle, skill, script_file)``.

    Args:
        bundle: Bundle name (e.g., ``'plan-marshall'``).
        skill: Skill name (e.g., ``'plan-marshall'``).

    Returns:
        The scripts directory that is now on ``sys.path``.

    Raises:
        FileNotFoundError: when the resolved scripts directory does not exist.
    """
    scripts_dir = get_scripts_dir(bundle, skill)
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    return scripts_dir


def load_script_module(
    bundle: str,
    skill: str,
    script_file: str,
    module_name: str | None = None,
    *,
    register: bool = True,
):
    """Load a marketplace script as a module via ``spec_from_file_location``.

    Single-registration invariant: each helper registers once under its canonical
    stem. A second load of the same name in the same module displaces the first,
    so collection order decides which copy survives. Pass ``register=False`` when
    only the returned module is needed — it publishes nothing and can never
    duplicate a registration. This module is the single registration point; a
    nested ``conftest.py`` anywhere under ``test/**/`` shadows it by module name.
    See ``pm-dev-python:pytest-testing`` § "Single Test-Module Registration" and
    the ``r8_*`` guards in ``test/test_harness_shape_guards.py``.

    Replaces the per-test ``importlib.util.spec_from_file_location`` +
    ``module_from_spec`` + ``exec_module`` boilerplate. The loaded module is
    registered in :data:`sys.modules` (matching the historical per-test pattern)
    so intra-module relative references and dataclass ``__module__`` lookups
    resolve correctly.

    ⛔ That registration REPLACES any existing entry under the same name, and the
    displaced object does not disappear — a module that already did ``import X``
    keeps a reference to the old one, so the two copies coexist and only the loader's
    is reachable through ``sys.modules``. A later ``importlib.reload`` on the
    displaced copy then fails, and whether it does depends on collection order, which
    makes the defect a flaky green rather than a clean red. Two escapes are provided,
    and a caller that does not need the module reachable by name should take one:

    * ``module_name='...'`` publishes under a name of the caller's choosing, which
      can be made collision-proof;
    * ``register=False`` publishes nothing at all. Correct whenever the test only
      needs the returned object. It is NOT correct when the loaded module resolves
      its own name through ``sys.modules`` — a dataclass ``__module__`` lookup, or a
      ``pickle`` round-trip — which is what the default exists for.

    A guard test enumerates the names this function is called with across the test
    tree and fails when one of them is also imported plainly, so a collision
    introduced later is a red build rather than an order-dependent surprise.

    Both root-level test layouts (``test/<bundle>/test_x.py``) and nested
    layouts (``test/<bundle>/<skill>/test_x.py``) use the same call — resolution
    is by ``(bundle, skill, script_file)``, never by the test file's own path.

    ``script_file`` is relative to the skill's ``scripts/`` directory, so a skill
    that ships none is not addressable here at all — :func:`get_scripts_dir` raises
    first. For a module at the SKILL ROOT, call :func:`load_skill_module`.

    Args:
        bundle: Bundle name (e.g., ``'pm-plugin-development'``).
        skill: Skill name (e.g., ``'plugin-doctor'``).
        script_file: Script filename relative to ``scripts/`` (e.g.,
            ``'_analyze_verb_chains.py'``, or ``'build/_build_cli.py'``).
        module_name: Optional explicit module name for ``sys.modules``
            registration. Defaults to the script filename stem.
        register: Whether to publish the loaded module in ``sys.modules``.
            Defaults to True.

    Returns:
        The loaded module object.

    Raises:
        FileNotFoundError: when the scripts directory or the script file is absent.
        ImportError: when the module spec cannot be created or executed.
    """
    return _exec_module_from_path(get_scripts_dir(bundle, skill) / script_file, module_name, register)


def load_skill_module(
    bundle: str,
    skill: str,
    module_file: str,
    module_name: str | None = None,
    *,
    register: bool = True,
):
    """Load a module a skill ships, addressed from the SKILL ROOT.

    The companion to :func:`load_script_module` for a file that does not live under
    ``scripts/``. Both execute the module the same way and register it under the same
    ``sys.modules`` rule; they differ only in what the path is relative to, which is
    stated by the function you call rather than inferred from the filename.

    The shape this exists for is a bundle's ``plan-marshall-plugin`` skill, whose
    ``extension.py`` sits at the skill root — most such skills ship no ``scripts/``
    directory, so :func:`load_script_module` cannot address the file at all and
    :func:`get_scripts_dir` raises before it gets the chance. Without this, a test
    for one had no option but the per-module ``spec_from_file_location`` preamble the
    house style exists to remove.

    ⛔ **Pass ``module_name`` for that shape, or ``register=False``.** EVERY bundle
    ships its extension under the same filename, so the default name — the stem — is
    ``extension`` for all of them, and loading a second displaces the first. The
    hand-rolled preambles this replaces each pass a distinct name for exactly that
    reason, and nothing imports ``extension`` plainly, so the registration guard
    cannot see the collision either.

    Args:
        bundle: Bundle name (e.g. ``'pm-dev-python'``).
        skill: Skill name (e.g. ``'plan-marshall-plugin'``).
        module_file: Path to the module, relative to the skill root (e.g.
            ``'extension.py'``).
        module_name: Optional explicit module name for ``sys.modules``
            registration. Defaults to the module filename stem.
        register: Whether to publish the loaded module in ``sys.modules``. Carries
            the same collision hazard and the same escape as
            :func:`load_script_module`. Defaults to True.

    Returns:
        The loaded module object.

    Raises:
        FileNotFoundError: when the skill directory or the module file is absent.
        ImportError: when the module spec cannot be created or executed.
    """
    return _exec_module_from_path(get_skill_dir(bundle, skill) / module_file, module_name, register)


def _exec_module_from_path(path: Path, module_name: str | None, register: bool):
    """Execute ``path`` as a module, optionally registering it in ``sys.modules``.

    The one construction both public loaders share, so the two cannot drift in how
    they name, register, or execute what they load.

    Registration is by the resolved name and REPLACES any existing entry — see
    :func:`load_script_module` for what that costs a caller holding an earlier copy.

    ⛔ The registration happens BEFORE execution, because a module body that
    resolves its own name through ``sys.modules`` needs the entry to be there
    already. That ordering means a body which raises would leave a
    half-initialised module published under its name, and a later plain
    ``import`` of that name would succeed and hand back the broken object —
    failing far from its cause. The entry is therefore removed on failure,
    which is the standard importlib pattern, so an execution error leaves
    ``sys.modules`` exactly as it found it.

    Raises:
        FileNotFoundError: when ``path`` is not a file.
        ImportError: when the module spec cannot be created.
        Exception: whatever the module body raises — ``exec_module`` propagates
            the body's own exception type rather than wrapping it.
    """
    import importlib.util

    if not path.is_file():
        raise FileNotFoundError(f'Module not found: {path}')

    name = module_name or path.stem
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f'Could not create import spec for {path}')
    module = importlib.util.module_from_spec(spec)
    if register:
        sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if register:
            sys.modules.pop(name, None)
        raise
    return module


# =============================================================================
# Argument Namespace Construction
# =============================================================================

#: Attribute names a script may publish its ``argparse.ArgumentParser`` builder
#: under. :func:`parse_ns` probes them in this order and takes the first
#: zero-argument callable that returns an ``ArgumentParser``.
#:
#: This is the documented convention referred to by :func:`parse_ns`. It is a
#: small CLOSED set rather than a name-shaped heuristic on purpose: a probe that
#: called anything matching ``*parser*`` would eventually call a function with
#: side effects, and a test helper that runs arbitrary script code to build an
#: argument list is worse than the hand-built namespace it replaces.
PARSER_BUILDER_NAMES: tuple[str, ...] = ('build_parser', '_build_parser', '_build_arg_parser')


class ParserSeamNotFound(RuntimeError):
    """A script exposes no reachable ``argparse`` parser seam.

    Raised by :func:`parse_ns` when neither seam resolves — the script publishes
    no builder from :data:`PARSER_BUILDER_NAMES`, and either has no ``main()`` or
    has one that returns without ever parsing.

    This error is deliberately loud. :func:`parse_ns` exists because a hand-built
    ``argparse.Namespace`` carries only the attributes its author remembered, not
    the parser's defaults — so a flag added to a script with a default breaks
    production while every hand-built namespace keeps passing. Degrading to a
    hand-built namespace on the no-seam path would reintroduce exactly that
    defect at exactly the call sites least able to notice it, so the no-seam path
    raises instead.
    """


class _ParseIntercepted(BaseException):
    """Internal sentinel that unwinds a script's ``main()`` at its parse call.

    Derives from :class:`BaseException` rather than :class:`Exception` so that a
    broad ``except Exception`` inside a script's ``main()`` cannot swallow it and
    let the command body run after all.
    """

    def __init__(self, namespace: argparse.Namespace) -> None:
        super().__init__('argparse namespace captured')
        self.namespace = namespace


def _parser_from_builder(module: ModuleType) -> argparse.ArgumentParser | None:
    """Return the parser from the module's published builder, or ``None``.

    A builder that requires arguments is not a seam :func:`parse_ns` can use
    (``ci_base.build_parser`` takes the script's command table, for example), so
    a ``TypeError`` from the zero-argument call falls through to the next
    candidate name rather than failing the whole resolution.
    """
    for name in PARSER_BUILDER_NAMES:
        builder = getattr(module, name, None)
        if not callable(builder):
            continue
        try:
            parser = builder()
        except TypeError:
            continue
        if isinstance(parser, argparse.ArgumentParser):
            return parser
    return None


def _parse_via_main(module: ModuleType, label: str, argv: list[str]) -> argparse.Namespace:
    """Capture the namespace a script's ``main()`` would parse, without running it.

    ``argparse.ArgumentParser.parse_args`` is patched for the duration of one
    ``main()`` call: the real parser still does the parsing (so every default,
    ``type=`` conversion and subparser binding is the production one), but the
    result is captured and the stack is unwound before ``main()`` reaches the
    command body.
    """
    main = getattr(module, 'main', None)
    if not callable(main):
        raise ParserSeamNotFound(
            f'{label}: no parser seam — the module publishes none of {PARSER_BUILDER_NAMES} and has no callable main().'
        )

    real_parse_args = argparse.ArgumentParser.parse_args
    #: Set the moment the real parser is entered. It distinguishes the two ways
    #: ``main()`` can exit without yielding a namespace: a parser that REJECTED
    #: argv (reached, so the caller's command line is the defect) versus a script
    #: that exits BEFORE parsing (never reached, so there is no usable seam).
    parser_entered = False

    def _intercept(
        self: argparse.ArgumentParser,
        args: Any = None,
        namespace: Any = None,
    ) -> argparse.Namespace:
        nonlocal parser_entered
        parser_entered = True
        parsed = real_parse_args(self, argv if args is None else args, namespace)
        raise _ParseIntercepted(parsed)

    saved_argv = sys.argv
    sys.argv = [label, *argv]
    try:
        with mock.patch.object(argparse.ArgumentParser, 'parse_args', _intercept):
            main()
    except _ParseIntercepted as captured:
        return captured.namespace
    except SystemExit:
        if parser_entered:
            # The real parser rejected argv. That is the caller's command line
            # being wrong, which is exactly what the published-builder seam
            # surfaces as SystemExit too — so both seams fail the same way.
            raise
        raise ParserSeamNotFound(
            f'{label}: main() exited before reaching its parse_args call, so no '
            f'parser seam was reachable for argv {argv!r}.'
        ) from None
    finally:
        sys.argv = saved_argv

    if parser_entered:
        raise ParserSeamNotFound(
            f'{label}: the parser was entered for argv {argv!r} but main() returned '
            'without yielding a namespace — it caught the parse failure itself.'
        )
    raise ParserSeamNotFound(f'{label}: main() returned without calling parse_args, so no namespace could be captured.')


def parse_ns(bundle: str, skill: str, script: str, *argv: str, register: bool = True) -> argparse.Namespace:
    """Build an ``argparse.Namespace`` by running the script's OWN parser.

    The shared replacement for a hand-built ``argparse.Namespace(...)``. A
    hand-built namespace carries only the attributes its author remembered; the
    namespace returned here carries every default the production CLI would apply,
    because the production parser produced it.

    Args:
        bundle: Bundle name (e.g. ``'plan-marshall'``).
        skill: Skill name (e.g. ``'manage-tasks'``).
        script: Script filename (e.g. ``'manage-tasks.py'``).
        *argv: The command line, one token per argument, exactly as it would be
            typed after the script name — e.g.
            ``parse_ns('plan-marshall', 'manage-files', 'manage-files.py',
            'read', '--plan-id', 'p', '--file', 'task.md')``.
        register: Whether the script module this loads is published in
            ``sys.modules``. Defaults to True, matching :func:`load_script_module`.
            Pass False when the caller wants only the namespace — which is the usual
            case here — so building one cannot displace a registration another test
            module imports plainly. See :func:`load_script_module` for the hazard.

    Returns:
        The namespace the script's parser produces for ``argv``.

    Raises:
        ParserSeamNotFound: when no parser seam resolves — see below.
        SystemExit: propagated from the parser when ``argv`` is invalid. The
            caller passed a command line the real CLI would reject, which is a
            defect in the test rather than in the script. Both seams fail this
            way, so the error a caller sees does not depend on which seam the
            script happens to expose.

    Two seams, in order
    -------------------
    1. **A published builder.** The module attribute named by
       :data:`PARSER_BUILDER_NAMES` is called with no arguments and its parser is
       used directly. This is the cheap path: nothing but the builder runs.
    2. **Interception at ``main()``'s parse call.** Most scripts in this tree
       build their parser *inside* ``main()``, where it is not reachable as an
       object. For those, ``main()`` is invoked with
       ``argparse.ArgumentParser.parse_args`` patched, so the real parser still
       performs the parse and the stack is unwound the instant it returns.

    The handler the command line names never runs: interception unwinds the stack
    at the parse, before ``main()`` can dispatch. What seam 2 DOES run is whatever
    ``main()`` executes *before* it parses. For an ordinary argparse CLI that is
    nothing — a script cannot meaningfully act before it knows its arguments — but
    two shapes break that convention, and seam 1 is what a caller should prefer
    for them:

    * A **router** script that resolves and dispatches an operation *before*
      reaching ``parse_args`` runs that pre-dispatch logic.
      ``plan-marshall:platform-runtime:platform_runtime.py`` is the observed case:
      its ``main()`` reads the marshal config, mutates ``sys.path`` and dispatches,
      and only a *handler's* parser is ever interceptable.
    * A script that parses with ``parse_known_args`` instead of ``parse_args`` is
      not intercepted at all. Only ``parse_args`` is patched, deliberately:
      ``parse_args`` calls ``parse_known_args`` internally, so patching both would
      capture the inner call and yield a partially-parsed namespace.

    Both shapes end in :class:`ParserSeamNotFound` rather than in a wrong
    namespace, so neither fails silently — but a router script's pre-dispatch work
    will already have run by the time the error is raised.

    Neither seam is a fallback to a *hand-built* namespace: both return the real
    parser's own output, and the no-seam case raises
    :class:`ParserSeamNotFound` rather than degrading.

    Cost: this re-executes the script module on every call (via
    :func:`load_script_module`, which by default also re-registers it in
    ``sys.modules`` — pass ``register=False`` to suppress that). A
    test that builds many namespaces should hoist the call into a fixture or a
    module-level constant rather than calling it per assertion, and should not
    assume the module object the parser came from is the same instance the test
    holds a reference to.
    """
    module = load_script_module(bundle, skill, script, register=register)
    label = f'{bundle}:{skill}:{script}'

    parser = _parser_from_builder(module)
    if parser is not None:
        return parser.parse_args(list(argv))

    return _parse_via_main(module, label, list(argv))


# =============================================================================
# Temp File Helpers
# =============================================================================


def create_temp_file(content: str, suffix: str = '.md', dir: str | Path | None = None) -> Path:
    """
    Create a temporary file with content.

    Args:
        content: File content
        suffix: File extension (default .md)
        dir: Directory to create in (default system temp)

    Returns:
        Path to created file (caller must delete)

    Example:
        temp_file = create_temp_file("# Test\\nContent")
        try:
            result = run_script(SCRIPT, str(temp_file))
        finally:
            temp_file.unlink()
    """
    fd, path = tempfile.mkstemp(suffix=suffix, dir=dir)
    try:
        os.write(fd, content.encode('utf-8'))
    finally:
        os.close(fd)
    return Path(path)


# =============================================================================
# Pytest Fixtures
# =============================================================================

import pytest  # noqa: E402

# =============================================================================
# Required-tool preflight (checked once per session)
# =============================================================================

#: External binaries the suite shells out to and may therefore assume are on
#: ``PATH``. :func:`pytest_sessionstart` checks the set ONCE per session and
#: fails the run loudly, naming what is missing.
#:
#: These are REQUIRED, not optional. The tests that use them previously carried
#: 42 per-test ``shutil.which`` skip guards spread over 37 distinct tests — the
#: two counts are NOT the same number, because five tests guarded on BOTH
#: binaries and so carried two decorators each. A missing binary turned the run
#: quietly smaller: the suite reported green while dropping up to 37 tests (28 on
#: an absent ``git``, 14 on an absent ``rsync``), and nothing in the output said
#: so. One loud preflight replaces all 42 guards, so an absent tool is a failed
#: run rather than a silent coverage hole.
#:
#: Tooling a test may legitimately run WITHOUT is deliberately absent from this
#: tuple — ``pyright-langserver`` is the standing example. Those tests keep their
#: own guards, because their absence is an expected environment difference rather
#: than a broken one. Adding an optional tool here would fail every run on every
#: machine that does not install it.
REQUIRED_TOOLS: tuple[str, ...] = ('git', 'rsync')


def pytest_sessionstart() -> None:
    """Refuse to run the suite when a required external tool is missing.

    Fails rather than skips, and fails at session start rather than per test.
    A skip lets the run finish green with less coverage than it advertises;
    failing here means the operator learns immediately, and learns which tool to
    install.

    Declares no parameters on purpose: pluggy passes a hook only the arguments it
    asks for, and this check needs none of the session state.
    """
    missing = [tool for tool in REQUIRED_TOOLS if shutil.which(tool) is None]
    if not missing:
        return
    raise pytest.UsageError(
        'Required external tool(s) not found on PATH: '
        + ', '.join(missing)
        + '.\n\nThis suite requires all of: '
        + ', '.join(REQUIRED_TOOLS)
        + '. Install the missing tool(s) and re-run. The tests that need them are '
        'no longer individually skipped, so a missing tool fails the run instead '
        'of silently shrinking it.'
    )


#: Context managers that OWN ``PLAN_BASE_DIR`` for the block they wrap. A module
#: naming one of them drives real plan state even when it never requests the
#: ``plan_context`` fixture, which is the gap a fixture-name-only predicate left:
#: those modules are precisely the ones whose redirect the guard exists to verify,
#: and they were the ones it skipped. ``EmptyPlanContext`` is listed in full rather
#: than left to the ``PlanContext`` substring, so the set reads as the enumeration
#: it is.
_REAL_STATE_SYMBOLS = ('PlanContext', 'EmptyPlanContext', 'BuildContext')

#: Shapes that SET the ``PLAN_BASE_DIR`` binding, as opposed to reading it. Setting
#: it is choosing where plan state lands — the decision whose outcome the guard
#: checks. Reading it is being a passenger of the autouse sandbox, which needs no
#: check. Both the env-var and the ``_config_core`` module-attribute routes count,
#: because both redirect the same resolver.
_PLAN_BASE_DIR_SET_RE = re.compile(
    r"""setenv\(\s*['"]PLAN_BASE_DIR['"]
      | setattr\([^)]*['"]PLAN_BASE_DIR['"]
      | os\.environ\[\s*['"]PLAN_BASE_DIR['"]\s*\]\s*=
      | ^\s*PLAN_BASE_DIR\s*=
    """,
    re.VERBOSE | re.MULTILINE,
)

#: Per-module-path memo for :func:`_module_drives_real_state`. Collection asks the
#: question once per ITEM; without the memo a 400-test module would be read 400
#: times, turning an O(modules) scan into an O(tests) one.
_REAL_STATE_MODULE_CACHE: dict[str, bool] = {}


def _module_drives_real_state(module_path) -> bool:
    """Whether a test module's SOURCE shows it driving real plan state.

    Source text rather than imported module attributes, because the reference that
    matters is usually inside a function body — ``with PlanContext(...)`` or a
    ``monkeypatch.setenv('PLAN_BASE_DIR', ...)`` call — where no module-level
    attribute records it, and an attribute scan would report the module clean.

    An unreadable path answers ``False``: the predicate only ever ADDS a marker, so
    a read failure costs a skipped backstop snapshot rather than a spurious one,
    and it must not break collection for a file pytest could nonetheless import.
    """
    key = str(module_path)
    cached = _REAL_STATE_MODULE_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        source = Path(key).read_text(encoding='utf-8')
    except OSError:
        _REAL_STATE_MODULE_CACHE[key] = False
        return False
    drives = any(symbol in source for symbol in _REAL_STATE_SYMBOLS) or bool(_PLAN_BASE_DIR_SET_RE.search(source))
    _REAL_STATE_MODULE_CACHE[key] = drives
    return drives


def pytest_collection_modifyitems(items):
    """Lock the ``allow_pollution`` escape hatch shut, and scope the pollution
    guard to the tests that drive real credential/plan state.

    **allow_pollution lock.** The ``allow_pollution`` marker stays registered in
    ``pyproject.toml`` and is still honoured by ``_pollution_guard``,
    ``_plan_base_dir_sandbox`` and ``_credentials_dir_sandbox`` — but no test in
    this suite is permitted to carry it. Locking the escape hatch shut at
    collection time means a new opt-out is rejected as a session-level error with
    the offending nodeids, instead of silently disarming the isolation guards for
    that test.

    **Guard scoping.** ``_pollution_guard`` takes a real-path snapshot before AND
    after every test it runs on, reading the developer's real
    ``~/.plan-marshall/credentials/`` listing and the tracked ``.plan/local/``
    tree. Because the autouse sandboxes already make a real-tree write
    structurally impossible, that snapshot is a BACKSTOP that only needs to verify
    the redirect held for the tests that actually drive credential/plan state.

    ``touches_real_state`` is therefore applied by DERIVATION, on two signals:

    1. the test requests the ``plan_context`` fixture — the canonical plan-state
       fixture; or
    2. the test's module names one of :data:`_REAL_STATE_SYMBOLS` or sets
       ``PLAN_BASE_DIR`` (:data:`_PLAN_BASE_DIR_SET_RE`) — i.e. it redirects the
       resolver itself rather than inheriting the autouse sandbox.

    Signal 1 alone left the state-driving modules that never touch the fixture
    unmarked, so the backstop skipped exactly the tests it exists for. Every other
    (pure-logic) test still skips the snapshot, which is the cost this scoping was
    introduced to remove.

    **Collection order (``PM_TEST_ORDER``).** Setting ``PM_TEST_ORDER=reverse``
    reverses ``items`` in place as this hook's LAST action, so a suite can be run
    in the opposite collection order to expose order-dependent state leaking
    between tests. Any other value — and the variable's absence — leaves the
    order untouched, so the default run is byte-for-byte unchanged. Pair it with
    ``--no-parallel``: the default ``-n auto --dist=loadgroup`` run distributes a
    module's items across workers, so it neither establishes nor tests a fixed
    order.
    """
    opted_out = [item.nodeid for item in items if item.get_closest_marker('allow_pollution')]
    if opted_out:
        raise pytest.UsageError(
            'Pollution escape hatch is locked: @pytest.mark.allow_pollution is not '
            'permitted in this suite, but the following tests carry it:\n  '
            + '\n  '.join(sorted(opted_out))
            + '\n\nIsolate the test via the autouse sandboxes (plan_context / '
            'PlanContext / monkeypatch) instead of opting out of them.'
        )

    for item in items:
        if 'plan_context' in getattr(item, 'fixturenames', ()):
            item.add_marker('touches_real_state')
            continue
        module_path = getattr(item, 'path', None)
        if module_path is not None and _module_drives_real_state(module_path):
            item.add_marker('touches_real_state')

    if os.environ.get('PM_TEST_ORDER') == 'reverse':
        items.reverse()


# =============================================================================
# Routing-guard population sizes, published on every run
# =============================================================================

#: The module-level constant a population-derived guard module publishes to opt
#: into the population header, beside its ``GUARD_POPULATION_SIZE``. The header
#: reads that pair rather than re-deriving anything, so the number reported is
#: the number the guard actually swept. Publishing the constant IS the
#: registration — there is no roster to add a row to, so none can drift. Matched
#: at the START of a line so a module that merely MENTIONS the name — this file
#: included — is not counted as a publisher.
_GUARD_PUBLISHER_MARKER = 'GUARD_POPULATION_LABEL'

#: Both halves of the published pair. A module assigning EITHER is a publisher,
#: so one that keeps its size but loses its label (or the reverse) stays on the
#: roster — where the header reports it ``UNAVAILABLE`` and the loader-contract
#: guard fails it — instead of dropping out of the report unseen.
_GUARD_PUBLISHER_MARKERS: tuple[str, ...] = (_GUARD_PUBLISHER_MARKER, 'GUARD_POPULATION_SIZE')


def _discover_guard_publishers() -> list[str]:
    """Every ``TEST_ROOT``-relative test module that publishes a guard population.

    Derived from the tree, never transcribed: a hand-listed roster omits a live
    publisher silently, so a green run is indistinguishable from one whose guard
    vanished from the report. The sorted walk is also the report order.

    Text-matched rather than imported: this runs before collection, and importing
    every test module in the tree to read one constant would be both far more
    expensive and a source of import side effects. Detection only decides what to
    REPORT; the size itself is still read from the loaded module.
    """
    found: list[str] = []
    for path in sorted(TEST_ROOT.rglob('test_*.py')):
        try:
            text = path.read_text(encoding='utf-8')
        except OSError:
            continue
        if any(line.startswith(_GUARD_PUBLISHER_MARKERS) for line in text.splitlines()):
            found.append(path.relative_to(TEST_ROOT).as_posix())
    return found


def _guard_roster() -> list[tuple[str, str]]:
    """The modules to report, as ``(short_name, relative_path)``, in discovery order.

    Exactly the discovered publishers — membership and order both come from
    :func:`_discover_guard_publishers`. The short name is the module stem; it is
    only used in the header's ``UNAVAILABLE`` branch, where the module could not
    be loaded and so cannot supply its own ``GUARD_POPULATION_LABEL``.
    """
    return [(relative.rsplit('/', 1)[-1].removesuffix('.py'), relative) for relative in _discover_guard_publishers()]


def _load_never_registering(path: Path):
    """Execute ``path`` as a module that is NEVER published in ``sys.modules``.

    A deliberately different primitive from :func:`_exec_module_from_path`, not a
    copy of it. That one's contract is "load, and register unless told otherwise",
    which is why the loader-contract guard treats every helper reaching it as one
    whose registrations the collision guard must account for. This one cannot
    register under any argument, so it has nothing for that guard to account for —
    and the distinction is real rather than a spelling: the caller here reads one
    constant off a module pytest is about to import under that same name, and a
    registration would leave a second copy published for collection to displace.

    Nothing is cached. The only caller runs once per session per module.
    """
    import importlib.util

    if not path.is_file():
        raise FileNotFoundError(f'Module not found: {path}')
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError(f'Could not create import spec for {path}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pytest_report_header(config):
    """Publish each routing guard's derived population size at session start.

    Every one of these guards asserts over a population it DERIVES from the tree,
    and each already publishes its size in its own failure messages. That leaves
    the case those messages cannot reach: a run where the derivation quietly
    shrank and every assertion over the smaller set still passed. A green run
    reports nothing, so a population that halved looks exactly like one that did
    not. Printing the sizes unconditionally makes the shrink visible in the
    ordinary output of a passing run.

    The sizes are READ from each module rather than recomputed here. A second
    derivation in this file would be a second thing to keep in step, and it could
    report a healthy number for a sweep that used a different one.

    A module that cannot be loaded is reported as ``UNAVAILABLE`` with its error
    rather than omitted or defaulted to zero: a missing number must not read as a
    small one, and collection will surface the underlying failure properly a
    moment later. Reporting it here — instead of raising — keeps a real test
    failure from being reshaped into a session-startup error that names neither
    the test nor the cause.

    The load goes through :func:`_load_never_registering`, NOT through
    :func:`_exec_module_from_path`. This hook runs before collection, so it
    cannot read a module pytest has already imported, and it must not leave one
    published under a name collection would then displace.
    """
    entries: list[str] = []
    for short_name, relative in _guard_roster():
        try:
            module = _load_never_registering(TEST_ROOT / relative)
            label = module.GUARD_POPULATION_LABEL
            size = module.GUARD_POPULATION_SIZE
        except BaseException as exc:  # broad on purpose: the failure is reported in the entry below, never swallowed
            entries.append(f'{short_name}: UNAVAILABLE ({type(exc).__name__}: {exc})')
            continue
        entries.append(f'{label}: {size}')
    lines = ['routing-guard populations: ' + '; '.join(entries)]
    # Published unconditionally, for the same reason the populations above are: a
    # green run reports nothing, so an exception list that grew — each entry one
    # more test the suite no longer runs — would look exactly like one that did
    # not. The size is the figure a reader can watch; the entries themselves, with
    # their class and reason, are in _SKIP_EXCEPTIONS.
    lines.append(f'residual skippable set: {len(_SKIP_EXCEPTIONS)} nodeid(s) permitted to skip')
    return lines


#: Every class an entry in :data:`_SKIP_EXCEPTIONS` may carry, and the whole set
#: of them. The classes are described under that dict, where the prose closes the
#: set — "only three are legitimate" — and this constant is what makes that
#: closure checkable instead of merely asserted: ``test_skip_gate.py`` holds this
#: set and the classes the entries ACTUALLY use to each other in both directions,
#: so neither a fourth class smuggled in on a new entry nor a class declared here
#: that no entry uses can pass unseen. A closure claim nobody derives is the
#: vacuity this gate exists to remove, and it applies to the gate's own prose.
_SKIP_CLASSES: frozenset[str] = frozenset(
    {
        'absent-dependency',
        'platform-absent',
    }
)


#: The residual skippable set: every skip this suite still permits, keyed by
#: nodeid, each carrying the CLASS it belongs to and the REASON that class is
#: legitimate. :func:`pytest_sessionfinish` fails the run on any skip NOT listed
#: here, so this dict is the complete, enumerated boundary of what a green run is
#: allowed to have left uncovered.
#:
#: **The reason is enforced, not merely recorded.** An entry approves a specific
#: CAUSE for a nodeid, not the nodeid itself: a listed test that starts skipping
#: for a different cause fails the run exactly as an unlisted one does. Without
#: that, an approval granted for an absent tool would go on covering a fixture
#: that broke later — a new skip inheriting an old exemption, which is the same
#: silent loss of coverage this gate exists to catch.
#:
#: It is a named enumeration rather than a count or a path prefix on purpose. A
#: count cannot say WHICH test stopped running, and a prefix silently absorbs a
#: new skip added later to an already-listed module — which is the failure this
#: gate exists to catch. A skip that belongs here is added deliberately, with its
#: reason, in the same change that introduces it.
#:
#: Two classes are represented, and only two are legitimate. They are named
#: in :data:`_SKIP_CLASSES` so this closure is derived rather than asserted:
#: ``absent-dependency``
#:     An external tool the suite does not require. ``pyright-langserver`` is the
#:     only one: it is a real language server, deliberately NOT in
#:     :data:`REQUIRED_TOOLS`, because its absence is an ordinary environment
#:     difference rather than a broken environment. Ten nodeids across four guard
#:     sites depend on it — one module-level ``pytestmark`` covering seven tests
#:     in ``test_lsp_integration.py``, two decorators in ``test_lsp_harvest.py``,
#:     and one in ``test_lsp_harvest_search_path.py``. A dependency proposal for
#:     it is recorded with the plan rather than made here, because installing it
#:     changes what every run costs.
#:
#: ``platform-absent``
#:     A capability the running OS does not provide and no installation can add,
#:     so the test has no subject to exercise rather than a missing tool or a
#:     thin parameter. ``/proc`` is the only one: Linux publishes it and macOS
#:     does not, so ``_read_process_argv``'s ``/proc`` fast path has a real
#:     process to read in CI and nothing to read on a developer's Mac. It is
#:     deliberately NOT filed under ``absent-dependency`` — that class means a
#:     tool the suite chose not to require and that someone could install, and a
#:     class stretched to mean both a tool and a kernel interface can no longer
#:     discriminate between them, which is the whole reason the class is recorded
#:     beside the reason. Unlike the other two, an entry here is expected to be
#:     inert on the platform that HAS the capability: on Linux the nodeid runs
#:     and never reaches this list, so a green run on one platform is no evidence
#:     about the entry's standing on the other.
#:
#: ⛔ **A platform or environment guard is listed only where it has been OBSERVED
#: to fire.** The gate has now rendered its verdict on both platforms this suite
#: is run on — Linux in CI and macOS locally — and between them named exactly one
#: such skip, the ``/proc`` entry below. ``test_tree_copy.py``'s three
#: ``sys.platform == 'win32'`` guards, and the undeclared environment-variable
#: preconditions in ``test_qgate_closure.py`` and ``test_plan_state_exemption.py``,
#: fired on neither and so have no nodeid to list. Listing them pre-emptively
#: would grant a standing exemption to skips nobody has observed, which is the
#: opposite of an enumerated boundary. On a platform where they DO fire, the gate
#: names them and the list is extended deliberately — which is exactly how the
#: ``/proc`` entry got here.
_SKIP_EXCEPTIONS: dict[str, tuple[str, str]] = {
    # --- absent-dependency: pyright-langserver (4 guard sites, 10 nodeids) ---
    'test/plan-marshall/lsp-client/test_lsp_integration.py::test_real_adversarial_defect_fails_and_rolls_back': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    'test/plan-marshall/lsp-client/test_lsp_integration.py::test_real_clean_rename_edit': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    'test/plan-marshall/lsp-client/test_lsp_integration.py::test_real_document_symbol_and_references': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    'test/plan-marshall/lsp-client/test_lsp_integration.py::test_real_document_symbol_flattens_a_class_and_carries_its_path': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    'test/plan-marshall/lsp-client/test_lsp_integration.py::test_real_preflight_ready': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    'test/plan-marshall/lsp-client/test_lsp_integration.py::test_real_workspace_symbol_after_indexing': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    'test/plan-marshall/lsp-client/test_lsp_integration.py::test_real_workspace_symbol_rows_name_the_defining_file': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    'test/pm-plugin-development/plan-marshall-plugin/test_lsp_harvest.py::test_end_to_end_harvest_against_a_real_server': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    'test/pm-plugin-development/plan-marshall-plugin/test_lsp_harvest.py::test_end_to_end_materialization_produces_lsp_component_refs': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    'test/pm-plugin-development/plan-marshall-plugin/test_lsp_harvest_search_path.py::test_a_real_cross_bundle_import_becomes_a_named_module_edge': (
        'absent-dependency',
        'pyright-langserver not installed',
    ),
    # --- platform-absent: no /proc outside Linux ---
    # Fires on macOS and not in CI, so this entry is inert on the platform that
    # decides the merge. The reason is the guard's own text, verbatim, for the
    # same enforcement reason as the entry above.
    'test/plan-marshall/build-server/test_manage_build_server.py::test_read_process_argv_reads_this_process_from_proc': (
        'platform-absent',
        'no /proc on this platform',
    ),
}


#: Nodeids of every test the session reported as skipped, mapped to the reason
#: pytest recorded. Under xdist the workers stream their reports back to the
#: controller, so the controller's copy is complete and is the one the gate reads.
#:
#: The reason is carried alongside the nodeid because the gate's failure message
#: is the operator's only view of WHY a test stopped running: a bare list of
#: nodeids says a guard fired but not which condition fired it, which is the
#: difference between an actionable failure and one that sends the reader back to
#: the source.
_SKIPPED_NODEIDS: dict[str, str] = {}


def _skip_reason(report) -> str:
    """The reason text pytest recorded for a skipped report.

    ``longrepr`` for a skip is a ``(path, lineno, message)`` triple, but a report
    reconstructed by an xdist worker can carry a plain string instead. Both shapes
    are handled, and an unrecognised one degrades to a marker rather than raising:
    this runs inside a reporting hook, where an exception would replace a real
    skip-gate verdict with a hook traceback.
    """
    longrepr = getattr(report, 'longrepr', None)
    if isinstance(longrepr, tuple) and len(longrepr) == 3:
        return str(longrepr[2])
    if isinstance(longrepr, str) and longrepr:
        return longrepr
    return '<no reason recorded>'


#: The prefix pytest puts in front of the reason it renders into ``longrepr``.
_SKIP_REASON_PREFIX = 'skipped:'


def _normalize_skip_reason(reason: str) -> str:
    """The comparable form of a skip reason.

    pytest renders the message in the ``longrepr`` triple as ``Skipped: <reason>``
    in the common case, so the RECORDED text carries a prefix the APPROVED text
    in :data:`_SKIP_EXCEPTIONS` never does — comparing the two raw would report a
    mismatch on every entry. The strip is case-insensitive because the casing is
    pytest's to choose, not this suite's.

    Whitespace is collapsed as well as trimmed: a reason that reaches the report
    rewrapped across lines is the same reason, and a comparison that says
    otherwise fails for formatting rather than for cause.

    This is a named function rather than an expression inlined at the comparison
    so the transformation applied to both sides is inspectable in one place.
    """
    text = reason.strip()
    if text.lower().startswith(_SKIP_REASON_PREFIX):
        text = text[len(_SKIP_REASON_PREFIX) :]
    return ' '.join(text.split())


def _skip_offenders(
    skipped: dict[str, str],
    approved: dict[str, tuple[str, str]],
) -> tuple[list[str], list[tuple[str, str, str]]]:
    """The two kinds of unapproved skip, as ``(unlisted, mismatched)``.

    ``unlisted`` holds the nodeids absent from ``approved`` — the arm that has
    always fired. ``mismatched`` holds ``(nodeid, approved_reason,
    recorded_reason)`` triples whose nodeid IS listed but whose recorded reason
    is not the one it was listed for: an entry exempts a nodeid for the CAUSE
    recorded beside it, so a test that starts skipping for a new cause is a new
    skip and must not inherit the old approval.

    The two are returned separately because they need different remedies — add an
    entry, versus investigate a changed cause — and a caller that cannot tell
    them apart cannot say which.

    Containment, not equality: pytest may append context to a reason, and a
    whole-string comparison would redden every such run for no defect. Both sides
    are normalized (see :func:`_normalize_skip_reason`) and compared
    case-insensitively.
    """
    unlisted: list[str] = []
    mismatched: list[tuple[str, str, str]] = []
    for nodeid, recorded in sorted(skipped.items()):
        entry = approved.get(nodeid)
        if entry is None:
            unlisted.append(nodeid)
            continue
        approved_reason = entry[1]
        if _normalize_skip_reason(approved_reason).lower() not in _normalize_skip_reason(recorded).lower():
            mismatched.append((nodeid, approved_reason, recorded))
    return unlisted, mismatched


def pytest_runtest_logreport(report):
    """Accumulate skipped nodeids and their reasons for the session-level gate."""
    if report.skipped:
        _SKIPPED_NODEIDS[report.nodeid] = _skip_reason(report)


def pytest_sessionfinish(session, exitstatus):
    """Fail any full run that skipped a test outside :data:`_SKIP_EXCEPTIONS`.

    The gate is ALWAYS ON. It previously required an opt-in environment flag, and
    no producer in this repository ever set it — a sweep of the inventoried tree
    and of every file in ``.github/workflows/`` found the name only in this file —
    so the gate returned at its first line on every run and had never once
    rendered a verdict. A gate nothing arms is not a weaker gate; it is the
    appearance of one, which is worse than none because the suite reads as
    guarded. The flag is deleted rather than armed from CI, so the guarantee
    holds on a developer's machine and in CI alike, and cannot be lost again by
    an environment that simply does not export it.

    ⛔ **One residual is outside this repository's sight.** ``python-verify.yml``
    delegates the whole verify job to a reusable workflow in
    ``cuioss/cuioss-organization``, whose body this checkout does not contain.
    Deleting the flag makes that residual moot for the gate — there is no longer
    a variable for any workflow, visible or not, to set or fail to set — but it
    is recorded because the previous claim rested on it.

    Two exemptions remain, and both are about runs that legitimately cover less
    than the whole suite rather than about skips:

    * an xdist worker never renders the verdict — the controller owns it, and it
      is the controller that sees every worker's reports;
    * a ``-k`` / ``-m`` filtered run is exempt, because filtering is the
      developer asking for a subset and its deselections are not guard failures.

    Every other skip is measured against the enumerated exception list on BOTH
    halves of its entry: the nodeid AND the reason. A nodeid that is not on the
    list fails the session, and so does a listed nodeid that skipped for a cause
    other than the one it was listed for — an entry approves a specific cause,
    not the test. Each kind is reported separately, naming the nodeid and the
    reason, because they need different remedies.
    """
    config = session.config
    if hasattr(config, 'workerinput'):
        return  # xdist worker — the controller owns the session-level verdict
    if getattr(config.option, 'keyword', '') or getattr(config.option, 'markexpr', ''):
        return
    unlisted, mismatched = _skip_offenders(_SKIPPED_NODEIDS, _SKIP_EXCEPTIONS)
    if not unlisted and not mismatched:
        return
    session.exitstatus = 1
    reporter = config.pluginmanager.get_plugin('terminalreporter')
    if reporter is None:
        return
    reporter.write_line('')
    if unlisted:
        reporter.write_line(
            f'ERROR: {len(unlisted)} test(s) skipped outside the {len(_SKIP_EXCEPTIONS)}-entry '
            f'residual skippable set. A green run must not quietly cover less than it '
            f'claims: either fix the condition, or add the nodeid to _SKIP_EXCEPTIONS in '
            f'test/conftest.py with its class and reason.',
            red=True,
        )
        for nodeid in unlisted:
            reporter.write_line(f'  {nodeid}', red=True)
            reporter.write_line(f'      reason: {_SKIPPED_NODEIDS[nodeid]}', red=True)
    if mismatched:
        reporter.write_line(
            f'ERROR: {len(mismatched)} listed test(s) skipped for a reason other than the '
            f'approved one. An entry in _SKIP_EXCEPTIONS approves a specific CAUSE, not the '
            f'test, so a new cause is an unapproved skip: investigate what changed, and '
            f'update the entry in test/conftest.py only once the new cause is understood.',
            red=True,
        )
        for nodeid, approved_reason, recorded_reason in mismatched:
            reporter.write_line(f'  {nodeid}', red=True)
            reporter.write_line(f'      approved reason: {approved_reason}', red=True)
            reporter.write_line(f'      recorded reason: {recorded_reason}', red=True)


def pytest_unconfigure(config):
    """Remove every registered system temp root this pytest process created.

    This is the one lifecycle hook the registered-teardown contract needs. It
    runs in EVERY pytest process — the controller and each xdist worker: the
    verify-first measurement for this contract ran a ``-n 2`` probe whose
    atexit-registered and hook-registered directories were both observed gone
    after the run, and ``pytest_unconfigure`` was the hook that removed its own.

    The hook rather than only the per-root ``atexit`` handler, because
    ``pytest_unconfigure`` runs at the end of the session, before interpreter
    shutdown: a session that fails, errors out of collection or leaves fixtures
    un-finalised still drains here, while a KILLED worker skips both and is out
    of scope for in-process teardown (the janitor rule the plan records as owed).

    Without it, a suite run from inside a plan worktree leaves one
    ``guard-node-*`` directory per relocated harness behind (the guard's scratch
    root cannot live under ``.plan/local/worktrees/``) plus one
    ``executor-mappings-*`` per worker; that accumulation exhausted the system
    temp inode pool.
    """
    _system_temp.release_all()


_ENTRY_CWD_KEY = pytest.StashKey[str]()


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    """Record the cwd the test started from, for the leak check at teardown."""
    item.stash[_ENTRY_CWD_KEY] = os.getcwd()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item, nextitem):
    """Fail loudly when a test leaks the process-wide cwd.

    Restoring silently hid the leak: the offending test passed while every
    later test inherited a cwd it never asked for. The original cwd is
    restored FIRST so the following test is not poisoned, then the leak is
    reported with the offending nodeid and the before -> after pair —
    symmetric with ``_pollution_guard``'s fail-loud message shape.

    This is a hook wrapper rather than an autouse fixture because
    ``monkeypatch.undo()`` — which reverts ``monkeypatch.chdir()`` — runs
    AFTER every fixture finalizer, including an autouse one declared here.
    A fixture-based check therefore observes the cwd before pytest has had
    the chance to restore it, and reports every correct ``monkeypatch.chdir``
    as a leak. Checking post-yield in the teardown hook runs after all
    fixture finalization, so only a genuinely unrestored cwd trips the guard.
    """
    result = yield
    original_cwd = item.stash.get(_ENTRY_CWD_KEY, None)
    if original_cwd is None:
        return result
    leaked_cwd = os.getcwd()
    if leaked_cwd != original_cwd:
        os.chdir(original_cwd)
        raise RuntimeError(
            f'cwd guard: test {item.nodeid} leaked the process-wide cwd:\n  '
            f'{original_cwd} -> {leaked_cwd}'
            '\n\nRestore the cwd in the test (use the monkeypatch.chdir fixture, '
            'or pass an explicit cwd= to the subprocess/API call) instead of '
            'relying on the safety net.'
        )
    return result


_REAL_CREDENTIALS_DIR = Path.home() / '.plan-marshall' / 'credentials'

# NOTE: ``.plan/local/run-configuration.json`` is intentionally NOT watched by
# the pollution guard. The ``pw`` build harness writes adaptive-timeout
# telemetry there on every invocation of ``module-tests``/``verify``/``coverage``,
# which is legitimate and necessary for timeout learning across runs. The guard
# cannot distinguish harness-authored writes from test-authored writes via
# mtime, so watching that file produces only false positives once tests are
# correctly isolated via ``plan_context`` (which sets ``PLAN_BASE_DIR`` so test
# subprocesses write to ``tmp_path`` rather than the real path anyway).


def _snapshot_real_paths() -> list[str]:
    """Snapshot the file listing of the real credentials directory.

    Returns a sorted list of relative filenames (empty if the directory does
    not exist).
    """
    try:
        return sorted(str(p.relative_to(_REAL_CREDENTIALS_DIR)) for p in _REAL_CREDENTIALS_DIR.rglob('*'))
    except FileNotFoundError:
        return []


# Backstop for the ``_plan_base_dir_sandbox`` autouse default: snapshot the real
# repo-local ``.plan/local/`` tree and fail any non-opted-out test that adds a
# new entry there. The sandbox redirects ``PLAN_BASE_DIR`` so writes *should* be
# structurally impossible; this guard verifies the redirect actually held rather
# than trusting it silently.
_REAL_PLAN_LOCAL = PROJECT_ROOT / PLAN_DIR_NAME / 'local'

# ``run-configuration.json`` lives at ``.plan/run-configuration.json`` (outside
# ``local/``) and is intentionally excluded from the credentials/local guards —
# see the NOTE above ``_REAL_CREDENTIALS_DIR``. The ``local/`` snapshot below is
# already scoped under ``local/`` so it never observes that file, but the
# basename is excluded defensively in case the build harness ever relocates its
# telemetry under ``local/``.
_PLAN_LOCAL_IGNORED_BASENAMES = frozenset({'run-configuration.json'})

# Leak-prone container dirs under ``.plan/local/`` whose IMMEDIATE children we
# snapshot one level deep. A leaking test creates a new orphan worktree dir
# (``worktrees/{name}``), plan dir (``plans/{id}``), or lesson
# (``lessons-learned/{id}``) — all visible as a new depth-2 entry. ``logs/`` is
# deliberately excluded: the log-pollution leak is an APPEND to an existing file
# (not a new path, so a path snapshot cannot catch it anyway), and it is already
# prevented structurally by the ``_plan_base_dir_sandbox`` PLAN_BASE_DIR redirect.
_PLAN_LOCAL_LEAK_DIRS = ('worktrees', 'plans', 'lessons-learned')


def _snapshot_real_plan_local() -> set[str]:
    """Snapshot a SHALLOW path listing of the real repo-local ``.plan/local/`` tree.

    Returns a set of relative path strings (empty if the directory does not
    exist). ``run-configuration.json`` is excluded so legitimate build-harness
    telemetry writes never register as pollution. The set return type lets the
    guard compute a pure ``after - before`` difference, so only NEW entries
    count as leaks (pre-existing developer state is ignored).

    Intentionally SHALLOW (depth-1 of ``.plan/local/`` plus depth-2 into the
    small leak-prone container dirs) — NOT ``rglob('*')``. A recursive walk
    descends into every worktree under ``.plan/local/worktrees/`` (each a full
    repo checkout) and the deep ``logs/`` tree, which made this O(100k+) per
    call and, running before+after every test, dominated the whole suite's
    wall-clock. The documented leaks (orphan worktree dirs, stray plan/lesson
    dirs) all surface at depth ≤2, so the shallow scan preserves detection at a
    fraction of the cost.
    """
    if not _REAL_PLAN_LOCAL.exists():
        return set()
    snapshot: set[str] = set()
    try:
        for child in _REAL_PLAN_LOCAL.iterdir():
            if child.name in _PLAN_LOCAL_IGNORED_BASENAMES:
                continue
            snapshot.add(child.name)
    except OSError:
        return snapshot
    for container in _PLAN_LOCAL_LEAK_DIRS:
        sub = _REAL_PLAN_LOCAL / container
        if not sub.is_dir():
            continue
        try:
            for entry in sub.iterdir():
                snapshot.add(f'{container}/{entry.name}')
        except OSError:
            pass
    return snapshot


@pytest.fixture(autouse=True)
def _pollution_guard(request):
    """Fail loudly if a test mutates the real ``~/.plan-marshall/credentials/``
    directory or adds entries to the real repo-local ``.plan/local/`` tree.

    The ``.plan/local/`` arm backstops the ``_plan_base_dir_sandbox`` autouse
    default: that fixture redirects ``PLAN_BASE_DIR`` into a
    per-test tmp sandbox so writes into the real tree become structurally
    impossible. This guard verifies the redirect actually held — if any
    non-opted-out test leaks a new path into ``.plan/local/``, it fails loudly
    with the offending nodeid and the path delta rather than silently passing.

    Only NEW ``.plan/local/`` entries count (``after - before`` set difference),
    so pre-existing developer state never trips the guard. Each xdist worker
    computes its own before/after snapshot inside its own process, so the guard
    is worker-safe with no cross-worker shared state.

    Any test that legitimately needs to exercise the real credentials path or
    the real tracked ``.plan/`` tree can opt out with the shared
    ``@pytest.mark.allow_pollution`` marker (the same marker the autouse
    ``_plan_base_dir_sandbox`` honours — no second marker is introduced).

    **Scoped.** The snapshot runs only for tests carrying ``touches_real_state``,
    which :func:`pytest_collection_modifyitems` DERIVES from two signals — the test
    requests ``plan_context``, or its module names a plan-state context manager /
    sets ``PLAN_BASE_DIR``. The autouse sandboxes make a real-tree write
    structurally impossible for every test, so this guard is a backstop that only
    needs to verify the redirect held for the state-driving subset; a pure-logic
    test never touches the watched paths, so its before/after snapshot — which
    reads the developer's real credentials-directory listing — is pure cost and is
    skipped.
    """
    if request.node.get_closest_marker('allow_pollution'):
        yield
        return

    if not request.node.get_closest_marker('touches_real_state'):
        # Not a credential/plan-state-driving test: the autouse sandboxes already
        # make a real-tree leak structurally impossible, so the snapshot has
        # nothing to verify. Skip it (see pytest_collection_modifyitems / D5).
        yield
        return

    before_creds = _snapshot_real_paths()
    before_plan_local = _snapshot_real_plan_local()
    yield
    after_creds = _snapshot_real_paths()
    after_plan_local = _snapshot_real_plan_local()

    if before_creds != after_creds:
        pytest.fail(
            f'Pollution guard: test {request.node.nodeid} leaked into real paths:\n  '
            f'Test mutated {_REAL_CREDENTIALS_DIR} '
            f'(listing {before_creds} -> {after_creds})'
            "\n\nIsolate via plan_context + monkeypatch.setattr('_providers_core.CREDENTIALS_DIR', ...), "
            'or mark with @pytest.mark.allow_pollution if intentional.'
        )

    new_plan_local = after_plan_local - before_plan_local
    if new_plan_local:
        pytest.fail(
            f'Pollution guard: test {request.node.nodeid} leaked into the real '
            f'{_REAL_PLAN_LOCAL} tree:\n  '
            f'New entries: {sorted(new_plan_local)}'
            '\n\nThe autouse _plan_base_dir_sandbox fixture should have redirected '
            'PLAN_BASE_DIR into a tmp sandbox — a leak here means the test (or a '
            'subprocess it spawned) resolved the real base dir instead. Ensure the '
            'test relies on the autouse sandbox (do not unset PLAN_BASE_DIR), or '
            'mark with @pytest.mark.allow_pollution if the real-tree write is '
            'intentional.'
        )


@pytest.fixture(autouse=True)
def _plan_base_dir_sandbox(request, tmp_path_factory, monkeypatch):
    """Default ``PLAN_BASE_DIR`` to a per-test, xdist-worker-safe tmp sandbox.

    This is the root-cause isolation fix: rather than monkeypatching
    ``PLAN_BASE_DIR`` in each test that touches plan-marshall runtime state,
    EVERY test is redirected into an isolated sandbox directory by default.
    ``file_ops.get_base_dir()`` (the sole base-dir resolver) and every derived
    path (worktrees / logs / plans / lessons / findings / metrics) — plus
    ``plan_logging`` which delegates to it — resolve into the sandbox, so writes
    into the real repo ``.plan/local/`` tree become structurally impossible.

    Tests that intentionally exercise the real tracked ``.plan/`` tree opt out
    with ``@pytest.mark.allow_pollution``; for those the fixture is a no-op and
    the real resolvers fall back to the repo tree as before.

    xdist-safety: the sandbox is derived from ``tmp_path_factory``, whose
    ``getbasetemp()`` is already per-worker under ``-n`` runs (each worker owns a
    distinct ``…/popen-gw{N}/`` base), so two workers never collide on the same
    sandbox path.

    Composition with ``plan_context``: this autouse fixture runs first and sets
    a default; the explicit ``plan_context`` fixture (when requested) sets its
    own ``PLAN_BASE_DIR=tmp_path`` afterwards and therefore wins. ``BuildContext``
    / ``PlanContext`` likewise set their own ``PLAN_BASE_DIR`` and override the
    default.

    Subprocess propagation: the set is applied via ``monkeypatch.setenv`` so it
    lands in ``os.environ``; the ``run_script`` helper copies the live
    environment (``os.environ.copy()``), so child ``execute-script.py`` processes
    inherit the sandbox path and cannot write to the real tree either.
    """
    if request.node.get_closest_marker('allow_pollution'):
        # Real-tree tests must see the genuine resolvers — do not redirect.
        yield
        return

    sandbox = tmp_path_factory.mktemp('plan-base-sandbox')

    monkeypatch.setenv('PLAN_BASE_DIR', str(sandbox))
    monkeypatch.setenv('PLAN_DIR_NAME', PLAN_DIR_NAME)

    # Redirect in-process callers too. ``_config_core`` caches the resolved
    # paths at module-import time, so an env-var set alone does not reach
    # already-imported callers; patch the module attributes the same way
    # ``plan_context`` / ``PlanContext`` do. Imported lazily to avoid a
    # top-level import cycle during test bootstrap.
    import _config_core

    monkeypatch.setattr(_config_core, 'PLAN_BASE_DIR', sandbox)
    monkeypatch.setattr(_config_core, 'MARSHAL_PATH', sandbox / 'marshal.json')
    monkeypatch.setattr(_config_core, 'RUN_CONFIG_PATH', sandbox / 'run-configuration.json')

    yield


@pytest.fixture(autouse=True)
def _credentials_dir_sandbox(request, tmp_path_factory, monkeypatch):
    """Default ``CREDENTIALS_DIR`` to a per-test, xdist-worker-safe tmp sandbox.

    The credentials sibling of ``_plan_base_dir_sandbox``: rather than relying on
    each provider/sonar test to remember to redirect the credential store, EVERY
    test is redirected into an isolated sandbox by default, so a credential
    ``save_credential`` / ``ensure_credentials_dir`` / ``touch_verified_at`` write
    into the real ``~/.plan-marshall/credentials/`` tree becomes structurally
    impossible. This closes the asymmetry the ``_pollution_guard`` exposed: the
    guard caught real-credentials leaks but there was no autouse redirect backing
    it, so a single un-isolated credential write (or a subprocess inheriting the
    real env) leaked into the developer's real credential dir.

    ``_providers_core.CREDENTIALS_DIR`` is bound at module-import time
    (``Path(PLAN_MARSHALL_CREDENTIALS_DIR)`` when set, else
    ``home_root()/credentials``), so an env-var set alone does not reach
    already-imported in-process callers;
    patch the module attribute the same way ``_plan_base_dir_sandbox`` patches
    ``_config_core``. The env-var set additionally propagates to subprocess
    callers (``run_script`` copies ``os.environ``), so child ``execute-script.py``
    processes resolve the sandbox at their own import time.

    Tests that intentionally exercise the real credentials path opt out with
    ``@pytest.mark.allow_pollution`` (the same marker the PLAN_BASE_DIR sandbox
    and the pollution guard honour). Tests that set their own per-test
    ``CREDENTIALS_DIR`` (via ``monkeypatch.setattr`` / ``monkeypatch.setenv``)
    still win — this fixture runs first and only sets a default.
    """
    if request.node.get_closest_marker('allow_pollution'):
        yield
        return

    sandbox = tmp_path_factory.mktemp('plan-credentials-sandbox')

    monkeypatch.setenv('PLAN_MARSHALL_CREDENTIALS_DIR', str(sandbox))

    # Redirect in-process callers too — the module constant is import-bound.
    # Imported lazily to avoid a top-level import cycle during test bootstrap.
    import _providers_core

    monkeypatch.setattr(_providers_core, 'CREDENTIALS_DIR', sandbox)

    yield


@pytest.fixture(autouse=True)
def _restore_sys_path():
    """Undo any ``sys.path`` mutation a test performs, before the next one runs.

    ``sys.path`` is process-global and append-only in practice, so an entry a test
    adds is inherited by every later test on the same xdist worker. That turns a
    path-ABSENCE assertion into a positional one — it passes when its test runs
    before the adder and fails when it runs after — and the two orders differ
    between a default run, a reverse run, and any two xdist distributions. The
    class of defect is the same whichever entry leaked, so this is neutralized at
    the fixture level rather than by teaching each affected test to tolerate the
    pollution: inherited by construction, and a test written later gets it without
    its author having to know.

    Restoring the LIST does not unimport anything — ``sys.modules`` keeps every
    module already imported through a since-removed entry, so a test that put a
    directory on the path to reach a module still holds that module afterwards.
    What it removes is the ability of one test to change what a LATER import
    resolves to.

    Module-level ``add_skill_scripts_to_path`` calls are unaffected: those run at
    collection time, before any test's snapshot is taken, so their entries are part
    of the baseline this fixture restores TO rather than something it strips.

    A higher-scoped fixture that mutates the path is likewise safe — pytest
    instantiates broader scopes first, so its entry is already present when the
    snapshot is taken.
    """
    original = list(sys.path)
    yield
    sys.path[:] = original


@pytest.fixture(autouse=True)
def _reset_ci_default_cwd():
    """Clear ``ci_base``'s process-global default cwd on both sides of every test.

    ``ci_base._DEFAULT_CWD`` is module state written by ``set_default_cwd()`` and
    read by every ``run_cli`` subprocess call that does not pass an explicit
    ``cwd=``. A test that drives a provider ``main()`` with ``--project-dir`` or
    ``--plan-id`` therefore installs a working directory that outlives it, and the
    next test's provider call silently runs somewhere else. Nothing fails at the
    point of the leak; it surfaces as an unrelated test failing by position.

    Cleared on BOTH sides deliberately. Clearing only on entry would leave the last
    test's value installed for whatever runs outside the fixture's window, and a
    ``monkeypatch``-style restore would put back a value that was itself leaked
    from an earlier test rather than a clean one.

    The public setter is used rather than a direct attribute write so the value
    lands in the module that owns it. Imported lazily inside the body, matching the
    ``_config_core`` / ``_providers_core`` convention of the sandboxes above.
    """
    import ci_base

    ci_base.set_default_cwd(None)
    yield
    ci_base.set_default_cwd(None)


#: Location carve-out for ``_neutralize_daemon_routing``. Every test module under
#: this directory owns the build-server routing seam as its SYSTEM UNDER TEST, so
#: neutralizing the seam there would delete the coverage rather than isolate it.
#: Resolved from the collected node's own path, so a new module added under the
#: directory inherits the carve-out with no registry to update.
_DAEMON_ROUTING_CARVE_OUT = TEST_ROOT / 'plan-marshall' / 'build-server'

#: The seam name the factory's ``cmd_run`` closure resolves at call time.
_ROUTING_SEAM_NAME = '_route_to_daemon'


def _no_daemon_routing(*_args, **_kwargs):
    """Stand-in for ``_route_to_daemon`` that always declines to route.

    Returns the factory's benign ``(result=None, reason)`` "do not route" signal
    using the ``no_notation`` reason — the one the factory already emits for an
    unroutable build tool. It is deliberately NOT recorded as a degradation, so a
    neutralized test produces the same audit trail as a host with no daemon.
    """
    return (None, 'no_notation')


def _seam_namespaces(test_module, seam_name: str, module_names: tuple[str, ...]) -> list[dict]:
    """Return every globals dict a live seam call resolves ``seam_name`` from.

    Patching by MODULE OBJECT is not sufficient here, and the reason is
    load-order dependent — which makes getting it wrong a FLAKY green rather
    than a clean red. Two facts combine:

    1. Any caller that loads the factory through :func:`load_script_module` —
       the shared build-test helper module does, to reach the factory's
       ``compute_command_key`` — re-registers it in ``sys.modules`` under its own
       stem. That REPLACES the entry, so a test module that already did
       ``import _build_execute_factory as factory`` at its own import time holds
       a copy that is no longer reachable from ``sys.modules`` at all — it
       survives only as a reference in that test module's globals. The helper is
       named by its ROLE rather than its path on purpose: the mechanism belongs
       to the loader, not to any one caller, so the explanation stays true when a
       caller is renamed or a second one appears.
    2. ``cmd_run`` is a CLOSURE created by ``create_execute_handlers``, so it
       resolves its seams from ``cmd_run.__globals__`` — the dict of whichever
       factory copy produced it, not from whatever ``sys.modules`` currently maps
       the name to.

    Targeting the ``__globals__`` DICT rather than the module object therefore
    reaches the exact binding the closure reads, regardless of how many copies
    exist or which one a given test happens to hold. Scanning is confined to the
    canonical ``sys.modules`` entries plus the test module's own globals, so the
    cost stays proportional to one module's namespace rather than to the whole
    import graph.
    """
    namespaces: dict[int, dict] = {}

    def _consider(obj: Any) -> None:
        # A module contributes its own globals; a function (e.g. a bound
        # ``cmd_run`` handler) contributes the globals it closes over.
        candidate = vars(obj) if isinstance(obj, ModuleType) else getattr(obj, '__globals__', None)
        # ``isinstance(candidate, dict)`` is load-bearing beyond a None-guard: the
        # membership test below must run against a real namespace mapping. Anything
        # else that answers ``__globals__`` — or any object whose attribute access
        # is synthetic, as a mock's is — would report the seam name as present and
        # be handed to ``monkeypatch.setitem``, patching a binding no closure reads.
        if isinstance(candidate, dict) and seam_name in candidate:
            namespaces[id(candidate)] = candidate

    for module_name in module_names:
        canonical = sys.modules.get(module_name)
        if canonical is not None:
            _consider(canonical)
    if test_module is not None:
        for value in list(vars(test_module).values()):
            _consider(value)
    return list(namespaces.values())


def _routing_namespaces(test_module) -> list[dict]:
    """Return every globals dict a live ``cmd_run`` resolves the ROUTING seam from.

    A thin binding of :func:`_seam_namespaces` to ``_route_to_daemon``: the
    mechanism (and why a module-object patch is insufficient) is stated there.
    """
    return _seam_namespaces(test_module, _ROUTING_SEAM_NAME, ('_build_execute_factory',))


@pytest.fixture(autouse=True)
def _neutralize_daemon_routing(request, monkeypatch):
    """Default the D5 build-routing seam to its non-routing outcome.

    WHY THIS EXISTS. ``_build_execute_factory.cmd_run`` consults
    ``_route_to_daemon`` whenever ``execution_mode`` is left at its ``auto``
    default, and routing then depends on MACHINE-GLOBAL state: whether the
    project is registered with marshalld and whether the daemon answers a
    verified handshake. A test that drives ``cmd_run`` without pinning
    ``execution_mode`` therefore behaves differently on a developer host where
    the daemon is registered and ready than on a bare CI runner — on the former
    it submits a real build job to a real daemon, and the in-process seams the
    test injected (queue doubles, exec recorders) are never reached. The test
    does not fail honestly; it silently stops testing what it claims to test.

    Neutralization used to be COPIED into each affected module as an inline
    ``monkeypatch.setattr(factory, '_route_to_daemon', ...)``. That made
    correctness a matter of every future author remembering to repeat it, and a
    test written without the incantation was ambiently host-dependent with
    nothing to catch it. Making the fixture autouse here inverts the default:
    neutralization is INHERITED BY CONSTRUCTION, and a test that genuinely wants
    live routing must say so explicitly.

    The patched value ``(None, 'no_notation')`` is the benign "do not route"
    signal the factory already understands for an unroutable build tool: it
    takes no fallback slot accounting of its own and is not recorded as a
    degradation, so ``cmd_run`` proceeds down its in-process path exactly as it
    would on a host with no daemon at all.

    Two disengagement paths, evaluated in this order:

    1. **Location carve-out** — the fixture is a no-op for any test collected
       under ``test/plan-marshall/build-server/`` (see
       :data:`_DAEMON_ROUTING_CARVE_OUT`), whose modules own routing as their
       subject.
    2. **Marker opt-out** — ``@pytest.mark.allow_daemon_routing`` for a one-off
       that owns routing but lives outside that directory, honoured the same way
       the isolation sandboxes above honour ``allow_pollution``.

    ``monkeypatch`` scopes the patch to the single test, so it unwinds on
    teardown and never leaks into a sibling. ``_build_execute_factory`` is
    imported lazily inside the body, matching the ``_config_core`` /
    ``_providers_core`` convention used by the sandboxes above. The patch targets
    the closure's ``__globals__`` dict rather than a module attribute — see
    :func:`_routing_namespaces` for why more than one factory copy exists and why
    patching a single module object is silently partial.
    """
    if _DAEMON_ROUTING_CARVE_OUT in request.node.path.parents:
        yield
        return

    if request.node.get_closest_marker('allow_daemon_routing'):
        yield
        return

    # Ensure the canonical copy is loaded before the scan below.
    import _build_execute_factory

    for namespace in _routing_namespaces(getattr(request, 'module', None)):
        monkeypatch.setitem(namespace, _ROUTING_SEAM_NAME, _no_daemon_routing)

    yield


#: The seam name ``cmd_run`` resolves at call time for the per-directory lock.
_DIRECTORY_LOCK_SEAM_NAME = 'directory_lock'


def _noop_directory_lock(*_args, **_kwargs):
    """Stand-in for ``directory_lock``: a lease that never blocks and never writes.

    Yields the same ``DirectoryLease`` shape the real context manager yields, so a
    test that reads ``waited_seconds`` keeps working, but touches no shared store.
    """
    import contextlib

    @contextlib.contextmanager
    def _lease():
        yield SimpleNamespace(waited_seconds=0.0, ticket='')

    return _lease()


@pytest.fixture(autouse=True)
def _neutralize_directory_lock(request, monkeypatch):
    """Default the per-directory build lock to a no-op.

    WHY THIS EXISTS. ``cmd_run`` now takes a PER-DIRECTORY lock around every
    in-process build, and that lock lives in the machine-global
    ``build-queue.json`` — outside the per-test sandboxes, because it is shared
    across checkouts by design. A test that drives ``cmd_run`` without an isolated
    home would therefore write the developer's real queue file, contend with a
    live build on the host, and could block for the whole wait bound: a test that
    passes on a quiet machine and hangs on a busy one is not evidence, and a test
    that reads live state is a bug by operator ruling.

    Neutralization is inherited BY CONSTRUCTION, exactly as
    ``_neutralize_daemon_routing`` above: a test that genuinely wants the real
    lock says so with ``@pytest.mark.real_directory_lock``. The lock's own
    serialisation, FIFO ordering and boundary behaviour are owned by
    ``test/plan-marshall/script-shared/test_build_queue_slot.py``, whose real-lock
    tests carry that marker.
    """
    if request.node.get_closest_marker('real_directory_lock'):
        yield
        return

    import _build_execute_factory
    import _build_queue_slot

    for namespace in _seam_namespaces(
        getattr(request, 'module', None), _DIRECTORY_LOCK_SEAM_NAME, ('_build_execute_factory', '_build_queue_slot')
    ):
        monkeypatch.setitem(namespace, _DIRECTORY_LOCK_SEAM_NAME, _noop_directory_lock)

    yield


@pytest.fixture(autouse=True)
def _no_reading_of_this_machines_memory(monkeypatch):
    """Let no test depend on how much memory the machine has available.

    A build waits while memory is short, so a test that starts two builds would pass on
    a quiet machine and fail on a busy one. A test of the rule gives its own reading. A
    test that starts a build as a child process sets ``memory_reserve_mb`` in the machine
    config of its own home, because this fixture does not reach that process.
    """
    import _build_memory

    monkeypatch.setattr(_build_memory, '_MEMINFO_PATH', TEST_ROOT / 'no-meminfo')


# =============================================================================
# Root-writable filesystem-root pollution neutralization
# =============================================================================

#: The conventional "this path does not exist" sentinel that dozens of tests
#: hand to path-validation code as a hardcoded absolute path
#: (``analyze_jsdoc('/nonexistent/path', is_directory=True)``,
#: ``cmd_detect_artifacts(root='/nonexistent/path')``,
#: ``cmd_stats(directory='/nonexistent/path')``, and ~30 more). Each such test
#: passes it expecting the code under test to report an "absent path" — an
#: assumption that holds only while the process cannot create it.
#:
#: WHY A GUARD IS NEEDED. On a developer machine and on the GitHub Actions
#: runners the suite runs UNPRIVILEGED, so the filesystem root ``/`` is not
#: writable and ``/nonexistent`` can never be created — the sentinel is reliably
#: absent, and every probe of it correctly answers "absent". In a Claude Code
#: cloud sandbox the suite runs as ROOT (uid 0): the OS bypasses the DAC
#: permission check and ``/`` becomes writable. A test that hands a
#: ``/nonexistent/...`` path to a *creating* operation (e.g.
#: ``project_initial_setup`` doing ``Path(project_dir, '.plan').mkdir(
#: parents=True)``) then MATERIALIZES the sentinel under ``/``, and every other
#: test that probes ``/nonexistent/path`` for absence starts seeing it PRESENT.
#: That is a cross-test pollution that exists only on a root host — the exact
#: shape that is green in CI and red only in the sandbox.
_ROOT_FS_SENTINEL = Path('/nonexistent')


def _root_fs_sentinel_present() -> bool:
    """Whether the ``/nonexistent`` filesystem-root sentinel currently exists.

    Wrapped as a named seam so the matched-pair control can reason about the
    guard's decision without depending on the host being root — an unprivileged
    host can never create the sentinel to simulate a leak.
    """
    return _ROOT_FS_SENTINEL.exists()


def _clear_root_fs_sentinel() -> None:
    """Best-effort removal of a leaked ``/nonexistent`` sentinel tree.

    A no-op on the overwhelmingly common path where it does not exist. On an
    unprivileged host there is nothing to remove (and the ``rmtree`` could not
    succeed anyway); on a root host this un-poisons the shared root for the
    tests that run after a leak.
    """
    if _ROOT_FS_SENTINEL.exists():
        shutil.rmtree(_ROOT_FS_SENTINEL, ignore_errors=True)


def _root_fs_leak_allowed(node) -> bool:
    """True when *node* opts out of the root-fs pollution guard via marker."""
    return node.get_closest_marker('allow_root_filesystem_pollution') is not None


def _root_fs_leak_violation(node, before: bool, after: bool) -> str | None:
    """Return a failure message if *node* leaked the sentinel, else ``None``.

    This is the guard's decision core, factored out so the matched pair in
    ``test/plan-marshall/script-shared/test_root_fs_pollution_neutralization.py``
    can drive it with a simulated ``(before, after)`` — engaged, and (via the
    marker) disengaged — without needing to be root to create the sentinel for
    real.

    A leak is ``after and not before``: the sentinel was absent when the test
    started and present when it finished. A node carrying
    ``allow_root_filesystem_pollution`` is exempt (returns ``None``).
    """
    if _root_fs_leak_allowed(node):
        return None
    if after and not before:
        return (
            f'Root-fs pollution guard: test {node.nodeid} materialized the '
            f'filesystem-root sentinel {_ROOT_FS_SENTINEL} under "/". This is '
            'only possible as root (uid 0), where the OS bypasses the DAC '
            'permission check that keeps "/" unwritable on a developer machine '
            'and on CI. Every test that probes that sentinel for ABSENCE then '
            'sees it PRESENT, so the leak surfaces as unrelated failures '
            'elsewhere.\n\nHand the creating operation a path that cannot be '
            'created by any uid (request the ``unwritable_dir`` fixture, which '
            'yields a path under /dev/null), or mark this test with '
            '@pytest.mark.allow_root_filesystem_pollution if the real-root '
            'write is genuinely its subject.'
        )
    return None


@pytest.fixture(autouse=True)
def _root_fs_pollution_guard(request):
    """Neutralize root's writability of the ``/nonexistent`` filesystem-root
    sentinel, and fail loudly on any test that materializes it.

    Companion to ``_pollution_guard`` (which watches the real credentials dir
    and the tracked ``.plan/local/`` tree): this one watches the ``/nonexistent``
    sentinel that dozens of tests hand to path-validation code expecting an
    "absent path" answer. See :data:`_ROOT_FS_SENTINEL` for the full mechanism
    and why it fails only in a root sandbox.

    Two arms:

    * **Neutralize** — the sentinel is cleared BEFORE the test body runs, so a
      test probing ``/nonexistent/...`` for absence sees it absent regardless of
      what a prior test (running as root) may have leaked. This is what makes
      the existence-probe tests deterministic on a root host.
    * **Self-check** — a before/after snapshot flags any test that leaks the
      sentinel, attributing the failure to the offender's nodeid instead of to
      the distant victim it would otherwise poison.

    Opt out with ``@pytest.mark.allow_root_filesystem_pollution`` for a test that
    genuinely owns a real-root write under ``/`` as its subject (none does today;
    the marker exists so the guard has a documented escape hatch, exactly as
    ``allow_pollution`` does for ``_pollution_guard``).
    """
    node = request.node
    if _root_fs_leak_allowed(node):
        yield
        return

    _clear_root_fs_sentinel()
    before = _root_fs_sentinel_present()
    yield
    after = _root_fs_sentinel_present()
    violation = _root_fs_leak_violation(node, before, after)
    if violation:
        _clear_root_fs_sentinel()
        pytest.fail(violation)


@pytest.fixture(autouse=True)
def _isolate_platform_env_signals(monkeypatch: pytest.MonkeyPatch):
    """Clear ambient platform env signals so host harness environment does not leak into tests."""
    for name in _PLATFORM_ENV_SIGNALS:
        monkeypatch.delenv(name, raising=False)
    try:
        import marketplace_paths

        monkeypatch.setattr(marketplace_paths, '_SKILL_ROOTS_CACHE', None)
        monkeypatch.setattr(marketplace_paths, '_BUNDLE_CACHE_ROOTS_CACHE', None)
    except Exception:
        pass


@pytest.fixture
def unwritable_dir() -> str:
    """Return a directory path whose creation FAILS for every uid, root included.

    A test that asserts "a bad target directory produces an io_error" needs an
    input whose ``mkdir`` genuinely raises regardless of privilege. A path under
    the filesystem root that is merely assumed absent (``/nonexistent/...``) is
    NOT such an input: as root the OS bypasses the DAC permission check, so the
    ``mkdir`` SUCCEEDS, the error branch is never taken, and the sentinel is
    leaked under ``/`` (see :data:`_ROOT_FS_SENTINEL`).

    A path *under* ``/dev/null`` is un-creatable for every uid because
    ``/dev/null`` is a character device, not a directory: resolving any child of
    it raises ``ENOTDIR`` (``NotADirectoryError``, an ``OSError``) on ``mkdir``
    and reports ``False`` from ``.exists()``. The error branch is therefore
    exercised identically on an unprivileged host and on a root host, and
    nothing is ever written, so there is no cross-test pollution.
    """
    return '/dev/null/pm-unwritable/project-dir'


@pytest.fixture
def plan_context(tmp_path, monkeypatch):
    """
    Pytest fixture for plan-based tests.

    Sets up isolation primitives (PLAN_BASE_DIR redirect to tmp_path) without
    hardcoding any specific plan_id. Tests pass their own plan_id strings into
    script calls and resolve the corresponding plan directory via
    ``plan_context.plan_dir_for(plan_id)``.

    Redirects ``_config_core.PLAN_BASE_DIR``, ``_config_core.MARSHAL_PATH``
    and ``_config_core.RUN_CONFIG_PATH`` via ``monkeypatch.setattr`` so
    in-process callers resolve against ``tmp_path`` instead of the real
    repo-local paths.

    ``_config_core`` is imported lazily inside the fixture body to avoid
    top-level import cycles during test bootstrap.

    Yields:
        Context: Context object with ``fixture_dir`` (= tmp_path), ``plans_dir``
            (= tmp_path / 'plans'), and a ``plan_dir_for(plan_id)`` helper that
            returns ``plans_dir / plan_id`` (creating the parent on demand,
            idempotent).
    """
    monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))
    monkeypatch.setenv('PLAN_DIR_NAME', PLAN_DIR_NAME)

    import _config_core

    monkeypatch.setattr(_config_core, 'PLAN_BASE_DIR', tmp_path)
    monkeypatch.setattr(_config_core, 'MARSHAL_PATH', tmp_path / 'marshal.json')
    monkeypatch.setattr(_config_core, 'RUN_CONFIG_PATH', tmp_path / 'run-configuration.json')

    plans_dir = tmp_path / 'plans'
    plans_dir.mkdir(parents=True, exist_ok=True)

    # Default plan_id used by tests that pass plan_context.plan_id verbatim into
    # script calls and read plan_context.plan_dir back. Tests that pass arbitrary
    # plan_id strings into script calls (e.g. 'batch-3', 'nf-add-prof') MUST
    # resolve their own dir via plan_context.plan_dir_for(<literal_plan_id>).
    DEFAULT_PLAN_ID = 'pytest-test'
    default_plan_dir = plans_dir / DEFAULT_PLAN_ID
    default_plan_dir.mkdir(parents=True, exist_ok=True)

    class Context:
        def __init__(self):
            self.fixture_dir = tmp_path
            self.plans_dir = plans_dir
            self.plan_id = DEFAULT_PLAN_ID
            self.plan_dir = default_plan_dir

        def plan_dir_for(self, plan_id):
            """Return ``plans_dir / plan_id``, creating it on demand (idempotent)."""
            d = self.plans_dir / plan_id
            d.mkdir(parents=True, exist_ok=True)
            return d

    yield Context()


@pytest.fixture(autouse=True)
def _materialize_declared_plan_dirs(request):
    """Create ``plans/{plan_id}/`` for every id the module under test DECLARES.

    In production ``phase-1-init`` creates the plan directory before any artifact
    is filed against it, and the findings surfaces REFUSE a plan directory that
    is absent under the resolved root — a plan that exists in no checkout is not
    a plan that filed nothing, and answering it with a clean zero (or, on the
    ``add`` paths, manufacturing the directory chain) is the defect that refusal
    exists to surface. A test whose subject is the store's behaviour for a REAL
    plan therefore has to construct the plan context, exactly as the lifecycle
    does; this fixture is where that construction lives so it does not have to be
    repeated in every test body.

    Opt-in, and deliberately so. A module participates by declaring a
    module-level ``PLAN_IDS`` tuple naming the plan ids ITS tests use. A module
    that declares nothing is completely unaffected — the fixture returns before
    it even resolves ``plan_context``, so no isolation, no monkeypatching and no
    directory creation is imposed on a test that did not ask for it. That is what
    keeps this from becoming a blanket neutralisation of the refusal: a test
    whose subject IS the refusal simply keeps its plan id out of ``PLAN_IDS``
    (or lives in a module that declares none), and the guard stays observable.
    """
    plan_ids = getattr(request.module, 'PLAN_IDS', ())
    if not plan_ids:
        return

    # Resolve the base dir the test will actually resolve, rather than assuming
    # one. Two redirects are in play — the autouse ``_plan_base_dir_sandbox``
    # default and the explicit ``plan_context`` override, which wins when the
    # test requests it — so both are forced into place HERE, before the resolved
    # root is read.
    #
    # ⛔ The forcing is load-bearing, not defensive. Instantiation order among
    # autouse fixtures is NOT guaranteed by declaration order in the conftest, so
    # without it this fixture can run first, seed under whichever root is live at
    # that moment, and then have a later-instantiated redirect replace it. That
    # failure is SILENT: the seeding still succeeds, it just creates the
    # directories somewhere the test never looks, and every seeded test fails as
    # though it had never been seeded at all.
    request.getfixturevalue('_plan_base_dir_sandbox')
    if 'plan_context' in request.fixturenames:
        request.getfixturevalue('plan_context')

    from file_ops import get_base_dir  # local import: avoids a bootstrap import cycle

    plans_root = get_base_dir() / 'plans'
    for plan_id in plan_ids:
        (plans_root / plan_id).mkdir(parents=True, exist_ok=True)


#: Test directories, relative to ``test/``, whose tests close tasks. A closing
#: ``finalize-step`` binds its verdict to a digest of the checkout
#: ``_task_artifacts`` resolves, so these tests get a checkout of their own.
_TASK_CHECKOUT_REPOSITORY_DIRS = ('plan-marshall/execute-task', 'plan-marshall/manage-tasks')


def _init_task_checkout_repository(root: Path) -> Path:
    """Create a git repository with one commit under *root* and return it."""
    import subprocess

    identity = ['-c', 'user.name=Test', '-c', 'user.email=test@example.com', '-c', 'commit.gpgsign=false']
    for argv in (['init', '-q'], [*identity, 'commit', '-q', '--allow-empty', '-m', 'seed']):
        subprocess.run(['git', '-C', str(root), *argv], check=True, capture_output=True, text=True, timeout=30)
    return root


#: The manage-tasks script that closes a step; it reads the checkout root itself.
_STEP_CLOSING_SCRIPT = '_cmd_step.py'


@pytest.fixture(autouse=True)
def _task_checkout_repository(request, monkeypatch, tmp_path_factory):
    """Give the task tests a repository of their own to take checkout digests from.

    WHY THIS EXISTS. The task-closing call and the verdict a test hands it both
    hash the checkout ``_task_artifacts`` resolves from the working directory —
    under pytest, the checkout the suite runs in. Any edit of that checkout
    between the two reads (an editor, a second worker, a tool rewriting a
    tracked file) makes them differ and fails the close as stale, for a reason
    no test stated. Redirected here, both reads see a repository only the test
    writes to.

    Scoped BY LOCATION to :data:`_TASK_CHECKOUT_REPOSITORY_DIRS`, and lazy: the
    repository is created at the first digest or baseline read, so a test that
    takes none pays nothing. A test that brings its own repository patches the
    same name later and wins.
    """
    module_path = Path(str(request.node.path)).resolve()
    if not any(module_path.is_relative_to(TEST_ROOT.resolve() / name) for name in _TASK_CHECKOUT_REPOSITORY_DIRS):
        return

    import _task_artifacts

    created: list[Path] = []

    def checkout_root() -> str:
        if not created:
            created.append(_init_task_checkout_repository(tmp_path_factory.mktemp('task-checkout')))
        return str(created[0])

    # The step-closing script binds the same function under its own name and
    # hands its answer to the authority-decision read, so it is redirected with
    # it. Nothing else is: ``file_ops``, which defines the function, and a test
    # module's own binding stay as they are — they are how a test names the
    # live checkout to compare against.
    original = _task_artifacts.cwd_checkout_root
    monkeypatch.setattr(_task_artifacts, 'cwd_checkout_root', checkout_root)
    for module in list(sys.modules.values()):
        namespace = getattr(module, '__dict__', None)
        if not isinstance(namespace, dict) or namespace.get('cwd_checkout_root') is not original:
            continue
        if Path(str(namespace.get('__file__') or '')).name == _STEP_CLOSING_SCRIPT:
            monkeypatch.setattr(module, 'cwd_checkout_root', checkout_root)


@pytest.fixture
def outside_repo_dir():
    """Yield a directory guaranteed to live OUTSIDE the repository worktree.

    ``build.py`` gives each pytest invocation an explicit repo-local
    ``--basetemp`` under ``.plan/temp/pytest-basetemp/`` (per-session,
    bounded-growth). As a consequence pytest's own ``tmp_path`` /
    ``tmp_path_factory`` trees now resolve INSIDE the git worktree — and inside
    the repo's ``.plan/`` tree and its ``marketplace/`` ancestor. A test that
    must exercise genuine *outside-the-repo* behaviour (a non-git directory, a
    path with no ``.plan/local`` ancestor, a tree with no ``marketplace/``
    ancestor, a cwd from which no marshal config resolves) therefore CANNOT use
    ``tmp_path`` for that role — ``tmp_path`` is now inside the repo.

    This fixture allocates a directory under the system temp root via
    ``tempfile.mkdtemp`` (which honours ``$TMPDIR`` and is never rooted in the
    repo — ``build.py`` sets only ``--basetemp``, it does not touch
    ``$TMPDIR``), so the yielded path is reliably outside the worktree, outside
    any git repo, and has no ``.plan/`` or ``marketplace/`` ancestor. The
    directory is removed on teardown.

    The path is ``resolve()``-d before it is yielded so it is the canonical
    (symlink-free) form. On macOS the system temp root is a symlink
    (``/var/folders/... -> /private/var/folders/...``); ``git`` and other
    subprocesses report the resolved form, so a test that compares the yielded
    path against a subprocess-reported path would otherwise mismatch on the
    ``/private`` prefix.
    """
    outside = Path(tempfile.mkdtemp(prefix='pm-outside-repo-')).resolve()
    try:
        yield outside
    finally:
        shutil.rmtree(outside, ignore_errors=True)


# =============================================================================
# Utilities
# =============================================================================


def assert_json_structure(data: dict, expected_keys: list, context: str = ''):
    """
    Assert JSON has expected top-level keys.

    Args:
        data: Parsed JSON dict
        expected_keys: List of required keys
        context: Optional context for error message
    """
    missing = [k for k in expected_keys if k not in data]
    if missing:
        raise AssertionError(f'Missing keys {missing} in {context or "data"}: {list(data.keys())}')


def load_fixture(fixture_path: str | Path) -> str:
    """Load fixture file content."""
    path = Path(fixture_path)
    if not path.is_absolute():
        # Assume relative to test file's directory
        path = Path(os.getcwd()) / path
    return path.read_text()


# =============================================================================
# Plan Test Context
# =============================================================================


def get_test_fixture_dir() -> Path:
    """
    Get the test fixture directory.

    Honours a TEST_FIXTURE_DIR environment variable when one is set (nothing in
    the suite sets it by default); otherwise creates a standalone directory in
    .plan/temp/scratch/test-fixture/.

    Returns:
        Path to the test fixture directory
    """
    env_dir = os.environ.get('TEST_FIXTURE_DIR')
    if env_dir:
        return Path(env_dir)

    # Fallback for standalone execution
    from datetime import datetime

    timestamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    fixture_dir = TEST_FIXTURE_BASE / f'standalone-{timestamp}'
    # Temp ownership split: every standalone dir stays inside the scratch
    # subtree and never under the pytest-owned prefix; the timestamp key keeps
    # concurrent fixtures from colliding.
    assert 'scratch' in fixture_dir.parts
    assert not any(part.startswith('pytest-') for part in fixture_dir.parts)
    fixture_dir.mkdir(parents=True, exist_ok=True)
    return fixture_dir


class PlanContext:
    """
    Context manager for tests that need PLAN_BASE_DIR.

    Uses a centralized test fixture directory under .plan/temp/scratch/test-fixture/
    instead of system temp, created and cleaned up by the context itself.
    PLAN_BASE_DIR, PLAN_DIR_NAME, and the _config_core paths are redirected via a
    MonkeyPatch instance and reverted atomically on exit — the same
    auto-reverting mechanism the autouse _plan_base_dir_sandbox fixture uses.

    Usage:
        with PlanContext(plan_id='my-plan') as ctx:
            result = run_script(SCRIPT_PATH, 'add', '--plan-id', 'my-plan', ...)
            # ctx.fixture_dir contains the base directory
            # ctx.plan_dir contains the plan directory

    Attributes:
        fixture_dir: Base test fixture directory
        plan_id: The plan identifier
        plan_dir: Path to .../plans/{plan_id}
    """

    __test__ = False  # Not a test class - prevent pytest collection warning

    def __init__(self, plan_id: str = 'test-plan'):
        """
        Initialize the test context.

        Args:
            plan_id: Plan identifier (kebab-case)
        """
        self.plan_id = plan_id
        self.fixture_dir: Path | None = None
        self.plan_dir: Path | None = None
        self._is_standalone: bool = False
        # One MonkeyPatch owns every global this context redirects (PLAN_BASE_DIR,
        # PLAN_DIR_NAME, and the _config_core paths). Populated in __enter__ so the
        # module stays lazily imported; reverted atomically by undo() in __exit__.
        self._mp: pytest.MonkeyPatch | None = None

    def __enter__(self) -> 'PlanContext':
        """Set up the test context."""
        self.fixture_dir = get_test_fixture_dir()
        self._is_standalone = 'TEST_FIXTURE_DIR' not in os.environ

        # Create plan directory structure
        self.plan_dir = self.fixture_dir / 'plans' / self.plan_id
        self.plan_dir.mkdir(parents=True, exist_ok=True)

        # Redirect PLAN_BASE_DIR / PLAN_DIR_NAME and the _config_core module-level
        # paths so in-process callers (and subprocesses that inherit the env)
        # resolve against the fixture tree instead of the real repo-local
        # .plan/local/. A single MonkeyPatch instance owns all of them and reverts
        # them atomically in __exit__ — no manual save/restore. _config_core is
        # imported lazily to avoid a top-level import cycle during test bootstrap.
        import _config_core

        self._mp = pytest.MonkeyPatch()
        self._mp.setenv('PLAN_BASE_DIR', str(self.fixture_dir))
        self._mp.setenv('PLAN_DIR_NAME', PLAN_DIR_NAME)
        self._mp.setattr(_config_core, 'PLAN_BASE_DIR', self.fixture_dir)
        self._mp.setattr(_config_core, 'MARSHAL_PATH', self.fixture_dir / 'marshal.json')
        self._mp.setattr(_config_core, 'RUN_CONFIG_PATH', self.fixture_dir / 'run-configuration.json')

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Clean up the test context."""
        # Revert PLAN_BASE_DIR / PLAN_DIR_NAME and the _config_core attributes in
        # one atomic step, BEFORE the filesystem cleanup below, so any teardown
        # path that resolves those globals sees the original values.
        if self._mp is not None:
            self._mp.undo()
            self._mp = None

        # Clean up the plan_dir to ensure test isolation.
        if self.plan_dir and self.plan_dir.exists():
            shutil.rmtree(self.plan_dir, ignore_errors=True)

        # Clean up common files and directories to ensure test isolation
        if self.fixture_dir:
            files_to_clean = ['marshal.json', 'raw-project-data.json']
            for filename in files_to_clean:
                filepath = self.fixture_dir / filename
                if filepath.exists():
                    filepath.unlink()
            # Clean up directories that tests may create
            dirs_to_clean = [
                'project-architecture',
                PLAN_DIR_NAME,  # .plan directory - critical for run-config tests
            ]
            for dirname in dirs_to_clean:
                dirpath = self.fixture_dir / dirname
                if dirpath.exists():
                    shutil.rmtree(dirpath, ignore_errors=True)

        # Only cleanup fixture_dir if running standalone.
        if self._is_standalone and self.fixture_dir and self.fixture_dir.exists():
            shutil.rmtree(self.fixture_dir, ignore_errors=True)


# =============================================================================
# Marshal.json Schema Constants
# =============================================================================

# Key names - use these constants instead of hardcoding strings
MARSHAL_KEY_SKILL_DOMAINS = 'skill_domains'
MARSHAL_KEY_SYSTEM = 'system'
MARSHAL_KEY_PLAN = 'plan'

# Named baselines for :func:`create_marshal_json`.
#
# These two are NOT variants of one config that could be averaged into a third —
# they are different fixtures for different consumers, and a module that silently
# inherited the wrong one is the defect the single builder exists to close. A
# caller therefore names the baseline it wants.
#
# ``verification_steps`` (phase-5-execute) and ``steps`` (phase-6-finalize) are
# id-keyed maps: each key is a step id, each value is that step's nested param
# object (``{}`` when the step owns no params). Key insertion order is the
# execution order. Step-owned params nest under their owning step — here
# ``review_bot_buffer_seconds`` nests under ``plan-marshall:automatic-review`` rather
# than living as a flat sibling of ``steps``.

#: Preset name: the minimal schema — the smallest config that satisfies the
#: marshal schema, with no language domain and no providers.
MARSHAL_PRESET_MINIMAL = 'minimal'

#: Preset name: the java-flavoured schema — skill domains, retention knobs,
#: branch-cleanup params and a GitHub provider entry. This is the baseline the
#: manage-config suite asserts against.
MARSHAL_PRESET_JAVA = 'java'

MARSHAL_SCHEMA_DEFAULT: dict[str, Any] = {
    MARSHAL_KEY_SKILL_DOMAINS: {'system': {}},
    MARSHAL_KEY_SYSTEM: {'retention': {}},
    MARSHAL_KEY_PLAN: {
        'phase-1-init': {'branch_strategy': 'direct'},
        'phase-2-refine': {'confidence_threshold': 95, 'compatibility': 'breaking'},
        'phase-5-execute': {
            'commit_and_push': True,
            'max_iterations': 5,
            'verification_steps': {
                'default:verify:quality-gate': {},
                'default:verify:module-tests': {},
            },
        },
        'phase-6-finalize': {
            'max_iterations': 3,
            'steps': {
                'default:push': {},
                'default:create-pr': {},
                'plan-marshall:automatic-review': {'review_bot_buffer_seconds': 300},
                'default:sonar-roundtrip': {},
                'default:lessons-capture': {},
                'default:branch-cleanup': {},
                'default:archive-plan': {},
            },
        },
    },
}

MARSHAL_SCHEMA_JAVA: dict[str, Any] = {
    MARSHAL_KEY_SKILL_DOMAINS: {
        'java': {'defaults': ['pm-dev-java:java-core'], 'optionals': ['pm-dev-java:java-cdi']},
        'java-testing': {'defaults': ['pm-dev-java:junit-core'], 'optionals': []},
    },
    MARSHAL_KEY_SYSTEM: {'retention': {'logs_days': 1, 'archived_plans_days': 5, 'temp_on_maintenance': True}},
    MARSHAL_KEY_PLAN: {
        'phase-1-init': {'branch_strategy': 'direct'},
        'phase-2-refine': {'confidence_threshold': 95, 'compatibility': 'breaking'},
        'phase-3-outline': {},
        'phase-4-plan': {},
        'phase-5-execute': {
            'commit_and_push': True,
            'max_iterations': 5,
            'verification_steps': {
                'default:verify:quality-gate': {},
                'default:verify:module-tests': {},
            },
        },
        'phase-6-finalize': {
            'max_iterations': 3,
            'steps': {
                'default:push': {},
                'default:create-pr': {},
                'plan-marshall:automatic-review': {'review_bot_buffer_seconds': 300},
                'default:sonar-roundtrip': {},
                'default:lessons-capture': {},
                'default:branch-cleanup': {
                    # ``final_merge_without_asking`` is deliberately seeded
                    # non-default: param-preservation tests assert this exact
                    # value back, and a seed equal to the declared default
                    # cannot distinguish "preserved" from "re-seeded to the
                    # default". Do not track a future default flip here.
                    'pr_merge_strategy': 'squash',
                    'final_merge_without_asking': False,
                    'auto_rebase_threshold': 'no_overlap_only',
                },
                'default:record-metrics': {},
                'default:archive-plan': {},
            },
        },
    },
    'providers': [
        {
            'skill_name': 'workflow-integration-github',
            'display_name': 'GitHub CLI (gh)',
            'auth_type': 'system',
            'default_url': 'https://github.com',
            'description': 'GitHub CI provider via gh CLI',
            'verify_command': 'gh auth status',
            'provider': 'github',
            'repo_url': 'https://github.com/test/repo',
            'detected_at': '2025-01-15T10:30:00Z',
        },
    ],
}

#: Baseline lookup for :func:`create_marshal_json`'s ``preset`` argument.
MARSHAL_PRESETS: dict[str, dict[str, Any]] = {
    MARSHAL_PRESET_MINIMAL: MARSHAL_SCHEMA_DEFAULT,
    MARSHAL_PRESET_JAVA: MARSHAL_SCHEMA_JAVA,
}

#: Module facts written beside marshal.json when ``with_project_data`` is set.
#: ``raw-project-data.json`` is the source of truth for modules, so a fixture
#: whose script resolves modules needs both files or it resolves none.
_RAW_PROJECT_DATA_COMPANION: dict[str, Any] = {
    'project': {'name': 'test-project'},
    'modules': [
        {'name': 'my-core', 'path': 'my-core', 'parent': None, 'build_systems': ['maven'], 'packaging': 'jar'},
        {'name': 'my-ui', 'path': 'my-ui', 'parent': None, 'build_systems': ['maven', 'npm'], 'packaging': 'war'},
    ],
}


def create_marshal_json(
    base_dir: Path,
    config: dict | None = None,
    *,
    preset: str = MARSHAL_PRESET_MINIMAL,
    skill_domains: dict | None = None,
    extra: dict | None = None,
    nest_in_plan_dir: bool = True,
    with_project_data: bool = False,
) -> Path:
    """Write a ``marshal.json`` fixture. The one builder for the whole test tree.

    Supersedes the three incompatible ``create_marshal_json`` definitions the
    tree used to carry, whose behaviour differed in the baseline config, in the
    destination path, and in whether a ``raw-project-data.json`` companion was
    written. Which one a module got depended on which it happened to import, so
    each difference is now an explicit argument instead.

    Two call forms:

    * **Full config** — pass ``config``; it is written verbatim. Use when the
      test asserts against a config shape it states in full.
    * **Defaults plus overrides** — pass ``preset`` (and optionally
      ``skill_domains`` / ``extra``); the named baseline is deep-copied and the
      overrides applied. Use when the test cares about one knob.

    Args:
        base_dir: Directory the fixture is written under. See ``nest_in_plan_dir``
            for exactly where.
        config: Complete config dict, written as-is. Mutually exclusive with
            ``skill_domains`` / ``extra``.
        preset: Which named baseline to start from — :data:`MARSHAL_PRESET_MINIMAL`
            or :data:`MARSHAL_PRESET_JAVA`. Ignored when ``config`` is given.
        skill_domains: Replaces the baseline's ``skill_domains`` key.
        extra: Top-level keys merged over the baseline.
        nest_in_plan_dir: When true (default) the file is written to
            ``base_dir/.plan/marshal.json``, the layout a project root uses. When
            false it is written to ``base_dir/marshal.json``, the layout
            ``plan_context`` sets up — that fixture points ``MARSHAL_PATH`` at
            ``tmp_path/'marshal.json'`` directly, so a nested write would land
            somewhere the script under test never looks.
        with_project_data: Also write the ``raw-project-data.json`` companion
            beside the config.

    Returns:
        Path to the written ``marshal.json``.

    Raises:
        ValueError: when ``config`` is combined with ``skill_domains`` / ``extra``
            (the two forms would disagree about what the result should be), or
            when ``preset`` names no known baseline.

    Example:
        marshal_path = create_marshal_json(temp_dir, skill_domains={
            "system": {"defaults": [...], "optionals": [...]}
        })
    """
    if config is not None and (skill_domains is not None or extra is not None):
        raise ValueError(
            'create_marshal_json: pass either config (full-config form) or '
            'skill_domains/extra (defaults-plus-overrides form), not both.'
        )

    if config is not None:
        data = copy.deepcopy(config)
    else:
        if preset not in MARSHAL_PRESETS:
            raise ValueError(
                f'create_marshal_json: unknown preset {preset!r}; known presets are {sorted(MARSHAL_PRESETS)}.'
            )
        # Deep-copied, not ``.copy()``-ed: a shallow copy shares every nested
        # dict with the module-level baseline, so one test mutating
        # ``data['plan']['phase-6-finalize']`` would rewrite the baseline for
        # every later test in the session.
        data = copy.deepcopy(MARSHAL_PRESETS[preset])
        if skill_domains is not None:
            data[MARSHAL_KEY_SKILL_DOMAINS] = skill_domains
        if extra:
            data.update(extra)

    target_dir = base_dir / PLAN_DIR_NAME if nest_in_plan_dir else base_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    marshal_path = target_dir / 'marshal.json'
    marshal_path.write_text(json.dumps(data, indent=2))

    if with_project_data:
        raw_path = target_dir / 'raw-project-data.json'
        raw_path.write_text(json.dumps(copy.deepcopy(_RAW_PROJECT_DATA_COMPANION), indent=2))

    return marshal_path


def create_run_config(base_dir: Path, config: dict | None = None, *, nest_in_plan_dir: bool = False) -> Path:
    """Write a ``run-configuration.json`` fixture beside its marshal config.

    The companion builder to :func:`create_marshal_json`, moved here from the
    manage-config subtree so both files come from one place. ``nest_in_plan_dir``
    defaults to false because ``plan_context`` points ``RUN_CONFIG_PATH`` at
    ``tmp_path/'run-configuration.json'`` directly.

    Args:
        base_dir: Directory the fixture is written under.
        config: Complete config dict. Defaults to an empty version-1 command map.
        nest_in_plan_dir: Write to ``base_dir/.plan/`` instead of ``base_dir``.

    Returns:
        Path to the written ``run-configuration.json``.
    """
    if config is None:
        config = {'version': 1, 'commands': {}}
    target_dir = base_dir / PLAN_DIR_NAME if nest_in_plan_dir else base_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    run_config_path = target_dir / 'run-configuration.json'
    run_config_path.write_text(json.dumps(config, indent=2))
    return run_config_path


def create_raw_project_data(
    base_dir: Path,
    modules: list | None = None,
    module_details: dict | None = None,
    project_name: str | None = None,
    frameworks: list | None = None,
) -> Path:
    """
    Create raw-project-data.json with module facts.

    Args:
        base_dir: Directory to create .plan/raw-project-data.json in
        modules: List of module dicts with name, path, build_systems, packaging
        module_details: Dict of module_name -> enrichment data (packages, dependencies)
        project_name: Project name (defaults to base_dir.name)
        frameworks: List of detected frameworks

    Returns:
        Path to created raw-project-data.json

    Example:
        raw_data_path = create_raw_project_data(temp_dir, modules=[
            {"name": "core", "path": "core", "build_systems": ["maven"], "packaging": "jar"},
            {"name": "web", "path": "web", "build_systems": ["maven"], "packaging": "war"}
        ])
    """
    plan_dir = base_dir / '.plan'
    if not plan_dir.exists():
        plan_dir.mkdir(parents=True)
    raw_data_path = plan_dir / 'raw-project-data.json'

    data = {
        'project': {'name': project_name or base_dir.name},
        'frameworks': frameworks or [],
        'documentation': {'readme': '', 'doc_files': []},
        'modules': modules or [],
        'module_details': module_details or {},
    }

    raw_data_path.write_text(json.dumps(data, indent=2))
    return raw_data_path


# =============================================================================
# Build Test Context
# =============================================================================


class BuildContext:
    """
    Context manager for build-operations tests.

    Provides a complete test environment with:
    - Temporary directory for project files
    - .plan directory with marshal.json
    - Optional raw-project-data.json
    - Automatic cleanup

    Usage:
        with BuildContext() as ctx:
            # Create a pom.xml
            (ctx.temp_dir / 'pom.xml').write_text('<project></project>')

            # Run project-structure script
            result = run_script(SCRIPT_PATH, 'collect-raw-data', '--project-root', str(ctx.temp_dir))

            # Check marshal.json
            config = ctx.load_marshal_json()
            assert 'skill_domains' in config

    Attributes:
        temp_dir: Root directory for test files
        plan_dir: The .plan directory
    """

    __test__ = False  # Not a test class - prevent pytest collection warning

    def __init__(self, modules: list | None = None, module_details: dict | None = None):
        """
        Initialize the build test context.

        Args:
            modules: Initial modules list for raw-project-data.json
            module_details: Initial module_details for raw-project-data.json
        """
        self.temp_dir: Path | None = None
        self.plan_dir: Path | None = None
        self._initial_modules = modules
        self._initial_module_details = module_details
        # One MonkeyPatch owns PLAN_BASE_DIR for this context; reverted atomically
        # by undo() in __exit__.
        self._mp: pytest.MonkeyPatch | None = None

    def __enter__(self) -> 'BuildContext':
        """Set up the test context."""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.plan_dir = self.temp_dir / '.plan'
        self.plan_dir.mkdir()

        # Isolate plan-marshall runtime state to this test's tmp dir.
        # file_ops.get_base_dir() honours PLAN_BASE_DIR and falls back the
        # tracked config dir to the same value — so marshal.json (staged at
        # {temp_dir}/.plan/marshal.json) and runtime state both land inside
        # the fixture tree, not the project-local <root>/.plan/local/. A
        # MonkeyPatch instance owns the env var and reverts it atomically in
        # __exit__ (the same mechanism the autouse sandbox uses), so an exception
        # before __exit__ cannot leave PLAN_BASE_DIR pointing at the torn-down dir.
        self._mp = pytest.MonkeyPatch()
        self._mp.setenv('PLAN_BASE_DIR', str(self.plan_dir))

        # Create initial marshal.json
        create_marshal_json(self.temp_dir)

        # Create raw-project-data.json if modules provided
        if self._initial_modules is not None:
            create_raw_project_data(
                self.temp_dir, modules=self._initial_modules, module_details=self._initial_module_details
            )

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Clean up the test context."""
        if self._mp is not None:
            self._mp.undo()
            self._mp = None
        if self.temp_dir and self.temp_dir.exists():
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def load_marshal_json(self) -> dict[str, Any]:
        """Load and return the current marshal.json content."""
        assert self.plan_dir is not None, 'BuildContext not entered'
        marshal_path = self.plan_dir / 'marshal.json'
        if not marshal_path.exists():
            raise FileNotFoundError(f'marshal.json not found at {marshal_path}')
        data: dict[str, Any] = json.loads(marshal_path.read_text())
        return data

    def load_raw_project_data(self) -> dict[str, Any]:
        """Load and return the current raw-project-data.json content."""
        assert self.plan_dir is not None, 'BuildContext not entered'
        raw_data_path = self.plan_dir / 'raw-project-data.json'
        if not raw_data_path.exists():
            raise FileNotFoundError(f'raw-project-data.json not found at {raw_data_path}')
        data: dict[str, Any] = json.loads(raw_data_path.read_text())
        return data

    def create_pom(
        self,
        path: str = '.',
        packaging: str = 'jar',
        artifact_id: str = 'test-module',
        with_quarkus: bool = False,
        profiles: list | None = None,
    ) -> Path:
        """
        Create a pom.xml file.

        Args:
            path: Relative path from temp_dir (default: root)
            packaging: Maven packaging type (jar, war, pom)
            artifact_id: Artifact ID
            with_quarkus: Include Quarkus plugin
            profiles: List of profile IDs to include

        Returns:
            Path to created pom.xml
        """
        assert self.temp_dir is not None, 'BuildContext not entered'
        target_dir = self.temp_dir / path if path != '.' else self.temp_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        # Build pom content
        parts = ['<project>']
        if packaging != 'jar':  # jar is default, no need to specify
            parts.append(f'  <packaging>{packaging}</packaging>')
        parts.append(f'  <artifactId>{artifact_id}</artifactId>')

        if with_quarkus:
            parts.append("""  <build>
    <plugins>
      <plugin>
        <groupId>io.quarkus</groupId>
        <artifactId>quarkus-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>""")

        if profiles:
            parts.append('  <profiles>')
            for profile_id in profiles:
                parts.append(f"""    <profile>
      <id>{profile_id}</id>
    </profile>""")
            parts.append('  </profiles>')

        parts.append('</project>')

        pom_path = target_dir / 'pom.xml'
        pom_path.write_text('\n'.join(parts))
        return pom_path

    def create_parent_pom(self, modules: list) -> Path:
        """
        Create a parent pom.xml with modules section.

        Args:
            modules: List of module directory names

        Returns:
            Path to created pom.xml
        """
        assert self.temp_dir is not None, 'BuildContext not entered'
        modules_xml = '\n'.join(f'    <module>{m}</module>' for m in modules)
        content = f"""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>parent</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>
  <modules>
{modules_xml}
  </modules>
</project>"""
        pom_path = self.temp_dir / 'pom.xml'
        pom_path.write_text(content)
        return pom_path

    def create_package_json(self, path: str = '.', name: str = 'test-module', version: str = '1.0.0') -> Path:
        """
        Create a package.json file.

        Args:
            path: Relative path from temp_dir (default: root)
            name: Package name
            version: Package version

        Returns:
            Path to created package.json
        """
        assert self.temp_dir is not None, 'BuildContext not entered'
        target_dir = self.temp_dir / path if path != '.' else self.temp_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        content = json.dumps({'name': name, 'version': version}, indent=2)
        pkg_path = target_dir / 'package.json'
        pkg_path.write_text(content)
        return pkg_path

    def create_build_gradle(
        self, path: str = '.', with_war: bool = False, with_quarkus: bool = False, kotlin: bool = False
    ) -> Path:
        """
        Create a build.gradle or build.gradle.kts file.

        Args:
            path: Relative path from temp_dir (default: root)
            with_war: Include war plugin
            with_quarkus: Include Quarkus plugin
            kotlin: Use Kotlin DSL (.kts)

        Returns:
            Path to created build file
        """
        assert self.temp_dir is not None, 'BuildContext not entered'
        target_dir = self.temp_dir / path if path != '.' else self.temp_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        if kotlin:
            plugins = ['java']
            if with_war:
                plugins.append('war')
            if with_quarkus:
                plugins.append('id("io.quarkus")')
            plugin_lines = '\n    '.join(plugins)
            content = f"""plugins {{
    {plugin_lines}
}}"""
            filename = 'build.gradle.kts'
        else:
            plugins = ['"java"']
            if with_war:
                plugins.append('"war"')
            plugin_block = ' '.join(f'id {p}' for p in plugins)
            content = f'plugins {{ {plugin_block} }}'
            if with_quarkus:
                content = 'plugins { id "java"\n    id "io.quarkus" }'
            filename = 'build.gradle'

        build_path = target_dir / filename
        build_path.write_text(content)
        return build_path
