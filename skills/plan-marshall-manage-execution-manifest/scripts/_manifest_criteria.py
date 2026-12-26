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
Compose reads it at init (before the freeze exists) and at the end of phase 4
(after it), so both moments are ordinary inputs rather than error cases: the init
run reports ``absent`` and the caller decides what that means.

A snapshot whose freeze refuses it — bytes that no longer match the recorded
digest, or a frozen file that is gone — is ``unreadable``, never a criteria set:
an edit that deletes a naming criterion must not become a silent prune. The file
is read ONCE, and the digest is compared against exactly those bytes before they
are parsed, so a replacement written between a digest read and a parse read cannot
slip through as "verified". A plan whose status record is gone reverts to the
legacy ``present`` state — and its ``execution_profile`` with it — so dropping the
record cannot make a pruned step reappear: it removes the posture that pruned it.

This module is pure reading: it never writes the snapshot and never judges a plan.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from _criteria_snapshot import SCHEMA, SNAPSHOT_FROZEN_KEY, integrity_record, snapshot_path

#: At least one criterion / Done-when clause was read.
CRITERIA_READABLE = 'readable'
#: No criteria text is available: no snapshot, or a snapshot carrying none.
CRITERIA_ABSENT = 'absent'
#: The criteria cannot be trusted: an unparseable snapshot, or a freeze state that
#: refuses the artifact (digest mismatch, or a frozen file that is gone).
CRITERIA_UNREADABLE = 'unreadable'
#: The caller consulted no criteria at all — the pure configuration projection.
#: Only meaningful for a pass that drops nothing (`full`) or for a preview, which
#: reports the projection and names this state rather than implying a read.
CRITERIA_NOT_APPLIED = 'not_applied'

#: One identity token: the characters a registered step id is made of. A
#: ``.`` (a ``….md`` path suffix) or any other punctuation is a boundary, so a
#: criterion that writes ``finalize-step-simplify.md`` still yields the identity
#: token, while ``x-finalize-step-simplify`` stays a different token and does not.
_IDENTITY_TOKEN_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9:_\-]*')
#: A run of two or more hyphens is a prose dash (``id--before push``), a token
#: boundary rather than a hyphen inside the identity.
_DASH_RUN_RE = re.compile(r'-{2,}')
#: Separator / punctuation runs that markdown emphasis and prose attach to a token.
_EDGE_SEPARATOR_RE = re.compile(r'^[_:.-]+|[_:.-]+$')


def _normalize_identity_token(token: str) -> str:
    """Return one token lower-cased and stripped of edge separator decoration.

    Markdown underscore emphasis (``_step_`` / ``__step__``), a trailing hyphen
    run (``step-`` / ``step--``), a trailing prose colon (``step:``) and an
    edge dot are punctuation around the identity, not part of it. Both the
    criterion's tokens and the candidate registered identities pass through this
    one normalisation so both sides of the comparison use the same spelling; a
    token made only of separators normalises to ``''`` and never matches.
    """
    return _EDGE_SEPARATOR_RE.sub('', token.lower())


def identity_tokens(text: str) -> frozenset[str]:
    """Return the lower-cased identity tokens of ``text``.

    Matching is by whole registered identity, never by a free-text guess: a
    criterion names a step when one of the step's own identity tokens appears in
    it as a token. Tokenising (rather than substring-testing) is what keeps
    ``x-finalize-step-simplify`` from naming ``finalize-step-simplify``.

    A double-hyphen dash is a prose boundary: the token is offered whole (so an
    identity that itself carries ``--`` still matches) and by its dash-split
    parts (so ``id--before push`` names ``id``); ``a--b`` still never names
    ``a-b``. A prose colon directly after an identity is punctuation, not part of
    the id; internal namespace colons stay untouched, because the strip is
    edge-only: ``plan-marshall:plan-retrospective`` stays one token.
    """
    tokens: set[str] = set()
    for token in _IDENTITY_TOKEN_RE.findall(text or ''):
        lowered = token.lower()
        for candidate in (lowered, *_DASH_RUN_RE.split(lowered)):
            normalized = _normalize_identity_token(candidate)
            if normalized:
                tokens.add(normalized)
    return frozenset(tokens)


def criterion_naming_step(criterion: str, identities: tuple[str, ...] | list[str]) -> str | None:
    """Return the identity in ``identities`` that ``criterion`` names, or ``None``.

    ``identities`` are the step's registered identities (its canonical step id
    plus the ``name`` its source doc declares). Case-insensitive exact-token
    match over the normalised forms of both sides; never a substring or
    word-overlap heuristic. Returns the registered identity as supplied.
    """
    tokens = identity_tokens(criterion)
    if not tokens:
        return None
    for identity in identities:
        normalized = _normalize_identity_token(identity) if isinstance(identity, str) and identity else ''
        if normalized and normalized in tokens:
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
    :data:`CRITERIA_UNREADABLE` when the artifact exists but must not be trusted —
    it does not parse as the current schema (a depth-related ``RecursionError``
    included), its bytes do not match the recorded digest, or a frozen file has
    gone. The last two are DISTINCT facts and neither is an empty criteria set: a
    caller that treats them as "names nothing" would prune a step it cannot show to
    be unnamed.
    """
    path = snapshot_path(plan_id)
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        # A frozen snapshot that is gone is a refused freeze; no freeze and no file
        # is the legacy absence, which is a different fact.
        frozen = integrity_record(plan_id).get(SNAPSHOT_FROZEN_KEY)
        return [], CRITERIA_UNREADABLE if frozen else CRITERIA_ABSENT
    except OSError:
        return [], CRITERIA_UNREADABLE
    try:
        parsed = json.loads(data.decode('utf-8'))
    except (ValueError, RecursionError):
        # A deeply nested document exhausts the parser's recursion before it raises
        # the usual ValueError; it is a parse failure like any other and must fail
        # closed here rather than escape compose.
        return [], CRITERIA_UNREADABLE
    integrity = integrity_record(plan_id)
    recorded = integrity.get('snapshot_digest')
    frozen = bool(integrity.get(SNAPSHOT_FROZEN_KEY))
    if frozen and (not isinstance(recorded, str) or hashlib.sha256(data).hexdigest() != recorded):
        # A freeze with no digest string is not a binding: the record says the
        # snapshot is frozen but nothing can verify it, so the artifact is refused
        # rather than trusted as readable — the same answer snapshot_state gives it.
        # Otherwise the digest is checked against the bytes PARSED, not a second
        # read of the same path.
        return [], CRITERIA_UNREADABLE
    if not isinstance(parsed, dict) or parsed.get('schema') != SCHEMA:
        return [], CRITERIA_UNREADABLE
    criteria = _snapshot_criteria_text(parsed)
    if not criteria:
        return [], CRITERIA_ABSENT
    return criteria, CRITERIA_READABLE
