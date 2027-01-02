#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Validate subcommand for AsciiDoc compliance checking."""

import fnmatch
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from _git_baseline import BaselineError, GitBaseline, UnreadableAtRef
from plan_logging import log_entry

# Required attributes for AsciiDoc files.
# Shared source of truth with the manage-adr ADR template header block
# (marketplace/bundles/plan-marshall/skills/manage-adr/templates/adr-template.adoc):
# toc, toclevels, toc-title, sectnums, source-highlighter. Template output and
# validator agree by construction — keep both sides in sync.
REQUIRED_ATTRS = [
    '= ',
    ':toc: left',
    ':toclevels: 3',
    ':toc-title: Table of Contents',
    ':sectnums:',
    ':source-highlighter: highlight.js',
]

DEPRECATED_XREF_RE = re.compile(r'<<.*\.adoc.*>>')

# What a finding is matched by inside one file: its type, then its content.
FindingKey = tuple[str, ...]


def check_list_formatting(content: str) -> list[tuple[int, str, str]]:
    """Check for list formatting issues."""
    lines: list[str] = content.split('\n')
    issues: list[tuple[int, str, str]] = []
    in_code_block = False
    prev_was_blank = True
    in_list = False
    prev_line = ''

    for i, line in enumerate(lines, start=1):
        if line == '----':
            in_code_block = not in_code_block
        current_is_blank = len(line.strip()) == 0

        starts_new_list = False
        list_type = ''
        if not in_code_block:
            if re.match(r'^[\*\-\+] ', line):
                starts_new_list, list_type = True, 'unordered'
            elif re.match(r'^[0-9]+\. ', line):
                starts_new_list, list_type = True, 'ordered'
            elif re.match(r'^[^:]+::', line):
                starts_new_list, list_type = True, 'definition'
            elif re.match(r'^\. ', line) and not in_list:
                starts_new_list, list_type = True, 'numbered'

        continuing_list = False
        if not in_code_block and in_list:
            if (
                re.match(r'^[\*\-\+] ', line)
                or re.match(r'^\*\* ', line)
                or re.match(r'^[0-9]+\. ', line)
                or re.match(r'^\. ', line)
                or current_is_blank
            ):
                continuing_list = True

        if starts_new_list and not prev_was_blank and i > 1 and not in_list:
            issues.append((i, list_type, prev_line[:50]))

        if starts_new_list:
            in_list = True
        elif not continuing_list and not current_is_blank:
            in_list = False

        prev_line = line
        prev_was_blank = current_is_blank

    return issues


def check_file_compliance(file_path: Path) -> dict[str, Any]:
    """Check a single AsciiDoc file for compliance."""
    return check_content_compliance(str(file_path), file_path.read_text(encoding='utf-8'))


def check_content_compliance(name: str, content: str) -> dict[str, Any]:
    """Check AsciiDoc text for compliance, reporting it under ``name``."""
    result: dict[str, Any] = {
        'file': name,
        'compliant': True,
        'errors': 0,
        'warnings': 0,
        'issues': [],
        'missing_attrs': [],
        'list_issues': [],
        'xref_count': 0,
    }

    for attr in REQUIRED_ATTRS:
        if attr not in content:
            result['missing_attrs'].append(attr)
            result['issues'].append({'type': 'missing_header', 'severity': 'error', 'attribute': attr})
            result['errors'] += 1
            result['compliant'] = False

    list_issues = check_list_formatting(content)
    if list_issues:
        result['list_issues'] = list_issues
        for line_num, list_type, context in list_issues:
            result['issues'].append(
                {
                    'type': 'list_formatting',
                    'severity': 'warning',
                    'line': line_num,
                    'list_type': list_type,
                    'context': context,
                }
            )
        result['warnings'] += len(list_issues)
        result['compliant'] = False

    xref_count = len(DEPRECATED_XREF_RE.findall(content))
    if xref_count > 0:
        result['xref_count'] = xref_count
        result['issues'].append({'type': 'deprecated_xref', 'severity': 'warning', 'count': xref_count})
        result['warnings'] += xref_count
        result['compliant'] = False

    return result


def list_findings(name: str, content: str) -> list[tuple[FindingKey, dict[str, Any]]]:
    """Check AsciiDoc text and pair every finding with the key it is matched by.

    The key leaves the line number out, and it holds whole lines where the issue
    shows a shortened context, so two findings share a key only when their
    content is equal. A ``deprecated_xref`` issue counts several lines, so it is
    expanded into one finding per line, whose reference runs from the first
    ``<<`` to the last ``>>`` there, as the check itself counts them.
    """
    lines = content.split('\n')
    findings: list[tuple[FindingKey, dict[str, Any]]] = []
    for issue in check_content_compliance(name, content)['issues']:
        kind = issue['type']
        if kind == 'missing_header':
            findings.append(((kind, issue['attribute']), issue))
        elif kind == 'list_formatting':
            index = issue['line'] - 1
            findings.append(((kind, issue['list_type'], lines[index - 1], lines[index]), issue))
        elif kind == 'deprecated_xref':
            for match in DEPRECATED_XREF_RE.finditer(content):
                finding = {
                    'type': kind,
                    'severity': issue['severity'],
                    'line': content.count('\n', 0, match.start()) + 1,
                    'reference': match.group(),
                }
                findings.append(((kind, match.group()), finding))
        else:
            raise ValueError(f'No matching rule for finding type {kind!r}')
    return findings


