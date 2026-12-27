#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the dependency reader's line between a declaration and a mention.

Subject: ``plan-marshall:script-shared``'s ``epic_spec_parser`` — the
``Depends on`` read behind ``SpecFacts.dependency_status``.

Two halves, each with matched controls:

- a SENTENCE that mentions "depends on" beside a plan id is prose and leaves the
  status to the spec's real declaration;
- a DECLARATION written with extra whitespace in its label, with a formatted
  label, or with an id lacking its prefix is read or refused, never ``absent`` —
  and every refusal names the line it was taken on.

Every spec is built under ``tmp_path``; the reader writes nothing.

The subject is imported by its plain stem, which the root conftest's
``sys.path`` setup resolves, as the epic-surface partition suites import it.
"""

from __future__ import annotations

from pathlib import Path

import epic_spec_parser as spec_parser
import pytest

PARSED = spec_parser.DEPENDENCY_PARSED
NONE = spec_parser.DEPENDENCY_NONE
ABSENT = spec_parser.DEPENDENCY_ABSENT
UNREADABLE = spec_parser.DEPENDENCY_UNREADABLE

#: Line 5 of :func:`_canonical` is the canonical bullet; line 9 of
#: :func:`_with_notes` is the line under the second heading.
_CANONICAL_LINE = 5
_NOTES_LINE = 9


def _canonical(bullet: str) -> str:
    return f'# PLAN-100\n\n## Dependencies and Sequencing\n\n{bullet}\n'


def _with_notes(line: str, canonical: str = '- Depends on: none') -> str:
    return f'{_canonical(canonical)}\n## Notes\n\n{line}\n'


def _facts(tmp_path: Path, body: str):
    path = tmp_path / 'PLAN-100.md'
    path.write_text(body, encoding='utf-8')
    before = path.read_bytes()
    facts = spec_parser.read_spec_facts(path)
    assert path.read_bytes() == before, 'the reader must not write the spec it reads'
    assert sorted(entry.name for entry in tmp_path.iterdir()) == ['PLAN-100.md']
    return facts


# --- a sentence is not a declaration ------------------------------------------

_MENTIONS = [
    'This plan depends on PLAN-195 for its reader.',
    'The gate depends on PLAN-195, which already landed.',
    '- OBSERVED: the reader depends on PLAN-195 and its parser',
    'The earlier wording said the plan\ndepends on PLAN-195 landing first, which no longer holds.',
    '1. the second step depends on PLAN-195',
    'The earlier wording said that this plan\ndepends on PLAN-195.',
]
_MENTION_IDS = [
    'sentence',
    'sentence-with-comma',
    'bullet',
    'wrapped-sentence',
    'ordered-item',
    'wrapped-sentence-ending-at-the-id',
]


@pytest.mark.parametrize('mention', _MENTIONS, ids=_MENTION_IDS)
def test_a_sentence_mentioning_a_dependency_keeps_the_declared_status(tmp_path: Path, mention: str) -> None:
    facts = _facts(tmp_path, _with_notes(mention))

    assert facts.dependency_status == NONE
    assert facts.dependencies == ()


@pytest.mark.parametrize('mention', _MENTIONS, ids=_MENTION_IDS)
def test_a_sentence_mentioning_a_dependency_in_a_spec_without_a_declaration_is_absent(
    tmp_path: Path, mention: str
) -> None:
    facts = _facts(tmp_path, f'# PLAN-100\n\n## Notes\n\n{mention}\n')

    assert facts.dependency_status == ABSENT


def test_a_mention_inside_a_canonical_bullet_keeps_the_declared_status(tmp_path: Path) -> None:
    body = _canonical('- Depends on: PLAN-190\n- Adjacent to: PLAN-200, which depends on PLAN-195')

    facts = _facts(tmp_path, body)

    assert facts.dependency_status == PARSED
    assert facts.dependencies == ('PLAN-190',)


@pytest.mark.parametrize(
    'declaration',
    [
        'Depends on PLAN-195 for its reader.',
        '- Depends on PLAN-195 and its parser',
        'This plan depends on: PLAN-195',
        '1. Depends on PLAN-195',
        'The earlier wording said that this plan\nDepends on: PLAN-195',
    ],
    ids=[
        'leading-label-paragraph',
        'leading-label-bullet',
        'label-with-separator',
        'leading-label-ordered',
        'continuation-line-with-separator',
    ],
)
def test_a_declaration_outside_the_canonical_bullets_is_refused(tmp_path: Path, declaration: str) -> None:
    """Control, and the pin of the refusal under another heading.

    Each row is a mention row with ONE change: the label opens the line, or a
    separator follows it. Both make the line a declaration the canonical read
    did not resolve.
    """
    facts = _facts(tmp_path, _with_notes(declaration))

    assert facts.dependency_status == UNREADABLE
    assert facts.dependencies == ()


def test_a_canonical_bullet_embedding_a_declaration_is_refused(tmp_path: Path) -> None:
    """Pin: a label WITH its separator after other text in a canonical bullet."""
    facts = _facts(tmp_path, _canonical('- Prerequisite: Depends on: PLAN-195'))

    assert facts.dependency_status == UNREADABLE


# --- a declaration is never taken as "no dependency" ---------------------------

#: ``(malformed canonical bullet, well-formed twin, ids, status)``. The twin
#: differs only in the one thing that is malformed.
_CANONICAL_SHAPES = [
    ('- Depends  on: PLAN-195', '- Depends on: PLAN-195', ('PLAN-195',), PARSED),
    ('- Depends\ton: PLAN-195', '- Depends on: PLAN-195', ('PLAN-195',), PARSED),
    ('- **Depends** on: PLAN-195', '- Depends on: PLAN-195', ('PLAN-195',), PARSED),
    ('- *Depends* *on*: PLAN-195', '- Depends on: PLAN-195', ('PLAN-195',), PARSED),
    ('- __Depends on__: PLAN-195', '- Depends on: PLAN-195', ('PLAN-195',), PARSED),
    ('- __Depends on__: none', '- Depends on: none', (), NONE),
]
_CANONICAL_SHAPE_IDS = ['two-spaces', 'tab', 'bold-first-word', 'italic-words', 'underscore-bold', 'underscore-none']


@pytest.mark.parametrize(('malformed', 'twin', 'ids', 'status'), _CANONICAL_SHAPES, ids=_CANONICAL_SHAPE_IDS)
def test_the_well_formed_twin_is_read(tmp_path: Path, malformed: str, twin: str, ids: tuple, status: str) -> None:
    facts = _facts(tmp_path, _canonical(twin))

    assert (facts.dependencies, facts.dependency_status) == (ids, status)


@pytest.mark.parametrize(('malformed', 'twin', 'ids', 'status'), _CANONICAL_SHAPES, ids=_CANONICAL_SHAPE_IDS)
def test_a_spaced_or_formatted_label_is_read_like_its_twin(
    tmp_path: Path, malformed: str, twin: str, ids: tuple, status: str
) -> None:
    facts = _facts(tmp_path, _canonical(malformed))

    assert (facts.dependencies, facts.dependency_status) == (ids, status)


#: Declarations OUTSIDE the canonical bullets that used to read ``absent``.
_STRAY_DECLARATIONS = [
    '- Depends  on: PLAN-195',
    '- **Depends** on: PLAN-195',
    '- __Depends on__ PLAN-195',
    '- Depends on 195',
    'Depends on 195.',
    '- Depends on LB-195',
    'Depends on LB-195, LB-196',
]
_STRAY_IDS = [
    'two-spaces',
    'bold-first-word',
    'underscore-bold-no-separator',
    'bare-number',
    'bare-number-paragraph',
    'slug-id',
    'slug-id-list',
]


@pytest.mark.parametrize('line', _STRAY_DECLARATIONS, ids=_STRAY_IDS)
def test_a_malformed_declaration_under_another_heading_is_refused_with_its_line(tmp_path: Path, line: str) -> None:
    facts = _facts(tmp_path, f'# PLAN-100\n\n## Notes\n\n{line}\n')

    assert facts.dependency_status == UNREADABLE
    assert facts.dependencies == ()
    assert facts.dependency_refusal.startswith('line 5: ')
    assert line.strip() in facts.dependency_refusal


@pytest.mark.parametrize(
    'line',
    ['Depends on the UTF-8 decoder.', 'Depends on 3 things the reader provides.', '- Overlaps with: LB-195'],
    ids=['external-reference', 'number-in-prose', 'another-label'],
)
def test_prose_opening_with_the_label_is_still_not_a_declaration(tmp_path: Path, line: str) -> None:
    """Control for the id-without-prefix rows: words beside the token keep it prose."""
    facts = _facts(tmp_path, f'# PLAN-100\n\n## Notes\n\n{line}\n')

    assert facts.dependency_status == ABSENT


# --- a refusal names its line --------------------------------------------------

_CANONICAL_REFUSALS = [
    '- Depends on: 195',
    '- Depends on 195',
    '- Depends on: version two please',
    '- Depends on:',
    '- Depends on: PLAN-195, migration-v2',
    '- Depends on/PLAN-195',
    '- Prerequisite: Depends on: PLAN-195',
]
_CANONICAL_REFUSAL_IDS = [
    'id-without-prefix',
    'id-without-prefix-or-separator',
    'no-plan-id',
    'empty-value',
    'partial-parse',
    'unknown-separator',
    'embedded',
]


@pytest.mark.parametrize('bullet', _CANONICAL_REFUSALS, ids=_CANONICAL_REFUSAL_IDS)
def test_a_refused_canonical_bullet_names_its_line(tmp_path: Path, bullet: str) -> None:
    facts = _facts(tmp_path, _canonical(bullet))

    assert facts.dependency_status == UNREADABLE
    assert facts.dependencies == ()
    assert facts.dependency_refusal.startswith(f'line {_CANONICAL_LINE}: ')
    assert bullet in facts.dependency_refusal


def test_a_refused_stray_declaration_names_the_stray_line_not_the_canonical_one(tmp_path: Path) -> None:
    facts = _facts(tmp_path, _with_notes('- Depends on: PLAN-195'))

    assert facts.dependency_status == UNREADABLE
    assert facts.dependency_refusal.startswith(f'line {_NOTES_LINE}: ')


def test_none_beside_an_id_names_a_declaration_line(tmp_path: Path) -> None:
    facts = _facts(tmp_path, _canonical('- Depends on: none\n- Depends on: PLAN-195'))

    assert facts.dependency_status == UNREADABLE
    assert facts.dependency_refusal.startswith(f'line {_CANONICAL_LINE + 1}: ')


@pytest.mark.parametrize(
    'body',
    [_canonical('- Depends on: PLAN-195'), _canonical('- Depends on: none'), '# PLAN-100\n\n## Notes\n\nNothing.\n'],
    ids=['parsed', 'none', 'absent'],
)
def test_a_read_declaration_carries_no_refusal(tmp_path: Path, body: str) -> None:
    facts = _facts(tmp_path, body)

    assert facts.dependency_status != UNREADABLE
    assert facts.dependency_refusal == ''


def test_an_unreadable_file_carries_a_refusal_without_a_line(tmp_path: Path) -> None:
    facts = spec_parser.read_spec_facts(tmp_path / 'missing.md')

    assert facts.dependency_status == UNREADABLE
    assert facts.dependency_refusal
    assert not facts.dependency_refusal.startswith('line ')


def test_the_classified_claim_carries_the_same_refusal(tmp_path: Path) -> None:
    repo = tmp_path / 'repo'
    (repo / 'test').mkdir(parents=True)
    spec = tmp_path / 'PLAN-100.md'
    spec.write_text(
        '# PLAN-100\n\n## Expected Surface\n\n- Adds `test/alpha/`\n\n'
        '## Dependencies and Sequencing\n\n- Depends on: 195\n',
        encoding='utf-8',
    )

    claim = spec_parser.classify_spec(spec, repo)

    assert claim.dependency_status == UNREADABLE
    assert claim.dependency_refusal.startswith('line 9: ')
