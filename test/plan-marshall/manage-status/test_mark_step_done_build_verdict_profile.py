# SPDX-License-Identifier: FSL-1.1-ALv2
"""The build-verdict tie over a Maven gate that activates a profile.

A Maven project's quality gate is ``verify -Ppre-commit``, recorded with
``--canonical quality-gate``. Such a row is the gate's own verdict: green admits
the completion, red refuses with the red verdict, and only a later run of the
same arm — the same profiles included — clears it.
"""

import json
import subprocess
from typing import Any

import pytest
from _mark_step_done_fixtures import (
    _args,
    _build_row,
    _make_plan,
    _mark_step,
    _real_head,
    _seed_build_rows,
    cmd_mark_step_done,
    read_status,
)

from conftest import PROJECT_ROOT, run_script

_GATED_STEP = 'pre-push-quality-gate'
_OTHER_TREE_SHA = 'd' * 64
_MAVEN = 'plan-marshall:build-maven:maven'
_GATE = 'verify -Ppre-commit'


def _maven_row(plan_id: str, payload: str = _GATE, *, declared: str | None = 'quality-gate', **overrides: Any) -> dict:
    """A Maven row with the ``args`` the dispatch records; ``declared=None`` omits ``--canonical``."""
    suffix = '' if declared is None else f' --canonical {declared}'
    return _build_row(
        plan_id,
        notation=_MAVEN,
        command_args=payload,
        args=f'run --command-args {payload}{suffix}',
        **overrides,
    )


def _mark(monkeypatch, plan_id: str, rows: list[dict]) -> dict:
    """Mark the build-gated step ``done`` over ``rows``."""
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, rows)
    result: dict = cmd_mark_step_done(
        _args(
            plan_id,
            '6-finalize',
            _GATED_STEP,
            'done',
            display_detail='gate green',
            head_at_completion=_real_head(),
        )
    )
    return result


def _persisted_step(plan_id: str) -> Any:
    metadata = read_status(plan_id).get('metadata') or {}
    return ((metadata.get('phase_steps') or {}).get('6-finalize') or {}).get(_GATED_STEP)


def test_a_green_whole_tree_profile_gate_satisfies_the_tie(plan_context, monkeypatch):
    plan_id = 'mark-step-profile-green'

    result = _mark(monkeypatch, plan_id, [_maven_row(plan_id)])

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


@pytest.mark.parametrize(
    ('payload', 'declared'),
    [
        (_GATE, None),
        (_GATE, 'integration-tests'),
        (f'{_GATE} -Dtest=FooTest', 'quality-gate'),
        ('verify -P!pre-commit', 'quality-gate'),
    ],
    ids=['undeclared', 'declares-another-canonical', 'define', 'deactivated'],
)
def test_a_profile_row_that_is_not_shown_to_be_the_gate_is_no_gate_arm(plan_context, monkeypatch, payload, declared):
    """Each case differs from the admitted row in the one named variable."""
    plan_id = 'mark-step-profile-no-gate-arm'

    result = _mark(monkeypatch, plan_id, [_maven_row(plan_id, payload, declared=declared)])

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_no_gate_arm'
    assert _persisted_step(plan_id) is None


def test_a_red_profile_gate_refuses_with_its_own_verdict(plan_context, monkeypatch):
    plan_id = 'mark-step-profile-red'

    result = _mark(monkeypatch, plan_id, [_maven_row(plan_id, status='error')])

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert result['build_status'] == 'error'
    assert _persisted_step(plan_id) is None


@pytest.mark.parametrize(
    'later',
    ['verify', 'verify -Prelease', 'verify -Ppre-commit,release', 'verify site -Ppre-commit'],
    ids=['no-profile', 'other-profile', 'more-profiles', 'other-goals'],
)
def test_a_success_of_a_different_arm_does_not_clear_a_red_profile_gate(plan_context, monkeypatch, later):
    """The profile is part of the arm, so only the same profiles supersede the red."""
    plan_id = 'mark-step-profile-red-other-arm'

    result = _mark(monkeypatch, plan_id, [_maven_row(plan_id, status='error'), _maven_row(plan_id, later)])

    assert result['status'] == 'error', result
    assert result['error'] == 'build_verdict_not_success'
    assert _persisted_step(plan_id) is None


@pytest.mark.parametrize('later', [_GATE, 'verify -P pre-commit'], ids=['same-spelling', 'other-spelling'])
def test_a_later_success_of_the_same_arm_clears_a_red_profile_gate(plan_context, monkeypatch, later):
    plan_id = 'mark-step-profile-red-then-green'

    result = _mark(monkeypatch, plan_id, [_maven_row(plan_id, status='error'), _maven_row(plan_id, later)])

    assert result['status'] == 'success', result
    assert _persisted_step(plan_id)['outcome'] == 'done'


@pytest.mark.parametrize(
    ('payload', 'error'),
    [(f'{_GATE} -pl core-api -am', 'build_verdict_no_whole_tree_gate_row'), (_GATE, None)],
    ids=['module', 'whole-tree'],
)
def test_a_module_scoped_profile_gate_is_not_the_whole_tree_gate(plan_context, monkeypatch, payload, error):
    """A whole-tree gate row at another tree proves the arm can run, so a scoped one falls short."""
    plan_id = 'mark-step-profile-scoped'
    rows = [_maven_row(plan_id, 'verify', worktree_sha=_OTHER_TREE_SHA), _maven_row(plan_id, payload)]

    result = _mark(monkeypatch, plan_id, rows)

    assert result.get('error') == error, result


