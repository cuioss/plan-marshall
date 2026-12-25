#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The recorded review round, and the shape its writer and its reader share.

``review_support validate`` answers for one round of a finalize review and records
that answer in the plan's status record: the review kind, the head it graded,
``may_close`` and the digest of the file it graded. The record sits inside the
``criteria_integrity`` block, one key per kind, because that block is the part of
the status document a generic metadata write is refused on and every status writer
carries forward whole. A later round of the same kind replaces its record.
"""

from __future__ import annotations

from typing import Any

#: The value recorded for a head or a digest that could not be read. It equals no
#: commit id, so a round recorded with it matches no claimed head.
ROUND_VALUE_UNKNOWN = 'unknown'

#: The key each review kind's round is recorded under, inside the integrity block.
REVIEW_ROUND_KEYS = {
    'functional': 'review_round_functional',
    'code': 'review_round_code',
}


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
