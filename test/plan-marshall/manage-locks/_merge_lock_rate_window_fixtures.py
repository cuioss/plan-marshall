#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared preamble for the ``merge lock rate window`` test modules.

Holds the module-level loads, constants and helpers the modules beside it
import. Below, verbatim, is the docstring of the module they were split from:

Tests for the ``merge_lock.py`` ``rate-window`` verbs — the cross-plan claim on
ONE review bot's rate window, co-tenanting the merge-lock store.

Contract under test (manage-locks/SKILL.md § "The rate window shares the STORE,
never the MUTEX" + § Canonical invocations → ``merge_lock — rate-window {claim,
check,release}``):

* **TOCTOU-safe claim** — the claim mutation runs inside the shared
  :func:`_locks_core.rmw_json` critical section, so N concurrent claimers on the
  same ``bot_kind`` produce exactly ONE holder; the rest are ``blocked``.
* **Idempotent for the self-holder** — a re-claim by the current holder renews the
  same record in place rather than contending or creating a second claim.
* **Holder-liveness reclamation** — a claim whose recorded holder no longer
  corresponds to a live plan is reclaimable (reusing the shared
  :func:`_locks_core.holder_is_dead` predicate); a LIVE holder's unexpired window
  is not.
* **Expiry reclamation** — an elapsed window is reclaimable even when its holder
  is live: the window, not the plan, is what the claim guards.
* **Recursion cap** — a plan may generate at most ``attempt_cap`` recovery events
  per bot; the attempt past the cap is REFUSED with an explicit
  ``recovery_cap_exhausted`` verdict and mutates nothing. The counter is scoped to
  the PLAN (not the PR, so a close-and-reopen cycle cannot restart it) and SURVIVES
  a release, so releasing and re-claiming cannot reset the cap.
* **Non-mutating check** — ``check`` never writes the store; it reports the
  window's own observable state (``expired`` / ``seconds_remaining``), which is
  what the recovery sequence polls between paced sleeps and what gates the
  trigger-comment fallback.
* **Store co-tenancy, NOT mutex coupling** — a rate-window claim leaves the
  ``waiting`` FIFO list and ``merge.lock`` untouched, and a merge acquire/release
  round-trip leaves ``rate_windows`` intact (the sibling-key-preservation
  invariant; its merge-side half lives in
  ``test_manage_locks_merge_lock*.py``).
* **Degraded-state tolerance** — a corrupt or absent ``rate_windows`` value
  degrades to an empty mapping and is rebuilt rather than crashing.

Isolation: every test runs against an isolated ``PLAN_BASE_DIR`` staged under
``tmp_path`` so the suite never contends for the real
``.plan/local/merge-queue.json`` under ``-n auto``.
"""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path

import pytest
from _manage_locks_fixtures import _make_live_plan

from conftest import get_script_path, load_script_module

merge_lock = load_script_module('plan-marshall', 'manage-locks', 'merge_lock.py', 'merge_lock_rate_window_under_test')

# The real CLI entry point. The Namespace-driven helpers below bypass argparse,
# so anything the SHIPPED command line decides — which flags exist, and what a
# flag defaults to when the caller omits it — is only observable by driving this.
SCRIPT_PATH = get_script_path('plan-marshall', 'manage-locks', 'merge_lock.py')

# The cap the ``rate-window`` CLI ships as ``--attempt-cap``'s default, READ OFF the
# module rather than restated: the helpers below forward it on every verb, so a
# Namespace-driven test sees the same attribute argparse would have produced. A test
# that needs a narrower cap passes its own rather than reaching for a second helper,
# and a test that pins the DEFAULT must go through the CLI (see TestRateWindowCli).
_DEFAULT_ATTEMPT_CAP = merge_lock._DEFAULT_RECOVERY_ATTEMPT_CAP


def _read_store(queue_path: Path) -> dict:
    """Read the persisted merge-queue store as a dict ('{}' when absent)."""
    if not queue_path.exists():
        return {}
    data: dict = json.loads(queue_path.read_text(encoding='utf-8'))
    return data


def _claim(
    plan_id: str,
    bot_kind: str = 'coderabbit',
    pr_number: int = 42,
    window_seconds: float = 3600.0,
    attempt_cap: int = _DEFAULT_ATTEMPT_CAP,
) -> dict:
    result: dict = merge_lock.run_rate_window(
        Namespace(
            action='claim',
            plan_id=plan_id,
            bot_kind=bot_kind,
            pr_number=pr_number,
            window_seconds=window_seconds,
            attempt_cap=attempt_cap,
        )
    )
    return result


def _check(
    plan_id: str,
    pr_number: int,
    bot_kind: str = 'coderabbit',
    attempt_cap: int = _DEFAULT_ATTEMPT_CAP,
) -> dict:
    """``pr_number`` is REQUIRED: ``check`` counts attempts against the caller's PR."""
    result: dict = merge_lock.run_rate_window(
        Namespace(
            action='check',
            plan_id=plan_id,
            bot_kind=bot_kind,
            pr_number=pr_number,
            attempt_cap=attempt_cap,
        )
    )
    return result


def _release(plan_id: str, bot_kind: str = 'coderabbit', attempt_cap: int = _DEFAULT_ATTEMPT_CAP) -> dict:
    result: dict = merge_lock.run_rate_window(
        Namespace(action='release', plan_id=plan_id, bot_kind=bot_kind, attempt_cap=attempt_cap)
    )
    return result


@pytest.fixture
def isolated_base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Stage an isolated PLAN_BASE_DIR under tmp_path.

    Mirrors ``test_manage_locks_merge_lock*.py``'s fixture: the rate-window state
    lives in the SAME main-anchored store the FIFO admission queue uses, so both
    resolve to ``<base>/merge-queue.json``.
    """
    base = tmp_path / 'main' / '.plan' / 'local'
    (base / 'plans').mkdir(parents=True)
    monkeypatch.setenv('PLAN_BASE_DIR', str(base))
    return {
        'base': base,
        'lock_path': base / 'merge.lock',
        'queue_path': base / 'merge-queue.json',
    }
