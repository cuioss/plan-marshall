#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Every documented ``manage-findings qgate add`` call names in-vocabulary values.

A documented command is a promise: a reader copies it and runs it. ``qgate add``
declares ``--type`` with ``choices=FINDING_TYPES``, ``--severity`` with
``choices=SEVERITIES`` (an alias of ``FINDING_SEVERITIES``) and ``--source`` with
``choices=QGATE_SOURCES``, so a documented call naming a value outside those
tuples is rejected by argparse with a usage error — and the reader is sent to
debug a command the document told them to run.

The population is derived from the documents: every ``*.md`` under
``marketplace/`` that carries a ``manage-findings qgate add`` invocation is
scanned, with shell continuations joined first so the multi-line fence form — the
form most of these calls use — is read as the one command it is. The vocabularies
are IMPORTED from ``constants`` rather than restated here, so a vocabulary change
updates the guard with no edit.

The population is asserted non-vacuously, and one step weaker: the value test
requires every graded flag to yield at least one checked value, so an extractor
that stops matching cannot pass as clean; and a separate test requires the scan
to still reach several documents that contribute graded values, so a collapse of
ONE document shape does not hide behind the others. "No violation" over a
shrunken set is indistinguishable from a clean pass, which is how this drift
family survives.

Three shapes are NOT claims. A bare single-token placeholder (``{severity}``,
``{type}``) is a TEMPLATE whose value the surrounding prose defines. An ALL-CAPS
token (``TYPE``, ``SEVERITY``, ``S``) is a signature slot name — unless it
case-folds to a real vocabulary member, in which case it is a genuine
case-drift value and is reported. And a quoted argument payload (``--title
"..."``, ``--detail '...'``) is free text: a template may name a flag inside it
to explain a defect, which is the opposite of claiming the flag's value. None of
the three is graded.

A braced or pipe-separated enumeration (``{error|warning|info}``,
``error\\|warning\\|info``) IS a set of claims and is checked alternative by
alternative.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from constants import FINDING_SEVERITIES, FINDING_TYPES, QGATE_SOURCES

from conftest import MARKETPLACE_ROOT

#: Where the documented calls live: the whole ``marketplace/`` tree, the corpus
#: the sweep clause names — not only the bundles that hold most of the markdown.
_DOCUMENTED_ROOT = MARKETPLACE_ROOT.parent

#: Where the documented calls live, relative to :data:`_DOCUMENTED_ROOT`.
_DOCUMENT_GLOB = '**/*.md'

#: A mirror of the script's own flag declarations, so the vocabulary name in a
#: failure message is the name the reader will find in ``constants``.
_VOCABULARIES = {
    'type': (FINDING_TYPES, 'FINDING_TYPES'),
    'severity': (FINDING_SEVERITIES, 'FINDING_SEVERITIES'),
    'source': (QGATE_SOURCES, 'QGATE_SOURCES'),
}

#: A documented ``qgate add`` invocation. The notation may be the bare
#: ``manage-findings`` or the bundle-qualified ``manage-findings:manage-findings``
#: form, and the verb pair may sit on a continuation line — so this is matched
#: against a LOGICAL line, after :func:`_logical_lines` has joined continuations.
_INVOCATION = re.compile(r'manage-findings(?::manage-findings)?\s+qgate\s+add\b')

#: A braced value: either an enumeration of alternatives or one template token.
_BRACED = re.compile(r'^\{([^}]*)\}$')

#: An ALL-CAPS meta-token naming the flag's slot rather than a value.
_META_TOKEN = re.compile(r'^[A-Z][A-Z_]*$')

#: Characters that may wrap or terminate a documented value: inline-code
#: backticks, quotes, the bracket of an optional flag in a canonical-invocation
#: signature, and the punctuation a sentence puts around it.
_VALUE_EDGES = '`"\'[],;.:()*'

#: Characters that open and close a quoted shell argument.
_QUOTE_CHARS = ('"', "'")

