#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for git_workflow.py worktree-* subcommands.

These verbs live under ``plan-marshall:workflow-integration-git`` with a
stricter contract than the historical scattered helpers: ``--plan-id`` is mandatory
for ``worktree-path``/``worktree-create``/``worktree-remove``, and worktree
resolution flows through ``file_ops.resolve_plan_context`` — the single
plan-context resolver, which owns the one ``manage-status get-worktree-path``
invocation in the codebase.

Two stubbing seams, deliberately distinct:

* ``file_ops._query_worktree_path`` — the WORKTREE face (path + presence).
  Stubbed via ``patch_query_worktree_path`` for a single plan, or
  ``patch_query_worktree_path_map`` when one call resolves several plans
  (``worktree-list`` walks the whole census).
* ``git_workflow._manage_status_call`` — everything still on the manage-status
  channel: the ``list`` census and the ``metadata --get --field
  worktree_branch`` reads.

Stubbing them at their own seams (rather than one shared ``get-worktree-path``
stub) is what keeps the real resolution chain executing under the test.

The tests below split into two tiers:

* **CLI subprocess tests** exercise argparse plumbing — missing ``--plan-id``
  must be rejected — and a smoke test for ``worktree-create`` against a real
  git repo so ``git worktree add`` runs end-to-end.
* **Direct-import tests** stub the two seams above so the resolution chain
  (``worktree-path``/``worktree-remove``/``worktree-list``/
  ``locate-plan-checkout``) can be exercised without spinning up a separate
  plan-marshall executor.

A sibling ``_fixtures.py`` is intentionally not introduced — the helpers are
small and stay co-located with the test cases.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from argparse import Namespace
from pathlib import Path

import pytest
from _resolve_project_dir_fixtures import (
    patch_query_worktree_path,
    patch_query_worktree_path_map,
)
from toon_parser import parse_toon

from conftest import PROJECT_ROOT, get_script_path, load_script_module, run_script

SCRIPT_PATH = get_script_path('plan-marshall', 'workflow-integration-git', 'git-workflow.py')

# The entrypoint filename is kebab-case (git-workflow.py), which is not a
# valid Python module identifier — load it via importlib instead of `import`.
git_workflow = load_script_module('plan-marshall', 'workflow-integration-git', 'git-workflow.py', 'git_workflow')

cmd_locate_plan_checkout = git_workflow.cmd_locate_plan_checkout
cmd_worktree_create = git_workflow.cmd_worktree_create
cmd_worktree_list = git_workflow.cmd_worktree_list
cmd_worktree_path = git_workflow.cmd_worktree_path
cmd_worktree_remove = git_workflow.cmd_worktree_remove


# =============================================================================
# Helpers
# =============================================================================


def _serialize_toon_payload(payload: dict) -> str:
    """Serialize a dict into TOON for ``_manage_status_call`` stubs."""
    from toon_parser import serialize_toon

    return serialize_toon(payload)


def _stub_manage_status_call(
    monkeypatch: pytest.MonkeyPatch, responses: dict[tuple[str, ...], tuple[int, dict | str, str]]
) -> list[tuple[str, ...]]:
    """Replace ``git_workflow._manage_status_call`` with a stub.

    ``responses`` maps an arg tuple to a ``(returncode, stdout_payload, stderr)``
    triple. ``stdout_payload`` may be a dict (serialized to TOON) or a raw
    string. The stub records every call into the returned list so tests can
    assert on the dispatch.
    """
    calls: list[tuple[str, ...]] = []

    def fake(subcommand: str, *extra_args: str, timeout: int = 30) -> tuple[int, str, str]:
        key = (subcommand, *extra_args)
        calls.append(key)
        if key not in responses:
            return 1, '', f'no stub for {key}'
        rc, payload, stderr = responses[key]
        stdout = _serialize_toon_payload(payload) if isinstance(payload, dict) else payload
        return rc, stdout, stderr

    monkeypatch.setattr(git_workflow, '_manage_status_call', fake)
    return calls


