#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""``review-gate`` lets no stated concern pass as handled.

Four readings: an acknowledgement that any word negates, with the line of HTML comments that
ends the statement the negation counts in, an inline entry outside every group, a
``<details>`` tag quoted as a code span, and a ``Critical`` group. The markup comes from the
layout test module's fixtures.
"""

from __future__ import annotations

from typing import Any, cast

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
    lane,
)

_SHA = '`abc1234def`'

_CRAFTED_QUOTE = (
    'Still applies.\nAddressed in commit abcdef1.\n'
    '-->``\n````<!---->x``b`-->````py`<!---->` x <!-- that is not correct --> `'
)
_CONTROL_REFUSED = 'Still applies.\nAddressed in commit abcdef1.\n x `<!-- that is not correct -->` x'
_CONTROL_READ = 'Addressed in commit abcdef1.'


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


# --- an acknowledgement that names several commits ----------------------------------------


@pytest.mark.parametrize(
    ('acknowledgement', 'reason'),
    [
        ('\u2705 Addressed in commits eee04d2 to c5429c2', 'all_handled'),
        ('Addressed in commits `eee04d2` to `c5429c2`.', 'all_handled'),
        (f'Addressed in commits {"a1" * 20} to {"b2" * 20}', 'all_handled'),
        ('Fixed in commits eee04d2 and c5429c2.', 'all_handled'),
        ('Fixed in commits eee04d2, `abc1234` and c5429c2, thanks.', 'all_handled'),
        ('Addressed in commits eee04d2, abc1234,', 'all_handled'),
        ('Addressed in commits eee04d2', 'all_handled'),
        ('Addressed in commits eee04d2 to come', 'thread_concern_remains'),
        ('Addressed in commits eee04d2 to cafe', 'thread_concern_remains'),
        ('Addressed in commits eee04d2, later and c5429c2', 'thread_concern_remains'),
        ('Addressed in commits later to c5429c2', 'thread_concern_remains'),
        (f'Addressed in commits eee04d2 to {"b2" * 20}b', 'thread_concern_remains'),
        ('Addressed in commits `eee04d2` to `c5429c2-zzz`', 'thread_concern_remains'),
        ('Addressed in commit eee04d2 to c5429c2', 'thread_concern_remains'),
        ('Not addressed in commits eee04d2 to c5429c2', 'thread_concern_remains'),
        ('No part of it was addressed in commits eee04d2 to c5429c2', 'thread_concern_remains'),
        ('Addressed in commits eee04d2 to c5429c2?', 'thread_concern_remains'),
        ('~~Addressed in commits eee04d2 to c5429c2~~', 'thread_concern_remains'),
        ('Addressed in commits eee04d2 to c5429c2 only partially', 'thread_concern_remains'),
        ('Addressed in commits eee04d2 to c5429c2. That is not correct.', 'thread_concern_remains'),
    ],
    ids=[
        'range',
        'range-with-backticks',
        'range-of-full-ids',
        'two-commits',
        'list-and-thanks',
        'list-ending-in-a-comma',
        'one-commit-after-the-plural',
        'range-to-a-word',
        'range-to-a-word-of-hex-letters',
        'list-holding-a-word',
        'range-from-a-word',
        'range-to-a-token-too-long',
        'range-to-a-malformed-token',
        'range-after-the-singular',
        'negated',
        'led-up-to-by-another-word',
        'questioned',
        'struck-through',
        'taken-back-in-its-sentence',
        'taken-back-after-its-sentence',
    ],
)
def test_an_acknowledgement_of_several_commits_is_read_like_one_of_a_single_commit(
    acknowledgement: str, reason: str
) -> None:
    """The only variable is the wording of the acknowledgement below the defect text."""
    thread = _resolved_thread(f'The guard still applies to the retry path.\n\n{acknowledgement}')

    verdict = _verdict('', thread)

    assert verdict['reason'] == reason, verdict


# --- an acknowledgement beside an HTML comment -------------------------------------------


@pytest.mark.parametrize(
    ('appended', 'reason'),
    [
        ('Addressed in commit eee04d2\n<!-- auto-generated reply -->', 'all_handled'),
        ('Addressed in commits eee04d2 to c5429c2 <!-- a.b! c? -->', 'all_handled'),
        ('<!-- a marker, v1.0! --> Addressed in commit eee04d2', 'all_handled'),
        ('<img src="a.svg"> Addressed in commit eee04d2', 'all_handled'),
        ('Addressed in commit eee04d2 <!-- this is not a reply -->', 'all_handled'),
        ('Addressed in commit eee04d2 this is not a reply', 'thread_concern_remains'),
        ('Addressed in commit eee04d2 <!-- this is not a reply', 'thread_concern_remains'),
        ('Addressed in commit eee04d2 <!-- not really >', 'thread_concern_remains'),
        ('Addressed in commit eee04d2 <!--> not really <!-- x -->', 'thread_concern_remains'),
        ('Addressed in commit eee04d2. The marker `<!--` is not closed by `-->`', 'thread_concern_remains'),
        (
            'One ` stands alone.\n\nAddressed in commit eee04d2. The marker `<!--` is not closed by `-->`',
            'thread_concern_remains',
        ),
        ('One ` stands alone.\n\nAddressed in commit eee04d2 <!-- this is not a reply -->', 'all_handled'),
        ('Addressed in commit eee04d2. A <!-- starts here.\nIt is not fixed. -->', 'thread_concern_remains'),
        ('<!-- Addressed in commit eee04d2 -->', 'thread_concern_remains'),
        ('<img alt="Addressed in commit eee04d2">', 'thread_concern_remains'),
        ('Addressed in commit eee04d2 <img src=\'a.svg\' alt=b hidden data-x = "is it?" />', 'all_handled'),
        ('Addressed in commit eee04d2 <is it?>', 'thread_concern_remains'),
        ('Addressed in commit eee04d2 <b only partially, sorry!>', 'thread_concern_remains'),
        ('Addressed in commit eee04d2 <b only partially. Sorry>', 'thread_concern_remains'),
        ('Addressed in commit eee04d2! <!-- x -->', 'all_handled'),
        ('Addressed in commit eee04d2? <!-- x -->', 'thread_concern_remains'),
        ('Addressed in commit eee04d2 <!-- x -->?', 'thread_concern_remains'),
        ('Addressed in commit eee04d2 <!-- x --> only partially', 'thread_concern_remains'),
        ('No part of it <!-- x! --> was addressed in commit eee04d2', 'thread_concern_remains'),
    ],
    ids=[
        'comment-on-the-next-line',
        'comment-holding-sentence-marks',
        'comment-before-it-on-the-same-line',
        'tag-before-it-on-the-same-line',
        'comment-holding-a-negation',
        'the-same-negation-as-text',
        'comment-that-never-closes',
        'comment-that-a-single-bracket-does-not-close',
        'text-after-an-empty-comment',
        'comment-marks-quoted-as-code',
        'comment-marks-quoted-as-code-below-a-lone-backtick',
        'comment-below-a-lone-backtick',
        'comment-mark-inside-a-line-and-closed-on-another',
        'acknowledgement-inside-a-comment',
        'acknowledgement-inside-a-tag',
        'tag-holding-a-sentence-mark-in-an-attribute',
        'question-between-angle-brackets',
        'taken-back-between-angle-brackets',
        'taken-back-between-angle-brackets-with-a-full-stop',
        'exclamation-mark-before-the-comment',
        'question-mark-before-the-comment',
        'question-mark-after-the-comment',
        'taken-back-after-the-comment',
        'led-up-to-by-another-word-before-the-comment',
    ],
)
def test_an_html_comment_beside_an_acknowledgement_is_no_part_of_its_sentence(appended: str, reason: str) -> None:
    """The only variable is the markup beside the acknowledgement, and whether it is a closed comment."""
    thread = _resolved_thread(f'The guard still applies to the retry path.\n\n{appended}')

    verdict = _verdict('', thread)

    assert verdict['reason'] == reason, verdict


@pytest.mark.parametrize(
    ('between', 'reason'),
    [
        ('\n', 'thread_concern_remains'),
        ('\n<!-- marker -->\n', 'all_handled'),
        ('\n<!-- a\nmarker -->\n', 'all_handled'),
        ('\n<br>\n', 'all_handled'),
        (' <!-- marker -->\n', 'thread_concern_remains'),
    ],
    ids=['nothing', 'comment', 'comment-over-two-lines', 'tag', 'comment-on-the-line-with-the-colon'],
)
def test_a_line_that_holds_only_markup_parts_an_acknowledgement_from_a_line_that_leads_into_the_next(
    between: str, reason: str
) -> None:
    """The only variable is what stands between the colon and the acknowledgement."""
    thread = _resolved_thread(f'The guard still applies to these callers:{between}Addressed in commit eee04d2')

    verdict = _verdict('', thread)

    assert verdict['reason'] == reason, verdict


_UNENDED_SAMPLE = 'The guard still applies to the retry path.\n\n```python\nif not ready:\n    retry()\n```\n\n'
_APPENDED = 'Addressed in commit eee04d2'


@pytest.mark.parametrize(
    ('below_the_sample', 'reason'),
    [
        (f'<!-- marker -->\n\n{_APPENDED}', 'all_handled'),
        (f'<!-- one --> <!-- two -->\n\n{_APPENDED}', 'all_handled'),
        (f'<!-- a\nmarker -->\n\n{_APPENDED}', 'all_handled'),
        (_APPENDED, 'thread_concern_remains'),
        (f'\n\n{_APPENDED}', 'thread_concern_remains'),
        (f'See <!-- marker -->\n\n{_APPENDED}', 'thread_concern_remains'),
        (f'<!-- marker --> see\n\n{_APPENDED}', 'thread_concern_remains'),
        (f'<br>\n\n{_APPENDED}', 'thread_concern_remains'),
        (f'`<!-- marker -->`\n\n{_APPENDED}', 'all_handled'),
        (f'<!-- marker\n\n{_APPENDED}', 'all_handled'),
        (f'`<-- marker -->`\n\n{_APPENDED}', 'thread_concern_remains'),
        (f'<!-- marker -->\n\nif not done:\n\n{_APPENDED}', 'thread_concern_remains'),
        (f'<!-- marker -->\n\nit never was\n{_APPENDED}', 'thread_concern_remains'),
        (f'<!-- marker -->\n\n{_APPENDED}\n\nThat is not correct.', 'thread_concern_remains'),
    ],
    ids=[
        'comment-line',
        'line-of-two-comments',
        'comment-over-two-lines',
        'no-line-between',
        'blank-lines-only',
        'comment-behind-other-text',
        'comment-before-other-text',
        'line-with-only-a-tag',
        'comment-quoted-as-code-ends-it-with-its-own-mark',
        'comment-that-never-closes-ends-it-with-its-own-mark',
        'code-span-without-a-sentence-mark',
        'negation-below-the-comment-line',
        'negation-on-the-line-above-the-acknowledgement',
        'negation-after-the-acknowledgement',
    ],
)
def test_a_line_that_holds_only_html_comments_ends_the_statement_a_negation_counts_in(
    below_the_sample: str, reason: str
) -> None:
    """The only variable is what stands between a code sample with an unended negation and the acknowledgement.

    A comment mark that Markdown shows as text ends the statement with the ``!`` it holds, like
    any other sentence mark; only a line of closed comments ends it as a line.
    """
    thread = _resolved_thread(_UNENDED_SAMPLE + below_the_sample)

    verdict = _verdict('', thread)

    assert verdict['reason'] == reason, verdict


@pytest.mark.parametrize(
    ('indentation', 'reason'),
    [
        ('', 'all_handled'),
        ('   ', 'all_handled'),
        ('    ', 'thread_concern_remains'),
        ('\t', 'thread_concern_remains'),
        (' \t', 'thread_concern_remains'),
    ],
    ids=['at-the-margin', 'three-spaces', 'four-spaces', 'a-tab', 'a-space-and-a-tab'],
)
def test_a_comment_line_that_markdown_reads_into_the_paragraph_ends_no_statement(indentation: str, reason: str) -> None:
    """The only variable is how far the comment line is indented below a line that negates."""
    body = f'The guard still applies. The retry path is not\n{indentation}<!-- marker -->\n{_APPENDED}'

    verdict = _verdict('', _resolved_thread(body))

    assert verdict['reason'] == reason, verdict


def test_a_body_that_holds_the_sign_an_indented_comment_line_is_marked_with_parts_at_no_comment_line() -> None:
    """The only variable is the control character in the first sentence."""
    body = 'The guard still applies{}. The retry path is not\n<!-- marker -->\n' + _APPENDED

    assert _verdict('', _resolved_thread(body.format('\x01')))['reason'] == 'thread_concern_remains'
    assert _verdict('', _resolved_thread(body.format('')))['reason'] == 'all_handled'


def test_a_comment_line_inside_an_element_that_is_still_open_ends_no_statement() -> None:
    """The only variable is whether the element is closed above the comment line or below the acknowledgement."""
    opened = '<details>\n<summary>x</summary>\nThe defect still applies and is not\n'
    comment_line = '<!-- marker -->\n'

    still_open = f'{opened}{comment_line}{_APPENDED}\n</details>'
    closed_above = f'{opened}</details>\n\n{comment_line}{_APPENDED}'

    assert _verdict('', _resolved_thread(still_open))['reason'] == 'thread_concern_remains'
    assert _verdict('', _resolved_thread(closed_above))['reason'] == 'all_handled'


def test_an_indented_tag_line_does_not_open_an_html_block() -> None:
    """A four-space indented tag line is code, not an HTML block above the comment line."""
    body = 'The defect still applies.\n    <div>not ready</div>\n<!-- marker -->\nAddressed in commit eee04d2'

    assert _verdict('', _resolved_thread(body))['reason'] == 'all_handled'


def test_a_pre_block_ends_at_its_closing_tag() -> None:
    """A pre HTML block ends at </pre>, so the comment line below starts a block of its own."""
    body = '<pre>\nThe defect still applies and is not\n</pre>\n<!-- marker -->\nAddressed in commit eee04d2'

    assert _verdict('', _resolved_thread(body))['reason'] == 'all_handled'


def test_an_inline_span_line_does_not_open_an_html_block() -> None:
    """A span tag beside text is inline markup, not an HTML block over the comment line."""
    body = 'The defect still applies and is not\n<span>ready</span>\n<!-- marker -->\nAddressed in commit eee04d2'

    assert _verdict('', _resolved_thread(body))['reason'] == 'all_handled'


def test_a_comment_line_under_a_closed_element_needs_a_blank_line_to_part_the_statement() -> None:
    """The only variable is the blank line under the closed element."""
    opened = '<details>\n<summary>x</summary>\nThe defect still applies and is not\n'
    comment_line = '<!-- marker -->\n'

    without_blank = f'{opened}</details>\n{comment_line}{_APPENDED}'
    with_blank = f'{opened}</details>\n\n{comment_line}{_APPENDED}'

    assert _verdict('', _resolved_thread(without_blank))['reason'] == 'thread_concern_remains'
    assert _verdict('', _resolved_thread(with_blank))['reason'] == 'all_handled'


@pytest.mark.parametrize(
    'opening_tag',
    ['<details>', '<details open>', '<details/>', '<DETAILS>'],
    ids=['plain', 'with-an-attribute', 'written-as-an-empty-tag', 'upper-case'],
)
def test_a_closing_tag_above_an_element_does_not_close_it(opening_tag: str) -> None:
    """The control moves the closing tag that is only named in the first sentence below the element's text."""
    named = 'A `</details>` is named here.\n\n'
    inside = f'{opening_tag}\nThe defect still applies and is not\n'
    below = f'<!-- marker -->\n{_APPENDED}'

    assert _verdict('', _resolved_thread(f'{named}{inside}{below}'))['reason'] == 'thread_concern_remains'
    assert _verdict('', _resolved_thread(f'{inside}</details>\n\n{below}'))['reason'] == 'all_handled'


