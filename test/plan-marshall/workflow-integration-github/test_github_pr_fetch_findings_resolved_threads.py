# SPDX-License-Identifier: FSL-1.1-ALv2
"""``github_pr.cmd_fetch_findings``: what a review bot says in a resolved thread.

A resolved thread is handled, so its comments file nothing. A review bot's reply in it is
the exception: unless the reply only acknowledges the fix, it states that something is still
open, and it becomes one pending ``pr-comment`` finding — whether or not the provider says
when the thread was resolved, and however often the pull request is fetched.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_github_pr_fetch_findings import _findings_core, _patch_provider, _run_fetch, query_findings

resolve_finding = _findings_core.resolve_finding

_BOT = 'coderabbitai'
_OPENING = 'The retry path dereferences the handle without a guard.'
_STILL_APPLIES = 'This still applies: the guard is missing on the retry path.'
_ACKNOWLEDGEMENT = '✅ Addressed in commit abc1234'


def _comment(comment_id: str, author: str, body: str, *, resolved: bool = True, **extra: Any) -> dict[str, Any]:
    return {
        'id': comment_id,
        'author': author,
        'thread_id': 'PRRT_9',
        'kind': 'inline',
        'body': body,
        'path': 'src/a.py',
        'line': 10,
        'resolved': resolved,
        **extra,
    }


def _pr_comment_findings(plan_id: str) -> list[dict[str, Any]]:
    return list(query_findings(plan_id, finding_type='pr-comment')['findings'])


@pytest.mark.parametrize(
    ('author', 'reply', 'filed'),
    [
        (_BOT, _STILL_APPLIES, 1),
        (_BOT, _ACKNOWLEDGEMENT, 0),
        (_BOT, f'{_ACKNOWLEDGEMENT}. The same guard is missing on the pull path.', 1),
        ('alice', _STILL_APPLIES, 0),
    ],
    ids=['bot-still-applies', 'bot-acknowledgement', 'bot-acknowledgement-and-new-point', 'person-still-applies'],
)
def test_a_bot_reply_in_a_resolved_thread_is_one_pending_finding_unless_it_only_acknowledges(
    plan_context, monkeypatch, request, author: str, reply: str, filed: int
) -> None:
    """The variables are who replies and what the reply says; the thread and the fetches are the same."""
    plan_id = f'gh-pr-resolved-reply-{request.node.callspec.id}'
    _patch_provider(monkeypatch, [_comment('o1', _BOT, _OPENING), _comment('r1', author, reply)])

    first = _run_fetch(201, plan_id)
    second = _run_fetch(201, plan_id)

    findings = _pr_comment_findings(plan_id)
    assert (first['count_stored'], second['count_stored']) == (filed, 0), (first, second)
    assert second['count_skipped_duplicate'] == filed
    assert [finding.get('resolution') for finding in findings] == ['pending'] * filed, findings
    assert all('comment_id: r1' in finding['detail'] for finding in findings)
    assert first['producer_mismatch_hash_id'] is None
    assert second['producer_mismatch_hash_id'] is None
    assert 'post_resolution_followups' not in first


@pytest.mark.parametrize(
    ('stamps', 'filed'),
    [
        ({}, 1),
        ({'thread_resolved_at': '2026-08-25T12:00:00Z', 'created_at': '2026-08-25T13:00:00Z'}, 1),
        ({'thread_resolved_at': '2026-08-25T12:00:00Z', 'created_at': '2026-08-25T11:00:00Z'}, 0),
    ],
    ids=['resolution-time-unknown', 'posted-after-the-resolution', 'posted-before-the-resolution'],
)
def test_a_bot_reply_is_left_out_only_when_it_is_shown_to_precede_the_resolution(
    plan_context, monkeypatch, request, stamps: dict[str, Any], filed: int
) -> None:
    """The only variable is what the record says about when the thread was resolved."""
    plan_id = f'gh-pr-resolved-stamps-{request.node.callspec.id}'
    _patch_provider(monkeypatch, [_comment('o1', _BOT, _OPENING), _comment('r1', _BOT, _STILL_APPLIES, **stamps)])

    result = _run_fetch(202, plan_id)

    assert result['count_stored'] == filed, result
    assert len(_pr_comment_findings(plan_id)) == filed
    assert result['producer_mismatch_hash_id'] is None


@pytest.mark.parametrize(
    ('edited_body', 'updated'),
    [
        (_OPENING, 0),
        (f'{_OPENING}\n\n{_ACKNOWLEDGEMENT}', 0),
        (f'{_OPENING}\n\nThe pull path has the same defect.', 1),
    ],
    ids=['not-edited', 'acknowledgement-appended', 'new-point-appended'],
)
def test_an_edited_opening_comment_in_a_resolved_thread_rewrites_its_own_finding(
    plan_context, monkeypatch, request, edited_body: str, updated: int
) -> None:
    """The only variable is what the bot's opening comment says after the thread was resolved."""
    plan_id = f'gh-pr-resolved-opening-{request.node.callspec.id}'
    stamp: dict[str, Any] = {'created_at': '2026-08-25T10:00:00Z', 'updated_at': '2026-08-25T10:00:00Z'}
    _patch_provider(monkeypatch, [_comment('o1', _BOT, _OPENING, resolved=False, **stamp)])
    filed = _run_fetch(203, plan_id)
    if edited_body != _OPENING:
        stamp = {**stamp, 'updated_at': '2026-08-25T14:00:00Z'}
    _patch_provider(monkeypatch, [_comment('o1', _BOT, edited_body, **stamp)])

    after = _run_fetch(203, plan_id)
    again = _run_fetch(203, plan_id)

    findings = _pr_comment_findings(plan_id)
    assert filed['count_stored'] == 1, filed
    assert (after['count_stored'], after['count_updated_edited']) == (0, updated), after
    assert (again['count_stored'], again['count_updated_edited']) == (0, 0), again
    assert len(findings) == 1, findings
    assert after['producer_mismatch_hash_id'] is None


