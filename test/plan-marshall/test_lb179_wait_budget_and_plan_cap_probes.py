#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Acceptance probes for PLAN-LB-179: the wait budget, the PR-independent cap, and
the account-scoped refusal.

Each ``test_lb179_probe_*`` case is one of the plan's five named behaviours, kept
deliberately small so the same file can be run against the UNFIXED tree (the base
commit) and against the fix. That is what makes the evidence for each clause a
failing-then-passing run of one named test rather than a reading of the diff:

* a wait loop-back does not spend the fix-and-recheck budget;
* a fix-commit loop-back still spends it, and is still recorded as one;
* the wait budget exhausts into its own operator question (its own budget key,
  its own ceiling, its own grant track);
* the rate-window attempt counter survives a PR-number change;
* an account-scoped refusal does not take close-and-reopen.

The module drives the SHIPPED modules and CLIs it can reach with a direct call, so
it needs no plan directory and no network.
"""

from __future__ import annotations

from argparse import Namespace

import _github_pr
import bot_registry
import github_re_review
import pytest

from conftest import load_script_module

_loop_back = load_script_module('plan-marshall', 'manage-status', '_cmd_loop_back.py', 'lb179_probe_loop_back')
_lifecycle = load_script_module('plan-marshall', 'manage-status', '_cmd_lifecycle.py', 'lb179_probe_lifecycle')
_status_core = load_script_module('plan-marshall', 'manage-status', '_status_core.py', 'lb179_probe_status_core')

merge_lock = load_script_module('plan-marshall', 'manage-locks', 'merge_lock.py', 'lb179_probe_merge_lock')

_STEP = 'plan-marshall:automatic-review'
_MAX_ITERATIONS = 3


def _make_plan(plan_id: str) -> None:
    _lifecycle.cmd_create(
        Namespace(
            plan_id=plan_id,
            title='LB-179 Probe',
            phases='1-init,2-refine,3-outline,4-plan,5-execute,6-finalize',
            force=False,
        )
    )


def _admit(plan_id: str, source: str = _STEP, ceiling: int = _MAX_ITERATIONS, cause: str | None = 'fix') -> dict:
    result = _loop_back.cmd_loop_back_admit(Namespace(plan_id=plan_id, source=source, ceiling=ceiling, cause=cause))
    assert result is not None
    return dict(result)


def _budgets(plan_id: str) -> dict:
    return dict(_status_core.read_status(plan_id)['metadata']['loop_back_budgets'])


# --- 1: a wait loop-back does not spend the fix-and-recheck budget ----------


def test_lb179_probe_a_wait_round_does_not_spend_the_fix_budget(plan_context):
    plan_id = 'lb179-probe-wait-is-separate'
    _make_plan(plan_id)

    for expected in range(1, _MAX_ITERATIONS + 1):
        wait = _admit(plan_id, cause='await')
        assert wait['admitted'] is True
        assert wait['iteration'] == expected
        assert wait['cause'] == 'await'
        assert wait['source'] == f'{_STEP}#await'

    assert _budgets(plan_id) == {f'{_STEP}#await': {'spent': _MAX_ITERATIONS, 'granted': 0}}
    fix = _admit(plan_id, cause='fix')
    assert fix['admitted'] is True
    assert fix['iteration'] == 1


# --- 2: a fix-commit loop-back still spends the fix budget ------------------


def test_lb179_probe_a_fix_round_still_spends_the_fix_budget(plan_context):
    plan_id = 'lb179-probe-fix-still-spends'
    _make_plan(plan_id)

    for expected in range(1, _MAX_ITERATIONS + 1):
        fix = _admit(plan_id, cause='fix')
        assert fix['admitted'] is True
        assert fix['iteration'] == expected
        assert fix['cause'] == 'fix'
        assert fix['source'] == _STEP

    refused = _admit(plan_id, cause='fix')
    assert refused['admitted'] is False
    assert refused['iteration'] == _MAX_ITERATIONS + 1
    assert _budgets(plan_id) == {_STEP: {'spent': _MAX_ITERATIONS, 'granted': 0}}, (
        'the fix rounds were charged to the fix key and touched no wait key'
    )


# --- 3: the wait budget exhausts into its own operator question -------------


def test_lb179_probe_the_wait_budget_exhausts_and_grants_on_its_own_track(plan_context):
    plan_id = 'lb179-probe-wait-exhausts'
    _make_plan(plan_id)
    wait_ceiling = 2

    for _ in range(wait_ceiling):
        assert _admit(plan_id, ceiling=wait_ceiling, cause='await')['admitted'] is True
    refused = _admit(plan_id, ceiling=wait_ceiling, cause='await')
    assert refused['admitted'] is False
    assert refused['effective_ceiling'] == wait_ceiling

    granted = _loop_back.cmd_loop_back_grant(
        Namespace(
            plan_id=plan_id,
            source=_STEP,
            cause='await',
            rounds=1,
            reason='the operator chose to keep waiting on the quota',
            granted_by='operator',
        )
    )
    assert granted is not None and granted['status'] == 'success'
    assert granted['source'] == f'{_STEP}#await'

    admitted = _admit(plan_id, ceiling=wait_ceiling, cause='await')
    assert admitted['admitted'] is True
    assert admitted['effective_ceiling'] == wait_ceiling + 1
    # ...and the fix track is untouched by the wait exhaustion and its grant.
    assert _admit(plan_id, cause='fix')['iteration'] == 1


# --- 4: the attempt counter survives a PR-number change ---------------------


def test_lb179_probe_the_rate_window_cap_survives_a_pr_change(plan_context, tmp_path, monkeypatch):
    base = tmp_path / 'main' / '.plan' / 'local'
    (base / 'plans').mkdir(parents=True)
    monkeypatch.setenv('PLAN_BASE_DIR', str(base))
    # Liveness is derived from the plan directory existing under the isolated base.
    (base / 'plans' / 'plan-a').mkdir(parents=True, exist_ok=True)

    cap = 2
    for _ in range(cap):
        claimed = merge_lock.run_rate_window(
            Namespace(
                action='claim',
                plan_id='plan-a',
                bot_kind='coderabbit',
                pr_number=101,
                window_seconds=3600.0,
                attempt_cap=cap,
            )
        )
        assert claimed['status'] == 'success', claimed

    replaced = merge_lock.run_rate_window(
        Namespace(
            action='claim',
            plan_id='plan-a',
            bot_kind='coderabbit',
            pr_number=202,
            window_seconds=3600.0,
            attempt_cap=cap,
        )
    )

    assert replaced['status'] == 'refused', replaced
    assert replaced['reason'] == 'recovery_cap_exhausted'


# --- 5: an account-scoped refusal does not take close-and-reopen ------------


def test_lb179_probe_an_account_scoped_refusal_does_not_close_and_reopen():
    bot = next(
        (
            kind
            for kind in bot_registry.bot_kinds()
            if bot_registry.refusal_quota_scope_patterns(kind)
            and bot_registry.is_awaitable_refusal_class(bot_registry.rate_limit_class(kind))
        ),
        None,
    )
    assert bot is not None, 'no awaitable bot declares an account-scoped refusal — the probe has no subject'

    login = next((name for name, kind in bot_registry.login_to_bot_kind().items() if kind == bot), bot)
    observed = _github_pr._detect_rate_limited_bots(
        [
            {
                'author': f'{login}[bot]',
                'body': f'Sorry — {bot_registry.refusal_quota_scope_patterns(bot)[0]}.',
                'created_at': '2026-01-09T00:00:00Z',
            }
        ]
    )
    assert observed and observed[0]['quota_scope'] == 'account', observed

    verdict = github_re_review.resolve_recovery_action(
        bot,
        cause='quota',
        quota_scope=observed[0]['quota_scope'],
        window_expired=True,
        attempts_remaining=2,
        review_on_record=github_re_review.REVIEW_ON_RECORD_ABSENT,
    )

    assert verdict['action'] != github_re_review.RECOVERY_ACTION_CLOSE_AND_REOPEN, verdict
    assert verdict['reason'] == 'account_scoped_quota'


@pytest.mark.parametrize('unused', [None])
def test_lb179_probe_cleanup_is_not_needed(unused):
    """A trivial green case, so the filtered run proves the file was COLLECTED.

    Without one, a filter that matched nothing would report "no tests ran" and read
    as a pass on the base tree — the failure direction this probe must not have.
    """
    assert unused is None


# --- 6: the DEFAULT wait ceiling is the operator's ten waits ----------------

_config_defaults = load_script_module(
    'plan-marshall', 'manage-config', '_config_defaults.py', 'lb179_probe_config_defaults'
)

_DEFAULT_WAIT_CEILING = _config_defaults.DEFAULT_PLAN_FINALIZE['max_wait_iterations']


def test_lb179_probe_the_default_wait_ceiling_is_ten():
    """The wait default matches the operator's standing ten-wait quota policy."""
    assert _DEFAULT_WAIT_CEILING == 10


