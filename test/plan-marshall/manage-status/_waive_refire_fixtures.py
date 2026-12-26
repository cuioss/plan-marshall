#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared helpers of the ``loop-back waive-refire`` test modules.

Every call is built by the script's own parser, and a recorded operator answer is
written by ``halt record`` and ``halt answer``, the calls a plan makes.
"""

from __future__ import annotations

import copy
import importlib
import sys
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from conftest import load_script_module, parse_ns

_lifecycle = load_script_module('plan-marshall', 'manage-status', '_cmd_lifecycle.py', '_waive_refire_lifecycle')
_status_core = load_script_module('plan-marshall', 'manage-status', '_status_core.py', '_waive_refire_status_core')

read_status = _status_core.read_status
write_status = _status_core.write_status

PHASE = '6-finalize'
STEP = 'functional-review'
OTHER_STEP = 'pre-push-quality-gate'
#: The step whose halt carries the waiver question.
QUESTION_STEP = 'branch-cleanup'
RATIONALE = 'the last commit only rewords a comment'
_LOG_MARKER = 'loop-back-waive-refire'


def done_record(head: str) -> dict[str, Any]:
    """A completed record carrying every optional key a waiver must leave alone."""
    return {
        'outcome': 'done',
        'display_detail': 'review closed with no blocking finding',
        'head_at_completion': head,
        'facts': {'may_close': 'yes', 'acceptance': 'accepted'},
        'firing_count': 2,
        'prior_firings': [{'outcome': 'loop_back', 'loop_back_target': PHASE, 'loop_back_cause': 'fix'}],
    }


def run(*argv: str) -> dict[str, Any]:
    """Run one ``manage-status`` call through the real parser."""
    return call(parse_ns('plan-marshall', 'manage-status', 'manage-status.py', *argv, register=False))


def call(args: Namespace) -> dict[str, Any]:
    result = args.func(args)
    assert result is not None
    return cast(dict[str, Any], result)


def parse(verb: str, plan_id: str, steps: list[str], head: str, rationale: str, *extra: str) -> Namespace:
    step_args = [f'--step={step}' for step in steps]
    values = [f'--plan-id={plan_id}', f'--head={head}', f'--rationale={rationale}']
    argv = ['loop-back', verb, *values, *step_args, *extra]
    args: Namespace = parse_ns('plan-marshall', 'manage-status', 'manage-status.py', *argv, register=False)
    return args


def handler() -> Any:
    """The module the parsed command dispatches into, where its seams are bound."""
    return importlib.import_module('_cmd_loop_back')


def pin_worktree(monkeypatch: pytest.MonkeyPatch, repo: Path | None) -> None:
    """Resolve the plan's worktree to ``repo``; ``None`` is a worktree that cannot be resolved."""

    def _resolve(_plan_id: str, *, ensure: bool = True) -> SimpleNamespace:
        if repo is None:
            raise handler().WorktreeResolutionError('the plan worktree could not be resolved')
        return SimpleNamespace(worktree_path=str(repo))

    monkeypatch.setattr(handler(), 'resolve_plan_context', _resolve)


def make_plan(plan_id: str, records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Create a plan holding ``records`` and return its status document."""
    _lifecycle.cmd_create(
        Namespace(
            plan_id=plan_id,
            title='Waive Re-fire Test',
            phases='1-init,2-refine,3-outline,4-plan,5-execute,6-finalize',
            force=False,
        )
    )
    status = read_status(plan_id)
    status.setdefault('metadata', {})['phase_steps'] = {PHASE: copy.deepcopy(records)}
    write_status(plan_id, status)
    return cast(dict[str, Any], read_status(plan_id))


def option(steps: list[str], head: str) -> str:
    """The option an operator selects, spelled out: its text is the contract between gate and verb."""
    return f'Waive the re-run of {", ".join(sorted(steps))} at {head}'


def ask(plan_id: str, *labels: str) -> None:
    """Record the question on the merge step's halt; with no label the halt asks nothing."""
    offered = ['--escalate-ask', *(f'--option={label}' for label in labels)] if labels else []
    where = [f'--plan-id={plan_id}', f'--phase={PHASE}', f'--step={QUESTION_STEP}']
    asked = run('halt', 'record', *where, '--outcome=halted', '--reason=merge_candidate_not_gated', *offered)
    assert asked['status'] == 'success', asked


def answer(plan_id: str, steps: list[str], head: str) -> None:
    """Record the operator's selection of the option for ``steps`` at ``head``."""
    label = option(steps, head)
    ask(plan_id, label)
    where = [f'--plan-id={plan_id}', f'--phase={PHASE}', f'--step={QUESTION_STEP}']
    answered = run('halt', 'answer', *where, f'--selected={label}')
    assert answered['status'] == 'success', answered


def records(plan_id: str) -> dict[str, Any]:
    return cast(dict[str, Any], read_status(plan_id)['metadata']['phase_steps'][PHASE])


def status_bytes(plan_id: str) -> bytes:
    return cast(bytes, _status_core.get_status_path(plan_id).read_bytes())


def waiver_lines(plan_id: str) -> list[str]:
    """The decision-log messages the verb wrote for ``plan_id``."""
    logging = sys.modules[handler().log_decision.__module__]
    logged = logging.read_decision_log(plan_id)
    assert logged['status'] == 'success', logged
    return [entry['message'] for entry in logged['entries'] if _LOG_MARKER in entry['message']]
