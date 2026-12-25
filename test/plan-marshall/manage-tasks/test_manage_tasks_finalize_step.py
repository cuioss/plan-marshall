#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
# ruff: noqa: I001
"""Tests for manage-tasks.py finalize-step subcommand.

Split from test_manage_tasks.py: covers finalize-step outcomes (done /
skipped / failed), task-status derivation from step outcomes, and the two
script-level emission contracts the task-closing call owns — [OUTCOME] and
[ARTIFACT].

The [ARTIFACT] status-code mapping, the baseline-capture rules, the object-id
validation and the diff form are pinned against a real git repository in
``test_manage_tasks_artifact_emission.py``; what this module adds is the
END-TO-END proof that the task-closing ``finalize-step`` call actually writes
those lines to the plan's work log.

It also pins the two gates' shapes: the baseline-capture gate is a TRANSITION
(a repeated opening stamps no late baseline), while the [OUTCOME] gate is the
persisted ``outcome_emitted`` flag — it fires once per task INCLUDING a late
close over a task that reached done without it, and a retry observes the flag
rather than re-emitting. A transition-only outcome gate left late closes
without their [OUTCOME] pair while still writing [MANAGE-TASKS] Completed.
"""

import hashlib
import json
import os
import subprocess
from argparse import Namespace
from pathlib import Path

import pytest

from _manage_tasks_fixtures import (
    _current_worktree_digest,
    _finalize_step_ns,
    _next_ns,
    _update_ns,
    _write_verdict_record,
    add_basic_task,
    cmd_finalize_step,
    cmd_next,
    cmd_update,
    step_module,
)

from conftest import add_skill_scripts_to_path, load_script_module
from decision_check import VERDICT_RECORD_SCHEMA, verdict_record_digest

add_skill_scripts_to_path('plan-marshall', 'manage-tasks')

# ⛔ Imported PLAINLY, not through ``load_script_module``. The monkeypatch below
# must land on the SAME module object ``_cmd_step`` imported its helpers from; a
# separately-loaded copy would be patched while the handler kept calling the
# original, and the end-to-end assertions would then run against the real
# repository instead of the fixture one.
import _task_artifacts as _artifacts  # noqa: E402

_analyze_logs = load_script_module(
    'plan-marshall', 'plan-retrospective', 'analyze-logs.py', module_name='_analyze_logs_outcome_test_mod'
)


@pytest.fixture(autouse=True)
def _seed_status_sentinel(plan_context, monkeypatch):
    """Seed a ``status.json`` sentinel into the plan dirs used by the positive
    [OUTCOME]-emission tests so the script-level [OUTCOME] line lands in the
    plan-scoped work log rather than falling back to the global log.

    ``finalize-step``'s [OUTCOME] emission resolves plan-scoped logging only when
    the plan dir carries a ``status.json`` sentinel (gated by ``get_log_path``).
    Two seeding paths are needed:

    * Wrap ``plan_context.plan_dir_for`` so any test that resolves its plan dir
      through it (e.g. ``outcome-default``, which calls ``plan_dir_for`` before
      its closing finalize) gets the sentinel in time.
    * Eagerly seed the positive-test plan dirs whose [OUTCOME] write happens
      BEFORE ``plan_dir_for`` is read (``outcome-overrides`` reads the log only
      after the emitting finalize call), so the wrap alone would seed too late.

    The negative tests (``outcome-intermediate``, ``outcome-failed``, and the
    intermediate-step assertion in ``outcome-default``) assert the ABSENCE of an
    [OUTCOME] line; seeding is harmless for them because the line is absent for a
    different reason (intermediate step / failed status), not because of log
    routing.
    """

    def _seed(plan_dir: Path) -> None:
        sentinel = plan_dir / 'status.json'
        if not sentinel.exists():
            sentinel.write_text('{}', encoding='utf-8')

    _orig = plan_context.plan_dir_for

    def _seeding(plan_id):
        d = _orig(plan_id)
        _seed(d)
        return d

    monkeypatch.setattr(plan_context, 'plan_dir_for', _seeding)

    # Positive [OUTCOME] tests whose emitting finalize call precedes the
    # plan_dir_for read — seed eagerly so the [OUTCOME] line lands plan-scoped.
    for plan_id in ('outcome-default', 'outcome-overrides'):
        d = plan_context.plans_dir / plan_id
        d.mkdir(parents=True, exist_ok=True)
        _seed(d)


# =============================================================================
# Tests: finalize-step
# =============================================================================


def test_finalize_step_done_marks_completed(plan_context):
    """finalize-step --outcome done marks step as done."""
    add_basic_task(
        plan_id='fin-done',
        title='Task',
        deliverable=1,
        steps=['src/main/java/FileA.java', 'src/main/java/FileB.java'],
    )

    result = cmd_finalize_step(_finalize_step_ns(plan_id='fin-done', task=1, step=1, outcome='done'))

    assert result['status'] == 'success'
    assert result['finalized']['outcome'] == 'done'
    assert result['next_step'] is not None
    assert result['next_step']['number'] == 2


def test_finalize_step_done_completes_task(plan_context):
    """finalize-step --outcome done on last step marks task as done."""
    add_basic_task(plan_id='fin-complete', title='Task', deliverable=1, steps=['src/main/java/File.java'])

    result = cmd_finalize_step(_finalize_step_ns(plan_id='fin-complete', task=1, step=1, outcome='done'))

    assert result['status'] == 'success'
    assert result['task_complete'] is True
    assert result['task_status'] == 'done'
    assert result['next_step'] is None


def test_finalize_step_skipped_marks_skipped(plan_context):
    """finalize-step --outcome skipped marks step as skipped."""
    add_basic_task(
        plan_id='fin-skip',
        title='Task',
        deliverable=1,
        steps=['src/main/java/FileA.java', 'src/main/java/FileB.java'],
    )

    result = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='fin-skip',
            task=1,
            step=1,
            outcome='skipped',
            reason='Already done',
        )
    )

    assert result['status'] == 'success'
    assert result['finalized']['outcome'] == 'skipped'
    assert result['next_step'] is not None
    assert result['next_step']['number'] == 2


def test_finalize_step_skipped_completes_task(plan_context):
    """Skipping last step via finalize-step marks task as done."""
    add_basic_task(plan_id='fin-skip-last', title='Task', deliverable=1, steps=['src/main/java/File.java'])

    result = cmd_finalize_step(_finalize_step_ns(plan_id='fin-skip-last', task=1, step=1, outcome='skipped'))

    assert result['status'] == 'success'
    assert result['task_complete'] is True
    assert result['task_status'] == 'done'


def test_finalize_step_invalid_step(plan_context):
    """finalize-step with invalid step number fails."""
    add_basic_task(plan_id='fin-invalid', title='Task', deliverable=1, steps=['src/main/java/File.java'])

    result = cmd_finalize_step(_finalize_step_ns(plan_id='fin-invalid', task=1, step=99, outcome='done'))

    assert result['status'] == 'error'
    assert 'Step 99 not found' in result.get('message', '')


def test_finalize_step_returns_progress(plan_context):
    """finalize-step returns progress indicator."""
    add_basic_task(
        plan_id='fin-prog',
        title='Task',
        deliverable=1,
        steps=['src/main/java/FileA.java', 'src/main/java/FileB.java', 'src/main/java/FileC.java'],
    )

    result = cmd_finalize_step(_finalize_step_ns(plan_id='fin-prog', task=1, step=1, outcome='done'))

    assert result['status'] == 'success'
    assert result['progress'] == '1/3'


# =============================================================================
# Tests: finalize-step --outcome failed
# =============================================================================


def test_finalize_step_failed_marks_failed(plan_context):
    """finalize-step --outcome failed marks step as failed."""
    add_basic_task(
        plan_id='fin-fail',
        title='Task',
        deliverable=1,
        steps=['src/main/java/FileA.java', 'src/main/java/FileB.java'],
    )

    result = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='fin-fail',
            task=1,
            step=1,
            outcome='failed',
            reason='Verification failed',
        )
    )

    assert result['status'] == 'success'
    assert result['finalized']['outcome'] == 'failed'
    assert result['finalized']['reason'] == 'Verification failed'
    assert result['next_step'] is not None
    assert result['next_step']['number'] == 2


def test_finalize_step_failed_completes_task_as_failed(plan_context):
    """Failing last step via finalize-step marks task as failed (not done)."""
    add_basic_task(plan_id='fin-fail-last', title='Task', deliverable=1, steps=['src/main/java/File.java'])

    result = cmd_finalize_step(
        _finalize_step_ns(plan_id='fin-fail-last', task=1, step=1, outcome='failed', reason='Build broke')
    )

    assert result['status'] == 'success'
    assert result['task_complete'] is True
    assert result['task_status'] == 'failed'


def test_finalize_step_mixed_done_and_failed_marks_task_failed(plan_context):
    """Task with mix of done and failed steps gets status 'failed'."""
    add_basic_task(
        plan_id='fin-mixed',
        title='Task',
        deliverable=1,
        steps=['src/main/java/FileA.java', 'src/main/java/FileB.java'],
    )

    cmd_finalize_step(_finalize_step_ns(plan_id='fin-mixed', task=1, step=1, outcome='done'))
    result = cmd_finalize_step(
        _finalize_step_ns(plan_id='fin-mixed', task=1, step=2, outcome='failed', reason='Test failed')
    )

    assert result['status'] == 'success'
    assert result['task_complete'] is True
    assert result['task_status'] == 'failed'


