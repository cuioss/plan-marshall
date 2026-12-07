#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Shared JSONL storage infrastructure for plan-scoped artifacts.

Provides common JSONL operations (append, read, update, find), hash ID generation,
and timestamps used by manage-assessments and manage-findings.

Usage:
    from jsonl_store import (
        get_artifact_path,
        generate_hash_id,
        ensure_parent_dir,
        append_jsonl,
        read_jsonl,
        read_jsonl_merge,
        update_jsonl,
        find_by_title,
        timestamp,
    )

The cross-file helper `read_jsonl_merge` supports the per-type findings layout
where records of different types live in sibling JSONL files under a common
directory. It reads only: a caller that needs to WRITE across that layout owns
its own enumeration of the files it may touch, because a directory-wide glob
cannot know which sibling files belong to the caller's store.
"""

import contextlib
import fcntl
import hashlib
import json
import secrets
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from constants import HASH_ID_LENGTH
from file_ops import atomic_write_bytes, base_path


def get_artifact_path(plan_id: str, filename: str) -> Path:
    """Get path to a plan artifact file: .plan/local/plans/{plan_id}/artifacts/{filename}."""
    return base_path('plans', plan_id, 'artifacts', filename)


def generate_hash_id() -> str:
    """Generate a 6-char hex hash for artifact identification."""
    data = f'{datetime.now(UTC).isoformat()}{secrets.token_hex(8)}'
    return hashlib.sha256(data.encode()).hexdigest()[:HASH_ID_LENGTH]


def ensure_parent_dir(path: Path) -> None:
    """Ensure parent directory exists."""
    path.parent.mkdir(parents=True, exist_ok=True)


@contextlib.contextmanager
def _file_lock(path: Path):
    """Hold an exclusive advisory lock on a JSONL file's dot-prefixed sidecar.

    Every append and every rewrite of one file takes the same lock, so a reader
    that rewrites (``update_jsonl`` / ``mutate_jsonl``) can never truncate a row
    another process appended between its read and its write. The sidecar is
    dot-prefixed and non-``.jsonl``, so the enumerated file sets (which list
    ``{type}.jsonl`` explicitly, never a glob) do not mistake it for a store.
    """
    ensure_parent_dir(path)
    lock_path = path.with_name(f'.{path.name}.lock')
    with open(lock_path, 'a', encoding='utf-8') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    """Append a JSON record to a JSONL file, under the file's exclusive lock."""
    ensure_parent_dir(path)
    with _file_lock(path):
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read all records from a JSONL file."""
    if not path.exists():
        return []
    records = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def _write_records(path: Path, records: list[dict[str, Any]]) -> None:
    """Publish ``records`` as the whole file, atomically (the caller holds the lock).

    The complete file is handed to ``file_ops.atomic_write_bytes``, which writes a
    temp file in the target directory, fsyncs it, renames it into place and — the
    part a plain temp-file write would lose — captures and re-applies the
    destination's permission bits. A findings file restricted to ``0600``
    therefore stays ``0600`` across a rewrite, and a concurrent reader sees either
    the old file or the new one, never a truncated middle.
    """
    payload = ''.join(json.dumps(record, ensure_ascii=False) + '\n' for record in records)
    atomic_write_bytes(path, payload.encode('utf-8'))


def update_jsonl(path: Path, hash_id: str, updates: dict[str, Any]) -> bool:
    """Update a record in a JSONL file by hash_id, under the file's exclusive lock."""
    if not path.exists():
        return False

    with _file_lock(path):
        records = read_jsonl(path)
        found = False
        for record in records:
            if record.get('hash_id') == hash_id:
                record.update(updates)
                found = True
                break
        if found:
            _write_records(path, records)

    return found


def mutate_jsonl(path: Path, hash_id: str, mutator: Callable[[dict[str, Any]], dict[str, Any] | None]) -> bool:
    """Apply ``mutator`` to one record and write the result, all under the lock.

    The read, the decision and the write are ONE critical section, so a counter
    increment computed from the record can never be based on a snapshot another
    writer has already superseded. ``mutator`` receives the record as read and
    returns the fields to write, or ``None`` to write nothing (``False``).
    """
    if not path.exists():
        return False

    with _file_lock(path):
        records = read_jsonl(path)
        for record in records:
            if record.get('hash_id') == hash_id:
                updates = mutator(record)
                if not updates:
                    return False
                record.update(updates)
                _write_records(path, records)
                return True
    return False


def read_jsonl_merge(paths: list[Path]) -> list[dict[str, Any]]:
    """Read and concatenate records from multiple JSONL files.

    Files are read in the order given. Missing files are silently skipped — the
    per-type findings layout creates files lazily, so absence is normal. Records
    retain their per-file ordering and are concatenated in the order of `paths`.
    """
    merged: list[dict[str, Any]] = []
    for path in paths:
        merged.extend(read_jsonl(path))
    return merged


def find_by_title(path: Path, title: str) -> dict[str, Any] | None:
    """Find a record by title in a JSONL file. Returns first match or None."""
    for record in read_jsonl(path):
        if record.get('title') == title:
            return record
    return None


def timestamp() -> str:
    """Get current ISO timestamp."""
    from file_ops import now_utc_iso

    return now_utc_iso()
