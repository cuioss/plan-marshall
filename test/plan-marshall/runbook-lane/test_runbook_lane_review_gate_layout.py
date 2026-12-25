#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``review-gate`` reads the ``actionable-findings-layout`` review body.

In that layout a group's name stands only in the ``alt`` text of a badge image and its
count follows a middle dot. The markup below is the reviewer's own, captured from the
review bodies of this repository's pull requests with the prose shortened and the ids
replaced; it is untrusted text and is used as data only.
"""

from __future__ import annotations

from collections import Counter
from typing import Any, cast

import pytest

from conftest import load_script_module

lane = load_script_module('plan-marshall', 'runbook-lane', 'runbook_lane.py', 'runbook_lane_review_layout_mod')

_ASSETS = 'https://storage.googleapis.com/coderabbit_public_assets/review-finding-badges-v1/compact-v1'
_LAYOUT_MARKER = '<!-- actionable-findings-layout:v1 -->'
_PREAMBLE = f'<!-- coderabbit-ai-generated:v1 -->\n{_LAYOUT_MARKER}\n\n## Review comments\n\n'
_REVIEW_INFO = (
    '\n<h6>\n<details>\n<summary>Review info</summary>\n<dl><dd>\n'
    '<details>\n<summary>Files selected for processing: 29</summary>\n* `a.py`\n</details>\n'
    '</dd></dl>\n</details>\n</h6>\n'
)
_ID_A, _ID_B, _ID_C = 'a' * 24, 'b' * 24, 'c' * 24


def _badge(name: str) -> str:
    slug = name.lower().replace(' ', '-')
    return (
        f'&nbsp;&nbsp;<sub><picture><source media="(prefers-color-scheme: dark)" srcset="{_ASSETS}/{slug}-dark.svg" />'
        f'<source media="(prefers-color-scheme: light)" srcset="{_ASSETS}/{slug}.svg" />'
        f'<img width="37" height="16" alt="{name}" src="{_ASSETS}/{slug}.svg" /></picture></sub>'
    )


def _group(name: str, count: str, *entries: str) -> str:
    return (
        f'<details>\n<summary>{_badge(name)} {count}</summary>\n\n<dl><dd>\n'
        + '\n'.join(entries)
        + '\n</dd></dl>\n</details>\n'
    )


def _architecture_row(claim: str = 'the guard coerces UNKNOWN') -> str:
    return (
        '<dl><dd>\n\n<!-- actionable-architecture-row:start -->\n<!-- severity:minor -->\n'
        f'<div>{claim}</div>\n<!-- actionable-architecture-row:end -->\n\n</dd></dl>\n'
    )


def _inline_entry(finding_id: str, *, context: bool = False) -> str:
    nested = (
        f'<details><summary>{_badge("Minor")} · Architecture context</summary>\n{_architecture_row()}</details>'
        if context
        else ''
    )
    return (
        f'<li><a href="https://app.coderabbit.ai/x#finding-{finding_id}">Read the guard</a>'
        f'<!-- actionable-inline:{"0" * 64} -->{nested}</li>'
    )


def _body_entry(finding_id: str) -> str:
    return (
        '<li><div><strong>Read the guard</strong></div>\n<div><code>src/a.py</code>, lines <code>1107</code></div>\n'
        f'<!-- cr-comment:v1:{finding_id} --></li>'
    )


def _uncounted_architecture_entry(name: str, claim: str = 'The guard coerces 2') -> str:
    return f'<details>\n<summary>{_badge(name)} · {claim}</summary>\n{_architecture_row()}</details>\n'


def _review_body(body: str) -> dict[str, Any]:
    return {'kind': 'review_body', 'id': 'review-1', 'thread_id': '', 'author': 'coderabbitai', 'body': body}


def _thread(finding_id: str, *, author: str = 'coderabbitai') -> dict[str, Any]:
    return {
        'kind': 'inline',
        'id': f'comment-{finding_id}',
        'thread_id': f'thread-{finding_id}',
        'author': author,
        'body': f'Read the guard.\n\n<!-- cr-comment:v1:{finding_id} -->',
        'path': 'src/a.py',
        'line': 3,
        'resolved': True,
    }


def _verdict(body: str, *threads: dict[str, Any], dispositions: tuple[str, ...] = ()) -> dict[str, Any]:
    comments = [_review_body(body), *threads]
    read = {'status': 'success', 'complete': True, 'comments': comments}
    rows, refused = lane._parse_dispositions(list(dispositions))
    return cast(dict[str, Any], lane._review_gate_verdict(7, read, rows, refused))


def _sections(verdict: dict[str, Any]) -> dict[str, int]:
    return dict(Counter(row['section'] for row in verdict.get('undisposed', [])))


# --- group names and count spellings -------------------------------------------------


@pytest.mark.parametrize(
    ('name', 'section'),
    [
        ('Outside diff', 'outside-diff'),
        ('Major', 'major'),
        ('Minor', 'minor'),
        ('Nitpick', 'nitpick'),
        ('Trivial', 'trivial'),
        ('Additional comments', 'additional'),
    ],
)
def test_a_badge_named_group_yields_its_declared_count_under_its_name(name: str, section: str) -> None:
    """The control changes the badge's name alone, to one no table knows."""
    body = _PREAMBLE + _group(name, '· 2', _body_entry(_ID_A), _body_entry(_ID_B)) + _REVIEW_INFO

    verdict = _verdict(body)

    assert verdict['review_body_findings_total'] == 2, verdict
    assert _sections(verdict) == {section: 2}
    assert _sections(_verdict(body.replace(f'alt="{name}"', 'alt="Blocker"'))) == {'unclassified': 2}
    assert verdict['merge_allowed'] is False
    assert verdict['reason'] == 'body_findings_undisposed'


