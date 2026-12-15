#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""D4 residual: consumers source the Bash-tool ceiling through the runtime seam.

The per-target Bash-tool timeout ceiling is declared in the platform-runtime
(``harness bash-timeout-ceiling`` op), NOT in
``tools-file-ops/scripts/constants.py``. Two consumers bind a module-level
``HARNESS_BASH_CEILING_SECONDS`` by resolving that op through
``platform_runtime._runtime_for_target`` at import time:

* ``manage-architecture/scripts/_cmd_client_build.py`` — the
  ``exceeds_bash_ceiling`` flag compares a stamped ``bash_timeout_seconds``
  against the bound name (``_compute_execution_tier_fields``).
* ``phase-6-finalize/scripts/ci_complete_precondition.py`` — the CI-wait clamp
  derives ``_MAX_INNER_WAIT_SECONDS`` from the bound name.

Both MUST follow the ACTIVE TARGET: patching ``_runtime_for_target`` to yield
the OpenCode runtime (ceiling 120 s) and re-importing must make each module
observe 120 — not the Claude default 600. These tests would turn red the moment
a consumer hard-codes the number instead of going through the seam.

The op's allowed ``status: no-op`` response (a target enforcing no ceiling) must
also be honoured: the bound name becomes ``None``, no stamp ever exceeds it, and
the CI-wait clamp falls back to its finite bound (never unbounded).
"""

from __future__ import annotations

import platform_runtime
import pytest
from platform_runtime import ClaudeRuntime, OpenCodeRuntime
from toon_parser import parse_toon, serialize_toon

from conftest import load_script_module


def _ceiling_seconds(runtime) -> int:
    """Read the active ceiling straight from the op, no consumer involvement."""
    parsed = parse_toon(runtime.harness_bash_timeout_ceiling())
    return int(parsed['ceiling_seconds'])


def _patched_module(monkeypatch, bundle, skill, script_file, module_name, runtime):
    """Load a consumer module after redirecting the seam to ``runtime``."""
    monkeypatch.setattr(
        platform_runtime,
        '_runtime_for_target',
        lambda *args, **kwargs: runtime,
    )
    return load_script_module(bundle, skill, script_file, module_name)


# ---------------------------------------------------------------------------
# _cmd_client_build — default target resolves the Claude ceiling via the seam
# ---------------------------------------------------------------------------


def test_arch_ceiling_follows_default_target_via_seam():
    """Default target -> module binding equals the op the seam reports."""
    mod = load_script_module(
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_seam_default',
    )
    assert mod.HARNESS_BASH_CEILING_SECONDS == _ceiling_seconds(ClaudeRuntime())


def test_arch_ceiling_follows_opencode_via_seam(monkeypatch):
    """OpenCode target -> module binding tracks the seam, not a hard-coded 600."""
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_seam_opencode',
        OpenCodeRuntime(),
    )
    opencode_ceiling = _ceiling_seconds(OpenCodeRuntime())
    assert opencode_ceiling != _ceiling_seconds(ClaudeRuntime())
    assert mod.HARNESS_BASH_CEILING_SECONDS == opencode_ceiling
    assert mod.HARNESS_BASH_CEILING_SECONDS == 120


def test_arch_exceeds_flag_tracks_the_seam_bound(monkeypatch):
    """The ``exceeds_bash_ceiling`` flag is computed against the seam-bound name."""
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_seam_exceeds',
        OpenCodeRuntime(),
    )
    beyond = mod._compute_execution_tier_fields(200, measured=True)
    within = mod._compute_execution_tier_fields(100, measured=True)
    assert beyond['exceeds_bash_ceiling'] is True
    assert beyond['execution_tier'] == 'orchestrator'
    assert within['exceeds_bash_ceiling'] is False
    assert within['execution_tier'] == 'per_task'


# ---------------------------------------------------------------------------
# ci_complete_precondition — the wait clamp tracks the same seam
# ---------------------------------------------------------------------------


def test_ci_wait_clamp_tracks_default_target_via_seam():
    """Default target -> clamp derives from the seam-reported ceiling."""
    mod = load_script_module(
        'plan-marshall',
        'phase-6-finalize',
        'ci_complete_precondition.py',
        '_ci_complete_precondition_seam_default',
    )
    claude_ceiling = _ceiling_seconds(ClaudeRuntime())
    assert mod.HARNESS_BASH_CEILING_SECONDS == claude_ceiling
    assert mod._MAX_INNER_WAIT_SECONDS == claude_ceiling - mod.CI_WAIT_OUTER_BUFFER_SECONDS - 1


def test_ci_wait_clamp_tracks_opencode_via_seam(monkeypatch):
    """OpenCode target -> the clamp tightens with the seam, never hard-codes 600."""
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'phase-6-finalize',
        'ci_complete_precondition.py',
        '_ci_complete_precondition_seam_opencode',
        OpenCodeRuntime(),
    )
    assert mod.HARNESS_BASH_CEILING_SECONDS == 120
    assert mod._MAX_INNER_WAIT_SECONDS == 120 - 30 - 1


# ---------------------------------------------------------------------------
# no-ceiling target — the op's allowed ``status: no-op`` response
# ---------------------------------------------------------------------------


class _NoCeilingRuntime:
    """Stub runtime whose ceiling op honours the allowed no-op response."""

    def harness_bash_timeout_ceiling(self) -> str:
        return serialize_toon(
            {
                'status': 'no-op',
                'operation': 'harness bash-timeout-ceiling',
                'reason': 'Target enforces no harness time ceiling',
                'alternative': 'Use the stamped timeout unchanged',
            }
        )


def test_arch_never_exceeds_a_nonexistent_ceiling(monkeypatch):
    """A ``no-op`` ceiling is ``None``: no stamp can exceed it.

    The tier assertion is REWRITTEN: the foreground window is read from the
    same seam, and a ``no-op`` seam establishes no window, so the tier fails
    closed to ``orchestrator`` instead of the old ``per_task`` — an unknown
    window is never assumed equal to the ceiling (or to infinity).
    """
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_seam_noop',
        _NoCeilingRuntime(),
    )
    assert mod.HARNESS_BASH_CEILING_SECONDS is None
    assert mod.HARNESS_FOREGROUND_WINDOW_SECONDS is None
    fields = mod._compute_execution_tier_fields(999999, measured=True)
    assert fields['exceeds_bash_ceiling'] is False
    assert fields['execution_tier'] == 'orchestrator'


class _NoWindowRuntime:
    """Stub runtime returning a ceiling with no window field (old seam shape)."""

    def harness_bash_timeout_ceiling(self) -> str:
        return serialize_toon(
            {
                'status': 'success',
                'operation': 'harness bash-timeout-ceiling',
                'target': 'stub',
                'ceiling_seconds': 600,
            }
        )


def test_arch_tier_fails_closed_when_the_seam_states_no_window(monkeypatch):
    """An unreadable/absent window resolves to orchestrator, never per_task."""
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_seam_nowindow',
        _NoWindowRuntime(),
    )
    assert mod.HARNESS_BASH_CEILING_SECONDS == 600
    assert mod.HARNESS_FOREGROUND_WINDOW_SECONDS is None
    fields = mod._compute_execution_tier_fields(60, measured=True)
    assert fields['execution_tier'] == 'orchestrator'
    assert fields['hint'] == mod._HINT_UNKNOWN_WINDOW
    assert fields['bash_timeout_seconds'] == 60


class _ErrorRuntime:
    """Stub runtime whose seam read refuses (e.g. its window/ceiling pair)."""

    def harness_bash_timeout_ceiling(self) -> str:
        return serialize_toon(
            {
                'status': 'error',
                'operation': 'harness bash-timeout-ceiling',
                'error': 'foreground_window_exceeds_ceiling',
                'message': 'refusing an inconsistent pair',
            }
        )


def test_arch_tier_fails_closed_when_the_seam_read_is_an_error(monkeypatch):
    """An ``error`` seam read establishes neither bound; the tier is orchestrator."""
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_seam_error',
        _ErrorRuntime(),
    )
    assert mod.HARNESS_BASH_CEILING_SECONDS is None
    assert mod.HARNESS_FOREGROUND_WINDOW_SECONDS is None
    fields = mod._compute_execution_tier_fields(60, measured=True)
    assert fields['execution_tier'] == 'orchestrator'
    assert fields['exceeds_bash_ceiling'] is False


class _RaisingRuntime:
    """Stub runtime whose seam read raises (unregistered target shape)."""

    def harness_bash_timeout_ceiling(self) -> str:
        raise RuntimeError('unknown target')


def test_arch_tier_fails_closed_when_the_seam_read_raises(monkeypatch):
    """A seam that raises at import establishes neither bound; tier is orchestrator."""
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_seam_raises',
        _RaisingRuntime(),
    )
    assert mod.HARNESS_BASH_CEILING_SECONDS is None
    assert mod.HARNESS_FOREGROUND_WINDOW_SECONDS is None
    fields = mod._compute_execution_tier_fields(60, measured=True)
    assert fields['execution_tier'] == 'orchestrator'


def test_ci_wait_clamp_bounded_when_the_seam_read_is_an_error(monkeypatch):
    """The phase-6 consumer reads an ``error`` seam as no ceiling (fallback bound)."""
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'phase-6-finalize',
        'ci_complete_precondition.py',
        '_ci_complete_precondition_seam_error',
        _ErrorRuntime(),
    )
    assert mod.HARNESS_BASH_CEILING_SECONDS is None
    assert mod._MAX_INNER_WAIT_SECONDS is None
    assert mod._clamp_wait_ceiling(999999) == mod.NO_CEILING_FALLBACK_INNER_SECONDS


def test_arch_window_follows_default_target_via_seam():
    """Default (Claude) target: the window binding equals the seam's 180 s."""
    mod = load_script_module(
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_window_default',
    )
    assert mod.HARNESS_FOREGROUND_WINDOW_SECONDS == 180


