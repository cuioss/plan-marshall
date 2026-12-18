#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Approved-decision reversal check for phase-5-execute.

Flags a task diff that undoes an operator-approved outline decision, and reports
a decision whose recorded form this check cannot read as ``not_checkable``
rather than passing it.

Usage:
    python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check check \
        --decisions <json> --diff <file> [--base-ref <sha>] [--repo-root <dir>] \
        [--confirmed-reading IDS] [--verdict-out PATH]
    python3 .plan/execute-script.py plan-marshall:phase-5-execute:reversal_check diff \
        --base-ref <sha> [--repo-root <dir>] --output <file>

Subcommands:
    check  Compare a unified diff against a list of approved decisions.
    diff   Write the pinned-flag worktree diff against the task baseline.

Exit contract: a comparison that ran prints ``status: success``; an input the
check cannot read prints ``status: error`` and exits 0 (the canonical
operation-failure path — read ``status``, never the exit code). The ``diff``
producer exits non-zero on failure and writes no output file, so a caller
checks its exit status before running ``check``.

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

``id`` names the decision and is required, unique, free of control characters,
commas and leading/trailing whitespace — every accepted id is therefore
nameable in the comma-separated, trimmed ``--confirmed-reading`` input. ``check``
is optional: a decision recorded in prose only carries no ``check`` (or a form
this check cannot read), and is reported in ``not_checkable`` — never counted
as a pass.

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
    reverses it. A ``path`` naming a directory at the base (a trailing slash is
    normalized away) is decided from the WHOLE directory the base tree holds
    under it, read with ``git ls-tree`` from ``--base-ref`` in ``--repo-root``:
    deleting every file the directory holds at the base reverses the decision
    (including a directory replaced by a file of the same name), deleting some
    of them is touched-not-reversed, and a diff that changes nothing under it
    leaves it untouched. When no base read is available — no ``--base-ref``, a
    revision that is not a well-formed object id, or a ``git ls-tree`` that
    fails — a directory decision whose remaining files cannot be known from the
    diff is ``not_checkable``, never a pass.

``path`` is the repository-relative path exactly as Git writes it (a leading
``./`` and a trailing ``/`` are normalized away); a spelling that normalizes to
no key (``.``, a leading ``/``, a doubled ``/`` or a ``.``/``..`` segment) is
``not_checkable`` and is never read as untouched. For the two line kinds, ``value`` is required beside
``kind``. A multiline ``value`` cannot be matched against a line and is
``not_checkable``. A line kind whose ``path`` matches no changed file but has
changed files under it (``path/``) is ``not_checkable``: a directory has no
lines of its own. A ``path`` matching a changed file is that file whatever other
paths share its prefix; a path the diff does not touch is untouched, which is
also how an untouched directory path is reported. A line check on a path whose
diff is binary is ``not_checkable``: a binary change carries no lines the check
can compare. A ``check`` that does not carry a readable kind and its fields is
``not_checkable``, never a pass.

The diff
--------
``--diff`` names a unified diff of the TASK's changes, including its uncommitted
working-tree edits — a leaf's edits are not committed until the deliverable's
chain-tail. Its one producer is the ``diff`` subcommand, which runs
``git diff`` with the pinned flag tuple owned by ``worktree_digest._DIFF_FLAGS``
so the documented recipe cannot drift from the flags the check compares
against: it produces the diff against the task's recorded baseline without
rename or copy detection, so a rename or copy shows as a delete plus an add,
with the path prefixes pinned so a local ``diff.mnemonicPrefix`` or
``diff.noprefix`` cannot change the header shape, and with color off so
``color.ui=always`` cannot change the line shape. Its documented invocation is
in ``../standards/workflow.md`` § "Reversal Check". A single-operand diff omits
untracked files; stage each new path with ``git add -N -- {path}`` first.
``--full-index`` makes every index side a full object name, which is what lets a
created or deleted empty file be identified exactly; ``--submodule=short`` keeps
a deleted submodule a normal block.

When writing a verdict record (``--verdict-out``), the check also refuses, as
``diff_worktree_mismatch``, a supplied diff that is not the live pinned-flag
worktree diff against ``--base-ref`` (an empty or stale diff); either way it
refuses, as ``diff_incomplete``, a diff that omits an untracked path the tree
carries. The bare check (no ``--verdict-out``) emits no verdict record. Git's C-quoted path form in diff headers is decoded, and a binary or deleted
empty file — which carries no ``---`` / ``+++`` header — is recorded from its
``diff --git`` header so a ``path_preserved`` decision still sees the deletion.
The check refuses, rather than reading as clean, a non-empty diff with no
``diff --git`` block, a ``diff --git`` header it cannot split into one path (a
``c/`` / ``w/`` mnemonic prefix, ``diff.noprefix``, or any other prefix the
check does not strip), a rename-shaped diff, a copy-shaped diff, a block whose
``---`` / ``+++`` paths disagree with its ``diff --git`` path, a block truncated
before any hunk, a created or deleted file that carries neither a hunk nor the
empty blob's index, a block whose index names different content but carries no
hunk, half of a mode change, a malformed hunk header, a hunk that declares zero
lines on both sides, a hunk whose lines do not match its declared counts (too few
or too many, or a second hunk starting before the first completes), a hunk that
starts without both file headers, an incomplete ``Binary files`` marker, and a
hunk line that is neither context, added, removed nor the exact no-newline
marker. A non-empty diff that does not end with a newline is truncated. A diff
is split on newlines only: a trailing ``\r`` of a CRLF pair is dropped, but a
content line carrying any other line separator (``\x0b``, ``\x0c``,
``\x1c``-``\x1e``, ``\x85``, U+2028, U+2029 or a lone ``\r``) is refused, because
a lenient splitter would fragment it and a fragment could open a phantom block.

