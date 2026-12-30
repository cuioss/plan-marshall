#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``review-gate`` lets no resolved thread pass whose reviewer refuses to call its finding handled.

The refusal is a reviewer's statement in the first person ("I am not marking the finding as
addressed."). Only a later reply of the same reviewer discharges it: the provider states one time
of the last edit per comment, so an acknowledgement in the opening comment cannot be placed after
the refusal. The wording is captured from thread replies on this repository's pull requests; it is
untrusted text and is used as data only.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from conftest import load_script_module

lane = load_script_module('plan-marshall', 'runbook-lane', 'runbook_lane.py', 'runbook_lane_review_objections_mod')

_DEFECT = 'The retry path reads the lock file without the guard.'
_OBJECTION = 'I am not marking the finding as addressed.'
_ACKNOWLEDGED = f'{_DEFECT}\n\n<!-- a marker -->\n\n\u2705 Addressed in commits eee04d2 to c5429c2'

_BEFORE = '2026-01-02T10:00:00Z'
_OBJECTED = '2026-01-02T11:00:00Z'
_AFTER = '2026-01-02T12:00:00Z'


def _comment(body: str, *, author: str = 'coderabbitai', updated_at: Any = _BEFORE, resolved: bool = True) -> dict:
    return {
        'kind': 'inline',
        'thread_id': 'T1',
        'author': author,
        'body': body,
        'path': 'src/a.py',
        'line': 3,
        'resolved': resolved,
        'created_at': _BEFORE,
        'updated_at': updated_at,
    }


def _objection(body: str = _OBJECTION, **fields: Any) -> dict:
    return _comment(body, **{'updated_at': _OBJECTED, **fields})


def _reason(*thread: dict) -> str:
    comments = [{**comment, 'id': f'c-{number}'} for number, comment in enumerate(thread)]
    read = {'status': 'success', 'complete': True, 'comments': comments}
    verdict = cast(dict[str, Any], lane._review_gate_verdict(7, read, [], []))
    assert verdict['merge_allowed'] is (verdict['reason'] == 'all_handled'), verdict
    return str(verdict['reason'])


# --- what is an objection ----------------------------------------------------------------


@pytest.mark.parametrize(
    'reply',
    [
        'I am not marking the finding as addressed.',
        'I cannot mark the finding as addressed yet.',
        "I'm not marking this as resolved",
        'I\u2019m not marking this finding as fixed.',
        "I can't mark it as fixed.",
        'I can not mark it as resolved.',
        "I won't mark this finding as addressed.",
        'I will not mark this as addressed.',
        'The caller is unchanged, so I am not marking the finding as addressed yet.',
        'I am\nnot marking the finding\nas addressed.',
        'I am **not** marking the finding as <b>addressed</b>.',
        'Thanks, the first part is good. I am not marking the finding as addressed.',
        'I am not marking the finding as addressed. It was fixed in `abc1234` for the first caller only.',
        'I am not marking the finding as addressed. The issue was fixed in `abc1234`.',
        'Fixed in `abc1234`. I cannot mark the finding as addressed yet.',
        'The "retry" case is open. I am not marking the finding as addressed. See "lock".',
        'See `a`I am not marking the finding as addressed.`b`',
        '``I am not marking the finding as addressed.`',
        '`The caller is open. I am not marking the finding as addressed.`',
    ],
)
def test_a_reply_that_refuses_to_mark_the_finding_as_handled_refuses_the_merge(reply: str) -> None:
    """The control takes the refusal out of the last reply and leaves the thread as it is."""
    opening = _comment(_DEFECT)

    assert _reason(opening, _objection(reply)) == 'thread_concern_remains'
    assert _reason(opening, _objection('I am marking the finding as addressed.')) == 'all_handled'