#: The population floor: how many distinct documents the scan must still reach.
#: Deliberately far below the live count — it is a floor against a collapsed
#: extractor, not a whitelist of the documents that happen to carry the call.
_MINIMUM_DOCUMENTS = 5


@dataclass(frozen=True)
class Invocation:
    """One documented ``qgate add`` invocation, as written.

    ``line_of_offset[i]`` is the 1-based source line of ``command[i]``, so a
    violation is reported at the line the offending token is written on rather
    than at the start of a command that may span four lines.
    """

    path: Path
    line: int
    command: str
    line_of_offset: tuple[int, ...]


def _continues(line: str) -> bool:
    """Whether ``line`` ends in an ODD run of backslashes — a shell continuation.

    An escaped backslash (``\\\\``) ends a line without continuing it, so
    counting matters: treating any trailing backslash as a continuation welds
    the next line on and leaves a stray backslash inside the command.
    """
    stripped = line.rstrip()
    trailing = len(stripped) - len(stripped.rstrip('\\'))
    return trailing % 2 == 1


def _logical_lines(text: str) -> list[tuple[int, str, tuple[int, ...]]]:
    """Return ``(start line, joined command, per-offset line map)`` for ``text``.

    A trailing backslash continues the command onto the next line, so the join
    is what makes a fenced call written across four lines readable as the one
    command a reader would paste into a shell. The backslash itself is dropped.
    """
    lines = text.splitlines()
    joined: list[tuple[int, str, tuple[int, ...]]] = []
    index = 0
    while index < len(lines):
        segments = [(index + 1, lines[index])]
        while _continues(segments[-1][1]) and index + 1 < len(lines):
            index += 1
            segments.append((index + 1, lines[index]))
        pieces: list[str] = []
        line_of_offset: list[int] = []
        for position, (number, raw) in enumerate(segments):
            chunk = raw.strip()
            if position < len(segments) - 1:
                chunk = chunk[:-1].rstrip()
            if pieces:
                pieces.append(' ')
                line_of_offset.append(number)
            pieces.append(chunk)
            line_of_offset.extend([number] * len(chunk))
        joined.append((segments[0][0], ''.join(pieces), tuple(line_of_offset)))
        index += 1
    return joined


def documented_qgate_add_invocations(text: str, path: Path = Path('<text>')) -> list[Invocation]:
    """Return every documented ``qgate add`` invocation in ``text``, in order."""
    return [
        Invocation(path=path, line=line, command=command, line_of_offset=line_map)
        for line, command, line_map in _logical_lines(text)
        if _INVOCATION.search(command)
    ]


def _is_free_text_argument(command: str, index: int) -> bool:
    """Whether the quote at ``index`` opens a free-text argument of a ``--flag``.

    A graded flag's own value is read as a value even when the document quotes
    it (``--severity "warning"``), so only a quote opening some OTHER flag's
    argument — the ``--title``/``--detail`` payloads — is treated as free text.
    """
    back = index - 1
    while back >= 0 and command[back].isspace():
        back -= 1
    end = back + 1
    while back >= 0 and not command[back].isspace():
        back -= 1
    token = command[back + 1 : end]
    if not token.startswith('--'):
        return False
    return token[2:].split('=', 1)[0] not in _VOCABULARIES


def _closing_quote(command: str, opener_index: int) -> int:
    """Return the index of the quote closing the one at ``opener_index``, or ``-1``.

    A backslash escapes the character after it only inside DOUBLE quotes, which is
    how bash reads them: an embedded ``\\"`` inside a double-quoted payload does not
    end that payload, while ``'path C:\\'`` is closed by the quote right after the
    backslash, because bash treats a backslash inside single quotes as a literal
    character. Honouring that asymmetry keeps the mask from running past a closed
    single-quoted argument and hiding the flags behind it.
    """
    quote = command[opener_index]
    index = opener_index + 1
    while index < len(command):
        if quote == '"' and command[index] == '\\':
            index += 2
            continue
        if command[index] == quote:
            return index
        index += 1
    return -1


