#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the ACCOUNT-SCOPE axis of a refusal, and the recovery it removes.

A quota refusal names a limit on one of two scopes: the pull request, which a
close-and-reopen resets, or the bot's ACCOUNT, which no PR-level move touches. The
axis is declared per bot in its registry record (``refusal_quota_scope_patterns``,
the overlay on ``refusal_patterns``), observed per refusal by
``_github_pr.refusal_quota_scope``, and consumed by exactly one arm of
``github_re_review.resolve_recovery_action``: the elapsed-claim arm that would
otherwise answer ``close_and_reopen``.

What this module pins:

* the observed scope reaches the producer's record and the selector's verdict;
* an ``account`` scope displaces ``close_and_reopen`` into the ordinary
  not-awaitable escalation, with its own reason;
* the per-PR default — explicit, and omitted — keeps close-and-reopen, so no caller
  that predates the field loses a recovery;
* the scope moves ONLY that arm: a window that is still open is still awaited.

The bot population is derived from ``bot_registry`` rather than hard-coded, so a bot
reclassified in a standards doc is swept here automatically.
"""

from __future__ import annotations

import importlib
import sys

importlib.import_module('github_ops')
import _github_pr  # noqa: E402
import bot_registry  # noqa: E402
import github_re_review  # noqa: E402
import pytest  # noqa: E402
from _github_pr import _detect_rate_limited_bots, refusal_quota_scope  # noqa: E402

from conftest import get_script_path, run_script  # noqa: E402

_SCRIPT_PATH = get_script_path('plan-marshall', 'workflow-integration-github', 'github_re_review.py')

_ATTEMPTS_REMAINING = 2

#: A refusal shape the STRUCTURAL arm reads and no bot's account overlay matches,
#: so it observes the default scope rather than a declared one.
_STRUCTURAL_QUOTA_NOTICE = (
    '> [!WARNING] > ## Usage limit reached > '
    'This reviewer has reached its usage limit. Reviews will resume after the limit resets.'
)


def _account_scoped_bots() -> list[str]:
    bots = [bot for bot in bot_registry.bot_kinds() if bot_registry.refusal_quota_scope_patterns(bot)]
    assert bots, 'no registered bot declares an account-scoped refusal — this suite has no subject'
    return bots


def _awaitable_account_bot() -> str:
    """An account-scoped bot whose refusals reopen on their own — the only class with window arms."""
    awaitable = [
        bot
        for bot in _account_scoped_bots()
        if bot_registry.is_awaitable_refusal_class(bot_registry.rate_limit_class(bot))
        if bot_registry.trigger_semantics(bot) == bot_registry.TRIGGER_SEMANTICS_REQUIRES_EXPLICIT_TRIGGER
    ]
    assert awaitable, 'no awaitable account-scoped bot declares an explicit trigger — the elapsed arm is unreachable'
    return awaitable[0]


def _comment(bot_kind: str, body: str) -> dict:
    login = bot_registry.login_to_bot_kind()
    author = next((name for name, kind in login.items() if kind == bot_kind), bot_kind)
    return {'author': f'{author}[bot]', 'body': body, 'created_at': '2026-01-09T00:00:00Z'}


def _elapsed_claim_verdict(bot_kind: str, **kwargs) -> dict:
    """The selector's verdict for a bot that dropped a request and whose window elapsed."""
    return github_re_review.resolve_recovery_action(
        bot_kind,
        cause=_github_pr.REFUSAL_CAUSE_QUOTA,
        window_expired=True,
        attempts_remaining=_ATTEMPTS_REMAINING,
        review_on_record=github_re_review.REVIEW_ON_RECORD_ABSENT,
        **kwargs,
    )


class TestTheObservedScope:
    def test_the_declared_account_notice_is_observed_as_account(self):
        """Each declared marker reaches the producer's record as the account scope."""
        for bot in _account_scoped_bots():
            for marker in bot_registry.refusal_quota_scope_patterns(bot):
                detected = _detect_rate_limited_bots([_comment(bot, f'Sorry — {marker}.')])

                assert detected, (bot, marker)
                assert detected[0]['quota_scope'] == _github_pr.REFUSAL_QUOTA_SCOPE_ACCOUNT, (bot, marker)

    def test_a_notice_outside_the_overlay_observes_the_per_pr_default(self):
        """Matched control: only a DECLARED account wording is an account-scoped refusal."""
        for bot in bot_registry.bot_kinds():
            detected = _detect_rate_limited_bots([_comment(bot, _STRUCTURAL_QUOTA_NOTICE)])

            assert detected, bot
            assert detected[0]['quota_scope'] == _github_pr.REFUSAL_QUOTA_SCOPE_PER_PR, bot

    def test_an_unregistered_bot_observes_the_per_pr_default(self):
        """No registry record means no declaration, so nothing says the limit outlives the PR."""
        assert refusal_quota_scope('You have exceeded your rate limit.', None) == _github_pr.REFUSAL_QUOTA_SCOPE_PER_PR

    def test_the_overlay_cannot_scope_a_refusal_the_detection_layer_does_not_recognise(self):
        """The subset invariant: a scope marker outside ``refusal_patterns`` is dropped."""
        for bot in bot_registry.bot_kinds():
            assert set(bot_registry.refusal_quota_scope_patterns(bot)) <= set(bot_registry.refusal_patterns(bot)), bot


