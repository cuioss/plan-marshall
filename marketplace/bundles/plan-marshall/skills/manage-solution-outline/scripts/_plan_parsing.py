#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Shared plan document parsing utilities.

Provides common parsing functions for plan documents (solution outlines,
deliverables) used across plan-marshall and plan-retrospective scripts.

Usage:
    from _plan_parsing import (
        parse_document_sections,
        extract_deliverable_headings,
        split_deliverable_blocks,
        extract_deliverables,
        extract_declared_test_removals,
        declares_change,
        deliverable_write_set,
        declared_paths_by_intent,
        declared_paths_population,
    )
"""

import os
import re
from typing import Any, NamedTuple

from constants import STEP_INTENT_READ, VALID_STEP_INTENTS
from markdown_fence import fence_marker

#: The ``<!-- bucket: X -->`` audit-trail comment recorded on the
#: ``**Profiles:**`` line. Owned here because ``_extract_profiles`` reads the
#: same line and must keep ignoring the comment while this pattern reads it.
#:
#: **Anchored to that line**, not free-floating over the deliverable body. The
#: body is prose an author writes, so a bucket-shaped comment appearing anywhere
#: in it — quoting this convention, or documenting a bucket in an example —
#: would otherwise be read as the deliverable's own declared bucket and could
#: fail validation against a write-set it was never describing.
_BUCKET_COMMENT_PATTERN = re.compile(
    r'^\*\*Profiles:\*\*[^\n]*?<!--\s*bucket:\s*([a-z_]+)\s*-->',
    re.IGNORECASE | re.MULTILINE,
)

_HEADER_VIRTUAL_FIELDS = ('plan_id', 'source', 'source_id', 'created')
_HEADER_FIELD_PATTERN = re.compile(
    rf'^({"|".join(re.escape(f) for f in _HEADER_VIRTUAL_FIELDS)}):\s*(.*)$',
    re.MULTILINE,
)

_SLUG_NON_ALNUM_PATTERN = re.compile(r'[^a-z0-9_-]+')

#: The single producer of "what counts as a deliverable heading".
#:
#: Every extractor in this module that enumerates deliverables — ``extract_deliverable_headings``
#: (id/title only) and ``split_deliverable_blocks`` (the per-block splitter that
#: ``extract_deliverables`` builds on) — matches through this one compiled pattern. That shared
#: reference is what makes the deliverable *count* identical across those extractors by
#: construction rather than by convention: a change to what a heading looks like changes one
#: object, so no caller can be left behind on a stale copy.
#:
#: Downstream consumers depend on that guarantee. ``manage-solution-outline list-deliverables``
#: counts through ``extract_deliverables`` → ``split_deliverable_blocks``; the metrics
#: ``deliverable_count`` denominator and the retrospective consistency check count through
#: ``extract_deliverable_headings``. Do NOT inline a copy of this regex — add the caller here.
#:
#: FENCE-AWARE at the reader: the pattern itself matches anywhere, but both readers
#: below discard a match that starts inside a fenced block. A fenced ``### N.`` line
#: repeating a deliverable's own number is therefore not a heading — without that,
#: ``outline_deliverables``'s number-keyed body map replaced the real body with the
#: fenced example and the criteria snapshot could freeze empty criteria with no
#: ``criterion_unparsed`` report. An UNTERMINATED fence still leaves the criteria
#: parser's ``criterion_unparsed`` state in place. Uses the shared
#: :func:`markdown_fence.fence_marker` rule.
DELIVERABLE_HEADING_PATTERN = re.compile(r'^###\s+(\d+)\.\s+(.+)$', re.MULTILINE)


def _fenced_ranges(text: str) -> list[tuple[int, int]]:
    """The character ranges (start, end) of fenced code blocks in ``text``."""
    ranges: list[tuple[int, int]] = []
    fence: tuple[str, int] | None = None
    start = 0
    offset = 0
    for line in text.splitlines(keepends=True):
        marker = fence_marker(line)
        if fence is None:
            if marker is not None:
                fence = (marker[0], marker[1])
                start = offset
        elif marker is not None and marker[0] == fence[0] and marker[1] >= fence[1] and not marker[2].strip():
            ranges.append((start, offset + len(line)))
            fence = None
        offset += len(line)
    if fence is not None:
        ranges.append((start, len(text)))
    return ranges


def _deliverable_heading_matches(text: str):
    """Yield the deliverable-heading matches that are NOT inside a fenced block."""
    fenced = _fenced_ranges(text)
    for match in DELIVERABLE_HEADING_PATTERN.finditer(text):
        if any(start <= match.start() < end for start, end in fenced):
            continue
        yield match


#: The ``error`` code ``manage-solution-outline`` emits when the solution outline
#: document does not exist.
ERROR_DOCUMENT_NOT_FOUND = 'document_not_found'
#: The ``error`` code ``manage-solution-outline`` emits when a requested section of
#: an existing outline does not exist.
ERROR_SECTION_NOT_FOUND = 'section_not_found'
#: The ``status: error`` codes with which ``manage-solution-outline read --section``
#: ANSWERS that something is absent — the outline document, or the requested
#: section of it — as opposed to failing to read. The single declaring source: the
#: reader emits through the two constants above, and
#: ``phase-6-finalize/scripts/pr_intent_section.py`` imports this set instead of
#: restating the codes, so a renamed or added absence code reaches both at once.
SECTION_READ_ABSENCE_ERRORS = frozenset({ERROR_DOCUMENT_NOT_FOUND, ERROR_SECTION_NOT_FOUND})


def is_foreign_path(path: str, project_root: str) -> bool:
    """Return True when ``path`` resolves OUTSIDE ``project_root`` — the single
    foreign-vs-host discriminator.

    A deliverable's change is *foreign* when it lands in a repository other than
    the one being planned. There is no repository-target field on the record;
    the discriminator is derived purely from the declared path relative to the
    project root (the git toplevel), which is the axis the ``--project-dir``
    routing already instruments. This is the one place that rule is spelled out
    so ``manage-solution-outline list-deliverables`` (the ``foreign:`` column)
    and the phase-6 pre-archive landing gate agree by construction.

    The comparison is **lexical** (``os.path.normpath``/``commonpath``), never a
    filesystem ``resolve()``: the foreign repository's tree may not exist in the
    session doing the derivation, and a path that cannot be stat-ed must still be
    classified. An absolute path is normalised as-is; a relative path is joined
    onto ``project_root`` first, so a bare ``src/Foo.java`` is host while a
    ``../other-repo/src/Foo.java`` escape and an absolute ``/elsewhere/...`` path
    are both foreign.

    Args:
        path: The declared ``affected_files`` / ``steps[].target`` path.
        project_root: Absolute path of the project root (git toplevel).

    Returns:
        True when ``path`` lies outside ``project_root``; False when it is the
        root itself or under it.
    """
    if not path or not path.strip():
        return False
    root = os.path.normpath(os.path.abspath(project_root))
    candidate = path.strip()
    target = os.path.normpath(candidate if os.path.isabs(candidate) else os.path.join(root, candidate))
    try:
        return os.path.commonpath([root, target]) != root
    except ValueError:
        # Different drives / mixed absolute-relative that cannot share a root
        # (Windows edge). Un-shareable roots mean the target is not under the
        # project root — treat it as foreign rather than silently host.
        return True


def _slugify_section_name(name: str) -> str:
    """Normalize a section heading into a stable lookup slug.

    Algorithm:
        1. Lowercase the input.
        2. Collapse any run of characters outside ``[a-z0-9_-]`` into a single ``_``.
        3. Strip trailing ``_`` only — leading ``_`` is preserved so sentinel
           keys like ``_header`` (used by ``parse_document_sections`` for the
           metadata block before any H2) round-trip through the helper.

    The single regex pass means runs of whitespace, punctuation, or other
    non-allowed characters all collapse into one ``_`` rather than producing
    repeated separators. Trailing ``_`` (typical of headings ending in ``)``,
    ``!``, ``.``, etc.) is stripped so anchors stay tidy. Leading ``_`` is
    deliberately preserved — both to keep ``_header`` queryable and so inputs
    whose first character is non-alnum don't silently merge with adjacent
    headings.

    Args:
        name: Raw section heading (e.g., ``"Clarified Request"``).

    Returns:
        Lookup slug (e.g., ``"clarified_request"``).
    """
    return _SLUG_NON_ALNUM_PATTERN.sub('_', name.lower()).rstrip('_')


def parse_document_sections(content: str) -> dict[str, str]:
    """Parse markdown document into sections by ## heading.

    Section keys are lowercase with underscores (e.g., 'summary', 'deliverables').
    The content before any ## heading is stored under '_header'.

    After splitting on H2 headings, an allowlisted set of header metadata fields
    (``plan_id``, ``source``, ``source_id``, ``created``) is scanned from the
    ``_header`` block and promoted to virtual sections so callers can read them
    via the same section APIs. Only the allowlist is promoted — arbitrary
    ``key: value`` lines are ignored. If an H2 section with the same name
    already exists, it wins (virtual promotion does not overwrite it). The
    ``_header`` section itself is preserved unchanged.

    Args:
        content: Markdown document content

    Returns:
        Dictionary mapping section names to their content
    """
    sections: dict[str, str] = {}
    current_section = '_header'
    current_content: list[str] = []

    for line in content.split('\n'):
        if line.startswith('## '):
            # Save previous section
            if current_content:
                sections[current_section] = '\n'.join(current_content).strip()
            # Start new section (lowercase with underscores)
            current_section = _slugify_section_name(line[3:].strip())
            current_content = []
        else:
            current_content.append(line)

    # Save last section
    if current_content:
        sections[current_section] = '\n'.join(current_content).strip()

    # Promote allowlisted header metadata fields to virtual sections.
    # H2-parsed sections take precedence on collision.
    header_text = sections.get('_header', '')
    if header_text:
        for match in _HEADER_FIELD_PATTERN.finditer(header_text):
            key, value = match.groups()
            if key not in sections:
                sections[key] = value.strip()

    return sections


def extract_deliverable_headings(content: str) -> list[dict[str, str]]:
    """Extract deliverable headings from Deliverables section.

    Simple extraction that only returns id and title - use for
    basic structural verification.

    Matches through the module-level :data:`DELIVERABLE_HEADING_PATTERN`, the same object
    ``split_deliverable_blocks`` uses, so this function and ``extract_deliverables`` enumerate
    the same set of headings by construction.

    Args:
        content: The Deliverables section content

    Returns:
        List of dicts with 'id' and 'title' keys
    """
    deliverables: list[dict[str, str]] = []

    for match in _deliverable_heading_matches(content):
        deliverables.append({'id': match.group(1), 'title': match.group(2).strip()})

    return deliverables


def split_deliverable_blocks(deliverables_section: str) -> list[dict[str, Any]]:
    """Split a Deliverables section into one block per ``### N. Title`` heading.

    Each block carries the heading's number and title plus the body content that
    belongs to that deliverable alone — everything from the end of its heading
    line up to the start of the next heading (or the end of the section for the
    last deliverable). Blocks are returned in document order, NOT sorted by
    number, so callers that need per-deliverable attribution see the document as
    written.

    Splits on the module-level :data:`DELIVERABLE_HEADING_PATTERN`, the same object
    ``extract_deliverable_headings`` matches with, so ``len()`` of this function's result and of
    that one's are equal by construction for any input.

    Args:
        deliverables_section: The Deliverables section content

    Returns:
        List of dicts with 'number' (int), 'title' (str), and 'content' (str) keys
    """
    blocks: list[dict[str, Any]] = []

    matches = list(_deliverable_heading_matches(deliverables_section))

    for i, match in enumerate(matches):
        start_pos = match.end()
        end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(deliverables_section)
        blocks.append(
            {
                'number': int(match.group(1)),
                'title': match.group(2).strip(),
                'content': deliverables_section[start_pos:end_pos].strip(),
            }
        )

    return blocks


def extract_deliverables(deliverables_section: str) -> list[dict[str, Any]]:
    """Extract full deliverable information from Deliverables section.

    Parses `### N. Title` headings and extracts structured information
    including metadata, profiles, affected files, the declared file-type
    bucket, and verification.

    Args:
        deliverables_section: The Deliverables section content

    Returns:
        List of deliverable dicts with full metadata
    """
    deliverables: list[dict[str, Any]] = []

    for block in split_deliverable_blocks(deliverables_section):
        number = block['number']
        title = block['title']
        content = block['content']

        # Extract structured blocks. Each list reader returns what it read
        # together with the bullets it could not read, so an unread bullet is
        # recorded on the deliverable instead of being dropped.
        unparsed: list[dict[str, str]] = []
        metadata, unread = _read_metadata_block(content)
        unparsed.extend({'field': 'metadata', 'text': text} for text in unread)
        profiles, unread = _read_profiles(content)
        unparsed.extend({'field': 'profiles', 'text': text} for text in unread)
        scopes: dict[str, list[dict[str, Any]]] = {}
        for field, (heading, default_intent) in _SCOPE_FIELD_HEADINGS.items():
            scopes[field], unread = _read_scope_field(content, heading, default_intent)
            unparsed.extend({'field': field, 'text': text} for text in unread)
        affected_files = scopes['affected_files']
        survey_scope = scopes['survey_scope']
        mutation_scope = scopes['mutation_scope']
        verification = _extract_verification(content)
        has_success_criteria = bool(re.search(r'\*\*Success Criteria:\*\*', content, re.IGNORECASE))

        deliverables.append(
            {
                'number': number,
                'title': title,
                'reference': f'{number}. {title}',
                'metadata': metadata,
                'profiles': profiles,
                'affected_files': affected_files,
                'survey_scope': survey_scope,
                'mutation_scope': mutation_scope,
                'declared_bucket': extract_declared_bucket(content),
                'declared_test_removals': extract_declared_test_removals(content),
                'verification': verification,
                'has_success_criteria': has_success_criteria,
                'unparsed_bullets': unparsed,
            }
        )

    return sorted(deliverables, key=lambda d: d['number'])


class _ListBullet(NamedTuple):
    """One bullet of a labelled list.

    ``line`` is the bullet's own source line, marker included and stripped of
    surrounding whitespace — the text an unread bullet is reported with.
    ``continuation`` holds the stripped indented lines that follow it.
    ``readable`` is False for an item written with a marker the list readers do
    not read (``*``, ``+``, or a ``-`` with nothing after it).
    """

    line: str
    continuation: tuple[str, ...]
    readable: bool

    @property
    def first(self) -> str:
        """The bullet's own text, marker removed."""
        return self.line[1:].strip()

    @property
    def text(self) -> str:
        """The bullet's whole text: its own line joined with its continuation lines."""
        return ' '.join((self.first, *self.continuation))


