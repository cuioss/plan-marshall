#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Finding, Q-Gate, and assessment storage for plan-level artifacts.

Provides JSONL-based storage for:
- Plan-scoped findings (long-lived, promotable) — split per type into findings/{type}.jsonl
- Phase-scoped Q-Gate findings (per-phase, not promotable) — findings/qgate-{phase}.jsonl
- Plan-scoped assessments (component evaluations with certainty/confidence) — findings/assessments.jsonl

Findings and Q-Gate share the same type taxonomy, resolution model, and severity values.
Assessments use a separate certainty/confidence model.

Storage:
- Plan findings: .plan/local/plans/{plan_id}/artifacts/findings/{type}.jsonl (one file per type)
- Q-Gate findings: .plan/local/plans/{plan_id}/artifacts/findings/qgate-{phase}.jsonl
- Assessments: .plan/local/plans/{plan_id}/artifacts/findings/assessments.jsonl

Every operation surface resolves that store through the explicit handle in
``_findings_store_state`` and reports the resulting ``store_resolution`` /
``store_path`` / ``findings_store_state`` / ``unresolved_store`` fields alongside
its own payload, so a count is never published without the substrate it was
computed from. A plan directory that is absent under the resolved root is
REFUSED (``error: findings_store_unresolved``) by every surface — read, write and
``add_`` alike — rather than answered with a clean zero or silently created.

