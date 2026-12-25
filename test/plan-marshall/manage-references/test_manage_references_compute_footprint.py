#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for ``manage-references compute-footprint`` and the auto-routing
contract that computes its ``--worktree-path`` argument.

``compute-footprint`` derives the plan's actual footprint live from the
worktree git state — the union of the three-dot ``{base_ref}...HEAD`` diff
and the porcelain working-tree state — without consulting any persisted
ledger. The worktree is the single source of truth.

``manage-references`` is a **Bucket A** (cwd-agnostic) script, so it
does NOT declare ``--project-dir`` / ``--plan-id`` two-state routing —
Bucket A scripts inherit the executor's cwd. Instead, ``compute-footprint``
takes a separate ``--worktree-path`` flag that callers compute via the
shared ``resolve_project_dir`` helper.

This file pins:

* the ``compute-footprint`` argparse surface (``--plan-id`` + ``--worktree-path``
  required, ``--base-ref`` optional)
* the live-footprint contract: ``files`` equals the live
  ``{base}...HEAD`` ∪ porcelain set, with NO ledger-intersection /
  ``dropped`` / ``phantom`` / ``references_count`` drift-accounting fields
* the read-only invariant: ``compute-footprint`` never mutates references.json
* the shared error contract (``worktree_not_found``, ``references_not_found``,
  ``not_a_git_worktree``)
* the integration shape: the resolver's output (``resolve_project_dir``)
  is a string suitable for passing into ``--worktree-path``.

The Bucket B consumers that DO declare the two-state routing pair are
covered in their own test files (``test_pyproject_build``, ``test_maven``,
``test_ci``, etc.).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

# Import shared infrastructure (conftest.py sets up PYTHONPATH)
from _resolve_project_dir_fixtures import (
    CANONICAL_PLAN_ID,
    CANONICAL_WORKTREE,
    patch_main_checkout_root,
    patch_query_worktree_path,
)

from conftest import get_script_path, load_script_module, run_script

SCRIPT_PATH = get_script_path('plan-marshall', 'manage-references', 'manage-references.py')

_core = load_script_module('plan-marshall', 'manage-references', '_references_core.py', '_refs_core_footprint_upstream')

_twin = load_script_module('plan-marshall', 'plan-retrospective', '_footprint_resolver.py', '_footprint_resolver_twin')

FOOTPRINT_PLAN_ID = 'compute-footprint-plan'


# =============================================================================
# Git fixture helpers
# =============================================================================


