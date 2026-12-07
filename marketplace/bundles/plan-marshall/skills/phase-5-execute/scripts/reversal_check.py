#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Approved-decision reversal check for phase-5-execute.

Flags a task diff that undoes an operator-approved outline decision, and reports
a decision whose recorded form this check cannot read as ``not_checkable``
rather than passing it.

Usage:
    python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check check \
        --decisions <json> --diff <file>

Subcommands:
    check  Compare a unified diff against a list of approved decisions.

Exit contract: a comparison that ran prints ``status: success``; an input the
check cannot read prints ``status: error`` and exits 0 (the canonical
operation-failure path — read ``status``, never the exit code).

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

``id`` names the decision and is required, unique and free of control
characters. ``check`` is optional: a decision recorded in prose only carries no
``check`` (or a form this check cannot read), and is reported in
``not_checkable`` — never counted as a pass.

A ``check`` names one of three readable forms:

``line_preserved``
    The decision preserves the content of ``path``. A diff that removes a line
    containing ``value`` from ``path`` — and does not re-add it — reverses it.
    When the marker is removed AND re-added, the diff alone cannot tell an
    edited line from a decoy, so the decision is ``not_checkable``.
``line_absent``
    The decision keeps ``value`` out of ``path``. A diff that adds a line
    containing ``value`` to ``path`` reverses it.
``path_preserved``
    The decision keeps ``path`` in the tree. A diff that deletes ``path``
    reverses it.

``path`` is the repository-relative path exactly as Git writes it (a leading
``./`` is normalized away) and, for the two line kinds, ``value`` is required
beside ``kind``. A multiline ``value`` cannot be matched against a line and is
``not_checkable``. A line check on a path whose diff is binary is
``not_checkable``: a binary change carries no lines the check can compare. A
``check`` that does not carry a readable kind and its fields is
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

Git's C-quoted path form in diff headers is decoded, and a binary or deleted
empty file — which carries no ``---`` / ``+++`` header — is recorded from its
``diff --git`` header so a ``path_preserved`` decision still sees the deletion.
A non-empty diff with no ``diff --git`` block, an ambiguous header, a truncated
block, and a rename-shaped diff are refused rather than read as clean.

The check reports and never reverts anything itself.
"""

from __future__ import annotations

import argparse
import json
import re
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
ERROR_DIFF_UNRECOGNIZED = 'diff_unrecognized'
ERROR_DIFF_RENAME_SHAPE = 'diff_rename_shape'

# The alternatives are disjoint ([^"\\] excludes the backslash that \\. needs),
# so the expression cannot backtrack exponentially on a long header.
_QUOTED_PAIR = re.compile(r'^"((?:[^"\\]|\\.)*)" "((?:[^"\\]|\\.)*)"$')
_SIMPLE_ESCAPES = {
    'n': 0x0A,
    't': 0x09,
    'r': 0x0D,
    '"': 0x22,
    '\\': 0x5C,
    'a': 0x07,
    'b': 0x08,
    'f': 0x0C,
    'v': 0x0B,
}


@dataclass
class _FileChange:
    """The added and removed lines of one path in a unified diff."""

    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    deleted: bool = False
    binary: bool = False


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
    """The diff carries a shape this check cannot read, with its error code."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


def _has_control(value: str) -> bool:
    """Return True when ``value`` carries a C0 control character or DEL."""
    return any(ord(char) < 0x20 or ord(char) == 0x7F for char in value)


def _decode_c_quoted(inner: str) -> str:
    """Decode Git's C-quoted path body into its UTF-8 path.

    Git emits a non-ASCII or special path as a double-quoted string whose bytes
    it cannot print are octal escapes (``\\303\\251`` for ``é``). Literal
    characters are their UTF-8 bytes, so the whole buffer is decoded as UTF-8
    once every escape has been turned back into a byte.
    """
    buf = bytearray()
    index = 0
    while index < len(inner):
        char = inner[index]
        if char != '\\':
            buf.extend(char.encode('utf-8'))
            index += 1
            continue
        index += 1
        if index >= len(inner):
            buf.append(0x5C)
            break
        escape = inner[index]
        index += 1
        if escape in _SIMPLE_ESCAPES:
            buf.append(_SIMPLE_ESCAPES[escape])
        elif escape in '01234567':
            digits = escape
            while index < len(inner) and len(digits) < 3 and inner[index] in '01234567':
                digits += inner[index]
                index += 1
            buf.append(int(digits, 8) & 0xFF)
        else:
            buf.extend(escape.encode('utf-8'))
    return buf.decode('utf-8', 'surrogateescape')


