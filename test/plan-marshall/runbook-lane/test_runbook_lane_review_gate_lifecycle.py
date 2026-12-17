#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The lifecycle's review-bot handling record feeds ``review-gate``'s counts.

The lifecycle emits its landing from a ``pr-comment`` findings store holding one
finding per provider comment. Passing ``--plan-id`` makes ``review-gate`` map each
parsed review-body finding to its source comment's recorded disposition, so a PR
with body findings all handled yields a measured ``review_body_findings_handled``
and drains complete. A run with no disposition record, an unreadable store, or one
undisposed finding stays ``unknown``/incomplete — never reported handled.
"""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Any, cast
from unittest.mock import patch

from conftest import get_skill_dir, load_script_module, parse_ns

lane = load_script_module('plan-marshall', 'runbook-lane', 'runbook_lane.py', 'runbook_lane_review_lifecycle_mod')
_inbox = load_script_module('plan-marshall', 'plan-orchestrator', '_orchestrator_inbox.py', 'lifecycle_landing_inbox')

_OUTSIDE_DIFF_BODY = (
    '**Actionable comments posted: 0**\n\n'
    '<details>\n<summary>⛔ Outside diff range comments (1)</summary><blockquote>\n'
    'the same guard exists in src/b.py\n'
    '</blockquote></details>\n'
)
_CLEAN_BODY = '**Actionable comments posted: 0**\n\nLGTM\n'

_EMIT_LANDING = get_skill_dir('plan-marshall', 'phase-6-finalize') / 'standards' / 'emit-landing.md'


def _review_body(body: str, *, comment_id: str = 'review-1', author: str = 'coderabbitai') -> dict[str, Any]:
    return {
        'kind': 'review_body',
        'id': comment_id,
        'thread_id': '',
        'author': author,
        'body': body,
        'path': '',
        'line': 0,
        'resolved': False,
        'created_at': '2026-11-07T10:00:00Z',
        'updated_at': '2026-11-07T10:00:00Z',
        'commit_id': 'a' * 40,
        'reply_to_id': '',
        'thread_reply': False,
    }


def _read(*comments: dict[str, Any]) -> dict[str, Any]:
    return {
        'status': 'success',
        'operation': 'pr_comments',
        'provider': 'github',
        'pr_number': 7,
        'total': len(comments),
        'unresolved': 0,
        'complete': True,
        'connections': [],
        'comments': list(comments),
    }


def _write_finding(
    plan_context: Any,
    plan_id: str,
    *,
    comment_id: str = 'review-1',
    edit_term: str = '2026-11-07T10:00:00Z',
    **overrides: Any,
) -> None:
    record: dict[str, Any] = {
        'hash_id': 'aa0001',
        'type': 'pr-comment',
        'title': 'PR #7 review_body comment by coderabbitai (review-1)',
        'detail': f'pr_number: 7\nkind: review_body\ncomment_id: {comment_id}\nedit_term: {edit_term}',
        'kind': 'review_body',
        'bot_kind': 'coderabbit',
        'author': 'coderabbitai',
        'resolution': 'fixed',
        'resolution_detail': 'fixed in code',
        'fix_commit_sha': 'abc1234',
    }
    record.update(overrides)
    path = plan_context.plan_dir_for(plan_id) / 'artifacts' / 'findings' / 'pr-comment.jsonl'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(record) + '\n')


def _verdict(read: dict[str, Any], *, plan_id: str | None = None) -> dict[str, Any]:
    argv = ['review-gate', '--pr-number', '7']
    if plan_id is not None:
        argv += ['--plan-id', plan_id]
    with patch.object(lane, '_read_review_surfaces', return_value=read):
        result = lane.cmd_review_gate(parse_ns('plan-marshall', 'runbook-lane', 'runbook_lane.py', *argv))
    return cast(dict[str, Any], result)


def test_all_handled_body_findings_are_measured_and_admit_the_merge(plan_context):
    _write_finding(plan_context, plan_context.plan_id, fix_commit_sha='abc1234')
    read = _read(_review_body(_OUTSIDE_DIFF_BODY))

    verdict = _verdict(read, plan_id=plan_context.plan_id)

    assert verdict['review_body_findings_total'] == 1
    assert verdict['review_body_findings_handled'] == 1
    assert verdict['review_body_findings_handled_complete'] is True
    assert verdict['merge_allowed'] is True
    assert verdict['reason'] == 'all_handled'


def test_the_same_review_without_the_store_disposition_is_undisposed_and_incomplete(plan_context):
    """Matched control: the only variable is the lifecycle disposition record."""
    read = _read(_review_body(_OUTSIDE_DIFF_BODY))
    without_record = _verdict(read, plan_id=plan_context.plan_id)
    _write_finding(plan_context, plan_context.plan_id, fix_commit_sha='abc1234')
    with_record = _verdict(read, plan_id=plan_context.plan_id)

    assert without_record['review_body_findings_total'] == with_record['review_body_findings_total'] == 1
    assert without_record['review_body_findings_handled_complete'] is False
    assert without_record['merge_allowed'] is False
    assert without_record['reason'] == 'body_findings_undisposed'
    assert with_record['review_body_findings_handled_complete'] is True
    assert with_record['merge_allowed'] is True
    assert with_record['reason'] == 'all_handled'


def test_a_stated_reason_resolution_is_real_evidence(plan_context):
    _write_finding(plan_context, plan_context.plan_id, resolution='accepted', resolution_detail='deliberate design')

    verdict = _verdict(_read(_review_body(_OUTSIDE_DIFF_BODY)), plan_id=plan_context.plan_id)

    assert verdict['review_body_findings_handled_complete'] is True
    assert verdict['review_body_findings_handled'] == 1


def test_one_undisposed_body_finding_stays_incomplete_and_the_landing_claims_no_handled_count(plan_context):
    """A partial count is never a handled claim: the landing writes unknown while incomplete."""
    _write_finding(plan_context, plan_context.plan_id, comment_id='review-1', fix_commit_sha='abc1234')
    _write_finding(
        plan_context,
        plan_context.plan_id,
        hash_id='aa0002',
        comment_id='review-2',
        resolution='pending',
    )
    read = _read(
        _review_body(_OUTSIDE_DIFF_BODY, comment_id='review-1'),
        _review_body(_OUTSIDE_DIFF_BODY, comment_id='review-2'),
    )

    verdict = _verdict(read, plan_id=plan_context.plan_id)

    assert verdict['review_body_findings_total'] == 2
    assert verdict['review_body_findings_handled'] == 1
    assert verdict['review_body_findings_handled_complete'] is False
    assert verdict['merge_allowed'] is False
    assert verdict['reason'] == 'body_findings_undisposed'
    assert [row['id'] for row in verdict['undisposed']] == ['outside-diff-2']


def test_a_run_with_no_disposition_record_keeps_handled_unknown(plan_context):
    read = _read(_review_body(_OUTSIDE_DIFF_BODY))

    verdict = _verdict(read, plan_id=plan_context.plan_id)

    assert verdict['review_body_findings_total'] == 1
    assert verdict['review_body_findings_handled_complete'] is False
    assert verdict['merge_allowed'] is False


def test_a_fixed_task_allocation_without_a_commit_is_not_completed_handling(plan_context):
    """A fixed disposition with only a task-allocation reason is not completed handling."""
    read = _read(_review_body(_OUTSIDE_DIFF_BODY))
    _write_finding(
        plan_context,
        plan_context.plan_id,
        fix_commit_sha='',
        resolution_detail='Fix allocated to task 4',
    )

    allocated = _verdict(read, plan_id=plan_context.plan_id)
    _write_finding(
        plan_context,
        plan_context.plan_id,
        hash_id='aa0005',
        fix_commit_sha='abc1234',
        resolution_detail='Fix allocated to task 4',
    )
    completed = _verdict(read, plan_id=plan_context.plan_id)

    assert allocated['review_body_findings_handled_complete'] is False
    assert allocated['merge_allowed'] is False
    assert completed['review_body_findings_handled_complete'] is True
    assert completed['merge_allowed'] is True


def test_a_raw_body_change_without_a_timestamp_cannot_keep_the_disposition(plan_context):
    """The missing-timestamp identity also binds the raw body the parser reads."""
    import github_ops

    raw_body = _OUTSIDE_DIFF_BODY
    flattened = github_ops.flatten_comment_body(raw_body)
    edit_term = 'sha256:' + hashlib.sha256(flattened.encode('utf-8')).hexdigest()
    comment = _review_body(raw_body)
    comment['updated_at'] = ''
    read = _read(comment)
    _write_finding(
        plan_context,
        plan_context.plan_id,
        edit_term=edit_term,
        raw_input={'body': 'different raw body'},
    )

    stale = _verdict(read, plan_id=plan_context.plan_id)
    _write_finding(
        plan_context,
        plan_context.plan_id,
        hash_id='aa0006',
        edit_term=edit_term,
        raw_input={'body': raw_body},
    )
    current = _verdict(read, plan_id=plan_context.plan_id)

    assert stale['review_body_findings_handled_complete'] is False
    assert stale['merge_allowed'] is False
    assert current['review_body_findings_handled_complete'] is True
    assert current['merge_allowed'] is True


def test_a_pr_with_zero_body_findings_measures_zero_unchanged(plan_context):
    verdict = _verdict(_read(_review_body(_CLEAN_BODY)), plan_id=plan_context.plan_id)

    assert verdict['review_body_findings_total'] == 0
    assert verdict['review_body_findings_handled'] == 0
    assert verdict['review_body_findings_handled_complete'] is True
    assert verdict['merge_allowed'] is True


def test_an_unreadable_findings_store_is_an_incomplete_read_not_a_clean_zero(plan_context, monkeypatch):
    import _findings_core

    monkeypatch.setattr(
        _findings_core,
        'query_findings',
        lambda *args, **kwargs: {'status': 'error', 'error': 'findings_store_unreadable'},
    )

    verdict = _verdict(_read(_review_body(_OUTSIDE_DIFF_BODY)), plan_id=plan_context.plan_id)

    assert verdict['plan_findings_read_error'] == 'findings_store_unreadable'
    assert verdict['review_body_findings_handled_complete'] is False
    assert verdict['merge_allowed'] is False


_FACT_SAMPLES: dict[str, str] = {
    'schema': 'landing-facts/1',
    'plan_id': 'lifecycle-plan',
    'pr': '#7',
    'merge_state': 'merged',
    'cleanup_owed': 'false',
    'deliverables_total': '1',
    'deliverables_done': '1',
    'total_tokens': '10',
    'steps': 'emit-landing:done',
    'harness': 'opencode',
    'model': 'deepseek-v4.1-flash/high',
    'effort': 'high',
    'plugin_version': '0.1',
    'unresolved_review_threads': '0',
    'review_body_findings_total': '1',
    'review_body_findings_handled': '1',
    'sonar_open_new_issues': 'n/a',
}


def _facts_landing(handled: str, total: str = '1') -> str:
    unmapped = [key for key in _inbox.LANDING_REQUIRED_KEYS if key not in _FACT_SAMPLES]
    assert not unmapped, f'LANDING_REQUIRED_KEYS carries {unmapped}, with no sample value in _FACT_SAMPLES'
    values = {key: _FACT_SAMPLES[key] for key in _inbox.LANDING_REQUIRED_KEYS}
    values['review_body_findings_total'] = total
    values['review_body_findings_handled'] = handled
    lines = [f'{key}={value}' for key, value in values.items()]
    return '```landing-facts\n' + '\n'.join(lines) + '\n```\n'


def test_the_drained_landing_completes_when_handled_is_measured_and_stays_incomplete_when_unknown():
    complete, missing = _inbox.check_landing_completeness(_facts_landing('1'))
    assert (complete, missing) == (True, [])

    incomplete, gap = _inbox.check_landing_completeness(_facts_landing('unknown'))
    assert incomplete is False
    assert gap == ['review_body_findings_handled']


def test_a_disposition_for_an_older_body_version_does_not_credit_the_edited_body(plan_context):
    """A stored disposition binds to the body version it handled; an edited body stays undisposed."""
    read = _read(_review_body(_OUTSIDE_DIFF_BODY))
    _write_finding(
        plan_context,
        plan_context.plan_id,
        edit_term='2026-01-01T00:00:00Z',
        fix_commit_sha='abc1234',
    )

    stale = _verdict(read, plan_id=plan_context.plan_id)
    _write_finding(
        plan_context,
        plan_context.plan_id,
        hash_id='aa0003',
        edit_term='2026-11-07T10:00:00Z',
        fix_commit_sha='abc1234',
    )
    current = _verdict(read, plan_id=plan_context.plan_id)

    assert stale['review_body_findings_handled_complete'] is False
    assert stale['merge_allowed'] is False
    assert stale['reason'] == 'body_findings_undisposed'
    assert current['review_body_findings_handled_complete'] is True
    assert current['merge_allowed'] is True


def test_an_import_failure_of_the_findings_reader_is_reported_and_incomplete(plan_context, monkeypatch):
    monkeypatch.setitem(sys.modules, '_findings_core', None)

    verdict = _verdict(_read(_review_body(_OUTSIDE_DIFF_BODY)), plan_id=plan_context.plan_id)

    assert 'could not be imported' in verdict['plan_findings_read_error']
    assert verdict['review_body_findings_handled_complete'] is False
    assert verdict['merge_allowed'] is False


def test_a_raised_findings_read_error_is_classified_and_incomplete(plan_context, monkeypatch):
    import _findings_core

    def _raise(*args: Any, **kwargs: Any) -> dict[str, Any]:
        raise OSError('store read exploded')

    monkeypatch.setattr(_findings_core, 'query_findings', _raise)

    verdict = _verdict(_read(_review_body(_OUTSIDE_DIFF_BODY)), plan_id=plan_context.plan_id)

    assert 'store read exploded' in verdict['plan_findings_read_error']
    assert verdict['review_body_findings_handled_complete'] is False
    assert verdict['merge_allowed'] is False


def test_a_finding_record_without_a_comment_id_is_ignored_not_treated_as_handled(plan_context):
    _write_finding(
        plan_context,
        plan_context.plan_id,
        detail='pr_number: 7\nkind: review_body\n',
        fix_commit_sha='abc1234',
    )

    verdict = _verdict(_read(_review_body(_OUTSIDE_DIFF_BODY)), plan_id=plan_context.plan_id)

    assert 'plan_findings_read_error' not in verdict
    assert verdict['review_body_findings_handled_complete'] is False
    assert verdict['merge_allowed'] is False


def test_emit_landing_documents_the_plan_id_source_and_all_edges():
    text = _EMIT_LANDING.read_text(encoding='utf-8')

    assert '--plan-id {plan_id}' in text
    assert 'pr-comment' in text
    assert 'review_body_findings_handled_complete' in text
    assert 'holds no disposition record for a parsed finding' in text
    assert 'body finding is still undisposed' in text
    assert 'write `unknown` for that key' in text
    assert 'created no PR' in text
    assert '`undecidable_read`' in text
    assert 'writes `unknown` at all three keys' in text
    assert 'write `n/a` at all three keys' in text