@pytest.mark.parametrize('count', ['· 3', '(3)', ': 3', '· (3)'])
def test_every_count_spelling_after_a_badge_declares_the_count(count: str) -> None:
    """One entry is written out, so only the declared count can yield three."""
    verdict = _verdict(_PREAMBLE + _group('Major', count, _body_entry(_ID_A)))
    lower = _verdict(_PREAMBLE + _group('Major', count.replace('3', '2'), _body_entry(_ID_A)))

    assert _sections(verdict) == {'major': 3}, verdict
    assert _sections(lower) == {'major': 2}, lower


def test_a_group_holding_more_entries_than_it_declares_yields_its_entries() -> None:
    more = _verdict(_PREAMBLE + _group('Major', '· 1', _body_entry(_ID_A), _body_entry(_ID_B)))
    as_declared = _verdict(_PREAMBLE + _group('Major', '· 1', _body_entry(_ID_A)))

    assert more['review_body_findings_total'] == 2, more
    assert as_declared['review_body_findings_total'] == 1, as_declared


def test_several_groups_are_counted_each_under_its_own_name() -> None:
    major = _PREAMBLE + _group('Major', '· 2', _body_entry(_ID_A), _body_entry(_ID_B))

    assert _sections(_verdict(major + _group('Nitpick', '· 1', _body_entry(_ID_C)))) == {'major': 2, 'nitpick': 1}
    assert _sections(_verdict(major)) == {'major': 2}


def test_a_group_of_count_zero_adds_nothing_and_hides_nothing() -> None:
    empty = _group('Major', '· 0')

    alone = _verdict(_PREAMBLE + empty)
    beside = _verdict(_PREAMBLE + empty + _group('Minor', '· 1', _body_entry(_ID_A)))

    assert (alone['review_body_findings_total'], alone['merge_allowed']) == (0, True), alone
    assert _sections(beside) == {'minor': 1}, beside


def test_disposing_every_layout_finding_admits_the_merge() -> None:
    body = _PREAMBLE + _group('Outside diff', '· 1', _body_entry(_ID_A))

    disposed = _verdict(body, dispositions=('coderabbit outside-diff outside-diff-1 — abc1234',))

    assert (disposed['review_body_findings_total'], disposed['review_body_findings_handled']) == (1, 1), disposed
    assert disposed['reason'] == 'all_handled'
    assert _verdict(body)['reason'] == 'body_findings_undisposed'


# --- entries whose inline thread is counted -------------------------------------------


def test_an_entry_whose_thread_is_in_the_read_is_not_counted_twice() -> None:
    """The only variable is whether the second entry's thread is in the read."""
    body = _PREAMBLE + _group('Major', '· 2', _inline_entry(_ID_A), _inline_entry(_ID_B, context=True))

    covered = _verdict(body, _thread(_ID_A), _thread(_ID_B))
    one_missing = _verdict(body, _thread(_ID_A))

    assert (covered['review_body_findings_total'], covered['reason']) == (0, 'all_handled'), covered
    assert _sections(one_missing) == {'major': 1}, one_missing
    assert one_missing['merge_allowed'] is False


