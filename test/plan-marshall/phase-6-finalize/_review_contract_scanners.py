#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared scanners for the two review step doc-contract test modules.

``test_code_review_contract.py`` and ``test_functional_review_contract.py`` pin
the same clauses against their own step document:

* every placeholder in a free-text argument (``--message`` / ``--title`` /
  ``--detail`` / ``--display-detail``) sits inside one single-quoted shell word,
  and no placeholder rides a bare word after that argument;
* every advisory decision-log template is followed by a halt rule before the
  ``mark-step-done`` that records the outcome;
* the review rubric owns the blocking line, and each step body cites its own
  rubric section instead of restating that section's blocking line.

The scanners live here once; each test module keeps its own per-document
constants (rule heading, owner, anchor) and its own controls.
"""

from __future__ import annotations

import re

#: The arguments through which a template carries free text into a command.
FREE_TEXT_FLAGS = ('--message', '--title', '--detail', '--display-detail')
#: The alternation of :data:`FREE_TEXT_FLAGS`, derived so a flag added to the
#: declared set is scanned without a second edit.
FREE_TEXT_FLAG = '(?:' + '|'.join(re.escape(flag) for flag in FREE_TEXT_FLAGS) + ')'
DOUBLE_QUOTED_PLACEHOLDER_RE = re.compile(rf'{FREE_TEXT_FLAG}(?:\s+|=)"[^"\n]*\{{')
SINGLE_QUOTED_PLACEHOLDER_RE = re.compile(rf"{FREE_TEXT_FLAG}(?:\s+|=)'[^'\n]*\{{")
#: A free-text flag and the separator before its argument.
FREE_TEXT_ARGUMENT_RE = re.compile(rf'(?<![\w-]){FREE_TEXT_FLAG}(?:\s+|=)')
#: The one safe form: the whole argument is a single single-quoted shell word.
ONE_SINGLE_QUOTED_WORD_RE = re.compile(r"'[^'\n]*'")
#: A fence at any indentation — a template inside a list item is indented.
ANY_FENCE_RE = re.compile(r'^\s*```(\w*)\s*$')
#: A markdown ATX heading, indented at most three spaces; it is a paragraph of its own.
#: A heading may be empty (``##`` alone), so the end of the line closes one too.
HEADING_RE = re.compile(r'^ {0,3}#{1,6}(?:\s|$)')

#: The halt rule that must sit between an advisory decision-log template and the
#: ``mark-step-done`` that records the outcome after it.
ADVISORY_HALT_RE = re.compile(
    r'On a non-`success` return from any advisory line[^\n]*do NOT record[^\n]*surface the returned error and halt'
)


# ---------------------------------------------------------------------------
# Command templates
# ---------------------------------------------------------------------------


def bash_blocks_with_lead_in(text: str) -> list[tuple[str, str]]:
    """Every ``bash`` block, indented ones included, paired with the paragraph that introduces it.

    Only the immediately preceding paragraph introduces a block: a blank line ends
    the paragraph it separates, a block ends the paragraph it interrupts, and an ATX
    heading is a paragraph of its own, so a citation further up the document does not
    reach a block it does not sit above. Blocks separated only by blank lines share
    one lead-in: the paragraph before the first of them introduces the whole run.
    """
    pairs: list[tuple[str, str]] = []
    paragraph: list[str] = []
    introducing: list[str] = []
    block: list[str] | None = None
    language = ''
    lead_in: list[str] = []
    for line in text.splitlines():
        fence = ANY_FENCE_RE.match(line)
        if fence and block is None:
            block, language = [], fence.group(1)
            lead_in = paragraph or introducing
            paragraph = []
            continue
        if fence and block is not None:
            if language == 'bash':
                pairs.append((' '.join(lead_in), '\n'.join(block)))
            block = None
            continue
        if block is not None:
            block.append(line)
            continue
        if not line.strip():
            if paragraph:
                introducing, paragraph = paragraph, []
            continue
        if HEADING_RE.match(line):
            introducing, paragraph = [line], []
            continue
        paragraph.append(line)
    return pairs


def logical_commands(block: str) -> list[str]:
    """Every logical command of ``block``: backslash-continued lines joined into one."""
    joined = block.replace('\\\n', ' ')
    return [line.strip() for line in joined.splitlines() if line.strip()]


def free_text_lines(block: str, pattern: re.Pattern[str]) -> list[str]:
    return [line.strip() for line in block.splitlines() if pattern.search(line)]


def shell_words(text: str) -> list[str]:
    """The shell words of ``text``, split on whitespace outside quotes, quotes kept."""
    words: list[str] = []
    current: list[str] = []
    quote = ''
    index = 0
    while index < len(text):
        char = text[index]
        if quote:
            quote = '' if char == quote else quote
            current.append(char)
        elif char == '\\':
            current.append(text[index : index + 2])
            index += 1
        elif char in ('"', "'"):
            quote = char
            current.append(char)
        elif char.isspace():
            if current:
                words.append(''.join(current))
                current = []
        else:
            current.append(char)
        index += 1
    if current:
        words.append(''.join(current))
    return words


def _is_flag(word: str) -> bool:
    return word.startswith('-')


def unquoted_free_text_arguments(command: str) -> list[str]:
    """Every placeholder ``command`` passes as free text outside one single-quoted argument.

    Two shapes offend. A free-text argument that carries a placeholder but is not
    one single-quoted word — bare, partly quoted, or double-quoted. And, once a
    free-text flag has been seen, any bare word that carries a placeholder: a word
    that is neither a flag nor the argument right after one lands as an unquoted
    shell word, whatever was quoted before it. Backslash-continued lines are
    joined first, so a word on a continuation line is read as part of its command.
    """
    words = shell_words(command.replace('\\\n', ' '))
    offenders: list[str] = []
    free_text_span = ''
    index = 0
    while index < len(words):
        word = words[index]
        if not _is_flag(word):
            if free_text_span and '{' in word:
                offenders.append(f'{free_text_span} {word}')
            index += 1
            continue
        flag, separator, inline = word.partition('=')
        takes_next = not separator and index + 1 < len(words) and not _is_flag(words[index + 1])
        argument = inline if separator else (words[index + 1] if takes_next else '')
        if flag in FREE_TEXT_FLAGS:
            free_text_span = word if separator else f'{word} {argument}'.rstrip()
            if '{' in argument and not ONE_SINGLE_QUOTED_WORD_RE.fullmatch(argument):
                offenders.append(free_text_span)
        index += 2 if takes_next else 1
    return offenders


# ---------------------------------------------------------------------------
# Advisory lines and the halt rule
# ---------------------------------------------------------------------------


def is_advisory_template(block: str) -> bool:
    return 'manage-logging' in block and 'decision' in block and ') Advisory ' in block


# ---------------------------------------------------------------------------
# The review rubric owns the blocking line
# ---------------------------------------------------------------------------

#: The clause that pins the review rubric as the sole owner of the blocking line.
ONLY_PLACE_BLOCKING_LINE_CLAUSE = 'it is the only place the blocking line is stated'

_GRADE_WORD_RE = re.compile(r'\b(?:blocking|advisory)\b')
_BOLD_SPAN_RE = re.compile(r'\*\*(.+?)\*\*')
_LINK_RE = re.compile(r'\[([^\]]+)\]\([^)]+\)')
_SECTION_REF_RE = re.compile(r'\s*\(\s*§\s*\d+\s*\)')


def normalize_prose(text: str) -> str:
    """Lower-case ``text`` with links, markdown emphasis, code marks and section refs stripped."""
    text = _LINK_RE.sub(r'\1', text)
    text = _SECTION_REF_RE.sub('', text)
    text = text.replace('**', '').replace('__', '').replace('`', '')
    return re.sub(r'\s+', ' ', text).strip().lower()


def states_only_place_blocking_line(rubric_text: str) -> bool:
    """True when the rubric carries its only-place statement for the blocking line."""
    return ONLY_PLACE_BLOCKING_LINE_CLAUSE in normalize_prose(rubric_text)


def rubric_section(text: str, heading: str) -> str:
    """Return one ``##`` section of ``text`` by its exact heading line.

    Raises:
        AssertionError: When the heading is absent or renamed, or yields no body.
            A missing section is a failure, never an empty extraction.
    """
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip() != heading:
            continue
        level = len(heading) - len(heading.lstrip('#'))
        rest = lines[index + 1 :]
        stop = next(
            (position for position, later in enumerate(rest) if re.match(rf'^#{{1,{level}}} ', later)),
            len(rest),
        )
        section = '\n'.join(rest[:stop])
        if not section.strip():
            raise AssertionError(f'rubric section {heading!r} is empty')
        return section
    raise AssertionError(f'rubric section heading {heading!r} is absent or renamed')


def blocking_line_bullets(section: str, review: str) -> list[str]:
    """The bullet items under the blocking-line label for ``review``.

    Raises:
        AssertionError: When the label is absent or the extraction yields no
            bullet. An extraction that finds nothing fails loudly, never skips.
    """
    label = f'The blocking line for the {review} review:'
    lines = section.splitlines()
    start = next((index for index, line in enumerate(lines) if line.strip() == label), None)
    if start is None:
        raise AssertionError(f'the blocking line label {label!r} is absent from the rubric section')
    bullets: list[str] = []
    started = False
    blank_seen = False
    for line in lines[start + 1 :]:
        stripped = line.strip()
        if not stripped:
            if started:
                blank_seen = True
            continue
        if line.startswith('- '):
            bullets.append(stripped[2:].strip())
            started = True
            blank_seen = False
            continue
        if started and line[:1].isspace():
            bullets[-1] = f'{bullets[-1]} {stripped}'
            blank_seen = False
            continue
        if started and blank_seen:
            break
        if started:
            raise AssertionError(f'unexpected non-bullet line after the blocking line: {stripped!r}')
        raise AssertionError(f'the blocking line label {label!r} carries no bullet clauses')
    if not bullets:
        raise AssertionError(f'the blocking line label {label!r} carries no bullet clauses')
    return bullets


def _bold_span_clauses(bold: str) -> list[str]:
    """Split a bold rule label into its distinguishing clause(s).

    A relative clause after ``that`` is dropped, and a comma enumeration (the
    code-review failure classes) contributes one clause per alternative so a
    partial restatement naming one class still matches.
    """
    label = bold.split(' that ')[0].strip()
    parts = [part.strip().removeprefix('or ').strip() for part in label.split(',')]
    return [normalize_prose(part) for part in parts if part.strip()]


def _first_sentence_clause(bullet: str) -> str:
    """Return the normalized whole first sentence of an unlabelled rubric bullet."""
    stripped = _SECTION_REF_RE.sub('', bullet.strip())
    sentence = re.split(r'(?<=[.!?])\s+', stripped, maxsplit=1)[0].rstrip('.')
    return normalize_prose(sentence)


def blocking_line_distinguishing_clauses(bullets: list[str]) -> list[str]:
    """The distinguishing clause of each blocking-line bullet, read from the rubric.

    A bullet that OPENS with a multi-word bold rule label is distinguished by
    that label (a leading relative clause after ``that`` is dropped, a comma
    enumeration splits into its alternatives); a single-word leading bold label
    uses its subject clause instead. A bullet with NO leading bold label
    contributes its whole first sentence as its clause, so a body that restates
    that sentence is caught too. Every clause is normalized prose, so the check
    is not tied to markdown emphasis.
    """
    clauses: list[str] = []
    for bullet in bullets:
        stripped = bullet.lstrip()
        leading_bold = _BOLD_SPAN_RE.match(stripped) if stripped.startswith('**') else None
        if leading_bold is None:
            clauses.append(_first_sentence_clause(bullet))
            continue
        bold = leading_bold.group(1)
        if ' ' in bold.strip():
            clauses.extend(_bold_span_clauses(bold))
        else:
            clauses.append(normalize_prose(bullet.split(' is ')[0]))
    return [clause for clause in clauses if clause]


def blocking_line_restatements(body: str, clauses: list[str]) -> list[str]:
    """The distinguishing clauses a step body restates beside a grade word.

    The body is split into markdown passages (blank-line paragraphs, with list
    items and headings as passages of their own). A passage that carries a grade
    word (``blocking`` / ``advisory``) and one of the clauses restates the
    blocking line; a citation that merely names the rubric section matches no
    clause and passes.
    """
    offenders: list[str] = []
    for passage in _markdown_passages(body):
        normalized = normalize_prose(passage)
        if not _GRADE_WORD_RE.search(normalized):
            continue
        for clause in clauses:
            if re.search(rf'(?<![a-z0-9_]){re.escape(clause)}s?(?![a-z0-9_])', normalized):
                offenders.append(clause)
    return sorted(set(offenders))


def _markdown_passages(text: str) -> list[str]:
    """Split markdown ``text`` into paragraphs, list items and headings."""
    passages: list[str] = []
    current: list[str] = []

    def flush() -> None:
        if current:
            passages.append(' '.join(current))
            current.clear()

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        if HEADING_RE.match(line) or stripped.startswith(('- ', '* ')):
            flush()
            current.append(stripped)
            continue
        current.append(stripped)
    flush()
    return passages


def unhalted_advisory_templates(text: str) -> list[str]:
    """Every advisory template in ``text`` followed by a ``mark-step-done`` with no halt rule in between.

    An advisory template after which no ``mark-step-done`` follows records
    nothing over the line, so it is not read.
    """
    items: list[tuple[str, str]] = []
    block: list[str] | None = None
    for line in text.splitlines():
        if ANY_FENCE_RE.match(line):
            if block is None:
                block = []
            else:
                items.append(('block', '\n'.join(block)))
                block = None
            continue
        if block is not None:
            block.append(line)
        else:
            items.append(('prose', line))

    unhalted: list[str] = []
    for index, (kind, content) in enumerate(items):
        if kind != 'block' or not is_advisory_template(content):
            continue
        prose: list[str] = []
        for later_kind, later in items[index + 1 :]:
            if later_kind == 'block' and 'mark-step-done' in later:
                if not ADVISORY_HALT_RE.search(' '.join(prose)):
                    unhalted.append(next(line.strip() for line in content.splitlines() if 'Advisory' in line))
                break
            if later_kind == 'prose':
                prose.append(later)
    return unhalted