Stdlib-only - no external dependencies (except shared modules via PYTHONPATH).
"""

import hashlib
import json
import re
from fnmatch import fnmatch
from pathlib import Path
from typing import Any, NamedTuple

from _findings_store_state import (
    FindingsStore,
    resolve_findings_store,
    store_state_fields,
    store_unreached,
    unresolved_store_error,
)
from _preference_admissibility import (
    PREFERENCE_BASIS_PRESENCE_ONLY,
    PREFERENCE_BASIS_RECOGNIZED,
)
from _preference_admissibility import (
    preference_admissible as _preference_admissible,
)
from _preference_admissibility import (
    recognized_bot_kinds as _recognized_bot_kinds,
)
from bot_registry import bot_kinds as _registry_bot_kinds
from constants import (
    FILE_FINDINGS_DIR,
    FINDING_SEVERITIES,
    FINDING_TYPES,
    HASH_ID_LENGTH,
    QGATE_PHASES,
    QGATE_SOURCES,
    RESOLUTION_TAKEN_INTO_ACCOUNT,
    VALID_CERTAINTIES,
    VALID_RESOLUTIONS,
)
from input_validation import validate_plan_id
from jsonl_store import (
    append_jsonl,
    ensure_parent_dir,
    generate_hash_id,
    get_artifact_path,
    mutate_jsonl,
    read_jsonl,
    read_jsonl_merge,
    timestamp,
    update_jsonl,
)

# --- Backward-compatible aliases (imported from constants) ---
# These names are re-exported for manage-findings.py and tests
SEVERITIES = FINDING_SEVERITIES
RESOLUTIONS = VALID_RESOLUTIONS
CERTAINTY_VALUES = VALID_CERTAINTIES

# The published partition of ``add_qgate_finding``'s five-valued ``status`` into
# "the record is in the store" versus "the record was rejected".
#
# ``success`` (freshly appended), ``deduplicated`` (an identical pending record
# already exists), ``reopened`` (a matching record was returned to pending, either
# because the caller passed the ``--reopen`` opt-in on a ``fixed`` record or because
# an OBSERVATION re-armed the review's own ``taken_into_account`` disposition) and
# ``kept`` (an unchanged re-emission of a record whose disposition stands — an
# operator ``accepted``, ``rejected`` or triage Hold, or a ``fixed`` record without
# the opt-in — left it exactly as stored, carrying ``not_reopened`` to name which
# resolution stood) all mean the finding IS in the store. The remaining value,
# ``error``, means it is NOT — and callers MUST NOT fold it into the benign no-op
# outcomes. Every caller consults this set rather than re-deriving the partition
# inline with ``status == 'success'``.
QGATE_PERSIST_OK = frozenset({'success', 'deduplicated', 'reopened', 'kept'})

# The published partition of ``add_finding``'s five-valued ``status`` (the values
# its ``deduplicate`` opt-in can produce) into "the record is in the store"
# versus "the record was rejected", the plan-scoped counterpart of
# :data:`QGATE_PERSIST_OK`.
#
# ``success`` (freshly appended), ``deduplicated`` (an equivalent pending record
# already exists), ``reopened`` (an equivalent fixed record was returned to
# pending, carrying its ``fix_task_number`` forward) and ``kept`` (a
# re-detection of a record resolved under another disposition left that
# disposition exactly as stored, recording the re-observation as a counter) all
# mean the finding IS in the store. The remaining value, ``error``, means it is
# NOT — and callers MUST NOT fold it into the benign no-op outcomes. Every
# caller consults this set rather than re-deriving the partition inline with
# ``status == 'success'``.
PLAN_PERSIST_OK = frozenset({'success', 'deduplicated', 'reopened', 'kept'})

# Valid kind discriminator values for pr-comment findings.
PR_COMMENT_KINDS = ['inline', 'review_body', 'issue_comment']

# The resolution a fix is recorded under, and the two optional record fields that
# describe that fix. ``fix_commit_sha`` is the commit the fix landed in, written by
# ``stamp_fix_commit``. ``fix_task_number`` is the fix task that owns the fix,
# written by ``resolve_finding``; a fixed finding without it is an inline fix.
# ``fix_commit_sha`` is absent (or ``None``) on every finding that is not ``fixed``;
# an owning ``fix_task_number`` additionally SURVIVES the reopen of a fixed finding
# (see :func:`add_finding`'s ``deduplicate`` opt-in), so a pending recurrence can
# read as already owned.
FIXED_RESOLUTION = 'fixed'
FIX_COMMIT_FIELD = 'fix_commit_sha'
FIX_TASK_FIELD = 'fix_task_number'

#: The ``resolution_source`` value a loop-back round's own rule-keyed resolution
#: writes. Only a ``taken_into_account`` record carrying it is re-armed by an
#: identical re-file: that disposition is the review's own supersession. A triage
#: Hold records the same resolution through ``resolve_qgate_finding`` and carries
#: no source, so the operator's decision stands.
RULE_RESOLUTION_SOURCE = 'rule'

_COMMIT_SHA_RE = re.compile(r'^[0-9a-f]{7,40}$')

# Valid reviewer-bot identity values for pr-comment findings (derived from author).
#
# Data-not-code: the bot-kind set is DERIVED at import time from the per-bot
# registry docs (``automatic-review/standards/{bot_kind}.md``) via
# ``bot_registry.bot_kinds()`` rather than hard-coded here. ``BOT_KINDS`` stays a
# stable importable module-level name — ``manage-findings.py`` uses it as an
# argparse ``choices=`` list and ``add_finding`` validates ``bot_kind`` against
# it — so adding a bot is a pure standards-doc edit with no change to this file.
BOT_KINDS = _registry_bot_kinds()

# Default per-field byte cap for quarantined raw_input free-text (64 KiB).
# The `finding_raw_input_max_bytes` config knob (seeded by manage-config) overrides
# this default; callers thread the resolved value in via `raw_input_max_bytes`.
DEFAULT_RAW_INPUT_MAX_BYTES = 65536

# Marker appended to a raw_input value whose head the degenerate byte cap kept.
RAW_INPUT_TRUNCATION_MARKER = '[truncated]'
#: The elision marker a middle cut writes. Same shape as the untrusted-ingestion
#: clamp's marker, so a reader sees ONE vocabulary for a cut value.
RAW_INPUT_ELISION_TEMPLATE = ' [... {} characters elided ...] '


# --- Untrusted free-text quarantine ---


def _elide_for_byte_cap(text: str, max_bytes: int) -> str:
    """Keep a value's head AND tail within ``max_bytes``, eliding the middle.

    A head-only cut removes a review bot's conclusion — the verdict paragraph and the
    links live at the END of a long body — so the quarantine must keep both ends. The
    elision marker names how many characters were removed, matching the clamp
    ``validate_struct`` applies later. Forty-eight bytes are reserved for the marker's
    own digits so a realistic result fits the byte budget; a budget too small for a
    head+tail pair falls back to the head plus the truncation marker.
    """
    encoded = text.encode('utf-8')
    if len(encoded) <= max_bytes:
        return text
    budget = max(max_bytes - 48, 0)
    half = budget // 2
    if half == 0:
        # A degenerate cap leaves no room for a head+tail pair. Keep the head and the
        # truncation marker, which is also what makes a zero cap quarantine to
        # nothing (the marker-only value is not text).
        return encoded[:max_bytes].decode('utf-8', errors='ignore') + RAW_INPUT_TRUNCATION_MARKER
    head = encoded[:half].decode('utf-8', errors='ignore')
    tail = encoded[len(encoded) - (budget - half) :].decode('utf-8', errors='ignore')
    elided = len(text) - len(head) - len(tail)
    return head + RAW_INPUT_ELISION_TEMPLATE.format(max(elided, 0)) + tail


def _quarantine_raw_input_with_lengths(
    raw_input: dict[str, Any] | None,
    max_bytes: int = DEFAULT_RAW_INPUT_MAX_BYTES,
) -> tuple[dict[str, str] | None, dict[str, int]]:
    """Quarantine ``raw_input`` and report the TRUE original length of every cut field.

    Each field's value is stringified, UTF-8 encoded, and — when it overflows
    ``max_bytes`` — elided in the middle by :func:`_elide_for_byte_cap`, so the
    conclusion survives. The second return value maps each cut field to its original
    CHARACTER length, which the ingest pass reports as ``original_length``; without
    it the validator only ever sees the already-elided text and reports that shorter
    length as the original.
    """
    if not raw_input:
        return None, {}

    # Clamp the cap to a non-negative budget: a misconfigured non-positive
    # `max_bytes` would otherwise make a negative slice select from the end and
    # silently bypass the byte cap. A zero budget elides the whole value.
    safe_max_bytes = max(max_bytes, 0)

    quarantined: dict[str, str] = {}
    original_lengths: dict[str, int] = {}
    for field, value in raw_input.items():
        text = value if isinstance(value, str) else str(value)
        encoded = text.encode('utf-8')
        if len(encoded) > safe_max_bytes:
            original_lengths[field] = len(text)
            text = _elide_for_byte_cap(text, safe_max_bytes)
        quarantined[field] = text
    return quarantined, original_lengths


def _quarantine_raw_input(
    raw_input: dict[str, Any] | None,
    max_bytes: int = DEFAULT_RAW_INPUT_MAX_BYTES,
) -> dict[str, str] | None:
    """Store untrusted free-text under a quarantined `raw_input.{field}` namespace.

    The value is kept whole up to ``max_bytes``; beyond that its head and tail survive
    and the middle is elided, so a long review body keeps its conclusion. Returns
    ``None`` for an empty/absent mapping so callers omit the key entirely.
    """
    quarantined, _original_lengths = _quarantine_raw_input_with_lengths(raw_input, max_bytes)
    return quarantined


def _content_discriminator(
    detail: str | None,
    file_path: str | None,
    rule: str | None,
) -> str:
    """Stable content hash over (detail, file_path, rule) used as a dedup discriminator.

    Folded into the Q-Gate dedup key so that a bare title collision alone can NEVER
    reopen an unrelated resolved finding of the same class,
    while an intended same-defect merge across iterations (same title AND same
    discriminator) still collapses. The NUL separator prevents field-boundary
    ambiguity (e.g. `detail='a', file='b'` vs `detail='a\\x00b', file=''`).
    """
    basis = f'{detail or ""}\x00{file_path or ""}\x00{rule or ""}'
    return hashlib.sha256(basis.encode('utf-8')).hexdigest()[:HASH_ID_LENGTH]


# --- Path Helpers ---


def get_findings_dir(plan_id: str) -> Path:
    """Returns .plan/local/plans/{plan_id}/artifacts/findings/"""
    validate_plan_id(plan_id)
    return get_artifact_path(plan_id, FILE_FINDINGS_DIR)


def get_findings_path(plan_id: str, finding_type: str) -> Path:
    """Returns .plan/local/plans/{plan_id}/artifacts/findings/{type}.jsonl

    Per-type splitting: each finding type lives in its own JSONL file under the
    findings/ subdirectory. Cross-type queries merge results across files via
    `read_jsonl_merge` over `get_findings_dir(plan_id)`.
    """
    if finding_type not in FINDING_TYPES:
        raise ValueError(f'Invalid finding type: {finding_type}. Must be one of {FINDING_TYPES}')
    return get_findings_dir(plan_id) / f'{finding_type}.jsonl'


def get_qgate_path(plan_id: str, phase: str) -> Path:
    """Returns .plan/local/plans/{plan_id}/artifacts/findings/qgate-{phase}.jsonl"""
    if phase not in QGATE_PHASES:
        raise ValueError(f'Invalid Q-Gate phase: {phase}. Must be one of {QGATE_PHASES}')
    return get_findings_dir(plan_id) / f'qgate-{phase}.jsonl'


# --- Store-scoped path helpers ---
#
# The four public path helpers above compose from the CWD-resolved root. Every
# operation surface instead composes from its own resolved
# :class:`FindingsStore`, because the store is the thing that knows whether it
# was reached at all — and, under ``--any-checkout``, it may legitimately be the
# store of a DIFFERENT checkout than the one the cwd resolves to.


def _store_findings_path(store: FindingsStore, finding_type: str) -> Path:
    """Return ``{store}/{type}.jsonl`` for a validated finding type."""
    if finding_type not in FINDING_TYPES:
        raise ValueError(f'Invalid finding type: {finding_type}. Must be one of {FINDING_TYPES}')
    return _store_dir(store) / f'{finding_type}.jsonl'


def _store_qgate_path(store: FindingsStore, phase: str) -> Path:
    """Return ``{store}/qgate-{phase}.jsonl`` for a validated Q-Gate phase."""
    if phase not in QGATE_PHASES:
        raise ValueError(f'Invalid Q-Gate phase: {phase}. Must be one of {QGATE_PHASES}')
    return _store_dir(store) / f'qgate-{phase}.jsonl'


def _store_assessments_path(store: FindingsStore) -> Path:
    """Return ``{store}/assessments.jsonl``."""
    return _store_dir(store) / 'assessments.jsonl'


def _store_dir(store: FindingsStore) -> Path:
    """Return the store's findings directory, asserting it was actually reached.

    Every caller has already refused on :func:`store_unreached`, so a ``None``
    path here is a programming error rather than a runtime condition — raising
    is correct, and is what keeps a composed-from-``None`` path from ever
    reaching the filesystem.
    """
    if store.path is None:
        raise ValueError(f'findings store was not reached ({store.state}): {store.detail}')
    return store.path


def _list_finding_files_in(store: FindingsStore) -> list[Path]:
    """List the per-type finding JSONL files under ``store``.

    This is the PLAN-FINDINGS file set: ``qgate-*.jsonl`` and
    ``assessments.jsonl`` are deliberately excluded. It bounds BOTH the read
    (:func:`get_finding`) and the write (:func:`_update_in_finding_files`), so
    the two can no longer disagree about which records a verb may touch. A hash
    that lives in one of the excluded files is REPORTED by
    :func:`_identify_in_other_store` rather than silently missed or silently
    written.
    """
    findings_dir = store.path
    if findings_dir is None or not findings_dir.is_dir():
        return []
    return [findings_dir / f'{t}.jsonl' for t in FINDING_TYPES if (findings_dir / f'{t}.jsonl').exists()]


def _update_in_finding_files(store: FindingsStore, hash_id: str, updates: dict[str, Any]) -> bool:
    """Update a record by ``hash_id`` across the PLAN-FINDINGS file set only.

    The write set is enumerated, never globbed. A directory-wide glob over the
    findings directory also reaches ``qgate-*.jsonl`` and ``assessments.jsonl``
    — stores whose records carry a different field set and a different resolver
    — so a Q-Gate or assessment hash handed to a plan-findings write verb would
    be stamped with fields its record kind does not carry. Iterating
    :func:`_list_finding_files_in` makes the write set identical to the read set
    by construction. Stops at the first match and rewrites only that file;
    returns ``False`` when no plan-findings file holds the hash.
    """
    for path in _list_finding_files_in(store):
        if update_jsonl(path, hash_id, updates):
            return True
    return False


def _identify_in_other_store(store: FindingsStore, hash_id: str) -> dict[str, str] | None:
    """Identify — never resolve — a hash that lives in a sibling store.

    The plan-findings verbs (``get``, ``resolve``, ``promote``,
    ``mark_finding_responded``) are scoped to the plan-findings file set, so a
    Q-Gate or assessment hash is legitimately not-found for them. Reporting a
    bare ``Finding not found`` for a hash that demonstrably exists one file over
    is the false negative this scan removes.

    It is an IDENTIFICATION scan only: the sibling record is never read into a
    return value and never written. Widening the verbs to resolve it would be
    wrong on the merits — a Q-Gate record carries ``resolution_timestamp`` that
    ``resolve_finding`` does not write, and its resolution is phase-scoped — so
    the answer is the name of the store and of the verb that owns it.

    Returns ``{'store', 'verb'}`` on a hit, or ``None`` when the hash is in no
    sibling store either.
    """
    findings_dir = store.path
    if findings_dir is None or not findings_dir.is_dir():
        return None

    for phase in QGATE_PHASES:
        path = findings_dir / f'qgate-{phase}.jsonl'
        if any(record.get('hash_id') == hash_id for record in read_jsonl(path)):
            return {
                'store': f'the Q-Gate store for phase {phase}',
                'verb': f'qgate resolve --phase {phase}',
            }

    assessments = findings_dir / 'assessments.jsonl'
    if any(record.get('hash_id') == hash_id for record in read_jsonl(assessments)):
        return {'store': 'the assessment store', 'verb': 'assessment get'}
    return None


def _not_found(
    plan_id: str,
    store: FindingsStore,
    hash_id: str,
    label: str,
) -> dict[str, Any]:
    """Build the not-found payload for ``hash_id``, distinguishing a sibling store.

    A hash absent from the plan-findings file set but present in a sibling store
    returns ``error: finding_in_other_store`` naming that store and the verb that
    owns it; a hash absent everywhere returns the plain not-found message. Both
    carry the store-state fields, so the answer always states which substrate it
    was computed against.
    """
    elsewhere = _identify_in_other_store(store, hash_id)
    if elsewhere is not None:
        return {
            'status': 'error',
            'error': 'finding_in_other_store',
            'plan_id': plan_id,
            'hash_id': hash_id,
            'found_in': elsewhere['store'],
            'use_verb': elsewhere['verb'],
            'message': (
                f'{label} not found in the plan-findings store: {hash_id} exists in '
                f'{elsewhere["store"]}, which this verb does not own — use '
                f'`{elsewhere["verb"]}` instead'
            ),
            **store_state_fields(store),
        }
    return {
        'status': 'error',
        'message': f'{label} not found: {hash_id}',
        **store_state_fields(store),
    }


# --- Shared Query Helper ---


def _filter_records(
    records: list[dict[str, Any]],
    exact_filters: dict[str, Any] | None = None,
    type_filter: set[str] | None = None,
    file_pattern: str | None = None,
    min_confidence: int | None = None,
    max_confidence: int | None = None,
    promoted: bool | None = None,
) -> list[dict[str, Any]]:
    """Filter records by common criteria.

    Args:
        records: List of record dicts to filter
        exact_filters: Dict of field_name → required_value for exact match
        type_filter: Set of allowed type values (for comma-separated type filters)
        file_pattern: Glob pattern for file_path field
        min_confidence: Minimum confidence value (inclusive)
        max_confidence: Maximum confidence value (inclusive)
        promoted: If set, filter by promoted boolean

    Returns:
        Filtered list of records
    """
    filtered = []
    for r in records:
        if type_filter and r.get('type') not in type_filter:
            continue
        if exact_filters:
            skip = False
            for field, value in exact_filters.items():
                if value is not None and r.get(field) != value:
                    skip = True
                    break
            if skip:
                continue
        if promoted is not None and r.get('promoted', False) != promoted:
            continue
        if file_pattern and not fnmatch(r.get('file_path', ''), file_pattern):
            continue
        if min_confidence is not None and r.get('confidence', 0) < min_confidence:
            continue
        if max_confidence is not None and r.get('confidence', 100) > max_confidence:
            continue
        filtered.append(r)
    return filtered


class PreferenceAdmissibility(NamedTuple):
    """The once-per-query resolution of the authorship gate, plus its disclosure.

    ``recognized`` is the resolved reviewer-identity set, or ``None`` when the
    registry could not be resolved — the value :func:`_preference_admissible`
    reads to take its documented degrade-to-presence-only path. ``basis`` is the
    two-valued disclosure of WHICH path the narrowing ran on, and is ``None``
    exactly when the narrowing is off (so nothing is disclosed about a gate that
    never ran).
    """

    enabled: bool
    recognized: frozenset[str] | None
    basis: str | None


def _resolve_preference_admissibility(enabled: bool) -> PreferenceAdmissibility:
    """Resolve the recognized reviewer set ONCE and record which basis it yields.

    Private on purpose. It is an internal helper of the two query surfaces, not a
    findings OPERATION: it resolves no store and publishes none of the four
    store-state fields every operation payload carries. The operation roster in
    ``test_findings_store_resolution.py`` is derived from this module's PUBLIC
    functions, so a public name here would be pulled into a store-state contract
    this helper cannot satisfy.

    The gate degrades to a presence-only check when the live registry cannot be
    resolved (see :mod:`_preference_admissibility` § Degrade-to-presence-only).
    That degrade is deliberate — over-excluding every bot-attributed comment
    would hand preference learning a clean zero over an unread population — but
    it MUST NOT be silent, so the basis it ran on travels with the result and is
    published as ``preference_admissibility_basis`` on every payload the flag
    narrowed.

    Args:
        enabled: Whether the caller asked for the authorship narrowing at all.

    Returns:
        The resolution context. When ``enabled`` is False nothing is resolved and
        ``basis`` is ``None``, so no disclosure field is emitted for a gate that
        did not run.
    """
    if not enabled:
        return PreferenceAdmissibility(enabled=False, recognized=None, basis=None)
    recognized = _recognized_bot_kinds()
    basis = PREFERENCE_BASIS_PRESENCE_ONLY if recognized is None else PREFERENCE_BASIS_RECOGNIZED
    return PreferenceAdmissibility(enabled=True, recognized=recognized, basis=basis)


def _narrow_to_preference_admissible(
    records: list[dict[str, Any]],
    admissibility: PreferenceAdmissibility,
) -> list[dict[str, Any]]:
    """Apply the shared authorship-admissibility rule when it is enabled.

    The rule itself lives in :mod:`_preference_admissibility` and is applied
    here, never re-derived; the recognized-set resolution (and the ``None``
    pass-through that selects the degrade path) is owned by
    :func:`_resolve_preference_admissibility`, so a single query resolves the
    registry once no matter how many record slices it narrows. Returns
    ``records`` untouched when the narrowing is off, which is what keeps the
    default-OFF flag free of any cost for callers that never ask for it.
    """
    if not admissibility.enabled:
        return records
    return [r for r in records if _preference_admissible(r, admissibility.recognized)]


def _preference_basis_fields(admissibility: PreferenceAdmissibility) -> dict[str, str]:
    """Return the disclosure field, or nothing when the narrowing was off.

    Emitting ``preference_admissibility_basis`` on a payload the gate never
    touched would assert something about a check that did not run, so the field
    is present exactly when the caller asked for the narrowing — the three-value
    house pattern already used by ``notation_cross_check`` and Sonar's
    ``count_status``.
    """
    if admissibility.basis is None:
        return {}
    return {'preference_admissibility_basis': admissibility.basis}


# --- Plan Findings ---


def _fold_plan_re_detection(
    store: FindingsStore,
    finding_type: str,
    title: str,
    file_path: str | None,
    dedup_key: str | None = None,
) -> dict[str, Any] | None:
    """Fold a re-detected plan-scoped finding into its equivalent stored record.

    Called by :func:`add_finding` under its ``deduplicate`` opt-in. Identity is
    (type, ``dedup_key``) when the caller supplies one, and (type, title,
    ``file_path``) otherwise — the type narrows the scan to its own store file.
    A ``dedup_key`` is the producer's full, un-truncated identity: a build store
    uses it so two distinct messages that agree only within the displayed title's
    80-character budget never fold into one record. A legacy record carrying no
    ``dedup_key`` still matches on title and path, so an upgrade does not
    duplicate the first re-detection. Returns the fold-in outcome when an
    equivalent record exists, so the caller must NOT append a copy; returns
    ``None`` when the finding is new and must be filed fresh:

    - ``reopened`` — the equivalent record was ``fixed``: the recurrence
      restores it to ``pending``, carrying its ``fix_task_number`` forward (the
      ownership the short-circuit guard reads) and clearing its fix-commit
      stamp (that commit no longer carries the disposition), moving the
      overridden resolution into ``history`` and counting the re-observation.
    - ``deduplicated`` — the equivalent record is still ``pending``: it stands
      exactly as stored and owns the re-detection.
    - ``kept`` — the equivalent record was resolved under another disposition:
      the recorded disposition stands (a cleared finding is not re-armed by a
      re-detection alone) and only the re-observation counter moves.
    """
    path = _store_findings_path(store, finding_type)

    def _equivalent(record: dict[str, Any]) -> bool:
        if dedup_key is not None and record.get('dedup_key') is not None:
            return record.get('dedup_key') == dedup_key
        return record.get('title') == title and record.get('file_path') == file_path

    matches = [record for record in read_jsonl(path) if _equivalent(record)]
    if not matches:
        return None

    # A fixed record outranks a pending one when both match: reopening the owned
    # record is what restores the guard's ownership read, while folding into an
    # unowned pending copy would hide the recurrence.
    fixed = [record for record in matches if record.get('resolution') == FIXED_RESOLUTION]
    target = fixed[-1] if fixed else matches[-1]

    if target.get('resolution') == 'pending':
        return {
            'status': 'deduplicated',
            'hash_id': target['hash_id'],
            'type': finding_type,
            **store_state_fields(store),
        }

    reobserved_count = int(target.get('reobserved_count', 0) or 0) + 1
    if target.get('resolution') != FIXED_RESOLUTION:
        update_jsonl(path, target['hash_id'], {'reobserved_count': reobserved_count})
        return {
            'status': 'kept',
            'hash_id': target['hash_id'],
            'type': finding_type,
            'resolution': target['resolution'],
            'reobserved_count': reobserved_count,
            **store_state_fields(store),
        }

    prior = {
        'resolution': target.get('resolution'),
        'resolution_detail': target.get('resolution_detail'),
        'timestamp': target.get('timestamp'),
    }
    history = list(target.get('history') or [])
    history.append(prior)
    reopen_updates: dict[str, Any] = {
        'resolution': 'pending',
        'resolution_detail': None,
        'history': history,
        'reobserved_count': reobserved_count,
    }
    if target.get(FIX_COMMIT_FIELD) is not None:
        reopen_updates[FIX_COMMIT_FIELD] = None
    update_jsonl(path, target['hash_id'], reopen_updates)
    return {
        'status': 'reopened',
        'hash_id': target['hash_id'],
        'type': finding_type,
        'resolution': 'pending',
        'previous_resolution': FIXED_RESOLUTION,
        FIX_TASK_FIELD: target.get(FIX_TASK_FIELD),
        'history': history,
        'reobserved_count': reobserved_count,
        **store_state_fields(store),
    }


def _accumulate_occurrence_count(
    store: FindingsStore,
    hash_id: str,
    occurrence_count: int,
    dedup_key: str | None = None,
    refresh: dict[str, Any] | None = None,
) -> bool:
    """Add a freshly detected group's size onto an already-stored record's count.

    Called when ``add_finding``'s ``deduplicate`` opt-in folds a re-detection
    into an existing record. A record stored before the field existed
    represents at least one detection, so it contributes one — never zero,
    which would under-report the population the occurrence count exists to
    state.

    The read-modify-write runs inside ``mutate_jsonl``'s exclusive lock: two
    builds for one plan can fold into the same record at the same time (an
    in-process build releases its directory lock before it stores), and each
    would otherwise read the same count and lose the other's increment. The
    record is re-read INSIDE the lock, so the value written is the sum of every
    increment that reached it. A record that a legacy match reached without a
    ``dedup_key`` is stamped with the caller's key on the way through.

    Returns ``True`` when the accumulation was written. A ``False`` is reported
    by the caller as a failed add rather than swallowed: the detections the
    group represents are then NOT counted in the store, and a caller that
    counted them would hide a real loss.
    """
    for path in _list_finding_files_in(store):
        if not any(record.get('hash_id') == hash_id for record in read_jsonl(path)):
            continue

        def _increment(record: dict[str, Any]) -> dict[str, Any]:
            updates: dict[str, Any] = {
                'occurrence_count': int(record.get('occurrence_count', 1) or 1) + occurrence_count
            }
            if refresh:
                updates.update(refresh)
            if dedup_key is not None and record.get('dedup_key') is None:
                updates['dedup_key'] = dedup_key
            return updates

        return mutate_jsonl(path, hash_id, _increment)
    return False


def add_finding(
    plan_id: str,
    finding_type: str,
    title: str,
    detail: str,
    file_path: str | None = None,
    line: int | None = None,
    component: str | None = None,
    module: str | None = None,
    rule: str | None = None,
    severity: str | None = None,
    author: str | None = None,
    kind: str | None = None,
    reviewed_commit_sha: str | None = None,
    bot_kind: str | None = None,
    raw_input: dict[str, Any] | None = None,
    raw_input_max_bytes: int = DEFAULT_RAW_INPUT_MAX_BYTES,
    deduplicate: bool = False,
    occurrence_count: int | None = None,
    suppressed_count: int | None = None,
    suppressed_types: list[str] | None = None,
    dedup_key: str | None = None,
    refresh_on_fold: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Add a finding record.

    ``occurrence_count`` records how many identical detections ONE finding
    represents: a producer that groups identical issues calls this once per
    group and states the group's size, so the store holds one row while the
    count of detected issues stays visible. It is distinct from
    ``reobserved_count``, which the ``deduplicate`` opt-in increments across
    calls when an unchanged re-emission re-detects an already-stored record; a
    fold-in adds the new group's ``occurrence_count`` onto the existing record's
    own count, so a repeated run never loses what it saw.

    ``suppressed_count`` records how many issues a producer's own bound DID NOT
    store one-for-one — a cap summary finding carries the figure it stands for,
    so a suppressed issue is never silent. ``suppressed_types`` names the finding
    types that figure covers, which is what lets the reconciler refuse to clear a
    summary for an analysis the run never performed.

    ``dedup_key`` is the producer's full identity for the record. When present it
    is the fold identity under ``deduplicate`` (title and path are display only,
    and a title truncated for display can collide across distinct failures), and
    it is stored on the record so a later run folds onto the same one.

    ``refresh_on_fold`` names the fields a fold must UPDATE from this call rather
    than keep from the record. A cap summary uses it: its title, detail, severity
    and figures describe the CURRENT run's suppression, so a fold that kept the
    first run's figures would understate the issues this run represented.

    Untrusted free-text supplied via ``raw_input`` is stored under a quarantined
    ``raw_input.{field}`` sub-object (per-field byte cap ``raw_input_max_bytes``);
    top-level fields stay clean-by-construction until the batched ingestion pass
    promotes validated values.

    REFUSES against an absent plan directory. The terminal write is
    ``append_jsonl``, whose ``ensure_parent_dir`` mkdirs the whole chain, so an
    add for a ``plan_id`` with no directory under the resolved root would
    MANUFACTURE the very phantom store the read surfaces exist to surface. The
    guard keys on ``plans/{plan_id}/``, never on ``artifacts/findings/``, so a
    real plan's first-ever finding still creates its findings directory.

    The ``deduplicate`` opt-in is for producer-side re-emission: when the SAME
    failure is filed again (the build auto-store on a repeated failing build),
    an equivalent record — same title and ``file_path`` in the type's own store
    file — absorbs the detection instead of appending a duplicate copy. A
    ``fixed`` record is reopened back to ``pending``, carrying its
    ``fix_task_number`` forward (the recurrence of an owned failure stays
    visible to the short-circuit guard as owned) with its fix-commit stamp
    cleared; a ``pending`` record stands exactly as stored and the call reports
    ``deduplicated``; any other resolution stands with the re-observation
    counted (``kept``). The four in-store statuses are :data:`PLAN_PERSIST_OK`;
    callers MUST consult that set, never ``status == 'success'``. The default is
    off: without the opt-in every call appends a record as before.
    """
    if finding_type not in FINDING_TYPES:
        return {'status': 'error', 'message': f'Invalid finding type: {finding_type}. Must be one of {FINDING_TYPES}'}

    if severity and severity not in SEVERITIES:
        return {'status': 'error', 'message': f'Invalid severity: {severity}. Must be one of {SEVERITIES}'}

    if kind and kind not in PR_COMMENT_KINDS:
        return {'status': 'error', 'message': f'Invalid kind: {kind}. Must be one of {PR_COMMENT_KINDS}'}

    if bot_kind and bot_kind not in BOT_KINDS:
        return {'status': 'error', 'message': f'Invalid bot_kind: {bot_kind}. Must be one of {BOT_KINDS}'}

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    if deduplicate:
        folded = _fold_plan_re_detection(store, finding_type, title, file_path, dedup_key)
        if folded is not None:
            if occurrence_count and folded.get('status') in PLAN_PERSIST_OK:
                if not _accumulate_occurrence_count(
                    store, folded['hash_id'], occurrence_count, dedup_key, refresh_on_fold
                ):
                    return {
                        'status': 'error',
                        'error': 'occurrence_count_not_written',
                        'hash_id': folded['hash_id'],
                        'fold_status': folded.get('status'),
                        'message': (
                            f'Finding {folded["hash_id"]} was re-detected with '
                            f'{occurrence_count} additional occurrence(s), but its occurrence_count '
                            f'could not be updated, so those occurrences are not counted in the store '
                            f'(the fold itself stands: {folded.get("status")})'
                        ),
                        **store_state_fields(store),
                    }
            return folded

    hash_id = generate_hash_id()
    record: dict[str, Any] = {
        'hash_id': hash_id,
        'timestamp': timestamp(),
        'type': finding_type,
        'title': title,
        'detail': detail,
        'resolution': 'pending',
        'resolution_detail': None,
        'promoted': False,
        'promoted_to': None,
    }

    if file_path:
        record['file_path'] = file_path
    if line is not None:
        record['line'] = line
    if component:
        record['component'] = component
    if module:
        record['module'] = module
    if rule:
        record['rule'] = rule
    if severity:
        record['severity'] = severity
    if author:
        record['author'] = author
    if kind:
        record['kind'] = kind
    if reviewed_commit_sha:
        record['reviewed_commit_sha'] = reviewed_commit_sha
    if bot_kind:
        record['bot_kind'] = bot_kind
    if occurrence_count is not None:
        record['occurrence_count'] = occurrence_count
    if suppressed_count is not None:
        record['suppressed_count'] = suppressed_count
    if suppressed_types:
        record['suppressed_types'] = list(suppressed_types)
    if dedup_key is not None:
        record['dedup_key'] = dedup_key

    quarantined, original_lengths = _quarantine_raw_input_with_lengths(raw_input, raw_input_max_bytes)
    if quarantined:
        record['raw_input'] = quarantined
        if original_lengths:
            record['raw_input_original_lengths'] = original_lengths

    append_jsonl(_store_findings_path(store, finding_type), record)

    return {
        'status': 'success',
        'hash_id': hash_id,
        'type': finding_type,
        **store_state_fields(store),
    }


