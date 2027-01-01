#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Unified logging module for script execution, work progress, and decision tracking.

Provides:
- Script execution logging (automatic via executor)
- Work progress logging (semantic entries for artifacts, progress, etc.)
- Decision logging (dedicated log for decision entries)

Log file locations:
- Plan-scoped (store='plans'): .plan/local/plans/{plan_id}/logs/{script-execution,work,decision}.log
- Orchestrator-scoped (store='orchestrator'): .plan/orchestrator/{slug}/logs/{decision,work}.log
  (via get_store_dir, which composes onto the git-tracked config tier; the epic
  tree is committed, while this logs/ subtree stays git-ignored)
- Global fallback: .plan/local/logs/{type}-YYYY-MM-DD.log

Configuration via environment variables:
- PLAN_BASE_DIR: Overrides the runtime-state root (default: <plan-root>/.plan/local,
  resolved by file_ops.get_base_dir)
- LOG_MAX_OUTPUT: Max chars to capture from stdout/stderr (default: 2000)
- LOG_RETENTION_DAYS: Days to keep global logs (default: 7)
"""

from __future__ import annotations

import hashlib
import os
import re
import shlex
import time
from datetime import date
from pathlib import Path
from typing import Any

from constants import (
    DIR_LOGS,
    DIR_PLANS,
    HASH_ID_LENGTH,
    VALID_LOG_LEVELS,
    VALID_LOG_TYPES,
    VALID_WORK_CATEGORIES,
)
from file_ops import OrchestratorStoreUnavailable, get_base_dir, get_store_dir, now_utc_iso
from input_validation import NO_PLAN_SENTINEL, is_valid_plan_id

# =============================================================================
# CONFIGURATION
# =============================================================================

LOG_ENABLED = True

# Store names accepted by the store-aware logging API. 'plans' is the default
# (existing plan-scoped behavior, byte-identical); 'orchestrator' routes to the
# git-tracked orchestrator tree via file_ops.get_store_dir.
VALID_STORES = ('plans', 'orchestrator')


def get_plan_base_dir() -> Path:
    """Get the runtime-state root (``<plan-root>/.plan/local`` unless PLAN_BASE_DIR overrides it)."""
    return get_base_dir()


def get_max_output() -> int:
    """Get max chars to capture from stdout/stderr."""
    return int(os.environ.get('LOG_MAX_OUTPUT', '2000'))


def get_retention_days() -> int:
    """Get days to keep global logs."""
    return int(os.environ.get('LOG_RETENTION_DAYS', '7'))


def get_global_log_dir() -> Path:
    """Get global log directory."""
    return get_plan_base_dir() / DIR_LOGS


def get_plans_dir() -> Path:
    """Get plans directory."""
    return get_plan_base_dir() / DIR_PLANS


# =============================================================================
# UTILITIES
# =============================================================================


def format_timestamp() -> str:
    """Get current time in ISO 8601 UTC format."""
    return now_utc_iso()


def compute_entry_hash(message: str) -> str:
    """Compute 6-digit hash from message content."""
    return hashlib.sha256(message.encode()).hexdigest()[:HASH_ID_LENGTH]


#: C0 control characters plus DEL. A newline or carriage return embedded in a
#: log value would let attacker-controlled text forge an entry that
#: ``HEADER_PATTERN`` / ``FIELD_PATTERN`` parse back as a genuine record
#: (CWE-117 log injection), so these are stripped before assembly.
_CONTROL_CHAR_PATTERN = re.compile(r'[\x00-\x1f\x7f]')


def _sanitize_for_log(value: str) -> str:
    """Strip control characters so a value cannot forge a log line.

    Mirrors the build-server client's sanitizer: the same character class is
    removed so a single convention covers every entry-assembling sink.
    """
    return _CONTROL_CHAR_PATTERN.sub('', value)


def format_log_entry(level: str, message: str, **fields: Any) -> str:
    """
    Format a standard log entry with auto-generated hash.

    The message and every field value are sanitized before assembly, never
    after: the entry's own multi-line structure (the header line plus one
    indented line per field) is generated here and must survive, while any
    control characters carried IN the values are stripped. This is the central
    CWE-117 chokepoint — ``log_work``, ``log_decision`` and
    ``log_script_execution`` all route through it, so none of them needs its
    own ad-hoc newline scrubbing.

    Args:
        level: Log level (INFO, WARNING, ERROR)
        message: Primary message
        **fields: Additional fields to include as indented lines

    Returns:
        Formatted log entry: [{timestamp}] [{level}] [{hash}] {message}
    """
    timestamp = format_timestamp()
    # Hash the caller's message as supplied, so the identity of an entry does
    # not shift depending on whether it carried control characters.
    hash_id = compute_entry_hash(message)
    lines = [f'[{timestamp}] [{level}] [{hash_id}] {_sanitize_for_log(message)}']

    for key, value in fields.items():
        if value is not None and value != '':
            lines.append(f'  {_sanitize_for_log(str(key))}: {_sanitize_for_log(str(value))}')

    return '\n'.join(lines) + '\n'


def extract_plan_id(args: list[str]) -> str | None:
    """Extract --plan-id value from argument list."""
    for i, arg in enumerate(args):
        if arg == '--plan-id' and i + 1 < len(args):
            plan_id: str = args[i + 1]
            return plan_id
        if arg.startswith('--plan-id='):
            plan_id_value: str = arg.split('=', 1)[1]
            return plan_id_value
    return None


# =============================================================================
# PATH RESOLUTION
# =============================================================================


def get_log_path(plan_id: str | None, log_type: str = 'script', store: str = 'plans') -> Path:
    """
    Get path to log file.

    Log-directory resolution routes through file_ops.get_store_dir — the one
    parameterized store-root mechanism. ``store='plans'`` (default) preserves
    the existing plan-scoped behavior byte-identically; ``store='orchestrator'``
    resolves the git-tracked orchestrator tree
    (``.plan/orchestrator/{entry_id}/logs/``) on the cwd-relative config tier,
    transparently falling back to the archived tree for a closed-and-relocated
    epic (see the inline rationale at the resolution call below).

    Args:
        plan_id: Entry identifier — a plan id (store='plans') or an epic slug
            (store='orchestrator'). None for global.
        log_type: 'script', 'work', or 'decision'
        store: Store name — 'plans' (default) or 'orchestrator'

    Returns:
        Path to log file in logs/ subdirectory

    Raises:
        ValueError: when ``store`` is not one of :data:`VALID_STORES` — closing
            the silent fall-through where any string other than
            ``'orchestrator'`` slipped past to the plans/global branch — or when
            ``plan_id`` is a non-None value that fails :func:`is_valid_plan_id`.

            The plan_id guard is the SHARED containment point for the entry
            points in this module that turn a client-supplied identifier into a
            log file path:
            ``write_log_entry`` (and ``log_entry`` through it),
            ``log_script_execution``, ``log_separator``, ``log_work``,
            ``log_decision``, ``read_work_log`` and ``read_decision_log`` all
            resolve through here, so no caller can
            reach path resolution with an unvalidated identifier even if it
            performs no check of its own. An out-of-module caller resolving a
            log path directly — the generated executor's build-ledger record is
            the one such site — is contained by the same raise, and MUST treat
            it as a possible outcome rather than letting it escape.

            This resolver is the BACKSTOP, not the only check. The four
            result-dict entry points — ``log_work``, ``log_decision``,
            ``read_work_log`` and ``read_decision_log`` — deliberately keep
            their own ``is_valid_plan_id`` pre-check, because each returns a
            structured ``invalid_plan_id`` result dict that is part of its
            public contract; their handlers catch ``OSError``, not the
            ``ValueError`` raised here, so those guards MUST NOT be removed on
            the strength of this containment point.
            ``plan_id is None`` remains the first-class global-fallback path and
            is never rejected, and the ``NO_PLAN`` sentinel keeps resolving
            because :func:`validate_plan_id` carves it out ahead of the
            kebab-case test.
    """
    if store not in VALID_STORES:
        raise ValueError(f'unknown store {store!r}: expected one of {list(VALID_STORES)}')

    if plan_id is not None and not is_valid_plan_id(plan_id):
        raise ValueError(
            f'invalid plan_id {plan_id!r}: a log path resolves only for a well-formed '
            f'plan identifier, the {NO_PLAN_SENTINEL} sentinel, or None for the '
            f'global fallback'
        )

    log_type = log_type.lower()

    # Map log type to filename
    if log_type == 'work':
        filename = 'work.log'
    elif log_type == 'decision':
        filename = 'decision.log'
    else:
        filename = 'script-execution.log'

    if plan_id and store == 'orchestrator':
        # Orchestrator entries have no status.json sentinel contract — the
        # slug tree is scaffolded by plan-orchestrator before logging, and the
        # store is the git-tracked config tier rather than a per-plan slot that
        # moves between checkouts, so no plans-style orphan-slot hazard.
        #
        # Resolve with allow_archived=True: appending an audit-trail log entry
        # is a continuation of the record, NOT a status.json business-state
        # mutation, so it follows the same read-fallback transparency the
        # manage-status READ verbs use for an archived epic — never a strict
        # write-refusal. Without the fallback, a decision/work write against an
        # archived-only epic would scaffold an EMPTY active orchestrator/{slug}/
        # tree, and that resurrected active dir makes a repeated `archive`
        # request's source.exists() probe misreport the epic as not-yet-archived
        # (falling into not_closed instead of the idempotent already_archived
        # path). The fallback resolves the archived logs/ tree when only it
        # exists, the active tree when both exist (active wins), and names the
        # active tree when neither exists (brand-new epic before scaffold).
        return get_store_dir('orchestrator', plan_id, allow_archived=True) / 'logs' / filename

    if plan_id:
        plan_dir = get_store_dir('plans', plan_id)
        # Treat the slot as plan-scoped ONLY when it is an INITIALIZED plan dir:
        # the directory exists AND carries the status.json sentinel. A bare
        # existence test would extend a status.json-less orphan slot (e.g. a
        # metrics-created work/ half that mis-resolved to main while the
        # authoritative plan dir is worktree-resident). The inline sentinel check
        # keeps logging non-raising and silent-fallback — it never errors a caller.
        if (plan_dir / 'status.json').is_file():
            # Plan-scoped logs go in logs/ subdirectory
            return plan_dir / 'logs' / filename

    # Global fallback with date suffix
    global_log_dir = get_global_log_dir()
    global_log_dir.mkdir(parents=True, exist_ok=True)

    if log_type == 'work':
        return global_log_dir / f'work-{date.today()}.log'
    elif log_type == 'decision':
        return global_log_dir / f'decision-{date.today()}.log'

    return global_log_dir / f'script-execution-{date.today()}.log'


# =============================================================================
# UNIFIED LOG ENTRY (SIMPLIFIED API)
# =============================================================================

VALID_TYPES = VALID_LOG_TYPES
VALID_LEVELS = VALID_LOG_LEVELS


def write_log_entry(log_type: str, plan_id: str | None, level: str, message: str, store: str = 'plans') -> None:
    """
    Append one log entry to the appropriate log file, raising when it cannot.

    The checked write path, with every failure propagated to the caller instead
    of swallowed. It has two callers: the ``manage-logging`` ``work`` and
    ``decision`` CLI verbs, which report the outcome of the write, and
    :func:`log_entry`, which delegates its append here and swallows what this
    raises. ``LOG_ENABLED = False`` is not a failure: the call returns without
    writing.

    Args:
        log_type: 'script', 'work' or 'decision'
        plan_id: Plan identifier, or None for no plan context (global fallback)
        level: INFO, WARNING, ERROR
        message: Log message
        store: Store name — 'plans' (default) or 'orchestrator'

    Raises:
        OrchestratorStoreUnavailable: the orchestrator store seam refused
            (store='orchestrator' only).
        Exception: any other failure to resolve, create or append to the log
            file — an ``OSError`` from the filesystem, or the ``ValueError``
            :func:`get_log_path` raises for an unknown store or a malformed id.
    """
    if not LOG_ENABLED:
        return

    log_file = get_log_path(plan_id, log_type.lower(), store=store)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    entry = format_log_entry(level.upper(), message)

    with open(log_file, 'a', encoding='utf-8') as f:
        f.write(entry)


def log_entry(log_type: str, plan_id: str | None, level: str, message: str, store: str = 'plans') -> None:
    """
    Write log entry to appropriate log file — best-effort.

    Delegates to :func:`write_log_entry` and swallows every failure except the
    orchestrator store's typed refusal, so an in-process caller that logs as a
    side effect is never broken by a log write that could not land. A caller
    that must know whether the entry was written uses :func:`write_log_entry`.

    Args:
        log_type: 'script', 'work' or 'decision'
        plan_id: Plan identifier, or None for no plan context (global fallback)
        level: INFO, WARNING, ERROR
        message: Log message
        store: Store name — 'plans' (default) or 'orchestrator'
    """
    try:
        write_log_entry(log_type, plan_id, level, message, store=store)

    except OrchestratorStoreUnavailable:
        # The orchestrator store seam refused (store='orchestrator' only): a
        # refused store is the caller's verdict to render, not a logging
        # failure to swallow — silently dropping it would report success for a
        # write that never landed.
        raise
    except Exception:  # logging is otherwise best-effort, never raises into a caller
        pass  # Silent failure for logging


# =============================================================================
# SCRIPT EXECUTION LOGGING
# =============================================================================


_ENV_OPTION = '--env'


def _mask_env_value(value: str) -> str:
    """Return the ``--env`` value with every pair's value replaced by ``***``.

    A value that cannot be read as ``NAME=VALUE`` pairs is replaced whole by
    ``***`` so no part of it is kept. An empty or whitespace-only value holds no
    pair and is returned unchanged.
    """
    try:
        tokens = shlex.split(value, posix=True)
    except ValueError:
        return '***'
    if not tokens:
        return value
    masked: list[str] = []
    for token in tokens:
        name, separator, _value = token.partition('=')
        if not separator or not name:
            return '***'
        masked.append(f'{name}=***')
    return ' '.join(masked)


def _env_value_secrets(value: str) -> list[str]:
    """Return the values that a ``--env`` value would write into records."""
    try:
        tokens = shlex.split(value, posix=True)
    except ValueError:
        fallback_secrets = [value] if value else []
        for match in re.finditer(r'(?:^|\s)[A-Za-z_][A-Za-z0-9_]*=([^\s]+)', value):
            candidate = match.group(1).strip('"\'')
            if candidate:
                fallback_secrets.append(candidate)
        return fallback_secrets
    if not tokens:
        return []
    secrets: list[str] = []
    malformed = False
    for token in tokens:
        name, separator, secret = token.partition('=')
        if not separator or not name:
            malformed = True
        if separator and secret:
            secrets.append(secret)
    if malformed and value:
        secrets.append(value)
    return secrets


def _is_env_value(following: str) -> bool:
    """Whether a token after ``--env`` is its value rather than another option.

    A token beginning with a dash is in doubt: one holding an ``=`` or a space
    may be the value the parser accepts or refuses, so it is masked. A plain
    option-looking token leaves the pending state for a later bare pair.
    """
    if not following.startswith('-'):
        return True
    return '=' in following or ' ' in following


def _walk_env_arguments(args: list) -> tuple[list, list[str]]:
    """Return the masked arguments and the secret values from ONE walk over ``args``.

    The single walk is the one reader of every ``--env`` spelling, so the mask
    and the secret list cannot disagree about which token carries a value.
    """
    masked = list(args)
    secrets: list[str] = []
    index = 0
    pending = False
    while index < len(masked):
        token = masked[index]
        if not isinstance(token, str):
            index += 1
            continue
        if token == _ENV_OPTION:
            if index + 1 < len(masked):
                following = str(masked[index + 1])
                if _is_env_value(following):
                    masked[index + 1] = _mask_env_value(following)
                    secrets.extend(_env_value_secrets(following))
                    index += 2
                    pending = following.startswith('-') and ' ' not in following
                    continue
                pending = True
                index += 1
                continue
            pending = True
            index += 1
            continue
        if token.startswith(f'{_ENV_OPTION}='):
            value = token[len(_ENV_OPTION) + 1 :]
            masked[index] = f'{_ENV_OPTION}=' + _mask_env_value(value)
            secrets.extend(_env_value_secrets(value))
            pending = False
            index += 1
            continue
        if token == '--command-args':
            after_command_args = masked[index + 1] if index + 1 < len(masked) else None
            if isinstance(after_command_args, str) and (
                after_command_args == _ENV_OPTION or after_command_args.startswith(f'{_ENV_OPTION}=')
            ):
                # The option's text is missing; leave the --env token for the
                # next step so the spelling is masked like any other occurrence.
                index += 1
                continue
            index += 2
            continue
        if pending and not token.startswith('-') and '=' in token:
            masked[index] = _mask_env_value(token)
            secrets.extend(_env_value_secrets(token))
            index += 1
            continue
        index += 1
    return masked, list(dict.fromkeys(secret for secret in secrets if secret))


def _env_secret_values(args: list) -> list[str]:
    """Return every secret value carried by the ``--env`` occurrences in ``args``."""
    return _walk_env_arguments(args)[1]


def mask_env_args(args: list) -> list:
    """Return ``args`` with the value of every ``--env`` option masked.

    Handles both the ``--env VALUE`` and ``--env=VALUE`` spellings and every
    occurrence, including a malformed occurrence followed by an option-looking
    token and then a bare ``NAME=VALUE`` word. The text of another option's
    value, ``--command-args`` included, is left as it is, also when it begins
    with ``--env `` as one argument.
    """
    return _walk_env_arguments(args)[0]


_FIXED_ESCAPE_SUFFIX_RE = re.compile(
    r'\\(?:x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8}|[0-7]{1,3}|[abfnrtv\\"\'])$'
)
_CSI_INTRODUCERS = ('\\e', '\\033', '\\x1b', '\\u001b')


def _is_word_character(character: str) -> bool:
    """Whether ``character`` is a word character in the ``\\w`` sense."""
    return character.isalnum() or character == '_'


def _follows_an_escape(text: str, start: int) -> bool:
    """Whether ``text[:start]`` ends with an escape or ANSI CSI sequence.

    Only a short fixed-length window is inspected for backslash escapes, and an
    ANSI CSI sequence is read by walking back over its parameter/intermediate
    bytes to ``[`` and its introducer, so no full-prefix copy or scan happens.
    """
    if start == 0:
        return False
    if _FIXED_ESCAPE_SUFFIX_RE.search(text[max(0, start - 10) : start]) is not None:
        return True
    final = text[start - 1]
    if not ('@' <= final <= '~'):
        return False
    index = start - 2
    while index >= 0 and ('0' <= text[index] <= '?' or ' ' <= text[index] <= '/'):
        index -= 1
    if index < 0 or text[index] != '[':
        return False
    if index >= 1 and text[index - 1] == '\x1b':
        return True
    return any(text[max(0, index - 6) : index].endswith(intro) for intro in _CSI_INTRODUCERS)


def _replace_standalone(text: str, secret: str) -> str:
    """Replace every standalone occurrence of ``secret`` with ``***``."""
    pieces: list[str] = []
    cursor = 0
    search_from = 0
    while (index := text.find(secret, search_from)) != -1:
        end = index + len(secret)
        before_ok = index == 0 or not _is_word_character(text[index - 1]) or _follows_an_escape(text, index)
        after_ok = end == len(text) or not _is_word_character(text[end])
        if before_ok and after_ok:
            pieces.append(text[cursor:index])
            pieces.append('***')
            cursor = end
            search_from = end
        else:
            search_from = index + 1
    if not pieces:
        return text
    pieces.append(text[cursor:])
    return ''.join(pieces)


def mask_env_text(text: str, args: list) -> str:
    """Return ``text`` with every ``--env`` secret value from ``args`` replaced by ``***``.

    A value is replaced where it stands as a word of its own or behind its
    name, never inside another word or number, so ``CI=1`` leaves ``10`` and
    ``a.py:11`` with their digits. An escape or ANSI sequence before the value
    does not join it to the preceding word.
    """
    for secret in sorted(_env_secret_values(args), key=len, reverse=True):
        if secret:
            text = _replace_standalone(text, secret)
    return text


def log_script_execution(
    notation: str, subcommand: str, args: list, exit_code: int, duration: float, stdout: str = '', stderr: str = ''
) -> None:
    """
    Log script execution to script-execution.log.

    Args:
        notation: Script notation (bundle:skill:script)
        subcommand: Script subcommand
        args: Full argument list, recorded with every ``--env`` value masked
        exit_code: Process exit code
        duration: Execution time in seconds
        stdout: Captured stdout
        stderr: Captured stderr
    """
    if not LOG_ENABLED:
        return

    try:
        plan_id = extract_plan_id(args)
        log_file = get_log_path(plan_id, 'script')

        masked_subcommand = mask_env_args([subcommand])[0] if isinstance(subcommand, str) else subcommand
        message = f'{notation} {masked_subcommand} ({duration:.2f}s)'

        if exit_code == 0:
            entry = format_log_entry('INFO', message)
        else:
            max_output = get_max_output()
            masked_stdout = mask_env_text(stdout, args)
            masked_stderr = mask_env_text(stderr, args)
            entry = format_log_entry(
                'ERROR',
                message,
                exit_code=exit_code,
                args=' '.join(mask_env_args(args)),
                # No ad-hoc newline scrubbing here: format_log_entry sanitizes
                # every field value centrally, which also covers args, notation
                # and subcommand.
                stdout=masked_stdout[:max_output][:500] if masked_stdout else None,
                stderr=masked_stderr[:max_output][:500] if masked_stderr else None,
            )

        log_file.parent.mkdir(parents=True, exist_ok=True)
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(entry)

    except Exception:  # logging is best-effort, never raises into a caller
        pass  # Silent failure for logging


def cleanup_old_script_logs(max_age_days: int | None = None) -> int:
    """
    Delete global script logs older than max_age_days.

    Args:
        max_age_days: Days to keep (default from LOG_RETENTION_DAYS)

    Returns:
        Count of deleted files
    """
    if max_age_days is None:
        max_age_days = get_retention_days()

    deleted = 0
    cutoff = time.time() - (max_age_days * 86400)

    global_log_dir = get_global_log_dir()
    if not global_log_dir.exists():
        return 0

    for log_file in global_log_dir.glob('script-execution-*.log'):
        try:
            if log_file.stat().st_mtime < cutoff:
                log_file.unlink()
                deleted += 1
        except OSError:
            pass

    return deleted


# =============================================================================
# WORK LOGGING
# =============================================================================

VALID_CATEGORIES = VALID_WORK_CATEGORIES


def log_work(plan_id: str, category: str, message: str, phase: str, detail: str | None = None) -> dict[str, Any]:
    """
    Add entry to work.log.

    Args:
        plan_id: Plan identifier (kebab-case)
        category: Entry category (ARTIFACT, PROGRESS, ERROR, OUTCOME, FINDING)
        message: Summary text
        phase: Current workflow phase
        detail: Additional context (optional)

    Returns:
        Result dict with status and entry info

    Note:
        For decision logging, use log_decision() instead which writes to decision.log.
    """
    if not is_valid_plan_id(plan_id):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_plan_id',
            'message': f'Invalid plan_id format: {plan_id}',
        }

    category = category.upper()
    if category not in VALID_CATEGORIES:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_category',
            'message': f"Invalid category '{category}'. Valid: {', '.join(VALID_CATEGORIES)}",
        }

    try:
        log_file = get_log_path(plan_id, 'work')
        log_file.parent.mkdir(parents=True, exist_ok=True)

        level = 'ERROR' if category == 'ERROR' else 'INFO'
        # Include category in message for work logs (DECISION, ARTIFACT, etc.)
        formatted_message = f'[{category}] {message}'
        entry = format_log_entry(level, formatted_message, phase=phase, detail=detail)

        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(entry)

        # Count entries
        total_entries = _count_entries(log_file)

        result = {
            'status': 'success',
            'plan_id': plan_id,
            'category': category,
            'phase': phase,
            'timestamp': format_timestamp(),
            'message': message,
            'total_entries': total_entries,
        }
        if detail:
            result['detail'] = detail

        return result

    except OSError as e:
        return {'status': 'error', 'plan_id': plan_id, 'error': 'write_failed', 'message': str(e)}


def read_work_log(plan_id: str, phase: str | None = None, store: str = 'plans') -> dict[str, Any]:
    """
    Read work log entries.

    Args:
        plan_id: Plan identifier
        phase: Filter by phase (optional)
        store: Store name — 'plans' (default) or 'orchestrator'

    Returns:
        Result dict with entries
    """
    if not is_valid_plan_id(plan_id):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_plan_id',
            'message': f'Invalid plan_id format: {plan_id}',
        }

    try:
        log_file = get_log_path(plan_id, 'work', store=store)

        if not log_file.exists():
            return {'status': 'success', 'plan_id': plan_id, 'total_entries': 0, 'entries': []}

        entries = _parse_log_file(log_file)

        # Filter by phase if specified
        if phase:
            entries = [e for e in entries if e.get('phase') == phase]

        return {'status': 'success', 'plan_id': plan_id, 'total_entries': len(entries), 'entries': entries}

    except OSError as e:
        return {'status': 'error', 'plan_id': plan_id, 'error': 'read_failed', 'message': str(e)}


def list_recent_work(plan_id: str, limit: int = 10, store: str = 'plans') -> dict[str, Any]:
    """
    List most recent work log entries.

    Args:
        plan_id: Plan identifier
        limit: Maximum entries to return
        store: Store name — 'plans' (default) or 'orchestrator'

    Returns:
        Result dict with entries
    """
    result = read_work_log(plan_id, store=store)

    if result['status'] != 'success':
        return result

    total = result['total_entries']
    entries = result['entries'][-limit:]  # Get most recent

    return {
        'status': 'success',
        'plan_id': plan_id,
        'total_entries': total,
        'showing': len(entries),
        'entries': entries,
    }


# =============================================================================
# DECISION LOGGING
# =============================================================================


def log_separator(log_type: str, plan_id: str, store: str = 'plans') -> None:
    """
    Append a blank line to the specified log file for visual separation.

    Args:
        log_type: 'work' or 'decision'
        plan_id: Plan identifier
        store: Store name — 'plans' (default) or 'orchestrator'
    """
    try:
        log_file = get_log_path(plan_id, log_type, store=store)
        log_file.parent.mkdir(parents=True, exist_ok=True)

        with open(log_file, 'a', encoding='utf-8') as f:
            f.write('\n')

    except OrchestratorStoreUnavailable:
        # The orchestrator store seam refused (store='orchestrator' only); the
        # typed refusal propagates for the caller to render, as in log_entry.
        raise
    except Exception:  # logging is otherwise best-effort, never raises into a caller
        pass  # Silent failure for logging


def log_decision(plan_id: str, message: str, phase: str, detail: str | None = None) -> dict[str, Any]:
    """
    Add entry to decision.log.

    Args:
        plan_id: Plan identifier (kebab-case)
        message: Decision message (should NOT include [DECISION] prefix)
        phase: Current workflow phase
        detail: Additional context (optional)

    Returns:
        Result dict with status and entry info
    """
    if not is_valid_plan_id(plan_id):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_plan_id',
            'message': f'Invalid plan_id format: {plan_id}',
        }

    try:
        log_file = get_log_path(plan_id, 'decision')
        log_file.parent.mkdir(parents=True, exist_ok=True)

        # Decision entries use INFO level, no category prefix (file is the category)
        entry = format_log_entry('INFO', message, phase=phase, detail=detail)

        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(entry)

        # Count entries
        total_entries = _count_entries(log_file)

        result = {
            'status': 'success',
            'plan_id': plan_id,
            'log_type': 'decision',
            'phase': phase,
            'timestamp': format_timestamp(),
            'message': message,
            'total_entries': total_entries,
        }
        if detail:
            result['detail'] = detail

        return result

    except OSError as e:
        return {'status': 'error', 'plan_id': plan_id, 'error': 'write_failed', 'message': str(e)}


def read_decision_log(plan_id: str, phase: str | None = None, store: str = 'plans') -> dict[str, Any]:
    """
    Read decision log entries.

    Args:
        plan_id: Plan identifier
        phase: Filter by phase (optional)
        store: Store name — 'plans' (default) or 'orchestrator'

    Returns:
        Result dict with entries
    """
    if not is_valid_plan_id(plan_id):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_plan_id',
            'message': f'Invalid plan_id format: {plan_id}',
        }

    try:
        log_file = get_log_path(plan_id, 'decision', store=store)

        if not log_file.exists():
            return {'status': 'success', 'plan_id': plan_id, 'total_entries': 0, 'entries': []}

        entries = _parse_log_file(log_file)

        # Filter by phase if specified
        if phase:
            entries = [e for e in entries if e.get('phase') == phase]

        return {'status': 'success', 'plan_id': plan_id, 'total_entries': len(entries), 'entries': entries}

    except OSError as e:
        return {'status': 'error', 'plan_id': plan_id, 'error': 'read_failed', 'message': str(e)}


# =============================================================================
# PARSING HELPERS
# =============================================================================

# New format: [timestamp] [level] [hash] message
# Hash is always present as 6 hex chars
HEADER_PATTERN = re.compile(
    r'^\[(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)\] '
    r'\[(\w+)\] '
    r'\[([a-f0-9]{6})\] '
    r'(.+)$',
    re.MULTILINE,
)
FIELD_PATTERN = re.compile(r'^  (\w+): (.+)$', re.MULTILINE)


def _parse_log_file(log_file: Path) -> list[dict[str, str]]:
    """Parse log file into list of entry dicts."""
    entries: list[dict[str, str]] = []
    current: dict[str, str] | None = None

    content = log_file.read_text(encoding='utf-8')
    for line in content.split('\n'):
        header_match = HEADER_PATTERN.match(line)
        if header_match:
            if current:
                entries.append(current)
            current = {
                'timestamp': header_match.group(1),
                'level': header_match.group(2),
                'hash_id': header_match.group(3),
                'message': header_match.group(4),
            }
        elif current:
            field_match = FIELD_PATTERN.match(line)
            if field_match:
                current[field_match.group(1)] = field_match.group(2)

    if current:
        entries.append(current)

    return entries


def _count_entries(log_file: Path) -> int:
    """Count entries in log file."""
    if not log_file.exists():
        return 0
    content = log_file.read_text(encoding='utf-8')
    return len(HEADER_PATTERN.findall(content))


# =============================================================================
# MODULE SELF-TEST
# =============================================================================

if __name__ == '__main__':
    print('plan_logging.py - Unified Logging Module')
    print('=' * 50)
    print(f'\nPlan Base Directory: {get_plan_base_dir()}')
    print(f'Max Output Capture: {get_max_output()}')
    print(f'Retention Days: {get_retention_days()}')
    print('\nLog locations (plan-scoped, store=plans):')
    print('  .plan/local/plans/{plan_id}/logs/script-execution.log')
    print('  .plan/local/plans/{plan_id}/logs/work.log')
    print('  .plan/local/plans/{plan_id}/logs/decision.log')
    print('\nLog locations (orchestrator-scoped, store=orchestrator):')
    print('  .plan/orchestrator/{slug}/logs/work.log')
    print('  .plan/orchestrator/{slug}/logs/decision.log')
    print('\nAvailable functions:')
    print('- format_timestamp() -> str')
    print('- format_log_entry(level, message, **fields) -> str')
    print('- extract_plan_id(args) -> str | None')
    print('- get_log_path(plan_id, log_type) -> Path')
    print('- write_log_entry(log_type, plan_id, level, message, store) -> None  (raises on failure)')
    print('- log_entry(log_type, plan_id, level, message, store) -> None  (best-effort)')
    print('- log_script_execution(...)')
    print('- cleanup_old_script_logs(max_age_days) -> int')
    print('- log_work(plan_id, category, message, phase, detail) -> dict')
    print('- read_work_log(plan_id, phase) -> dict')
    print('- list_recent_work(plan_id, limit) -> dict')
    print('- log_decision(plan_id, message, phase, detail) -> dict')
    print('- read_decision_log(plan_id, phase) -> dict')