#: A list item at any indentation, whatever its marker.
_LIST_ITEM_RE = re.compile(r'[-*+](?:[ \t]+|$)')


def _labelled_bullets(content: str, heading: str, *, read_label_line: bool = True) -> list[_ListBullet]:
    """Return the bullets of the list under the ``**{heading}:**`` label.

    The list runs from the label to the next label, heading or paragraph — the
    first non-blank line that is neither a list item at the list's own
    indentation nor indented beneath one. A blank line never ends it, however
    many there are and wherever they sit. A line indented deeper than the list's
    bullets belongs to the bullet above it: a wrapped continuation, or a nested
    item.

    ``read_label_line`` decides what text after the label on its own line means.
    When True it is read as the list's first line, so a bullet written beside the
    label is a bullet and any other text there is a paragraph that ends the list
    before it starts. When False that text is not list content at all — the
    ``**Profiles:**`` line carries its bucket comment there.

    A label with no bullet under it — one quoted inside a sentence, say — is
    passed over for the next occurrence of the same label.

    Returns an empty list when the label is absent or no occurrence has a bullet.
    """
    for label in re.finditer(rf'\*\*{re.escape(heading)}:\*\*', content, re.IGNORECASE):
        bullets = _bullets_after(content[label.end() :], read_label_line=read_label_line)
        if bullets:
            return bullets
    return []