def query_findings(
    plan_id: str,
    finding_type: str | None = None,
    resolution: str | None = None,
    promoted: bool | None = None,
    file_pattern: str | None = None,
    author: str | None = None,
    kind: str | None = None,
    bot_kind: str | None = None,
    any_checkout: bool = False,
    *,
    component: str | None = None,
    preference_admissible: bool = False,
) -> dict[str, Any]:
    """Query findings across all per-type files, merging results.

    Storage is split into findings/{type}.jsonl. The full record set across all
    per-type files is always loaded (in canonical FINDING_TYPES order) so
    `total_count` reflects the entire store;
    type/resolution/file_pattern/promoted/component filters then narrow the
    result to `filtered_count`. This preserves the
    CLI-surface semantics from the pre-split single-file layout.

    ``preference_admissible`` is an opt-in narrowing (default OFF, so every
    existing caller is unchanged) that applies the shared authorship-admissibility
    rule from :mod:`_preference_admissibility` — the SAME predicate the cross-plan
    auditor delegates to, not a second copy of it. It composes with the other
    filters by acting on the already-filtered slice, exactly as they do, so
    ``total_count`` keeps spanning the whole store and ``filtered_count`` reports
    the post-narrowing result. It is KEYWORD-ONLY: both this function and
    :func:`query_findings_unified` are consumed across skills, and two adjacent
    booleans that a positional call could silently swap is a binding hazard no
    caller should have to notice.

    When the narrowing is on, the return carries
    ``preference_admissibility_basis`` — ``recognized`` when the live reviewer
    registry resolved, ``presence_only`` when it did not and the gate degraded to
    admitting any present ``bot_kind``. The recognized reviewer set is resolved
    ONCE per query rather than per record, mirroring the auditor's
    once-per-corpus-walk resolution.

    Every return states which store the counts were computed from. A plan
    directory that is absent under the resolved root is REFUSED
    (``error: findings_store_unresolved``) rather than reported as a clean zero;
    a resolved plan directory holding no findings keeps returning
    ``status: success`` / ``total_count: 0`` with ``findings_store_state:
    missing``.
    """
    return _query_findings(
        plan_id,
        finding_type=finding_type,
        resolution=resolution,
        promoted=promoted,
        file_pattern=file_pattern,
        author=author,
        kind=kind,
        bot_kind=bot_kind,
        any_checkout=any_checkout,
        component=component,
        admissibility=_resolve_preference_admissibility(preference_admissible),
    )


