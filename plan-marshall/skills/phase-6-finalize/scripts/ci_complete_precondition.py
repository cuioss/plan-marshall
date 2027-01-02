#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""CI-completion precondition resolver for the phase-6-finalize dispatcher.

This helper backs the ``requires: [ci-complete]`` frontmatter declaration on
consumer finalize steps (``automated-review``, ``sonar-roundtrip``). Before
the dispatcher invokes any step that declares the precondition, it calls
:func:`resolve` here; the resolver consults a per-HEAD cache and, on miss,
runs the bounded ``ci wait`` polling primitive inline.

Return shape (CLI emits this as TOON; programmatic callers consume the dict
directly)::

    status: satisfied | wait_succeeded | wait_failed | wait_pending
    head_sha: <40-char hex SHA>
    ci_final_status: success | failure | timeout | no_checks | null
    failing_checks: [str, ...]      # present on wait_failed (may be empty)
    running_checks: [str, ...]      # present on wait_pending (may be empty)
    rewait_number: <int>            # present on wait_pending
    rewait_bound: <int>             # nominal re-waits at the consumed clamp
    consumed_seconds: <int>         # cumulative wait consumed this HEAD
    wait_outcome: completed | deadline_exceeded   # present on wait_failed
                                                  # and wait_pending
    mode: strict | consume-failures               # present on wait_failed
                                                  # and wait_pending
    clamp_state: no-ceiling-fallback | unknown-window-fallback
                                      # present on post-wait envelopes only
                                      # when the bound is the no-ceiling
                                      # fallback (the target declared no
                                      # ceiling) or the unknown-window
                                      # fail-closed bound (the seam could not
                                      # establish a foreground window)

Outcome semantics:

* ``satisfied`` — the cache for the current HEAD already records a
  ``success`` outcome from a prior call in the same dispatcher pass. No CI
  poll is issued. ``ci_final_status`` is ``success``.
* ``wait_succeeded`` — the cache was missing (or stale relative to HEAD); a
  fresh ``ci wait`` returned ``final_status: success``. The cache is
  populated with the live HEAD SHA. ``ci_final_status`` is ``success``.
