# SPDX-License-Identifier: FSL-1.1-ALv2
"""``switch-and-pull`` finishes beside another git process on the same checkout.

Two plans that finish together both bring the main checkout to its base branch.
git serialises nothing between the two, so the checkout or the pull of one call
meets the lock of the other. The verb repeats the two commands a bounded number
of times for exactly that case, and reports uncommitted changes and a missing
base branch at once.
"""

from __future__ import annotations

import os
import subprocess
import threading
from argparse import Namespace
from pathlib import Path

import pytest

from conftest import load_script_module

_mod = load_script_module(
    'plan-marshall', 'workflow-integration-git', '_cmd_switch_and_pull.py', '_cmd_switch_and_pull_concurrent'
)

#: Rounds of two calls started together. One round collides in about half of the runs
#: without the repeat, so this many rounds leave no realistic chance of a lucky pass.
_ROUNDS = 12

#: Files per commit and commits the checkout is behind: enough work for the two
#: calls to overlap.
_FILES = 150
_COMMITS_BEHIND = 4

_LOCK_MESSAGE = (
    "fatal: Unable to create '/repo/.git/index.lock': File exists.\n\n"
    'Another git process seems to be running in this repository'
)


def _git(cwd: Path, *argv: str) -> str:
    completed = subprocess.run(['git', *argv], cwd=cwd, capture_output=True, text=True, timeout=60, check=True)
    return completed.stdout.strip()


def _write_commit(repo: Path, label: str) -> str:
    for index in range(_FILES):
        (repo / f'file-{index}.txt').write_text(f'{label} {index}\n' * 20, encoding='utf-8')
    _git(repo, 'add', '.')
    _git(repo, 'commit', '-q', '-m', label)
    return _git(repo, 'rev-parse', 'HEAD')


@pytest.fixture
def checkout(tmp_path: Path) -> tuple[Path, str, str]:
    """A checkout several commits behind its remote: ``(path, old_head, remote_head)``."""
    origin = tmp_path / 'origin.git'
    _git(tmp_path, 'init', '-q', '--bare', '-b', 'main', str(origin))
    seed = tmp_path / 'seed'
    _git(tmp_path, 'clone', '-q', str(origin), str(seed))
    for key, value in (('user.email', 't@t.test'), ('user.name', 'Test'), ('commit.gpgsign', 'false')):
        _git(seed, 'config', key, value)
    _git(seed, 'checkout', '-q', '-b', 'main')
    old_head = _write_commit(seed, 'base')
    _git(seed, 'push', '-q', 'origin', 'main')
    work = tmp_path / 'work'
    _git(tmp_path, 'clone', '-q', str(origin), str(work))
    remote_head = old_head
    for number in range(_COMMITS_BEHIND):
        remote_head = _write_commit(seed, f'ahead {number}')
    _git(seed, 'push', '-q', 'origin', 'main')
    return work, old_head, remote_head


def _call(project_dir: Path, base: str = 'main') -> dict:
    result = _mod.cmd_switch_and_pull(Namespace(plan_id=None, project_dir=str(project_dir), base=base))
    assert isinstance(result, dict)
    return result


