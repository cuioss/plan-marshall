#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``review-gate`` over an ``actionable-findings-layout`` body it can read only in part.

A part nobody could read is never covered by a part that was read, and a shape that states
no finding never stops the gate. The markup comes from the layout test module's fixtures.
"""

from __future__ import annotations

import time

import pytest
from test_runbook_lane_review_gate_layout import (
    _ID_A,
    _ID_B,
    _PREAMBLE,
    _REVIEW_INFO,
    _architecture_row,
    _body_entry,
    _group,
    _inline_entry,
    _sections,
    _thread,
    _uncounted_architecture_entry,
    _verdict,
)


@pytest.mark.parametrize(
    'unread',
    [
        _architecture_row(),
        '**Major · 2**\n\n- first\n- second\n',
        f'<details>\n<summary>Notes</summary>\nRead the guard.\n{_body_entry(_ID_B)}\n</details>\n',
    ],
    ids=['architecture-row', 'bold-group', 'row-marker'],
)
def test_an_unread_part_beside_a_counted_group_is_undecidable(unread: str) -> None:
    """The only variable is the part that stands outside the counted group."""
    body = _PREAMBLE + _group('Nitpick', '· 1', _body_entry(_ID_A))

    partial = _verdict(body + unread, dispositions=('coderabbit nitpick nitpick-1 — abc1234',))
    whole = _verdict(body, dispositions=('coderabbit nitpick nitpick-1 — abc1234',))

    assert (partial['merge_allowed'], partial['reason']) == (False, 'undecidable_read'), partial
    assert (whole['merge_allowed'], whole['reason'], whole['review_body_findings_total']) == (True, 'all_handled', 1)


@pytest.mark.parametrize(
    ('name', 'count', 'inner'),
    [
        ('Review', '· 1', _group('Major', '· {n}')),
        ('Major', '', _group('Minor', '· {n}')),
        ('Outside diff', '· 1', '<details>\n<summary>Nitpick comments ({n})</summary>\nfirst\n</details>\n'),
    ],
    ids=['unknown-wrapper', 'uncounted-wrapper', 'older-section-inside'],
)
def test_a_group_nested_in_a_group_that_does_not_account_for_it_is_added(name: str, count: str, inner: str) -> None:
    """The only variable is the nested count: one the outer group covers, one it does not."""
    larger = _verdict(_PREAMBLE + _group(name, count, inner.replace('{n}', '10')))
    covered = _verdict(_PREAMBLE + _group(name, count, inner.replace('{n}', '1')))

    assert larger['review_body_findings_total'] == 11, larger
    assert covered['review_body_findings_total'] == 1, covered


def test_an_architecture_entry_is_not_covered_by_a_thread_it_refers_to() -> None:
    """The control is an inline entry over the same thread: that entry IS the thread's finding."""
    entry = _uncounted_architecture_entry('Major').replace('</details>', _inline_entry(_ID_A) + '</details>')

    architecture = _verdict(_PREAMBLE + entry, _thread(_ID_A))
    inline = _verdict(_PREAMBLE + _group('Major', '· 1', _inline_entry(_ID_A)), _thread(_ID_A))

    assert _sections(architecture) == {'major': 1}, architecture
    assert inline['review_body_findings_total'] == 0, inline


@pytest.mark.parametrize('collapsed', [False, True], ids=['open-row', 'collapsed-entry'])
def test_a_counted_architecture_entry_is_not_covered_by_a_thread_it_refers_to(collapsed: bool) -> None:
    """The only variable is whether the row the thread's link stands beside is there."""
    link = _inline_entry(_ID_A)
    entry = _architecture_row() + link
    if collapsed:
        entry = f'<details><summary>The guard coerces</summary>\n{entry}</details>'

    architecture = _verdict(_PREAMBLE + _group('Minor', '· 1', entry), _thread(_ID_A))
    inline = _verdict(_PREAMBLE + _group('Minor', '· 1', link), _thread(_ID_A))

    assert _sections(architecture) == {'minor': 1}, architecture
    assert inline['review_body_findings_total'] == 0, inline


def test_a_nested_groups_threads_cover_none_of_the_outer_groups_findings() -> None:
    """The control drops the outer group's own count, and with it the finding it states."""
    nested = _group('Major', '· 2', _inline_entry(_ID_A), _inline_entry(_ID_B))
    threads = (_thread(_ID_A), _thread(_ID_B))

    own_finding = _verdict(_PREAMBLE + _group('Outside diff', '· 1', '- first', nested), *threads)
    covered = _verdict(_PREAMBLE + _group('Outside diff', '· 0', '- first', nested), *threads)

    assert _sections(own_finding) == {'outside-diff': 1}, own_finding
    assert covered['review_body_findings_total'] == 0, covered