def _git(repo: Path, *args: str) -> str:
    """Run a git command in ``repo`` and return stdout (raising on failure)."""
    proc = subprocess.run(
        ['git', '-C', str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def _init_repo(repo: Path) -> None:
    """Initialize a git repo with deterministic identity and a main branch."""
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, 'init', '--initial-branch=main')
    _git(repo, 'config', 'user.email', 'test@example.com')
    _git(repo, 'config', 'user.name', 'Test User')


def _commit(repo: Path, message: str, files: dict[str, str]) -> str:
    """Write ``files`` (rel path -> content), stage, commit, return the sha."""
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-m', message)
    return _git(repo, 'rev-parse', 'HEAD').strip()


def _build_absorb_scenario(repo: Path) -> None:
    """Construct a repo where the feature branch contains both a genuine plan
    change AND an absorbed-upstream commit.

    Layout:
        main:    base.txt
        feature: branches from main, adds plan_change.py (genuine plan work)
        main:    advances with upstream_only.py (a file the plan never touched)
        feature: merges main into itself (absorb) — now HEAD contains
                 upstream_only.py at/above the merge-base, but the three-dot
                 ``main...HEAD`` diff excludes it.
    """
    _init_repo(repo)
    _commit(repo, 'base', {'base.txt': 'base\n'})

    # Feature branch: genuine plan change.
    _git(repo, 'checkout', '-b', 'feature')
    _commit(repo, 'plan change', {'plan_change.py': 'print("plan")\n'})

    # Upstream advances on main with a file disjoint from the plan.
    _git(repo, 'checkout', 'main')
    _commit(repo, 'upstream only', {'upstream_only.py': 'print("upstream")\n'})

    # Absorb: merge main into feature. HEAD now contains upstream_only.py.
    _git(repo, 'checkout', 'feature')
    _git(repo, 'merge', 'main', '--no-edit')


def _write_references(base_dir: Path, plan_id: str, refs: dict) -> Path:
    """Write references.json into the PLAN_BASE_DIR fixture tree."""
    plan_dir = base_dir / 'plans' / plan_id
    plan_dir.mkdir(parents=True, exist_ok=True)
    refs_path = plan_dir / 'references.json'
    refs_path.write_text(json.dumps(refs, indent=2))
    return refs_path


def _read_references(base_dir: Path, plan_id: str) -> dict:
    refs_path = base_dir / 'plans' / plan_id / 'references.json'
    data: dict = json.loads(refs_path.read_text())
    return data


def _run_footprint(base_dir: Path, plan_id: str, worktree: Path, *extra: str):
    return run_script(
        SCRIPT_PATH,
        'compute-footprint',
        '--plan-id',
        plan_id,
        '--worktree-path',
        str(worktree),
        *extra,
        env_overrides={'PLAN_BASE_DIR': str(base_dir)},
    )


# =============================================================================
# Argparse surface — compute-footprint accepts --plan-id + --worktree-path
# =============================================================================


def test_compute_footprint_help_shows_plan_id_and_worktree_path():
    """``compute-footprint --help`` must declare both --plan-id and --worktree-path."""
    result = run_script(SCRIPT_PATH, 'compute-footprint', '--help')
    assert result.success, f'--help failed: {result.stderr}'
    assert '--plan-id' in result.stdout, 'compute-footprint must declare --plan-id'
    assert '--worktree-path' in result.stdout, 'compute-footprint must declare --worktree-path'
    assert '--base-ref' in result.stdout, 'compute-footprint must declare --base-ref'


def test_compute_footprint_help_does_not_declare_project_dir():
    """``compute-footprint`` is Bucket A; --project-dir MUST NOT appear."""
    result = run_script(SCRIPT_PATH, 'compute-footprint', '--help')
    assert result.success, f'--help failed: {result.stderr}'
    assert '--project-dir' not in result.stdout, (
        'manage-references is Bucket A and must not declare --project-dir; '
        'two-state routing happens at the caller via resolve_project_dir.'
    )


def test_compute_footprint_requires_plan_id():
    """--plan-id is required; argparse exits 2 when omitted."""
    result = run_script(
        SCRIPT_PATH,
        'compute-footprint',
        '--worktree-path',
        '/tmp/nonexistent',
    )
    assert result.returncode == 2, f'Expected argparse exit 2, got {result.returncode}'


def test_compute_footprint_requires_worktree_path():
    """--worktree-path is required; argparse exits 2 when omitted."""
    result = run_script(
        SCRIPT_PATH,
        'compute-footprint',
        '--plan-id',
        CANONICAL_PLAN_ID,
    )
    assert result.returncode == 2, f'Expected argparse exit 2, got {result.returncode}'


def test_diff_files_verb_no_longer_registered():
    """The old ``diff-files`` verb must be gone — argparse rejects it (exit 2)."""
    result = run_script(SCRIPT_PATH, 'diff-files', '--help')
    assert result.returncode == 2, f'diff-files must no longer be a registered subcommand; got {result.returncode}'


def test_reconcile_files_verb_no_longer_registered():
    """The old ``reconcile-files`` verb must be gone — argparse rejects it (exit 2)."""
    result = run_script(SCRIPT_PATH, 'reconcile-files', '--help')
    assert result.returncode == 2, f'reconcile-files must no longer be a registered subcommand; got {result.returncode}'


# =============================================================================
# Live-footprint behaviour: files == live {base}...HEAD ∪ porcelain
# =============================================================================


def test_returns_live_plan_branch_footprint(tmp_path):
    """``files`` equals the live plan-branch-only set, sorted, derived purely
    from the worktree git state — independent of any ledger.

    In the absorb scenario the three-dot ``main...HEAD`` diff excludes the
    absorbed-upstream file, so the live footprint contains only the genuine
    plan change.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    # references.json carries only base_branch; no modified_files ledger exists.
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})

    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo)
    assert result.returncode == 0, f'stderr={result.stderr!r} stdout={result.stdout!r}'
    data = result.toon()
    assert data['status'] == 'success'
    # Live footprint = sorted {base}...HEAD ∪ porcelain. The absorbed-upstream
    # file is at/below the merge-base and excluded from the three-dot range.
    assert data['files'] == ['plan_change.py']
    assert data['live_count'] == 1


def test_footprint_includes_uncommitted_working_tree_state(tmp_path):
    """An uncommitted (untracked) working-tree file is surfaced via the
    porcelain half of the union, even though it is not in any commit."""
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    # Add an untracked file that lives only in the working tree.
    (repo / 'scratch.txt').write_text('scratch\n')
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})

    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo)
    data = result.toon()
    assert data['status'] == 'success'
    assert 'plan_change.py' in data['files']
    assert 'scratch.txt' in data['files']


def test_base_ref_is_never_read_as_a_git_option(tmp_path):
    """A base ref that spells a git option fails instead of taking effect.

    In-process callers pass the recorded base branch without resolving it first.
    Without ``--end-of-options``, ``git diff --output=<path>...HEAD`` then succeeds
    and writes a file at the given path.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)

    with pytest.raises(subprocess.CalledProcessError):
        _core.compute_plan_branch_diff(repo, f'--output={tmp_path / "planted"}')

    assert list(tmp_path.glob('planted*')) == []


