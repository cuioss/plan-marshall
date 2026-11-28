#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2

"""Tests for the ``merge_lock.py`` rate window's PER-PLAN attempt ledger.

The recursion cap is scoped to ``(bot_kind, plan_id)`` while the store is keyed by
``bot_kind`` ALONE. It is deliberately NOT scoped to the PR: a close-and-reopen
recovery changes the PR number inside one plan, so a per-PR key restarted the count
at one on every replacement PR and the recovery could recurse by re-opening — the
observed four-PR, five-hour cycle this keying removes.

Its sections, in order:

* Cap survival across a PR change and a window takeover
* Isolation between plans
* Migration from the pre-ledger record shapes
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from _merge_lock_rate_window_fixtures import (
    _check,
    _claim,
    _make_live_plan,
    _read_store,
    _release,
    isolated_base,
)

#: A LOCAL cap, deliberately not the shipped default: what these tests assert is
#: that a count survives a PR change at all, and pinning the shipped number here
#: would make them a second, drifting statement of a value ``TestRateWindowCli``
#: already owns.
_CAP = 2


def _spend_the_cap(base: Path, plan_id: str, pr_number: int) -> None:
    """Claim until ``plan_id``'s budget is gone, through ``pr_number``."""
    _make_live_plan(base, plan_id)
    for _ in range(_CAP):
        assert _claim(plan_id, pr_number=pr_number, attempt_cap=_CAP)['status'] == 'success'
    assert _claim(plan_id, pr_number=pr_number, attempt_cap=_CAP)['status'] == 'refused'


# =============================================================================
# Cap survival across a PR change and a window takeover
# =============================================================================


class TestCapSurvivesAPrChangeAndATakeover:
    def test_a_replacement_pr_spends_the_same_plans_budget(self, isolated_base: dict) -> None:
        """The regression this keying exists for.

        Close-and-reopen produces a new PR number inside one plan. With a per-PR
        counter the replacement PR started at one, so the recovery could recurse
        indefinitely by re-opening the pull request. A refused claim on the new PR
        is the cap doing its job.
        """
        _spend_the_cap(isolated_base['base'], 'plan-a', 101)

        refused = _claim('plan-a', pr_number=202, attempt_cap=_CAP)

        assert refused['status'] == 'refused', refused
        assert refused['reason'] == 'recovery_cap_exhausted'
        assert refused['attempts'] == _CAP

    def test_check_agrees_across_a_pr_change(self, isolated_base: dict) -> None:
        """The read-before-act invariant survives the PR change too.

        A consumer polls ``check`` before deciding to recover. Were the two to
        compute the budget differently, the consumer would arm a recovery the cap
        forbids, or skip one it still allows.
        """
        _spend_the_cap(isolated_base['base'], 'plan-a', 101)
        _release('plan-a')

        observed = _check('plan-a', pr_number=202, attempt_cap=_CAP)

        assert observed['attempts_for_plan'] == _CAP, observed
        assert observed['attempts_remaining'] == 0

    def test_an_exhausted_plan_stays_refused_after_another_plan_claims_the_window(self, isolated_base: dict) -> None:
        """A takeover by another live plan must not erase the displaced plan's count."""
        _spend_the_cap(isolated_base['base'], 'plan-a', 101)
        _release('plan-a')
        _make_live_plan(isolated_base['base'], 'plan-b')

        assert _claim('plan-b', pr_number=202, attempt_cap=_CAP)['attempts'] == 1
        _release('plan-b')

        refused = _claim('plan-a', pr_number=101, attempt_cap=_CAP)

        assert refused['status'] == 'refused', refused
        assert refused['reason'] == 'recovery_cap_exhausted'
        assert refused['attempts'] == _CAP

    def test_every_claimed_plans_count_is_persisted_beside_the_record(self, isolated_base: dict) -> None:
        """The survival above is a STORED fact, not an in-memory one.

        Every verb reads the store fresh, so a count that survived only within one
        process would be gone by the next CLI invocation — which is how the recovery
        sequence actually runs.
        """
        _spend_the_cap(isolated_base['base'], 'plan-a', 101)
        _release('plan-a')
        _claim('plan-b', pr_number=202, attempt_cap=_CAP)

        record = _read_store(isolated_base['queue_path'])['rate_windows']['coderabbit']

        assert record['attempts_by_plan'] == {'plan-a': _CAP, 'plan-b': 1}, record
        # ...and the top-level field names the CURRENT holder, which is what
        # `check` / `claim` / `release` publish as `attempts`.
        assert record['plan_id'] == 'plan-b'
        assert record['attempts'] == 1

    def test_a_release_retains_the_plan_identity_and_the_whole_ledger(self, isolated_base: dict) -> None:
        """The recovery releases between attempts, so the count must outlive the release.

        Dropping ``plan_id`` on release would leave the next claim with no plan to
        charge the retained count to — the same bypass, one release later.
        """
        _spend_the_cap(isolated_base['base'], 'plan-a', 101)
        _release('plan-a')
        _claim('plan-b', pr_number=202, attempt_cap=_CAP)

        _release('plan-b')

        record = _read_store(isolated_base['queue_path'])['rate_windows']['coderabbit']
        assert record['holder'] == ''
        assert record['plan_id'] == 'plan-b'
        assert record['attempts_by_plan'] == {'plan-a': _CAP, 'plan-b': 1}, record