def _bullets_after(tail: str, *, read_label_line: bool) -> list[_ListBullet]:
    """Walk the lines after one label occurrence; see :func:`_labelled_bullets`."""
    rest, _, following = tail.partition('\n')
    lines = following.split('\n')
    if read_label_line and rest.strip():
        lines.insert(0, rest.strip())

    bullets: list[_ListBullet] = []
    indent: int | None = None
    for line in lines:
        body = line.lstrip(' \t')
        if not body:
            continue
        lead = len(line) - len(body)
        is_item = _LIST_ITEM_RE.match(body) is not None
        if indent is None:
            if not is_item:
                break
            indent = lead
        elif lead > indent:
            last = bullets[-1]
            bullets[-1] = last._replace(continuation=(*last.continuation, body.rstrip()))
            continue
        elif not is_item:
            break
        text = body.rstrip()
        bullets.append(_ListBullet(text, (), text.startswith('- ')))
    return bullets


_METADATA_FIELD_RE = re.compile(r'\*{0,2}(\w+)\*{0,2}:\*{0,2}\s*(.+)')


def _read_metadata_block(content: str) -> tuple[dict[str, str], list[str]]:
    """Read the ``**Metadata:**`` fields; return them with the bullets left unread.

    The field label tolerates optional ``**`` emphasis — a ``- **Domain:** x``
    rendering parses exactly like the canonical ``- domain: x`` — while the
    value is kept raw (no comment or markup stripping), so every consumer
    normalizes it for its own purpose. A value wrapped onto indented lines is
    read whole.

    A bullet that is not ``field: value`` is returned as unread.
    """
    metadata: dict[str, str] = {}
    unread: list[str] = []
    for bullet in _labelled_bullets(content, 'Metadata'):
        match = _METADATA_FIELD_RE.match(bullet.text) if bullet.readable else None
        if match is None:
            unread.append(bullet.line)
            continue
        metadata[match.group(1).strip()] = match.group(2).strip()
    return metadata, unread