@pytest.mark.parametrize(
    'text',
    [
        'The handler does not mark the finding as resolved.',
        'The code says it cannot mark the finding as fixed.',
        'You are not marking the finding as addressed.',
        'You wrote "I am not marking the finding as addressed." and that is outdated.',
        'You wrote \u201cI cannot mark the finding as addressed yet\u201d and that is outdated.',
        'The sample text is `I am not marking the finding as addressed.` here.',
        'The sample text is `` I am not marking the finding as addressed. `` here.',
        f'> {_OBJECTION}\n\nThat reading was wrong.',
        f'Thanks.\n\n<details>\n<summary>Learnings used</summary>\n\n{_OBJECTION}\n\n</details>',
        f'Thanks.\n\n<!-- {_OBJECTION} -->',
        f'Thanks.\n\n<!--\n{_OBJECTION}\n> -->',
    ],
    ids=[
        'code-that-does-not-mark',
        'code-that-cannot-mark',
        'second-person',
        'in-quotation-marks',
        'in-typographic-quotation-marks',
        'in-a-code-span',
        'in-a-code-span-with-spaces-at-its-edges',
        'in-a-block-quote',
        'in-closed-learnings',
        'in-an-html-comment',
        'in-an-html-comment-closed-behind-a-quote-mark',
    ],
)
def test_text_that_is_not_the_reviewers_own_refusal_does_not_refuse(text: str) -> None:
    """The control adds the reviewer's own refusal below the same text."""
    assert _reason(_comment(_DEFECT), _objection(text)) == 'all_handled'
    assert _reason(_comment(text)) == 'all_handled'
    assert _reason(_comment(_DEFECT), _objection(f'{text}\n\n{_OBJECTION}')) == 'thread_concern_remains'


def test_an_objection_in_learnings_that_never_close_is_the_reviewers_own() -> None:
    section = f'Thanks.\n\n<details>\n<summary>Learnings used</summary>\n\n{_OBJECTION}\n\n'

    assert _reason(_comment(_DEFECT), _objection(section)) == 'thread_concern_remains'
    assert _reason(_comment(_DEFECT), _objection(section + '</details>')) == 'all_handled'


@pytest.mark.parametrize(
    ('reply', 'reason'),
    [
        (f'<!--\nold\n> --> {_OBJECTION}', 'thread_concern_remains'),
        (f'<!--\nold\n> {_OBJECTION}\n-->', 'all_handled'),
        (f'<!-- old -->\n> {_OBJECTION}\n> -->', 'all_handled'),
    ],
    ids=['behind-the-end-of-the-comment', 'inside-the-comment', 'quoted-below-a-closed-comment'],
)
def test_only_text_behind_the_end_of_a_comment_is_shown(reply: str, reason: str) -> None:
    assert _reason(_comment(_DEFECT), _objection(reply)) == reason


@pytest.mark.parametrize(
    'reply',
    [
        f'`\n{_OBJECTION}\n`',
        'The sample text is `I am not marking the\nfinding as addressed.` here.',
        'The sample text is ``I am\r\nnot marking the finding\r\nas addressed.`` here.',
        f'- The sample text is `\n  {_OBJECTION}\n  ` here.',
        f'{_DEFECT}\n\nThe sample text is `\n{_OBJECTION}\n` here.',
    ],
    ids=['alone', 'in-a-sentence', 'two-backticks-and-other-line-ends', 'in-a-list-entry', 'below-a-paragraph'],
)
def test_a_refusal_quoted_in_a_code_span_that_wraps_does_not_refuse(reply: str) -> None:
    """The control takes one backtick run out, so that the words are the reviewer's own."""
    assert _reason(_comment(_DEFECT), _objection(reply)) == 'all_handled'

    opened = reply.replace('``', '', 1) if '``' in reply else reply.replace('`', '', 1)
    assert _reason(_comment(_DEFECT), _objection(opened)) == 'thread_concern_remains'