def _mask_quoted_arguments(command: str) -> str:
    """Return ``command`` with quoted free-text arguments blanked, at unchanged length.

    A template's ``--title``/``--detail`` payload is free text and may name a
    flag in order to explain a defect, so grading inside it would report the
    explanation as a claim. Offsets are preserved (each masked character becomes
    a space) so a violation still points at the source line it came from.

    Only a quote that opens such a free-text argument is masked, so an
    apostrophe in prose (``doesn't``) can never swallow the flags that follow it,
    and an unbalanced quote is left visible from that point on — the direction
    that keeps a claim checkable rather than silently dropping it.
    """
    masked = list(command)
    index = 0
    while index < len(command):
        opener = command[index]
        if opener not in _QUOTE_CHARS or not _is_free_text_argument(command, index):
            index += 1
            continue
        closer = _closing_quote(command, index)
        if closer == -1:
            break
        for position in range(index, closer + 1):
            masked[position] = ' '
        index = closer + 1
    return ''.join(masked)


def _flag_value_matches(invocation: Invocation, flag: str) -> list[tuple[str, int, bool]]:
    """Return ``(value, offset)`` for every ``--{flag}`` inside one invocation.

    Both spellings argparse accepts are read: ``--flag value`` and ``--flag=value``.
    A QUOTED argument is taken whole — ``--severity "warning high"`` reaches the
    parser as one value, so it is graded as one value rather than as its first
    word, which would silently normalise to the valid ``warning``.
    """
    pattern = re.compile(rf'(?<![\w-])--{flag}(?:\s+|=)(?:"(?P<double>[^"]*)"|\'(?P<single>[^\']*)\'|(?P<bare>\S+))')
    masked = _mask_quoted_arguments(invocation.command)
    found: list[tuple[str, int, bool]] = []
    for match in pattern.finditer(masked):
        group = (
            'double'
            if match.group('double') is not None
            else ('single' if match.group('single') is not None else 'bare')
        )
        found.append((match.group(group), match.start(group), group != 'bare'))
    return found


def _flag_values(invocation: Invocation, flag: str) -> list[str]:
    """Return every value given to ``--{flag}`` inside one invocation."""
    return [value for value, _, _ in _flag_value_matches(invocation, flag)]


def _normalise(raw: str) -> str:
    """Strip the wrapping and terminating characters a documented value may carry."""
    return raw.strip().strip(_VALUE_EDGES)


def _candidates(raw: str, allowed: tuple[str, ...], quoted: bool = False) -> list[str]:
    """Return the values one documented flag value contributes to the check.

    A QUOTED value is LITERAL: the shell hands argparse exactly the characters
    between the quotes, so it is graded as one value — no trimming, no brace
    reading, no alternative splitting, and no discarding of an empty one.
    ``--severity " warning "`` therefore fails because the argument carries the
    spaces, and ``--severity ""`` fails because the argument is empty.

    An unquoted value is a literal, a braced or pipe-separated enumeration (each
    alternative is a claim), a bare single-token placeholder (no claim), or an
    ALL-CAPS slot name (no claim unless it case-folds to a member of ``allowed``,
    in which case it is a case-drift value and is graded).
    """
    if quoted:
        return [raw]
    normalised = _normalise(raw)
    if not normalised:
        return []
    match = _BRACED.match(normalised)
    if match is not None:
        normalised = match.group(1)
    alternatives = [part.strip() for part in normalised.replace('\\|', '|').split('|') if part.strip()]
    if len(alternatives) > 1:
        return alternatives
    if not alternatives:
        return []
    value = alternatives[0]
    if _BRACED.match(_normalise(raw)):
        return []
    if _META_TOKEN.match(value):
        return [value] if value.lower() in allowed else []
    return [value]