@pytest.mark.parametrize('quote', ['"', "'"], ids=['double-quotes', 'single-quotes'])
def test_a_closing_tag_in_the_value_of_an_attribute_closes_no_element(quote: str) -> None:
    """The control writes the same closing tag outside the attribute, where it does close the element."""
    opened = '<details>\nThe defect still applies and is not\n'
    below = f'<!-- marker -->\n{_APPENDED}'
    in_a_value = f'<span title={quote}</details>{quote}></span>\n'
    outside = f'<span title={quote}x{quote}></span></details>\n\n'

    assert _verdict('', _resolved_thread(f'{opened}{in_a_value}{below}\n</details>'))['reason'] == (
        'thread_concern_remains'
    )
    assert _verdict('', _resolved_thread(f'{opened}{outside}{below}'))['reason'] == 'all_handled'


def test_an_opening_tag_with_a_quotation_mark_in_an_unquoted_value_opens_its_element() -> None:
    """The only variable is whether the element is closed above the comment line."""
    opened = "<details title=don't>\nThe defect still applies and is not\n"
    below = f'<!-- marker -->\n{_APPENDED}'

    assert _verdict('', _resolved_thread(f'{opened}{below}\n</details>'))['reason'] == 'thread_concern_remains'
    assert _verdict('', _resolved_thread(f'{opened}</details>\n\n{below}'))['reason'] == 'all_handled'