The check reports and never reverts anything itself.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from decision_check import (
    KIND_LINE_PRESERVED,
    KIND_PATH_PRESERVED,
    LINE_KINDS,
    VERDICT_CLEAN,
    VERDICT_NONE,
    VERDICT_NOT_CHECKABLE,
    VERDICT_RECORD_SCHEMA,
    VERDICT_REVERSAL,
    build_verdict_record,
    check_problem,
    has_control,
    normalize_path,
)
from toon_parser import serialize_toon
from worktree_digest import _DIFF_FLAGS, worktree_state_digest

ERROR_DECISIONS_UNREADABLE = 'decisions_unreadable'
ERROR_DECISIONS_INVALID = 'decisions_invalid'
ERROR_DIFF_UNREADABLE = 'diff_unreadable'
ERROR_DIFF_UNRECOGNIZED = 'diff_unrecognized'
ERROR_DIFF_RENAME_SHAPE = 'diff_rename_shape'
ERROR_DIFF_WORKTREE_MISMATCH = 'diff_worktree_mismatch'
ERROR_DIFF_INCOMPLETE = 'diff_incomplete'
ERROR_DIFF_BASE_INVALID = 'diff_base_invalid'
ERROR_DIFF_PRODUCER_FAILED = 'diff_producer_failed'
ERROR_CONFIRMED_READING_INVALID = 'confirmed_reading_invalid'

# The alternatives are disjoint ([^"\\] excludes the backslash that \\. needs),
# so the expression cannot backtrack exponentially on a long header.
_QUOTED_PAIR = re.compile(r'^"((?:[^"\\]|\\.)*)" "((?:[^"\\]|\\.)*)"$')
_HUNK_HEADER = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@')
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
    created: bool = False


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


def _file_header_value(raw: str) -> str:
    """Return a ``---`` / ``+++`` value with only Git's trailing tab removed.

    Git separates the path from any trailing metadata with one tab; the path
    itself is preserved verbatim, so a path whose final character is a space is
    not confused with a different path.
    """
    value = raw[4:]
    return value[:-1] if value.endswith('\t') else value


def _header_path(value: str) -> str:
    """Return the repository-relative path named by a ``---`` / ``+++`` value."""
    if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
        return _strip_diff_prefix(_decode_c_quoted(value[1:-1]))
    return _strip_diff_prefix(value)


def _diff_git_path(line: str) -> str | None:
    """Return the new-side path from a ``diff --git a/X b/X`` header, or None.

    Both sides are the same path under ``--no-renames``. A header whose sides are
    C-quoted is parsed as a quoted pair and must name the same path under the
    ``a/`` and ``b/`` prefixes; otherwise the split is the `` b/`` at which the
    two sides name the SAME path, so a path that itself contains `` b/`` is not
    mistaken for the separator. ``None`` means no such split exists (a mnemonic
    prefix, ``diff.noprefix``, or an ambiguous non-``--no-renames`` header).
    """
    rest = line[len('diff --git ') :]
    quoted = _QUOTED_PAIR.match(rest)
    if quoted:
        old_side = _decode_c_quoted(quoted.group(1))
        new_side = _decode_c_quoted(quoted.group(2))
        if old_side.startswith('a/') and new_side.startswith('b/') and old_side[2:] == new_side[2:]:
            return new_side[2:]
        return None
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


# The separators str.splitlines honours beyond a newline. A diff is newline
# delimited, so a line carrying one of these is a shape the parser cannot trust:
# a lenient splitter would fragment it, and a fragment could open a phantom block.
_SEPARATORS = ('\x0b', '\x0c', '\x1c', '\x1d', '\x1e', '\x85', '\u2028', '\u2029')

_NO_NEWLINE_MARKER = '\\ No newline at end of file'

# The empty blob's object name, per hash algorithm the project's Git may use.
_EMPTY_BLOBS = (
    'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    '473a0f4c3be8a93681a267e3b1e9a7dcda1185436fe141f7749120a303721813',
)


def _index_hashes(index_line: str | None) -> tuple[str, str] | None:
    """Return the two object names an ``index`` line carries, or None."""
    if index_line is None:
        return None
    parts = index_line[len('index ') :].split()
    sides = parts[0].split('..') if parts else []
    if len(sides) != 2 or not all(sides):
        return None
    return sides[0], sides[1]


def _is_null_hash(value: str) -> bool:
    """Return True when an index side is the all-zero object name."""
    return bool(value) and all(character == '0' for character in value)


def _names_empty_blob(index_line: str | None) -> bool:
    """Return True when an ``index`` line names the empty blob exactly on one side.

    The documented recipe carries ``--full-index``, so the sides are full object
    names; an abbreviated side is not compared by prefix, because a short
    abbreviation can prefix the other hash algorithm's empty-blob name.
    """
    hashes = _index_hashes(index_line)
    if hashes is None:
        return False
    return any(side in _EMPTY_BLOBS for side in hashes)


def _diff_lines(text: str) -> list[str]:
    """Split a diff on newlines only, and refuse a line carrying another separator.

    A CRLF pair is one line ending, so its trailing ``\\r`` is dropped; a ``\\r``
    on a line the text did not terminate with a newline is a lone separator and
    is refused. Any other separator ``str.splitlines`` honours (``\\x0b``,
    ``\\x0c``, ``\\x1c``-``\\x1e``, ``\\x85``, U+2028, U+2029) is refused too: a
    lenient splitter would fragment that line, and a fragment could open a
    phantom block.
    """
    ends_with_newline = text.endswith('\n')
    lines = text.split('\n')
    if ends_with_newline and lines and lines[-1] == '':
        lines.pop()
    stripped = [
        line[:-1] if line.endswith('\r') and (index < len(lines) - 1 or ends_with_newline) else line
        for index, line in enumerate(lines)
    ]
    for line in stripped:
        if '\r' in line or any(separator in line for separator in _SEPARATORS):
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'a diff line carries a line separator other than a newline, so a content line could '
                'fragment into a phantom block; the diff cannot be read',
            )
    if text and not ends_with_newline:
        # A non-empty patch is newline-terminated; an unterminated last line is a
        # cut-off record, and the hunk counts alone cannot detect it.
        raise _DiffShapeError(
            ERROR_DIFF_UNRECOGNIZED,
            'the diff does not end with a newline, so its last line may be cut off; the diff is truncated',
        )
    return stripped


