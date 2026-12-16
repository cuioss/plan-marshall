#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for ``cmd_resolve`` augmentation with bash-timeout / execution-tier fields.

Pins the contract documented in ``_cmd_client`` § "Build-executable
classification": when the resolved ``executable`` is a Bucket B build
notation (``plan-marshall:build-{maven,gradle,npm,pyproject_build}``),
``cmd_resolve`` augments today's TOON shape with four additional fields
(``bash_timeout_seconds``, ``exceeds_bash_ceiling``, ``execution_tier``,
``hint``). Non-build executables (Bucket A ``manage-*`` notations, raw
shell invocations) keep today's shape verbatim.

``bash_timeout_seconds`` is computed as ``max(timeout_get(key,
DEFAULT_BUILD_TIMEOUT), config.min_timeout) + OUTER_TIMEOUT_BUFFER`` — the
engine's OWN declared floor is applied, the same clamp ``execute_direct_base``
enforces at build time. The floor keeps the STAMP truthful (it can never report
a bound below what the run measures against) and every engine's floor is chosen
so the buffered stamp stays passable on a Bash call: Maven / Gradle / npm
declare 300 (-> 330), pyproject declares 330 (-> 360).

The TIER, by contrast, follows the MEASUREMENT, not the floor, and is sized
against the seam's FOREGROUND WINDOW (180 s on the Claude target), not the
600 s ceiling. ``per_task`` requires BOTH that the command key has actually
been measured AND that the stamp is at or under the window; anything else is
``orchestrator``. So an unmeasured command fails closed on every engine — no
slow first run is made runnable in-leaf before it has been observed — and that
is one branch where ``execution_tier`` and ``exceeds_bash_ceiling``
deliberately decouple (``orchestrator`` while the flag is ``False``);
``exceeds_bash_ceiling`` keeps its ceiling meaning throughout. REWRITTEN
reason: every engine floor stamp (330 s Maven, 360 s pyproject) sits above
the 180 s window, so the measured floor cases that were ``per_task`` under
the ceiling are now ``orchestrator`` via the window-overflow hint, while
their stamp/exceeds assertions are unchanged. ``per_task`` reachability is
pinned at the ``_compute_execution_tier_fields`` level in
``test_consumer_ceiling_via_seam.py`` (at/above the window, matched control).

The cases below cover the public surface:

* Bucket B pyproject, learned value BELOW the engine floor -> floor binds;
  the 360 s stamp exceeds the 180 s window, so the verdict is ``orchestrator``
  (``exceeds_bash_ceiling`` still ``False``).
* Bucket B pyproject, learned value ABOVE the ceiling -> learned value binds
  (floor inert) -> ``orchestrator`` tier.
* Bucket B pyproject with no persisted measurement -> stamp is floored and
  comfortably passable against the ceiling, yet the tier is ``orchestrator``
  via the FAIL-CLOSED rule rather than via the ceiling. The fail-closed rule
  is what makes the very first TIER honest, just as the floor makes the very
  first STAMP honest.
* Bucket B Maven, MEASURED at a low value -> the floored 330 s stamp still
  exceeds the window, so ``orchestrator`` (rewritten from ``per_task``).
* Bucket B Maven with no persisted measurement -> ``orchestrator``, pinning the
  intentional first-run behaviour change for Maven / Gradle / npm.
* Bucket A ``manage-*`` notation -> legacy TOON (no augmentation).
* Pinned hint strings match exactly so an LLM can recognise them — seeded
  across ALL THREE reachable states so no template's exact-match guard goes
  vacuous. The expectations reference the production ``_HINT_*`` constants
  rather than re-typing their literals, so renaming or re-wording a token moves
  this guard with it instead of leaving it pinning a string nothing emits.

