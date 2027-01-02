# SPDX-License-Identifier: FSL-1.1-ALv2
"""switch-and-pull verb for git-workflow.py.

Checks out ``--base`` only when another branch or no branch is checked out on
the supplied project directory, then pulls from ``origin`` using the explicit
form ``git pull origin {base_branch}`` (never the implicit plain ``git pull`` —
Drift 1 resolution in design.md §4). After a successful pull the tracked files
are compared with the new head by content; a clean tree that no longer matches
its head is another git process's rollback and is repeated or reported as
``pull_failed``.

Design contract: §3.2 and §5.2 of design.md.

Primary path  (``--plan-id``): validates the plan through
              ``file_ops.resolve_plan_context`` — the single plan-context
              resolver — then targets the MAIN checkout root, resolved by
              ``marketplace_paths.main_checkout_root`` (pure ``git rev-parse
              --git-common-dir``, ADR-002's single sanctioned main-anchored
              exception). The plan id is a validity gate, not a path source.

              Main-anchored is the only resolution that satisfies this verb's
              purpose. It runs ``git checkout`` and ``git pull`` to bring the
              main checkout current, and from phase-5 onward the caller's cwd is
              pinned to the plan's WORKTREE — so a cwd-relative resolver aims the
              verb at the worktree and it refuses with ``main is already used by
              worktree``, at exactly the moment main is stale. ``git rev-parse
              --git-common-dir`` names main's ``.git`` from inside a linked
              worktree, so its parent is the main checkout from anywhere in the
              repository.

              ⛔ NOT ``resolve_main_anchored_path``: that honours the
              ``PLAN_BASE_DIR`` / ``set_base_dir()`` override, and an override
              directory is not a git checkout. This verb's ``git -C`` target must
              name a real one.
Escape hatch  (``--project-dir``): uses the supplied path directly, and remains
              available as an explicit override — it is no longer the only way to
              reach main from a worktree. Useful in post-cleanup scenarios or
              non-plan contexts where the caller already knows the path.
"""

from __future__ import annotations

import random
import re
import time
from pathlib import Path

from git_provider import run_git
from marketplace_paths import main_checkout_root

#: How often checkout and pull run, as a pair, while another git process is in the way.
MAX_ATTEMPTS = 5

#: Base of the wait between two attempts, in seconds.
PAUSE_SECONDS = 0.3

#: Parts of a git failure message that name a ref or FETCH_HEAD that another git process
#: on the same checkout wrote in the same moment, or say outright that one is running.
_OTHER_GIT_PROCESS_MARKERS = (
    'another git process',
    'cannot lock ref',
    'unable to update local ref',
    'incorrect old value provided',
    'cannot rebase onto multiple branches',
    'no candidate for rebasing',
    # A git with no pull setting words the same collision in these two ways: the ref it
    # fetched was replaced, or the head the other pull moved reads as a second line.
    'no candidates for merging',
    'divergent branches',
)

#: git's own message for a lock file it could not take: ``Unable to create
#: '<path>.lock': File exists``. Only this form names a lock. A bare ``.lock`` is no
#: marker: git also prints the NAME of a changed file, and a tracked ``uv.lock`` is one.
_LOCK_FILE_MESSAGE = re.compile(r"unable to create '[^'\n]*\.lock'")

