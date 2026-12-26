#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Central append-only interaction-audit log for the marshalld build server.

The interaction audit is the daemon's per-request accountability trail: every
request the daemon dispatches (``ping`` / ``submit`` / ``wait`` / ``queue``) appends exactly
one attributed record to a single central JSON-lines log under the machine-global
``~/.plan-marshall/marshalld/interaction-audit.log``. It is a *sibling* of the
job :mod:`_marshalld_journal` (which keeps raw specs/results/ETA keyed by
``job_id``), not a replacement — the two answer different questions:

* the JOURNAL answers "what is the state / result of job X?" (keyed by ``job_id``);
* the AUDIT answers "who asked the daemon to do what, and how did it turn out?"
  (one uniform record per request, including the ``ping`` and ``refused`` /
  ``degraded`` interactions that carry no ``job_id`` and so cannot be keyed under
  the journal at all).

The log carries TWO record kinds, discriminated by an explicit ``kind`` field:

* ``kind='interaction'`` — one per dispatched request, stamping ``op`` /
  ``project_root`` / ``plan_id`` / ``job_id`` / ``request_status`` /
  ``timestamp`` (plus non-secret extras like ``reason``). ``request_status`` is
  the REQUEST's response status (e.g. ``queued`` for an accepted submit). It is
  deliberately NOT called ``outcome``: it says how the *request* was answered and
  nothing at all about how the *job* ended.
* ``kind='job_fate'`` — one per job terminalization, stamping ``job_id`` /
  ``fate`` / ``project_root`` / ``plan_id`` / ``timestamp``. ``fate`` is the job's
  terminal status from the shared wire vocabulary
  (``success|failure|timeout|killed``). A fate the daemon cannot substantiate is
  written as ``unknown`` — never a terminal value and never ``queued``.

The fate is EMITTED into this 7-day store rather than resolved by a read-time
join against the journal: terminal journal entries are GC'd after 3600 s while
audit rows live 7 days, so a join could answer "what happened to this job?" for
only the first hour of a row's seven-day life. Emission keeps the answer
available for the whole audit window.

The ``project_root`` field is the per-project attribution the operator ``logs``
read verb filters on to derive a project-scoped view. The log is bounded twice
over: a size-bound rotation at append time retains exactly one rotated generation
(``interaction-audit.log.1``), and a retention pass streams records older than the
window out of the current generation when the daemon starts — off the bind path,
so a large log never delays the socket coming up.

Secrets discipline: a record NEVER carries ``spec.command`` (the raw argv), the
process env, exec/project paths beyond the canonical ``project_root``, or any
other spec field that may carry secrets. This holds for BOTH record kinds — a
fate record's attribution is derived from the journal entry's stored spec, from
which only ``project_path`` is canonicalised into ``project_root`` and
``plan_id`` is copied.

Usage:
    from _marshalld_audit import InteractionAudit

    audit = InteractionAudit()                 # resolves ~/.plan-marshall/marshalld/
    audit.record('submit', '/proj', 'p1', 'JOB-1', 'queued')
    audit.record('submit', '/proj', 'p1', '', 'refused', reason='not_registered')
    audit.record_job_fate('JOB-1', 'success', '/proj', 'p1')
    audit.record_job_fate('JOB-2', 'not-a-status')   # stored as fate='unknown'
    records = audit.read_all()                  # every stored record (newest last)
    removed = audit.gc()                        # count of expired records pruned
"""

from __future__ import annotations

import json
import os
import shutil
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from _build_server_protocol import TERMINAL_STATUSES
from file_ops import now_utc_iso
from marketplace_paths import ensure_home_root, home_root

_AUDIT_FILENAME = 'interaction-audit.log'
_DIR_MODE = 0o700
_FILE_MODE = 0o600

KIND_INTERACTION = 'interaction'
"""``kind`` discriminator for a per-request interaction record."""

KIND_JOB_FATE = 'job_fate'
"""``kind`` discriminator for a per-job terminal-fate record."""

FATE_UNKNOWN = 'unknown'
"""The fate written when the daemon cannot substantiate a job's real outcome.