def _extract_metadata_block(content: str) -> dict[str, str]:
    """Extract **Metadata:** block fields from deliverable content.

    The fields alone; :func:`_read_metadata_block` also names the unread bullets.
    """
    return _read_metadata_block(content)[0]


_PROFILE_RE = re.compile(r'\w+')


def _read_profiles(content: str) -> tuple[list[str], list[str]]:
    """Read the ``**Profiles:**`` list; return it with the bullets left unread.

    The ``**Profiles:**`` line MAY carry a trailing same-line HTML comment
    recording the file-type bucket — the documented canonical form is
    ``**Profiles:** <!-- bucket: documentation_only -->`` followed by the
    ``- `` bullet list on subsequent lines. Whatever follows the label on its own
    line is therefore not list content, and a profile is read only from a bullet,
    so the comment text is never mis-read as a profile.

    A profile is the word a bullet opens with; a bullet that opens with anything
    else is returned as unread.
    """
    profiles: list[str] = []
    unread: list[str] = []
    for bullet in _labelled_bullets(content, 'Profiles', read_label_line=False):
        match = _PROFILE_RE.match(bullet.first) if bullet.readable else None
        if match is None:
            unread.append(bullet.line)
            continue
        profiles.append(match.group(0))
    return profiles, unread


def _extract_profiles(content: str) -> list[str]:
    """Extract **Profiles:** list from deliverable content.

    The profiles alone; :func:`_read_profiles` also names the unread bullets.
    """
    return _read_profiles(content)[0]


#: The three declaration headings a deliverable may use to name its file
#: surface, and the intent each implies when a bullet carries no ``(intent)``
#: marker of its own.
#:
#: ``Affected files`` is the flat form. A **survey-scope deliverable** — one
#: whose mutation set is not knowable at authoring time — declares the other
#: two instead, per ``phase-3-outline/standards/outline-workflow-detail.md``
#: § "Survey-scope vs mutation-scope declaration": ``Files to survey`` is the
#: analysis-only candidate pool and ``Files expected to mutate`` is the
#: change-bearing subset.
#:
#: The survey pair is parsed here because a declaration no parser reads is a
#: declaration no downstream check can enforce. Before this, a deliverable
#: authored exactly as that standard mandates parsed to an EMPTY file list:
#: its expected-to-mutate paths belonged to no write-set, so every set-guarding
#: check downstream — the recall check, the bucket adjudication, the
#: verification-only guard — saw a deliverable that touched nothing.
_AFFECTED_FILES_HEADING = 'Affected files'
_SURVEY_SCOPE_HEADING = 'Files to survey'
_MUTATION_SCOPE_HEADING = 'Files expected to mutate'

#: The three declaration headings paired with the intent a marker-less bullet
#: under each one carries. The SINGLE enumeration of "every heading a deliverable
#: may declare its file surface under" — :func:`_walk_declared_paths` iterates it,
#: so a fourth heading added to the standard reaches the declared-footprint
#: derivation by editing this tuple alone.
#:
#: Only ``Files to survey`` supplies a default: it is analysis-only by definition,
#: so an unmarked bullet there IS a read. The two modification headings supply
#: ``None`` so an unmarked bullet stays distinguishable from a marked one rather
#: than being silently promoted to a write it never declared.
_DECLARATION_HEADINGS: tuple[tuple[str, str | None], ...] = (
    (_AFFECTED_FILES_HEADING, None),
    (_MUTATION_SCOPE_HEADING, None),
    (_SURVEY_SCOPE_HEADING, STEP_INTENT_READ),
)

#: The record KEYS :func:`extract_deliverables` emits for a deliverable's declared
#: file surface.
#:
#: Both foreign selectors read it: the per-entry ``foreign`` stamp
#: ``manage-solution-outline list-deliverables`` applies, and the population walk of
#: the phase-6 pre-archive foreign-PR landing gate. Sharing one object is what makes
#: a heading addition reach BOTH by construction — the failure this constant exists
#: to prevent is a new heading that reaches the declared-footprint derivation while
#: each selector keeps walking its own stale copy, leaving that heading's foreign
#: paths unstamped and outside the gate's population.
#:
#: Relationship to its two neighbours — the three are deliberately distinct:
#:
#: - :data:`_DECLARATION_HEADINGS` is heading TEXT plus default intent, consumed at
#:   PARSE time; this tuple is the parsed RECORD KEYS, consumed at CONSUME time.
#:   They describe the same declaration surface from opposite ends of the parse, so
#:   a heading added to the standard means editing both, in step.
#: - :func:`deliverable_write_set` deliberately walks the NARROWER
#:   ``('affected_files', 'mutation_scope')`` and MUST NOT be switched to this
#:   constant. ``survey_scope`` is the analysis-only candidate pool and is excluded
#:   from the write-set by design; unifying the two would silently pull every
#:   surveyed path into every deliverable's change footprint.
DECLARATION_FIELDS: tuple[str, ...] = ('affected_files', 'mutation_scope', 'survey_scope')