def _query_findings(
    plan_id: str,
    *,
    finding_type: str | None,
    resolution: str | None,
    promoted: bool | None,
    file_pattern: str | None,
    author: str | None,
    kind: str | None,
    bot_kind: str | None,
    any_checkout: bool,
    admissibility: PreferenceAdmissibility,
    component: str | None = None,
) -> dict[str, Any]:
    """Query the per-plan store against an ALREADY-RESOLVED admissibility context.

    Split out of :func:`query_findings` so :func:`query_findings_unified` can
    narrow both of its slices against one resolution of the reviewer registry —
    a single query then reports a single ``preference_admissibility_basis``,
    instead of two independent resolutions that could disagree.
    """
    store = resolve_findings_store(plan_id, any_checkout=any_checkout)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    paths = [_store_findings_path(store, t) for t in FINDING_TYPES]
    records = read_jsonl_merge(paths)

    type_filter = {t.strip() for t in finding_type.split(',')} if finding_type else None
    filtered = _filter_records(
        records,
        exact_filters={
            'resolution': resolution,
            'author': author,
            'kind': kind,
            'bot_kind': bot_kind,
            'component': component,
        },
        type_filter=type_filter,
        file_pattern=file_pattern,
        promoted=promoted,
    )
    filtered = _narrow_to_preference_admissible(filtered, admissibility)

    return {
        'status': 'success',
        'plan_id': plan_id,
        'total_count': len(records),
        'filtered_count': len(filtered),
        'findings': filtered,
        'file_paths': list({r.get('file_path') for r in filtered if r.get('file_path')}),
        **_preference_basis_fields(admissibility),
        **store_state_fields(store),
    }


def query_findings_unified(
    plan_id: str,
    finding_type: str | None = None,
    resolution: str | None = None,
    promoted: bool | None = None,
    file_pattern: str | None = None,
    author: str | None = None,
    kind: str | None = None,
    bot_kind: str | None = None,
    any_checkout: bool = False,
    *,
    component: str | None = None,
    preference_admissible: bool = False,
    include_qgate: bool = True,
) -> dict[str, Any]:
    """Query the per-plan findings store merged with pending per-phase Q-Gate findings.

    ``include_qgate`` is accepted for call-site compatibility with the
    ``cmd_query`` triage sweep, which threads the same flag through both
    query paths: ``True`` (default) merges pending Q-Gate findings as
    documented below, ``False`` returns the per-plan slice only.

    Returns the union of:
    - the per-PLAN findings (via `query_findings`, honouring the same
      type/resolution/promoted/file_pattern/author/kind/bot_kind/component filters), and
    - the PENDING Q-Gate findings across every phase in `QGATE_PHASES`, with the
      same `finding_type` / `file_pattern` / `author` / `kind` / `bot_kind` /
      `component` filters applied for parity.

    ``preference_admissible`` narrows BOTH slices, not just the per-plan one. The
    flag is a single opt-in on one read verb, so applying it to only half of what
    that verb returns would make it silently partial — the caller would still be
    handed the very pipeline-authored comments it asked to exclude, with nothing
    in the payload to say so. It is KEYWORD-ONLY for the same binding-hazard
    reason as on :func:`query_findings`. The reviewer registry is resolved ONCE
    for the whole query and both slices narrow against that one resolution, so
    the single ``preference_admissibility_basis`` the return carries
    (``recognized`` / ``presence_only``) describes both.

    Only Q-Gate records whose `resolution == 'pending'` are merged — resolved
    Q-Gate findings are never surfaced through this read. The per-plan slice keeps
    its own `resolution` filter semantics (the caller's `resolution` arg passes
    through to `query_findings`).

    The result is TOON-friendly and shape-compatible with `query_findings` plus
    provenance markers: `qgate_included: true`, `plan_count`, and `qgate_count`.
    """
    store = resolve_findings_store(plan_id, any_checkout=any_checkout)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    admissibility = _resolve_preference_admissibility(preference_admissible)

    plan_result = _query_findings(
        plan_id,
        finding_type=finding_type,
        resolution=resolution,
        promoted=promoted,
        file_pattern=file_pattern,
        author=author,
        kind=kind,
        bot_kind=bot_kind,
        any_checkout=any_checkout,
        component=component,
        admissibility=admissibility,
    )
    plan_findings = plan_result['findings']

    if not include_qgate:
        return {
            'status': 'success',
            'plan_id': plan_id,
            'qgate_included': False,
            'plan_count': len(plan_findings),
            'qgate_count': 0,
            'total_count': plan_result['total_count'],
            'filtered_count': len(plan_findings),
            'findings': plan_findings,
            'file_paths': list({r.get('file_path') for r in plan_findings if r.get('file_path')}),
            **_preference_basis_fields(admissibility),
            **store_state_fields(store),
        }

    type_filter = {t.strip() for t in finding_type.split(',')} if finding_type else None

    qgate_findings: list[dict[str, Any]] = []
    qgate_total = 0
    for phase in QGATE_PHASES:
        records = query_qgate_findings(plan_id, phase, resolution='pending', any_checkout=any_checkout)['findings']
        qgate_total += len(records)
        qgate_findings.extend(
            _narrow_to_preference_admissible(
                _filter_records(
                    records,
                    exact_filters={
                        'author': author,
                        'kind': kind,
                        'bot_kind': bot_kind,
                        'component': component,
                    },
                    type_filter=type_filter,
                    file_pattern=file_pattern,
                ),
                admissibility,
            )
        )

    merged = plan_findings + qgate_findings

    # `total_count` spans the full universe of both slices symmetrically: the
    # entire per-plan store (`plan_result['total_count']`, pre-narrowing) plus
    # every pending Q-Gate record across phases (`qgate_total`, before the
    # type/file_pattern narrowing). `filtered_count` is the post-narrowing union.
    # Counting only the filtered Q-Gate slice into `total_count` would mix the
    # plan slice's unfiltered total with the Q-Gate slice's filtered count.
    return {
        'status': 'success',
        'plan_id': plan_id,
        'qgate_included': True,
        'plan_count': len(plan_findings),
        'qgate_count': len(qgate_findings),
        'total_count': plan_result['total_count'] + qgate_total,
        'filtered_count': len(merged),
        'findings': merged,
        'file_paths': list({r.get('file_path') for r in merged if r.get('file_path')}),
        **_preference_basis_fields(admissibility),
        **store_state_fields(store),
    }


def get_finding(plan_id: str, hash_id: str, any_checkout: bool = False) -> dict[str, Any]:
    """Get a single finding by hash_id, scanning the plan-findings file set.

    A hash that is absent from that file set but present in a sibling store
    (``qgate-*.jsonl`` / ``assessments.jsonl``) returns
    ``error: finding_in_other_store`` naming the store and the verb that owns it,
    rather than a bare not-found for a record that demonstrably exists.
    """
    store = resolve_findings_store(plan_id, any_checkout=any_checkout)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    for path in _list_finding_files_in(store):
        for record in read_jsonl(path):
            if record.get('hash_id') == hash_id:
                return {'status': 'success', **record, **store_state_fields(store)}
    return _not_found(plan_id, store, hash_id, 'Finding')


def _normalize_commit_sha(commit_sha: str | None) -> str | None:
    """Return ``commit_sha`` lower-cased, or ``None`` when it is not a commit id.

    A commit id here is 7 to 40 hexadecimal characters: the short form git prints
    by default up to the full SHA-1. Anything else — empty, a ref name, a
    leading ``-`` — is not stored.
    """
    candidate = (commit_sha or '').strip().lower()
    return candidate if _COMMIT_SHA_RE.match(candidate) else None


def _fix_stamp_reset(parent: dict[str, Any], fix_task_number: int | None) -> dict[str, Any]:
    """Return the fix-stamp fields a resolution CHANGE writes onto ``parent``.

    The fix commit and the owning fix task describe ONE ``fixed`` disposition. A
    changed resolution ends that disposition, so both are reset: the commit to
    ``None`` and the task to the caller's ``fix_task_number`` (``None`` for an
    inline fix, and for every resolution other than ``fixed``). A record that
    carries neither field and gets no task number is left without them.
    """
    reset: dict[str, Any] = {}
    if parent.get(FIX_COMMIT_FIELD) is not None:
        reset[FIX_COMMIT_FIELD] = None
    if fix_task_number is not None or parent.get(FIX_TASK_FIELD) is not None:
        reset[FIX_TASK_FIELD] = fix_task_number
    return reset


def resolve_finding(
    plan_id: str,
    hash_id: str,
    resolution: str,
    detail: str | None = None,
    fix_task_number: int | None = None,
) -> dict[str, Any]:
    """Resolve a finding (locates the per-type file by hash_id).

    ``fix_task_number`` names the fix task that owns the fix of a ``fixed``
    finding; it is stored as ``fix_task_number`` and is what
    :func:`stamp_fix_commit` selects on. It is refused on every other resolution.
    A finding that becomes ``fixed`` without it is an inline fix: it has no task.

    Changing a finding's resolution clears its fix-commit stamp and its fix-task
    number, on the same terms as the ``responded`` marker below: the stamp says
    which commit carries THIS disposition's fix, so it does not survive a
    different disposition. A re-resolve to ``fixed`` under a different fix task
    clears the commit too, because the stamped commit belonged to the other task.

    A re-resolve of a ``fixed`` finding to ``fixed`` that names NO task is an
    unchanged disposition — a reworded reply — and changes neither field: a
    task-owned fix stays owned by its task and keeps its commit stamp. The absent
    argument is read as "no task named", never as "make this an inline fix". A
    task fix becomes an inline one only through a resolution change in between.

    Relational integrity backstop: a ``resolution_detail``
    is only ever written keyed to a ``hash_id`` that resolves to an existing parent
    record. The parent's existence is asserted BEFORE any write, so a mis-keyed detail
    can never be attached to — or silently create — a phantom record. The subsequent
    :func:`_update_in_finding_files` pass matches solely on ``hash_id`` within the
    plan-findings file set, so the resolution fields and the detail land on the same
    first-class record together — and, because that file set is the SAME one the
    ``get_finding`` precondition scans, the write can no longer reach a record the
    precondition never checked.

    The check-then-act window across the two file reads is unchanged in width by
    this narrowing: it neither opens nor closes it. See the TOCTOU mitigation menu
    in ``ref-code-quality/standards/code-organization.md``.
    """
    if resolution not in RESOLUTIONS:
        return {'status': 'error', 'message': f'Invalid resolution: {resolution}. Must be one of {RESOLUTIONS}'}

    if fix_task_number is not None and resolution != FIXED_RESOLUTION:
        return {
            'status': 'error',
            'error': 'fix_task_number_requires_fixed',
            'message': (
                f'A fix-task number is accepted only with resolution {FIXED_RESOLUTION}; '
                f'got resolution {resolution} with fix task {fix_task_number}'
            ),
        }

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    parent = get_finding(plan_id, hash_id)
    if not parent or parent.get('status') != 'success':
        return _not_found(plan_id, store, hash_id, 'Finding')

    updates: dict[str, Any] = {'resolution': resolution}
    if detail:
        updates['resolution_detail'] = detail

    fix_task_changed = fix_task_number is not None and parent.get(FIX_TASK_FIELD) != fix_task_number
    if parent.get('resolution') != resolution or fix_task_changed:
        updates.update(_fix_stamp_reset(parent, fix_task_number))

    # Invalidate a stale provider-transmission marker. A finding that was already
    # transmitted to its provider carries ``responded`` (see
    # ``mark_finding_responded``). Re-resolving it to a DIFFERENT disposition — a new
    # resolution, or a new reply body — means the reviewer was told the OLD decision,
    # so the new one must be transmittable again; clear the marker in the same write
    # that changes the disposition. An unchanged re-resolve (an idempotent no-op)
    # leaves the marker intact, so an already-sent reply is not needlessly re-sent.
    # This is what makes the RESPOND idempotency a per-(finding, disposition) key
    # rather than a permanent suppression, and it holds for every provider that reads
    # the marker (GitHub, Sonar) without either provider re-implementing it.
    if parent.get('responded'):
        resolution_changed = parent.get('resolution') != resolution
        detail_changed = bool(detail) and parent.get('resolution_detail') != detail
        if resolution_changed or detail_changed:
            updates['responded'] = False
            updates['responded_at'] = None

    if _update_in_finding_files(store, hash_id, updates):
        result: dict[str, Any] = {'status': 'success', 'hash_id': hash_id, 'resolution': resolution}
        if fix_task_number is not None:
            result[FIX_TASK_FIELD] = fix_task_number
        return {**result, **store_state_fields(store)}
    return _not_found(plan_id, store, hash_id, 'Finding')


