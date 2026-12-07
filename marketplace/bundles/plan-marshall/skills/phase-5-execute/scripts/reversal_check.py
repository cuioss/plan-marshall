#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Approved-decision reversal check for phase-5-execute.

Flags a task diff that undoes an operator-approved outline decision, and reports
a decision whose recorded form this check cannot read as ``not_checkable``
rather than passing it.

Usage:
    reversal_check.py check --decisions <json> --diff <file>
    reversal_check.py --help

Subcommands:
    check  Compare a unified diff against a list of approved decisions.

Decision document shape
-----------------------
``--decisions`` names a JSON document::

    {"decisions": [
        {"id": "UA-002",
         "statement": "Keep the legacy parser entry point.",
         "check": {"kind": "line_preserved",
                   "path": "src/parser.py",
                   "value": "def parse_legacy("}}
    ]}

``id`` names the decision and is required. ``check`` is optional: a decision
recorded in prose only carries no ``check`` (or a form this check cannot read),
and is reported in ``not_checkable`` — never counted as a pass.

A ``check`` names one of three readable forms:

``line_preserved``
    The decision preserves the content of ``path``. A diff that removes a line
    containing ``value`` from ``path`` reverses it.
``line_absent``
    The decision keeps ``value`` out of ``path``. A diff that adds a line
    containing ``value`` to ``path`` reverses it.
``path_preserved``
    The decision keeps ``path`` in the tree. A diff that deletes ``path``
    reverses it.

``path`` and (for the two line kinds) ``value`` are required beside ``kind``.
A ``check`` that does not carry a readable kind and its fields is
``not_checkable``, never a pass.

The diff
--------
``--diff`` names a unified diff of the TASK's changes, including its uncommitted
working-tree edits — a leaf's edits are not committed until the deliverable's
chain-tail. Produce it against the task's recorded baseline, without rename
detection, so a rename shows as a delete plus an add::

    git diff --no-renames {task_start_sha} > {diff_file}

A single-operand diff omits untracked files; stage each new path with
``git add -N {path}`` first. When the task carries no ``task_start_sha`` yet (a
single-step task checked before its closing ``finalize-step``), use ``git diff
--no-renames HEAD`` instead — the leaf's edits are uncommitted, so HEAD is the
task's start state.

The check reports and never reverts anything itself.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from toon_parser import serialize_toon

KIND_LINE_PRESERVED = 'line_preserved'
KIND_LINE_ABSENT = 'line_absent'
KIND_PATH_PRESERVED = 'path_preserved'

LINE_KINDS = (KIND_LINE_PRESERVED, KIND_LINE_ABSENT)
CHECKABLE_KINDS = (KIND_LINE_PRESERVED, KIND_LINE_ABSENT, KIND_PATH_PRESERVED)

ERROR_DECISIONS_UNREADABLE = 'decisions_unreadable'
ERROR_DECISIONS_INVALID = 'decisions_invalid'
ERROR_DIFF_UNREADABLE = 'diff_unreadable'
ERROR_DIFF_RENAME_SHAPE = 'diff_rename_shape'


@dataclass
class _FileChange:
    """The added and removed lines of one path in a unified diff."""

    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    deleted: bool = False


@dataclass(frozen=True)
class _Finding:
    """One reversal: the decision it undoes and the path it was undone on."""

    decision: str
    path: str
    detail: str

    def fields(self) -> dict[str, str]:
        """Return the finding's consumer-visible fields."""
        return {'decision': self.decision, 'path': self.path, 'detail': self.detail}


