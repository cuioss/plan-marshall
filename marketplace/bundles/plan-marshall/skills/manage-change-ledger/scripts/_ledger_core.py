#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Deterministic core for the unified change-ledger primitive.

Notation: imported as a module (PYTHONPATH) — ``from _ledger_core import
append_entry, read_entries, build_record, change_record, resolve_ledger_path``.
NOT an executor entry point.

This module is the single read/write/construct surface for the one append-only
change-ledger (``.plan/work/change-ledger.jsonl``), and the rewrite-remap that
maps ``kind=change`` rows of rewritten commits onto their rewritten
counterparts. The ledger is the unified ``worktree_sha``-stamped record of
working-tree transitions; it subsumes the former "build-registry" idea entirely
(there is NO separate ``builds.jsonl``).
Both ``kind`` writers — the executor dispatch-boundary ``kind=build`` writer and
the two ``kind=change`` commit owners (the phase-5 Step 10a settlement and the
``workflow-integration-git`` ``commit`` verb's ``6-finalize`` row) — and both
readers — the ``query`` verb and the ``pre-commit-verify-freshness`` gate — go
through this core so entries are
shaped identically and parsed identically. The rewrite-remap writes through the
same :func:`append_entry`, so it is never a second write path.

**Tracked-config-dir resolution, NOT plan-scoped.** The ledger resolves via
:func:`file_ops.get_tracked_config_dir` (modeled on ``manage-locks``), so it
serves plan-less orchestrator builds just as well as plan-scoped task builds.
A plan-less build is recorded under the ``NO_PLAN`` sentinel, never as
``plan_id: null``: ``plan_id`` is a required ``str`` on both
:func:`build_record` and :func:`job_record`, so every row is attributable.

**Pure-append concurrency.** :func:`append_entry` writes exactly one
``json.dumps(record) + '\\n'`` line per call with a single ``open(..., 'a')``.
On the small per-record size this is atomic enough for a POSIX append, and
:func:`read_entries` tolerates (skips) malformed lines, so no lock is
introduced. The shape is deliberately pure-append — no read-modify-write, no
find-and-update — so no check-then-act window exists and the cooperative-lock
class does not apply. (See the TOCTOU / check-then-act mitigation menu in
``ref-code-quality/standards/code-organization.md`` — the pure-append
shape avoids the window entirely.)
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from file_ops import get_tracked_config_dir, now_utc_iso

KIND_BUILD = 'build'
KIND_CHANGE = 'change'
KIND_JOB = 'job'

# The statuses a build WRAPPER may claim for itself in its stdout TOON — the
# wrapper's own vocabulary (see script-shared/scripts/build/_build_shared.py).
# The executor dispatch boundary compares a payload's `status` against THIS set
# and no wider one, so a wrapper can never mint a derived-only verdict below.
#
# `killed` is claimable for the same reason `timeout` is: both are FIRST-HAND
# observations by the process that reaped the child. Excluding it forced every
# inner kill — a build child
# killed while the wrapper survived — to be emitted as `error`, i.e. as a red
# build, which is the collapse the truthful-signals work removes. Admitting it
# opens no fail-open hole: `killed` fails every gate `error` fails, so the change
# only ADDS information that consumers were previously denied.
WRAPPER_CLAIMABLE_BUILD_STATUSES = frozenset({'success', 'error', 'timeout', 'killed'})

# The status ONLY the executor dispatch boundary derives; a wrapper claiming it
# is not believed, because it records the ABSENCE of the very evidence a claim
# would be. `unknown` marks an exit-0 dispatch whose payload carried no claimable
# status — the outcome is undetermined, and deriving `success` there would be a
# confident green over a signal that was never read.
#
# `killed` is ALSO derived at the boundary (from a negative returncode of the
# dispatched script itself — the outer kill, where the wrapper did not survive to
# report anything), so it is produced on both sides. It is not listed here
# because this set means "not claimable by a wrapper", not "derivable".
DERIVED_ONLY_BUILD_STATUSES = frozenset({'unknown'})

# The full truthful build-outcome vocabulary carried by every kind=build entry's
# `status` field: the wrapper-claimable statuses plus the boundary-derived ones.
# The freshness gate requires status == 'success', so every other member —
# `unknown` included — fails it closed; exit_code is retained as orthogonal
# diagnostic detail.
BUILD_STATUSES = WRAPPER_CLAIMABLE_BUILD_STATUSES | DERIVED_ONLY_BUILD_STATUSES


class _NotGiven:
    """Type of the sentinel that means "the caller passed no value at all"."""

    __slots__ = ()


#: Distinguishes an OMITTED tree fact from an explicit ``None``. The two mean
#: different things to every reader of a ``kind=build`` row: an absent key says
#: the writer never recorded the fact, while a present ``null`` says the writer
#: tried and could not establish it. Only the second is a failed capture.
NOT_GIVEN = _NotGiven()


def resolve_ledger_path() -> Path:
    """Resolve the single change-ledger path under the tracked-config dir.

    ``<tracked-config-dir>/work/change-ledger.jsonl``. NOT plan-scoped — one
    ledger per repository working tree, covering plan-less orchestrator builds.
    """
    return get_tracked_config_dir() / 'work' / 'change-ledger.jsonl'


def append_entry(record: dict[str, Any], path: Path | None = None) -> None:
    """Append exactly one JSONL line for ``record``. Pure-append.

    Creates the ``work/`` parent directory if absent, then writes one
    ``json.dumps(record) + '\\n'`` line with a single ``open(path, 'a')``. No
    read-modify-write, no in-place mutation.
    """
    ledger_path = path if path is not None else resolve_ledger_path()
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True) + '\n'
    with open(ledger_path, 'a', encoding='utf-8') as handle:
        handle.write(line)