def _violations(invocations: list[Invocation]) -> tuple[list[str], dict[str, int]]:
    """Return ``(violations, values checked per flag)`` over ``invocations``."""
    violations: list[str] = []
    checked = dict.fromkeys(_VOCABULARIES, 0)
    for invocation in invocations:
        for flag, (allowed, vocabulary_name) in _VOCABULARIES.items():
            for raw, offset, quoted in _flag_value_matches(invocation, flag):
                candidates = _candidates(raw, allowed, quoted)
                checked[flag] += len(candidates)
                number = invocation.line_of_offset[offset]
                violations.extend(
                    f'{invocation.path}:{number}: documented --{flag} {value!r} is not in {vocabulary_name}'
                    for value in candidates
                    if value not in allowed
                )
    return violations, checked


def _documented_invocations() -> list[Invocation]:
    """Return every invocation the live marketplace documents carry."""
    invocations: list[Invocation] = []
    for path in sorted(_DOCUMENTED_ROOT.glob(_DOCUMENT_GLOB)):
        invocations.extend(documented_qgate_add_invocations(path.read_text(encoding='utf-8'), path))
    return invocations


def _documents_with_graded_values(invocations: list[Invocation]) -> set[Path]:
    """Return the documents whose invocation contributes at least one graded value.

    A document that only MENTIONS ``qgate add`` in prose carries no value, so
    counting it as reached would let a collapse of every command shape pass a
    document floor while grading almost nothing.
    """
    documents: set[Path] = set()
    for invocation in invocations:
        for flag, (allowed, _) in _VOCABULARIES.items():
            if any(_candidates(raw, allowed, quoted) for raw, _, quoted in _flag_value_matches(invocation, flag)):
                documents.add(invocation.path)
                break
    return documents


def test_the_documents_yield_a_non_empty_qgate_add_population():
    """The extractor resolves invocations from the live documents, not from nothing.

    Checked before any per-value assertion and separately from them, because a
    zero population makes every downstream assertion vacuously true. The
    document floor is the same argument one step weaker: an extractor that stops
    matching ONE document shape still leaves a non-zero population, over which
    every per-value assertion would pass.
    """
    invocations = _documented_invocations()
    documents = _documents_with_graded_values(invocations)

    assert invocations, (
        f'no documented `manage-findings qgate add` invocation resolved under {_DOCUMENTED_ROOT} — '
        'the extractor no longer matches the documents, so an off-vocabulary value would pass unseen'
    )
    assert len(documents) >= _MINIMUM_DOCUMENTS, (
        f'the scan resolved only {len(documents)} document(s) contributing a graded value — '
        f'below the floor of {_MINIMUM_DOCUMENTS}, which means the extractor stopped matching a whole '
        'document shape and the per-value assertions below now pass over a shrunken set'
    )


def test_every_documented_qgate_add_value_is_in_the_script_vocabulary():
    """Each documented ``--type``/``--severity``/``--source`` value is one the script accepts."""
    invocations = _documented_invocations()
    violations, checked = _violations(invocations)

    for flag in _VOCABULARIES:
        assert checked[flag] > 0, (
            f'{len(invocations)} documented invocation(s) yielded no checkable --{flag} value — '
            'the flag extractor no longer matches the documents'
        )
    assert not violations, (
        f'{len(violations)} documented value(s) are outside the script vocabulary '
        f'(checked {checked}):\n  ' + '\n  '.join(violations)
    )


def test_the_scan_root_is_the_marketplace_corpus():
    """The sweep clause names ``marketplace/``, not only the bundles under it."""
    assert _DOCUMENTED_ROOT == MARKETPLACE_ROOT.parent


def test_documents_with_graded_values_ignores_a_prose_mention():
    """A document that only names the invocation contributes no graded value."""
    prose = 'Use `manage-findings qgate add` for blocking findings.\n'
    command = 'manage-findings qgate add --plan-id p --phase 4-plan --type triage\n'
    invocations = documented_qgate_add_invocations(prose, Path('prose.md')) + documented_qgate_add_invocations(
        command, Path('command.md')
    )

    graded = _documents_with_graded_values(invocations)

    assert len(invocations) == 2
    assert graded == {Path('command.md')}