#: The bucket a bullet lands in when it declares no intent this parser recognises.
#:
#: Deliberately OUTSIDE the closed :data:`constants.VALID_STEP_INTENTS` enum, and
#: deliberately not collapsed into either neighbour. A bullet with no ``(intent)``
#: marker stated no intent at all, and both available lies are worse than a bucket
#: of its own: filing it under a write invents a declaration the author never made,
#: while filing it under ``read`` subtracts the path from every change footprint
#: derived downstream. Keeping it separate lets the CONSUMER decide the direction
#: while still being able to report how many such bullets there were — so a set
#: that was filtered stays distinguishable from a set that was simply small.
#:
#: An unrecognised marker (the per-path ``(intent)`` group is parsed unvalidated,
#: and ``validate_deliverable_contract`` is what enum-checks it) lands here too:
#: it likewise declared no VALID intent, and routing it here keeps the returned
#: key set closed so a consumer can iterate it exhaustively.
INTENT_UNANNOTATED = 'unannotated'


#: The three declaration record keys paired with their heading text and default
#: intent — :data:`DECLARATION_FIELDS` and :data:`_DECLARATION_HEADINGS` zipped,
#: so the pairing has no third statement that could drift from those two.
_SCOPE_FIELD_HEADINGS: dict[str, tuple[str, str | None]] = dict(
    zip(DECLARATION_FIELDS, _DECLARATION_HEADINGS, strict=True)
)

#: One file bullet, whole: the backticked (or bare) path, then an optional
#: ``(intent)`` marker and nothing after it. The intent group is left unvalidated
#: here — the validator enum-checks it against VALID_STEP_INTENTS.
_SCOPE_ENTRY_RE = re.compile(r'-\s*`?([^`\n(]+?)`?\s*(?:\(([a-z-]+)\))?\s*')


def _read_scope_field(
    content: str, heading: str, default_intent: str | None = None
) -> tuple[list[dict[str, Any]], list[str]]:
    """Read one ``**{heading}:**`` bullet list; return its entries with the bullets left unread.

    Shared by the three declaration headings. An entry's own parenthesized
    ``(intent)`` marker always wins; ``default_intent`` supplies the intent only
    when the bullet carries none, which is the documented form for the survey
    pair (neither ``Files to survey`` nor ``Files expected to mutate`` bullets
    carry markers in the standard's worked example).

    An entry is read from the bullet's own line, which must be a path and an
    optional marker and nothing else; indented lines beneath it are the bullet's
    commentary and name no path. A bullet whose own line is anything else is
    returned as unread — never matched in part, which would declare a path the
    author did not write.

    Args:
        content: The deliverable block body.
        heading: The bold heading text, without the ``**`` fence or the colon.
        default_intent: Intent applied to a marker-less bullet, or ``None`` to
            leave it unset so the validator reports the missing marker itself.

    Returns:
        The declared entries in document order (empty when the heading is
        absent), and the source line of every bullet that could not be read.
    """
    files: list[dict[str, Any]] = []
    unread: list[str] = []
    for bullet in _labelled_bullets(content, heading):
        match = _SCOPE_ENTRY_RE.fullmatch(bullet.line) if bullet.readable else None
        file_path = match.group(1).strip() if match else ''
        if match is None or not file_path:
            unread.append(bullet.line)
            continue
        files.append({'path': file_path, 'intent': match.group(2) or default_intent})
    return files, unread


def _extract_scope_field(content: str, heading: str, default_intent: str | None = None) -> list[dict[str, Any]]:
    """Extract one ``**{heading}:**`` bullet list as ``{'path', 'intent'}`` entries.

    The entries alone; :func:`_read_scope_field` also names the unread bullets.
    """
    return _read_scope_field(content, heading, default_intent)[0]


def extract_survey_scope(content: str) -> list[dict[str, Any]]:
    """Extract the ``**Files to survey:**`` candidate pool.

    Analysis-only by definition, so a marker-less bullet is ``read``. These
    paths are the deliverable's declared *examination* scope — the set a
    declared sweep must actually cover — and are deliberately NOT part of the
    write-set.
    """
    return _extract_scope_field(content, _SURVEY_SCOPE_HEADING, STEP_INTENT_READ)


def extract_mutation_scope(content: str) -> list[dict[str, Any]]:
    """Extract the ``**Files expected to mutate:**`` change-bearing subset.

    A marker-less bullet is left unset rather than defaulted to a write, so the
    parsed record still distinguishes "declared a write" from "stated no
    intent". :func:`deliverable_write_set` counts an unmarked entry as a write
    either way, which is the conservative direction — the path reaches the
    write-set rather than being silently subtracted from the change footprint.

    ⚠ Unlike an unmarked ``**Affected files:**`` entry, an unmarked entry here
    is **not** reported by the validator: ``validate_deliverable_contract``'s
    check 3b walks ``affected_files`` only, deliberately (the survey pair's
    documented form carries no markers at all, so requiring them would fail
    every correctly-authored survey deliverable). The intent is therefore
    consumed but not enforced on this field.
    """
    return _extract_scope_field(content, _MUTATION_SCOPE_HEADING)