A sixth case (``test_cmd_resolve_cache_tree_layout_emits_augmentation``)
pins the cache-tree layout contract. ``cmd_resolve``'s
augmentation path resolves the build skill's ``_CONFIG`` via
``_MARKETPLACE_BUNDLES_DIR`` (an import-time ``resolve_bundles_root``
result) plus ``resolve_bundle_path``. Anchoring
that lookup with ``parents[4]`` index arithmetic instead silently produces
the wrong directory under the versioned plugin-cache layout
(``<base>/plan-marshall/<version>/skills/...``), so ``_load_build_config``
returned ``None`` and the four augmentation fields were dropped. The case
constructs exactly that versioned layout from the real build skill
scripts, points ``_MARKETPLACE_BUNDLES_DIR`` at it, and asserts all four
fields survive, which an index-arithmetic anchor cannot do and
``resolve_bundle_path`` can.
"""

import argparse
import copy
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest
from _arch_fixtures import seed_project as _seed_project
from marketplace_paths import NO_PLAN_SENTINEL
from toon_parser import parse_toon

from conftest import get_scripts_dir, load_script_module, parse_ns

_architecture_core = load_script_module(
    'plan-marshall', 'manage-architecture', '_architecture_core.py', '_architecture_core'
)
_cmd_client = load_script_module('plan-marshall', 'manage-architecture', '_cmd_client.py', '_cmd_client')
_maven_cmd_discover = load_script_module(
    'plan-marshall', 'build-maven', '_maven_cmd_discover.py', '_maven_cmd_discover'
)


def _registered_maven_cmd_discover():
    """Return the ``_maven_cmd_discover`` module ``sys.modules`` currently holds.

    ⛔ Patch THIS object, never the module-level ``_maven_cmd_discover`` binding
    above. ``_cmd_client_query._enrich_maven_module_cached`` reaches the seam
    with a DEFERRED ``from _maven_cmd_discover import enrich_maven_module``
    inside the function body, so it resolves the name through ``sys.modules`` at
    call time rather than through whatever object this module loaded at import
    time.

    Those are not always the same object. ``load_script_module`` registers under
    the stem, and ``build-maven``'s own tests load the same script under the same
    name — so whichever module pytest imports LAST during collection owns the
    registration. Patching the import-time binding therefore works only when this
    directory happens to be collected after ``build-maven/``, and silently
    patches an unreachable copy when it is collected before.
    """
    return sys.modules['_maven_cmd_discover']


cmd_resolve = _cmd_client.cmd_resolve
resolve_command = _cmd_client.resolve_command

#: The architecture script's address, as module-level string constants so the
#: ``parse_ns`` call below stays statically resolvable.
_ARCH_BUNDLE = 'plan-marshall'
_ARCH_SKILL = 'manage-architecture'
_ARCH_SCRIPT = 'architecture.py'


def _variant(base: argparse.Namespace, **overrides: Any) -> argparse.Namespace:
    """Derive a namespace from the hoisted parser-derived base.

    The base supplies every parser default; ``overrides`` names only the fields
    this call differs in. A shallow copy is enough because a namespace's values
    are the parser's own scalars, and the base must stay unmutated for the other
    callers sharing it.
    """
    derived = copy.copy(base)
    for field, value in overrides.items():
        setattr(derived, field, value)
    return derived


#: The ``resolve`` namespace, built by ``architecture.py``'s OWN parser so it
#: carries every default the production CLI applies — the ``command``
#: discriminator and the ``plan_id`` half of the ``--plan-id``/``--project-dir``
#: pair among them, neither of which the hand-built namespaces carried. Hoisted
#: to module scope because ``parse_ns`` re-executes the script module on every
#: call, and ``register=False`` because only the namespace is wanted here.
_RESOLVE_ARGS = parse_ns(
    _ARCH_BUNDLE,
    _ARCH_SKILL,
    _ARCH_SCRIPT,
    '--project-dir',
    '.',
    'resolve',
    '--command',
    'verify',
    register=False,
)

# The three pinned public recognition tokens, reached through the module's
# historical public surface (``_cmd_client.<name>``) exactly as a consumer would.
# Binding the expectations to the CONSTANTS rather than to copied literals is
# what keeps the exact-match guards coupled to production: six sites previously
# hardcoded the strings, so a renamed or re-worded token would have broken the
# resolve-hint contract without failing a single test.
_HINT_ORCHESTRATOR: str = _cmd_client._HINT_ORCHESTRATOR
_HINT_EXCEEDS_FOREGROUND_WINDOW: str = _cmd_client._HINT_EXCEEDS_FOREGROUND_WINDOW
_HINT_UNMEASURED: str = _cmd_client._HINT_UNMEASURED


# Canonical Bucket B executable shape ``cmd_resolve`` returns for a pyproject
# ``verify`` command scoped to the ``plan-marshall`` bundle module. The
# ``command_args`` string after ``--command-args`` is the literal value that
# ``default_command_key_fn`` normalises to the persisted key
# ``python:verify_plan_marshall``.
_PYPROJECT_VERIFY_EXECUTABLE = (
    'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
    'run --command-args "verify plan-marshall"'
)

# Canonical Bucket B executable shape for a MAVEN command. Maven declares a
# 300s outer floor (``MAVEN_OUTER_FLOOR_SECONDS``) against pyproject's 330, so
# ``max(learned, 300) + 30`` stays under the 600s CEILING for modest learned
# values and the verdict can be ``per_task``. Both engine families reach that
# verdict — the pyproject floor case below asserts it too — so the per_task hint
# template is under exact-match coverage from more than one direction.
# ``default_command_key_fn`` normalises the ``--command-args`` value to the
# persisted key ``maven:test__pl_core``.
_MAVEN_TEST_EXECUTABLE = (
    'python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args "test -pl core"'
)
_MAVEN_TEST_COMMAND_KEY = 'maven:test__pl_core'

# Bucket A manage-* notation — passes classification's filter and the four
# augmentation fields MUST be absent from the resolve TOON.
_BUCKET_A_MANAGE_EXECUTABLE = 'python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read'


def _seed_single_module(tmpdir: str, command: str, executable: str) -> None:
    """Seed a single ``root`` module exposing ``command`` with ``executable``."""
    modules = {
        'root': {
            'name': 'root',
            'build_systems': ['pyproject'],
            'paths': {'module': '.'},
            'commands': {command: executable},
        }
    }
    _seed_project(tmpdir, modules)


def _set_persisted_timeout(plan_dir: Path, command_key: str, duration_seconds: int) -> None:
    """Write a persisted timeout under ``plan_dir/run-configuration.json``.

    The file path mirrors what ``get_run_config_path`` returns when
    ``PLAN_BASE_DIR`` is set to ``plan_dir``.
    """
    import json

    config_path = plan_dir / 'run-configuration.json'
    config = {
        'version': 1,
        'commands': {command_key: {'timeout_seconds': duration_seconds}},
    }
    config_path.write_text(json.dumps(config, indent=2))


@pytest.fixture
def isolated_run_config(monkeypatch, tmp_path):
    """Redirect ``run-configuration.json`` lookup to an isolated tmp dir.

    Routes both the env var (consumed by ``file_ops.get_base_dir``) and the
    module-level ``_config_core.RUN_CONFIG_PATH`` so the in-process
    ``timeout_get`` lookup reads from ``tmp_path`` instead of the real
    repo-local ``.plan/local/run-configuration.json``.
    """
    plan_dir = tmp_path / '.plan'
    plan_dir.mkdir()
    monkeypatch.setenv('PLAN_BASE_DIR', str(plan_dir))

    import _config_core

    monkeypatch.setattr(_config_core, 'PLAN_BASE_DIR', plan_dir)
    monkeypatch.setattr(_config_core, 'RUN_CONFIG_PATH', plan_dir / 'run-configuration.json')

    return plan_dir


# =============================================================================
# Case (a): Bucket B notation, learned value below the engine floor
# =============================================================================


def test_cmd_resolve_bucket_b_short_learned_value_is_raised_by_the_engine_floor(isolated_run_config):
    """A learned value BELOW the engine floor is raised to the floor by the stamp.

    persisted=200 -> timeout_get=max(120, int(200*1.25))=250. The pyproject
    engine declares ``PYTEST_OUTER_FLOOR_SECONDS = 330``, so the stamp applies
    the same ``max(learned, min_timeout)`` clamp ``execute_direct_base``
    enforces: inner=max(250, 330)=330 -> bash=330+30=360. The learned value
    never binds below the engine's own floor — WITHOUT the clamp the stamp
    would report 280 while the real run measured against 330s.

    360 <= 600 (the ceiling) but 360 > 180 (the foreground window), and the
    key IS measured, so the verdict is now ``orchestrator`` via the window —
    REWRITTEN from ``per_task`` for exactly that reason; ``exceeds_bash_ceiling``
    keeps its ceiling meaning and stays ``False``. The witness value had to
    move (400 would now let the LEARNED value bind at 500, inverting the case's
    own narrative) but the property under test — the floor raising a
    below-floor learned value — is unchanged.
    """
    _set_persisted_timeout(isolated_run_config, 'python:verify_plan_marshall', 200)

    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'verify', _PYPROJECT_VERIFY_EXECUTABLE)

        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir)
        result = cmd_resolve(args)

    assert result['status'] == 'success'
    assert result['executable'] == _PYPROJECT_VERIFY_EXECUTABLE
    assert result['bash_timeout_seconds'] == 360
    assert result['exceeds_bash_ceiling'] is False
    assert result['execution_tier'] == 'orchestrator'
    assert result['hint'] == _HINT_EXCEEDS_FOREGROUND_WINDOW


def test_cmd_resolve_without_a_narrow_unit_returns_exactly_the_fields_it_always_did(isolated_run_config):
    """A module resolve that omits ``--narrow-unit`` is unchanged by the argument.

    The whole result is compared, keys included, for a measured module command:
    the resolved executable and the four tier fields carry the values they
    carried before, and nothing was added beside them — in particular no
    ``bound_source``, which belongs to a narrow resolve only. The namespace comes
    from ``architecture.py``'s own parser, so the argument's parser default is
    what the handler sees. The tier/hint values are REWRITTEN: the 360 s stamp
    exceeds the 180 s foreground window, so they read ``orchestrator`` / the
    window-overflow hint where they read ``per_task`` under the ceiling; the
    field SET this case pins is unchanged.
    """
    _set_persisted_timeout(isolated_run_config, 'python:verify_plan_marshall', 200)

    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'verify', _PYPROJECT_VERIFY_EXECUTABLE)

        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir)
        assert args.narrow_unit is None
        result = cmd_resolve(args)

    assert result == {
        'status': 'success',
        'module': 'root',
        'command': 'verify',
        'executable': _PYPROJECT_VERIFY_EXECUTABLE,
        'resolution_level': 'module',
        'bash_timeout_seconds': 360,
        'exceeds_bash_ceiling': False,
        'execution_tier': 'orchestrator',
        'hint': _HINT_EXCEEDS_FOREGROUND_WINDOW,
    }


# =============================================================================
# Case (b): Bucket B notation, long duration -> orchestrator tier
# =============================================================================


def test_cmd_resolve_bucket_b_long_duration_returns_orchestrator(isolated_run_config):
    """Bucket B + persisted timeout > 600s ceiling -> orchestrator tier.

    persisted=800 -> inner=max(120, int(800*1.25))=1000 -> bash=1000+30=1030.
    1030 > 600 so exceeds_bash_ceiling=True, execution_tier=orchestrator,
    hint pins the ceiling overflow phrase.
    """
    _set_persisted_timeout(isolated_run_config, 'python:verify_plan_marshall', 800)

    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'verify', _PYPROJECT_VERIFY_EXECUTABLE)

        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir)
        result = cmd_resolve(args)

    assert result['status'] == 'success'
    assert result['bash_timeout_seconds'] == 1030
    assert result['exceeds_bash_ceiling'] is True
    assert result['execution_tier'] == 'orchestrator'
    assert result['hint'] == _HINT_ORCHESTRATOR


# =============================================================================
# Case (c): Bucket B notation, no persisted measurement -> fail-closed tier
# =============================================================================


def test_cmd_resolve_bucket_b_no_measurement_fails_closed_to_orchestrator(isolated_run_config):
    """Without a measurement the tier fails CLOSED, though the stamp is passable.

    No timeout_set call -> timeout_get falls back to DEFAULT_BUILD_TIMEOUT=300
    -> inner=max(120, 300)=300. The pyproject floor then raises it:
    max(300, 330)=330 -> bash=330+30=360, comfortably inside the 600s ceiling,
    so ``exceeds_bash_ceiling`` is correctly ``False``.

    The tier is nonetheless ``orchestrator`` — via the FAIL-CLOSED rule, NOT via
    the ceiling. This is the first-run truthfulness property, and it now lives
    where it belongs: the floor makes the very first STAMP honest, and the
    fail-closed rule makes the very first TIER honest. A command that will
    measure past the ceiling is never made runnable in-leaf merely because no
    measurement exists yet.

    This case is also the ONE branch where the two fields decouple, which is why
    both are asserted here rather than one being derived from the other.
    """
    # No call to _set_persisted_timeout. Empty run-config -> default path.
    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'verify', _PYPROJECT_VERIFY_EXECUTABLE)

        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir)
        result = cmd_resolve(args)

    assert result['status'] == 'success'
    assert result['bash_timeout_seconds'] == 360
    assert result['exceeds_bash_ceiling'] is False
    assert result['execution_tier'] == 'orchestrator'
    assert result['hint'] == _HINT_UNMEASURED


def test_cmd_resolve_maven_measured_low_value_exceeds_the_window(isolated_run_config):
    """A MEASURED low-value MAVEN command resolves ``orchestrator`` above the window.

    persisted=200 -> timeout_get=250 -> max(250, 300)=300 -> bash=330. That
    stamp is below the 600 s ceiling (``exceeds_bash_ceiling`` False) but above
    the 180 s foreground window, and the key is measured, so the verdict is
    ``orchestrator``.

    REWRITTEN from ``stays_per_task``: this case was the deliberate tripwire
    that guarded the ``per_task`` verdict's reachability under the ceiling.
    The Maven floor stamp (330 s) cannot fall under a 180 s window, so no
    Maven integration witness can reach ``per_task`` on the Claude target any
    more; that reachability is now pinned where the stamp is the variable —
    ``_compute_execution_tier_fields`` at/above the window in
    ``test_consumer_ceiling_via_seam.py``. The sibling case below pins the
    unmeasured fail-closed change so it is asserted rather than merely absent.
    """
    _set_persisted_timeout(isolated_run_config, _MAVEN_TEST_COMMAND_KEY, 200)

    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'verify', _MAVEN_TEST_EXECUTABLE)

        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir)
        result = cmd_resolve(args)

    assert result['status'] == 'success'
    assert result['bash_timeout_seconds'] == 330
    assert result['exceeds_bash_ceiling'] is False
    assert result['execution_tier'] == 'orchestrator'
    assert result['hint'] == _HINT_EXCEEDS_FOREGROUND_WINDOW


def test_cmd_resolve_maven_no_measurement_fails_closed_to_orchestrator(isolated_run_config):
    """An UNMEASURED Maven command now resolves ``orchestrator`` — pinned, not incidental.

    The accepted blast radius of the fail-closed rule: Maven / Gradle / npm
    first-run behaviour changes from ``per_task`` to ``orchestrator``. The stamp
    is unchanged (330, inside the ceiling) — only the tier moves, so this case
    also demonstrates that the change comes from the measured-ness input rather
    than from any arithmetic drift.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'verify', _MAVEN_TEST_EXECUTABLE)

        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir)
        result = cmd_resolve(args)

    assert result['status'] == 'success'
    assert result['bash_timeout_seconds'] == 330
    assert result['exceeds_bash_ceiling'] is False
    assert result['execution_tier'] == 'orchestrator'
    assert result['hint'] == _HINT_UNMEASURED


