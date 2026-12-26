#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The waiver command the merge gate's refusal names is one an operator can run.

A refusal that names a remedy is only as good as that remedy, so the command is
taken out of the message and run as printed: against a real repository, through
the real parser, on the plan the gate itself reads. The gate must then admit the
candidate at that head and refuse it once HEAD moves again.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from conftest import load_script_module, parse_ns

gate = load_script_module('plan-marshall', 'phase-6-finalize', 'pre_merge_gate.py', register=False)
_lifecycle = load_script_module('plan-marshall', 'manage-status', '_cmd_lifecycle.py', '_waiver_remedy_lifecycle')
_status_core = load_script_module('plan-marshall', 'manage-status', '_status_core.py', '_waiver_remedy_status_core')

_PLAN_ID = 'waiver-remedy-plan'
_PHASE = '6-finalize'
_REVIEWS = ['code-review', 'functional-review']
_RATIONALE = 'the last commit only rewords a comment'

#: The command as the refusal prints it: the executor call, in backticks.
_COMMAND_RE = re.compile(r'`python3 \.plan/execute-script\.py plan-marshall:manage-status:manage-status ([^`]+)`')


def _git(repo: Path, *argv: str) -> str:
    completed = subprocess.run(['git', *argv], cwd=repo, capture_output=True, text=True, timeout=30, check=True)
    return completed.stdout.strip()


def _commit(repo: Path, text: str) -> str:
    (repo / 'f.txt').write_text(text, encoding='utf-8')
    _git(repo, 'add', '.')
    _git(repo, 'commit', '-m', text)
    return _git(repo, 'rev-parse', 'HEAD')


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / 'candidate-repo'
    root.mkdir()
    _git(root, 'init')
    _git(root, 'config', 'user.email', 'fixture@example.test')
    _git(root, 'config', 'user.name', 'fixture')
    _git(root, 'config', 'commit.gpgsign', 'false')
    return root


def _make_plan(outcomes: dict[str, str], head: str) -> None:
    """Create the plan with one record per step, all completed at ``head``."""
    _lifecycle.cmd_create(
        Namespace(
            plan_id=_PLAN_ID,
            title='Waiver Remedy Test',
            phases='1-init,2-refine,3-outline,4-plan,5-execute,6-finalize',
            force=False,
        )
    )
    status = _status_core.read_status(_PLAN_ID)
    status.setdefault('metadata', {})['phase_steps'] = {
        _PHASE: {
            step: {'outcome': outcome, 'display_detail': 'recorded', 'head_at_completion': head}
            for step, outcome in outcomes.items()
        }
    }
    _status_core.write_status(_PLAN_ID, status)


def _merge(repo: Path) -> dict[str, Any]:
    """Run the gate over the plan and the repository, with only the other gates stubbed."""
    result = gate.merge(
        _PLAN_ID,
        route='safe-merge',
        pr_number=7,
        project_dir=str(repo),
        strategy='squash',
        findings_check=lambda _pid: {'status': 'success', 'blocking_count': 0},
        merge_runner=lambda _args: {'status': 'success', 'merged': True},
        participation_check=lambda _pid, _pr, _project_dir: {
            'status': 'success',
            'participation_complete': True,
            'roster_read': True,
            'required_bots': ['coderabbit'],
            'unproven_bots': [],
            'bot_states': [{'bot_kind': 'coderabbit', 'state': 'participated'}],
        },
        classifier=lambda _step, _project_dir, _recorded: {'status': 'success', 'verdict': 'invalidated'},
        step_sequence_check=lambda _pid: None,
    )
    assert isinstance(result, dict)
    return result


def _named_argv(refusal: dict[str, Any]) -> list[str]:
    """The arguments of the command as the gate's TOON output shows it, with the reason filled in."""
    printed = gate.serialize_toon(refusal)
    found = _COMMAND_RE.search(printed)
    assert found, f'the refusal names no runnable command: {printed}'
    return shlex.split(found.group(1).replace('{rationale}', _RATIONALE))


def _run_named_command(refusal: dict[str, Any], repo: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    args = parse_ns('plan-marshall', 'manage-status', 'manage-status.py', *_named_argv(refusal), register=False)
    monkeypatch.setattr(
        sys.modules[args.func.__module__],
        'resolve_plan_context',
        lambda _plan_id, *, ensure=True: SimpleNamespace(worktree_path=str(repo)),
    )
    result = args.func(args)
    assert isinstance(result, dict)
    return result


@pytest.fixture(autouse=True)
def _merge_mutex_held(monkeypatch: pytest.MonkeyPatch) -> None:
    """Answer the merge-mutex proof "held by this plan"; it is another gate's subject."""
    monkeypatch.setattr(
        gate,
        '_merge_lock_holder_read',
        lambda: {'state': 'held', 'holder': _PLAN_ID, 'lock_path': '<test>'},
    )


def test_the_command_the_refusal_names_admits_this_head_and_no_later_one(plan_context, repo, monkeypatch):
    """Refused, waived by the printed command, admitted, then refused again after one commit."""
    reviewed = _commit(repo, 'reviewed')
    candidate = _commit(repo, 'candidate')
    _make_plan(dict.fromkeys(_REVIEWS, 'done'), reviewed)
    refusal = _merge(repo)
    assert refusal['error'] == gate.MERGE_HEAD_NOT_GATED
    # Matched control: with nothing recorded in between, asking again changes nothing.
    assert _merge(repo)['error'] == gate.MERGE_HEAD_NOT_GATED

    waived = _run_named_command(refusal, repo, monkeypatch)

    assert waived['status'] == 'success', waived
    assert waived['waived_steps'] == _REVIEWS
    admitted = _merge(repo)
    assert admitted['dispatched'] is True, admitted
    assert [(item['step'], item['waiver_head']) for item in admitted['waived_steps']] == [
        (step, candidate) for step in _REVIEWS
    ]
    _commit(repo, 'one more commit')
    moved = _merge(repo)
    assert moved['error'] == gate.MERGE_HEAD_NOT_GATED
    assert {item['step'] for item in moved['steps']} == set(_REVIEWS)


def test_the_named_command_leaves_out_a_step_that_can_only_be_re_run(plan_context, repo, monkeypatch):
    """A step with no completion cannot be waived, so naming it would refuse the whole call."""
    reviewed = _commit(repo, 'reviewed')
    _commit(repo, 'candidate')
    _make_plan({'code-review': 'loop_back', 'functional-review': 'done'}, reviewed)
    refusal = _merge(repo)

    waived = _run_named_command(refusal, repo, monkeypatch)

    assert waived['status'] == 'success', waived
    assert waived['waived_steps'] == ['functional-review']
    still_refused = _merge(repo)
    assert {item['step'] for item in still_refused['steps']} == {'code-review'}


def test_no_command_is_named_when_no_step_can_be_waived(plan_context, repo):
    """Matched control: with no completed step left, the refusal offers the re-run alone."""
    reviewed = _commit(repo, 'reviewed')
    _commit(repo, 'candidate')
    _make_plan({'code-review': 'loop_back'}, reviewed)

    refusal = _merge(repo)

    assert refusal['error'] == gate.MERGE_HEAD_NOT_GATED
    assert 'Re-run' in refusal['message']
    assert _COMMAND_RE.search(refusal['message']) is None
    assert 'waive-refire' not in refusal['message']