def test_a_marker_in_another_authors_thread_covers_no_entry() -> None:
    body = _PREAMBLE + _group('Major', '· 1', _inline_entry(_ID_A))

    assert _verdict(body, _thread(_ID_A))['review_body_findings_total'] == 0
    assert _verdict(body, _thread(_ID_A, author='octocat'))['review_body_findings_total'] == 1


# --- architecture findings -------------------------------------------------------------


def test_uncounted_architecture_entries_yield_one_finding_each() -> None:
    """A claim that ends in a number is an entry, not a count."""
    major, minor = _uncounted_architecture_entry('Major'), _uncounted_architecture_entry('Minor')
    heading = _PREAMBLE + '#### Architecture Findings\n\n<dl><dd>\n'

    assert _sections(_verdict(heading + major + minor + '</dd></dl>\n')) == {'major': 1, 'minor': 1}
    assert _sections(_verdict(heading + major + '</dd></dl>\n')) == {'major': 1}


def test_a_claim_that_opens_like_a_file_list_title_is_still_an_entry() -> None:
    """The control states the same words as the block's own title, with no badge before them."""
    entry = _uncounted_architecture_entry('Major', 'Commits are lost when the guard retries')
    file_list = '<details>\n<summary>Commits: 2</summary>\n* `abc1234`\n</details>\n'

    assert _sections(_verdict(_PREAMBLE + entry)) == {'major': 1}
    assert _verdict(_PREAMBLE + file_list)['review_body_findings_total'] == 0


def test_a_counted_architecture_group_yields_its_entries() -> None:
    row = f'{_badge("Minor")} · The guard coerces\n{_architecture_row()}'
    heading = _PREAMBLE + '#### Architecture Findings\n\n<dl><dd>\n'

    assert _sections(_verdict(heading + _group('Minor', '· 2', row, row) + '</dd></dl>\n')) == {'minor': 2}
    assert _sections(_verdict(heading + _group('Minor', '· 2', row, row, row) + '</dd></dl>\n')) == {'minor': 3}


def test_a_captured_body_shape_reads_its_architecture_and_body_only_findings() -> None:
    """Three architecture entries, two groups that are all threads, one body-only entry."""
    major, minor = ['1' * 23 + str(n) for n in range(4)], ['2' * 23 + str(n) for n in range(7)]
    rows = [f'{_badge("Minor")} · The guard coerces\n{_architecture_row()}' for _ in range(3)]
    body = (
        _PREAMBLE
        + '#### Architecture Findings\n\n<dl><dd>\n'
        + _group('Minor', '· 3', *rows)
        + '</dd></dl>\n\n#### Inline Comments\n\n<dl><dd>\n'
        + _group('Major', '· 4', *(_inline_entry(entry, context=True) for entry in major))
        + _group('Minor', '· 7', *(_inline_entry(entry) for entry in minor))
        + _group('Outside diff', '· 1', _body_entry(_ID_A))
        + '</dd></dl>\n'
        + _REVIEW_INFO
    )

    threads = [_thread(entry) for entry in major + minor]
    verdict, one_thread_less = _verdict(body, *threads), _verdict(body, *threads[1:])

    assert _sections(verdict) == {'minor': 3, 'outside-diff': 1}, verdict
    assert _sections(one_thread_less) == {'minor': 3, 'major': 1, 'outside-diff': 1}, one_thread_less


@pytest.mark.parametrize('title', ['🧹 Nitpick comments (2)', '🧹 Nitpick comments: 2', '🔎 Potential issues (2)'])
def test_an_older_section_counts_the_same_with_and_without_the_layout_marker(title: str) -> None:
    """The control puts a badge group beside the section: it adds its own finding alone."""
    section = f'<details>\n<summary>{title}</summary>\nfirst\nsecond\n</details>\n'

    without, with_marker = _verdict(section), _verdict(_PREAMBLE + section)
    beside = _verdict(_PREAMBLE + section + _group('Major', '· 1', _body_entry(_ID_A)))

    assert without['review_body_findings_total'] == with_marker['review_body_findings_total'] == 2
    assert _sections(without) == _sections(with_marker)
    assert _sections(beside) == {**_sections(without), 'major': 1}