def stamp_fix_commit(
    plan_id: str,
    commit_sha: str,
    fix_task_number: int | None = None,
    hash_id: str | None = None,
) -> dict[str, Any]:
    """Stamp the commit that carries the fix onto ``fixed`` findings.

    Exactly one selector is given:

    - ``fix_task_number`` — every ``fixed`` finding whose ``fix_task_number`` is
      that task. This is the form for a fix a task produced.
    - ``hash_id`` — that one finding, which must be ``fixed``. This is the form
      for an inline fix, which has no task to select on.

    The stamp is the finding's ``fix_commit_sha``. It records which commit the
    caller says carries the fix and nothing more: whether that commit is on the
    pull request is decided by the reader, at the time it reads. Stamping again
    replaces the value, which is what a rewritten history needs — after a rebase
    the earlier commit id names nothing on the branch.

    A selector that matches no ``fixed`` finding is reported, not hidden: the
    by-task form returns ``stamped_count: 0`` over a store that was read, and the
    by-finding form returns ``error: finding_not_fixed`` for a finding whose
    resolution is something else. A by-task query the store refuses is returned
    as that refusal, with nothing stamped.
    """
    normalized = _normalize_commit_sha(commit_sha)
    if normalized is None:
        return {
            'status': 'error',
            'error': 'invalid_commit_sha',
            'message': f'Invalid commit id: {commit_sha!r}. Must be 7 to 40 hexadecimal characters',
        }

    if (fix_task_number is None) == (hash_id is None):
        return {
            'status': 'error',
            'error': 'fix_stamp_selector_required',
            'message': 'Give exactly one selector: the fix-task number, or the finding hash id',
        }

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    if hash_id is not None:
        parent = get_finding(plan_id, hash_id)
        if not parent or parent.get('status') != 'success':
            return _not_found(plan_id, store, hash_id, 'Finding')
        if parent.get('resolution') != FIXED_RESOLUTION:
            return {
                'status': 'error',
                'error': 'finding_not_fixed',
                'hash_id': hash_id,
                'resolution': parent.get('resolution'),
                'message': (
                    f'Finding {hash_id} has resolution {parent.get("resolution")}, not '
                    f'{FIXED_RESOLUTION}; a fix commit is stamped only on a fixed finding'
                ),
                **store_state_fields(store),
            }
        targets = [hash_id]
    else:
        # A refusal payload carries no ``findings`` key, so the query status is read
        # before the list is: the refusal is returned unchanged and nothing is stamped.
        queried = query_findings(plan_id)
        if queried.get('status') != 'success':
            return queried
        targets = [
            str(record['hash_id'])
            for record in queried['findings']
            if record.get('resolution') == FIXED_RESOLUTION and record.get(FIX_TASK_FIELD) == fix_task_number
        ]

    stamped = [target for target in targets if _update_in_finding_files(store, target, {FIX_COMMIT_FIELD: normalized})]

    return {
        'status': 'success',
        'commit_sha': normalized,
        'selector': 'hash_id' if hash_id is not None else FIX_TASK_FIELD,
        'stamped_count': len(stamped),
        'hash_ids': stamped,
        **store_state_fields(store),
    }


#: The finding type whose ``detail`` carries a pull-request provenance stamp.
PR_COMMENT_FINDING_TYPE = 'pr-comment'
#: The provenance stamp a ``pr-comment`` finding's ``detail`` carries as its FIRST
#: line — the same shape the producer writes and ``review_completeness`` reads.
_PR_NUMBER_DETAIL = re.compile(r'\Apr_number:[ \t]*(?P<id>[0-9]+)[ \t]*(?:\n|\Z)')
#: The same shape ANYWHERE in the detail. Used only by the stamp verb's conflict scan:
#: a ``pr_number:`` line below the head is ambiguous text, and stamping over it would
#: leave two numbers in one row.
_PR_NUMBER_ANYWHERE = re.compile(r'pr_number:[ \t]*(?P<id>[0-9]+)[ \t]*(?:\n|\Z)')


def stamp_finding_pr_number(plan_id: str, hash_id: str, pr_number: int) -> dict[str, Any]:
    """Stamp the pull request a stored ``pr-comment`` finding belongs to.

    A plan's findings store is PLAN-scoped, so a plan that works several pull
    requests keeps every earlier PR's rows. A consumer asking about ONE pull request
    places a row by the ``pr_number:`` line at the HEAD of its ``detail``; a row
    written before the producer stamped one carries no origin and is reported as
    unscoped rather than guessed. This verb is the mutation of that provenance: a
    resolution changes a finding's disposition and leaves its origin untouched, so no
    disposition can clear an unplaced row.

    The stamp is written as the FIRST ``detail`` line in the producer's own shape
    (``pr_number: N``); the rest of the detail is preserved verbatim.

    Refusals, each leaving the record byte-identical:

    - a hash that names no finding is ``finding_not_found`` (or the sibling-store
      identification ``_not_found`` returns);
    - a finding that is not a ``pr-comment`` row is ``not_pr_comment``;
    - a row already stamped with a DIFFERENT number is ``pr_number_conflict`` — the
      verb places an unplaced row, it never rewrites one PR's finding as another's;
    - a row whose ``pr_number:`` line sits BELOW the head is also ``pr_number_conflict``
      whatever its number: the readers only parse the head, so stamping over it would
      leave two origins in one row;
    - a row already stamped with the SAME number AT THE HEAD answers ``outcome: unchanged``.
    """
    if isinstance(pr_number, bool) or not isinstance(pr_number, int) or pr_number <= 0:
        return {
            'status': 'error',
            'error': 'invalid_pr_number',
            'message': f'Invalid pull-request number: {pr_number!r}. Must be a positive integer',
        }
    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    parent = get_finding(plan_id, hash_id)
    if not parent or parent.get('status') != 'success':
        return _not_found(plan_id, store, hash_id, 'Finding')
    if parent.get('type') != PR_COMMENT_FINDING_TYPE:
        return {
            'status': 'error',
            'error': 'not_pr_comment',
            'hash_id': hash_id,
            'type': parent.get('type'),
            'message': (
                f'Finding {hash_id} is a {parent.get("type")!r} row, not a '
                f'{PR_COMMENT_FINDING_TYPE} row; a pull-request stamp is provenance only a '
                f'{PR_COMMENT_FINDING_TYPE} finding carries'
            ),
            **store_state_fields(store),
        }

    detail = str(parent.get('detail') or '')
    # Scan the WHOLE detail, not just the head: a ``pr_number:`` line anywhere means
    # the row already carries provenance. At the head it is the stamp readers parse;
    # anywhere else it is ambiguous text this verb must not stamp on top of, because
    # the readers would then see the new head line while the row still records the
    # old number below it.
    existing = _PR_NUMBER_ANYWHERE.search(detail)
    if existing is not None:
        if existing.start() == 0 and existing.group('id') == str(pr_number):
            return {
                'status': 'success',
                'hash_id': hash_id,
                'pr_number': pr_number,
                'outcome': 'unchanged',
                **store_state_fields(store),
            }
        return {
            'status': 'error',
            'error': 'pr_number_conflict',
            'hash_id': hash_id,
            'existing_pr_number': int(existing.group('id')),
            'message': (
                f'Finding {hash_id} already carries a pr_number line for pull request '
                f'{existing.group("id")}{" (not at the head)" if existing.start() else ""}; '
                f'refusing to restamp it as {pr_number} — a provenance stamp is written once'
            ),
            **store_state_fields(store),
        }

    stamped_detail = f'pr_number: {pr_number}\n{detail}'
    if not _update_in_finding_files(store, hash_id, {'detail': stamped_detail}):
        return _not_found(plan_id, store, hash_id, 'Finding')
    return {
        'status': 'success',
        'hash_id': hash_id,
        'pr_number': pr_number,
        'outcome': 'stamped',
        **store_state_fields(store),
    }


def resolve_findings_by_type(
    plan_id: str,
    finding_types: tuple[str, ...] | list[str],
    to_resolution: str,
    detail: str | None = None,
    from_resolution: str = 'pending',
    *,
    exclude_rule: str | None = None,
) -> dict[str, Any]:
    """Bulk-resolve all findings of the given types in a single call.

    Selects every plan-scoped finding whose ``type`` is in ``finding_types`` AND
    whose current ``resolution`` equals ``from_resolution``, then resolves each to
    ``to_resolution`` (optionally stamping ``resolution_detail`` with ``detail``).
    This is the typed bulk counterpart of the hash-id-scoped ``resolve_finding``.

    ``exclude_rule`` narrows the selection by leaving out records filed under that
    rule. The build reconciler passes the cap summary's rule because a summary
    covers several finding types at once and may be cleared only when a run was
    entitled to clear every one of them — a decision that type alone cannot make.

    Returns ``{'status': 'success', 'resolved_count': N, 'hash_ids': [...]}`` on
    success, or the canonical ``{'status': 'error', 'message': ...}`` shape when
    ``to_resolution`` is not a valid resolution value.
    """
    if to_resolution not in RESOLUTIONS:
        return {'status': 'error', 'message': f'Invalid resolution: {to_resolution}. Must be one of {RESOLUTIONS}'}

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    type_set = set(finding_types)
    records, corrupt_files = _scan_finding_records(store)
    matched = [
        r
        for r in records
        if r.get('type') in type_set
        and r.get('resolution') == from_resolution
        and (exclude_rule is None or r.get('rule') != exclude_rule)
    ]

    resolved_hash_ids, rejected_count = _apply_bulk_resolution(store, matched, to_resolution, detail, from_resolution)

    return {
        'status': 'success',
        'resolved_count': len(resolved_hash_ids),
        'rejected_count': rejected_count,
        'corrupt_files': corrupt_files,
        'hash_ids': resolved_hash_ids,
        **store_state_fields(store),
    }


def bulk_resolve_findings(
    plan_id: str,
    producer: str | None,
    category: str | None,
    to_resolution: str,
    detail: str | None = None,
    finding_type: str | None = None,
    from_resolution: str = 'pending',
) -> dict[str, Any]:
    """Bulk-resolve the pending findings of one producer and one category.

    ``producer`` selects the finding's ``module`` field — for a build finding,
    the tool that filed it — and ``category`` selects its ``rule`` field, the
    category the producer filed it under. Both are required: a selector naming
    neither would resolve findings of every producer and category, so an empty
    or blank selector is refused as ``empty_selector`` and nothing is written.
    ``finding_type`` narrows the selection further when supplied.

    Only records still at ``from_resolution`` (``pending`` by default) are
    resolved; a match already carrying another disposition is counted in the
    population and left untouched. A target EQUAL to the source state is refused
    as ``redundant_resolution``: writing ``pending`` over pending records changes
    nothing, yet every successful write would count as a resolution and could
    stamp a detail onto a finding whose disposition never moved. ``producer`` and
    ``category`` are compared to the stored values exactly as supplied — the blank
    check strips, the match does not, so a padded selector never resolves a
    record the caller did not name. The result states the resolved count beside
    the population it was drawn from — ``matched_count`` (every record the
    selector named, whatever its resolution) and ``pending_count`` (the pending
    subset). When nothing resolved, ``empty_reason`` names why — ``none_matched``,
    ``none_pending``, or ``resolve_failed`` when every pending write was rejected
    — never a bare zero.
    """
    if not (producer or '').strip() or not (category or '').strip():
        return {
            'status': 'error',
            'error': 'empty_selector',
            'message': (
                'bulk-resolve requires both a producer and a category: a selector naming '
                'neither would resolve findings of every producer and category'
            ),
        }
    producer_value = str(producer)
    category_value = str(category)

    if to_resolution not in RESOLUTIONS:
        return {'status': 'error', 'message': f'Invalid resolution: {to_resolution}. Must be one of {RESOLUTIONS}'}

    if to_resolution == from_resolution:
        return {
            'status': 'error',
            'error': 'redundant_resolution',
            'message': (
                f'bulk-resolve refuses to write {to_resolution!r} over records that are already '
                f'{from_resolution!r}: the disposition would not change, so nothing is written'
            ),
        }

    if finding_type is not None and finding_type not in FINDING_TYPES:
        return {'status': 'error', 'message': f'Invalid finding type: {finding_type}. Must be one of {FINDING_TYPES}'}

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    records, corrupt_files = _scan_finding_records(store)
    matched = [
        record
        for record in records
        if record.get('module') == producer_value
        and record.get('rule') == category_value
        and (finding_type is None or record.get('type') == finding_type)
    ]
    pending = [record for record in matched if record.get('resolution') == from_resolution]

    resolved_hash_ids, rejected_count = _apply_bulk_resolution(store, pending, to_resolution, detail, from_resolution)
    resolved_count = len(resolved_hash_ids)
    if resolved_count:
        empty_reason: str | None = None
    elif not matched:
        empty_reason = 'none_matched'
    elif not pending:
        empty_reason = 'none_pending'
    else:
        empty_reason = 'resolve_failed'

    return {
        'status': 'success',
        'resolved_count': resolved_count,
        'rejected_count': rejected_count,
        'corrupt_files': corrupt_files,
        'matched_count': len(matched),
        'pending_count': len(pending),
        'empty_reason': empty_reason,
        'hash_ids': resolved_hash_ids,
        **store_state_fields(store),
    }