def test_the_multi_line_fence_form_is_extracted():
    """The form the reported drift shipped in — a call split by continuations — is read."""
    text = (
        '```bash\n'
        'python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings \\\n'
        '  qgate add --plan-id {plan_id} --phase 4-plan --source qgate \\\n'
        '  --type triage --severity warning \\\n'
        '  --title "t" --detail "d"\n'
        '```\n'
    )
    invocations = documented_qgate_add_invocations(text)

    assert len(invocations) == 1
    assert _flag_values(invocations[0], 'type') == ['triage']
    assert _flag_values(invocations[0], 'severity') == ['warning']


def test_a_violation_is_reported_at_the_line_that_carries_it():
    """The reported line is the offending token's own line, not the command's first."""
    text = 'run \\\n  manage-findings qgate add \\\n  --plan-id p --phase 4-plan \\\n  --type warning\n'

    violations, _ = _violations(documented_qgate_add_invocations(text))

    assert len(violations) == 1, violations
    assert violations[0].startswith('<text>:4:'), violations[0]


def test_an_off_vocabulary_type_is_reported():
    """The matched control: the checker rejects the value the reported drift shipped."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type warning\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['type'] == 1
    assert len(violations) == 1, violations
    assert "'warning'" in violations[0]


def test_an_off_vocabulary_severity_is_reported():
    """A severity is graded against ``FINDING_SEVERITIES``, not against the types."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type triage --severity high\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['severity'] == 1
    assert len(violations) == 1, violations
    assert "'high'" in violations[0]


def test_an_off_vocabulary_source_is_reported():
    """The source is graded too: the sweep corrected one, and a reintroduction would pass otherwise."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --source qgate-module-mapping --type triage\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['source'] == 1
    assert len(violations) == 1, violations
    assert "'qgate-module-mapping'" in violations[0]


def test_a_case_drifted_value_is_reported_not_read_as_a_slot_name():
    """``WARNING`` case-folds to a real severity, so it is a value written wrongly."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type triage --severity WARNING\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['severity'] == 1
    assert len(violations) == 1, violations
    assert "'WARNING'" in violations[0]


def test_an_enumeration_placeholder_is_checked_alternative_by_alternative():
    """``{error|warning|info}`` is three claims, and each one is graded."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type {bug|anti-pattern} --severity {error|warning|info}\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked == {'type': 2, 'severity': 3, 'source': 0}


def test_an_off_vocabulary_enumeration_member_is_reported():
    """The matched control for the enumeration read: one bad alternative is enough."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type triage --severity {error|loud}\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['severity'] == 2
    assert len(violations) == 1, violations
    assert "'loud'" in violations[0]


def test_a_markdown_escaped_enumeration_is_checked_the_same_way():
    """A table cell escapes its pipes (``error\\|warning``); the escape is not a value."""
    text = (
        '| `manage-findings` | `manage-findings qgate add --plan-id {id} --type {type} '
        '--severity error\\|warning\\|info` |\n'
    )

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked == {'type': 0, 'severity': 3, 'source': 0}


def test_a_quoted_argument_payload_is_not_graded():
    """A template's ``--detail`` may name a flag to explain a defect; that is not a claim."""
    detail = 'the script rejects --type warning, which is a severity'
    text = f'manage-findings qgate add --plan-id p --phase 4-plan --type triage --detail "{detail}"\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked['type'] == 1


def test_an_apostrophe_in_prose_does_not_swallow_the_flags_after_it():
    """Only a quoted ARGUMENT is masked, so a contraction in prose leaves the tail visible."""
    text = "manage-findings qgate add --plan-id p --phase 4-plan --detail doesn't --type warning\n"

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['type'] == 1
    assert len(violations) == 1, violations
    assert "'warning'" in violations[0]