@pytest.mark.parametrize('title', ['src/a.py ({n})', 'Potential issues ({n})'])
def test_a_counted_block_under_a_title_in_no_table_is_part_of_its_group(title: str) -> None:
    """The only variable is the block's count, which the uncounted group covers or does not."""
    block = f'<details>\n<summary>{title}</summary>\nfirst\n</details>\n'

    assert _sections(_verdict(_PREAMBLE + _group('Major', '', block.replace('{n}', '3')))) == {'major': 4}
    assert _sections(_verdict(_PREAMBLE + _group('Major', '', block.replace('{n}', '1')))) == {'major': 1}


def test_an_unread_marker_is_not_hidden_by_the_findings_of_another_section() -> None:
    """The only variable is the block the marker stands in: a section, or one nobody reads."""
    marker = f'<!-- cr-comment:v1:{_ID_A} -->\n'
    section = '<details>\n<summary>Nitpick comments (2)</summary>\nfirst\n{inside}</details>\n'
    notes = '<details>\n<summary>Notes</summary>\nRead the guard.\n{inside}</details>\n'

    outside = _verdict(_PREAMBLE + section.format(inside='') + notes.format(inside=marker))
    inside = _verdict(_PREAMBLE + section.format(inside=marker) + notes.format(inside=''))

    assert outside['reason'] == 'undecidable_read', outside
    assert _sections(inside) == {'nitpick': 2}, inside


def test_groups_nested_deeper_than_any_review_are_undecidable() -> None:
    def nest(levels: int) -> str:
        return '<details><summary>Concerns · 1</summary>' * levels + 'first' + '</details>' * levels

    assert _verdict(_PREAMBLE + nest(1200))['reason'] == 'undecidable_read'
    assert _sections(_verdict(_PREAMBLE + nest(3))) == {'unclassified': 1}


def test_a_title_that_opens_with_a_number_and_is_no_count_is_undecidable() -> None:
    """Whether the number counts findings or opens a claim is known only from the block."""
    unread = _verdict(_PREAMBLE + _group('Major', '· 12 findings', '- first'))
    counted = _verdict(_PREAMBLE + _group('Major', '· 12', '- first'))
    claim = _verdict(_PREAMBLE + _uncounted_architecture_entry('Major', '2 callers skip the guard'))

    assert unread['reason'] == 'undecidable_read', unread
    assert _sections(counted) == {'major': 12}, counted
    assert _sections(claim) == {'major': 1}, claim


def test_content_before_a_groups_title_is_undecidable() -> None:
    group = _group('Major', '· 1', _body_entry(_ID_A))
    before = '<details>\n<details>\n<summary>Nitpick comments (2)</summary>\nfirst\n</details>\n'

    assert _verdict(_PREAMBLE + group.replace('<details>\n', before, 1))['reason'] == 'undecidable_read'
    assert _sections(_verdict(_PREAMBLE + group)) == {'major': 1}


def test_a_file_list_counted_with_a_middle_dot_states_no_finding() -> None:
    """The only variable is the title: a declared file list, or one no table knows."""
    file_list = _REVIEW_INFO.replace('processing: 29', 'processing · 29')

    listed = _verdict(_PREAMBLE + file_list)
    unknown = _verdict(_PREAMBLE + file_list.replace('Files selected for processing', 'Concerns'))

    assert (listed['merge_allowed'], listed['reason']) == (True, 'all_handled'), listed
    assert _sections(unknown) == {'unclassified': 29}, unknown


def test_a_marker_quoted_as_a_code_span_states_no_finding() -> None:
    """The only variable is the pair of backticks around the marker."""
    quoted = _verdict('The `<!-- cr-comment:v1:` reader looks right.')
    stated = _verdict('The <!-- cr-comment:v1: reader looks right.')

    assert (quoted['merge_allowed'], quoted['reason']) == (True, 'all_handled'), quoted
    assert (stated['merge_allowed'], stated['reason']) == (False, 'undecidable_read'), stated


def test_a_marker_fenced_in_a_threads_opening_comment_covers_no_entry() -> None:
    """The only variable is the fence around the marker the thread's comment holds."""
    body = _PREAMBLE + _group('Major', '· 1', _inline_entry(_ID_A))
    thread = _thread(_ID_A)
    fenced = {**thread, 'body': f'An example:\n\n```\n<!-- cr-comment:v1:{_ID_A} -->\n```\n'}

    assert _sections(_verdict(body, fenced)) == {'major': 1}
    assert _verdict(body, thread)['review_body_findings_total'] == 0


@pytest.mark.parametrize('unit', ['<a#finding-a', '<a #finding-a>', '#finding-' + 'a' * 200])
def test_a_hostile_run_of_unfinished_links_is_read_in_bounded_time(unit: str) -> None:
    """A body at the provider's size limit; a backtracking read takes minutes over it."""
    hostile = '<a ' + unit * (60_000 // len(unit))
    started = time.perf_counter()

    verdict = _verdict(_PREAMBLE + _group('Major', '· 1', hostile))

    assert _sections(verdict) == {'major': 1}, verdict['reason']
    assert time.perf_counter() - started < 10