def _scan_finding_records(store: FindingsStore) -> tuple[list[dict[str, Any]], list[str]]:
    """Read every plan-findings record, surviving one unreadable file.

    The selection scan behind the bulk resolvers must not let a corrupt sibling
    file swallow the records it CAN read: a malformed line in ``lint-issue.jsonl``
    would otherwise abort a merge-resolve of healthy ``build-error.jsonl`` rows.
    The unreadable files are returned by name so the caller reports them rather
    than silently treating their contents as absent.
    """
    records: list[dict[str, Any]] = []
    corrupt: list[str] = []
    for path in _list_finding_files_in(store):
        try:
            records.extend(read_jsonl(path))
        except (OSError, ValueError):
            corrupt.append(path.name)
    return records, corrupt


def _apply_bulk_resolution(
    store: FindingsStore,
    records: list[dict[str, Any]],
    to_resolution: str,
    detail: str | None,
    from_resolution: str,
) -> tuple[list[str], int]:
    """Write ``to_resolution`` onto every record; return (hash ids written, rejected count).

    The one home of the bulk-resolve write, shared by the typed bulk resolve and
    the producer-and-category bulk resolve: a bulk resolve re-decides
    dispositions exactly as ``resolve_finding`` does, so it must invalidate a
    stale provider-transmission marker on the SAME terms — the
    ``(finding, disposition)`` idempotency key must hold no matter which resolve
    entry point re-decided the finding. ``resolution`` changes uniformly (every
    record passed in already carries ``from_resolution``); the reply body is
    compared per record. A bulk resolve names no fix task, so a changed
    resolution leaves no fix stamp behind.

    A write that fails for ONE record — a read-only file, a malformed line in the
    target's store — is counted as rejected and the loop continues, so a partial
    run still reports the records it did change instead of losing them to an
    exception. The caller turns "every write rejected" into ``resolve_failed``.
    """
    base_updates: dict[str, Any] = {'resolution': to_resolution}
    if detail:
        base_updates['resolution_detail'] = detail
    resolution_changed = to_resolution != from_resolution
    resolved_hash_ids: list[str] = []
    rejected = 0
    for record in records:
        hash_id = record['hash_id']
        updates = dict(base_updates)
        if resolution_changed:
            updates.update(_fix_stamp_reset(record, None))
        if record.get('responded'):
            detail_changed = bool(detail) and record.get('resolution_detail') != detail
            if resolution_changed or detail_changed:
                updates['responded'] = False
                updates['responded_at'] = None
        path = _store_findings_path(store, record['type'])
        try:
            written = update_jsonl(path, hash_id, updates)
        except (OSError, ValueError):
            # A write the store cannot perform (permissions, a corrupt sibling
            # line) is a rejected record, not a reason to lose the whole batch.
            written = False
        if written:
            resolved_hash_ids.append(hash_id)
        else:
            rejected += 1
    return resolved_hash_ids, rejected


def promote_finding(
    plan_id: str,
    hash_id: str,
    promoted_to: str,
) -> dict[str, Any]:
    """Mark a finding as promoted (locates the per-type file by hash_id).

    Scoped to the PLAN-FINDINGS file set. It previously wrote through a
    directory-wide glob, so a Q-Gate or assessment hash was silently stamped with
    ``promoted`` / ``promoted_to`` — fields those record kinds do not carry — and
    reported ``status: success``. Such a hash is now identified and refused with
    ``error: finding_in_other_store``, leaving the target record byte-identical.
    """
    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    updates = {'promoted': True, 'promoted_to': promoted_to}

    if _update_in_finding_files(store, hash_id, updates):
        return {
            'status': 'success',
            'hash_id': hash_id,
            'promoted_to': promoted_to,
            **store_state_fields(store),
        }
    return _not_found(plan_id, store, hash_id, 'Finding')


def mark_finding_responded(
    plan_id: str,
    hash_id: str,
) -> dict[str, Any]:
    """Stamp a finding as having had its provider response transmitted.

    Idempotency marker for the RESPOND verb across every provider's
    ``post_responses`` (``sonar.py`` server-side dismissal, ``github_pr.py`` PR
    thread-reply / batched comment): after a successful transmission, record
    ``responded=True`` plus a ``responded_at`` UTC timestamp keyed to the finding's
    ``hash_id``. A subsequent ``post_responses`` pass observes the marker and skips
    the finding instead of re-transmitting the same disposition. The marker is
    cleared by ``resolve_finding`` when the finding's disposition changes, so a
    re-decided disposition is transmittable again — the guard is a per-``(finding,
    disposition)`` key, not a permanent suppression. Locates the per-type file by
    ``hash_id`` within the PLAN-FINDINGS file set, so a Q-Gate or assessment hash
    is identified and refused rather than stamped with a marker its record kind
    does not carry.
    """
    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    updates: dict[str, Any] = {'responded': True, 'responded_at': timestamp()}

    if _update_in_finding_files(store, hash_id, updates):
        return {'status': 'success', 'hash_id': hash_id, **store_state_fields(store)}
    return _not_found(plan_id, store, hash_id, 'Finding')


def update_finding_text(
    plan_id: str,
    hash_id: str,
    *,
    detail: str,
    raw_input: dict[str, Any],
    reviewed_commit_sha: str | None = None,
    raw_input_max_bytes: int = DEFAULT_RAW_INPUT_MAX_BYTES,
) -> dict[str, Any]:
    """Rewrite a finding's TEXT in place, reopening a resolved one whose text changed.

    The update path for a source the producer re-reads with new content under the
    same identity — a bot comment edited in place. The source is the same, so the
    finding is the same: one record is updated, never a second one filed. What the
    update writes depends on the stored resolution and on whether the quarantined
    text actually moved (the new ``raw_input`` is re-quarantined under the same
    per-field byte cap ``add_finding`` applies, then compared with the stored
    ``raw_input`` — the post-cap forms, so a cap-truncated body compares equal to
    itself):

    - **pending** (``outcome: updated``) — ``detail``, ``raw_input`` and, when
      given, ``reviewed_commit_sha`` are replaced; the finding stays pending and
      carries the new text into the next ``ingest`` pass and triage.
    - **resolved, text changed** (``outcome: reopened``) — the same three fields
      are replaced AND the finding is reset to ``pending``: ``resolution_detail``
      is cleared, the fix stamp is cleared on the terms :func:`resolve_finding`
      applies to a resolution change, and a ``responded`` marker is cleared, so the
      new content is ingested, triaged and answered as what it is — content no
      disposition has covered yet.
    - **resolved, text identical** (``outcome: kept_resolved``) — a re-post, or an
      edit that moved only the edit term. Only ``detail`` is replaced (it carries
      the new edit term, which matches the unchanged text); the resolution, its
      disposition, the fix stamp, the ``responded`` marker, the stored text and the
      ``reviewed_commit_sha`` are all left exactly as stored.

    ``reviewed_commit_sha`` IS THE ANCHOR OF THE STORED DISPOSITION, so it moves only
    together with the disposition it anchors. Phase-6-finalize Step 3 item 7c looks
    for an unstamped inline fix in the commits AFTER a ``fixed`` finding's
    ``reviewed_commit_sha``; moving that anchor past the inline-fix commit while the
    ``fixed`` disposition stayed would strand the fix's reply, held forever. So the
    anchor is written only where no disposition survives the update — a pending
    finding (not yet decided) and a reopened one (its disposition was just cleared,
    so the next fix is made after the new anchor) — and never where the resolution
    is kept.

    REFUSES text that quarantines to nothing — an absent or empty ``raw_input``, or
    every field empty or clipped to nothing but the truncation marker (a body
    wholly over a non-positive cap). Recording the new ``detail`` (and with it the
    new edit term) over the old text would pair a term naming the new content with
    a body that still holds the old, and clearing the body instead would erase the
    only text the finding was triaged on. The refusal is ``error:
    raw_input_empty`` and leaves the record byte-identical, so the next fetch of the
    same comment meets the same mismatch rather than a silently stale pairing.

    Scoped to the PLAN-FINDINGS file set like the other write verbs, so a Q-Gate or
    assessment hash is identified and refused rather than rewritten.
    """
    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    parent = get_finding(plan_id, hash_id)
    if not parent or parent.get('status') != 'success':
        return _not_found(plan_id, store, hash_id, 'Finding')

    quarantined, original_lengths = _quarantine_raw_input_with_lengths(raw_input, raw_input_max_bytes)
    if not _carries_text(quarantined):
        return {
            'status': 'error',
            'error': 'raw_input_empty',
            'hash_id': hash_id,
            'message': (
                f'Finding {hash_id} was not updated: the new raw_input quarantines to no text, '
                'so the stored text and its edit term are kept as they are'
            ),
            **store_state_fields(store),
        }

    resolution = parent.get('resolution')
    text_changed = quarantined != (parent.get('raw_input') or None)
    updates: dict[str, Any] = {'detail': detail}
    if resolution == 'pending':
        outcome = 'updated'
    elif text_changed:
        outcome = 'reopened'
        updates.update({'resolution': 'pending', 'resolution_detail': None})
        updates.update(_fix_stamp_reset(parent, None))
        if parent.get('responded'):
            updates['responded'] = False
            updates['responded_at'] = None
    else:
        outcome = 'kept_resolved'

    if outcome != 'kept_resolved':
        updates['raw_input'] = quarantined
        # Always REPLACE the map, so a replacement that now fits clears an earlier
        # cut's true length instead of leaving it to over-report truncation.
        updates['raw_input_original_lengths'] = original_lengths
        if reviewed_commit_sha:
            updates['reviewed_commit_sha'] = reviewed_commit_sha

    if _update_in_finding_files(store, hash_id, updates):
        return {
            'status': 'success',
            'hash_id': hash_id,
            'outcome': outcome,
            'resolution': updates.get('resolution', resolution),
            **store_state_fields(store),
        }
    return _not_found(plan_id, store, hash_id, 'Finding')


def _carries_text(quarantined: dict[str, str] | None) -> bool:
    """Return whether any quarantined field kept text beyond the truncation marker.

    A field clipped by a non-positive cap holds the marker alone, which records
    that something was cut and nothing of what it was.
    """
    if not quarantined:
        return False
    return any(value and value != RAW_INPUT_TRUNCATION_MARKER for value in quarantined.values())


# --- Q-Gate Findings ---


def _find_by_title_and_discriminator(
    path: Path,
    title: str,
    discriminator: str,
) -> dict[str, Any] | None:
    """Find a Q-Gate record matching BOTH title AND content discriminator.

    The dedup key is the (title, discriminator) pair — never the title alone — so a
    same-class-different-subject finding (same bare-``defect_class`` title, different
    content) is treated as a distinct finding and can never reopen an unrelated
    resolved record.
    """
    for record in read_jsonl(path):
        if record.get('title') == title and record.get('content_discriminator') == discriminator:
            return record
    return None


