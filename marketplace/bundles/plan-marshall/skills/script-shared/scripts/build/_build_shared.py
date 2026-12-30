#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared utilities for build-* skills.

Provides command implementations, constants, and factories used across
Maven, Gradle, npm, and Python build skills.

CLI scaffolding (subparser helpers, registration, main) lives in _build_cli.py.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from _build_examined import (
    BUILD_FINDING_TYPES,
    clearable_finding_types,
    examined_analyses,
    population_label,
    refusal_reason,
    resolve_tests_run,
)
from _build_format import format_json, format_toon
from _build_parse import (
    POPULATION_UNMEASURED,
    SEVERITY_ERROR,
    Issue,
    UnitTestSummary,
    filter_warnings,
    generate_summary_from_issues,
    load_acceptable_warnings,
    partition_issues,
)
from _build_result import (
    ERROR_BUILD_FAILED,
    ERROR_EXECUTION_FAILED,
    ERROR_LOG_FILE_FAILED,
    LAUNCH_FAULT_ERRORS,
    PRE_TOOL_FAULT_ERRORS,
    STATUS_INDETERMINATE,
    STATUS_KILLED,
    STATUS_RUNNING,
    DirectCommandResult,
    assert_truthful_status,
    error_result,
    indeterminate_result,
    killed_result,
    success_result,
    timeout_result,
)
from _build_server_protocol import ENV_NOT_APPLIED_FIELDS, JOB_VIEW_FIELDS, REFUSAL_FIELD, UNANSWERED_FIELD
from marketplace_paths import names_real_plan

# ---------------------------------------------------------------------------
# Canonical command generation (merged from _build_commands.py)
# ---------------------------------------------------------------------------

EXECUTOR_PREFIX = 'python3 .plan/execute-script.py'
"""Base executor command shared by all build skills."""


def build_canonical_commands(
    skill_notation: str,
    command_map: dict[str, str],
) -> dict[str, str]:
    """Generate canonical command invocation strings.

    Each entry in command_map maps a canonical command name to its
    tool-specific arguments. This function wraps each with the
    standard executor invocation.

    Args:
        skill_notation: Three-part skill notation (e.g., 'plan-marshall:build-maven:maven').
        command_map: Dict mapping canonical name -> tool-specific command args.
            Example: {'clean': 'clean -pl core', 'verify': 'verify -pl core'}

    Returns:
        Dict mapping canonical name -> full executor command string.

    Each string carries ``--canonical {name}``: the canonical's IDENTITY is the
    one fact its ``--command-args`` cannot express (a reactor-root
    ``module-tests`` command and the plain ``package`` canonical are the same
    arguments), and the run-path truth guards read it.
    """
    base = f'{EXECUTOR_PREFIX} {skill_notation} run'
    return {name: f'{base} --command-args "{args}" --canonical {name}' for name, args in command_map.items()}


def build_chained_commands(
    skill_notation: str,
    command_list: list[str],
    canonical: str,
) -> str:
    """Generate a chained command string (cmd1 && cmd2).

    Used by npm's verify command which chains build + test.

    Args:
        skill_notation: Three-part skill notation.
        command_list: List of tool-specific command args to chain.
        canonical: The canonical name every hop dispatches. Required, not
            optional: a chained string is still ONE canonical, and a hop that
            omitted the identity would be the only canonical string in the
            emitted map that claims none.

    Returns:
        Chained command string with ' && ' between each invocation, each hop
        carrying ``--canonical {canonical}`` exactly as
        :func:`build_canonical_commands` emits it.
    """
    base = f'{EXECUTOR_PREFIX} {skill_notation} run'
    parts = [f'{base} --command-args "{args}" --canonical {canonical}' for args in command_list]
    return ' && '.join(parts)


# Type alias for parser functions.
# Accepts (log_file,) or (log_file, command) and returns (issues, test_summary, build_status).
ParserFn = Callable[..., tuple[list[Issue], UnitTestSummary | None, str]]


def create_subcommand_handler(base_fn: Callable[..., int], **kwargs) -> Callable[..., int]:
    """Generic factory: bind keyword arguments to a base subcommand function.

    The returned handler accepts (args) and delegates to base_fn(args, **kwargs).

    Args:
        base_fn: Base function with signature (args, **config) -> int.
        **kwargs: Configuration arguments to bind to base_fn.

    Returns:
        A handler(args) -> int function ready for argparse set_defaults.

    Example::

        cmd_coverage_report = create_subcommand_handler(
            cmd_coverage_report_base,
            search_paths=[('target/site/jacoco/jacoco.xml', 'jacoco')],
            not_found_message='No JaCoCo XML report found.',
        )
    """

    def handler(args) -> int:
        return base_fn(args, **kwargs)

    return handler


def cmd_parse_common(
    args,
    parse_log_fn: ParserFn,
    *,
    extra_filters: dict[str, Callable[[Issue], bool]] | None = None,
    parser_needs_command: bool = False,
    output_format: str = 'toon',
) -> int:
    """Common parse subcommand logic shared across all build skills.

    Reads a log file, calls the tool-specific parse_log function, applies
    mode filters, and outputs the result in the requested format.

    Args:
        args: Parsed argparse namespace with 'log', 'mode', optional 'format'.
        parse_log_fn: Tool-specific log parser function.
        extra_filters: Additional mode filters beyond 'errors'.
            Maps mode name -> filter predicate (keep issues where predicate is True).
            Example: {'no-openrewrite': lambda i: i.category != 'openrewrite_info'}
        parser_needs_command: If True, passes command string as second arg to parser_fn.
        output_format: Output format ('toon' or 'json'). Overridden by args.format if present.

    Returns:
        Exit code (0 for success, 1 for failure).
    """
    log_path = Path(args.log)
    if not log_path.exists():
        print(format_toon({'status': 'error', 'error': f'Log file not found: {args.log}'}))
        return 1

    if parser_needs_command:
        issues, test_summary, build_status = parse_log_fn(log_path, getattr(args, 'command', ''))
    else:
        issues, test_summary, build_status = parse_log_fn(log_path)

    # Apply mode filters
    mode = getattr(args, 'mode', 'structured')
    if mode == 'errors':
        issues = [i for i in issues if i.severity == SEVERITY_ERROR]
    elif extra_filters and mode in extra_filters:
        issues = [i for i in issues if extra_filters[mode](i)]

    summary = generate_summary_from_issues(issues)
    # Fail-closed truthful-status derivation (ADR-009): a BUILD SUCCESS marker is
    # not sufficient on its own. Surefire can print `BUILD SUCCESS` alongside a
    # `Tests run: N, Failures: 0, Errors: M>0` summary (testFailureIgnore /
    # reactor --fail-never), and detect_build_status only flags failure markers.
    # Resolve to error when the build did not succeed OR any test failed, so an
    # indeterminate outcome never reports success.
    tests_failed = test_summary is not None and test_summary.failed > 0
    result = {
        'status': 'success' if (build_status == 'SUCCESS' and not tests_failed) else 'error',
        'data': {
            'build_status': build_status,
            'issues': [i.to_dict() for i in issues],
            'summary': summary,
        },
        # ``tests_run`` is the EXECUTED count (passed + failed), not the collected
        # total: a summary of "0 passed, 9 skipped" executed nothing, and
        # publishing 9 there would turn an un-run suite into evidence that the
        # suite ran. ``run`` derives the same quantity from the same property.
        'metrics': {
            'tests_run': test_summary.executed if test_summary else 0,
            'tests_failed': test_summary.failed if test_summary else 0,
        },
    }

    # Fail-closed guard: never emit an untruthful success (success over a
    # non-zero exit code) from the parse choke point.
    assert_truthful_status(result)

    fmt = getattr(args, 'format', None) or output_format
    if fmt == 'toon':
        print(format_toon(result))
    else:
        print(json.dumps(result, indent=2))
    return 0