#: Statements that name several commits, and whether each only acknowledges the fix. The
#: range form is the reviewer's own; an HTML comment line stands above it in its comments.
_SEVERAL_COMMITS = {
    'range': ('✅ Addressed in commits eee04d2 to c5429c2', True),
    'range-with-backticks': ('Addressed in commits `eee04d2` to `c5429c2`.', True),
    'range-of-full-ids': (f'Addressed in commits {"a1" * 20} to {"b2" * 20}', True),
    'list': ('Fixed in commits eee04d2, abc1234 and c5429c2. Thanks!', True),
    'list-ending-in-a-comma': ('Fixed in commits eee04d2, abc1234,', True),
    'one-commit-after-the-plural': ('Addressed in commits eee04d2', True),
    'range-to-a-word': ('Addressed in commits eee04d2 to come', False),
    'range-to-a-word-of-hex-letters': ('Addressed in commits eee04d2 to cafe', False),
    'list-holding-a-word': ('Addressed in commits eee04d2, later and c5429c2', False),
    'range-after-the-singular': ('Addressed in commit eee04d2 to c5429c2', False),
    'negated': ('Not addressed in commits eee04d2 to c5429c2', False),
    'led-up-to-by-another-word': ('Partly addressed in commits eee04d2 to c5429c2', False),
    'questioned': ('Addressed in commits eee04d2 to c5429c2?', False),
    'struck-through': ('~~Addressed in commits eee04d2 to c5429c2~~', False),
    'taken-back': ('Addressed in commits eee04d2 to c5429c2 only partially', False),
    'one-commit-questioned': ('Addressed in commit eee04d2?', False),
    'one-commit-struck-through': ('~~Addressed in commit eee04d2~~', False),
    'other-text-beside-it': ('Addressed in commits eee04d2 to c5429c2. The pull path is open.', False),
}


@pytest.mark.parametrize('statement', _SEVERAL_COMMITS)
def test_a_reply_that_names_several_commits_files_nothing_only_when_it_is_an_acknowledgement(
    plan_context, monkeypatch, statement: str
) -> None:
    """The only variable is the wording of the bot's reply in the resolved thread."""
    reply, acknowledges = _SEVERAL_COMMITS[statement]
    _patch_provider(monkeypatch, [_comment('o1', _BOT, _OPENING), _comment('r1', _BOT, reply)])

    result = _run_fetch(205, f'gh-pr-several-commits-reply-{statement}')

    assert result['count_stored'] == (0 if acknowledges else 1), result


@pytest.mark.parametrize('statement', _SEVERAL_COMMITS)
def test_a_handled_finding_is_reopened_only_when_the_line_appended_to_it_is_no_acknowledgement(
    plan_context, monkeypatch, statement: str
) -> None:
    """The only variable is the last line that the bot's edit adds to its opening comment."""
    plan_id = f'gh-pr-several-commits-opening-{statement}'
    appended, acknowledges = _SEVERAL_COMMITS[statement]
    stamp: dict[str, Any] = {'created_at': '2026-08-25T10:00:00Z', 'updated_at': '2026-08-25T10:00:00Z'}
    _patch_provider(monkeypatch, [_comment('o1', _BOT, _OPENING, resolved=False, **stamp)])
    _run_fetch(206, plan_id)
    [filed] = _pr_comment_findings(plan_id)
    resolve_finding(plan_id, filed['hash_id'], 'accepted', detail='handled by the run')
    edited = f'{_OPENING}\n\n<!-- cr-comment:v1:0123456789abcdef -->\n\n{appended}'
    _patch_provider(monkeypatch, [_comment('o1', _BOT, edited, **{**stamp, 'updated_at': '2026-08-25T14:00:00Z'})])

    after = _run_fetch(206, plan_id)

    [finding] = _pr_comment_findings(plan_id)
    assert after['count_updated_edited'] == (0 if acknowledges else 1), after
    assert finding['resolution'] == ('accepted' if acknowledges else 'pending'), finding


def test_an_opening_comment_first_seen_in_a_resolved_thread_files_nothing(plan_context, monkeypatch) -> None:
    """The control is the same comment in a thread that is not resolved."""
    _patch_provider(monkeypatch, [_comment('o1', _BOT, _OPENING)])
    resolved = _run_fetch(204, 'gh-pr-resolved-opening-first-seen')
    _patch_provider(monkeypatch, [_comment('o1', _BOT, _OPENING, resolved=False)])
    unresolved = _run_fetch(204, 'gh-pr-unresolved-opening-first-seen')

    assert (resolved['count_stored'], resolved['count_skipped_noise']) == (0, 1), resolved
    assert unresolved['count_stored'] == 1, unresolved
