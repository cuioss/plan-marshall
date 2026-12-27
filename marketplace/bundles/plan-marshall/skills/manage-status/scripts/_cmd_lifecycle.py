#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Lifecycle command handlers for manage-status: create, transition, archive, delete-plan.
"""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any, NamedTuple

from _criteria_snapshot import functional_review_drop_reason, open_criteria, read_snapshot
from _handshake_commands import cmd_capture, cmd_verify
from _invariants import (
    _BLOCKING_BOUNDARIES,
    BlockingFindingsPresent,
    assert_finalize_findings_clean,
    read_blocked_task_ids,
)
from _lessons_query import RESTORE_ACTIONS
from _plan_parsing import parse_document_sections
from _short_description import derive_short_description
from _status_core import (
    _surface_drive,
    get_archive_dir,
    get_status_path,
    in_progress_phases,
    log_entry,
    normalize_metadata,
    now_utc_iso,
    require_status,
    require_valid_plan_id,
    write_status,
)
from constants import (
    PHASE_STATUS_DONE,
    PHASE_STATUS_IN_PROGRESS,
    PHASE_STATUS_PENDING,
)
from file_ops import get_plan_dir, get_tracked_config_dir

# Result-status values that indicate the strict-verify gate refuses to advance.
# Mirrors the ``--strict`` exit-1 conditions in ``phase_handshake.py`` main()
# so the inline guard in ``cmd_transition`` and the CLI exit-code wrapper in
# ``manage_status.py`` main() treat the same situations as boundary refusals.
# Single source of truth — both consumers import this name; do not duplicate
# the literal set.
#
# ``worktree_dirty_at_boundary`` and ``worktree_unreadable_at_boundary`` are a PAIR:
# one tree-state question, two structurally different answers (read-and-dirty vs
# never-read). BOTH must be members. A new code split out of an existing one but left
# out of this set silently degrades the boundary guard from fail-closed to fail-open —
# ``verify_blocks_transition`` would return False for it, so the transition would
# proceed and the CLI wrapper would exit 0 on a refusal the guard actually raised.
#
# ``phase_end_markers_missing`` and ``execute_commits_unrecorded`` are a second PAIR
# over a different question — whether the 5-execute deliverable commits reached the
# change-ledger (both recorded by :func:`_phase_end_marker_refusal`). The split is
# load-bearing for the same reason: ``missing`` means the marker store could not be
# read at all (nothing enumerated, so no commit list is published), while
# ``unrecorded`` means both sides were read and named branch commits carry no
# ``kind=change`` row (enumerated in ``unrecorded_commits``). Reporting one code for
# both would send the reader to the wrong remedy — repairing ledger readability vs
# running the Step 10a settlement bookkeeping — and dropping either from this set
# fails the guard open for it.
VERIFY_REFUSAL_ERRORS = frozenset(
    {
        'worktree_unresolved',
        'worktree_metadata_drift',
        'main_checkout_dirtied_during_plan',
        'worktree_dirty_at_boundary',
        'worktree_unreadable_at_boundary',
        'main_capture_read_the_worktree',
        'phase_end_markers_missing',
        'execute_commits_unrecorded',
        'branch_range_unresolvable',
        'phase_boundary_unstamped',
        'blocked_tasks_hold_phase',
        'blocked_tasks_unreadable',
    }
)

#: Refusal code of the 5-execute boundary while a task is ``blocked``: its
#: verification rounds have ended and the operator decides. The payload names
#: the tasks in ``blocked_ids``.
BLOCKED_TASKS_HOLD_PHASE = 'blocked_tasks_hold_phase'

#: Refusal code when the task store could not be read for blocked tasks. A PAIR
#: with the code above over one question: read-and-blocked against never-read.
#: The payload carries NO ``blocked_ids`` key, because nothing was enumerated.
BLOCKED_TASKS_UNREADABLE = 'blocked_tasks_unreadable'

#: Refusal code when the 5-execute end-marker store (the change-ledger's
#: ``kind=change`` rows) could not be read while branch commits exist. Fail-closed:
#: an unreadable store cannot prove every deliverable commit was recorded.
#: The payload carries NO ``unrecorded_commits`` key — nothing was enumerated from
#: the store side, so an empty list there would be a measured-zero claim about rows
#: nobody read, byte-identical to full coverage.
PHASE_END_MARKERS_MISSING_ERROR = 'phase_end_markers_missing'

#: Refusal code when the marker store WAS read and named worktree-branch commits
#: carry no ``kind=change`` row. The payload enumerates them in
#: ``unrecorded_commits`` alongside ``recorded_count`` / ``branch_commit_count``.
EXECUTE_COMMITS_UNRECORDED_ERROR = 'execute_commits_unrecorded'

#: Refusal code when the worktree-branch commit range itself could not be
#: established (no base ref resolves, ``git merge-base`` / ``git rev-list``
#: failed). Fail-closed: an unestablished range cannot prove every deliverable
#: commit was recorded, so entry without the comparison is the silent skip.
#: The payload carries NO ``unrecorded_commits`` key — nothing was enumerated
#: from the git side, so an empty list there would be a measured-zero claim
#: about a range nobody computed, byte-identical to full coverage.
BRANCH_RANGE_UNRESOLVABLE_ERROR = 'branch_range_unresolvable'

#: Refusal code when a transition would advance past a phase whose metrics boundary is
#: HALF-STAMPED — the phase carries a ``start_time`` and no ``end_time``. The boundary
#: was opened and never closed, so a whole phase's attribution would be dropped
#: silently (the PLAN-41 case: `4-plan` no end, `5-execute` no start). The remedy is
#: the ``manage-metrics phase-boundary`` stamp, never a retry of the transition.
PHASE_BOUNDARY_UNSTAMPED_ERROR = 'phase_boundary_unstamped'

#: The change-ledger artifact name, relative to a checkout's tracked-config directory.
#: The owner of the path is ``_ledger_core.resolve_ledger_path``; this literal names the
#: same FILE inside a specific checkout, which that resolver cannot express because it
#: resolves from the process cwd.
_LEDGER_ARTIFACT = Path('work') / 'change-ledger.jsonl'

#: The per-phase file ``manage-metrics`` persists. Read here for the ``start_time`` /
#: ``end_time`` boundary markers ONLY — the format and every other field are owned by
#: ``manage-metrics`` (see its ``standards/data-format.md``).
_METRICS_FILE = 'work/metrics.toon'

# Phases whose COMPLETION arms the finalize blocking-findings state assertion
# (:func:`_finalize_findings_refusal`).
#
# Deliberately DISTINCT from ``_invariants._BLOCKING_BOUNDARIES`` even though
# both currently hold ``{'6-finalize'}``. The two answer different questions and
# are read against different operands:
#
# - ``_BLOCKING_BOUNDARIES`` names the phase being ENTERED. It is the handshake's
#   own vocabulary — the boundary at which a pending actionable finding makes
#   ``_capture_pending_findings_blocking_count`` raise — and here it gates the
#   strict-verify guard on ``next_phase``.
# - ``_COMPLETION_GUARD_PHASES`` names the phase being COMPLETED. Reaching the
#   END of one of these phases is what arms the completion assertion, tested
#   against ``args.completed`` (and, in ``cmd_archive``, against the plan's
#   still-active ``current_phase``).
#
# Sharing one name for both let a change made for one meaning silently retarget
# the other: adding a phase to the entry set would have armed the completion
# assertion for it too, with nothing at either call site to reveal the coupling.
# The equal value today is a coincidence of this project's phase list, not a
# relationship — so the two are separate constants and neither is derived from
# the other.
_COMPLETION_GUARD_PHASES: frozenset[str] = frozenset({'6-finalize'})

#: The creation date on/after which a plan MUST freeze its criteria before leaving
#: ``3-outline``. A plan created before it predates the freeze and is exempt.
SNAPSHOT_REQUIRED_AFTER = '2026-10-18'

#: ``archive --reason`` values that ASSERT the plan completed. An archive carrying one
#: of these takes the same gated path as an archive with no reason at all — the
#: ``phases_unexaminable`` refusal and the finalize blocking-findings assertion —
#: because a reason that claims completion is exactly the close that gate guards.
#: The reason vocabulary itself stays open: every value NOT in this set is a
#: deliberate non-completion close (abandonment, low confidence, cleanup) and keeps
#: the exemption, reported through :func:`_exempt_archive_findings_report`.
#: Members are stored in canonical form and matched against
#: :func:`_normalize_archive_reason`, so a spelling variant is gated too.
_COMPLETION_ASSERTING_ARCHIVE_REASONS: frozenset[str] = frozenset({'normal_completion'})

#: The ``error`` code ``cmd_archive`` returns for a ``--reason`` that is empty or
#: whitespace-only. Such a value names no reason at all, yet it is not ``None`` —
#: so before this refusal existed it slipped past the ``reason is None`` gate test
#: and took the reason-EXEMPT path, disarming the completion gate without stating
#: any decision.
ARCHIVE_REASON_EMPTY_ERROR = 'invalid_archive_reason'


def _normalize_archive_reason(reason: str) -> str:
    """Return the canonical comparison form of an archive ``--reason``.

    Strip surrounding whitespace and casefold, so ``' normal_completion'`` and
    ``'Normal_Completion'`` are recognised as the completion-asserting reason they
    spell. The membership test against :data:`_COMPLETION_ASSERTING_ARCHIVE_REASONS`
    reads this form; an exact-match test let every spelling variant of a
    completion-asserting reason bypass the gate it is meant to take.
    """
    return reason.strip().casefold()


#: The literal ``pending_actionable_count`` carries when the pending-findings query was
#: unevaluable. Deliberately a string, never ``0``: an unevaluable count published as
#: zero would be byte-identical to a store that was read and found clean.
PENDING_COUNT_UNEVALUABLE = 'unevaluable'

#: The stable anchor key this site publishes for the phase-transition mailbox
#: check-point. It is the same token the ``## Mailbox check-point roster`` in
#: ``ref-workflow-architecture/standards/phase-lifecycle.md`` carries as that
#: row's first backticked value, so the roster and the executing site name ONE
#: check-point rather than two spellings of it. The roster is the SOLE
#: enumeration of the check-point set; this constant is one member's key and is
#: deliberately not a second enumeration of the set.
MAILBOX_CHECKPOINT_KEY = 'phase-transition'

#: The closed vocabulary the transition payload's ``mailbox.probe`` field
#: reports: WHETHER the mailbox read verb was reached at all.
#:
#: Deliberately SEPARATE from the reader's own ``mailbox_state``, which reports
#: what the read SAW. The two answer different questions, and merging them would
#: let *this plan belongs to no epic, so there is no mailbox* share a
#: representation with *the mailbox was listed and held nothing*. That collapse
#: is precisely what ``_orchestrator_inbox.MAILBOX_STATES`` exists to prevent on
#: the reader's side, so the probe does not re-introduce it on the consumer's.
#:
#: - ``read`` — the read verb ran. ``state`` and the three counts ride the same
#:   block and carry its verdict verbatim.
#: - ``not_orchestrated`` — the plan's ``request.md`` provenance pointer names no
#:   orchestrator plan spec, so the plan has no epic and therefore no mailbox. A
#:   MEASURED fact about the plan, not a failure to look.
#: - ``unresolved`` — the probe could not reach the read verb at all: the
#:   provenance could not be read, the reader could not be imported, the read
#:   refused the address, or the probe raised and was contained. NOTHING was
#:   established about the mailbox.
MAILBOX_PROBE_READ = 'read'
MAILBOX_PROBE_NOT_ORCHESTRATED = 'not_orchestrated'
MAILBOX_PROBE_UNRESOLVED = 'unresolved'

#: The whole probe vocabulary, in reporting order. Consumers assert against this
#: tuple rather than re-listing the literals.
MAILBOX_PROBES: tuple[str, ...] = (
    MAILBOX_PROBE_READ,
    MAILBOX_PROBE_NOT_ORCHESTRATED,
    MAILBOX_PROBE_UNRESOLVED,
)

#: The probe outcomes under which NO mailbox was enumerated — derived by
#: subtraction from the whole vocabulary rather than re-listed, so a member added
#: above cannot silently default into the looked-and-found-nothing reading. This
#: mirrors the derivation ``_orchestrator_inbox.MAILBOX_COULD_NOT_LOOK_STATES``
#: applies to the reader's own states, for the same reason.
MAILBOX_PROBE_DID_NOT_READ: frozenset[str] = frozenset(MAILBOX_PROBES) - {MAILBOX_PROBE_READ}


def _resolve_mailbox_checkpoint(plan_id: str) -> dict[str, Any]:
    """Resolve the plan's epic address and read its mailbox through the read verb.

    The working half of :func:`_mailbox_checkpoint`; that function is the
    containment boundary and this one is free to let an unexpected failure
    propagate into it.

    **It resolves no address of its own.** The epic half comes from the
    provenance pointer ``phase-1-init`` already recorded in ``request.md``,
    classified by the channel's OWN ``classify_source_id``; the mailbox path is
    then composed by the read verb through the channel's single
    ``(epic_slug, plan_id)`` address. This function therefore introduces no
    second resolver — it supplies the two identifiers and reports what came back.

    The count keys are OMITTED rather than zeroed on every branch that did not
    reach a read, so no consumer can take a measured zero off a probe that
    measured nothing.
    """
    block: dict[str, Any] = {'checkpoint': MAILBOX_CHECKPOINT_KEY}
    try:
        # Lazy, and guarded: the reader lives in the plan-orchestrator script
        # directory, which is on the path under the generated executor and under
        # the test harness but need not be in every embedding context. Mirrors
        # the deferred ``_lessons_io`` import in ``_restore_lesson_from_plan_dir``.
        from _orchestrator_inbox import classify_source_id, cmd_inbox_read
    except ImportError as exc:
        block['probe'] = MAILBOX_PROBE_UNRESOLVED
        block['reason'] = f'the mailbox reader could not be imported, so no mailbox was consulted: {exc}'
        return block

    try:
        request_text = (get_plan_dir(plan_id) / 'request.md').read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as exc:
        block['probe'] = MAILBOX_PROBE_UNRESOLVED
        block['reason'] = f'request.md could not be read, so the plan has no resolvable provenance: {exc}'
        return block

    # ``parse_document_sections`` is the reader ``manage-plan-documents request
    # read`` uses: it promotes the ``source_id: <value>`` header line of a real
    # ``request.md`` — which opens with an HTML comment and a ``# Request:``
    # heading — to a virtual section. A ``key=value`` front-matter parser stops
    # at that heading and yields an empty pointer for every orchestrated plan.
    classification = classify_source_id(parse_document_sections(request_text).get('source_id', ''))
    if not classification.orchestrated or not classification.epic:
        block['probe'] = MAILBOX_PROBE_NOT_ORCHESTRATED
        block['reason'] = (
            f'request.md source_id is not an orchestrator plan-spec pointer '
            f'(detection={classification.detection}), so this plan has no epic and no mailbox'
        )
        return block

    read = cmd_inbox_read(argparse.Namespace(slug=classification.epic, plan_id=plan_id))
    if read.get('status') != 'success':
        # The read verb is fail-open about everything it LOOKS at and fail-closed
        # about the address it is handed, so this branch is the refused address —
        # a fact about the identifiers, never a verdict about the mailbox.
        block['probe'] = MAILBOX_PROBE_UNRESOLVED
        block['epic'] = classification.epic
        block['reason'] = (
            f'the mailbox read refused the address ({read.get("error", "unknown")}): {read.get("message", "")}'
        )
        return block

    block['probe'] = MAILBOX_PROBE_READ
    block['epic'] = classification.epic
    block['state'] = read['mailbox_state']
    block['count'] = read['count']
    block['live_count'] = read['live_count']
    block['invalid_count'] = read['invalid_count']
    return block


def _mailbox_checkpoint(plan_id: str) -> dict[str, Any]:
    """Return the transition payload's ``mailbox`` block — additive, never a gate.

    The phase-transition half of the mailbox check-point pair rostered in
    ``ref-workflow-architecture/standards/phase-lifecycle.md`` § "Mailbox
    check-point roster". A phase transition is one of the two moments a running
    plan changes hands, so it is where a message DELIVERED to that plan while it
    was running can first be noticed.

    **This function is the containment boundary, and that is its only job.** The
    probe inherits the mailbox reader's fail-open contract IN FULL rather than
    restating it: the read verb never raises, and everything reached before it
    is contained here, so there is no branch on which this function raises and
    no branch on which it can refuse a transition. A mailbox is an advisory side
    channel, so a plan blocked by an advisory it could not read would be
    strictly worse off than one that never had the channel at all.

    The blanket ``except`` is deliberate and is what the fail-open contract
    means here: the probe is advisory, so ANY failure of it — including one
    nobody anticipated — must degrade this block rather than propagate into a
    transition that has nothing to do with the mailbox. The contained exception
    is NAMED in ``reason`` rather than swallowed, so a failing probe stays
    visible instead of passing as an absent mailbox.

    Returns:
        The ``mailbox`` block: ``checkpoint`` (the roster anchor key) and
        ``probe`` (one of :data:`MAILBOX_PROBES`) on every branch, plus the
        reader's ``state`` / ``count`` / ``live_count`` / ``invalid_count`` on
        the ``read`` branch alone, and a ``reason`` naming the shortfall on each
        member of :data:`MAILBOX_PROBE_DID_NOT_READ`.
    """
    try:
        return _resolve_mailbox_checkpoint(plan_id)
    except Exception as exc:
        return {
            'checkpoint': MAILBOX_CHECKPOINT_KEY,
            'probe': MAILBOX_PROBE_UNRESOLVED,
            'reason': f'the mailbox probe raised and was contained: {exc.__class__.__name__}: {exc}',
        }


def _clean_tree_refusal(plan_id: str, status: dict[str, Any]) -> dict[str, Any] | None:
    """Clean-tree post-condition for guarded boundaries (5-execute → 6-finalize).

    When the plan runs in an isolated worktree (``metadata.use_worktree``
    truthy), the working tree at ``metadata.worktree_path`` MUST be clean
    before the transition into a blocking boundary is allowed: every
    per-deliverable commit belongs to the phase-5-execute envelope's Step 10a
    chain-tail, so uncommitted edits at the boundary mean a commit obligation
    was skipped. Returns ``None`` when the transition may proceed.

    Two structurally different conditions refuse here, and each reports its OWN
    code:

    - ``worktree_unreadable_at_boundary`` — ``git status`` itself failed, so the tree
      was never read. The gate fails closed because an unreadable tree cannot be
      PROVEN clean; that is not a claim the tree is dirty. No ``dirty_files`` key is
      published, because nothing was enumerated.
    - ``worktree_dirty_at_boundary`` — the tree WAS read and carries uncommitted
      changes, enumerated in ``dirty_files``.

    Both are members of :data:`VERIFY_REFUSAL_ERRORS`, so both block the transition
    and both drive the CLI exit-1 wrapper; the split changes which condition is
    NAMED, never whether it refuses. Reporting one code for both sent the reader to
    the wrong remedy: a dirty tree needs the boundary settlement commit, whereas an
    unreadable one needs the worktree itself repaired.
    """
    metadata = normalize_metadata(status)
    if not metadata.get('use_worktree'):
        return None
    worktree_path = metadata.get('worktree_path')
    if not worktree_path:
        # Resolvability is asserted by the strict-verify guard that runs
        # before this gate (``worktree_unresolved``); an empty path here
        # means the verify guard already owns the refusal path.
        return None

    proc = subprocess.run(
        ['git', '-C', worktree_path, 'status', '--porcelain'],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        # Fail closed: an unreadable tree cannot be proven clean. Deliberately NOT the
        # dirty code — nothing was read, so reporting this as "dirty" names a condition
        # nobody observed and points the reader at the wrong remedy. ``dirty_files`` is
        # OMITTED rather than sent as ``[]``: an empty list here would be a measured-zero
        # claim about a tree that was never enumerated, byte-identical to what a
        # genuinely clean read would have produced.
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'worktree_unreadable_at_boundary',
            'message': (
                f'git status failed in worktree {worktree_path} '
                f'(exit {proc.returncode}): {proc.stderr.strip()} — '
                'cannot prove the tree is clean; refusing to transition.'
            ),
        }

    if not proc.stdout.strip():
        return None

    # Split the RAW stdout — a global .strip() would eat the leading space
    # of the first line's "XY " porcelain status prefix (e.g. " M src.py")
    # and shift the fixed 3-char slice into the path.
    dirty_files = [line[3:] for line in proc.stdout.splitlines() if len(line) > 3]
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': 'worktree_dirty_at_boundary',
        'dirty_files': dirty_files,
        'message': (
            f'Worktree {worktree_path} has {len(dirty_files)} uncommitted '
            'change(s) at a guarded phase boundary. Every per-deliverable '
            'commit is owned by phase-5-execute Step 10a — run the boundary '
            'settlement commit, then retry the transition.'
        ),
    }


def _branch_commit_shas(worktree_path: str, base_branch: str) -> list[str] | None:
    """Return the worktree-branch commits since the branch diverged from base.

    Resolves the divergence point as ``git merge-base HEAD {ref}`` trying the REMOTE
    tracking ref ``origin/{base_branch}`` first and the local ``{base_branch}`` second,
    then lists ``git rev-list {merge_base}..HEAD`` (oldest first). Returns ``None``
    when the range cannot be established (no base ref, git failure) — the caller
    treats that as a fail-closed refusal (``branch_range_unresolvable``), never as
    unevaluable pass-through: an unestablished range is not evidence of recorded work.

    REMOTE FIRST, deliberately. A local base branch is only as fresh as the last
    fetch, and a stale one moves the divergence point OLDER than the true fork —
    pulling already-landed base commits into the range, where they necessarily
    carry no ``kind=change`` row and the guard reports a fully-recorded branch as
    unrecorded. The remote tracking ref is what the base branch actually was when
    the branch was cut; the local ref stays the fallback for a checkout that has
    no remote configured.
    """
    merge_base: str | None = None
    for ref in (f'origin/{base_branch}', base_branch):
        proc = subprocess.run(
            ['git', '-C', worktree_path, 'merge-base', 'HEAD', ref],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            merge_base = proc.stdout.strip().splitlines()[0].strip()
            break
    if merge_base is None:
        return None
    proc = subprocess.run(
        ['git', '-C', worktree_path, 'rev-list', '--reverse', f'{merge_base}..HEAD'],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _sha_is_recorded(branch_sha: str, recorded: set[str]) -> bool:
    """Return True when a branch SHA has a matching ledger row.

    ``git rev-list`` always yields full 40-character SHAs while a
    ``kind=change`` row may carry an abbreviated SHA written by an older
    Step 10a settlement (``git rev-parse --short`` or a short
    ``--pretty`` form). Exact set membership then reports the commit as
    unrecorded and the 5-execute boundary refuses with
    ``execute_commits_unrecorded`` for work that was recorded. A ledger
    value matches when it equals the branch SHA or when one is a prefix
    of the other — the abbreviated form is always a leading prefix of
    the full form. Prefixes shorter than 7 characters never match: git
    itself refuses to abbreviate below that floor, so a shorter match
    would be a collision, not evidence of recording.
    """
    normalized_branch = branch_sha.strip()
    if normalized_branch in recorded:
        return True
    for candidate in recorded:
        normalized_candidate = candidate.strip()
        if len(normalized_branch) < 7 or len(normalized_candidate) < 7:
            continue
        if normalized_branch.startswith(normalized_candidate):
            return True
        if normalized_candidate.startswith(normalized_branch):
            return True
    return False


def _sha_is_ancestor_of_head(worktree_path: str, sha: str) -> bool | None:
    """Whether ``sha`` is reachable from HEAD, or ``None`` when git cannot answer.

    Delegates to the single shared implementation in ``_ledger_core`` — the same
    predicate the remap derives its map with — so the guard and the repair cannot
    disagree about what "no longer an ancestor" means. ``None`` is the third
    answer: the probe could not reach git, so ancestry was never established.
    Collapsing it into ``False`` would let an unreadable worktree be reported as
    a proven rewrite.
    """
    try:
        from _ledger_core import commit_ancestry
    except ImportError:
        return None
    return commit_ancestry(worktree_path, sha)


def _ready_to_run(parts: list[str]) -> str:
    """Compose one copy-pasteable invocation from its argv parts."""
    return ' '.join(shlex.quote(part) for part in parts)


#: The prefix every remedy invocation shares — the executor form the guard
#: reports, never a direct script path. ``shlex.quote`` is applied per part, so a
#: worktree path carrying a space stays one argument when the caller runs it.
_EXECUTOR_PREFIX = ('python3', '.plan/execute-script.py', 'plan-marshall:manage-change-ledger:manage-change-ledger')

#: The values the boundary cannot know: which deliverable a missing commit
#: belongs to, and the paths that commit changed. They are left as literal
#: placeholders rather than omitted, because ``--deliverable-id`` is required and
#: ``--changed-paths`` is the git-sourced fact the ledger must record — omitting
#: either yields a row that is wrong (an empty path list) or an invocation
#: argparse rejects. Calling that "ready-to-run" without saying so would be false,
#: so every message that carries this invocation says to replace both.
_DELIVERABLE_ID_PLACEHOLDER = 'DELIVERABLE_ID'
_CHANGED_PATHS_PLACEHOLDER = 'CHANGED_PATHS'

_REPLACE_PLACEHOLDERS = (
    f'replace {_DELIVERABLE_ID_PLACEHOLDER} and {_CHANGED_PATHS_PLACEHOLDER} '
    "with the missing commit's deliverable and git-sourced paths"
)


def _remap_invocation(worktree_path: str) -> str:
    """The ready-to-run remap invocation for a rewritten branch."""
    return _ready_to_run([*_EXECUTOR_PREFIX, 'remap', '--worktree-root', worktree_path])


def _append_invocation(worktree_path: str, commit_sha: str) -> str:
    """The append invocation for one missing commit.

    ``--deliverable-id`` and ``--changed-paths`` carry their documented
    placeholders rather than guessed values: the boundary knows the commit has no
    row, but not which deliverable produced it or which paths it touched. Both
    flags are mandatory facts on a ``kind=change`` row, so omitting them would
    either be rejected by argparse or record an empty path list — the placeholder
    plus :data:`_REPLACE_PLACEHOLDERS` in the message is the only honest form.
    """
    return _ready_to_run(
        [
            *_EXECUTOR_PREFIX,
            'append',
            '--kind',
            'change',
            '--deliverable-id',
            _DELIVERABLE_ID_PLACEHOLDER,
            '--commit-sha',
            commit_sha,
            '--changed-paths',
            _CHANGED_PATHS_PLACEHOLDER,
            '--worktree-root',
            worktree_path,
        ]
    )


def _rewrite_evidence(
    worktree_path: str,
    unrecorded: list[str],
    branch_shas: list[str],
    recorded: set[str],
) -> tuple[bool, bool]:
    """Return ``(is_rewrite, any_row_stale)`` for the unrecorded set.

    Two conditions identify a rewrite rather than a skipped settlement:

    - the unrecorded set is the WHOLE branch — no recorded row matches any branch
      commit; or
    - every recorded row's commit is no longer an ancestor of HEAD — the ledger
      describes a history HEAD replaced.

    A ``bookkeeping_gap`` beside at least one stale row is the MIXED state: part
    of the branch is recorded, part is missing, and at least one recorded row is
    a rewritten commit. ``any_row_stale`` reports it, so that state can carry the
    remap remedy beside the append one even though it is not the rewrite
    signature.

    No condition proves the CAUSE: the ledger is shared, so the whole-branch
    state is equally a rewrite and a settlement that never ran, and the
    all-stale state says only that the rows describe a history HEAD does not.
    The caller therefore never asserts which of the two happened. A row whose
    ancestry probe could not be answered makes staleness unproven, so it never
    counts as stale.

    The prefix rule in :func:`_sha_is_recorded` does not absorb any of this: it
    compares a row's SHA against a branch SHA as a prefix, and a rewritten
    commit's new SHA shares no prefix with the old one, so a rebase, amend or
    cherry-pick is always a mismatch under that rule.
    """
    every_row_stale = True
    any_row_stale = False
    for sha in recorded:
        answer = _sha_is_ancestor_of_head(worktree_path, sha)
        if answer is False:
            any_row_stale = True
        else:
            every_row_stale = False
    whole_branch = bool(unrecorded) and len(unrecorded) == len(branch_shas)
    return (bool(whole_branch or every_row_stale), any_row_stale)


def _plan_checkout_root(plan_id: str) -> str | None:
    """Return the checkout that OWNS ``plan_id``'s directory, or ``None``.

    Proved by git — ``rev-parse --show-toplevel`` from the plan directory — rather
    than assumed from a path depth, because the base directory a caller configures
    need not sit at ``<checkout>/.plan/local/plans``. A plan with no dedicated
    worktree runs in this checkout, so this is also the tree whose branch the
    5-execute end-marker guard enumerates and whose ledger it reads. The process cwd
    is the fallback when the plan directory itself cannot answer.
    """
    try:
        plan_dir = get_plan_dir(plan_id)
    except Exception:
        return None
    for target in (str(plan_dir), '.'):
        proc = subprocess.run(
            ['git', '-C', target, 'rev-parse', '--show-toplevel'],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip().splitlines()[0].strip()
    return None


def _recorded_change_shas() -> set[str] | None:
    """Return every ``commit_sha`` carried by a ``kind=change`` ledger row.

    Reads through ``_ledger_core.read_entries`` — never a re-implemented JSONL
    read — so there is one byte-identical reader, not parallel copies. Returns
    ``None`` when the reader cannot be imported or the ledger cannot be read:
    an unreadable store is unevaluable, never an empty store.

    An empty set is a MEASURED zero — the store was read and holds no
    ``kind=change`` row — and the caller reports it as wholly-missing
    markers. It is never ``None``: ``None`` means the store could not be
    read at all, so the two must not be collapsed.

    Values are stored verbatim (full or abbreviated) — normalization happens
    at comparison time in :func:`_sha_is_recorded`, so rows written before
    the full-SHA writer contract still compare equal.
    """
    try:
        from _ledger_core import read_entries
    except ImportError:
        return None
    try:
        entries = read_entries()
    except Exception:
        return None
    if not isinstance(entries, list):
        return None
    return {
        str(entry['commit_sha']).strip()
        for entry in entries
        if isinstance(entry, dict) and entry.get('kind') == 'change' and entry.get('commit_sha')
    }


def _plan_recorded_change_shas(worktree_root: str | None) -> set[str] | None:
    """Return the union of the plan's own ledger rows and the cwd-resolved ones.

    ``worktree_root`` names the plan's OWN checkout, whose ledger is
    ``{root}/.plan/work/change-ledger.jsonl`` — the file ``_ledger_core``'s own
    resolver describes, fixed to a checkout instead of to the process cwd. WHICH one
    holds the rows depends on where the settlement bookkeeping ran, and the two can
    differ: the guard runs from one checkout while the plan's Step 10a rows were
    appended from another. Reading only the cwd-resolved ledger is the defect this
    function closes — it reported a fully-recorded branch as unrecorded whenever the
    transition ran from anywhere but the plan's own tree.

    A row in EITHER ledger IS a recorded commit, so the union is the honest
    population. ``None`` (unreadable) survives from the resolved read, because an
    unreadable store must never be reported as an empty one.
    """
    resolved = _recorded_change_shas()
    if resolved is None or not worktree_root:
        return resolved
    try:
        from _ledger_core import read_entries
    except ImportError:  # pragma: no cover — the resolved read already imported it
        return resolved
    own_path = Path(worktree_root) / '.plan' / _LEDGER_ARTIFACT
    try:
        own = read_entries(own_path)
    except Exception:
        return resolved
    for entry in own if isinstance(own, list) else []:
        if isinstance(entry, dict) and entry.get('kind') == 'change' and entry.get('commit_sha'):
            resolved.add(str(entry['commit_sha']).strip())
    return resolved


def _phase_end_marker_refusal(plan_id: str, status: dict[str, Any]) -> dict[str, Any] | None:
    """End-marker post-condition for the 5-execute boundary.

    Every branch commit owes one ``kind=change`` ledger row, whichever phase
    made it: the phase-5-execute Step 10a chain-tail records a deliverable
    commit, and the gate-bearing ``git-workflow commit`` verb records a
    ``6-finalize`` commit's own. A worktree-branch commit with no such row is
    unrecorded work reaching the finalize boundary — the silent skip this guard
    refuses.
    Returns ``None`` when the transition may proceed.

    Three structurally different outcomes refuse or pass with their OWN shape:

    - ``phase_end_markers_missing`` — branch commits exist but the marker store
      could not be read. Fail-closed: an unreadable store cannot prove full
      recording. No ``unrecorded_commits`` key is published, because nothing
      was enumerated from the store side.
    - ``branch_range_unresolvable`` — the worktree-branch commit range itself
      could not be established (no base ref resolves, ``git merge-base`` /
      ``git rev-list`` failed). Fail-closed: without the range there is no
      comparison to run, so entry without it is the silent skip. No
      ``unrecorded_commits`` key is published, because nothing was enumerated
      from the git side.
    - ``execute_commits_unrecorded`` — both sides were read and named branch
      commits carry no row, enumerated in ``unrecorded_commits`` and named in
      ``message`` with one append invocation each. When the store holds zero
      rows at all the markers are wholly missing (no row writer ever ran); when
      it holds some the recording is partial.
      ``recorded_count`` names which of the two the reader is looking at.
      Among the partial cases the payload distinguishes two conditions by
      ``signature``: ``history_rewritten`` when the unrecorded set is the whole
      branch or every recorded row's commit left HEAD's history (rebase, amend,
      cherry-pick) — carrying ``remap_invocation`` — and ``bookkeeping_gap``
      otherwise, carrying ``append_invocations`` (plus the first as
      ``append_invocation``). The remedy differs because the cause does:
      remapping stale rows is not the same repair as appending skipped ones.
      The whole-branch state is inherently AMBIGUOUS: no row is attributable to
      this branch, so the ledger may describe a rewrite or may hold other work
      while this settlement never ran. It therefore carries BOTH repairs and a
      message that names both possibilities. The stale-rows condition reports the
      same signature and the same two repairs — it proves the rows describe a
      history HEAD does not, never which rewrite produced it.
    - ``None`` (pass) — no worktree in play, a MAIN-CHECKOUT plan with no readable
      ``references.json`` (naming no branch means naming no boundary: the
      ``not_applicable`` state), no persisted path, an empty range, or full coverage.
      Each pass-through is a distinct unevaluable state, never a clean verdict over an
      examined store. For an ISOLATED-WORKTREE plan an unreadable ``references.json``
      is NOT in this set: its worktree branch is structurally the plan's, so without a
      divergence base no range is enumerable and it refuses under
      ``branch_range_unresolvable`` above. An unestablishable commit range is likewise
      excluded for every plan: it refuses under ``branch_range_unresolvable`` above.

    All three refusal codes are members of :data:`VERIFY_REFUSAL_ERRORS`, so all
    block the transition and both drive the CLI exit-1 wrapper.
    """
    metadata = normalize_metadata(status)
    # The guard applies to EVERY plan, not only the isolated-worktree ones. A
    # main-checkout plan performs the same per-deliverable commits against the same
    # change-ledger, and skipping the guard for it left the largest population of plans
    # ungated — the gap this branch removes. ``worktree_path`` is then the plan's own
    # checkout: the worktree when there is one, otherwise the checkout that owns the
    # plan directory, so the ledger read never falls back to the process cwd.
    has_worktree = bool(metadata.get('use_worktree'))
    worktree_path = metadata.get('worktree_path') if has_worktree else None
    if has_worktree and not worktree_path:
        # ``use_worktree: true`` with an EMPTY path is the strict-verify guard's
        # refusal territory (``worktree_unresolved``): the worktree itself was never
        # resolved, so this guard has no tree to enumerate and invents none.
        return None
    if not worktree_path:
        worktree_path = _plan_checkout_root(plan_id)
        if not worktree_path:
            return None

    try:
        references = json.loads((get_plan_dir(plan_id) / 'references.json').read_text(encoding='utf-8'))
        base_branch = references.get('base_branch') or 'main'
    except Exception:
        # A MAIN-CHECKOUT plan with no readable base record has no boundary to prove:
        # nothing names the branch this checkout is supposed to be, so the range
        # between "this plan's commits" and "the base" is not expressible, and the
        # checkout itself may simply BE the base branch. That is the
        # ``not_applicable`` state, not a refusal. An ISOLATED-WORKTREE plan keeps
        # the fail-closed answer below — its worktree branch is structurally the
        # plan's, so a missing base record there is a real defect rather than an
        # absence of any boundary to check.
        if not has_worktree:
            return None
        # Unreadable or malformed references: the divergence base cannot be
        # established, so no range is enumerable. Fail closed under
        # ``branch_range_unresolvable`` — passing through would let unrecorded
        # execute work reach finalize on a range nobody computed.
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': BRANCH_RANGE_UNRESOLVABLE_ERROR,
            'phase': '5-execute',
            'reason': ('references.json could not be read, so the divergence base cannot be established'),
            'message': (
                'Cannot prove 5-execute deliverable commits were recorded: '
                'references.json could not be read, so the worktree-branch '
                'commit range cannot be established. Repair the plan record, '
                'then retry the transition.'
            ),
        }
    if not isinstance(base_branch, str) or not base_branch.strip():
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': BRANCH_RANGE_UNRESOLVABLE_ERROR,
            'phase': '5-execute',
            'reason': ('references.json carries no usable base_branch, so the divergence base cannot be established'),
            'message': (
                'Cannot prove 5-execute deliverable commits were recorded: '
                'references.json carries no usable base_branch, so the '
                'worktree-branch commit range cannot be established. Repair '
                'the plan record, then retry the transition.'
            ),
        }
    base_branch = base_branch.strip()

    branch_shas = _branch_commit_shas(worktree_path, base_branch)
    if branch_shas is None:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': BRANCH_RANGE_UNRESOLVABLE_ERROR,
            'phase': '5-execute',
            'base_branch': base_branch,
            'reason': ('the worktree-branch commit range could not be established, so recording cannot be proven'),
            'message': (
                'Cannot prove 5-execute deliverable commits were recorded: the '
                f'worktree-branch commit range since diverging from {base_branch} '
                'could not be established (no base ref resolves, git merge-base / '
                'rev-list failed). Repair the base ref and worktree git state, '
                'then retry the transition.'
            ),
        }
    if not branch_shas:
        return None

    recorded = _plan_recorded_change_shas(worktree_path)
    if recorded is None:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': PHASE_END_MARKERS_MISSING_ERROR,
            'phase': '5-execute',
            'reason': 'the change-ledger marker store could not be read, so recording cannot be proven',
            'message': (
                'Cannot prove 5-execute deliverable commits were recorded: the change-ledger '
                'marker store could not be read. Repair ledger readability, then retry the transition.'
            ),
        }

    unrecorded = [sha for sha in branch_shas if not _sha_is_recorded(sha, recorded)]
    if not unrecorded:
        return None

    # EVERY unrecorded SHA is named in `message`, each with its own append
    # invocation. The payload carries the whole set in `unrecorded_commits`, and
    # the message names every SHA with its own invocation so one pass repairs
    # them all.
    #
    # ONE line, deliberately: this payload crosses a TOON boundary, and a
    # multi-line plain string is not a TOON value — its second and later lines
    # land at column zero, where the parser reads them as sibling keys. A
    # newline here would truncate the message to its first line and corrupt the
    # envelope.
    append_invocations = [_append_invocation(worktree_path, sha) for sha in unrecorded]
    append_block = ' | '.join(
        f'{sha}: {invocation}' for sha, invocation in zip(unrecorded, append_invocations, strict=True)
    )
    if not recorded:
        error = PHASE_END_MARKERS_MISSING_ERROR
        message = (
            f'Worktree branch holds {len(branch_shas)} commit(s) since diverging from {base_branch} '
            'and the change-ledger holds zero kind=change rows: no commit made on this branch was '
            'recorded. Record every unrecorded commit with the invocation after its SHA '
            f'({_REPLACE_PLACEHOLDERS}): {append_block}'
        )
        remedy: dict[str, Any] = {}
    else:
        is_rewrite, any_row_stale = _rewrite_evidence(worktree_path, unrecorded, branch_shas, recorded)
        whole_branch = len(unrecorded) == len(branch_shas)
        if is_rewrite:
            error = EXECUTE_COMMITS_UNRECORDED_ERROR
            remap_invocation = _remap_invocation(worktree_path)
            if whole_branch:
                # No row is attributable to this branch, so the state is equally a
                # rewrite and a settlement that never ran — the ledger is shared.
                # Name both possibilities and carry BOTH repairs.
                message = (
                    f'{len(unrecorded)} of {len(branch_shas)} worktree-branch commit(s) since diverging from '
                    f'{base_branch} carry no kind=change ledger row and no branch commit matches a recorded '
                    'row: the whole branch is unrecorded. If it was rewritten (rebase, amend or cherry-pick), '
                    f'map the recorded rows onto their rewritten counterparts: {remap_invocation} If it was '
                    f'not rewritten, record every unrecorded commit ({_REPLACE_PLACEHOLDERS}): {append_block}'
                )
            else:
                # The second D2 condition: the rows describe a history HEAD does
                # not. That is a stale store, not proof of a rebase, so the
                # message states the observation and the payload carries both
                # repairs.
                message = (
                    f'{len(unrecorded)} of {len(branch_shas)} worktree-branch commit(s) since diverging from '
                    f'{base_branch} carry no kind=change ledger row, and every recorded row points at a commit '
                    "outside HEAD's history. Map the recorded rows onto their rewritten counterparts: "
                    f'{remap_invocation} Or record every unrecorded commit ({_REPLACE_PLACEHOLDERS}): '
                    f'{append_block}'
                )
            remedy = {
                'signature': 'history_rewritten',
                'remap_invocation': remap_invocation,
                'append_invocations': append_invocations,
                'append_invocation': append_invocations[0],
            }
        else:
            error = EXECUTE_COMMITS_UNRECORDED_ERROR
            message = (
                f'{len(unrecorded)} of {len(branch_shas)} worktree-branch commit(s) since diverging from '
                f'{base_branch} carry no kind=change ledger row. Every unrecorded commit is named with '
                'its own append invocation; a commit is owed its row by the writer that made it — '
                'the phase-5-execute Step 10a settlement for a deliverable commit, the commit path itself '
                f'for a finalize commit ({_REPLACE_PLACEHOLDERS}): {append_block}'
            )
            remedy = {
                'signature': 'bookkeeping_gap',
                'append_invocations': append_invocations,
                'append_invocation': append_invocations[0],
            }
            if any_row_stale:
                # Mixed state: part of the branch is recorded, part is missing,
                # and at least one recorded row is a rewritten commit (a manual
                # amend beside a skipped settlement). The append covers the
                # missing commit and the remap covers the stale row, so the
                # reader is not left to discover the rewrite at the next attempt.
                remap_invocation = _remap_invocation(worktree_path)
                message = (
                    f"{message} A recorded row also points at a commit outside HEAD's history — a "
                    f'rewritten commit. Map the rewritten rows: {remap_invocation}'
                )
                remedy['remap_invocation'] = remap_invocation
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': error,
        'phase': '5-execute',
        'unrecorded_commits': unrecorded,
        'unrecorded_count': len(unrecorded),
        'branch_commit_count': len(branch_shas),
        'recorded_count': len(recorded),
        'message': message,
        **remedy,
    }


def _has_refine_artifact(plan_id: str, status: dict[str, Any]) -> bool:
    """Return True when a 2-refine completion carries its artifact.

    Passes when EITHER holds (duplicated small check, no cross-skill import):

    - ``request.md`` carries a non-empty ``clarified_request`` section
      (``## Clarified Request`` heading with content), OR
    - ``status.metadata.confidence`` is present (aggregate-confidence
      ``--persist`` wrote the overall confidence).
    """
    metadata = status.get('metadata')
    if isinstance(metadata, dict) and metadata.get('confidence') is not None:
        return True
    try:
        request_path = get_plan_dir(plan_id) / 'request.md'
    except Exception:
        return False
    try:
        content = request_path.read_text(encoding='utf-8')
    except Exception:
        return False
    lower = content.lower()
    marker = '## clarified request'
    idx = lower.find(marker)
    if idx < 0:
        return False
    after = content[idx + len(marker) :]
    # Cut at the next sibling-level heading; content before it must be non-empty.
    next_heading = after.find('\n## ')
    body = after[:next_heading] if next_heading >= 0 else after
    return bool(body.strip())


def _has_outline_artifact(plan_id: str) -> bool:
    """Return True when a 3-outline completion carries a validating outline.

    ``Validates`` means the file exists, is non-empty, and carries at least
    one deliverable marker — the small duplicated check standing in for the
    full ``manage-solution-outline validate`` contract (which the outline
    phase itself still runs). A bare transition with zero artifacts fails.
    """
    try:
        outline_path = get_plan_dir(plan_id) / 'solution_outline.md'
    except Exception:
        return False
    try:
        content = outline_path.read_text(encoding='utf-8')
    except Exception:
        return False
    if not content.strip():
        return False
    return 'deliverable' in content.lower()


def _has_plan_artifact(plan_id: str) -> bool:
    """Return True when a 4-plan completion carries tasks or a manifest.

    Passes when EITHER holds: at least one ``tasks/TASK-*.json`` file exists,
    OR ``execution.toon`` (the composed manifest) exists. Both are checked by
    filesystem presence only — no cross-skill import.
    """
    try:
        plan_dir = get_plan_dir(plan_id)
    except Exception:
        return False
    try:
        task_files = [p for p in (plan_dir / 'tasks').glob('TASK-*.json') if p.is_file()]
    except Exception:
        task_files = []
    if task_files:
        return True
    try:
        return (plan_dir / 'execution.toon').is_file()
    except Exception:
        return False


def _phase_artifact_refusal(args: argparse.Namespace, status: dict[str, Any]) -> dict[str, Any] | None:
    """Phase-completion artifact gate for 2-refine / 3-outline / 4-plan.

    Refuses a bare ``transition --completed {phase}`` unless the phase
    artifact exists, with an explicit logged exemption for legitimately
    artifact-free phases. The exemption is opt-in per call via
    ``--allow-bare-transition`` plus a required ``--bare-reason``; it is
    persisted to ``status.metadata.phase_exemptions[{phase}]`` and
    decision-logged so retrospectives can see it. Returns ``None`` when the
    transition may proceed (artifact present, exemption granted, or phase
    not gated).
    """
    phase = getattr(args, 'completed', None)
    if phase not in ('2-refine', '3-outline', '4-plan'):
        return None
    if status.get('kind') == 'orchestrator':
        return None

    has_artifact = False
    if phase == '2-refine':
        has_artifact = _has_refine_artifact(args.plan_id, status)
    elif phase == '3-outline':
        has_artifact = _has_outline_artifact(args.plan_id)
    else:
        has_artifact = _has_plan_artifact(args.plan_id)
    if has_artifact:
        return None

    allow_bare = bool(getattr(args, 'allow_bare_transition', False))
    reason = getattr(args, 'bare_reason', None)
    if not allow_bare:
        error_codes = {
            '2-refine': 'refine_bare_transition',
            '3-outline': 'outline_bare_transition',
            '4-plan': 'plan_bare_transition',
        }
        artifact_names = {
            '2-refine': 'a clarified/confidence record (request.md ## Clarified Request or status.metadata.confidence)',
            '3-outline': 'a validating solution_outline.md',
            '4-plan': 'at least one tasks/TASK-*.json file or a composed execution.toon',
        }
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': error_codes[phase],
            'phase': phase,
            'message': (
                f'Refusing bare {phase} transition: no phase artifact found '
                f'({artifact_names[phase]}). Complete the phase artifact first, '
                'or re-run with --allow-bare-transition --bare-reason REASON '
                'to record an explicit exemption for a legitimately '
                'artifact-free phase.'
            ),
        }
    if not reason or not str(reason).strip():
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'missing_exempt_reason',
            'phase': phase,
            'message': (
                f'--allow-bare-transition for {phase} requires '
                '--bare-reason REASON. The exemption reason is persisted to '
                'status.metadata.phase_exemptions and decision-logged; '
                'an unlabeled exemption is a silent slip, so it is refused.'
            ),
        }

    metadata = normalize_metadata(status)
    exemptions = metadata.get('phase_exemptions')
    if not isinstance(exemptions, dict):
        exemptions = {}
        metadata['phase_exemptions'] = exemptions
    exemptions[phase] = {
        'reason': str(reason).strip(),
        'granted_at': now_utc_iso(),
    }
    log_entry(
        'decision',
        args.plan_id,
        'INFO',
        f'(plan-marshall:manage-status) Bare {phase} transition exempted: {str(reason).strip()}',
    )
    return None


#: The fields ``cmd_set_phase`` writes into ``metadata.loop_back_reentry`` when a
#: backward phase move schedules a loop-back. The auto-override treats the marker
#: as authority, so it requires this exact shape rather than a truthy value: a
#: malformed marker authorizes nothing and the drift refusal stands.
_MARKER_FIELDS: tuple[str, ...] = ('from_phase', 'to_phase', 'at')


def _loop_back_auto_override(
    args: argparse.Namespace,
    status: dict[str, Any],
    verify_result: dict[str, Any],
) -> dict[str, Any] | None:
    """Auto-resolve the structurally-guaranteed loop-back handshake drift.

    A sanctioned loop-back (``cmd_set_phase`` backward move) persists
    ``metadata.loop_back_reentry``; the re-entered phases then legitimately
    change the invariants the earlier capture recorded, so ``cmd_verify``
    reports ``status: drift`` by construction at the next guarded boundary.
    When BOTH hold — the blocking verify result is invariant drift AND the
    marker is present — re-capture the handshake with ``override=True``, the
    reserved ``override_basis='scheduled_loop_back'`` (which records NO operator
    answer, because this drift is scheduled by construction rather than decided
    by an operator) and a recorded reason, clear the marker (persisted
    immediately so the override fires exactly once per scheduled loop-back),
    emit a decision-log WARNING with the drift diff summary, and let the
    transition proceed by returning ``None``.

    Every other blocking result returns the refusal unchanged: drift WITHOUT
    the marker keeps today's blocking behavior, and the worktree-resolution /
    dirty-boundary / unreadable-boundary / main-dirtied /
    main-capture-misresolution refusals (``VERIFY_REFUSAL_ERRORS``) are
    NEVER bypassed by the marker — only invariant drift is auto-resolved.
    A failed re-capture also blocks (fail closed) by returning its error
    payload.
    """
    metadata = normalize_metadata(status)
    marker = metadata.get('loop_back_reentry')
    # The marker is the ONLY authority the scheduled basis has, so a truthy value
    # is not enough: it must be the mapping `cmd_set_phase` writes, with all three
    # non-empty string fields. A malformed marker authorizes nothing, and the
    # original drift refusal is returned unchanged.
    if verify_result.get('status') != 'drift' or not isinstance(marker, dict):
        return verify_result
    if not all(isinstance(marker.get(field), str) and marker[field].strip() for field in _MARKER_FIELDS):
        return verify_result

    from_phase = marker['from_phase']
    recapture = cmd_capture(
        argparse.Namespace(
            plan_id=args.plan_id,
            phase=args.completed,
            override=True,
            reason=f'loop-back re-entry auto-override (scheduled by {from_phase} loop_back)',
            override_basis='scheduled_loop_back',
            loop_back_marker=True,
            operator_answer=None,
            strict=False,
        )
    )
    if recapture.get('status') != 'success':
        # Fail closed: an un-recapturable baseline cannot be auto-resolved.
        return recapture

    metadata.pop('loop_back_reentry', None)
    write_status(args.plan_id, status)

    diff_summary = '; '.join(
        f'{d.get("invariant")}: {d.get("captured")} -> {d.get("observed")}' for d in verify_result.get('diffs', [])
    )
    log_entry(
        'decision',
        args.plan_id,
        'WARNING',
        f'(plan-marshall:manage-status) Loop-back re-entry auto-override at '
        f'{args.completed}: drift ({verify_result.get("drift_count", 0)} invariant(s)) '
        f'auto-resolved via override re-capture scheduled by {from_phase} loop_back — '
        f'{diff_summary}',
    )
    return None


def verify_blocks_transition(verify_result: dict[str, Any]) -> bool:
    """Return True when a cmd_verify result MUST block the transition.

    Consumed by both ``cmd_transition`` (refuse to mutate state) and
    ``manage_status.py`` main() (exit 1) so the in-process refusal and the
    CLI exit-code contract stay in lockstep.
    """
    if verify_result.get('status') == 'drift':
        return True
    return verify_result.get('error') in VERIFY_REFUSAL_ERRORS


def _blocked_tasks_refusal(plan_id: str) -> dict[str, Any] | None:
    """Refuse leaving ``5-execute`` while a task is ``blocked``, or ``None`` when none is.

    A blocked task is one whose verification rounds have ended; how the work
    goes on is the operator's decision, recorded on the task. Until then the
    phase does not end. A task store that could not be read refuses under its
    own code and names no task: nothing was enumerated.
    """
    blocked = read_blocked_task_ids(plan_id)
    if blocked is None:
        log_entry(
            'decision',
            plan_id,
            'ERROR',
            '(plan-marshall:manage-status) Transition refused at 5-execute: the task store could not be read '
            'for blocked tasks, so the phase cannot be shown free of one',
        )
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': BLOCKED_TASKS_UNREADABLE,
            'phase': '5-execute',
            'message': (
                'Refusing to leave 5-execute: neither manage-tasks loop-exit-guard nor '
                'manage-tasks list --status blocked answered, so it is not known whether a task is blocked. '
                'Nothing was written. Make the task store readable, then retry.'
            ),
        }
    if not blocked:
        return None
    names = ', '.join(f'TASK-{number}' for number in blocked)
    log_entry(
        'decision',
        plan_id,
        'ERROR',
        f'(plan-marshall:manage-status) Transition refused at 5-execute: blocked task(s) hold the phase ({names})',
    )
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': BLOCKED_TASKS_HOLD_PHASE,
        'phase': '5-execute',
        'blocked_count': len(blocked),
        'blocked_ids': blocked,
        'message': (
            f'Refusing to leave 5-execute: {names} blocked — the verification rounds have ended and the '
            'operator decides. Nothing was written. Run the task again with manage-tasks update '
            '--status pending, or record that the work goes on without it with manage-tasks update '
            '--status infeasible, then retry.'
        ),
    }


def _outline_snapshot_refusal(plan_id: str, status: dict[str, Any]) -> dict[str, Any] | None:
    """Refuse leaving ``3-outline`` for ``4-plan`` without a frozen snapshot.

    The freeze is a transition requirement: a plan created on or after
    :data:`SNAPSHOT_REQUIRED_AFTER` must freeze its success criteria before
    planning. Legacy plans (created before that date) predate the freeze and are
    exempt, so the requirement cannot strand an in-flight plan.
    """
    created = status.get('created') if isinstance(status, dict) else None
    if isinstance(created, str) and created.strip() and created.strip()[:10] < SNAPSHOT_REQUIRED_AFTER:
        return None
    if read_snapshot(plan_id) is not None:
        return None
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': 'outline_snapshot_missing',
        'phase': '3-outline',
        'message': (
            'Refusing to leave 3-outline without a frozen criteria snapshot: run '
            'manage-solution-outline snapshot-criteria at outline approval, then retry.'
        ),
    }


def _functional_review_drop_reason(plan_id: str, status: dict[str, Any]) -> str | None:
    """Why the manifest dropped the functional review, or ``None`` when it did not.

    The mandate is the composed manifest: a surgical scope, a disabled
    commit-push or a ``functional_review: off`` lane all subtract the step, and
    any of them leaves the plan with no verdict to grade its criteria. The
    completion gate must not read that absence as outstanding work.

    Delegates to the ONE reader in :mod:`_criteria_snapshot`, so the completion
    gate and the finalize triage source cannot decide the drop differently.
    ``status`` is accepted for the callers' existing shape; the shared reader reads
    the live record itself so a stale in-memory copy cannot decide otherwise.
    """
    return functional_review_drop_reason(plan_id)


def _criteria_gate_note(plan_id: str, status: dict[str, Any]) -> str | None:
    """The ``criteria_gate`` note recorded when the review was dropped, else ``None``."""
    reason = _functional_review_drop_reason(plan_id, status)
    return f'not_applicable (review dropped: {reason})' if reason is not None else None


def _finalize_findings_refusal(plan_id: str, status: dict[str, Any]) -> dict[str, Any] | None:
    """Finalize completion boundary: assert the blocking-findings STATE.

    This is the ``call → state`` conversion for the merge boundary. The
    blocking-findings gate used to fire only when a
    ``phase_handshake capture --phase 6-finalize`` *call* was issued during
    finalize; a missing call left no handshake row and raised nothing, so a
    plan could complete with actionable findings still ``pending`` and *"the
    gate never ran"* was indistinguishable from *"the gate passed"*. The
    completion verbs (``cmd_transition`` completing ``6-finalize`` and
    ``cmd_archive``) now call this assertion directly, so the gate is armed by
    *reaching* the completion boundary rather than by an optional call.

    Returns a structured refusal dict when an actionable-type finding is still
    pending — the caller MUST return it and SKIP the completion write / archive
    move — or ``None`` when the plan may complete:

    - clean actionable-findings state (:func:`assert_finalize_findings_clean`
      returns ``0``) → ``None`` (proceed);
    - a frozen Done-when criterion the plan has not graded ``met`` →
      ``open_done_when_criteria`` (refuse). The bot queue is not the only
      standing source: a plan whose criteria snapshot still holds an unmet clause
      has not delivered what it was asked to deliver, and an empty findings store
      beside it is not a clean exit. A plan with no criteria snapshot carries no
      frozen clauses and is unaffected;
    - unevaluable query (returns ``None`` — executor unreachable / partial query
      failure) → the findings half proceeds, with a logged WARNING. The
      completion boundary fails OPEN on an unevaluable findings query so a
      degenerate context with no reachable findings subsystem cannot strand a
      legitimate completion; the fail-CLOSED handling of a genuine partial query
      failure is owned by the pre-merge entry point ``pre_merge_gate merge``
      (which runs the ``findings-check`` verdict and owns the merge dispatch),
      where the executor is guaranteed present: it returns ``query_failed`` and
      merges nothing. The criteria half still runs: an unevaluable findings store
      says nothing about whether a Done-when was met, so the check below refuses
      on an open criterion whatever the findings query answered.
    """
    metadata = normalize_metadata(status)
    try:
        blocking = assert_finalize_findings_clean(plan_id, metadata)
    except BlockingFindingsPresent as exc:
        log_entry(
            'decision',
            plan_id,
            'ERROR',
            f'(plan-marshall:manage-status) Finalize completion refused at 6-finalize: '
            f'{exc.blocking_count} actionable finding(s) still pending '
            f'(per_type={exc.per_type}) — resolve or triage before completing the plan',
        )
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'blocking_findings_present',
            'phase': '6-finalize',
            'blocking_count': exc.blocking_count,
            'blocking_types': exc.blocking_types,
            'per_type': exc.per_type,
            'message': str(exc),
        }
    if blocking is None:
        log_entry(
            'decision',
            plan_id,
            'WARNING',
            '(plan-marshall:manage-status) Finalize completion blocking-findings check '
            'was unevaluable (executor unreachable / partial query failure) — proceeding; '
            'the pre-merge entry point pre_merge_gate (running the findings-check verdict) '
            'owns the fail-closed path',
        )

    # The bot queue is not the only standing source. The frozen Done-when criteria
    # are the other, and an empty findings store next to an unmet criterion is the
    # exit this gate exists to stop: the plan has not delivered what it was asked
    # to deliver, and no reviewer will say so because the review grades a queue
    # that is silent. Read AFTER the findings refusal, so a plan with both is
    # reported with its findings first.
    criteria = open_criteria(plan_id)
    # A frozen record the status record says exists but which is now deleted or
    # edited is refused REGARDLESS of whether the review was dropped: the freeze is
    # independent of the review, and reading its absence as "not applicable" would
    # let deleting the snapshot disable the check the freeze exists for.
    frozen_record_broken = str(criteria.get('source') or '').startswith('frozen_')
    if criteria.get('open_count') and (frozen_record_broken or _functional_review_drop_reason(plan_id, status) is None):
        open_rows = criteria['open']
        log_entry(
            'decision',
            plan_id,
            'ERROR',
            f'(plan-marshall:manage-status) Finalize completion refused at 6-finalize: '
            f'{criteria["open_count"]} frozen Done-when criterion(s) still open '
            f'({", ".join(sorted({str(row.get("status")) for row in open_rows}))}) '
            f'— the plan may not complete while a criterion is unmet',
        )
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'open_done_when_criteria',
            'phase': '6-finalize',
            'open_count': criteria['open_count'],
            'open_criteria': open_rows,
            'message': (
                f'{criteria["open_count"]} Done-when criterion(s) from the criteria snapshot are '
                f'not graded met; an empty findings queue does not release the plan'
            ),
        }
    return None


def _exempt_archive_findings_report(plan_id: str, status: dict[str, Any], reason: str) -> dict[str, Any]:
    """Evaluate the findings state for a reason-exempted archive and report it.

    A reason outside :data:`_COMPLETION_ASSERTING_ARCHIVE_REASONS` exempts the
    archive from the blocking-findings REFUSAL, never from the findings EVALUATION:
    the pending actionable count is still read through
    :func:`assert_finalize_findings_clean`, so an exempt close can never be silent
    about what it left pending.

    Emits exactly ONE WARNING decision-log line — unconditionally, a clean store
    (count ``0``) included — naming the reason and the pending count, or the
    :data:`PENDING_COUNT_UNEVALUABLE` marker when the query could not be evaluated.
    Must be called while the live plan path still resolves (before the archive
    move), because the decision log lives in the plan directory.

    Returns the result fields the archive payload carries: ``findings_gate``
    (always ``exempted_by_reason``) and ``pending_actionable_count``.
    """
    metadata = normalize_metadata(status)
    try:
        count: int | None = assert_finalize_findings_clean(plan_id, metadata)
    except BlockingFindingsPresent as exc:
        count = exc.blocking_count
    pending: int | str = PENDING_COUNT_UNEVALUABLE if count is None else count
    log_entry(
        'decision',
        plan_id,
        'WARNING',
        f'(plan-marshall:manage-status) Archive exempted from the blocking-findings gate by '
        f'reason {reason!r}: pending_actionable_count={pending} — archiving without '
        'asserting that no actionable finding is pending',
    )
    return {'findings_gate': 'exempted_by_reason', 'pending_actionable_count': pending}


def _executor_target_stamp() -> dict[str, str]:
    """Read the serving executor's "generated for" stamp, or ``{}``.

    The stamp is recorded in ``status.metadata`` at plan creation so a later
    reader can tell what the serving executor declared about itself. Both keys
    keep their names and now mean "generated for": the executor they describe
    serves EVERY harness, and ``executor_target`` is the fixed sentinel the
    generator writes (never a harness name), so neither value is a lock or a
    restriction — nothing refuses a call because of the pair. The legacy
    ``_EXECUTOR_TARGET`` fallback below only fires for an executor written before
    the harness-independent change, whose value is a harness name.
    An absent or unstamped executor yields no keys rather than an empty-string
    claim — the same "an absent identity is a stated sentinel, never an assumed
    one" rule the target resolver applies.
    """
    executor = get_tracked_config_dir() / 'execute-script.py'
    try:
        text = executor.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return {}
    stamp: dict[str, str] = {}
    # GENERATED_FOR is the current stamp; _EXECUTOR_TARGET is read as a fallback
    # so a plan created against an executor generated before the rename still
    # records the harness it was generated for.
    target = re.search(r"^GENERATED_FOR\s*=\s*'([^']*)'", text, re.MULTILINE) or re.search(
        r"^_EXECUTOR_TARGET\s*=\s*'([^']*)'", text, re.MULTILINE
    )
    plugin_root = re.search(r"^EXECUTOR_PLUGIN_ROOT\s*=\s*'([^']*)'", text, re.MULTILINE)
    if target and target.group(1):
        stamp['executor_target'] = target.group(1)
    if plugin_root and plugin_root.group(1):
        stamp['executor_plugin_root'] = plugin_root.group(1)
    return stamp


def cmd_create(args: argparse.Namespace) -> dict[str, Any]:
    """Create status.json for a new plan.

    When the plan runs in an isolated worktree, the caller passes
    ``--use-worktree`` so the use-worktree intent is recorded in
    ``status.metadata`` at creation time. Only ``use_worktree`` is
    persisted at create — the feature branch (``feature/{plan_id}``)
    and the resolved ``worktree_path`` are derived and back-filled at
    phase-5-execute Step 2.5, when the worktree directory is created on
    disk via ``git worktree add``.

    When ``--use-worktree`` is omitted (or set to ``false``), no
    worktree metadata is written and the plan is treated as running
    against the main checkout.
    """
    require_valid_plan_id(args)

    path = get_status_path(args.plan_id)
    if path.exists() and not args.force:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'file_exists',
            'message': 'status.json already exists. Use --force to overwrite.',
        }

    # Parse phases from comma-separated argument
    phases = [p.strip() for p in args.phases.split(',') if p.strip()]
    if not phases:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_phases',
            'message': 'At least one phase is required',
        }

    # Worktree intent — at create the only durable fact is whether the plan
    # runs in an isolated worktree. The feature branch (always
    # ``feature/{plan_id}``) and the resolved ``worktree_path`` are derived at
    # phase-5-execute Step 2.5 and back-filled there, so nothing about the
    # branch is read or validated here: ``feature/`` is unconditionally in the
    # closed working-prefix set, making a create-time prefix check vacuous.
    use_worktree = bool(getattr(args, 'use_worktree', False))

    now = now_utc_iso()

    status: dict[str, Any] = {
        'title': args.title,
        'short_description': derive_short_description(args.title),
        'current_phase': phases[0],
        'phases': [{'name': p, 'status': PHASE_STATUS_PENDING} for p in phases],
        'created': now,
        'updated': now,
    }
    # Mark first phase as in_progress
    status['phases'][0]['status'] = PHASE_STATUS_IN_PROGRESS

    if use_worktree:
        # Only the use-worktree intent is durable at create. The branch and
        # the resolved worktree_path are derived and persisted at
        # phase-5-execute Step 2.5 when `git worktree add` runs.
        status['metadata'] = {'use_worktree': True}
    else:
        # Explicit false-state seeding: even when no worktree is
        # allocated, downstream consumers benefit from a definite
        # ``use_worktree: false`` marker rather than having to treat
        # absence-of-metadata as "main-checkout". Keeps the contract
        # symmetric.
        status['metadata'] = {'use_worktree': False}

    # Record the serving executor's harness/plugin-root stamp. A plan that
    # later sees a different stamp knows another harness regenerated the shared
    # executor underneath it.
    status['metadata'].update(_executor_target_stamp())

    # The seed writes a FRESH document, not a stale snapshot of an existing one, so
    # it must not carry the protected keys of the plan it replaces: ``create --force``
    # over an existing plan inherits neither ``criteria_integrity`` nor
    # ``functional_review_override_heads``. Only ``status.json`` is re-seeded — the
    # plan directory's other artifacts (``work/criteria-snapshot.json`` included) are
    # untouched. The seed bypasses the carry here rather than clearing the keys
    # inside the guard because the keys it must not inherit belong to a document it
    # replaces, and on ``--force`` the caller has declared that document worthless:
    # the only reason to read it would be to carry from it. That is also what makes
    # a first create (no readable state to demand) work. See ``write_status``'s
    # ``carry_protected_keys`` argument.
    write_status(args.plan_id, status, carry_protected_keys=False)
    # Persisted-title-state-write drive seam (best-effort, fire-and-forget):
    # the first-phase seed is a current_phase write, so bind + repaint fire here
    # too — a delegation failure never changes this command's outcome.
    _surface_drive(args.plan_id)

    result: dict[str, Any] = {
        'status': 'success',
        'plan_id': args.plan_id,
        'file': 'status.json',
        'created': True,
        'plan': {'title': args.title, 'current_phase': phases[0]},
        'use_worktree': use_worktree,
    }
    return result


def _metrics_phase_boundaries(plan_id: str) -> dict[str, dict[str, str]] | None:
    """Return each phase's ``start_time`` / ``end_time`` markers, or ``None``.

    Reads the plan's ``work/metrics.toon`` for the TWO BOUNDARY MARKERS ONLY — the
    file's format and every other field are owned by ``manage-metrics`` (see its
    ``standards/data-format.md``). A missing or unreadable file answers ``None``: no
    phase was ever instrumented, so there is no boundary to compare and the caller
    passes. ``None`` is therefore "nothing to prove", never "proven stamped".
    """
    try:
        content = (get_plan_dir(plan_id) / _METRICS_FILE).read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return None
    rows: dict[str, dict[str, str]] = {}
    current: str | None = None
    for raw_line in content.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.startswith('[') and stripped.endswith(']'):
            current = stripped[1:-1].strip()
            rows.setdefault(current, {})
            continue
        if current is None or ':' not in stripped:
            continue
        key, _, value = stripped.partition(':')
        field = key.strip()
        if field in ('start_time', 'end_time'):
            rows[current][field] = value.strip()
    return rows


def _phase_boundary_refusal(plan_id: str, status: dict[str, Any], completed: str) -> dict[str, Any] | None:
    """Refuse to advance over a phase whose recorded boundary is HALF-STAMPED.

    Advancing PAST a phase means the phase is over; a phase that carries a
    ``start_time`` and no ``end_time`` was opened and never closed, so its whole
    token/duration attribution is dropped from the record with nothing to notice it
    (the PLAN-41 case: `4-plan` had no end and `5-execute` no start). The metrics store
    is the only place that boundary is observable, so this is the guard that reads it.

    Scope, stated precisely:

    - The phases examined are the ones BEFORE ``completed`` in the plan's own phase
      list. The phase being completed is legitimately unclosed at its own transition:
      its boundary stamp runs AFTER the status advance by design (the orchestrator's
      ``manage-metrics phase-boundary`` call), so requiring its own ``end_time`` here
      would refuse every transition.
    - A phase with NO metrics row never started recording; there is no boundary to
      reconcile and it is skipped (the ``not_applicable`` answer that
      ``manage-metrics boundary-status`` gives).
    - A missing or unreadable metrics store answers :func:`_metrics_phase_boundaries`
      as ``None``, which passes: the plan never recorded boundaries at all.

    Returns ``None`` when the transition may proceed, else a ``phase_boundary_unstamped``
    refusal naming every offending phase and the marker it is missing.
    """
    phase_rows = _metrics_phase_boundaries(plan_id)
    if phase_rows is None:
        return None
    names = [str(phase.get('name') or '') for phase in status.get('phases', []) if isinstance(phase, dict)]
    if completed not in names:
        return None
    offending: list[dict[str, str]] = []
    for name in names[: names.index(completed)]:
        row = phase_rows.get(name)
        if not row or not row.get('start_time'):
            continue
        if not row.get('end_time'):
            offending.append({'phase': name, 'missing': 'end_time'})
    if not offending:
        return None
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': PHASE_BOUNDARY_UNSTAMPED_ERROR,
        'completed_phase': completed,
        'boundaries': offending,
        'message': (
            'Refusing to advance past a phase whose metrics boundary was opened and never '
            f'closed ({", ".join(item["phase"] for item in offending)}). Stamp it with '
            '`manage-metrics phase-boundary` (or `end-phase`), then retry the transition.'
        ),
    }


def cmd_transition(args: argparse.Namespace) -> dict[str, Any] | None:
    """Transition to next phase.

    A refused transition leaves ``current_phase`` unchanged and carries no
    ``mailbox`` block. One refusal is structural: a ``phases`` structure that cannot be read in full (the shared
    :func:`_status_core.in_progress_phases` examinability predicate ``cmd_archive``
    and ``census`` already read) is refused as ``phases_unexaminable`` rather than
    crashing on a row that is not a mapping or carries no ``name``.
    """
    status = require_status(args)
    if status is None:
        return None

    phase_scan = in_progress_phases(status)
    if not phase_scan.examinable:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'phases_unexaminable',
            'unexaminable': list(phase_scan.unexaminable),
            'message': (
                f'Refusing to transition {args.plan_id!r}: its phases could not be read in full '
                f'({"; ".join(phase_scan.unexaminable)}), so the phase that follows '
                f'{args.completed!r} cannot be established. Repair the phases, then retry the transition.'
            ),
        }

    phases = status['phases']
    phase_names = [p['name'] for p in phases]

    if args.completed not in phase_names:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_phase',
            'message': f'Invalid phase: {args.completed}',
        }

    completed_idx = phase_names.index(args.completed)

    # Phase-completion artifact gate (PLAN-01): refuse bare 2-refine /
    # 3-outline / 4-plan transitions unless the phase artifact exists, with
    # an explicit logged exemption for legitimately artifact-free phases.
    # Runs before any state mutation; on refusal current_phase is unchanged.
    artifact_refusal = _phase_artifact_refusal(args, status)
    if artifact_refusal is not None:
        return artifact_refusal

    # Phase-boundary post-condition (D2): a phase that was OPENED in the metrics record
    # and never CLOSED is a boundary that was skipped, and advancing past it drops a
    # whole phase's attribution silently. Runs for every transition, on the phases
    # before the one being completed — see `_phase_boundary_refusal` for why the
    # completed phase itself is exempt.
    boundary_refusal = _phase_boundary_refusal(args.plan_id, status, args.completed)
    if boundary_refusal is not None:
        return boundary_refusal

    # Determine next phase early so the guard below can inspect it before any
    # state mutation. The standalone ``cmd_transition`` later computes the same
    # value after marking the completed phase done, but the inline guard MUST
    # see ``next_phase`` first to decide whether the strict-verify gate fires.
    if completed_idx + 1 < len(phase_names):
        next_phase: str | None = phase_names[completed_idx + 1]
    else:
        next_phase = None

    # Freeze transition requirement: leaving 3-outline for 4-plan requires a
    # frozen criteria snapshot on a plan created after the freeze was introduced.
    # Legacy plans are exempt by creation date.
    if args.completed == '3-outline' and next_phase == '4-plan':
        snapshot_refusal = _outline_snapshot_refusal(args.plan_id, status)
        if snapshot_refusal is not None:
            return snapshot_refusal

    # Finalize completion boundary (D2): completing ``6-finalize`` asserts the
    # blocking-findings STATE — the merge boundary asserts a state that must
    # hold rather than trusting an optional ``capture --phase 6-finalize`` call.
    # Armed by REACHING this boundary
    # (``args.completed in _COMPLETION_GUARD_PHASES``), NOT by a call, so a plan
    # can no longer be marked complete while an actionable finding is still
    # pending. Distinct from the entering-finalize guard below
    # (``next_phase in _BLOCKING_BOUNDARIES``): this fires on the phase being
    # COMPLETED, that one on the phase being ENTERED — which is why the two read
    # separate constants. On refusal, SKIP write_status so current_phase stays
    # on the completed phase.
    if args.completed in _COMPLETION_GUARD_PHASES:
        findings_refusal = _finalize_findings_refusal(args.plan_id, status)
        if findings_refusal is not None:
            return findings_refusal

    # Inline strict-verify guard for guarded boundaries — folds the
    # ``phase_handshake verify --phase {completed} --strict`` step that
    # workflow docs used to issue separately into the transition itself.
    # When ``next_phase`` is in ``_BLOCKING_BOUNDARIES`` (currently
    # ``{'6-finalize'}``), re-run the verify code path against the captured
    # baseline for the completed phase. On drift (or any of the
    # worktree-/main-checkout boundary refusals enumerated by
    # ``VERIFY_REFUSAL_ERRORS``) return the verify result unchanged and
    # SKIP ``write_status`` so ``current_phase`` stays on the completed
    # phase. Non-guarded transitions are unaffected — they keep today's
    # behaviour with no verify invoked.
    if next_phase in _BLOCKING_BOUNDARIES:
        # Blocked-task hold (5-execute only), asked before anything is verified:
        # it reads the task store's state, not a captured row, so no recapture
        # and no loop-back marker passes it. Only the operator's call on the
        # task does.
        if args.completed == '5-execute':
            blocked_refusal = _blocked_tasks_refusal(args.plan_id)
            if blocked_refusal is not None:
                return blocked_refusal

        verify_args = argparse.Namespace(
            plan_id=args.plan_id,
            phase=args.completed,
            strict=True,
        )
        verify_result = cmd_verify(verify_args)
        if verify_blocks_transition(verify_result):
            refusal = _loop_back_auto_override(args, status, verify_result)
            if refusal is not None:
                return refusal
        else:
            # Consume-on-next-guarded-verification: the loop_back_reentry
            # marker is consumed at the very next guarded boundary check
            # REGARDLESS of whether that check found drift. A clean verify
            # with the marker still present must clear it here — otherwise a
            # later, genuinely unscheduled drift would find the stale marker
            # and incorrectly auto-override it.
            metadata = status.get('metadata')
            if isinstance(metadata, dict) and metadata.get('loop_back_reentry'):
                marker = metadata.pop('loop_back_reentry')
                write_status(args.plan_id, status)
                from_phase = marker.get('from_phase', 'unknown') if isinstance(marker, dict) else 'unknown'
                log_entry(
                    'decision',
                    args.plan_id,
                    'INFO',
                    f'(plan-marshall:manage-status) Loop-back re-entry marker '
                    f'consumed on clean guarded verification at {args.completed} '
                    f'(scheduled by {from_phase} loop_back) — no drift to '
                    'auto-resolve; marker cleared without recapture',
                )

        # Clean-tree post-condition: after the strict-verify guard passes,
        # the worktree itself must be clean — uncommitted edits at the
        # boundary mean a phase-5 Step 10a commit obligation was skipped.
        # On refusal, skip write_status so current_phase stays on the
        # completed phase (same contract as the verify refusal above).
        clean_tree_refusal = _clean_tree_refusal(args.plan_id, status)
        if clean_tree_refusal is not None:
            return clean_tree_refusal

        # End-marker post-condition (5-execute only): after the tree is proven
        # clean, every worktree-branch commit must carry a kind=change ledger
        # row — committed-but-unrecorded deliverable work is the silent skip
        # the clean-tree guard cannot see (it only reads uncommitted state).
        # On refusal, skip write_status like every other boundary refusal.
        if args.completed == '5-execute':
            end_marker_refusal = _phase_end_marker_refusal(args.plan_id, status)
            if end_marker_refusal is not None:
                return end_marker_refusal

    # Mark completed phase as done
    phases[completed_idx]['status'] = PHASE_STATUS_DONE

    # Apply the next-phase mutation. ``next_phase`` was resolved earlier so
    # the inline strict-verify guard could decide whether to fire — here we
    # only need to perform the state changes that follow from it.
    if next_phase is not None:
        phases[completed_idx + 1]['status'] = PHASE_STATUS_IN_PROGRESS
        status['current_phase'] = next_phase
    else:
        # Last phase completed — set the post-finalize sentinel so dormant
        # consumers (phase-6-finalize SKILL.md "current_phase: complete"
        # check, planning.md cleanup --filter complete) start matching.
        # Mirrors cmd_archive's atomic-archive behavior so the two verbs
        # produce the same end-state.
        status['current_phase'] = 'complete'

    # No title-token sweep here: staleness is a READ-side property resolved by
    # the aged-token predicate (_status_core.title_token_is_stale), not a
    # transition-side one. A transition-side sweep only fires when a phase
    # happens to change, so a stranded token could outlive it indefinitely.
    #
    # The criteria-gate outcome is PERSISTED here, before the write, and not only
    # returned: the transition payload is transient, while the status record is
    # what the archive move, a landing read and an audit still see afterwards.
    # The note exists only for a completion whose functional review the composed
    # manifest dropped, so a graded completion carries none — and the write
    # therefore also clears a note left by an earlier attempt.
    criteria_gate: str | None = None
    if args.completed in _COMPLETION_GUARD_PHASES:
        criteria_gate = _criteria_gate_note(args.plan_id, status)
        metadata = normalize_metadata(status)
        if criteria_gate is not None:
            metadata['criteria_gate'] = criteria_gate
        else:
            metadata.pop('criteria_gate', None)

    write_status(args.plan_id, status)
    # Persisted-title-state-write drive seam (best-effort, fire-and-forget):
    # a phase advance is a current_phase write, so bind + repaint fire here so
    # the title reflects the new phase immediately instead of freezing.
    _surface_drive(args.plan_id)

    result: dict[str, Any] = {'status': 'success', 'plan_id': args.plan_id, 'completed_phase': args.completed}
    if next_phase:
        result['next_phase'] = next_phase
    else:
        result['message'] = 'All phases completed'

    # The same note rides the payload, so a caller reading the exit alone still
    # sees why nothing was graded (`criteria_gate: not_applicable (review
    # dropped: …)`) instead of reading the ungraded criteria as outstanding work.
    if criteria_gate is not None:
        result['criteria_gate'] = criteria_gate

    # Mailbox check-point (roster key ``phase-transition``). Placed AFTER the
    # phase write and on the success payload alone: a refusal above is not a
    # transition, so there is no hand-over at which a message could be noticed.
    # The block is additive and fail-open — it never gates what it rides on.
    result['mailbox'] = _mailbox_checkpoint(args.plan_id)

    return result


def cmd_archive(args: argparse.Namespace) -> dict[str, Any] | None:
    """Archive a completed plan.

    Atomically closes the plan's open phases before moving the plan directory, so the
    archived ``status.json`` — the permanent record — never says a phase is still
    running. The post-condition has three parts:

    - EVERY phase recorded as ``in_progress`` is closed to ``done``, not just the first
      one found;
    - every phase in :data:`_status_core.UNTOUCHED_PHASE_STATUSES` (today exactly
      ``pending``) is left ALONE — a phase that never started must not be recorded as
      finished, which would write a fresh false record rather than close a real one;
    - ``current_phase`` becomes ``'complete'`` once the phase structure was read IN
      FULL and no phase remains ``in_progress``, so a plan abandoned mid-lifecycle
      still reaches the post-finalize sentinel its dormant consumers match on, while
      its unstarted phases stay ``pending``.

    A record whose ``phases`` could not be read in full is handled separately in both
    directions, because an unknown open-phase set is not an empty one:

    - a COMPLETION archive — no ``--reason``, or a reason whose stripped, casefolded
      form is in :data:`_COMPLETION_ASSERTING_ARCHIVE_REASONS` — is REFUSED
      (``error: phases_unexaminable``): the gate below cannot establish that
      ``6-finalize`` is closed, and a guard whose job is to refuse must fail closed
      rather than fall through;
    - a DELIBERATE non-completion ``--reason`` archive still proceeds, but PRESERVES
      the existing ``current_phase`` instead of writing ``complete``, and reports
      ``phase_closure: partial`` with the reason.

    A non-completion ``--reason`` archive is exempt from the blocking-findings refusal
    but not from its evaluation: its result carries ``findings_gate:
    exempted_by_reason`` and ``pending_actionable_count`` (an integer, or
    :data:`PENDING_COUNT_UNEVALUABLE`), and it emits exactly one WARNING decision-log
    line naming the reason and that count.

    This is deliberately NOT identical to ``cmd_transition``: that verb advances one
    phase at a time through a plan that is still running, whereas archive closes out
    whatever state the plan was abandoned in.

    Archive is also the SECOND consumption point for ``metadata.loop_back_reentry``.
    A plan archived while a re-entry is still open never reaches the guarded boundary
    at which ``cmd_transition`` would consume that marker, so it is consumed here and
    the archived record states that the re-entry ended without completing. Both the pop
    and that outcome land in the same write that closes the phases — see
    ``status-lifecycle.md`` § "Loop-back re-entry marker: two consumption points".
    """
    require_valid_plan_id(args)

    # An empty or whitespace-only --reason names no reason, so it is refused before
    # anything is read or moved. Accepting it would route a reason-less close through
    # the exempt path. Every surviving reason is stripped once here: the stripped form
    # is what is persisted and reported, and its casefolded form is what the
    # completion-asserting membership test below reads.
    reason = getattr(args, 'reason', None)
    if reason is not None:
        reason = reason.strip()
        if not reason:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': ARCHIVE_REASON_EMPTY_ERROR,
                'message': (
                    f'Refusing to archive {args.plan_id!r}: --reason is empty or whitespace-only. '
                    'Omit --reason for a completion archive, or name the deliberate reason.'
                ),
            }

    plan_dir = get_plan_dir(args.plan_id)
    if not plan_dir.exists():
        return {'status': 'error', 'plan_id': args.plan_id, 'error': 'not_found', 'message': 'Plan directory not found'}

    date_prefix = now_utc_iso()[:10]  # YYYY-MM-DD
    archive_name = f'{date_prefix}-{args.plan_id}'
    archive_dir = get_archive_dir()
    archive_path = archive_dir / archive_name

    if args.dry_run:
        return {'status': 'success', 'plan_id': args.plan_id, 'dry_run': True, 'would_archive_to': str(archive_path)}

    # Atomic phase close: load status, mark the active phase done, set the
    # post-finalize sentinel when all phases are complete, then write back
    # to the live plan directory BEFORE the shutil.move. This guarantees the
    # archived status.json reflects the closed state — historically this
    # was attempted via a follow-up `transition --completed 6-finalize`
    # call, but that always failed because shutil.move had already
    # invalidated the live path.
    status = require_status(args)
    if status is None:
        # Plan dir exists but status.json is missing/unreadable. Fail
        # loudly via require_status's error contract instead of moving the
        # broken plan into the archive — silent archives mask data loss.
        return None

    # Finalize completion boundary (D2): a NORMAL-completion archive asserts the
    # blocking-findings STATE, the same call → state conversion cmd_transition
    # applies. ``archive-plan`` (the production terminal step) calls
    # ``manage-status archive`` with NO --reason while the plan is still in
    # ``6-finalize``, so that genuine-completion path is gated — and so is an
    # archive whose --reason ASSERTS completion
    # (:data:`_COMPLETION_ASSERTING_ARCHIVE_REASONS`), because a reason claiming
    # the plan completed is exactly the close the gate guards. Two exemptions:
    #  - A DELIBERATE archive carrying any OTHER --reason (an abandonment /
    #    low-confidence close): the operator chose to close the plan regardless of
    #    pending findings, and blocking that would strand it. The exemption covers
    #    the refusal only — the findings state is still evaluated and reported
    #    (``findings_gate: exempted_by_reason`` plus ``pending_actionable_count``,
    #    and one WARNING decision-log line), so an exempt close is never silent.
    #  - An already-``complete`` plan being garbage-collected by the cleanup pass
    #    (``planning.md`` § cleanup archives ``current_phase == 'complete'`` plans
    #    with no --reason): the completion decision was already made and gated at
    #    the time; re-gating a legacy plan's cleanup on a stale pending record
    #    (exactly the pre-D3 residue this plan fixes) would wedge cleanup. The
    #    gate therefore fires only while the plan is actively IN finalize.
    # On refusal, return before the phase-close write and the shutil.move.
    #
    # The gate reads the OPEN-PHASE SET, not ``current_phase``. A backward
    # ``cmd_set_phase`` from ``6-finalize`` to ``5-execute`` leaves BOTH phases
    # ``in_progress`` while moving ``current_phase`` to ``5-execute`` — so a
    # ``current_phase`` equality test does not fire in exactly the state a loop-back
    # produces, and a no-reason archive could close both phases and archive the plan
    # with actionable findings still pending. Finalize being OPEN is the condition the
    # gate is about; which phase is nominally current is not.
    open_scan = in_progress_phases(status)
    exemption_report: dict[str, Any] | None = None
    completion_gate_ran = False
    if reason is None or _normalize_archive_reason(reason) in _COMPLETION_ASSERTING_ARCHIVE_REASONS:
        # Fail CLOSED on an unexaminable record. This guard's job is to refuse, and a
        # scan that could not read the phase structure cannot establish that
        # ``6-finalize`` is closed — falling through would let the archive proceed on
        # the strength of a question nobody answered. The remedy is in the message: a
        # deliberate non-completion ``--reason`` archive is the sanctioned way to close
        # a structurally broken plan, and it takes the operator's decision on the record.
        if not open_scan.examinable:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'phases_unexaminable',
                'unexaminable': list(open_scan.unexaminable),
                'message': (
                    f'Refusing a completion archive of {args.plan_id!r}: its phases could not be '
                    f'read in full ({"; ".join(open_scan.unexaminable)}), so whether 6-finalize is '
                    'still open — and therefore whether the blocking-findings gate applies — could '
                    'not be established. Repair the phases, or archive deliberately with a '
                    'non-completion --reason.'
                ),
            }
        if any(phase.get('name') in _COMPLETION_GUARD_PHASES for phase in open_scan.phases):
            findings_refusal = _finalize_findings_refusal(args.plan_id, status)
            if findings_refusal is not None:
                return findings_refusal
            completion_gate_ran = True
    else:
        exemption_report = _exempt_archive_findings_report(args.plan_id, status, reason)

    # Close EVERY open phase, not the first one found. The retired form took the first
    # phase whose status was merely ``!= done`` and closed that one alone, which failed
    # in both directions at once: a plan holding two ``in_progress`` phases kept the
    # second one recorded as running forever (the permanent archived record then said a
    # phase was still in flight), and a ``pending`` phase — one that never started —
    # satisfied ``!= done`` and was written ``done``, fabricating a fresh false record
    # of work that never happened. ``in_progress_phases`` reports only the closable
    # status, so both halves are fixed by the same call.
    for phase in open_scan.phases:
        phase['status'] = PHASE_STATUS_DONE
    # Re-scan AFTER the closure loop: the post-condition is a statement about the
    # document as it now stands, not about the pre-closure snapshot.
    closure_scan = in_progress_phases(status)
    # The completion gate is "no phase remains ``in_progress``", NOT "every phase is
    # ``done``". The retired ``all(done)`` predicate could never fire for a plan
    # abandoned mid-lifecycle — its untouched ``pending`` phases are not ``done`` and
    # must stay that way — so such a plan was archived with ``current_phase`` frozen at
    # its last phase and never reached the post-finalize sentinel its dormant consumers
    # match on. Stated as the explicit post-condition rather than an unconditional
    # write: the loop above has just closed every open phase, so the predicate holds by
    # construction today, and keeping it means a future change that narrows the closure
    # set cannot silently start claiming completion over a phase left running.
    #
    # ``examinable`` is the other conjunct, and it is what stops this write from being
    # the false claim it used to be. A record whose phases could not be read in full
    # has an UNKNOWN open-phase set, so ``complete`` — the post-finalize sentinel
    # dormant consumers match on — would assert a completion nothing established. Such
    # a record keeps whatever lifecycle state it already carried; the archive still
    # happens (a deliberate ``--reason`` close of a broken plan must not be stranded),
    # and ``phase_closure`` on the result says which of the two paths ran.
    if closure_scan.examinable and not closure_scan.phases:
        status['current_phase'] = 'complete'
    # Consume the loop-back re-entry marker when one is still open. ``cmd_transition``
    # consumes it at the next guarded boundary, but a plan archived while a re-entry is
    # still open never REACHES that boundary — so without this the marker rode into the
    # permanent record still asserting that a loop-back was in flight. Archive is
    # therefore the SECOND consumption point for the ONE marker, never a second marker:
    # what is recorded here is that the re-entry ENDED WITHOUT COMPLETING, which is what
    # actually happened, rather than the marker being silently dropped.
    #
    # The pop and the outcome write both happen BEFORE the single ``write_status`` below,
    # so they land in the SAME write that closes the phases. A follow-up write would be a
    # second commit of the same document, and after ``shutil.move`` the live plan path no
    # longer resolves — exactly the failure the atomic phase-close exists to avoid.
    metadata = normalize_metadata(status)
    # The criteria-gate outcome is recorded on the SAME write that closes the phases,
    # because this is the production finalize completion (``archive-plan``) and after
    # ``shutil.move`` no second write can reach the live path. It is scoped to the
    # completion archive that ran the completion gate: a deliberate close of an
    # abandoned plan graded nothing, so it records nothing.
    if completion_gate_ran:
        criteria_gate = _criteria_gate_note(args.plan_id, status)
        if criteria_gate is not None:
            metadata['criteria_gate'] = criteria_gate
        else:
            metadata.pop('criteria_gate', None)
    loop_back_marker = metadata.pop('loop_back_reentry', None)
    if loop_back_marker is not None:
        # A structurally odd marker (not a dict) is still consumed rather than left
        # behind: the record it would otherwise leave is the thing being corrected.
        marker_fields = loop_back_marker if isinstance(loop_back_marker, dict) else {}
        reentry_outcome: dict[str, Any] = {
            'outcome': 'ended_without_completing',
            'from_phase': marker_fields.get('from_phase', 'unknown'),
            'to_phase': marker_fields.get('to_phase', 'unknown'),
            'consumed_at': now_utc_iso(),
            'consumed_by': 'archive',
        }
        scheduled_at = marker_fields.get('at')
        if scheduled_at is not None:
            reentry_outcome['scheduled_at'] = scheduled_at
        metadata['loop_back_reentry_outcome'] = reentry_outcome
        log_entry(
            'decision',
            args.plan_id,
            'INFO',
            f'(plan-marshall:manage-status) Loop-back re-entry marker consumed at archive '
            f'(scheduled by {reentry_outcome["from_phase"]} loop_back to '
            f'{reentry_outcome["to_phase"]}) — the plan was archived before the re-entry '
            'reached a guarded boundary, so the archived record states that the re-entry '
            'ended without completing',
        )
    # Drop any in-flight terminal-title token (any TITLE_TOKEN_STATES value —
    # lock-waiting/lock-owned/build-busy) before archiving. An archived plan
    # holds no live coordination state worth arbitrating over, so this pop is
    # owner-agnostic: a single pop covers every record regardless of its owner.
    # ``preserve_title_token=False`` on the write below is what makes the pop
    # stick — the default write path deliberately carries the live record over,
    # and archive is the one writer that intends to discard it.
    status.pop('title_token', None)
    # Persist optional --reason into status.metadata.archived_reason before
    # write_status so the archived status.json carries the structured reason.
    # Absent --reason leaves the field unset (no schema migration). Mirrors the
    # additive-metadata contract used elsewhere in this module.
    if reason is not None:
        metadata = status.setdefault('metadata', {})
        metadata['archived_reason'] = reason
    write_status(args.plan_id, status, preserve_title_token=False)

    # This write makes the plan terminal and drops its token, so its RENDERED
    # projection changes — which obliges a paired delivery exactly as every other
    # current_phase write does. Fired here, BEFORE the move, while the live plan
    # path still resolves. The seam binds and settles the state; the repaint is
    # deferred to the next hook event, which reads the archived status.json
    # through this very binding.
    _surface_drive(args.plan_id)

    archive_dir.mkdir(parents=True, exist_ok=True)
    shutil.move(str(plan_dir), str(archive_path))

    # NO binding release here, deliberately. The terminal title this archive just
    # persisted is painted by the NEXT hook event, which can only resolve the plan
    # while the session binding survives — releasing it here would destroy the
    # delivery route for the state we just wrote. SessionStart:clear (the sole
    # release point, Claude target — see
    # platform-runtime/standards/terminal-title-architecture.md § Channel
    # Delivery Contract ruling (b)) is where it is released, and `session doctor`
    # exempts this slot from GC until the terminal state has actually been
    # delivered.

    # ``phase_closure`` mirrors the census cohort row's ``complete``/``partial`` pair:
    # the verdict is published on every archive response that PERFORMS THE MOVE, and the
    # ``reason`` naming the shortfall accompanies only the degraded one. A caller therefore
    # never has to infer from a bare ``success`` whether the phase closure it just triggered
    # actually covered the whole record. It is scoped to the moving payload rather than to
    # every response because both the refusals above and the ``--dry-run`` early return —
    # itself a ``success`` — return BEFORE the phase-close write, so neither reports a
    # closure, none having been attempted.
    result: dict[str, Any] = {
        'status': 'success',
        'plan_id': args.plan_id,
        'archived_to': str(archive_path),
        'phase_closure': 'complete' if closure_scan.examinable else 'partial',
    }
    if not closure_scan.examinable:
        result['phase_closure_reason'] = (
            f'the phases of {args.plan_id!r} could not be read in full, so the open-phase set is '
            f'unknown and the existing current_phase was preserved rather than written complete: '
            f'{"; ".join(closure_scan.unexaminable)}'
        )
    if exemption_report is not None:
        result.update(exemption_report)
    return result


#: The closed vocabulary :attr:`LessonCarryBack.action` reports.
#:
#: - ``restored`` — the plan directory was scanned, DID carry ``lesson-*.md``
#:   files, and EVERY one of them landed in the corpus.
#: - ``restore_incomplete`` — the plan directory was scanned and carried lesson
#:   files, but at least one did NOT land. ``restored_ids`` / ``skipped`` say
#:   which; ``restored_ids`` is legitimately empty when none landed. This is
#:   the state that fires the ``cmd_delete_plan`` veto.
#: - ``no_lesson_file`` — the plan directory was scanned and carried none. The
#:   benign zero.
#: - ``plan_dir_unresolved`` — the carry-back could not look: the plan directory
#:   is gone, or the main-anchored lessons store could not be resolved AND the
#:   directory carried lesson files that consequently could not land. A
#:   store-unresolved scan over a directory carrying NO lesson file is
#:   ``no_lesson_file``, not this value: that directory WAS scanned and holds
#:   nothing to restore, so the benign zero is the honest action and
#:   ``store_resolution: unresolved`` is what records that the corpus was never
#:   reached. Consumers therefore read BOTH fields — ``action`` says what the
#:   scan found, ``store_resolution`` says whether the corpus was reachable —
#:   and neither alone answers both questions.
#: - ``not_attempted`` — the carry-back was opted out of via
#:   ``--no-restore-lessons``, so nothing was scanned and no store was
#:   resolved. Any lesson the directory carries is discarded with it.
#:
#: The four values this set SHARES with ``_lessons_query.RESTORE_ACTIONS``
#: carry identical meanings there, so the two lesson-restore surfaces answer
#: the "which kind of zero is this?" question the same way. That relationship
#: is ENCODED as a union rather than restated as literals, so the shared four
#: cannot drift apart silently. The sets are NOT equal, and deliberately so:
#: ``not_attempted`` is producible only here, because only ``delete-plan`` has
#: an opt-out flag. A superset derivation is precisely not the equality claim
#: this docstring once made — claiming equality while the two disagreed on what
#: ``restored`` means was itself a contract drift, and a consumer trusting the
#: claim would carry the wrong meaning across surfaces.
CARRY_BACK_ACTIONS = RESTORE_ACTIONS | frozenset({'not_attempted'})


class LessonCarryBack(NamedTuple):
    """Outcome of the ``delete-plan`` lesson carry-back.

    Replaces the previous ``(bool, list[str])`` tuple outright: that shape could
    not express EITHER of the two ways the carry-back fails silently — a plan
    directory it never looked at, and a lesson it looked at but did not land.
    Both mattered here more than anywhere else on the lesson path, because the
    caller deletes the directory holding the only copy immediately afterwards.

    Attributes:
        action: One of :data:`CARRY_BACK_ACTIONS`.
        store_resolution: How the lessons store resolved, over
            ``_lessons_io.STORE_RESOLUTIONS``. ``unresolved`` on the
            ``not_attempted`` path too — that path resolves no store, and
            reporting a resolution it never performed is the same fail-open in
            miniature.
        lessons_dir: The corpus path lessons were moved into, or ``''`` when the
            store did not resolve or was never consulted.
        restored_ids: Lesson ids that successfully landed in the corpus.
        skipped: One ``{lesson_id, reason}`` row per carried lesson that did NOT
            land. A non-empty list means the plan directory still holds the only
            copy of those lessons.
        detail: Human-readable provenance naming the substrate or the failure.
    """

    action: str
    store_resolution: str
    lessons_dir: str
    restored_ids: list[str]
    skipped: list[dict[str, str]]
    detail: str


def _restore_lesson_from_plan_dir(plan_id: str, plan_dir: Path) -> LessonCarryBack:
    """Scan ``plan_dir`` for lesson-{id}.md files and move each back to the corpus.

    The destination resolves through the main-anchored lessons-store handle
    (``_lessons_io.resolve_lesson_store``), NOT through the cwd-keyed
    ``base_path()``: this helper runs from ``delete-plan``, which a
    worktree-pinned caller invokes routinely, and a cwd-keyed resolution would
    restore the lesson into the worktree's own empty corpus — a store that is
    discarded when the worktree goes away.

    Every carried lesson that does not land is REPORTED in
    :attr:`LessonCarryBack.skipped` rather than silently ``continue``-skipped.
    The silent skip was the sharpest edge on the whole lesson path: the caller
    deletes the plan directory right after this returns, so a dropped collision
    destroyed the only copy of a lesson with no signal anywhere.

    Args:
        plan_id: The plan being deleted (used for the work-log entry).
        plan_dir: The plan directory to scan.

    Returns:
        A :class:`LessonCarryBack` describing what was scanned, what landed, and
        what did not.
    """
    from _lessons_io import resolve_lesson_store

    if not plan_dir.exists():
        return LessonCarryBack(
            'plan_dir_unresolved',
            'unresolved',
            '',
            [],
            [],
            f'Plan directory {plan_dir} does not exist, so it was never scanned for lesson files.',
        )

    matches = sorted(plan_dir.glob('lesson-*.md'))

    store = resolve_lesson_store()
    if store.path is None:
        # Could not look at the corpus. When the plan directory carries lessons,
        # every one of them is un-landed and the caller MUST NOT delete the
        # directory holding them.
        return LessonCarryBack(
            'plan_dir_unresolved' if matches else 'no_lesson_file',
            store.resolution,
            '',
            [],
            [{'lesson_id': m.stem[len('lesson-') :], 'reason': 'store_unresolved'} for m in matches],
            store.detail,
        )

    if not matches:
        return LessonCarryBack('no_lesson_file', store.resolution, str(store.path), [], [], store.detail)

    lessons_dir = store.path.resolve()
    lessons_dir.mkdir(parents=True, exist_ok=True)

    restored_ids: list[str] = []
    skipped: list[dict[str, str]] = []
    for match in matches:
        # The id comes from the MATCHED name, never from a resolved one. A
        # symlinked ``lesson-*.md`` resolves OUT of the plan directory, so an id
        # read off the resolved path describes the link's target rather than the
        # file the plan actually carries — and the traversal guard below would
        # then be inspecting the wrong name entirely.
        lesson_id = match.stem[len('lesson-') :]
        if any(sep in lesson_id for sep in ('/', '\\', '..')):
            skipped.append({'lesson_id': lesson_id, 'reason': 'path_traversal'})
            continue

        # Only a regular, non-symlinked file may be carried back. For a symlink
        # (or a directory, FIFO, device node) the move would relocate whatever
        # the entry points AT — an arbitrary file outside the plan directory,
        # removed from its own location — on the code path whose caller deletes
        # that directory immediately afterwards. Reporting the rejection as a
        # skip is what routes it into the veto instead of dropping it silently.
        if match.is_symlink() or not match.is_file():
            skipped.append({'lesson_id': lesson_id, 'reason': 'unsafe_source'})
            continue

        destination = (lessons_dir / f'{lesson_id}.md').resolve()
        if destination.parent != lessons_dir:
            skipped.append({'lesson_id': lesson_id, 'reason': 'path_traversal'})
            continue

        # Claim the destination with a no-replace create: ``O_EXCL`` makes the
        # collision test and the claim ONE operation. A separate ``exists()``
        # probe followed by a replacing move is a TOCTOU pair — a destination
        # created between the two is silently overwritten and the incumbent
        # lesson is lost, which is exactly the irrecoverable loss this
        # carry-back exists to prevent. A lost race is the ordinary
        # ``destination_exists`` skip, so it fires the veto like any other.
        try:
            claim_fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            skipped.append({'lesson_id': lesson_id, 'reason': 'destination_exists'})
            continue

        # Write THROUGH the claim fd. Closing it and handing the PATH back to a
        # copy helper would discard the guarantee the claim just bought: the
        # reopen is a SECOND name lookup, and between the close and it a
        # concurrent process can unlink the claimed entry and leave a symlink
        # under that name — which a ``'wb'`` reopen follows, truncating whatever
        # it points at. The claim would then protect only the collision test and
        # never the write it exists to make safe. A descriptor names the claimed
        # inode itself, so nothing swapped in under the name afterwards can be
        # written to. ``os.fdopen`` takes ownership of the fd, and entering it
        # FIRST means the ``with`` closes it exactly once even when opening the
        # source raises.
        #
        # Copy-then-unlink rather than move: the source stays in place until the
        # claim is filled, so no failure between the claim and the copy can
        # leave the lesson existing nowhere.
        try:
            with os.fdopen(claim_fd, 'wb') as claimed, match.open('rb') as carried:
                shutil.copyfileobj(carried, claimed)
        except OSError:
            # The empty claim must not outlive a failed copy — left behind, it
            # turns every later carry-back of this id into a
            # ``destination_exists`` skip against a corpus entry holding none
            # of the lesson.
            destination.unlink(missing_ok=True)
            raise
        match.unlink()
        log_entry(
            'work',
            plan_id,
            'INFO',
            f'[RESTORE] (plan-marshall:manage-status:delete-plan) Restored lesson file '
            f'lesson-{lesson_id}.md to {destination} before plan-dir deletion',
        )
        restored_ids.append(lesson_id)

    # ``restored`` asserts that every carried lesson landed. When any did not,
    # the honest value is ``restore_incomplete`` — reporting ``restored`` over a
    # possibly-empty ``restored_ids`` claims the one thing the value promises.
    return LessonCarryBack(
        'restore_incomplete' if skipped else 'restored',
        store.resolution,
        str(lessons_dir),
        restored_ids,
        skipped,
        store.detail,
    )


def cmd_delete_plan(args: argparse.Namespace) -> dict[str, Any]:
    """Delete an entire plan directory.

    The lesson carry-back runs FIRST and can VETO the deletion. When any lesson
    the plan carries did not land in the main-anchored corpus — a destination
    collision, a traversal-shaped id, or a store that would not resolve — the
    plan directory holds the only copy, so the delete is refused with
    ``error: lesson_carry_back_incomplete`` and the directory is left intact.
    Deleting anyway is unrecoverable, and the refusal is what makes the
    previously-silent per-file skip impossible to lose a lesson through.

    ``--no-restore-lessons`` opts out of the carry-back entirely; the veto is
    part of the carry-back, so opting out also opts out of the veto. That path
    reports ``lesson_carry_back_action: not_attempted`` with
    ``lesson_store_resolution: unresolved`` — it scanned nothing and resolved
    nothing, so it may claim neither the benign scanned-and-empty outcome nor a
    resolution it never performed. The distinction is the whole audit value of
    the payload: this is the one branch that can destroy a carried lesson.
    """
    require_valid_plan_id(args)

    plan_dir = get_plan_dir(args.plan_id)

    if not plan_dir.exists():
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'plan_not_found',
            'message': f'Plan directory does not exist: {plan_dir}',
        }

    # Auto-restore moved lesson files (default behaviour; opt-out via
    # ``--no-restore-lessons``). Plans derived from multiple lessons can
    # carry more than one ``lesson-*.md`` file; restore them all.
    #
    # The opt-out sentinel must NOT borrow the benign scanned-and-empty answer:
    # this path scans nothing and never calls ``resolve_lesson_store``, so
    # claiming ``no_lesson_file`` (defined as "SCANNED and carried none") and
    # ``main_anchored`` (a resolution that never happened) reports the verified
    # zero for the one branch that can silently discard a carried lesson. An
    # auditor reading the payload could not tell "deleted a plan that verifiably
    # carried no lesson" from "deleted a plan whose lessons went unexamined".
    carry_back = LessonCarryBack(
        'not_attempted',
        'unresolved',
        '',
        [],
        [],
        'carry-back not attempted (--no-restore-lessons): the plan directory was '
        'never scanned and no lessons store was resolved, so any lesson it '
        'carries is discarded with it',
    )
    if not getattr(args, 'no_restore_lessons', False):
        carry_back = _restore_lesson_from_plan_dir(args.plan_id, plan_dir)

    # Carry-back veto: refuse to delete the directory holding the only copy of a
    # lesson that did not land. Membership is tested against the skipped list's
    # LENGTH, never its truthiness, so the guard reads the same whether the list
    # is empty or absent.
    if len(carry_back.skipped) > 0:
        skipped_ids = [row['lesson_id'] for row in carry_back.skipped]
        log_entry(
            'work',
            args.plan_id,
            'ERROR',
            f'[BLOCKED] (plan-marshall:manage-status:delete-plan) Refusing to delete '
            f'{plan_dir}: {len(skipped_ids)} carried lesson(s) did not land in the '
            f'corpus — {", ".join(skipped_ids)}',
        )
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'lesson_carry_back_incomplete',
            'action': 'refused',
            'path': str(plan_dir),
            'lesson_carry_back_action': carry_back.action,
            'lesson_store_resolution': carry_back.store_resolution,
            'lessons_dir': carry_back.lessons_dir,
            'lesson_restored': len(carry_back.restored_ids) > 0,
            'restored_lesson_ids': carry_back.restored_ids,
            'skipped_lessons': carry_back.skipped,
            'message': (
                f'{len(skipped_ids)} carried lesson(s) could not be restored '
                f'({", ".join(skipped_ids)}); the plan directory holds the only copy, '
                f'so it was NOT deleted. Resolve the conflict, or pass '
                f'--no-restore-lessons to delete anyway and discard them. '
                f'Store: {carry_back.detail}'
            ),
        }

    # Count files before deletion for audit trail
    files_removed = sum(1 for _ in plan_dir.rglob('*') if _.is_file())

    try:
        shutil.rmtree(plan_dir)
        log_entry('work', args.plan_id, 'INFO', f'[MANAGE-STATUS] Deleted plan ({files_removed} files)')
        result: dict[str, Any] = {
            'status': 'success',
            'plan_id': args.plan_id,
            'action': 'deleted',
            'path': str(plan_dir),
            'files_removed': files_removed,
            'lesson_carry_back_action': carry_back.action,
            'lesson_store_resolution': carry_back.store_resolution,
            'lessons_dir': carry_back.lessons_dir,
            'lesson_restored': len(carry_back.restored_ids) > 0,
            'restored_lesson_ids': carry_back.restored_ids,
            'skipped_lessons': carry_back.skipped,
        }
        return result
    except PermissionError as e:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'permission_denied',
            'message': f'Permission denied: {e}',
        }
    except Exception as e:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'delete_failed',
            'message': f'Failed to delete plan directory: {e}',
        }
