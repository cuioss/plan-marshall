#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``review-gate`` lets no stated concern pass as handled.

Four readings: an acknowledgement that any word negates, an inline entry outside every
group, a ``<details>`` tag quoted as a code span, and a ``Critical`` group. The markup comes
from the layout test module's fixtures.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_runbook_lane_review_gate_layout import (
    _ID_A,
    _ID_B,
    _PREAMBLE,
    _body_entry,
    _group,
    _inline_entry,
    _sections,
    _thread,
    _verdict,
)

_SHA = '`abc1234def`'


def _resolved_thread(body: str) -> dict[str, Any]:
    return {**_thread(_ID_A), 'body': body}


# --- an acknowledgement that a word negates ----------------------------------------------


@pytest.mark.parametrize(
    ('acknowledgement', 'reason'),
    [
        (f'Addressed in {_SHA}.', 'all_handled'),
        (f'It was fixed in {_SHA}.', 'all_handled'),
        (f'It was not fixed in {_SHA}.', 'thread_concern_remains'),
        (f'It was never fixed in {_SHA}.', 'thread_concern_remains'),
        (f'It cannot be considered fixed in {_SHA}.', 'thread_concern_remains'),
        (f'No part of it was fixed in {_SHA}.', 'thread_concern_remains'),
        (f'It was only partly fixed in {_SHA}.', 'thread_concern_remains'),
        (f'\u2705 Addressed in {_SHA}.', 'all_handled'),
        (f'0% addressed in {_SHA}.', 'thread_concern_remains'),
        (f'\u672a fixed in {_SHA}.', 'thread_concern_remains'),
        (f'Update: fixed in {_SHA}.', 'all_handled'),
        (f'No part of the following was done: fixed in {_SHA}.', 'thread_concern_remains'),
        (f'This still applies: addressed in {_SHA}.', 'thread_concern_remains'),
        (f'Update \u2014 fixed in {_SHA}.', 'all_handled'),
        (f'No part of it \u2014 fixed in {_SHA}.', 'thread_concern_remains'),
        (f'Update:\nfixed in {_SHA}.', 'all_handled'),
        (f'No part of the following was done:\nfixed in {_SHA}.', 'thread_concern_remains'),
    ],
    ids=[
        'plain',
        'plain-with-auxiliary',
        'not',
        'never',
        'cannot-be-considered',
        'no-part-of-it',
        'only-partly',
        'plain-after-a-check-mark',
        'digits-and-percent',
        'word-in-another-script',
        'plain-before-a-colon',
        'negation-before-a-colon',
        'concern-before-a-colon',
        'plain-before-a-dash',
        'negation-before-a-dash',
        'plain-before-a-colon-and-a-line-break',
        'negation-before-a-colon-and-a-line-break',
    ],
)
def test_an_acknowledgement_discharges_a_concern_only_when_no_word_negates_it(
    acknowledgement: str, reason: str
) -> None:
    """The only variable is the wording that leads up to the acknowledgement."""
    thread = _resolved_thread(f'The guard still applies to the retry path.\n\n{acknowledgement}')

    verdict = _verdict('', thread)

    assert verdict['reason'] == reason, verdict


@pytest.mark.parametrize(
    ('acknowledgement', 'reason'),
    [
        (f'Fixed in {_SHA}.', 'all_handled'),
        (f'Addressed in {_SHA} \u2705', 'all_handled'),
        (f'Fixed in {_SHA}, thanks.', 'all_handled'),
        (f'Has this been addressed in {_SHA}?', 'thread_concern_remains'),
        (f'Fixed in {_SHA}? No.', 'thread_concern_remains'),
        (f'Addressed in {_SHA} cannot be confirmed.', 'thread_concern_remains'),
        (f'Fixed in {_SHA} only partially \u2014 the null case is still open.', 'thread_concern_remains'),
        (f'~~Outdated.~~ Fixed in {_SHA}.', 'all_handled'),
        (f'~~Fixed in {_SHA}~~ Reopened.', 'thread_concern_remains'),
        (f'~~Fixed in {_SHA}.~~', 'thread_concern_remains'),
        (f'<del>Fixed in {_SHA}.</del>', 'thread_concern_remains'),
    ],
    ids=[
        'plain',
        'plain-with-a-check-mark-after-it',
        'plain-with-thanks-after-it',
        'a-question',
        'a-question-answered-with-no',
        'cannot-be-confirmed-after-it',
        'only-partially-after-it',
        'plain-after-a-struck-through-sentence',
        'struck-through',
        'struck-through-and-nothing-else',
        'struck-through-with-a-tag',
    ],
)
def test_an_acknowledgement_discharges_a_concern_only_when_nothing_after_it_takes_it_back(
    acknowledgement: str, reason: str
) -> None:
    """The only variable is what the acknowledgement's sentence holds beside it, and how it ends."""
    thread = _resolved_thread(f'The guard still applies to the retry path.\n\n{acknowledgement}')

    verdict = _verdict('', thread)

    assert verdict['reason'] == reason, verdict


