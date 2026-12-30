#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``review-gate`` tests a resolved thread's concern against the reviewer's OWN words.

A reviewer quotes earlier text in a block quote and in a collapsed learnings section. A
concern phrase or a negation that stands only there is not the reviewer's statement
about this thread. The learnings markup is captured from thread replies on this
repository's pull requests, with the text shortened; it is data only.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from conftest import load_script_module

lane = load_script_module('plan-marshall', 'runbook-lane', 'runbook_lane.py', 'runbook_lane_review_quotes_mod')

_ACK = 'Addressed in `abc1234`.'
_THANKS = '`@octocat`, thank you for the correction. I withdraw the finding.\n\n'
_CONCERN = 'The guard is not addressed in the caller.'


def _learnings(text: str, *, title: str = 'Learnings used', closed: bool = True) -> str:
    return (
        f'---\n\n<details>\n<summary>{title}</summary><blockquote>\n\n<dl>\n<dd>\n<br>\n\n'
        f'```\nLearnt from: octocat\nRepo: cuioss/plan-marshall\n\nLearning: {text}\n```\n\n'
        '</dd>\n</dl>\n</blockquote>' + ('</details>\n' if closed else '\n')
    )


def _verdict(*bodies: str) -> dict[str, Any]:
    comments = [
        {
            'kind': 'inline',
            'id': f'c-{number}',
            'thread_id': 'T1',
            'author': 'coderabbitai',
            'body': body,
            'path': 'src/a.py',
            'line': 3,
            'resolved': True,
        }
        for number, body in enumerate(bodies)
    ]
    read = {'status': 'success', 'complete': True, 'comments': comments}
    return cast(dict[str, Any], lane._review_gate_verdict(7, read, [], []))


def _assert_blocks(verdict: dict[str, Any]) -> None:
    assert (verdict['merge_allowed'], verdict['reason']) == (False, 'thread_concern_remains'), verdict
    assert [row['location'] for row in verdict['threads']] == ['src/a.py:3']


def _assert_discharged(verdict: dict[str, Any]) -> None:
    assert (verdict['merge_allowed'], verdict['reason']) == (True, 'all_handled'), verdict
    assert 'threads' not in verdict


@pytest.mark.parametrize('title', ['Learnings used', 'Learnings added', '✏️ Learnings added', '🧠 Learnings used'])
def test_a_marker_only_in_a_quoted_learning_is_discharged(title: str) -> None:
    """The control moves the same sentence out of the learning into the reviewer's own text."""
    _assert_discharged(_verdict(_THANKS + _learnings(_CONCERN, title=title)))
    _assert_blocks(_verdict(_THANKS + _CONCERN + '\n\n' + _learnings('Read the guard.', title=title)))


def test_a_section_whose_title_only_begins_like_the_learnings_is_the_reviewers_own() -> None:
    _assert_blocks(_verdict(_THANKS + _learnings(_CONCERN, title='Learnings used in this analysis')))
    _assert_discharged(_verdict(_THANKS + _learnings(_CONCERN, title='Learnings used')))


def test_a_marker_only_in_a_block_quote_is_discharged() -> None:
    """The control drops the quote prefix and nothing else."""
    _assert_discharged(_verdict(f'{_THANKS}> {_CONCERN}\n\nThat reading was wrong.'))
    _assert_blocks(_verdict(f'{_THANKS}{_CONCERN}\n\nThat reading was wrong.'))


def test_a_marker_in_the_reviewers_own_text_beside_a_quote_blocks() -> None:
    quote = '> The caller was changed.\n\n'

    _assert_blocks(_verdict(quote + 'The defect still applies.'))
    _assert_blocks(_verdict(quote + 'The defect still\napplies.'))
    _assert_discharged(_verdict('> The defect still applies.\n\nThe caller was changed.'))


@pytest.mark.parametrize(
    'quoted',
    ['> That is not correct.\n', _learnings('This is not the convention here.')],
    ids=['block-quote', 'learnings'],
)
def test_a_negation_only_inside_a_quote_does_not_withdraw_an_acknowledgement(quoted: str) -> None:
    """The control states a negation in the reviewer's own words below the acknowledgement."""
    original = 'The defect still applies.\n\n'

    _assert_discharged(_verdict(f'{original}{_ACK}\n\n{quoted}'))
    _assert_blocks(_verdict(f'{original}{_ACK}\n\nThat is not correct.\n'))


def test_a_quoted_acknowledgement_discharges_nothing() -> None:
    _assert_blocks(_verdict(f'The defect still applies.\n\n> {_ACK}\n'))
    _assert_discharged(_verdict(f'The defect still applies.\n\n{_ACK}\n'))


def test_an_unterminated_collapsed_section_blocks() -> None:
    """Where the section ends is unknown, so its text is read as the reviewer's own."""
    _assert_blocks(_verdict(_THANKS + _learnings(_CONCERN, closed=False)))
    _assert_discharged(_verdict(_THANKS + _learnings(_CONCERN, closed=True)))