# Default build timeout in seconds for all build systems.
# Used by ExecuteConfig instances across Maven, Gradle, npm, and Python.
# Related constants in _build_execute.py: MIN_TIMEOUT=60, MAX_TIMEOUT=1800
DEFAULT_BUILD_TIMEOUT = 300

# Buffer added to inner timeout for Bash tool timeout calculation.
# Bash tool timeout = inner script timeout + OUTER_TIMEOUT_BUFFER.
# This prevents the Bash tool from killing the process before the script's
# own timeout handling can produce a structured timeout result.
OUTER_TIMEOUT_BUFFER = 30


def get_bash_timeout(inner_timeout_seconds: int) -> int:
    """Calculate Bash tool timeout with buffer.

    Args:
        inner_timeout_seconds: The shell timeout in seconds.

    Returns:
        Bash tool timeout in seconds (inner + buffer).
    """
    return inner_timeout_seconds + OUTER_TIMEOUT_BUFFER


def cmd_discover_common(args, discover_fn: Callable) -> int:
    """Common discover subcommand logic shared across all build skills.

    Args:
        args: Parsed argparse namespace with 'root' and 'format'.
        discover_fn: Tool-specific discover function.

    Returns:
        Exit code (0 for success, 1 for failure).
    """
    try:
        modules = discover_fn(args.root)
        result = {
            'status': 'success',
            'modules': modules,
            'count': len(modules),
        }
        fmt = getattr(args, 'format', 'toon')
        if fmt == 'json':
            print(json.dumps(result, indent=2))
        else:
            print(format_toon(result))
        return 0
    except Exception as e:
        error_output = {'status': 'error', 'error': f'discovery_failed: {e}'}
        fmt = getattr(args, 'format', 'toon')
        if fmt == 'json':
            print(json.dumps(error_output, indent=2))
        else:
            print(format_toon(error_output))
        return 1


# ---------------------------------------------------------------------------
# Issue → finding-type routing (used by the --plan-id auto-store path)
# ---------------------------------------------------------------------------

# The auto-store's per-producer-and-command bound, and the rule key its single
# summary finding carries. Both are stated ONCE, here: the tests read them rather
# than repeating the number, and a reader (or a test) tells the summary apart
# from a stored issue by the rule key. Identical issues are collapsed BEFORE the
# cap is applied, so the cap bounds the number of DISTINCT findings one failing
# run can add — a run that re-reports one failure two thousand times costs one
# record, not two thousand.
BUILD_FINDINGS_STORE_CAP = 50
BUILD_FINDINGS_CAP_RULE = 'findings-cap'

# The three per-type finding stores a build run writes to are declared by
# ``_build_examined`` alongside the analyses that can EXERCISE each of them, and
# imported here (rather than restated) so the two can never disagree about which
# types exist. A green build run reconciles them via the path below (see
# ``_reconcile_pending_build_findings``), which clears a type only when the run
# performed an analysis that could actually reach it.


def _classify_issue_finding_type(issue: Issue) -> str:
    """Map a parsed build Issue to one of three finding-store types.

    Returns one of:
    - ``test-failure`` — test runner failures (category ``test_failure`` or
      similar). Test failures take precedence over lint hints.
    - ``lint-issue`` — linter / style / formatter findings (category contains
      ``lint`` or ``style``).
    - ``build-error`` — everything else (compilation, dependency, plugin,
      execution failures).
    """
    category = (issue.category or '').lower()
    if 'test' in category and 'failure' in category:
        return 'test-failure'
    if category in ('test_failure',) or category.startswith('test_'):
        return 'test-failure'
    if 'lint' in category or 'style' in category:
        return 'lint-issue'
    return 'build-error'


def _classify_finding_severity(issue: Issue) -> str:
    """Map an Issue.severity (``error``/``warning``) to the finding store
    severity vocabulary (``error``/``warning``/``info``)."""
    if issue.severity == SEVERITY_ERROR:
        return 'error'
    return 'warning'


def _issue_store_signature(issue: Issue) -> str:
    """The identity of an issue within one finding type.

    A parser-computed ``signature`` is the full, un-truncated identity and is
    preferred; a parser that computes none contributes its message with runs of
    whitespace collapsed, so two reports of one failure that differ only in
    spacing collapse together.
    """
    if issue.signature:
        return issue.signature
    return ' '.join((issue.message or '').split())


def _issue_collapse_key(issue: Issue) -> tuple[str, str, str | None, int | None]:
    """Collapse key: same finding type, same normalised signature, same location."""
    file_path = issue.file or None
    line = issue.line if isinstance(issue.line, int) and issue.line > 0 else None
    return (_classify_issue_finding_type(issue), _issue_store_signature(issue), file_path, line)


def _issue_dedup_key(issue: Issue, tool_name: str) -> str:
    """The stable identity the store folds a re-detection on.

    It is the COLLAPSE key plus the PRODUCER, JSON-encoded: two distinct messages
    that agree for the title's 80-character budget keep distinct keys, a
    delimiter inside a message cannot make two different tuples collide, and two
    producers reporting the same finding never fold into one record (which would
    attribute the second producer's occurrences to the first). It travels to
    ``add_finding`` as ``dedup_key`` — the same identity used to group within a
    run is the one used to fold across runs.
    """
    finding_type, signature, file_path, line = _issue_collapse_key(issue)
    return json.dumps([finding_type, tool_name, signature, file_path, line], separators=(',', ':'))


def _group_build_issues(issues: list[Issue]) -> list[tuple[Issue, int, str]]:
    """Collapse identical issues into ``(representative, occurrence_count, severity)``.

    Order is first-seen, so the cap below keeps the first distinct failures a
    run reported rather than an arbitrary subset. The severity is the HIGHEST in
    the group: a warning seen first must not downgrade the error that follows it
    at the same location.
    """
    groups: dict[tuple[str, str, str | None, int | None], tuple[Issue, int, str]] = {}
    for issue in issues:
        key = _issue_collapse_key(issue)
        severity = _classify_finding_severity(issue)
        group = groups.get(key)
        if group is None:
            groups[key] = (issue, 1, severity)
        else:
            highest = 'error' if 'error' in (group[2], severity) else severity
            groups[key] = (group[0], group[1] + 1, highest)
    return list(groups.values())


def _build_issue_payload(issue: Issue, tool_name: str, command_str: str, severity: str) -> dict[str, Any]:
    """Translate one parsed Issue into the ``add_finding`` payload it files."""
    finding_type = _classify_issue_finding_type(issue)
    file_path = issue.file or None
    line = issue.line if isinstance(issue.line, int) and issue.line > 0 else None

    title_prefix = {
        'test-failure': 'Test failure',
        'lint-issue': 'Lint issue',
        'build-error': 'Build error',
    }[finding_type]

    location = ''
    if file_path:
        location = f' in {file_path}'
        if line:
            location = f' in {file_path}:{line}'
    category_suffix = f' [{issue.category}]' if issue.category else ''
    title = f'{title_prefix}{location}{category_suffix}: {issue.message[:80]}'

    detail_lines = [
        f'tool: {tool_name}',
        f'command: {command_str}',
        f'category: {issue.category or "(none)"}',
        f'severity: {issue.severity}',
    ]
    if file_path:
        detail_lines.append(f'file: {file_path}')
    if line:
        detail_lines.append(f'line: {line}')
    if issue.stack_trace:
        detail_lines.append('')
        detail_lines.append('--- stack trace ---')
        detail_lines.append(issue.stack_trace)
    # The representative detail block carries the *why* of an issue —
    # round-trip it into the finding store so a triage reader gets it without
    # a raw-log re-read. Populated by the parsers that capture one: the
    # pyproject one (a per-signature traceback/assertion body) and the Maven
    # one (a compiler error's ``symbol:`` / ``location:`` continuation lines).
    if issue.detail:
        detail_lines.append('')
        detail_lines.append('--- failure detail ---')
        detail_lines.append(issue.detail)
    detail_lines.append('')
    detail_lines.append('--- message ---')
    detail_lines.append(issue.message)

    return {
        'finding_type': finding_type,
        'title': title,
        'detail': '\n'.join(detail_lines),
        'file_path': file_path,
        'line': line,
        'module': tool_name,
        'rule': issue.category or None,
        'severity': severity,
        'dedup_key': _issue_dedup_key(issue, tool_name),
    }