def test_footprint_has_no_ledger_intersection_fields(tmp_path):
    """The drift-accounting fields from the old ledger-intersecting verb
    (``dropped``, ``phantom``, ``references_count``) must NOT appear — there
    is no ledger left to reconcile against."""
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})

    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo)
    data = result.toon()
    assert data['status'] == 'success'
    assert 'dropped' not in data
    assert 'phantom' not in data
    assert 'references_count' not in data


def test_footprint_is_read_only(tmp_path):
    """compute-footprint must NOT mutate references.json."""
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    original = {'base_branch': 'main'}
    _write_references(base_dir, FOOTPRINT_PLAN_ID, dict(original))

    before = _read_references(base_dir, FOOTPRINT_PLAN_ID)
    _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo)
    after = _read_references(base_dir, FOOTPRINT_PLAN_ID)
    assert before == after


# =============================================================================
# --files-out — the faithful hand-off to a consumer that reads a file
# =============================================================================


def test_files_out_writes_the_computed_footprint_exactly(tmp_path):
    """The written file must carry the SAME list the TOON returned.

    That equality is the whole point of the option: it exists so a consumer can
    read the producer's bytes instead of a retyped copy, which is only faithful
    if the two are the same list.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    out = tmp_path / 'nested' / 'footprint.txt'

    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo, '--files-out', str(out))
    data = result.toon()

    assert data['status'] == 'success', result.stderr
    assert out.exists(), '--files-out must create the (parent-)file it was given'
    written = out.read_text().splitlines()
    assert written == data['files']
    assert data['files_out_count'] == len(written)
    assert data['live_count'] == len(written)


def test_files_out_omitted_writes_nothing_and_reports_no_path(tmp_path):
    """Without the flag there is no file and no files_out key — the default
    stays a pure read whose only observable output is the TOON."""
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})

    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo)
    data = result.toon()

    assert data['status'] == 'success'
    assert 'files_out' not in data
    assert 'files_out_count' not in data


def test_files_out_does_not_touch_references_json(tmp_path):
    """The opt-in write is scoped to the caller-named file.

    ``compute-footprint`` is documented as read-only with respect to
    ``references.json``; adding a write option must not quietly weaken that
    claim for the one verb that others rely on to be a pure read.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    original = {'base_branch': 'main'}
    _write_references(base_dir, FOOTPRINT_PLAN_ID, dict(original))

    before = _read_references(base_dir, FOOTPRINT_PLAN_ID)
    result = _run_footprint(
        base_dir,
        FOOTPRINT_PLAN_ID,
        repo,
        '--files-out',
        str(tmp_path / 'footprint.txt'),
    )
    after = _read_references(base_dir, FOOTPRINT_PLAN_ID)

    assert result.toon()['status'] == 'success'
    assert before == after


