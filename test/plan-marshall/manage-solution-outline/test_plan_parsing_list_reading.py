#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""A deliverable's labelled bullet lists are read whole, or the unread bullet is named.

Subject: the list readers of ``_plan_parsing`` behind ``extract_deliverables`` —
the ``**Metadata:**``, ``**Profiles:**`` and ``**Affected files:**`` lists (and
the survey pair, which shares the affected-files reader).

A list runs from its label to the next label, heading or paragraph. A blank line
between two bullets does not end it, an indented line belongs to the bullet above
it, and a bullet the field's rule cannot read is recorded under the deliverable's
``unparsed_bullets`` instead of being dropped.

Every changed-behaviour case is paired with a control that differs in the one
variable named in its id. The validator's refusal of an outline carrying an
unread bullet is covered with the ``validate`` verb, in
``test_manage_solution_outline.py``.

The module is imported by name, as ``test_plan_parsing.py`` does: the root
conftest puts every marketplace ``scripts/`` directory on ``sys.path``.
"""

from typing import Any

import pytest
from _plan_parsing import extract_deliverables

_METADATA = {
    'change_type': 'feature',
    'execution_mode': 'automated',
    'domain': 'python',
    'module': 'demo',
    'depends': 'none',
}
_PROFILES = ['implementation', 'module_testing']
_FILES = [
    {'path': 'src/a.py', 'intent': 'write-new'},
    {'path': 'test/test_a.py', 'intent': 'write-new'},
    {'path': 'src/b.py', 'intent': 'read'},
]


def _bullets(lines: list[str], gap: str) -> str:
    """Join bullet lines with ``gap`` extra newlines between two bullets."""
    return ('\n' + gap).join(lines)


def _deliverable(gap: str = '', lead: str = '') -> str:
    """One complete deliverable; ``gap`` separates bullets, ``lead`` precedes each first bullet."""
    metadata = _bullets([f'- {key}: {value}' for key, value in _METADATA.items()], gap)
    profiles = _bullets([f'- {profile}' for profile in _PROFILES], gap)
    files = _bullets([f'- `{entry["path"]}` ({entry["intent"]})' for entry in _FILES], gap)
    return (
        '### 1. Add the demo module\n\n'
        f'**Metadata:**\n{lead}{metadata}\n\n'
        f'**Profiles:** <!-- bucket: code -->\n{lead}{profiles}\n\n'
        f'**Affected files:**\n{lead}{files}\n\n'
        '**Verification:**\n- Command: `run it`\n- Criteria: passes\n\n'
        '**Success Criteria:**\n- the module exists\n'
    )


def _only(section: str) -> dict[str, Any]:
    deliverables = extract_deliverables(section)
    assert len(deliverables) == 1, 'precondition: the fixture declares one deliverable'
    record: dict[str, Any] = deliverables[0]
    return record


def _lists(record: dict[str, Any]) -> tuple[dict[str, str], list[str], list[dict[str, Any]]]:
    return record['metadata'], record['profiles'], record['affected_files']


# --- blank lines between bullets ----------------------------------------------


def test_an_outline_without_a_blank_line_reads_every_bullet():
    """Pin: the dense form every outline is written in resolves to the full lists."""
    record = _only(_deliverable(gap=''))

    assert _lists(record) == (_METADATA, _PROFILES, _FILES)


@pytest.mark.parametrize('gap', ['\n', '\n\n'], ids=['one-blank-line', 'two-blank-lines'])
def test_blank_lines_between_bullets_give_the_same_deliverables(gap: str):
    """The matched pair of the pin above: only the gap between two bullets differs."""
    dense = _only(_deliverable(gap=''))
    spaced = _only(_deliverable(gap=gap))

    assert _lists(spaced) == (_METADATA, _PROFILES, _FILES)
    assert spaced == dense


@pytest.mark.parametrize('lead', ['\n', '\n\n'], ids=['one-blank-line', 'two-blank-lines'])
def test_a_blank_line_before_the_first_bullet_reads_every_bullet(lead: str):
    """Pin: a gap between the label and its first bullet never ended the list."""
    record = _only(_deliverable(lead=lead))

    assert _lists(record) == (_METADATA, _PROFILES, _FILES)


# --- where a list ends ---------------------------------------------------------


@pytest.mark.parametrize('separator', ['\n', '\n\n'], ids=['adjacent-label', 'blank-line-then-label'])
def test_a_second_list_under_another_label_is_not_absorbed(separator: str):
    """Pin: the next label ends the list, with or without a blank line before it."""
    section = (
        '### 1. Two lists\n\n'
        f'**Profiles:**\n- implementation{separator}'
        '**Affected files:**\n- `src/a.py` (write-new)\n- `src/b.py` (read)\n'
    )

    record = _only(section)

    assert record['profiles'] == ['implementation']
    assert [entry['path'] for entry in record['affected_files']] == ['src/a.py', 'src/b.py']


@pytest.mark.parametrize(
    'terminator',
    ['Some paragraph about the profiles.', '#### Notes', '**Change per file:** as listed'],
    ids=['paragraph', 'heading', 'label'],
)
def test_a_list_ends_at_the_next_paragraph_heading_or_label(terminator: str):
    """Pin: bullets after the terminator belong to whatever follows, not to the list."""
    section = f'### 1. Bounded list\n\n**Profiles:**\n- implementation\n\n{terminator}\n- verification\n'

    record = _only(section)

    assert record['profiles'] == ['implementation']
    assert not record.get('unparsed_bullets')


# --- continuation lines ---------------------------------------------------------


def _files_with_first_bullet(first: str) -> str:
    return f'### 1. Continuation\n\n**Affected files:**\n{first}\n- `src/b.py` (read)\n'


def test_a_bullet_without_a_continuation_line_keeps_its_successor():
    """Control: the same list with a single-line first bullet."""
    record = _only(_files_with_first_bullet('- `src/a.py` (write-new)'))

    assert record['affected_files'] == [
        {'path': 'src/a.py', 'intent': 'write-new'},
        {'path': 'src/b.py', 'intent': 'read'},
    ]


def test_a_bullet_with_a_continuation_line_keeps_its_successor():
    """An indented line belongs to the bullet above it and does not end the list."""
    record = _only(_files_with_first_bullet('- `src/a.py` (write-new)\n  the module this deliverable adds'))

    assert record['affected_files'] == [
        {'path': 'src/a.py', 'intent': 'write-new'},
        {'path': 'src/b.py', 'intent': 'read'},
    ]
    assert record['unparsed_bullets'] == []


def _metadata_with_domain(domain_bullet: str) -> str:
    return f'### 1. Wrapped\n\n**Metadata:**\n{domain_bullet}\n- module: demo\n'


def test_a_single_line_metadata_value_keeps_the_next_field():
    """Control: the same block with the value on one line."""
    record = _only(_metadata_with_domain('- domain: python and shell'))

    assert record['metadata'] == {'domain': 'python and shell', 'module': 'demo'}


def test_a_wrapped_metadata_value_is_read_whole():
    """A value wrapped onto an indented line is one value, and the next field survives."""
    record = _only(_metadata_with_domain('- domain: python\n  and shell'))

    assert record['metadata'] == {'domain': 'python and shell', 'module': 'demo'}


# --- a bullet that cannot be read ------------------------------------------------

#: ``(field label, first bullet, unreadable bullet, readable twin)``. The
#: unreadable bullet and its twin differ only in what makes the bullet unreadable
#: for that field's rule.
_UNREADABLE_CASES = [
    ('Affected files', '- `src/a.py` (write-new)', '- `src/b.py` (read) trailing words', '- `src/b.py` (read)'),
    ('Affected files', '- `src/a.py` (write-new)', '* `src/b.py` (read)', '- `src/b.py` (read)'),
    ('Profiles', '- implementation', '- `module_testing`', '- module_testing'),
    ('Metadata', '- domain: python', '- module', '- module: demo'),
    ('Files expected to mutate', '- `src/a.py`', '- `src/b.py` (read) trailing words', '- `src/b.py` (read)'),
]
_UNREADABLE_IDS = [
    'file-with-trailing-words',
    'file-under-a-foreign-marker',
    'backticked-profile',
    'metadata-without-a-value',
    'mutation-file-with-trailing-words',
]
_FIELD_OF = {
    'Affected files': 'affected_files',
    'Profiles': 'profiles',
    'Metadata': 'metadata',
    'Files expected to mutate': 'mutation_scope',
}
_LAST_BULLET = {
    'Affected files': '- `src/c.py` (delete)',
    'Profiles': '- verification',
    'Metadata': '- depends: none',
    'Files expected to mutate': '- `src/c.py`',
}


def _count(record: dict[str, Any], label: str) -> int:
    return len(record[_FIELD_OF[label]])


def _three_bullet_list(label: str, first: str, middle: str) -> str:
    return f'### 1. Three bullets\n\n**{label}:**\n{first}\n{middle}\n{_LAST_BULLET[label]}\n'


@pytest.mark.parametrize(('label', 'first', 'unreadable', 'twin'), _UNREADABLE_CASES, ids=_UNREADABLE_IDS)
def test_a_readable_middle_bullet_is_read_and_nothing_is_reported(label: str, first: str, unreadable: str, twin: str):
    """Control: the readable twin of each unreadable bullet yields three entries."""
    record = _only(_three_bullet_list(label, first, twin))

    assert _count(record, label) == 3
    assert not record.get('unparsed_bullets')


@pytest.mark.parametrize(('label', 'first', 'unreadable', 'twin'), _UNREADABLE_CASES, ids=_UNREADABLE_IDS)
def test_an_unreadable_bullet_is_reported_and_its_successor_is_read(label: str, first: str, unreadable: str, twin: str):
    """The unread bullet is named with its field; the bullets around it are still read.

    The result is neither a truncated list (the successor lost) nor a list
    carrying an entry made up from a fragment of the unread line.
    """
    record = _only(_three_bullet_list(label, first, unreadable))

    assert record['unparsed_bullets'] == [{'field': _FIELD_OF[label], 'text': unreadable}]
    assert _count(record, label) == 2


def test_the_entries_beside_an_unreadable_file_bullet_are_exactly_the_readable_ones():
    """No entry is invented from the unread line's own text."""
    record = _only(
        _three_bullet_list('Affected files', '- `src/a.py` (write-new)', '- `src/b.py` (write-new) trailing words')
    )

    assert record['affected_files'] == [
        {'path': 'src/a.py', 'intent': 'write-new'},
        {'path': 'src/c.py', 'intent': 'delete'},
    ]
