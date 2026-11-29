#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Fail-first probe for the plan-archive surface.

A small, reproducible artifact rather than a copy of the whole test module: it
asserts that the ``archive-plan`` verb is declared and that the ledger layout
module owns an archived-row resolver. Both are absent from the tree this plan
started on, so the probe FAILS there and passes at the plan's head — which is
what makes the surrounding module's green a measured pass rather than a
detector that cannot fail.

The base-tree failing run this file produced is recorded in the plan's PR body.
"""

from pathlib import Path

from _ledger_fixtures import ledger

from conftest import load_script_module

_ORCH = load_script_module(
    'plan-marshall', 'plan-orchestrator', 'orchestrator.py', 'orchestrator_archive_plan_probe'
)


def _subcommands() -> set[str]:
    parser = _ORCH._build_arg_parser()
    for action in parser._actions:
        if getattr(action, 'choices', None) is not None:
            return set(action.choices)
    raise AssertionError('the parser declares no subcommands')


def test_the_archive_plan_verb_is_declared():
    assert 'archive-plan' in _subcommands(), 'the archive-plan verb is not declared'


def test_the_ledger_module_owns_an_archived_row_resolver():
    assert hasattr(ledger, 'archived_row_path'), 'the ledger module cannot resolve an archived row'
    assert hasattr(ledger, 'read_archived_rows'), 'the ledger module cannot list archived rows'


def test_the_queue_mutation_reports_an_archived_row():
    source = Path(str(_ORCH.__file__)).read_text(encoding='utf-8')
    assert "'plan_archived'" in source, 'the queue mutation has no plan_archived answer for an archived row'