def test_files_out_unwritable_reports_a_typed_error_and_no_success_payload(tmp_path):
    """A failed export is an error, not a success with a missing file.

    A ``status: success`` whose file was never written is precisely the
    half-hand-off the option exists to prevent, so the failure must be visible
    at the call site.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    # A path whose parent is an existing FILE cannot be created as a directory.
    blocker = tmp_path / 'blocker'
    blocker.write_text('not a directory')

    result = _run_footprint(
        base_dir,
        FOOTPRINT_PLAN_ID,
        repo,
        '--files-out',
        str(blocker / 'sub' / 'footprint.txt'),
    )
    data = result.toon()

    assert data['status'] == 'error'
    assert data['error'] == 'files_out_unwritable'
    assert 'files' not in data


def test_files_out_refuses_to_overwrite_the_plan_record(tmp_path):
    """Naming the plan's references.json as the export target must be refused.

    The verb is read-only with respect to ``references.json``; an opt-in write
    that silently clobbered it would break the promise the read-only contract
    and every caller relying on it. The comparison is on resolved identity, so a
    differently-spelled or symlinked route to the same file is caught too.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    original = {'base_branch': 'main', 'affected_files': ['keep/me.py']}
    refs_path = _write_references(base_dir, FOOTPRINT_PLAN_ID, dict(original))

    result = _run_footprint(
        base_dir,
        FOOTPRINT_PLAN_ID,
        repo,
        '--files-out',
        str(refs_path),
    )
    data = result.toon()

    assert data['status'] == 'error'
    assert data['error'] == 'files_out_refused'
    assert 'files' not in data
    # The plan record is intact, not merely unreported.
    assert _read_references(base_dir, FOOTPRINT_PLAN_ID) == original


def test_files_out_refuses_the_plan_record_reached_by_an_indirect_path(tmp_path):
    """The refusal compares resolved paths, not the string it was handed.

    A caller reaching the same file through a symlinked directory is naming the
    plan record just as surely as one naming it directly, and a string
    comparison would let that through.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    original = {'base_branch': 'main'}
    refs_path = _write_references(base_dir, FOOTPRINT_PLAN_ID, dict(original))

    # A symlinked route to the same plan directory, then a path under it whose
    # resolved identity IS references.json.
    linked = tmp_path / 'alias'
    linked.symlink_to(refs_path.parent, target_is_directory=True)
    indirect = linked / refs_path.name

    result = _run_footprint(
        base_dir,
        FOOTPRINT_PLAN_ID,
        repo,
        '--files-out',
        str(indirect),
    )
    data = result.toon()

    assert data['status'] == 'error'
    assert data['error'] == 'files_out_refused'
    assert _read_references(base_dir, FOOTPRINT_PLAN_ID) == original


def test_files_out_is_atomic_and_leaves_no_temp_file_behind(tmp_path):
    """The write must not expose a truncated list to the consumer.

    A directly-written file that failed partway is still readable, and a
    partial footprint derives a NARROWER bundle set — which reads as a clean
    gate. The bytes therefore go to a temp sibling and are renamed into place,
    so the destination only ever holds a complete list, and the temp file does
    not survive the call.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    out_dir = tmp_path / 'out'
    out = out_dir / 'footprint.txt'

    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo, '--files-out', str(out))

    assert result.toon()['status'] == 'success'
    assert out.read_text().splitlines() == result.toon()['files']
    leftovers = [p.name for p in out_dir.iterdir() if p.name != out.name]
    assert leftovers == [], f'temporary write artifacts must not survive: {leftovers}'