def _reopen_qgate_record(
    qgate_path: Any,
    existing: dict[str, Any],
    phase: str,
    store: Any,
    iteration: int | None,
    *,
    reopened_by: str,
) -> dict[str, Any]:
    """Return a matched resolved record to ``pending``, keeping its prior disposition.

    ``reopened_by`` names the trigger and travels on the result so a caller can tell
    the two apart: ``observation`` (an identical re-file of a finding a loop-back
    round resolved ``taken_into_account`` by its rule key — it still blocks, so it is
    pending again) and ``opt_in`` (a caller passing ``--reopen`` against a ``fixed``
    record). An observation alone does NOT reopen a ``taken_into_account`` record an
    operator Hold wrote: such a record carries no ``resolution_source: rule`` marker,
    so it is kept and the caller reports why.

    The prior resolution, detail and timestamp move into the record's ``history``
    instead of being nulled, so the disposition the re-detection overrides stays
    readable. The caller's ``iteration`` is stored on the record when one is
    supplied, so the re-armed finding carries the re-detection iteration.
    """
    prior = {
        'resolution': existing.get('resolution'),
        'resolution_detail': existing.get('resolution_detail'),
        'resolution_timestamp': existing.get('resolution_timestamp'),
        'timestamp': existing.get('timestamp'),
    }
    history = list(existing.get('history') or [])
    history.append(prior)
    reobserved_count = int(existing.get('reobserved_count', 0) or 0) + 1
    reopen_updates: dict[str, Any] = {
        'resolution': 'pending',
        'resolution_detail': None,
        'resolution_timestamp': None,
        'resolution_source': None,
        'history': history,
        'reobserved_count': reobserved_count,
    }
    if iteration is not None:
        reopen_updates['iteration'] = iteration
    update_jsonl(qgate_path, existing['hash_id'], reopen_updates)
    reopened: dict[str, Any] = {
        'status': 'reopened',
        'hash_id': existing['hash_id'],
        'phase': phase,
        'resolution': 'pending',
        'previous_resolution': str(existing.get('resolution') or ''),
        'reopened_by': reopened_by,
        'history': history,
        'reobserved_count': reobserved_count,
        **store_state_fields(store),
    }
    if iteration is not None:
        reopened['iteration'] = iteration
    return reopened


def add_qgate_finding(
    plan_id: str,
    phase: str,
    source: str,
    finding_type: str,
    title: str,
    detail: str,
    file_path: str | None = None,
    component: str | None = None,
    severity: str | None = None,
    iteration: int | None = None,
    rule: str | None = None,
    raw_input: dict[str, Any] | None = None,
    raw_input_max_bytes: int = DEFAULT_RAW_INPUT_MAX_BYTES,
    reopen: bool = False,
) -> dict[str, Any]:
    """Add a Q-Gate finding for a specific phase.

    Dedup folds a content discriminator (a stable hash of ``detail`` + ``file_path`` +
    ``rule``) into the key so a bare-``defect_class`` title collision alone can never
    reopen an unrelated resolved finding, while an intended same-defect merge across
    iterations (same title AND same discriminator) still collapses. Untrusted free-text
    supplied via ``raw_input`` is quarantined under ``raw_input.{field}`` with a per-field
    byte cap.

    Returns a dict whose ``status`` is one of ``success``, ``deduplicated``,
    ``kept``, ``reopened`` or ``error``. A ``status`` outside :data:`QGATE_PERSIST_OK` (i.e.
    ``error``) means **the record is not in the store** and MUST NOT be conflated
    with the benign no-op outcomes ``deduplicated`` and ``kept``, both of
    which do leave the finding present. Callers test membership in
    :data:`QGATE_PERSIST_OK`, never ``status == 'success'``.

    A matched resolved record is handled by disposition:

    * ``taken_into_account`` recorded by a loop-back round's rule-keyed resolution
      (``resolution_source: rule``) — the review's own "superseded by a later
      round" disposition. An identical re-file is an OBSERVATION that the finding
      still blocks, so the record returns to ``pending`` (``status: reopened``,
      ``reopened_by: observation``). This is what lets a full loop-back round
      re-file what still blocks and still be acceptable. A ``taken_into_account``
      record an operator Hold wrote through ``resolve_qgate_finding`` carries no
      source and is kept like any other operator decision.
    * ``fixed`` with ``reopen`` — re-armed (``status: reopened``,
      ``reopened_by: opt_in``); without the opt-in it is kept.
    * any other disposition (``accepted``, ``rejected``, ``suppressed``) — kept,
      because an observation alone never re-arms an operator decision. The result
      carries ``not_reopened: <resolution>``, so a caller that asked for a reopen
      can tell why it did not get one, rather than reading a bare ``kept``.

    ``reopen`` is the opt-in that re-arms the Q-Gate for a re-detected defect
    the store had recorded as ``fixed``: only a matched record whose resolution
    is ``fixed`` reopens through the opt-in. A reopen stores the
    caller's ``iteration`` on the record when one is supplied, so the re-armed
    finding carries the re-detection iteration rather than the iteration the
    prior disposition was recorded under. The prior
    resolution, detail and timestamp move into the record's ``history`` instead
    of being nulled, so the disposition the re-detection overrides stays
    readable. A ``fixed`` record re-observed without the opt-in is kept; a
    ``taken_into_account`` record resolved by a loop-back round reopens with or
    without the opt-in; any other non-``fixed`` resolution re-observed with the
    opt-in is kept.

    REFUSES against an absent plan directory, for the same reason
    :func:`add_finding` does: the terminal ``append_jsonl`` would mkdir the whole
    chain and manufacture a phantom store. The refusal is an ``error``, which
    :data:`QGATE_PERSIST_OK` already excludes, so every caller that tests
    membership in that set treats it as not-in-store with no change at the call
    site.
    """
    if phase not in QGATE_PHASES:
        return {'status': 'error', 'message': f'Invalid Q-Gate phase: {phase}. Must be one of {QGATE_PHASES}'}

    if source not in QGATE_SOURCES:
        return {'status': 'error', 'message': f'Invalid Q-Gate source: {source}. Must be one of {QGATE_SOURCES}'}

    if finding_type not in FINDING_TYPES:
        return {'status': 'error', 'message': f'Invalid finding type: {finding_type}. Must be one of {FINDING_TYPES}'}

    if severity and severity not in SEVERITIES:
        return {'status': 'error', 'message': f'Invalid severity: {severity}. Must be one of {SEVERITIES}'}

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    # Semantic dedup by (title, content discriminator) within phase.
    discriminator = _content_discriminator(detail, file_path, rule)
    qgate_path = _store_qgate_path(store, phase)
    existing = _find_by_title_and_discriminator(qgate_path, title, discriminator)
    if existing:
        if existing['resolution'] == 'pending':
            return {
                'status': 'deduplicated',
                'hash_id': existing['hash_id'],
                'phase': phase,
                **store_state_fields(store),
            }
        resolution = str(existing.get('resolution') or '')
        # An OBSERVATION re-arms the review's OWN disposition, and only that. A
        # ``taken_into_account`` record a loop-back round resolved through its rule
        # key (``resolution_source: rule``) is the review superseding itself, so a
        # re-file of the same blocking finding reports it still blocks and the
        # record returns to pending. A ``taken_into_account`` record an operator
        # chose as a triage Hold carries no source and is KEPT: the operator's
        # decision is not the review's to re-arm. Without the re-arm the finding
        # blocks ``validate`` while being unpending in the store, and
        # ``loop-back close --accept`` refuses it with ``finding_not_pending``.
        if resolution == RESOLUTION_TAKEN_INTO_ACCOUNT and existing.get('resolution_source') == RULE_RESOLUTION_SOURCE:
            return _reopen_qgate_record(
                qgate_path,
                existing,
                phase,
                store,
                iteration,
                reopened_by='observation',
            )
        # Opt-in reopen: a re-detected defect the Q-Gate store had recorded as
        # ``fixed`` re-arms the gate only when the filing step passes the opt-in.
        # The prior resolution, detail and timestamp move into the record's
        # ``history`` instead of being nulled, so the overridden disposition stays
        # readable. A ``fixed`` record re-observed without the opt-in is kept; a
        # ``taken_into_account`` record resolved by a loop-back round reopens with or
        # without the opt-in; any other non-``fixed`` resolution re-observed with the
        # opt-in is kept.
        if reopen and resolution == FIXED_RESOLUTION:
            return _reopen_qgate_record(
                qgate_path,
                existing,
                phase,
                store,
                iteration,
                reopened_by='opt_in',
            )
        # Kept-resolution: the same title AND the same content is a genuine
        # re-detection of a resolved finding whose disposition an observation may
        # not touch — an operator Hold, an acceptance, a rejection, a suppression,
        # or a fixed record with no opt-in. Resolution, detail and timestamp are
        # kept exactly, so an unchanged re-emission never re-arms what the operator
        # decided.
        # The re-observation is recorded as a counter on the record; nothing
        # else is touched. A same-title-different-content finding never lands
        # here (it fails the discriminator match above) and is filed fresh.
        #
        # ``not_reopened`` names WHY nothing was re-armed. A bare ``kept`` cannot
        # be told apart from a no-op by a caller that asked for a reopen.
        reobserved_count = int(existing.get('reobserved_count', 0) or 0) + 1
        update_jsonl(qgate_path, existing['hash_id'], {'reobserved_count': reobserved_count})
        return {
            'status': 'kept',
            'hash_id': existing['hash_id'],
            'phase': phase,
            'resolution': resolution,
            'not_reopened': resolution,
            'reopen_requested': reopen,
            'reobserved_count': reobserved_count,
            **store_state_fields(store),
        }

    hash_id = generate_hash_id()
    record: dict[str, Any] = {
        'hash_id': hash_id,
        'timestamp': timestamp(),
        'phase': phase,
        'source': source,
        'type': finding_type,
        'title': title,
        'detail': detail,
        'content_discriminator': discriminator,
        'resolution': 'pending',
        'resolution_detail': None,
        'resolution_timestamp': None,
    }

    if iteration is not None:
        record['iteration'] = iteration
    if file_path:
        record['file_path'] = file_path
    if component:
        record['component'] = component
    if severity:
        record['severity'] = severity
    if rule:
        record['rule'] = rule

    quarantined, original_lengths = _quarantine_raw_input_with_lengths(raw_input, raw_input_max_bytes)
    if quarantined:
        record['raw_input'] = quarantined
        if original_lengths:
            record['raw_input_original_lengths'] = original_lengths

    append_jsonl(qgate_path, record)

    return {'status': 'success', 'hash_id': hash_id, 'phase': phase, **store_state_fields(store)}


def add_qgate_finding_checked(
    plan_id: str,
    phase: str,
    source: str,
    finding_type: str,
    title: str,
    detail: str,
    **kwargs: Any,
) -> tuple[str | None, dict[str, str] | None]:
    """Call :func:`add_qgate_finding` and partition its outcome for a caller whose
    finding IS the primary output — one that must never fold a rejected persist
    into a benign-looking zero.

    Every ``fetch_findings`` producer (``github_pr``, ``gitlab_pr``, ``sonar``)
    files a producer-mismatch finding through this exact shape: call, then check
    membership in :data:`QGATE_PERSIST_OK`, then build a ``{title, detail,
    message}`` descriptor on rejection. Centralizing that check here removes the
    duplicated branch from each of the three callers.

    Returns ``(hash_id, None)`` when the finding reached the store, and
    ``(None, failure)`` when the primitive REJECTED it, where ``failure`` is
    ``{'title', 'detail', 'message'}`` carrying the finding's own content plus
    the primitive's rejection message.

    Carries no store guard of its own: it delegates to :func:`add_qgate_finding`,
    whose absent-plan-directory refusal is an ``error`` — already outside
    :data:`QGATE_PERSIST_OK` — so the refusal arrives here through the existing
    rejection path with the store's own message attached.
    """
    result = add_qgate_finding(plan_id, phase, source, finding_type, title, detail, **kwargs)
    if result.get('status') not in QGATE_PERSIST_OK:
        return None, {'title': title, 'detail': detail, 'message': str(result.get('message', ''))}
    return result.get('hash_id'), None


def query_qgate_findings(
    plan_id: str,
    phase: str,
    resolution: str | None = None,
    source: str | None = None,
    iteration: int | None = None,
    any_checkout: bool = False,
) -> dict[str, Any]:
    """Query Q-Gate findings for a specific phase.

    States which store the counts were computed from; an absent plan directory
    is refused rather than reported as ``total_count: 0``.
    """
    if phase not in QGATE_PHASES:
        return {'status': 'error', 'message': f'Invalid Q-Gate phase: {phase}. Must be one of {QGATE_PHASES}'}

    store = resolve_findings_store(plan_id, any_checkout=any_checkout)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    path = _store_qgate_path(store, phase)
    records = read_jsonl(path)

    filtered = _filter_records(
        records,
        exact_filters={'resolution': resolution, 'source': source, 'iteration': iteration},
    )

    return {
        'status': 'success',
        'plan_id': plan_id,
        'phase': phase,
        'total_count': len(records),
        'filtered_count': len(filtered),
        'findings': filtered,
        **store_state_fields(store),
    }