#: Parts of a failure message that name uncommitted changes in the tree. They are read
#: before the markers above, because such a message lists file names, and a file name
#: can hold any text. While a second git process writes the files of its own pull, a
#: tree that was clean reads as changed, so the message alone does not say whose changes
#: they are.
_UNCOMMITTED_CHANGES_MARKERS = (
    'unstaged changes',
    'uncommitted changes',
    'would be overwritten',
    'commit or stash',
)

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _resolve_project_dir(args) -> tuple[Path | None, dict | None]:
    """Resolve the project directory from --plan-id or --project-dir.

    Returns ``(path, None)`` on success or ``(None, error_dict)`` on failure.
    The resolved path is used as the ``git -C`` target for all operations.
    """
    plan_id: str | None = getattr(args, 'plan_id', None)
    project_dir_arg: str | None = getattr(args, 'project_dir', None)

    envelope = {'operation': 'switch-and-pull'}
    if plan_id:
        envelope['plan_id'] = plan_id
    if project_dir_arg:
        envelope['project_dir'] = project_dir_arg

    if plan_id:
        try:
            from file_ops import (
                WorktreeResolutionError,
                resolve_plan_context,
            )
        except ImportError as exc:
            return None, {
                **envelope,
                'status': 'error',
                'error_type': 'plan_not_found',
                'message': f'file_ops module unavailable: {exc}',
            }

        # The plan id is a validity gate here, not a path source: this verb
        # targets the MAIN checkout (resolved below), never the plan's worktree.
        # Resolving the plan's worktree face is what fails loudly for an
        # unresolvable plan id (and for a cwd outside any checkout, since the
        # resolver locates the executor by the same cwd walk-up).
        try:
            _ = resolve_plan_context(plan_id, ensure=False).worktree_path
        except WorktreeResolutionError as exc:
            return None, {
                **envelope,
                'status': 'error',
                'error_type': 'plan_not_found',
                'message': str(exc),
            }

        # Target the MAIN checkout, which is what this verb's documentation
        # promises and the only target that satisfies its purpose: it brings main
        # current, and from phase-5 onward cwd is pinned to the plan's worktree,
        # so a cwd-relative root would aim ``git checkout`` at the worktree and
        # refuse with ``main is already used by worktree`` at exactly the moment
        # main is stale. ``main_checkout_root`` is pure git-common-dir resolution
        # — deliberately NOT ``resolve_main_anchored_path``, which honours the
        # ``PLAN_BASE_DIR`` override, and an override directory is not a git
        # checkout. It raises when git cannot resolve the common dir; that maps
        # onto the existing not-a-git-repo error so the error set stays closed.
        try:
            return main_checkout_root(), None
        except RuntimeError as exc:
            return None, {
                **envelope,
                'status': 'error',
                'error_type': 'project_dir_not_a_git_repo',
                'message': f'cannot resolve the main checkout: {exc}',
            }

    elif project_dir_arg:
        return Path(project_dir_arg), None

    else:
        return None, {
            **envelope,
            'status': 'error',
            'error_type': 'missing_required_arg',
            'message': 'one of --plan-id or --project-dir is required',
        }


def _verify_git_repo(path: Path) -> str | None:
    """Return an error message if ``path`` is not a git working tree root."""
    rc, _out, err = run_git(['-C', str(path), 'rev-parse', '--show-toplevel'])
    if rc != 0:
        return f'path is not a git working tree: {err or "rev-parse failed"}'
    return None


def _pause(attempt: int) -> None:
    """Wait before the next attempt; longer after each one, and not in step with a second caller."""
    time.sleep(PAUSE_SECONDS * attempt + random.uniform(0, PAUSE_SECONDS))


def _met_other_git_process(stderr: str) -> bool:
    """Whether a git failure message says another git process held what this one needed."""
    lowered = stderr.lower()
    if _LOCK_FILE_MESSAGE.search(lowered):
        return True
    return any(marker in lowered for marker in _OTHER_GIT_PROCESS_MARKERS)


def _names_uncommitted_changes(stderr: str) -> bool:
    """Whether a failure message says the tree holds uncommitted changes."""
    lowered = stderr.lower()
    return any(marker in lowered for marker in _UNCOMMITTED_CHANGES_MARKERS)


def _head(project_path: Path) -> str:
    rc, out, _err = run_git(['-C', str(project_path), 'rev-parse', 'HEAD'])
    return out.strip() if rc == 0 else ''


def _current_branch(project_path: Path) -> str | None:
    """Return the checked-out branch name, or ``None`` when HEAD is detached."""
    rc, out, _err = run_git(['-C', str(project_path), 'symbolic-ref', '-q', 'HEAD'])
    ref = out.strip() if rc == 0 else ''
    prefix = 'refs/heads/'
    return ref[len(prefix) :] if ref.startswith(prefix) else None


def _tree_mismatch_failure(base_branch: str) -> dict:
    """The failure for a head that is new while the tracked files are not."""
    return {
        'error_type': 'pull_failed',
        'message': f'git pull origin {base_branch} moved the head but the tracked files are not at the new head',
        'other_git_process': True,
        'tree_mismatch': True,
    }