def test_an_acknowledgement_on_its_own_line_is_read_apart_from_the_text_above_it() -> None:
    """The only variable is the line break between the defect text and the acknowledgement."""
    defect = 'There is no guard here and the concern still applies'

    own_line = _verdict('', _resolved_thread(f'{defect}\n\nAddressed in {_SHA}'))
    same_line = _verdict('', _resolved_thread(f'{defect} Addressed in {_SHA}'))

    assert own_line['reason'] == 'all_handled', own_line
    assert same_line['reason'] == 'thread_concern_remains', same_line


# --- an inline entry outside every group -------------------------------------------------


@pytest.mark.parametrize(
    ('beside', 'dispositions', 'handled'),
    [
        ('', (), 0),
        (_group('Nitpick', '· 1', _body_entry(_ID_B)), ('coderabbit nitpick nitpick-1 — abc1234',), 1),
    ],
    ids=['alone', 'beside-a-disposed-group'],
)
def test_an_inline_entry_outside_every_group_is_read_only_through_its_thread(
    beside: str, dispositions: tuple[str, ...], handled: int
) -> None:
    """The only variable is whether the entry's thread is in the read."""
    body = _PREAMBLE + beside + _inline_entry(_ID_A)

    without_thread = _verdict(body, dispositions=dispositions)
    with_thread = _verdict(body, _thread(_ID_A), dispositions=dispositions)

    assert (without_thread['merge_allowed'], without_thread['reason']) == (False, 'undecidable_read'), without_thread
    assert 'inline' in without_thread['detail']
    assert (with_thread['reason'], with_thread['review_body_findings_total']) == ('all_handled', handled), with_thread


# --- a details tag quoted as a code span -------------------------------------------------


@pytest.mark.parametrize(
    ('body', 'sections'),
    [
        (_PREAMBLE + _group('Major', '· 1', 'Wrap the log in a `<details>` element.', _body_entry(_ID_A)), 'major'),
        (
            '**Outside diff range comments (1)** <details><summary>Major · a.py</summary> '
            'wrap the log in a `<details>` element </details>',
            'outside-diff',
        ),
    ],
    ids=['layout-group', 'bold-heading'],
)
def test_a_details_tag_quoted_as_a_code_span_leaves_the_body_readable(body: str, sections: str) -> None:
    """The only variable is the pair of backticks around the tag."""
    quoted = _verdict(body)
    unclosed = _verdict(body.replace('`<details>`', '<details>'))

    assert (quoted['reason'], _sections(quoted)) == ('body_findings_undisposed', {sections: 1}), quoted
    assert (unclosed['merge_allowed'], unclosed['reason']) == (False, 'undecidable_read'), unclosed


def test_a_details_tag_beside_other_text_in_a_code_span_is_still_structure() -> None:
    """The only variable is the text the code span holds beside the tag."""
    group = _group('Major', '· 1', 'Wrap the log in a `{span}` element.', _body_entry(_ID_A))

    alone = _verdict(_PREAMBLE + group.replace('{span}', '<details>'))
    beside_text = _verdict(_PREAMBLE + group.replace('{span}', 'x <details>'))

    assert _sections(alone) == {'major': 1}, alone
    assert beside_text['reason'] == 'undecidable_read', beside_text


# --- a Critical group ----------------------------------------------------------------------


def test_a_critical_group_whose_thread_is_in_the_read_is_counted_once() -> None:
    """The only variable is the badge's name: ``Critical``, or one no table knows."""
    entry = _inline_entry(_ID_A)

    critical = _verdict(_PREAMBLE + _group('Critical', '· 1', entry), _thread(_ID_A))
    unknown = _verdict(_PREAMBLE + _group('Blocker', '· 1', entry), _thread(_ID_A))

    assert (critical['review_body_findings_total'], critical['reason']) == (0, 'all_handled'), critical
    assert _sections(unknown) == {'unclassified': 1}, unknown


def test_a_critical_group_states_its_findings_under_its_own_name() -> None:
    """The only variable is the badge's name: ``Critical``, or one no table knows."""
    entries = (_body_entry(_ID_A), _body_entry(_ID_B))

    critical = _verdict(_PREAMBLE + _group('Critical', '· 2', *entries))
    unknown = _verdict(_PREAMBLE + _group('Blocker', '· 2', *entries))

    assert _sections(critical) == {'critical': 2}, critical
    assert _sections(unknown) == {'unclassified': 2}, unknown