def test_the_reported_canonical_of_a_profile_gate_is_a_gate_arm():
    """The tie reads the arm from the payload; the declaration only makes it readable."""
    arm = _mark_step._build_row_arm(_maven_row('any-plan'))

    assert arm == 'verify'
    assert arm in _mark_step.BUILD_GATE_ARMS


@pytest.mark.parametrize('with_field', [True, False], ids=['with-command-args', 'without-command-args'])
def test_the_build_arm_reads_a_masked_env_value_like_the_plain_one(with_field):
    """The build-arm reader gives the same answer for a masked row and its plain form."""
    plain = _build_row('a-plan', args='run --command-args quality-gate --env TOKEN=SECRET')
    masked = _build_row('a-plan', args='run --command-args quality-gate --env TOKEN=***')
    if not with_field:
        plain.pop('command_args', None)
        masked.pop('command_args', None)

    assert _mark_step._build_row_arm(plain) == _mark_step._build_row_arm(masked)
    if with_field:
        assert _mark_step._build_row_arm(plain) == 'quality-gate'
    else:
        assert _mark_step._build_row_arm(plain) is None


def test_the_build_arm_still_reads_a_legacy_row_without_the_recorded_payload():
    """The control: a legacy row carrying no --env option is still read."""
    row = _build_row('a-plan', args='run --command-args quality-gate')
    row.pop('command_args', None)

    assert _mark_step._build_row_arm(row) == 'quality-gate'


def _git(repo, *argv: str) -> None:
    proc = subprocess.run(['git', *argv], cwd=repo, capture_output=True, text=True, timeout=30, check=False)
    assert proc.returncode == 0, proc.stderr


def _green_ledger_repo(tmp_path, plan_id: str) -> tuple[Any, dict]:
    """A throwaway repository holding one green gate row for its own clean tree."""
    repo = tmp_path / 'repo'
    repo.mkdir()
    (repo / '.gitignore').write_text('.plan/\n', encoding='utf-8')
    _git(repo, 'init')
    _git(repo, 'config', 'user.email', 'fixture@example.test')
    _git(repo, 'config', 'user.name', 'fixture')
    _git(repo, 'config', 'commit.gpgsign', 'false')
    _git(repo, 'add', '.gitignore')
    _git(repo, 'commit', '-m', 'fixture')
    sha = _mark_step.compute_worktree_sha(repo)
    assert sha
    green = _build_row(plan_id, worktree_sha=sha, command_args='quality-gate', status='success')
    ledger = repo / '.plan' / 'work' / 'change-ledger.jsonl'
    ledger.parent.mkdir(parents=True)
    ledger.write_text(json.dumps(green) + '\n', encoding='utf-8')
    return repo, green


def test_the_build_verdict_control_with_a_green_row_alone_is_ok(plan_context, monkeypatch) -> None:
    """The control differs in the one variable: no misspelled build script is called."""
    plan_id = 'green-row-only-control'
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [_build_row(plan_id)])

    verdict = _mark_step._build_verdict_at_head(plan_id, _GATED_STEP)

    assert verdict['ok'] is True, verdict


@pytest.mark.parametrize(
    'command_args', ['quality-gate', 'module-tests plan-marshall'], ids=['quality-gate', 'module-tests']
)
def test_a_misspelled_build_script_leaves_the_build_verdict_as_it_was(
    plan_context, monkeypatch, tmp_path, command_args: str
) -> None:
    """The only variable is the misspelled command the unknown script name was called with."""
    plan_id = 'misspelled-build-script'
    repo, green = _green_ledger_repo(tmp_path, plan_id)
    sha = green['worktree_sha']

    result = run_script(
        PROJECT_ROOT / '.plan' / 'execute-script.py',
        'plan-marshall:build-pyproject:pyproject-build',
        'run',
        '--command-args',
        command_args,
        cwd=repo,
        env_overrides={'PLAN_BASE_DIR': str(repo / '.plan'), 'HOME': str(tmp_path)},
        timeout=60,
    )

    assert result.returncode == 1, result.stderr
    ledger = repo / '.plan' / 'work' / 'change-ledger.jsonl'
    rows = [json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines() if line.strip()]
    _make_plan(plan_id)
    _seed_build_rows(monkeypatch, [green], current_sha=sha)
    before = _mark_step._build_verdict_at_head(plan_id, _GATED_STEP)
    _seed_build_rows(monkeypatch, rows, current_sha=sha)
    after = _mark_step._build_verdict_at_head(plan_id, _GATED_STEP)

    assert after == before, after
    assert before['ok'], before
    marked = cmd_mark_step_done(
        _args(
            plan_id,
            '6-finalize',
            _GATED_STEP,
            'done',
            display_detail='gate green',
            head_at_completion=_real_head(),
        )
    )
    assert marked['status'] == 'success', marked
    assert _persisted_step(plan_id)['outcome'] == 'done'
