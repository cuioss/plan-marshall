#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The task-start baseline and the script-emitted ``[ARTIFACT]`` channel.

``[OUTCOME]`` was moved into ``manage-tasks finalize-step`` because a
caller-side emission is LOST whenever an execution-context is re-dispatched and
the original agent's working context is discarded before it fires. The
``[ARTIFACT]`` channel sat one paragraph below it in the same standard and was
still PROSE-INSTRUCTED, so it inherited exactly the loss the move was made to
stop. This module is that channel's script-owned half.

⛔ **The diff base had no writer.** A content sweep for ``task_start_sha`` at the
time of this change returned 6 hits over 3 files, ALL of them documentation — no
script read or wrote it, so the standard's "record the SHA at the task's
``in_progress`` transition" instruction named a field nothing produced. Adding a
script-emitted line on top of an absent base would have shipped an inert channel:
script-owned, and still never firing. The writer therefore lands here, in the
same change as the emission, and :func:`capture_task_start_sha` is what makes the
emission reachable at all.

**What the base is, and what it therefore bounds.** The base is the worktree HEAD
observed the first time ``manage-tasks`` sees a task move to ``in_progress``; a
task that has run before and carries none gets the start of the plan's branch
(:func:`plan_branch_start`) instead. Commits fire at the per-deliverable chain
tail, so HEAD does not move while a deliverable's tasks run: the SHA is stable
and correct as a starting point. The consequence a reader must know is that two
tasks of the SAME deliverable share one base, so the later task's artifact list is
a SUPERSET — it re-reports the earlier task's files. That is a property of a SHA
base under per-deliverable commits, not a defect in the diff, and it is stated
rather than hidden.

**The baseline is a validated object id at both ends.** It is persisted only
when it is well-formed and refused when it is not (:func:`is_object_id`), because
the read side passes it to ``git diff`` as an unseparated argument — a persisted
``--output=/path`` was consumed by git as an OPTION and redirected the diff
(CWE-88). The refusal is REPORTED rather than silently skipped, so a corrupted
record does not present as a task that changed nothing.

**Why the diff is against the WORKING TREE, not ``HEAD``.** The standard's
``git diff {base} HEAD`` form is empty for the whole window this channel covers:
a task's edits are uncommitted until the chain-tail commit, so a base..HEAD
comparison at task close sees nothing. The diff here is ``git diff {base}`` —
base commit against the working tree — plus the untracked-file walk, because a
newly created file is untracked and appears in NEITHER form until it is staged.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from _references_core import resolve_base_ref
from constants import FILE_REFERENCES
from file_ops import cwd_checkout_root, get_plan_dir
from plan_logging import log_entry
from worktree_digest import _DIFF_FLAGS, is_object_id, worktree_state_digest

#: The task-record field holding the baseline SHA. Written by
#: :func:`capture_task_start_sha` and by ``update`` (``--status`` on a task that
#: has run before, and ``--task-start-sha``), read by :func:`emit_artifact_lines`
#: and the reversal gate.
TASK_START_SHA_FIELD = 'task_start_sha'

#: Error codes of the baseline refusals. All belong to ``update --task-start-sha``
#: (:func:`recovery_baseline`); ``update --status`` can answer the last one too.
TASK_START_SHA_NOT_FOUND = 'task_start_sha_not_found'
TASK_START_SHA_NOT_ANCESTOR = 'task_start_sha_not_ancestor'
TASK_START_SHA_AFTER_BRANCH_START = 'task_start_sha_after_branch_start'
TASK_START_STATE_UNREADABLE = 'task_start_state_unreadable'

#: The caller prefix's first two segments. The third is the numeric task id — a
#: documented exception to the two-segment ``(bundle:skill)`` convention, so a
#: log reader can attribute each file change to the task that produced it
#: without cross-referencing timestamps. See
#: ``phase-5-execute/standards/workflow.md`` § "Task Completion Emission".
ARTIFACT_CALLER_SKILL = 'plan-marshall:phase-5-execute'