def test_a_tag_that_cannot_be_read_to_its_end_may_open_an_element() -> None:
    """The control ends the value of the attribute, so that the tag and its closing tag are read."""
    text = 'The defect still applies and is not\n</details>\n\n'
    below = f'<!-- marker -->\n{_APPENDED}'

    assert _verdict('', _resolved_thread(f'<details title="x>\n{text}{below}'))['reason'] == 'thread_concern_remains'
    assert _verdict('', _resolved_thread(f'<details title="x">\n{text}{below}'))['reason'] == 'all_handled'


@pytest.mark.timeout(20)
def test_a_tag_with_many_unquoted_values_and_no_end_is_given_up_at_once() -> None:
    """The control ends the tag and closes its element, so that both are read."""
    attributes = 'name=cccccccccccc ' * 60
    text = 'The defect still applies and is not\n'
    below = f'<!-- marker -->\n{_APPENDED}'

    assert _verdict('', _resolved_thread(f'<a {attributes}<\n{text}{below}'))['reason'] == 'thread_concern_remains'
    assert _verdict('', _resolved_thread(f'<a {attributes}>\n{text}</a>\n\n{below}'))['reason'] == 'all_handled'


class _CountingPattern:
    """A regex stand-in that counts every read of the text it is given."""

    def __init__(self, pattern: Any) -> None:
        self._pattern = pattern
        self.reads = 0

    def finditer(self, *args: Any, **kwargs: Any) -> Any:
        self.reads += 1
        return self._pattern.finditer(*args, **kwargs)

    def search(self, *args: Any, **kwargs: Any) -> Any:
        self.reads += 1
        return self._pattern.search(*args, **kwargs)

    def sub(self, *args: Any, **kwargs: Any) -> Any:
        self.reads += 1
        return self._pattern.sub(*args, **kwargs)