def _store_cap_summary(
    plan_id: str,
    tool_name: str,
    command_str: str,
    grouped: list[tuple[Issue, int, str]],
    stored_group_count: int,
    suppressed_groups: list[tuple[Issue, int, str]],
) -> dict[str, Any]:
    """File the ONE summary finding that stands in for the cap's suppressed issues.

    The summary inherits the finding type of the suppressed set — that type is
    what decides which analysis may clear the record at reconcile time. A mixed
    set inherits its LARGEST component; a tie is resolved to ``build-error`` when
    that type is one of the tied components, and otherwise to the alphabetically
    first of them (``lint-issue`` before ``test-failure``). The per-type
    composition is always named in the detail, AND carried machine-readably in
    ``suppressed_types``: the reconciler resolves a cap summary only when a run
    was entitled to clear EVERY component, so a green compile can never mark
    suppressed lint issues fixed. Severity is ``error`` when any suppressed issue
    was an error, so the summary of a suppressed-error set does not read as a
    warning. The title names producer, cap and command, so ``deduplicate`` folds
    an unchanged overflow set into its own record (the short-circuit guard then
    keeps seeing that record's ownership) instead of appending a fresh unowned
    summary.
    """
    from _findings_core import add_finding

    suppressed_issues = sum(count for _, count, _ in suppressed_groups)
    breakdown: dict[str, int] = {}
    severities: set[str] = set()
    for issue, count, severity in suppressed_groups:
        finding_type = _classify_issue_finding_type(issue)
        breakdown[finding_type] = breakdown.get(finding_type, 0) + count
        severities.add(severity)
    breakdown_text = ', '.join(f'{finding_type}={count}' for finding_type, count in sorted(breakdown.items()))
    # Largest component first; on a tie, `build-error` (the blocking union home)
    # wins over the others, and the remaining ties fall to the alphabetically
    # first key — the docstring's rule, implemented rather than described.
    summary_type = max(
        sorted(breakdown), key=lambda finding_type: (breakdown[finding_type], finding_type == 'build-error')
    )
    severity = 'error' if SEVERITY_ERROR in severities else 'warning'
    # The summary's identity is the SET of suppressed findings, not the counts:
    # an unchanged overflow folds into its existing (possibly task-owned) record,
    # while a different set that happens to suppress the same number is a new
    # summary. A count-based title alone cannot tell those apart.
    suppressed_identity = json.dumps(
        sorted(_issue_dedup_key(issue, tool_name) for issue, _, _ in suppressed_groups),
        separators=(',', ':'),
    )

    title = (
        f'Build findings suppressed: {suppressed_issues} issue(s) over the '
        f'{tool_name} cap of {BUILD_FINDINGS_STORE_CAP} ({command_str})'
    )
    detail_lines = [
        f'producer: {tool_name}',
        f'command: {command_str}',
        f'cap: {BUILD_FINDINGS_STORE_CAP} distinct findings per producer and command run',
        f'distinct_groups: {len(grouped)}',
        f'stored_groups: {stored_group_count}',
        f'suppressed_groups: {len(suppressed_groups)}',
        f'suppressed_issues: {suppressed_issues}',
        f'suppressed_breakdown: {breakdown_text}',
        '',
        'Issues beyond the cap were not filed individually. The cap bounds one noisy run;',
        'raise it only after the run itself is fixed, because the suppressed issues are',
        'still reported here rather than silently dropped.',
    ]
    return add_finding(
        plan_id=plan_id,
        finding_type=summary_type,
        title=title,
        detail='\n'.join(detail_lines),
        module=tool_name,
        rule=BUILD_FINDINGS_CAP_RULE,
        severity=severity,
        occurrence_count=1,
        suppressed_count=suppressed_issues,
        suppressed_types=sorted(breakdown),
        dedup_key=suppressed_identity,
        refresh_on_fold={
            'title': title,
            'detail': '\n'.join(detail_lines),
            'severity': severity,
            'suppressed_count': suppressed_issues,
            'suppressed_types': sorted(breakdown),
        },
        deduplicate=True,
    )


def _store_build_findings(
    plan_id: str,
    tool_name: str,
    issues: list[Issue],
    command_str: str,
) -> tuple[int, int, list[str], dict[str, Any]]:
    """Store parsed build issues as findings, behind a stated bound.

    Returns ``(count_seen, count_stored, store_failures, bound)``.

    Two bounds run between parse and store, and neither is a silent drop:

    - **Collapse.** Identical issues — same finding type, same normalised
      message signature, same location — become ONE finding whose
      ``occurrence_count`` states how many detections it represents.
    - **Cap.** One invocation files at most :data:`BUILD_FINDINGS_STORE_CAP`
      distinct findings — one run has exactly one producer and one command, which
      is what the bound is stated per. The remaining groups are replaced by ONE
      summary finding (rule :data:`BUILD_FINDINGS_CAP_RULE`) whose
      ``suppressed_count`` states how many issues it stands for. That record's
      identity is (producer, command, suppressed count), so an UNCHANGED overflow
      re-detected by a later run folds into it — reopening it when it was fixed,
      carrying its ``fix_task_number``, so the short-circuit guard keeps seeing an
      owned recurrence rather than filing fresh triage work. A run whose
      suppressed count differs has a different identity and files its own
      summary. A second failing run of the same command still applies the cap to
      ITS OWN issues; the cap bounds what one run can add, not the store's
      lifetime total.

    The store therefore gains at most ``BUILD_FINDINGS_STORE_CAP`` distinct
    findings plus one summary record per distinct overflow shape.

    ``count_stored`` counts the issues REPRESENTED in the store — a collapsed
    group's occurrences, plus the issues the summary stands for — not the number
    of records written. ``expected_stored`` therefore equals ``count_seen``
    whenever the bound did its job, so the caller's producer-mismatch check never
    reports a mismatch for a bound this wrapper applied itself. A genuine store
    fault still moves the two apart: the occurrences of a group whose
    ``add_finding`` was rejected are not counted, and the summary's own rejection
    leaves its figure uncounted too.

    The add runs with the store's ``deduplicate`` opt-in, so a re-detected
    failure folds into its existing record — ``deduplicated``, ``reopened`` or
    ``kept`` — and the group's occurrences are added onto that record's
    ``occurrence_count`` rather than accumulating a second pending copy the
    short-circuit guard would count as new; those statuses still count as stored
    because the finding IS represented in the store (membership in
    ``PLAN_PERSIST_OK``, never ``status == 'success'``).
    """
    from _findings_core import PLAN_PERSIST_OK, add_finding

    count_seen = len(issues)
    count_stored = 0
    store_failures: list[str] = []

    grouped = _group_build_issues(issues)
    stored_groups = grouped[:BUILD_FINDINGS_STORE_CAP]
    suppressed_groups = grouped[BUILD_FINDINGS_STORE_CAP:]
    suppressed_issues = sum(count for _, count, _ in suppressed_groups)
    bound: dict[str, Any] = {
        'cap': BUILD_FINDINGS_STORE_CAP,
        # Counted from groups that were ACTUALLY stored, below: a group whose
        # write was rejected was not collapsed into anything, so publishing it
        # here would claim a bound that never reached the store.
        'grouped_issues': 0,
        'suppressed_issues': suppressed_issues,
    }

    for issue, occurrences, severity in stored_groups:
        try:
            add_result = add_finding(
                plan_id=plan_id,
                occurrence_count=occurrences,
                deduplicate=True,
                **_build_issue_payload(issue, tool_name, command_str, severity),
            )
        except Exception as exc:  # a store fault must not hide the writes already made
            store_failures.append(f'{issue.message[:40]} ({type(exc).__name__})')
            continue
        if add_result.get('status') in PLAN_PERSIST_OK:
            count_stored += occurrences
            bound['grouped_issues'] += occurrences - 1
        else:
            store_failures.append(issue.message[:60])

    if suppressed_groups:
        try:
            summary_result = _store_cap_summary(
                plan_id=plan_id,
                tool_name=tool_name,
                command_str=command_str,
                grouped=grouped,
                stored_group_count=len(stored_groups),
                suppressed_groups=suppressed_groups,
            )
        except Exception as exc:
            summary_result = {'status': 'error', 'message': f'{type(exc).__name__}: {exc}'}
        if summary_result.get('status') in PLAN_PERSIST_OK:
            count_stored += suppressed_issues
        else:
            store_failures.append('cap summary finding rejected')

    return count_seen, count_stored, store_failures, bound