def _git(root: Path, *argv: str) -> str | None:
    """Run one git command under ``root`` and return stdout, or ``None``.

    Every failure mode — git absent, not a repository, an unknown base SHA — is
    a ``None``. The artifact channel is an AUDIT trail: it must never take the
    task-closing call down, and it must never emit a line it could not derive.
    """
    try:
        completed = subprocess.run(
            ['git', '-C', str(root), *argv],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout


def _checkout_root() -> Path:
    """The tree the diff runs against — the pinned worktree during phase-5+."""
    return Path(cwd_checkout_root())


def current_worktree_state_digest(base_sha: str) -> str | None:
    """Return the worktree state digest for ``base_sha`` in the pinned checkout, or ``None``."""
    if not is_object_id(base_sha):
        return None
    return worktree_state_digest(_checkout_root(), base_sha)


def current_diff_bytes(base_sha: str) -> bytes | None:
    """Return the pinned-flag worktree diff bytes against ``base_sha``, or ``None``."""
    if not is_object_id(base_sha):
        return None
    try:
        completed = subprocess.run(
            [
                'git',
                '-C',
                str(_checkout_root()),
                *_DIFF_FLAGS,
                base_sha,
            ],
            capture_output=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout


def current_diff_digest(base_sha: str) -> str | None:
    """Return the SHA-256 of the pinned-flag worktree diff against ``base_sha``, or ``None``."""
    raw = current_diff_bytes(base_sha)
    if raw is None:
        return None
    return hashlib.sha256(raw).hexdigest()


def capture_task_start_sha(task: dict) -> str | None:
    """Record the worktree HEAD on ``task`` as the task's baseline, once.

    Idempotent by construction: a task that already carries a baseline keeps it,
    so a re-entry (a second ``finalize-step``, a repeated
    ``update --status in_progress``) cannot move the base forward and silently
    shrink the artifact list to the edits made after the re-entry.

    Returns the SHA now on the task (existing or newly captured), or ``None``
    when HEAD could not be resolved OR did not resolve to a well-formed object id
    — in which case NOTHING is written, because a task carrying no baseline is an
    honestly-unknown state and a fabricated one would produce a confident, wrong
    artifact list.

    ⛔ An EXISTING value is returned only when it is well-formed. A malformed one
    is neither returned nor overwritten: overwriting would move the base forward
    and silently shrink the artifact list, and returning it would hand a caller a
    value :func:`artifact_messages` is going to refuse. The refusal belongs at
    the read, where it is reported.
    """
    existing = task.get(TASK_START_SHA_FIELD)
    if isinstance(existing, str) and existing.strip():
        return existing.strip() if is_object_id(existing) else None
    head = _git(_checkout_root(), 'rev-parse', 'HEAD')
    if head is None or not is_object_id(head):
        return None
    sha = head.strip()
    task[TASK_START_SHA_FIELD] = sha
    return sha


def recorded_baseline(task: dict) -> str | None:
    """Return the baseline ``task`` carries, or ``None`` when it carries none a diff can be read against.

    A malformed value is no baseline, and neither is a well-formed id that names
    no commit of the repository (a pruned or rewritten one): no diff can be read
    against either, so replacing it with the start of the plan's branch loses
    nothing.

    Raises:
        BaselineRefused: when the repository cannot be read. That does not show
            that the commit is gone, so the stored value is neither confirmed
            nor reported as missing.
    """
    existing = task.get(TASK_START_SHA_FIELD)
    if not isinstance(existing, str) or not is_object_id(existing):
        return None
    return existing if _commit_id(existing) is not None else None


class BaselineRefused(Exception):
    """A baseline that must not be recorded or cannot be read, with the error code of the refusal."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _unreadable(detail: str) -> BaselineRefused:
    return BaselineRefused(TASK_START_STATE_UNREADABLE, f'the start of the plan branch cannot be read: {detail}')


def _probe(*argv: str) -> tuple[int, str]:
    """Run one git command in the checkout and return its exit status and stdout.

    Unlike :func:`_git` it keeps the exit status, because git answers "no" with
    ``1`` and "I could not look" with anything else, and the two must not share
    one refusal.
    """
    try:
        completed = subprocess.run(
            ['git', '-C', str(_checkout_root()), *argv],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise _unreadable(f'git could not run: {exc}') from exc
    if completed.returncode not in (0, 1):
        raise _unreadable(completed.stderr.strip() or f'git {argv[0]} exited {completed.returncode}')
    return completed.returncode, completed.stdout.strip()


def _commit_id(revision: str) -> str | None:
    """Return the full id of the commit ``revision`` names, or ``None`` when there is none."""
    status, out = _probe('rev-parse', '--verify', '--quiet', '--end-of-options', f'{revision}^{{commit}}')
    return out if status == 0 else None


def _is_ancestor(commit: str, descendant: str) -> bool:
    return _probe('merge-base', '--is-ancestor', commit, descendant)[0] == 0


def _references_naming_a_base_branch(plan_id: str) -> dict:
    """Return the plan's references once they are shown to name a base branch.

    ``resolve_base_ref`` reads a missing name as ``main``. A baseline measured
    against a guessed branch could hide a committed change, so the name is
    required here.
    """
    path = get_plan_dir(plan_id) / FILE_REFERENCES
    try:
        references = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise _unreadable(f'{FILE_REFERENCES} could not be read: {exc}') from exc
    name = references.get('base_branch') if isinstance(references, dict) else None
    if not isinstance(name, str) or not name.strip():
        raise _unreadable(f'{FILE_REFERENCES} names no base_branch')
    return dict(references)


def plan_branch_start(plan_id: str) -> str:
    """Return the commit the plan's branch started from: the merge base of HEAD and its base branch.

    Raises:
        BaselineRefused: when the references, the base branch or the repository
            cannot be read, or HEAD shares no commit with the base branch.
    """
    references = _references_naming_a_base_branch(plan_id)
    head = _commit_id('HEAD')
    if head is None:
        raise _unreadable('HEAD names no commit')
    base_ref = resolve_base_ref(None, references, _checkout_root())
    base = _commit_id(base_ref)
    if base is None:
        raise _unreadable(f'the base branch {base_ref} names no commit')
    status, start = _probe('merge-base', head, base)
    if status != 0 or not is_object_id(start):
        raise _unreadable(f'HEAD and the base branch {base_ref} share no commit')
    return start


def recovery_baseline(plan_id: str, supplied: str) -> str:
    """Return the full id of ``supplied`` when it may stand as an opened task's baseline.

    The baseline must not be later than the start of the plan's branch: every
    change committed before it is missing from the diff the reversal check
    reads. An earlier commit only widens that diff.

    Raises:
        BaselineRefused: when the commit does not exist, is not an ancestor of
            HEAD or is later than the branch start, or when that start cannot
            be read.
    """
    start = plan_branch_start(plan_id)
    commit = _commit_id(supplied.strip())
    if commit is None:
        raise BaselineRefused(TASK_START_SHA_NOT_FOUND, f'{supplied.strip()} names no commit in this repository')
    if not _is_ancestor(commit, 'HEAD'):
        raise BaselineRefused(
            TASK_START_SHA_NOT_ANCESTOR,
            f'{commit} is not an ancestor of HEAD, so the task cannot have started from it; '
            f'the plan branch starts at {start}',
        )
    if not _is_ancestor(commit, start):
        raise BaselineRefused(
            TASK_START_SHA_AFTER_BRANCH_START,
            f'{commit} is later than {start}, where the plan branch starts, so the reversal check '
            'would not see what was committed in between',
        )
    return commit


def _message(task_number: int, body: str) -> str:
    return f'[ARTIFACT] ({ARTIFACT_CALLER_SKILL}:{task_number}) {body}'


def artifact_messages(task_number: int, base_sha: str, root: Path | None = None) -> list[str]:
    """Derive one ``[ARTIFACT]`` message per path changed since ``base_sha``.

    The status-code mapping is the one
    ``phase-5-execute/standards/workflow.md`` publishes:

    =============  ==========================================
    Status         Message
    =============  ==========================================
    ``A`` / ``M``  ``Wrote {path}``
    ``D``          ``Deleted {path}``
    ``R*``         ``Renamed {old} -> {new}`` (exactly ONE line — never a
                   delete plus a write, which would leave the audit trail
                   ambiguous about the operation's intent)
    ``C*``         ``Wrote {new}`` (treated as an add)
    =============  ==========================================

    An untracked file is reported as ``Wrote``: it is a file the task created,
    and it appears in no ``git diff`` output until it is staged.

    Returns an empty list when the diff is empty — an empty artifact list is a
    valid outcome (a pre-implemented task, a verification-profile task), and its
    absence from the log is itself the signal.

    Raises:
        ValueError: when ``base_sha`` is not a well-formed git object id (see
            :data:`_OBJECT_ID_RE`). A malformed baseline is REJECTED rather than
            silently skipped: skipping it would render a corrupted record as the
            same empty list an honest no-change task produces, which is the
            could-not-look-versus-nothing-to-look-at conflation this whole module
            exists to avoid. No git command runs on this path.
    """
    if not is_object_id(base_sha):
        raise ValueError(
            f'task_start_sha is not a well-formed git object id: {base_sha!r} — '
            'refusing to pass it to git as an argument'
        )
    root = root or _checkout_root()
    messages: list[str] = []

    # `-M` makes rename detection explicit rather than dependent on the caller's
    # git configuration, so the R-branch below is reachable deterministically.
    # The base is compared against the WORKING TREE (no second revision), which
    # is the only form that sees a task's edits before the chain-tail commit.
    name_status = _git(root, 'diff', '--name-status', '-M', base_sha)
    if name_status is None:
        return []
    for line in name_status.splitlines():
        fields = line.split('\t')
        if len(fields) < 2 or not fields[0]:
            continue
        code = fields[0]
        if code.startswith('R') and len(fields) >= 3:
            messages.append(_message(task_number, f'Renamed {fields[1]} -> {fields[2]}'))
        elif code.startswith('C') and len(fields) >= 3:
            messages.append(_message(task_number, f'Wrote {fields[2]}'))
        elif code.startswith('D'):
            messages.append(_message(task_number, f'Deleted {fields[1]}'))
        else:
            messages.append(_message(task_number, f'Wrote {fields[1]}'))

    untracked = _git(root, 'ls-files', '--others', '--exclude-standard')
    if untracked:
        for path in untracked.splitlines():
            if path.strip():
                messages.append(_message(task_number, f'Wrote {path.strip()}'))

    return messages


def emit_artifact_lines(plan_id: str, task_number: int, task: dict) -> list[str]:
    """Emit the task's ``[ARTIFACT]`` work-log lines and return them.

    Emits nothing — and returns an empty list — when the task carries no
    baseline. That is the honest state for a task whose ``in_progress``
    transition ``manage-tasks`` never observed (an externally hand-edited task
    record, or a run predating this field); reporting an artifact list derived
    from a guessed base would be worse than reporting none.

    A MALFORMED baseline is a third state and is reported rather than shared with
    the absent one: :func:`artifact_messages` refuses it before any git call, and
    the refusal is written to the work log as an ERROR naming the rejected value,
    so a corrupted record is VISIBLE instead of presenting as a task that changed
    nothing. The task-closing call still returns normally — the artifact channel
    is an audit trail and must never take it down.
    """
    base_sha = task.get(TASK_START_SHA_FIELD)
    if not isinstance(base_sha, str) or not base_sha.strip():
        return []
    try:
        messages = artifact_messages(task_number, base_sha.strip())
    except ValueError as exc:
        log_entry(
            'work',
            plan_id,
            'ERROR',
            f'[ARTIFACT] ({ARTIFACT_CALLER_SKILL}:{task_number}) refused — {exc}',
        )
        return []
    for message in messages:
        log_entry('work', plan_id, 'INFO', message)
    return messages