def test_arch_window_follows_opencode_via_seam(monkeypatch):
    """OpenCode target: window equals its ceiling (120 s), via the seam."""
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_window_opencode',
        OpenCodeRuntime(),
    )
    assert mod.HARNESS_FOREGROUND_WINDOW_SECONDS == 120


def test_arch_tier_at_and_above_the_window_with_matched_control(monkeypatch):
    """At the window stays per_task; one second above is orchestrator.

    The pair differs in the one variable (a 1 s stamp move across the 180 s
    window) and both sit below the 600 s ceiling, so ``exceeds_bash_ceiling``
    stays False for both — the tier moved on the window alone. The runtime is
    PINNED to Claude: the default target follows the checkout's machine-local
    harness config, which would resolve a different window (120 s on OpenCode).
    """
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_window_tier',
        ClaudeRuntime(),
    )
    window = mod.HARNESS_FOREGROUND_WINDOW_SECONDS
    assert window == 180
    at = mod._compute_execution_tier_fields(window, measured=True)
    above = mod._compute_execution_tier_fields(window + 1, measured=True)
    assert at['execution_tier'] == 'per_task'
    assert at['hint'] == mod._HINT_PER_TASK_TEMPLATE.format(ms=window * 1000)
    assert at['exceeds_bash_ceiling'] is False
    assert above['execution_tier'] == 'orchestrator'
    assert above['exceeds_bash_ceiling'] is False
    assert above['bash_timeout_seconds'] == window + 1