def _record_producer_mismatch(
    plan_id: str,
    tool_name: str,
    command_str: str,
    count_seen: int,
    count_stored: int,
    store_failures: list[str],
) -> dict[str, str] | None:
    """Emit a Q-Gate finding when a build run's parsed-issue count does not
    match the count successfully stored in the findings store.

    This emitter's whole purpose is to report findings that were lost, so its own
    persist can never be fire-and-forget. Returns ``None`` when the finding
    reached the store (status in ``QGATE_PERSIST_OK``), and a failure descriptor
    — ``{'title', 'detail', 'message'}`` — when the primitive REJECTED it, so the
    caller propagates ``qgate_persist_failed`` into the build result instead of
    swallowing the loss at the emitter.
    """
    from _findings_core import QGATE_PERSIST_OK, add_qgate_finding

    detail = (
        f'count_seen={count_seen}, '
        f'count_stored={count_stored}, '
        f'expected_stored={count_seen}, '
        f'store_failures={store_failures}'
    )
    title = f'(producer-mismatch) {tool_name} build run'
    full_detail = f'command={command_str} ; {detail}'
    result = add_qgate_finding(
        plan_id=plan_id,
        phase='5-execute',
        source='qgate',
        finding_type='build-error',
        title=title,
        detail=full_detail,
    )
    if result.get('status') not in QGATE_PERSIST_OK:
        return {
            'title': title,
            'detail': full_detail,
            'message': str(result.get('message', '')),
        }
    return None


def _reconcile_pending_build_findings(
    plan_id: str,
    command_str: str,
    analyses: frozenset[str] | None,
    tests_run: int | None,
) -> int:
    """Terminalize pending build findings the green run was ENTITLED to clear.

    A prior failing run appends ``build-error`` / ``test-failure`` /
    ``lint-issue`` findings to the per-type store. When the build subsequently
    succeeds, some of those findings are stale — the failure they recorded has
    been fixed — and nothing else resolves them, leaving the Q-Gate store dirty.

    **A green exit code is not the evidence.** Entitlement is decided by
    :func:`_build_examined.clearable_finding_types` from two facts about the run
    that just went green: which analyses it actually performed, and how many tests
    it actually executed. A type is cleared only when the run performed an analysis
    that can reach it — a ``compile`` cannot evaluate a lint-issue at any scope, so
    its green says nothing about that dimension and clears nothing in it. A run
    whose population could not be determined at all clears nothing whatsoever.
    ``test-failure`` keeps the stronger, pre-existing requirement of a MEASURED
    non-zero executed-test count, and an unknown count is never read as a zero that
    merely happens to refuse.

    The population the decision was made on is stamped into every resolution
    detail via :func:`_build_examined.population_label`, so a reader of a resolved
    finding can see what was examined rather than having to trust that something
    was.

    Args:
        plan_id: The plan owning the finding store.
        command_str: The green command whose entitlement is being spent.
        analyses: The analyses this run performed, or ``None`` when the population
            could not be determined.
        tests_run: The measured executed-test count — ``passed + failed``
            (:attr:`UnitTestSummary.executed`), NOT the collected ``total``, which
            also counts SKIPPED tests — or ``None`` when unknown. A skips-only run
            executed nothing, so it may clear no ``test-failure`` finding.

    Returns:
        The count of findings resolved — ``0`` both when nothing was pending and
        when the run was entitled to clear nothing. The caller distinguishes the
        two from :func:`_build_examined.refusal_reason`, which is ``None`` only in
        the former case.
    """
    from _findings_core import resolve_findings_by_type

    clearable_types = clearable_finding_types(analyses, tests_run)
    if not clearable_types:
        return 0

    detail = (
        f'auto-resolved by green build '
        f'({population_label(analyses, tests_run)}; '
        f'types entitled: {", ".join(clearable_types)} '
        f'of {", ".join(BUILD_FINDING_TYPES)}): {command_str}'
    )
    reconcile_result = resolve_findings_by_type(
        plan_id=plan_id,
        finding_types=clearable_types,
        to_resolution='fixed',
        detail=detail,
        exclude_rule=BUILD_FINDINGS_CAP_RULE,
    )
    resolved = int(reconcile_result.get('resolved_count', 0)) if reconcile_result.get('status') == 'success' else 0
    return resolved + _resolve_eligible_cap_summaries(plan_id, clearable_types, detail)


def _resolve_eligible_cap_summaries(plan_id: str, clearable_types: tuple[str, ...] | list[str], detail: str) -> int:
    """Resolve the pending cap summaries whose EVERY component type this run examined.

    A cap summary carries ``suppressed_types`` — the finding types it stands in
    for. Its own ``type`` is a single inherited component, so resolving it by type
    alone would let a green ``compile`` mark suppressed lint issues fixed, which
    the reconciliation contract forbids. The summary therefore clears only when
    the run's entitled set covers all of its components. A summary with no
    recorded components (a record predating the field) stays pending — the
    fail-closed direction.
    """
    from _findings_core import query_findings, resolve_finding

    entitled = set(clearable_types)
    resolved = 0
    for record in query_findings(plan_id)['findings']:
        if record.get('rule') != BUILD_FINDINGS_CAP_RULE or record.get('resolution') != 'pending':
            continue
        components = set(record.get('suppressed_types') or [])
        if not components or not components <= entitled:
            continue
        result = resolve_finding(plan_id, str(record['hash_id']), 'fixed', detail=detail)
        if result.get('status') == 'success':
            resolved += 1
    return resolved


# Maximum number of error rows surfaced on a failing build result. The cap
# bounds output size; the `truncated` marker (see `_cap_errors_with_truncation`)
# reconciles it against the true total so count-vs-shown never silently disagree.
_ERRORS_EMIT_CAP = 20


def _issue_failure_signature(issue: Issue) -> str:
    """Return the dedup key for a test-failure Issue.

    Keys on ``issue.signature`` — the full, un-truncated parser-computed identity
    (assertion type + normalized message + failing frame), which is identical
    across failures that share one root cause, so it collapses N failures sharing
    a cause to one shown row. ``issue.detail`` is NOT used as identity: it is the
    truncated presentation block (capped to a display length by the parser), so
    two distinct root causes whose blocks share a truncated prefix would collide.
    Parsers that do not populate ``signature`` (Maven/Gradle/npm, the out-of-scope
    follow-on) fall back to a per-failure ``category:file:line:message`` key, which
    never over-dedups distinct terse failures.
    """
    if issue.signature:
        return f'sig:{issue.signature}'
    return f'msg:{issue.category}:{issue.file}:{issue.line}:{issue.message}'