def _init_repo(repo: Path) -> None:
    """Initialise a fixture git repo mirroring the canonical layout.

    Tracks ``.plan/marshal.json`` and a placeholder architecture dir so
    ``git worktree add`` materialises tracked content. Gitignores
    ``.plan/local`` and the worktrees root.
    """
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(repo)], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 't@t.test'], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Test'], check=True)
    (repo / 'README.md').write_text('x\n')
    plan_dir = repo / '.plan'
    plan_dir.mkdir(exist_ok=True)
    (plan_dir / 'marshal.json').write_text('{"system": {}, "plan": {}}\n')
    arch_dir = plan_dir / 'project-architecture'
    arch_dir.mkdir(exist_ok=True)
    (arch_dir / 'README.md').write_text('placeholder\n')
    (repo / '.gitignore').write_text('.plan/local\n.plan/execute-script.py\n.plan/local/worktrees/\n')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-m', 'init'], check=True)

    # Seed the main checkout's real .plan/local + executor (no symlinks under
    # the move-based model — the worktree gets its OWN real .plan/local).
    (plan_dir / 'local').mkdir(exist_ok=True)
    executor = plan_dir / 'execute-script.py'
    if not executor.exists():
        executor.write_text('#!/usr/bin/env python3\n')


# =============================================================================
# No-symlink contract for the worktree .plan/local materializer
# =============================================================================


# =============================================================================
# worktree-remove — worktree first, then branch ref
# =============================================================================


def _pin_main_anchor(monkeypatch: pytest.MonkeyPatch, root: Path) -> None:
    """Tell the move-back guard which tree is "main", via the real resolver.

    ``_plan_dir_on_main_checkout`` probes through
    ``marketplace_paths.resolve_main_anchored_path``, whose FIRST precedence branch is
    the ``PLAN_BASE_DIR`` / ``set_base_dir()`` override — so pinning the override at
    ``{root}/.plan/local`` points the guard at the fixture's tree without replacing the
    resolver. ``main_checkout_root`` is pinned separately at each call site, because it
    is a DIFFERENT resolver serving a different need: the ``git -C`` target, which must
    name a real git checkout and therefore cannot come from an override directory.
    """
    import file_ops  # local import: the handle is needed only to patch a seam here

    monkeypatch.setenv('PLAN_BASE_DIR', str(root / '.plan' / 'local'))
    monkeypatch.setattr(file_ops, '_BASE_DIR_OVERRIDE', None)


# =============================================================================
# worktree-remove — the removal budget is derived from the observed tree
# =============================================================================


def _entry_count(root: Path) -> int:
    """Count every descendant of ``root``, derived INDEPENDENTLY of production.

    ``Path.rglob('*')`` yields each descendant exactly once, which is the same
    population ``_count_tree_entries`` accumulates as ``len(dirnames) +
    len(filenames)`` per walk level — reached by a different traversal. Deriving
    it a second way, rather than hard-coding a number the fixture would silently
    outgrow or calling the function under test, is what keeps the assertions
    below about the production count instead of about themselves.
    """
    return len(list(root.rglob('*')))


def _stage_removal(root: Path, monkeypatch: pytest.MonkeyPatch, *, plan_id: str, extra_files: int = 0) -> Path:
    """Stage a removable worktree under ``root`` and return its path.

    Mirrors ``TestWorktreeRemove``'s staging — ``main_checkout_root`` pinned to
    ``root`` for the ``git -C`` target, the main anchor pinned to
    ``root/.plan/local`` for the move-back probe (:func:`_pin_main_anchor`), the
    precondition satisfied by a plan dir there, the manage-status channel stubbed
    — so the tests below differ from the ordering tests in what they OBSERVE, not
    in how they reach the removal. ``cwd`` is
    left alone: the test process stands in the repository, never inside
    ``root``, so the containment refusal cannot fire.

    ``extra_files`` pads the worktree so two stagings can differ in size and in
    nothing else.
    """
    root.mkdir(parents=True, exist_ok=True)
    worktree = root / '.plan' / 'local' / 'worktrees' / plan_id
    (worktree / 'src').mkdir(parents=True)
    (worktree / 'src' / 'main.py').write_text('x\n')
    for index in range(extra_files):
        (worktree / 'src' / f'pad{index}.py').write_text('x\n')

    monkeypatch.setattr(git_workflow, 'main_checkout_root', lambda: root)
    _pin_main_anchor(monkeypatch, root)
    plan_dir = root / '.plan' / 'local' / 'plans' / plan_id
    plan_dir.mkdir(parents=True)
    (plan_dir / 'status.json').write_text('{}')
    # No branch metadata is staged, so ``_read_metadata_field`` returns '' and
    # the removal issues exactly one git call — the one under observation.
    _stub_manage_status_call(monkeypatch, {})
    return worktree


