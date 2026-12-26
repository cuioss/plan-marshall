#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Atomic phase-5 move-in: materialize the worktree and move plan state in.

Notation: ``plan-marshall:workflow-integration-git:prepare_execute``

This is a single-action standalone script that, in ONE call, performs the
phase-5 materialization step of the move-based, cwd-pinned hermetic worktree
model (ADR-002, solution_outline.md §4):

  1. **Materialize** the worktree + feature branch (delegating to the existing
     ``git-workflow.py worktree-create`` machinery so a single code path owns
     ``git worktree add`` + ``.plan`` bookkeeping).
  2. **Move** (not copy) the plan directory (``.plan/local/plans/{plan_id}``)
     from the main checkout into the worktree-resident location. The executor
     (``.plan/execute-script.py``) is NOT moved — it is per-tree DERIVED state:
     main's copy stays present and untouched, and a worktree-bound copy is
     GENERATED into the worktree (via ``generate_executor --marketplace-root``).
  3. **Set up** project-declared derived state: the argv lists under
     ``plan.phase-5-execute.worktree_setup_commands`` run with cwd pinned to the
     worktree (non-fatal; each outcome is reported in ``worktree_setup[]``).
  4. **Return** a status TOON carrying the canonical ``worktree_path`` and a
     ``status`` field.

Concurrency / crash correctness (solution_outline.md §4 "Concurrency-correctness
note"): the move-in is a check-then-act sequence with TOCTOU windows (a
concurrent session, an aborted prior attempt, or a crash mid-move). The script
is therefore:

  * **Idempotent** — an already-moved-in plan (real plan dir already resident
    in the worktree) is a no-op success that returns the same ``worktree_path``.
  * **Atomic-with-rollback** — a partial move failure rolls back so the plan
    state is left WHOLLY on main, never half-moved, and returns ``status:
    error``. The D3 resolver's "nearest ancestor ``.plan/local``" walk-up is the
    structural backstop, but this script never deliberately leaves a half-moved
    location for the resolver to stumble onto.

CWD design (solution_outline.md §4 "CWD design"): a subprocess cannot mutate its
parent's cwd, so this script does NOT change the caller's cwd. It RETURNS the
canonical worktree path; the phase-5 orchestrator pins ITS OWN cwd to that path
(D8 wires the pin). The script reads :func:`os.getcwd` once at entry and asserts
it is unchanged at every exit path as a defensive self-check.

See the TOCTOU / check-then-act mitigation menu in
``ref-code-quality/standards/code-organization.md#toctou--check-then-act-hazards``.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
from argparse import Namespace
from pathlib import Path
from typing import Any

from _executor_slot import executor_landed, worktree_executor_path
from file_ops import (
    TRACKED_CONFIG_ENV_OVERRIDES,
    get_plan_dir,
    get_worktree_root,
)
from marketplace_bundles import resolve_sibling_skill_path
from marketplace_paths import PLAN_DIR_NAME
from target_context import MARKETPLACE_ROOT_ENV
from triage_helpers import (
    ErrorCode,
    create_workflow_cli,
    make_error,
    print_toon,
    safe_main,
)

# ---------------------------------------------------------------------------
# worktree-create delegation
# ---------------------------------------------------------------------------
# git-workflow.py is kebab-case (not a valid module identifier), so load it via
# importlib to reuse cmd_worktree_create rather than re-implementing
# ``git worktree add`` + bookkeeping. Sharing the single materialization code
# path is the explicit design intent (solution_outline.md §4).

_THIS_DIR = Path(__file__).resolve().parent
_GIT_WORKFLOW_PATH = _THIS_DIR / 'git-workflow.py'


def _load_git_workflow() -> Any:
    """Import ``git-workflow.py`` by file path (kebab-case filename)."""
    spec = importlib.util.spec_from_file_location('git_workflow', _GIT_WORKFLOW_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load git-workflow.py from {_GIT_WORKFLOW_PATH}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# move-in primitives
# ---------------------------------------------------------------------------
#
# A "move-in slot" pairs a source path on the main checkout with its
# worktree-resident destination. Under the move-based model (ADR-002) the
# worktree owns a fully REAL ``.plan/local`` with NO symlinks: ``worktree-create``
# materializes ``.plan/local`` as a real directory, and the move-in lands the
# real plan dir + executor inside it. There is no symlink for the move-in to
# replace; the genuinely-shared cross-session corpora are reached by the
# main-anchored resolver, not by filesystem symlinks.


def _is_real_moved_in(dst: Path) -> bool:
    """Return True when ``dst`` is a real (non-symlink) materialized path AND no
    ancestor up to the ``.plan`` directory is a symlink.

    Applies to the plan-dir move-in slot (``.plan/local/plans/{id}``). Walking
    up to the ``.plan`` directory and rejecting any symlinked ancestor keeps the
    "already moved in" verdict robust to residual symlink traversal: under the
    no-symlink model every ancestor is a real directory, so a ``dst`` reachable
    only through a symlinked ancestor is rejected as not-yet-moved (correct
    first-run behaviour).
    """
    if not (dst.exists() and not dst.is_symlink()):
        return False
    curr = dst.parent
    while curr != curr.parent:
        if curr.is_symlink():
            return False
        if curr.name == PLAN_DIR_NAME:
            break
        curr = curr.parent
    return True


def _worktree_holds_moved_in_plan(worktree_path: Path, plan_id: str) -> bool:
    """Return True when the materialized worktree already holds a real, moved-in
    plan dir — a resolution-robust recognition of a healthy re-entry.

    Unlike :func:`_is_real_moved_in`, which walks the RAW (unresolved) ancestors
    and rejects on ANY symlinked ancestor up to ``.plan`` (the strict first-run
    guard), this canonicalizes the worktree-resident plan dir with ``resolve()``
    before checking existence. A plan dir legitimately moved into a worktree
    whose path traverses a symlinked-but-real ancestor (a symlinked worktrees
    root, or ``/tmp`` -> ``/private/tmp`` on macOS) is a REAL move-in that the
    strict walk false-negatives; the resolved check recovers it. The worktree's
    OWN ``.plan/local`` must still be a real (non-symlink) directory — a
    symlinked ``.plan/local`` is a blocking residue rejected upstream and is
    re-rejected here so this recognition never green-lights a blocking re-entry.

    Boundary check (CWE-59): resolving ``wt_plan_dir`` alone would follow a
    symlink placed anywhere along ``.plan/local/plans/{plan_id}`` to a target
    outside ``worktree_path`` and still report a healthy re-entry. Both sides
    are resolved and compared with :meth:`Path.is_relative_to` so the legitimate
    symlinked-but-real-ancestor case (the resolved plan dir still lands under
    the resolved worktree root) keeps recognising a healthy re-entry, while a
    plan-dir symlink that escapes the worktree root is rejected. The final
    ``{plan_id}`` component is additionally rejected when it is ITSELF a symlink
    (before the ``resolve()`` collapses it), because a ``{plan_id}`` symlink
    whose target is ANOTHER in-worktree plan dir stays under the worktree root
    and would pass the containment check while associating ``plan_id`` with the
    wrong plan's state.
    """
    wt_plan_dir = worktree_path / PLAN_DIR_NAME / 'local' / 'plans' / plan_id
    wt_plan_local = worktree_path / PLAN_DIR_NAME / 'local'
    try:
        if wt_plan_local.is_symlink() or wt_plan_dir.is_symlink():
            return False
        resolved_plan_dir = wt_plan_dir.resolve()
        if not resolved_plan_dir.is_relative_to(worktree_path.resolve()):
            return False
        return resolved_plan_dir.is_dir()
    except OSError:
        return False


def _move_in_slot(src: Path, dst: Path) -> None:
    """Move ``src`` to ``dst``, replacing any stale dst first.

    The destination's parent must already exist (the worktree's ``.plan`` /
    ``.plan/local`` tree is materialized as a REAL directory by ``git worktree
    add`` + ``worktree-create``). The ``dst.is_symlink()`` unlink branch is a
    defensive no-op under the no-symlink model (the leaf is absent on a fresh
    move-in and the parent is real) but is retained as harmless robustness.
    """
    if dst.is_symlink():
        dst.unlink()
    elif dst.exists():
        # A real path already occupies the destination — refuse rather than
        # silently clobber. The idempotence guard in run_prepare_execute()
        # short-circuits the already-moved-in case before reaching here, so a
        # real dst at this point is an unexpected collision.
        raise FileExistsError(f'destination already occupied by real path: {dst}')
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))