* ``wait_failed`` — the cache was missing (or stale); a fresh ``ci wait``
  returned ``final_status: failure`` (with ``failing_checks`` enumerating
  the failing checks), ``final_status: none`` (no checks reported — a
  distinct ``ci_final_status: no_checks`` so the dispatcher can
  distinguish "CI never ran" from a real failure), OR ``status: timeout``
  (``ci_final_status: timeout`` with ``failing_checks`` carrying the
  still-running checks at the deadline). No cache entry is written
  (re-entry will re-poll). The ``failing_checks`` and ``wait_outcome``
  fields are forwarded from the underlying ``ci wait`` envelope so
  downstream consumers can route the precondition decision into the correct
  triage producer string without re-fetching the CI run. On the
  ``deadline_exceeded`` / timeout path the resolver ALSO records the measured
  elapsed-at-deadline (or the provider's ``duration_sec`` when present) via
  the same ``run_config timeout set --command ci:wait`` call, so the ``ci:wait``
  ceiling self-corrects UPWARD across finalizes until it exceeds the true CI
  duration — the starved-ratchet fix (the success path never fired when the
  ceiling sat below the real CI duration).
* ``wait_pending`` — ``consume-failures`` mode on the ``ci`` arm only. The
  wait ended on its deadline and no check carries a definitive failing
  conclusion: CI is still running, so nothing has failed and no finding is
  owed. ``ci_final_status`` is ``null``, ``running_checks`` carries the checks
  the wait envelope reported at the deadline, ``rewait_number`` says which
  re-wait the caller is about to issue, ``rewait_bound`` is the nominal count
  for the current clamp (:data:`MAX_PENDING_REWAITS`) and ``consumed_seconds``
  is the cumulative wait recorded for this HEAD. The caller re-issues the
  resolver. The record in ``work/ci-precondition-lapses.toon`` keeps the lapse
  count and the cumulative consumed seconds per HEAD; a new HEAD starts at
  zero. The resolver answers ``wait_pending`` while the cumulative consumed
  wait is below the ~38 minute total budget
  (:data:`_TOTAL_CI_WAIT_BUDGET_SECONDS`) and ``wait_failed`` /
  ``ci_final_status: timeout`` once it reaches the budget, or when the record
  cannot be written. A smaller window-sized clamp or a changing requested
  timeout therefore buys more re-waits, never a shorter total, because the
  budget check follows consumed seconds rather than the current clamp's count.
  ``strict`` mode and the per-signal arms never return ``wait_pending``.

Foreground-window clamp:

The resolver's *consumed* inner ceiling is clamped against the active target's
foreground window (resolved through the platform-runtime
``harness bash-timeout-ceiling`` seam): ``_MAX_INNER_WAIT_SECONDS`` is
``foreground_window_seconds - CI_WAIT_OUTER_BUFFER_SECONDS - 1``, whatever the
inner value's origin — an explicit ``--timeout``, the persisted ``ci:wait``
learned value, or :data:`DEFAULT_CI_WAIT_TIMEOUT_SECONDS` — so the ``ci wait``
subprocess's outer deadline (inner + buffer) stays STRICTLY below the window
(and therefore its ceiling). This bound covers only that wait subprocess: the
configuration lookup, HEAD resolution and cache reads/writes around it are
separate steps outside this subprocess budget. A target whose seam read is
``status: no-op`` declares NO ceiling
(and no window): the consumed ceiling is bounded by the finite
:data:`NO_CEILING_FALLBACK_INNER_SECONDS`, and the engagement is loud — a
stderr warning plus ``clamp_state: no-ceiling-fallback`` on the returned
envelope. Any OTHER unreadable seam — ``status: error``, a missing window or a
window above its own ceiling — is NOT read as "no ceiling": the wait fails
closed to the bound the smallest target window holds
(:data:`_UNKNOWN_WINDOW_MAX_INNER_WAIT_SECONDS`), with a warning plus
``clamp_state: unknown-window-fallback`` on the returned envelope. The
script-side ceiling is therefore NOT unconditionally the binding one: a CI run
genuinely longer than the clamped ceiling returns a structured
``deadline_exceeded`` envelope (``wait_failed`` / ``wait_pending`` /
``arm_pending``) and the dispatcher re-polls on re-entry, instead of the host
platform killing the call mid-flight and reporting a real CI outcome as an
opaque kill. Only the consumed ceiling is clamped — the upward-ratchet
``timeout set`` calls keep recording the true observed / provider duration, so
the persisted ``ci:wait`` value stays honest.

Per-signal FIND-gate mode (``--signal-arm {ci|review|sonar}``):

The default (``--signal-arm`` absent, or ``ci``) resolves the global
``ci-complete`` precondition described above, honouring ``--mode``
(``strict`` | ``consume-failures``) — this is the path ``default:ci-verify``
consumes, and it is unchanged. When ``--signal-arm`` names a producer arm
(``review`` or ``sonar``), the resolver instead gates the FIND step on that
arm's OWN terminal state — mirroring the ``_ci_barrier``
``settled`` / ``failed`` / ``pending`` vocabulary — rather than on global CI
green::

    status: arm_proceed | arm_pending
    signal_arm: review | sonar
    arm_state: settled | failed | pending
    head_sha: <40-char hex SHA>
    ci_final_status: success | failure | timeout | no_checks
    failing_checks: [ ... ]         # forwarded when the arm is failed/pending
    wait_outcome: completed | deadline_exceeded

* ``arm_proceed`` — the arm reached a TERMINAL state (``settled`` OR
  ``failed``); the producer's FIND runs. A ``failed`` arm STILL proceeds — a
  red gate is exactly when that producer's findings exist. This is the
  TokenSheriff-572 deadlock fix: the old global-CI gate skipped the FIND on
  the very signal it should have consumed.
* ``arm_pending`` — the underlying ``ci wait`` did not reach a terminal state
  within the budget (``ci_final_status: timeout``); the arm has not settled,
  so the dispatcher waits and re-polls on re-entry.

The gate decision (proceed vs wait) keys ONLY on terminal-ness — it never
inspects ``failing_checks[]`` to reclassify a red gate, per the request
exclusion. The two arms differ only in how a terminal-but-red CI is
LABELLED: the ``review`` arm's comment snapshot is stable once CI has merely
FINISHED (always ``settled`` on a terminal poll, regardless of colour), while
the ``sonar`` arm mirrors the analysis gate (``settled`` on success,
``failed`` on a terminal-but-red poll). Either label proceeds to FIND.

The script is invoked via the marketplace executor notation
``plan-marshall:phase-6-finalize:ci_complete_precondition`` from the
markdown dispatcher in ``phase-6-finalize/SKILL.md`` Step 3 ("Precondition
resolution" block). The dispatcher bears responsibility for mapping
``wait_failed`` to the consumer step's outcome record (``failed`` with
``display_detail "ci_failure (precondition)"``); this script never calls
``mark-step-done`` directly because the precondition is not itself a
finalize step.

Cache lifecycle:

* Storage: ``.plan/local/plans/{plan_id}/work/ci-precondition-cache.toon``.
* Key: the 40-character HEAD SHA captured via
  ``git -C {worktree_path} rev-parse HEAD`` at the start of each resolve
  call.
* Invalidation: implicit. When a loop-back commit advances HEAD, the next
  resolve call sees a fresh SHA, the cache's stored SHA no longer matches,
  and the resolver re-runs ``ci wait`` against the new tree.
* Failure: no cache entry is written on ``wait_failed`` or ``wait_pending``,
  so a re-entry always polls again — the failure state does not stick.
* Lapse count: ``work/ci-precondition-lapses.toon`` beside the cache holds
  the HEAD SHA and the number of ``consume-failures`` lapses counted for it.
  It is written only on a lapse and is the sole input to the re-wait bound.

Subprocess seams (``_run_git_rev_parse_head``, ``_run_ci_wait``) are split
out to keep the orchestration body easy to test without a live git
worktree or live CI provider.

The script is registered through ``generate_executor.py`` and consumed via
the executor proxy: ``python3 .plan/execute-script.py
plan-marshall:phase-6-finalize:ci_complete_precondition resolve ...``.
The executor injects ``PYTHONPATH`` for ``toon_parser`` and
``marketplace_paths``, so no in-script ``sys.path`` manipulation is
required (the previous underscore-prefixed sibling-traversal pattern broke
when the script was invoked from outside the source tree, e.g., from
``target/claude/`` or a relocated checkout).
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

# Check conclusions that say the check itself ended badly. A lapse is pending
# only when no check carries one of these. The set is defined once, in
# ``ci_verify`` beside ``classify_check`` whose definitive rows it is, and is
# imported here.
from ci_verify import _DEFINITIVE_FAILING_CONCLUSIONS
from file_ops import get_executor_path, get_plan_dir
from platform_runtime import _runtime_for_target
from toon_parser import parse_toon, serialize_toon

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Default ``ci wait --timeout`` request — 600 s (10 minutes). Most CI runs
#: complete inside 60-180 s; the larger request is defensive against cold-start
#: queues. This is the *requested* value only: it is passed through
#: :func:`_clamp_wait_ceiling` like every other origin, so the value actually
#: consumed is the clamped one whenever the request plus
#: :data:`CI_WAIT_OUTER_BUFFER_SECONDS` would reach the active target's
#: foreground window (hence its per-call Bash ceiling). The script-side ceiling
#: is NOT unconditionally binding — see the module docstring's "Harness-ceiling
#: clamp" section.
DEFAULT_CI_WAIT_TIMEOUT_SECONDS: int = 600

#: Outer buffer added to the inner ``ci wait --timeout`` ceiling when invoking
#: the wait subprocess (see :func:`_run_ci_wait`). The inner ``ci wait`` poll
#: loop self-bounds at the inner ceiling; the buffer gives it room to serialise
#: and return its envelope before the outer ``subprocess.run`` deadline fires.
CI_WAIT_OUTER_BUFFER_SECONDS: int = 30

#: Smallest foreground window any target reports — OpenCode reports its 120 s
#: ceiling as the window. An unreadable seam fails closed to the bound this
#: window holds, never to the reference ceiling's larger fallback.
_SMALLEST_FOREGROUND_WINDOW_SECONDS: int = 120


def _resolve_harness_bounds() -> tuple[int | None, int | None, bool]:
    """Resolve (ceiling, foreground window, declares_no_ceiling) via the runtime seam.

    One seam read supplies both values, so the pair can never mix two targets.
    A ``status: no-op`` answer is the target declaring it imposes NO ceiling
    (the third element ``True``; the no-ceiling fallback applies, unchanged).
    Any other non-success read (``error``, malformed, raising) or a success
    read missing its window / stating a window above its own ceiling
    establishes no window (``None``, third ``False``) — fail closed to the
    smallest target window, never read as "no ceiling".
    """
    try:
        parsed = parse_toon(_runtime_for_target().harness_bash_timeout_ceiling())
    except Exception:
        return None, None, False
    status = parsed.get('status')
    if status == 'no-op':
        return None, None, True
    if status != 'success':
        return None, None, False
    ceiling_raw = parsed.get('ceiling_seconds')
    window_raw = parsed.get('foreground_window_seconds')
    try:
        ceiling = int(ceiling_raw) if ceiling_raw is not None else None
        window = int(window_raw) if window_raw is not None else None
    except (TypeError, ValueError):
        return None, None, False
    if window is not None and window <= 0:
        window = None
    if ceiling is not None and window is not None and window > ceiling:
        window = None
    return ceiling, window, False


#: The active target's ceiling; ``None`` when none was established.
HARNESS_BASH_CEILING_SECONDS: int | None
#: The active target's foreground window; ``None`` when it could not be established.
HARNESS_FOREGROUND_WINDOW_SECONDS: int | None
#: True only when the seam declared ``status: no-op`` (the target imposes no ceiling).
_NO_CEILING_DECLARED: bool
HARNESS_BASH_CEILING_SECONDS, HARNESS_FOREGROUND_WINDOW_SECONDS, _NO_CEILING_DECLARED = _resolve_harness_bounds()

#: Bound the smallest target window holds: inner + outer buffer stays strictly below it.
_UNKNOWN_WINDOW_MAX_INNER_WAIT_SECONDS: int = max(
    1, _SMALLEST_FOREGROUND_WINDOW_SECONDS - CI_WAIT_OUTER_BUFFER_SECONDS - 1
)


def _derive_max_inner_wait_seconds() -> int | None:
    """The clamp bound: window-derived, no-ceiling fallback, or unknown-window fail-closed."""
    if _NO_CEILING_DECLARED:
        return None
    if HARNESS_FOREGROUND_WINDOW_SECONDS is None:
        return _UNKNOWN_WINDOW_MAX_INNER_WAIT_SECONDS
    return max(1, HARNESS_FOREGROUND_WINDOW_SECONDS - CI_WAIT_OUTER_BUFFER_SECONDS - 1)


#: The largest inner ceiling for which ``inner + CI_WAIT_OUTER_BUFFER_SECONDS``
#: is still STRICTLY below the active target's foreground window (and so its
#: per-call Bash ceiling); ``None`` only when the target declared no ceiling
#: (the no-ceiling fallback bound below applies). Derived from the window, never
#: the ceiling, so it tracks the runtime-provided value.
_MAX_INNER_WAIT_SECONDS: int | None = _derive_max_inner_wait_seconds()

#: True when no window could be established and the fail-closed bound is in
#: force (not the declared no-ceiling case, which keeps its own fallback).
_UNKNOWN_WINDOW_FALLBACK_ENGAGED: bool = (not _NO_CEILING_DECLARED) and HARNESS_FOREGROUND_WINDOW_SECONDS is None

#: Finite inner ceiling consumed when the active target declares NO harness
#: ceiling (``_MAX_INNER_WAIT_SECONDS`` is ``None``). Without it the upper
#: clamp is disabled and a still-running CI waits unboundedly; with it the
#: wait terminates inside the clamp and resolves to ``deadline_exceeded``
#: re-poll. Tracks :data:`DEFAULT_CI_WAIT_TIMEOUT_SECONDS` — the defensive
#: default — so a no-ceiling target waits exactly what an unconfigured caller
#: asks for, never longer.
NO_CEILING_FALLBACK_INNER_SECONDS: int = DEFAULT_CI_WAIT_TIMEOUT_SECONDS

#: Cache file path relative to the plan directory.
_CACHE_RELATIVE_PATH: str = 'work/ci-precondition-cache.toon'

#: Lapse record path relative to the plan directory, beside the cache: the
#: HEAD's lapse count and cumulative consumed wait seconds.
_LAPSE_RELATIVE_PATH: str = 'work/ci-precondition-lapses.toon'

#: Total CI wall-clock the cumulative re-wait budget covers for one HEAD: 2276
#: s (about 38 minutes — four waits of 569 s). Each lapse records its consumed
#: seconds, and a new re-wait is granted while the cumulative total is below
#: this budget, so a smaller window clamp or a changed request cannot revalue
#: earlier lapses or shorten the total.
_TOTAL_CI_WAIT_BUDGET_SECONDS: int = 4 * 569


def _max_pending_rewails(clamped_wait_seconds: int) -> int:
    """Nominal re-wait count for ``clamped_wait_seconds`` at :data:`_TOTAL_CI_WAIT_BUDGET_SECONDS`.

    Used for the reported ``rewait_bound`` / module constant at the active
    clamp: the four-wait baseline budget needs three re-waits at a 569 s clamp;
    a smaller window-sized clamp (149 s on Claude, 89 s on OpenCode) reports
    respectively 15 or 25. The live budget gate is cumulative consumed seconds,
    not this count.
    """
    per_wait = max(int(clamped_wait_seconds), 1)
    waits = math.ceil(_TOTAL_CI_WAIT_BUDGET_SECONDS / per_wait)
    return max(waits - 1, 3)


#: Nominal re-wait count for the active target's effective clamp (reported
#: ``rewait_bound``; the budget gate itself follows cumulative consumed seconds).
MAX_PENDING_REWAITS: int = _max_pending_rewails(
    NO_CEILING_FALLBACK_INNER_SECONDS if _MAX_INNER_WAIT_SECONDS is None else _MAX_INNER_WAIT_SECONDS
)

#: The CI-wait notation routed through the executor proxy.
_CI_WAIT_NOTATION: str = 'plan-marshall:tools-integration-ci:ci'

#: The run-configuration notation routed through the executor proxy. Used to
#: source — and adaptively update — the ``ci wait --timeout`` ceiling so the
#: precondition's tolerance tracks observed CI durations like build-command
#: timeouts do.
_RUN_CONFIG_NOTATION: str = 'plan-marshall:manage-run-config:run_config'

#: The run-configuration command key under which the CI-wait timeout is
#: persisted. ``manage-run-config`` namespaces command timeouts by an
#: arbitrary string key; ``ci:wait`` mirrors the ``checks wait`` primitive.
_CI_WAIT_TIMEOUT_KEY: str = 'ci:wait'


# ---------------------------------------------------------------------------
# Foreground-window clamp
# ---------------------------------------------------------------------------


def _clamp_wait_ceiling(inner_seconds: int) -> int:
    """Clamp a requested inner ceiling to fit under the foreground window.

    The wait subprocess is invoked with ``timeout=inner +
    CI_WAIT_OUTER_BUFFER_SECONDS``. Bounding from above by
    :data:`_MAX_INNER_WAIT_SECONDS` (the foreground window minus that buffer
    and one second) guarantees that outer bound stays STRICTLY below the
    active target's window — and therefore its ceiling — so the resolver
    gets to receive a structured envelope rather than the host killing the
    wait mid-call or backgrounding it. This clamp bounds the ``ci wait``
    subprocess only; configuration reads/writes and HEAD resolution around
    it lie outside this subprocess budget. The same bound applies when the
    seam cannot establish a window (fail-closed to the smallest target window).

    The clamp also bounds from BELOW at one second. ``subprocess.run`` raises
    an uncaught :class:`ValueError` on a zero or negative ``timeout`` (only
    :class:`subprocess.TimeoutExpired` is handled at the call site), so an
    explicit ``--timeout 0`` or a corrupt negative persisted ``ci:wait`` value
    would crash the resolution instead of degrading to a bounded wait.

    When the active target declares NO ceiling (``_MAX_INNER_WAIT_SECONDS`` is
    ``None`` for a ``status: no-op`` seam read), the upper clamp falls back to
    the finite :data:`NO_CEILING_FALLBACK_INNER_SECONDS` bound instead of
    disabling itself: the requested value is bounded from above by the fallback
    (so a still-running CI terminates inside the clamp as
    ``deadline_exceeded``) and from below at one second. The fallback
    engagement is loud — the resolver logs a warning and carries
    ``clamp_state: no-ceiling-fallback`` on the returned envelope — because an
    unbounded wait would present as a hang rather than a re-pollable verdict.

    Args:
        inner_seconds: The requested inner ceiling, from any origin — an
            explicit ``--timeout``, the persisted ``ci:wait`` learned value, or
            :data:`DEFAULT_CI_WAIT_TIMEOUT_SECONDS`.

    Returns:
        The requested value when it already fits within both bounds, otherwise
        the nearest inner ceiling that does.
    """
    if _MAX_INNER_WAIT_SECONDS is None:
        return max(1, min(inner_seconds, NO_CEILING_FALLBACK_INNER_SECONDS))
    return max(1, min(inner_seconds, _MAX_INNER_WAIT_SECONDS))


# ---------------------------------------------------------------------------
# Subprocess seams (overridable in tests)
# ---------------------------------------------------------------------------


def _run_git_rev_parse_head(worktree_path: str) -> str:
    """Return the worktree's current HEAD SHA via ``git rev-parse HEAD``.

    Raises:
        RuntimeError: ``git rev-parse`` exited non-zero. The exception
            message carries the captured stderr so the dispatcher can
            surface the reason.
    """
    completed = subprocess.run(
        ['git', '-C', worktree_path, 'rev-parse', 'HEAD'],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f'git rev-parse HEAD failed in {worktree_path!r}: {completed.stderr.strip() or "no stderr"}')
    sha = completed.stdout.strip()
    if not sha:
        raise RuntimeError(f'git rev-parse HEAD returned empty output in {worktree_path!r}')
    return sha


def _run_ci_wait(
    plan_id: str,
    pr_number: int,
    timeout_seconds: int,
    worktree_path: str,
) -> dict:
    """Invoke ``ci wait`` via the executor proxy and parse the TOON result.

    Returns the parsed TOON dict verbatim. Callers inspect
    ``final_status`` (on success) or ``status``/``error`` (on timeout) to
    decide the outcome.

    ``timeout_seconds`` MUST already be clamped by :func:`_clamp_wait_ceiling`
    (``resolve`` does this at the single point where the ceiling is settled),
    so the outer ``subprocess.run`` deadline of ``timeout_seconds +
    CI_WAIT_OUTER_BUFFER_SECONDS`` stays strictly below the active target's
    foreground window (and therefore its per-call Bash ceiling); this bounds
    the wait subprocess only, not resolver work around it. We invoke with
    ``--plan-id`` so the executor's two-state contract resolves the worktree
    path itself; passing both ``--plan-id`` and ``--project-dir`` would trigger
    ``mutually_exclusive_args``.
    """
    try:
        executor = get_executor_path()
    except RuntimeError as exc:
        raise RuntimeError(
            'ci_complete_precondition: unable to resolve the executor via the '
            'uniform cwd rule (file_ops.get_executor_path()) — is the working '
            'directory inside a checkout with a .plan/local tree?'
        ) from exc
    cmd = [
        sys.executable,
        str(executor),
        _CI_WAIT_NOTATION,
        '--plan-id',
        plan_id,
        'checks',
        'wait',
        '--pr-number',
        str(pr_number),
        '--timeout',
        str(timeout_seconds),
    ]
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            # The wait primitive's own --timeout enforces the inner ceiling.
            # The buffer gives it room to serialise and return its envelope
            # before this outer deadline fires; the clamp in resolve() keeps
            # the sum strictly below the active target's foreground window.
            timeout=timeout_seconds + CI_WAIT_OUTER_BUFFER_SECONDS,
            cwd=worktree_path,
        )
    except subprocess.TimeoutExpired:
        # The wait subprocess blew past even the outer buffer ceiling
        # (timeout_seconds + CI_WAIT_OUTER_BUFFER_SECONDS) without returning.
        # The inner ``ci wait`` poll loop should have self-bounded at
        # ``timeout_seconds``, so
        # reaching here means the subprocess wedged. Surface a synthetic
        # timeout-like envelope instead of letting subprocess.TimeoutExpired
        # propagate uncaught. The envelope names no check, so resolve() answers
        # it ``wait_failed`` / ``ci_final_status: timeout`` in every mode, and
        # the ``wait_outcome: deadline_exceeded`` marker lets downstream
        # consumers classify the precondition decision correctly.
        return {
            'status': 'timeout',
            'wait_outcome': 'deadline_exceeded',
            'error': (
                'ci wait subprocess exceeded the '
                f'{timeout_seconds + CI_WAIT_OUTER_BUFFER_SECONDS}s '
                'outer ceiling without returning'
            ),
        }
    stdout = completed.stdout or ''
    # The executor wraps every script call in TOON output even on error.
    # An empty stdout means the executor itself crashed; surface that as
    # a synthetic timeout-like envelope so the dispatcher can react.
    if not stdout.strip():
        return {
            'status': 'error',
            'error': (
                f'ci wait subprocess produced no output '
                f'(exit_code={completed.returncode}): '
                f'{completed.stderr.strip() or "no stderr"}'
            ),
        }
    try:
        return parse_toon(stdout)
    except Exception as exc:  # pragma: no cover — defensive only
        return {
            'status': 'error',
            'error': f'ci wait output not parseable as TOON: {exc}',
            'raw_stdout': stdout,
        }