def _seed_scratch(worktree: Path) -> Path:
    """Create a pytest scratch tree at the path ``build.py`` fills.

    ``build.py`` builds it as ``PYTEST_BASETEMP_ROOT = Path('.plan/temp/
    pytest-basetemp')`` with one per-session subdirectory per invocation, so the
    fixture is shaped the same way: several sessions, each holding files.
    """
    scratch = worktree / '.plan' / 'temp' / 'pytest-basetemp'
    for session in ('12345-aaaa', '67890-bbbb'):
        session_dir = scratch / session
        (session_dir / 'nested').mkdir(parents=True)
        (session_dir / 'out.txt').write_text('scratch\n')
        (session_dir / 'nested' / 'deep.txt').write_text('scratch\n')
    return scratch


def _record_run_git(monkeypatch: pytest.MonkeyPatch, worktree: Path, *, rc: int = 0, stderr: str = '') -> list[dict]:
    """Stub ``run_git``, recording each call's argv AND the timeout it was given.

    The budget is captured at the CALL because that is the only place it is
    observable: it is an argument the verb constructs. Waiting on a real clock
    would assert the operating system's scheduler rather than the derivation,
    and would have to burn the budget to do it.

    Each record also snapshots the worktree AS GIT SEES IT — whether the scratch
    is still there, and how many entries remain — so the tests can check that
    the clearing and the measurement both happened BEFORE the git call rather
    than merely appearing in the payload afterwards.
    """
    calls: list[dict] = []

    def fake_run_git(args, *, cwd=None, timeout=None):
        calls.append(
            {
                'args': list(args),
                'timeout': timeout,
                'scratch_present': (worktree / '.plan' / 'temp' / 'pytest-basetemp').exists(),
                'entries_at_call': _entry_count(worktree) if worktree.is_dir() else None,
            }
        )
        if rc == 0 and 'worktree' in args and 'remove' in args:
            shutil.rmtree(worktree, ignore_errors=True)
        return rc, '', stderr

    monkeypatch.setattr(git_workflow, 'run_git', fake_run_git)
    return calls


def _run_removal(worktree: Path, plan_id: str) -> dict:
    with patch_query_worktree_path(True, str(worktree)):
        return dict(cmd_worktree_remove(Namespace(plan_id=plan_id, force=False)))


# =============================================================================
# No-symlink contract for the worktree .plan/local materializer
# =============================================================================


class TestEnsureWorktreePlanLocalReal:
    """``_ensure_worktree_plan_local_real`` creates a REAL .plan/local with NO
    symlinks. The retired ``_ensure_worktree_plan_symlinks``
    symlinked ``.plan/local`` and ``.plan/execute-script.py`` into main; the
    move-based model owns a fully real worktree ``.plan/local`` instead.
    """

    def test_symlink_helper_is_gone(self) -> None:
        # The old symlink machinery must not survive — neither the helper nor
        # the subpath table.
        assert not hasattr(git_workflow, '_ensure_worktree_plan_symlinks')
        assert not hasattr(git_workflow, '_SHARED_PLAN_SUBPATHS')

    def test_creates_real_plan_local_no_symlinks(self, tmp_path: Path) -> None:
        worktree = tmp_path / 'wt'
        worktree.mkdir()

        ok, err = git_workflow._ensure_worktree_plan_local_real(worktree)

        assert ok, err
        plan_local = worktree / '.plan' / 'local'
        # .plan/local is a REAL directory, not a symlink.
        assert plan_local.is_dir()
        assert not plan_local.is_symlink()
        # plans/ is NOT created here — the move-in lands it.
        assert not (plan_local / 'plans').exists()
        # No symlink anywhere under .plan/local.
        for entry in plan_local.rglob('*'):
            assert not entry.is_symlink(), f'unexpected symlink: {entry}'

    def test_idempotent_on_existing_real_plan_local(self, tmp_path: Path) -> None:
        worktree = tmp_path / 'wt'
        (worktree / '.plan' / 'local').mkdir(parents=True)

        ok, err = git_workflow._ensure_worktree_plan_local_real(worktree)

        assert ok, err
        assert (worktree / '.plan' / 'local').is_dir()

    def test_replaces_preexisting_symlink_with_real_dir(self, tmp_path: Path) -> None:
        """A pre-existing ``.plan/local`` symlink (a worktree created by an older
        symlinking revision, or manual intervention) is unlinked and replaced by a
        real directory — mkdir(exist_ok=True) alone would leave the symlink in
        place, violating the fully-REAL guarantee."""
        worktree = tmp_path / 'wt'
        (worktree / '.plan').mkdir(parents=True)
        main_local = tmp_path / 'main' / '.plan' / 'local'
        main_local.mkdir(parents=True)
        # .plan/local starts as a symlink into a (real) main corpus.
        link = worktree / '.plan' / 'local'
        link.symlink_to(main_local, target_is_directory=True)
        assert link.is_symlink()

        ok, err = git_workflow._ensure_worktree_plan_local_real(worktree)

        assert ok, err
        assert link.is_dir()
        assert not link.is_symlink()