def _restore_slot(src: Path, dst: Path) -> None:
    """Best-effort inverse of :func:`_move_in_slot` for rollback.

    Moves a successfully-moved ``dst`` back to ``src`` so a partial failure
    leaves the plan state WHOLLY on main. Swallows errors — rollback runs on the
    error path and must not mask the original failure.
    """
    try:
        if _is_real_moved_in(dst) and not src.exists():
            src.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst), str(src))
    except OSError:
        pass


# ---------------------------------------------------------------------------
# worktree-bound executor generation
# ---------------------------------------------------------------------------
#
# The executor is per-tree DERIVED state, NOT a moved slot: main's copy stays
# present and untouched, and the worktree gets its own copy with worktree-bound
# mappings, generated here. This mirrors the worktree-fresh-executor pattern in
# finalize-step-plugin-doctor.
#
# Three distinct executor-production points exist; this is the first:
#   1. THIS one — universal generation for a NEW worktree at move-in. Every new
#      worktree needs a working executor, meta-project or not.
#   2. The worktree-side REgeneration after a script-set-changing rebase, in
#      ``git-workflow worktree-rebase-to`` (see
#      ``standards/worktree-handling.md`` § "Post-Rebase Executor Refresh").
#      Also universal, but conditional on positively-detected drift.
#   3. The meta-project-only, post-merge REgeneration of MAIN's executor by
#      ``project:finalize-step-sync-plugin-cache``.
#
# The executor is the one piece of derived state every worktree needs. Any OTHER
# git-ignored derived state a project needs in a fresh worktree (a generated
# output tree, a cache) is project-declared, not hard-coded here: the
# ``plan.phase-5-execute.worktree_setup_commands`` seam below runs those commands
# right after the executor is produced, on the same move-in and re-entry paths.

_GENERATE_EXECUTOR_PATH = resolve_sibling_skill_path(
    Path(__file__), 'plan-marshall', 'skills/tools-script-executor/scripts/generate_executor.py'
)

#: Upper bound for ONE generator invocation. The generator scans an install
#: (inventory plus coverage), so the bound is generous; it exists so a stalled
#: cache lookup is reported as a failed attempt instead of hanging the caller
#: that asked for a non-fatal production step.
_GENERATOR_TIMEOUT_SECONDS = 900


#: Re-exported under this module's historical private names so the many call
#: sites below (and their tests) keep reading naturally. The definitions live in
#: ``_executor_slot`` because ``git-workflow``'s post-rebase refresh produces the
#: SAME artifact and must agree with this module on both the path and what
#: counts as landed.
_worktree_executor_path = worktree_executor_path
_executor_landed = executor_landed


#: Status-metadata key persisted by the move-in seam once the worktree is
#: materialized. Dispatch and Bucket-B invocation guards read this flag and
#: refuse while it is unset when ``use_worktree`` is true. No script gate
#: binds a free agent's Edit tool — refusal lives at these seams, paired with
#: detection docs naming the residual.
WORKTREE_MATERIALIZED_FIELD = 'worktree_materialized'


def _candidate_status_paths(plan_id: str, worktree_path: Path | None = None) -> list[Path]:
    """Return status.json candidates holding the flag, most-authoritative first.

    The moved-in worktree copy (when ``worktree_path`` is given) leads because
    post-move it is the live plan record; the main-checkout copy (via
    :func:`get_plan_dir`) follows as the pre-move fallback.
    """
    candidates: list[Path] = []
    if worktree_path is not None:
        candidates.append(worktree_path / PLAN_DIR_NAME / 'local' / 'plans' / plan_id / 'status.json')
    try:
        candidates.append(get_plan_dir(plan_id) / 'status.json')
    except RuntimeError:
        pass
    seen: set[str] = set()
    ordered: list[Path] = []
    for candidate in candidates:
        key = str(candidate)
        if key not in seen:
            seen.add(key)
            ordered.append(candidate)
    return ordered


def is_worktree_materialized(plan_id: str, worktree_path: Path | None = None) -> bool:
    """Return True when the persisted flag marks the worktree materialized.

    Stops at the FIRST existing candidate status.json (most-authoritative
    first) and reports its verdict: True only on an explicit
    ``metadata.worktree_materialized == True``. A first candidate that is
    malformed, shapeless, metadata-less, or non-true fails closed WITHOUT
    consulting later fallbacks — a stale main-checkout record must never
    reopen a gate the live worktree copy does not confirm. An absent file is
    not a verdict and falls through to the next candidate; no existing
    candidate at all reports False.
    """
    for status_path in _candidate_status_paths(plan_id, worktree_path):
        try:
            raw = status_path.read_text(encoding='utf-8')
        except FileNotFoundError:
            continue
        except OSError:
            # The authoritative copy exists but cannot be read (permissions,
            # transient I/O). Falling through to a later fallback would let
            # a stale record reopen the gate without reading the live one.
            return False
        try:
            payload = json.loads(raw)
        except ValueError:
            return False
        if not isinstance(payload, dict):
            return False
        metadata = payload.get('metadata')
        if not isinstance(metadata, dict):
            return False
        return metadata.get(WORKTREE_MATERIALIZED_FIELD) is True
    return False