def _tree_changed(project_path: Path) -> bool | None:
    """Whether a tracked file differs from HEAD, compared by content.

    Checks both the working tree and the index against HEAD with
    ``git -c diff.autoRefreshIndex=false diff --quiet HEAD --`` and its
    ``--cached`` form, so a staged-only edit counts and a file whose time stamp
    alone changed does not. Neither read refreshes the index (so neither takes
    its lock) and untracked files are ignored. Exit status 0 is unchanged, 1 is
    changed, and any other status is an error, answered as ``None`` rather than
    as a difference.
    """
    for scope in (('HEAD', '--'), ('--cached', 'HEAD', '--')):
        rc, _out, _err = run_git(
            ['-C', str(project_path), '-c', 'diff.autoRefreshIndex=false', 'diff', '--quiet', *scope]
        )
        if rc not in (0, 1):
            return None
        if rc == 1:
            return True
    return False


def _checkout_and_pull(project_path: Path, base_branch: str, changed_at_start: bool) -> dict:
    """Run one checkout when needed and one pull; return ``{}`` on success, else the failure fields.

    ``git checkout {base_branch}`` runs only when another branch, or none, is checked
    out. The current branch is read again before each attempt, because the other call may
    have switched it in the meantime.

    After a successful pull the tracked files are compared with the new head by content.
    When the tree did not differ before the first attempt (``changed_at_start`` false) and
    they differ now, the other call's checkout has written the old tree back beside this
    pull's fast-forward: that is another git process in the way, with a message that says
    the head is new and the files are not. The verb changes nothing to put it right.

    The failure carries ``other_git_process``: true when the message names a lock or a
    ref another git process changed, when HEAD moved under a failing pull, when the pull
    names uncommitted changes in a tree that was clean before the first attempt, or when
    a successful pull leaves tracked files differing from the new head — those are the
    files of the other process's own pull. Only that case is worth another attempt.
    Changes the tree held at the start and every other failure are final.

    A message that names uncommitted changes is read as that before it is searched for
    the marks of another git process: it lists the changed files, and a file name such
    as ``uv.lock`` is no lock. Only git's own sentence for a lock file it could not take
    is read first, because that sentence holds the path of the checkout, which can hold
    any word.
    """
    if _current_branch(project_path) != base_branch:
        rc, _out, err = run_git(['-C', str(project_path), 'checkout', base_branch])
        if rc != 0:
            err_lower = err.lower()
            if _LOCK_FILE_MESSAGE.search(err_lower):
                return {
                    'error_type': 'pull_failed',
                    'message': f'git checkout {base_branch} failed: {err.strip()}',
                    'other_git_process': True,
                }
            if 'conflict' in err_lower or 'overwrit' in err_lower or 'uncommitted' in err_lower:
                return {
                    'error_type': 'merge_conflict',
                    'message': f'checkout failed due to uncommitted changes: {err.strip()}',
                    'other_git_process': False,
                }
            return {
                'error_type': 'pull_failed',
                'message': f'git checkout {base_branch} failed: {err.strip()}',
                'other_git_process': _met_other_git_process(err),
            }

    # Invariant §5.2.3 — explicit pull origin {base_branch}.
    head_before = _head(project_path)
    rc, _pull_out, pull_err = run_git(['-C', str(project_path), 'pull', 'origin', base_branch])
    if rc != 0:
        head_moved = _head(project_path) != head_before
        if _LOCK_FILE_MESSAGE.search(pull_err.lower()):
            other_git_process = True
        elif _names_uncommitted_changes(pull_err):
            other_git_process = head_moved or not changed_at_start
        else:
            other_git_process = head_moved or _met_other_git_process(pull_err)
        return {
            'error_type': 'pull_failed',
            'message': f'git pull origin {base_branch} failed: {pull_err.strip() or "non-zero exit"}',
            'other_git_process': other_git_process,
        }
    if not changed_at_start:
        tree_changed = _tree_changed(project_path)
        if tree_changed is None:
            return {
                'error_type': 'pull_failed',
                'message': f'git diff HEAD failed after pulling origin {base_branch}',
                'other_git_process': False,
            }
        if tree_changed:
            return _tree_mismatch_failure(base_branch)
    return {}


# ---------------------------------------------------------------------------
# Public command handler
# ---------------------------------------------------------------------------