def test_finalize_step_all_done_no_failed_marks_task_done(plan_context):
    """Task with all done steps (no failed) still gets status 'done'."""
    add_basic_task(
        plan_id='fin-all-done',
        title='Task',
        deliverable=1,
        steps=['src/main/java/FileA.java', 'src/main/java/FileB.java'],
    )

    cmd_finalize_step(_finalize_step_ns(plan_id='fin-all-done', task=1, step=1, outcome='done'))
    result = cmd_finalize_step(_finalize_step_ns(plan_id='fin-all-done', task=1, step=2, outcome='done'))

    assert result['task_status'] == 'done'


# =============================================================================
# Tests: finalize-step script-level [OUTCOME] emission
# =============================================================================
#
# phase-5-execute loses log coverage on agent-initiated re-dispatch when
# [OUTCOME] emissions live in skill prose. The remedy is to
# move [OUTCOME] emission into manage-tasks finalize-step itself, where it
# fires unconditionally inside the script boundary on the task-closing call.
# These four tests pin down the contract.


def _read_work_log(plan_dir: Path) -> str:
    """Read the plan-scoped work.log file as text (empty string if missing)."""
    log_path = plan_dir / 'logs' / 'work.log'
    if not log_path.exists():
        return ''
    return log_path.read_text(encoding='utf-8')


def test_emits_outcome_with_defaults_on_task_close(plan_context):
    """[OUTCOME] is emitted with default caller/title/count when the
    closing call uses --outcome done and supplies no overrides."""
    add_basic_task(
        plan_id='outcome-default',
        title='My Closing Task',
        deliverable=1,
        steps=['src/main/java/A.java', 'src/main/java/B.java'],
    )

    plan_dir = plan_context.plan_dir_for('outcome-default')

    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))
    log_after_intermediate = _read_work_log(plan_dir)
    assert '[OUTCOME]' not in log_after_intermediate, (
        'Script-level [OUTCOME] must not fire on intermediate task-not-yet-done step finalization'
    )

    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=2, outcome='done'))
    log_after_close = _read_work_log(plan_dir)

    assert '[OUTCOME] (plan-marshall:phase-5-execute) Completed TASK-001: My Closing Task (2 steps)' in (
        log_after_close
    )


def test_emits_outcome_with_overrides(plan_context):
    """When --outcome-task-title / --outcome-step-count / --outcome-caller
    are supplied, the rendered [OUTCOME] line uses them verbatim."""
    add_basic_task(
        plan_id='outcome-overrides',
        title='Original Disk Title',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )

    ns = _finalize_step_ns(
        plan_id='outcome-overrides',
        task=1,
        step=1,
        outcome='done',
        reversal_status='clean',
        reversal_count=0,
    )
    ns.outcome_task_title = 'Overridden Title'
    ns.outcome_step_count = 42
    ns.outcome_caller = 'custom-bundle:custom-skill'
    cmd_finalize_step(ns)

    log_text = _read_work_log(plan_context.plan_dir_for('outcome-overrides'))
    assert '[OUTCOME] (custom-bundle:custom-skill) Completed TASK-001: Overridden Title (42 steps)' in log_text
    # Scope the leak assertions to the [OUTCOME] LINE, which is what they claim
    # to be about. Splitting on the marker and keeping the whole tail also swept
    # in the [ARTIFACT] lines that follow it — those legitimately carry the
    # default caller, so the assertion failed on a line it was never about.
    outcome_line = next(line for line in log_text.splitlines() if '[OUTCOME]' in line)
    assert 'plan-marshall:phase-5-execute' not in outcome_line, (
        'Default caller leaked into [OUTCOME] line despite override'
    )
    assert 'Original Disk Title' not in outcome_line, 'Default title leaked into [OUTCOME] line despite override'


def test_no_outcome_on_intermediate_done_step(plan_context):
    """An intermediate --outcome done call (task still in_progress)
    must not emit any [OUTCOME] line."""
    add_basic_task(
        plan_id='outcome-intermediate',
        title='Multi Step Task',
        deliverable=1,
        steps=[
            'src/main/java/A.java',
            'src/main/java/B.java',
            'src/main/java/C.java',
        ],
    )

    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-intermediate', task=1, step=1, outcome='done'))
    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-intermediate', task=1, step=2, outcome='done'))

    log_text = _read_work_log(plan_context.plan_dir_for('outcome-intermediate'))
    assert '[OUTCOME]' not in log_text, 'No [OUTCOME] line should be emitted while the task is still in_progress'


def test_no_outcome_on_failed_close(plan_context):
    """When the closing finalize uses --outcome failed (task ends in
    status=failed), no [OUTCOME] line is emitted — only the existing
    WARNING marker fires."""
    add_basic_task(
        plan_id='outcome-failed',
        title='Doomed Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )

    cmd_finalize_step(
        _finalize_step_ns(
            plan_id='outcome-failed',
            task=1,
            step=1,
            outcome='failed',
            reason='Verification broke',
        )
    )

    log_text = _read_work_log(plan_context.plan_dir_for('outcome-failed'))
    assert '[OUTCOME]' not in log_text, '[OUTCOME] must not be emitted on a failed-status closing finalize'


# =============================================================================
# Tests: finalize-step script-level [ARTIFACT] emission (end-to-end)
# =============================================================================
#
# The prose-instructed [ARTIFACT] channel inherited the same loss the [OUTCOME]
# move was made to stop: a caller-side emission disappears when the caller
# envelope is re-fired before it writes. These two cases prove the channel is
# now driven by the closing `finalize-step` call itself — against a REAL git
# baseline the same call recorded, because a channel whose base has no writer
# lands script-owned and still inert.


@pytest.fixture
def _artifact_repo(tmp_path, monkeypatch):
    """Point the artifact differ at a throwaway repository with one commit."""
    root = tmp_path / 'artifact-repo'
    root.mkdir()
    for argv in (
        ['init', '-q'],
        ['config', 'user.email', 'test@example.com'],
        ['config', 'user.name', 'Test'],
    ):
        subprocess.run(['git', '-C', str(root), *argv], check=True, capture_output=True, text=True)
    (root / 'seed.txt').write_text('seed\n', encoding='utf-8')
    subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True, capture_output=True, text=True)
    subprocess.run(['git', '-C', str(root), 'commit', '-q', '-m', 'seed'], check=True, capture_output=True, text=True)
    monkeypatch.setattr(_artifacts, 'cwd_checkout_root', lambda: str(root))
    return root


def _head(root) -> str:
    completed = subprocess.run(
        ['git', '-C', str(root), 'rev-parse', 'HEAD'],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def test_task_close_emits_artifact_lines_from_the_script(plan_context, _artifact_repo):
    """The closing call records a baseline, diffs it, and writes the lines itself."""
    add_basic_task(
        plan_id='outcome-default',
        title='Artifact Task',
        deliverable=1,
        steps=['src/main/java/A.java', 'src/main/java/B.java'],
    )
    plan_dir = plan_context.plan_dir_for('outcome-default')

    # The first call captures the baseline; the file change lands after it, so
    # the diff is genuinely computed from the RECORDED base rather than from a
    # base chosen once the answer was already known.
    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))
    (_artifact_repo / 'seed.txt').write_text('touched by the task\n', encoding='utf-8')

    result = cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=2, outcome='done'))

    assert result['artifact_lines'] == 1
    assert '[ARTIFACT] (plan-marshall:phase-5-execute:1) Wrote seed.txt' in _read_work_log(plan_dir)


def test_task_close_with_an_empty_diff_emits_no_artifact_line(plan_context, _artifact_repo):
    """The negative control — an empty artifact list is a valid, measured outcome."""
    add_basic_task(
        plan_id='outcome-default',
        title='Untouched Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )

    result = cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))

    assert result['artifact_lines'] == 0
    assert '[ARTIFACT]' not in _read_work_log(plan_context.plan_dir_for('outcome-default'))


# The baseline capture has TWO entry paths: the implicit `in_progress` flip
# inside `finalize-step`, covered above, and the explicit `update --status
# in_progress` verb. Covering only one leaves the other free to regress into the
# exact state the capture exists to prevent — a task opened through `update`
# carrying no baseline, so its artifact channel is silently inert while the
# other path's tests stay green. The two cases below are the matched pair.


def _persisted_task(plan_context, plan_id: str, number: int = 1) -> dict:
    """Read the PERSISTED task record straight off disk.

    ⛔ NOT through `cmd_read`: that verb returns a fixed projection of the task
    and does not surface `task_start_sha`, so a read-back through it cannot see
    the field this pair is about — it would report the baseline as absent on
    both the positive and the negative case, and the pair would agree for the
    wrong reason.
    """
    path = plan_context.plan_dir_for(plan_id) / 'tasks' / f'TASK-{number:03d}.json'
    record: dict = json.loads(path.read_text(encoding='utf-8'))
    return record


def test_update_to_in_progress_records_the_baseline(plan_context, _artifact_repo):
    """The explicit entry path lands the same baseline as its finalize-step sibling."""
    add_basic_task(
        plan_id='outcome-default',
        title='Opened Through Update',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )

    cmd_update(_update_ns(plan_id='outcome-default', number=1, status='in_progress'))

    task = _persisted_task(plan_context, 'outcome-default')
    assert task[_artifacts.TASK_START_SHA_FIELD] == _head(_artifact_repo)


def test_update_to_a_non_opening_status_records_no_baseline(plan_context, _artifact_repo):
    """The negative control — only the `in_progress` transition captures.

    Without it the positive case above would pass against an `update` that
    captured on EVERY status change, which would move the base forward on the
    closing transition and shrink the artifact list to nothing.
    """
    add_basic_task(
        plan_id='outcome-default',
        title='Blocked Without Opening',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )

    cmd_update(_update_ns(plan_id='outcome-default', number=1, status='blocked'))

    task = _persisted_task(plan_context, 'outcome-default')
    assert _artifacts.TASK_START_SHA_FIELD not in task