class TestTheElapsedClaimArm:
    def test_an_account_scoped_refusal_does_not_take_close_and_reopen(self):
        """The delivered behaviour: the operator decides instead of a PR number being spent.

        The recovery had run close-and-reopen three times over four PR numbers before
        this arm existed — a move that resets nothing on an account-wide allowance.
        """
        verdict = _elapsed_claim_verdict(_awaitable_account_bot(), quota_scope=_github_pr.REFUSAL_QUOTA_SCOPE_ACCOUNT)

        assert verdict['action'] == github_re_review.RECOVERY_ACTION_ESCALATE_NOT_AWAITABLE, verdict
        assert verdict['reason'] == 'account_scoped_quota'
        assert verdict['quota_scope'] == _github_pr.REFUSAL_QUOTA_SCOPE_ACCOUNT

    @pytest.mark.parametrize('scope', [_github_pr.REFUSAL_QUOTA_SCOPE_PER_PR, ''])
    def test_a_per_pr_or_unobserved_scope_keeps_close_and_reopen(self, scope):
        """Matched control, both ways a caller can express "not observed as account"."""
        verdict = _elapsed_claim_verdict(_awaitable_account_bot(), quota_scope=scope)

        assert verdict['action'] == github_re_review.RECOVERY_ACTION_CLOSE_AND_REOPEN, verdict
        assert verdict['reason'] == 'claim_window_elapsed'

    def test_the_scope_moves_only_the_pr_move_not_the_wait(self):
        """An OPEN window is still awaited: the scope answers "can a PR move reset it?", not "is it open?"."""
        verdict = github_re_review.resolve_recovery_action(
            _awaitable_account_bot(),
            cause=_github_pr.REFUSAL_CAUSE_QUOTA,
            quota_scope=_github_pr.REFUSAL_QUOTA_SCOPE_ACCOUNT,
            window_expired=False,
            attempts_remaining=_ATTEMPTS_REMAINING,
        )

        assert verdict['action'] == github_re_review.RECOVERY_ACTION_AWAIT_WINDOW, verdict

    def test_the_scope_moves_nothing_before_the_window_is_read(self):
        """The first-pass consult has no window observation, so it stays unmeasured."""
        verdict = github_re_review.resolve_recovery_action(
            _awaitable_account_bot(),
            cause=_github_pr.REFUSAL_CAUSE_QUOTA,
            quota_scope=_github_pr.REFUSAL_QUOTA_SCOPE_ACCOUNT,
        )

        assert verdict['action'] == github_re_review.RECOVERY_ACTION_UNMEASURED, verdict
        assert verdict['reason'] == 'no_window_observation'


class TestTheShippedCliSurface:
    def test_the_quota_scope_flag_reaches_the_derivation(self, monkeypatch, capsys):
        """The shipped flag is the one a workflow forwards; a Namespace-only test cannot see it."""
        from toon_parser import parse_toon

        bot = _awaitable_account_bot()
        monkeypatch.setattr(
            sys,
            'argv',
            [
                'github_re_review.py',
                'recovery-action',
                '--bot-kind',
                bot,
                '--cause',
                'quota',
                '--quota-scope',
                'account',
                '--window-expired',
                'true',
                '--attempts-remaining',
                str(_ATTEMPTS_REMAINING),
                '--review-on-record',
                github_re_review.REVIEW_ON_RECORD_ABSENT,
            ],
        )

        rc = github_re_review.main()

        assert rc == 0
        parsed = parse_toon(capsys.readouterr().out)
        assert parsed['action'] == github_re_review.RECOVERY_ACTION_ESCALATE_NOT_AWAITABLE, parsed
        assert parsed['reason'] == 'account_scoped_quota'

    def test_the_help_advertises_the_flag(self):
        """``--help`` is the surface a caller reads before choosing the flag."""
        result = run_script(_SCRIPT_PATH, 'recovery-action', '--help')

        assert result.returncode == 0, result.stderr
        assert '--quota-scope' in result.stdout