def _run_run_config_timeout_get(default_seconds: int) -> int:
    """Read the persisted ``ci:wait`` timeout via the run-config helper.

    Invokes ``run_config timeout get --command ci:wait --default {n}`` through
    the executor proxy and returns the parsed ``timeout_seconds`` integer. Any
    failure (executor crash, unparseable output, missing field) degrades
    gracefully to ``default_seconds`` — sourcing the timeout from
    run-configuration.json is an optimisation, never a hard dependency.
    """
    try:
        executor = get_executor_path()
    except RuntimeError:
        return default_seconds
    cmd = [
        sys.executable,
        str(executor),
        _RUN_CONFIG_NOTATION,
        'timeout',
        'get',
        '--command',
        _CI_WAIT_TIMEOUT_KEY,
        '--default',
        str(default_seconds),
    ]
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return default_seconds
    stdout = completed.stdout or ''
    if not stdout.strip():
        return default_seconds
    try:
        parsed = parse_toon(stdout)
    except Exception:  # pragma: no cover — defensive only
        return default_seconds
    value = parsed.get('timeout_seconds')
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default_seconds


def _run_run_config_timeout_set(duration_seconds: int) -> None:
    """Persist an observed CI-wait duration via the run-config helper.

    Invokes ``run_config timeout set --command ci:wait --duration {n}`` through
    the executor proxy so the timeout adapts to observed CI durations the same
    way build-command timeouts do. Failures are swallowed — recording the
    observed duration is best-effort telemetry, not a hard dependency of the
    precondition resolution.
    """
    try:
        executor = get_executor_path()
    except RuntimeError:
        return
    cmd = [
        sys.executable,
        str(executor),
        _RUN_CONFIG_NOTATION,
        'timeout',
        'set',
        '--command',
        _CI_WAIT_TIMEOUT_KEY,
        '--duration',
        str(duration_seconds),
    ]
    try:
        subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return


