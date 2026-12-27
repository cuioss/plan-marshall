#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A task close in this directory reads a repository of the test, not the live checkout.

The closing ``finalize-step`` binds its verdict to a digest of the checkout, and
the ``_finalize_step_ns`` builder takes the same digest beforehand. Both read the
tree the production resolver names. Taken from the checkout the suite runs in,
the two digests differ whenever anything edits that checkout between them, so a
close fails for a reason no test stated. Here both read a repository the test
owns.
"""

from pathlib import Path

from _manage_tasks_fixtures import _finalize_step_ns, add_basic_task, cmd_finalize_step
from file_ops import cwd_checkout_root

from conftest import add_skill_scripts_to_path

add_skill_scripts_to_path('plan-marshall', 'manage-tasks')

# Imported plainly: the handler under test reads this same module object.
import _task_artifacts as _artifacts  # noqa: E402


def _live_checkout() -> Path:
    """The checkout the suite itself runs in, as the production resolver names it."""
    return Path(cwd_checkout_root()).resolve()


def test_the_builder_and_the_close_take_no_digest_from_the_live_checkout(plan_context, monkeypatch):
    roots: list[Path] = []
    resolve = _artifacts._checkout_root

    def recording() -> Path:
        roots.append(resolve().resolve())
        return roots[-1]

    monkeypatch.setattr(_artifacts, '_checkout_root', recording)
    add_basic_task(plan_id='own-repository', title='Task', deliverable=1, steps=['src/a.py'])

    result = cmd_finalize_step(_finalize_step_ns(plan_id='own-repository', task=1, step=1, outcome='done'))

    assert result['status'] == 'success'
    assert roots, 'neither the builder nor the close took a digest'
    assert _live_checkout() not in roots


def test_an_edit_of_that_repository_after_the_verdict_is_refused_as_stale(plan_context):
    """The gate still reads the tree: only which tree it reads is the test's own."""
    root = _artifacts._checkout_root().resolve()
    assert root != _live_checkout(), 'refusing to write into the checkout the suite runs in'
    add_basic_task(plan_id='own-repository-edited', title='Task', deliverable=1, steps=['src/a.py'])
    close = _finalize_step_ns(plan_id='own-repository-edited', task=1, step=1, outcome='done')
    (root / 'written-after-the-verdict.txt').write_text('late\n', encoding='utf-8')

    result = cmd_finalize_step(close)

    assert result['status'] == 'error'
    assert result['error'] == 'reversal_verdict_stale'


def test_an_unedited_repository_closes_on_the_same_verdict(plan_context):
    """Matched control: the same early verdict, with nothing written after it."""
    add_basic_task(plan_id='own-repository-unedited', title='Task', deliverable=1, steps=['src/a.py'])
    close = _finalize_step_ns(plan_id='own-repository-unedited', task=1, step=1, outcome='done')

    result = cmd_finalize_step(close)

    assert result['status'] == 'success'