# =============================================================================
# Case (d): Bucket A manage-* notation -> legacy TOON (no augmentation)
# =============================================================================


def test_cmd_resolve_bucket_a_manage_notation_returns_legacy_toon(isolated_run_config):
    """Bucket A ``manage-*`` notation does NOT receive the four new fields.

    Classification returns ``None`` for non-build executables, so
    ``cmd_resolve`` falls through without invoking the augmentation helper.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'status', _BUCKET_A_MANAGE_EXECUTABLE)

        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir, resolve_command='status')
        result = cmd_resolve(args)

    assert result['status'] == 'success'
    assert result['executable'] == _BUCKET_A_MANAGE_EXECUTABLE
    # Legacy TOON shape: none of the four augmentation fields are present.
    assert 'bash_timeout_seconds' not in result
    assert 'exceeds_bash_ceiling' not in result
    assert 'execution_tier' not in result
    assert 'hint' not in result


# =============================================================================
# Case (e): Pinned hint strings match exactly
# =============================================================================


@pytest.mark.parametrize(
    ('executable', 'command_key', 'persisted_seconds', 'expected_bash_timeout', 'expected_hint'),
    [
        # Foreground-window variants — MAVEN-seeded and MEASURED. REWRITTEN
        # from the per_task rows these were: both stamps (330 s, 530 s) sit
        # below the 600 s ceiling but above the 180 s window, so the measured
        # token is now the window-overflow one at both the floor and the
        # learned value. What remains load-bearing is that these rows are
        # measured: an unmeasured row renders the unmeasured token, not this one.
        # Row 1: the FLOOR binds (learned 250 < 300).
        (_MAVEN_TEST_EXECUTABLE, _MAVEN_TEST_COMMAND_KEY, 200, 330, _HINT_EXCEEDS_FOREGROUND_WINDOW),
        # Row 2: the LEARNED value binds (500 > 300) — proves the floor is a
        # lower bound, not a replacement for the learned value.
        (_MAVEN_TEST_EXECUTABLE, _MAVEN_TEST_COMMAND_KEY, 400, 530, _HINT_EXCEEDS_FOREGROUND_WINDOW),
        # orchestrator variants — pyproject, learned value already above its
        # floor so the floor is inert here and the learned value binds.
        (_PYPROJECT_VERIFY_EXECUTABLE, 'python:verify_plan_marshall', 800, 1030, _HINT_ORCHESTRATOR),
        (_PYPROJECT_VERIFY_EXECUTABLE, 'python:verify_plan_marshall', 5000, 6280, _HINT_ORCHESTRATOR),
        # unmeasured variant — ``persisted_seconds=None`` seeds NOTHING, so the
        # third token is exercised. Without this row the newest of the three
        # pinned public tokens would ship with no exact-match coverage at all,
        # while the parametrisation still LOOKED like a full sweep.
        (_MAVEN_TEST_EXECUTABLE, _MAVEN_TEST_COMMAND_KEY, None, 330, _HINT_UNMEASURED),
        (_PYPROJECT_VERIFY_EXECUTABLE, 'python:verify_plan_marshall', None, 360, _HINT_UNMEASURED),
    ],
)
def test_cmd_resolve_hint_pins_recognition_token(
    isolated_run_config, executable, command_key, persisted_seconds, expected_bash_timeout, expected_hint
):
    """Hint string is a pinned recognition token, NOT human prose.

    Asserts exact-match equality on the hint string for every state this
    integration path reaches (window-overflow, ceiling-overflow, unmeasured),
    so a future refactor that re-words any template (e.g., adds a period,
    changes capitalisation) trips this guard. Covering every state is
    load-bearing: a parametrisation in which every row renders the same phrase
    pins only one template. The per_task template's exact-match guard lives
    with the at-the-window unit case in ``test_consumer_ceiling_via_seam.py``,
    since no engine floor stamp reaches it on the Claude target any more.

    The expectations are built from the production ``_HINT_*`` constants, not
    from copied literals. That coupling is the point — before it, six sites
    hardcoded the strings, so a renamed constant would have silently broken the
    resolve-hint contract without failing anything.
    """
    if persisted_seconds is not None:
        _set_persisted_timeout(isolated_run_config, command_key, persisted_seconds)

    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'verify', executable)

        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir)
        result = cmd_resolve(args)

    assert result['bash_timeout_seconds'] == expected_bash_timeout
    assert result['hint'] == expected_hint


# =============================================================================
# Case (f): Cache-tree layout — augmentation survives the versioned plugin-cache
#           shape.
# =============================================================================


# Build skills whose ``scripts/`` directories ``cmd_resolve``'s augmentation
# path imports from. ``_load_build_config`` loads ``build-pyproject``'s
# ``_CONFIG``; ``_lookup_bash_timeout`` then imports ``compute_command_key``
# and the timeout helpers from ``script-shared`` (the ``build`` subtree) and
# ``manage-run-config``. The cache-tree fixture mirrors each of these under a
# versioned root so the live resolve path is forced through
# ``resolve_bundle_path``'s versioned branch.
_CACHE_TREE_SKILL_SUBPATHS: tuple[str, ...] = (
    'skills/manage-architecture/scripts',
    'skills/build-pyproject/scripts',
    'skills/script-shared/scripts',
    'skills/manage-run-config/scripts',
)


def _build_cache_tree(base: Path, version: str = '0.1-BETA') -> Path:
    """Materialise a versioned plugin-cache layout of the real build skills.

    Copies each skill's ``scripts/`` directory from the live marketplace
    source into ``<base>/plan-marshall/<version>/skills/<skill>/scripts`` —
    the installed-plugin-cache shape, whose depth differs from the
    marketplace-source shape a ``parents[N]`` index anchor assumes.

    Returns the bundles-root anchor (``<base>``) suitable for assignment to
    ``_cmd_client._MARKETPLACE_BUNDLES_DIR``: ``resolve_bundle_path(base,
    'plan-marshall', subpath)`` walks ``base/plan-marshall/<version>/subpath``.
    """
    versioned_root = base / 'plan-marshall' / version
    for subpath in _CACHE_TREE_SKILL_SUBPATHS:
        skill_scripts_src = get_scripts_dir('plan-marshall', subpath.split('/')[1])
        dest = versioned_root / subpath
        shutil.copytree(skill_scripts_src, dest, ignore=shutil.ignore_patterns('__pycache__'))
    return base


def test_cmd_resolve_cache_tree_layout_emits_augmentation(isolated_run_config, monkeypatch):
    """Augmentation fields survive the versioned plugin-cache layout.

    Builds the versioned ``<base>/plan-marshall/<version>/skills/...`` cache
    tree, repoints ``_cmd_client._MARKETPLACE_BUNDLES_DIR`` at it, and runs
    ``cmd_resolve`` for a Bucket B ``verify`` command. With a persisted
    timeout above the ceiling, all four augmentation fields MUST be present
    and carry the orchestrator-tier values.

    A ``parents[4]`` anchor resolves the build-config module path to a
    non-existent directory under this layout, so ``_load_build_config`` returns
    ``None`` and the four fields are dropped SILENTLY — no error, just a
    legacy-shaped result, and precisely where the product is installed rather
    than run from source. ``resolve_bundle_path`` reroutes through the
    ``<version>`` subdir instead, which is what keeps the fields emitted.
    """
    _set_persisted_timeout(isolated_run_config, 'python:verify_plan_marshall', 800)

    original_path = list(sys.path)
    original_modules = dict(sys.modules)

    try:
        with tempfile.TemporaryDirectory() as cache_dir:
            cache_base = _build_cache_tree(Path(cache_dir))
            # Repoint the bundles-root anchor at the versioned cache tree. This is
            # the value index arithmetic mis-resolves; resolve_bundle_path()
            # must find the build-config module under the <version> subdir.
            monkeypatch.setattr(_cmd_client, '_MARKETPLACE_BUNDLES_DIR', cache_base)

            with tempfile.TemporaryDirectory() as project_dir:
                _seed_single_module(project_dir, 'verify', _PYPROJECT_VERIFY_EXECUTABLE)

                args = _variant(_RESOLVE_ARGS, project_dir=project_dir)
                result = cmd_resolve(args)
    finally:
        sys.path[:] = original_path
        sys.modules.clear()
        sys.modules.update(original_modules)

    assert result['status'] == 'success'
    assert result['executable'] == _PYPROJECT_VERIFY_EXECUTABLE
    # The four augmentation fields MUST survive the cache-tree resolution.
    assert result['bash_timeout_seconds'] == 1030
    assert result['exceeds_bash_ceiling'] is True
    assert result['execution_tier'] == 'orchestrator'
    assert result['hint'] == _HINT_ORCHESTRATOR


# =============================================================================
# Case (i): the top-level --plan-id attributes a resolved build executable
# =============================================================================

_PLAN = 'attributed-plan'

#: ``_PYPROJECT_VERIFY_EXECUTABLE`` with the plan id inserted directly after
#: ``run``; every other character, the double quotes included, is unchanged.
_PYPROJECT_VERIFY_ATTRIBUTED = (
    'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
    f'run --plan-id {_PLAN} --command-args "verify plan-marshall"'
)

#: Build executables that already route themselves; attribution must not touch them.
_ALREADY_ROUTED_EXECUTABLES = [
    'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
    'run --plan-id other-plan --command-args "verify plan-marshall"',
    'python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build '
    'run --project-dir /elsewhere --command-args "verify plan-marshall"',
]


def _resolve_seeded(executable: str, command: str = 'verify', **overrides: Any) -> dict[str, Any]:
    """Resolve ``command`` against a single module exposing ``executable``."""
    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, command, executable)
        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir, resolve_command=command, **overrides)
        result: dict[str, Any] = cmd_resolve(args)
    return result


def test_top_level_plan_id_makes_a_build_executable_carry_it(isolated_run_config):
    """A real plan id is inserted as ``run --plan-id {plan}`` and nothing else moves."""
    result = _resolve_seeded(_PYPROJECT_VERIFY_EXECUTABLE, plan_id=_PLAN)

    assert result['status'] == 'success'
    assert f'run --plan-id {_PLAN} ' in result['executable']
    assert result['executable'] == _PYPROJECT_VERIFY_ATTRIBUTED
    # The tier augmentation still keys on the unattributed command args.
    assert result['bash_timeout_seconds'] == 360


_EXECUTOR = 'python3 .plan/execute-script.py'
_NOTATION = 'plan-marshall:build-pyproject:pyproject_build'

#: ``(resolved executable, the same string with the flag after the parsed run token)``.
_ATTRIBUTION_SHAPES = [
    (
        f'{_EXECUTOR} "{_NOTATION}" run --command-args "{_NOTATION} run verify"',
        f'{_EXECUTOR} "{_NOTATION}" run --plan-id {_PLAN} --command-args "{_NOTATION} run verify"',
    ),
    (
        f'{_EXECUTOR} {_NOTATION} "run" --command-args "verify plan-marshall"',
        f'{_EXECUTOR} {_NOTATION} "run" --plan-id {_PLAN} --command-args "verify plan-marshall"',
    ),
    (
        f'{_PYPROJECT_VERIFY_EXECUTABLE} && other',
        f'{_PYPROJECT_VERIFY_ATTRIBUTED} && other',
    ),
]

_ATTRIBUTION_SHAPE_IDS = ['quoted-notation-repeated-in-command-args', 'quoted-run', 'trailing-shell-operator']


@pytest.mark.parametrize('executable,expected', _ATTRIBUTION_SHAPES, ids=_ATTRIBUTION_SHAPE_IDS)
def test_plan_id_lands_after_the_parsed_run_token_and_no_other_character_moves(
    isolated_run_config, executable, expected
):
    result = _resolve_seeded(executable, plan_id=_PLAN)

    assert result['executable'] == expected


@pytest.mark.parametrize('plan_id', [None, NO_PLAN_SENTINEL], ids=['no-plan-id', 'no-plan-sentinel'])
def test_executable_is_unchanged_without_a_real_plan_id(isolated_run_config, plan_id):
    result = _resolve_seeded(_PYPROJECT_VERIFY_EXECUTABLE, plan_id=plan_id)

    assert result['executable'] == _PYPROJECT_VERIFY_EXECUTABLE


def test_namespace_without_a_plan_id_attribute_leaves_the_executable_unchanged(isolated_run_config):
    """A caller that hands ``cmd_resolve`` a namespace with no ``plan_id`` gets no attribution."""
    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'verify', _PYPROJECT_VERIFY_EXECUTABLE)
        args = _variant(_RESOLVE_ARGS, project_dir=tmpdir)
        del args.plan_id

        result = cmd_resolve(args)

    assert result['executable'] == _PYPROJECT_VERIFY_EXECUTABLE


def test_plan_id_does_not_attribute_a_non_build_executable(isolated_run_config):
    result = _resolve_seeded(_BUCKET_A_MANAGE_EXECUTABLE, command='status', plan_id=_PLAN)

    assert result['executable'] == _BUCKET_A_MANAGE_EXECUTABLE


@pytest.mark.parametrize(
    'executable', _ALREADY_ROUTED_EXECUTABLES, ids=['already-carries-plan-id', 'already-carries-project-dir']
)
def test_plan_id_does_not_override_an_existing_routing_flag(isolated_run_config, executable):
    result = _resolve_seeded(executable, plan_id=_PLAN)

    assert result['executable'] == executable


def test_plan_id_outside_the_plan_id_grammar_is_refused(isolated_run_config):
    """A malformed id never enters a command string: the result is an error, with no executable."""
    malformed = 'not a plan; rm -rf'

    result = _resolve_seeded(_PYPROJECT_VERIFY_EXECUTABLE, plan_id=malformed)

    assert result['status'] == 'error'
    assert result['error'] == 'invalid_plan_id'
    assert result['plan_id'] == malformed
    assert 'executable' not in result


def test_real_parser_delivers_the_top_level_plan_id_to_cmd_resolve(isolated_run_config):
    """``architecture --plan-id {plan} resolve ...`` reaches the handler with the id."""
    parsed = parse_ns(
        _ARCH_BUNDLE,
        _ARCH_SKILL,
        _ARCH_SCRIPT,
        '--plan-id',
        _PLAN,
        'resolve',
        '--command',
        'verify',
        register=False,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_single_module(tmpdir, 'verify', _PYPROJECT_VERIFY_EXECUTABLE)
        result = cmd_resolve(_variant(parsed, project_dir=tmpdir))

    assert parsed.plan_id == _PLAN
    assert result['executable'] == _PYPROJECT_VERIFY_ATTRIBUTED


def test_plan_id_after_the_resolve_verb_is_rejected_as_a_misplaced_router_flag(capsys):
    """``resolve`` declares no ``--plan-id`` of its own, so the after-verb form stays an error."""
    with pytest.raises(SystemExit) as excinfo:
        parse_ns(
            _ARCH_BUNDLE,
            _ARCH_SKILL,
            _ARCH_SCRIPT,
            'resolve',
            '--command',
            'verify',
            '--plan-id',
            _PLAN,
            register=False,
        )

    payload = parse_toon(capsys.readouterr().out)
    assert excinfo.value.code == 2
    assert payload['error'] == 'misplaced_router_flag'
    assert payload['flags'] == ['--plan-id']


# =============================================================================
# Case (g): --module default resolves to the real root module
# =============================================================================


def _seed_multi_module(tmpdir: str) -> None:
    """Seed a root module (paths.module='.') plus a nested child module."""
    modules = {
        'root-mod': {
            'name': 'root-mod',
            'build_systems': ['maven'],
            'paths': {'module': '.'},
            'metadata': {'packaging': 'pom'},
            'stats': {},
            'commands': {
                'verify': 'mvn verify',
                'compile': 'mvn compile',
            },
        },
        'child-mod': {
            'name': 'child-mod',
            'build_systems': ['maven'],
            'paths': {'module': 'child-mod'},
            'metadata': {'packaging': 'jar'},
            'stats': {'source_files': 3, 'test_files': 2},
            'commands': {
                'verify': 'mvn verify -pl child-mod',
                'compile': 'mvn compile -pl child-mod',
                'test-compile': 'mvn test-compile -pl child-mod',
                'module-tests': 'mvn test -pl child-mod',
                # quality-gate present but == verify base: profile MIGHT override.
                'quality-gate': 'mvn verify -pl child-mod',
            },
        },
    }
    _seed_project(tmpdir, modules)


def test_resolve_default_alias_resolves_to_root_module():
    """``--module default`` resolves to the real root module (paths.module='.')."""
    _architecture_core.invalidate_crawl_cache()
    _cmd_client._ENRICH_CACHE.clear()
    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_multi_module(tmpdir)
        try:
            result = resolve_command('verify', 'default', tmpdir)
        finally:
            _architecture_core.invalidate_crawl_cache(tmpdir)

    assert result['module'] == 'root-mod'
    assert result['command'] == 'verify'


# =============================================================================
# Case (h): profile-canonical request triggers at most one lazy enrich;
#           plain build verbs trigger ZERO _get_maven_metadata calls.
# =============================================================================


def test_resolve_coverage_triggers_at_most_one_enrich(monkeypatch):
    """A ``coverage`` request (absent from cheap map) lazily enriches ONE module."""
    _architecture_core.invalidate_crawl_cache()
    _cmd_client._ENRICH_CACHE.clear()

    enrich_calls = []

    def _spy_enrich(module_path, project_root):
        enrich_calls.append((module_path, project_root))
        # Return a coverage profile so the rebuilt command map carries coverage.
        return {
            'artifact_id': 'child-mod',
            'group_id': 'com.example',
            'packaging': 'jar',
            'profiles': [{'id': 'jacoco', 'canonical': 'coverage'}],
            'dependencies': [],
        }

    monkeypatch.setattr(_registered_maven_cmd_discover(), 'enrich_maven_module', _spy_enrich)

    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_multi_module(tmpdir)
        try:
            result = resolve_command('coverage', 'child-mod', tmpdir)
        finally:
            _architecture_core.invalidate_crawl_cache(tmpdir)
            _cmd_client._ENRICH_CACHE.clear()

    assert result['command'] == 'coverage'
    # The enriched coverage canonical maps to the jacoco profile invocation.
    assert '-Pjacoco' in result['executable']
    assert len(enrich_calls) <= 1, f'coverage must enrich at most once, got {len(enrich_calls)}'
    assert len(enrich_calls) == 1


@pytest.mark.parametrize('verb', ['compile', 'verify', 'module-tests'])
def test_resolve_plain_verbs_trigger_zero_enrich(monkeypatch, verb):
    """``compile`` / ``verify`` / ``test`` (module-tests) NEVER enrich."""
    _architecture_core.invalidate_crawl_cache()
    _cmd_client._ENRICH_CACHE.clear()

    metadata_calls = []
    enrich_calls = []

    def _spy_metadata(module_path, project_root):
        metadata_calls.append((module_path, project_root))
        return None

    def _spy_enrich(module_path, project_root):
        enrich_calls.append((module_path, project_root))
        return None

    monkeypatch.setattr(_registered_maven_cmd_discover(), '_get_maven_metadata', _spy_metadata)
    monkeypatch.setattr(_registered_maven_cmd_discover(), 'enrich_maven_module', _spy_enrich)

    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_multi_module(tmpdir)
        try:
            resolve_command(verb, 'child-mod', tmpdir)
        finally:
            _architecture_core.invalidate_crawl_cache(tmpdir)
            _cmd_client._ENRICH_CACHE.clear()

    assert metadata_calls == [], 'plain build verbs must not call _get_maven_metadata'
    assert enrich_calls == [], 'plain build verbs must not call enrich_maven_module'


# =============================================================================
# Case (j): the profile-enrich overlay keeps the package-phase test ladder of a
#           module whose persisted metadata names a reactor test artifact.
# =============================================================================

_MAVEN_RUN = 'python3 .plan/execute-script.py plan-marshall:build-maven:maven run --command-args'


def _discovered_maven_derived(module_name: str, reactor_test_artifacts: list[str] | None) -> dict[str, Any]:
    """A derived Maven module whose cheap command map is the one discovery emits.

    ``reactor_test_artifacts`` lands in ``metadata`` exactly as discovery
    persists it — present only when the module consumes a reactor test artifact.
    """
    metadata: dict[str, Any] = {'artifact_id': module_name, 'group_id': 'probe', 'packaging': 'jar'}
    if reactor_test_artifacts:
        metadata['reactor_test_artifacts'] = reactor_test_artifacts
    commands = _maven_cmd_discover._build_commands(
        module_name=module_name,
        packaging='jar',
        has_sources=True,
        has_tests=True,
        profiles=[],
        relative_path=module_name,
        consumes_reactor_test_artifact=bool(reactor_test_artifacts),
    )
    return {
        'name': module_name,
        'build_systems': ['maven'],
        'paths': {'module': module_name},
        'metadata': metadata,
        'stats': {'source_files': 2, 'test_files': 1},
        'commands': commands,
    }


def _enrich_overlay(monkeypatch, derived: dict[str, Any]) -> dict[str, Any]:
    """Run the profile-enrich overlay for ``derived`` with Maven-resolved profiles present."""

    def _spy_enrich(module_path, project_root):
        return {
            'artifact_id': derived['name'],
            'group_id': 'probe',
            'packaging': 'jar',
            'profiles': [{'id': 'jacoco', 'canonical': 'coverage'}],
            'dependencies': [],
        }

    monkeypatch.setattr(_registered_maven_cmd_discover(), 'enrich_maven_module', _spy_enrich)
    # The overlay lives in the query submodule the facade loaded; reach it through
    # sys.modules so the call shares the facade's _ENRICH_CACHE.
    enrich_module_commands = sys.modules['_cmd_client_query']._enrich_module_commands
    _cmd_client._ENRICH_CACHE.clear()
    with tempfile.TemporaryDirectory() as tmpdir:
        try:
            merged: dict[str, Any] = enrich_module_commands(derived['name'], derived, tmpdir)
        finally:
            _cmd_client._ENRICH_CACHE.clear()
    return merged


def test_enrich_overlay_keeps_package_ladder_for_reactor_test_artifact_consumer(monkeypatch):
    """The rebuilt map keeps package-phase module-tests / test-compile for a consumer."""
    derived = _discovered_maven_derived('consumer', ['probe:producer:generators'])

    merged = _enrich_overlay(monkeypatch, derived)

    assert merged['module-tests'] == f'{_MAVEN_RUN} "package -pl consumer -am" --canonical module-tests'
    assert merged['test-compile'] == f'{_MAVEN_RUN} "package -pl consumer -am -DskipTests" --canonical test-compile'
    # The overlay still contributes the Maven-resolved profile canonical.
    assert '-Pjacoco' in merged['coverage']


def test_enrich_overlay_keeps_test_ladder_without_reactor_test_artifact(monkeypatch):
    """The rebuilt map keeps the test-phase ladder for a module with no reactor test artifact."""
    derived = _discovered_maven_derived('producer', None)

    merged = _enrich_overlay(monkeypatch, derived)

    assert merged['module-tests'] == f'{_MAVEN_RUN} "test -pl producer -am" --canonical module-tests'
    assert merged['test-compile'] == f'{_MAVEN_RUN} "test-compile -pl producer -am" --canonical test-compile'
    assert '-Pjacoco' in merged['coverage']


# =============================================================================
# Case (k): quality-gate enrichment compares commands without the canonical suffix
# =============================================================================

_QG_VERIFY_EXECUTABLE = f'{_MAVEN_RUN} "verify -pl child-mod -am" --canonical verify'
_QG_PLAIN_EXECUTABLE = f'{_MAVEN_RUN} "verify -pl child-mod -am" --canonical quality-gate'
_QG_PROFILE_EXECUTABLE = f'{_MAVEN_RUN} "verify -Pparentgate -pl child-mod -am" --canonical quality-gate'
_QG_OTHER_MODULE_VERIFY_EXECUTABLE = f'{_MAVEN_RUN} "verify -pl other-mod -am" --canonical verify'


def _seed_quality_gate_module(tmpdir: str, commands: dict[str, Any]) -> None:
    """Seed root-mod plus child-mod carrying exactly ``commands`` for child-mod."""
    modules = {
        'root-mod': {
            'name': 'root-mod',
            'build_systems': ['maven'],
            'paths': {'module': '.'},
            'metadata': {'packaging': 'pom'},
            'stats': {},
            'commands': {'verify': 'mvn verify'},
        },
        'child-mod': {
            'name': 'child-mod',
            'build_systems': ['maven'],
            'paths': {'module': 'child-mod'},
            'metadata': {'packaging': 'jar'},
            'stats': {'source_files': 3, 'test_files': 2},
            'commands': commands,
        },
    }
    _seed_project(tmpdir, modules)


def _resolve_quality_gate(monkeypatch, commands: dict[str, Any]) -> tuple[dict[str, Any], list[Any]]:
    """Resolve ``quality-gate`` for child-mod over ``commands``, recording enrich calls."""
    enrich_calls: list[Any] = []

    def _spy_enrich(module_path, project_root):
        enrich_calls.append((module_path, project_root))
        return {
            'artifact_id': 'child-mod',
            'group_id': 'com.example',
            'packaging': 'jar',
            'profiles': [{'id': 'parentgate', 'canonical': 'quality-gate', 'mutating': True}],
            'dependencies': [],
        }

    monkeypatch.setattr(_registered_maven_cmd_discover(), 'enrich_maven_module', _spy_enrich)
    _architecture_core.invalidate_crawl_cache()
    _cmd_client._ENRICH_CACHE.clear()
    with tempfile.TemporaryDirectory() as tmpdir:
        _seed_quality_gate_module(tmpdir, commands)
        try:
            result = resolve_command('quality-gate', 'child-mod', tmpdir)
        finally:
            _architecture_core.invalidate_crawl_cache(tmpdir)
            _cmd_client._ENRICH_CACHE.clear()
    return result, enrich_calls


def test_quality_gate_differing_only_by_canonical_suffix_is_enriched(monkeypatch):
    """A suffix-only difference still enriches, surfacing the parent-pom profile.

    The cheap map carries ``quality-gate`` and ``verify`` with identical
    arguments and different ``--canonical`` suffixes — the shape the builder
    emits for a module whose profile only a parent pom declares. Resolving
    ``quality-gate`` enriches once, and the resolved executable, resolution
    level and mutating marker are the enriched profile's.
    """
    result, enrich_calls = _resolve_quality_gate(
        monkeypatch, {'verify': _QG_VERIFY_EXECUTABLE, 'quality-gate': _QG_PLAIN_EXECUTABLE}
    )

    assert len(enrich_calls) == 1
    assert '-Pparentgate' in result['executable']
    assert result['executable'].endswith('--canonical quality-gate')
    assert result['resolution_level'] == 'module'
    assert result['mutating'] is True


def test_quality_gate_already_carrying_a_profile_is_not_re_enriched(monkeypatch):
    """A ``quality-gate`` whose arguments differ from ``verify`` by a profile is left alone.

    Matched control for the suffix-only case: the one variable is the
    arguments. The gate already carries ``-Pparentgate``, so no enrich runs
    and the resolved executable is the cheap map's own string.
    """
    result, enrich_calls = _resolve_quality_gate(
        monkeypatch, {'verify': _QG_VERIFY_EXECUTABLE, 'quality-gate': _QG_PROFILE_EXECUTABLE}
    )

    assert enrich_calls == []
    assert result['executable'] == _QG_PROFILE_EXECUTABLE
    assert result['resolution_level'] == 'module'
    assert 'mutating' not in result


def test_quality_gate_with_a_differently_restricted_verify_is_not_enriched(monkeypatch):
    """A ``verify`` carrying a different module restriction never triggers enrichment."""
    result, enrich_calls = _resolve_quality_gate(
        monkeypatch, {'verify': _QG_OTHER_MODULE_VERIFY_EXECUTABLE, 'quality-gate': _QG_PLAIN_EXECUTABLE}
    )

    assert enrich_calls == []
    assert result['executable'] == _QG_PLAIN_EXECUTABLE


def test_needs_profile_enrichment_edges():
    """Absent ``quality-gate`` and every plain verb never warrant enrichment; suffix-only does."""
    needs = sys.modules['_cmd_client_query']._needs_profile_enrichment
    plain = {'verify': _QG_VERIFY_EXECUTABLE, 'quality-gate': _QG_PLAIN_EXECUTABLE}

    assert needs('quality-gate', {'verify': _QG_VERIFY_EXECUTABLE}) is False
    assert needs('quality-gate', plain) is True
    assert needs('quality-gate', {'verify': _QG_VERIFY_EXECUTABLE, 'quality-gate': _QG_PROFILE_EXECUTABLE}) is False
    assert (
        needs('quality-gate', {'verify': _QG_OTHER_MODULE_VERIFY_EXECUTABLE, 'quality-gate': _QG_PLAIN_EXECUTABLE})
        is False
    )
    for verb in ('compile', 'verify', 'test', 'package', 'clean', 'install'):
        assert needs(verb, plain) is False