# ---------------------------------------------------------------------------
# Cache I/O
# ---------------------------------------------------------------------------


def _cache_path(plan_id: str) -> Path:
    """Return the absolute path of the per-plan precondition cache file.

    Resolves the plan directory via the canonical ``file_ops.get_plan_dir``
    helper, which anchors plan-scoped state at
    ``<repo>/.plan/local/plans/{plan_id}/`` under normal operation and
    honours ``PLAN_BASE_DIR`` for tests. Local resolution of the plan-base
    directory was previously inlined here as ``_resolve_plan_base_dir`` and
    produced a ghost ``.plan/plans/...`` tree relative to the agent cwd
    whenever the env var was unset — see the fix-ghost-plan-dir lesson.
    """
    return get_plan_dir(plan_id) / _CACHE_RELATIVE_PATH


def _read_cache(plan_id: str) -> dict | None:
    """Read the cache file, returning ``None`` when absent or unparseable."""
    path = _cache_path(plan_id)
    if not path.is_file():
        return None
    try:
        content = path.read_text(encoding='utf-8')
    except OSError:
        return None
    if not content.strip():
        return None
    try:
        return parse_toon(content)
    except Exception:
        # A corrupted cache file is treated as a miss — the resolver will
        # re-poll and overwrite the file on success.
        return None