def read_entries(path: Path | None = None) -> list[dict[str, Any]]:
    """Read the change-ledger JSONL file, skipping malformed lines.

    Returns the parsed entries in file order, or ``[]`` when the ledger is
    absent. This is the library reader the gates import directly rather than
    shelling out to the ``query`` verb.

    **A read failure is swallowed here** — an ``OSError`` mid-read, or a byte that
    is not valid UTF-8 (the rows decoded before the failing chunk are answered; a
    text-mode reader decodes a whole buffer before splitting it, so that chunk's
    rows are lost too) — so a caller that must not accept a truncated read as the
    whole ledger asks :func:`read_entries_strict` instead. The tolerant form exists
    for callers (audits, remaps, inspections) whose answer does not gate a verdict
    on the last line.
    """
    return _read_entries_from(path, tolerant=True)


class LedgerReadError(OSError):
    """Raised by :func:`read_entries_strict` when the ledger cannot be read whole.

    A caller that gates a verdict on the ledger's LAST matching row must not read
    a prefix as the complete file: a failure after a green row would silently
    retire a later red one.
    """


def read_entries_strict(path: Path | None = None) -> list[dict[str, Any]]:
    """Read the change-ledger, RAISING when the file cannot be read whole.

    Blank lines are skipped, but nothing else is: a line that is not valid JSON,
    a line that is valid JSON but not an OBJECT (a bare array or ``null`` is not a
    row), an ``OSError`` mid-read, and a byte that is not valid UTF-8 are each
    propagated as :class:`LedgerReadError` instead of being answered as a shorter
    ledger or raising a bare ``UnicodeDecodeError`` that no caller catches. A torn
    final line is the case that matters: a partial append leaves the newest evidence
    unreadable, and skipping it would let an older green row decide. An absent ledger
    is still ``[]``: absence is an answer ("no rows"), while a failed read is not.
    """
    return _read_entries_from(path, tolerant=False)


def read_entries_recovering(path: Path | None = None, *, after_last_gap: bool = False) -> list[dict[str, Any]]:
    """Read the ledger skipping malformed INTERIOR lines; refuse a malformed TAIL.

    The reader for a caller that recovers the NEWEST row — the build client's
    re-attach path — rather than gating a verdict on any row. The strict reader
    refuses at the FIRST malformed line, so one corrupt interior line would make
    every later append unreadable to that caller for good. Here an interior
    malformed line is skipped, because a valid row after it is necessarily newer:
    the skipped line cannot be the newest evidence. A malformed FINAL non-blank
    line CAN be that evidence, so it is refused as :class:`LedgerReadError`,
    exactly as the strict reader refuses it. An ``OSError`` or a byte that is not
    valid UTF-8 is a failed read and refuses the same way: a prefix is never
    answered as if it were the whole file.

    ``after_last_gap`` narrows the answer to the rows a skipped line could NOT have
    been: only those written after the LAST malformed line. A caller that asks
    "which row is newest for X" must use it, because a skipped line may itself have
    been a newer X row, and a valid row for another key after it does not establish
    that an X row before it is the latest X. With no row after the last gap the
    answer is an empty list — the honest "cannot tell" for that caller.

    Prefer :func:`read_entries_strict` for any reader whose answer rests on one
    row among many (a build verdict, a freshness check). This reader trades that
    completeness for recoverability and is sound only for "the last row".
    """
    ledger_path = path if path is not None else resolve_ledger_path()
    if not ledger_path.is_file():
        return []
    try:
        with open(ledger_path, encoding='utf-8') as handle:
            lines = list(handle)
    except (OSError, UnicodeDecodeError) as exc:
        raise LedgerReadError(f'change-ledger {ledger_path} could not be read whole ({exc})') from exc
    last_content = max((position for position, line in enumerate(lines) if line.strip()), default=None)
    entries: list[tuple[int, dict[str, Any]]] = []
    last_gap: int | None = None
    for position, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError as exc:
            if position == last_content:
                raise LedgerReadError(
                    f'change-ledger {ledger_path} line {position + 1} is not valid JSON '
                    f'({exc.msg}), so its final line cannot be read as the newest row'
                ) from exc
            last_gap = position
            continue
        if not isinstance(parsed, dict):
            if position == last_content:
                raise LedgerReadError(
                    f'change-ledger {ledger_path} line {position + 1} is not a JSON object, '
                    'so its final line cannot be read as the newest row'
                )
            last_gap = position
            continue
        entries.append((position, parsed))
    if after_last_gap and last_gap is not None:
        return [parsed for position, parsed in entries if position > last_gap]
    return [parsed for _position, parsed in entries]


