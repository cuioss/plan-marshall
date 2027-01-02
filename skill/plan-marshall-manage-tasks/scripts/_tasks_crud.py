#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
CRUD command handlers for manage-tasks.py.

Contains: prepare-add, commit-add, batch-add, update, remove subcommands.

Add flow (path-allocate pattern):
    1. `prepare-add` → script returns a scratch path under <plan>/work/pending-tasks/
    2. Main context writes the TOON task definition to that path with Write/Edit
    3. `commit-add` → script reads the file, validates it, and creates TASK-NNN.json

Batch add (atomic many-task insertion):
    `batch-add` accepts a JSON array of task records via three mutually
    exclusive inputs: `--tasks-json` (raw JSON string), `--tasks-file PATH`
    (read JSON from a file on disk), or stdin (when neither flag is given).
    It atomically appends every task in a single transaction. Either every
    task is created or none is — on any validation failure the entire batch
    is rejected and no TASK-NNN.json files are written.

No multi-line content is marshalled through the shell boundary for the
single-task add flow. The batch flow accepts JSON to keep the multi-task
array structured and parsable in one call. `--tasks-file PATH` exists for
callers that want to avoid quoting large JSON arrays through the shell.
"""

import json
import re
import sys
from pathlib import Path

from _cmd_step import REVERSAL_VERDICT_FIELD, baseline_recovery_call, has_been_opened
from _task_artifacts import (
    TASK_START_SHA_FIELD,
    TASK_START_STATE_UNREADABLE,
    BaselineRefused,
    capture_task_start_sha,
    is_object_id,
    plan_branch_start,
    recorded_baseline,
    recovery_baseline,
)
from _tasks_core import (
    DELIVERABLE_ZERO_ORIGINS,
    MANAGE_TASKS_COMMAND,
    find_task_file,
    format_task_file,
    get_all_tasks,
    get_next_number,
    get_plan_dir,
    get_tasks_dir,
    has_open_step,
    is_infeasible,
    normalize_step_path,
    output_error,
    parse_depends_on,
    parse_stdin_task,
    parse_task_file,
    refuse_infeasible,
    validate_deliverable,
    validate_domain,
    validate_origin,
    validate_profile,
    validate_skills,
    validate_step_intent,
    validate_steps_are_file_paths,
)
from _tasks_cost import COST_SIZES, derive_cost_size
from _tasks_envelope import assign_envelope_at_creation
from _tasks_rounds import VERIFICATION_ROUND_REQUIRES_RESET, RoundRefused, count_round
from file_ops import atomic_write_file
from input_validation import (
    LessonInventoryUnavailable,
    LessonRegexAnchoringError,
    scan_lesson_id_tokens,
    verify_lesson_ids_exist,
)
from plan_logging import log_entry

_PENDING_DIR_NAME = 'pending-tasks'
_SLOT_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')

#: The valid T-shirt cost sizes for the cost-field write-back. Sourced from the
#: deriver's canonical size set (``_tasks_cost.COST_SIZES`` — the six-size scale
#: XS/S/M/L/XL/XXL) so the writeback validator and the deriver never drift. See
#: phase-4-plan/standards/cost-sizing.md.
_VALID_COST_SIZES = COST_SIZES

#: The task statuses ``update --status`` writes. ``done`` is not one of them:
#: only the closing ``finalize-step`` writes it, because that call carries the
#: verification-owed hold and the reversal-verdict gate.
_UPDATABLE_STATUSES = ('pending', 'in_progress', 'blocked', 'infeasible')

#: Error code of the ``update --status done`` refusal.
TASK_CLOSE_REQUIRES_FINALIZE_STEP = 'task_close_requires_finalize_step'


def _get_pending_dir(plan_id: str):
    """Return the script-owned scratch directory for pending task definitions."""
    return get_plan_dir(plan_id) / 'work' / _PENDING_DIR_NAME


def _resolve_slot(slot: str | None) -> str:
    """Validate an optional slot identifier; default to 'default'."""
    if slot is None or slot == '':
        return 'default'
    if not _SLOT_RE.match(slot):
        raise ValueError(f"Invalid slot '{slot}': must match [a-z0-9][a-z0-9-]{{0,63}}")
    return slot


def _pending_path(plan_id: str, slot: str):
    """Return the scratch file path for a given plan_id + slot."""
    return _get_pending_dir(plan_id) / f'{slot}.toon'


def _lesson_id_validation_error(unresolved_ids: list[str], task_index: int) -> dict:
    """Build the canonical TOON error payload for a lesson-ID reference miss.

    The payload extends the standard ``output_error`` shape with three
    extra fields so the caller can pinpoint which task in a batch failed
    and which IDs need to be created (or removed from the description):

      - ``validation_error: lesson_id_not_found`` — typed code distinct
        from the generic ``error: error`` so callers can branch on it
        without string-matching the message.
      - ``unresolved_ids: [<id>, ...]`` — every unresolved token from
        title + description (deduplicated).
      - ``task_index: <N>`` — zero-based index of the offending task in
        the batch (``0`` for the single ``commit-add`` flow).

    The atomic-write contract is preserved by callers: this helper only
    builds the error dict; the caller is responsible for returning it
    BEFORE any file is written so the on-disk state stays untouched.
    """
    sorted_ids = sorted(set(unresolved_ids))
    message = (
        f'Task references lesson IDs that do not exist in the live '
        f'manage-lessons inventory: {sorted_ids}. Either create the '
        f'lessons first via `manage-lessons add` or remove the references '
        f'from the task title/description before re-attempting the write.'
    )
    return {
        'status': 'error',
        'error': 'validation_error',
        'validation_error': 'lesson_id_not_found',
        'unresolved_ids': sorted_ids,
        'task_index': task_index,
        'message': message,
    }


def _scan_unresolved_lesson_ids(title: str, description: str, plan_id: str) -> list[str]:
    """Return the deduplicated list of lesson-ID tokens cited in title or
    description that DO NOT resolve under either of two tiers.

    Resolution is two-tier:

      1. **Active inventory** — the token is present in the live
         ``manage-lessons`` inventory (``verify_lesson_ids_exist``). This is
         the original, primary check.
      2. **Plan-dir converted artifact** — for any token NOT present in the
         active inventory, the token ALSO resolves when the plan's own
         converted source lesson exists on disk at
         ``.plan/local/plans/{plan_id}/lesson-{token}.md``. A lesson that the
         plan itself converted lives in the plan directory and is therefore a
         legitimate reference even though it is no longer in the active
         inventory — such tokens are dropped from the unresolved list so the
         write proceeds.

    A token absent from BOTH tiers is genuinely unresolved and remains in the
    returned list, so the caller hard-fails it with
    ``validation_error: lesson_id_not_found`` exactly as before.

    Returns an empty list when no lesson-ID-shaped tokens are present (the
    common case) — this short-circuits the inventory subprocess call so
    plans that never mention lessons pay zero validation cost.

    Re-raises ``LessonInventoryUnavailable`` and ``LessonRegexAnchoringError``
    from the underlying scanner. The caller MUST surface those as hard
    errors — silently degrading to "all present" would defeat the entire
    purpose of the reference check.
    """
    haystack = f'{title or ""} {description or ""}'
    tokens = scan_lesson_id_tokens(haystack)
    if not tokens:
        return []
    presence = verify_lesson_ids_exist(tokens)
    plan_dir = get_plan_dir(plan_id)
    unresolved: list[str] = []
    for tok, present in presence.items():
        if present:
            continue
        # Tier 2: the token resolves against the plan's own converted source
        # lesson artifact. Such a token is legitimate even though it is absent
        # from the active inventory.
        if (plan_dir / f'lesson-{tok}.md').exists():
            continue
        unresolved.append(tok)
    return unresolved


def cmd_prepare_add(args) -> dict:
    """Allocate a script-owned scratch path for a pending task definition.

    Returns the absolute path the caller must write to before invoking
    `commit-add` with the same --plan-id (and --slot, if provided).
    """
    try:
        slot = _resolve_slot(getattr(args, 'slot', None))
    except ValueError as e:
        return output_error(str(e))

    pending_dir = _get_pending_dir(args.plan_id)
    pending_dir.mkdir(parents=True, exist_ok=True)

    path = _pending_path(args.plan_id, slot)

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'slot': slot,
        'path': str(path.resolve()) if path.exists() else str(path),
        'exists': path.exists(),
        'note': 'Write the TOON task definition to this path, then call commit-add.',
    }


def _bump_manifest_envelope_count(plan_id: str, new_envelope_id: int) -> dict:
    """Raise the manifest ``phase_5.envelope_count`` to cover a trailing envelope.

    A task that opened a new trailing envelope at creation is only dispatched
    when the manifest envelope count covers it, so the count is raised to
    ``max(old, new_envelope_id)``. The update is a scoped single-line rewrite
    of the ``envelope_count`` row inside the top-level ``phase_5:`` block of
    ``execution.toon`` — never a full TOON round-trip, so the manifest's
    normalization contracts are untouched.

    Never fails the caller: every non-covering outcome is reported as
    ``updated: False`` with a ``reason`` (``manifest_missing``,
    ``no_phase_5_block``, ``envelope_count_absent``,
    ``envelope_count_ambiguous``, ``already_covers``,
    ``manifest_unreadable``), and the task itself stays created with its
    stamped envelope.
    """
    try:
        manifest_path = get_plan_dir(plan_id) / 'execution.toon'
    except Exception as exc:
        return {'updated': False, 'reason': f'plan_dir_unresolved: {exc}'}
    if not manifest_path.exists():
        return {'updated': False, 'reason': 'manifest_missing'}
    try:
        text = manifest_path.read_text(encoding='utf-8')
    except OSError as exc:
        return {'updated': False, 'reason': f'manifest_unreadable: {exc}'}

    lines = text.split('\n')
    in_phase_5 = False
    seen_phase_5 = False
    candidates: list[tuple[int, int]] = []
    for i, line in enumerate(lines):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if line == 'phase_5:':
            in_phase_5 = True
            seen_phase_5 = True
            continue
        if in_phase_5:
            if line[0] not in (' ', '\t'):
                break
            match = re.match(r'^  envelope_count: (\d+)\s*$', line)
            if match:
                candidates.append((i, int(match.group(1))))
    if not seen_phase_5:
        return {'updated': False, 'reason': 'no_phase_5_block'}
    if not candidates:
        return {'updated': False, 'reason': 'envelope_count_absent'}
    if len(candidates) > 1:
        return {'updated': False, 'reason': 'envelope_count_ambiguous'}

    index, old_count = candidates[0]
    if new_envelope_id <= old_count:
        return {'updated': False, 'reason': 'already_covers'}
    lines[index] = f'  envelope_count: {new_envelope_id}'
    atomic_write_file(manifest_path, '\n'.join(lines))
    return {'updated': True, 'previous': old_count, 'envelope_count': new_envelope_id}


def cmd_commit_add(args) -> dict:
    """Read a prepared task file, validate it, and create TASK-NNN.json.

    Consumes the scratch file bound to --plan-id (and --slot). The file must
    have been written by the main context between `prepare-add` and this call.
    The scratch file is deleted on success.

    Every created task is assigned to an execution envelope at creation via
    :func:`_tasks_envelope.assign_envelope_at_creation` and carries the
    derived cost fields (``cost_size``, ``predicted_cost_tokens``) alongside
    the ``envelope_id``, so a post-packing task reads back routable
    immediately. A new trailing envelope additionally bumps the manifest
    envelope count (see :func:`_bump_manifest_envelope_count`).
    """
    try:
        slot = _resolve_slot(getattr(args, 'slot', None))
    except ValueError as e:
        return output_error(str(e))

    path = _pending_path(args.plan_id, slot)
    if not path.exists():
        return output_error(
            f"No prepared task for plan '{args.plan_id}' slot '{slot}'. "
            f'Call prepare-add first and write the TOON definition to the returned path.'
        )

    content = path.read_text(encoding='utf-8')
    if not content.strip():
        return output_error(f'Prepared task file is empty: {path}. Write the TOON definition before commit-add.')

    try:
        parsed = parse_stdin_task(content)
    except ValueError as e:
        return output_error(str(e))

    # Lesson-ID reference validation (atomic — runs BEFORE any file write).
    # Tasks that cite lesson IDs MUST resolve against the live manage-lessons
    # inventory at write time. A miss aborts
    # the entire write — no TASK-NNN.json is created and the scratch file
    # is preserved so the caller can correct the description and retry.
    try:
        unresolved = _scan_unresolved_lesson_ids(parsed['title'], parsed['description'], args.plan_id)
    except (LessonInventoryUnavailable, LessonRegexAnchoringError) as e:
        return output_error(f'Lesson-ID reference validation failed: {e}', error_code='validation_error')
    if unresolved:
        return _lesson_id_validation_error(unresolved, task_index=0)

    task_dir = get_tasks_dir(args.plan_id)

    number = get_next_number(task_dir)

    filename = f'TASK-{number:03d}.json'
    filepath = task_dir / filename

    steps = []
    for i, parsed_step in enumerate(parsed['steps'], 1):
        steps.append(
            {
                'number': i,
                'target': parsed_step['target'],
                'status': 'pending',
                'intent': parsed_step['intent'],
            }
        )

    # At-creation envelope assignment: the task joins the current live
    # envelope, or opens a new trailing one when none is live. Cost fields
    # are derived from the task's own signals with the canonical size table.
    existing_tasks = [task for _path, task in get_all_tasks(task_dir)]
    envelope_id, opens_trailing = assign_envelope_at_creation(existing_tasks)
    try:
        cost_size, predicted_cost_tokens = derive_cost_size(
            step_count=len(steps),
            profile=parsed['profile'],
            skills_count=len(parsed['skills']),
            target_file_count=len({s['target'] for s in steps}),
        )
    except ValueError as e:
        return output_error(str(e))

    manifest_bump: dict = {'updated': False, 'reason': 'no_trailing_envelope'}

    task = {
        'number': number,
        'title': parsed['title'],
        'status': 'pending',
        'domain': parsed['domain'],
        'profile': parsed['profile'],
        'skills': parsed['skills'],
        'origin': parsed['origin'],
        'deliverable': parsed['deliverable'],
        'depends_on': parsed['depends_on'],
        'description': parsed['description'],
        'verification': parsed['verification'],
        'steps': steps,
        'current_step': 1,
        'cost_size': cost_size,
        'predicted_cost_tokens': predicted_cost_tokens,
        'envelope_id': envelope_id,
    }

    content = format_task_file(task)
    atomic_write_file(filepath, content)

    # Raise the manifest envelope count only after the task record is safely
    # on disk: a format_task_file/atomic_write_file failure above must not
    # leave a count for an envelope that holds no task.
    if opens_trailing:
        manifest_bump = _bump_manifest_envelope_count(args.plan_id, envelope_id)
        if not manifest_bump['updated']:
            log_entry(
                'work',
                args.plan_id,
                'WARNING',
                f'[MANAGE-TASKS] TASK-{number:03d} opened trailing envelope {envelope_id} '
                f'but the manifest envelope count was not raised ({manifest_bump["reason"]})',
            )

    # Consume the scratch file — success means it is no longer pending.
    try:
        path.unlink()
    except OSError:
        pass

    total = len(list(task_dir.glob('TASK-*.json')))

    log_entry(
        'work',
        args.plan_id,
        'INFO',
        f'[MANAGE-TASKS] Added TASK-{number:03d} ({parsed["origin"]}): {parsed["title"][:50]}',
    )

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'file': filename,
        'slot': slot,
        'total_tasks': total,
        'task': {
            'number': number,
            'title': parsed['title'],
            'domain': parsed['domain'],
            'profile': parsed['profile'],
            'skills': parsed['skills'],
            'deliverable': parsed['deliverable'],
            'depends_on': parsed['depends_on'],
            'origin': parsed['origin'],
            'status': 'pending',
            'step_count': len(steps),
            'cost_size': cost_size,
            'predicted_cost_tokens': predicted_cost_tokens,
            'envelope_id': envelope_id,
        },
        'envelope_assignment': {
            'envelope_id': envelope_id,
            'opens_trailing': opens_trailing,
            'manifest_updated': manifest_bump['updated'],
            'manifest_reason': manifest_bump.get('reason'),
        },
    }


def _validate_batch_entry(entry: dict, index: int) -> dict:
    """Validate a single batch entry from a JSON array and return a normalized
    task dict ready for persistence.

    Reuses the same validation surface as the single-task add flow (TOON path)
    so the contracts stay aligned: required fields, file-path step contract
    (skipped for verification profile), domain/profile/skills/origin checks.
    """
    if not isinstance(entry, dict):
        raise ValueError(f'batch entry [{index}]: expected JSON object, got {type(entry).__name__}')

    # Defaults match parse_stdin_task() so single and batch flows agree.
    title = entry.get('title', '')
    if not isinstance(title, str) or not title.strip():
        raise ValueError(f'batch entry [{index}]: missing required field: title')

    description = entry.get('description', '')
    if not isinstance(description, str):
        raise ValueError(f'batch entry [{index}]: description must be a string')

    domain_raw = entry.get('domain', '')
    if not isinstance(domain_raw, str) or not domain_raw.strip():
        raise ValueError(f'batch entry [{index}]: missing required field: domain')

    profile_raw = entry.get('profile', 'implementation')
    if not isinstance(profile_raw, str) or not profile_raw.strip():
        raise ValueError(f'batch entry [{index}]: profile must be a non-empty string')

    origin_raw = entry.get('origin', 'plan')
    if not isinstance(origin_raw, str):
        raise ValueError(f'batch entry [{index}]: origin must be a string')

    deliverable_raw = entry.get('deliverable')
    if deliverable_raw is None:
        # 0 is valid only for holistic or triage-fix tasks; defer to per-field validation.
        deliverable_raw = 0

    raw_steps = entry.get('steps', [])
    if not isinstance(raw_steps, list):
        raise ValueError(f'batch entry [{index}]: steps must be a JSON array of {{target, intent}} objects')
    steps: list[dict[str, str]] = []
    for s in raw_steps:
        if not isinstance(s, dict):
            raise ValueError(
                f'batch entry [{index}]: every step must be a {{"target": "...", "intent": "..."}} '
                f'object, got {type(s).__name__} (bare-string steps are rejected)'
            )
        raw_target = s.get('target')
        if not isinstance(raw_target, str) or not raw_target.strip():
            raise ValueError(f'batch entry [{index}]: step is missing a non-empty "target"')
        try:
            step_intent = validate_step_intent(s.get('intent'))
        except ValueError as e:
            raise ValueError(f'batch entry [{index}]: {e}') from e
        normalized = normalize_step_path(raw_target)
        if normalized:
            steps.append({'target': normalized, 'intent': step_intent})
    if not steps:
        raise ValueError(f'batch entry [{index}]: missing required field: steps (at least one step required)')

    raw_skills = entry.get('skills', [])
    if not isinstance(raw_skills, list):
        raise ValueError(f'batch entry [{index}]: skills must be a JSON array of strings')

    raw_depends_on = entry.get('depends_on', [])
    if isinstance(raw_depends_on, str):
        depends_on = parse_depends_on(raw_depends_on)
    elif isinstance(raw_depends_on, list):
        depends_on = []
        for dep in raw_depends_on:
            if not isinstance(dep, str):
                raise ValueError(f'batch entry [{index}]: depends_on entries must be strings (e.g. "TASK-1")')
            if dep.lower() == 'none' or not dep.strip():
                continue
            if dep.startswith('TASK-'):
                depends_on.append(dep)
            elif dep.isdigit():
                depends_on.append(f'TASK-{int(dep)}')
            else:
                raise ValueError(
                    f"batch entry [{index}]: invalid depends_on entry: {dep!r} (expected 'TASK-N', integer, or 'none')"
                )
    else:
        raise ValueError(f'batch entry [{index}]: depends_on must be an array, a comma-separated string, or "none"')

    raw_verification = entry.get('verification', {})
    if not isinstance(raw_verification, dict):
        raise ValueError(f'batch entry [{index}]: verification must be a JSON object')
    verification_commands = raw_verification.get('commands', []) or []
    if not isinstance(verification_commands, list):
        raise ValueError(f'batch entry [{index}]: verification.commands must be an array')
    for cmd in verification_commands:
        if not isinstance(cmd, str):
            raise ValueError(f'batch entry [{index}]: verification.commands entries must be strings')
    verification = {
        'commands': list(verification_commands),
        'criteria': raw_verification.get('criteria', '') or '',
        'manual': bool(raw_verification.get('manual', False)),
    }

    # Apply the same final validators the single-task path uses. Wrap each
    # call so the underlying ValueError is annotated with the batch index —
    # otherwise the caller can't tell which entry failed.
    try:
        domain = validate_domain(domain_raw)
        profile = validate_profile(profile_raw)
        deliverable = validate_deliverable(deliverable_raw)
        skills = validate_skills([s for s in raw_skills if isinstance(s, str)])
        if origin_raw:
            validate_origin(origin_raw)
    except ValueError as e:
        raise ValueError(f'batch entry [{index}]: {e}') from e

    if profile != 'verification':
        step_errors, _ = validate_steps_are_file_paths([s['target'] for s in steps])
        if step_errors:
            raise ValueError(
                f'batch entry [{index}]: task contract violation - steps must be file paths:\n' + '\n'.join(step_errors)
            )

    if deliverable == 0 and origin_raw not in DELIVERABLE_ZERO_ORIGINS:
        raise ValueError(f'batch entry [{index}]: missing required field: deliverable')

    return {
        'title': title.strip(),
        'description': description,
        'domain': domain,
        'profile': profile,
        'origin': origin_raw,
        'deliverable': deliverable,
        'depends_on': depends_on,
        'skills': skills,
        'steps': steps,
        'verification': verification,
    }


def cmd_batch_add(args) -> dict:
    """Atomically add multiple tasks from a JSON array.

    Accepts the array via three mutually exclusive inputs:

    - ``--tasks-json`` argument (raw JSON string)
    - ``--tasks-file PATH`` (read JSON from a file on disk)
    - stdin (when neither flag is given)

    Mutual exclusion between ``--tasks-json`` and ``--tasks-file`` is enforced
    at the CLI layer (argparse mutually-exclusive group). This handler keeps
    a defensive check for callers that bypass the CLI parser.

    Validates EVERY entry before writing ANY file. On any validation failure,
    no TASK-NNN.json files are created — the whole batch is rejected with a
    descriptive error. On success, every task is written and a single result
    summarizes the created tasks.
    """
    # Pull the JSON payload from --tasks-json, --tasks-file, or stdin.
    tasks_json_arg = getattr(args, 'tasks_json', None)
    tasks_file_arg = getattr(args, 'tasks_file', None)

    # Defensive: argparse already enforces mutual exclusion, but guard against
    # callers constructing args namespaces directly.
    if tasks_json_arg and tasks_file_arg:
        return output_error(
            '--tasks-json and --tasks-file are mutually exclusive; pass exactly one',
            error_code='invalid_input',
        )

    if tasks_file_arg:
        path = Path(tasks_file_arg)
        if not path.is_file():
            return output_error(
                f'--tasks-file path does not exist or is not a regular file: {tasks_file_arg}',
                error_code='file_not_found',
            )
        try:
            payload = path.read_text(encoding='utf-8')
        except OSError as e:
            return output_error(f'Cannot read --tasks-file {tasks_file_arg}: {e}')
    elif tasks_json_arg:
        payload = tasks_json_arg
    else:
        try:
            payload = sys.stdin.read()
        except OSError as e:
            return output_error(f'Cannot read tasks array from stdin: {e}')

    if not payload or not payload.strip():
        return output_error(
            'batch-add requires a JSON array via --tasks-json, --tasks-file, or stdin '
            '(use --tasks-json "[]" to explicitly request a no-op)'
        )

    try:
        parsed_payload = json.loads(payload)
    except json.JSONDecodeError as e:
        return output_error(f'Invalid JSON for batch-add: {e.msg} at line {e.lineno} col {e.colno}')

    if not isinstance(parsed_payload, list):
        return output_error(f'batch-add expects a JSON array of task records, got {type(parsed_payload).__name__}')

    # Empty array is a documented no-op (lets callers compose the array
    # programmatically without special-casing the zero-task path).
    if not parsed_payload:
        return {
            'status': 'success',
            'plan_id': args.plan_id,
            'tasks_created': 0,
            'tasks': [],
            'note': 'Empty batch — no tasks created.',
        }

    # Validate every entry first; collect normalized records.
    normalized: list[dict] = []
    for i, entry in enumerate(parsed_payload):
        try:
            normalized.append(_validate_batch_entry(entry, i))
        except ValueError as e:
            # Atomic semantics: nothing has been written yet, so rejecting
            # here leaves the on-disk state untouched.
            return output_error(str(e))

    # Lesson-ID reference validation across the whole batch (atomic — runs
    # BEFORE any file write). Tasks that cite lesson IDs MUST resolve against
    # the live manage-lessons inventory at write time. The first task with an
    # unresolved ID aborts the ENTIRE
    # batch — no TASK-NNN.json is created and the on-disk state is untouched.
    # The error payload includes ``task_index`` so the caller can correct the
    # offending entry without re-running the rest of the validation manually.
    for i, parsed in enumerate(normalized):
        try:
            unresolved = _scan_unresolved_lesson_ids(parsed['title'], parsed['description'], args.plan_id)
        except (LessonInventoryUnavailable, LessonRegexAnchoringError) as e:
            return output_error(
                f'Lesson-ID reference validation failed for batch entry [{i}]: {e}',
                error_code='validation_error',
            )
        if unresolved:
            return _lesson_id_validation_error(unresolved, task_index=i)

    # Persist atomically: assign sequential numbers up front, then write each
    # file. Filename collisions are impossible because get_next_number() is
    # called once and we increment from there.
    task_dir = get_tasks_dir(args.plan_id)
    starting_number = get_next_number(task_dir)

    created: list[dict] = []
    written_paths = []
    try:
        for offset, parsed in enumerate(normalized):
            number = starting_number + offset
            filename = f'TASK-{number:03d}.json'
            filepath = task_dir / filename

            steps = []
            for i, parsed_step in enumerate(parsed['steps'], 1):
                steps.append(
                    {
                        'number': i,
                        'target': parsed_step['target'],
                        'status': 'pending',
                        'intent': parsed_step['intent'],
                    }
                )

            task = {
                'number': number,
                'title': parsed['title'],
                'status': 'pending',
                'domain': parsed['domain'],
                'profile': parsed['profile'],
                'skills': parsed['skills'],
                'origin': parsed['origin'],
                'deliverable': parsed['deliverable'],
                'depends_on': parsed['depends_on'],
                'description': parsed['description'],
                'verification': parsed['verification'],
                'steps': steps,
                'current_step': 1,
            }

            content = format_task_file(task)
            atomic_write_file(filepath, content)
            written_paths.append(filepath)

            created.append(
                {
                    'number': number,
                    'title': parsed['title'],
                    'file': filename,
                    'domain': parsed['domain'],
                    'profile': parsed['profile'],
                    'deliverable': parsed['deliverable'],
                    'depends_on': parsed['depends_on'],
                    'origin': parsed['origin'],
                    'step_count': len(steps),
                }
            )
    except OSError as e:
        # Rollback: a write failed mid-batch. Remove anything we already wrote
        # so the on-disk view stays consistent with "all-or-nothing".
        for written in written_paths:
            try:
                written.unlink()
            except OSError:
                pass
        return output_error(f'batch-add aborted while writing tasks: {e}')

    total = len(list(task_dir.glob('TASK-*.json')))

    log_entry(
        'work',
        args.plan_id,
        'INFO',
        f'[MANAGE-TASKS] batch-add created {len(created)} tasks (TASK-{starting_number:03d}..TASK-{starting_number + len(created) - 1:03d})',
    )

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'tasks_created': len(created),
        'starting_task_number': starting_number,
        'total_tasks': total,
        'tasks': created,
    }


_OPEN_STEP_STATUSES = ('pending', 'in_progress')


def _closing_calls(plan_id: str, task_number: int, task: dict) -> str:
    """Name the call that helps a task toward ``done``, for the shape its steps are in.

    A failed step keeps every closing call from closing the task as done, so the
    reset that reopens it comes first. Otherwise each open step gets its own
    call, and the last of them is the one that closes. A task with neither is
    closed by repeating the call on its last step.
    """
    command = f'{MANAGE_TASKS_COMMAND} finalize-step --plan-id {plan_id} --task-number {task_number}'
    steps = task.get('steps', [])
    failed = [step['number'] for step in steps if step.get('status') == 'failed']
    if failed:
        return (
            f'step {", ".join(map(str, failed))} failed, and no closing call closes such a task as done: '
            f'`{MANAGE_TASKS_COMMAND} update --plan-id {plan_id} --task-number {task_number} --status pending` '
            'reopens every failed step and the last one, then each reopened step is finalized again'
        )
    closing_flags = '--reversal-verdict-file PATH'
    prefix = ''
    if task.get('verification_owed'):
        closing_flags += ' --verification-complete'
        prefix = 'once the owed build has reported and admits the close, '
    numbers = [step['number'] for step in steps if step.get('status') in _OPEN_STEP_STATUSES]
    if not numbers:
        numbers = [steps[-1]['number']] if steps else []
    if not numbers:
        return f'the task has no step: `{MANAGE_TASKS_COMMAND} add-step` gives it one to finalize'
    calls = [f'`{command} --step {number} --outcome done`' for number in numbers[:-1]]
    calls.append(f'`{command} --step {numbers[-1]} --outcome done {closing_flags}`')
    return prefix + ', then '.join(calls)


def _refuse_close_through_update(plan_id: str, task_number: int, task: dict) -> dict:
    """Build the refusal ``update --status done`` returns; the caller writes nothing.

    A task held open by ``verification_owed`` is pointed at the owed close: a
    plain ``finalize-step --outcome done`` is refused there, because it would
    drop the hold before the build it waits for has reported.
    """
    current_status = task.get('status')
    if current_status == 'done':
        state = f'TASK-{task_number} is already done and its record is unchanged'
    else:
        state = f'TASK-{task_number} stays {current_status} and nothing was written'
    return output_error(
        f'update does not set status done: {state}. '
        'A task closes through the closing finalize-step call on its last step: '
        f'{_closing_calls(plan_id, task_number, task)}',
        TASK_CLOSE_REQUIRES_FINALIZE_STEP,
    )


def _reopen_steps(task: dict) -> list[dict]:
    """Reopen the steps a repeated run has to finish again, and return them in step order.

    Every ``failed`` step is reopened, because a failed step keeps the task from
    closing as done however green the repeated run is. The last step is reopened
    as well when no step is open, so the task is selectable and its close runs
    again. The owed marker and the stored reversal verdict describe the run that
    is being repeated, so both go whenever a step is reopened. Finished steps
    that did not fail stay, and so does the baseline (see
    :func:`_settle_baseline`). A task whose open step stands beside no failed
    one is runnable as it is, and a task without steps has none to reopen; both
    are left alone.
    """
    steps = task.get('steps', [])
    reopen = [step for step in steps if step.get('status') == 'failed']
    if steps and not has_open_step(task) and steps[-1] not in reopen:
        reopen.append(steps[-1])
    if not reopen:
        return []
    for step in reopen:
        step['status'] = 'pending'
    task['current_step'] = next(step['number'] for step in steps if step.get('status') in _OPEN_STEP_STATUSES)
    task.pop('verification_owed', None)
    task.pop(REVERSAL_VERDICT_FIELD, None)
    return [{'number': step['number'], 'target': step['target']} for step in reopen]


def _settle_baseline(plan_id: str, task: dict, prior_status: str | None, ran_before: bool) -> None:
    """Give a task whose status was just set the baseline its next run is judged against.

    A task that runs for the first time takes the current HEAD when it opens, the
    explicit half of the capture whose implicit sibling is the ``in_progress``
    flip inside ``finalize-step``. A task that has run before keeps the baseline
    it carries: diffing against its first run's base re-reports that run's files,
    while a later base would drop files the task did write. When it carries none,
    HEAD is already too late, so the start of the plan's branch is recorded. A
    malformed baseline, and one whose commit the repository no longer holds, is
    replaced the same way whatever the rest of the record says: a value in the
    field shows that the task was opened.

    A repeated ``update --status in_progress`` is no transition and records
    nothing. Blocking a running task settles its baseline too, because a
    ``blocked`` record no longer says that the task has run.

    Raises:
        BaselineRefused: when a task that has run before carries no baseline and
            the start of the plan's branch cannot be read, or when the repository
            cannot be read to tell whether the stored commit exists.
    """
    status = task['status']
    if status not in ('pending', 'in_progress', 'blocked') or status == prior_status == 'in_progress':
        return
    if not ran_before and not task.get(TASK_START_SHA_FIELD):
        if status == 'in_progress':
            capture_task_start_sha(task)
        return
    if recorded_baseline(task) is None:
        task[TASK_START_SHA_FIELD] = plan_branch_start(plan_id)


def _refuse_unsettled_baseline(
    plan_id: str, task_number: int, task: dict, status: str, refused: BaselineRefused, counted: bool = False
) -> dict:
    """Build the refusal of a status change whose baseline cannot be settled; the caller writes nothing.

    A task that carries no baseline is sent to the recovery that records one. A
    task that carries a well-formed one was refused because the repository could
    not be read, so the call to repeat is its own.
    """
    stored = task.get(TASK_START_SHA_FIELD)
    if isinstance(stored, str) and is_object_id(stored):
        return output_error(
            f'TASK-{task_number} records the baseline {stored}, and whether that commit exists cannot be told: '
            f'{refused}. Nothing was written. Repeat `{MANAGE_TASKS_COMMAND} update --plan-id {plan_id} '
            f'--task-number {task_number} --status {status}{" --count-verification-round" if counted else ""}` '
            'from a checkout git can read',
            refused.code,
        )
    return output_error(
        f'TASK-{task_number} has run before and carries no baseline, and without one its next run '
        f'would hide what this one committed: {refused}. Nothing was written. '
        f'{baseline_recovery_call(plan_id, task_number)} records one',
        refused.code,
    )


def cmd_update(args) -> dict:
    """Handle 'update' subcommand.

    ``--status done`` is refused as a whole, before any field is applied: the
    closing ``finalize-step`` is the only call that closes a task. Every status
    but ``infeasible`` itself is refused the same way on an ``infeasible`` task.
    ``--status pending`` makes a task runnable again and reopens its failed
    steps (see :func:`_reopen_steps`); the result names each reopened step in
    ``reopened_steps`` and the last of them in ``reopened_step``.
    ``--count-verification-round`` counts that reset against
    the round limit and reports it in ``verification_round``; when the limit is
    spent the task is set ``blocked`` instead (see :mod:`_tasks_rounds`).
    """
    task_dir = get_tasks_dir(args.plan_id)

    filepath = find_task_file(task_dir, args.task_number)
    if not filepath:
        return output_error(f'Task TASK-{args.task_number} not found')

    content = filepath.read_text(encoding='utf-8')
    task = parse_task_file(content)

    if args.status not in (None, 'infeasible') and is_infeasible(task):
        return refuse_infeasible(args.plan_id, args.task_number)
    if args.status == 'done':
        return _refuse_close_through_update(args.plan_id, args.task_number, task)

    new_status = args.status
    verification_round = None
    if getattr(args, 'count_verification_round', False):
        if args.status != 'pending':
            return output_error(
                '--count-verification-round counts a reset, so it needs --status pending. Nothing was written.',
                VERIFICATION_ROUND_REQUIRES_RESET,
            )
        try:
            verification_round = count_round(task)
        except RoundRefused as refused:
            return output_error(f'TASK-{args.task_number}: {refused}. Nothing was written.', refused.code)
        if verification_round['limit_spent']:
            new_status = 'blocked'

    if args.title:
        task['title'] = args.title
    if args.description:
        task['description'] = args.description
    if args.depends_on is not None:
        depends_on = []
        for dep in args.depends_on:
            if dep.lower() != 'none':
                depends_on.extend(parse_depends_on(dep))
        task['depends_on'] = depends_on
    reopened_steps: list[dict] = []
    if new_status is not None:
        if new_status not in _UPDATABLE_STATUSES:
            return output_error(f'Invalid status: {new_status}. Must be one of {", ".join(_UPDATABLE_STATUSES)}')
        # Both read before the writes below, after which a first run, a repeated
        # one and a repeated call look identical.
        prior_task_status, ran_before = task.get('status'), has_been_opened(task)
        task['status'] = new_status
        if new_status == 'pending':
            reopened_steps = _reopen_steps(task)
        if not getattr(args, 'task_start_sha', None):
            try:
                _settle_baseline(args.plan_id, task, prior_task_status, ran_before)
            except BaselineRefused as refused:
                return _refuse_unsettled_baseline(
                    args.plan_id,
                    args.task_number,
                    task,
                    args.status,
                    refused,
                    counted=verification_round is not None,
                )

    # Handle new fields
    if getattr(args, 'domain', None):
        task['domain'] = args.domain
    if getattr(args, 'profile', None):
        try:
            task['profile'] = validate_profile(args.profile)
        except ValueError as e:
            return output_error(str(e))
    if getattr(args, 'skills', None):
        try:
            # Skills can be comma-separated or a list
            if isinstance(args.skills, str):
                skills_list = [s.strip() for s in args.skills.split(',') if s.strip()]
            else:
                skills_list = args.skills
            task['skills'] = validate_skills(skills_list)
        except ValueError as e:
            return output_error(str(e))
    if getattr(args, 'deliverable', None):
        try:
            task['deliverable'] = int(args.deliverable)
        except ValueError:
            return output_error('Deliverable must be a positive integer')

    # Cost-field write-back. These three fields are derived by the pure compute
    # verbs (derive-cost-size, pack-envelopes) and persisted onto the task
    # record here so phase-5-execute can read them via `next` (which surfaces
    # them through .get()). The compute verbs stay pure — this is the only write
    # path. See phase-4-plan/standards/cost-sizing.md.
    if getattr(args, 'cost_size', None) is not None:
        if args.cost_size not in _VALID_COST_SIZES:
            return output_error(f'Invalid cost-size: {args.cost_size}. Must be one of {list(_VALID_COST_SIZES)}')
        task['cost_size'] = args.cost_size
    if getattr(args, 'predicted_cost_tokens', None) is not None:
        if args.predicted_cost_tokens < 0:
            return output_error(f'predicted-cost-tokens must be non-negative, got {args.predicted_cost_tokens}')
        task['predicted_cost_tokens'] = args.predicted_cost_tokens
    if getattr(args, 'envelope_id', None) is not None:
        if args.envelope_id < 1:
            return output_error(f'envelope-id must be a positive integer (1-based), got {args.envelope_id}')
        task['envelope_id'] = args.envelope_id

    supplied_baseline = getattr(args, 'task_start_sha', None)
    if supplied_baseline is not None:
        if not isinstance(supplied_baseline, str) or not is_object_id(supplied_baseline):
            return output_error(f'task-start-sha must be a well-formed git object id, got {supplied_baseline!r}')
        try:
            existing_baseline = recorded_baseline(task)
            if existing_baseline is not None:
                return output_error(
                    f'task already records task_start_sha {existing_baseline}; the baseline is never moved forward'
                )
            task[TASK_START_SHA_FIELD] = recovery_baseline(args.plan_id, supplied_baseline)
        except BaselineRefused as refused:
            if refused.code == TASK_START_STATE_UNREADABLE:
                return output_error(f'{refused}. Nothing was written.', refused.code)
            return output_error(
                f'{refused}. Nothing was written. '
                f'{baseline_recovery_call(args.plan_id, args.task_number)} records the start of the plan branch',
                refused.code,
            )

    # Filename uses TASK-NNN format - doesn't change when title changes
    new_content = format_task_file(task)
    atomic_write_file(filepath, new_content)

    result: dict = {
        'status': 'success',
        'plan_id': args.plan_id,
        'file': filepath.name,
        'task': {
            'number': task['number'],
            'title': task['title'],
            'domain': task.get('domain'),
            'profile': task.get('profile'),
            'skills': task.get('skills', []),
            'status': task['status'],
            'task_start_sha': task.get(TASK_START_SHA_FIELD),
            'cost_size': task.get('cost_size'),
            'predicted_cost_tokens': task.get('predicted_cost_tokens'),
            'envelope_id': task.get('envelope_id'),
        },
    }
    assigned_envelope = getattr(args, 'envelope_id', None)
    if assigned_envelope is not None:
        # Raised only after the task record is on disk, as at creation: the
        # orchestrator dispatches exactly ``envelope_count`` groups, so an id
        # above the number would never run. The raise is the scoped one-line
        # rewrite; no other byte of the manifest changes.
        manifest_bump = _bump_manifest_envelope_count(args.plan_id, assigned_envelope)
        assignment: dict = {
            'envelope_id': assigned_envelope,
            'manifest_updated': manifest_bump['updated'],
            'manifest_reason': manifest_bump.get('reason'),
        }
        if manifest_bump['updated']:
            assignment['previous_envelope_count'] = manifest_bump['previous']
            assignment['envelope_count'] = manifest_bump['envelope_count']
        elif manifest_bump.get('reason') not in ('already_covers', 'manifest_missing'):
            # A missing manifest is the ordinary state while the plan phase writes
            # the ids back before the manifest is composed; the result still says so.
            log_entry(
                'work',
                args.plan_id,
                'WARNING',
                f'[MANAGE-TASKS] TASK-{task["number"]:03d} was assigned envelope {assigned_envelope} '
                f'but the manifest envelope count was not raised ({manifest_bump["reason"]})',
            )
        result['envelope_assignment'] = assignment
    if reopened_steps:
        result['reopened_steps'] = reopened_steps
        result['reopened_step'] = reopened_steps[-1]
    if verification_round is not None:
        result['verification_round'] = verification_round
    return result


def cmd_remove(args) -> dict:
    """Handle 'remove' subcommand."""
    task_dir = get_tasks_dir(args.plan_id)

    filepath = find_task_file(task_dir, args.task_number)
    if not filepath:
        return output_error(f'Task TASK-{args.task_number} not found')

    content = filepath.read_text(encoding='utf-8')
    task = parse_task_file(content)
    filename = filepath.name

    filepath.unlink()

    total = len(list(task_dir.glob('TASK-*.json')))

    log_entry('work', args.plan_id, 'INFO', f'[MANAGE-TASKS] Removed TASK-{task["number"]:03d}: {task["title"][:50]}')

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'total_tasks': total,
        'removed': {'number': task['number'], 'title': task['title'], 'file': filename},
    }
