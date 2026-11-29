#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Every documented ``manage-findings qgate add`` call names in-vocabulary values.

A documented command is a promise: a reader copies it and runs it. ``qgate add``
declares ``--type`` with ``choices=FINDING_TYPES`` and ``--severity`` with
``choices=SEVERITIES`` (an alias of ``FINDING_SEVERITIES``), so a documented call
naming a value outside those tuples is rejected by argparse with a usage error —
and the reader is sent to debug a command the document told them to run.

The population is derived from the documents: every ``*.md`` under
``marketplace/bundles`` that carries a ``manage-findings qgate add`` invocation is
scanned, with shell continuations joined first so the multi-line fence form — the
form most of these calls use — is read as the one command it is. The vocabularies
are IMPORTED from ``constants`` rather than restated here, so a vocabulary change
updates the guard with no edit.

The population is asserted non-zero BEFORE any per-value assertion. A reworded
fence the extractor no longer matches finds nothing, and "no violation" over an
empty set is indistinguishable from a clean pass — which is how this drift
family survives.

Two shapes are NOT claims. A bare single-token placeholder (``{severity}``,
``{type}``) is a TEMPLATE whose value the surrounding prose defines, and an
ALL-CAPS meta-token in a bracketed signature (``[--type TYPE]``,
``[--severity S]``) names the flag's slot rather than a value; neither can be
graded, so both are counted as unchecked rather than assumed valid. A braced or
pipe-separated enumeration (``{error|warning|info}``, ``error\\|warning\\|info``)
IS a set of claims and is checked alternative by alternative.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from constants import FINDING_SEVERITIES, FINDING_TYPES

from conftest import MARKETPLACE_ROOT

#: Where the documented calls live, relative to :data:`MARKETPLACE_ROOT`.
_DOCUMENT_GLOB = '**/*.md'

#: A mirror of the script's own flag declarations, so the vocabulary name in a
#: failure message is the name the reader will find in ``constants``.
_VOCABULARIES = {
    'type': (FINDING_TYPES, 'FINDING_TYPES'),
    'severity': (FINDING_SEVERITIES, 'FINDING_SEVERITIES'),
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
        while segments[-1][1].rstrip().endswith('\\') and index + 1 < len(lines):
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


def _flag_value_matches(invocation: Invocation, flag: str) -> list[re.Match[str]]:
    """Return the value matches for ``--{flag}`` inside one invocation."""
    pattern = re.compile(rf'(?<![\w-])--{flag}\s+([^\s\]`]+)')
    return list(pattern.finditer(invocation.command))


def _flag_values(invocation: Invocation, flag: str) -> list[str]:
    """Return every value given to ``--{flag}`` inside one invocation."""
    return [match.group(1) for match in _flag_value_matches(invocation, flag)]


def _candidates(raw: str) -> list[str]:
    """Return the values one documented flag value contributes to the check.

    A literal is its own candidate; a braced or pipe-separated enumeration
    contributes each alternative; a bare single-token placeholder and an
    ALL-CAPS meta-token contribute nothing, because neither names a value the
    document claims the script accepts.
    """
    token = raw.strip().rstrip(']').strip()
    match = _BRACED.match(token)
    if match is not None:
        token = match.group(1)
    alternatives = [part.strip() for part in token.replace('\\|', '|').split('|') if part.strip()]
    if len(alternatives) > 1:
        return alternatives
    if not alternatives or _BRACED.match(raw.strip()) or _META_TOKEN.match(alternatives[0]):
        return []
    return alternatives


def _violations(invocations: list[Invocation]) -> tuple[list[str], dict[str, int]]:
    """Return ``(violations, values checked per flag)`` over ``invocations``."""
    violations: list[str] = []
    checked = dict.fromkeys(_VOCABULARIES, 0)
    for invocation in invocations:
        for flag, (allowed, vocabulary_name) in _VOCABULARIES.items():
            for match in _flag_value_matches(invocation, flag):
                candidates = _candidates(match.group(1))
                checked[flag] += len(candidates)
                number = invocation.line_of_offset[match.start(1)]
                violations.extend(
                    f'{invocation.path}:{number}: documented --{flag} {value!r} is not in {vocabulary_name}'
                    for value in candidates
                    if value not in allowed
                )
    return violations, checked


def _documented_invocations() -> list[Invocation]:
    """Return every invocation the live marketplace documents carry."""
    invocations: list[Invocation] = []
    for path in sorted(MARKETPLACE_ROOT.glob(_DOCUMENT_GLOB)):
        invocations.extend(documented_qgate_add_invocations(path.read_text(encoding='utf-8'), path))
    return invocations


def test_the_documents_yield_a_non_empty_qgate_add_population():
    """The extractor resolves invocations from the live documents, not from nothing.

    Checked before any per-value assertion and separately from them, because a
    zero population makes every downstream assertion vacuously true.
    """
    invocations = _documented_invocations()

    assert invocations, (
        f'no documented `manage-findings qgate add` invocation resolved under {MARKETPLACE_ROOT} — '
        'the extractor no longer matches the documents, so an off-vocabulary value would pass unseen'
    )


def test_every_documented_qgate_add_value_is_in_the_script_vocabulary():
    """Each documented ``--type`` and ``--severity`` value is one the script accepts."""
    invocations = _documented_invocations()
    violations, checked = _violations(invocations)

    assert checked['type'] > 0, (
        f'{len(invocations)} documented invocation(s) yielded no checkable --type value — '
        'the flag extractor no longer matches the documents'
    )
    assert checked['severity'] > 0, (
        f'{len(invocations)} documented invocation(s) yielded no checkable --severity value — '
        'the flag extractor no longer matches the documents'
    )
    assert not violations, (
        f'{len(violations)} documented value(s) are outside the script vocabulary '
        f'(checked {checked["type"]} --type and {checked["severity"]} --severity value(s)):\n  '
        + '\n  '.join(violations)
    )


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


def test_an_enumeration_placeholder_is_checked_alternative_by_alternative():
    """``{error|warning|info}`` is three claims, and each one is graded."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type {bug|anti-pattern} --severity {error|warning|info}\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked == {'type': 2, 'severity': 3}


def test_a_markdown_escaped_enumeration_is_checked_the_same_way():
    """A table cell escapes its pipes (``error\\|warning``); the escape is not a value."""
    text = (
        '| `manage-findings` | `manage-findings qgate add --plan-id {id} --type {type} '
        '--severity error\\|warning\\|info` |\n'
    )

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked == {'type': 0, 'severity': 3}


def test_signature_meta_tokens_are_unchecked_not_reported():
    """``[--type TYPE]`` and ``[--severity S]`` name slots, not values."""
    text = 'manage-findings qgate add --plan-id P --phase PHASE [--type TYPE] [--severity S]\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked == {'type': 0, 'severity': 0}


def test_a_bare_placeholder_is_unchecked_not_rejected():
    """A template names no value, so it adds no claim — and is not read as valid either."""
    text = 'manage-findings qgate add --plan-id p --phase 4-plan --type {type} --severity {severity}\n'

    violations, checked = _violations(documented_qgate_add_invocations(text))

    assert violations == []
    assert checked == {'type': 0, 'severity': 0}


def test_a_document_without_a_qgate_add_invocation_yields_nothing():
    """The matched negative control for the non-zero population assertion above."""
    assert documented_qgate_add_invocations('# Heading\n\nProse only.\n') == []