# =============================================================================
# Isolation between plans
# =============================================================================


class TestIsolationBetweenPlans:
    def test_a_different_plan_still_gets_a_full_budget(self, isolated_base: dict) -> None:
        """Matched positive control: the ledger PRESERVES counts, it does not invent them.

        A fix that merely stopped resetting — carrying one plan's count onto every
        caller — would pass the survival assertions above while refusing a plan that
        has spent nothing.
        """
        _spend_the_cap(isolated_base['base'], 'plan-a', 101)
        _release('plan-a')
        _make_live_plan(isolated_base['base'], 'plan-b')

        fresh = _claim('plan-b', pr_number=202, attempt_cap=_CAP)

        assert fresh['status'] == 'success', fresh
        assert fresh['attempts'] == 1
        assert fresh['attempts_remaining'] == _CAP - 1


# =============================================================================
# Migration from the pre-ledger record shapes
# =============================================================================


def _write_pre_ledger_record(queue_path: Path, *, pr_number: object, attempts: int, holder: str = 'plan-a') -> None:
    """Persist a rate-window record in the shape written BEFORE the ledger existed.

    Hand-built rather than produced by the code under test, and that is the point: a
    record the current writer emits always carries a ledger, so the migration path
    would never be exercised by a store this suite created for itself.
    """
    queue_path.parent.mkdir(parents=True, exist_ok=True)
    queue_path.write_text(
        json.dumps(
            {
                'waiting': [],
                'rate_windows': {
                    'coderabbit': {
                        'holder': holder,
                        'pr_number': pr_number,
                        'expires_at': 0.0,
                        'attempts': attempts,
                    }
                },
            }
        ),
        encoding='utf-8',
    )


