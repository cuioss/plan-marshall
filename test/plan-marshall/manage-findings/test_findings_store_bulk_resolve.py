# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the bulk resolve by producer and category (``bulk_resolve_findings``).

The verb selects the pending findings of one producer and one category (and,
optionally, one finding type), resolves them, and reports the resolved count
together with the population it was drawn from — so a zero states whether
nothing matched the selector or nothing among the matches was still pending.
It refuses an empty selector and never touches a finding of another producer or
category.
"""

from unittest.mock import patch

import pytest
from _cli_invoker import run_main
from toon_parser import parse_toon

from conftest import load_script_module

_mod = load_script_module('plan-marshall', 'manage-findings', 'manage-findings.py', 'manage_findings_bulk_resolve')


def _issue(**overrides):
    """A parsed build issue, for the store-path test that seeds through the auto-store."""
    from _build_parse import Issue

    fields = {
        'file': 'src/Main.py',
        'line': 10,
        'message': 'Compile failed: missing import',
        'severity': 'error',
        'category': 'compilation',
    }
    fields.update(overrides)
    return Issue(**fields)


def _seed(
    plan_id,
    *,
    producer,
    category,
    finding_type='build-error',
    title='a finding',
    resolution=None,
    detail='seeded',
):
    from _findings_core import add_finding, resolve_finding

    added = add_finding(
        plan_id=plan_id,
        finding_type=finding_type,
        title=title,
        detail=detail,
        module=producer,
        rule=category,
    )
    assert added['status'] == 'success', added
    if resolution is not None:
        resolved = resolve_finding(plan_id, added['hash_id'], resolution)
        assert resolved['status'] == 'success', resolved
    return added['hash_id']


def _records(plan_id):
    from _findings_core import query_findings

    return query_findings(plan_id)['findings']


class TestBulkResolveSelection:
    """Only pending findings of the named producer and category are resolved."""

    def test_resolves_only_pending_findings_of_the_named_producer_and_category(self, plan_context):
        from _findings_core import bulk_resolve_findings

        plan_id = plan_context.plan_id
        _seed(plan_id, producer='python', category='compilation', title='first')
        _seed(plan_id, producer='python', category='compilation', title='second')
        _seed(plan_id, producer='python', category='compilation', title='already fixed', resolution='fixed')
        _seed(plan_id, producer='pyright', category='compilation', title='other producer')
        _seed(plan_id, producer='python', category='type_error', title='other category')

        result = bulk_resolve_findings(
            plan_id=plan_id,
            producer='python',
            category='compilation',
            to_resolution='fixed',
            detail='bulk triaged after a noisy run',
        )

        assert result['status'] == 'success', result
        assert result['resolved_count'] == 2
        assert result['matched_count'] == 3
        assert result['pending_count'] == 2
        assert result['empty_reason'] is None

        by_title = {record['title']: record for record in _records(plan_id)}
        assert by_title['first']['resolution'] == 'fixed'
        assert by_title['second']['resolution'] == 'fixed'
        assert by_title['first']['resolution_detail'] == 'bulk triaged after a noisy run'
        assert by_title['already fixed']['resolution'] == 'fixed'
        assert by_title['other producer']['resolution'] == 'pending'
        assert by_title['other category']['resolution'] == 'pending'

    def test_a_missing_producer_or_category_on_a_record_never_matches(self, plan_context):
        from _findings_core import add_finding, bulk_resolve_findings

        plan_id = plan_context.plan_id
        added = add_finding(plan_id=plan_id, finding_type='build-error', title='unattributed', detail='d')
        assert added['status'] == 'success'

        result = bulk_resolve_findings(
            plan_id=plan_id,
            producer='python',
            category='compilation',
            to_resolution='fixed',
        )

        assert result['status'] == 'success'
        assert result['resolved_count'] == 0
        assert result['matched_count'] == 0
        assert _records(plan_id)[0]['resolution'] == 'pending'

    def test_the_finding_type_narrows_the_selection(self, plan_context):
        from _findings_core import bulk_resolve_findings

        plan_id = plan_context.plan_id
        _seed(plan_id, producer='python', category='style', finding_type='lint-issue', title='lint')
        _seed(plan_id, producer='python', category='style', finding_type='build-error', title='build')

        result = bulk_resolve_findings(
            plan_id=plan_id,
            producer='python',
            category='style',
            to_resolution='fixed',
            finding_type='lint-issue',
        )

        assert result['status'] == 'success'
        assert result['resolved_count'] == 1
        by_title = {record['title']: record for record in _records(plan_id)}
        assert by_title['lint']['resolution'] == 'fixed'
        assert by_title['build']['resolution'] == 'pending'


class TestBulkResolvePopulation:
    """A zero states whether nothing matched or nothing was pending."""

    def test_reports_none_matched_for_an_unknown_selector(self, plan_context):
        from _findings_core import bulk_resolve_findings

        result = bulk_resolve_findings(
            plan_id=plan_context.plan_id,
            producer='python',
            category='compilation',
            to_resolution='fixed',
        )

        assert result['status'] == 'success'
        assert result['resolved_count'] == 0
        assert result['matched_count'] == 0
        assert result['pending_count'] == 0
        assert result['empty_reason'] == 'none_matched'

    def test_reports_none_pending_when_every_match_is_already_resolved(self, plan_context):
        from _findings_core import bulk_resolve_findings

        plan_id = plan_context.plan_id
        _seed(plan_id, producer='python', category='compilation', title='first', resolution='fixed')
        _seed(plan_id, producer='python', category='compilation', title='second', resolution='suppressed')

        result = bulk_resolve_findings(
            plan_id=plan_id,
            producer='python',
            category='compilation',
            to_resolution='fixed',
        )

        assert result['status'] == 'success'
        assert result['resolved_count'] == 0
        assert result['matched_count'] == 2
        assert result['pending_count'] == 0
        assert result['empty_reason'] == 'none_pending'


class TestBulkResolveRefusals:
    """An empty selector and an invalid resolution are refused, writing nothing."""

    @pytest.mark.parametrize('producer,category', [('', 'compilation'), ('python', ''), (None, 'compilation')])
    def test_refuses_an_empty_selector(self, plan_context, producer, category):
        from _findings_core import bulk_resolve_findings

        plan_id = plan_context.plan_id
        _seed(plan_id, producer='python', category='compilation')

        result = bulk_resolve_findings(
            plan_id=plan_id,
            producer=producer,
            category=category,
            to_resolution='fixed',
        )

        assert result['status'] == 'error'
        assert result['error'] == 'empty_selector'
        assert _records(plan_id)[0]['resolution'] == 'pending'

    def test_refuses_a_blank_producer(self, plan_context):
        from _findings_core import bulk_resolve_findings

        result = bulk_resolve_findings(
            plan_id=plan_context.plan_id,
            producer='   ',
            category='compilation',
            to_resolution='fixed',
        )

        assert result['status'] == 'error'
        assert result['error'] == 'empty_selector'

    def test_refuses_an_invalid_resolution(self, plan_context):
        from _findings_core import bulk_resolve_findings

        plan_id = plan_context.plan_id
        _seed(plan_id, producer='python', category='compilation')

        result = bulk_resolve_findings(
            plan_id=plan_id,
            producer='python',
            category='compilation',
            to_resolution='bogus',
        )

        assert result['status'] == 'error'
        assert 'Invalid resolution' in result['message']
        assert _records(plan_id)[0]['resolution'] == 'pending'

    def test_refuses_a_target_equal_to_the_source_state(self, plan_context):
        """Writing pending over pending is not a resolution and must not count as one."""
        from _findings_core import bulk_resolve_findings

        plan_id = plan_context.plan_id
        _seed(plan_id, producer='python', category='compilation')

        result = bulk_resolve_findings(
            plan_id=plan_id,
            producer='python',
            category='compilation',
            to_resolution='pending',
            detail='should not be stamped',
        )

        assert result['status'] == 'error'
        assert result['error'] == 'redundant_resolution'
        record = _records(plan_id)[0]
        assert record['resolution'] == 'pending'
        assert record.get('resolution_detail') is None

    def test_a_padded_selector_matches_nothing_rather_than_a_stored_value(self, plan_context):
        """The blank check strips; the comparison does not."""
        from _findings_core import bulk_resolve_findings

        plan_id = plan_context.plan_id
        _seed(plan_id, producer='python', category='compilation')

        result = bulk_resolve_findings(
            plan_id=plan_id,
            producer=' python ',
            category='compilation',
            to_resolution='fixed',
        )

        assert result['status'] == 'success'
        assert result['resolved_count'] == 0
        assert result['matched_count'] == 0
        assert _records(plan_id)[0]['resolution'] == 'pending'

    def test_refuses_an_unknown_finding_type(self, plan_context):
        from _findings_core import bulk_resolve_findings

        result = bulk_resolve_findings(
            plan_id=plan_context.plan_id,
            producer='python',
            category='compilation',
            to_resolution='fixed',
            finding_type='not-a-type',
        )

        assert result['status'] == 'error'
        assert 'Invalid finding type' in result['message']


class TestBulkResolvePartialWrite:
    """A per-record write failure never loses the records that did change."""

    def test_a_corrupt_sibling_file_does_not_block_the_selection(self, plan_context):
        """A malformed lint store must not stop a build-error bulk resolve."""
        from _build_shared import _store_build_findings
        from _findings_core import bulk_resolve_findings, get_findings_dir

        plan_id = plan_context.plan_id
        _store_build_findings(
            plan_id=plan_id,
            tool_name='python',
            issues=[_issue(message='compile one')],
            command_str='verify',
        )
        _store_build_findings(
            plan_id=plan_id,
            tool_name='python',
            issues=[_issue(message='style one', line=20, severity='warning', category='lint_error')],
            command_str='verify',
        )
        corrupt = get_findings_dir(plan_id) / 'lint-issue.jsonl'
        corrupt.write_text('{not json\n')

        result = bulk_resolve_findings(
            plan_id=plan_id,
            producer='python',
            category='compilation',
            to_resolution='fixed',
        )

        assert result['status'] == 'success'
        assert result['resolved_count'] == 1
        assert result['corrupt_files'] == ['lint-issue.jsonl']

    def test_a_partial_write_failure_still_reports_the_changes(self, plan_context):
        from _build_shared import _store_build_findings
        from _findings_core import bulk_resolve_findings
        from _findings_core import update_jsonl as real_update

        plan_id = plan_context.plan_id
        _store_build_findings(
            plan_id=plan_id,
            tool_name='python',
            issues=[_issue(message='compile one')],
            command_str='verify',
        )
        _store_build_findings(
            plan_id=plan_id,
            tool_name='python',
            issues=[_issue(message='style one', line=20, severity='warning', category='lint_error')],
            command_str='verify',
        )

        def flaky_update(path, hash_id, updates):
            if 'lint-issue' in str(path):
                raise OSError('read-only store')
            return real_update(path, hash_id, updates)

        with patch('_findings_core.update_jsonl', side_effect=flaky_update):
            result = bulk_resolve_findings(
                plan_id=plan_id,
                producer='python',
                category='lint_error',
                to_resolution='fixed',
                detail='bulk triaged',
            )

        assert result['status'] == 'success'
        assert result['resolved_count'] == 0
        assert result['rejected_count'] == 1
        assert result['empty_reason'] == 'resolve_failed'

    def test_a_mixed_success_and_failure_keeps_the_successful_change(self, plan_context):
        """One rejected record must not discard the record that did resolve."""
        from _findings_core import bulk_resolve_findings
        from _findings_core import update_jsonl as real_update

        plan_id = plan_context.plan_id
        first = _seed(plan_id, producer='python', category='compilation', title='first')
        second = _seed(plan_id, producer='python', category='compilation', title='second')

        def flaky_update(path, hash_id, updates):
            if hash_id == second:
                raise OSError('read-only record')
            return real_update(path, hash_id, updates)

        with patch('_findings_core.update_jsonl', side_effect=flaky_update):
            result = bulk_resolve_findings(
                plan_id=plan_id,
                producer='python',
                category='compilation',
                to_resolution='fixed',
                detail='bulk triaged',
            )

        assert result['resolved_count'] == 1
        assert result['rejected_count'] == 1
        assert result['hash_ids'] == [first]
        assert result['empty_reason'] is None
        by_title = {record['title']: record for record in _records(plan_id)}
        assert by_title['first']['resolution'] == 'fixed'
        assert by_title['second']['resolution'] == 'pending'


class TestBulkResolveCli:
    """The verb is reachable through the script's own argparse surface."""

    def _run_main(self, monkeypatch, capsys, argv):
        return run_main(_mod, monkeypatch, capsys, argv)

    def test_cli_resolves_and_reports_the_population(self, plan_context, monkeypatch, capsys):
        plan_id = plan_context.plan_id
        _seed(plan_id, producer='python', category='compilation', title='first')
        _seed(plan_id, producer='python', category='compilation', title='second')

        code, out = self._run_main(
            monkeypatch,
            capsys,
            [
                'bulk-resolve',
                '--plan-id',
                plan_id,
                '--producer',
                'python',
                '--category',
                'compilation',
                '--resolution',
                'fixed',
                '--detail',
                'bulk triaged',
            ],
        )

        assert code == 0
        payload = parse_toon(out)
        assert payload['status'] == 'success'
        assert payload['resolved_count'] == 2
        assert payload['matched_count'] == 2

    def test_cli_refuses_an_empty_selector(self, plan_context, monkeypatch, capsys):
        code, out = self._run_main(
            monkeypatch,
            capsys,
            ['bulk-resolve', '--plan-id', plan_context.plan_id, '--resolution', 'fixed'],
        )

        assert code == 0
        payload = parse_toon(out)
        assert payload['status'] == 'error'
        assert payload['error'] == 'empty_selector'
