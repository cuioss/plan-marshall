#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Every stop of ``branch-cleanup`` records the step as ``failed`` and ends the finalize loop.

A stop is a path that ends the merge step with an error and without one of its
terminal records (``done``, ``loop_back``). ``branch-cleanup.md`` § "Mark Step
Complete" owns ONE stop branch — **Branch G** — whose ``mark-step-done`` call
records ``--outcome failed`` with the stop's one-line reason, and which states
that the finalize loop ends there: no later step of the manifest is dispatched,
so none archives a plan that is not merged. Every stop site in the document
points at that branch instead of restating the command.

The stop-site population is DERIVED from the document: every paragraph or list
item carrying one of the stop phrases is a site. The population is published
and asserted non-empty, so a reader that matched nothing can never read as a
clean pass, and the detector is pinned against a synthetic document whose stop
site names no branch.

The section reader is controlled the other way round too: the labelled branches
of the same section keep their own ``done`` / ``loop_back`` blocks, so a reader
that attributed every block to the stop branch would be reported.
"""

from __future__ import annotations

import re

from conftest import get_skill_dir

_BRANCH_CLEANUP = get_skill_dir('plan-marshall', 'phase-6-finalize') / 'standards' / 'branch-cleanup.md'

_STOP_BRANCH = 'Branch G'

#: The phrases that mark a stop site: the two bare forms a stop is written in,
#: plus the uniform pointer sentence every stop site carries.
_STOP_PHRASE = re.compile(r'log error and abort|stop and return the error|record the stop \(', re.IGNORECASE)

_MARK_STEP_SECTION = re.compile(r'^## Mark Step Complete$(.*?)(?=^## |\Z)', re.MULTILINE | re.DOTALL)
_STOP_BRANCH_SEGMENT = re.compile(r'^### Branch G — [^\n]*$(.*?)(?=^### |\Z)', re.MULTILINE | re.DOTALL)
_LABELLED_BRANCH = re.compile(r'^\*\*(Branch [A-Z]|F\d) — ', re.MULTILINE)
_BASH_BLOCK = re.compile(r'```bash\n(.*?)```', re.DOTALL)
_OUTCOME = re.compile(r'--outcome\s+([a-z_]+)')
_DISPLAY_DETAIL = re.compile(r'--display-detail\s+"([^"]+)"')
_LIST_ITEM = re.compile(r'^\s*(?:[-*]|\d+\.)\s')


def _doc() -> str:
    return _BRANCH_CLEANUP.read_text(encoding='utf-8')


def _mark_step_section(text: str) -> str:
    match = _MARK_STEP_SECTION.search(text)
    assert match, 'branch-cleanup.md carries no "## Mark Step Complete" section'
    return match.group(1)


def _stop_branch_segment(section: str) -> str:
    """The stop branch's own subsection, or ``''`` when the section has none."""
    match = _STOP_BRANCH_SEGMENT.search(section)
    return match.group(1) if match else ''


def _mark_step_blocks(text: str) -> list[str]:
    return [block for block in _BASH_BLOCK.findall(text) if 'mark-step-done' in block]


def _labelled_branch_outcomes(section: str) -> dict[str, list[str]]:
    """Map each bold-labelled branch to the outcomes of its ``mark-step-done`` blocks."""
    labels = list(_LABELLED_BRANCH.finditer(section))
    outcomes: dict[str, list[str]] = {}
    for index, label in enumerate(labels):
        end = labels[index + 1].start() if index + 1 < len(labels) else len(section)
        found = [
            match.group(1)
            for block in _mark_step_blocks(section[label.end() : end])
            if (match := _OUTCOME.search(block))
        ]
        if found:
            outcomes.setdefault(label.group(1), []).extend(found)
    return outcomes


def _units(text: str) -> list[str]:
    """Every paragraph or list item of ``text`` outside fenced code blocks.

    A unit ends at a blank line or a fence; a line opening a list item starts a
    new unit, and its indented continuation lines stay with it.
    """
    units: list[str] = []
    current: list[str] = []
    in_fence = False

    def flush() -> None:
        if current:
            units.append('\n'.join(current))
            current.clear()

    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            in_fence = not in_fence
            flush()
            continue
        if in_fence:
            continue
        if not line.strip():
            flush()
            continue
        if _LIST_ITEM.match(line):
            flush()
        current.append(line)
    flush()
    return units


def stop_sites(text: str) -> list[str]:
    """The paragraphs and list items that carry a stop phrase."""
    return [unit for unit in _units(text) if _STOP_PHRASE.search(unit)]


