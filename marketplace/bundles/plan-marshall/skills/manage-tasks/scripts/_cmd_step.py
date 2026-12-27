#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Step management command handlers for manage-tasks.py.

Contains: finalize-step, add-step, remove-step subcommands.
"""

import hashlib
import json
from pathlib import Path

from _criteria_snapshot import SNAPSHOT_FILE, authorized_decision_records
from _task_artifacts import (
    TASK_START_SHA_FIELD,
    BaselineRefused,
    capture_task_start_sha,
    current_diff_bytes,
    current_diff_digest,
    current_worktree_state_digest,
    emit_artifact_lines,
    is_object_id,
    plan_branch_start,
    recorded_baseline,
)
from _tasks_core import (
    MANAGE_TASKS_COMMAND,
    calculate_progress,
    find_task_file,
    format_task_file,
    get_tasks_dir,
    is_finished_step,
    is_infeasible,
    normalize_step_path,
    output_error,
    parse_task_file,
    refuse_infeasible,
    validate_step_intent,
)
from constants import FILE_SOLUTION_OUTLINE
from decision_check import (
    REVERSAL_STATUS_WORDS,
    stored_verdict_record,
    verdict_record_is_authentic,
)
from file_ops import atomic_write_file, cwd_checkout_root, get_plan_dir
from plan_logging import get_log_path, log_entry

#: Task statuses from which this call CANNOT be the task's opening transition,
#: because the record already says the task was observed running (or has already
#: run).
#:
#: ⛔ `done` and `failed` belong here for the SAME reason `in_progress` does, and
#: leaving them out was the residual half of this gate. A persisted `done` task
#: carrying no baseline — one closed before this field existed, or hand-edited —
#: reached the capture on a RETRY of its closing call and got the current HEAD
#: stamped on it, i.e. a base taken AFTER every edit that task made. The write
#: persists, and because a recorded baseline is never replaced a later `update
#: --status in_progress` reopening KEEPS that wrong base rather than recording
#: the start of the plan's branch. A guessed base is worse than none:
#: `emit_artifact_lines` returns [] for a baseline-less task precisely so a wrong
#: list cannot be published as a confident one.
_ALREADY_OPENED_TASK_STATUSES = ('in_progress', 'done', 'failed')


def has_been_opened(task: dict) -> bool:
    """Report whether ``task`` has run before, so the current HEAD is too late for its baseline.

    A reset task is ``pending`` again, so its status alone does not say so; a
    finished step does.
    """
    if task.get('status') in _ALREADY_OPENED_TASK_STATUSES:
        return True
    return any(is_finished_step(step) for step in task.get('steps', []))


#: Explicit flag that holds a task open for orchestrator-tier verification. A
#: task whose last step finalizes MUST NOT read `done` when the caller passes
#: `--verification-owed` — its test run has not started yet (the
#: orchestrator-tier build runs after the leaf yields), so closing it would
#: leave a failure with no task to reopen. The task stays `in_progress`
#: carrying `verification_owed: True` until the orchestrator-tier build
#: reports; the orchestrator then closes it via `finalize-step
#: --verification-complete` (see manage-tasks/SKILL.md § "Finalize-step
#: verification-owed flag contract"). The profile name alone never triggers
#: the hold — the script never resolves tiers itself, it only honors the
#: explicit flag the leaf passes.
_VERIFICATION_OWED_FLAG_ONLY = True

#: The task-record field carrying the recorded reversal-check verdict.
REVERSAL_VERDICT_FIELD = 'reversal_verdict'

#: The verdict status values the closing step accepts, derived from the producer's vocabulary.
REVERSAL_STATUSES = REVERSAL_STATUS_WORDS

#: Refusal codes for a task close that cannot proceed.
ERROR_REVERSAL_MISSING = 'reversal_verdict_missing'
ERROR_REVERSAL_STALE = 'reversal_verdict_stale'
ERROR_REVERSAL_UNOBSERVED = 'reversal_verdict_unobserved'
ERROR_REVERSAL_DECISIONS_CHANGED = 'reversal_decisions_changed'
ERROR_REVERSAL_REVERSAL = 'reversal_verdict_reversal'
ERROR_REVERSAL_ERROR = 'reversal_verdict_error'
ERROR_NOT_CHECKABLE_UNCONFIRMED = 'reversal_not_checkable_unconfirmed'
ERROR_REVERSAL_STATUS_INVALID = 'reversal_status_invalid'
ERROR_REVERSAL_UNTRUSTED = 'reversal_verdict_untrusted'
ERROR_REVERSAL_DECISION_OMITTED = 'reversal_decision_omitted'
ERROR_REVERSAL_DECISION_MISMATCH = 'reversal_decision_mismatch'

#: Refusal code of a call that would close a verification-owed task as done
#: without ``--verification-complete``.
ERROR_OWED_CLOSE_REQUIRES_COMPLETE = 'verification_owed_close_requires_complete'


def _refuse_owed_close(plan_id: str, task_number: int, step: int, outcome: str, *, hold_available: bool) -> dict:
    """Build the refusal for a close that would drop the owed hold; the caller writes nothing.

    ``hold_available`` is false for a task whose ``owed_rung`` is ``deferred``:
    ``--verification-owed`` is ignored there, so the message does not offer it.
    """
    call = (
        f'{MANAGE_TASKS_COMMAND} finalize-step --plan-id {plan_id} --task-number {task_number} '
        f'--step {step} --outcome {outcome}'
    )
    hold = (
        '; the same call with --verification-owed in place of --verification-complete keeps the hold'
        if hold_available
        else ''
    )
    return output_error(
        f'TASK-{task_number} is verification-owed: it waits for an orchestrator-tier build, and this call would '
        'close it as done before that build has reported. Nothing was written. Once the build has reported and '
        f'admits the close, `{call} --verification-complete --reversal-verdict-file PATH` closes the task{hold}',
        ERROR_OWED_CLOSE_REQUIRES_COMPLETE,
    )


def _split_ids(raw: object) -> list[str]:
    """Split a comma-separated decision-id flag into a list of ids."""
    if not isinstance(raw, str):
        return []
    return [item.strip() for item in raw.split(',') if item.strip()]


def _worktree_digest(task: dict) -> str | None:
    """Return the worktree state digest against the task baseline, or ``None``."""
    base = task.get(TASK_START_SHA_FIELD)
    if not isinstance(base, str) or not is_object_id(base):
        return None
    return current_worktree_state_digest(base)


def _load_reversal_verdict(args) -> tuple[dict | None, dict | None]:
    """Load the verdict record the reversal check emitted, or an error dict.

    ``(None, None)`` means the call supplied no verdict record at all.
    """
    path = getattr(args, 'reversal_verdict_file', None)
    if not path:
        return None, None
    try:
        record = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return None, {
            'error': ERROR_REVERSAL_UNTRUSTED,
            'message': f'the reversal verdict record could not be read: {exc}',
        }
    if not verdict_record_is_authentic(record):
        return None, {
            'error': ERROR_REVERSAL_UNTRUSTED,
            'message': (
                'the supplied reversal verdict record is not a check-produced record: its digest does not '
                'cover its fields; run the reversal check and pass the record it emits'
            ),
        }
    status = record.get('status')
    count = record.get('reversal_count')
    if status not in REVERSAL_STATUSES:
        return None, {
            'error': ERROR_REVERSAL_UNTRUSTED,
            'message': f'the reversal verdict record status must be one of {", ".join(REVERSAL_STATUSES)}',
        }
    if not isinstance(count, int) or isinstance(count, bool) or count < 0:
        return None, {
            'error': ERROR_REVERSAL_UNTRUSTED,
            'message': 'the reversal verdict record must carry a non-negative integer reversal_count',
        }
    for field in ('not_checkable', 'confirmed_by_reading', 'decision_ids'):
        value = record.get(field)
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            return None, {
                'error': ERROR_REVERSAL_UNTRUSTED,
                'message': f'the reversal verdict record field {field} must be a list of decision ids',
            }
    bindings = record.get('decision_bindings')
    if not isinstance(bindings, list) or any(not isinstance(item, dict) for item in bindings):
        return None, {
            'error': ERROR_REVERSAL_UNTRUSTED,
            'message': 'the reversal verdict record field decision_bindings must be a list of decision records',
        }
    worktree_digest = record.get('worktree_digest')
    if worktree_digest is not None and not isinstance(worktree_digest, str):
        return None, {
            'error': ERROR_REVERSAL_UNTRUSTED,
            'message': 'the reversal verdict record worktree_digest must be a string or absent',
        }
    return record, None


def _canonical_json(value: object) -> str:
    """Canonical JSON used to compare one approved decision binding."""
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def baseline_recovery_call(plan_id: str, task_number: object) -> str:
    """Name the ``update --task-start-sha`` call that records the start of the plan's branch.

    The commit is the merge base when it can be read; otherwise a placeholder
    stands in and the sentence says where the commit comes from and why it could
    not be read here.
    """
    try:
        start, source = plan_branch_start(plan_id), "the merge base of HEAD and the plan's base branch"
    except BaselineRefused as refused:
        start = '<start-commit-sha>'
        source = f"`git merge-base HEAD origin/<base-branch>` prints it once the plan's base branch is known; {refused}"
    return (
        f'`{MANAGE_TASKS_COMMAND} update --plan-id {plan_id} --task-number {task_number} '
        f'--task-start-sha {start}` ({source})'
    )


def _baseline_is_missing(task: dict) -> bool:
    """Report whether ``task`` carries no baseline: none, a malformed one, or one whose commit is gone.

    A repository that cannot be read shows none of the three, so it is not
    reported as a missing baseline.
    """
    try:
        return recorded_baseline(task) is None
    except BaselineRefused:
        return False


def _task_label_and_number(task: dict, task_number: int | None) -> tuple[str, object]:
    raw_number = task.get('number', task_number)
    label = f'TASK-{raw_number:03d}' if isinstance(raw_number, int) else 'the task'
    return label, raw_number if isinstance(raw_number, int) else task_number


def _missing_baseline_message(plan_id: str, task: dict, task_number: int | None = None) -> str:
    """The actionable refusal sentence for a task that carries no readable baseline."""
    label, number_arg = _task_label_and_number(task, task_number)
    stored = task.get(TASK_START_SHA_FIELD)
    if isinstance(stored, str) and is_object_id(stored):
        state = f'records the {TASK_START_SHA_FIELD} baseline {stored}, which names no commit of this repository'
    else:
        state = f'carries no readable {TASK_START_SHA_FIELD} baseline'
    return (
        f'{label} {state}, '
        "so the worktree state cannot be observed against the task start; record the start of the plan's branch "
        f'with {baseline_recovery_call(plan_id, number_arg)}, then re-run the reversal check and close'
    )


def _unobserved_baseline_message(plan_id: str, task: dict, task_number: int | None, unobserved: str) -> str:
    """Complete the refusal ``unobserved`` states with the call that helps.

    A baseline whose commit is gone gets the recovery of a missing one. Any
    other state that could not be observed is sent to the reset, which reports
    why the repository cannot be read.
    """
    if _baseline_is_missing(task):
        return _missing_baseline_message(plan_id, task, task_number)
    _label, number_arg = _task_label_and_number(task, task_number)
    return (
        f'{unobserved}; `{MANAGE_TASKS_COMMAND} update --plan-id {plan_id} --task-number {number_arg} '
        '--status pending` reports as task_start_state_unreadable why the repository cannot be read, and '
        'otherwise reopens the last step for a repeated run and reversal check'
    )


def _approved_decision_authority(plan_id: str) -> tuple[list[dict] | None, dict | None]:
    """Return the approved decision records ``criteria-decisions`` reports, or an error.

    ``snapshot_absent`` is the answered legacy absence (no approved decisions);
    a tampered or deleted snapshot stops, and any authority that cannot be read
    is refused as unobserved rather than read as no decisions.
    """
    try:
        result = authorized_decision_records(plan_id)
    except Exception as exc:
        return None, {
            'error': ERROR_REVERSAL_UNOBSERVED,
            'message': f'the approved-decision authority could not be read: {exc}',
        }
    if not isinstance(result, dict) or result.get('status') != 'success':
        code = result.get('error') if isinstance(result, dict) else None
        message = result.get('message') if isinstance(result, dict) else None
        if code == 'snapshot_absent':
            return [], None
        if code in ('frozen_snapshot_tampered', 'frozen_snapshot_deleted'):
            return None, {'error': code, 'message': message or f'the approved-decision authority reported {code}'}
        return None, {
            'error': ERROR_REVERSAL_UNOBSERVED,
            'message': f'the approved-decision authority could not be read: {message or code or "unknown failure"}',
        }
    decisions = result.get('decisions')
    if not isinstance(decisions, list):
        return None, {
            'error': ERROR_REVERSAL_UNOBSERVED,
            'message': 'the approved-decision authority returned no decisions list',
        }
    records: list[dict] = []
    for decision in decisions:
        if not isinstance(decision, dict) or not isinstance(decision.get('id'), str) or not decision['id']:
            return None, {
                'error': ERROR_REVERSAL_UNOBSERVED,
                'message': 'the approved-decision authority returned a malformed decision record',
            }
        records.append(decision)
    return records, None


def _check_decisions_authority(
    plan_id: str, verdict: dict, task: dict | None = None
) -> tuple[dict | None, str | None, str | None]:
    """Compare the verdict's evaluated decisions with the plan's approved ones.

    Each approved decision's ``id``, ``statement`` and ``check`` must match the
    binding the check recorded, so a document that reuses an approved id with a
    harmless substituted check is refused. Returns
    ``(error, refusal_code, message)``.
    """
    approved, authority_error = _approved_decision_authority(plan_id)
    if authority_error is not None:
        return authority_error, None, None
    evaluated = verdict.get('decision_ids')
    evaluated_ids = set(evaluated) if isinstance(evaluated, list) else set()
    missing = [str(decision['id']) for decision in (approved or []) if str(decision['id']) not in evaluated_ids]
    if missing:
        return (
            None,
            ERROR_REVERSAL_DECISION_OMITTED,
            (
                f'the decisions document omitted approved decision(s): {", ".join(missing)}; '
                'include every decision criteria-decisions returns for the plan'
            ),
        )
    bindings = verdict.get('decision_bindings')
    by_id = (
        {
            str(binding['id']): binding
            for binding in bindings
            if isinstance(binding, dict) and isinstance(binding.get('id'), str)
        }
        if isinstance(bindings, list)
        else {}
    )
    for decision in approved or []:
        decision_id = str(decision['id'])
        binding = by_id.get(decision_id)
        if binding is None:
            return (
                None,
                ERROR_REVERSAL_DECISION_OMITTED,
                f'the decisions document omitted approved decision {decision_id}',
            )
        expected = {
            'id': decision_id,
            'statement': decision.get('statement'),
            'check': decision.get('check'),
        }
        actual = {
            'id': decision_id,
            'statement': binding.get('statement'),
            'check': binding.get('check'),
        }
        if _canonical_json(expected) != _canonical_json(actual):
            return (
                None,
                ERROR_REVERSAL_DECISION_MISMATCH,
                (
                    f'the decisions document changed approved decision {decision_id}; '
                    'each approved id, statement and check must match criteria-decisions'
                ),
            )
    if approved:
        if verdict.get('status') == 'none':
            return (
                None,
                ERROR_REVERSAL_UNTRUSTED,
                'the verdict status none cannot accompany approved decisions; run the reversal check',
            )
        recorded_not_checkable = list(verdict.get('not_checkable') or [])
        if recorded_not_checkable and verdict.get('status') in ('clean', 'none'):
            return (
                None,
                ERROR_REVERSAL_UNTRUSTED,
                'a clean or none verdict cannot carry not_checkable decisions',
            )
    if approved and task is not None:
        baseline = task.get(TASK_START_SHA_FIELD)
        if not isinstance(baseline, str) or not is_object_id(baseline):
            return (
                {
                    'error': ERROR_REVERSAL_UNOBSERVED,
                    'message': _missing_baseline_message(plan_id, task),
                },
                None,
                None,
            )
        diff_bytes = current_diff_bytes(baseline)
        if diff_bytes is None:
            return (
                {
                    'error': ERROR_REVERSAL_UNOBSERVED,
                    'message': _unobserved_baseline_message(
                        plan_id, task, None, 'the live worktree diff against the task baseline could not be observed'
                    ),
                },
                None,
                None,
            )
        try:
            from reversal_check import evaluate_authority_decisions

            recomputed = evaluate_authority_decisions(
                approved,
                diff_bytes.decode('utf-8', 'replace'),
                base_ref=baseline,
                repo_root=str(cwd_checkout_root()),
            )
        except Exception as exc:
            return (
                {
                    'error': ERROR_REVERSAL_UNOBSERVED,
                    'message': f'the approved decisions could not be re-evaluated against the live diff: {exc}',
                },
                None,
                None,
            )
        if recomputed['reversal_count'] > 0:
            return (
                None,
                ERROR_REVERSAL_REVERSAL,
                (
                    f'the live diff reverses {recomputed["reversal_count"]} approved decision(s); '
                    'the verdict cannot report a clean close'
                ),
            )
        recorded_ids = set(verdict.get('not_checkable') or [])
        missing_not_checkable = [
            decision_id for decision_id in recomputed['not_checkable'] if decision_id not in recorded_ids
        ]
        if missing_not_checkable:
            return (
                None,
                ERROR_REVERSAL_UNTRUSTED,
                (
                    'the verdict does not report not_checkable approved decision(s) found on the live diff: '
                    f'{", ".join(missing_not_checkable)}'
                ),
            )
        if recomputed['verdict'] == 'not_checkable' and verdict.get('status') == 'clean':
            return (
                None,
                ERROR_REVERSAL_UNTRUSTED,
                'the live diff has not_checkable approved decisions but the verdict records status clean',
            )
    return None, None, None


def _stored_reversal_verdict(verdict: dict) -> dict:
    """Build the task-record verdict shape from a check-produced record."""
    return stored_verdict_record(verdict)


def _reversal_refusal(verdict: dict) -> tuple[str, str] | None:
    """Return ``(code, message)`` when the verdict forbids closing, else ``None``."""
    status = verdict.get('status')
    count = verdict.get('reversal_count')
    not_checkable = verdict.get('not_checkable') or []
    confirmed = verdict.get('confirmed_by_reading') or []
    if status == 'error':
        return (
            ERROR_REVERSAL_ERROR,
            'the reversal check returned status: error; the task stays not-done and hands back',
        )
    if status == 'reversal' or (isinstance(count, int) and count > 0):
        return (
            ERROR_REVERSAL_REVERSAL,
            f'the reversal check reported {count} reversal(s); the task stays not-done and hands back',
        )
    if status == 'not_checkable' or not_checkable:
        if not not_checkable:
            return (
                ERROR_NOT_CHECKABLE_UNCONFIRMED,
                'the verdict is not_checkable but names no decision confirmed by reading',
            )
        missing = [item for item in not_checkable if item not in confirmed]
        if missing:
            return (
                ERROR_NOT_CHECKABLE_UNCONFIRMED,
                f'not_checkable decisions were not recorded as confirmed by reading: {", ".join(missing)}',
            )
    return None


def _approved_decisions_digest(plan_id: str) -> str | None:
    """Return a digest of the plan's approved-decision surfaces, or ``None``.

    Covers the solution outline, the criteria snapshot and the decision log so
    a stored verdict cannot be reused after an operator records a new decision
    in any of those files.
    """
    try:
        plan_dir = get_plan_dir(plan_id)
    except Exception:
        return None
    digest = hashlib.sha256()
    surfaces = (
        ('outline', plan_dir / FILE_SOLUTION_OUTLINE),
        ('snapshot', plan_dir / SNAPSHOT_FILE),
        ('decision-log', get_log_path(plan_id, 'decision')),
    )
    for label, path in surfaces:
        try:
            data = path.read_bytes()
        except FileNotFoundError:
            digest.update(b'absent\0' + label.encode() + b'\0')
            continue
        except OSError:
            return None
        digest.update(b'present\0' + label.encode() + b'\0')
        digest.update(len(data).to_bytes(8, 'big'))
        digest.update(data)
    return digest.hexdigest()


def cmd_finalize_step(args) -> dict:
    """Handle 'finalize-step' subcommand.

    Consolidates step-done, step-skip, and step-fail into a single command with --outcome parameter.
    Marks step with outcome (done/skipped/failed), auto-advances current_step, and
    auto-completes task if all steps are finished. Task status is 'failed' when any step failed.

    Returns structured output with:
    - finalized: details of the completed step
    - next_step: next pending step (or null)
    - task_complete: whether all steps are done
    - progress: "completed/total" string
    """
    task_dir = get_tasks_dir(args.plan_id)

    filepath = find_task_file(task_dir, args.task_number)
    if not filepath:
        return output_error(f'Task TASK-{args.task_number} not found')

    content = filepath.read_text(encoding='utf-8')
    task = parse_task_file(content)

    steps = task.get('steps', [])
    step_found = None
    for step in steps:
        if step['number'] == args.step:
            step_found = step
            break

    if not step_found:
        return output_error(f'Step {args.step} not found in TASK-{args.task_number}')

    if is_infeasible(task):
        return refuse_infeasible(args.plan_id, args.task_number)

    # Capture the task-start baseline only when THIS call actually opens the
    # task, decided before anything below writes to the record. An unconditional
    # capture stamped a baseline on a task that was ALREADY `in_progress` and
    # carried none — at the current HEAD, i.e. AFTER that task's earlier edits
    # had landed — so the artifact diff silently omitted them. That defeats
    # `emit_artifact_lines`' own honesty guard, which returns [] for a
    # baseline-less task precisely because a guessed base is worse than none. The
    # capture remains idempotent, so a task that already carries a SHA keeps it
    # whichever entry path opened it.
    #
    # The gate reads EVERY sign that the task has run, not `in_progress` alone —
    # see `has_been_opened`. On a `done` or `failed` record, or a `pending` one
    # with a finished step, this call is a retry rather than an opening.
    if not has_been_opened(task):
        capture_task_start_sha(task)

    supplied_verdict, verdict_error = _load_reversal_verdict(args)
    if verdict_error is not None:
        return output_error(verdict_error['message'], verdict_error['error'])

    # Preview whether THIS call closes the task as done, before mutating the
    # step or task status: the closing step must carry a reversal verdict
    # recorded after the task's last edit.
    terminal_statuses = ('done', 'skipped', 'failed')
    preview_statuses = [args.outcome if step['number'] == args.step else step['status'] for step in steps]
    all_terminal = all(status in terminal_statuses for status in preview_statuses)
    has_failed = any(status == 'failed' for status in preview_statuses)

    # Verification-owed hold: a task whose verification is owed to the
    # orchestrator tier stays open until that build reports. When every step
    # is terminal with no failure and the leaf passed --verification-owed for
    # a handed-back orchestrator-tier run, the task keeps `in_progress` with
    # the `verification_owed` marker instead of flipping to `done` — unless
    # this call carries --verification-complete, the orchestrator's close
    # after the build reported green. The profile name alone never triggers
    # the hold. The marker is what `next` skips on (an owed task has no
    # actionable step) and what the orchestrator closes; a task that reached
    # `done` keeps none.
    verification_owed_call = getattr(args, 'verification_owed', False) is True
    verification_complete_call = getattr(args, 'verification_complete', False) is True
    # Script-level enforcement of a recorded deferral: a task stamped
    # `verification.owed_rung: deferred` belongs to a deliverable whose build is
    # owed at the chain tail, so it must NOT open an owed hold of its own — that
    # is exactly the per-task build the deferral exists to prevent. The leaf's
    # prose states the same rule; enforcing it here means a leaf that passes the
    # flag anyway cannot stall the task.
    #
    # `verification` is read defensively: a record can carry `verification: null`
    # (a hand-written or partially composed task), and `None.get` would raise on a
    # close that has nothing to do with the deferral rule.
    task_verification = task.get('verification')
    owed_rung = task_verification.get('owed_rung') if isinstance(task_verification, dict) else None
    owed_rung_dropped = verification_owed_call and owed_rung == 'deferred'
    if owed_rung_dropped:
        verification_owed_call = False
    owed_open = all_terminal and not has_failed and verification_owed_call
    owed_still_open = owed_open and not verification_complete_call

    # A task that already carries the marker waits for a build. A call that would
    # close it as done without --verification-complete would drop the hold before
    # that build has reported, so it is refused before anything is written.
    closes_as_done = all_terminal and not has_failed and not owed_still_open
    if task.get('verification_owed') is True and closes_as_done and not verification_complete_call:
        return _refuse_owed_close(
            args.plan_id, args.task_number, args.step, args.outcome, hold_available=owed_rung != 'deferred'
        )

    if all_terminal and not has_failed and not owed_still_open:
        if supplied_verdict is not None:
            authority_error, omission_code, omission_message = _check_decisions_authority(
                args.plan_id, supplied_verdict, task
            )
            if authority_error is not None:
                return output_error(
                    str(authority_error.get('message') or 'authority error'), str(authority_error['error'])
                )
            if omission_code is not None:
                return output_error(str(omission_message or ''), str(omission_code))
            refusal = _reversal_refusal(supplied_verdict)
            if refusal is not None:
                stored = _stored_reversal_verdict(supplied_verdict)
                task[REVERSAL_VERDICT_FIELD] = stored
                atomic_write_file(filepath, format_task_file(task))
                log_entry(
                    'work',
                    args.plan_id,
                    'WARNING',
                    f'[MANAGE-TASKS] TASK-{args.task_number:03d} close refused: {refusal[0]}',
                )
                return output_error(refusal[1], refusal[0])
        digest = _worktree_digest(task)
        if digest is None:
            baseline = task.get(TASK_START_SHA_FIELD)
            if not isinstance(baseline, str) or not is_object_id(baseline):
                message = _missing_baseline_message(args.plan_id, task, args.task_number)
            else:
                message = _unobserved_baseline_message(
                    args.plan_id,
                    task,
                    args.task_number,
                    'the worktree state could not be observed against the task baseline, so the reversal verdict '
                    'cannot be bound to the task last edit',
                )
            return output_error(message, ERROR_REVERSAL_UNOBSERVED)
        if supplied_verdict is not None:
            supplied_digest = supplied_verdict.get('worktree_digest')
            if not isinstance(supplied_digest, str) or not supplied_digest:
                return output_error(
                    'the supplied reversal verdict carries no evaluated worktree digest; '
                    'run the reversal check with --base-ref and pass the record it emits',
                    ERROR_REVERSAL_UNOBSERVED,
                )
            if supplied_digest != digest:
                return output_error(
                    'the supplied reversal verdict was produced for a different worktree state; '
                    're-run the reversal check after the last edit and pass the new record',
                    ERROR_REVERSAL_STALE,
                )
            baseline = task.get(TASK_START_SHA_FIELD)
            expected_diff = current_diff_digest(baseline) if isinstance(baseline, str) else None
            if expected_diff is None:
                return output_error(
                    _unobserved_baseline_message(
                        args.plan_id,
                        task,
                        args.task_number,
                        'the live worktree diff against the task baseline could not be observed, so the '
                        'reversal verdict cannot be bound to it',
                    ),
                    ERROR_REVERSAL_UNOBSERVED,
                )
            if supplied_verdict.get('diff_digest') != expected_diff:
                return output_error(
                    'the supplied reversal verdict was produced over a different diff than the live '
                    'worktree carries; re-run the reversal check over the current diff',
                    ERROR_REVERSAL_STALE,
                )
            decisions_digest = _approved_decisions_digest(args.plan_id)
            if decisions_digest is None:
                return output_error(
                    'the approved-decision state could not be observed, so the reversal verdict cannot be bound to it',
                    ERROR_REVERSAL_UNOBSERVED,
                )
            stored = _stored_reversal_verdict(supplied_verdict)
            stored['approved_decisions_digest'] = decisions_digest
            task[REVERSAL_VERDICT_FIELD] = stored
        else:
            existing = task.get(REVERSAL_VERDICT_FIELD)
            if not isinstance(existing, dict):
                return output_error(
                    'the closing finalize-step carries no reversal verdict and none was recorded; '
                    'run the reversal check and pass its verdict record',
                    ERROR_REVERSAL_MISSING,
                )
            if not verdict_record_is_authentic(existing):
                return output_error(
                    'the recorded reversal verdict is not a check-produced record: its digest does not cover '
                    'its fields; re-run the reversal check and pass its verdict record',
                    ERROR_REVERSAL_UNTRUSTED,
                )
            authority_error, omission_code, omission_message = _check_decisions_authority(args.plan_id, existing, task)
            if authority_error is not None:
                return output_error(
                    str(authority_error.get('message') or 'authority error'), str(authority_error['error'])
                )
            if omission_code is not None:
                return output_error(str(omission_message or ''), str(omission_code))
            refusal = _reversal_refusal(existing)
            if refusal is not None:
                log_entry(
                    'work',
                    args.plan_id,
                    'WARNING',
                    f'[MANAGE-TASKS] TASK-{args.task_number:03d} close refused: {refusal[0]}',
                )
                return output_error(refusal[1], refusal[0])
            if existing.get('worktree_digest') != digest:
                return output_error(
                    'the recorded reversal verdict predates a later edit; '
                    're-run the reversal check and record the verdict again',
                    ERROR_REVERSAL_STALE,
                )
            existing_baseline = task.get(TASK_START_SHA_FIELD)
            existing_diff = current_diff_digest(existing_baseline) if isinstance(existing_baseline, str) else None
            if existing_diff is None:
                return output_error(
                    _unobserved_baseline_message(
                        args.plan_id,
                        task,
                        args.task_number,
                        'the live worktree diff against the task baseline could not be observed, so the '
                        'recorded reversal verdict cannot be bound to it',
                    ),
                    ERROR_REVERSAL_UNOBSERVED,
                )
            if existing.get('diff_digest') != existing_diff:
                return output_error(
                    'the recorded reversal verdict was produced over a different diff than the live '
                    'worktree carries; re-run the reversal check and record a fresh verdict',
                    ERROR_REVERSAL_STALE,
                )
            current_decisions = _approved_decisions_digest(args.plan_id)
            if current_decisions is None:
                return output_error(
                    'the approved-decision state could not be observed, so the stored reversal verdict cannot be reused',
                    ERROR_REVERSAL_UNOBSERVED,
                )
            if existing.get('approved_decisions_digest') != current_decisions:
                return output_error(
                    'the approved-decision state changed after the reversal verdict was recorded; '
                    're-run the reversal check and record a fresh verdict',
                    ERROR_REVERSAL_DECISIONS_CHANGED,
                )
    elif supplied_verdict is not None:
        stored = _stored_reversal_verdict(supplied_verdict)
        stored['approved_decisions_digest'] = _approved_decisions_digest(args.plan_id)
        task[REVERSAL_VERDICT_FIELD] = stored

    # Mark step with outcome
    step_found['status'] = args.outcome
    task['status'] = 'in_progress'

    # Find next pending step
    next_step_info = None
    for step in steps:
        if step['status'] == 'pending':
            next_step_info = {'number': step['number'], 'target': step['target']}
            break

    # Update task state
    if owed_open and not verification_complete_call:
        task['status'] = 'in_progress'
        task['verification_owed'] = True
        task['current_step'] = len(steps)
    elif all_terminal:
        task['status'] = 'failed' if has_failed else 'done'
        task['current_step'] = len(steps)
        if not has_failed:
            task.pop('verification_owed', None)
    elif next_step_info:
        task['current_step'] = next_step_info['number']

    # [OUTCOME] idempotence flag, decided BEFORE the write below persists the
    # record. The gate is "has this task's completion been recorded", not "did
    # THIS call flip the status": a retry of the closing call on an already-done
    # task must not re-emit, AND a late close of a task that reached done
    # WITHOUT this call (flipped via `update --status done`, or closed before
    # the flag existed) must still emit — otherwise the [MANAGE-TASKS]
    # Completed line this handler writes on every terminal close stands without
    # its [OUTCOME] pair and `pair_outcome_emissions` reports
    # `unpaired_completed`. The flag is persisted on the record in the same
    # write, so a retry observes it; a hand-edited or predating record carries
    # no flag and is treated as never-emitted, which is the honest reading.
    outcome_already_emitted = task.get('outcome_emitted') is True
    # An owed task that stays open has NOT completed — its [OUTCOME] and
    # [ARTIFACT] lines fire on the --verification-complete close, never here.
    fire_outcome = all_terminal and not has_failed and not outcome_already_emitted and not owed_still_open
    if fire_outcome:
        task['outcome_emitted'] = True

    new_content = format_task_file(task)
    atomic_write_file(filepath, new_content)

    # Logging
    if all_terminal and has_failed:
        log_entry(
            'work', args.plan_id, 'WARNING', f'[MANAGE-TASKS] TASK-{args.task_number:03d} failed (has failed steps)'
        )
    elif owed_still_open:
        log_entry(
            'work',
            args.plan_id,
            'INFO',
            f'[MANAGE-TASKS] TASK-{args.task_number:03d} steps terminal — verification owed to orchestrator tier, staying open',
        )
    elif all_terminal:
        log_entry('work', args.plan_id, 'INFO', f'[MANAGE-TASKS] Completed TASK-{args.task_number:03d}')
    else:
        log_entry(
            'work', args.plan_id, 'INFO', f'[MANAGE-TASKS] TASK-{args.task_number:03d} step {args.step} {args.outcome}'
        )

    # Script-level [OUTCOME] guard: emit a single canonical [OUTCOME] work-log
    # entry whenever a finalize-step call leaves the task done. This guard runs
    # unconditionally inside the script boundary so the line cannot be lost when
    # an orchestrator skill re-dispatches a phase-5-execute agent and the
    # original agent's working context is discarded before its own [OUTCOME]
    # emission would fire.
    #
    # ⛔ The gate is the persisted `outcome_emitted` flag, not the call's own
    # transition. `all_terminal and not has_failed` computed after
    # `step_found['status']` is assigned made a RETRY of the closing call on an
    # already-`done` task satisfy the gate just as the real closing call did,
    # and both channels fired again — duplicate audit records inflating anything
    # derived from them. A re-dispatch after a lost context is exactly the
    # scenario this script-level guard exists for, so the retry path is
    # reachable in normal operation. The flag makes the emission fire for the
    # call that actually records the completion — whether that call flips the
    # status itself or closes late over a task that reached done without it —
    # which is also what `manage-tasks/SKILL.md` has said all along. The
    # [ARTIFACT] channel rides the same flag for the same reason: a late close
    # that never emitted artifacts would leave the task change-eligible but
    # artifact-less, the same unpaired shape one channel over.
    artifact_lines: list[str] = []
    if fire_outcome:
        caller = getattr(args, 'outcome_caller', None) or 'plan-marshall:phase-5-execute'
        title = getattr(args, 'outcome_task_title', None) or task.get('title', '')
        step_count = getattr(args, 'outcome_step_count', None)
        if step_count is None:
            step_count = len(steps)
        log_entry(
            'work',
            args.plan_id,
            'INFO',
            f'[OUTCOME] ({caller}) Completed TASK-{args.task_number:03d}: {title} ({step_count} steps)',
        )

        # The [ARTIFACT] channel rides the SAME task-closing branch, for the same
        # reason [OUTCOME] was moved into this script: a caller-side emission is
        # lost when an execution-context is re-dispatched before it fires. Both
        # channels are now script-owned, so neither depends on an agent
        # remembering to emit it.
        artifact_lines = emit_artifact_lines(args.plan_id, args.task_number, task)

    # Calculate progress
    completed, total = calculate_progress(task)

    result = {
        'status': 'success',
        'plan_id': args.plan_id,
        'finalized': {
            'step_number': args.step,
            'step_target': step_found['target'],
            'outcome': args.outcome,
        },
        'next_step': next_step_info,
        'task_complete': all_terminal and not owed_still_open,
        'task_status': task['status'],
        # Echoed so the orchestrator can enumerate verification-owed tasks
        # without re-reading the record: True while the close rule holds the
        # task open for its orchestrator-tier build, False otherwise.
        'verification_owed': task.get('verification_owed', False),
        # True when the closing call asked for the owed hold but the task's
        # recorded `owed_rung: deferred` forbids it: the deliverable's build
        # belongs to its chain tail, so this task closed per-task instead.
        'owed_rung_deferred_dropped': owed_rung_dropped,
        'progress': f'{completed}/{total}',
        # Echoed so a caller can SEE what the script emitted rather than having
        # to read the work log back. A task that closed with an empty diff
        # legitimately reports zero.
        'artifact_lines': len(artifact_lines),
    }
    if isinstance(task.get(REVERSAL_VERDICT_FIELD), dict):
        result['reversal_verdict'] = task[REVERSAL_VERDICT_FIELD]

    # Include reason if provided (for skipped or failed steps)
    if getattr(args, 'reason', None):
        result['finalized']['reason'] = args.reason

    return result


def cmd_add_step(args) -> dict:
    """Handle 'add-step' subcommand."""
    task_dir = get_tasks_dir(args.plan_id)

    filepath = find_task_file(task_dir, args.task_number)
    if not filepath:
        return output_error(f'Task TASK-{args.task_number} not found')

    content = filepath.read_text(encoding='utf-8')
    task = parse_task_file(content)

    steps = task.get('steps', [])

    if args.after is not None:
        insert_pos = args.after
        if insert_pos < 0 or insert_pos > len(steps):
            return output_error(f'Invalid position: after step {insert_pos}')
    else:
        insert_pos = len(steps)

    try:
        step_intent = validate_step_intent(getattr(args, 'intent', None))
    except ValueError as e:
        return output_error(str(e))

    new_step = {
        'number': insert_pos + 1,
        'target': normalize_step_path(args.target),
        'status': 'pending',
        'intent': step_intent,
    }

    steps.insert(insert_pos, new_step)
    for i, step in enumerate(steps):
        step['number'] = i + 1

    task['steps'] = steps

    new_content = format_task_file(task)
    atomic_write_file(filepath, new_content)

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'task_number': args.task_number,
        'step': new_step['number'],
        'step_target': new_step['target'],
        'message': f'Step added at position {new_step["number"]}',
    }


def cmd_update_step(args) -> dict:
    """Handle 'update-step' subcommand — the sanctioned intent-override escape hatch.

    Mutates a single step's ``intent`` and appends a mandatory ``{from, to,
    reason}`` audit record (optionally carrying ``finding_id``) to the step's
    ``intent_override`` list. This is the ONLY sanctioned path to change a
    stored step intent post-authoring — hand-editing the JSON is a contract
    violation. The override may be triggered by execution-time divergence OR by
    a finding (PR review / Sonar / build-lint) resolved during verification or
    finalize; when triage-driven, ``--finding-id`` links the override back to
    its finding in manage-findings.
    """
    task_dir = get_tasks_dir(args.plan_id)

    filepath = find_task_file(task_dir, args.task_number)
    if not filepath:
        return output_error(f'Task TASK-{args.task_number} not found')

    reason = (getattr(args, 'reason', None) or '').strip()
    if not reason:
        return output_error('update-step requires a non-empty --reason for the intent override')

    try:
        new_intent = validate_step_intent(getattr(args, 'intent', None))
    except ValueError as e:
        return output_error(str(e))

    content = filepath.read_text(encoding='utf-8')
    task = parse_task_file(content)

    steps = task.get('steps', [])
    step_found = None
    for step in steps:
        if step['number'] == args.step_number:
            step_found = step
            break

    if not step_found:
        return output_error(f'Step {args.step_number} not found in TASK-{args.task_number}')

    old_intent = step_found.get('intent', '')
    override_record: dict[str, str] = {'from': old_intent, 'to': new_intent, 'reason': reason}
    finding_id = getattr(args, 'finding_id', None)
    if finding_id:
        override_record['finding_id'] = finding_id

    step_found['intent'] = new_intent
    step_found.setdefault('intent_override', []).append(override_record)

    new_content = format_task_file(task)
    atomic_write_file(filepath, new_content)

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'task_number': args.task_number,
        'step': args.step_number,
        'step_target': step_found.get('target', ''),
        'from_intent': old_intent,
        'to_intent': new_intent,
        'message': f'Step {args.step_number} intent updated {old_intent!r} -> {new_intent!r}',
    }


def cmd_remove_step(args) -> dict:
    """Handle 'remove-step' subcommand."""
    task_dir = get_tasks_dir(args.plan_id)

    filepath = find_task_file(task_dir, args.task_number)
    if not filepath:
        return output_error(f'Task TASK-{args.task_number} not found')

    content = filepath.read_text(encoding='utf-8')
    task = parse_task_file(content)

    steps = task.get('steps', [])

    step_index = None
    removed_step = None
    for i, step in enumerate(steps):
        if step['number'] == args.step:
            step_index = i
            removed_step = step
            break

    if step_index is None:
        return output_error(f'Step {args.step} not found in TASK-{args.task_number}')

    if len(steps) <= 1:
        return output_error('Cannot remove the last step - task must have at least one step')

    steps.pop(step_index)
    for i, step in enumerate(steps):
        step['number'] = i + 1

    task['steps'] = steps

    if task.get('current_step', 1) > len(steps):
        task['current_step'] = len(steps)

    new_content = format_task_file(task)
    atomic_write_file(filepath, new_content)

    # removed_step is guaranteed to be set since step_index is not None
    assert removed_step is not None
    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'task_number': args.task_number,
        'step': args.step,
        'step_target': removed_step['target'],
        'message': f'Step {args.step} removed',
    }
