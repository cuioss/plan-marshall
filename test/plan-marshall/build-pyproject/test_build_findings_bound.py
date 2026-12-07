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

    def test_empty_issue_list_stores_nothing(self, plan_context):
        from _build_shared import _store_build_findings

        count_seen, count_stored, failures, bound = _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=[],
            command_str='verify',
        )

        assert (count_seen, count_stored, failures) == (0, 0, [])
        assert bound['grouped_issues'] == 0
        assert bound['suppressed_issues'] == 0
        assert _stored_records(plan_context.plan_id) == []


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

    def test_the_cap_is_per_producer_and_command(self, plan_context):
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        for producer, command, prefix in (
            ('python', 'verify', 'verify-'),
            ('maven', 'module-tests', 'tests-'),
        ):
            _store_build_findings(
                plan_id=plan_context.plan_id,
                tool_name=producer,
                issues=_distinct_issues(BUILD_FINDINGS_STORE_CAP + 1, prefix=prefix),
                command_str=command,
            )

        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 2
        assert all(summary['suppressed_count'] == 1 for summary in summaries)
        assert {summary['module'] for summary in summaries} == {'python', 'maven'}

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

    def test_a_single_type_overflow_summary_inherits_that_type(self, plan_context):
        """A lint-only overflow files a lint-issue summary the lint gate can clear."""
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        issues = _distinct_issues(BUILD_FINDINGS_STORE_CAP, prefix='build-')
        issues.extend(
            _issue(message=f'lint overflow {i}', line=100 + i, severity='warning', category='lint_error')
            for i in range(2)
        )

        _store_build_findings(
            plan_id=plan_context.plan_id,
            tool_name='python',
            issues=issues,
            command_str='quality-gate',
        )

        summaries = _summary_records(plan_context.plan_id)
        assert len(summaries) == 1
        assert summaries[0]['type'] == 'lint-issue'

    def test_a_mixed_overflow_summary_keeps_every_component_type_in_its_detail(self, plan_context):
        from _build_shared import BUILD_FINDINGS_STORE_CAP, _store_build_findings

        issues = _distinct_issues(BUILD_FINDINGS_STORE_CAP, prefix='build-')
        issues.extend(
            [
                _issue(message='lint overflow', line=90, severity='warning', category='lint_error'),
                _issue(message='test overflow', line=91, category='test_failure'),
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
        # A mixed suppression has no single type to inherit, so it files as the
        # blocking union type and names every component in the detail.
        assert summaries[0]['type'] == 'build-error'
        assert 'lint-issue=1' in summaries[0]['detail']
        assert 'test-failure=1' in summaries[0]['detail']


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