# =============================================================================
# CLI argparse rejection — missing --plan-id
# =============================================================================


class TestWorktreeRequiresPlanId:
    """``worktree-path``/``worktree-create``/``worktree-remove`` must reject
    invocations that omit ``--plan-id``.

    argparse marks ``--plan-id`` as ``required=True`` for these three verbs,
    so the rejection surfaces as exit code 2 with a ``required: --plan-id``
    diagnostic on stderr — not a structured ``plan_resolution_failed`` TOON.
    The contract still rejects them (the workflow cannot proceed without
    the identifier); tests assert the rejection mode rather than dressing up
    the error in a TOON payload that argparse cannot produce.
    """

    def test_worktree_path_without_plan_id_rejected(self):
        result = run_script(SCRIPT_PATH, 'worktree-path')
        assert result.returncode != 0
        assert '--plan-id' in result.stderr or '--plan-id' in result.stdout

    def test_worktree_create_without_plan_id_rejected(self):
        result = run_script(SCRIPT_PATH, 'worktree-create', '--branch', 'feature/x')
        assert result.returncode != 0
        assert '--plan-id' in result.stderr or '--plan-id' in result.stdout

    def test_worktree_remove_without_plan_id_rejected(self):
        result = run_script(SCRIPT_PATH, 'worktree-remove')
        assert result.returncode != 0
        assert '--plan-id' in result.stderr or '--plan-id' in result.stdout


# =============================================================================
# worktree-path — resolution chain via manage-status get-worktree-path
# =============================================================================


