# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the bound between parse and store on the build auto-store path.

Identical issues (same finding type, same normalised message signature, same
location) collapse into ONE finding that carries an occurrence count, and a
per-producer-and-command cap replaces the remaining distinct groups with ONE
summary finding that names how many issues were suppressed and why.

The cap and the summary's rule key are read from the production constants,
never repeated here, so a change to the stated limit cannot leave these tests
asserting a number the code no longer uses.
"""

import io
from contextlib import redirect_stdout
from unittest.mock import patch


def _issue(**overrides):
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


def _distinct_issues(count, prefix='', **overrides):
    return [_issue(message=f'{prefix}distinct failure {i}', **overrides) for i in range(count)]


def _stored_records(plan_id):
    from _findings_core import query_findings

    return query_findings(plan_id)['findings']


def _summary_records(plan_id):
    from _build_shared import BUILD_FINDINGS_CAP_RULE

    return [record for record in _stored_records(plan_id) if record.get('rule') == BUILD_FINDINGS_CAP_RULE]


class TestCollapseIdenticalIssues:
    """Identical issues collapse into one finding that counts its occurrences."""

    def test_duplicate_issues_collapse_to_one_finding_carrying_the_occurrence_count(self, plan_context):
        from _build_shared import _store_build_findings

        count_seen, count_stored, failures, bound = _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[_issue() for _ in range(3)],
            command_str='verify',
        )

        # Every parsed issue is represented in the store, so the producer
        # fidelity count agrees with what was parsed.
        assert (count_seen, count_stored, failures) == (3, 3, [])
        assert bound['grouped_issues'] == 2
        assert bound['suppressed_issues'] == 0

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 1
        assert records[0]['occurrence_count'] == 3

    def test_whitespace_variants_of_one_message_collapse(self, plan_context):
        from _build_shared import _store_build_findings

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[
                _issue(message='Compile failed:   missing import'),
                _issue(message='Compile failed: missing import'),
            ],
            command_str='verify',
        )

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 1
        assert records[0]['occurrence_count'] == 2

    def test_same_message_at_a_different_location_is_not_collapsed(self, plan_context):
        from _build_shared import _store_build_findings

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[_issue(line=10), _issue(line=11)],
            command_str='verify',
        )

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 2
        assert {record['occurrence_count'] for record in records} == {1}

    def test_same_message_of_a_different_finding_type_is_not_collapsed(self, plan_context):
        from _build_shared import _store_build_findings

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[_issue(category='compilation'), _issue(category='lint_error')],
            command_str='verify',
        )

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 2
        assert {record['type'] for record in records} == {'build-error', 'lint-issue'}

    def test_a_single_issue_is_stored_once_with_occurrence_count_one(self, plan_context):
        from _build_shared import _store_build_findings

        count_seen, count_stored, _, bound = _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[_issue()],
            command_str='verify',
        )

        assert (count_seen, count_stored) == (1, 1)
        assert bound['grouped_issues'] == 0
        records = _stored_records(plan_context.plan_id)
        assert len(records) == 1
        assert records[0]['occurrence_count'] == 1


class TestPerProducerAndCommandCap:
    """The cap is read from the stated constant and writes one visible summary."""

    def test_exactly_at_cap_stores_every_group_and_writes_no_summary(self, plan_context):
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        count_seen, count_stored, failures, bound = _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=_distinct_issues(BUILD_FINDINGS_STORE_CAP),
            command_str='verify',
        )

        assert (count_seen, count_stored, failures) == (BUILD_FINDINGS_STORE_CAP, BUILD_FINDINGS_STORE_CAP, [])
        assert bound['suppressed_issues'] == 0
        assert len(_stored_records(plan_context.plan_id)) == BUILD_FINDINGS_STORE_CAP
        assert _summary_records(plan_context.plan_id) == []

    def test_over_cap_stores_the_cap_and_one_summary_naming_the_suppression(self, plan_context):
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        count_seen, count_stored, failures, bound = _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=_distinct_issues(BUILD_FINDINGS_STORE_CAP + 3),
            command_str='verify',
        )

        # The bound accounts for the suppressed issues, so a cap this wrapper
        # applied itself is never reported as a producer mismatch.
        assert (count_seen, count_stored, failures) == (BUILD_FINDINGS_STORE_CAP + 3, BUILD_FINDINGS_STORE_CAP + 3, [])
        assert bound['suppressed_issues'] == 3

        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 1
        assert summaries[0]['suppressed_count'] == 3
        assert str(BUILD_FINDINGS_STORE_CAP) in summaries[0]['title']
        assert 'python' in summaries[0]['detail']
        # The cap's own groups plus the one summary record.
        assert len(_stored_records(plan_context.plan_id)) == BUILD_FINDINGS_STORE_CAP + 1

    def test_the_suppressed_count_covers_every_occurrence_of_a_dropped_group(self, plan_context):
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        issues = _distinct_issues(BUILD_FINDINGS_STORE_CAP) + [
            _issue(message='overflow failure', line=99) for _ in range(3)
        ]

        count_seen, count_stored, _, bound = _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=issues,
            command_str='verify',
        )

        assert (count_seen, count_stored) == (BUILD_FINDINGS_STORE_CAP + 3, BUILD_FINDINGS_STORE_CAP + 3)
        assert bound['suppressed_issues'] == 3
        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 1
        assert summaries[0]['suppressed_count'] == 3

    def test_the_cap_bounds_each_run_not_the_store(self, plan_context):
        """The same producer and command, twice, each get their own cap.

        This is the configuration that tells a per-run bound from a store-level
        one: if the cap were read across the store, the second run would suppress
        everything. A third run of ANOTHER producer shows the figures stay
        separate per producer too. Here the two python runs suppress DIFFERENT
        findings, so each files its own summary; the unchanged-set fold is pinned
        by `test_an_unchanged_overflow_set_keeps_the_summary_it_was_fixed_under`.
        """
        from _build_shared import BUILD_FINDINGS_CAP_RULE, BUILD_FINDINGS_STORE_CAP, _store_build_findings

        for prefix in ('a-', 'b-'):
            _store_build_findings(
                plan_id=plan_context.plan_id,
                tool_name='python',
                issues=_distinct_issues(BUILD_FINDINGS_STORE_CAP + 1, prefix=prefix),
                command_str='verify',
            )
        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='maven',
            issues=_distinct_issues(BUILD_FINDINGS_STORE_CAP + 1, prefix='c-'),
            command_str='verify',
        )

        records = _stored_records(plan_context.plan_id)
        individual = [record for record in records if record.get('rule') != BUILD_FINDINGS_CAP_RULE]
        assert len([record for record in individual if record['module'] == 'python']) == 2 * BUILD_FINDINGS_STORE_CAP
        assert len([record for record in individual if record['module'] == 'maven']) == BUILD_FINDINGS_STORE_CAP

        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 3, 'each distinct overflow set has its own summary'
        assert [summary['module'] for summary in summaries] == ['python', 'python', 'maven']
        assert [summary['suppressed_count'] for summary in summaries] == [1, 1, 1]

    def test_a_repeated_run_accumulates_onto_the_stored_occurrence_count(self, plan_context):
        """One record states the total detections across runs, not the last run's."""
        from _build_shared import _store_build_findings

        for _ in range(2):
            _store_build_findings(
                plan_id=plan_context.plan_id,
                tool_name='python',
                issues=[_issue() for _ in range(3)],
                command_str='verify',
            )

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 1, 'the second run must fold into the first record'
        assert records[0]['occurrence_count'] == 6

    def test_a_record_stored_before_the_field_counts_as_one_detection(self, plan_context):
        """A pre-field record contributes one, never zero."""
        from _build_shared import (
            _build_issue_payload,
            _classify_finding_severity,
            _store_build_findings,
        )
        from _findings_core import add_finding

        issue = _issue()
        seeded = add_finding(
            plan_id=plan_context.plan_id,
            **_build_issue_payload(issue, 'python', 'verify', _classify_finding_severity(issue)),
        )
        assert seeded['status'] == 'success'
        assert 'occurrence_count' not in _stored_records(plan_context.plan_id)[0]

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[issue],
            command_str='verify',
        )

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 1
        assert records[0]['occurrence_count'] == 2

    def test_an_unwritable_occurrence_count_is_reported_not_swallowed(self, plan_context):
        """The fold stands, but the uncounted occurrences fail loud."""
        from _build_shared import _store_build_findings, cmd_run_common
        from _findings_core import query_qgate_findings

        # Seed the record the re-detection will fold into.
        first = _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[_issue()],
            command_str='verify',
        )
        assert first[:3] == (1, 1, [])

        log_file = plan_context.fixture_dir / 'fail.log'
        log_file.write_text('failed\n')
        result = {
            'status': 'error',
            'exit_code': 1,
            'duration_seconds': 0.1,
            'log_file': str(log_file),
            'command': 'verify',
        }

        with patch('_findings_core.mutate_jsonl', return_value=False):
            buf = io.StringIO()
            with redirect_stdout(buf):
                cmd_run_common(
                    result=result,
                    parser_fn=lambda _log: ([_issue()], None, 'failed'),
                    tool_name='python',
                    plan_id=plan_context.plan_id,
                    command_args='verify',
                )

        # The one re-detected occurrence is NOT counted as stored, so the fidelity
        # check reports it as a producer mismatch rather than a silent loss.
        qgate = query_qgate_findings(plan_context.plan_id, phase='5-execute')
        mismatches = [finding for finding in qgate['findings'] if finding['title'].startswith('(producer-mismatch)')]
        assert len(mismatches) == 1
        assert 'count_seen=1' in mismatches[0]['detail']
        assert 'count_stored=0' in mismatches[0]['detail']

    def test_a_single_type_overflow_summary_inherits_that_type_and_severity(self, plan_context):
        """A test-failure overflow files an error-severity test-failure summary."""
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        issues = _distinct_issues(BUILD_FINDINGS_STORE_CAP, prefix='build-')
        issues.extend(_issue(message=f'test overflow {i}', line=200 + i, category='test_failure') for i in range(2))

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=issues,
            command_str='module-tests',
        )

        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 1
        assert summaries[0]['type'] == 'test-failure'
        assert summaries[0]['severity'] == 'error'
        assert summaries[0]['suppressed_types'] == ['test-failure']

    def test_a_mixed_tie_resolves_to_build_error_when_it_is_tied(self, plan_context):
        """A build-error/lint tie picks build-error; a lint/test tie picks the first."""
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        issues = _distinct_issues(BUILD_FINDINGS_STORE_CAP, prefix='build-')
        issues.extend(
            [
                _issue(message='build overflow', line=80),
                _issue(message='lint overflow', line=81, severity='warning', category='lint_error'),
            ]
        )
        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=issues,
            command_str='verify',
        )
        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 1
        assert summaries[0]['type'] == 'build-error'

    def test_a_mixed_overflow_summary_inherits_its_largest_component(self, plan_context):
        """A mixed suppression names every component and inherits the largest."""
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        issues = _distinct_issues(BUILD_FINDINGS_STORE_CAP, prefix='build-')
        issues.extend(
            [
                _issue(message='lint overflow', line=90, severity='warning', category='lint_error'),
                _issue(message='test overflow 1', line=91, category='test_failure'),
                _issue(message='test overflow 2', line=92, category='test_failure'),
            ]
        )

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=issues,
            command_str='verify',
        )

        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 1
        assert summaries[0]['type'] == 'test-failure'
        assert 'lint-issue=1' in summaries[0]['detail']
        assert 'test-failure=2' in summaries[0]['detail']
        assert summaries[0]['suppressed_types'] == ['lint-issue', 'test-failure']

    def test_distinct_messages_that_agree_for_the_title_budget_stay_separate(self, plan_context):
        """The fold identity is the full signature, not the truncated title."""
        from _build_shared import _store_build_findings

        shared = 'X' * 80
        issues = [
            _issue(message=f'{shared} alpha'),
            _issue(message=f'{shared} beta'),
        ]
        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='maven',
            issues=issues,
            command_str='verify',
        )

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 2, 'a title shared for its 80-character budget is not one identity'
        assert {record['occurrence_count'] for record in records} == {1}

    def test_the_dedup_key_has_no_delimiter_collisions(self, plan_context):
        """A delimiter inside a field cannot make two different tuples share a key."""
        from _build_shared import _store_build_findings

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='npm',
            issues=[
                _issue(message='x', file='y|z', line=10, category='compilation'),
                _issue(message='x|y', file='z', line=10, category='compilation'),
            ],
            command_str='verify',
        )

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 2
        assert {record['occurrence_count'] for record in records} == {1}

    def test_two_producers_never_fold_into_one_record(self, plan_context):
        """The persisted identity carries the producer, so attribution survives."""
        from _build_shared import _store_build_findings

        for tool in ('python', 'maven'):
            _store_build_findings(
                plan_id=plan_context.plan_id,
                tool_name=tool,
                issues=[_issue()],
                command_str='verify',
            )

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 2
        assert {record['module'] for record in records} == {'python', 'maven'}
        assert {record['occurrence_count'] for record in records} == {1}

    def test_the_highest_severity_of_a_group_is_stored(self, plan_context):
        """A warning seen first never downgrades the error that follows it."""
        from _build_shared import _store_build_findings

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[
                _issue(message='missing import', severity='warning'),
                _issue(message='missing import', severity='error'),
            ],
            command_str='verify',
        )

        records = _stored_records(plan_context.plan_id)
        assert len(records) == 1
        assert records[0]['occurrence_count'] == 2
        assert records[0]['severity'] == 'error'

    def test_a_store_exception_keeps_the_writes_already_made(self, plan_context):
        """A later write raising must not hide the groups already stored."""
        from _build_shared import _store_build_findings
        from _findings_core import query_findings

        real_add = __import__('_findings_core', fromlist=['add_finding']).add_finding
        calls = {'n': 0}

        def flaky_add(**kwargs):
            calls['n'] += 1
            if calls['n'] == 2:
                raise OSError('disk gone')
            return real_add(**kwargs)

        with patch('_findings_core.add_finding', side_effect=flaky_add):
            count_seen, count_stored, failures, bound = _store_build_findings(
                plan_id=plan_context.plan_id,
                tool_name='python',
                issues=[_issue(message='first'), _issue(message='second'), _issue(message='third')],
                command_str='verify',
            )

        assert count_seen == 3
        assert count_stored == 2, 'the first and third groups reached the store'
        assert any('OSError' in failure for failure in failures)
        assert len(query_findings(plan_context.plan_id)['findings']) == 2
        assert bound['grouped_issues'] == 0

    def test_a_rejected_group_does_not_publish_a_collapse(self, plan_context):
        """The bound reports collapses that reached the store, not attempts."""
        with patch('_findings_core.add_finding', return_value={'status': 'error', 'message': 'rejected'}):
            from _build_shared import _store_build_findings

            count_seen, count_stored, failures, bound = _store_build_findings(
                plan_id=plan_context.plan_id,
                tool_name='python',
                issues=[_issue(), _issue()],
                command_str='verify',
            )

        assert (count_seen, count_stored) == (2, 0)
        assert failures
        assert bound['grouped_issues'] == 0

    def test_a_capped_run_is_cleared_only_when_every_component_was_examined(self, plan_context):
        """A green compile must not resolve a summary that hides lint issues."""
        from _build_shared import (
            BUILD_FINDINGS_CAP_RULE,
            BUILD_FINDINGS_STORE_CAP,
            _reconcile_pending_build_findings,
            _store_build_findings,
        )
        from _findings_core import query_findings

        issues = _distinct_issues(BUILD_FINDINGS_STORE_CAP, prefix='build-')
        issues.extend(
            [
                _issue(message='build overflow', line=80),
                _issue(message='lint overflow', line=81, severity='warning', category='lint_error'),
            ]
        )
        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=issues,
            command_str='verify',
        )
        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 1
        assert summaries[0]['rule'] == BUILD_FINDINGS_CAP_RULE
        assert summaries[0]['suppressed_types'] == ['build-error', 'lint-issue']

        # A compile-only green is not entitled to clear the lint component.
        _reconcile_pending_build_findings(
            plan_id=plan_context.plan_id,
            command_str='compile python',
            analyses=frozenset({'compile'}),
            tests_run=0,
        )
        pending = [
            record
            for record in query_findings(plan_context.plan_id)['findings']
            if record.get('rule') == BUILD_FINDINGS_CAP_RULE
        ]
        assert [record['resolution'] for record in pending] == ['pending']

        # A run that examined both components clears it.
        _reconcile_pending_build_findings(
            plan_id=plan_context.plan_id,
            command_str='verify python',
            analyses=frozenset({'compile', 'lint', 'test'}),
            tests_run=3,
        )
        resolved = [
            record
            for record in query_findings(plan_context.plan_id)['findings']
            if record.get('rule') == BUILD_FINDINGS_CAP_RULE
        ]
        assert [record['resolution'] for record in resolved] == ['fixed']

    def test_a_changed_overflow_set_does_not_reuse_the_old_summary(self, plan_context):
        """The same counts over different suppressed findings are a new summary."""
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        first = _distinct_issues(BUILD_FINDINGS_STORE_CAP, prefix='a-')
        first.extend([_issue(message='overflow one', line=90), _issue(message='overflow two', line=91)])
        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=first,
            command_str='verify',
        )

        second = _distinct_issues(BUILD_FINDINGS_STORE_CAP, prefix='b-')
        second.extend([_issue(message='overflow one', line=90), _issue(message='overflow three', line=92)])
        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=second,
            command_str='verify',
        )

        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 2, 'an unchanged count over different findings is not the same overflow'
        assert {summary['suppressed_count'] for summary in summaries} == {2}

    def test_a_folded_summary_carries_the_current_runs_suppressed_count(self, plan_context):
        """The same overflow SHAPE can suppress a different number of occurrences."""
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        base = _distinct_issues(BUILD_FINDINGS_STORE_CAP, prefix='base-')
        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[*base, _issue(message='overflow', line=99)],
            command_str='verify',
        )
        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[*base, _issue(message='overflow', line=99), _issue(message='overflow', line=99)],
            command_str='verify',
        )

        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 1, 'the suppressed SET is unchanged, so the record folds'
        assert summaries[0]['suppressed_count'] == 2, "the fold keeps the current run's figure"
        assert '2 issue(s)' in summaries[0]['title']

    def test_an_unchanged_overflow_set_keeps_the_summary_it_was_fixed_under(self, plan_context):
        """A rerun reopens the owned summary instead of filing an unowned one."""
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings
        from _findings_core import get_finding, resolve_finding

        issues = _distinct_issues(BUILD_FINDINGS_STORE_CAP + 1, prefix='a-')
        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=issues,
            command_str='verify',
        )
        summary = _summary_records(plan_context.plan_id)[0]
        resolve_finding(plan_context.plan_id, str(summary['hash_id']), 'fixed', detail='triaged', fix_task_number=7)

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=issues,
            command_str='verify',
        )

        after = get_finding(plan_context.plan_id, str(summary['hash_id']))
        assert after['status'] == 'success'
        assert after['resolution'] == 'pending', 'the recurrence re-arms the summary'
        assert after['fix_task_number'] == 7, 'and it stays owned, so the guard sees no new work'
        assert len(_summary_records(plan_context.plan_id)) == 1

    def test_the_bound_survives_a_failure_after_the_store(self, plan_context):
        """A bounded write that already happened is published even if the emit path raises."""
        from _build_shared import cmd_run_common

        log_file = plan_context.fixture_dir / 'fail.log'
        log_file.write_text('failed\n')

        def parser(_log):
            return [_issue() for _ in range(3)], None, 'failed'

        result = {
            'status': 'error',
            'exit_code': 1,
            'duration_seconds': 0.1,
            'log_file': str(log_file),
            'command': 'verify',
        }
        buf = io.StringIO()
        with patch('_build_shared.partition_issues', side_effect=RuntimeError('boom')):
            with redirect_stdout(buf):
                cmd_run_common(
                    result=result,
                    parser_fn=parser,
                    tool_name='python',
                    plan_id=plan_context.plan_id,
                    command_args='verify',
                )

        from toon_parser import parse_toon

        emitted = parse_toon(buf.getvalue())
        assert emitted['findings_bound']['grouped_issues'] == 2

    def test_a_routed_failure_forwards_the_childs_mismatch_diagnostic(self, plan_context):
        """The child could not record its mismatch; the parent must still report it."""
        from _build_shared import cmd_run_common

        log_file = plan_context.fixture_dir / 'routed.log'
        log_file.write_text('child result\n')
        result = {
            'status': 'error',
            'exit_code': 1,
            'duration_seconds': 0.1,
            'log_file': str(log_file),
            'command': 'verify',
            'routed_errors': [
                {'file': 'src/Main.py', 'line': 10, 'message': 'Compile failed', 'category': 'compilation'}
            ],
            'qgate_persist_failed': True,
            'qgate_persist_failure': {'title': '(producer-mismatch) python build run', 'message': 'rejected'},
        }
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_run_common(
                result=result,
                parser_fn=lambda _log: ([], None, 'failed'),
                tool_name='python',
                plan_id=plan_context.plan_id,
                command_args='verify',
            )

        from toon_parser import parse_toon

        emitted = parse_toon(buf.getvalue())
        assert emitted['qgate_persist_failed'] is True
        assert emitted['qgate_persist_failure']['message'] == 'rejected'

    def test_a_routed_bound_survives_a_parse_failure(self, plan_context):
        """The child's bound is captured before the parse, so a raise cannot lose it."""
        from _build_shared import cmd_run_common

        log_file = plan_context.fixture_dir / 'routed.log'
        log_file.write_text('child result\n')
        result = {
            'status': 'error',
            'exit_code': 1,
            'duration_seconds': 0.1,
            'log_file': str(log_file),
            'command': 'verify',
            'routed_errors': [
                {'file': 'src/Main.py', 'line': 10, 'message': 'Compile failed', 'category': 'compilation'}
            ],
            'findings_bound': {'cap': 50, 'grouped_issues': 7, 'suppressed_issues': 0},
        }
        buf = io.StringIO()

        def raising_parser(_log):
            raise RuntimeError('bad log')

        with redirect_stdout(buf):
            cmd_run_common(
                result=result,
                parser_fn=raising_parser,
                tool_name='python',
                plan_id=plan_context.plan_id,
                command_args='verify',
            )

        from toon_parser import parse_toon

        emitted = parse_toon(buf.getvalue())
        assert emitted['findings_bound']['grouped_issues'] == 7