@pytest.mark.parametrize(
    ('own_text', 'looks', 'quotes'),
    [
        (f'<details>\n<summary>Analysis</summary>\n{_CONCERN}\n</details>\n', 'Analysis', 'Learnings used'),
        (f'<blockquote>\n{_CONCERN}\n</blockquote>\n', f'\n{_CONCERN}', f'\n> {_CONCERN}'),
        (f'> [!WARNING]\n> {_CONCERN}\n', '[!WARNING]', 'WARNING'),
        (f'```text\n> {_CONCERN}\n```\n', '```', ''),
    ],
    ids=['other-collapsed-section', 'html-layout-container', 'alert', 'fenced-line'],
)
def test_text_that_only_looks_quoted_is_the_reviewers_own(own_text: str, looks: str, quotes: str) -> None:
    """The control turns the one feature that makes the text the reviewer's own into a quote."""
    _assert_blocks(_verdict(_THANKS + own_text))
    _assert_discharged(_verdict(_THANKS + own_text.replace(looks, quotes)))


# --- a statement that wraps inside an alert ------------------------------------------------


@pytest.mark.parametrize(
    'alert',
    [
        '> [!NOTE]\n> I am not marking\n> the finding as addressed.\n',
        '> [!NOTE]\n> I am not\n> marking the finding\n> as addressed.\n',
        '> [!WARNING]\n> The defect still\n> applies.\n',
        '> [!WARNING]\n> The defect\n> still\n> applies.\n',
        '>[!NOTE]\n>I am not marking\n>the finding as addressed.\n',
        '>[!WARNING]\n>The defect still\n>applies.\n',
        '> [!NOTE] I am not marking\n> the finding as addressed.\n',
    ],
    ids=[
        'refusal-over-two-lines',
        'refusal-over-three-lines',
        'concern-over-two-lines',
        'concern-over-three-lines',
        'refusal-without-a-space-after-the-mark',
        'concern-without-a-space-after-the-mark',
        'refusal-that-starts-on-the-line-of-the-alert',
    ],
)
def test_a_statement_that_wraps_inside_an_alert_blocks(alert: str) -> None:
    """The control puts plain words in place of the label that makes the quote an alert, and changes nothing else."""
    label = alert[alert.index('[') : alert.index(']') + 1]
    plain_quote = alert.replace(label, 'Earlier text.')

    assert label.startswith('[!') and alert.lstrip('> ').startswith(label)
    _assert_blocks(_verdict(_THANKS + alert))
    _assert_discharged(_verdict(_THANKS + plain_quote))


def test_a_tag_that_never_closes_in_an_alert_takes_no_refusal_below_it_out() -> None:
    """The control says something else on the line of the refusal."""
    alert = '> [!NOTE]\n> See <a\n> I am not marking the finding as addressed\n> > x\n'

    _assert_blocks(_verdict(_THANKS + alert))
    _assert_discharged(_verdict(_THANKS + alert.replace('I am not marking the finding as addressed', 'It is fine')))


@pytest.mark.parametrize(
    'unclosed',
    ['<a I am not marking the finding as addressed\x00', '<!-- I am not marking the finding as addressed --\x00'],
    ids=['tag', 'comment'],
)
def test_a_control_character_of_the_body_closes_neither_a_tag_nor_a_comment(unclosed: str) -> None:
    """The control says something else in place of the refusal."""
    alert = f'> [!NOTE]\n> See {unclosed}\n'

    _assert_blocks(_verdict(_THANKS + alert))
    _assert_discharged(_verdict(_THANKS + alert.replace('I am not marking the finding as addressed', 'It is fine')))


@pytest.mark.parametrize(
    'body',
    [
        '> [!NOTE]\n> > I am not marking\n> > the finding as addressed.\n',
        '```text\n> I am not marking\n> the finding as addressed.\n```\n',
        '> [!NOTE]\n> > The defect still\n> > applies.\n',
        '```text\n> The defect still\n> applies.\n```\n',
    ],
    ids=[
        'refusal-quoted-in-the-alert',
        'refusal-in-a-code-fence',
        'concern-quoted-in-the-alert',
        'concern-in-a-code-fence',
    ],
)
def test_a_quote_mark_that_is_not_the_mark_of_an_alert_line_stays_in_the_statement(body: str) -> None:
    """The control drops the one mark that stands in the middle of the statement."""
    joined = body.replace('\n> > ', '\n> ') if '> >' in body else body.replace('\n> ', '\n')

    _assert_discharged(_verdict(_THANKS + body))
    _assert_blocks(_verdict(_THANKS + joined))


def test_a_statement_that_ends_on_the_first_line_below_an_alert_blocks() -> None:
    """The control takes the negation out of the same wrapped statement."""
    _assert_blocks(_verdict(_THANKS + '> [!NOTE]\n> I am not marking\nthe finding as addressed.\n'))
    _assert_discharged(_verdict(_THANKS + '> [!NOTE]\n> I am marking\nthe finding as addressed.\n'))


@pytest.mark.parametrize(
    'acknowledged',
    [
        '> [!NOTE]\n> Addressed in `abc1234`.\n',
        '> [!NOTE] Addressed in `abc1234`.\n',
        '> [!NOTE]\n> The first caller is done.\n> Addressed in `abc1234`.\n',
    ],
    ids=['on-its-own-line', 'on-the-line-of-the-alert', 'below-another-line'],
)
def test_an_acknowledgement_inside_an_alert_discharges_nothing(acknowledged: str) -> None:
    """The control states the same acknowledgement outside the alert."""
    original = 'The defect still applies.\n\n'

    _assert_blocks(_verdict(original + acknowledged))
    _assert_discharged(_verdict(f'{original}{_ACK}\n'))