def _strip_diff_prefix(path: str) -> str:
    """Drop the ``a/`` or ``b/`` side prefix Git writes in a diff header."""
    return path[2:] if path.startswith(('a/', 'b/')) else path


def _header_path(value: str) -> str:
    """Return the repository-relative path named by a ``---`` / ``+++`` value."""
    value = value.strip()
    if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
        return _strip_diff_prefix(_decode_c_quoted(value[1:-1]))
    return _strip_diff_prefix(value)


def _diff_git_path(line: str) -> str | None:
    """Return the new-side path from a ``diff --git a/X b/X`` header, or None.

    Both sides are the same path under ``--no-renames``. A header whose sides
    are C-quoted is parsed as a quoted pair; otherwise the split is the `` b/``
    at which the two sides name the SAME path, so a path that itself contains
    `` b/`` is not mistaken for the separator. ``None`` means no such split
    exists (an ambiguous non-``--no-renames`` header).
    """
    rest = line[len('diff --git ') :]
    quoted = _QUOTED_PAIR.match(rest)
    if quoted:
        return _strip_diff_prefix(_decode_c_quoted(quoted.group(2)))
    start = 0
    while True:
        separator = rest.find(' b/', start)
        if separator == -1:
            return None
        left = rest[:separator]
        right = rest[separator + 3 :]
        if left.startswith('a/') and left[2:] == right:
            return right
        start = separator + 1


def _parse_diff(text: str) -> dict[str, _FileChange]:
    """Parse a unified diff into the changed lines of each path.

    A path's block begins at a ``diff --git`` header, which also supplies the
    path for a binary change or a deleted empty file that carries no ``---`` /
    ``+++`` header. Before its first ``@@`` hunk header, the block's ``---`` /
    ``+++`` lines name the old and new paths and a ``+++ /dev/null`` marks the
    path deleted; a ``Binary files`` line marks the block binary. Inside a hunk,
    a line is content: its leading ``+`` or ``-`` is the change marker, and a
    removed line whose text itself begins with ``-- `` renders as ``--- ...``
    without being a file header. The ``in_hunk`` flag keeps the two apart.

    Header paths are decoded from Git's C-quoting. Hunk headers, index lines and
    context lines carry no reversal evidence.

    Raises:
        _DiffShapeError: when the block is a rename (``rename from`` /
            ``rename to``), when a non-empty diff carries no ``diff --git``
            header at all, when a header cannot be split unambiguously, or when
            a block is truncated before any metadata or hunk.
    """
    changes: dict[str, _FileChange] = {}
    current: _FileChange | None = None
    in_hunk = False
    saw_header = False
    block_open = False
    block_content = False

    def _close_block() -> None:
        if block_open and not block_content:
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'a diff block carries only its header and no metadata or hunk; the diff is truncated',
            )

    for raw in text.splitlines():
        if raw.startswith('diff --git '):
            _close_block()
            saw_header = True
            block_open = True
            block_content = False
            in_hunk = False
            path = _diff_git_path(raw)
            current = changes.setdefault(path, _FileChange()) if path is not None else None
            continue
        if block_open:
            block_content = True
        if not in_hunk:
            if raw.startswith('rename from ') or raw.startswith('rename to '):
                raise _DiffShapeError(
                    ERROR_DIFF_RENAME_SHAPE,
                    'the diff carries a rename; produce it with --no-renames so the rename shows as a delete plus an add',
                )
            if raw.startswith('Binary files '):
                if current is not None:
                    current.binary = True
                    if raw.rstrip().endswith(' and /dev/null differ'):
                        current.deleted = True
                continue
            if raw.startswith('deleted file mode'):
                if current is not None:
                    current.deleted = True
                continue
            if raw.startswith('--- '):
                old = raw[4:].strip()
                if old != '/dev/null':
                    current = changes.setdefault(_header_path(old), _FileChange())
                continue
            if raw.startswith('+++ '):
                target = raw[4:].strip()
                if target == '/dev/null':
                    if current is not None:
                        current.deleted = True
                else:
                    current = changes.setdefault(_header_path(target), _FileChange())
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

    _close_block()
    if text.strip() and not saw_header:
        raise _DiffShapeError(
            ERROR_DIFF_UNRECOGNIZED,
            'the diff carries no diff --git header, so no change could be read; produce it with git diff',
        )
    return changes