def _write_persisted_task(plan_context, plan_id: str, record: dict, number: int = 1) -> None:
    """Write a task record straight to disk, bypassing the handlers.

    The states below — a task already `in_progress` and carrying NO baseline —
    are reachable in production (the field shipped after those tasks were
    opened) but are not reachable through the verbs, which now capture on the
    opening transition. Constructing the state directly is what makes the
    already-open population testable at all.
    """
    path = plan_context.plan_dir_for(plan_id) / 'tasks' / f'TASK-{number:03d}.json'
    path.write_text(json.dumps(record, indent=2), encoding='utf-8')


# =============================================================================
# Tests: the emission and capture predicates are TRANSITIONS, not states
# =============================================================================
#
# Both predicates were computed from the POST-mutation record, where a
# transition and a repeat are indistinguishable — so a retry of the closing call
# re-emitted both channels, and a late call on an already-open task stamped a
# baseline AFTER that task's earlier edits had landed.


def test_a_repeated_closing_finalize_emits_exactly_one_outcome_and_one_artifact_set(plan_context, _artifact_repo):
    """⛔ The retry path is reachable in normal operation.

    A re-dispatch after a lost context is exactly the scenario the script-level
    guard exists for, so the closing call genuinely gets repeated — and the
    duplicate records inflate anything derived from them.
    """
    add_basic_task(
        plan_id='outcome-default',
        title='Retried Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    plan_dir = plan_context.plan_dir_for('outcome-default')
    (_artifact_repo / 'seed.txt').write_text('touched by the task\n', encoding='utf-8')

    first = cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))
    retry = cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))

    log_text = _read_work_log(plan_dir)
    assert first['artifact_lines'] == 1
    assert retry['artifact_lines'] == 0
    assert log_text.count('[OUTCOME]') == 1
    assert log_text.count('[ARTIFACT]') == 1
    # The retry is still a successful, task-closing call — the emission is what
    # is suppressed, not the operation.
    assert retry['task_complete'] is True
    assert retry['task_status'] == 'done'


def test_the_first_closing_finalize_still_emits_both_channels(plan_context, _artifact_repo):
    """The control — suppressing the repeat must not suppress the real close.

    Without it, a gate that never fired would satisfy the retry assertion above.
    """
    add_basic_task(
        plan_id='outcome-default',
        title='Closed Once',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    plan_dir = plan_context.plan_dir_for('outcome-default')
    (_artifact_repo / 'seed.txt').write_text('touched by the task\n', encoding='utf-8')

    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))

    log_text = _read_work_log(plan_dir)
    assert log_text.count('[OUTCOME]') == 1
    assert log_text.count('[ARTIFACT]') == 1


def test_a_finalize_on_an_already_open_baseline_less_task_stamps_no_late_baseline(plan_context, _artifact_repo):
    """A late capture would be taken AFTER the task's earlier edits landed.

    Rewritten reason: the undo digest is now unwitnessable for a baseline-less
    task, so the close fails closed as `reversal_verdict_unobserved` instead of
    succeeding with an empty artifact list; the no-late-baseline assertion stands.
    """
    add_basic_task(
        plan_id='outcome-default',
        title='Already Open',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    record = _persisted_task(plan_context, 'outcome-default')
    record['status'] = 'in_progress'
    record.pop(_artifacts.TASK_START_SHA_FIELD, None)
    _write_persisted_task(plan_context, 'outcome-default', record)

    result = cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))

    assert _artifacts.TASK_START_SHA_FIELD not in _persisted_task(plan_context, 'outcome-default')
    assert result['status'] == 'error'
    assert result['error'] == 'reversal_verdict_unobserved'


def test_a_finalize_on_a_pending_task_still_stamps_the_baseline(plan_context, _artifact_repo):
    """The control — only the already-open case is exempt from the capture."""
    add_basic_task(
        plan_id='outcome-default',
        title='Opened By Finalize',
        deliverable=1,
        steps=['src/main/java/A.java', 'src/main/java/B.java'],
    )

    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))

    task = _persisted_task(plan_context, 'outcome-default')
    assert task[_artifacts.TASK_START_SHA_FIELD] == _head(_artifact_repo)


@pytest.mark.parametrize('persisted_status', ['done', 'failed'], ids=['done', 'failed'])
def test_a_finalize_retry_on_an_already_run_task_stamps_no_late_baseline(
    plan_context, _artifact_repo, persisted_status
):
    """⛔ `in_progress` was not the whole already-opened population.

    A persisted `done` (or `failed`) task carrying no baseline — closed before
    the field existed, or hand-edited — reached the capture on a RETRY of its
    closing call, where the `prior_task_status != 'done'` emission gate
    suppresses [OUTCOME]/[ARTIFACT] but the task write still persists the
    stamped SHA. The base recorded there is the current HEAD, i.e. taken AFTER
    every edit the task made, and the capture's idempotence then means a later
    `update --status in_progress` reopening KEEPS it instead of recording the
    real opening baseline.
    """
    add_basic_task(
        plan_id='outcome-default',
        title='Already Run',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    record = _persisted_task(plan_context, 'outcome-default')
    record['status'] = persisted_status
    record['steps'][0]['status'] = persisted_status
    record.pop(_artifacts.TASK_START_SHA_FIELD, None)
    _write_persisted_task(plan_context, 'outcome-default', record)

    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))

    assert _artifacts.TASK_START_SHA_FIELD not in _persisted_task(plan_context, 'outcome-default')


def test_a_retry_cannot_pin_a_reopening_to_the_late_baseline(plan_context, _artifact_repo):
    """The consequence the assertion above prevents, observed end to end.

    Without the gate the retry writes a SHA, and `capture_task_start_sha` is
    idempotent — so the `update --status in_progress` that genuinely reopens the
    task would keep the retry's late base forever.

    ⛔ HEAD is ADVANCED between the retry and the reopening. Without that the two
    candidate baselines are the same commit and the assertion passes against the
    ungated predecessor too — the control would be vacuous.
    """
    add_basic_task(
        plan_id='outcome-default',
        title='Reopened After A Retry',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    record = _persisted_task(plan_context, 'outcome-default')
    record['status'] = 'done'
    record['steps'][0]['status'] = 'done'
    record.pop(_artifacts.TASK_START_SHA_FIELD, None)
    _write_persisted_task(plan_context, 'outcome-default', record)
    retry_head = _head(_artifact_repo)
    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))

    (_artifact_repo / 'seed.txt').write_text('advanced\n', encoding='utf-8')
    subprocess.run(
        ['git', '-C', str(_artifact_repo), 'commit', '-q', '-am', 'advance'],
        check=True,
        capture_output=True,
        text=True,
    )
    cmd_update(_update_ns(plan_id='outcome-default', number=1, status='in_progress'))

    task = _persisted_task(plan_context, 'outcome-default')
    assert _head(_artifact_repo) != retry_head
    assert task[_artifacts.TASK_START_SHA_FIELD] == _head(_artifact_repo)


def test_a_repeated_update_to_in_progress_does_not_move_the_baseline(plan_context, _artifact_repo):
    """The explicit entry path's half of the same predicate, with HEAD advanced.

    Idempotence alone already protects a task that HAS a baseline; this pins
    that the second call does not re-derive one against the newer HEAD.
    """
    add_basic_task(
        plan_id='outcome-default',
        title='Reopened Through Update',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )

    cmd_update(_update_ns(plan_id='outcome-default', number=1, status='in_progress'))
    first_baseline = _persisted_task(plan_context, 'outcome-default')[_artifacts.TASK_START_SHA_FIELD]

    (_artifact_repo / 'seed.txt').write_text('advanced\n', encoding='utf-8')
    subprocess.run(
        ['git', '-C', str(_artifact_repo), 'commit', '-q', '-am', 'advance'],
        check=True,
        capture_output=True,
        text=True,
    )
    cmd_update(_update_ns(plan_id='outcome-default', number=1, status='in_progress'))

    assert _head(_artifact_repo) != first_baseline
    assert _persisted_task(plan_context, 'outcome-default')[_artifacts.TASK_START_SHA_FIELD] == first_baseline


def test_an_update_reopening_a_baseline_less_task_stamps_no_late_baseline(plan_context, _artifact_repo):
    """The `update` half of the already-open case, matching its finalize sibling."""
    add_basic_task(
        plan_id='outcome-default',
        title='Already Open Via Update',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    record = _persisted_task(plan_context, 'outcome-default')
    record['status'] = 'in_progress'
    record.pop(_artifacts.TASK_START_SHA_FIELD, None)
    _write_persisted_task(plan_context, 'outcome-default', record)

    cmd_update(_update_ns(plan_id='outcome-default', number=1, status='in_progress'))

    assert _artifacts.TASK_START_SHA_FIELD not in _persisted_task(plan_context, 'outcome-default')


def test_a_file_created_after_the_first_finalize_is_reported_as_an_artifact(plan_context, _artifact_repo):
    """⛔ A created file is in NO ``git diff`` output until it is staged.

    The end-to-end pair only exercised the tracked-MODIFY path (``seed.txt``), so
    a regression that dropped the untracked walk would leave the largest class of
    artifact an implementation task produces — the files it creates — unreported
    while every existing end-to-end assertion stayed green.
    """
    add_basic_task(
        plan_id='outcome-default',
        title='Creating Task',
        deliverable=1,
        steps=['src/main/java/A.java', 'src/main/java/B.java'],
    )
    plan_dir = plan_context.plan_dir_for('outcome-default')

    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=1, outcome='done'))
    (_artifact_repo / 'created-by-the-task.txt').write_text('new\n', encoding='utf-8')

    result = cmd_finalize_step(_finalize_step_ns(plan_id='outcome-default', task=1, step=2, outcome='done'))

    assert result['artifact_lines'] == 1
    assert '[ARTIFACT] (plan-marshall:phase-5-execute:1) Wrote created-by-the-task.txt' in (_read_work_log(plan_dir))