def _persist_worktree_materialized(plan_id: str, worktree_path: Path) -> tuple[bool, str]:
    """Persist the materialized flag into the moved-in plan record.

    Writes ``metadata.worktree_materialized = True`` into the worktree-resident
    status.json (falling back to the main-checkout copy when the worktree copy
    is not yet readable). Best-effort and never raising: a persistence failure
    is reported in the return value so the completed move is preserved — the
    flag can be re-persisted on the idempotent re-entry path.
    """
    wt_status = worktree_path / PLAN_DIR_NAME / 'local' / 'plans' / plan_id / 'status.json'
    targets = [wt_status, *_candidate_status_paths(plan_id)]
    seen: set[str] = set()
    last_detail = 'no status.json candidate found'
    for target in targets:
        key = str(target)
        if key in seen:
            continue
        seen.add(key)
        try:
            raw = target.read_text(encoding='utf-8')
        except OSError as exc:
            last_detail = f'cannot read {target}: {exc}'
            continue
        try:
            payload = json.loads(raw)
        except ValueError as exc:
            last_detail = f'cannot parse {target}: {exc}'
            continue
        if not isinstance(payload, dict):
            last_detail = f'unexpected document shape at {target}'
            continue
        metadata = payload.get('metadata')
        if not isinstance(metadata, dict):
            # Never invent a metadata block: fixture/sentinel status files
            # without one (e.g. the move-lifecycle byte-identity sentinel)
            # must survive the move-in byte-identical. Real plans always
            # carry a metadata mapping, so skipping here loses nothing.
            last_detail = f'no metadata block at {target} — skipping persist'
            continue
        metadata[WORKTREE_MATERIALIZED_FIELD] = True
        # Atomic replace: a truncated direct write would leave a partial
        # plan record behind on I/O failure or interruption.
        tmp_target = target.with_name(target.name + '.tmp')
        try:
            tmp_target.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
            os.replace(tmp_target, target)
        except OSError as exc:
            try:
                tmp_target.unlink(missing_ok=True)
            except OSError:
                pass
            last_detail = f'cannot write {target}: {exc}'
            continue
        return True, f'{WORKTREE_MATERIALIZED_FIELD}=true persisted at {target}'
    return False, last_detail


def _already_moved_in_response(worktree_path: Path, plan_id: str, *, main_copy_absent: bool = False) -> dict[str, Any]:
    """Build the noop/healed success payload for a plan dir already resident in
    the worktree — shared by the primary idempotence guard (keyed on
    ``_is_real_moved_in``) and the resolution-robust re-entry recognition (keyed
    on ``_worktree_holds_moved_in_plan``): both converge on identical noop/healed
    reporting once "already moved in" is established, differing only in whether
    the main-checkout copy is legitimately absent (``main_copy_absent``).

    Self-heals a partial materialization the same way both call sites need: when
    the worktree executor is missing on disk, regenerate/copy it before
    reporting ``healed`` instead of a bare ``noop``. The project-declared setup
    commands run on both outcomes, after the executor is in place, so re-running
    ``prepare`` on an existing worktree builds any derived state it still lacks.
    """
    suffix = ' (main copy absent on re-entry)' if main_copy_absent else ''
    wt_executor = _worktree_executor_path(worktree_path)
    persisted, persist_detail = _persist_worktree_materialized(plan_id, worktree_path)
    # Claim only what the read-back confirms: a failed persist must not
    # report materialization it did not land — the admission check reads
    # this same flag and would otherwise block dispatch on a success.
    verified = is_worktree_materialized(plan_id, worktree_path)
    if _executor_landed(wt_executor):
        worktree_setup = _run_worktree_setup(worktree_path)
        return {
            'status': 'success',
            'plan_id': plan_id,
            'worktree_path': str(worktree_path),
            'action': 'noop',
            'message': f'plan state already moved into worktree{suffix}',
            'worktree_materialized': verified,
            'worktree_materialized_persisted': persisted,
            'persist_detail': persist_detail,
            'worktree_setup': worktree_setup,
        }
    generated, executor_detail, _executor_source = _generate_worktree_executor(worktree_path, plan_id)
    worktree_setup = _run_worktree_setup(worktree_path)
    healed_suffix = ' (main copy absent)' if main_copy_absent else ''
    return {
        'status': 'success',
        'plan_id': plan_id,
        'worktree_path': str(worktree_path),
        'action': 'healed',
        'message': f'plan state already moved in{healed_suffix}; regenerated missing worktree executor',
        'worktree_executor_generated': generated,
        'executor_detail': executor_detail,
        'worktree_materialized': verified,
        'worktree_materialized_persisted': persisted,
        'persist_detail': persist_detail,
        'worktree_setup': worktree_setup,
    }


def _main_executor_path(plan_id: str) -> Path | None:
    """Resolve the MAIN checkout's executor (``.plan/execute-script.py``).

    The main executor is per-tree DERIVED state that ADR-002 keeps present and
    untouched at move-in; at this point the caller's cwd is still MAIN, so it is
    the byte-source for the copy-from-main fallback. Derived from the
    main-checkout plan dir the script already resolves via ``get_plan_dir`` (the
    one monkeypatch seam tests exercise): ``main_plan_dir`` is
    ``<main>/.plan/local/plans/{id}``, so walking up to the ``.plan`` directory
    yields ``<main>/.plan`` whose child ``execute-script.py`` is the source. This
    mirrors the main-anchored exception (``resolve_main_anchored_path``) without
    coupling the copy to real git-common-dir resolution, keeping the fallback
    testable under the isolated tmp_path layout.

    Returns the resolved path, or ``None`` when the ``.plan`` ancestor cannot be
    located (a malformed main layout) — the caller treats ``None`` as "no main
    executor available to copy".
    """
    try:
        main_plan_dir = get_plan_dir(plan_id)
    except RuntimeError:
        return None
    curr = main_plan_dir
    while curr != curr.parent:
        if curr.name == PLAN_DIR_NAME:
            return curr / 'execute-script.py'
        curr = curr.parent
    return None


def _copy_main_executor(worktree_path: Path, plan_id: str) -> tuple[bool, str]:
    """Copy main's executor verbatim into the worktree (the FIX 2 fallback).

    Used when generation is not viable or did not land on disk. The executor is a
    pure notation→absolute-path proxy whose mappings are project-wide
    plugin-cache absolutes (cwd-independent) and which resolves ``.plan/local`` by
    walking up from cwd — so a verbatim copy of main's executor satisfies the
    EXACT same contract as a fresh generation (solution_outline.md §Overview).
    Re-asserts the copied file landed and is non-empty before reporting success.

    Returns ``(copied, detail)`` — never raises (non-fatal contract).
    """
    main_executor = _main_executor_path(plan_id)
    if main_executor is None or not _executor_landed(main_executor):
        return False, 'no main executor available to copy from'
    wt_executor = _worktree_executor_path(worktree_path)
    try:
        wt_executor.parent.mkdir(parents=True, exist_ok=True)
        wt_executor.unlink(missing_ok=True)
        shutil.copy(str(main_executor), str(wt_executor))
    except OSError as exc:
        return False, f'copy-from-main failed: {exc}'
    if not _executor_landed(wt_executor):
        return False, f'copy-from-main produced no file on disk at {wt_executor}'
    return True, f'worktree executor copied from main ({main_executor} -> {wt_executor})'


def _mtime_ns(path: Path) -> int | None:
    """Return ``path``'s modification time in nanoseconds, or ``None`` when absent."""
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return None


#: ``executor_source`` vocabulary reported beside ``executor_in_worktree``. The
#: source names the mechanism that produced the slot — a fact a base-sha run
#: needs, because an executor generated from the INSTALLED plugin cache is
#: evidence (it names the bundles every consumer executor names) while one copied
#: from main is not (it carries main's paths into a base-run claim).
EXECUTOR_SOURCE_MARKETPLACE = 'marketplace_generation'
EXECUTOR_SOURCE_PLUGIN_CACHE = 'plugin_cache_generation'
EXECUTOR_SOURCE_COPY = 'copy_from_main'