def _cap_errors_with_truncation(errors: list[Issue], cap: int = _ERRORS_EMIT_CAP) -> tuple[list[Issue], int]:
    """Dedup test-failure errors by signature, then cap, reconciling the total.

    Test-failure errors are collapsed to one row per unique failure signature so
    the shown set represents ALL root causes rather than the first ``cap`` raw
    lines; non-test errors (build / lint) are never deduped. The shown set is
    then capped at ``cap``. The returned ``truncated`` count equals
    ``len(errors) - len(shown)`` so ``len(shown) + truncated`` always reconstructs
    the true total — count-vs-shown can never silently disagree.

    Because this cap lives in the SHARED helper, the reconciliation applies to
    Maven/Gradle/npm as well as pyproject: the cap and the ``truncated`` marker are
    correct for every build tool, whatever its parser's per-failure message style.
    """
    total = len(errors)
    deduped: list[Issue] = []
    seen_signatures: set[str] = set()
    for issue in errors:
        if _classify_issue_finding_type(issue) == 'test-failure':
            signature = _issue_failure_signature(issue)
            if signature in seen_signatures:
                continue
            seen_signatures.add(signature)
        deduped.append(issue)

    shown = deduped[:cap]
    truncated = total - len(shown)
    return shown, truncated


def _issues_from_routed_errors(rows: list[dict[str, Any]]) -> list[Issue]:
    """Rehydrate the INNER wrapper's ``errors[]`` rows into Issue objects.

    Every row on an emitted ``errors[]`` table is an ERROR by construction — the
    producer partitioned by severity before emitting, and warnings go to their own
    array — so the severity is reinstated rather than read off a field the wire
    shape does not carry.

    ``signature`` is deliberately left unset: it is the parser-computed dedup
    identity and the wire shape does not carry it, so the shown-set dedup falls
    back to its per-failure ``category:file:line:message`` key. That is the
    correct outcome here, because the inner wrapper already applied the signature
    dedup before emitting these rows.
    """
    issues: list[Issue] = []
    for row in rows:
        line = row.get('line')
        issues.append(
            Issue(
                file=row.get('file') or None,
                line=line if isinstance(line, int) else None,
                message=str(row.get('message') or ''),
                severity=SEVERITY_ERROR,
                category=str(row.get('category') or '') or None,
                detail=row.get('detail') or None,
            )
        )
    return issues


def _non_finish_evidence(
    log_file: str,
    command_str: str,
    parser_fn: ParserFn,
    parser_needs_command: bool,
    label: str,
) -> dict:
    """Parse the partial log of a NON-FINISH for the evidence it actually proves.

    Shared by the ``timeout`` and ``killed`` branches of :func:`cmd_run_common`.
    A run that did not finish may still have completed its whole test suite
    before the kill (a hang in teardown, coverage aggregation, or process
    shutdown), and discarding the log would make every non-finish look equally
    uninformative.

    Only a ZERO-FAILURE summary is returned. A summary carrying failures is not
    evidence that the suite completed — those failures may be the partial output
    of a run that was interrupted mid-flight — so surfacing them would assert
    more than the log proves, and would let a non-finish present itself as a red
    test. A missing or unparseable log degrades to no evidence with a
    ``[WARNING]`` on stderr, never a crash.

    Args:
        log_file: Path to the partial captured output.
        command_str: The command that was executed (for command-aware parsers).
        parser_fn: The tool's log parser.
        parser_needs_command: Whether ``parser_fn`` takes the command string.
        label: Condition name used in the stderr warning (``Timeout`` /
            ``Killed``).

    Returns:
        ``{'tests': summary}`` (plus ``tool_duration_seconds`` when the parser
        supplied one) for a zero-failure summary, else ``{}``. A result without a
        log has no evidence.
    """
    if not log_file:
        return {}
    try:
        if parser_needs_command:
            _, test_summary, _ = parser_fn(log_file, command_str)
        else:
            _, test_summary, _ = parser_fn(log_file)
    except Exception as parse_err:
        print(f'[WARNING] {label} evidence parse failed: {parse_err}', file=sys.stderr)
        return {}

    extra: dict = {}
    if test_summary is not None and test_summary.failed == 0:
        extra['tests'] = test_summary
        tool_duration = getattr(test_summary, 'duration_seconds', None)
        if tool_duration is not None:
            extra['tool_duration_seconds'] = tool_duration
    return extra


#: The fields that name the bound a non-finish was measured against: the applied
#: bound, the path that produced it, and the key a learned bound is stored under.
_APPLIED_BOUND_FIELDS = ('timeout_used_seconds', 'timeout_source', 'command_key')


def _applied_bound_fields(result: DirectCommandResult) -> dict:
    """Return the applied-bound fields ``result`` actually carries.

    Shared by the ``timeout`` and ``killed`` branches of :func:`cmd_run_common`.
    Each field is copied only when the producer supplied it, so an unknown bound
    stays absent on the emitted payload instead of being rendered as a value.

    Args:
        result: The execution result being rendered.

    Returns:
        The subset of :data:`_APPLIED_BOUND_FIELDS` present and non-``None``.
    """
    return {field: result[field] for field in _APPLIED_BOUND_FIELDS if result.get(field) is not None}  # type: ignore[literal-required]


def _measured_executed(test_summary: UnitTestSummary | None) -> int | None:
    """Return the summary's executed count only when it is a measurement.

    ``None`` when no summary parsed, or when the parser declared its summary
    ``unmeasured`` (it could not tell summary lines from other count lines). The
    unmeasured summary's ``failed`` count is still read directly by the
    truthful-status checks; only its executed count is withheld from the places
    that publish it as a measured population.
    """
    if test_summary is None or test_summary.population == POPULATION_UNMEASURED:
        return None
    return test_summary.executed


def _publish_qgate_diagnostic(
    output: dict[str, Any],
    qgate_persist_failure: dict[str, str] | None,
    child_qgate_failed: bool,
    child_qgate_failure: Any,
) -> None:
    """Publish the failed-mismatch descriptor this run is responsible for.

    A locally failed mismatch wins (this run tried to record one). On a routed
    run there is no local attempt — the child is the writer — so the child's own
    flag and descriptor are forwarded instead. Without that, a child whose
    producer-mismatch finding could not be persisted reports a plain build
    failure and the loss is invisible.
    """
    if qgate_persist_failure is not None:
        output['qgate_persist_failed'] = True
        output['qgate_persist_failure'] = qgate_persist_failure
        return
    if child_qgate_failed:
        output['qgate_persist_failed'] = True
        if isinstance(child_qgate_failure, dict):
            output['qgate_persist_failure'] = child_qgate_failure


def _publish_findings_bound(output: dict[str, Any], findings_bound: dict[str, Any] | None) -> None:
    """Attach the auto-store's bound block to a failing run's result.

    A bound the store applied is published with the result, never left to be
    inferred from a count: a reader sees which cap ran and how many issues were
    collapsed or suppressed. Attached only when the bound actually changed what
    was stored, so a clean run's TOON is unchanged.
    """
    if not findings_bound:
        return
    grouped_issues = findings_bound.get('grouped_issues') or 0
    suppressed_issues = findings_bound.get('suppressed_issues') or 0
    if not (grouped_issues or suppressed_issues):
        return
    output['findings_bound'] = {
        'cap': findings_bound.get('cap'),
        'grouped_issues': grouped_issues,
        'suppressed_issues': suppressed_issues,
    }