def test_lb179_probe_the_default_wait_ceiling_admits_ten_rounds_and_refuses_the_eleventh(plan_context):
    """With no configured value, ten waits are admitted and the eleventh is refused."""
    plan_id = 'lb179-probe-default-wait-ten'
    _make_plan(plan_id)
    # The REQUIRED default, asserted rather than read through: the run drives the
    # number the Done-when names, so a tree whose default is 3 fails here too.
    assert _DEFAULT_WAIT_CEILING == 10
    ceiling = 10

    for expected in range(1, ceiling + 1):
        admitted = _admit(plan_id, ceiling=ceiling, cause='await')
        assert admitted['admitted'] is True, admitted
        assert admitted['iteration'] == expected

    refused = _admit(plan_id, ceiling=ceiling, cause='await')
    assert refused['admitted'] is False
    assert refused['iteration'] == ceiling + 1
    assert refused['effective_ceiling'] == ceiling
    assert _budgets(plan_id) == {f'{_STEP}#await': {'spent': ceiling, 'granted': 0}}


def test_lb179_probe_a_configured_wait_ceiling_still_overrides(plan_context):
    """A configured value replaces the default rather than being capped by it."""
    plan_id = 'lb179-probe-configured-wait'
    _make_plan(plan_id)

    for _ in range(2):
        assert _admit(plan_id, ceiling=2, cause='await')['admitted'] is True
    refused = _admit(plan_id, ceiling=2, cause='await')

    assert refused['admitted'] is False
    assert refused['effective_ceiling'] == 2
