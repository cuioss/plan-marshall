#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
merge-authorization command handlers for manage-status.

Binds every merge-gate authorization to the HEAD it was granted against, and
refuses it once that HEAD moves. The record lives in
``status.metadata.merge_authorizations``, keyed by authorization ``kind``, beside
the ``phase_steps`` map the same skill already owns. It is deliberately NOT a
``phase_steps`` entry: those keys are the finalize step roster and feed the
``phase_steps_complete`` handshake, so a synthetic authorization step would
pollute both — and the host step ``default:branch-cleanup`` correctly declares no
``head_dependent`` fact, because it records an action performed rather than a
HEAD-dependent verdict.

``grant`` writes ``merge_authorizations[kind] = {head, gap_class, granted_over,
reason, granted_at}``. A re-grant at a new HEAD OVERWRITES the record — that
overwrite IS the sanctioned re-seek, so there is no separate revoke verb.
``granted_over`` records WHAT the authorization was granted over as free prose
(the barrier renders it from its own verdict: the pending count and the
``unproven_bots`` list), so a later reader can re-evaluate the ruling against a
later delta. ``gap_class`` is the machine token for the SAME question — which
gate's gap the ruling covers — and it is what routing reads, because prose is not
comparable.

HEAD-binding alone is NOT sufficient, and this module deliberately reports two
different facts rather than one. Several authorization kinds are granted at sites
that run BEFORE the pre-merge review barrier, at the SAME HEAD, over a DIFFERENT
gap — ``pre-merge-consent`` most of all, which the Pre-Merge Confirmation Gate
grants on every interactive "Yes, merge" moments before the barrier fires. A
consumer routing on HEAD-validity alone would therefore find a valid record on
every ordinary merge and skip its own disposition universally, which is the same
fail-open shape the HEAD binding exists to remove. Hence:

- ``valid``/``lapsed`` — is this record still bound to the tree in hand;
- ``admissible`` — is it ``valid`` AND was it granted over the gap class the
  CALLER is reporting (``record.gap_class == --gap-class``).

``check`` takes NO ``--kind`` flag. The caller's question is "is there an
admissible authorization for the gap I am reporting", so the verb returns EVERY
record with both verdicts plus the aggregate lists — ``authorized_kinds``,
``lapsed_kinds``, ``admissible_kinds``, ``inadmissible_kinds``, ``any_authorized``
and ``any_admissible``. Admissibility narrows the ROUTING without narrowing the
REPORT: a valid-but-wrong-gap record still appears in ``authorized_kinds`` and in
``inadmissible_kinds``, and a lapsed sibling still appears in ``lapsed_kinds``, so
no filter can hide one. An empty store returns both aggregates false with empty
lists — fail-closed, and ``absent`` is never collapsed into ``valid``. A record
carrying no ``gap_class`` at all is never admissible for any class. A single-kind
filter is refused by construction: it would let one valid authorization mask a
lapsed sibling.