# =============================================================================
# Tests: every done transition leaves [OUTCOME] + [MANAGE-TASKS] Completed paired
# =============================================================================
#
# A transition-only outcome gate left two closes without their [OUTCOME] pair
# while still writing [MANAGE-TASKS] Completed: a LATE close over a task whose
# record reads done WITHOUT a finalize-step call, and a close whose final step
# outcome was `skipped`. Both left an unpaired Completed behind, which
# `pair_outcome_emissions` reports as `unpaired_completed`. The gate is
# therefore the persisted `outcome_emitted` flag: it fires once per task,
# including late closes, and a retry observes it.


def _mark_done_without_a_closing_call(plan_context, plan_id: str) -> None:
    """Persist an opened task as done while no closing `finalize-step` ran.

    No verb produces this state: `update` refuses `--status done` and
    `finalize-step` emits its [OUTCOME] when it closes. A record an older run
    left behind can still carry it, so the tests below write it directly. The
    task opens through `update --status in_progress` first, because the late
    close needs the baseline that call records.
    """
    cmd_update(_update_ns(plan_id=plan_id, number=1, status='in_progress'))
    record = _persisted_task(plan_context, plan_id)
    record['status'] = 'done'
    _write_persisted_task(plan_context, plan_id, record)


def test_a_late_close_over_a_done_task_emits_the_missing_outcome(plan_context):
    """The late close: the record reads done, `finalize-step` runs afterwards.

    Setup reason: `update --status done` is refused, so the done record is
    written directly; every assertion is unchanged.
    """
    add_basic_task(
        plan_id='outcome-late',
        title='Late Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    plan_dir = plan_context.plan_dir_for('outcome-late')

    _mark_done_without_a_closing_call(plan_context, 'outcome-late')
    assert '[OUTCOME]' not in _read_work_log(plan_dir)

    result = cmd_finalize_step(_finalize_step_ns(plan_id='outcome-late', task=1, step=1, outcome='done'))

    assert result['task_complete'] is True
    assert result['task_status'] == 'done'
    log_text = _read_work_log(plan_dir)
    assert log_text.count('[OUTCOME] (plan-marshall:phase-5-execute) Completed TASK-001') == 1
    assert '[MANAGE-TASKS] Completed TASK-001' in log_text
    assert _persisted_task(plan_context, 'outcome-late').get('outcome_emitted') is True


def test_a_second_late_close_does_not_duplicate_the_outcome(plan_context):
    """The flag survives the late close: a further retry still emits exactly one.

    Setup reason: `update --status done` is refused, so the done record is
    written directly; the assertion is unchanged.
    """
    add_basic_task(
        plan_id='outcome-late-retry',
        title='Late Retried Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    plan_dir = plan_context.plan_dir_for('outcome-late-retry')

    _mark_done_without_a_closing_call(plan_context, 'outcome-late-retry')
    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-late-retry', task=1, step=1, outcome='done'))
    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-late-retry', task=1, step=1, outcome='done'))

    assert _read_work_log(plan_dir).count('[OUTCOME]') == 1


def test_a_skipped_final_step_close_still_emits_outcome(plan_context):
    """A done transition through a skipped final step is still a done transition.

    The old gate required the closing call's own `--outcome done`, so this
    close wrote [MANAGE-TASKS] Completed with no [OUTCOME] — unpaired from the
    first day, with no update or retry involved.
    """
    add_basic_task(
        plan_id='outcome-skip-close',
        title='Skipped Shut Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    plan_dir = plan_context.plan_dir_for('outcome-skip-close')

    result = cmd_finalize_step(_finalize_step_ns(plan_id='outcome-skip-close', task=1, step=1, outcome='skipped'))

    assert result['task_complete'] is True
    assert result['task_status'] == 'done'
    log_text = _read_work_log(plan_dir)
    assert '[OUTCOME] (plan-marshall:phase-5-execute) Completed TASK-001' in log_text
    assert '[MANAGE-TASKS] Completed TASK-001' in log_text


def test_outcome_and_completed_pair_exactly_on_fixture_logs(plan_context):
    """The deliverable's pairing claim, measured through the REAL consumer.

    One normal close plus one late close: every Completed has its OUTCOME and
    vice versa — `unpaired_completed` and `unpaired_outcome` are both empty on
    a clean run.

    Setup reason: `update --status done` is refused, so the done record of the
    late task is written directly. The task is opened first, so its late close
    really closes; the pairing is also read on the late log alone, because the
    analyzer pairs by task number and both plans hold a TASK-001.
    """
    add_basic_task(
        plan_id='outcome-pairing',
        title='Paired Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    add_basic_task(
        plan_id='outcome-pairing-late',
        title='Paired Late Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    # Resolve (and thereby sentinel-seed, via the autouse fixture's wrap)
    # BEFORE the emitting calls, or the lines fall back to the global log and
    # the plan-scoped read below sees nothing.
    plan_context.plan_dir_for('outcome-pairing')
    late_plan_dir = plan_context.plan_dir_for('outcome-pairing-late')

    cmd_finalize_step(_finalize_step_ns(plan_id='outcome-pairing', task=1, step=1, outcome='done'))
    _mark_done_without_a_closing_call(plan_context, 'outcome-pairing-late')
    late = cmd_finalize_step(_finalize_step_ns(plan_id='outcome-pairing-late', task=1, step=1, outcome='done'))
    assert late['task_complete'] is True
    assert _analyze_logs.pair_outcome_emissions(_read_work_log(late_plan_dir).splitlines())['paired'] == 1

    lines: list[str] = []
    for plan_id in ('outcome-pairing', 'outcome-pairing-late'):
        plan_dir = plan_context.plan_dir_for(plan_id)
        lines.extend(_read_work_log(plan_dir).splitlines())

    pairing = _analyze_logs.pair_outcome_emissions(lines)

    assert pairing['paired'] == 1
    assert pairing['unpaired_completed'] == []
    assert pairing['unpaired_outcome'] == []


# =============================================================================
# Tests: verification-owed flag hold (orchestrator-owed verification)
# =============================================================================
#
# A task whose test run is owed to the orchestrator tier MUST NOT read
# `done` when its last step finalizes with `--verification-owed` — the build
# has not started yet, so closing it would leave a failure with no task to
# reopen. The task stays `in_progress` carrying `verification_owed: True`
# until the orchestrator-tier build reports; the orchestrator then closes it
# with `--verification-complete`. The profile name alone never triggers the
# hold.


def _owed_ns(plan_id, task=1, step=1, outcome='done', owed=False, complete=False):
    """finalize-step Namespace carrying the close-rule flags.

    `_finalize_step_ns` predates the flags, so plain calls keep the old
    shape — the handler reads both through `getattr` defaults.
    """
    ns = _finalize_step_ns(plan_id=plan_id, task=task, step=step, outcome=outcome)
    ns.verification_owed = owed
    ns.verification_complete = complete
    return ns


def _add_module_testing_task(plan_context, plan_id, title='Owed Task'):
    """Add a single-step task in the orchestrator-owed verification profile."""
    add_basic_task(
        plan_id=plan_id,
        title=title,
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    updated = cmd_update(_update_ns(plan_id=plan_id, number=1, profile='module_testing'))
    assert updated['status'] == 'success'
    assert _persisted_task(plan_context, plan_id)['profile'] == 'module_testing'


def test_module_testing_last_step_close_reads_done_without_flag(plan_context):
    """A module-testing task closes without the flag — profile alone never holds."""
    _add_module_testing_task(plan_context, 'owed-open')

    result = cmd_finalize_step(_owed_ns(plan_id='owed-open', task=1, step=1))

    assert result['status'] == 'success'
    assert result['task_complete'] is True
    assert result['task_status'] == 'done'
    assert result['verification_owed'] is False
    persisted = _persisted_task(plan_context, 'owed-open')
    assert persisted['status'] == 'done'
    assert 'verification_owed' not in persisted


def test_module_testing_last_step_close_with_flag_stays_open(plan_context):
    """With --verification-owed the same close holds the task open."""
    _add_module_testing_task(plan_context, 'owed-open-flag')

    result = cmd_finalize_step(_owed_ns(plan_id='owed-open-flag', task=1, step=1, owed=True))

    assert result['status'] == 'success'
    assert result['task_complete'] is False
    assert result['task_status'] == 'in_progress'
    assert result['verification_owed'] is True
    persisted = _persisted_task(plan_context, 'owed-open-flag')
    assert persisted['status'] == 'in_progress'
    assert persisted['verification_owed'] is True
    assert persisted.get('outcome_emitted') is not True


def test_verification_complete_closes_the_owed_task(plan_context):
    """The orchestrator close after the green build flips the held-open task."""
    _add_module_testing_task(plan_context, 'owed-close')
    cmd_finalize_step(_owed_ns(plan_id='owed-close', task=1, step=1, owed=True))

    result = cmd_finalize_step(_owed_ns(plan_id='owed-close', task=1, step=1, complete=True))

    assert result['status'] == 'success'
    assert result['task_complete'] is True
    assert result['task_status'] == 'done'
    assert result['verification_owed'] is False
    persisted = _persisted_task(plan_context, 'owed-close')
    assert persisted['status'] == 'done'
    assert 'verification_owed' not in persisted
    assert persisted.get('outcome_emitted') is True


def test_implementation_last_step_close_is_unchanged(plan_context):
    """The control — the branch moves only the owed profile off the default path."""
    add_basic_task(
        plan_id='owed-control',
        title='Plain Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    cmd_update(_update_ns(plan_id='owed-control', number=1, profile='implementation'))

    result = cmd_finalize_step(_owed_ns(plan_id='owed-control', task=1, step=1))

    assert result['task_complete'] is True
    assert result['task_status'] == 'done'
    assert result['verification_owed'] is False


def test_verification_owed_flag_holds_an_implementation_task_open(plan_context):
    """A handed-back wider run holds the task open through the per-call flag."""
    add_basic_task(
        plan_id='owed-flag',
        title='Handed Back Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    cmd_update(_update_ns(plan_id='owed-flag', number=1, profile='implementation'))

    held = cmd_finalize_step(_owed_ns(plan_id='owed-flag', task=1, step=1, owed=True))

    assert held['task_complete'] is False
    assert held['task_status'] == 'in_progress'
    assert _persisted_task(plan_context, 'owed-flag')['verification_owed'] is True

    closed = cmd_finalize_step(_owed_ns(plan_id='owed-flag', task=1, step=1, complete=True))

    assert closed['task_complete'] is True
    assert closed['task_status'] == 'done'


def test_verification_owed_flag_is_ignored_on_a_deferred_rung_task(plan_context):
    """A `deferred` task cannot open an owed hold, whatever the leaf passes.

    The recorded decision says the deliverable's build belongs to its chain tail;
    a leaf that passes `--verification-owed` anyway would stall this task until
    the orchestrator closed a build this task never requested.
    """
    add_basic_task(
        plan_id='owed-deferred',
        title='Deferred Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    task = _persisted_task(plan_context, 'owed-deferred')
    task['verification'] = {**task.get('verification', {}), 'owed_rung': 'deferred'}
    _write_persisted_task(plan_context, 'owed-deferred', task)

    result = cmd_finalize_step(_owed_ns(plan_id='owed-deferred', task=1, step=1, owed=True))

    assert result['status'] == 'success'
    assert result['task_complete'] is True
    assert result['task_status'] == 'done'
    assert result['verification_owed'] is False
    assert result['owed_rung_deferred_dropped'] is True
    persisted = _persisted_task(plan_context, 'owed-deferred')
    assert persisted['status'] == 'done'
    assert 'verification_owed' not in persisted


def test_a_record_with_null_verification_is_read_without_error(plan_context):
    """A `verification: null` record must not raise on a close that reads it.

    The deferral rule reads `verification.owed_rung` on every close. A record
    whose `verification` is null (hand-written, or partially composed) has no
    rung to read, so the rule simply does not fire — the close proceeds on the
    caller's flag exactly as a record with no stamp does.
    """
    add_basic_task(
        plan_id='owed-null-verification',
        title='Null Verification Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    task = _persisted_task(plan_context, 'owed-null-verification')
    task['verification'] = None
    _write_persisted_task(plan_context, 'owed-null-verification', task)

    result = cmd_finalize_step(_owed_ns(plan_id='owed-null-verification', task=1, step=1, owed=True))

    assert result['status'] == 'success'
    assert result['owed_rung_deferred_dropped'] is False
    assert result['verification_owed'] is True
    assert _persisted_task(plan_context, 'owed-null-verification')['verification_owed'] is True


def test_next_skips_an_owed_task_with_no_actionable_step(plan_context):
    """The owed wait belongs to the orchestrator, not to the leaf loop."""
    _add_module_testing_task(plan_context, 'owed-skip', title='Owed First')
    add_basic_task(
        plan_id='owed-skip',
        title='Pending Second',
        deliverable=1,
        steps=['src/main/java/B.java'],
    )
    cmd_finalize_step(_owed_ns(plan_id='owed-skip', task=1, step=1, owed=True))

    result = cmd_next(_next_ns(plan_id='owed-skip'))

    assert result['status'] == 'success'
    assert result['next'] is not None
    assert result['next']['task_number'] == 2


def test_next_still_selects_an_unmarked_all_terminal_task(plan_context):
    """The control — the skip is the marker, not the shape, so drift still reads."""
    add_basic_task(
        plan_id='owed-drift',
        title='Misclassified Task',
        deliverable=1,
        steps=['src/main/java/A.java'],
    )
    record = _persisted_task(plan_context, 'owed-drift')
    record['status'] = 'in_progress'
    record['steps'][0]['status'] = 'done'
    _write_persisted_task(plan_context, 'owed-drift', record)

    result = cmd_next(_next_ns(plan_id='owed-drift'))

    assert result['status'] == 'success'
    assert result['next'] is None


# =============================================================================
# Tests: the closing finalize-step records the reversal-check verdict
# =============================================================================


def _no_verdict_ns(plan_id, task=1, step=1, outcome='done'):
    """A closing finalize-step call that supplies no reversal verdict at all."""
    return _finalize_step_ns(
        plan_id=plan_id,
        task=task,
        step=step,
        outcome=outcome,
        reversal_status=None,
        reversal_count=None,
        reversal_not_checkable=None,
        reversal_confirmed_reading=None,
    )


def test_clean_reversal_verdict_is_recorded_and_closes_the_task(plan_context):
    """Edge: a clean verdict closes the task and is stored on its record; the reversal control refuses."""
    add_basic_task(plan_id='rv-clean', title='Clean Task', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-clean-control', title='Reversal Control', deliverable=1, steps=['src/a.py'])

    result = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-clean',
            task=1,
            step=1,
            outcome='done',
            reversal_status='clean',
            reversal_count=0,
        )
    )
    control = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-clean-control',
            task=1,
            step=1,
            outcome='done',
            reversal_status='reversal',
            reversal_count=1,
        )
    )

    assert result['status'] == 'success'
    assert result['task_status'] == 'done'
    persisted = _persisted_task(plan_context, 'rv-clean')
    verdict = persisted['reversal_verdict']
    assert verdict['status'] == 'clean'
    assert verdict['reversal_count'] == 0
    assert verdict['not_checkable'] == []
    assert result['reversal_verdict']['status'] == 'clean'
    assert control['status'] == 'error'
    assert control['error'] == 'reversal_verdict_reversal'


def test_reversal_verdict_refuses_to_close_and_hands_the_task_back(plan_context):
    """Edge: a reversal refuses the close; the task stays not-done and the verdict is recorded; the clean control closes."""
    add_basic_task(plan_id='rv-reversal', title='Reversal Task', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-reversal-control', title='Clean Control', deliverable=1, steps=['src/a.py'])

    result = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-reversal',
            task=1,
            step=1,
            outcome='done',
            reversal_status='reversal',
            reversal_count=1,
        )
    )
    control = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-reversal-control',
            task=1,
            step=1,
            outcome='done',
            reversal_status='clean',
            reversal_count=0,
        )
    )

    assert result['status'] == 'error'
    assert result['error'] == 'reversal_verdict_reversal'
    persisted = _persisted_task(plan_context, 'rv-reversal')
    assert persisted['status'] != 'done'
    assert persisted['steps'][0]['status'] == 'pending'
    assert persisted['reversal_verdict']['status'] == 'reversal'
    assert persisted['reversal_verdict']['reversal_count'] == 1
    assert control['status'] == 'success'
    assert control['task_status'] == 'done'


def test_not_checkable_verdict_closes_only_when_confirmed_by_reading(plan_context):
    """Edge: a not_checkable decision refuses unconfirmed and its matched control closes confirmed."""
    add_basic_task(plan_id='rv-notcheck-refused', title='NotCheckable', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-notcheck-confirmed', title='NotCheckable', deliverable=1, steps=['src/a.py'])

    refused = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-notcheck-refused',
            task=1,
            step=1,
            outcome='done',
            reversal_status='not_checkable',
            reversal_count=0,
            reversal_not_checkable='UA-1',
        )
    )
    confirmed = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-notcheck-confirmed',
            task=1,
            step=1,
            outcome='done',
            reversal_status='not_checkable',
            reversal_count=0,
            reversal_not_checkable='UA-1',
            reversal_confirmed_reading='UA-1',
        )
    )

    assert refused['status'] == 'error'
    assert refused['error'] == 'reversal_not_checkable_unconfirmed'
    assert _persisted_task(plan_context, 'rv-notcheck-refused')['status'] != 'done'
    assert confirmed['status'] == 'success'
    assert confirmed['task_status'] == 'done'
    verdict = _persisted_task(plan_context, 'rv-notcheck-confirmed')['reversal_verdict']
    assert verdict['status'] == 'not_checkable'
    assert verdict['not_checkable'] == ['UA-1']
    assert verdict['confirmed_by_reading'] == ['UA-1']