def test_arch_unmeasured_command_fails_closed_regardless_of_window():
    """A command with no measurement (no timeout) is orchestrator even below window."""
    mod = load_script_module(
        'plan-marshall',
        'manage-architecture',
        '_cmd_client_build.py',
        '_cmd_client_build_window_unmeasured',
    )
    fields = mod._compute_execution_tier_fields(60, measured=False)
    assert fields['execution_tier'] == 'orchestrator'


def test_ci_wait_clamp_bounded_when_target_has_no_ceiling(monkeypatch):
    """A ``no-op`` ceiling bounds the upper clamp at the finite fallback.

    The seam bindings are unchanged (both names are ``None``); what changed
    is the clamp's ``None`` branch — it now applies the finite
    ``NO_CEILING_FALLBACK_INNER_SECONDS`` bound instead of disabling the
    upper clamp, so a still-running CI terminates as ``deadline_exceeded``
    rather than waiting unboundedly. The lower bound stays.
    """
    mod = _patched_module(
        monkeypatch,
        'plan-marshall',
        'phase-6-finalize',
        'ci_complete_precondition.py',
        '_ci_complete_precondition_seam_noop',
        _NoCeilingRuntime(),
    )
    assert mod.HARNESS_BASH_CEILING_SECONDS is None
    assert mod._MAX_INNER_WAIT_SECONDS is None
    assert mod._clamp_wait_ceiling(999999) == mod.NO_CEILING_FALLBACK_INNER_SECONDS
    assert mod._clamp_wait_ceiling(0) == 1