Both verbs exit 0 on either verdict — the verdict travels in the TOON per the
output contract. A non-zero exit is reserved for a genuine crash.
"""

import argparse
from typing import Any

from _status_core import require_status, write_status
from file_ops import now_utc_iso

VERDICT_VALID = 'valid'
VERDICT_LAPSED = 'lapsed'

#: Distinct header marking an unattended-order consent prompt, visually
#: separate from a blocking-question prompt.
UNATTENDED_CONSENT_HEADER = 'Merge Authorization — Unattended Order'


def format_unattended_consent_prompt(
    kind: str,
    head: str,
    gap_class: str,
    granted_over: str,
) -> str:
    """Render the unattended-order consent prompt text.

    The returned text carries a distinct header and a machine prefix naming
    the gap class and HEAD it authorizes, so it cannot be mistaken for a
    blocking question. Pure rendering: grant/check verdicts and gap-class
    routing are unchanged.
    """
    prefix = f'[UNATTENDED-CONSENT gap-class={gap_class} head={head} kind={kind}]'
    lines = [
        UNATTENDED_CONSENT_HEADER,
        prefix,
        f'Authorizing {kind} over {gap_class} at {head}.',
        f'Granted over: {granted_over}',
    ]
    return '\n'.join(lines)


#: The ONLY option labels a ``barrier-ask-override`` may be granted from. The barrier's
#: prompt offers exactly these two remedies, so a label outside the set names an option
#: the operator was never shown — the PLAN-LB-47 defect, where free text became a grant.
BARRIER_OVERRIDE_LABELS: tuple[str, ...] = (
    'Merge anyway (record reason)',
    'Accept the coverage gap (record reason)',
)


def normalize_option(text: str) -> str:
    """Normalize an operator answer / option label for equality comparison.

    Public, because more than one operator-answer surface compares a selected
    option label with the label it was offered: one normalization rule means a
    pair that proves a selection for the merge-authorization grant proves the same
    selection for the build-verdict override.
    """
    return ' '.join(text.split()).strip().strip('"“”').casefold()


def _parse_finding_id_list(raw: Any) -> list[str]:
    """Parse a comma-separated finding-id list, preserving first-seen order.

    An empty or absent value is the answered absence (no ids), never an error: the
    grant command's flag is optional and an omitted list means the grant covers no
    foreign finding. A repeated id collapses so a caller's duplicate cannot inflate
    the covered set.
    """
    if raw is None:
        return []
    if isinstance(raw, (list, tuple)):
        parts = [str(part) for part in raw]
    else:
        parts = str(raw).split(',')
    ids: list[str] = []
    for part in parts:
        value = part.strip()
        if value and value not in ids:
            ids.append(value)
    return ids


def cmd_merge_authorization_grant(args: argparse.Namespace) -> dict | None:
    """Persist a HEAD-bound merge authorization into status.metadata."""
    status = require_status(args)
    if status is None:
        return None

    kind = args.kind
    head = args.head
    gap_class = args.gap_class
    if not kind or not head or not gap_class:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_argument',
            'message': '--kind, --head and --gap-class are required and must be non-empty',
        }

    # An authorization exists only for the option the operator SELECTED. A free-text
    # reply ("try now", "wait another round", "continue with merge") is never that
    # selection: PLAN-LB-47 minted ``barrier-ask-override`` from "try now", with a
    # reason the operator never gave. When the call site states what the operator
    # answered, the answer must BE the override option's label, compared after
    # whitespace/case normalisation (the label is prose, not a token).
    answer = getattr(args, 'operator_answer', None)
    label = getattr(args, 'override_label', None)
    if kind == 'barrier-ask-override' and answer is None and label is None:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'operator_answer_required',
            'message': (
                '--kind barrier-ask-override requires --operator-answer and --override-label: '
                'this authorization exists only for the override option the operator selected, '
                'and a grant minted without one is the PLAN-LB-47 defect (free text treated as '
                'a selection).'
            ),
        }
    if answer is not None or label is not None:
        if not answer or not label:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'operator_answer_incomplete',
                'message': (
                    '--operator-answer and --override-label are both required when either is '
                    'supplied: an answer with no option to compare it against proves nothing'
                ),
            }
        normalized_answer = normalize_option(answer)
        normalized_label = normalize_option(label)
        allowed = {normalize_option(option) for option in BARRIER_OVERRIDE_LABELS}
        if not normalized_answer or not normalized_label or normalized_answer not in allowed:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'operator_answer_not_the_override_option',
                'operator_answer': answer,
                'override_label': label,
                'accepted_options': list(BARRIER_OVERRIDE_LABELS),
                'message': (
                    f'The recorded answer ({answer!r}) is not one of the override options the '
                    f'barrier offers ({", ".join(BARRIER_OVERRIDE_LABELS)}). A merge authorization '
                    'exists only for an option the operator was shown; free text — including text '
                    'that normalises to nothing — is never a grant.'
                ),
            }
        if normalized_answer != normalized_label:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'operator_answer_not_the_override_option',
                'operator_answer': answer,
                'override_label': label,
                'message': (
                    f'The recorded answer ({answer!r}) is not the override option ({label!r}). '
                    'A merge authorization exists only for the option the operator selected; '
                    'free text — including text that normalises to nothing — is never a grant.'
                ),
            }

    metadata: dict[str, Any] = status.setdefault('metadata', {})
    authorizations = metadata.get('merge_authorizations')
    if not isinstance(authorizations, dict):
        authorizations = {}
        metadata['merge_authorizations'] = authorizations

    previous = authorizations.get(kind)
    previous_head = previous.get('head') if isinstance(previous, dict) else None

    record: dict[str, Any] = {
        'head': head,
        'gap_class': gap_class,
        'granted_over': args.granted_over,
        'reason': args.reason,
        'granted_at': now_utc_iso(),
    }
    covered_finding_ids = _parse_finding_id_list(getattr(args, 'covered_finding_ids', None))
    if covered_finding_ids:
        record['covered_finding_ids'] = covered_finding_ids
    if answer is not None and label is not None:
        record['operator_answer'] = answer
        record['override_label'] = label
    authorizations[kind] = record
    write_status(args.plan_id, status)

    result: dict[str, Any] = {
        'status': 'success',
        'plan_id': args.plan_id,
        'kind': kind,
        'head': head,
        'gap_class': gap_class,
        'granted_over': record['granted_over'],
        'reason': record['reason'],
        'granted_at': record['granted_at'],
    }
    if covered_finding_ids:
        result['covered_finding_ids'] = list(covered_finding_ids)
    if previous_head is not None:
        result['previous_head'] = previous_head
    return result


def cmd_merge_authorization_check(args: argparse.Namespace) -> dict | None:
    """Return each record's HEAD verdict and its admissibility for the caller's gap."""
    status = require_status(args)
    if status is None:
        return None

    head = args.head
    gap_class = args.gap_class
    if not head or not gap_class:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_argument',
            'message': '--head and --gap-class are required and must be non-empty',
        }

    metadata = status.get('metadata') or {}
    stored = metadata.get('merge_authorizations')
    authorizations: dict[str, Any] = stored if isinstance(stored, dict) else {}
    required_finding_ids = _parse_finding_id_list(getattr(args, 'require_covered_finding_ids', None))

    authorized_kinds: list[str] = []
    lapsed_kinds: list[str] = []
    admissible_kinds: list[str] = []
    inadmissible_kinds: list[str] = []
    uncovered_finding_ids: list[str] = []
    records: list[dict[str, Any]] = []
    for kind in sorted(authorizations):
        # Fail-closed: only a well-formed record whose head equals the supplied
        # HEAD is `valid`. Every other shape — a malformed entry (normalized to
        # an empty record here, so every field reads as absent), a record from a
        # superseded HEAD — resolves to `lapsed`. There is no catch-all branch
        # admitting to the authorized set.
        stored_entry = authorizations[kind]
        entry: dict[str, Any] = stored_entry if isinstance(stored_entry, dict) else {}
        granted_head = entry.get('head')
        granted_class = entry.get('gap_class')
        verdict = VERDICT_VALID if granted_head == head else VERDICT_LAPSED
        # Admissibility narrows the ROUTING, never the REPORT. A `valid` record
        # granted over a DIFFERENT gap stays in `authorized_kinds` (it really is
        # bound to this tree) and is additionally reported as inadmissible, so a
        # caller can name it when explaining the refusal. A record carrying no
        # `gap_class` matches no class — fail-closed, never a wildcard.
        admissible = verdict == VERDICT_VALID and bool(granted_class) and granted_class == gap_class
        # The grant names the foreign finding ids it covers. A caller that reports
        # the unanswered foreign set requires EVERY one of them to be covered: a
        # grant made over some other gap's ids does not admit a merge over a set
        # the operator never saw. An empty required set leaves the old reading.
        covered = _parse_finding_id_list(entry.get('covered_finding_ids'))
        missing = [finding_id for finding_id in required_finding_ids if finding_id not in covered]
        if admissible and missing:
            admissible = False
            uncovered_finding_ids.extend(
                finding_id for finding_id in missing if finding_id not in uncovered_finding_ids
            )
        if verdict == VERDICT_VALID:
            authorized_kinds.append(kind)
            (admissible_kinds if admissible else inadmissible_kinds).append(kind)
        else:
            lapsed_kinds.append(kind)
        records.append(
            {
                'kind': kind,
                'head': granted_head,
                'verdict': verdict,
                'gap_class': granted_class,
                'admissible': admissible,
                'granted_over': entry.get('granted_over'),
                'reason': entry.get('reason'),
                'granted_at': entry.get('granted_at'),
                'covered_finding_ids': covered,
                'uncovered_finding_ids': missing,
            }
        )

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'head': head,
        'gap_class': gap_class,
        'required_finding_ids': required_finding_ids,
        'any_authorized': bool(authorized_kinds),
        'any_admissible': bool(admissible_kinds),
        'authorized_kinds': authorized_kinds,
        'lapsed_kinds': lapsed_kinds,
        'admissible_kinds': admissible_kinds,
        'inadmissible_kinds': inadmissible_kinds,
        'uncovered_finding_ids': uncovered_finding_ids,
        'records': records,
    }