def cmd_run_common(
    result: DirectCommandResult,
    parser_fn: ParserFn,
    tool_name: str,
    output_format: str = 'toon',
    mode: str = 'actionable',
    project_dir: str = '.',
    parser_needs_command: bool = False,
    plan_id: str | None = None,
    command_args: str | None = None,
) -> int:
    """Common cmd_run logic shared across all build skills.

    Handles the execute_direct() result: routes each status to the appropriate
    formatter and parses build failures for structured errors.

    **Only a genuine failure reaches the build-failure path.** The two
    NON-FINISHES (``timeout``, ``killed``) and the undetermined outcome
    (``indeterminate``) each get their own branch, and none of them stores
    findings or synthesises an ``errors[]`` row. A PRE-TOOL refusal — the build
    process stopped before any tool ran, so the result names a member of
    ``PRE_TOOL_FAULT_ERRORS`` — is re-emitted as itself for the same reason. That
    asymmetry is the point: the
    build-failure path below asserts the build ran and failed — it stores every
    parsed issue as a finding and, when the parser found none, manufactures a
    synthetic ``build_failure`` row so ``status`` and ``errors[]`` cannot
    contradict each other. Routing anything but a real failure through it
    fabricates exactly that failure out of a log that proves nothing, which is how
    a harness kill came to be presented as a red test.

    Note: Uses format_toon()/format_json() from _build_format for all output.
    Both paths share the same normalization logic — format_toon delegates to
    serialize_toon after ordering fields; format_json normalizes Issue objects.

    Args:
        result: DirectCommandResult from execute_direct().
        parser_fn: Log parser function. Called as parser_fn(log_file) or
            parser_fn(log_file, command) depending on parser_needs_command.
        tool_name: Build tool name for acceptable warnings lookup
            (e.g., 'maven', 'gradle', 'npm', 'python').
        output_format: Output format ('toon' or 'json').
        mode: Output mode ('actionable', 'structured', 'errors').
        project_dir: Project root directory for warning pattern lookup.
        parser_needs_command: If True, passes command string as second arg to parser_fn.
        plan_id: The plan owning the finding store. Producer-side finding
            storage and green-build reconciliation engage ONLY when
            :func:`names_real_plan` accepts it, so a plan-less build parses and
            formats exactly as it always has.
        command_args: The invocation's canonical ``--command-args`` value (e.g.
            ``'quality-gate plan-marshall'``). It is the substrate the
            examined-analysis population is derived from, so a green build can
            only clear findings in dimensions it actually examined. Omitting it
            yields an UNKNOWN population, which clears nothing — the fail-closed
            default, never a silent full-entitlement one.

    Returns:
        The process exit code. The build's status is modelled in the emitted
        payload, so ``0`` is the answer for ``success``, for the ``killed`` /
        ``timeout`` / ``indeterminate`` / ``running`` non-finishes, and for a build
        that ran and failed. The two exceptions are the faults that produced no
        build verdict at all: ``1`` for a LAUNCH fault, and the CHILD's own
        positive code for a PRE-TOOL refusal — so the direct and routed routes
        answer the same number (exit ``2`` for ``worktree_resolution_failed``),
        falling back to ``1`` when the child stated a non-positive one.
    """
    base_formatter = format_json if output_format == 'json' else format_toon

    # The queue facts are produced by the routing seam (how long the build waited,
    # its place in the queue, whether it runs alone), and every branch below
    # REBUILDS the emitted payload from the fields it names. Wrapping the
    # formatter is what carries those facts through every branch — hand-back,
    # success, failure, timeout, killed, indeterminate — instead of adding them to
    # each payload construction, where a new branch would silently drop them and the
    # operator would lose the only signal that the build was serialised rather
    # than slow.
    queue_facts = {name: value for name, value in result.items() if name in JOB_VIEW_FIELDS}
    queued = result.get('queued_seconds')
    if isinstance(queued, int) and not isinstance(queued, bool) and queued >= 0:
        queue_facts['queued_seconds'] = queued
    # A routed build names the caller variables its build tool steers by that the
    # server did not apply. Every status branch rebuilds the payload, so the names
    # and their hint travel through the same formatter wrapper as the queue facts.
    result_fields: dict[str, Any] = dict(result)
    env_facts = {name: result_fields[name] for name in ENV_NOT_APPLIED_FIELDS if result_fields.get(name)}

    def formatter(output: dict[str, Any]) -> str:
        return base_formatter({**output, **queue_facts, **env_facts})

    log_file = result['log_file']
    command_str = result['command']
    print(f'[EXEC] {command_str}', file=sys.stderr)

    # Handle launch faults (wrapper not found, the job log could not be written)
    #
    # The leg is keyed on the CLASS — a member of ``LAUNCH_FAULT_ERRORS`` — not on
    # ``exit_code == -1``. A log fault the daemon detects AFTER the child ran
    # carries the child's observed code (0 or 1, never -1); keying on -1 let exactly
    # that result fall through to the build-failure path below, where it read as a
    # red ``build_failed`` with a synthetic "see full log" row for a log that no
    # longer exists, and both the class and its reason were lost. The PRE-SPAWN
    # shape is unchanged: no child ran, so the code it emits is still -1.
    raw_error = str(result.get('error') or '')
    if result['status'] == 'error' and (result['exit_code'] == -1 or raw_error in LAUNCH_FAULT_ERRORS):
        # A carried identifier wins when the producer stated one: a routed result
        # already names the INNER fault class, and re-deriving it from the message
        # text would re-classify a log-file fault as an execution fault.
        error_type = ERROR_EXECUTION_FAILED
        if raw_error in LAUNCH_FAULT_ERRORS:
            error_type = raw_error
        elif 'log file' in raw_error.lower():
            error_type = ERROR_LOG_FILE_FAILED

        # The three facts that separate a launch fault from a daemon fault travel
        # with the result. They are attached only when present, so a result that
        # states none reads as "unstated" rather than as an empty directory.
        fault_extra = {name: result[name] for name in ('reason', 'wrapper', 'project_dir') if result.get(name)}
        err_output = error_result(
            error=error_type,
            # The observed code travels too: a fault detected after the child ran
            # carries that child's code, and replacing it with -1 would claim a
            # launch that never happened. A PRE-SPAWN fault has none, so it keeps -1.
            exit_code=int(result['exit_code']),
            duration_seconds=int(result.get('duration_seconds', 0) or 0),
            log_file=log_file,
            command=command_str,
            **fault_extra,
        )
        print(formatter(err_output))
        return 1

    # Handle a PRE-TOOL refusal — the build process stopped before any tool ran.
    #
    # This branch precedes the build-failure path for the same reason the launch-
    # fault branch above does: the failure path asserts that the build ran and
    # failed, stores findings from a log that holds no per-test rows, and (with
    # none parsed) manufactures one synthetic ``build_failure`` row. Reporting a
    # routing fault — a plan tree that would not resolve, two routing flags at
    # once, an executor that refused the dispatch — through that path turns a
    # routing fault into a red build with a fabricated failure row. The result
    # already carries the child's own name, reason and exit code, so they are
    # re-emitted verbatim and the process exits with the child's own code.
    if result['status'] == 'error' and str(result.get('error') or '') in PRE_TOOL_FAULT_ERRORS:
        fault_extra = {name: result[name] for name in ('reason', 'message', 'project_dir') if result.get(name)}
        fault_output = error_result(
            error=str(result['error']),
            exit_code=int(result['exit_code']),
            duration_seconds=result['duration_seconds'],
            log_file=log_file,
            command=command_str,
            **fault_extra,
        )
        print(formatter(fault_output))
        return int(result['exit_code']) if int(result['exit_code']) > 0 else 1

    # Handle a KILL — a stop our own bound did not cause.
    #
    # This branch precedes the timeout branch deliberately: a kill and a timeout
    # are the two non-finishes, and the one thing that separates them is whether
    # our own bound fired. The timeout branch may only claim a run our own bound
    # terminated, so a kill must be routed out before it can be read as one.
    # The result carries the kill's own diagnostic fields (`error: killed` and
    # the shared no-blind-retry `message`), and BOTH are propagated onto the
    # emitted payload rather than reconstructed — a reconstruction drops them and
    # the discriminator the daemon had already computed never reaches a consumer.
    if result['status'] == STATUS_KILLED:
        killed_extra = _non_finish_evidence(log_file, command_str, parser_fn, parser_needs_command, 'Killed')
        # The bound that did NOT fire is still diagnostic: it says how much
        # headroom the run had left when the kill arrived, which is what
        # separates "killed near its limit" from "killed early". The timeout
        # branch preserves it, so this one does too.
        killed_extra.update(_applied_bound_fields(result))
        # Why a server ended the job, and what it refused, belong to the same diagnostic.
        killed_extra.update({name: stated for name in ('reason', REFUSAL_FIELD) if (stated := result.get(name))})
        killed_output = killed_result(
            exit_code=result['exit_code'],
            duration_seconds=result['duration_seconds'],
            log_file=log_file,
            command=command_str,
            **killed_extra,
        )
        message = result.get('message')
        if message:
            killed_output['message'] = message
        print(formatter(killed_output))
        return 0  # Status modeled in output, not exit code

    # Handle an UNDETERMINED outcome — no branch above could resolve it.
    #
    # It needs its own branch for the same reason the two non-finishes do: the
    # build-failure path below would parse the log, store findings, and
    # synthesise a `build_failure` row, manufacturing a verdict out of a case
    # whose defining property is that no verdict exists. The producer's own
    # `message` says WHY it could not be determined and is carried through — it
    # is the only actionable content such a result has.
    if result['status'] == STATUS_INDETERMINATE:
        indeterminate_output = indeterminate_result(
            str(result.get('message') or 'the build outcome could not be determined'),
            result['duration_seconds'],
            log_file,
            command_str,
            exit_code=result['exit_code'],
            **_non_finish_evidence(log_file, command_str, parser_fn, parser_needs_command, 'Indeterminate'),
        )
        print(formatter(indeterminate_output))
        return 0  # Status modeled in output, not exit code

    # Handle a RUNNING hand-back — a daemon-routed build that outlived the
    # wrapper's bounded wait. Not a verdict: the build is still working on the
    # daemon, so the payload carries job_id + job_status for re-attach. It
    # stores no findings, synthesises no errors[], and takes no ledger row —
    # only a terminal route does that. Status modeled in output, not exit code.
    if result['status'] == STATUS_RUNNING:
        running_output: dict[str, Any] = {
            'status': STATUS_RUNNING,
            'exit_code': 0,
            'duration_seconds': result['duration_seconds'],
            'log_file': log_file,
            'command': command_str,
            'job_id': result.get('job_id', ''),
            # The observed daemon status when the producer carried one — `queued`
            # for a job that had not started when the bound expired — else
            # `running`.
            'job_status': result.get('job_status') or STATUS_RUNNING,
        }
        # A server that did not answer is not one that holds the job queued.
        running_output.update({name: said for name in (UNANSWERED_FIELD, 'message') if (said := result.get(name))})
        print(formatter(running_output))
        return 0  # Status modeled in output, not exit code

    # Handle timeout
    if result['status'] == 'timeout':  # The bound travels as the producer reported it. A result that carries
        # none (a version-skewed daemon) emits no `timeout_used_seconds` at all
        # rather than a number this layer would have to invent.
        timeout_bound = _applied_bound_fields(result)
        timeout_output = timeout_result(
            timeout_used_seconds=timeout_bound.pop('timeout_used_seconds', None),
            duration_seconds=result['duration_seconds'],
            log_file=log_file,
            command=command_str,
            **timeout_bound,
            **_non_finish_evidence(log_file, command_str, parser_fn, parser_needs_command, 'Timeout'),
        )
        print(formatter(timeout_output))
        return 0  # Status modeled in output, not exit code

    # Success case
    if result['status'] == 'success':
        # Fail-closed truthful-status cross-check (ADR-009): a zero exit code is
        # not sufficient to declare success. Surefire testFailureIgnore and a
        # reactor --fail-never can exit 0 while tests errored, so parse the log
        # and downgrade to the build-failure path when any test failed — an
        # exit-0-with-test-errors run reports error, never success. A genuine
        # BUILD FAILURE already carries a non-zero exit and never reaches here.
        try:
            if parser_needs_command:
                _, test_summary, _ = parser_fn(log_file, command_str)
            else:
                _, test_summary, _ = parser_fn(log_file)
        except Exception as parse_err:
            print(f'[WARNING] Truthful-status cross-check parse failed: {parse_err}', file=sys.stderr)
            test_summary = None

        if test_summary is None or test_summary.failed == 0:
            # WHAT THIS RUN EXAMINED is the evidence that authorises clearing a
            # finding — not the exit code. Two independent facts are derived and
            # then PUBLISHED on the emitted result, so the clearing decision's
            # population is never implicit and a consumer can re-derive the
            # verdict without re-reading the log:
            #
            #   analyses  — which analysis kinds the canonical command performs.
            #               `None` when the command is not one the canonical
            #               vocabulary describes: undetermined, not empty.
            #   tests_run — the MEASURED executed-test count. `None` when the run
            #               was supposed to execute tests but no summary parsed;
            #               a zero is emitted only when a non-test gate genuinely
            #               executed none.
            analyses = examined_analyses(command_args)
            # A DAEMON-ROUTED build carries the inner wrapper's own measured count
            # on the result (`routed_tests_run`), and it WINS over this layer's
            # re-parse. The log a routed run hands back is the daemon job log —
            # the wrapper's emitted TOON, not the raw test-runner output — so
            # re-parsing it yields no summary and the count would collapse to a
            # false zero over a fully-examined population. An in-process build
            # carries no such key and falls through to its own parse unchanged.
            #
            # `executed` (passed + failed), NOT `total`: `total` counts SKIPPED
            # tests too, so a suite that collected N and skipped every one of them
            # would present a non-zero executed-test count and clear a true,
            # already-recorded test-failure finding on the strength of a run that
            # tested nothing. That is the precise false-green the reconciliation
            # guard exists to prevent, so the guard must be fed the quantity its
            # own name states. A summary the parser declared `unmeasured` yields
            # no count at all, so `tests_population` stays "measured iff derived
            # from recognised summary blocks".
            routed_total = result.get('routed_tests_run')
            parsed_total = _measured_executed(test_summary)
            if routed_total is not None:
                parsed_total = int(routed_total)
            tests_run = resolve_tests_run(analyses, parsed_total)
            refusal = refusal_reason(analyses, tests_run)
            retained = '' if refusal is None else f' — no pending finding cleared ({refusal})'
            print(
                f'[EXEC] green build: {population_label(analyses, tests_run)}{retained}',
                file=sys.stderr,
            )

            # Terminalize the pending build findings this run was ENTITLED to
            # clear — the types whose analysis it actually performed. A run that
            # examined nothing, or whose population is unknown, clears nothing
            # (see _reconcile_pending_build_findings). A plan-less build owns no
            # finding store and reconciles nothing.
            if names_real_plan(plan_id):
                try:
                    _reconcile_pending_build_findings(
                        plan_id=plan_id,
                        command_str=command_str,
                        analyses=analyses,
                        tests_run=tests_run,
                    )
                except Exception as e:
                    print(f'[WARNING] Failed to reconcile pending build findings: {e}', file=sys.stderr)

            # `tests_run` is emitted ONLY when it was measured. A consumer reading
            # the field on an unmeasured run finds it ABSENT rather than zero —
            # the same "an unmeasured state must not render as a measured one"
            # rule the reconciliation above enforces, applied to the published
            # result. `tests_population` is the explicit discriminator so the
            # absence is legible rather than merely inferable.
            population_fields: dict[str, Any] = {
                'tests_population': 'measured' if tests_run is not None else 'unmeasured',
                'analyses_examined': (
                    'unknown' if analyses is None else (', '.join(sorted(analyses)) if analyses else 'none')
                ),
            }
            if tests_run is not None:
                population_fields['tests_run'] = tests_run
                # Hand the measured count back on the result so the routing
                # seam's ledger row names the population on every route.
                result['measured_tests_run'] = tests_run

            success_output = success_result(
                duration_seconds=result['duration_seconds'],
                log_file=log_file,
                command=command_str,
                exit_code=result['exit_code'],
                **population_fields,
            )
            # Fail-closed guard: never emit an untruthful success (success over a
            # non-zero exit code) from the run choke point.
            assert_truthful_status(success_output)
            print(formatter(success_output))
            return 0

        # Erroring tests over a zero exit code — fall through to the
        # build-failure path below so the emitted result reports error.
        print(
            f'[EXEC] truthful-status: {test_summary.failed} failed test(s) over exit 0 — reporting error',
            file=sys.stderr,
        )

    # Build failed - parse the log file for errors.
    # A producer-mismatch finding the persist primitive REJECTED is propagated
    # onto the emitted result rather than swallowed at the emitter, so a reader
    # cannot take a build result at face value while the mismatch finding was
    # lost.
    qgate_persist_failure: dict[str, str] | None = None
    # Captured BEFORE the parse: a routed child already stored and may have
    # published a bound and a failed-mismatch descriptor, and a parse that raises
    # must not make the parent forget what the child reported.
    child_bound = result.get('findings_bound')
    findings_bound: dict[str, Any] | None = child_bound if isinstance(child_bound, dict) else None
    child_qgate_failed = bool(result.get('qgate_persist_failed'))
    child_qgate_failure = result.get('qgate_persist_failure')
    try:
        if parser_needs_command:
            issues, test_summary, build_status = parser_fn(log_file, command_str)
        else:
            issues, test_summary, build_status = parser_fn(log_file)

        # A DAEMON-ROUTED failure carries the INNER wrapper's own structured rows
        # on the result (`routed_errors`), and they WIN over the re-parse above.
        # The log a routed run hands back is the daemon job log — the wrapper's
        # emitted TOON, not the raw test-runner output — so the parse finds no
        # per-test rows and the run falls through to the synthetic
        # `build_failure` row below, publishing "no structured errors were
        # parsed" over findings that were parsed perfectly well one layer in.
        # This is the same boundary rule `routed_tests_run` already follows: a
        # routed result carries what the routed job produced, and the outer
        # wrapper re-derives nothing it was handed. An in-process build carries
        # no such key and keeps its own parse unchanged.
        routed_errors = result.get('routed_errors')
        if routed_errors:
            issues = _issues_from_routed_errors(routed_errors)

        # Auto-store parsed issues as findings when --plan-id is provided.
        # Always-on for an IN-PROCESS run: every parsed issue (build-error /
        # test-failure / lint-issue) reaches the per-type finding store behind the
        # collapse and cap bounds described in `_store_build_findings`, before any
        # mode-specific warning filtering is applied. Producer-side mismatch
        # (parsed != represented) is surfaced as a Q-Gate finding. A plan-less
        # build owns no finding store and stores nothing.
        #
        # A DAEMON-ROUTED failure is the exception: its child re-ran this same argv
        # (the plan id included) and already stored its own issues under the plan.
        # The parent receives only the child's DISPLAY rows, so storing them again
        # would double-count every detection (a fold into the same record adds the
        # occurrences a second time). Exactly one writer per run therefore holds:
        # the child stores, the parent reports. The child's own `findings_bound`
        # and failed-mismatch descriptor were captured above and are re-published.
        if names_real_plan(plan_id) and not routed_errors:
            count_seen, count_stored, store_failures, findings_bound = _store_build_findings(
                plan_id=plan_id,
                tool_name=tool_name,
                issues=issues,
                command_str=command_str,
            )
            if count_stored != count_seen:
                qgate_persist_failure = _record_producer_mismatch(
                    plan_id=plan_id,
                    tool_name=tool_name,
                    command_str=command_str,
                    count_seen=count_seen,
                    count_stored=count_stored,
                    store_failures=store_failures,
                )

        # Partition issues into errors and warnings
        errors, warnings = partition_issues(issues)

        # SAFETY-NET: this branch is reached only when the build genuinely
        # failed (non-zero exit → error_result below sets status=error). If the
        # log parser extracted no structured error, the returned TOON would
        # carry status=error with an empty errors[] — a self-contradictory
        # result that hides the failure. Emit exactly one synthetic error row
        # pointing at the full log so status and errors[] can never contradict
        # each other, regardless of which tool parser ran.
        if not errors:
            errors = [
                Issue(
                    file=log_file,
                    line=None,
                    message=f'Build failed but no structured errors were parsed; see full log: {log_file}',
                    severity=SEVERITY_ERROR,
                    category='build_failure',
                )
            ]

        # Load acceptable warnings and filter based on mode
        patterns = load_acceptable_warnings(project_dir, tool_name)
        filtered_warnings = filter_warnings(warnings, patterns, mode)

        # Build result dict
        output: dict[str, Any] = error_result(
            error=ERROR_BUILD_FAILED,
            exit_code=result['exit_code'],
            duration_seconds=result['duration_seconds'],
            log_file=log_file,
            command=command_str,
        )

        # Add errors if present. Dedup test-failures by signature so the shown
        # set covers ALL root causes (not the first N raw lines), cap it, and
        # emit an explicit `truncated: N` marker whenever the shown set is
        # smaller than the total so count-vs-shown can never silently disagree.
        if errors:
            shown_errors, truncated_count = _cap_errors_with_truncation(errors)
            output['errors'] = shown_errors
            if truncated_count > 0:
                output['truncated'] = truncated_count

        # Add warnings if present
        if filtered_warnings:
            output['warnings'] = filtered_warnings[:10]
            if len(filtered_warnings) > 10:
                output['warnings_truncated'] = len(filtered_warnings) - 10

        # Add test summary if present
        if test_summary:
            output['tests'] = test_summary
            # Same hand-back as the green path: a failing run's executed count
            # is a measurement too, and the ledger row should carry it — unless
            # the parser declared the summary unmeasured.
            measured_executed = _measured_executed(test_summary)
            if measured_executed is not None:
                result['measured_tests_run'] = measured_executed

        _publish_qgate_diagnostic(output, qgate_persist_failure, child_qgate_failed, child_qgate_failure)

        _publish_findings_bound(output, findings_bound)

        print(formatter(output))

    except Exception as parse_err:
        # If parsing fails, still return the build failure but log the parse error
        print(f'[WARNING] Log parsing failed: {parse_err}', file=sys.stderr)
        output = error_result(
            error=ERROR_BUILD_FAILED,
            exit_code=result['exit_code'],
            duration_seconds=result['duration_seconds'],
            log_file=log_file,
            command=command_str,
        )
        _publish_qgate_diagnostic(output, qgate_persist_failure, child_qgate_failed, child_qgate_failure)
        # A bounded write that ALREADY happened stays visible even when the work
        # after it raised: the store was changed, so the result must say so.
        _publish_findings_bound(output, findings_bound)
        print(formatter(output))

    return 0  # Status modeled in output, not exit code