class TestWorktreePathResolution:
    """``cmd_worktree_path`` resolves through ``file_ops.resolve_plan_context``.

    No filesystem heuristics and no local ``status.json`` read: the verb asks
    the single resolver for the presence face (``has_worktree``) and then the
    path face. These tests exercise the resolution branches by stubbing the ONE
    seam beneath both — ``file_ops._query_worktree_path`` — so the whole
    delegation chain runs for real while the executor bootstrap does not.
    """

    def test_returns_persisted_path_when_use_worktree_true(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Materialise a directory so the result's ``exists`` flag is true.
        worktree = tmp_path / '.plan' / 'local' / 'worktrees' / 'my-plan'
        worktree.mkdir(parents=True)

        with patch_query_worktree_path(True, str(worktree)) as mock:
            result = cmd_worktree_path(Namespace(plan_id='my-plan'))

        assert result['status'] == 'success'
        assert result['plan_id'] == 'my-plan'
        assert result['worktree_path'] == str(worktree)
        assert result['exists'] is True
        assert mock.call_count == 1, 'resolution did not go through the resolver seam'

    def test_returns_plan_resolution_failed_when_use_worktree_false(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A plan with no DEDICATED worktree is refused, not answered with main.

        ``worktree-path`` is a worktree verb: silently returning the main
        checkout would be a fabrication. The refusal is decided STRUCTURALLY via
        the resolver's ``has_worktree`` face — which is the whole reason that
        face exists, since ``worktree_path`` alone cannot distinguish "no
        worktree" from "a worktree that happens to be the checkout root".
        """
        with patch_query_worktree_path(False) as mock:
            result = cmd_worktree_path(Namespace(plan_id='no-wt'))

        assert result['status'] == 'error'
        assert result['error'] == 'plan_resolution_failed'
        assert 'No worktree configured' in result['message']
        assert mock.call_count == 1

    def test_propagates_resolver_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A resolver failure surfaces as ``plan_resolution_failed``, message intact."""
        import file_ops  # local import: the handle is needed only to patch a seam here

        def _raise(_plan_id):
            raise file_ops.WorktreeResolutionError('plan not found')

        monkeypatch.setattr(file_ops, '_query_worktree_path', _raise)

        result = cmd_worktree_path(Namespace(plan_id='broken'))
        assert result['status'] == 'error'
        assert result['error'] == 'plan_resolution_failed'
        assert 'plan not found' in result['message']


# =============================================================================
# worktree-create — full integration against a real git repo
# =============================================================================


class TestWorktreeCreate:
    """``cmd_worktree_create`` materialises a real worktree on disk, so this
    tier exercises the script via a subprocess against a fixture repo.

    The fixture repo seeds a tracked ``.plan/marshal.json`` plus an
    ``execute-script.py`` shim so ``_executor_path()`` can resolve. The
    plan-marshall ``manage-status`` call writes via the real executor
    relative to the repo's ``.plan/local`` (see ``PLAN_BASE_DIR`` env
    override below).
    """

    def test_create_writes_metadata_via_manage_status(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """A successful ``worktree-create`` invokes ``manage-status metadata
        --set`` for ``use_worktree``, ``worktree_path``, and ``worktree_branch``
        so subsequent verbs can resolve the path through the canonical channel.

        The integration uses ``cmd_worktree_create`` directly with stubs for
        ``run_git`` and ``_manage_status_call`` — the test verifies the
        bookkeeping contract without bringing up a real ``git worktree add``.
        """

        # Synthetic worktree-root resolution.
        target_root = tmp_path / 'worktrees-root'
        target_root.mkdir()
        monkeypatch.setattr(git_workflow, 'get_worktree_root', lambda: target_root)
        monkeypatch.setattr(git_workflow, '_find_plan_root_from_cwd', lambda: tmp_path)

        # Fake git_worktree_add: just create the directory so downstream
        # symlink/bookkeeping logic has something to bind against.
        def fake_run_git(args):
            assert 'worktree' in args and 'add' in args, args
            # Last positional after '-b <branch>' is the target path.
            target_idx = args.index('-b') + 2
            target = Path(args[target_idx])
            target.mkdir(parents=True, exist_ok=True)
            (target / '.plan').mkdir(exist_ok=True)
            return 0, '', ''

        monkeypatch.setattr(git_workflow, 'run_git', fake_run_git)

        # Seed shared subpaths the symlink helper expects in the main checkout.
        (tmp_path / '.plan').mkdir(exist_ok=True)
        (tmp_path / '.plan' / 'local').mkdir(exist_ok=True)
        (tmp_path / '.plan' / 'execute-script.py').write_text('#!/usr/bin/env python3\n')

        calls = _stub_manage_status_call(
            monkeypatch,
            {
                ('metadata', '--plan-id', 'my-plan', '--set', '--field', 'use_worktree', '--value', 'true'): (
                    0,
                    {'status': 'success'},
                    '',
                ),
                (
                    'metadata',
                    '--plan-id',
                    'my-plan',
                    '--set',
                    '--field',
                    'worktree_path',
                    '--value',
                    str(target_root / 'my-plan'),
                ): (
                    0,
                    {'status': 'success'},
                    '',
                ),
                (
                    'metadata',
                    '--plan-id',
                    'my-plan',
                    '--set',
                    '--field',
                    'worktree_branch',
                    '--value',
                    'feature/my-plan',
                ): (
                    0,
                    {'status': 'success'},
                    '',
                ),
            },
        )

        result = cmd_worktree_create(Namespace(plan_id='my-plan', branch='feature/my-plan', base=None))

        assert result['status'] == 'success', result
        assert result['plan_id'] == 'my-plan'
        assert result['worktree_path'] == str(target_root / 'my-plan')
        assert result['branch'] == 'feature/my-plan'

        # All three metadata fields must have been persisted via manage-status.
        recorded_fields = {call[5] for call in calls if len(call) >= 6 and call[0] == 'metadata' and call[3] == '--set'}
        assert recorded_fields == {'use_worktree', 'worktree_path', 'worktree_branch'}

    def test_create_rejects_when_not_in_git_repo(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Outside a git repo, ``get_worktree_root()`` raises and the verb
        emits ``plan_resolution_failed`` instead of leaking the exception."""

        def raising():
            raise RuntimeError('requires a git repository')

        monkeypatch.setattr(git_workflow, 'get_worktree_root', raising)

        result = cmd_worktree_create(Namespace(plan_id='no-repo', branch='feature/no-repo', base=None))
        assert result['status'] == 'error'
        assert result['error'] == 'plan_resolution_failed'


class TestWorktreeCreateReservedKey:
    """``worktree-create`` refuses the reserved shared orchestrator ledger key.

    The refusal fires before path resolution, so neither the worktree root is
    resolved, nor a directory created, nor ``git worktree add`` invoked. The
    matched control drives an ordinary plan id through the same stubs and
    observes that it DOES reach the git call — proving the guard keys on the
    reserved name rather than refusing every invocation.
    """

    @staticmethod
    def _stage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, list[str], list[list[str]]]:
        root = tmp_path / 'worktrees-root'
        root.mkdir()
        root_calls: list[str] = []
        git_calls: list[list[str]] = []

        def fake_root() -> Path:
            root_calls.append('get_worktree_root')
            return root

        def fake_run_git(args):
            git_calls.append(list(args))
            return 1, '', 'stubbed failure'

        monkeypatch.setattr(git_workflow, 'get_worktree_root', fake_root)
        monkeypatch.setattr(git_workflow, '_find_plan_root_from_cwd', lambda: tmp_path)
        monkeypatch.setattr(git_workflow, 'run_git', fake_run_git)
        return root, root_calls, git_calls

    def test_reserved_key_refused_before_any_git_call(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        from marketplace_paths import ORCHESTRATOR_WORKTREE_KEY

        root, root_calls, git_calls = self._stage(tmp_path, monkeypatch)

        result = cmd_worktree_create(Namespace(plan_id=ORCHESTRATOR_WORKTREE_KEY, branch='feature/x', base=None))

        assert result['status'] == 'error'
        assert result['error'] == 'reserved_worktree_name'
        assert ORCHESTRATOR_WORKTREE_KEY in result['message']
        assert git_calls == []
        assert root_calls == []
        assert not (root / ORCHESTRATOR_WORKTREE_KEY).exists()

    def test_ordinary_plan_id_reaches_git_worktree_add(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        _root, root_calls, git_calls = self._stage(tmp_path, monkeypatch)

        result = cmd_worktree_create(Namespace(plan_id='my-plan', branch='feature/my-plan', base=None))

        assert result['error'] == 'worktree_add_failed'
        assert root_calls == ['get_worktree_root']
        assert len(git_calls) == 1
        assert 'worktree' in git_calls[0] and 'add' in git_calls[0]


class TestWorktreeRemoveReservedKey:
    """``worktree-remove`` refuses the reserved shared orchestrator ledger key.

    The refusal is the verb's first check, so no subprocess of any kind is
    launched on that path. The recorder sits on ``subprocess.run`` itself — the
    primitive beneath ``run_git``, the manage-status channel and the plan-context
    resolver alike — so a call routed around any one helper is still observed.

    The reserved tree is staged as REMOVABLE: a ``.git``-carrying directory in
    the canonical slot (which the structural probe resolves) with the move-back
    precondition satisfied. Every later check would therefore pass, which leaves
    the reserved-key refusal as the only thing standing between the call and
    ``git worktree remove``. The matched control drives an ordinary plan id
    through the same staging and observes that it DOES reach that git call.
    """

    @staticmethod
    def _record_subprocess(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
        calls: list[list[str]] = []

        def fake_run(argv, *_args, **_kwargs):
            calls.append([str(part) for part in argv])
            return subprocess.CompletedProcess(argv, 1, '', 'stubbed failure')

        monkeypatch.setattr(subprocess, 'run', fake_run)
        return calls

    @staticmethod
    def _stage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, plan_id: str) -> Path:
        root = tmp_path / 'main'
        worktree = _stage_removal(root, monkeypatch, plan_id=plan_id)
        (worktree / '.git').write_text('gitdir: elsewhere\n')
        monkeypatch.setattr(git_workflow, 'get_worktree_root', lambda: worktree.parent)
        return worktree

    @pytest.mark.parametrize('force', [False, True], ids=['without-force', 'with-force'])
    def test_reserved_key_refused_before_any_subprocess(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, force: bool
    ) -> None:
        from marketplace_paths import ORCHESTRATOR_WORKTREE_KEY

        worktree = self._stage(tmp_path, monkeypatch, ORCHESTRATOR_WORKTREE_KEY)
        calls = self._record_subprocess(monkeypatch)

        result = cmd_worktree_remove(Namespace(plan_id=ORCHESTRATOR_WORKTREE_KEY, force=force))

        assert (result['status'], result['error'], result['plan_id']) == (
            'error',
            'reserved_worktree_name',
            ORCHESTRATOR_WORKTREE_KEY,
        )
        assert ORCHESTRATOR_WORKTREE_KEY in result['message']
        assert calls == []
        assert (worktree / 'src' / 'main.py').is_file()

    def test_ordinary_plan_id_reaches_git_worktree_remove(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        worktree = self._stage(tmp_path, monkeypatch, 'my-plan')
        calls = self._record_subprocess(monkeypatch)

        with patch_query_worktree_path(True, str(worktree)):
            result = cmd_worktree_remove(Namespace(plan_id='my-plan', force=False))

        assert result['error'] == 'worktree_remove_failed'
        git_calls = [call for call in calls if call[0] == 'git']
        assert len(git_calls) == 1
        assert 'worktree' in git_calls[0] and 'remove' in git_calls[0]


# =============================================================================
# worktree-create --detach — the base-sha evidence tree
# =============================================================================


def _git_stdout(repo: Path, *args: str) -> str:
    """Run one real ``git -C`` query and return its stripped stdout."""
    completed = subprocess.run(
        ['git', '-C', str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def _stub_executor_production(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """Stub the executor seam and record how it was asked.

    The seam spawns a full generation, which is minutes of parser-surface
    derivation and irrelevant to what this class observes. The real seam is
    covered by its own tests; what matters here is that creation still reports
    its on-disk verdict AND asks the seam for the detached tree — with the
    copy-from-main fallback DISABLED, since a copied executor carries main's
    paths and would make a base run cite main's code.
    """
    calls: list[dict] = []

    def fake(worktree: Path, plan_id: str, **kwargs) -> dict:
        calls.append({'worktree': worktree, 'plan_id': plan_id, **kwargs})
        return {
            'executor_in_worktree': 'present',
            'executor_produced': True,
            'executor_detail': 'stubbed for the detach test',
            'executor_source': 'plugin_cache_generation',
        }

    monkeypatch.setattr(git_workflow, '_produce_worktree_executor', fake)
    return calls


#: Git location variables that would redirect every git call in this module into
#: the CALLER's repository — the fixture repo would then be bypassed entirely.
_INHERITED_GIT_LOCATIONS = (
    'GIT_DIR',
    'GIT_WORK_TREE',
    'GIT_COMMON_DIR',
    'GIT_INDEX_FILE',
    'GIT_OBJECT_DIRECTORY',
    'GIT_ALTERNATE_OBJECT_DIRECTORIES',
    'GIT_PREFIX',
)


class TestWorktreeCreateDetached:
    """``worktree-create --detach`` materialises the base-sha probe tree.

    A Done-when that must fail at a base sha is proved on a detached worktree
    named ``{plan}-base``: no branch is created, and the plan's own worktree
    bookkeeping is left untouched — this tree is not the plan's worktree, so
    recording ``worktree_path`` for it would point every later verb at the probe.
    """

    def test_detach_creates_a_worktree_with_no_branch(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        repo = tmp_path / 'repo'
        for name in _INHERITED_GIT_LOCATIONS:
            monkeypatch.delenv(name, raising=False)
        _init_repo(repo)
        root = tmp_path / 'worktrees-root'
        root.mkdir()

        monkeypatch.setattr(git_workflow, 'get_worktree_root', lambda: root)
        monkeypatch.setattr(git_workflow, '_find_plan_root_from_cwd', lambda: repo)
        executor_calls = _stub_executor_production(monkeypatch)
        calls = _stub_manage_status_call(monkeypatch, {})

        result = cmd_worktree_create(Namespace(plan_id='my-plan', branch=None, base='HEAD', detach=True))

        assert result['status'] == 'success', result
        target = root / 'my-plan-base'
        assert result['detached'] is True
        assert result['worktree_path'] == str(target)
        assert 'branch' not in result, 'a detached worktree reports a branch'
        assert (target / 'README.md').is_file(), 'the base worktree was not checked out'

        # The two observations the Done-when names: no branch, and a real
        # detached HEAD in the created tree.
        assert _git_stdout(target, 'rev-parse', '--abbrev-ref', 'HEAD') == 'HEAD', 'the worktree is not detached'
        assert _git_stdout(repo, 'branch', '--list', 'my-plan-base') == '', 'a branch was created for a detached tree'

        # Not the plan's worktree: no plan-status bookkeeping may be written for it.
        assert calls == [], f'detached creation wrote plan worktree metadata: {calls}'
        # The base tree carries its own .plan/local boundary, so its own test
        # bootstrap cannot resolve the walk into another checkout.
        assert (target / '.plan' / 'local').is_dir(), 'the base tree has no .plan/local boundary'
        # The detached tree gets the executor too — the recipe's guarantee that
        # its bootstrap short-circuits is not a promise the verb does not keep —
        # and the copy-from-main fallback is disabled so it cannot carry main's
        # paths into a base-sha claim.
        assert [call['worktree'] for call in executor_calls] == [target], (
            'the detached tree was not handed to the executor seam'
        )
        assert executor_calls[0]['allow_copy'] is False, "a base tree may inherit main's executor"
        assert executor_calls[0]['detached'] is True, 'the base tree was not asked for the plugin-cache attempt'
        assert result['executor_in_worktree'] == 'present', 'the executor verdict is not reported'
        assert result['executor_source'] == 'plugin_cache_generation', 'the production source is not reported'
        assert result['executor_produced'] is True, 'the production signal is not reported'

    def test_detach_is_on_the_parser_surface(self) -> None:
        result = run_script(SCRIPT_PATH, 'worktree-create', '--help')

        assert result.returncode == 0, result.stderr
        assert '--detach' in result.stdout, 'the verb parser carries no --detach flag'

    def test_detach_refuses_a_branch_worktree_at_the_same_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """`{plan}-base` can name ANOTHER plan's worktree; a branch is not a base tree.

        Reporting it as `detached` would let a run cite a branch worktree's content
        as base-sha evidence.
        """
        repo = tmp_path / 'repo'
        for name in _INHERITED_GIT_LOCATIONS:
            monkeypatch.delenv(name, raising=False)
        _init_repo(repo)
        root = tmp_path / 'worktrees-root'
        root.mkdir()
        subprocess.run(
            ['git', '-C', str(repo), 'worktree', 'add', '-b', 'feature/my-plan-base', str(root / 'my-plan-base')],
            check=True,
            capture_output=True,
        )
        monkeypatch.setattr(git_workflow, 'get_worktree_root', lambda: root)
        executor_calls = _stub_executor_production(monkeypatch)
        _stub_manage_status_call(monkeypatch, {})

        result = cmd_worktree_create(Namespace(plan_id='my-plan', branch=None, base=None, detach=True))

        assert result['status'] == 'error', result
        assert result['error'] == 'worktree_target_conflict'
        assert 'feature/my-plan-base' in result['message']
        assert executor_calls == [], 'a conflicting target must be refused before any repair'

    def test_detach_refuses_a_plain_directory_inside_the_repository(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A bare directory must not be read as a base tree.

        `git -C` searches parent directories, so a plain directory under the
        worktree root answers with the ENCLOSING checkout's toplevel. Without the
        toplevel comparison the reuse path would report that checkout as a
        detached base tree and hand back its HEAD.
        """
        repo = tmp_path / 'repo'
        for name in _INHERITED_GIT_LOCATIONS:
            monkeypatch.delenv(name, raising=False)
        _init_repo(repo)
        root = repo / '.plan' / 'local' / 'worktrees'
        root.mkdir(parents=True)
        (root / 'my-plan-base').mkdir()
        monkeypatch.setattr(git_workflow, 'get_worktree_root', lambda: root)
        executor_calls = _stub_executor_production(monkeypatch)
        _stub_manage_status_call(monkeypatch, {})

        result = cmd_worktree_create(Namespace(plan_id='my-plan', branch=None, base=None, detach=True))

        assert result['status'] == 'error', result
        assert result['error'] == 'worktree_target_conflict'
        assert 'not a worktree root' in result['message']
        assert executor_calls == [], 'a conflicting target must be refused before any repair'

    def test_detach_reuse_reports_the_actual_head_and_regenerates(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A reused base tree reports its real HEAD and never inherits main's executor."""
        repo = tmp_path / 'repo'
        for name in _INHERITED_GIT_LOCATIONS:
            monkeypatch.delenv(name, raising=False)
        _init_repo(repo)
        root = tmp_path / 'worktrees-root'
        root.mkdir()
        target = root / 'my-plan-base'
        subprocess.run(
            ['git', '-C', str(repo), 'worktree', 'add', '--detach', str(target), 'HEAD'],
            check=True,
            capture_output=True,
        )
        expected_head = _git_stdout(repo, 'rev-parse', 'HEAD')
        monkeypatch.setattr(git_workflow, 'get_worktree_root', lambda: root)
        executor_calls = _stub_executor_production(monkeypatch)
        _stub_manage_status_call(monkeypatch, {})

        result = cmd_worktree_create(Namespace(plan_id='my-plan', branch=None, base=None, detach=True))

        assert result['status'] == 'error', result
        assert result['error'] == 'worktree_exists'
        assert result['detached'] is True
        assert result['head_sha'] == expected_head, 'the reuse answer does not name the tree HEAD'
        assert [call['worktree'] for call in executor_calls] == [target]
        assert executor_calls[0]['allow_copy'] is False, "a reused base tree may inherit main's executor"
        assert executor_calls[0]['detached'] is True, 'the reused base tree was not asked for the plugin-cache attempt'
        assert result['executor_source'] == 'plugin_cache_generation', 'the reuse answer does not name the source'
        assert result['executor_produced'] is True, 'the reuse answer carries no production signal'

    def test_create_without_a_branch_and_without_detach_is_refused(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = tmp_path / 'worktrees-root'
        root.mkdir()
        monkeypatch.setattr(git_workflow, 'get_worktree_root', lambda: root)

        result = cmd_worktree_create(Namespace(plan_id='my-plan', branch=None, base=None, detach=False))

        assert result['status'] == 'error'
        assert result['error'] == 'branch_required'
        assert not (root / 'my-plan').exists()