def test_the_elements_above_the_comment_lines_are_read_in_one_pass(monkeypatch) -> None:
    """Counting the reads, not the clock: the count does not grow with the comment lines."""
    opened = '<details title="x>\nThe defect still applies and is not\n'

    def reads(count: int) -> int:
        body = opened + '<!-- marker -->\n' * count + _APPENDED
        elements = _CountingPattern(lane._ELEMENT_TAG_RE)
        starts = _CountingPattern(lane._TAG_START_RE)
        monkeypatch.setattr(lane, '_ELEMENT_TAG_RE', elements)
        monkeypatch.setattr(lane, '_TAG_START_RE', starts)
        assert lane._acknowledgement_end(body) is None
        return elements.reads + starts.reads

    assert reads(5) > 0
    assert reads(100) == reads(5)


def test_many_comment_lines_do_not_multiply_the_text_read(monkeypatch) -> None:
    """The text read while finding comments stays linear in the body, not comments times text."""
    read: list[int] = []
    pairing = lane._backtick_pairing

    def counted(text: str, base: int = 0) -> tuple[list[tuple[int, int]], list[int | None], list[int]]:
        read.append(len(text))
        return cast(tuple[list[tuple[int, int]], list[int | None], list[int]], pairing(text, base=base))

    monkeypatch.setattr(lane, '_backtick_pairing', counted)
    for body in (
        '\n'.join('<!-- marker -->' for _ in range(200)) + '\n' + _APPENDED,
        '<!-- marker -->' * 200 + ' ' + _APPENDED,
    ):
        read.clear()
        lane._acknowledgement_end(body)
        assert read
        assert sum(read) <= 10 * len(body)