class _DecisionsError(Exception):
    """A decisions-input problem, carrying the error code to report."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


class _DiffShapeError(Exception):
    """The diff carries a shape this check cannot read (a rename block)."""


def _parse_diff(text: str) -> dict[str, _FileChange]:
    """Parse a unified diff into the changed lines of each path.

    A path's block begins at a ``diff --git`` header. Before its first ``@@``
    hunk header, the block's ``---`` / ``+++`` lines name the old and new paths
    and a ``+++ /dev/null`` marks the path deleted. Inside a hunk, a line is
    content: its leading ``+`` or ``-`` is the change marker, and a removed line
    whose text itself begins with ``-- `` renders as ``--- ...`` without being a
    file header. The ``in_hunk`` flag keeps the two apart. Hunk headers, index
    lines and context lines carry no reversal evidence and are ignored.

    Raises:
        _DiffShapeError: when the block is a rename (``rename from`` /
            ``rename to``). Such a diff carries no path header a decision can be
            matched against, so the caller must re-produce it with ``--no-renames``.
    """
    changes: dict[str, _FileChange] = {}
    current: _FileChange | None = None
    in_hunk = False

    for raw in text.splitlines():
        if raw.startswith('diff --git '):
            current = None
            in_hunk = False
            continue
        if not in_hunk:
            if raw.startswith('rename from ') or raw.startswith('rename to '):
                raise _DiffShapeError(
                    'the diff carries a rename; produce it with --no-renames so the rename shows as a delete plus an add'
                )
            if raw.startswith('deleted file mode'):
                if current is not None:
                    current.deleted = True
                continue
            if raw.startswith('--- '):
                old = raw[4:].strip()
                if old != '/dev/null':
                    path = old[2:] if old.startswith('a/') else old
                    current = changes.setdefault(path, _FileChange())
                continue
            if raw.startswith('+++ '):
                target = raw[4:].strip()
                if target == '/dev/null':
                    # A deletion: the path was named by the preceding --- line.
                    if current is not None:
                        current.deleted = True
                else:
                    path = target[2:] if target.startswith('b/') else target
                    current = changes.setdefault(path, _FileChange())
                continue
            if raw.startswith('@@'):
                in_hunk = True
            continue
        if raw.startswith('+'):
            if current is not None:
                current.added.append(raw[1:])
        elif raw.startswith('-'):
            if current is not None:
                current.removed.append(raw[1:])

    return changes


def _load_decisions(path: Path) -> list[dict[str, Any]]:
    """Read and validate the decisions document.

    Returns the decision records. Raises ``_DecisionsError`` for a document that
    is not a JSON object carrying a ``decisions`` list of objects with a
    non-empty string ``id``. The *container* must be valid; a single decision's
    ``check`` may still be prose or unreadable, and that decision is reported
    ``not_checkable`` rather than failing the whole run.
    """
    try:
        text = path.read_text(encoding='utf-8')
    except OSError as exc:
        raise _DecisionsError(ERROR_DECISIONS_UNREADABLE, f'the decisions file could not be read: {exc}') from exc
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise _DecisionsError(ERROR_DECISIONS_INVALID, f'the decisions file is not valid JSON: {exc}') from exc
    if not isinstance(data, dict):
        raise _DecisionsError(
            ERROR_DECISIONS_INVALID, 'the decisions document must be a JSON object carrying a "decisions" list'
        )
    decisions = data.get('decisions')
    if not isinstance(decisions, list):
        raise _DecisionsError(ERROR_DECISIONS_INVALID, 'the decisions document carries no "decisions" list')
    for index, decision in enumerate(decisions):
        if not isinstance(decision, dict):
            raise _DecisionsError(ERROR_DECISIONS_INVALID, f'decisions[{index}] is not an object')
        decision_id = decision.get('id')
        if not isinstance(decision_id, str) or not decision_id.strip():
            raise _DecisionsError(ERROR_DECISIONS_INVALID, f'decisions[{index}] has no non-empty string "id"')
    return decisions


def _evaluate(
    decisions: list[dict[str, Any]], changes: dict[str, _FileChange]
) -> tuple[list[_Finding], list[str], int]:
    """Compare decisions against the diff.

    Returns ``(findings, not_checkable_ids, checkable_count)``. A decision whose
    ``check`` this function cannot read is named in ``not_checkable_ids`` and is
    never counted as a pass.
    """
    findings: list[_Finding] = []
    not_checkable: list[str] = []
    checkable_count = 0

    for decision in decisions:
        decision_id = str(decision['id'])
        check = decision.get('check')
        kind = check.get('kind') if isinstance(check, dict) else None
        raw_path = check.get('path') if isinstance(check, dict) else None
        raw_value = check.get('value') if isinstance(check, dict) else None

        if not isinstance(kind, str) or kind not in CHECKABLE_KINDS:
            not_checkable.append(decision_id)
            continue
        if not isinstance(raw_path, str) or not raw_path.strip():
            not_checkable.append(decision_id)
            continue
        if kind in LINE_KINDS and (not isinstance(raw_value, str) or not raw_value):
            not_checkable.append(decision_id)
            continue

        checkable_count += 1
        path = raw_path
        change = changes.get(path)
        if change is None:
            # The diff does not touch the decided path: nothing was reversed.
            continue

        if kind == KIND_PATH_PRESERVED:
            if change.deleted:
                findings.append(_Finding(decision_id, path, f'deleted the preserved path {path}'))
            continue

        value = str(raw_value)
        if kind == KIND_LINE_PRESERVED:
            if any(value in line for line in change.removed):
                findings.append(_Finding(decision_id, path, f'removed a preserved line from {path}: {value!r}'))
        elif any(value in line for line in change.added):
            findings.append(_Finding(decision_id, path, f'added a forbidden line to {path}: {value!r}'))

    return findings, not_checkable, checkable_count


def _emit_error(error: str, detail: str) -> int:
    """Report an unreadable input without a misleading empty verdict."""
    print(serialize_toon({'status': 'error', 'error': error, 'detail': detail}))
    return 1


def cmd_check(args: argparse.Namespace) -> int:
    """Run the reversal check and emit its verdict."""
    try:
        decisions = _load_decisions(Path(args.decisions))
    except _DecisionsError as exc:
        return _emit_error(exc.code, exc.detail)

    try:
        diff_text = Path(args.diff).read_text(encoding='utf-8')
    except OSError as exc:
        return _emit_error(ERROR_DIFF_UNREADABLE, f'the diff file could not be read: {exc}')

    try:
        changes = _parse_diff(diff_text)
    except _DiffShapeError as exc:
        return _emit_error(ERROR_DIFF_RENAME_SHAPE, str(exc))
    findings, not_checkable, checkable_count = _evaluate(decisions, changes)

    print(
        serialize_toon(
            {
                'status': 'success',
                'decisions_count': len(decisions),
                'checkable_count': checkable_count,
                'not_checkable': not_checkable,
                'reversal_count': len(findings),
                'findings': [finding.fields() for finding in findings],
            }
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(
        description='Approved-decision reversal check.',
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest='command', required=True)

    check_parser = subparsers.add_parser(
        'check', help='Flag a diff that reverses an approved decision', allow_abbrev=False
    )
    check_parser.add_argument('--decisions', required=True, help='Path to the approved-decisions JSON document')
    check_parser.add_argument('--diff', required=True, help='Path to a unified diff')
    check_parser.set_defaults(func=cmd_check)

    args = parser.parse_args(argv)
    rc: int = args.func(args)
    return rc


if __name__ == '__main__':
    sys.exit(main())