def _hunk_counts(line: str) -> tuple[int, int]:
    """Return the old- and new-side line counts an ``@@`` header declares."""
    match = _HUNK_HEADER.match(line)
    if match is None:
        raise _DiffShapeError(
            ERROR_DIFF_UNRECOGNIZED,
            'a hunk header does not name its two line ranges; the diff cannot be read',
        )
    try:
        old_count = int(match.group(2)) if match.group(2) is not None else 1
        new_count = int(match.group(4)) if match.group(4) is not None else 1
    except ValueError as exc:
        # int() refuses a count beyond the interpreter's digit limit; that is an
        # unreadable header, not a traceback.
        raise _DiffShapeError(
            ERROR_DIFF_UNRECOGNIZED,
            'a hunk header carries a line count the check cannot read; the diff cannot be read',
        ) from exc
    if old_count == 0 and new_count == 0:
        raise _DiffShapeError(
            ERROR_DIFF_UNRECOGNIZED,
            'a hunk header declares zero lines on both sides, so it can carry no change; the diff cannot be read',
        )
    return old_count, new_count


def _parse_diff(text: str) -> dict[str, _FileChange]:
    """Parse a unified diff into the changed lines of each path.

    A path's block begins at a ``diff --git`` header, which also supplies the
    path for a binary change or a deleted empty file that carries no ``---`` /
    ``+++`` header. Before its first ``@@`` hunk header, the block's ``---`` /
    ``+++`` lines name the old and new paths and a ``+++ /dev/null`` marks the
    path deleted; a ``Binary files`` line marks the block binary. Inside a hunk,
    a line is content: its leading ``+`` or ``-`` is the change marker, and a
    removed line whose text itself begins with ``-- `` renders as ``--- ...``
    without being a file header. The parsed hunk state keeps the two apart, and
    each hunk's declared line counts are consumed as its lines are read.

    Header paths are decoded from Git's C-quoting, and a block's ``---`` / ``+++``
    paths must agree with its ``diff --git`` path. Hunk headers, index lines and
    context lines carry no reversal evidence. The text is split on newlines
    only, so no other line separator can fragment a content line into a phantom
    block.

    Raises:
        _DiffShapeError: when the block is a rename (``rename from`` /
            ``rename to``) or a copy (``copy from`` / ``copy to``), when a
            non-empty diff carries no ``diff --git`` header at all, when a
            ``diff --git`` header cannot be split into one path, when a block's
            file headers name a different path than its ``diff --git`` header,
            when a block carries file headers but no hunk, when a block is
            truncated before any hunk, when a created or deleted file carries
            neither a hunk nor the empty-blob index, when a block's index names
            different content but no hunk follows, when only one half of a
            mode change is present, when a hunk header does not name its two
            line ranges, when a hunk header declares zero lines on both sides,
            when a second hunk starts before the first one's declared counts are
            consumed, when a hunk starts without both of its file headers, when
            an incomplete ``Binary files`` marker appears, when a hunk line is
            neither context, added, removed nor the exact no-newline marker,
            when a hunk carries more lines than it declares, when a hunk is
            still short of its declared counts when its block ends, and when a
            non-empty diff does not end with a newline.
    """
    changes: dict[str, _FileChange] = {}
    current: _FileChange | None = None
    saw_header = False
    block_open = False
    block_marker = False
    block_has_hunk = False
    block_has_file_header = False
    old_header_seen = False
    new_header_seen = False
    block_path: str | None = None
    block_index_line: str | None = None
    block_creation_marker = False
    block_binary = False
    mode_old_seen = False
    mode_new_seen = False
    header_unreadable = False
    hunk_open = False
    remaining_old = 0
    remaining_new = 0

    def _close_hunk() -> None:
        if hunk_open and (remaining_old or remaining_new):
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'a diff hunk declares more lines than it carries; the diff is truncated',
            )

    def _close_block() -> None:
        if not block_open:
            return
        _close_hunk()
        if header_unreadable:
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'a diff --git header cannot be split into one a/ b/ path; '
                'produce it with --no-renames --src-prefix=a/ --dst-prefix=b/',
            )
        if block_has_file_header and not block_has_hunk:
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'a diff block carries file headers but no hunk; the diff is truncated',
            )
        if mode_old_seen != mode_new_seen:
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'a mode change is missing one of its two halves; the diff is truncated',
            )
        if (
            block_creation_marker
            and not block_binary
            and not block_has_hunk
            and not block_has_file_header
            and not _names_empty_blob(block_index_line)
        ):
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'a created or deleted file carries no hunk and its index does not name the empty blob; '
                'the diff is truncated',
            )
        if not block_binary and not block_has_hunk:
            hashes = _index_hashes(block_index_line)
            if hashes is not None and not any(_is_null_hash(side) for side in hashes) and hashes[0] != hashes[1]:
                raise _DiffShapeError(
                    ERROR_DIFF_UNRECOGNIZED,
                    'a diff block carries an index for different content but no hunk; the diff is truncated',
                )
        if not block_has_hunk and not block_marker:
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'a diff block carries no hunk and no marker that stands in for one '
                '(a binary change, a mode change, a created or deleted file); the diff is truncated',
            )

    for raw in _diff_lines(text):
        if raw.startswith('diff --git '):
            _close_block()
            saw_header = True
            block_open = True
            block_marker = False
            block_has_hunk = False
            block_has_file_header = False
            old_header_seen = False
            new_header_seen = False
            block_index_line = None
            block_creation_marker = False
            block_binary = False
            mode_old_seen = False
            mode_new_seen = False
            header_unreadable = False
            hunk_open = False
            path = _diff_git_path(raw)
            block_path = path
            if path is None:
                # Defer the refusal to the block's close, so a rename or copy
                # block is still reported with its own, more specific refusal.
                header_unreadable = True
                current = None
            else:
                current = changes.setdefault(path, _FileChange())
            continue
        if not block_open:
            continue
        if hunk_open:
            if raw == '':
                # diff.suppressBlankEmpty writes an empty context line as ''.
                # A blank line after a complete hunk (an editor-added final
                # blank, a concatenated patch) is tolerated, not metered; while
                # a hunk is still incomplete it is a context line and obeys the
                # same bounds as the space-prefixed form.
                if remaining_old and remaining_new:
                    remaining_old -= 1
                    remaining_new -= 1
                elif remaining_old or remaining_new:
                    raise _DiffShapeError(
                        ERROR_DIFF_UNRECOGNIZED,
                        'a diff hunk carries more context lines than its header declares; the diff is malformed',
                    )
                continue
            if raw.startswith('@@'):
                if remaining_old or remaining_new:
                    raise _DiffShapeError(
                        ERROR_DIFF_UNRECOGNIZED,
                        'a diff hunk starts a new hunk before the previous one is complete; the diff is truncated',
                    )
                remaining_old, remaining_new = _hunk_counts(raw)
                continue
            if raw == _NO_NEWLINE_MARKER:
                # Genuine marker: not a content line, not a malformed line.
                continue
            if raw.startswith('\\'):
                raise _DiffShapeError(
                    ERROR_DIFF_UNRECOGNIZED,
                    'a diff hunk carries a backslash line that is not the no-newline marker; the diff cannot be read',
                )
            if raw.startswith('+'):
                if remaining_new == 0:
                    raise _DiffShapeError(
                        ERROR_DIFF_UNRECOGNIZED,
                        'a diff hunk carries more added lines than its header declares; the diff is malformed',
                    )
                remaining_new -= 1
                if current is not None:
                    current.added.append(raw[1:])
                continue
            if raw.startswith('-'):
                if remaining_old == 0:
                    raise _DiffShapeError(
                        ERROR_DIFF_UNRECOGNIZED,
                        'a diff hunk carries more removed lines than its header declares; the diff is malformed',
                    )
                remaining_old -= 1
                if current is not None:
                    current.removed.append(raw[1:])
                continue
            if raw.startswith(' '):
                if remaining_old == 0 or remaining_new == 0:
                    raise _DiffShapeError(
                        ERROR_DIFF_UNRECOGNIZED,
                        'a diff hunk carries more context lines than its header declares; the diff is malformed',
                    )
                remaining_old -= 1
                remaining_new -= 1
                continue
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'a diff hunk carries a line that is not a context, added, removed or no-newline line',
            )
        if raw.startswith('rename from ') or raw.startswith('rename to '):
            raise _DiffShapeError(
                ERROR_DIFF_RENAME_SHAPE,
                'the diff carries a rename; produce it with --no-renames so the rename shows as a delete plus an add',
            )
        if raw.startswith('copy from ') or raw.startswith('copy to '):
            raise _DiffShapeError(
                ERROR_DIFF_UNRECOGNIZED,
                'the diff carries a copy; produce it without -C/--find-copies so the copy shows as an add',
            )
        if raw.startswith('Binary files '):
            if raw.rstrip().endswith(' differ'):
                block_marker = True
                block_binary = True
                if current is not None:
                    current.binary = True
                    if raw.rstrip().endswith(' and /dev/null differ'):
                        current.deleted = True
            continue
        if raw.startswith('deleted file mode'):
            block_marker = True
            block_creation_marker = True
            if current is not None:
                current.deleted = True
            continue
        if raw.startswith('new file mode'):
            block_marker = True
            block_creation_marker = True
            if current is not None:
                current.deleted = False
                current.created = True
            continue
        if raw.startswith('old mode '):
            block_marker = True
            mode_old_seen = True
            continue
        if raw.startswith('new mode '):
            block_marker = True
            mode_new_seen = True
            continue
        if raw.startswith('index '):
            block_index_line = raw
            continue
        if raw.startswith('--- '):
            block_has_file_header = True
            old_header_seen = True
            old = _file_header_value(raw)
            if old == '/dev/null':
                if current is not None:
                    current.created = True
            else:
                old_path = _header_path(old)
                if block_path is not None and old_path != block_path:
                    raise _DiffShapeError(
                        ERROR_DIFF_UNRECOGNIZED,
                        "a diff block's file-header path does not match its diff --git path; the diff cannot be read",
                    )
                current = changes.setdefault(old_path, _FileChange())
            continue
        if raw.startswith('+++ '):
            block_has_file_header = True
            new_header_seen = True
            target = _file_header_value(raw)
            if target == '/dev/null':
                if current is not None:
                    current.deleted = True
            else:
                new_path = _header_path(target)
                if block_path is not None and new_path != block_path:
                    raise _DiffShapeError(
                        ERROR_DIFF_UNRECOGNIZED,
                        "a diff block's file-header path does not match its diff --git path; the diff cannot be read",
                    )
                current = changes.setdefault(new_path, _FileChange())
            continue
        if raw.startswith('@@'):
            if block_has_file_header and not (old_header_seen and new_header_seen):
                raise _DiffShapeError(
                    ERROR_DIFF_UNRECOGNIZED,
                    'a diff block starts a hunk without both of its file headers; the diff is truncated',
                )
            hunk_open = True
            block_has_hunk = True
            remaining_old, remaining_new = _hunk_counts(raw)
            continue

    _close_block()
    if text.strip() and not saw_header:
        raise _DiffShapeError(
            ERROR_DIFF_UNRECOGNIZED,
            'the diff carries no diff --git header, so no change could be read; produce it with git diff',
        )
    return changes