class TestBoundVisibility:
    """A bound the wrapper applies is visible in the returned TOON."""

    def _run_failing_build(self, plan_context, issues):
        from _build_shared import cmd_run_common

        log_file = plan_context.fixture_dir / 'fail.log'
        log_file.write_text('failed\n')

        def parser(_log):
            return issues, None, 'failed'

        result = {
            'status': 'error',
            'exit_code': 1,
            'duration_seconds': 0.1,
            'log_file': str(log_file),
            'command': 'verify',
        }
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cmd_run_common(
                result=result,
                parser_fn=parser,
                tool_name='python',
                plan_id=plan_context.plan_id,
                command_args='verify',
            )
        assert rc == 0
        from toon_parser import parse_toon

        return parse_toon(buf.getvalue())

    def test_the_collapse_is_visible_in_the_emitted_result(self, plan_context):
        emitted = self._run_failing_build(plan_context, [_issue() for _ in range(4)])

        bound = emitted['findings_bound']
        assert bound['grouped_issues'] == 3
        assert bound['suppressed_issues'] == 0

    def test_the_cap_is_visible_in_the_emitted_result(self, plan_context):
        from _build_shared import BUILD_FINDINGS_STORE_CAP

        emitted = self._run_failing_build(plan_context, _distinct_issues(BUILD_FINDINGS_STORE_CAP + 2))

        bound = emitted['findings_bound']
        assert bound['cap'] == BUILD_FINDINGS_STORE_CAP
        assert bound['suppressed_issues'] == 2

    def test_no_bound_block_is_emitted_when_nothing_is_bounded(self, plan_context):
        emitted = self._run_failing_build(plan_context, [_issue()])

        assert 'findings_bound' not in emitted

    def test_a_routed_failure_does_not_store_the_child_rows_again(self, plan_context):
        """The daemon child stored under the plan; the parent must not write a second copy."""
        from _build_shared import cmd_run_common
        from _findings_core import query_findings

        log_file = plan_context.fixture_dir / 'routed.log'
        log_file.write_text('child result\n')
        result = {
            'status': 'error',
            'exit_code': 1,
            'duration_seconds': 0.1,
            'log_file': str(log_file),
            'command': 'verify',
            'routed_errors': [
                {
                    'file': 'src/Main.py',
                    'line': 10,
                    'message': 'Compile failed',
                    'category': 'compilation',
                }
            ],
        }
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_run_common(
                result=result,
                parser_fn=lambda _log: ([], None, 'failed'),
                tool_name='python',
                plan_id=plan_context.plan_id,
                command_args='verify',
            )

        assert query_findings(plan_context.plan_id)['findings'] == []

    def test_a_routed_failure_republishes_the_childs_bound(self, plan_context):
        from _build_shared import cmd_run_common

        log_file = plan_context.fixture_dir / 'routed.log'
        log_file.write_text('child result\n')
        result = {
            'status': 'error',
            'exit_code': 1,
            'duration_seconds': 0.1,
            'log_file': str(log_file),
            'command': 'verify',
            'routed_errors': [
                {'file': 'src/Main.py', 'line': 10, 'message': 'Compile failed', 'category': 'compilation'}
            ],
            'findings_bound': {'cap': 50, 'grouped_issues': 4, 'suppressed_issues': 2},
        }
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_run_common(
                result=result,
                parser_fn=lambda _log: ([], None, 'failed'),
                tool_name='python',
                plan_id=plan_context.plan_id,
                command_args='verify',
            )

        from toon_parser import parse_toon

        emitted = parse_toon(buf.getvalue())
        assert emitted['findings_bound']['grouped_issues'] == 4
        assert emitted['findings_bound']['suppressed_issues'] == 2