def test_closing_without_any_recorded_verdict_refuses(plan_context):
    """Edge: no verdict at all refuses the close; the verdict-carrying control closes."""
    add_basic_task(plan_id='rv-missing', title='No Verdict', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-missing-control', title='Verdict Control', deliverable=1, steps=['src/a.py'])

    result = cmd_finalize_step(_no_verdict_ns(plan_id='rv-missing'))
    control = cmd_finalize_step(_finalize_step_ns(plan_id='rv-missing-control', task=1, step=1, outcome='done'))

    assert result['status'] == 'error'
    assert result['error'] == 'reversal_verdict_missing'
    persisted = _persisted_task(plan_context, 'rv-missing')
    assert persisted['status'] != 'done'
    assert 'reversal_verdict' not in persisted
    assert control['status'] == 'success'
    assert control['task_status'] == 'done'


def test_a_verdict_with_an_unobserved_worktree_state_refuses_fail_closed(plan_context, monkeypatch):
    """Edge: an unmeasurable worktree digest refuses the close; the observed-digest control closes."""
    add_basic_task(plan_id='rv-unobserved', title='Unobserved', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-observed-control', title='Observed Control', deliverable=1, steps=['src/a.py'])
    monkeypatch.setattr(step_module, '_worktree_digest', lambda task: None)

    refused = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-unobserved',
            task=1,
            step=1,
            outcome='done',
            reversal_status='clean',
            reversal_count=0,
            reversal_worktree_digest='digest',
        )
    )
    monkeypatch.setattr(step_module, '_worktree_digest', lambda task: 'observed-digest')
    control = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-observed-control',
            task=1,
            step=1,
            outcome='done',
            reversal_status='clean',
            reversal_count=0,
            reversal_worktree_digest='observed-digest',
        )
    )
    add_basic_task(plan_id='rv-no-check-digest', title='No Check Digest', deliverable=1, steps=['src/a.py'])
    no_check_digest = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-no-check-digest',
            task=1,
            step=1,
            outcome='done',
            reversal_status='clean',
            reversal_count=0,
            reversal_worktree_digest=None,
        )
    )

    assert refused['status'] == 'error'
    assert refused['error'] == 'reversal_verdict_unobserved'
    assert _persisted_task(plan_context, 'rv-unobserved')['status'] != 'done'
    assert control['status'] == 'success'
    assert control['task_status'] == 'done'
    assert no_check_digest['status'] == 'error'
    assert no_check_digest['error'] == 'reversal_verdict_unobserved'


