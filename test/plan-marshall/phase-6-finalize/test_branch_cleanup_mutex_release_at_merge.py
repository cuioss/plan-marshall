#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The branch-cleanup post-merge CI wait runs AFTER the merge mutex is released.

The mutex guards the merge-to-main critical section, which ends at the merge. A hold
that spans the post-merge CI wait blocks every other plan's merge for the length of
that wait. These checks pin the documented contract:

* the release dispatch precedes the post-merge ``checks wait`` dispatch in
  § "Wait for Merge CI";
* a release failure is reported and the wait still runs, never re-acquiring the lock;
* the hold bound's meaning ends at the merge, and the waiting second plan observes
  the mutex free while the wait runs;
* a wait that passes, fails or times out never re-acquires the mutex.
"""

from __future__ import annotations

import re

from conftest import get_skill_dir

_BRANCH_CLEANUP = get_skill_dir('plan-marshall', 'phase-6-finalize') / 'standards' / 'branch-cleanup.md'

_HEADING = re.compile(r'^(#{1,6})\s+(.*)$')
_EXECUTOR_MARKER = 'execute-script.py'


def _text() -> str:
    return str(_BRANCH_CLEANUP.read_text(encoding='utf-8'))


def _section(text: str, title: str) -> str:
    """The body of the first heading starting with ``title``, fenced lines kept."""
    body: list[str] = []
    level = 0
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            in_fence = not in_fence
        heading = None if in_fence else _HEADING.match(line)
        if level == 0:
            if heading and heading.group(2).startswith(title):
                level = len(heading.group(1))
            continue
        if heading and len(heading.group(1)) <= level:
            break
        body.append(line)
    return '\n'.join(body)


def _executed_blocks(text: str) -> list[str]:
    return [block for block in text.split('```')[1::2] if _EXECUTOR_MARKER in block]


def _release_wait_order_defects(text: str) -> list[str]:
    """Every way the § Wait for Merge CI section fails to release before it waits."""
    wait_section = _section(text, 'Wait for Merge CI')
    if not wait_section.strip():
        return ['Wait for Merge CI section not found']
    blocks = _executed_blocks(wait_section)
    release_blocks = [block for block in blocks if 'manage-locks:merge_lock release' in block]
    wait_blocks = [block for block in blocks if 'checks wait' in block]
    defects: list[str] = []
    if not release_blocks:
        defects.append('issues no merge_lock release')
    if not wait_blocks:
        defects.append('issues no post-merge checks wait')
    if release_blocks and wait_blocks and wait_section.find(release_blocks[0]) > wait_section.find(wait_blocks[0]):
        defects.append('releases the merge mutex after the post-merge CI wait')
    if not release_blocks or 'before the post-merge ci wait' not in wait_section.lower():
        defects.append('does not state the release precedes the wait')
    if 'still runs' not in wait_section or 'not re-acquired' not in wait_section:
        defects.append('does not state a release failure is reported while the wait still runs')
    return defects


_PRE_FIX_WAIT_DOC = """\
### Wait for Merge CI

**Only if PR was just merged** (state was open). Pass `--adaptive`:

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} checks wait \\
    --pr-number {pr_number} --adaptive
```
"""


def test_release_before_wait_detector_fires_on_the_pre_fix_order():
    """Matched negative control: a wait with no prior release is reported."""
    defects = _release_wait_order_defects(_PRE_FIX_WAIT_DOC)

    assert 'issues no merge_lock release' in defects
    assert not _release_wait_order_defects(_text())


def test_release_precedes_the_post_merge_ci_wait():
    """The release dispatch appears before the post-merge wait in § Wait for Merge CI."""
    wait_section = _section(_text(), 'Wait for Merge CI')
    blocks = _executed_blocks(wait_section)
    release = next(block for block in blocks if 'manage-locks:merge_lock release' in block)
    wait = next(block for block in blocks if 'checks wait' in block)

    assert 'merge_lock release' in release
    assert wait_section.find(release) < wait_section.find(wait)
    assert _release_wait_order_defects(_text()) == []


def test_release_failure_is_reported_and_the_wait_still_runs():
    """A release failure is a WARNING, the wait still runs, and the mutex is not re-acquired."""
    wait_section = _section(_text(), 'Wait for Merge CI')

    assert 'merge_lock release failed' in wait_section
    assert 'still runs' in wait_section
    assert 'not re-acquired' in wait_section


def test_a_wait_that_passes_fails_or_times_out_never_reacquires_the_mutex():
    """All three wait outcomes leave the mutex released; the existing warning/loop-back path applies."""
    wait_section = _section(_text(), 'Wait for Merge CI')

    assert 'Neither a wait that passes, a wait that fails, nor a wait that times out' in wait_section
    assert 're-acquires the mutex' in wait_section
    assert 'CI fails or the wait times out' in wait_section
    assert 'never re-acquired' in wait_section


def test_the_hold_bound_ends_at_the_merge_not_the_post_merge_ci_wait():
    """The hold-scope and hold-budget descriptions state that a hold ends at the merge."""
    text = _text()
    hold_window_line = next(line for line in text.splitlines() if 'Hold-scope mode for the widened merge mutex' in line)
    hold_budget_line = next(line for line in text.splitlines() if 'maximum wall-clock the widened merge mutex' in line)
    invariant = _section(text, 'Merge-Mutex Hold Window (widened)')

    assert 'a hold ends at the merge' in hold_window_line
    assert 'post-merge CI wait' in hold_window_line
    assert 'a hold ends at the merge' in hold_budget_line
    assert 'A hold ends at the merge' in invariant
    assert 'post-merge CI wait is never part of the bounded hold' in invariant
    assert 'merge-CI-wait' not in text


def test_the_waiting_second_plan_observes_the_mutex_free_while_the_wait_runs():
    """The documented mutex state for a queued second plan is free, not held by this plan."""
    text = _text()
    invariant = _section(text, 'Merge-Mutex Hold Window (widened)')
    wait_section = _section(text, 'Wait for Merge CI')

    assert 'a waiting second plan observes the mutex free while it runs' in invariant
    assert 'waiting second plan observes the mutex free' in wait_section
    assert 'merge_lock check' in wait_section
    assert "next plan's `acquire` is admitted" in wait_section


def test_the_post_merge_release_is_guarded_to_a_path_that_holds_the_lock():
    """A ``state == merged`` re-entry never acquired the lock, so it must issue no release."""
    wait_section = _section(_text(), 'Wait for Merge CI')
    release = next(block for block in _executed_blocks(wait_section) if 'manage-locks:merge_lock release' in block)

    assert 'only if this run holds it' in wait_section
    assert wait_section.find('only if this run holds it') < wait_section.find(release)
    assert 'must NOT call `merge_lock release`' in wait_section
    assert 'state == merged' in wait_section
    assert 'merge_lock dequeue' in wait_section


def test_the_terminal_release_is_an_idempotent_reassertion_not_after_switch_and_pull():
    """The terminal section no longer claims the release waits for switch-and-pull."""
    text = _text()
    terminal = _section(text, 'Release the cross-plan merge-lock (both paths)')

    assert 'released as soon as the merge landed' in terminal
    assert 'BEFORE the post-merge CI wait' in terminal
    assert 'AFTER `switch-and-pull`' not in text