def _write_cache(plan_id: str, head_sha: str, ci_final_status: str) -> None:
    """Persist the cache entry for a successful CI completion."""
    path = _cache_path(plan_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        'head_sha': head_sha,
        'ci_final_status': ci_final_status,
    }
    path.write_text(serialize_toon(payload), encoding='utf-8')


# ---------------------------------------------------------------------------
# Lapse record (count + consumed seconds — the re-wait budget's input)
# ---------------------------------------------------------------------------


def _lapse_path(plan_id: str) -> Path:
    """Return the absolute path of the per-plan lapse record."""
    return get_plan_dir(plan_id) / _LAPSE_RELATIVE_PATH


def _read_lapse(plan_id: str, head_sha: str) -> tuple[int, int]:
    """Return ``(lapse_count, consumed_seconds)`` recorded for ``head_sha``.

    A missing, unreadable or unparseable file, a record for another HEAD, and a
    count or consumed-seconds value that is not a non-negative integer all read
    as ``(0, 0)``: the re-wait budget starts over, and the next lapse rewrites
    the file.
    """
    path = _lapse_path(plan_id)
    if not path.is_file():
        return 0, 0
    try:
        recorded = parse_toon(path.read_text(encoding='utf-8'))
    except Exception:
        return 0, 0
    if recorded.get('head_sha') != head_sha:
        return 0, 0
    try:
        count = int(recorded.get('lapse_count'))  # type: ignore[arg-type]
        consumed_seconds = int(recorded.get('consumed_seconds'))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0, 0
    return max(0, count), max(0, consumed_seconds)


def _record_lapse(plan_id: str, head_sha: str, consumed_seconds: int) -> tuple[int, int] | None:
    """Record one more lapse for ``head_sha`` and return ``(count, consumed_seconds)``.

    ``consumed_seconds`` is added to the cumulative consumed wait for this HEAD,
    so the budget check follows real elapsed wait across changing clamps and
    requested timeouts instead of a count revalued by the current clamp. Returns
    ``None`` when the record could not be written. The caller then answers
    ``wait_failed``: a budget that is not on disk cannot bound anything, and a
    ``wait_pending`` that nothing bounds would never end.
    """
    count, consumed = _read_lapse(plan_id, head_sha)
    new_count = count + 1
    new_consumed = consumed + max(0, int(consumed_seconds))
    path = _lapse_path(plan_id)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            serialize_toon(
                {
                    'head_sha': head_sha,
                    'lapse_count': new_count,
                    'consumed_seconds': new_consumed,
                }
            ),
            encoding='utf-8',
        )
    except OSError:
        return None
    return new_count, new_consumed


def _is_lapse_over_running_checks(wait_outcome: str, failing_checks: list) -> bool:
    """Return True when the wait ended on its deadline with nothing failed.

    The wait envelope lists the checks that were not green at the deadline in
    ``failing_checks``. The lapse is over a live run when the envelope says
    ``deadline_exceeded``, names at least one check, and none of those entries
    carries a definitive failing conclusion. An envelope that names no check —
    the synthetic one a wedged or crashed wait produces — shows no run, and an
    entry that is not a mapping is not a readable check; neither is taken as
    evidence that CI is merely still running.
    """
    if wait_outcome != 'deadline_exceeded' or not failing_checks:
        return False
    for check in failing_checks:
        if not isinstance(check, dict):
            return False
        conclusion = str(check.get('conclusion') or '').strip().lower()
        if conclusion in _DEFINITIVE_FAILING_CONCLUSIONS:
            return False
    return True


