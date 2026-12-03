#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared preamble for the ``mark step done`` test modules.

Holds the module-level loads, constants and helpers the modules beside it
import. Below, verbatim, is the docstring of the module they were split from:

Tests for the mark-step-done subcommand of manage-status.
"""

import os
import sys
from argparse import Namespace
from types import SimpleNamespace
from typing import Any

from conftest import load_script_module, parse_ns

_lifecycle = load_script_module('plan-marshall', 'manage-status', '_cmd_lifecycle.py', '_mark_step_lifecycle')


_mark_step = load_script_module('plan-marshall', 'manage-status', '_cmd_mark_step.py', '_mark_step_cmd')


#: The currency hash the build-verdict tests pin as the current tree. Any fixed
#: 64-hex literal works: the handler compares it with the rows it is handed and
#: never recomputes it, so no real worktree is involved.
CURRENT_TREE_SHA = 'c' * 64


def _handler_modules() -> list:
    """Every loaded copy of the ``_cmd_mark_step`` handler.

    The suite loads that file more than once — this fixture under an explicit
    module name, and a plain ``import _cmd_mark_step`` for the callers that bind
    its ``cmd_mark_step_done`` themselves (``_cmd_loop_back``). A pin applied to
    one copy is invisible to a handler reached through the other, so the seam is
    patched on every copy the process holds, matched by file path rather than by
    module name.
    """
    suffix = os.path.join('manage-status', 'scripts', '_cmd_mark_step.py')
    modules = {id(_mark_step): _mark_step}
    for module in list(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if isinstance(path, str) and path.endswith(suffix):
            modules.setdefault(id(module), module)
    return list(modules.values())


def _seed_build_rows(monkeypatch, rows: list[dict], current_sha: str = CURRENT_TREE_SHA) -> None:
    """Pin the build-verdict seam: the tree, its hash and the ledger.

    All three are module attributes of the handler under test — the plan-context
    resolver, the currency-hash primitive and the ledger reader — so the pin is a
    plain ``monkeypatch.setattr`` on every loaded copy of ``_cmd_mark_step``, the
    same seam the freshness-gate fixtures patch its own ``compute_worktree_sha``
    through. No ledger file is written and no worktree is hashed or resolved, so
    the tests exercise the verdict logic rather than the machine they run on.

    ``current_sha`` moves the pinned CURRENT tree without moving the rows, which is
    how a test expresses "the anchor advanced past the tree the rows observed".
    """
    for module in _handler_modules():
        monkeypatch.setattr(module, 'resolve_plan_context', _pinned_plan_context)
        monkeypatch.setattr(module, 'compute_worktree_sha', lambda _root: current_sha)
        monkeypatch.setattr(module, 'read_entries_strict', lambda: [dict(row) for row in rows])


def _pinned_plan_context(plan_id: str, *, ensure: bool = True) -> SimpleNamespace:
    """A plan context whose worktree face is the pinned tree, never the cwd."""
    return SimpleNamespace(plan_id=plan_id, worktree_path='/pinned-plan-worktree')


def _build_row(plan_id: str, **overrides) -> dict:
    """One ``kind=build`` ledger row, stamped green for the pinned current tree.

    ``command_args`` names the gate arm by default: the verdict is the GATE arm's
    verdict, so a row that does not say which arm it ran can never be read as one.
    """
    row = {
        'kind': 'build',
        'plan_id': plan_id,
        'notation': 'plan-marshall:build-pyproject:pyproject_build',
        'command_args': 'quality-gate',
        'status': 'success',
        'worktree_sha': CURRENT_TREE_SHA,
        'log_file': '.plan/temp/build-logs/verify.log',
        'timestamp_iso': '2025-01-01T00:00:00+00:00',
    }
    row.update(overrides)
    return row


_halt = load_script_module('plan-marshall', 'manage-status', '_cmd_halt.py', '_mark_step_halt')


def _record_override_answer(
    plan_id: str,
    *,
    phase: str = '6-finalize',
    step: str = 'pre-push-quality-gate',
    selected: str | None = None,
    answered: bool = True,
) -> None:
    """Record an escalated halt and, when asked, its operator answer.

    Writes through the production seams (``record_halt`` + the stored ``answer``
    shape ``halt answer`` produces) so the override's provenance check reads the
    same record a real escalation leaves behind. ``answered=False`` leaves the
    escalation open; ``selected`` defaults to the gate's published override label.
    """
    label = selected if selected is not None else _mark_step.BUILD_OVERRIDE_LABELS[0]
    status = read_status(plan_id)
    _halt.record_halt(
        status,
        phase,
        step,
        outcome='halted',
        reason='the build gate refused the completion',
        escalate_ask=True,
        options=list(_mark_step.BUILD_OVERRIDE_LABELS),
    )
    record = _halt.read_halt_record(status, phase, step)
    if answered:
        record['answer'] = {'selected': label, 'answered_at': '2025-01-01T00:00:00+00:00'}
    write_status(plan_id, status)


def _answer_via_production(
    plan_id: str,
    *,
    phase: str = '6-finalize',
    step: str = 'pre-push-quality-gate',
    selected: str | None = None,
) -> Any:
    """Answer the recorded escalation through the PRODUCTION ``halt answer`` path.

    ``_record_override_answer`` writes the answer dict itself, which never runs
    ``cmd_halt_answer`` — the production writer that replaces the answer wholesale and
    so clears a prior ``consumed`` marking. This helper drives that path, so a test
    proving "a fresh answer releases the next refusal" exercises the real writer.

    The namespace is built by the script's OWN parser (``parse_ns``), not by hand, so
    every default the production CLI applies reaches the handler and a renamed flag or
    a changed default the answer path depends on is exercised rather than papered over.
    """
    label = selected if selected is not None else _mark_step.BUILD_OVERRIDE_LABELS[0]
    args = parse_ns(
        'plan-marshall',
        'manage-status',
        'manage-status.py',
        'halt',
        'answer',
        '--plan-id',
        plan_id,
        '--phase',
        phase,
        '--step',
        step,
        '--selected',
        label,
        register=False,
    )
    return _halt.cmd_halt_answer(args)


def _seed_green_build_row(monkeypatch, plan_id: str) -> None:
    """Give ``plan_id`` the green build row a build-gated ``done`` now requires."""
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])


_status_core = load_script_module('plan-marshall', 'manage-status', '_status_core.py', '_mark_step_core')


cmd_create = _lifecycle.cmd_create


cmd_mark_step_done = _mark_step.cmd_mark_step_done


read_status = _status_core.read_status


write_status = _status_core.write_status


def _make_plan(plan_id: str) -> None:
    cmd_create(
        Namespace(
            plan_id=plan_id,
            title='Mark Step Test',
            phases='1-init,2-refine,3-outline,4-plan,5-execute,6-finalize',
            force=False,
        )
    )


def _real_head(rev: str = 'HEAD') -> str:
    """Resolve ``rev`` against the live repo — a real anchor for `done` records.

    `mark-step-done` resolves a supplied `--head-at-completion` against the
    object store (unfabricable-anchor rule) and refuses fabricated SHAs, so
    fixtures that record a `done` with an anchor must carry SHAs the local
    repo actually holds. A fixed literal is refused as fabricated.
    """
    import subprocess

    proc = subprocess.run(
        ['git', 'rev-parse', rev],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f'Cannot resolve {rev!r} for the anchor fixture: {proc.stderr.strip()}'
    sha = proc.stdout.strip()
    assert sha
    return sha


def _tmp_repo_two_heads(tmp_path, monkeypatch) -> tuple[str, str]:
    """Create a throwaway repo with two commits and pin cwd into it.

    Returns ``(new_sha, old_sha)`` — two DISTINCT real commits guaranteed to
    exist regardless of the caller checkout's depth. Tests that assert on two
    different anchors (overwrite, re-fire trails) must use this instead of
    ``_real_head('HEAD~1')``: CI checks out with a depth-1 history where the
    parent does not exist and the helper would assert. The cwd pin matters:
    `mark-step-done` resolves anchors in the inherited cwd, so the two SHAs
    must live in the repo the handler sees.
    """
    import subprocess

    repo = tmp_path / 'two-heads-repo'
    repo.mkdir(exist_ok=True)

    def _git(*argv: str) -> None:
        proc = subprocess.run(
            ['git', *argv],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert proc.returncode == 0, f'git {" ".join(argv)} failed: {proc.stderr.strip()}'

    _git('init')
    _git('config', 'user.email', 'fixture@example.test')
    _git('config', 'user.name', 'fixture')
    # An inherited global commit.gpgsign=true would make the commits below fail
    # (or prompt) on a machine with signing configured.
    _git('config', 'commit.gpgsign', 'false')
    (repo / 'f.txt').write_text('one', encoding='utf-8')
    _git('add', '.')
    _git('commit', '-m', 'one')
    (repo / 'f.txt').write_text('two', encoding='utf-8')
    _git('add', '.')
    _git('commit', '-m', 'two')
    monkeypatch.chdir(repo)
    return _real_head('HEAD'), _real_head('HEAD~1')


def _args(
    plan_id: str,
    phase: str,
    step: str,
    outcome: str,
    force: bool = False,
    display_detail: str | None = None,
    head_at_completion: str | None = None,
    loop_back_target: str | None = None,
    fact: list[str] | None = None,
    build_verdict_override: str | None = None,
    operator_answer: str | None = None,
    override_label: str | None = None,
) -> Namespace:
    """Build the mark-step-done Namespace.

    ``fact`` mirrors the CLI's ``action='append'`` accumulation: a list of raw
    ``KEY=VALUE`` tokens, or ``None`` when the caller passed no ``--fact`` at all.
    ``build_verdict_override`` mirrors ``--build-verdict-override``: the operator's
    stated reason, or ``None`` when the caller passed no such flag.
    ``operator_answer`` / ``override_label`` mirror ``--operator-answer`` /
    ``--override-label``: the option the operator selected and the label it was
    shown, or ``None`` when neither was supplied.
    """
    return Namespace(
        plan_id=plan_id,
        phase=phase,
        step=step,
        outcome=outcome,
        force=force,
        display_detail=display_detail,
        head_at_completion=head_at_completion,
        loop_back_target=loop_back_target,
        fact=fact,
        build_verdict_override=build_verdict_override,
        operator_answer=operator_answer,
        override_label=override_label,
    )