def cmd_switch_and_pull(args) -> dict:
    """Handle switch-and-pull subcommand.

    1. Verify the base branch exists on the remote (ls-remote guard).
    2. Capture ``pre_sha`` (HEAD before checkout).
    3. ``git checkout {base_branch}`` only when another branch, or none, is checked out.
    4. ``git pull origin {base_branch}`` (explicit form — Drift 1 resolution).
    5. Capture ``post_sha`` and compute ``commits_pulled``.

    Steps 3 and 4 run as a pair up to ``MAX_ATTEMPTS`` times when another git process
    on the same checkout was in the way — including a successful pull after which the
    tracked files no longer match the new head in a tree that was clean before the first
    attempt; the error then carries ``attempts`` and a message that says the head is new
    and the files are not. Uncommitted changes the tree held before the first attempt and
    a missing base branch are reported at once.
    """
    plan_id: str | None = getattr(args, 'plan_id', None)
    project_dir_arg: str | None = getattr(args, 'project_dir', None)
    base_branch: str = args.base

    project_path, error = _resolve_project_dir(args)
    if error is not None:
        return error

    assert project_path is not None  # narrowing

    envelope: dict = {'operation': 'switch-and-pull'}
    if plan_id:
        envelope['plan_id'] = plan_id
    if project_dir_arg:
        envelope['project_dir'] = project_dir_arg
    envelope['base_branch'] = base_branch

    # Verify path is a git working tree when --project-dir.
    if project_dir_arg:
        err_msg = _verify_git_repo(project_path)
        if err_msg:
            return {
                **envelope,
                'status': 'error',
                'error_type': 'project_dir_not_a_git_repo',
                'message': err_msg,
            }

    # Invariant §5.2.1 — verify base branch exists on remote.
    rc, ls_out, _ls_err = run_git(['-C', str(project_path), 'ls-remote', '--heads', 'origin', base_branch])
    if rc != 0 or not ls_out.strip():
        return {
            **envelope,
            'status': 'error',
            'error_type': 'branch_not_found',
            'message': f'base branch not found on remote: origin/{base_branch}',
        }

    # Invariant §5.2.2 — capture pre_sha.
    rc, pre_sha_out, _err = run_git(['-C', str(project_path), 'rev-parse', 'HEAD'])
    if rc != 0:
        return {
            **envelope,
            'status': 'error',
            'error_type': 'pull_failed',
            'message': f'git rev-parse HEAD failed: {_err.strip()}',
        }
    pre_sha = pre_sha_out.strip()

    # Checkout and pull, repeated as a pair while another git process is in the way. The
    # state of the tree is read once, before the first attempt, by content: changes it
    # holds now are the caller's own, and changes a later pull leaves in a clean tree are
    # not.
    changed_at_start = _tree_changed(project_path)
    if changed_at_start is None:
        return {
            **envelope,
            'status': 'error',
            'error_type': 'pull_failed',
            'message': 'git diff HEAD failed while checking the working tree',
        }
    failure: dict = {}
    confirmed_mismatch_message: str | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        failure = _checkout_and_pull(project_path, base_branch, changed_at_start)
        if not failure:
            break
        if failure.pop('tree_mismatch', False):
            confirmed_mismatch_message = failure.get('message')
        if not failure.pop('other_git_process') or attempt == MAX_ATTEMPTS:
            failure.setdefault('attempts', attempt)
            if confirmed_mismatch_message and failure.get('error_type') == 'pull_failed':
                failure['message'] = confirmed_mismatch_message
            break
        _pause(attempt)
    if failure:
        if failure['attempts'] == 1:
            del failure['attempts']
        return {**envelope, 'status': 'error', 'pre_sha': pre_sha, **failure}

    # Capture post_sha.
    rc, post_sha_out, _err = run_git(['-C', str(project_path), 'rev-parse', 'HEAD'])
    post_sha = post_sha_out.strip() if rc == 0 else ''

    # Invariant §5.2.4 — compute commits_pulled.
    commits_pulled = 0
    if pre_sha and post_sha:
        rc_count, count_out, _err = run_git(['-C', str(project_path), 'rev-list', '--count', f'{pre_sha}..HEAD'])
        if rc_count == 0 and count_out.strip().isdigit():
            commits_pulled = int(count_out.strip())

    payload = {
        **envelope,
        'status': 'success',
        'pre_sha': pre_sha,
        'post_sha': post_sha,
        'commits_pulled': commits_pulled,
    }
    return payload