def _load_decisions(path: Path) -> list[dict[str, Any]]:
    """Read and validate the decisions document.

    Returns the decision records. Raises ``_DecisionsError`` for a document that
    is not a JSON object carrying a ``decisions`` list of objects with a unique,
    non-empty, control-character-free string ``id``. The *container* must be
    valid; a single decision's ``check`` may still be prose or unreadable, and
    that decision is reported ``not_checkable`` rather than failing the run.
    """
    try:
        text = path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as exc:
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
    seen: set[str] = set()
    for index, decision in enumerate(decisions):
        if not isinstance(decision, dict):
            raise _DecisionsError(ERROR_DECISIONS_INVALID, f'decisions[{index}] is not an object')
        decision_id = decision.get('id')
        if not isinstance(decision_id, str) or not decision_id.strip():
            raise _DecisionsError(ERROR_DECISIONS_INVALID, f'decisions[{index}] has no non-empty string "id"')
        if _has_control(decision_id):
            raise _DecisionsError(ERROR_DECISIONS_INVALID, f'decisions[{index}] id carries a control character')
        if decision_id in seen:
            raise _DecisionsError(ERROR_DECISIONS_INVALID, f'decisions[{index}] repeats id {decision_id!r}')
        seen.add(decision_id)
    return decisions


def _evaluate(
    decisions: list[dict[str, Any]], changes: dict[str, _FileChange]
) -> tuple[list[_Finding], list[str], int]:
    """Compare decisions against the diff.

    Returns ``(findings, not_checkable_ids, checkable_count)``. A decision whose
    ``check`` this function cannot read — or whose diff the check cannot read
    (a binary change under a line kind, an ambiguous remove-and-re-add) — is
    named in ``not_checkable_ids`` and is never counted as a pass.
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
        if not isinstance(raw_path, str) or not raw_path.strip() or _has_control(raw_path):
            not_checkable.append(decision_id)
            continue
        if kind in LINE_KINDS and (not isinstance(raw_value, str) or not raw_value or _has_control(raw_value)):
            # A value spanning lines, or carrying a control character, can never
            # match a single diff line.
            not_checkable.append(decision_id)
            continue

        path = raw_path[2:] if raw_path.startswith('./') else raw_path
        value = str(raw_value) if kind in LINE_KINDS else ''
        change = changes.get(path)
        if change is None:
            # The diff does not touch the decided path: nothing was reversed.
            checkable_count += 1
            continue

        if kind == KIND_PATH_PRESERVED:
            checkable_count += 1
            if change.deleted:
                findings.append(_Finding(decision_id, path, f'deleted the preserved path {path}'))
            continue

        if change.binary:
            # A binary change has no lines to compare; a line decision over it
            # is unreadable, not a pass.
            not_checkable.append(decision_id)
            continue

        if kind == KIND_LINE_PRESERVED:
            removed_match = any(value in line for line in change.removed)
            readded_match = any(value in line for line in change.added)
            if removed_match and readded_match:
                # The marker left and came back: an edit and a decoy look the
                # same in a diff, so the check cannot tell — never a pass.
                not_checkable.append(decision_id)
                continue
            checkable_count += 1
            if removed_match:
                findings.append(_Finding(decision_id, path, f'removed a preserved line from {path}: {value!r}'))
        else:
            checkable_count += 1
            if any(value in line for line in change.added):
                findings.append(_Finding(decision_id, path, f'added a forbidden line to {path}: {value!r}'))

    return findings, not_checkable, checkable_count


def _emit_error(error: str, detail: str) -> int:
    """Report an unreadable input; the caller branches on ``status``, not the exit code."""
    print(serialize_toon({'status': 'error', 'error': error, 'detail': detail}))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    """Run the reversal check and emit its verdict."""
    try:
        decisions = _load_decisions(Path(args.decisions))
    except _DecisionsError as exc:
        return _emit_error(exc.code, exc.detail)

    try:
        diff_text = Path(args.diff).read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as exc:
        return _emit_error(ERROR_DIFF_UNREADABLE, f'the diff file could not be read: {exc}')

    try:
        changes = _parse_diff(diff_text)
    except _DiffShapeError as exc:
        return _emit_error(exc.code, exc.detail)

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
