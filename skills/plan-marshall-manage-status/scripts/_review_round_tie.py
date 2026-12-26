#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The recorded review round, and the tie that makes a review step's ``done`` rest on it.

``review_support validate`` answers for one round of a finalize review and records
that answer in the plan's status record: the review kind, the head it graded,
``may_close`` and the digest of the file it graded. The record sits inside the
``criteria_integrity`` block, one key per kind, because that block is the part of
the status document a generic metadata write is refused on and every status writer
carries forward whole. A later round of the same kind replaces its record.

:func:`review_round_refusal` is the reader. ``mark-step-done --outcome done`` on a
finalize review step claims that the review closed at ``--head-at-completion``, so
the claim is refused unless the recorded round of that kind may close AND graded
that very head. An absent record and an unreadable one are refusals of their own:
neither is ever read as a round.

One route rests on no closing round: ``loop-back close``, the operator ending the
review on findings they accept. It is recognised by its route, not by what it
says (:func:`is_operator_close`), so no ``mark-step-done`` command line reaches the
exemption.
"""

from __future__ import annotations

import argparse
from typing import Any

from _criteria_snapshot import INTEGRITY_KEY

#: The value recorded for a head or a digest that could not be read. It equals no
#: commit id, so a round recorded with it matches no claimed head.
ROUND_VALUE_UNKNOWN = 'unknown'

#: How a refusal names a head that is not there: no head claimed, or no round recorded.
_NO_HEAD = 'none'

#: The key each review kind's round is recorded under, inside the integrity block.
REVIEW_ROUND_KEYS = {
    'functional': 'review_round_functional',
    'code': 'review_round_code',
}

#: The phase whose review steps are tied to their recorded round.
_REVIEW_PHASE = '6-finalize'

#: The review steps, by canonical step key, and the kind each one runs.
_REVIEW_STEP_KINDS = {
    'functional-review': 'functional',
    'code-review': 'code',
}

#: The facts ``loop-back close`` records on the step it closes.
_OPERATOR_CLOSE_FACTS = {'may_close': 'operator_override', 'acceptance': 'operator_override'}


def review_round_record(kind: str, head: str | None, may_close: bool, digest: str | None) -> dict[str, Any]:
    """Build the record of one round.

    Args:
        kind: The review kind, a key of :data:`REVIEW_ROUND_KEYS`.
        head: The full commit id the round graded, or ``None`` when it could not be resolved.
        may_close: Whether the round may close its review.
        digest: The digest of the graded file, or ``None`` when it could not be read.

    Returns:
        The record, with an unreadable head or digest stated as ``unknown``.
    """
    return {
        'kind': kind,
        'head': head or ROUND_VALUE_UNKNOWN,
        'may_close': may_close,
        'digest': digest or ROUND_VALUE_UNKNOWN,
    }


def is_operator_close(args: argparse.Namespace, facts: dict[str, str] | None) -> bool:
    """Whether this completion comes from ``loop-back close`` rather than a command line.

    Both halves are required. The facts say what the call claims to be, and anyone
    can type them as ``--fact``. The route decides: the CLI parser binds its handler
    as ``func`` on every namespace it produces, and no flag removes that binding,
    while ``loop-back close`` hands the writer a namespace of its own without one.

    Args:
        args: The namespace ``mark-step-done`` was called with.
        facts: The parsed ``--fact`` pairs of that call.
    """
    if hasattr(args, 'func'):
        return False
    recorded = facts or {}
    return all(recorded.get(key) == value for key, value in _OPERATOR_CLOSE_FACTS.items())


def _read_round(status: dict[str, Any], kind: str) -> tuple[dict[str, Any] | None, str | None]:
    """Return ``(round, problem)`` for ``kind``: ``(None, None)`` means none is recorded.

    A ``problem`` names why a record that IS there cannot be read, so the caller
    can tell "no round ran" from "a round's record says nothing usable".
    """
    metadata = status.get('metadata')
    if metadata is None:
        return None, None
    if not isinstance(metadata, dict):
        return None, 'the status metadata is not an object'
    block = metadata.get(INTEGRITY_KEY)
    if block is None:
        return None, None
    if not isinstance(block, dict):
        return None, f'{INTEGRITY_KEY} is not an object'
    key = REVIEW_ROUND_KEYS[kind]
    if key not in block:
        return None, None
    record = block[key]
    if not isinstance(record, dict):
        return None, f'{key} is not an object'
    if record.get('kind') != kind:
        return None, f'{key} records kind {record.get("kind")!r}'
    head = record.get('head')
    if not isinstance(head, str) or not head.strip():
        return None, f'{key} names no head'
    if not isinstance(record.get('may_close'), bool):
        return None, f'{key} carries no readable may_close'
    return record, None


def review_round_refusal(
    status: dict[str, Any],
    plan_id: str,
    phase: str,
    step: str,
    claimed_head: str | None,
) -> dict[str, Any] | None:
    """Refuse a review step's ``done`` that rests on no closing round at the claimed head.

    Args:
        status: The plan's status document.
        plan_id: The plan identifier, echoed on a refusal.
        phase: The phase the step is recorded under.
        step: The canonicalized step key.
        claimed_head: The full commit id the completion claims, or ``None``.

    Returns:
        The error payload, naming the claimed and the recorded head, or ``None``
        when the step is no finalize review step or its round admits the claim.
    """
    kind = _REVIEW_STEP_KINDS.get(step) if phase == _REVIEW_PHASE else None
    if kind is None:
        return None
    claimed = claimed_head or _NO_HEAD
    record, problem = _read_round(status, kind)
    if problem is not None:
        code, recorded = 'review_round_unreadable', ROUND_VALUE_UNKNOWN
        reason = f'the recorded {kind} review round cannot be read ({problem}), so no round was observed'
    elif record is None:
        code, recorded = 'review_round_absent', _NO_HEAD
        reason = f'no {kind} review round is recorded'
    else:
        recorded = record['head']
        if recorded != claimed:
            code = 'review_round_other_head'
            reason = f'the recorded {kind} review round graded another head'
        elif not record['may_close']:
            code = 'review_round_not_closing'
            reason = f'the recorded {kind} review round at this head may not close the review'
        else:
            return None
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': code,
        'phase': phase,
        'step': step,
        'claimed_head': claimed,
        'recorded_head': recorded,
        'message': (
            f'Step {step!r} cannot be recorded done: {reason} (claimed head {claimed}, '
            f'recorded head {recorded}). Nothing was written, and --force does not waive '
            'this. Run the review at the claimed head: the next review round records '
            'itself when `review_support validate` answers, and a closing one admits '
            'this call. The operator ends a review without one through `loop-back close`.'
        ),
    }