def test_supplied_verdict_from_another_tree_refuses_as_stale(plan_context, monkeypatch):
    """The supplied verdict's evaluated digest must match the tree at closure; the matching-digest control closes."""
    add_basic_task(plan_id='rv-bound-stale', title='Bound Stale', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-bound-control', title='Bound Control', deliverable=1, steps=['src/a.py'])
    monkeypatch.setattr(step_module, '_worktree_digest', lambda task: 'tree-b')

    refused = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-bound-stale',
            task=1,
            step=1,
            outcome='done',
            reversal_worktree_digest='tree-a',
        )
    )
    control = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-bound-control',
            task=1,
            step=1,
            outcome='done',
            reversal_worktree_digest='tree-b',
        )
    )

    assert refused['status'] == 'error'
    assert refused['error'] == 'reversal_verdict_stale'
    assert _persisted_task(plan_context, 'rv-bound-stale')['status'] != 'done'
    assert control['status'] == 'success'
    assert control['task_status'] == 'done'


def test_worktree_state_digest_changes_after_an_edit_and_matches_the_unchanged_control(tmp_path):
    """The real digest producer is stable for an unchanged tree and changes after an edit and an untracked add."""
    repo = tmp_path / 'repo'
    repo.mkdir()
    env = dict(os.environ)
    env.update({'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_SYSTEM': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1'})

    def _git(*arguments: str) -> str:
        completed = subprocess.run(
            ['git', '-C', str(repo), *arguments], check=True, capture_output=True, text=True, env=env
        )
        return completed.stdout

    _git('init', '-q')
    _git('config', 'user.email', 'test@example.com')
    _git('config', 'user.name', 'Test')
    (repo / 'src.py').write_text('a = 1\n', encoding='utf-8')
    _git('add', '-A')
    _git('commit', '-q', '-m', 'base')
    head = _git('rev-parse', 'HEAD').strip()

    first = _artifacts.worktree_state_digest(repo, head)
    unchanged = _artifacts.worktree_state_digest(repo, head)
    subdir = repo / 'sub'
    subdir.mkdir()
    from_subdir = _artifacts.worktree_state_digest(subdir, head)
    (repo / 'src.py').write_text('a = 2\n', encoding='utf-8')
    edited = _artifacts.worktree_state_digest(repo, head)
    (repo / 'untracked.py').write_text('b = 1\n', encoding='utf-8')
    untracked = _artifacts.worktree_state_digest(repo, head)
    os.symlink('src.py', repo / 'link.py')
    with_symlink = _artifacts.worktree_state_digest(repo, head)
    os.mkfifo(repo / 'pipe')
    with_fifo = _artifacts.worktree_state_digest(repo, head)

    assert first is not None
    assert edited is not None
    assert untracked is not None
    assert with_symlink is not None
    assert with_fifo is not None
    assert first == unchanged
    assert from_subdir == first
    assert edited != first
    assert untracked != edited
    assert with_symlink != untracked


def test_a_verdict_recorded_before_a_later_edit_refuses_as_stale(plan_context, monkeypatch):
    """Edge: a verdict recorded before a later edit refuses as stale; the constant-digest control closes."""
    add_basic_task(plan_id='rv-stale', title='Stale', deliverable=1, steps=['src/a.py', 'src/b.py'])
    add_basic_task(plan_id='rv-fresh', title='Fresh', deliverable=1, steps=['src/a.py', 'src/b.py'])
    monkeypatch.setattr(step_module, '_worktree_digest', lambda task: 'digest-before-edit')
    recorded = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-stale', task=1, step=1, outcome='done', reversal_worktree_digest='digest-before-edit'
        )
    )
    control_recorded = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-fresh', task=1, step=1, outcome='done', reversal_worktree_digest='digest-before-edit'
        )
    )
    assert recorded['status'] == 'success'
    assert control_recorded['status'] == 'success'

    monkeypatch.setattr(step_module, '_worktree_digest', lambda task: 'digest-after-edit')
    stale = cmd_finalize_step(_no_verdict_ns(plan_id='rv-stale', task=1, step=2, outcome='done'))
    monkeypatch.setattr(step_module, '_worktree_digest', lambda task: 'digest-before-edit')
    control = cmd_finalize_step(_no_verdict_ns(plan_id='rv-fresh', task=1, step=2, outcome='done'))

    assert stale['status'] == 'error'
    assert stale['error'] == 'reversal_verdict_stale'
    assert _persisted_task(plan_context, 'rv-stale')['status'] != 'done'
    assert control['status'] == 'success'
    assert control['task_status'] == 'done'


def test_task_of_a_plan_with_no_approved_decisions_closes_with_verdict_none(plan_context):
    """Edge: no approved decisions closes with verdict none; the missing-verdict control refuses."""
    add_basic_task(plan_id='rv-none', title='No Decisions', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-none-control', title='Missing Verdict Control', deliverable=1, steps=['src/a.py'])

    result = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-none',
            task=1,
            step=1,
            outcome='done',
            reversal_status='none',
            reversal_count=0,
        )
    )
    control = cmd_finalize_step(_no_verdict_ns(plan_id='rv-none-control'))

    assert result['status'] == 'success'
    assert result['task_status'] == 'done'
    verdict = _persisted_task(plan_context, 'rv-none')['reversal_verdict']
    assert verdict['status'] == 'none'
    assert verdict['reversal_count'] == 0
    assert verdict['not_checkable'] == []
    assert control['status'] == 'error'
    assert control['error'] == 'reversal_verdict_missing'


def test_error_verdict_refuses_to_close(plan_context):
    """Edge: a check status: error verdict refuses the close and hands back; the clean control closes."""
    add_basic_task(plan_id='rv-error', title='Error Verdict', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-error-control', title='Clean Control', deliverable=1, steps=['src/a.py'])

    result = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-error',
            task=1,
            step=1,
            outcome='done',
            reversal_status='error',
            reversal_count=0,
            reversal_worktree_digest=None,
        )
    )
    control = cmd_finalize_step(_finalize_step_ns(plan_id='rv-error-control', task=1, step=1, outcome='done'))
    replay = cmd_finalize_step(_no_verdict_ns(plan_id='rv-error'))

    assert result['status'] == 'error'
    assert result['error'] == 'reversal_verdict_error'
    persisted = _persisted_task(plan_context, 'rv-error')
    assert persisted['status'] != 'done'
    assert persisted['reversal_verdict']['status'] == 'error'
    assert replay['status'] == 'error'
    assert replay['error'] == 'reversal_verdict_error'
    assert control['status'] == 'success'
    assert control['task_status'] == 'done'


def test_a_recorded_verdict_is_stale_when_approved_decisions_change(plan_context, monkeypatch):
    """A new approved decision after the verdict was recorded refuses reuse; the unchanged-plan control closes."""
    ids = ('rv-decisions', 'rv-decisions-control')
    for plan_id in ids:
        add_basic_task(plan_id=plan_id, title='Decisions', deliverable=1, steps=['src/a.py', 'src/b.py'])
    monkeypatch.setattr(step_module, '_worktree_digest', lambda task: 'tree')
    for plan_id in ids:
        recorded = cmd_finalize_step(
            _finalize_step_ns(plan_id=plan_id, task=1, step=1, outcome='done', reversal_worktree_digest='tree')
        )
        assert recorded['status'] == 'success'
    log_dir = plan_context.plan_dir_for('rv-decisions') / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / 'decision.log').write_text('operator: new decision after the check\n', encoding='utf-8')

    stale = cmd_finalize_step(_no_verdict_ns(plan_id='rv-decisions', step=2))
    control = cmd_finalize_step(_no_verdict_ns(plan_id='rv-decisions-control', step=2))

    assert stale['status'] == 'error'
    assert stale['error'] == 'reversal_decisions_changed'
    assert _persisted_task(plan_context, 'rv-decisions')['status'] != 'done'
    assert control['status'] == 'success'
    assert control['task_status'] == 'done'


# =============================================================================
# Tests: the close reads the check's verdict record, not free flags (deliverable 1)
# =============================================================================