def _load_decisions(path: Path) -> tuple[list[dict[str, Any]], bytes]:
    """Read and validate the decisions document, returning its decisions and raw bytes.

    Returns the decision records and the exact bytes the digest binds. Raises
    ``_DecisionsError`` for a document that is not a JSON object carrying a
    ``decisions`` list of objects with a unique, non-empty, control-character-free
    string ``id``. The *container* must be valid; a single decision's ``check``
    may still be prose or unreadable, and that decision is reported
    ``not_checkable`` rather than failing the run.
    """
    try:
        raw = path.read_bytes()
        text = raw.decode('utf-8')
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
        if has_control(decision_id):
            raise _DecisionsError(ERROR_DECISIONS_INVALID, f'decisions[{index}] id carries a control character')
        if ',' in decision_id or decision_id != decision_id.strip():
            raise _DecisionsError(
                ERROR_DECISIONS_INVALID,
                f'decisions[{index}] id must not carry commas or leading/trailing whitespace',
            )
        if decision_id in seen:
            raise _DecisionsError(ERROR_DECISIONS_INVALID, f'decisions[{index}] repeats id {decision_id!r}')
        seen.add(decision_id)
    return decisions, raw


_OBJECT_ID_RE = re.compile(r'\A[0-9a-fA-F]{7,64}\Z')


