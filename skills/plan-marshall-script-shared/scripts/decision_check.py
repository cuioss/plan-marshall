#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The shared shape contract for an approved-decision check.

Both readers of a recorded decision check use this module so the shape they
accept cannot drift: ``reversal_check`` evaluates a decision's check against a
diff, and ``manage-solution-outline``'s criteria snapshot validates a check at
``criteria-authorize`` time.

A check is a mapping with ``kind``, ``path`` and (for the two line kinds)
``value``. The readable kinds are ``line_preserved``, ``line_absent`` and
``path_preserved``; a path is a repository-relative key Git writes, with a
leading ``./`` and trailing ``/`` normalized away. A spelling that normalizes
to no key — ``.``, a leading ``/``, a doubled ``/``, or a ``.``/``..`` path
segment — is not a readable path and is refused rather than read as an
untouched path.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

KIND_LINE_PRESERVED = 'line_preserved'
KIND_LINE_ABSENT = 'line_absent'
KIND_PATH_PRESERVED = 'path_preserved'

LINE_KINDS = (KIND_LINE_PRESERVED, KIND_LINE_ABSENT)
CHECKABLE_KINDS = (KIND_LINE_PRESERVED, KIND_LINE_ABSENT, KIND_PATH_PRESERVED)

VERDICT_NONE = 'none'
VERDICT_CLEAN = 'clean'
VERDICT_REVERSAL = 'reversal'
VERDICT_NOT_CHECKABLE = 'not_checkable'
VERDICT_ERROR = 'error'

#: The verdict words the reversal check emits on success (and the finalize-step
#: status vocabulary), plus the error verdict finalize-step records when the
#: check returned its ``status: error`` envelope.
VERDICT_WORDS = (VERDICT_NONE, VERDICT_CLEAN, VERDICT_REVERSAL, VERDICT_NOT_CHECKABLE)
REVERSAL_STATUS_WORDS = (*VERDICT_WORDS, VERDICT_ERROR)

#: Schema tag of the verdict record the reversal check emits and the closing
#: ``finalize-step`` reads instead of free flags.
VERDICT_RECORD_SCHEMA = 'reversal-verdict/1'
#: The record fields the check's integrity digest covers: the verdict fields,
#: the diff it read, the base, the decisions document and the binding of every
#: evaluated approved decision. ``verdict_digest`` itself is never part of its
#: own input. One schema tuple is the source both the record builder and the
#: stored-record projection read.
VERDICT_RECORD_FIELDS = (
    'schema',
    'status',
    'reversal_count',
    'not_checkable',
    'confirmed_by_reading',
    'decisions_count',
    'decision_ids',
    'decision_bindings',
    'base_ref',
    'worktree_digest',
    'diff_digest',
    'decisions_digest',
)
VERDICT_RECORD_DIGEST_FIELDS = VERDICT_RECORD_FIELDS


def verdict_record_digest(record: dict[str, Any]) -> str:
    """Return the integrity digest of a reversal verdict record.

    The digest binds the verdict fields (``status``, ``reversal_count``,
    ``not_checkable``, ``confirmed_by_reading``) to the diff bytes the check
    read, the base it evaluated, the decisions document and the worktree state,
    so a digest from one run paired with fields of another no longer matches.
    """
    payload = {field: record.get(field) for field in VERDICT_RECORD_DIGEST_FIELDS}
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
    return hashlib.sha256(f'{VERDICT_RECORD_SCHEMA}\0{canonical}'.encode('ascii')).hexdigest()


def build_verdict_record(fields: dict[str, Any]) -> dict[str, Any]:
    """Build an integrity-digested verdict record from ``fields`` using the one schema tuple."""
    record = {field: fields.get(field) for field in VERDICT_RECORD_FIELDS}
    record['verdict_digest'] = verdict_record_digest(record)
    return record


def stored_verdict_record(record: dict[str, Any]) -> dict[str, Any]:
    """Project ``record`` onto the schema fields plus its digest for task storage."""
    stored: dict[str, Any] = {}
    for field in (*VERDICT_RECORD_FIELDS, 'verdict_digest'):
        value = record.get(field)
        stored[field] = list(value) if isinstance(value, list) else value
    return stored


def verdict_record_is_authentic(record: Any) -> bool:
    """Return True when ``record`` is a verdict record carrying its own digest."""
    if not isinstance(record, dict):
        return False
    if record.get('schema') != VERDICT_RECORD_SCHEMA:
        return False
    recorded = record.get('verdict_digest')
    return isinstance(recorded, str) and bool(recorded) and verdict_record_digest(record) == recorded


def has_control(value: str) -> bool:
    """Return True when ``value`` carries a C0 control character or DEL."""
    return any(ord(char) < 0x20 or ord(char) == 0x7F for char in value)


def normalize_path(raw_path: str) -> str | None:
    """Return the canonical repository-relative key, or ``None`` when there is none.

    A leading ``./`` and trailing ``/`` spelling is normalized away. ``.``, a
    leading ``/``, a doubled ``/`` and a ``.``/``..`` path segment name no
    repository-relative key and are refused: reading them as an unmatched
    (untouched) path would be a silent pass over a misspelled decision.
    """
    if not isinstance(raw_path, str):
        return None
    path = raw_path[2:] if raw_path.startswith('./') else raw_path
    if not path or path == '.' or path.startswith('/') or '//' in path:
        return None
    path = path.rstrip('/')
    if not path or path == '.' or path.startswith('/') or '//' in path:
        return None
    if any(segment in ('.', '..', '') for segment in path.split('/')):
        return None
    return path


def check_problem(check: Any) -> str | None:
    """Return why ``check`` is not a readable check shape, or ``None`` when it is.

    A readable check carries a known ``kind``, a non-empty control-free ``path``
    that normalizes to a key, and — for a line kind — a non-empty control-free
    ``value``. Anything else is refused with a sentence naming the defect.
    """
    if not isinstance(check, dict):
        return 'a check must be an object carrying kind, path and value'
    kind = check.get('kind')
    path = check.get('path')
    value = check.get('value')
    if not isinstance(kind, str) or kind not in CHECKABLE_KINDS:
        return f'kind must be one of {", ".join(CHECKABLE_KINDS)}'
    if not isinstance(path, str) or not path.strip() or has_control(path):
        return 'path must be a non-empty string without control characters'
    if normalize_path(path) is None:
        return f'path {path!r} does not name a repository-relative key'
    if kind in LINE_KINDS:
        if not isinstance(value, str) or not value or has_control(value):
            return 'value must be a non-empty string without control characters for a line check'
    return None