def _all_failing_are_review_bot_checks(
    failing_checks: list, plan_id: str, worktree_path: str, roster_runner=None
) -> bool:
    """True when every listed non-passing row is a CONFIGURED review bot's status.

    A reviewer's own commit status is the review gate's concern, not CI's, so a red
    run made up entirely of those contexts owes no triage. The classification is the
    verify gate's OWN: :func:`ci_verify.review_bot_tokens` reads the configured
    roster and :func:`ci_verify.is_review_bot_check` applies the same substring,
    workflow-marker and empty-token rules, so a row one consumer sets aside is the
    same row the other sets aside. An EMPTY list is never this case (an empty failing
    set proves nothing about what failed), and an unreadable or empty roster yields
    no tokens and therefore no green.
    """
    if not failing_checks:
        return False
    try:
        from ci_verify import is_review_bot_check, review_bot_tokens

        tokens = review_bot_tokens(plan_id, worktree_path, roster_runner)
    except Exception:  # an unreadable roster must not excuse a red run
        return False
    if not tokens:
        return False
    return all(isinstance(check, dict) and is_review_bot_check(check, tokens) for check in failing_checks)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def resolve(
    plan_id: str,
    worktree_path: str,
    pr_number: int,
    *,
    timeout_seconds: int | None = None,
    ci_wait_runner=None,
    git_head_resolver=None,
    timeout_get_runner=None,
    timeout_set_runner=None,
    monotonic_clock=None,
    mode: str = 'strict',
    signal_arm: str | None = None,
    roster_runner=None,
) -> dict:
    """Resolve the ``ci-complete`` precondition for the current HEAD.

    Args:
        plan_id: Plan identifier — used to locate the cache file.
        worktree_path: Absolute path to the active git worktree (or the
            main checkout for non-worktree plans). Used to resolve the
            current HEAD SHA and to set the ``ci wait`` subprocess cwd.
        pr_number: PR number to wait on. Resolved by the dispatcher from
            the ``create-pr`` step's outcome record. The dispatcher MUST
            pass a real PR number — there is no "no PR" branch here
            (the dispatcher handles that condition before calling).
        timeout_seconds: ``ci wait --timeout`` ceiling. When ``None``
            (the default), the ceiling is sourced from
            run-configuration.json under the command key ``ci:wait`` via
            the run-config ``timeout get`` helper, falling back to
            :data:`DEFAULT_CI_WAIT_TIMEOUT_SECONDS` (600s = 10 min) when
            no persisted value exists. An explicit integer overrides the
            run-config lookup entirely. Whatever the origin, the settled
            value is clamped by :func:`_clamp_wait_ceiling` so the outer
            wait deadline stays strictly below the active target's foreground
            window (and therefore its Bash ceiling) — an explicit value does
            NOT waive the clamp.
        ci_wait_runner: Optional callable used as a test seam in place of
            :func:`_run_ci_wait`. Signature:
            ``(plan_id, pr_number, timeout_seconds, worktree_path) -> dict``.
        git_head_resolver: Optional callable used as a test seam in place
            of :func:`_run_git_rev_parse_head`. Signature:
            ``(worktree_path) -> str``.
        timeout_get_runner: Optional callable used as a test seam in place
            of :func:`_run_run_config_timeout_get`. Signature:
            ``(default_seconds) -> int``.
        timeout_set_runner: Optional callable used as a test seam in place
            of :func:`_run_run_config_timeout_set`. Signature:
            ``(duration_seconds) -> None``.
        monotonic_clock: Optional zero-arg callable used as a test seam in
            place of :func:`time.monotonic`. Called once immediately before
            and once immediately after the ``ci wait`` subprocess so the
            elapsed-at-deadline can be measured deterministically in tests.
        mode: ``'strict'`` (the default) or ``'consume-failures'``. Only
            ``'consume-failures'`` can return ``wait_pending``, for a wait
            that lapsed over a still-running CI run, while the cumulative
            wait consumed for this HEAD is below
            :data:`_TOTAL_CI_WAIT_BUDGET_SECONDS` (``rewait_bound`` reports
            :data:`MAX_PENDING_REWAITS` for the current clamp).
        signal_arm: Producer arm to gate on. ``None`` (the default) or
            ``'ci'`` resolves the legacy global ``ci-complete`` precondition,
            honouring ``mode``. ``'review'`` or ``'sonar'`` resolve the
            per-signal FIND-gate (see the module docstring): the FIND runs
            once the named arm reaches a terminal state, including a red
            arm. The ``mode`` argument is not consulted in the per-signal
            path.
        roster_runner: Optional callable used as a test seam in place of
            the verify gate's roster read. Signature:
            ``(plan_id, worktree_path) -> dict``; it feeds the bot-only-red
            rule so the precondition and ``ci_verify`` classify review-bot
            status contexts against the same configured population.

    Returns:
        Dict matching the return contract documented in the module
        docstring. In the ``signal_arm in {'review', 'sonar'}`` path the
        return is the ``arm_proceed`` / ``arm_pending`` shape instead of the
        legacy ``satisfied`` / ``wait_succeeded`` / ``wait_failed`` /
        ``wait_pending`` shape.
    """
    # Per-signal FIND-gate mode: a named producer arm gates on its OWN
    # terminal state, not global CI green. Delegates to the legacy resolver
    # below (whose behaviour is unchanged) and re-maps the terminal envelope.
    if signal_arm in ('review', 'sonar'):
        return _resolve_signal_arm(
            signal_arm,
            plan_id,
            worktree_path,
            pr_number,
            timeout_seconds=timeout_seconds,
            ci_wait_runner=ci_wait_runner,
            git_head_resolver=git_head_resolver,
            timeout_get_runner=timeout_get_runner,
            timeout_set_runner=timeout_set_runner,
            monotonic_clock=monotonic_clock,
        )

    head_fn = git_head_resolver or _run_git_rev_parse_head
    wait_fn = ci_wait_runner or _run_ci_wait
    timeout_get_fn = timeout_get_runner or _run_run_config_timeout_get
    timeout_set_fn = timeout_set_runner or _run_run_config_timeout_set
    clock = monotonic_clock or time.monotonic

    if mode not in ('strict', 'consume-failures'):
        raise RuntimeError(
            f"ci_complete_precondition.resolve: invalid mode {mode!r} — must be 'strict' or 'consume-failures'"
        )

    # Source the wait ceiling from run-configuration.json when the caller
    # did not pass an explicit value. The run-config lookup degrades to
    # DEFAULT_CI_WAIT_TIMEOUT_SECONDS so the precondition never hard-fails
    # on a missing/corrupt run-configuration.json.
    if timeout_seconds is None:
        timeout_seconds = timeout_get_fn(DEFAULT_CI_WAIT_TIMEOUT_SECONDS)

    # Single settle point for the consumed ceiling: every origin (explicit
    # --timeout, persisted ci:wait learned value, DEFAULT_CI_WAIT_TIMEOUT_
    # SECONDS) passes through the same clamp, and the per-signal review /
    # sonar arms inherit it because they delegate here.
    #
    # The PRE-clamp value is kept as ``requested_ceiling``: it is the ceiling
    # the caller/learned value actually asked for, and it — not the clamped
    # value — is the ratchet's comparison base below. Comparing the measured
    # elapsed against the CLAMPED ceiling would let every deadline-exceeded
    # finalize record ~_MAX_INNER_WAIT_SECONDS while the persisted ci:wait
    # value sits above the clamp, dragging the learned value DOWNWARD on
    # every run — a learned value silently self-capping.
    requested_ceiling = timeout_seconds
    timeout_seconds = _clamp_wait_ceiling(timeout_seconds)

    # Clamp-state loudness: when the target declares no ceiling the consumed
    # wait is bounded by the finite no-ceiling fallback, and when the seam
    # cannot establish a foreground window it fails closed to the smallest
    # target window's bound. Warn once per resolve and tag every post-wait
    # envelope with the clamp state, so neither fallback is silent. The
    # upward ratchet below is untouched — it still compares against the
    # PRE-clamp requested ceiling, keeping the learned ``ci:wait`` value honest.
    clamp_state: dict[str, str] = {}
    if _MAX_INNER_WAIT_SECONDS is None:
        print(
            'Warning: active target declares no harness Bash ceiling — '
            'bounding ci wait to the finite fallback inner ceiling '
            f'({NO_CEILING_FALLBACK_INNER_SECONDS}s); a still-running CI '
            'resolves to deadline_exceeded re-poll inside the clamp.',
            file=sys.stderr,
        )
        clamp_state = {'clamp_state': 'no-ceiling-fallback'}
    elif _UNKNOWN_WINDOW_FALLBACK_ENGAGED:
        print(
            'Warning: active target foreground window could not be established — '
            'bounding ci wait to the finite unknown-window fail-closed inner ceiling '
            f'({_MAX_INNER_WAIT_SECONDS}s, the smallest target window less the outer buffer and one second); '
            'a still-running CI resolves to deadline_exceeded re-poll inside the clamp.',
            file=sys.stderr,
        )
        clamp_state = {'clamp_state': 'unknown-window-fallback'}

    head_sha = head_fn(worktree_path)

    # Cache hit?
    cached = _read_cache(plan_id)
    if cached is not None and cached.get('head_sha') == head_sha and cached.get('ci_final_status') == 'success':
        return {
            'status': 'satisfied',
            'head_sha': head_sha,
            'ci_final_status': 'success',
        }

    # Cache miss (or stale) → run the bounded wait. Measure the wall-clock
    # elapsed around the wait with a monotonic clock so a deadline_exceeded
    # outcome can record the elapsed-at-deadline (≥ the current ceiling) and
    # feed the upward ratchet.
    wait_started = clock()
    wait_result = wait_fn(plan_id, pr_number, timeout_seconds, worktree_path)
    elapsed_at_deadline = max(0, int(clock() - wait_started))

    # Interpret the wait envelope. The ``failing_checks`` and
    # ``wait_outcome`` fields are forwarded verbatim from ``ci wait`` so
    # downstream consumers can classify the failure without re-fetching.
    final_status = wait_result.get('final_status')
    envelope_status = wait_result.get('status')
    failing_checks = wait_result.get('failing_checks') or []
    wait_outcome = wait_result.get('wait_outcome') or 'completed'

    if envelope_status == 'success' and final_status == 'success':
        _write_cache(plan_id, head_sha, 'success')
        # Record the observed CI duration so the ci:wait timeout adapts to
        # real run lengths the way build-command timeouts do. The wait
        # envelope carries ``duration_sec`` (see ci checks wait contract);
        # a missing/non-int value simply skips the adaptive update.
        observed = wait_result.get('duration_sec')
        try:
            observed_int = int(observed)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            observed_int = None
        if observed_int is not None and observed_int > 0:
            timeout_set_fn(observed_int)
        return {
            'status': 'wait_succeeded',
            'head_sha': head_sha,
            'ci_final_status': 'success',
            **clamp_state,
        }

    if envelope_status == 'success' and final_status == 'failure':
        # A red run whose non-passing rows are ALL registered review-bot status
        # contexts is not a CI failure — the review gate owns those, and reporting
        # it red sends the dispatcher into a triage pass with nothing to triage.
        if _all_failing_are_review_bot_checks(failing_checks, plan_id, worktree_path, roster_runner):
            _write_cache(plan_id, head_sha, 'success')
            return {
                'status': 'wait_succeeded',
                'head_sha': head_sha,
                'ci_final_status': 'success',
                'review_bot_checks': failing_checks,
                'bot_only_red': True,
                **clamp_state,
            }
        # CI ran to completion and failed. Do not cache.
        return {
            'status': 'wait_failed',
            'head_sha': head_sha,
            'ci_final_status': 'failure',
            'failing_checks': failing_checks,
            'wait_outcome': wait_outcome,
            'mode': mode,
            **clamp_state,
        }

    if envelope_status == 'success' and final_status == 'none':
        # CI never produced any checks. Distinct from real failure so the
        # dispatcher can surface "no CI configured" vs "CI ran red".
        return {
            'status': 'wait_failed',
            'head_sha': head_sha,
            'ci_final_status': 'no_checks',
            'failing_checks': [],
            'wait_outcome': wait_outcome,
            'mode': mode,
            **clamp_state,
        }

    # Timeout or any other non-success envelope. ``ci wait`` carries
    # ``wait_outcome: deadline_exceeded`` and ``failing_checks`` enumerating
    # the still-running checks at the deadline.
    #
    # Record the elapsed-at-deadline so the ``ci:wait`` ceiling self-corrects
    # UPWARD. This is the fix for the starved ratchet: when the ceiling is
    # below the true CI duration, every wait hits ``deadline_exceeded`` before
    # CI completes, so the success-path record never fires. By feeding the
    # measured elapsed into the SAME ``timeout_set`` call, ``
    # compute_weighted_timeout`` (HIGHER_WEIGHT 0.80) lifts the persisted
    # ``ci:wait`` value each finalize and the next ceiling (``persisted ×
    # SAFETY_MARGIN 1.25``) grows with it, until it exceeds the true CI
    # duration and a real success records the exact value. When the wait
    # envelope surfaces the provider's true check-run duration (``duration_sec``)
    # prefer it — it collapses the geometric ratchet to a single step.
    #
    # The elapsed guard compares against ``requested_ceiling`` (the PRE-clamp
    # value), never the clamped ``timeout_seconds``. Once the requested
    # ceiling sits above the harness clamp, the wait can only ever consume the
    # clamped window, so an elapsed-vs-clamped comparison would record a value
    # strictly BELOW the persisted one on every single run and ratchet the
    # learned value DOWN. Comparing against the requested ceiling makes the
    # guard record only genuinely at-or-above-request observations, and stay
    # silent (leaving the learned value untouched) when the clamp is what
    # ended the wait.
    provider_duration = wait_result.get('duration_sec')
    try:
        provider_duration_int = int(provider_duration)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        provider_duration_int = None
    if provider_duration_int is not None and provider_duration_int > 0:
        timeout_set_fn(provider_duration_int)
    elif elapsed_at_deadline >= requested_ceiling and elapsed_at_deadline > 0:
        # Only record when the wait actually consumed the full REQUESTED
        # ceiling — a spurious immediate non-success envelope (e.g. an
        # executor crash), or a wait cut short by the harness clamp, must NOT
        # pull the ratchet down with a sub-request observation.
        timeout_set_fn(elapsed_at_deadline)

    # A lapse over a run that is simply still going is not a failure. In
    # consume-failures mode it is answered wait_pending so the caller waits
    # again and no timeout finding is filed, while the cumulative wait consumed
    # for this HEAD is below the total budget and only while the record can be
    # written. A deadline wait consumed at least the clamped timeout it was
    # issued; if the measured elapsed overran it, record the real overrun so a
    # changed window or requested timeout cannot revalue earlier lapses.
    # Strict mode, and so the per-signal arms that delegate here in strict
    # mode, keep the wait_failed answer below.
    if mode == 'consume-failures' and _is_lapse_over_running_checks(wait_outcome, failing_checks):
        rewait_bound = _max_pending_rewails(timeout_seconds)
        consumed_this_lapse = max(elapsed_at_deadline, timeout_seconds)
        recorded = _record_lapse(plan_id, head_sha, consumed_this_lapse)
        if recorded is not None:
            lapse_count, consumed_seconds = recorded
            if consumed_seconds < _TOTAL_CI_WAIT_BUDGET_SECONDS:
                return {
                    'status': 'wait_pending',
                    'head_sha': head_sha,
                    'ci_final_status': None,
                    'running_checks': failing_checks,
                    'rewait_number': lapse_count,
                    'rewait_bound': rewait_bound,
                    'consumed_seconds': consumed_seconds,
                    'wait_outcome': wait_outcome,
                    'mode': mode,
                    **clamp_state,
                }

    return {
        'status': 'wait_failed',
        'head_sha': head_sha,
        'ci_final_status': 'timeout',
        'failing_checks': failing_checks,
        'wait_outcome': wait_outcome or 'deadline_exceeded',
        'mode': mode,
        **clamp_state,
    }