Fail-closed third value (ADR-009): an undeterminable fate is recorded as
``unknown`` — NEVER a terminal status the daemon did not observe, and never the
request-scoped ``queued``. The two undeterminable conditions are a journal entry
already GC'd past its 3600 s window and a daemon that died without restarting
(so restart replay never ran and its on-disk entry is frozen non-terminal).
"""

_FORBIDDEN_EXTRA_KEYS = frozenset(
    {
        'command',
        'args',
        'argv',
        'spec',
        'env',
        'cwd',
        'exec_path',
        'project_path',
    }
)
"""``**extra`` keys :meth:`InteractionAudit.record` refuses, even from a future
caller.

The secrets-discipline contract (module docstring) is currently enforced only
by caller convention — every existing caller passes solely non-secret
correlation fields. This is the fail-loud backstop: a caller that ever passes
one of these secret-shaped keys raises immediately rather than silently
writing it to the on-disk audit trail, so a future regression is caught at the
call site instead of leaking into a durable log."""

DEFAULT_AUDIT_RETENTION_SECONDS = 7 * 24 * 3600
"""Default interaction-audit retention window in seconds (7 days).

Parallel to :data:`_marshalld_journal.DEFAULT_RETENTION_SECONDS`: a bounded
window after which a record is GC'd on daemon start. The audit trail is kept
longer than the journal's terminal-result window because it is an
accountability record, not live job state.
"""

DEFAULT_AUDIT_MAX_BYTES = 8 * 1024 * 1024
"""Runtime size bound for the interaction-audit log, in bytes (8 MiB).

