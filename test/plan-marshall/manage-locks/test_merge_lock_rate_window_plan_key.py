#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""CLI-level contract for the rate window's PLAN-keyed attempt cap.

The Namespace-driven suites prove the arithmetic; this module proves the SHIPPED
command line carries it. What it pins is the one claim an operator acts on — a
replacement PR does not buy a fresh recovery budget — plus the field the shipped
``check`` payload publishes for it. A verdict computed correctly but reported under
a field nobody reads is a silent regression, which is why the field name is asserted
through the CLI rather than through a helper.

Isolation is the shared ``isolated_base`` fixture: every verb runs against a
``PLAN_BASE_DIR`` staged under ``tmp_path``, so the suite never contends for the
real machine store under ``-n auto``.
"""

from __future__ import annotations

from _merge_lock_rate_window_fixtures import SCRIPT_PATH, isolated_base
from toon_parser import parse_toon

from conftest import run_script

_CAP = 2


def _run(isolated_base: dict, *args: str) -> dict:
    result = run_script(
        SCRIPT_PATH,
        'rate-window',
        *args,
        env_overrides={'PLAN_BASE_DIR': str(isolated_base['base'])},
    )
    assert result.returncode == 0, result.stderr
    return parse_toon(result.stdout)


def test_a_replacement_prs_claim_is_refused_through_the_shipped_cli(isolated_base: dict) -> None:
    """Spend the cap on PR 101, then ask for one more recovery through PR 202."""
    _run(
        isolated_base,
        'claim',
        '--plan-id',
        'plan-a',
        '--bot-kind',
        'coderabbit',
        '--pr-number',
        '101',
        '--attempt-cap',
        str(_CAP),
    )
    _run(
        isolated_base,
        'claim',
        '--plan-id',
        'plan-a',
        '--bot-kind',
        'coderabbit',
        '--pr-number',
        '101',
        '--attempt-cap',
        str(_CAP),
    )

    refused = _run(
        isolated_base,
        'claim',
        '--plan-id',
        'plan-a',
        '--bot-kind',
        'coderabbit',
        '--pr-number',
        '202',
        '--attempt-cap',
        str(_CAP),
    )

    assert refused['status'] == 'refused', refused
    assert refused['reason'] == 'recovery_cap_exhausted'
    assert refused['attempts'] == _CAP


def test_the_shipped_check_publishes_the_plans_count_not_a_per_pr_one(isolated_base: dict) -> None:
    """``attempts_for_plan`` is the derived budget, on a PR that never claimed."""
    _run(
        isolated_base,
        'claim',
        '--plan-id',
        'plan-a',
        '--bot-kind',
        'coderabbit',
        '--pr-number',
        '101',
        '--attempt-cap',
        str(_CAP),
    )

    observed = _run(
        isolated_base,
        'check',
        '--plan-id',
        'plan-a',
        '--bot-kind',
        'coderabbit',
        '--pr-number',
        '202',
        '--attempt-cap',
        str(_CAP),
    )

    assert observed['attempts_for_plan'] == 1, observed
    assert observed['attempts_remaining'] == _CAP - 1
    assert 'attempts_for_pr' not in observed, (
        'the retired per-PR field is still published; a consumer reading it would see the old keying'
    )