def test_files_out_replaces_a_previous_export_wholesale(tmp_path):
    """A re-run over the same destination must not append or concatenate.

    The consumer reads the destination as the whole population, so a leftover
    line from a previous, larger footprint would silently gate a bundle the
    current run no longer touches. The atomic replace is also what guarantees
    the destination is the new list and nothing else.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    out = tmp_path / 'footprint.txt'
    out.write_text('stale/leftover.py\nstale/another.py\n', encoding='utf-8')

    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo, '--files-out', str(out))

    assert result.toon()['status'] == 'success'
    written = out.read_text().splitlines()
    assert written == result.toon()['files']
    assert 'stale/leftover.py' not in written


def test_compute_footprint_help_declares_files_out():
    """The option must be discoverable from --help, or no caller will find it."""
    result = run_script(SCRIPT_PATH, 'compute-footprint', '--help')
    assert result.success, f'--help failed: {result.stderr}'
    assert '--files-out' in result.stdout


# =============================================================================
# Error contract
# =============================================================================


def test_compute_footprint_worktree_not_found(tmp_path):
    """A non-existent --worktree-path yields a structured worktree_not_found error."""
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, tmp_path / 'does-not-exist')
    # Operation failure exits 0 (not a script crash) per the operation-failure contract.
    assert result.returncode == 0, f'operation failure should exit 0: {result.stderr!r}'
    assert 'worktree_not_found' in result.stdout


def test_compute_footprint_references_not_found(tmp_path):
    """A missing references.json yields a structured references_not_found error."""
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    # No references.json written for this plan.
    (base_dir / 'plans' / FOOTPRINT_PLAN_ID).mkdir(parents=True, exist_ok=True)
    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo)
    assert result.returncode == 0
    assert 'references_not_found' in result.stdout


def test_compute_footprint_not_a_git_worktree(tmp_path, outside_repo_dir):
    """A real directory that is not a git worktree yields not_a_git_worktree."""
    # ``non_repo`` must be OUTSIDE the repo: pytest's tmp_path now roots under
    # the repo-local --basetemp, where the dir IS inside a git worktree and the
    # footprint would resolve successfully instead of failing.
    non_repo = outside_repo_dir / 'plain-dir'
    non_repo.mkdir(parents=True, exist_ok=True)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, non_repo)
    assert result.returncode == 0
    assert 'not_a_git_worktree' in result.stdout


# =============================================================================
# capture-footprint: computes the live footprint AND persists it (D4)
# =============================================================================


def _run_capture(base_dir: Path, plan_id: str, worktree: Path, *extra: str):
    return run_script(
        SCRIPT_PATH,
        'capture-footprint',
        '--plan-id',
        plan_id,
        '--worktree-path',
        str(worktree),
        *extra,
        env_overrides={'PLAN_BASE_DIR': str(base_dir)},
    )


def test_capture_footprint_help_declares_plan_id_and_worktree_path():
    """``capture-footprint --help`` declares --plan-id + --worktree-path (+ --base-ref)."""
    result = run_script(SCRIPT_PATH, 'capture-footprint', '--help')
    assert result.success, f'--help failed: {result.stderr}'
    assert '--plan-id' in result.stdout
    assert '--worktree-path' in result.stdout
    assert '--base-ref' in result.stdout


def test_capture_footprint_persists_realized_footprint(tmp_path):
    """capture-footprint WRITES references.realized_footprint (unlike compute-footprint).

    This is the capture-while-true side effect: the realized set is recorded while
    the worktree still exists, so an archived-plan resolver can recover it after
    branch-cleanup removes the worktree.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})

    result = _run_capture(base_dir, FOOTPRINT_PLAN_ID, repo)
    assert result.returncode == 0, f'stderr={result.stderr!r} stdout={result.stdout!r}'
    data = result.toon()
    assert data['status'] == 'success'
    assert data['persisted'] is True
    assert data['files'] == ['plan_change.py']
    assert data['realized_footprint_count'] == 1

    # The key is now on disk, equal to the computed live set.
    refs = _read_references(base_dir, FOOTPRINT_PLAN_ID)
    assert refs['realized_footprint'] == ['plan_change.py']