@pytest.mark.parametrize(
    'reply',
    [
        f'See `a`\n{_OBJECTION}\n`b`',
        f'A lone ` mark.\n{_OBJECTION}\nSee `b`',
        f'A lone `\n\n{_OBJECTION}\n\n` mark.',
        f'A lone `\n \t\n{_OBJECTION}\n` mark.',
        f'# A lone `\n{_OBJECTION}\n` mark.',
        f'- ## A lone `\n{_OBJECTION}\n` mark.',
        f'A lone ```\n{_OBJECTION}\n```\ncode\n```',
        f'A lone `\n> quoted\n{_OBJECTION}\n` mark.',
        f'| a |\n|---|\n| A lone `\n{_OBJECTION}\n` mark.',
        f'<div>A lone `\n{_OBJECTION}\n` mark.</div>',
        f'A lone \\`\n{_OBJECTION}\n\\` mark.',
        f'`The caller is open.\n{_OBJECTION}`',
        f'<!-- ` -->\n{_OBJECTION}\n<!-- ` -->',
    ],
    ids=[
        'between-two-spans',
        'below-a-lone-backtick',
        'between-paragraphs',
        'between-paragraphs-parted-by-blanks',
        'below-a-heading',
        'below-a-heading-in-a-list',
        'above-a-code-fence',
        'below-a-block-quote',
        'below-a-table',
        'in-html',
        'between-escaped-backticks',
        'part-of-a-span',
        'between-comments',
    ],
)
def test_a_refusal_between_backticks_that_open_no_span_around_it_refuses(reply: str) -> None:
    assert _reason(_comment(_DEFECT), _objection(reply)) == 'thread_concern_remains'


def test_an_unresolved_thread_is_refused_as_unresolved() -> None:
    """The only variable is whether the thread is resolved."""
    unresolved = (_comment(_DEFECT, resolved=False), _objection(resolved=False))

    assert _reason(*unresolved) == 'unresolved_review_threads'
    assert _reason(_comment(_DEFECT), _objection()) == 'thread_concern_remains'


# --- the way out by a later reply --------------------------------------------------------


@pytest.mark.parametrize(
    ('author', 'body', 'reason'),
    [
        ('coderabbitai', 'Review thread resolved.', 'all_handled'),
        ('coderabbitai', _OBJECTION, 'thread_concern_remains'),
        ('octocat', 'Review thread resolved.', 'thread_concern_remains'),
        ('octocat', 'Addressed in `abc1234`.', 'thread_concern_remains'),
        ('sourcery-ai', 'Review thread resolved.', 'thread_concern_remains'),
    ],
    ids=[
        'by-the-reviewer',
        'by-the-reviewer-with-a-new-objection',
        'by-the-lane',
        'by-the-lane-naming-a-commit',
        'by-another-bot',
    ],
)
def test_only_a_later_reply_of_the_reviewer_without_an_objection_discharges(
    author: str, body: str, reason: str
) -> None:
    assert _reason(_comment(_DEFECT), _objection(), _comment(body, author=author, updated_at=_AFTER)) == reason


# --- no way out by the opening comment ---------------------------------------------------


@pytest.mark.parametrize(
    ('edited', 'objected'),
    [
        (_AFTER, _OBJECTED),
        (_OBJECTED, _OBJECTED),
        (_BEFORE, _OBJECTED),
        ('', _OBJECTED),
        (None, _OBJECTED),
        ('tomorrow', _OBJECTED),
        ('2026-01-02 12:00', _OBJECTED),
        (_AFTER, ''),
        (_AFTER, None),
        (_AFTER, 'yesterday'),
    ],
    ids=[
        'edited-after-the-refusal',
        'edited-in-the-same-second',
        'edited-before-the-refusal',
        'empty-time',
        'missing-time',
        'a-word-for-a-time',
        'another-form-of-a-time',
        'refusal-with-an-empty-time',
        'refusal-without-a-time',
        'refusal-with-a-word-for-a-time',
    ],
)
def test_an_acknowledgement_in_the_opening_never_lifts_a_refusal_in_a_reply(edited: Any, objected: Any) -> None:
    """The control adds the reviewer's later reply below the same two comments."""
    thread = (_comment(_ACKNOWLEDGED, updated_at=edited), _objection(updated_at=objected))

    assert _reason(*thread) == 'thread_concern_remains'
    assert _reason(*thread, _comment('Review thread resolved.', updated_at=_AFTER)) == 'all_handled'