def test_a_forged_verdict_record_is_refused_as_untrusted(plan_context):
    """A verdict record whose digest does not cover its fields is refused; the authentic control closes."""
    add_basic_task(plan_id='rv-forged', title='Forged', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-forged-control', title='Authentic Control', deliverable=1, steps=['src/a.py'])
    digest = _current_worktree_digest('rv-forged', 1, 1)
    record = {
        'schema': VERDICT_RECORD_SCHEMA,
        'status': 'clean',
        'reversal_count': 0,
        'not_checkable': [],
        'confirmed_by_reading': [],
        'decisions_count': 0,
        'decision_ids': [],
        'base_ref': 'a' * 40,
        'worktree_digest': digest,
        'diff_digest': '0' * 64,
        'decisions_digest': '1' * 64,
        'verdict_digest': 'f' * 64,
    }
    cut = Path(plan_context.plan_dir_for('rv-forged')) / 'forged-verdict.json'
    cut.write_text(json.dumps(record), encoding='utf-8')

    refused = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-forged',
            task=1,
            step=1,
            outcome='done',
            reversal_verdict_file=str(cut),
        )
    )
    control = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-forged-control',
            task=1,
            step=1,
            outcome='done',
        )
    )

    assert refused['status'] == 'error'
    assert refused['error'] == 'reversal_verdict_untrusted'
    assert _persisted_task(plan_context, 'rv-forged')['status'] != 'done'
    assert control['status'] == 'success'


def test_a_reversal_record_paired_with_clean_fields_is_refused(plan_context):
    """Changing a reversal verdict's fields while keeping its digest is refused; a real clean record closes."""
    add_basic_task(plan_id='rv-swap', title='Swap', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-swap-control', title='Clean Control', deliverable=1, steps=['src/a.py'])
    digest = _current_worktree_digest('rv-swap', 1, 1)
    original = {
        'schema': VERDICT_RECORD_SCHEMA,
        'status': 'reversal',
        'reversal_count': 1,
        'not_checkable': [],
        'confirmed_by_reading': [],
        'decisions_count': 1,
        'decision_ids': ['UA-1'],
        'base_ref': 'a' * 40,
        'worktree_digest': digest,
        'diff_digest': '0' * 64,
        'decisions_digest': '1' * 64,
    }
    original['verdict_digest'] = verdict_record_digest(original)
    swapped = dict(original)
    swapped['status'] = 'clean'
    swapped['reversal_count'] = 0
    cut = Path(plan_context.plan_dir_for('rv-swap')) / 'swapped-verdict.json'
    cut.write_text(json.dumps(swapped), encoding='utf-8')

    refused = cmd_finalize_step(
        _finalize_step_ns(plan_id='rv-swap', task=1, step=1, outcome='done', reversal_verdict_file=str(cut))
    )
    control = cmd_finalize_step(_finalize_step_ns(plan_id='rv-swap-control', task=1, step=1, outcome='done'))

    assert refused['status'] == 'error'
    assert refused['error'] == 'reversal_verdict_untrusted'
    assert _persisted_task(plan_context, 'rv-swap')['status'] != 'done'
    assert control['status'] == 'success'


def test_a_supplied_record_over_a_different_diff_digest_refuses_as_stale(plan_context):
    """A verdict whose diff digest is not the live pinned-flag diff refuses stale; the matching control closes."""
    add_basic_task(plan_id='rv-diff-stale', title='Diff Stale', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-diff-stale-control', title='Diff Control', deliverable=1, steps=['src/a.py'])

    stale = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-diff-stale',
            task=1,
            step=1,
            outcome='done',
            reversal_diff_digest='f' * 64,
        )
    )
    control = cmd_finalize_step(_finalize_step_ns(plan_id='rv-diff-stale-control', task=1, step=1, outcome='done'))

    assert stale['status'] == 'error'
    assert stale['error'] == 'reversal_verdict_stale'
    assert _persisted_task(plan_context, 'rv-diff-stale')['status'] != 'done'
    assert control['status'] == 'success'
    assert control['task_status'] == 'done'


# =============================================================================
# Tests: verdict none has an authority (deliverable 2)
# =============================================================================


def _seed_snapshot(
    plan_context,
    plan_id: str,
    authorized_changes: list[dict],
    *,
    frozen: bool = False,
    recorded_digest: str | None = None,
    write_snapshot: bool = True,
    snapshot_text: str | None = None,
) -> Path:
    plan_dir = Path(plan_context.plan_dir_for(plan_id))
    (plan_dir / 'work').mkdir(parents=True, exist_ok=True)
    snapshot_path = plan_dir / 'work' / 'criteria-snapshot.json'
    if write_snapshot:
        if snapshot_text is not None:
            snapshot_path.write_text(snapshot_text, encoding='utf-8')
        else:
            snapshot_path.write_text(
                json.dumps({'schema': 'criteria-snapshot/1', 'authorized_changes': authorized_changes}),
                encoding='utf-8',
            )
    metadata: dict = {}
    if frozen:
        metadata['criteria_integrity'] = {
            'snapshot_frozen': True,
            'snapshot_digest': recorded_digest or '0' * 64,
        }
    (plan_dir / 'status.json').write_text(json.dumps({'metadata': metadata}), encoding='utf-8')
    return plan_dir


def test_a_plan_with_no_approved_decisions_closes_with_verdict_none(plan_context):
    """An approved-decisions snapshot with no authorized changes closes with the verdict word none."""
    add_basic_task(plan_id='rv-auth-none', title='None', deliverable=1, steps=['src/a.py'])
    _seed_snapshot(plan_context, 'rv-auth-none', [])

    result = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-auth-none', task=1, step=1, outcome='done', reversal_status='none', reversal_count=0
        )
    )

    assert result['status'] == 'success'
    assert result['task_status'] == 'done'
    verdict = _persisted_task(plan_context, 'rv-auth-none')['reversal_verdict']
    assert verdict['status'] == 'none'


def test_an_approved_decision_omitted_from_the_document_refuses(plan_context):
    """An empty decisions document cannot close while the authority returns an approved decision."""
    add_basic_task(plan_id='rv-omit', title='Omit', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-omit-control', title='Present Control', deliverable=1, steps=['src/a.py'])
    authorized = [
        {
            'deliverable': 1,
            'criterion': 'keep the parser',
            'decision': 'operator approved',
            'check': {'kind': 'line_preserved', 'path': 'src/a.py', 'value': 'keep'},
        }
    ]
    _seed_snapshot(plan_context, 'rv-omit', authorized)
    _seed_snapshot(plan_context, 'rv-omit-control', authorized)

    omitted = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-omit',
            task=1,
            step=1,
            outcome='done',
            reversal_status='none',
            reversal_count=0,
            reversal_decision_ids='',
        )
    )
    present = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-omit-control',
            task=1,
            step=1,
            outcome='done',
            reversal_status='clean',
            reversal_count=0,
            reversal_decision_ids='authorized-1',
            reversal_decision_bindings=[
                {
                    'id': 'authorized-1',
                    'statement': 'D1: keep the parser — operator approved',
                    'check': {'kind': 'line_preserved', 'path': 'src/a.py', 'value': 'keep'},
                }
            ],
        )
    )

    assert omitted['status'] == 'error'
    assert omitted['error'] == 'reversal_decision_omitted'
    assert _persisted_task(plan_context, 'rv-omit')['status'] != 'done'
    assert present['status'] == 'success'
    assert present['task_status'] == 'done'


def test_a_substituted_approved_decision_check_is_refused_as_mismatch(plan_context):
    """Reusing an approved id with a different check is refused; the matching binding control closes."""
    add_basic_task(plan_id='rv-sub', title='Sub', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-sub-control', title='Match Control', deliverable=1, steps=['src/a.py'])
    authorized = [
        {
            'deliverable': 1,
            'criterion': 'keep the parser',
            'decision': 'operator approved',
            'check': {'kind': 'line_preserved', 'path': 'src/a.py', 'value': 'keep'},
        }
    ]
    _seed_snapshot(plan_context, 'rv-sub', authorized)
    _seed_snapshot(plan_context, 'rv-sub-control', authorized)
    statement = 'D1: keep the parser — operator approved'

    substituted = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-sub',
            task=1,
            step=1,
            outcome='done',
            reversal_status='clean',
            reversal_count=0,
            reversal_decision_ids='authorized-1',
            reversal_decision_bindings=[
                {
                    'id': 'authorized-1',
                    'statement': statement,
                    'check': {'kind': 'line_preserved', 'path': 'src/other.py', 'value': 'harmless'},
                }
            ],
        )
    )
    control = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-sub-control',
            task=1,
            step=1,
            outcome='done',
            reversal_status='clean',
            reversal_count=0,
            reversal_decision_ids='authorized-1',
            reversal_decision_bindings=[
                {
                    'id': 'authorized-1',
                    'statement': statement,
                    'check': {'kind': 'line_preserved', 'path': 'src/a.py', 'value': 'keep'},
                }
            ],
        )
    )

    assert substituted['status'] == 'error'
    assert substituted['error'] == 'reversal_decision_mismatch'
    assert _persisted_task(plan_context, 'rv-sub')['status'] != 'done'
    assert control['status'] == 'success'
    assert control['task_status'] == 'done'