def test_capture_footprint_matches_compute_footprint(tmp_path):
    """The captured set is byte-identical to what compute-footprint returns.

    Pins that there is ONE footprint definition, not two that could drift: capture
    reuses compute's set.
    """
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    (repo / 'scratch.txt').write_text('scratch\n')  # a porcelain-only path
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})

    computed = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo).toon()
    captured = _run_capture(base_dir, FOOTPRINT_PLAN_ID, repo).toon()
    assert captured['files'] == computed['files']
    refs = _read_references(base_dir, FOOTPRINT_PLAN_ID)
    assert refs['realized_footprint'] == computed['files']


def test_capture_footprint_is_idempotent(tmp_path):
    """Re-running overwrites realized_footprint with the current worktree state."""
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})

    _run_capture(base_dir, FOOTPRINT_PLAN_ID, repo)
    # A further committed change on the feature branch changes the realized set.
    _commit(repo, 'second plan change', {'second.py': 'print("2")\n'})
    result = _run_capture(base_dir, FOOTPRINT_PLAN_ID, repo)
    data = result.toon()
    assert sorted(data['files']) == ['plan_change.py', 'second.py']
    refs = _read_references(base_dir, FOOTPRINT_PLAN_ID)
    assert sorted(refs['realized_footprint']) == ['plan_change.py', 'second.py']


def test_capture_footprint_error_propagates_without_writing(tmp_path):
    """A compute failure propagates verbatim and records NOTHING.

    An unusable observation must never fabricate an empty capture — the resolver
    would then read a resolved-but-empty footprint instead of falling through.
    """
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    result = _run_capture(base_dir, FOOTPRINT_PLAN_ID, tmp_path / 'does-not-exist')
    assert result.returncode == 0  # operation failure exits 0
    assert 'worktree_not_found' in result.stdout
    # No realized_footprint key was written.
    refs = _read_references(base_dir, FOOTPRINT_PLAN_ID)
    assert 'realized_footprint' not in refs


# =============================================================================
# Integration: resolve_project_dir output is a valid --worktree-path argument
# =============================================================================


def test_resolve_project_dir_output_shape_matches_worktree_path_arg():
    """The resolver returns an absolute path string suitable for --worktree-path.

    Bucket A consumers like ``manage-references compute-footprint`` accept a
    ``--worktree-path`` argument whose value is computed by the caller via
    ``resolve_project_dir``. This test pins the contract that the resolver's
    output shape (absolute filesystem path string) matches what
    ``compute-footprint`` expects, so callers can wire the two together without
    custom adapters.
    """
    from resolve_project_dir import resolve_project_dir

    with patch_query_worktree_path(use_worktree=True, worktree_path=CANONICAL_WORKTREE):
        resolved = resolve_project_dir(CANONICAL_PLAN_ID, None, default=None)
    # Absolute path, string-typed — argparse passes it straight to
    # ``Path(args.worktree_path)``.
    assert isinstance(resolved, str)
    assert Path(resolved).is_absolute()


def test_resolve_project_dir_use_worktree_false_yields_main_checkout_for_caller_routing():
    """``use_worktree=false`` resolution surfaces the main checkout root.

    When a plan does not run in an isolated worktree, ``manage-references``
    callers should pass the main checkout root as ``--worktree-path``. The
    resolver enforces that fallback consistently.
    """
    from resolve_project_dir import resolve_project_dir

    with (
        patch_query_worktree_path(use_worktree=False),
        patch_main_checkout_root('/tmp/main-checkout-stub'),
    ):
        resolved = resolve_project_dir(CANONICAL_PLAN_ID, None, default=None)
    assert resolved == '/tmp/main-checkout-stub'


def test_resolve_project_dir_passthrough_for_explicit_worktree_path():
    """``--project-dir Y`` (caller side) returns Y verbatim — pre-existing escape hatch.

    This is the path used by ad-hoc ``manage-references compute-footprint``
    invocations from tests or external scripts that already know the
    worktree path.
    """
    from resolve_project_dir import resolve_project_dir

    resolved = resolve_project_dir(None, '/tmp/ad-hoc-worktree', default=None)
    assert resolved.endswith('ad-hoc-worktree')


