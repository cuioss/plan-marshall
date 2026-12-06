#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The plan's declared criteria text, as the required-step immunity reads it.

The execution-profile lane resolution drops a `phase_6` step when the operator's
posture sits below the element's effective tier. A step the plan's own success
criteria or Done-when text requires must not be dropped by that cutoff — the drop
is a broad-brush projection, not a statement about a gate the plan needs. This
module is the ONE reader the composer uses to reach that criteria text.

The source is the frozen criteria snapshot the outline phase writes at outline
approval (``work/criteria-snapshot.json``, through the outline skill's
``snapshot-criteria`` verb): the request's Done-when text, every outline
deliverable's success criteria, and every spec deliverable's own Done-when clause.
Compose runs after outline approval, so the snapshot is present in the ordinary
flow. Where it is not — a plan that predates the freeze, or a flow that has not
frozen it yet — the reader reports that state instead of an empty criterion set,
because "no criteria readable" and "criteria that name nothing" are different
facts and only one of them may let a step be pruned.

This module is pure reading: it never writes the snapshot and never judges a plan.
"""

from __future__ import annotations

import re
from typing import Any

from _criteria_snapshot import read_snapshot, snapshot_path

#: At least one criterion / Done-when clause was read.
CRITERIA_READABLE = 'readable'
#: No criteria text is available: no snapshot, or a snapshot carrying none.
CRITERIA_ABSENT = 'absent'
#: A snapshot file exists but cannot be read as the current schema.
CRITERIA_UNREADABLE = 'unreadable'

#: One identity token: the characters a registered step id is made of. A
#: ``.`` (a ``….md`` path suffix) or any other punctuation is a boundary, so a
#: criterion that writes ``finalize-step-simplify.md`` still yields the identity
#: token, while ``x-finalize-step-simplify`` stays a different token and does not.
_IDENTITY_TOKEN_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9:_\-]*')


def identity_tokens(text: str) -> frozenset[str]:
    """Return the lower-cased identity tokens of ``text``.

    Matching is by whole registered identity, never by a free-text guess: a
    criterion names a step when one of the step's own identity tokens appears in
    it as a token. Tokenising (rather than substring-testing) is what keeps
    ``x-finalize-step-simplify`` from naming ``finalize-step-simplify``.
    """
    return frozenset(token.lower() for token in _IDENTITY_TOKEN_RE.findall(text or ''))


def criterion_naming_step(criterion: str, identities: tuple[str, ...] | list[str]) -> str | None:
    """Return the identity in ``identities`` that ``criterion`` names, or ``None``.

    ``identities`` are the step's registered identities (its canonical step id
    plus the ``name`` its source doc declares). Case-insensitive exact-token
    match; never a substring or word-overlap heuristic.
    """
    tokens = identity_tokens(criterion)
    if not tokens:
        return None
    for identity in identities:
        if identity and identity.lower() in tokens:
            return identity
    return None


def _snapshot_criteria_text(snapshot: dict[str, Any]) -> list[str]:
    """Every criteria / Done-when line the snapshot froze, in freeze order."""
    text: list[str] = []
    deliverables = snapshot.get('deliverables')
    for deliverable in deliverables if isinstance(deliverables, list) else []:
        if not isinstance(deliverable, dict):
            continue
        criteria = deliverable.get('criteria')
        for criterion in criteria if isinstance(criteria, list) else []:
            if isinstance(criterion, str) and criterion.strip():
                text.append(criterion)
    request = snapshot.get('request')
    done_when = request.get('done_when') if isinstance(request, dict) else None
    for clause in done_when if isinstance(done_when, list) else []:
        if isinstance(clause, str) and clause.strip():
            text.append(clause)
    spec = snapshot.get('spec')
    spec_rows = spec.get('deliverables') if isinstance(spec, dict) else None
    for row in spec_rows if isinstance(spec_rows, list) else []:
        if isinstance(row, dict) and isinstance(row.get('done_when'), str) and row['done_when'].strip():
            text.append(row['done_when'])
    return text


def plan_criteria(plan_id: str) -> tuple[list[str], str]:
    """Return ``(criteria lines, state)`` for the plan's frozen criteria.

    ``state`` is :data:`CRITERIA_READABLE` when at least one criterion was read,
    :data:`CRITERIA_ABSENT` when there is no snapshot or it froze no criteria, and
    :data:`CRITERIA_UNREADABLE` when a snapshot file exists but does not parse as
    the current schema. The last two are DISTINCT facts and neither is an empty
    criteria set: a caller that treats them as "names nothing" would prune a step
    it cannot show to be unnamed.
    """
    try:
        snapshot = read_snapshot(plan_id)
        present = snapshot_path(plan_id).is_file()
    except OSError:
        return [], CRITERIA_UNREADABLE
    if snapshot is None:
        return [], CRITERIA_UNREADABLE if present else CRITERIA_ABSENT
    criteria = _snapshot_criteria_text(snapshot)
    if not criteria:
        return [], CRITERIA_ABSENT
    return criteria, CRITERIA_READABLE