#: Outcome of one generator attempt. ``written`` landed changed bytes (the file's
#: mtime moved); ``unchanged`` regenerated content byte-identical to what the slot
#: already held, which the generator deliberately left untouched (mtime included)
#: and declared ``executor_action: unchanged``; ``wrote_nothing`` exited 0 without
#: producing or confirming the slot; ``failed`` timed out, failed to launch or
#: exited non-zero.
EXECUTOR_ATTEMPT_WRITTEN = 'written'
EXECUTOR_ATTEMPT_UNCHANGED = 'unchanged'
EXECUTOR_ATTEMPT_WROTE_NOTHING = 'wrote_nothing'
EXECUTOR_ATTEMPT_FAILED = 'failed'


def _generator_declared_unchanged(stdout: str | None) -> bool:
    """True when the generator's own result declares it left a byte-identical executor.

    The generator skips the write when the rendered bytes equal the executor on
    disk and reports ``executor_action: unchanged`` in its result TOON; that
    declaration is the evidence separating an identical regeneration from a
    generator that exited 0 having written nothing.
    """
    if not isinstance(stdout, str):
        return False
    return any(line.strip() == 'executor_action: unchanged' for line in stdout.splitlines())


def _executor_generation_attempt(
    worktree_path: Path, wt_executor: Path, *, marketplace_anchored: bool
) -> tuple[str, str]:
    """Run ONE ``generate`` attempt with the working directory pinned to the worktree.

    ``marketplace_anchored`` pins bundle DISCOVERY at the worktree through
    ``--marketplace-root`` — the historical mechanism. Without it the flag is
    omitted, so the generator's ``cache-first`` scope resolves the INSTALLED
    plugin cache: the source a detached base tree needs when the project vendors
    no ``marketplace/bundles`` (and generation therefore writes nothing).

    ``PM_MARKETPLACE_ROOT`` is removed from the child environment for the
    cache-resolved attempt. It is an anchor of the same kind as the flag, and an
    inherited value would resolve a marketplace OUTSIDE the base tree (main's
    checkout) into the base run's executor — the provenance hazard the
    copy-from-main ban exists to prevent.

    The output path resolves from the cwd walk, so the explicit ``cwd`` pin is
    what lands the file in ``worktree_path`` rather than in the caller's tree.

    The attempt is BOUNDED (``_GENERATOR_TIMEOUT_SECONDS``): a generator stalled
    while scanning an unavailable cache would otherwise make a non-fatal
    production step hang the caller that asked for it. A FAILED attempt restores
    the slot to its pre-attempt bytes on a best-effort basis (the restore
    suppresses a write error): the generator writes the executor before
    it updates its state file, so a late failure can leave a partial artifact
    behind, and a reused tree's working executor must survive a failed retry.

    Returns ``(outcome, detail)`` where ``outcome`` is one of the
    :data:`EXECUTOR_ATTEMPT_*` values. ``written`` and ``unchanged`` are both
    successes: the slot holds the generated artifact, either newly written or
    confirmed byte-identical. An identical regeneration leaves the file's mtime
    untouched and is declared by the generator's own ``executor_action:
    unchanged`` result; identical bytes WITHOUT that declaration are
    ``wrote_nothing`` — a generator that exited 0 having done nothing over a
    pre-existing slot looks the same on disk, so the declaration is what tells
    them apart.
    """
    snapshot = _slot_snapshot(wt_executor)
    before_mtime = _mtime_ns(wt_executor)
    # The generator resolves its output from the ENVIRONMENT first, then the cwd
    # walk. The cwd pin below already points at the worktree, but an inherited
    # base-dir override outranks it — so the child gets an environment without
    # them, exactly as the test bootstrap does (one list, from the resolver).
    child_env = {key: value for key, value in os.environ.items() if key not in TRACKED_CONFIG_ENV_OVERRIDES}
    argv = [sys.executable, str(_GENERATE_EXECUTOR_PATH), 'generate']
    if marketplace_anchored:
        argv += ['--marketplace-root', str(worktree_path)]
    else:
        child_env.pop(MARKETPLACE_ROOT_ENV, None)
    try:
        result = subprocess.run(
            argv,
            cwd=str(worktree_path),
            env=child_env,
            capture_output=True,
            text=True,
            check=False,
            timeout=_GENERATOR_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        _restore_executor_slot(wt_executor, snapshot)
        return EXECUTOR_ATTEMPT_FAILED, f'generation timed out after {_GENERATOR_TIMEOUT_SECONDS}s'
    except OSError as exc:
        _restore_executor_slot(wt_executor, snapshot)
        return EXECUTOR_ATTEMPT_FAILED, f'generation failed to launch: {exc}'
    if result.returncode != 0:
        lines = (result.stderr or result.stdout or '').strip().splitlines()
        tail = lines[-1] if lines else f'exit {result.returncode}'
        # A failed run can still have written the executor: the generator writes
        # the file BEFORE it updates its state file, so a late failure leaves a
        # partial artifact behind. Put the slot back as it was — a leftover from a
        # failed attempt is not evidence, and a pre-existing executor must survive.
        _restore_executor_slot(wt_executor, snapshot)
        return EXECUTOR_ATTEMPT_FAILED, f'generation exited {result.returncode}: {tail}'
    if _executor_landed(wt_executor) and _mtime_ns(wt_executor) != before_mtime:
        # FIX 1: only report success after the file is confirmed on disk AND
        # newer than it was before this call — a file that was already there
        # proves nothing about what this call wrote.
        return EXECUTOR_ATTEMPT_WRITTEN, f'worktree executor generated at {wt_executor}'
    if (
        snapshot is not None
        and _executor_landed(wt_executor)
        and _slot_snapshot(wt_executor) == snapshot
        and _generator_declared_unchanged(result.stdout)
    ):
        # The generator's own result declares the bytes it rendered equal the
        # executor on disk, so it deliberately left the file untouched (mtime
        # included). That is a successful regeneration of identical content, not
        # "wrote nothing".
        return EXECUTOR_ATTEMPT_UNCHANGED, f'worktree executor unchanged (identical bytes) at {wt_executor}'
    # returncode 0 but no NEW file landed and no unchanged result was declared
    # (the plugin-cache "exited 0, wrote nothing" condition) — do NOT report a
    # generation that did not land.
    return EXECUTOR_ATTEMPT_WROTE_NOTHING, f'generation exited 0 but wrote nothing new at {wt_executor}'


#: An EMBEDDED absolute path that lies inside a marketplace tree: a POSIX path
#: with at least one component before ``marketplace/bundles``. The executor
#: TEMPLATE itself carries the bare marker ``'/marketplace/bundles/'`` (its own
#: string-prefix swap), so a whole-file substring test would reject every valid
#: cache-generated executor; only a path VALUE with a leading component says the
#: script map was discovered in a marketplace tree.
_EMBEDDED_MARKETPLACE_TREE = re.compile(r"(?:/[^/\s'\"]+)+/marketplace/bundles/")


def _names_only_cache_bundles(wt_executor: Path) -> bool:
    """Return True when the generated executor embeds no marketplace-tree path.

    A cache-installed bundle lives outside any marketplace tree, so an executor
    generated from one embeds no path VALUE that traverses ``marketplace/bundles``.
    The generator's unanchored scope is ``cache-first``, which falls back to a cwd
    walk-up when no cache root exists — a base tree nested inside a checkout that
    vendors bundles can therefore land an executor that names THAT tree. The
    artifact is read, not the exit code or the argv, because only the artifact
    says what it embeds; the template's own marker literal is excluded by
    :data:`_EMBEDDED_MARKETPLACE_TREE` requiring a leading path component.
    """
    try:
        text = wt_executor.read_text(encoding='utf-8')
    except OSError:
        return False
    return _EMBEDDED_MARKETPLACE_TREE.search(text) is None


def _slot_snapshot(wt_executor: Path) -> bytes | None:
    """Return the slot's current bytes, or ``None`` when it holds no usable file.

    Taken before every generation attempt so a failed or rejected attempt can put
    the slot back exactly as it was: a generator writes the executor before it
    updates its state file, so a failed attempt can leave a partial artifact, and
    a REUSED base tree may already own a working executor that a rejected attempt
    must not destroy.
    """
    try:
        if wt_executor.is_file() and not wt_executor.is_symlink():
            return wt_executor.read_bytes()
    except OSError:
        pass
    return None


def _restore_executor_slot(wt_executor: Path, snapshot: bytes | None) -> None:
    """Put the slot back to ``snapshot`` (absent when ``None``), best-effort.

    Writes only when the bytes actually differ, so a no-op failure path does not
    touch the file's mtime and confuse the freshness read that follows.
    """
    try:
        if _slot_snapshot(wt_executor) == snapshot:
            return
        if snapshot is None:
            wt_executor.unlink(missing_ok=True)
        else:
            wt_executor.parent.mkdir(parents=True, exist_ok=True)
            wt_executor.write_bytes(snapshot)
    except OSError:
        pass


def _generate_worktree_executor(
    worktree_path: Path, plan_id: str, *, allow_copy: bool = True, detached: bool = False
) -> tuple[bool, str, str | None]:
    """Produce ``worktree_path/.plan/execute-script.py`` and confirm it on disk.

    Production mechanisms, tried in order, with the verdict ALWAYS derived from
    on-disk reality (never generation intent):

      1. **Marketplace-anchored generation** — invoke ``generate_executor.py
         generate --marketplace-root {worktree_path}`` as a subprocess. Then
         assert (FIX 1) the target executor exists AND is non-empty via
         :func:`_executor_landed`. A ``returncode == 0`` that wrote nothing (the
         plugin-cache install where the worktree has no vendored
         ``marketplace/bundles``) does NOT count as success and falls through.
         A byte-identical regeneration — the generator declares
         ``executor_action: unchanged`` and the slot's bytes match its
         pre-attempt snapshot — IS a success, and its source is
         ``marketplace_generation``; it does not fall through.
      2. **Plugin-cache generation (detached trees only)** — run the generator
         once more WITHOUT ``--marketplace-root`` and with the cwd still pinned to
         the worktree, so bundle discovery resolves the INSTALLED plugin cache.
         A detached base tree needs a runnable executor of its own, and this
         function forces ``allow_copy`` off for it (see below), because a copied
         executor would make a base run cite main's code; this is the source that
         keeps a consumer repository's base run possible without that hazard.
         It runs only when the marketplace-anchored attempt neither wrote nor
         confirmed the slot (wrote nothing or failed) — never for an identical
         regeneration, which already returned with its own provenance. Only a
         confirmed landing that embeds no marketplace-tree path counts — the
         unanchored scope falls back to a cwd walk-up when no cache root exists,
         so a walk-up landing is rolled back to the slot's pre-attempt bytes and
         reported as a failed attempt rather than labelled cache provenance.
      3. **Copy-from-main fallback** (FIX 2) — when generation is unavailable
         (missing generator), failed to launch, exited non-zero, or exited 0 but
         left no file, copy main's executor verbatim via
         :func:`_copy_main_executor`. The copy is byte-equivalent to a correct
         generation (solution_outline.md §Overview) and only changes the
         PRODUCTION MECHANISM when marketplace anchoring is structurally
         unavailable.

    A NON-detached caller keeps the historical order exactly: marketplace-anchored
    generation, then the copy fallback. The plugin-cache second attempt is scoped
    to ``detached`` because it exists for base-sha evidence, and a worktree
    consumer must not silently change which installation its executor names.

    NON-FATAL and idempotent: every failure mode is reported in the return value
    and NEVER raised, so the already-completed plan-dir move is preserved — the
    worktree can recover later via ``/marshall-steward``.

    The subprocess runs with ``cwd`` pinned to ``worktree_path``: the generator
    writes its output to ``get_tracked_config_dir()/execute-script.py``, which is
    resolved by walking up from the cwd to the nearest ``.plan/local`` ancestor.
    At move-in the orchestrator's cwd is still MAIN (the pin to the worktree
    happens AFTER this returns), so without the explicit ``cwd`` the generator
    would clobber main's executor — the exact regression this fix prevents.
    ``--marketplace-root`` only pins bundle DISCOVERY, not the output location.

    Returns ``(produced, detail, source)``: ``produced`` is True only after the
    worktree executor is confirmed present and non-empty on disk; ``detail`` names
    which mechanism produced it (or why every attempt failed); ``source`` is one
    of the :data:`EXECUTOR_SOURCE_*` values when this call produced the slot, and
    ``None`` when it did not.
    """
    wt_executor = _worktree_executor_path(worktree_path)
    if detached:
        # The flag IS the no-copy promise: a detached base tree's slot must never
        # hold main's executor, because a base run that cites main's paths is not
        # evidence. Enforcing it here (not only at the verb that passes the flag)
        # keeps a future caller from turning the base run into that claim by
        # leaving ``allow_copy`` at its default.
        allow_copy = False

    launch_detail: str
    if not _GENERATE_EXECUTOR_PATH.exists():
        launch_detail = f'generator not found at {_GENERATE_EXECUTOR_PATH}'
    else:
        outcome, attempt_detail = _executor_generation_attempt(worktree_path, wt_executor, marketplace_anchored=True)
        if outcome in (EXECUTOR_ATTEMPT_WRITTEN, EXECUTOR_ATTEMPT_UNCHANGED):
            return True, attempt_detail, EXECUTOR_SOURCE_MARKETPLACE
        launch_detail = attempt_detail
        if detached:
            cache_snapshot = _slot_snapshot(wt_executor)
            cache_outcome, cache_detail = _executor_generation_attempt(
                worktree_path, wt_executor, marketplace_anchored=False
            )
            cache_confirmed = cache_outcome in (EXECUTOR_ATTEMPT_WRITTEN, EXECUTOR_ATTEMPT_UNCHANGED)
            if cache_confirmed and _names_only_cache_bundles(wt_executor):
                cache_prefix = (
                    'worktree executor generated from the installed plugin cache at '
                    if cache_outcome == EXECUTOR_ATTEMPT_WRITTEN
                    else 'worktree executor unchanged (identical bytes) from the installed plugin cache at '
                )
                return (
                    True,
                    f'{cache_prefix}{wt_executor}',
                    EXECUTOR_SOURCE_PLUGIN_CACHE,
                )
            if cache_confirmed:
                # The unanchored attempt can resolve a MARKETPLACE tree through the
                # generator's cwd walk-up when no cache root exists (a base tree
                # nested inside a checkout that vendors bundles). That executor
                # names the ancestor's paths, so calling it cache provenance would
                # turn an unrelated tree's code into base evidence. Put back what
                # the slot held before the attempt — a rejected landing must not
                # DESTROY a working executor the reused tree already had — and
                # report the attempt as failed instead of mislabelling it.
                _restore_executor_slot(wt_executor, cache_snapshot)
                cache_detail = (
                    'generation resolved a marketplace tree through the cwd walk-up, not the installed plugin cache'
                )
            # Both attempts failed to produce or confirm the slot: the reason must
            # name EACH attempt, so an operator can tell an empty marketplace tree
            # from a non-cache one. An identical regeneration returned above and
            # never reaches this fallback.
            launch_detail = f'marketplace-anchored generation: {launch_detail}; plugin-cache generation: {cache_detail}'

    # FIX 2: no generation produced a usable executor — copy from main, unless the
    # copy is forbidden. Two causes, named separately so an operator reads the
    # real one: the DETACHED fence this function enforces (a base run must not
    # cite main's code), or a caller that forbids the copy itself (a refresh must
    # not restore main's older surface).
    if not allow_copy:
        if detached:
            return False, f'{launch_detail}; copy-from-main is disabled for a detached base tree', None
        return False, f'{launch_detail}; copy-from-main is disabled for this caller', None
    copied, copy_detail = _copy_main_executor(worktree_path, plan_id)
    if copied:
        return True, copy_detail, EXECUTOR_SOURCE_COPY
    return False, f'{launch_detail}; {copy_detail}', None


def produce_worktree_executor(
    worktree_path: Path, plan_id: str, *, allow_copy: bool = True, detached: bool = False
) -> dict[str, Any]:
    """Produce ``{worktree}/.plan/execute-script.py`` and report the ON-DISK verdict.

    The public half of the seam :func:`_generate_worktree_executor` implements,
    for the producers that are NOT the phase-5 move-in: ``git-workflow``'s
    ``worktree-create`` (the worktree must be able to run a script the moment it
    exists) and its ``worktree-executor-refresh`` verb (a plan that changes the
    script set re-runs it). Exposed as one function rather than duplicated so
    ONE mechanism produces the artifact every consumer reads — the same rule
    ``_executor_slot`` states for where the slot lives and what counts as
    landed.

    **The slot is only writable inside a directory carrying a real, non-symlink
    ``.plan/local``.** Every mechanism below derives its target from
    ``worktree_path``, and the copy fallback creates missing parents — so a stale
    recorded path (the directory already removed) would be re-created as an empty
    "worktree" that a later ``worktree-create`` then refuses. A ``.plan/local``
    that is a SYMLINK is refused for the same class of reason the generator's cwd
    pin exists: the walk behind it resolves into another tree, and generating
    through it writes there. A caller gets ``absent`` with the reason instead of a
    write in the wrong place.

    ``allow_copy`` is the caller's statement about what the slot is FOR. Creation
    uses the copy (main's executor is byte-equivalent and the goal is only that
    *something* dispatchable exists), while a refresh must NOT: replacing a
    worktree executor with main's older surface is exactly the staleness the
    refresh exists to remove, and reporting it as a regeneration would claim work
    the call did not do.

    ``executor_in_worktree`` is the vocabulary the runbook lane records, and it
    is derived from the file on disk, never from generation intent: ``present``
    only once :func:`executor_landed` confirms a non-empty, non-symlink file.
    ``executor_reason`` rides only on ``absent``, naming which mechanism was
    tried and why none produced a file — a ``present`` row carrying a reason
    would read like a qualified success.

    ``executor_source`` rides beside ``executor_in_worktree`` when THIS call
    produced the slot, naming the mechanism (:data:`EXECUTOR_SOURCE_MARKETPLACE`,
    :data:`EXECUTOR_SOURCE_PLUGIN_CACHE` or :data:`EXECUTOR_SOURCE_COPY`). A base
    run reads it to tell an executor generated against the installed plugin cache
    or the tree's own vendored bundles — neither cites main's code — from one
    copied out of main. A slot that was already present and not reproduced
    carries no source: the fact would claim a mechanism this call did not run.

    ``detached`` selects the base-sha evidence tree's production order: when
    marketplace-anchored generation lands nothing, one more generation runs
    against the installed plugin cache with the cwd still pinned to the base tree,
    and the copy fallback is forced off for the call — a base run must never cite
    main's code, so ``detached`` outranks a supplied ``allow_copy``. A
    non-detached caller keeps the historical order and never takes that attempt.

    ``executor_produced`` answers a DIFFERENT question from ``present``: whether
    THIS call produced or confirmed the slot (by any of the mechanisms) or left
    an older one in place. A changed regeneration that wrote new bytes and a
    byte-identical regeneration the generator declared unchanged both count as
    produced; a write that failed or wrote nothing over an existing slot does
    not. The two diverge exactly when a regeneration fails over a usable existing
    executor — present and usable, but stale — and a caller that needs to know
    whether a refresh achieved anything reads this field, not the presence one.
    """
    plan_local = worktree_path / PLAN_DIR_NAME / 'local'
    if not worktree_path.is_dir() or plan_local.is_symlink() or not plan_local.is_dir():
        detail = (
            f'no real {PLAN_DIR_NAME}/local under {worktree_path}; refusing to produce an executor outside a worktree'
        )
        return {
            'executor_in_worktree': 'absent',
            'executor_produced': False,
            'executor_detail': detail,
            'executor_reason': 'worktree_plan_local_absent',
        }

    produced, detail, source = _generate_worktree_executor(
        worktree_path, plan_id, allow_copy=allow_copy, detached=detached
    )
    present = executor_landed(worktree_executor_path(worktree_path))
    verdict: dict[str, Any] = {
        'executor_in_worktree': 'present' if present else 'absent',
        'executor_produced': produced,
        'executor_detail': detail,
    }
    if source is not None:
        verdict['executor_source'] = source
    if not present:
        verdict['executor_reason'] = detail
    return verdict


# ---------------------------------------------------------------------------
# project-declared worktree setup commands
# ---------------------------------------------------------------------------
#
# A fresh worktree carries only git-tracked content, so git-ignored derived state
# the project's own build or tests expect (a generated output tree, a cache) is
# missing there. The project declares the commands that build it under
# ``plan.phase-5-execute.worktree_setup_commands`` — a list of argv lists — and
# this seam runs them with cwd pinned to the worktree. Nothing project-specific is
# hard-coded: an absent or empty key is a no-op.

#: Plan-scoped marshal.json key (under ``plan.phase-5-execute``) holding the
#: project-declared setup commands.
WORKTREE_SETUP_COMMANDS_FIELD = 'worktree_setup_commands'

#: Upper bound for one setup command. A fresh worktree may bootstrap its build
#: tooling on first use, so the bound is generous; it exists so a hung command
#: is reported instead of stalling the move-in forever.
_SETUP_COMMAND_TIMEOUT_SECONDS = 900

#: Upper bound for reaping a setup command after its process group was killed.
_SETUP_REAP_TIMEOUT_SECONDS = 10


def _read_worktree_setup_commands(worktree_path: Path) -> tuple[list[Any], str | None]:
    """Read the declared setup commands from the worktree's own marshal.json.

    The worktree's tracked ``.plan/marshal.json`` is read rather than main's: the
    commands describe the tree being set up, and on a re-entry that tree may
    carry a branch-local edit of the key.

    Returns ``(entries, error)``. An absent file, ``plan`` section,
    ``phase-5-execute`` section, or key yields ``([], None)`` — the no-op
    default. An unreadable file — invalid UTF-8 included — or an unparseable
    one yields ``([], detail)``, and so
    does a key that is PRESENT with any non-list value: JSON ``null`` is a
    declared value of the wrong shape, not an absent key, and is reported like
    every other non-list.
    """
    marshal_path = worktree_path / PLAN_DIR_NAME / 'marshal.json'
    try:
        raw = marshal_path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return [], None
    except (OSError, UnicodeError) as exc:
        return [], f'cannot read {marshal_path}: {exc}'
    try:
        config = json.loads(raw)
    except ValueError as exc:
        return [], f'cannot parse {marshal_path}: {exc}'
    plan = config.get('plan') if isinstance(config, dict) else None
    phase = plan.get('phase-5-execute') if isinstance(plan, dict) else None
    if not isinstance(phase, dict) or WORKTREE_SETUP_COMMANDS_FIELD not in phase:
        return [], None
    commands = phase[WORKTREE_SETUP_COMMANDS_FIELD]
    if not isinstance(commands, list):
        return [], f'{WORKTREE_SETUP_COMMANDS_FIELD} is not a list of argv lists: {commands!r}'
    return commands, None


def _kill_setup_process_group(process: subprocess.Popen[str]) -> None:
    """Stop a timed-out setup command together with everything it spawned.

    The command runs as the leader of its own session, so its pid is also its
    process-group id and one ``SIGKILL`` to the group reaches a wrapper's worker
    processes as well as the wrapper. A group that is already gone is not an
    error. The child is then reaped; the reap is bounded so a descendant that
    left the group and still holds the stderr pipe cannot stall the move-in.
    Never raises.
    """
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        # ProcessLookupError (the group already exited) is the expected case;
        # any other failure to signal must not break the non-fatal contract.
        pass
    try:
        process.communicate(timeout=_SETUP_REAP_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        if process.stderr is not None:
            try:
                process.stderr.close()
            except OSError:
                pass
        try:
            process.wait(timeout=_SETUP_REAP_TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError):
            pass
    except (OSError, ValueError, subprocess.SubprocessError):
        pass


def _run_worktree_setup(worktree_path: Path) -> list[dict[str, Any]]:
    """Run the project-declared setup commands in the worktree; report each one.

    Each declared argv list is launched via :class:`subprocess.Popen` with
    ``cwd`` pinned to ``worktree_path``, no shell, and in its own session.
    stdout is discarded — nothing reads it — and only stderr is captured. A
    command that exceeds ``_SETUP_COMMAND_TIMEOUT_SECONDS`` has its whole
    process group killed, so a wrapper's worker cannot keep writing into the
    worktree after the timeout was reported. NON-FATAL by contract: this never
    raises and never rolls back the move-in — by the time it runs the plan dir
    is already resident in the worktree, and a setup failure is repairable by
    re-running ``prepare`` (the re-entry path runs the commands again).

    Returns one record per declared entry — ``command`` (the argv, shell-quoted
    for display), ``exit_code`` (``None`` when the command never ran), and
    ``detail`` (the last stderr line, or why the command did not run). A config
    that could not be read yields a single record naming the problem. The empty
    list means nothing was declared.
    """
    commands, read_error = _read_worktree_setup_commands(worktree_path)
    if read_error is not None:
        return [{'command': '-', 'exit_code': None, 'detail': read_error}]

    outcomes: list[dict[str, Any]] = []
    for entry in commands:
        if not (isinstance(entry, list) and entry and all(isinstance(arg, str) and arg for arg in entry)):
            outcomes.append(
                {
                    'command': repr(entry),
                    'exit_code': None,
                    'detail': 'skipped: entry is not a non-empty list of non-empty strings',
                }
            )
            continue
        command = shlex.join(entry)
        try:
            process = subprocess.Popen(
                entry,
                cwd=str(worktree_path),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            outcomes.append({'command': command, 'exit_code': None, 'detail': f'failed to launch: {exc}'})
            continue
        try:
            _, stderr = process.communicate(timeout=_SETUP_COMMAND_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            _kill_setup_process_group(process)
            outcomes.append(
                {
                    'command': command,
                    'exit_code': None,
                    'detail': f'timed out after {_SETUP_COMMAND_TIMEOUT_SECONDS}s',
                }
            )
            continue
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            _kill_setup_process_group(process)
            outcomes.append({'command': command, 'exit_code': None, 'detail': f'failed while running: {exc}'})
            continue
        lines = (stderr or '').strip().splitlines()
        if lines:
            detail = lines[-1]
        elif process.returncode == 0:
            detail = 'ok'
        else:
            detail = f'exit {process.returncode}'
        outcomes.append({'command': command, 'exit_code': process.returncode, 'detail': detail})
    return outcomes


# ---------------------------------------------------------------------------
# main action
# ---------------------------------------------------------------------------


def run_prepare_execute(args: Namespace) -> dict[str, Any]:
    """Materialize the worktree and move plan-scoped state in (single action).

    Returns a TOON-shaped payload carrying ``status`` and (on success) the
    canonical ``worktree_path``. Never changes the caller's cwd.
    """
    plan_id: str = args.plan_id
    branch: str | None = getattr(args, 'branch', None)
    base: str | None = getattr(args, 'base', None)

    cwd_at_entry = os.getcwd()

    def _assert_cwd_unchanged(payload: dict[str, Any]) -> dict[str, Any]:
        """Defensive self-check: this script must never mutate the caller cwd."""
        if os.getcwd() != cwd_at_entry:
            # Restore and surface as an internal error — a cwd change is a bug.
            os.chdir(cwd_at_entry)
            return make_error(
                'prepare_execute changed the process cwd (invariant violation); restored',
                code=ErrorCode.INVALID_INPUT,
                plan_id=plan_id,
            )
        return payload

    # Resolve the canonical worktree path for this plan (independent of whether
    # it has been materialized yet). This is the path the caller pins cwd to.
    try:
        worktree_path = get_worktree_root() / plan_id
    except RuntimeError as exc:
        return _assert_cwd_unchanged(
            make_error(
                f'cannot resolve worktree root: {exc}',
                code=ErrorCode.NOT_FOUND,
                plan_id=plan_id,
            )
        )

    # The main checkout's plan directory (read via the uniform cwd rule: the
    # caller runs phase-5 with cwd still on main at this point).
    main_plan_dir = get_plan_dir(plan_id)

    # Worktree-resident destination for the moved-in plan directory. The
    # executor is NOT moved — its worktree copy is generated post-move below.
    wt_plan_dir = worktree_path / PLAN_DIR_NAME / 'local' / 'plans' / plan_id
    wt_plan_local = worktree_path / PLAN_DIR_NAME / 'local'

    # --- Step 1: materialize the worktree (idempotent re-use) --------------
    # worktree-create returns error 'worktree_exists' when the path is already
    # on disk — that is fine for a re-entry where the worktree exists but the
    # plan dir has not yet been moved in. Treat worktree_exists as a benign
    # already-materialized signal; any other error aborts.
    if not worktree_path.exists():
        if not branch:
            return _assert_cwd_unchanged(
                make_error(
                    '--branch is required when the worktree has not been materialized yet',
                    code=ErrorCode.INVALID_INPUT,
                    plan_id=plan_id,
                )
            )
        git_workflow = _load_git_workflow()
        create_result = git_workflow.cmd_worktree_create(Namespace(plan_id=plan_id, branch=branch, base=base))
        if create_result.get('status') != 'success' and create_result.get('error') != 'worktree_exists':
            return _assert_cwd_unchanged(
                {
                    **create_result,
                    'plan_id': plan_id,
                }
            )

    # --- Symlinked .plan/local rejection -----------------------------------
    # Under the no-symlink model (ADR-002) the worktree's .plan/local is a fully
    # real directory. A symlinked .plan/local is a residue of the retired
    # symlink machinery (or a hand-rolled link) that would make the move-in land
    # plan state on main through the symlink. Reject it loudly rather than move
    # through it.
    if wt_plan_local.is_symlink():
        return _assert_cwd_unchanged(
            make_error(
                f'worktree .plan/local is a symlink ({wt_plan_local}); the move-based model '
                'requires a real .plan/local directory. Remove the symlink and re-create the '
                'worktree (worktree-create now materializes a real .plan/local).',
                code=ErrorCode.INVALID_INPUT,
                plan_id=plan_id,
            )
        )

    # --- Idempotence guard (materialize-then-guard) ------------------------
    # Runs AFTER worktree materialization so .plan/local is guaranteed present.
    # If the plan dir is already a real (non-symlink) path resident in the
    # worktree AND its parent .plan/local is a real directory, the move-in
    # already ran (phase-5 re-entry).
    if _is_real_moved_in(wt_plan_dir):
        # FIX 3: self-heal a partial materialization. A prior run may have moved
        # the plan dir in but left the executor absent (the original defect:
        # generation reported success for a file that never landed). The shared
        # noop/healed responder checks the worktree executor on disk and, when
        # missing, regenerates/copies it and reports the heal. This makes the
        # move-in genuinely self-healing without re-attempting ``git worktree add``.
        return _assert_cwd_unchanged(_already_moved_in_response(worktree_path, plan_id))

    # --- Step 2: move plan-scoped state into the worktree (atomic) ---------
    # Track completed moves so a later failure can roll them back, leaving the
    # plan state WHOLLY on main.
    completed: list[tuple[Path, Path]] = []
    slots: list[tuple[Path, Path]] = [
        (main_plan_dir, wt_plan_dir),
    ]

    # Pre-flight: the plan dir MUST exist on main to move it in — BUT its absence
    # has two distinct causes and only ONE is a genuine error. Enforce the
    # idempotence recognition BEFORE the main-checkout-presence requirement so a
    # healthy re-entry is never blocked by a legitimately-absent main copy:
    #
    #   * **Healthy re-entry** — a prior run already moved the plan dir into the
    #     materialized worktree, so the main-checkout copy is LEGITIMATELY absent.
    #     The primary idempotence guard above keys on the STRICT
    #     ``_is_real_moved_in(wt_plan_dir)`` ancestor-walk, which false-negatives
    #     when the worktree-resident plan dir is reachable only through a
    #     symlinked-but-real ancestor (a symlinked worktrees root, ``/tmp`` ->
    #     ``/private/tmp``) — dropping a genuinely already-materialised re-entry
    #     through to this pre-flight. Recognise the already-moved-in worktree HERE
    #     (resolution-normalized) and return the same noop/healed success WITHOUT
    #     requiring the main copy to still exist.
    #   * **Genuine not-found** — the plan is absent from BOTH main AND the
    #     worktree (never initialized). Fail loud.
    #
    # A genuinely dirty/blocking re-entry still blocks: a symlinked ``.plan/local``
    # was already rejected above, and ``_worktree_holds_moved_in_plan`` re-rejects
    # it, so this branch never green-lights a blocking state.
    if not main_plan_dir.exists():
        if _worktree_holds_moved_in_plan(worktree_path, plan_id):
            return _assert_cwd_unchanged(_already_moved_in_response(worktree_path, plan_id, main_copy_absent=True))
        return _assert_cwd_unchanged(
            make_error(
                f'plan directory not found on main checkout: {main_plan_dir}',
                code=ErrorCode.NOT_FOUND,
                plan_id=plan_id,
            )
        )

    for src, dst in slots:
        if not src.exists() and not src.is_symlink():
            # Only the plan dir is moved now, and the pre-flight check above
            # guarantees its presence — a missing source here is unexpected.
            # Roll back what we already moved and abort.
            for done_src, done_dst in reversed(completed):
                _restore_slot(done_src, done_dst)
            return _assert_cwd_unchanged(
                make_error(
                    f'move-in source missing: {src}',
                    code=ErrorCode.NOT_FOUND,
                    plan_id=plan_id,
                )
            )
        try:
            _move_in_slot(src, dst)
            completed.append((src, dst))
        except (OSError, FileExistsError) as exc:
            # Partial-failure rollback: restore every completed move so the
            # plan state ends up WHOLLY on main, never half-moved.
            for done_src, done_dst in reversed(completed):
                _restore_slot(done_src, done_dst)
            return _assert_cwd_unchanged(
                make_error(
                    f'move-in failed at {src} -> {dst}: {exc}; rolled back to main',
                    code=ErrorCode.INVALID_INPUT,
                    plan_id=plan_id,
                )
            )

    # --- Step 3: generate a worktree-bound executor ------------------------
    # The executor is per-tree DERIVED state — main's copy is never moved, so
    # the worktree needs its own. Generation is non-fatal: a failure is reported
    # in the payload but never rolls back the completed plan-dir move.
    generated, executor_detail, _executor_source = _generate_worktree_executor(worktree_path, plan_id)

    # --- Step 4: project-declared derived-state setup ----------------------
    # Runs once the executor is in place. Non-fatal like the executor step: a
    # failing command is reported in worktree_setup[] and never rolls back the
    # completed move.
    worktree_setup = _run_worktree_setup(worktree_path)

    persisted, persist_detail = _persist_worktree_materialized(plan_id, worktree_path)

    # Claim only what the read-back confirms (see _already_moved_in_response).
    verified = is_worktree_materialized(plan_id, worktree_path)

    return _assert_cwd_unchanged(
        {
            'status': 'success',
            'plan_id': plan_id,
            'worktree_path': str(worktree_path),
            'action': 'moved',
            'moved_in[1]': [str(wt_plan_dir)],
            'worktree_executor_generated': generated,
            'executor_detail': executor_detail,
            'worktree_materialized': verified,
            'worktree_materialized_persisted': persisted,
            'persist_detail': persist_detail,
            'worktree_setup': worktree_setup,
        }
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> int:
    """Entry point — single ``prepare`` action."""
    parser = create_workflow_cli(
        description='Atomic phase-5 move-in: materialize the worktree and move plan state in',
        epilog="""
Examples:
  prepare_execute.py prepare --plan-id EXAMPLE-PLAN --branch feature/EXAMPLE-PLAN [--base origin/main]
""",
        subcommands=[
            {
                'name': 'prepare',
                'help': 'Materialize the worktree and atomically move plan state in',
                'handler': run_prepare_execute,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Plan identifier (mandatory)',
                    },
                    {
                        'flags': ['--branch'],
                        'help': (
                            'Feature branch to create when the worktree has not been '
                            'materialized yet (required on first run; ignored on re-entry)'
                        ),
                    },
                    {
                        'flags': ['--base'],
                        'help': 'Base ref for the new branch (default: current HEAD)',
                    },
                ],
            },
        ],
    )
    args = parser.parse_args()
    return print_toon(args.func(args))


if __name__ == '__main__':
    safe_main(main)()