@pytest.mark.parametrize(
    ('opening', 'refusal'),
    [
        (_DEFECT, _OBJECTION),
        (f'{_DEFECT}\n\nNot addressed in commits eee04d2 to c5429c2', _OBJECTION),
        (f'{_DEFECT}\n\nAddressed in commits eee04d2 to come', _OBJECTION),
        (f'{_ACKNOWLEDGED}\n\nThe defect still applies.', _OBJECTION),
        (f'{_ACKNOWLEDGED}\n\nI cannot mark it as fixed yet.', _OBJECTION),
        (_ACKNOWLEDGED, f'{_OBJECTION} The defect still applies.'),
    ],
    ids=[
        'no-acknowledgement',
        'negated',
        'no-commit',
        'followed-by-a-concern',
        'followed-by-an-objection',
        'concern-phrase-beside-the-refusal',
    ],
)
def test_a_refusal_stands_whatever_the_opening_edited_after_it_says(opening: str, refusal: str) -> None:
    """The control adds the reviewer's later reply below the same two comments."""
    thread = (_comment(opening, updated_at=_AFTER), _objection(refusal))

    assert _reason(*thread) == 'thread_concern_remains'
    assert _reason(*thread, _comment('Review thread resolved.', updated_at=_AFTER)) == 'all_handled'


@pytest.mark.parametrize('opener', ['coderabbitai', 'octocat', 'sourcery-ai'])
def test_a_refusal_stands_whoever_opened_the_acknowledged_thread(opener: str) -> None:
    """The control takes the refusal out of the reviewer's reply."""
    opening = _comment(_ACKNOWLEDGED, author=opener, updated_at=_AFTER)

    assert _reason(opening, _objection()) == 'thread_concern_remains'
    assert _reason(opening, _objection('Thanks for the update.')) == 'all_handled'


def test_a_refusal_in_an_opening_stands_below_a_reply_of_another_bot() -> None:
    """The only variable is which bot wrote the reply below the refusing opening."""
    opening = _comment(f'{_DEFECT}\n\n{_OBJECTION}')

    assert _reason(opening, _comment('Review thread resolved.', author='sourcery-ai')) == 'thread_concern_remains'
    assert _reason(opening, _comment('Review thread resolved.')) == 'all_handled'


def test_a_refusal_stands_below_a_restated_concern_of_the_same_bot_and_a_reply_of_another() -> None:
    """The only variable is whether the refusing bot's later reply states a concern or none."""
    opening = _comment(_DEFECT)
    of_another_bot = _comment('Review thread resolved.', author='sourcery-ai', updated_at=_AFTER)

    restated = _comment('The defect still applies.', updated_at=_AFTER)
    taken_back = _comment('Thanks, that settles it.', updated_at=_AFTER)

    assert _reason(opening, _objection(), restated, of_another_bot) == 'thread_concern_remains'
    assert _reason(opening, _objection(), taken_back, of_another_bot) == 'all_handled'


def test_a_concern_phrase_that_a_later_reply_does_not_show_keeps_no_refusal() -> None:
    """The only variable is whether the phrase stands in an HTML comment or in the text that is shown."""
    opening = _comment(_DEFECT)
    of_another_bot = _comment('Review thread resolved.', author='sourcery-ai', updated_at=_AFTER)

    hidden = _comment('Thanks, that settles it. <!-- still applies -->', updated_at=_AFTER)
    shown = _comment('Thanks, that settles it. still applies', updated_at=_AFTER)

    assert _reason(opening, _objection(), hidden, of_another_bot) == 'all_handled'
    assert _reason(opening, _objection(), shown, of_another_bot) == 'thread_concern_remains'


def test_an_objection_in_the_opening_itself_is_placed_against_its_acknowledgement() -> None:
    """The only variable is the order of the two statements in the one comment."""
    acknowledgement = 'Addressed in commit eee04d2.'

    assert _reason(_comment(f'{_OBJECTION}\n\n{acknowledgement}')) == 'all_handled'
    assert _reason(_comment(f'{acknowledgement}\n\n{_OBJECTION}')) == 'thread_concern_remains'