def _resolve_signal_arm(
    signal_arm: str,
    plan_id: str,
    worktree_path: str,
    pr_number: int,
    *,
    timeout_seconds: int | None,
    ci_wait_runner,
    git_head_resolver,
    timeout_get_runner,
    timeout_set_runner,
    monotonic_clock,
) -> dict:
    """Resolve the per-signal FIND-gate precondition for a producer arm.

    Unlike the legacy ``ci``-arm path (which gates a consumer step on GLOBAL
    CI green), the per-signal gate keys on the named producer arm's OWN
    terminal state, mirroring the ``_ci_barrier``
    ``settled`` / ``failed`` / ``pending`` vocabulary:

    * A terminal arm (``settled`` OR ``failed``) yields ``arm_proceed`` so the
      producer's FIND runs. A ``failed`` arm STILL proceeds — a red gate is
      exactly when that producer's findings exist (the TokenSheriff-572
      deadlock fix: the old global-CI gate skipped the FIND on the very signal
      it should have consumed).
    * A ``pending`` arm (the underlying ``ci wait`` did not reach a terminal
      state within the budget) yields ``arm_pending`` so the dispatcher waits
      and re-polls on re-entry.

    The gate decision (proceed vs wait) keys ONLY on terminal-ness — it never
    inspects ``failing_checks[]`` to reclassify a red gate, per the request
    exclusion. The two producer arms differ only in how a terminal-but-red CI
    is LABELLED, reflecting each signal's own dependence on CI colour:

    * ``review`` — the review-bot comment snapshot is stable once CI has
      merely FINISHED, regardless of pass/fail, so a terminal poll is always
      ``settled``. A red CI unrelated to the review signal no longer skips the
      comment FIND.
    * ``sonar`` — the arm mirrors the analysis gate: ``settled`` on CI
      success, ``failed`` on a terminal-but-red poll (new-code findings exist
      exactly then). Either way it proceeds to FIND.

    Implemented by delegating to :func:`resolve` (the legacy resolver, whose
    behaviour is unchanged) to run the bounded ``ci wait`` — reusing its cache,
    timeout sourcing, and upward-ratchet machinery verbatim — then re-mapping
    its terminal envelope onto the per-arm verdict.
    """
    inner = resolve(
        plan_id=plan_id,
        worktree_path=worktree_path,
        pr_number=pr_number,
        timeout_seconds=timeout_seconds,
        ci_wait_runner=ci_wait_runner,
        git_head_resolver=git_head_resolver,
        timeout_get_runner=timeout_get_runner,
        timeout_set_runner=timeout_set_runner,
        monotonic_clock=monotonic_clock,
    )
    head_sha = inner['head_sha']
    ci_final_status = inner.get('ci_final_status')
    inner_status = inner['status']
    clamp_state_suffix = {'clamp_state': inner['clamp_state']} if 'clamp_state' in inner else {}

    # CI reached a green terminal state → the arm settled cleanly → proceed.
    if inner_status in ('satisfied', 'wait_succeeded'):
        return {
            'status': 'arm_proceed',
            'signal_arm': signal_arm,
            'arm_state': 'settled',
            'head_sha': head_sha,
            'ci_final_status': ci_final_status,
            **clamp_state_suffix,
        }

    # inner_status == 'wait_failed'. A timeout means CI never reached a
    # terminal state within the budget → the arm is still pending → wait.
    if ci_final_status == 'timeout':
        return {
            'status': 'arm_pending',
            'signal_arm': signal_arm,
            'arm_state': 'pending',
            'head_sha': head_sha,
            'ci_final_status': ci_final_status,
            'wait_outcome': inner.get('wait_outcome', 'deadline_exceeded'),
            'failing_checks': inner.get('failing_checks', []),
            **clamp_state_suffix,
        }

    # ci_final_status in ('failure', 'no_checks'): CI reached a terminal state
    # but the gate is red. The arm is TERMINAL → proceed to FIND regardless;
    # only the label differs per arm (see docstring).
    arm_state = 'failed' if signal_arm == 'sonar' else 'settled'
    return {
        'status': 'arm_proceed',
        'signal_arm': signal_arm,
        'arm_state': arm_state,
        'head_sha': head_sha,
        'ci_final_status': ci_final_status,
        'failing_checks': inner.get('failing_checks', []),
        'wait_outcome': inner.get('wait_outcome', 'completed'),
        **clamp_state_suffix,
    }