def test_an_unbalanced_quote_leaves_the_tail_visible():
    """A payload that never closes cannot hide the claim behind it."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --title "unterminated --type warning\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['type'] == 1
    assert len(violations) == 1, violations
    assert "'warning'" in violations[0]


def test_an_escaped_quote_inside_a_payload_does_not_end_the_payload():
    """``\\"`` inside a double-quoted argument is part of the payload, not its close."""
    detail = 'the model writes \\"minimal\\": true --type warning'
    text = f'manage-findings qgate add --plan-id p --phase 4-plan --detail "{detail}" --type triage\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked['type'] == 1


def test_a_backslash_inside_single_quotes_is_a_literal_not_an_escape():
    """``'path C:\\'`` is closed by the quote after the backslash, so the tail stays visible."""
    text = "manage-findings qgate add --plan-id p --phase 4-plan --detail 'path C:\\' --type warning --title 't'\n"

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['type'] == 1
    assert len(violations) == 1, violations
    assert "'warning'" in violations[0]


def test_a_quoted_value_is_graded_whole_not_by_its_first_word():
    """``--severity "warning high"`` reaches argparse as one value, and that value is wrong."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type triage --severity "warning high"\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['severity'] == 1
    assert len(violations) == 1, violations
    assert "'warning high'" in violations[0]


def test_whitespace_inside_a_quoted_value_is_part_of_the_value():
    """The shell hands argparse the spaces too, so ``" warning "`` is not ``warning``."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type triage --severity " warning "\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['severity'] == 1
    assert len(violations) == 1, violations
    assert "' warning '" in violations[0]


def test_an_empty_quoted_value_is_an_argument_the_script_rejects():
    """``--severity ""`` is an explicit empty argument, not a placeholder."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type triage --severity ""\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['severity'] == 1
    assert len(violations) == 1, violations
    assert "''" in violations[0]


def test_an_equals_form_value_is_read_the_way_argparse_reads_it():
    """``--type=warning`` is the same claim as ``--type warning``."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type=warning\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert checked['type'] == 1
    assert len(violations) == 1, violations
    assert "'warning'" in violations[0]


def test_an_escaped_trailing_backslash_does_not_join_the_next_line():
    """A line ending in ``\\\\`` is finished, so the next line is not welded onto it."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type triage \\\\\n--severity high\n'
    invocations = documented_qgate_add_invocations(text)

    _, checked = _violations(invocations)

    assert len(invocations) == 1
    assert checked['type'] == 1
    assert checked['severity'] == 0


def test_a_backticked_or_comma_terminated_value_is_read_as_the_same_value():
    """Wrapping and punctuation do not change which value the document names."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type `triage`, --severity "warning"\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked['type'] == 1
    assert checked['severity'] == 1


def test_sentence_punctuation_and_emphasis_around_a_value_are_not_values():
    """``**triage**.`` and ``(warning);`` name triage and warning, not themselves."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type **triage**. --severity (warning);\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked['type'] == 1
    assert checked['severity'] == 1


def test_signature_meta_tokens_are_unchecked_not_reported():
    """``[--type TYPE]`` and ``[--severity S]`` name slots, not values."""
    text = 'manage-findings qgate add --plan-id P --phase PHASE [--type TYPE] [--severity S] --source SOURCE\n'
    invocations = documented_qgate_add_invocations(text)

    violations, checked = _violations(invocations)

    assert len(invocations) == 1
    assert violations == []
    assert checked['type'] == 0
    assert checked['severity'] == 0
    assert checked['source'] == 0


def test_a_bare_placeholder_is_unchecked_not_rejected():
    """A template names no value, so it adds no claim — and is not read as valid either."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type {type} --severity {severity}\n'
    invocations = documented_qgate_add_invocations(text)

    violations, checked = _violations(invocations)

    assert len(invocations) == 1
    assert violations == []
    assert checked['type'] == 0
    assert checked['severity'] == 0


def test_a_document_without_a_qgate_add_invocation_yields_nothing():
    """The matched negative control for the non-zero population assertion above."""
    assert documented_qgate_add_invocations('# Heading\n\nProse only.\n') == []