def select_new_findings(
    current: list[tuple[FindingKey, dict[str, Any]]], at_ref: list[tuple[FindingKey, dict[str, Any]]]
) -> list[dict[str, Any]]:
    """Return the current findings the ref does not account for, matching equal ones by count."""
    remaining = Counter(key for key, _ in at_ref)
    new: list[dict[str, Any]] = []
    for key, finding in current:
        if remaining[key] > 0:
            remaining[key] -= 1
        else:
            new.append(finding)
    return new


def _finding_entry(name: str, findings: list[dict[str, Any]]) -> dict[str, Any]:
    """Return one reported file with its severity counts over ``findings``."""
    return {
        'file': name,
        'errors': sum(1 for finding in findings if finding['severity'] == 'error'),
        'warnings': sum(1 for finding in findings if finding['severity'] == 'warning'),
        'issues': findings,
    }


def compare_with_baseline(baseline: GitBaseline, file_paths: list[Path]) -> dict[str, Any]:
    """Split the findings of ``file_paths`` into new and undecided ones.

    Returns:
        ``files`` with the new findings, ``undecided_files`` with the findings
        of files that cannot be read at the ref, and ``unreadable_at_ref``
        naming each such file with its reason, findings or not.
    """
    new_files: list[dict[str, Any]] = []
    undecided_files: list[dict[str, Any]] = []
    unreadable: list[dict[str, str]] = []
    for file_path in file_paths:
        name = str(file_path)
        current = list_findings(name, file_path.read_text(encoding='utf-8'))
        try:
            old_content = baseline.read_text(file_path)
        except UnreadableAtRef as error:
            unreadable.append({'file': name, 'reason': str(error)})
            if current:
                undecided_files.append(_finding_entry(name, [finding for _, finding in current]))
            continue
        new = select_new_findings(current, [] if old_content is None else list_findings(name, old_content))
        if new:
            new_files.append(_finding_entry(name, new))
    return {'files': new_files, 'undecided_files': undecided_files, 'unreadable_at_ref': unreadable}


def cmd_validate(args: Any) -> dict:
    """Handle validate subcommand."""
    check_path = Path(args.path)

    if not check_path.exists():
        return {'status': 'error', 'error': 'path_not_found', 'message': f"Path '{check_path}' does not exist"}

    baseline: GitBaseline | None = None
    if args.baseline_ref is not None:
        try:
            baseline = GitBaseline(check_path if check_path.is_dir() else check_path.parent, args.baseline_ref)
        except BaselineError as error:
            return {'status': 'error', 'error': error.code, 'message': str(error)}

    if check_path.is_file():
        adoc_files = [check_path] if check_path.suffix == '.adoc' else []
    else:
        adoc_files = sorted(check_path.rglob('*.adoc'))

    ignore_patterns: list[str] = args.ignore_patterns or ['asciidoc-standards.adoc']
    checked_files = [
        file_path for file_path in adoc_files if not any(fnmatch.fnmatch(file_path.name, p) for p in ignore_patterns)
    ]
    results = [check_file_compliance(file_path) for file_path in checked_files]

    summary: dict[str, int] = {
        'total_files': len(results),
        'non_compliant_files': sum(1 for r in results if not r['compliant']),
        'compliant_files': sum(1 for r in results if r['compliant']),
        'total_errors': sum(r['errors'] for r in results),
        'total_warnings': sum(r['warnings'] for r in results),
    }

    if summary['non_compliant_files'] > 0:
        log_entry(
            'script',
            'global',
            'INFO',
            f'[DOCS-VALIDATE] Found {summary["non_compliant_files"]} non-compliant files'
            f' ({summary["total_errors"]} errors, {summary["total_warnings"]} warnings)',
        )

    if baseline is not None:
        comparison = compare_with_baseline(baseline, checked_files)
        new_count = sum(len(entry['issues']) for entry in comparison['files'])
        if new_count:
            status = 'non_compliant'
        elif comparison['unreadable_at_ref']:
            status = 'undecided'
        else:
            status = 'success'
        return {
            'status': status,
            'directory': str(check_path),
            'timestamp': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'baseline_ref': args.baseline_ref,
            'baseline_commit': baseline.commit,
            'summary': {
                **summary,
                'total_findings': summary['total_errors'] + summary['total_warnings'],
                'new_findings': new_count,
                'undecided_findings': sum(len(entry['issues']) for entry in comparison['undecided_files']),
            },
            **comparison,
        }

    return {
        'status': 'success' if summary['total_errors'] == 0 and summary['total_warnings'] == 0 else 'non_compliant',
        'directory': str(check_path),
        'timestamp': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'summary': summary,
        'files': [r for r in results if not r['compliant']],
    }