def _extract_affected_files(content: str) -> list[dict[str, Any]]:
    """Extract **Affected files:** list from deliverable content.

    The FLAT declaration heading only. It is one of the three headings
    :func:`declared_paths_by_intent` reads; a survey-scope deliverable declares
    ``Files expected to mutate`` / ``Files to survey`` instead and yields nothing
    here, so this extractor is never the whole declared surface on its own.

    The list is a *declaration* of the surface a deliverable expects to touch — a
    lower-bound estimate — and NEVER a record of what was actually touched; the
    authoritative touched-file record is the live footprint derived from the
    worktree. See ``manage-execution-manifest/standards/decision-rules.md``
    § "Declared surface vs. live footprint" for the consumer contract.

    The declared footprint is NOT frozen at outline time. ``references.affected_files``
    is re-derived from this structured data by ``manage-references sync-affected-files``
    at every point a later reader depends on it being current — before phase-4-plan
    composes the manifest, and again on the phase-6-finalize loop-back re-entry —
    because a faithful read of a stale value cannot detect its own staleness.

    Each entry is returned as a ``{'path': str, 'intent': str | None}`` object.
    The canonical annotated form is a backticked path followed by a
    parenthesized intent marker: ``- `path/to/file.ext` (write-new)``. An entry
    with no ``(intent)`` suffix yields ``intent=None`` so the validator — not
    this parser — produces the precise per-deliverable "missing marker" error.
    """
    return _extract_scope_field(content, _AFFECTED_FILES_HEADING)


def declares_change(entry: dict[str, Any]) -> bool:
    """Return True when a parsed declaration entry states a CHANGE to its path.

    The single definition of "does this declared path change?". Every consumer
    that separates a deliverable's change footprint from its reading surface
    calls this predicate rather than re-deriving the rule:
    :func:`deliverable_write_set`, the deliverable roll-up of the ``foreign``
    column ``manage-solution-outline list-deliverables`` stamps, and the
    population walk of the phase-6 pre-archive foreign-PR landing gate. One
    definition is what keeps the column and the gate from disagreeing about
    what a foreign change is.

    The disposition is an operator ruling, and each arm carries its reason:

    - ``read`` → **not** a change. The entry names a file the deliverable
      consults and leaves untouched, so no commit can carry it and no pull
      request can exist to clear it.
    - ``write-new`` / ``write-replace`` / ``delete`` → a change. Each states a
      modification of the path.
    - **No intent marker** (``None``) → a change. The conservative direction: the
      marker is mandatory on ``Affected files`` and its absence is reported as a
      validation error, so the missing intent must never silently subtract the
      path from a change footprint — an unmarked entry must never be quieter
      than a marked one. This is also what keeps a foreign change that was
      declared without a marker inside the landing gate's population.
    - **An unrecognised marker** → a change, for the same reason: it declared no
      valid intent, and ``validate_deliverable_contract`` is what reports it.

    ``Files to survey`` bullets fall out through the ``read`` arm, never through
    a field-name special case: :data:`_DECLARATION_HEADINGS` gives a marker-less
    survey bullet the ``read`` default at parse time, so it reaches this
    predicate already carrying ``read``. A survey bullet that carries an
    explicit write marker therefore counts as a change, because the decision is
    made by the parsed intent alone.

    Args:
        entry: One ``{'path', 'intent'}`` record from any of the three
            declaration fields.

    Returns:
        False only for an entry whose declared intent is
        :data:`constants.STEP_INTENT_READ`; True otherwise.
    """
    return entry.get('intent') != STEP_INTENT_READ


def normalize_declared_path(path: str) -> str:
    """Return a declared path in the one spelling every comparison uses.

    Declared paths and step targets are both repo-relative strings authored by
    hand, so ``./x/y.py`` and ``x/y.py`` name the same file and must compare
    equal. Only leading ``./`` segments and trailing separators are removed — no
    resolution against the filesystem, since a declaration comparison must work
    for a ``write-new`` target that does not exist yet.

    This lives HERE, beside the parser that produces declared paths, rather than
    in a consumer. It was previously defined inside
    ``manage-tasks/_qgate_closure.py``, which meant the closure checks compared
    normalized spellings while the write-set they compared AGAINST deduplicated
    raw ones — two spellings of one path survived as two write-set members, and
    the projection closure then reported the spelling no task happened to use as
    an unprojected gap. The producer and its consumers now share one definition.
    """
    stripped = path.strip()
    while stripped.startswith('./'):
        stripped = stripped[2:]
    return stripped.rstrip('/')