def stop_sites_without_branch(text: str) -> list[str]:
    """The stop sites that do not name the stop branch."""
    return [site for site in stop_sites(text) if _STOP_BRANCH not in site]


_SYNTHETIC_DOC = """\
## Execution

- `status: success` → continue.
- `status: error` → log error and abort.

Then STOP and return the error TOON verbatim.

- `status: rejected` → Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

```bash
echo "log error and abort inside a fence is not a site"
```

## Mark Step Complete

### Branch G — the step stopped

```bash
python3 x mark-step-done --step branch-cleanup --outcome failed --display-detail "{reason}"
```

### Structured facts recorded here

**Branch C — declined by user** (nothing ran).

```bash
python3 x mark-step-done --step branch-cleanup --outcome done --display-detail "declined by user"
```
"""


# --------------------------------------------------------------------------- #
# Reader and detector controls
# --------------------------------------------------------------------------- #


def test_the_stop_site_detector_reports_a_site_that_names_no_branch():
    """Matched negative control: two bare stops are reported, the pointing one is not."""
    sites = stop_sites(_SYNTHETIC_DOC)
    offenders = stop_sites_without_branch(_SYNTHETIC_DOC)

    assert len(sites) == 3, sites
    assert len(offenders) == 2, offenders
    assert all('inside a fence' not in site for site in sites)


def test_the_section_reader_keeps_the_stop_branch_apart_from_the_labelled_branches():
    """The stop segment ends at the next subsection and holds the failed block alone."""
    section = _mark_step_section(_SYNTHETIC_DOC)
    stop_blocks = _mark_step_blocks(_stop_branch_segment(section))

    assert len(stop_blocks) == 1, stop_blocks
    assert _OUTCOME.search(stop_blocks[0]).group(1) == 'failed'
    assert _labelled_branch_outcomes(section) == {'Branch C': ['done']}


# --------------------------------------------------------------------------- #
# The stop branch
# --------------------------------------------------------------------------- #


def test_the_stop_branch_records_the_step_as_failed_with_a_reason():
    segment = _stop_branch_segment(_mark_step_section(_doc()))
    blocks = _mark_step_blocks(segment)

    assert segment.strip(), f'§ "Mark Step Complete" carries no "### {_STOP_BRANCH} — …" subsection'
    assert len(blocks) == 1, f'expected one mark-step-done block in the stop branch, found {len(blocks)}'
    assert '--step branch-cleanup' in blocks[0]
    assert '--phase 6-finalize' in blocks[0]
    assert _OUTCOME.search(blocks[0]).group(1) == 'failed'
    detail = _DISPLAY_DETAIL.search(blocks[0])
    assert detail, 'the stop record passes no --display-detail'
    assert detail.group(1) not in {'failed', 'done', 'loop_back', 'skipped'}


def test_the_stop_branch_ends_the_finalize_loop():
    segment = ' '.join(_stop_branch_segment(_mark_step_section(_doc())).split())

    assert 'the finalize loop ends' in segment
    assert 'no later step of the manifest is dispatched' in segment
    assert 'archive' in segment
    assert 'retried on the next phase entry' in segment
    assert 'Merge-Mutex Hold Window' in segment


def test_the_other_branches_keep_their_own_records():
    """Control: the section's done / loop_back branches are not read as the stop branch."""
    outcomes = _labelled_branch_outcomes(_mark_step_section(_doc()))

    assert len(outcomes) >= 3, f'parsed labelled branches: {sorted(outcomes)}'
    assert outcomes.get('Branch C') == ['done']
    assert outcomes.get('F1') == ['loop_back']
    assert all('failed' not in found for found in outcomes.values()), outcomes


# --------------------------------------------------------------------------- #
# The stop-site population
# --------------------------------------------------------------------------- #


def test_every_stop_site_names_the_stop_branch():
    text = _doc()
    sites = stop_sites(text)

    assert len(sites) >= 3, f'parsed {len(sites)} stop site(s), so the assertion below would pass vacuously'
    assert stop_sites_without_branch(text) == []


# --------------------------------------------------------------------------- #
# The pull-request head refusal
# --------------------------------------------------------------------------- #


def test_the_pr_head_mismatch_refusal_is_a_named_stop():
    """``merge_pr_head_mismatch`` is described beside ``merge_candidate_sha`` and points at the stop branch."""
    describing = [
        unit for unit in _units(_doc()) if 'merge_pr_head_mismatch' in unit and '`merge_candidate_sha`' in unit
    ]

    assert describing, 'no paragraph names merge_pr_head_mismatch together with merge_candidate_sha'
    assert any(_STOP_BRANCH in unit for unit in describing)