class _BaseReadError(Exception):
    """The base tree could not be read, so a directory decision is not checkable."""


@dataclass(frozen=True)
class _BaseTree:
    """The optional base tree a directory ``path_preserved`` decision is read from.

    A diff lists only changed files, so it cannot tell a deleted file of a
    directory that keeps others from a deleted whole directory. When
    ``--base-ref`` names the task baseline, ``git ls-tree`` lists the files the
    directory holds at that base, and a whole-directory decision is made from
    the WHOLE directory. A base that cannot be read leaves a directory decision
    ``not_checkable`` — never a pass.
    """

    root: Path
    base_ref: str | None

    @property
    def configured(self) -> bool:
        return self.base_ref is not None

    def _ls_tree(self, options: tuple[str, ...], path: str) -> list[str]:
        base_ref = self.base_ref or ''
        if not _OBJECT_ID_RE.match(base_ref):
            raise _BaseReadError('the base revision is not a well-formed git object id')
        try:
            completed = subprocess.run(
                [
                    'git',
                    '--literal-pathspecs',
                    '-C',
                    str(self.root),
                    'ls-tree',
                    '--full-tree',
                    *options,
                    '-z',
                    base_ref,
                    '--',
                    path,
                ],
                capture_output=True,
                check=False,
                timeout=30,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise _BaseReadError(f'git ls-tree could not run: {exc}') from exc
        if completed.returncode != 0:
            detail = completed.stderr.decode('utf-8', 'replace').strip()
            raise _BaseReadError(f'git ls-tree failed: {detail or f"exit status {completed.returncode}"}')
        text = completed.stdout.decode('utf-8', 'surrogateescape')
        return [item for item in text.split('\0') if item]

    def entry_type(self, path: str) -> str | None:
        """Return the Git object type (``blob``, ``tree``, …) at ``path``, or ``None``."""
        entries = self._ls_tree((), path)
        if not entries:
            return None
        header = entries[0].split('\t', 1)[0].split()
        return header[1] if len(header) >= 2 else None

    def files_under(self, path: str) -> list[str]:
        """Return every file the directory ``path`` holds at the base revision."""
        return self._ls_tree(('-r', '--name-only'), path)


@dataclass
class _Evaluation:
    """The comparison's consumer-visible outcome.

    ``checkable_count`` keeps its meaning: the decisions whose recorded form the
    check could read, whatever the diff did with them. The two edges the count
    alone cannot show are counted separately: ``untouched_decided_path_count``
    names the decisions whose decided path the diff never touched, and
    ``touched_not_reversed_count`` names the decisions whose decided path the
    diff touched without reversing them. ``verdicts`` carries the per-decision
    verdict and its stated reason.
    """

    findings: list[_Finding] = field(default_factory=list)
    not_checkable: list[str] = field(default_factory=list)
    verdicts: list[dict[str, str]] = field(default_factory=list)
    checkable_count: int = 0
    untouched_decided_path_count: int = 0
    touched_not_reversed_count: int = 0


def _evaluate(
    decisions: list[dict[str, Any]],
    changes: dict[str, _FileChange],
    base: _BaseTree | None = None,
) -> _Evaluation:
    """Compare decisions against the diff.

    A decision whose ``check`` this function cannot read — or whose diff the
    check cannot read (a binary change under a line kind, an ambiguous
    remove-and-re-add, a line kind over a directory path) — is named in
    ``not_checkable`` and is never counted as a pass. A ``path_preserved``
    decision over a directory is decided from the whole directory at the base;
    when the base cannot be read, or the directory's remaining files cannot be
    known from the diff, the decision is ``not_checkable``.
    Every decision is counted in exactly one of ``not_checkable``,
    ``untouched_decided_path_count``, ``touched_not_reversed_count`` or
    ``reversal_count`` (the findings), and ``checkable_count`` is the sum of the
    last three.
    """
    findings: list[_Finding] = []
    not_checkable: list[str] = []
    verdicts: list[dict[str, str]] = []
    checkable_count = 0
    untouched = 0
    touched_not_reversed = 0

    def _not_checkable(decision_id: str, path: str, detail: str) -> None:
        not_checkable.append(decision_id)
        verdicts.append({'decision': decision_id, 'verdict': 'not_checkable', 'path': path, 'detail': detail})

    def _verdict(decision_id: str, path: str, verdict: str, detail: str) -> None:
        verdicts.append({'decision': decision_id, 'verdict': verdict, 'path': path, 'detail': detail})

    def _base_directory(path: str) -> tuple[str | None, list[str] | None, str | None]:
        """Return ``(base_type, base_files, read_error)`` for ``path``."""
        if base is None or not base.configured:
            return None, None, None
        try:
            base_type = base.entry_type(path)
            base_files = base.files_under(path) if base_type == 'tree' else None
        except _BaseReadError as exc:
            return None, None, str(exc)
        return base_type, base_files, None

    for decision in decisions:
        decision_id = str(decision['id'])
        check = decision.get('check')
        problem = check_problem(check)
        if problem is not None or not isinstance(check, dict):
            _not_checkable(decision_id, '', problem or 'a check must be an object carrying kind, path and value')
            continue
        kind = check['kind']
        path = normalize_path(check['path'])
        if path is None:  # pragma: no cover - check_problem refuses this spelling first
            _not_checkable(decision_id, str(check.get('path', '')), 'path does not name a repository-relative key')
            continue
        value = str(check['value']) if kind in LINE_KINDS else ''

        change = changes.get(path)
        sub_keys = sorted(key for key in changes if key.startswith(path + '/'))

        if kind == KIND_PATH_PRESERVED:
            base_type: str | None = None
            base_files: list[str] | None = None
            if change is not None or sub_keys:
                base_type, base_files, base_error = _base_directory(path)
                if base_error is not None:
                    _not_checkable(decision_id, path, f'the base contents of {path} could not be read: {base_error}')
                    continue
            if base_type == 'tree':
                sub_change_keys = sorted(key for key in changes if key == path or key.startswith(path + '/'))
                if not sub_change_keys:
                    checkable_count += 1
                    untouched += 1
                    _verdict(decision_id, path, 'untouched', f'{path} is not changed by the diff')
                    continue
                files = base_files or []
                if files:
                    every_deleted = all(file_path in changes and changes[file_path].deleted for file_path in files)
                else:
                    every_deleted = bool(sub_change_keys) and all(changes[key].deleted for key in sub_change_keys)
                checkable_count += 1
                if every_deleted:
                    if path in changes and not changes[path].deleted:
                        detail = f'replaced the preserved directory {path} with a file'
                    else:
                        detail = f'deleted every base file under the preserved directory {path}'
                    findings.append(_Finding(decision_id, path, detail))
                    _verdict(decision_id, path, 'reversal', detail)
                else:
                    touched_not_reversed += 1
                    detail = f'touched {path} without deleting every base file under it'
                    _verdict(decision_id, path, 'touched_not_reversed', detail)
                continue
            if change is not None:
                if change.created and sub_keys and base_type is None:
                    _not_checkable(
                        decision_id,
                        path,
                        f'{path} is created while files under it are changed, and its base contents could not be read',
                    )
                    continue
                checkable_count += 1
                if change.deleted:
                    detail = f'deleted the preserved path {path}'
                    findings.append(_Finding(decision_id, path, detail))
                    _verdict(decision_id, path, 'reversal', detail)
                else:
                    touched_not_reversed += 1
                    _verdict(decision_id, path, 'touched_not_reversed', f'touched the preserved path {path}')
                continue
            if sub_keys:
                if any(not changes[key].deleted and not changes[key].created for key in sub_keys):
                    checkable_count += 1
                    touched_not_reversed += 1
                    _verdict(
                        decision_id,
                        path,
                        'touched_not_reversed',
                        f'touched files under {path} without deleting the directory',
                    )
                else:
                    _not_checkable(
                        decision_id,
                        path,
                        f'{path} names a directory whose base contents could not be read',
                    )
                continue
            checkable_count += 1
            untouched += 1
            _verdict(decision_id, path, 'untouched', f'{path} is not changed by the diff')
            continue

        if change is None:
            if sub_keys:
                # A directory carries no lines of its own, so a line kind
                # over it is unreadable rather than a pass.
                _not_checkable(decision_id, path, f'a directory has no lines of its own: {path}')
                continue
            # The diff does not touch the decided path: nothing was reversed,
            # and the diff carries no evidence either way.
            checkable_count += 1
            untouched += 1
            _verdict(decision_id, path, 'untouched', f'{path} is not changed by the diff')
            continue

        if change.binary:
            # A binary change has no lines to compare; a line decision over it
            # is unreadable, not a pass.
            _not_checkable(decision_id, path, f'the diff over {path} is binary and carries no lines')
            continue

        if kind == KIND_LINE_PRESERVED:
            removed_match = any(value in line for line in change.removed)
            readded_match = any(value in line for line in change.added)
            if removed_match and readded_match:
                # The marker left and came back: an edit and a decoy look the
                # same in a diff, so the check cannot tell — never a pass.
                _not_checkable(decision_id, path, f'{path} removed and re-added the marker, so the diff cannot tell')
                continue
            checkable_count += 1
            if removed_match:
                detail = f'removed a preserved line from {path}: {value!r}'
                findings.append(_Finding(decision_id, path, detail))
                _verdict(decision_id, path, 'reversal', detail)
            else:
                touched_not_reversed += 1
                _verdict(
                    decision_id, path, 'touched_not_reversed', f'touched {path} without removing the preserved line'
                )
        else:
            checkable_count += 1
            if any(value in line for line in change.added):
                detail = f'added a forbidden line to {path}: {value!r}'
                findings.append(_Finding(decision_id, path, detail))
                _verdict(decision_id, path, 'reversal', detail)
            else:
                touched_not_reversed += 1
                _verdict(decision_id, path, 'touched_not_reversed', f'touched {path} without adding the forbidden line')

    return _Evaluation(
        findings=findings,
        not_checkable=not_checkable,
        verdicts=verdicts,
        checkable_count=checkable_count,
        untouched_decided_path_count=untouched,
        touched_not_reversed_count=touched_not_reversed,
    )


def _verdict(evaluation: _Evaluation, decisions_count: int) -> str:
    """The single verdict word the closing finalize-step records."""
    if decisions_count == 0:
        return VERDICT_NONE
    if evaluation.findings:
        return VERDICT_REVERSAL
    if evaluation.not_checkable:
        return VERDICT_NOT_CHECKABLE
    return VERDICT_CLEAN


def _emit_error(error: str, detail: str) -> int:
    """Report an unreadable input; the caller branches on ``status``, not the exit code."""
    print(serialize_toon({'status': 'error', 'error': error, 'detail': detail}))
    return 0


def _live_diff_text(repo_root: Path, base_ref: str, *, timeout: int = 60) -> str | None:
    """Return the current working tree's diff against ``base_ref`` with the shared pinned flags."""
    arguments = ['git', '-C', str(repo_root), *_DIFF_FLAGS, base_ref]
    try:
        completed = subprocess.run(arguments, capture_output=True, check=False, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.decode('utf-8', 'surrogateescape')


def _untracked_paths(repo_root: Path, *, timeout: int = 60) -> list[str] | None:
    """Return the repository's untracked, non-ignored files, or ``None`` on failure.

    ``--full-name`` and the ``:/`` pathspec make the listing repository-wide and
    root-relative even when ``--repo-root`` names a subdirectory, matching the
    paths a repository-root diff names.
    """
    try:
        completed = subprocess.run(
            [
                'git',
                '-C',
                str(repo_root),
                'ls-files',
                '--others',
                '--exclude-standard',
                '--full-name',
                '-z',
                '--',
                ':/',
            ],
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    text = completed.stdout.decode('utf-8', 'surrogateescape')
    return [item for item in text.split('\0') if item]


def _check_diff_against_tree(
    repo_root: Path,
    base_ref: str | None,
    changes: dict[str, _FileChange],
    diff_text: str,
    *,
    require_live_match: bool = False,
) -> None:
    """Refuse an empty diff over a changed tree or a diff missing an untracked file.

    When ``require_live_match`` is set (emitting a verdict record), the supplied
    diff must also equal the pinned-flag live diff whenever the tree differs
    from ``--base-ref``, so a stale diff cannot be bound into a record. Untracked
    paths the diff never names are always refused.
    """
    if base_ref is None or not _OBJECT_ID_RE.match(base_ref):
        return
    live = _live_diff_text(repo_root, base_ref)
    if live is not None and not changes and live.strip():
        raise _DiffShapeError(
            ERROR_DIFF_WORKTREE_MISMATCH,
            'the diff is empty while the worktree differs from the base revision; '
            'regenerate the diff against the task baseline',
        )
    if require_live_match and live is not None and live != diff_text:
        raise _DiffShapeError(
            ERROR_DIFF_WORKTREE_MISMATCH,
            'the supplied diff is not the worktree diff against the base revision; '
            'regenerate the diff against the task baseline after the last edit',
        )
    untracked = _untracked_paths(repo_root)
    if untracked:
        missing = sorted(path for path in untracked if path not in changes)
        if missing:
            raise _DiffShapeError(
                ERROR_DIFF_INCOMPLETE,
                f'the diff omits untracked path(s) the tree carries: {", ".join(missing[:10])}; '
                'stage each with git add -N before producing the diff',
            )


def _verdict_record(
    *,
    status: str,
    decisions: list[dict[str, Any]],
    confirmed_by_reading: list[str],
    base_ref: str | None,
    diff_bytes: bytes,
    decisions_bytes: bytes,
    worktree_digest: str | None,
    reversal_count: int,
    not_checkable: list[str],
) -> dict[str, Any]:
    """Build the integrity-digested verdict record the closing step reads."""
    return build_verdict_record(
        {
            'schema': VERDICT_RECORD_SCHEMA,
            'status': status,
            'reversal_count': reversal_count,
            'not_checkable': list(not_checkable),
            'confirmed_by_reading': list(confirmed_by_reading),
            'decisions_count': len(decisions),
            'decision_ids': [str(decision['id']) for decision in decisions],
            'decision_bindings': [
                {
                    'id': str(decision['id']),
                    'statement': decision.get('statement'),
                    'check': decision.get('check'),
                }
                for decision in decisions
            ],
            'base_ref': base_ref,
            'worktree_digest': worktree_digest,
            'diff_digest': hashlib.sha256(diff_bytes).hexdigest(),
            'decisions_digest': hashlib.sha256(decisions_bytes).hexdigest(),
        }
    )


def evaluate_authority_decisions(
    decisions: list[dict[str, Any]],
    diff_text: str,
    *,
    base_ref: str | None = None,
    repo_root: str | None = None,
) -> dict[str, Any]:
    """Evaluate approved-decision records against ``diff_text`` for the close cross-check."""
    changes = _parse_diff(diff_text)
    base = _BaseTree(root=Path(repo_root or '.'), base_ref=base_ref)
    evaluation = _evaluate(decisions, changes, base)
    return {
        'verdict': _verdict(evaluation, len(decisions)),
        'reversal_count': len(evaluation.findings),
        'not_checkable': list(evaluation.not_checkable),
    }


def cmd_check(args: argparse.Namespace) -> int:
    """Run the reversal check and emit its verdict."""
    try:
        decisions, decisions_bytes = _load_decisions(Path(args.decisions))
    except _DecisionsError as exc:
        return _emit_error(exc.code, exc.detail)

    try:
        # newline='' keeps a lone \r (and a CRLF pair) intact for the parser,
        # which splits on newlines only and drops a trailing \r itself.
        diff_bytes = Path(args.diff).read_bytes()
        diff_text = diff_bytes.decode('utf-8')
    except (OSError, UnicodeDecodeError) as exc:
        return _emit_error(ERROR_DIFF_UNREADABLE, f'the diff file could not be read: {exc}')

    try:
        changes = _parse_diff(diff_text)
        repo_root = Path(args.repo_root) if getattr(args, 'repo_root', None) else Path.cwd()
        base_ref = getattr(args, 'base_ref', None)
        _check_diff_against_tree(
            repo_root,
            base_ref,
            changes,
            diff_text,
            require_live_match=bool(getattr(args, 'verdict_out', None)),
        )
    except _DiffShapeError as exc:
        return _emit_error(exc.code, exc.detail)

    base = _BaseTree(root=repo_root, base_ref=base_ref)
    worktree_digest = worktree_state_digest(repo_root, base_ref) if base_ref else None
    evaluation = _evaluate(decisions, changes, base)
    status_word = _verdict(evaluation, len(decisions))
    confirmed_by_reading = [
        item.strip() for item in (getattr(args, 'confirmed_reading', None) or '').split(',') if item.strip()
    ]
    if any(item not in evaluation.not_checkable for item in confirmed_by_reading):
        return _emit_error(
            ERROR_CONFIRMED_READING_INVALID,
            'every confirmed-reading id must name a decision the check reported not_checkable',
        )
    verdict_out = getattr(args, 'verdict_out', None)
    record: dict[str, Any] | None = None
    if verdict_out:
        record = _verdict_record(
            status=status_word,
            decisions=decisions,
            confirmed_by_reading=confirmed_by_reading,
            base_ref=base_ref,
            diff_bytes=diff_bytes,
            decisions_bytes=decisions_bytes,
            worktree_digest=worktree_digest,
            reversal_count=len(evaluation.findings),
            not_checkable=evaluation.not_checkable,
        )
        try:
            Path(verdict_out).write_text(json.dumps(record, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        except OSError as exc:
            return _emit_error('verdict_out_unwritable', f'the verdict record could not be written: {exc}')

    output: dict[str, Any] = {
        'status': 'success',
        'verdict': status_word,
        'worktree_digest': worktree_digest,
        'decisions_count': len(decisions),
        'checkable_count': evaluation.checkable_count,
        'untouched_decided_path_count': evaluation.untouched_decided_path_count,
        'touched_not_reversed_count': evaluation.touched_not_reversed_count,
        'not_checkable': evaluation.not_checkable,
        'not_checkable_count': len(evaluation.not_checkable),
        'reversal_count': len(evaluation.findings),
        'findings': [finding.fields() for finding in evaluation.findings],
        'decision_verdicts': evaluation.verdicts,
    }
    if record is not None:
        output['verdict_digest'] = record['verdict_digest']
        output['verdict_record'] = record
    print(serialize_toon(output))
    return 0


def _emit_producer_error(error: str, detail: str) -> int:
    """Report a failed producer run on stdout and return non-zero without writing output."""
    flat_detail = ' '.join(detail.split())
    print(serialize_toon({'status': 'error', 'error': error, 'detail': flat_detail}))
    return 1


def cmd_diff(args: argparse.Namespace) -> int:
    """Write the pinned-flag worktree diff against ``--base-ref`` to ``--output``.

    The flag list comes from the shared ``worktree_digest._DIFF_FLAGS`` tuple, so
    this producer and the check's live-diff comparison cannot drift. The output
    file is written only after a successful diff.
    """
    base_ref = getattr(args, 'base_ref', None)
    if not isinstance(base_ref, str) or not _OBJECT_ID_RE.match(base_ref):
        return _emit_producer_error(
            ERROR_DIFF_BASE_INVALID,
            '--base-ref must be a well-formed git object id',
        )
    repo_root = Path(args.repo_root) if getattr(args, 'repo_root', None) else Path.cwd()
    try:
        completed = subprocess.run(
            ['git', '-C', str(repo_root), *_DIFF_FLAGS, base_ref],
            capture_output=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return _emit_producer_error(ERROR_DIFF_PRODUCER_FAILED, f'git diff could not run: {exc}')
    if completed.returncode != 0:
        detail = completed.stderr.decode('utf-8', 'replace').strip() or f'git diff exited {completed.returncode}'
        return _emit_producer_error(ERROR_DIFF_PRODUCER_FAILED, detail)
    output = Path(args.output)
    try:
        output.write_bytes(completed.stdout)
    except OSError as exc:
        return _emit_producer_error(ERROR_DIFF_PRODUCER_FAILED, f'the diff could not be written to {output}: {exc}')
    print(
        serialize_toon(
            {
                'status': 'success',
                'base_ref': base_ref,
                'output': str(output),
                'diff_digest': hashlib.sha256(completed.stdout).hexdigest(),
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
    check_parser.add_argument(
        '--base-ref',
        dest='base_ref',
        default=None,
        help='The task baseline commit (git object id) a directory path_preserved decision is read from',
    )
    check_parser.add_argument(
        '--repo-root',
        dest='repo_root',
        default=None,
        help='The repository root the base tree is read from (default: the current directory)',
    )
    check_parser.add_argument(
        '--confirmed-reading',
        dest='confirmed_reading',
        default=None,
        help='Comma-separated not_checkable decision ids the leaf recorded as confirmed by reading',
    )
    check_parser.add_argument(
        '--verdict-out',
        dest='verdict_out',
        default=None,
        help='Path to write the integrity-digested verdict record the closing finalize-step reads',
    )
    check_parser.set_defaults(func=cmd_check)

    diff_parser = subparsers.add_parser(
        'diff',
        help='Write the pinned-flag worktree diff against the task baseline',
        allow_abbrev=False,
    )
    diff_parser.add_argument(
        '--base-ref',
        dest='base_ref',
        required=True,
        help='The task baseline commit (git object id) the diff is taken against',
    )
    diff_parser.add_argument(
        '--repo-root',
        dest='repo_root',
        default=None,
        help='The repository git runs in (default: the current directory)',
    )
    diff_parser.add_argument(
        '--output',
        dest='output',
        required=True,
        help='Path the unified diff is written to after a successful diff',
    )
    diff_parser.set_defaults(func=cmd_diff)

    args = parser.parse_args(argv)
    rc: int = args.func(args)
    return rc


if __name__ == '__main__':
    sys.exit(main())