class TestProducerMismatchAccountsForTheBound:
    """A bound the wrapper applied itself is never a producer mismatch."""

    def _run_failing_build(self, plan_context, issues):
        from _build_shared import cmd_run_common

        log_file = plan_context.fixture_dir / 'fail.log'
        log_file.write_text('failed\n')

        def parser(_log):
            return issues, None, 'failed'

        result = {
            'status': 'error',
            'exit_code': 1,
            'duration_seconds': 0.1,
            'log_file': str(log_file),
            'command': 'verify',
        }
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_run_common(
                result=result,
                parser_fn=parser,
                tool_name='python',
                plan_id=plan_context.plan_id,
                command_args='verify',
            )

    def test_an_over_cap_run_writes_no_producer_mismatch(self, plan_context):
        from _build_shared import BUILD_FINDINGS_STORE_CAP
        from _findings_core import query_qgate_findings

        self._run_failing_build(plan_context, _distinct_issues(BUILD_FINDINGS_STORE_CAP + 5))

        qgate = query_qgate_findings(plan_context.plan_id, phase='5-execute')
        mismatches = [finding for finding in qgate['findings'] if finding['title'].startswith('(producer-mismatch)')]
        assert mismatches == []

    def test_a_collapsed_run_writes_no_producer_mismatch(self, plan_context):
        from _findings_core import query_qgate_findings

        self._run_failing_build(plan_context, [_issue() for _ in range(6)])

        qgate = query_qgate_findings(plan_context.plan_id, phase='5-execute')
        mismatches = [finding for finding in qgate['findings'] if finding['title'].startswith('(producer-mismatch)')]
        assert mismatches == []

    def test_a_genuine_store_failure_still_reports_a_mismatch(self, plan_context):
        """The matched negative: the bound must not mask a real store fault."""
        from _findings_core import query_qgate_findings

        with patch('_findings_core.add_finding', return_value={'status': 'error', 'message': 'store rejected'}):
            self._run_failing_build(plan_context, [_issue(), _issue()])

        qgate = query_qgate_findings(plan_context.plan_id, phase='5-execute')
        mismatches = [finding for finding in qgate['findings'] if finding['title'].startswith('(producer-mismatch)')]
        assert len(mismatches) == 1