def _two_calls_together(work: Path) -> list[dict]:
    """Start two calls at the same moment on ``work`` and return both results."""
    barrier = threading.Barrier(2)
    results: list[dict] = []

    def _run() -> None:
        barrier.wait(timeout=30)
        results.append(_call(work))

    threads = [threading.Thread(target=_run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=300)
    return results


@pytest.mark.parametrize('pull_mode', ['rebase', 'merge', 'not-configured'])
def test_two_calls_started_together_on_one_checkout_both_succeed(checkout, monkeypatch, pull_mode):
    """In every round both calls succeed and the checkout ends at the remote head.

    The variable is how git is told to reconcile a pull: each mode words the collision of
    two pulls differently, and a git without any setting refuses a pull it reads as divergent.
    """
    work, old_head, remote_head = checkout
    for key, value in (('user.email', 't@t.test'), ('user.name', 'Test'), ('commit.gpgsign', 'false')):
        _git(work, 'config', key, value)
    if pull_mode == 'not-configured':
        monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
        monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    else:
        _git(work, 'config', 'pull.rebase', 'true' if pull_mode == 'rebase' else 'false')
    failures: list[str] = []

    for round_number in range(_ROUNDS):
        _git(work, 'reset', '-q', '--hard', old_head)
        _git(work, 'update-ref', 'refs/remotes/origin/main', old_head)

        results = _two_calls_together(work)

        assert len(results) == 2
        failures.extend(
            f'round {round_number}: {result.get("error_type")}: {result.get("message")}'
            for result in results
            if result.get('status') != 'success'
        )
        if not failures:
            assert _git(work, 'rev-parse', 'HEAD') == remote_head
            assert _git(work, 'status', '--porcelain') == ''

    assert failures == [], '\n'.join(failures)


def test_one_call_alone_succeeds_and_counts_the_pulled_commits(checkout):
    """Matched control: the same checkout with one call only is brought to the remote head."""
    work, _old_head, remote_head = checkout

    result = _call(work)

    assert result['status'] == 'success', result
    assert result['post_sha'] == remote_head
    assert result['commits_pulled'] == _COMMITS_BEHIND


# ---------------------------------------------------------------------------
# The repeat is bounded, and it is for another git process only
# ---------------------------------------------------------------------------


_GIT_OPTION_WITH_VALUE = frozenset(['-C', '-c', '--git-dir', '--work-tree'])


def _git_verb(argv: list[str]) -> str:
    """The git subcommand of ``argv``, skipping global options and their values."""
    skip = False
    for token in argv:
        if skip:
            skip = False
            continue
        if token in _GIT_OPTION_WITH_VALUE:
            skip = True
            continue
        if token.startswith('-'):
            continue
        return token
    return ''


class _GitSpy:
    """Stand-in for ``run_git``: answers ``checkout`` and ``pull`` from scripts, counts both."""

    def __init__(self, checkout_answers: list[tuple[int, str, str]], pull_answers: list[tuple[int, str, str]]):
        self._answers = {'checkout': list(checkout_answers), 'pull': list(pull_answers)}
        self.counts = {'checkout': 0, 'pull': 0}
        #: Whether the tree holds uncommitted changes when the call starts.
        self.tree_changed = False
        #: Branch answers given to successive ``symbolic-ref`` reads; the last repeats.
        self.branches: list[str | None] = ['refs/heads/feature/spy']
        #: How many times the current branch was read.
        self.branch_reads = 0

    def __call__(self, argv: list[str]) -> tuple[int, str, str]:
        verb = _git_verb(argv)
        if verb in {'diff', 'diff-index'}:
            return (1 if self.tree_changed else 0), '', ''
        if verb == 'symbolic-ref':
            self.branch_reads += 1
            branch = self.branches.pop(0) if len(self.branches) > 1 else self.branches[0]
            if branch is None:
                return 1, '', ''
            return 0, branch + '\n', ''
        if verb in self._answers:
            self.counts[verb] += 1
            answers = self._answers[verb]
            return answers.pop(0) if len(answers) > 1 else answers[0]
        if verb == 'ls-remote':
            return 0, 'abc\trefs/heads/main\n', ''
        if verb == 'rev-list':
            return 0, '0\n', ''
        return 0, 'a' * 40 + '\n', ''


@pytest.fixture
def no_pause(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Replace the wait between two attempts; returns the attempts it was asked to wait after."""
    waited: list[int] = []
    monkeypatch.setattr(_mod, '_pause', waited.append, raising=False)
    return waited


_OK = (0, '', '')


def _spied(monkeypatch: pytest.MonkeyPatch, checkout_answers, pull_answers) -> _GitSpy:
    spy = _GitSpy(checkout_answers, pull_answers)
    monkeypatch.setattr(_mod, 'run_git', spy)
    monkeypatch.setattr(_mod, '_verify_git_repo', lambda _path: None)
    return spy


def test_a_checkout_that_met_another_git_process_is_repeated(monkeypatch, no_pause):
    """One lock message, then the checkout goes through: the call succeeds."""
    spy = _spied(monkeypatch, [(128, '', _LOCK_MESSAGE), _OK], [_OK])

    result = _call(Path('/repo'))

    assert result['status'] == 'success', result
    assert spy.counts == {'checkout': 2, 'pull': 1}
    assert no_pause == [1]


def test_a_pull_that_met_another_git_process_is_repeated_from_the_checkout(monkeypatch, no_pause):
    """A lock message at the pull repeats both commands, so the pull starts from the base branch."""
    spy = _spied(monkeypatch, [_OK], [(1, '', _LOCK_MESSAGE), _OK])

    result = _call(Path('/repo'))

    assert result['status'] == 'success', result
    assert spy.counts == {'checkout': 2, 'pull': 2}


_UNSTAGED = 'error: cannot pull with rebase: You have unstaged changes.\nerror: Please commit or stash them.'


@pytest.mark.parametrize(
    ('changed_at_the_start', 'pulls', 'status'),
    [(False, 2, 'success'), (True, 1, 'error')],
    ids=['clean-at-the-start', 'changed-at-the-start'],
)
def test_a_pull_stopped_by_changes_is_repeated_only_when_the_tree_was_clean_at_the_start(
    monkeypatch, no_pause, changed_at_the_start, pulls, status
):
    """Changes that appear in a tree that was clean are the other git process writing its files.

    The only variable is the state of the tree before the first attempt.
    """
    spy = _spied(monkeypatch, [_OK], [(1, '', _UNSTAGED), _OK])
    spy.tree_changed = changed_at_the_start

    result = _call(Path('/repo'))

    assert result['status'] == status, result
    assert spy.counts['pull'] == pulls
    assert len(no_pause) == pulls - 1


def test_a_pull_whose_fetched_ref_another_git_process_replaced_is_repeated(monkeypatch, no_pause):
    """A pull that finds no ref to rebase onto met a second fetch; the diverged pull is its control."""
    message = 'There is no candidate for rebasing against among the refs that you just fetched.'
    spy = _spied(monkeypatch, [_OK], [(1, '', message), _OK])

    result = _call(Path('/repo'))

    assert result['status'] == 'success', result
    assert spy.counts == {'checkout': 2, 'pull': 2}


def test_a_failed_pull_that_leaves_files_changed_is_reported_once_not_as_a_rollback(monkeypatch, no_pause):
    """A failed pull is git's failure; only a successful pull is checked for a rollback."""
    state = {'pulls': 0}

    def _run_git(argv: list[str]) -> tuple[int, str, str]:
        verb = _git_verb(argv)
        if verb == 'symbolic-ref':
            return 0, 'refs/heads/main\n', ''
        if verb == 'ls-remote':
            return 0, 'abc\trefs/heads/main\n', ''
        if verb == 'rev-parse':
            return 0, 'a' * 40 + '\n', ''
        if verb == 'diff':
            return (1 if state['pulls'] else 0), '', ''
        if verb == 'pull':
            state['pulls'] += 1
            return 1, '', 'fatal: Not possible to fast-forward, aborting.'
        return 0, '', ''

    monkeypatch.setattr(_mod, 'run_git', _run_git)

    result = _call(Path('/repo'))

    assert result['status'] == 'error'
    assert result['error_type'] == 'pull_failed'
    assert 'Not possible to fast-forward' in result['message']
    assert 'attempts' not in result
    assert state['pulls'] == 1
    assert no_pause == []


def test_the_repeat_ends_at_its_limit_and_reports_the_last_message(monkeypatch, no_pause):
    """A lock that never goes away is reported after the bounded number of attempts."""
    spy = _spied(monkeypatch, [(128, '', _LOCK_MESSAGE)], [_OK])

    result = _call(Path('/repo'))

    limit = getattr(_mod, 'MAX_ATTEMPTS', None)
    assert result['status'] == 'error'
    assert result['error_type'] == 'pull_failed'
    assert limit is not None and 2 <= limit <= 10
    assert spy.counts == {'checkout': limit, 'pull': 0}
    assert result['attempts'] == limit
    assert 'index.lock' in result['message']
    assert len(no_pause) == limit - 1


@pytest.mark.parametrize(
    ('checkout_answer', 'pull_answer', 'error_type'),
    [
        (
            (
                1,
                '',
                'error: Your local changes to the following files would be overwritten by checkout:\n\tREADME.md',
            ),
            _OK,
            'merge_conflict',
        ),
        ((1, '', "error: pathspec 'main' did not match any file(s) known to git"), _OK, 'pull_failed'),
        (_OK, (1, '', 'fatal: Not possible to fast-forward, aborting.'), 'pull_failed'),
    ],
    ids=['uncommitted-changes', 'unknown-branch', 'diverged-pull'],
)
def test_a_failure_that_is_no_other_git_process_is_reported_at_once(
    monkeypatch, no_pause, checkout_answer, pull_answer, error_type
):
    """A failure whose message names no other git process is reported after one run, with no wait.

    Uncommitted changes are classified as ``merge_conflict`` from the checkout message; the
    other two keep ``pull_failed``.
    """
    spy = _spied(monkeypatch, [checkout_answer], [pull_answer])

    result = _call(Path('/repo'))

    assert result['status'] == 'error'
    assert result['error_type'] == error_type
    assert spy.counts['checkout'] == 1
    assert spy.counts['pull'] <= 1
    assert no_pause == []


def test_uncommitted_changes_on_a_real_checkout_are_reported_at_once_and_kept(checkout, monkeypatch):
    """A changed file the base branch would overwrite stops the call; the change stays."""
    work, _old_head, _remote_head = checkout
    _git(work, 'checkout', '-q', '-b', 'feature/x')
    _git(work, 'config', 'user.email', 't@t.test')
    _git(work, 'config', 'user.name', 'Test')
    (work / 'file-0.txt').write_text('on the branch\n', encoding='utf-8')
    _git(work, 'commit', '-q', '-am', 'branch change')
    (work / 'file-0.txt').write_text('not committed\n', encoding='utf-8')
    waited: list[int] = []
    monkeypatch.setattr(_mod, '_pause', waited.append, raising=False)

    result = _call(work)

    assert result['status'] == 'error'
    assert result['error_type'] == 'merge_conflict', result
    assert waited == []
    assert (work / 'file-0.txt').read_text(encoding='utf-8') == 'not committed\n'
    assert _git(work, 'rev-parse', '--abbrev-ref', 'HEAD') == 'feature/x'


@pytest.mark.parametrize(
    ('uncommitted', 'status'),
    [('not committed\n', 'error'), (None, 'success')],
    ids=['changed-file-the-pull-would-overwrite', 'clean-tree'],
)
def test_uncommitted_changes_that_stop_the_pull_are_reported_after_one_attempt_and_kept(
    checkout, monkeypatch, uncommitted, status
):
    """On the base branch no checkout runs, so a changed file stops the pull: one attempt, file kept.

    The only variable is the uncommitted change to a file the pull would overwrite.
    """
    work, old_head, _remote_head = checkout
    if uncommitted is not None:
        (work / 'file-0.txt').write_text(uncommitted, encoding='utf-8')
    waited: list[int] = []
    monkeypatch.setattr(_mod, '_pause', waited.append, raising=False)
    real_run_git = _mod.run_git
    verbs: list[str] = []

    def _counting(argv: list[str]) -> tuple[int, str, str]:
        verbs.append(_git_verb(argv))
        answer: tuple[int, str, str] = real_run_git(argv)
        return answer

    monkeypatch.setattr(_mod, 'run_git', _counting)

    result = _call(work)

    assert result['status'] == status, result
    assert (verbs.count('checkout'), verbs.count('pull')) == (0, 1), verbs
    assert waited == []
    assert 'attempts' not in result
    if uncommitted is not None:
        assert result['error_type'] == 'pull_failed', result
        assert (work / 'file-0.txt').read_text(encoding='utf-8') == uncommitted
        assert _git(work, 'rev-parse', 'HEAD') == old_head


# ---------------------------------------------------------------------------
# A changed file whose NAME reads like a lock is the caller's own change
# ---------------------------------------------------------------------------

#: A tracked file whose name ends like a git lock file. git prints the name in the message
#: that reports the caller's uncommitted change.
_LOCK_NAMED_FILE = 'uv.lock'


def _track_a_lock_named_file(work: Path) -> None:
    """Give ``work`` a tracked ``uv.lock`` at its head, and the remote a newer commit of it."""
    seed = work.parent / 'seed'
    (seed / _LOCK_NAMED_FILE).write_text('base\n', encoding='utf-8')
    _git(seed, 'add', _LOCK_NAMED_FILE)
    _git(seed, 'commit', '-q', '-m', 'lock-named file')
    _git(seed, 'push', '-q', 'origin', 'main')
    # A merging pull names the files it would overwrite; a rebasing one names none.
    _git(work, 'config', 'pull.rebase', 'false')
    _git(work, 'pull', '-q', 'origin', 'main')
    (seed / _LOCK_NAMED_FILE).write_text('ahead\n', encoding='utf-8')
    _git(seed, 'commit', '-q', '-am', 'lock-named file ahead')
    _git(seed, 'push', '-q', 'origin', 'main')


def _counted(monkeypatch: pytest.MonkeyPatch) -> tuple[list[str], list[int]]:
    """Count the git verbs of the real ``run_git`` and the waits: ``(verbs, waited)``."""
    waited: list[int] = []
    monkeypatch.setattr(_mod, '_pause', waited.append, raising=False)
    real_run_git = _mod.run_git
    verbs: list[str] = []

    def _counting(argv: list[str]) -> tuple[int, str, str]:
        verbs.append(_git_verb(argv))
        answer: tuple[int, str, str] = real_run_git(argv)
        return answer

    monkeypatch.setattr(_mod, 'run_git', _counting)
    return verbs, waited


def test_a_changed_lock_named_file_that_stops_the_pull_is_reported_after_one_attempt(checkout, monkeypatch):
    """git names ``uv.lock`` in its message; that is a file name and no lock of another process."""
    work, _old_head, _remote_head = checkout
    _track_a_lock_named_file(work)
    head = _git(work, 'rev-parse', 'HEAD')
    (work / _LOCK_NAMED_FILE).write_text('not committed\n', encoding='utf-8')
    verbs, waited = _counted(monkeypatch)

    result = _call(work)

    assert result['status'] == 'error', result
    assert result['error_type'] == 'pull_failed', result
    assert _LOCK_NAMED_FILE in result['message'], result
    assert (verbs.count('checkout'), verbs.count('pull')) == (0, 1), verbs
    assert waited == []
    assert 'attempts' not in result
    assert (work / _LOCK_NAMED_FILE).read_text(encoding='utf-8') == 'not committed\n'
    assert _git(work, 'rev-parse', 'HEAD') == head


def test_a_changed_lock_named_file_that_stops_the_checkout_is_reported_after_one_attempt(checkout, monkeypatch):
    """The checkout names ``uv.lock`` as the changed file: uncommitted changes, one attempt."""
    work, _old_head, _remote_head = checkout
    _track_a_lock_named_file(work)
    _git(work, 'checkout', '-q', '-b', 'feature/x')
    _git(work, 'config', 'user.email', 't@t.test')
    _git(work, 'config', 'user.name', 'Test')
    (work / _LOCK_NAMED_FILE).write_text('on the branch\n', encoding='utf-8')
    _git(work, 'commit', '-q', '-am', 'branch change')
    (work / _LOCK_NAMED_FILE).write_text('not committed\n', encoding='utf-8')
    verbs, waited = _counted(monkeypatch)

    result = _call(work)

    assert result['status'] == 'error', result
    assert result['error_type'] == 'merge_conflict', result
    assert _LOCK_NAMED_FILE in result['message'], result
    assert (verbs.count('checkout'), verbs.count('pull')) == (1, 0), verbs
    assert waited == []
    assert 'attempts' not in result
    assert (work / _LOCK_NAMED_FILE).read_text(encoding='utf-8') == 'not committed\n'
    assert _git(work, 'rev-parse', '--abbrev-ref', 'HEAD') == 'feature/x'


def test_a_real_index_lock_on_the_checkout_is_repeated_to_the_limit(checkout, monkeypatch):
    """Matched control: the lock file of another git process is still met with the bounded repeat."""
    work, old_head, _remote_head = checkout
    _track_a_lock_named_file(work)
    head = _git(work, 'rev-parse', 'HEAD')
    lock = work / '.git' / 'index.lock'
    lock.write_text('', encoding='utf-8')
    verbs, waited = _counted(monkeypatch)

    result = _call(work)

    assert result['status'] == 'error', result
    assert result['error_type'] == 'pull_failed', result
    assert 'index.lock' in result['message'], result
    assert result['attempts'] == _mod.MAX_ATTEMPTS
    assert (verbs.count('checkout'), verbs.count('pull')) == (0, _mod.MAX_ATTEMPTS), verbs
    assert len(waited) == _mod.MAX_ATTEMPTS - 1
    assert head != old_head
    assert _git(work, 'rev-parse', 'HEAD') == head


def test_a_missing_base_branch_is_reported_at_once_and_nothing_is_checked_out(checkout, monkeypatch):
    """A base branch the remote does not have ends the call before any checkout."""
    work, old_head, _remote_head = checkout
    waited: list[int] = []
    monkeypatch.setattr(_mod, '_pause', waited.append, raising=False)

    result = _call(work, base='no-such-branch')

    assert result['status'] == 'error'
    assert result['error_type'] == 'branch_not_found'
    assert waited == []
    assert _git(work, 'rev-parse', 'HEAD') == old_head


# ---------------------------------------------------------------------------
# No checkout on the base branch, and the pull is verified against the head
# ---------------------------------------------------------------------------


def test_on_the_base_branch_no_checkout_runs(checkout, monkeypatch):
    """The base branch is already checked out, so the call only pulls."""
    work, _old_head, remote_head = checkout
    verbs, _waited = _counted(monkeypatch)

    result = _call(work)

    assert result['status'] == 'success', result
    assert verbs.count('checkout') == 0, verbs
    assert verbs.count('pull') == 1, verbs
    assert _git(work, 'rev-parse', 'HEAD') == remote_head


def test_from_another_branch_one_checkout_switches_to_the_base_branch(checkout, monkeypatch):
    """Matched control: another branch checked out needs the one checkout."""
    work, _old_head, remote_head = checkout
    _git(work, 'checkout', '-q', '-b', 'feature/x')
    verbs, _waited = _counted(monkeypatch)

    result = _call(work)

    assert result['status'] == 'success', result
    assert verbs.count('checkout') == 1, verbs
    assert verbs.count('pull') == 1, verbs
    assert _git(work, 'rev-parse', '--abbrev-ref', 'HEAD') == 'main'
    assert _git(work, 'rev-parse', 'HEAD') == remote_head


def test_from_a_detached_head_one_checkout_switches_to_the_base_branch(checkout, monkeypatch):
    """No branch checked out also needs the one checkout."""
    work, old_head, remote_head = checkout
    _git(work, 'checkout', '-q', '--detach', old_head)
    verbs, _waited = _counted(monkeypatch)

    result = _call(work)

    assert result['status'] == 'success', result
    assert verbs.count('checkout') == 1, verbs
    assert _git(work, 'rev-parse', '--abbrev-ref', 'HEAD') == 'main'
    assert _git(work, 'rev-parse', 'HEAD') == remote_head


def test_the_branch_is_read_again_before_each_attempt(monkeypatch, no_pause):
    """Another call may switch the branch between attempts, so it is read each time."""
    spy = _GitSpy([_OK], [(1, '', _LOCK_MESSAGE), _OK])
    spy.branches = ['refs/heads/feature/y', 'refs/heads/main']
    monkeypatch.setattr(_mod, 'run_git', spy)
    monkeypatch.setattr(_mod, '_verify_git_repo', lambda _path: None)

    result = _call(Path('/repo'))

    assert result['status'] == 'success', result
    assert spy.counts == {'checkout': 1, 'pull': 2}
    assert spy.branch_reads == 2


def test_a_full_branch_ref_still_matches_the_base_branch(monkeypatch, no_pause):
    """A full refs/heads/base ref is the base branch, not another branch."""
    spy = _GitSpy([_OK], [_OK])
    spy.branches = ['refs/heads/main']
    monkeypatch.setattr(_mod, 'run_git', spy)
    monkeypatch.setattr(_mod, '_verify_git_repo', lambda _path: None)

    result = _call(Path('/repo'))

    assert result['status'] == 'success', result
    assert spy.counts == {'checkout': 0, 'pull': 1}
    assert spy.branch_reads == 1


def _give_files_new_time_stamps(work: Path) -> None:
    """Give every file in ``work`` a newer time stamp without changing its content."""
    for path in sorted(work.iterdir()):
        if path.is_file():
            newer = path.stat().st_mtime + 60
            os.utime(path, (newer, newer))


@pytest.mark.parametrize(
    ('change', 'expected_changed'),
    [('time-stamp', False), ('content', True)],
    ids=['time-stamp-only', 'content-differs'],
)
def test_tree_changed_compares_by_content_not_time_stamp(checkout, change, expected_changed):
    """A file whose time stamp alone changed is no difference; a content change is."""
    work, _old_head, _remote_head = checkout
    if change == 'time-stamp':
        _give_files_new_time_stamps(work)
    else:
        (work / 'file-0.txt').write_text('changed content\n', encoding='utf-8')

    assert _mod._tree_changed(work) is expected_changed


def test_tree_changed_detects_a_staged_change_with_a_clean_work_tree(checkout):
    """A staged edit whose working file was restored still differs from HEAD."""
    work, _old_head, _remote_head = checkout
    original = (work / 'file-0.txt').read_text(encoding='utf-8')
    (work / 'file-0.txt').write_text('staged only\n', encoding='utf-8')
    _git(work, 'add', 'file-0.txt')
    (work / 'file-0.txt').write_text(original, encoding='utf-8')

    assert _mod._tree_changed(work) is True


def test_tree_changed_disables_index_refresh(monkeypatch):
    """The content comparison must not refresh the index or take its lock."""
    seen: list[list[str]] = []

    def _run_git(argv: list[str]) -> tuple[int, str, str]:
        seen.append(list(argv))
        return 0, '', ''

    monkeypatch.setattr(_mod, 'run_git', _run_git)

    assert _mod._tree_changed(Path('/repo')) is False
    assert any('diff.autoRefreshIndex=false' in argv for argv in seen), seen


def test_a_git_diff_error_is_reported_rather_than_read_as_a_change(monkeypatch, no_pause):
    """A diff error at the initial check is an error, not a caller-held change."""
    state = {'pulls': 0}

    def _run_git(argv: list[str]) -> tuple[int, str, str]:
        verb = _git_verb(argv)
        if verb == 'symbolic-ref':
            return 0, 'refs/heads/main\n', ''
        if verb == 'ls-remote':
            return 0, 'abc\trefs/heads/main\n', ''
        if verb == 'rev-parse':
            return 0, 'a' * 40 + '\n', ''
        if verb == 'diff':
            return 2, '', 'fatal: bad revision HEAD'
        if verb == 'pull':
            state['pulls'] += 1
            return 0, '', ''
        return 0, '', ''

    monkeypatch.setattr(_mod, 'run_git', _run_git)

    result = _call(Path('/repo'))

    assert result['status'] == 'error', result
    assert result['error_type'] == 'pull_failed', result
    assert 'diff' in result['message'].lower(), result['message']
    assert state['pulls'] == 0
    assert no_pause == []


def test_a_confirmed_mismatch_is_retained_when_a_later_pull_fails(monkeypatch, no_pause):
    """A later failed retry keeps the confirmed head/files mismatch as the diagnosis."""
    state = {'pulls': 0}

    def _run_git(argv: list[str]) -> tuple[int, str, str]:
        verb = _git_verb(argv)
        if verb == 'symbolic-ref':
            return 0, 'refs/heads/main\n', ''
        if verb == 'ls-remote':
            return 0, 'abc\trefs/heads/main\n', ''
        if verb == 'rev-parse':
            return 0, 'a' * 40 + '\n', ''
        if verb == 'diff':
            return (1 if state['pulls'] else 0), '', ''
        if verb == 'pull':
            state['pulls'] += 1
            if state['pulls'] == 1:
                return 0, '', ''
            return 1, '', 'error: cannot pull with rebase: Your index contains uncommitted changes.'
        return 0, '', ''

    monkeypatch.setattr(_mod, 'run_git', _run_git)

    result = _call(Path('/repo'))

    assert result['status'] == 'error', result
    assert result['error_type'] == 'pull_failed', result
    assert result['attempts'] == _mod.MAX_ATTEMPTS, result
    assert 'moved the head' in result['message'], result['message']
    assert 'tracked files' in result['message'], result['message']
    assert len(no_pause) == _mod.MAX_ATTEMPTS - 1


def test_a_tree_with_only_new_time_stamps_is_pulled_as_clean(checkout, monkeypatch):
    """New time stamps with unchanged content do not make the tree dirty."""
    work, _old_head, remote_head = checkout
    _give_files_new_time_stamps(work)
    verbs, waited = _counted(monkeypatch)

    result = _call(work)

    assert result['status'] == 'success', result
    assert verbs.count('checkout') == 0, verbs
    assert verbs.count('pull') == 1, verbs
    assert _git(work, 'rev-parse', 'HEAD') == remote_head
    assert waited == []


def _attach_rollback_stand_in(
    monkeypatch: pytest.MonkeyPatch,
    work: Path,
    old_head: str,
    *,
    restore_at_pull: int | None = None,
) -> dict:
    """Put the old content back and stage it after each successful pull.

    A stand-in for the second call: after a successful ``pull`` the old tree is
    checked out and staged, the state two simultaneous calls leave behind. With
    ``restore_at_pull`` the tree is put back to the head from that pull onward,
    as when the other call has settled again.
    """
    real_run_git = _mod.run_git
    state = {'pull_successes': 0, 'pull_attempts': 0}

    def _stand_in(argv: list[str]) -> tuple[int, str, str]:
        if _git_verb(argv) == 'pull':
            state['pull_attempts'] += 1
            if restore_at_pull is not None and state['pull_attempts'] >= restore_at_pull:
                _git(work, 'checkout', 'HEAD', '--', '.')
        answer: tuple[int, str, str] = real_run_git(argv)
        if _git_verb(argv) == 'pull' and answer[0] == 0:
            state['pull_successes'] += 1
            if restore_at_pull is None or state['pull_attempts'] < restore_at_pull:
                _git(work, 'checkout', old_head, '--', '.')
        return answer

    monkeypatch.setattr(_mod, 'run_git', _stand_in)
    return state


def test_old_content_put_back_and_staged_after_each_pull_fails_and_leaves_it(checkout, monkeypatch, no_pause):
    """The forced rollback ends in pull_failed after the limit and the staged files stay."""
    work, old_head, _remote_head = checkout
    _git(work, 'config', 'pull.rebase', 'false')
    state = _attach_rollback_stand_in(monkeypatch, work, old_head)

    result = _call(work)

    assert result['status'] == 'error', result
    assert result['error_type'] == 'pull_failed', result
    assert result['attempts'] == _mod.MAX_ATTEMPTS, result
    assert 'head' in result['message'].lower() and 'file' in result['message'].lower(), result['message']
    assert state['pull_successes'] == _mod.MAX_ATTEMPTS
    assert len(no_pause) == _mod.MAX_ATTEMPTS - 1
    assert _git(work, 'diff', '--cached', '--name-only') != ''
    old_content = subprocess.run(
        ['git', '-C', str(work), 'show', f'{old_head}:file-0.txt'], capture_output=True, text=True, check=True
    ).stdout
    assert (work / 'file-0.txt').read_text(encoding='utf-8') == old_content


def test_a_rollback_after_the_first_pull_that_is_right_again_at_the_next_attempt_succeeds(
    checkout, monkeypatch, no_pause
):
    """One rollback that the next attempt finds repaired does not fail the call."""
    work, old_head, remote_head = checkout
    _git(work, 'config', 'pull.rebase', 'false')
    state = _attach_rollback_stand_in(monkeypatch, work, old_head, restore_at_pull=2)

    result = _call(work)

    assert result['status'] == 'success', result
    assert result['post_sha'] == remote_head
    assert state['pull_successes'] == 2
    assert len(no_pause) == 1
    assert _git(work, 'status', '--porcelain') == ''


def test_a_rollback_in_a_tree_with_only_new_time_stamps_is_reported(checkout, monkeypatch, no_pause):
    """Time stamps alone are clean, yet the same rollback in that tree is still reported."""
    work, old_head, _remote_head = checkout
    _git(work, 'config', 'pull.rebase', 'false')
    _give_files_new_time_stamps(work)
    state = _attach_rollback_stand_in(monkeypatch, work, old_head)

    result = _call(work)

    assert result['status'] == 'error', result
    assert result['error_type'] == 'pull_failed', result
    assert result['attempts'] == _mod.MAX_ATTEMPTS, result
    assert state['pull_successes'] == _mod.MAX_ATTEMPTS
    assert len(no_pause) == _mod.MAX_ATTEMPTS - 1


def _small_checkout_behind_remote(tmp_path: Path) -> tuple[Path, str, str]:
    """A checkout on ``main`` with one untouched tracked file and one remote-ahead file."""
    origin = tmp_path / 'origin.git'
    _git(tmp_path, 'init', '-q', '--bare', '-b', 'main', str(origin))
    seed = tmp_path / 'seed'
    _git(tmp_path, 'clone', '-q', str(origin), str(seed))
    for key, value in (('user.email', 't@t.test'), ('user.name', 'Test'), ('commit.gpgsign', 'false')):
        _git(seed, 'config', key, value)
    _git(seed, 'checkout', '-q', '-b', 'main')
    (seed / 'keep.txt').write_text('base keep\n', encoding='utf-8')
    (seed / 'moving.txt').write_text('base moving\n', encoding='utf-8')
    _git(seed, 'add', '.')
    _git(seed, 'commit', '-q', '-m', 'base')
    old_head = _git(seed, 'rev-parse', 'HEAD')
    _git(seed, 'push', '-q', 'origin', 'main')
    work = tmp_path / 'work'
    _git(tmp_path, 'clone', '-q', str(origin), str(work))
    _git(work, 'config', 'pull.rebase', 'false')
    (seed / 'moving.txt').write_text('ahead moving\n', encoding='utf-8')
    _git(seed, 'commit', '-q', '-am', 'ahead')
    remote_head = _git(seed, 'rev-parse', 'HEAD')
    _git(seed, 'push', '-q', 'origin', 'main')
    return work, old_head, remote_head


@pytest.mark.parametrize('local_change', [True, False], ids=['local-change-kept', 'clean-tree'])
def test_a_tree_that_held_changes_before_the_call_is_pulled_without_touching_them(tmp_path, monkeypatch, local_change):
    """Changes the tree held at the start stay, and a pull that does not touch them succeeds."""
    work, _old_head, remote_head = _small_checkout_behind_remote(tmp_path)
    if local_change:
        (work / 'keep.txt').write_text('local change\n', encoding='utf-8')
    verbs, waited = _counted(monkeypatch)

    result = _call(work)

    assert result['status'] == 'success', result
    assert verbs.count('checkout') == 0, verbs
    assert verbs.count('pull') == 1, verbs
    assert _git(work, 'rev-parse', 'HEAD') == remote_head
    assert waited == []
    if local_change:
        assert (work / 'keep.txt').read_text(encoding='utf-8') == 'local change\n'
        assert (work / 'moving.txt').read_text(encoding='utf-8') == 'ahead moving\n'
    else:
        assert _git(work, 'status', '--porcelain') == ''