def deliverable_write_set(deliverable: dict[str, Any]) -> list[str]:
    """Return the paths a deliverable declares it will MODIFY.

    The authoritative write-set: every ``affected_files`` **or**
    ``mutation_scope`` entry whose declared intent is not
    :data:`constants.STEP_INTENT_READ`. A ``read`` entry names a file the
    deliverable consults and leaves untouched, so it belongs to the
    deliverable's *reading* surface and to no part of its change footprint.

    ``mutation_scope`` — the ``**Files expected to mutate:**`` field a
    survey-scope deliverable declares INSTEAD of a flat ``Affected files``
    list — is unioned in rather than treated as a separate surface. It is a
    declaration of change intent by definition, and
    ``phase-3-outline/standards/outline-workflow-detail.md`` already documents
    it as "the list that downstream profile classification and the retrospective
    recall check consume". Leaving it out made that documented contract false:
    a correctly-authored survey-scope deliverable had an EMPTY write-set, so
    its expected-to-mutate paths were invisible to every set-guarding check
    downstream — the incomplete-derived-set failure in its purest form, since
    the missing paths were the ones nobody could see were missing.

    The two fields are disjoint by the standard's own disjointness requirement —
    now ENFORCED by ``validate_deliverable_contract``'s check 3c, which rejects a
    path declared under both ``survey_scope`` and ``mutation_scope`` rather than
    letting this derivation silently resolve the contradiction in the write
    direction. The union is still deduplicated defensively rather than assumed
    disjoint: a path declared under both write-bearing fields
    (``affected_files`` and ``mutation_scope``, which the validator does NOT
    require to be disjoint) contributes one write-set member.

    **Deduplication is on the NORMALIZED spelling**
    (:func:`normalize_declared_path`), and the returned members are normalized
    too. Deduplicating on the raw string let ``./x/y.py`` and ``x/y.py`` both
    survive as members of one write-set, which is not merely redundant: every
    set-guarding consumer downstream compares normalized, so the duplicate pair
    became one matched member and one permanent phantom gap — the projection
    closure reported whichever spelling no task happened to use as a declared
    write nobody targets. Returning the canonical spelling is what makes a
    write-set member comparable to the step target it is supposed to match.

    Every classification derived from a deliverable's file list — its file-type
    bucket, whether it warrants a testing profile, what a build must cover —
    is a statement about what CHANGES, and must therefore be computed from this
    set rather than from ``affected_files`` wholesale. Computing it from the
    wholesale list lets a single read-only reference flip a classification: one
    consulted test file makes a deliverable look test-bearing, one consulted
    ``.py`` makes a documentation-only deliverable look like code.

    Which entries count as writes is decided by :func:`declares_change` — ``read``
    is excluded, and an entry with no intent marker at all is counted as a
    write — so this function and every other consumer of that rule apply one
    definition of it.

    Args:
        deliverable: A record from :func:`extract_deliverables`.

    Returns:
        The declared write paths, normalized and in document order.
    """
    write_set: list[str] = []
    seen: set[str] = set()
    # Deliberately NARROWER than :data:`DECLARATION_FIELDS` — see that constant's
    # docstring for why ``survey_scope`` stays out of the write-set.
    for field in ('affected_files', 'mutation_scope'):
        for entry in deliverable.get(field, []) or []:
            if not isinstance(entry, dict):
                continue
            if not declares_change(entry):
                continue
            raw = entry.get('path')
            if not isinstance(raw, str) or not raw:
                continue
            # Guard the NORMALIZED value, not the raw one: './' is a non-empty
            # string that normalizes to '', and an empty write-set member would
            # be compared against step targets and reported as a gap named ''.
            path = normalize_declared_path(raw)
            if path and path not in seen:
                seen.add(path)
                write_set.append(path)
    return write_set


class _DeclaredPathWalk(NamedTuple):
    """One walk of the outline's declared file surface: the paths and the population.

    The two faces are produced by the SAME pass so they cannot disagree about
    what was read. :func:`declared_paths_by_intent` and
    :func:`declared_paths_population` are thin views onto this pair.
    """

    by_intent: dict[str, set[str]]
    population: dict[str, int]


def _heading_present(content: str, heading: str) -> bool:
    """Return True when ``**{heading}:**`` appears in a deliverable block.

    Presence is asked separately from extraction because the two answers differ
    where it matters: :func:`_extract_scope_field` returns an empty list BOTH for
    a heading that is absent and for one that is present with no bullets beneath
    it. Counting only extractions would report those two states identically, and
    the second is the one worth seeing — an author who wrote the heading and then
    declared nothing under it.
    """
    return re.search(rf'\*\*{re.escape(heading)}:\*\*', content, re.IGNORECASE) is not None


def _walk_declared_paths(outline_content: str) -> _DeclaredPathWalk:
    """Walk every deliverable's every declaration heading exactly once.

    The single derivation behind both public faces. Returns the intent-keyed path
    sets plus the population the walk covered.
    """
    by_intent: dict[str, set[str]] = {intent: set() for intent in VALID_STEP_INTENTS}
    by_intent[INTENT_UNANNOTATED] = set()
    population = {'deliverables_scanned': 0, 'headings_found': 0, 'bullets_parsed': 0}

    sections = parse_document_sections(outline_content or '')
    deliverables_section = sections.get('deliverables')
    if not isinstance(deliverables_section, str) or not deliverables_section.strip():
        # No Deliverables section: nothing was walked. The zero population is the
        # signal — the caller can tell this from an outline whose deliverables
        # genuinely declare no paths, which reports a non-zero deliverable count.
        return _DeclaredPathWalk(by_intent, population)

    for block in split_deliverable_blocks(deliverables_section):
        population['deliverables_scanned'] += 1
        content = str(block.get('content') or '')
        for heading, default_intent in _DECLARATION_HEADINGS:
            if not _heading_present(content, heading):
                continue
            population['headings_found'] += 1
            for entry in _extract_scope_field(content, heading, default_intent):
                path = entry.get('path')
                if not isinstance(path, str) or not path:
                    continue
                population['bullets_parsed'] += 1
                intent = entry.get('intent')
                if intent not in VALID_STEP_INTENTS:
                    intent = INTENT_UNANNOTATED
                by_intent[intent].add(path)

    return _DeclaredPathWalk(by_intent, population)


def declared_paths_by_intent(outline_content: str) -> dict[str, set[str]]:
    """Return every path the outline DECLARES, keyed by the intent it declared.

    The single structured derivation of a plan's declared footprint. It reads all
    three declaration headings the outline standard defines — ``Affected files``,
    ``Files expected to mutate``, and ``Files to survey`` (:data:`_DECLARATION_HEADINGS`)
    — across every deliverable, so a **survey-scope deliverable's**
    expected-to-mutate paths reach the derivation. A survey-scope deliverable
    declares that pair INSTEAD of a flat ``Affected files`` list, so a derivation
    that read only the flat heading saw such a deliverable as declaring nothing
    at all, and its change-bearing paths belonged to no declared set anywhere.

    This function exists so ``references.affected_files`` is computed from the
    outline's STRUCTURED per-path ``intent`` data rather than composed by reading
    outline prose. A prose-scraped list can only be as complete as the reading
    that produced it, and nothing downstream can audit a reading — whereas this
    walk publishes the population it covered (:func:`declared_paths_population`).

    Returns:
        A mapping whose key set is CLOSED: every member of
        :data:`constants.VALID_STEP_INTENTS` plus :data:`INTENT_UNANNOTATED`.
        Every key is always present, so a consumer iterates the mapping rather
        than guessing which intents occurred; an intent nothing declared maps to
        an empty set. Values are deduplicated path sets — a path declared under
        two headings, or by two deliverables, contributes one member.

    Note:
        The returned sets answer "what was DECLARED", never "what was touched".
        The authoritative touched-file record is the live footprint derived from
        the worktree (``manage-references compute-footprint``); these two are
        reconciled against each other rather than substituted for one another.
    """
    return _walk_declared_paths(outline_content).by_intent