def _read_entries_from(path: Path | None, *, tolerant: bool) -> list[dict[str, Any]]:
    ledger_path = path if path is not None else resolve_ledger_path()
    if not ledger_path.is_file():
        return []
    entries: list[dict[str, Any]] = []
    try:
        with open(ledger_path, encoding='utf-8') as handle:
            for line_number, line in enumerate(handle, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    parsed = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    if tolerant:
                        continue
                    raise LedgerReadError(
                        f'change-ledger {ledger_path} line {line_number} is not valid JSON '
                        f'({exc.msg}), so the ledger cannot be read whole'
                    ) from exc
                if isinstance(parsed, dict):
                    entries.append(parsed)
                elif not tolerant:
                    raise LedgerReadError(
                        f'change-ledger {ledger_path} line {line_number} is not a JSON object, '
                        'so the ledger cannot be read whole'
                    )
    except LedgerReadError:
        # The line-level refusal above is already the coded answer; re-wrapping it as
        # an I/O failure would bury the line number it names.
        raise
    except (OSError, UnicodeDecodeError) as exc:
        if tolerant:
            return entries
        raise LedgerReadError(f'change-ledger {ledger_path} could not be read whole ({exc})') from exc
    return entries


def build_record(
    *,
    notation: str,
    plan_id: str,
    args: str | None,
    exit_code: int,
    status: str,
    worktree_sha: str | None,
    log_file: str | None,
    command: str | None = None,
    command_args: str | None = None,
    duration_seconds: float | None = None,
    outcome: dict[str, Any] | None = None,
    worktree_root: str | None | _NotGiven = NOT_GIVEN,
    worktree_sha_at_dispatch: str | None | _NotGiven = NOT_GIVEN,
    timestamp_iso: str | None = None,
) -> dict[str, Any]:
    """Construct a ``kind=build`` ledger record.

    Written by the executor dispatch boundary after every build-class
    invocation. ``status`` is the outcome of record — one of
    :data:`BUILD_STATUSES` (``success`` / ``error`` / ``timeout`` /
    ``killed`` / ``unknown``), derived truthfully at the dispatch boundary (a
    timed-out build carries ``status: timeout`` despite its exit code 0, and an
    exit-0 dispatch whose payload carried no claimable status carries
    ``status: unknown`` rather than a green it cannot substantiate).
    ``unknown`` alone is :data:`DERIVED_ONLY_BUILD_STATUSES` — the boundary
    produces it, a wrapper never claims it. ``killed`` arrives by either route
    and is first-hand on both: derived from a negative returncode when the
    dispatched script itself was signalled, claimed by the wrapper when it
    reaped a signalled build child and survived. ``exit_code``
    is retained as orthogonal diagnostic detail. Both are stamped against the
    working-tree ``worktree_sha`` at capture time. A build is NOT a commit, so
    this record does NOT carry ``commit_sha`` or ``changed_paths``.

    ``plan_id`` is a required ``str`` — every build is attributable. A build
    invoked outside any plan is recorded under the ``NO_PLAN`` sentinel; the
    caller resolves it before constructing the record, so no row can carry
    ``plan_id: null``.

    **``args`` and ``command`` are two distinct layers — neither substitutes
    for the other.** ``args`` is the EXECUTOR argv: the arguments the caller
    handed to ``.plan/execute-script.py`` (e.g.
    ``run --command-args "verify plan-marshall"``). ``command`` is what the
    build WRAPPER resolved that argv into and actually ran (e.g.
    ``./pw verify plan-marshall``). The mapping between them is the wrapper's
    own resolution — a build-tool switch or a routing decision changes
    ``command`` while ``args`` stays byte-identical — so a reader that needs
    "what did the operator ask for" reads ``args`` and one that needs "what
    actually ran" reads ``command``.

    ``command_args`` is the VALUE the executor's ``--command-args`` received.
    It exists because ``args`` joins the argv WITHOUT quoting, so a flag after
    the payload cannot be placed inside or outside the payload's own quoting —
    an executor flag (``--timeout 900``) and a build flag (``-k foo``) are
    indistinguishable there. The executor holds the argv as a ``list[str]``
    before it joins, so the payload is one element and can be recorded as one.
    Which flags INSIDE this value the freshness reader can read is decided by
    ``manage-tasks`` ``_freshness_crosscheck.parse_row_scope``; any other makes
    the row unreadable to it.

    ``command``, ``command_args``, ``duration_seconds`` and ``outcome`` are all
    OPTIONAL: they default to ``None`` and stay ``None`` when the source is
    absent — a killed or crashed build for the payload-sourced fields, a
    dispatch with no ``--command-args`` for ``command_args``, and a
    hand-appended row for any of them. ``command_args`` is sourced from the
    executor argv layer, not the wrapper payload, which is why it is the one
    field here that no wrapper can supply. ``outcome`` is the wrapper's whole
    stdout TOON as a dict, so a reader gets the wrapper's own report (log file
    path, per-error rows) without re-reading the build log. In ``outcome`` and
    ``command`` the value of every ``--env`` option is masked as ``NAME=***``,
    and everything else is as the wrapper reported it.

    **The tree the hash describes is recorded with it, and omission is a
    statement.** ``worktree_root`` is the root ``worktree_sha`` was computed
    against, and ``worktree_sha_at_dispatch`` is the same root hashed again
    BEFORE the build ran. The two keywords default to :data:`NOT_GIVEN`, so a
    writer that recorded NOTHING about the tree writes no such KEY, while a
    writer that tried and could not establish the fact passes ``None`` and keeps
    the key with a ``null``. The freshness gate reads the pair by PRESENCE: an
    absent key is the legacy shape every row written before the pair existed
    carries, and it matches on the completion hash as it always did; a present
    ``null`` is a failed capture, which is exactly the case where a mid-build
    rewrite would be invisible, so the gate refuses it. A row carrying no
    ``worktree_sha`` cannot be read as matching any tree; a row whose two hashes
    differ describes a build that changed the tree underneath itself, and the
    gate reports that instead of crediting the completion hash as a green.

    **Secrets discipline — a DELIBERATE divergence from the build-server audit
    log, not an oversight.** ``build_server._audit_log`` refuses to record the
    resolved ``command``, ``exec_path``, ``project_path`` or any spec field on
    the ground that they may carry secrets; this record deliberately keeps
    ``command`` and ``outcome`` (with the value of every ``--env`` option masked
    as ``NAME=***``, and everything else as the wrapper reported it), both of
    which can. A resolved build command line can carry a registry credential or
    a ``-D`` token, and ``outcome``'s ``errors[]`` rows are lifted from the
    build log, which can echo anything the build printed. Three properties make
    that acceptable HERE
    and not there: the ledger is written to ``.plan/work/`` — inside the
    blanket ``.plan/*`` gitignore, so no row can reach a commit or a PR; the
    audit log's own consumers are cross-session and operator-facing whereas the
    ledger's are the freshness gate and local inspection; and the identical text
    is ALREADY co-resident in plaintext in the ``log_file`` this row points at,
    so the row discloses nothing to a reader who cannot already read that log.
    The one asymmetry a future change must respect: the build log ages out under
    the ``build_results_days`` retention target, while the ledger is append-only
    with no cleanup target, so the excerpt outlives the log it came from.
    **The value of ``--env`` is not kept.** The executor masks every value of
    ``--env`` in ``args`` as ``NAME=***`` before the row is written, and masks
    every value of ``--env`` as ``NAME=***`` in ``command`` and ``outcome`` too,
    leaving everything else in those two as the wrapper reported it, because
    the co-residency argument above does not hold for it: the build wrapper
    passes the value to the build's process environment, and the value is not
    in the build log. ``command_args`` stays as it is, since it is the build
    tool's query layer and not the option's value. Do NOT widen this record with
    a field sourced from anywhere other than the wrapper payload or the
    executor argv layer it already records (``args``, ``command_args``), and do
    NOT copy this exemption into a store that leaves the machine.
    """
    return {
        'kind': KIND_BUILD,
        'notation': notation,
        'plan_id': plan_id,
        'args': args,
        'command_args': command_args,
        'command': command,
        'duration_seconds': duration_seconds,
        'outcome': outcome,
        'exit_code': exit_code,
        'status': status,
        'worktree_sha': worktree_sha,
        'log_file': log_file,
        'timestamp_iso': timestamp_iso if timestamp_iso is not None else now_utc_iso(),
        **_tree_identity_fields(worktree_root, worktree_sha_at_dispatch),
    }


def _tree_identity_fields(
    worktree_root: str | None | _NotGiven,
    worktree_sha_at_dispatch: str | None | _NotGiven,
) -> dict[str, str | None]:
    """The tree-identity pair, carrying only the facts the caller SUPPLIED.

    A keyword the caller left at :data:`NOT_GIVEN` contributes no key at all;
    an explicit ``None`` contributes the key with a ``null``, which the freshness
    gate reads as a failed capture. Reporting them through one helper keeps the
    presence rule in one place instead of two independent ``if`` statements that
    a later edit could drift apart.
    """
    fields: dict[str, str | None] = {}
    if not isinstance(worktree_root, _NotGiven):
        fields['worktree_root'] = worktree_root
    if not isinstance(worktree_sha_at_dispatch, _NotGiven):
        fields['worktree_sha_at_dispatch'] = worktree_sha_at_dispatch
    return fields


def change_record(
    *,
    deliverable_id: str,
    worktree_sha: str | None,
    commit_sha: str,
    changed_paths: list[str],
    timestamp_iso: str | None = None,
) -> dict[str, Any]:
    """Construct a ``kind=change`` ledger record.

    Written by whichever commit owner made the commit: the phase-5 execute loop
    after each deliverable completes and commits, the boundary settlement per
    attributed group, or the ``workflow-integration-git`` ``commit`` verb for the
    two commits no settlement owns — a ``6-finalize`` commit and a phase-5
    hand-back commit marked ``--record-change``.
    ``commit_sha`` and ``changed_paths`` are git-sourced by the caller
    (from ``git diff-tree`` against the just-produced commit, or its
    first-parent diff for a merge commit) — this constructor
    stores the caller-supplied list VERBATIM; it does NOT compute or re-derive
    changed paths. Self-computed / ``affected_files``-snapshotted paths are
    PROHIBITED at the call site.
    """
    return {
        'kind': KIND_CHANGE,
        'deliverable_id': deliverable_id,
        'commit_sha': commit_sha,
        'changed_paths': list(changed_paths),
        'worktree_sha': worktree_sha,
        'timestamp_iso': timestamp_iso if timestamp_iso is not None else now_utc_iso(),
    }


def job_record(
    *,
    job_id: str,
    plan_id: str,
    fingerprint: str,
    notation: str,
    worktree_sha: str | None,
    exec_path: str | None = None,
    project_path: str | None = None,
    timestamp_iso: str | None = None,
) -> dict[str, Any]:
    """Construct a ``kind=job`` ledger record.

    Written by the ``build-server-client`` skill's ``submit`` verb at submit
    time, this record persists the daemon-assigned ``job_id`` into the plan's
    durable artifacts so a rebuilt or harness-reaped session can RE-ATTACH to an
    in-flight build from plan state alone — it re-issues ``wait`` against the
    recorded ``job_id`` rather than losing the running build. The ``fingerprint``
    is the idempotent-submit digest (plan + command + tree) the daemon's
    scheduler keys on, so a consumer can correlate a ledger row to a specific
    submission; ``notation`` is the executor notation that was dispatched.

    Unlike ``kind=build`` (a completed build outcome) this is a SUBMISSION
    record — the job may still be running — so it carries no ``exit_code`` or
    ``status``. The freshness gate ignores ``kind=job`` entirely (it consumes
    only ``kind=build``); ``kind=job`` rows exist for re-attach and audit.

    ``plan_id`` is a required ``str``, on the same never-null contract as
    :func:`build_record`: a plan-less submission is recorded under the
    ``NO_PLAN`` sentinel. The re-attach lookup matches on that same value, so
    a plan-less submit stays recoverable.

    ``exec_path`` and ``project_path`` are the tree the submitted job builds —
    the two values the client handed the daemon. They are recorded so a later
    ``wait`` reply can NAME the tree it reports on without a daemon-side change:
    the daemon's status payload carries the job's outcome, never its paths, and
    a green result whose tree is unnamed is indistinguishable from a green
    result for another checkout. Both are optional and stay ``None`` for a row
    written before the fields existed, so an old row is readable as "this row
    does not name its tree" rather than as a tree.
    """
    return {
        'kind': KIND_JOB,
        'job_id': job_id,
        'plan_id': plan_id,
        'fingerprint': fingerprint,
        'notation': notation,
        'worktree_sha': worktree_sha,
        'exec_path': exec_path,
        'project_path': project_path,
        'timestamp_iso': timestamp_iso if timestamp_iso is not None else now_utc_iso(),
    }


# ---------------------------------------------------------------------------
# Rewrite mapping — map the rows of rewritten commits onto their counterparts
# ---------------------------------------------------------------------------
#
# A history rewrite (rebase, amend, cherry-pick) gives every replayed commit a
# new SHA. The ledger is keyed by ``commit_sha`` and is pure-append, so a rewrite
# leaves every earlier ``kind=change`` row pointing at a commit that is no longer
# part of HEAD's history and the 5-execute end-marker guard reports the whole
# branch unrecorded. Remapping APPENDS one row per rewritten row that points at
# the rewritten SHA, preserving the original rows: append-only holds, and the
# history of the ledger stays a record of what happened rather than a rewritten
# copy of it.
#
# The mapping has two sources, both legitimate:
#
# * the rewrite knows what it did — a rebase reports its ``pre_sha`` / ``post_sha``
#   and a rewriting step can emit an explicit old-to-new map, which ``--map-file``
#   consumes; and
# * a rewrite performed OUTSIDE this tool (a manual amend, a cherry-pick) has no
#   emitted map, so the mapping is derived from the recorded rows themselves by
#   ``git patch-id``. Patch-id hashes the COMMIT'S PATCH, not its message, so a
#   rebased commit and a message-only amend both match their original. A patch
#   that changed during conflict resolution has no counterpart — it is reported
#   as ``unmapped`` and needs the explicit append path rather than a guessed
#   mapping.

#: The patch-id ``git patch-id`` reports for a commit with an empty diff. It is
#: shared by every empty commit, so it never identifies one, and matching on it
#: would pair unrelated empty commits.
EMPTY_PATCH_ID = '0000000000000000000000000000000000000000'


def _run_git(worktree_root: str | Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run one ``git -C worktree_root`` command without raising on failure."""
    return subprocess.run(
        ['git', '-C', str(worktree_root), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def resolve_commit(worktree_root: str | Path, sha: str) -> str | None:
    """Resolve ``sha`` (full or abbreviated) to a full commit SHA, or ``None``.

    ``None`` means the object is not in this repository: a row written by a
    different worktree, a sha whose objects were garbage-collected. That is not a
    rewrite match, so callers must not treat it as one.
    """
    proc = _run_git(worktree_root, 'rev-parse', '--verify', '--quiet', f'{sha}^{{commit}}')
    if proc.returncode != 0:
        return None
    resolved = proc.stdout.strip()
    return resolved or None


def commit_ancestry(worktree_root: str | Path, sha: str, ref: str = 'HEAD') -> bool | None:
    """Whether ``ref`` can reach ``sha``.

    ``True`` / ``False`` are git's own answers (``merge-base --is-ancestor``
    exits 0 / 1). ``None`` is the third answer a gate must not collapse into
    either: git could not answer at all (a missing object store, an unreadable
    worktree, a SHA this repository does not hold), so nothing was established
    about ancestry. Callers that report a CAUSE must keep the three apart; a
    caller that only needs a positive membership test compares against ``True``.
    """
    proc = _run_git(worktree_root, 'merge-base', '--is-ancestor', sha, ref)
    if proc.returncode == 0:
        return True
    if proc.returncode == 1:
        return False
    return None


def _commit_patch_id(worktree_root: str | Path, sha: str) -> str | None:
    """Return the stable patch-id of one commit, or ``None`` when it has none.

    A commit with an empty diff (or an unreadable one) yields ``None`` rather
    than :data:`EMPTY_PATCH_ID`, because that value is shared by every empty
    commit and cannot identify one.
    """
    show = _run_git(worktree_root, 'show', '--pretty=format:', '--no-ext-diff', '-p', sha)
    if show.returncode != 0:
        return None
    patch = subprocess.run(
        ['git', 'patch-id', '--stable'],
        input=show.stdout,
        capture_output=True,
        text=True,
        check=False,
    )
    if patch.returncode != 0 or not patch.stdout.strip():
        return None
    patch_id = patch.stdout.split()[0]
    return None if patch_id == EMPTY_PATCH_ID else patch_id


def _rev_list(worktree_root: str | Path, rev_range: str) -> list[str]:
    """Return the commit SHAs in ``rev_range``, or ``[]`` when it cannot be read."""
    proc = _run_git(worktree_root, 'rev-list', rev_range)
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _split_sha_pair(line: str) -> tuple[str, str] | None:
    """Split one ``old new`` / ``old:new`` / ``old=new`` map line."""
    for separator in (':', '='):
        if separator in line:
            old, _, new = line.partition(separator)
            if old.strip() and new.strip():
                return old.strip(), new.strip()
            return None
    parts = line.split()
    if len(parts) == 2:
        return parts[0], parts[1]
    return None


def parse_sha_map_text(text: str) -> dict[str, str]:
    """Parse an old-to-new SHA map from JSON or line-oriented text.

    Accepts the JSON object ``--emit-map`` writes (``{"old": "new", ...}``), and
    the human form the rewriting step may hand-write: one pair per line, as
    ``old new``, ``old:new`` or ``old=new``. Blank lines and ``#`` comments are
    ignored. A line that does not name two SHAs raises instead of being dropped:
    the map is an explicit assertion, and silently discarding part of it would
    turn a typo into a clean no-op that reports success and repairs nothing.
    """
    stripped = text.strip()
    if not stripped:
        return {}
    if stripped.startswith('{'):
        parsed = json.loads(stripped)
        if not isinstance(parsed, dict):
            raise ValueError('a SHA map JSON document must be an object of old-to-new pairs')
        return {
            str(old).strip(): str(new).strip() for old, new in parsed.items() if str(old).strip() and str(new).strip()
        }
    mapping: dict[str, str] = {}
    for line in stripped.splitlines():
        candidate = line.strip()
        if not candidate or candidate.startswith('#'):
            continue
        pair = _split_sha_pair(candidate)
        if pair is None:
            raise ValueError(f'unparseable SHA map line (expected old new, old:new or old=new): {candidate!r}')
        mapping[pair[0]] = pair[1]
    return mapping


def remap_record(
    *,
    source: dict[str, Any],
    new_commit_sha: str,
    worktree_sha: str | None,
    timestamp_iso: str | None = None,
) -> dict[str, Any]:
    """Construct the mapped ``kind=change`` row for one rewritten commit.

    The source row is preserved field-for-field (``deliverable_id``,
    ``changed_paths`` and any other recorded fact), except for the identity and
    currency fields the remap replaces. ``remapped_from`` is the rewritten row's
    original ``commit_sha``, so the pair is recoverable from the appended row
    alone — a reader never has to diff two rows to learn what was rewritten.
    """
    record = {
        key: value
        for key, value in source.items()
        if key not in ('commit_sha', 'worktree_sha', 'timestamp_iso', 'remapped_from')
    }
    record['commit_sha'] = new_commit_sha
    record['worktree_sha'] = worktree_sha
    record['timestamp_iso'] = timestamp_iso if timestamp_iso is not None else now_utc_iso()
    record['remapped_from'] = str(source.get('commit_sha', '')).strip()
    return record


def _change_rows(path: Path | None) -> list[dict[str, Any]]:
    """Return the ``kind=change`` rows that carry a non-empty ``commit_sha``."""
    return [
        entry
        for entry in read_entries(path)
        if entry.get('kind') == KIND_CHANGE and isinstance(entry.get('commit_sha'), str) and entry['commit_sha'].strip()
    ]


def _derive_patch_id_map(
    worktree_root: str,
    resolved_rows: list[tuple[dict[str, Any], str]],
    old_head: str | None,
    superseded: set[str],
) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Derive ``(old_raw, old_full, new_full)`` pairs by stable patch-id.

    Returns the pairs plus the recorded SHAs left unmapped. An unmapped rewrite
    is a real outcome that needs the explicit append path, not a silent omission:
    a patch that changed during conflict resolution has no counterpart. A SHA in
    ``superseded`` already carries a mapped row, so it is never reported again —
    originals stay in the append-only ledger forever, and a second rewrite would
    otherwise re-report every one of them.
    """
    rewritten = [(row, full) for row, full in resolved_rows if commit_ancestry(worktree_root, full) is False]

    candidate_shas: set[str] = set()
    unscoped: list[str] = []
    if old_head is not None:
        old_head_full = resolve_commit(worktree_root, old_head)
        if old_head_full is not None:
            # Attribute the stale rows to THIS rewrite: a row whose commit is not
            # part of the pre-rewrite head belongs to another history and must
            # not be offered a counterpart, even if a patch-id coincides.
            attributable: list[tuple[dict[str, Any], str]] = []
            for row, full in rewritten:
                if commit_ancestry(worktree_root, full, old_head_full) is True:
                    attributable.append((row, full))
                else:
                    raw = str(row.get('commit_sha', '')).strip()
                    if raw not in superseded:
                        unscoped.append(raw)
            rewritten = attributable
            candidate_shas.update(_rev_list(worktree_root, f'{old_head_full}..HEAD'))
    else:
        for _row, full in rewritten:
            candidate_shas.update(_rev_list(worktree_root, f'{full}..HEAD'))

    new_by_patch: dict[str, str] = {}
    for candidate in sorted(candidate_shas):
        patch_id = _commit_patch_id(worktree_root, candidate)
        # A patch-id seen twice among the candidates is ambiguous: two commits can
        # carry the same patch (a cherry-pick replayed twice), and picking one
        # would guess. Such a commit is never recorded as a target.
        if patch_id is None:
            continue
        if patch_id in new_by_patch:
            new_by_patch[patch_id] = ''
        else:
            new_by_patch[patch_id] = candidate

    pairs: list[tuple[str, str, str]] = []
    unmapped: list[str] = list(unscoped)
    for row, full in rewritten:
        raw = str(row.get('commit_sha', '')).strip()
        patch_id = _commit_patch_id(worktree_root, full)
        new_full = new_by_patch.get(patch_id, '') if patch_id is not None else ''
        if new_full and new_full != full:
            pairs.append((raw, full, new_full))
        elif raw not in superseded:
            unmapped.append(raw)
    return pairs, unmapped


def _row_map_key(
    remapped_from: Any,
    deliverable_id: Any,
    changed_paths: Any,
    commit_sha: Any,
) -> tuple[str, str, tuple[str, ...], str]:
    """The identity a mapped row uses to recognise its own work on a re-run.

    A ``kind=change`` row's recorded facts are ``deliverable_id``,
    ``changed_paths`` and the commit identity; ``worktree_sha`` and
    ``timestamp_iso`` are currency stamps. Two rows can share one old commit AND
    one deliverable while recording different paths, so the key carries the
    sorted path list as well — otherwise the second row would look like an
    already-mapped sibling and lose its facts. The mapped row copies all three
    fields, so the key is derivable from the row itself, with no extra schema.
    """
    paths = changed_paths if isinstance(changed_paths, list) else []
    return (
        str(remapped_from or '').strip(),
        str(deliverable_id or '').strip(),
        tuple(sorted(str(path) for path in paths)),
        str(commit_sha or '').strip(),
    )


def remap_change_rows(
    *,
    worktree_root: str,
    worktree_sha: str | None,
    explicit_map: dict[str, str] | None = None,
    old_head: str | None = None,
    ledger_path: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Append mapped ``kind=change`` rows for rewritten commits.

    ``explicit_map`` (an old-to-new map the rewriting step emitted) is consumed
    verbatim; without it, the map is derived by stable patch-id from the rows
    whose recorded commit is no longer an ancestor of HEAD. ``old_head`` narrows
    the candidate window to commits reachable from HEAD but not from the
    pre-rewrite head, and attributes the derivation to that rewrite's rows — a
    row outside the pre-rewrite head belongs to another history and is reported
    in ``unmapped`` instead of being offered a counterpart.

    A source row that already has a mapped row — same ``remapped_from``,
    ``deliverable_id``, sorted ``changed_paths`` and target commit — is skipped,
    so re-running the verb after an interrupted run appends nothing twice.
    Appending is therefore idempotent at the row level even though the ledger
    itself stays pure-append. Two rows that share one old commit are distinct
    records and each maps once, even when they also share a deliverable.

    Returns ``remap_count`` (rows mapped — appended unless ``dry_run``),
    ``mappings`` (the pairs applied, as ``old_commit_sha`` / ``new_commit_sha``),
    ``unmapped`` (recorded SHAs with no counterpart, plus explicit-map keys that
    name no recorded row) and ``ledger_path``.
    """
    rows = _change_rows(ledger_path)
    resolved_rows: list[tuple[dict[str, Any], str]] = []
    unresolved: list[str] = []
    for row in rows:
        raw_sha = str(row.get('commit_sha', '')).strip()
        full = resolve_commit(worktree_root, raw_sha)
        if full is None:
            unresolved.append(raw_sha)
        else:
            resolved_rows.append((row, full))
    existing_pairs = {
        _row_map_key(
            row.get('remapped_from'),
            row.get('deliverable_id'),
            row.get('changed_paths'),
            row.get('commit_sha'),
        )
        for row in rows
        if row.get('remapped_from')
    }
    superseded = {old for old, _deliverable, _paths, _new in existing_pairs}
    by_full: dict[str, list[dict[str, Any]]] = {}
    for row, full in resolved_rows:
        by_full.setdefault(full, []).append(row)

    if explicit_map is not None:
        pairs: list[tuple[str, str, str]] = []
        unmapped: list[str] = []
        for old_raw, new_raw in explicit_map.items():
            old_full = resolve_commit(worktree_root, old_raw)
            new_full = resolve_commit(worktree_root, new_raw)
            if old_full is None:
                unresolved.append(old_raw.strip())
            elif new_full is None:
                unmapped.append(old_raw.strip())
            elif old_full != new_full:
                pairs.append((old_raw.strip(), old_full, new_full))
        # An explicit map may cover only part of the branch. Report the recorded
        # rows it left stale, so a partial map is not a silent partial repair —
        # `unmapped` means the same thing on both branches.
        covered = {old_full for _old, old_full, _new in pairs}
        for row, full in resolved_rows:
            if full in covered or commit_ancestry(worktree_root, full) is not False:
                continue
            raw = str(row.get('commit_sha', '')).strip()
            if raw not in superseded:
                unmapped.append(raw)
    else:
        pairs, unmapped = _derive_patch_id_map(worktree_root, resolved_rows, old_head, superseded)

    mappings: list[dict[str, str]] = []
    appended = 0
    for old_raw, old_full, new_full in pairs:
        sources = by_full.get(old_full, [])
        if not sources:
            # The explicit map named a commit no ledger row records: there is
            # nothing to remap, and reporting success without naming the key
            # would present a typo'd map as a completed repair.
            unmapped.append(old_raw)
            continue
        for source in sources:
            # The pair key uses the SOURCE ROW's own raw SHA, because that is
            # what `remap_record` writes into `remapped_from`. A hand-written map
            # may name the same commit in its full form while the row carries an
            # abbreviated one; comparing the map key instead would miss the
            # recorded pair and append a duplicate on every re-run.
            source_raw = str(source.get('commit_sha', '')).strip()
            source_pair = _row_map_key(
                source_raw,
                source.get('deliverable_id'),
                source.get('changed_paths'),
                new_full,
            )
            if source_pair in existing_pairs:
                continue
            record = remap_record(
                source=source,
                new_commit_sha=new_full,
                worktree_sha=worktree_sha,
            )
            if not dry_run:
                append_entry(record, ledger_path)
            # Track the pair immediately: two rows can share one old commit (the
            # derivation emits one pair per row), and a later pair would iterate
            # the same siblings again without this update. The key carries the
            # deliverable and the paths as well, because rows for one commit are
            # distinct records and each must be mapped once.
            existing_pairs.add(source_pair)
            appended += 1
            mappings.append({'old_commit_sha': old_raw, 'new_commit_sha': new_full})

    return {
        'status': 'success',
        'remap_count': appended,
        'mappings': mappings,
        'unmapped': list(dict.fromkeys(unmapped)),
        'unresolved': list(dict.fromkeys(unresolved)),
        'dry_run': dry_run,
        'ledger_path': str(ledger_path if ledger_path is not None else resolve_ledger_path()),
    }