def resolve_qgate_finding(
    plan_id: str,
    phase: str,
    hash_id: str,
    resolution: str,
    detail: str | None = None,
    task_number: int | None = None,
) -> dict[str, Any]:
    """Resolve a Q-Gate finding.

    ``task_number`` carries the structured task reference: the fix task that
    owns the fix of a ``fixed`` finding. It is stored as ``fix_task_number``
    and is what the triage short-circuit matches on — a pending finding whose
    content matches a ``fixed`` record owned by a still-open task is already
    owned, so no second fix task is allocated. It is refused on every other
    resolution, mirroring :func:`resolve_finding`. A finding that becomes
    ``fixed`` without it is an inline fix: it has no task.
    """
    if phase not in QGATE_PHASES:
        return {'status': 'error', 'message': f'Invalid Q-Gate phase: {phase}. Must be one of {QGATE_PHASES}'}

    if resolution not in RESOLUTIONS:
        return {'status': 'error', 'message': f'Invalid resolution: {resolution}. Must be one of {RESOLUTIONS}'}

    if task_number is not None and resolution != FIXED_RESOLUTION:
        return {
            'status': 'error',
            'error': 'fix_task_number_requires_fixed',
            'message': (
                f'A fix-task number is accepted only with resolution {FIXED_RESOLUTION}; '
                f'got resolution {resolution} with fix task {task_number}'
            ),
        }

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    path = _store_qgate_path(store, phase)
    updates: dict[str, Any] = {
        'resolution': resolution,
        'resolution_source': None,
        'resolution_timestamp': timestamp(),
    }
    if detail:
        updates['resolution_detail'] = detail
    if task_number is not None:
        updates[FIX_TASK_FIELD] = task_number

    if update_jsonl(path, hash_id, updates):
        result: dict[str, Any] = {
            'status': 'success',
            'hash_id': hash_id,
            'phase': phase,
            'resolution': resolution,
        }
        if task_number is not None:
            result[FIX_TASK_FIELD] = task_number
        return {**result, **store_state_fields(store)}
    return {
        'status': 'error',
        'message': f'Q-Gate finding not found: {hash_id}',
        **store_state_fields(store),
    }


def resolve_qgate_findings_by_evidence(
    plan_id: str,
    phase: str,
    changed_paths: list[str],
    evidence_sha: str | None = None,
) -> dict[str, Any]:
    """Resolve pending Q-Gate findings whose file a landed fix actually touched.

    Evidence-gated batch resolution for Q-Gate findings that carry a
    ``file_path``. The ``functional-review`` and ``code-review`` steps do not use
    it: they file their findings without a ``file_path`` and resolve them by rule
    key through :func:`resolve_qgate_findings_by_rule`. This transitions a pending Q-Gate
    finding to ``fixed`` ONLY when its ``file_path`` is in ``changed_paths`` — the
    set of files a landed fix (a commit that advanced HEAD) actually touched.

    A finding whose ``file_path`` is NOT in ``changed_paths`` — or that carries no
    ``file_path`` at all — is LEFT ``pending``. This is the important direction: a
    finding marked ``fixed`` without a landed change touching its file is strictly
    worse than one left pending, so the unevidenced case is never auto-resolved.

    ``changed_paths`` is the evidence the CALLER computes and passes in (e.g.
    ``git diff --name-only {prior_anchor}..HEAD`` — the loop-back fix's own edits).
    A premature resolution — the fix touched the file but did not remove the defect
    — is self-correcting: the next review round re-surfaces the defect and
    :func:`add_qgate_finding` keeps the resolved record's recorded resolution.

    Returns ``{status, plan_id, phase, resolved[], left_pending[]}`` where each
    list carries ``{hash_id, file_path}`` entries, so the caller can report exactly
    which findings its fix evidenced and which it left for a later round.
    """
    if phase not in QGATE_PHASES:
        return {'status': 'error', 'message': f'Invalid Q-Gate phase: {phase}. Must be one of {QGATE_PHASES}'}

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    changed = {p for p in changed_paths if p}
    path = _store_qgate_path(store, phase)
    records = read_jsonl(path)
    detail_sha = evidence_sha or 'HEAD'

    resolved: list[dict[str, str]] = []
    left_pending: list[dict[str, str]] = []
    for record in records:
        if record.get('resolution') != 'pending':
            continue
        file_path = record.get('file_path')
        entry = {'hash_id': str(record.get('hash_id', '')), 'file_path': str(file_path or '')}
        if file_path and file_path in changed:
            updated = update_jsonl(
                path,
                record['hash_id'],
                {
                    'resolution': 'fixed',
                    'resolution_timestamp': timestamp(),
                    'resolution_detail': f'evidenced by landed change {detail_sha} touching {file_path}',
                },
            )
            # Only claim ``fixed`` when the write actually took. A failed
            # ``update_jsonl`` (the record vanished between the read above and this
            # write) leaves the finding ``pending`` — reporting it in ``resolved``
            # would tell the caller a resolution the store never recorded, the
            # fail-open this evidence gate exists to prevent. Report it as still
            # pending instead.
            (resolved if updated else left_pending).append(entry)
        else:
            left_pending.append(entry)

    return {
        'status': 'success',
        'plan_id': plan_id,
        'phase': phase,
        'resolved': resolved,
        'left_pending': left_pending,
        **store_state_fields(store),
    }


def resolve_qgate_findings_by_rule(
    plan_id: str,
    phase: str,
    rule: str,
    resolution: str,
    detail: str,
) -> dict[str, Any]:
    """Resolve every pending Q-Gate finding of a phase that carries a given rule key.

    The rule-keyed counterpart of :func:`resolve_qgate_findings_by_evidence`. That
    resolver keys on ``file_path``, so a finding that names no file — a producer's
    own STATE finding, which describes the producer's situation rather than a
    defect in a file — can never be resolved by it. A producer that files such
    findings under one fixed ``rule`` key resolves them all through this call once
    the state they describe no longer holds.

    The match is exact equality on ``rule``. A pending finding carrying a
    different rule, or no rule at all, is left untouched and reported in
    ``untouched`` — the key is the only selector, so a finding the caller did not
    name is never swept up alongside the ones it did.

    Every resolved record carries ``resolution_source: rule``. That marker is what
    lets a later identical re-file tell the loop-back round's own supersession
    (re-armed) from an operator Hold recorded through ``resolve_qgate_finding``
    (kept).

    Returns ``{status, plan_id, phase, rule, resolution, resolved[], untouched[]}``
    where each list carries ``{hash_id, rule}`` entries (``rule`` is the empty
    string for a finding that carries none), so the caller can report exactly
    which findings the key reached and which pending ones it left alone.
    """
    if phase not in QGATE_PHASES:
        return {'status': 'error', 'message': f'Invalid Q-Gate phase: {phase}. Must be one of {QGATE_PHASES}'}

    if resolution not in RESOLUTIONS:
        return {'status': 'error', 'message': f'Invalid resolution: {resolution}. Must be one of {RESOLUTIONS}'}

    # A blank key selects nothing meaningful: no record stores an empty rule (the
    # add path omits the field), so it would report a clean "nothing matched" for
    # a call that never named a key.
    if not rule or not rule.strip():
        return {'status': 'error', 'message': 'Invalid rule: a non-empty rule key is required'}

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    path = _store_qgate_path(store, phase)

    resolved: list[dict[str, str]] = []
    untouched: list[dict[str, str]] = []
    for record in read_jsonl(path):
        if record.get('resolution') != 'pending':
            continue
        record_rule = record.get('rule')
        entry = {'hash_id': str(record.get('hash_id', '')), 'rule': str(record_rule or '')}
        if record_rule != rule:
            untouched.append(entry)
            continue
        updated = update_jsonl(
            path,
            record['hash_id'],
            {
                'resolution': resolution,
                'resolution_source': RULE_RESOLUTION_SOURCE,
                'resolution_timestamp': timestamp(),
                'resolution_detail': detail,
            },
        )
        # Only claim the resolution when the write actually took — the same rule
        # the evidence resolver applies. A record that vanished between the read
        # and the write is reported as untouched, never as resolved.
        (resolved if updated else untouched).append(entry)

    return {
        'status': 'success',
        'plan_id': plan_id,
        'phase': phase,
        'rule': rule,
        'resolution': resolution,
        'resolved': resolved,
        'untouched': untouched,
        **store_state_fields(store),
    }


def clear_qgate_findings(
    plan_id: str,
    phase: str,
) -> dict[str, Any]:
    """Clear all Q-Gate findings for a specific phase.

    A ``cleared: 0`` is only meaningful for a store that was reached, so an
    absent plan directory is refused rather than reported as a clean zero.
    """
    if phase not in QGATE_PHASES:
        return {'status': 'error', 'message': f'Invalid Q-Gate phase: {phase}. Must be one of {QGATE_PHASES}'}

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    path = _store_qgate_path(store, phase)
    if not path.exists():
        return {'status': 'success', 'phase': phase, 'cleared': 0, **store_state_fields(store)}

    records = read_jsonl(path)
    cleared = len(records)
    path.unlink()

    return {'status': 'success', 'phase': phase, 'cleared': cleared, **store_state_fields(store)}


# --- Assessment Path Helper ---


def get_assessments_path(plan_id: str) -> Path:
    """Returns .plan/local/plans/{plan_id}/artifacts/findings/assessments.jsonl"""
    return get_findings_dir(plan_id) / 'assessments.jsonl'


# --- Assessment Operations ---


def add_assessment(
    plan_id: str,
    file_path: str,
    certainty: str,
    confidence: int,
    agent: str | None = None,
    detail: str | None = None,
    evidence: str | None = None,
) -> dict[str, Any]:
    """Add an assessment record.

    REFUSES against an absent plan directory, on the same guard as the other two
    ``add_`` surfaces: ``append_jsonl`` would otherwise mkdir the whole chain for
    a plan that exists in no checkout.
    """
    if certainty not in CERTAINTY_VALUES:
        return {'status': 'error', 'message': f'Invalid certainty: {certainty}. Must be one of {CERTAINTY_VALUES}'}

    if not 0 <= confidence <= 100:
        return {'status': 'error', 'message': f'Invalid confidence: {confidence}. Must be 0-100'}

    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    hash_id = generate_hash_id()
    record = {
        'hash_id': hash_id,
        'timestamp': timestamp(),
        'file_path': file_path,
        'certainty': certainty,
        'confidence': confidence,
    }
    if agent:
        record['agent'] = agent
    if detail:
        record['detail'] = detail
    if evidence:
        record['evidence'] = evidence

    append_jsonl(_store_assessments_path(store), record)

    return {
        'status': 'success',
        'hash_id': hash_id,
        'file_path': file_path,
        **store_state_fields(store),
    }


def query_assessments(
    plan_id: str,
    certainty: str | None = None,
    min_confidence: int | None = None,
    max_confidence: int | None = None,
    file_pattern: str | None = None,
    any_checkout: bool = False,
) -> dict[str, Any]:
    """Query assessments with filters.

    States which store the counts were computed from; an absent plan directory
    is refused rather than reported as ``total_count: 0``.
    """
    store = resolve_findings_store(plan_id, any_checkout=any_checkout)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    path = _store_assessments_path(store)
    records = read_jsonl(path)

    filtered = _filter_records(
        records,
        exact_filters={'certainty': certainty},
        file_pattern=file_pattern,
        min_confidence=min_confidence,
        max_confidence=max_confidence,
    )

    return {
        'status': 'success',
        'plan_id': plan_id,
        'total_count': len(records),
        'filtered_count': len(filtered),
        'assessments': filtered,
        'file_paths': list({r.get('file_path') for r in filtered}),
        **store_state_fields(store),
    }


def get_assessment(plan_id: str, hash_id: str, any_checkout: bool = False) -> dict[str, Any]:
    """Get a single assessment by hash_id."""
    store = resolve_findings_store(plan_id, any_checkout=any_checkout)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    path = _store_assessments_path(store)
    for record in read_jsonl(path):
        if record.get('hash_id') == hash_id:
            return {'status': 'success', **record, **store_state_fields(store)}
    return {
        'status': 'error',
        'message': f'Assessment not found: {hash_id}',
        **store_state_fields(store),
    }


def clear_assessments(
    plan_id: str,
    agent: str | None = None,
) -> dict[str, Any]:
    """Clear assessment records, optionally filtered by agent.

    A ``cleared: 0`` is only meaningful for a store that was reached, so an
    absent plan directory is refused rather than reported as a clean zero.
    """
    store = resolve_findings_store(plan_id)
    if store_unreached(store):
        return unresolved_store_error(plan_id, store)

    path = _store_assessments_path(store)
    if not path.exists():
        return {'status': 'success', 'cleared': 0, **store_state_fields(store)}

    records = read_jsonl(path)
    original_count = len(records)

    if agent:
        remaining = [r for r in records if r.get('agent') != agent]
        cleared = original_count - len(remaining)
        ensure_parent_dir(path)
        with path.open('w', encoding='utf-8') as f:
            for record in remaining:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')
    else:
        cleared = original_count
        path.unlink()

    return {'status': 'success', 'cleared': cleared, **store_state_fields(store)}