# --- fail closed -------------------------------------------------------------------------


def test_a_findings_marker_with_no_parsed_finding_is_undecidable() -> None:
    """The only variable is the marker inside a block this gate cannot place."""
    block = '<details>\n<summary>Notes</summary>\nRead the guard.\n{marker}\n</details>\n'

    marked = _verdict(block.format(marker=f'<!-- cr-comment:v1:{_ID_A} -->'))
    unmarked = _verdict(block.format(marker=''))

    assert (marked['merge_allowed'], marked['reason']) == (False, 'undecidable_read'), marked
    assert 'cr-comment' in marked['detail']
    assert (unmarked['merge_allowed'], unmarked['reason']) == (True, 'all_handled'), unmarked


def test_a_marker_whose_thread_is_in_the_read_was_read() -> None:
    """The only variable is whether the marker's thread is in the read."""
    body = f'<details>\n<summary>Notes</summary>\nRead the guard.\n<!-- cr-comment:v1:{_ID_A} -->\n</details>\n'

    assert _verdict(body, _thread(_ID_A))['reason'] == 'all_handled'
    assert _verdict(body)['reason'] == 'undecidable_read'


def test_a_marker_beside_parsed_findings_is_counted_normally() -> None:
    """The only variable is the block's title: a findings section, or one nobody reads."""
    body = f'<details>\n<summary>🧹 Nitpick comments</summary>\nrename\n<!-- cr-comment:v1:{_ID_A} -->\n</details>\n'

    verdict, unread = _verdict(body), _verdict(body.replace('🧹 Nitpick comments', 'Notes'))

    assert (verdict['reason'], _sections(verdict)) == ('body_findings_undisposed', {'nitpick': 1})
    assert unread['reason'] == 'undecidable_read', unread


def test_a_counted_layout_group_that_is_no_summary_is_undecidable() -> None:
    """The only variable is the layout marker; the count sits in a shape no reader knows."""
    group = '**Major · 2**\n\n- first\n- second\n'

    marked, unmarked = _verdict(_PREAMBLE + group), _verdict(group)

    assert (marked['merge_allowed'], marked['reason']) == (False, 'undecidable_read'), marked
    assert 'actionable-findings-layout' in marked['detail']
    assert unmarked['reason'] == 'all_handled', unmarked


def test_a_layout_group_that_never_closes_is_undecidable() -> None:
    group = _group('Major', '· 1', _body_entry(_ID_A))

    unclosed = _verdict(_PREAMBLE + group.replace('</details>', ''))

    assert unclosed['reason'] == 'undecidable_read', unclosed
    assert 'never closed' in unclosed['detail']
    assert _verdict(_PREAMBLE + group)['reason'] == 'body_findings_undisposed'


@pytest.mark.parametrize('name', ['Blocker', ''])
def test_an_unknown_group_name_is_never_zero(name: str) -> None:
    """The control is a known name over the same entry, whose thread is in the read."""
    entry = _inline_entry(_ID_A)

    unknown = _verdict(_PREAMBLE + _group(name, '· 1', entry), _thread(_ID_A))
    known = _verdict(_PREAMBLE + _group('Major', '· 1', entry), _thread(_ID_A))

    assert _sections(unknown) == {'unclassified': 1}, unknown
    assert unknown['merge_allowed'] is False
    assert known['reason'] == 'all_handled', known


def test_layout_counts_are_capped_before_any_row_is_built(monkeypatch: pytest.MonkeyPatch) -> None:
    built: list[int] = []
    real = lane._numbered_findings

    def counting(reviewer: str, section: str, count: int, counters: dict[str, int]) -> Any:
        built.append(count)
        return real(reviewer, section, count, counters)

    monkeypatch.setattr(lane, '_numbered_findings', counting)

    verdict = _verdict(_PREAMBLE + _group('Major', '· 600') + _group('Minor', '· 600'))

    assert verdict['reason'] == 'undecidable_read', verdict
    assert 'this gate will enumerate' in verdict['detail']
    assert sum(built) == 0

    at_the_cap = _verdict(_PREAMBLE + _group('Major', '· 600') + _group('Minor', '· 400'))

    assert at_the_cap['review_body_findings_total'] == sum(built) == 1000