def test_a_backtick_run_the_point_has_passed_still_quotes_the_next_comment() -> None:
    """The crafted text keeps its visible sentence; the two controls keep their answers."""
    assert lane._acknowledgement_end(_CRAFTED_QUOTE) is None
    assert lane._acknowledgement_end(_CONTROL_REFUSED) is None
    assert lane._acknowledgement_end(_CONTROL_READ) is not None
    assert _verdict('', _resolved_thread(f'The guard still applies.\n\n{_CRAFTED_QUOTE}'))['reason'] == (
        'thread_concern_remains'
    )


def test_two_equal_length_code_spans_on_one_line_keep_their_pairing() -> None:
    """A consumed closing run does not open the next span; only the truly quoted comments stay."""
    text = '`a<!--x-->` <!--y--> `b<!--z-->`'

    assert lane._without_html_comments(text) == '`a<!--x-->` ' + (' ' * len('<!--y-->')) + ' `b<!--z-->`'


def test_a_backtick_inside_a_blanked_html_comment_does_not_pair_with_visible_code() -> None:
    """Removing an HTML comment removes its backtick from both pairings."""
    body = 'Still applies.\nAddressed in commit abcdef1.\n<!-- ` --> `<!-- that is not correct -->`'

    assert lane._acknowledgement_end(body) is None