Mirrors :data:`marshalld._LOG_MAX_BYTES` for ``daemon.log``: when the current
generation exceeds this, :class:`InteractionAudit` rotates it to
``interaction-audit.log.1`` at append time. ONE generation is retained — the
same single-generation policy ``rotate_log`` applies to ``daemon.log`` — so the
log is bounded at runtime instead of growing without limit between restarts.
"""

ROTATED_SUFFIX = '.1'
"""Suffix of the single retained generation (``interaction-audit.log.1``)."""

# The ISO-8601 UTC form produced by ``now_utc_iso`` (no fractional seconds), used
# to parse a record's ``timestamp`` back to epoch for the GC age comparison.
_TIMESTAMP_FORMAT = '%Y-%m-%dT%H:%M:%SZ'


def _parse_iso_epoch(timestamp: Any) -> float | None:
    """Parse an ISO-8601 UTC ``timestamp`` string back to epoch seconds.

    Args:
        timestamp: The record's ``timestamp`` field.

    Returns:
        Epoch seconds, or ``None`` when the value is missing or unparseable (an
        unparseable record is kept by GC, never silently dropped).
    """
    if not isinstance(timestamp, str):
        return None
    try:
        parsed = datetime.strptime(timestamp, _TIMESTAMP_FORMAT).replace(tzinfo=UTC)
    except ValueError:
        return None
    return parsed.timestamp()


class InteractionAudit:
    """Central append-only interaction-audit log under the marshalld home.

    The instance resolves its path once at construction from ``home_root()``
    (honouring ``PLAN_MARSHALL_HOME``), so a test can isolate the whole audit log
    by pointing that env var at a tmp dir before constructing.
    """

    def __init__(
        self,
        retention_seconds: int = DEFAULT_AUDIT_RETENTION_SECONDS,
        max_bytes: int = DEFAULT_AUDIT_MAX_BYTES,
    ) -> None:
        """Initialise the interaction audit.

        Args:
            retention_seconds: Retention window in seconds; records older than
                this are pruned by :meth:`gc`.
            max_bytes: Runtime size bound; the current generation is rotated to
                ``interaction-audit.log.1`` once it grows past this.
        """
        self._retention_seconds = retention_seconds
        self._max_bytes = max_bytes
        self._path = home_root() / 'marshalld' / _AUDIT_FILENAME
        # Serialises an append (with its rotation) against the retention pass's
        # short merge step, so neither can lose or interleave the other's bytes.
        self._lock = threading.Lock()
        # True while a retention pass is streaming: appends then skip rotation so
        # a rotation cannot rename the file out from under the streaming read.
        self._gc_active = False

    @property
    def path(self) -> Path:
        """Return the interaction-audit log path."""
        return self._path

    @property
    def rotated_path(self) -> Path:
        """Return the single retained rotated generation's path."""
        return self._path.with_name(self._path.name + ROTATED_SUFFIX)

    # -- directory / file mode --------------------------------------------

    def _ensure_dir(self) -> None:
        """Create the ``0o700`` marshalld dir the audit log lives in (idempotent)."""
        ensure_home_root()
        directory = self._path.parent
        directory.mkdir(mode=_DIR_MODE, parents=True, exist_ok=True)
        if (directory.stat().st_mode & 0o777) != _DIR_MODE:
            os.chmod(directory, _DIR_MODE)

    def _chmod_file(self) -> None:
        """Force the audit log to ``0o600`` (matching the lifecycle-audit idiom)."""
        if self._path.exists() and (self._path.stat().st_mode & 0o777) != _FILE_MODE:
            os.chmod(self._path, _FILE_MODE)

    # -- record / read / gc -----------------------------------------------

    @staticmethod
    def _reject_forbidden_extras(caller: str, extra: dict[str, Any]) -> None:
        """Raise when ``extra`` carries a secret-shaped key.

        The single backstop both writer entry points route their ``**extra``
        through, so a new write path cannot bypass the secrets discipline.

        Args:
            caller: The calling method name, for the error message.
            extra: The caller-supplied extra fields.

        Raises:
            ValueError: when a forbidden key is present.
        """
        forbidden = _FORBIDDEN_EXTRA_KEYS & extra.keys()
        if forbidden:
            raise ValueError(
                f'InteractionAudit.{caller}: forbidden secret-shaped extra key(s) {sorted(forbidden)} '
                '— the audit trail never carries spec/command/env fields'
            )

    def _rotate_if_needed(self) -> None:
        """Rotate the current generation to ``.1`` once it passes the size bound.

        Called under :attr:`_lock`, immediately before an append. Rotation is
        best-effort, exactly like :func:`marshalld.rotate_log`: a failure must not
        drop the record being appended, so it is swallowed and the append
        proceeds against the current file. ``os.replace`` is atomic, so a reader
        opening the current generation sees either the old or the new file.
        """
        try:
            if not self._path.exists() or self._path.stat().st_size <= self._max_bytes:
                return
            rotated = self.rotated_path
            rotated.unlink(missing_ok=True)
            os.replace(self._path, rotated)
            os.chmod(rotated, _FILE_MODE)
        except OSError:
            # A rotation failure must not lose the record this append carries.
            pass

    def _append(self, record: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
        """Merge non-``None`` extras into ``record`` and append it as one JSON line.

        The size bound is enforced here, at append time: once the current
        generation exceeds :data:`DEFAULT_AUDIT_MAX_BYTES` it is rotated to the
        single retained generation before the new record is written. The append
        is taken under the same lock the retention pass's merge step uses, so the
        two never lose or interleave each other's bytes.
        """
        self._ensure_dir()
        for key, value in extra.items():
            if value is not None:
                record[key] = value
        line = json.dumps(record) + '\n'
        with self._lock:
            if not self._gc_active:
                self._rotate_if_needed()
            with open(self._path, 'a', encoding='utf-8') as handle:
                handle.write(line)
            self._chmod_file()
        return record

    def record(
        self,
        op: str,
        project_root: str,
        plan_id: str,
        job_id: str,
        request_status: str,
        **extra: Any,
    ) -> dict[str, Any]:
        """Append exactly one attributed ``kind='interaction'`` record.

        Args:
            op: The dispatched op (``ping`` / ``submit`` / ``wait``).
            project_root: The canonical project root, or ``''`` when absent
                (e.g. a ``ping`` or a ``wait`` that carries no spec).
            plan_id: The submitting plan id, or ``''`` when absent.
            job_id: The daemon-assigned job id, or ``''`` when absent.
            request_status: The REQUEST's response ``status`` (e.g. ``queued``
                for an accepted submit). This is not the job's fate — a job's
                real outcome is recorded separately by :meth:`record_job_fate`.
            **extra: Non-secret extra fields to record (e.g. ``reason``). A
                ``None`` value is dropped. NEVER pass secret-bearing spec fields.

        Returns:
            The stored record dict.

        Raises:
            ValueError: when ``extra`` carries a forbidden secret-shaped key
                (see :data:`_FORBIDDEN_EXTRA_KEYS`) — a caller-side programming
                error, surfaced immediately rather than silently written to the
                durable audit trail.
        """
        self._reject_forbidden_extras('record', extra)
        return self._append(
            {
                'kind': KIND_INTERACTION,
                'op': op,
                'project_root': project_root,
                'plan_id': plan_id,
                'job_id': job_id,
                'request_status': request_status,
                'timestamp': now_utc_iso(),
            },
            extra,
        )

    def record_job_fate(
        self,
        job_id: str,
        fate: str,
        project_root: str = '',
        plan_id: str = '',
        **extra: Any,
    ) -> dict[str, Any]:
        """Append exactly one ``kind='job_fate'`` record for a terminalized job.

        Emitted by the daemon at its two terminalization seams (after
        ``journal.record_result``, and once per id returned by
        ``journal.replay_on_restart``), so the job's real outcome is carried
        durably into this 7-day store instead of depending on a journal entry
        that is GC'd after 3600 s.

        A ``fate`` outside the shared terminal vocabulary is stored as
        :data:`FATE_UNKNOWN` rather than written through verbatim — the daemon
        never claims a fate it cannot substantiate, and never records the
        request-scoped ``queued`` as though it were an outcome.

        This writer is an unconditional appender: it writes one record per call
        and does NOT de-duplicate. The "one terminalization, one fate record"
        invariant is enforced upstream at the caller, where
        ``Daemon._admit_ready`` refuses to execute a job whose journal entry is
        already terminal — so a job can only reach its terminalization seam once.

        Args:
            job_id: The daemon-assigned job id the fate belongs to.
            fate: The job's terminal status (``success|failure|timeout|killed``);
                anything else is recorded as ``unknown``.
            project_root: The canonical project root, or ``''`` when absent.
            plan_id: The submitting plan id, or ``''`` when absent.
            **extra: Non-secret extra fields. A ``None`` value is dropped.

        Returns:
            The stored record dict.

        Raises:
            ValueError: when ``extra`` carries a forbidden secret-shaped key.
        """
        self._reject_forbidden_extras('record_job_fate', extra)
        return self._append(
            {
                'kind': KIND_JOB_FATE,
                'job_id': job_id,
                'fate': fate if fate in TERMINAL_STATUSES else FATE_UNKNOWN,
                'project_root': project_root,
                'plan_id': plan_id,
                'timestamp': now_utc_iso(),
            },
            extra,
        )

    def read_all(self) -> list[dict[str, Any]]:
        """Return every stored record in append order (oldest first).

        A malformed line is skipped rather than aborting the read. A corrupted or
        unreadable log file fails closed to an empty list rather than raising: the
        read must never abort its callers, because ``gc()`` runs at daemon startup
        (``Daemon.serve``) — mirroring the sibling ``rotate_log`` best-effort
        startup guard. Callers that need to distinguish "present but unreadable"
        from "absent or empty" (the operator ``logs`` verb, for its
        ``log_unreadable`` reason) use :meth:`read_records_or_none` instead.

        Returns:
            The list of record dicts (empty when the log is absent, unreadable, or
            corrupted).
        """
        records = self.read_records_or_none()
        return [] if records is None else records

    def read_records_or_none(self) -> list[dict[str, Any]] | None:
        """Parse all records, distinguishing an unreadable log from an empty one.

        Returns ``[]`` when the log is absent or present-and-readable-but-empty,
        the parsed record list when present and readable, and ``None`` when the
        log is present but unreadable/corrupt (an ``OSError`` — permission/IO — or
        a ``UnicodeDecodeError``, which is NOT an ``OSError`` subclass, from a
        non-UTF-8-corrupted file). This is the single read+parse choke point:
        :meth:`read_all` collapses the ``None`` to ``[]`` for its crash-safe
        callers (``gc`` at daemon startup), while the operator ``logs`` verb keys
        its ``log_unreadable`` reason off the ``None``.

        Returns:
            The record list, or ``None`` when the present log could not be read.
        """
        if not self._path.exists():
            return []
        try:
            raw = self._path.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            return None
        records: list[dict[str, Any]] = []
        for line in raw.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            try:
                data = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                records.append(data)
        return records

    def gc(self, now: float | None = None) -> int:
        """Prune records older than the retention window, streaming line by line.

        The current generation is copied to a sibling temporary file ONE LINE AT
        A TIME, keeping every record inside the window plus every unparseable line
        (a line that cannot be dated is never silently dropped). Only when at
        least one record was pruned is the temporary file swapped in with
        ``os.replace``.

        Streaming keeps the pass from loading the whole file into memory. Records
        APPENDED while the pass streams are not lost: the bytes written past the
        read point are copied onto the temporary file's tail under
        :attr:`_lock` before the swap, so the pass and the appender neither lose
        nor interleave each other's records.

        Args:
            now: Current epoch seconds; defaults to :func:`time.time`.

        Returns:
            The number of records removed.
        """
        if not self._path.exists():
            return 0
        current = time.time() if now is None else now
        temporary = self._path.with_name(self._path.name + '.gc')
        removed = 0
        offset = 0
        # Flip the flag under the SAME lock the appender takes to decide whether
        # to rotate. Without that, an append could read `False`, rotate the current
        # file, and write to a fresh inode just as a lock-free flip let the pass
        # stream the old one — the swap would then discard the new record.
        with self._lock:
            self._gc_active = True
        try:
            self._ensure_dir()
            descriptor = os.open(temporary, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, _FILE_MODE)
            with open(self._path, 'rb') as source, os.fdopen(descriptor, 'wb') as target:
                for raw in source:
                    offset += len(raw)
                    if not raw.strip():
                        target.write(raw)
                        continue
                    try:
                        record = json.loads(raw)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        # An unparseable line cannot be dated; keep it so the pass
                        # never deletes bytes it could not classify.
                        target.write(raw)
                        continue
                    if isinstance(record, dict) and self._is_expired(record, current):
                        removed += 1
                        continue
                    target.write(raw)
            if removed:
                with self._lock:
                    self._copy_unread_tail(temporary, offset)
                    os.chmod(temporary, _FILE_MODE)
                    os.replace(temporary, self._path)
            else:
                temporary.unlink(missing_ok=True)
        finally:
            # The swap removes the temporary; on any failure it is stale output
            # that must not be left behind.
            temporary.unlink(missing_ok=True)
            with self._lock:
                self._gc_active = False
        return removed

    def _copy_unread_tail(self, temporary: Path, offset: int) -> None:
        """Append bytes written after ``offset`` onto the streamed temporary file.

        Called under :attr:`_lock`` immediately before the atomic swap, so a
        record appended while the pass was streaming the earlier bytes survives
        the rewrite instead of being lost with the replaced file. The copy is
        streamed in chunks, never loaded whole.
        """
        try:
            if self._path.stat().st_size <= offset:
                return
        except OSError:
            return
        with open(self._path, 'rb') as source, open(temporary, 'ab') as target:
            source.seek(offset)
            shutil.copyfileobj(source, target)

    def _is_expired(self, record: dict[str, Any], current: float) -> bool:
        """Return whether ``record`` is past the retention window at ``current``."""
        epoch = _parse_iso_epoch(record.get('timestamp'))
        if epoch is None:
            return False
        return (current - epoch) > self._retention_seconds