class TestPreLedgerRecordMigration:
    def test_a_pre_ledger_record_charges_its_count_to_the_plan_that_held_it(self, isolated_base: dict) -> None:
        """An upgrade must not hand an already-exhausted plan a fresh budget."""
        _write_pre_ledger_record(isolated_base['queue_path'], pr_number=101, attempts=_CAP)

        observed = _check('plan-a', pr_number=202, attempt_cap=_CAP)

        assert observed['attempts_for_plan'] == _CAP, observed
        assert observed['attempts_remaining'] == 0
        assert _claim('plan-a', pr_number=202, attempt_cap=_CAP)['status'] == 'refused'

    def test_a_pre_ledger_record_grants_a_different_plan_a_fresh_budget(self, isolated_base: dict) -> None:
        """Matched negative control: the seeding is scoped to the record's own plan."""
        _write_pre_ledger_record(isolated_base['queue_path'], pr_number=101, attempts=_CAP)

        fresh = _claim('plan-b', pr_number=101, attempt_cap=_CAP)

        assert fresh['status'] == 'success', fresh
        assert fresh['attempts'] == 1

    def test_a_pre_ledger_record_with_its_own_pr_ledger_seeds_that_entries_count(self, isolated_base: dict) -> None:
        """The immediately-previous shape carried ``attempts_by_pr``; its own PR's entry wins.

        The count that PR spent is the truest available figure for the plan that
        claimed it, so it is preferred over the record's raw ``attempts`` field.
        """
        queue_path = isolated_base['queue_path']
        queue_path.parent.mkdir(parents=True, exist_ok=True)
        queue_path.write_text(
            json.dumps(
                {
                    'rate_windows': {
                        'coderabbit': {
                            'holder': 'plan-a',
                            'pr_number': 101,
                            'expires_at': 0.0,
                            'attempts': 1,
                            'attempts_by_pr': {'101': _CAP, '202': 1},
                        }
                    }
                }
            ),
            encoding='utf-8',
        )

        observed = _check('plan-a', pr_number=101, attempt_cap=_CAP)

        assert observed['attempts_for_plan'] == _CAP, observed

    def test_the_seeded_count_then_survives_a_takeover_like_any_other(self, isolated_base: dict) -> None:
        """Migration and the takeover fix have to hold TOGETHER.

        Seeding alone is not enough: a seeded count that the next plan's claim then
        overwrote would reopen the same bypass one claim later.
        """
        _write_pre_ledger_record(isolated_base['queue_path'], pr_number=101, attempts=_CAP)
        _claim('plan-b', pr_number=202, attempt_cap=_CAP)
        _release('plan-b')

        refused = _claim('plan-a', pr_number=303, attempt_cap=_CAP)

        assert refused['status'] == 'refused', refused
        assert refused['reason'] == 'recovery_cap_exhausted'

    def test_a_released_pre_ledger_record_charges_no_plan(self, isolated_base: dict) -> None:
        """A record with no readable plan identity has no plan to charge its count to.

        There is nothing to seed, so the count constrains no caller — but it is still
        surfaced as the raw stored ``attempts`` rather than silently zeroed, because a
        reader inspecting a degraded store needs to see what is actually in it.
        """
        _write_pre_ledger_record(isolated_base['queue_path'], pr_number=101, attempts=_CAP, holder='')

        observed = _check('plan-a', pr_number=101, attempt_cap=_CAP)

        assert observed['attempts'] == _CAP, observed
        assert observed['attempts_for_plan'] == 0
        assert _claim('plan-a', pr_number=101, attempt_cap=_CAP)['status'] == 'success'

    @pytest.mark.parametrize(
        'junk',
        ['not-a-mapping', 42, ['plan-a'], {'': 3}, {'plan-a': -1}, {'plan-a': 'not-an-int'}],
    )
    def test_a_malformed_plan_ledger_degrades_to_no_entry_rather_than_crashing(
        self, isolated_base: dict, junk: object
    ) -> None:
        """Same hand-edited-store tolerance the sibling record fields already carry.

        ``attempts`` is zero in every case so no migration seeding fires, which is what
        makes all five junk shapes assert the SAME outcome: the ledger read produced
        nothing, and the claim proceeds on an empty budget rather than raising into the
        merge path that shares this file.
        """
        isolated_base['queue_path'].write_text(
            json.dumps(
                {
                    'rate_windows': {
                        'coderabbit': {
                            'holder': '',
                            'plan_id': 'plan-a',
                            'pr_number': 101,
                            'expires_at': 0.0,
                            'attempts': 0,
                            'attempts_by_plan': junk,
                        }
                    }
                }
            ),
            encoding='utf-8',
        )

        result = _claim('plan-a', pr_number=101, attempt_cap=_CAP)

        assert result['status'] == 'success', result
        assert result['attempts'] == 1