def test_resolve_project_dir_rejects_caller_supplying_both_routing_sources():
    """A caller that supplies both --plan-id and --project-dir must fail loudly.

    The two-state contract is enforced at the resolver level — even Bucket A
    consumers that don't expose the flag pair benefit from the helper's
    consistency.
    """
    from resolve_project_dir import MutuallyExclusiveArgsError, resolve_project_dir

    with pytest.raises(MutuallyExclusiveArgsError):
        resolve_project_dir(CANONICAL_PLAN_ID, '/tmp/explicit', default=None)


def test_upstream_base_prefers_origin_main_when_resolvable(tmp_path):
    """resolve_base_ref prefers origin/main when it resolves in the worktree."""
    repo = tmp_path / 'worktree'
    _init_repo(repo)
    sha = _commit(repo, 'base', {'base.txt': 'base\n'})
    _git(repo, 'update-ref', 'refs/remotes/origin/main', sha)
    resolved = _core.resolve_base_ref(None, {'base_branch': 'main'}, repo)
    assert resolved == 'origin/main'


def test_upstream_base_prefers_origin_develop_for_non_main_branch(tmp_path):
    """A non-main base_branch verifies origin/{base_branch}, not hardcoded origin/main."""
    repo = tmp_path / 'worktree'
    _init_repo(repo)
    _commit(repo, 'base', {'base.txt': 'base\n'})
    _git(repo, 'checkout', '-b', 'develop')
    sha = _commit(repo, 'develop base', {'dev.txt': 'dev\n'})
    _git(repo, 'update-ref', 'refs/remotes/origin/develop', sha)
    # An unrelated origin/main must not shadow the configured base branch.
    _git(repo, 'update-ref', 'refs/remotes/origin/main', sha)
    resolved = _core.resolve_base_ref(None, {'base_branch': 'develop'}, repo)
    assert resolved == 'origin/develop'


def test_upstream_base_ignores_local_origin_branch_shadow(tmp_path):
    """A local refs/heads/origin/main must not satisfy the upstream verification."""
    repo = tmp_path / 'worktree'
    _init_repo(repo)
    _commit(repo, 'base', {'base.txt': 'base\n'})
    _git(repo, 'branch', 'origin/main')
    resolved = _core.resolve_base_ref(None, {'base_branch': 'main'}, repo)
    assert resolved == 'main'


def test_upstream_base_falls_back_when_origin_main_absent(tmp_path):
    """Without origin/main the resolver falls back diagnosably to base_branch."""
    repo = tmp_path / 'worktree'
    _init_repo(repo)
    _commit(repo, 'base', {'base.txt': 'base\n'})
    resolved = _core.resolve_base_ref(None, {'base_branch': 'main'}, repo)
    assert resolved == 'main'


def test_compute_footprint_reports_upstream_base_ref(tmp_path):
    """compute-footprint threads the verified upstream base and reports it."""
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    main_sha = _git(repo, 'rev-parse', 'main').strip()
    _git(repo, 'update-ref', 'refs/remotes/origin/main', main_sha)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo)
    data = result.toon()
    assert data['status'] == 'success'
    assert data['base_ref'] == 'origin/main'
    assert data['base_ref_source'] == 'upstream'
    assert data['files'] == ['plan_change.py']


def test_compute_footprint_reports_upstream_for_non_main_branch(tmp_path):
    """A non-main base_branch anchors at origin/{base_branch} with upstream source."""
    repo = tmp_path / 'worktree'
    _init_repo(repo)
    _commit(repo, 'base', {'base.txt': 'base\n'})
    _git(repo, 'checkout', '-b', 'develop')
    dev_sha = _commit(repo, 'develop base', {'dev.txt': 'dev\n'})
    _git(repo, 'update-ref', 'refs/remotes/origin/develop', dev_sha)
    _git(repo, 'checkout', '-b', 'feature')
    _commit(repo, 'plan change', {'plan_change.py': 'print("plan")\n'})
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'develop'})
    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo)
    data = result.toon()
    assert data['status'] == 'success'
    assert data['base_ref'] == 'origin/develop'
    assert data['base_ref_source'] == 'upstream'
    assert data['files'] == ['plan_change.py']


