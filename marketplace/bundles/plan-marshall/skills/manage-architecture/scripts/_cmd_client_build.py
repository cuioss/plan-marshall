#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Build-executable classification and execution-tier augmentation.

Extracted verbatim from ``_cmd_client``; the facade re-exports every public
name here so ``_cmd_client.<name>`` continues to resolve. Covers Bucket B
build-notation detection, build-skill ``_CONFIG`` loading, adaptive
bash-timeout lookup, and the four-field execution-tier augmentation consumed
by ``cmd_resolve`` / the deriver.
"""

import importlib.util
import shlex
from pathlib import Path
from typing import Any

from marketplace_bundles import (
    resolve_bundle_path,
    resolve_bundles_root,
)
from platform_runtime import _runtime_for_target
from toon_parser import parse_toon

# =============================================================================
# Build-executable classification (for resolve TOON augmentation)
# =============================================================================
#
# When ``cmd_resolve`` returns the executable for a build command (e.g., the
# ``verify`` command on a Python module resolves to
# ``python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build
# run --command-args "verify plan-marshall"``), the resolve TOON is augmented
# with four additional fields so the calling LLM can apply the correct Bash
# timeout and routing:
#
# * ``bash_timeout_seconds`` (int) — the recommended Bash-tool timeout in
#   seconds, computed as ``max(timeout_get(key, DEFAULT_BUILD_TIMEOUT),
#   config.min_timeout) + OUTER_TIMEOUT_BUFFER``. The ``config.min_timeout``
#   clamp is the engine's own declared outer floor (``MAVEN_OUTER_FLOOR_SECONDS``
#   / ``GRADLE_OUTER_FLOOR_SECONDS`` / ``NPM_OUTER_FLOOR_SECONDS`` = 300,
#   ``PYTEST_OUTER_FLOOR_SECONDS`` = 330), and it is the SAME arithmetic
#   ``execute_direct_base`` enforces at build time — so the stamp can never
#   report a bound below what the real run will measure against.
# * ``exceeds_bash_ceiling`` (bool) —
#   ``measured AND bash_timeout_seconds > HARNESS_BASH_CEILING_SECONDS``. It
#   answers "is a MEASURED stamped bound passable on a Bash call?", not "which
#   tier runs this command". Gating it on ``measured`` is what keeps it from
#   claiming a ceiling overflow on a stamp nobody has observed: an unmeasured
#   command's stamp is a floor plus a buffer, and a floor above the ceiling says
#   nothing about this command's own duration.
# * ``execution_tier`` — driven by the MEASUREMENT, not by the floor, and
#   sized against the FOREGROUND WINDOW, not the ceiling: ``"per_task"`` only
#   when the command's run-config key has actually been measured AND the stamp
#   is at or under the window the seam states; ``"orchestrator"`` otherwise.
#   A stamp above the window would leave the synchronous path mid-call (the
#   host backgrounds it), so it is orchestrator-tier from the start even when
#   it sits below the ceiling — ``exceeds_bash_ceiling`` keeps its ceiling
#   meaning and stays ``False`` there. An UNMEASURED command (no timeout on
#   record) therefore fails closed to ``"orchestrator"`` for all four engines,
#   so a slow first run is never made runnable in-leaf before any measurement
#   exists; and a window the seam cannot establish (``None``) fails closed the
#   same way — an unknown window is never assumed equal to the ceiling. Those
#   fail-closed branches are where the tier and ``exceeds_bash_ceiling``
#   decouple: the tier is ``"orchestrator"`` while ``exceeds_bash_ceiling``
#   is ``False``.
# * ``hint`` — short pinned recognition phrase for the LLM, selected so every
#   reachable state carries an accurate string:
#     - measured and above the ceiling, orchestrator ->
#       ``"Exceeds Bash ceiling; orchestrator-tier only"`` (``_HINT_ORCHESTRATOR``)
#     - measured, above the window but not the ceiling, orchestrator ->
#       ``"Exceeds foreground window; orchestrator-tier only"``
#       (``_HINT_EXCEEDS_FOREGROUND_WINDOW``)
#     - measured, within the window, per_task ->
#       ``"Bash timeout=<seconds*1000>ms"`` (``_HINT_PER_TASK_TEMPLATE``)
#     - unmeasured (whatever its floor-driven stamp), orchestrator ->
#       ``"Unmeasured; orchestrator-tier until first measurement"``
#       (``_HINT_UNMEASURED``)
#     - measured but the seam states no window, orchestrator ->
#       ``"Foreground window unknown; orchestrator-tier until established"``
#       (``_HINT_UNKNOWN_WINDOW``)
#
# Non-build executables (Bucket A ``manage-*`` notations, raw shell invocations
# like ``./pw`` or ``grep``, etc.) cause classification to return ``None``;
# the four fields are omitted from the result and consumers fall back to
# today's behaviour. The threshold is computed from real measurements —
# nothing in this module hard-codes a list of "long-running" commands.

# Build-skill notations recognised as Bucket B build executables. The value
# is the ``tool_name`` configured on the corresponding skill's
# ``ExecuteConfig`` instance (``maven``, ``gradle``, ``npm``, ``python``);
# the same string forms the prefix of every key persisted by ``timeout_set``
# (e.g. ``python:verify_plan_marshall``).
_BUILD_NOTATIONS: dict[str, str] = {
    'plan-marshall:build-maven:maven': 'maven',
    'plan-marshall:build-gradle:gradle': 'gradle',
    'plan-marshall:build-npm:npm': 'npm',
    'plan-marshall:build-pyproject:pyproject_build': 'python',
}

# The host platform's per-call Bash ceiling AND foreground window are resolved
# once through the platform-runtime seam (``harness bash-timeout-ceiling``) and
# bound here as ``HARNESS_BASH_CEILING_SECONDS`` /
# ``HARNESS_FOREGROUND_WINDOW_SECONDS``, so both can differ per active target.
# Anything above the window cannot stay on the synchronous path of a
# sub-agent's Bash call — the host moves it to the background — so the manifest
# composer routes such commands to phase_5.verification_steps (orchestrator
# tier) instead of emitting them as per-task verification.


def _resolve_harness_bounds() -> tuple[int | None, int | None]:
    """Resolve (ceiling, foreground window) via the runtime seam, once looked up.

    Both values come from the one seam read so the pair can never mix two
    targets. A ``no-op``, ``error``, or otherwise non-success read establishes
    neither value: the ceiling is ``None`` ("never exceeded") and the window
    is ``None`` ("unknown", which fails the tier closed). A window the seam
    states above its own ceiling is likewise unreadable (``None``) — the seam
    refuses that pair itself, and a stub stating it gets the fail-closed
    reading rather than a window no call can pass.
    """
    try:
        parsed = parse_toon(_runtime_for_target().harness_bash_timeout_ceiling())
        if parsed.get('status') != 'success':
            return None, None
        ceiling_raw = parsed.get('ceiling_seconds')
        ceiling = int(ceiling_raw) if ceiling_raw is not None else None
        window_raw = parsed.get('foreground_window_seconds')
        window = int(window_raw) if window_raw is not None else None
    except Exception:
        # A seam that cannot even be consulted (an unregistered target raises
        # in ``_runtime_for_target``), or one stating unparseable bounds,
        # establishes neither bound — the same fail-closed reading as a
        # non-success TOON, never a crash here.
        return None, None
    if ceiling is not None and window is not None and window > ceiling:
        window = None
    return ceiling, window


#: The active target's ceiling; ``None`` means the target imposes none (or the
#: seam could not be read).
HARNESS_BASH_CEILING_SECONDS: int | None
#: The active target's foreground window; ``None`` means it could not be
#: established, so the execution tier fails closed to orchestrator.
HARNESS_FOREGROUND_WINDOW_SECONDS: int | None
HARNESS_BASH_CEILING_SECONDS, HARNESS_FOREGROUND_WINDOW_SECONDS = _resolve_harness_bounds()

# Pinned recognition phrases — the numeric value the LLM needs is in
# ``bash_timeout_seconds``; the hint is a recognition token, not human prose.
_HINT_PER_TASK_TEMPLATE: str = 'Bash timeout={ms}ms'
_HINT_ORCHESTRATOR: str = 'Exceeds Bash ceiling; orchestrator-tier only'
_HINT_EXCEEDS_FOREGROUND_WINDOW: str = 'Exceeds foreground window; orchestrator-tier only'
_HINT_UNMEASURED: str = 'Unmeasured; orchestrator-tier until first measurement'
_HINT_UNKNOWN_WINDOW: str = 'Foreground window unknown; orchestrator-tier until established'

# Marketplace bundle root, used to locate each build skill's ``_*_execute.py``
# module for ``_CONFIG`` import. Resolved via the validated bundles-root
# helper (identity walking, no index arithmetic) so the lookup honours
# version-pinned plugin-cache and worktree layouts.
_MARKETPLACE_BUNDLES_DIR: Path = resolve_bundles_root(Path(__file__))

# Build skills directory layout: each build skill stores its ``_CONFIG``
# (the ExecuteConfig instance) in a module named ``_{skill}_execute.py``
# under the skill's ``scripts/`` directory. Map tool_name to its module path
# components so ``_load_build_config`` can resolve the file deterministically.
_BUILD_CONFIG_LOCATIONS: dict[str, tuple[str, str]] = {
    # tool_name: (skill_dir_name, execute_module_filename)
    'maven': ('build-maven', '_maven_execute.py'),
    'gradle': ('build-gradle', '_gradle_execute.py'),
    'npm': ('build-npm', '_npm_execute.py'),
    'python': ('build-pyproject', '_pyproject_execute.py'),
}


def _parse_build_executable(executable: str) -> tuple[str, str, str] | None:
    """Detect Bucket B build notations in a resolved ``executable`` string.

    A build executable has the canonical shape::

        python3 .plan/execute-script.py {build_notation} run --command-args "{args}"

    where ``{build_notation}`` is one of the four keys in ``_BUILD_NOTATIONS``
    and ``{args}`` is the canonical command-args string the run-config keys
    are persisted against.

    The single parse behind both public readers. It returns
    ``(notation, tool_name, command_args)`` when the executable matches this
    shape — ``notation`` is the token lifted verbatim from the executable,
    ``tool_name`` is the value ``_BUILD_NOTATIONS`` maps it to, and
    ``command_args`` is the literal string passed after ``--command-args``.
    Returns ``None`` for non-build executables (Bucket A ``manage-*``
    notations, raw shell invocations, executables that lack the ``run``
    subcommand, or executables missing ``--command-args``).

    The notation is carried out of the parse rather than recovered afterwards by
    inverting :data:`_BUILD_NOTATIONS`. That inversion is only value-preserving
    while the map's VALUES stay distinct, and nothing enforces that: two wrappers
    for one language would share a ``tool_name`` (the docstring on that map notes
    the value also prefixes every ``timeout_set`` key, which is a reason to share
    it), and the inverse would then silently answer with whichever notation
    happened to be written last.

    Detection is structural: shlex tokenises the executable string so a
    quoted ``--command-args "verify plan-marshall"`` survives intact, and
    the four required tokens (script path, notation, ``run``, ``--command-args``)
    are checked positionally without regex backtracking surprises.
    """
    if not executable:
        return None

    try:
        tokens = shlex.split(executable)
    except ValueError:
        # Malformed quoting — treat as non-build.
        return None

    # Need at least: python3 <script> <notation> run --command-args <args>
    if len(tokens) < 6:
        return None

    # Locate the executor token (allow `python3` / `python` prefix variations).
    script_index: int | None = None
    for i, token in enumerate(tokens):
        if token.endswith('.plan/execute-script.py') or token.endswith('execute-script.py'):
            script_index = i
            break
    if script_index is None:
        return None

    # Notation immediately follows the script path.
    notation_index = script_index + 1
    if notation_index >= len(tokens):
        return None
    notation = tokens[notation_index]
    tool_name = _BUILD_NOTATIONS.get(notation)
    if tool_name is None:
        return None

    # Subcommand must be ``run``.
    sub_index = notation_index + 1
    if sub_index >= len(tokens) or tokens[sub_index] != 'run':
        return None

    # Find ``--command-args`` after the subcommand. Accept both
    # ``--command-args VALUE`` and ``--command-args=VALUE`` shapes.
    command_args: str | None = None
    i = sub_index + 1
    while i < len(tokens):
        tok = tokens[i]
        if tok == '--command-args':
            if i + 1 < len(tokens):
                command_args = tokens[i + 1]
            break
        if tok.startswith('--command-args='):
            command_args = tok[len('--command-args=') :]
            break
        i += 1

    if command_args is None:
        return None

    return notation, tool_name, command_args


def _classify_build_executable(executable: str) -> tuple[str, str] | None:
    """Return ``(tool_name, command_args)`` for a build executable, else ``None``.

    The timeout/tier half of :func:`_parse_build_executable`, whose ``notation``
    the callers here do not need — they key run-config lookups on ``tool_name``.
    """
    parsed = _parse_build_executable(executable)
    if parsed is None:
        return None
    _, tool_name, command_args = parsed
    return tool_name, command_args


def build_notation_for_executable(executable: str) -> str | None:
    """Return the build notation embedded in a resolved ``executable``, or ``None``.

    The notation half of :func:`_parse_build_executable`, for callers comparing
    an executor notation against what a project's architecture actually resolves
    to. The notation comes straight out of the parse, so it is the token the
    executable really carries and not a value recovered by inverting
    :data:`_BUILD_NOTATIONS` — see that function's docstring for why the
    inversion is not equivalent.

    Args:
        executable: A resolved command string from ``architecture resolve``.

    Returns:
        The ``bundle:skill:script`` build notation, or ``None`` when
        ``executable`` is not a build executable in the canonical shape.
    """
    parsed = _parse_build_executable(executable)
    return None if parsed is None else parsed[0]


def _load_build_config(tool_name: str) -> Any | None:
    """Dynamically import the build skill's ``_CONFIG`` for ``tool_name``.

    Returns the ``ExecuteConfig`` instance from the corresponding
    ``_{skill}_execute.py`` module, or ``None`` when the module cannot be
    loaded (missing file, unexpected attribute layout). The loader uses
    ``importlib.util.spec_from_file_location`` so this works regardless of
    how the host process resolved its own ``sys.path``; the build-skill
    modules don't need to be already-imported.

    Caching is deliberately omitted: callers invoke ``cmd_resolve`` once per
    LLM request, and re-importing four small Python modules is cheaper than
    threading a cache through every code path.
    """
    location = _BUILD_CONFIG_LOCATIONS.get(tool_name)
    if location is None:
        return None
    skill_dir, module_filename = location
    module_path = resolve_bundle_path(
        _MARKETPLACE_BUNDLES_DIR, 'plan-marshall', f'skills/{skill_dir}/scripts/{module_filename}'
    )
    if not module_path.is_file():
        return None

    # Each build skill's scripts/ directory contains private helpers
    # (``_build_shared.py``, etc.) that the execute module imports. Augment
    # sys.path with the build skill's scripts dir AND the script-shared
    # bundle so the spec_from_file_location call below resolves siblings.
    import sys  # local import: only when classification reaches this point

    scripts_dir = str(module_path.parent)
    script_shared_dir = str(
        resolve_bundle_path(_MARKETPLACE_BUNDLES_DIR, 'plan-marshall', 'skills/script-shared/scripts/build')
    )
    added_paths: list[str] = []
    for candidate in (scripts_dir, script_shared_dir):
        if candidate not in sys.path:
            sys.path.insert(0, candidate)
            added_paths.append(candidate)

    try:
        spec = importlib.util.spec_from_file_location(f'_arch_build_config_{tool_name}', module_path)
        if spec is None or spec.loader is None:
            return None
        # Use a private module name to avoid colliding with already-loaded
        # ``_pyproject_execute`` etc. — we only need the ``_CONFIG``
        # attribute, not registration in ``sys.modules``.
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return getattr(module, '_CONFIG', None)
    except Exception:
        return None
    finally:
        # Leave sys.path entries in place: each subsequent classifier call
        # re-uses them. Cleanup would be churny and serve no isolation
        # purpose at this layer.
        _ = added_paths


def _lookup_bash_timeout(tool_name: str, command_args: str, project_dir: str) -> tuple[int, bool] | None:
    """Resolve the Bash-tool timeout and measured-ness for a build invocation.

    Performs the round-trip ``compute_command_key`` -> ``timeout_get`` ->
    ``max(..., config.min_timeout)`` -> ``get_bash_timeout`` lookup using the
    same primitives ``cmd_run`` uses at execute time, guaranteeing the
    recommended timeout equals what the next real run will measure against
    (modulo adaptive updates). The ``config.min_timeout`` clamp is the engine's
    own declared outer floor; omitting it is what let the stamp under-report
    the bound relative to what the real run measures against.

    Measured-ness comes from ``timeout_measured`` on the SAME ``command_key``
    already computed here — no second config load, no duplicated key
    derivation. It is a separate signal from the stamp because ``timeout_get``
    cannot express it: that function returns an ``int`` for a measured and an
    unmeasured key alike.

    Returns ``(bash_timeout_seconds, measured)``, or ``None`` when any of
    the required modules cannot be imported (e.g., when the manage-architecture
    skill is loaded in isolation without the build skills present). The
    ``None`` return surfaces as omission of the four fields in
    ``cmd_resolve``; non-build / non-resolvable executables behave as today.
    """
    config = _load_build_config(tool_name)
    if config is None:
        return None

    # Import ``compute_command_key`` and the timeout helpers lazily. Hot path
    # for non-build executables never touches these modules.
    import sys

    # Ensure the script-shared and manage-run-config directories are on
    # sys.path so the lazy imports resolve. ``_load_build_config`` already
    # added the shared build dir; this adds run-config.
    run_config_dir = str(
        resolve_bundle_path(_MARKETPLACE_BUNDLES_DIR, 'plan-marshall', 'skills/manage-run-config/scripts')
    )
    if run_config_dir not in sys.path:
        sys.path.insert(0, run_config_dir)

    try:
        from _build_execute_factory import compute_command_key
        from _build_shared import DEFAULT_BUILD_TIMEOUT, get_bash_timeout
        from run_config import timeout_get, timeout_measured
    except ImportError:
        return None

    try:
        command_key = compute_command_key(config, command_args)
    except Exception:
        return None

    measured = timeout_measured(command_key, project_dir) is not None
    inner_timeout = timeout_get(command_key, DEFAULT_BUILD_TIMEOUT, project_dir)
    # Apply the engine's own declared floor — the SAME clamp
    # ``execute_direct_base`` applies at build time. Without it the stamp can
    # report a bound strictly below what the real run measures against.
    inner_timeout = max(inner_timeout, config.min_timeout)
    return get_bash_timeout(inner_timeout), measured


def _compute_execution_tier_fields(bash_timeout_seconds: int, measured: bool) -> dict[str, Any]:
    """Build the four-field augmentation dict from the stamp and its measured-ness.

    ``measured`` is REQUIRED and deliberately carries no default. A
    behaviour-preserving default would let an existing positional call site keep
    compiling while silently pinning the old floor-driven derivation — the
    argument-count failure IS the guard that forces every caller to state the
    fact explicitly.

    The tier follows the MEASUREMENT and the FOREGROUND WINDOW: ``per_task``
    only when the command has been measured AND the stamp is at or under the
    window the seam states; ``orchestrator`` otherwise — an unmeasured command
    fails closed uniformly across all four engines, a stamp above the window
    is orchestrator-tier from the start, and a window that could not be
    established (``None``) fails closed too, never assumed equal to the
    ceiling. ``exceeds_bash_ceiling`` keeps its ceiling meaning: it is the
    ceiling's own answer about a MEASURED stamp and is false on every
    fail-closed branch above — an unmeasured command has no observed duration
    to compare against the ceiling, and its stamp is a declared floor plus a
    buffer rather than a measurement.

    The hint is selected per reachable state rather than from
    ``exceeds_bash_ceiling`` alone — selecting on that one component leaves a
    window-overflow or an unknown-window state carrying a string that
    contradicts its own tier. Hint strings are pinned recognition tokens
    consumers match on; see module docstring.
    """
    exceeds = (
        measured and HARNESS_BASH_CEILING_SECONDS is not None and bash_timeout_seconds > HARNESS_BASH_CEILING_SECONDS
    )
    exceeds_window = (
        measured
        and HARNESS_FOREGROUND_WINDOW_SECONDS is not None
        and bash_timeout_seconds > HARNESS_FOREGROUND_WINDOW_SECONDS
    )
    tier = (
        'per_task'
        if (
            measured
            and HARNESS_FOREGROUND_WINDOW_SECONDS is not None
            and not exceeds_window
            and not exceeds
        )
        else 'orchestrator'
    )
    if exceeds:
        hint = _HINT_ORCHESTRATOR
    elif exceeds_window:
        hint = _HINT_EXCEEDS_FOREGROUND_WINDOW
    elif tier == 'per_task':
        hint = _HINT_PER_TASK_TEMPLATE.format(ms=bash_timeout_seconds * 1000)
    elif not measured:
        hint = _HINT_UNMEASURED
    else:
        hint = _HINT_UNKNOWN_WINDOW
    return {
        'bash_timeout_seconds': bash_timeout_seconds,
        'exceeds_bash_ceiling': exceeds,
        'execution_tier': tier,
        'hint': hint,
    }


# =============================================================================
# Narrow-unit bound (resolve --narrow-unit)
# =============================================================================
#
# A narrow unit is a ``module-tests`` target narrower than its module - one test
# directory, or one test file. Its run-config key is its own, so a unit that has
# never run is UNMEASURED, and the derivation above would fail it closed to the
# orchestrator tier. That is the wrong answer for a narrow unit: it is a strict
# subset of a module run, so its duration is bounded by what is already known
# about the module, and where nothing is known it is bounded by the engine's own
# floor - the very timeout the run executes under anyway.
#
# The narrow branch therefore applies ONLY to an unmeasured key, and names where
# its bound came from in a fifth field, ``bound_source``:
#
# * ``measured`` - the narrow key itself has been measured. Today's derivation,
#   unchanged; no measured bound is ever replaced.
# * ``module_bound`` - the narrow key is unmeasured, the parent module command
#   is measured and its stamp is within the foreground window. The unit takes
#   the module's stamp: a subset cannot outlast the whole.
# * ``narrow_default`` - the narrow key is unmeasured and the module's stamp is
#   unusable (unmeasured, or beyond the window). The unit takes the stated
#   default: the tool's own outer floor (``config.min_timeout``) plus the outer
#   buffer.
#
# This vocabulary is NOT the run's ``timeout_source`` vocabulary (``explicit`` /
# ``learned`` / ``default`` / ``floor``); that one describes the timeout a build
# actually executed under, this one describes how a stamp was bounded before it
# ran.

BOUND_SOURCE_MEASURED: str = 'measured'
BOUND_SOURCE_MODULE: str = 'module_bound'
BOUND_SOURCE_NARROW_DEFAULT: str = 'narrow_default'


def _narrow_default_stamp(tool_name: str) -> int | None:
    """Return the stated default stamp for an unmeasured narrow unit of ``tool_name``.

    The engine's own outer floor, read from the tool's ``_CONFIG.min_timeout``,
    passed through the same ``get_bash_timeout`` every other stamp goes through.
    Nothing here names a number: the floor has one declaration, in the build
    skill, and this reads it. ``None`` when the build skill or the shared build
    helpers cannot be loaded.
    """
    config = _load_build_config(tool_name)
    if config is None:
        return None
    try:
        from _build_shared import get_bash_timeout
    except ImportError:
        return None
    return get_bash_timeout(config.min_timeout)


def _bounded_tier_fields(bash_timeout_seconds: int, bound_source: str, *, measured: bool) -> dict[str, Any]:
    """Return the tier quartet for a stamp whose bound is known, plus its source.

    A bounded stamp is routed exactly like a measured one - ``per_task`` when it
    is within the foreground window - because the window comparison is the only
    question left once the bound itself is established. ``bound_source`` records
    HOW it was established, so a bound taken from the module or from the default
    never poses as a measurement of the unit.

    ``measured`` says whether the stamp IS a measurement of the unit. A
    ``module_bound`` stamp is the parent module's measurement, so ``measured`` is
    true. A ``narrow_default`` stamp is the tool's declared floor plus a buffer:
    nobody has observed the unit, so ``measured`` is false and the quartet must
    NOT report ``exceeds_bash_ceiling`` true even when that floor-driven stamp
    sits above the harness ceiling - ``exceeds_bash_ceiling`` answers only "was a
    MEASURED bound seen over the ceiling?", and a default above the ceiling says
    nothing about this command's duration. The tier still follows the window:
    a default within it runs ``per_task`` (the floor is the timeout the run
    executes under anyway), and one above it — or a window that could not be
    established — fails closed to ``orchestrator``.
    """
    within_window = _within_foreground_window(bash_timeout_seconds)
    if measured:
        return {**_compute_execution_tier_fields(bash_timeout_seconds, True), 'bound_source': bound_source}
    tier = 'per_task' if within_window else 'orchestrator'
    hint = _HINT_PER_TASK_TEMPLATE.format(ms=bash_timeout_seconds * 1000) if tier == 'per_task' else _HINT_UNMEASURED
    return {
        'bash_timeout_seconds': bash_timeout_seconds,
        # An unmeasured bound never claims a measured ceiling overflow.
        'exceeds_bash_ceiling': False,
        'execution_tier': tier,
        'hint': hint,
        'bound_source': bound_source,
    }


def _within_foreground_window(bash_timeout_seconds: int) -> bool:
    """Whether a stamp stays foreground on a Bash call of the active target.

    An unestablished window (``None``) is within nothing: the fail-closed
    reading, never an assumed pass.
    """
    return HARNESS_FOREGROUND_WINDOW_SECONDS is not None and bash_timeout_seconds <= HARNESS_FOREGROUND_WINDOW_SECONDS


def _compute_narrow_unit_tier_fields(
    tool_name: str,
    narrow_command_args: str,
    parent_command_args: str,
    project_dir: str,
) -> dict[str, Any] | None:
    """Return the five tier fields for a narrow-unit command, or ``None``.

    See the section comment above for the three sources. The parent module
    command is consulted only when the narrow key is unmeasured, so a measured
    unit costs one lookup and is derived exactly as any other measured command.

    Args:
        tool_name: The build tool the executable dispatches.
        narrow_command_args: The command args of the narrow run
            (``module-tests {narrow unit}``).
        parent_command_args: The command args of the module's own command, the
            known parent whose measurement can bound the unit.
        project_dir: The project the run-config keys are read from.

    Returns:
        The quartet plus ``bound_source``, or ``None`` when the lookup modules
        are unavailable - the same "leave the result unaugmented" signal
        ``_lookup_bash_timeout`` gives.
    """
    narrow_lookup = _lookup_bash_timeout(tool_name, narrow_command_args, project_dir)
    if narrow_lookup is None:
        return None
    narrow_stamp, narrow_measured = narrow_lookup
    if narrow_measured:
        return {
            **_compute_execution_tier_fields(narrow_stamp, True),
            'bound_source': BOUND_SOURCE_MEASURED,
        }

    parent_lookup = _lookup_bash_timeout(tool_name, parent_command_args, project_dir)
    if parent_lookup is not None:
        parent_stamp, parent_measured = parent_lookup
        if parent_measured and _within_foreground_window(parent_stamp):
            # The parent module's stamp IS a measurement; the unit inherits it.
            return _bounded_tier_fields(parent_stamp, BOUND_SOURCE_MODULE, measured=True)

    default_stamp = _narrow_default_stamp(tool_name)
    if default_stamp is None:
        return None
    # The stated default is a declared floor, never a measurement of the unit.
    return _bounded_tier_fields(default_stamp, BOUND_SOURCE_NARROW_DEFAULT, measured=False)