def declared_paths_population(outline_content: str) -> dict[str, int]:
    """Return the population :func:`declared_paths_by_intent` walked.

    Published so an empty derivation is never mistaken for a measured one. An
    outline the parser could not read and an outline whose deliverables declare
    no paths both yield empty path sets, and only the population separates them:
    the first reports ``deliverables_scanned: 0``, the second a positive count.
    A consumer that reports "0 declared paths" without this figure is reporting
    what it managed to read, not what the plan declared.

    Returns:
        ``deliverables_scanned`` — deliverable blocks walked;
        ``headings_found`` — declaration headings PRESENT across those blocks
        (a heading with no bullets under it still counts, which is what makes it
        distinguishable from an absent one);
        ``bullets_parsed`` — path bullets parsed under those headings, counted
        before deduplication, so it reports the walk rather than the result.
    """
    return _walk_declared_paths(outline_content).population


#: The deliverable heading that declares the tests a deliverable INTENDS to
#: remove. The accepted-removal set has two sources, and this is
#: the authoring-time one: ``snapshot-criteria`` seeds the status record's set from
#: these declarations at the freeze, and the reader reads that recorded set.
_TESTS_TO_REMOVE_HEADING = 'Tests to remove'

#: One ``**Tests to remove:**`` bullet: an identity, optionally followed by the
#: number of removed assertions (``test_a: 2`` or ``test_a (2 assertions)``).
#: The identity itself may contain ``::`` (``Class::method``), so the count suffix
#: is only recognised when the trailing token is actually a number.
_REMOVAL_COUNT_SUFFIX_RE = re.compile(
    r'^(?P<identity>.*?)\s*(?:\(\s*(?P<paren>\d+)\s*(?:assertions?)?\s*\)|:\s*(?P<colon>\d+))\s*$'
)


def extract_declared_test_removals(content: str) -> list[dict[str, Any]]:
    """Extract a deliverable's ``**Tests to remove:**`` declarations.

    Each bullet names one test by the identity the test-integrity check uses
    (``class::function``, or a bare function name), optionally followed by the
    number of assertions it removes. The heading is OPTIONAL: a deliverable that
    removes no test declares nothing and yields an empty list.

    Declaring a removal is a design decision, not a record of what happened. It is
    recorded when the criteria snapshot is FROZEN (``snapshot-criteria``), and it
    takes effect only through that freeze: a line added to the outline afterwards is
    not an acceptance route, because it never reached the status record's accepted
    set. The reader (``_criteria_snapshot.accepted_test_removals``) reads that
    recorded set, not this parse, so a declaration the freeze never saw blocks like
    any other undeclared removal.
    """
    removals: list[dict[str, Any]] = []
    block = re.search(
        rf'\*\*{re.escape(_TESTS_TO_REMOVE_HEADING)}:\*\*[^\n]*\n((?:[ \t]*[-*][ \t]+[^\n]+\n?)+)',
        content,
        re.IGNORECASE,
    )
    if not block:
        return removals
    for line in block.group(1).splitlines():
        bullet = re.sub(r'^[ \t]*[-*]\s+', '', line).strip()
        if not bullet:
            continue
        count: int | None = None
        match = _REMOVAL_COUNT_SUFFIX_RE.match(bullet)
        if match:
            raw_count = match.group('paren') or match.group('colon')
            if raw_count:
                count = int(raw_count)
                bullet = match.group('identity')
        identity = bullet.strip().strip('`').strip()
        if identity:
            removals.append({'identity': identity, 'assertions_removed': count})
    return removals


def extract_declared_bucket(content: str) -> str | None:
    """Extract the ``<!-- bucket: X -->`` comment from a deliverable's body.

    The comment rides on the ``**Profiles:**`` line and records the file-type
    bucket the author resolved. :func:`_extract_profiles` deliberately reads only
    the bullet list beneath that line, so the recorded bucket was parsed by
    nobody and could never be checked against the files it claims to describe.

    Args:
        content: A deliverable block body.

    Returns:
        The declared bucket string, or ``None`` when no bucket comment is
        present.
    """
    match = _BUCKET_COMMENT_PATTERN.search(content)
    return match.group(1) if match else None


def _extract_verification(content: str) -> dict[str, str]:
    """Extract **Verification:** section from deliverable content.

    Reads the ``Command:`` and ``Criteria:`` bullets of the list, the first of
    each. The list is walked by :func:`_labelled_bullets`, so a blank line
    between the two does not hide the second, and a value wrapped onto indented
    lines is read whole. Any other bullet of the list is not a verification
    field and is left alone.
    """
    verification: dict[str, str] = {}
    for bullet in _labelled_bullets(content, 'Verification'):
        match = _VERIFICATION_FIELD_RE.match(bullet.text) if bullet.readable else None
        if match is not None:
            verification.setdefault(match.group(1).lower(), match.group(2).strip())
    return verification


_VERIFICATION_FIELD_RE = re.compile(r'(Command|Criteria):\s*(.+)')