def test_compute_footprint_local_main_divergence_uses_upstream(tmp_path):
    """A file only on local main is invisible when the diff anchors at origin/main."""
    repo = tmp_path / 'worktree'
    _init_repo(repo)
    base_sha = _commit(repo, 'base', {'base.txt': 'base\n'})
    _git(repo, 'update-ref', 'refs/remotes/origin/main', base_sha)
    _git(repo, 'checkout', '-b', 'feature')
    _commit(repo, 'plan change', {'plan_change.py': 'print("plan")\n'})
    _git(repo, 'checkout', 'main')
    _commit(repo, 'local only', {'local_only.py': 'print("local")\n'})
    _git(repo, 'checkout', 'feature')
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo)
    data = result.toon()
    assert data['status'] == 'success'
    assert data['base_ref'] == 'origin/main'
    assert data['files'] == ['plan_change.py']
    assert 'local_only.py' not in data['files']


def test_compute_footprint_unresolvable_explicit_base_fails_loud(tmp_path):
    """An explicit unresolvable --base-ref fails loud with a git_error."""
    repo = tmp_path / 'worktree'
    _build_absorb_scenario(repo)
    base_dir = tmp_path / 'plan-base'
    _write_references(base_dir, FOOTPRINT_PLAN_ID, {'base_branch': 'main'})
    result = _run_footprint(base_dir, FOOTPRINT_PLAN_ID, repo, '--base-ref', 'no-such-ref-xyz')
    assert result.returncode == 0
    data = result.toon()
    assert data['status'] == 'error'
    assert data['error'] == 'git_error'
    assert data['base_ref'] == 'no-such-ref-xyz'


# =============================================================================
# Twin-pair containment comparisons (shared rule)
# =============================================================================


def test_declared_vs_realized_directory_claim_covers_realized_files():
    """A declared directory covers the realized files beneath it."""
    # Arrange
    declared = {'test/'}
    realized = {'test/a.py', 'test/b.py'}

    # Act
    compared = _twin.symmetric_difference_with_containment(declared, realized)

    # Assert
    assert compared['symmetric_difference_count'] == 0
    assert compared['declared_not_realized'] == []
    assert compared['realized_not_declared'] == []


def test_declared_vs_realized_disjoint_equal_sized_sets_fully_disagree():
    """Two equal-sized but disjoint sets score fully disagreeing."""
    # Arrange
    declared = {'a.py', 'b.py'}
    realized = {'c.py', 'd.py'}

    # Act
    compared = _twin.symmetric_difference_with_containment(declared, realized)

    # Assert
    assert compared['declared_not_realized_count'] == 2
    assert compared['realized_not_declared_count'] == 2
    assert compared['symmetric_difference_count'] == 4


def test_declared_vs_declared_directory_claim_covers_sibling_declaration():
    """A directory on one declared side covers a file on the other."""
    # Arrange
    left = {'src/'}
    right = {'src/a.py'}

    # Act
    compared = _twin.symmetric_difference_with_containment(left, right)

    # Assert
    assert compared['symmetric_difference_count'] == 0


def test_declared_vs_declared_disjoint_equal_sized_sets_fully_disagree():
    """Two declared sides with no overlap score fully disagreeing."""
    # Arrange
    left = {'a.py', 'b.py'}
    right = {'c.py', 'd.py'}

    # Act
    compared = _twin.symmetric_difference_with_containment(left, right)

    # Assert
    assert compared['symmetric_difference_count'] == 4


def test_containment_requires_the_slash_boundary():
    """A bare prefix without a slash boundary covers nothing."""
    # Arrange
    declared = {'test'}
    realized = {'test-data/a.py'}

    # Act
    compared = _twin.symmetric_difference_with_containment(declared, realized)

    # Assert
    assert compared['symmetric_difference_count'] == 2


_ = patch  # Silence unused-import warning; future tests may need it.