def test_a_fabricated_clean_record_over_a_reversing_live_diff_is_refused(plan_context, monkeypatch):
    """A self-consistent clean record cannot close when the live diff reverses an approved decision."""
    add_basic_task(plan_id='rv-forged-clean', title='Forged Clean', deliverable=1, steps=['src/a.py'])
    authorized = [
        {
            'deliverable': 1,
            'criterion': 'keep the parser',
            'decision': 'operator approved',
            'check': {'kind': 'line_preserved', 'path': 'src/a.py', 'value': 'keep'},
        }
    ]
    _seed_snapshot(plan_context, 'rv-forged-clean', authorized)
    reversing_diff = b'diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n@@ -1,2 +1,1 @@\n-keep\n x\n'
    monkeypatch.setattr(step_module, 'current_diff_bytes', lambda base: reversing_diff)
    monkeypatch.setattr(step_module, 'current_diff_digest', lambda base: hashlib.sha256(reversing_diff).hexdigest())
    statement = 'D1: keep the parser — operator approved'

    refused = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-forged-clean',
            task=1,
            step=1,
            outcome='done',
            reversal_status='clean',
            reversal_count=0,
            reversal_decision_ids='authorized-1',
            reversal_decision_bindings=[
                {
                    'id': 'authorized-1',
                    'statement': statement,
                    'check': {'kind': 'line_preserved', 'path': 'src/a.py', 'value': 'keep'},
                }
            ],
            reversal_diff_digest=hashlib.sha256(reversing_diff).hexdigest(),
        )
    )

    assert refused['status'] == 'error'
    assert refused['error'] == 'reversal_verdict_reversal'
    assert _persisted_task(plan_context, 'rv-forged-clean')['status'] != 'done'


def test_tampered_or_deleted_snapshot_stops_the_close_never_records_none(plan_context):
    """A tampered or deleted frozen snapshot stops the close with the authority's error."""
    authorized = [{'deliverable': 1, 'criterion': 'c', 'decision': 'd', 'check': None}]
    add_basic_task(plan_id='rv-tamper', title='Tamper', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-deleted', title='Deleted', deliverable=1, steps=['src/a.py'])
    _seed_snapshot(plan_context, 'rv-tamper', authorized, frozen=True, recorded_digest='0' * 64)
    _seed_snapshot(plan_context, 'rv-deleted', authorized, frozen=True, recorded_digest='0' * 64, write_snapshot=False)

    tampered = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-tamper',
            task=1,
            step=1,
            outcome='done',
            reversal_status='none',
            reversal_count=0,
            reversal_decision_ids='authorized-1',
        )
    )
    deleted = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-deleted',
            task=1,
            step=1,
            outcome='done',
            reversal_status='none',
            reversal_count=0,
            reversal_decision_ids='authorized-1',
        )
    )

    assert tampered['status'] == 'error'
    assert tampered['error'] == 'frozen_snapshot_tampered'
    assert deleted['status'] == 'error'
    assert deleted['error'] == 'frozen_snapshot_deleted'
    assert _persisted_task(plan_context, 'rv-tamper')['status'] != 'done'
    assert _persisted_task(plan_context, 'rv-deleted')['status'] != 'done'


def test_unreadable_authority_is_refused_as_unobserved(plan_context):
    """An authority whose snapshot cannot be read is never read as no approved decisions."""
    add_basic_task(plan_id='rv-unreadable', title='Unreadable', deliverable=1, steps=['src/a.py'])
    _seed_snapshot(plan_context, 'rv-unreadable', [], snapshot_text='{not json')

    result = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-unreadable',
            task=1,
            step=1,
            outcome='done',
            reversal_status='none',
            reversal_count=0,
        )
    )

    assert result['status'] == 'error'
    assert result['error'] == 'reversal_verdict_unobserved'
    assert _persisted_task(plan_context, 'rv-unreadable')['status'] != 'done'


# =============================================================================
# Tests: the owed close and the baseline-less rollout (deliverable 3)
# =============================================================================


def test_owed_close_after_a_build_rewrite_carries_a_fresh_verdict_and_closes(plan_context, monkeypatch):
    """The owed close with a fresh record closes after the tree changes; the stale record refuses."""
    add_basic_task(plan_id='rv-owed-fresh', title='Owed Fresh', deliverable=1, steps=['src/a.py'])
    add_basic_task(plan_id='rv-owed-stale', title='Owed Stale', deliverable=1, steps=['src/a.py'])
    monkeypatch.setattr(step_module, '_worktree_digest', lambda task: 'tree-after-build')
    fresh = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-owed-fresh',
            task=1,
            step=1,
            outcome='done',
            reversal_worktree_digest='tree-after-build',
        )
    )
    stale = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-owed-stale',
            task=1,
            step=1,
            outcome='done',
            reversal_worktree_digest='tree-before-rewrite',
        )
    )

    assert fresh['status'] == 'success'
    assert fresh['task_status'] == 'done'
    assert stale['status'] == 'error'
    assert stale['error'] == 'reversal_verdict_stale'


def test_a_baseline_less_already_open_task_states_the_recovery_and_the_update_records_it(plan_context):
    """A task with no task_start_sha refuses naming the exact recovery; the recorded baseline then closes."""
    add_basic_task(plan_id='rv-nobaseline', title='No Baseline', deliverable=1, steps=['src/a.py'])
    persisted = _persisted_task(plan_context, 'rv-nobaseline')
    persisted['status'] = 'in_progress'
    persisted.pop('task_start_sha', None)
    _write_persisted_task(plan_context, 'rv-nobaseline', persisted)
    head = _head_sha()

    refused = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-nobaseline',
            task=1,
            step=1,
            outcome='done',
            reversal_worktree_digest='digest',
        )
    )
    recovered = cmd_update(
        Namespace(
            plan_id='rv-nobaseline',
            task_number=1,
            title=None,
            description=None,
            depends_on=None,
            status=None,
            domain=None,
            profile=None,
            skills=None,
            deliverable=None,
            cost_size=None,
            predicted_cost_tokens=None,
            envelope_id=None,
            task_start_sha=head,
        )
    )
    closed = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-nobaseline',
            task=1,
            step=1,
            outcome='done',
        )
    )

    assert refused['status'] == 'error'
    assert refused['error'] == 'reversal_verdict_unobserved'
    assert 'manage-tasks update' in refused['message']
    assert '--task-start-sha' in refused['message']
    assert recovered['status'] == 'success'
    assert recovered['task']['task_start_sha'] == head
    assert _persisted_task(plan_context, 'rv-nobaseline')['task_start_sha'] == head
    assert closed['status'] == 'success'
    assert closed['task_status'] == 'done'


def test_an_explicit_baseline_with_opening_status_is_applied_not_auto_captured(plan_context):
    """--status in_progress --task-start-sha records the explicit baseline; the automatic capture is skipped."""
    add_basic_task(plan_id='rv-update-explicit', title='Explicit Baseline', deliverable=1, steps=['src/a.py'])
    supplied = 'a' * 40

    result = cmd_update(
        Namespace(
            plan_id='rv-update-explicit',
            task_number=1,
            title=None,
            description=None,
            depends_on=None,
            status='in_progress',
            domain=None,
            profile=None,
            skills=None,
            deliverable=None,
            cost_size=None,
            predicted_cost_tokens=None,
            envelope_id=None,
            task_start_sha=supplied,
        )
    )

    assert result['status'] == 'success', result
    persisted = _persisted_task(plan_context, 'rv-update-explicit')
    assert persisted['status'] == 'in_progress'
    assert persisted['task_start_sha'] == supplied


def test_a_baseline_less_task_with_approved_decisions_states_the_exact_recovery(plan_context):
    """The authority recompute does not hide the baseline-less recovery message."""
    add_basic_task(plan_id='rv-nobaseline-auth', title='No Baseline Auth', deliverable=1, steps=['src/a.py'])
    persisted = _persisted_task(plan_context, 'rv-nobaseline-auth')
    persisted['status'] = 'in_progress'
    persisted.pop('task_start_sha', None)
    _write_persisted_task(plan_context, 'rv-nobaseline-auth', persisted)
    authorized = [
        {
            'deliverable': 1,
            'criterion': 'keep the parser',
            'decision': 'operator approved',
            'check': {'kind': 'line_preserved', 'path': 'src/a.py', 'value': 'keep'},
        }
    ]
    _seed_snapshot(plan_context, 'rv-nobaseline-auth', authorized)

    refused = cmd_finalize_step(
        _finalize_step_ns(
            plan_id='rv-nobaseline-auth',
            task=1,
            step=1,
            outcome='done',
            reversal_decision_ids='authorized-1',
            reversal_decision_bindings=[
                {
                    'id': 'authorized-1',
                    'statement': 'D1: keep the parser — operator approved',
                    'check': {'kind': 'line_preserved', 'path': 'src/a.py', 'value': 'keep'},
                }
            ],
        )
    )

    assert refused['status'] == 'error'
    assert refused['error'] == 'reversal_verdict_unobserved'
    assert 'manage-tasks update' in refused['message']
    assert '--task-start-sha' in refused['message']


def _head_sha() -> str:
    completed = subprocess.run(
        ['git', '-C', os.getcwd(), 'rev-parse', 'HEAD'],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def test_execution_and_workflow_docs_name_the_owed_close_flags_and_baseline_rollout():
    """execution.md names who runs the owed-close check and with which flags; workflow.md documents the rollout."""
    root = Path(__file__).parents[3]
    execution = (root / 'marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md').read_text(
        encoding='utf-8'
    )
    workflow = (root / 'marketplace/bundles/plan-marshall/skills/phase-5-execute/standards/workflow.md').read_text(
        encoding='utf-8'
    )

    assert 'ORCHESTRATOR runs the reversal check' in execution
    assert '--verdict-out {verdict_file}' in execution
    assert '--reversal-verdict-file {verdict_file}' in execution
    assert '--base-ref {task_start_sha}' in execution
    assert 'Baseline-less rollout' in workflow
    assert '--task-start-sha <start-commit-sha>' in workflow
    assert 'git rev-parse HEAD' in workflow