# ---------------------------------------------------------------------------
# CLI surface
# ---------------------------------------------------------------------------


def cmd_resolve(args: argparse.Namespace) -> int:
    """CLI wrapper around :func:`resolve` — emits TOON, returns exit 0."""
    try:
        result = resolve(
            plan_id=args.plan_id,
            worktree_path=args.worktree_path,
            pr_number=args.pr_number,
            timeout_seconds=args.timeout,
            mode=args.mode,
            signal_arm=args.signal_arm,
        )
    except RuntimeError as exc:
        payload = {
            'status': 'error',
            'error': str(exc),
        }
        print(serialize_toon(payload))
        return 1
    print(serialize_toon(result))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse parser with a single ``resolve`` subcommand."""
    parser = argparse.ArgumentParser(
        description=(
            'Resolve the ci-complete precondition for the current HEAD. '
            'Consulted inline by the phase-6-finalize dispatcher before '
            'dispatching any step that declares requires: [ci-complete] '
            'in its frontmatter.'
        ),
        allow_abbrev=False,
    )
    sub = parser.add_subparsers(dest='command_name', required=True)

    resolve_parser = sub.add_parser(
        'resolve',
        help='Resolve the precondition for the current HEAD',
        allow_abbrev=False,
    )
    resolve_parser.add_argument(
        '--plan-id',
        required=True,
        dest='plan_id',
        help='Plan identifier (locates the cache file)',
    )
    resolve_parser.add_argument(
        '--worktree-path',
        required=True,
        dest='worktree_path',
        help='Absolute path to the active git worktree root',
    )
    resolve_parser.add_argument(
        '--pr-number',
        required=True,
        dest='pr_number',
        type=int,
        help='PR number to wait on (resolved by the dispatcher)',
    )
    resolve_parser.add_argument(
        '--timeout',
        type=int,
        default=None,
        help=(
            'ci wait --timeout ceiling in seconds. When omitted, the '
            'ceiling is sourced from run-configuration.json under the '
            f'command key {_CI_WAIT_TIMEOUT_KEY!r}, falling back to '
            f'{DEFAULT_CI_WAIT_TIMEOUT_SECONDS}s when no value is '
            'persisted. Any value — explicit or sourced — is clamped to at '
            f'most {_MAX_INNER_WAIT_SECONDS}s so the outer wait deadline '
            "stays strictly below the active target's foreground window "
            '(and therefore its per-call Bash ceiling).'
        ),
    )
    resolve_parser.add_argument(
        '--mode',
        choices=('strict', 'consume-failures'),
        default='strict',
        dest='mode',
        help=(
            'Precondition mode for the global ci-complete (ci-arm) path — '
            "ignored when --signal-arm names a producer arm. 'strict' "
            '(default) short-circuits the consumer step on wait_failed. '
            "'consume-failures' is used by ci-verify — wait_failed threads "
            'the envelope through to the consumer body without short-'
            'circuiting, and a wait that lapses over a still-running CI run '
            f'returns wait_pending while the cumulative consumed wait for the '
            f'HEAD is below the ~38 min budget (nominal bound: {MAX_PENDING_REWAITS} '
            're-waits at the current clamp). See phase-6-finalize/standards/ci-verify.md.'
        ),
    )
    resolve_parser.add_argument(
        '--signal-arm',
        choices=('ci', 'review', 'sonar'),
        default=None,
        dest='signal_arm',
        help=(
            "Producer arm to gate the FIND step on. Omitted (or 'ci') "
            'resolves the legacy global ci-complete precondition honouring '
            "--mode. 'review' / 'sonar' gate on that arm's own terminal "
            'state (settled|failed proceed to FIND, pending waits) rather '
            'than global CI green — a red arm STILL proceeds because its '
            'findings exist exactly then. See the module docstring.'
        ),
    )
    resolve_parser.set_defaults(func=cmd_resolve)

    return parser


def main() -> int:
    """Parse args and dispatch to the selected subcommand handler."""
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == '__main__':
    sys.exit(main())


# JSON helper export for use by callers that prefer dict-level integration
# over TOON parsing of the CLI output (e.g., other Python scripts within
# the same dispatcher process).
__all__ = [
    'CI_WAIT_OUTER_BUFFER_SECONDS',
    'DEFAULT_CI_WAIT_TIMEOUT_SECONDS',
    'MAX_PENDING_REWAITS',
    'resolve',
]


def _json_dump(result: dict) -> str:  # pragma: no cover — diagnostic only
    """Diagnostic helper for debugging cache contents."""
    return json.dumps(result, indent=2, sort_keys=True)
