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


class _GitSpy:
    """Stand-in for ``run_git``: answers ``checkout`` and ``pull`` from scripts, counts both."""

    def __init__(self, checkout_answers: list[tuple[int, str, str]], pull_answers: list[tuple[int, str, str]]):
        self._answers = {'checkout': list(checkout_answers), 'pull': list(pull_answers)}
        self.counts = {'checkout': 0, 'pull': 0}
        #: Whether the tree holds uncommitted changes when the call starts.
        self.tree_changed = False

    def __call__(self, argv: list[str]) -> tuple[int, str, str]:
        verb = argv[2]
        if verb == 'diff-index':
            return (1 if self.tree_changed else 0), '', ''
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
    """On the base branch the checkout passes, so a changed file stops the pull: one attempt, file kept.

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
        verbs.append(argv[2])
        answer: tuple[int, str, str] = real_run_git(argv)
        return answer

    monkeypatch.setattr(_mod, 'run_git', _counting)

    result = _call(work)

    assert result['status'] == status, result
    assert (verbs.count('checkout'), verbs.count('pull')) == (1, 1), verbs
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
        verbs.append(argv[2])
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
    assert (verbs.count('checkout'), verbs.count('pull')) == (1, 1), verbs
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
    assert (verbs.count('checkout'), verbs.count('pull')) == (_mod.MAX_ATTEMPTS, 0), verbs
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