class _CountingRuns(list):
    """A list of backtick runs that counts every run looked at."""

    def __init__(self, runs: list[tuple[int, int]], counter: list[int]) -> None:
        super().__init__(runs)
        self._counter = counter

    def __getitem__(self, index: Any) -> Any:
        self._counter[0] += 1
        return super().__getitem__(index)

    def __iter__(self) -> Any:
        for run in super().__iter__():
            self._counter[0] += 1
            yield run


def test_the_backtick_runs_looked_at_grow_no_faster_than_the_length_of_the_text(monkeypatch) -> None:
    """Counted, not timed: many comments over many lines and many in one line both stay linear."""
    pairing = lane._backtick_pairing

    def measure(text: str) -> int:
        counter = [0]

        def counted(text_part: str, base: int = 0) -> tuple[list[tuple[int, int]], list[int | None], list[int]]:
            runs, next_equal, next_paired = pairing(text_part, base=base)
            return cast(list[tuple[int, int]], _CountingRuns(runs, counter)), next_equal, next_paired

        with monkeypatch.context() as context:
            context.setattr(lane, '_backtick_pairing', counted)
            lane._without_html_comments(text)
        return counter[0]

    shapes = (
        lambda count: '\n'.join(f'<!-- marker {index} --> `x` y `z`' for index in range(count)),
        lambda count: ''.join(f'<!-- marker {index} --> `x` y `z` ' for index in range(count)),
    )
    for shape in shapes:
        small = measure(shape(25))
        large = measure(shape(100))
        assert small > 0
        assert large <= 5 * small


def test_the_sample_above_a_comment_line_negates_only_through_its_unended_negation() -> None:
    """The control ends the negation of the sample with a full stop, and takes the comment line out."""
    ended = _UNENDED_SAMPLE.replace('if not ready:', 'It is not ready.')

    assert _verdict('', _resolved_thread(_UNENDED_SAMPLE + _APPENDED))['reason'] == 'thread_concern_remains'
    assert _verdict('', _resolved_thread(ended + _APPENDED))['reason'] == 'all_handled'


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
