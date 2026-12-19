#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Pre-filter, ceremony-finalize, and verification-command rule helpers.

Extracted from ``manage-execution-manifest.py``: the per-step map reads, the
candidate-narrowing pre-filters (commit/push, simplify, security-audit,
scope-gated finalize), the ceremony-finalize lane-driven selection, the
CI-provider read, and the build verification-command parser. Every function here
is log-free and calls no test-patched name; the entry re-exports them and keeps
the patched callers.

This module is also the single home of the plan-local-over-marshal per-step
declaration merge (:func:`_read_merged_phase_6_step_map`). It lives here because
the merge overlays onto :func:`_read_marshal_phase_step_map` (defined here) and
because :func:`_read_step_owned_knob` (also here) is one of the merge's two
consumers; placing it in ``_manifest_lanes`` would invert this module's existing
``_manifest_rules → _manifest_lanes`` import edge into a cycle.
"""

import json
import shlex

from _manifest_lanes import LANE_OVERRIDES, _effective_lane_tier, _lane_override_for
from _step_key_canonical import canonicalize_step_key
from constants import FILE_STATUS
from file_ops import get_marshal_path, get_plan_dir, read_json


def _read_marshal_phase_step_map(phase_key: str) -> dict[str, dict] | None:
    """Read the id-keyed step MAP for ``phase_key`` from marshal.json.

    ``phase_key`` is the marshal.json key (e.g. ``'phase-5-execute'`` or
    ``'phase-6-finalize'``). The map-field read under that key is phase-aware:
    ``phase-5-execute`` reads ``verification_steps`` while ``phase-6-finalize``
    (and any other phase) reads ``steps``.

    The on-disk serial form is the canonical keyed map:
    ``{step_id: {param: value, ...}, ...}``, with key insertion order as the
    execution order and each value the step's nested param object (``{}`` for a
    config-less step). This is the sole accepted on-disk shape — there is no
    list / dual-form tolerance.

    Returns the internal id-keyed dict (``{step_id: param-object}``, ``{}`` for
    config-less steps, prefixes preserved), or ``None`` when the marshal file is
    missing, the keys are absent, or the value is not a dict.
    """
    marshal_path = get_marshal_path()
    if not marshal_path.exists():
        return None
    try:
        data = read_json(marshal_path, default={})
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    plan = data.get('plan')
    if not isinstance(plan, dict):
        return None
    phase = plan.get(phase_key)
    if not isinstance(phase, dict):
        return None
    field = 'verification_steps' if phase_key == 'phase-5-execute' else 'steps'
    steps = phase.get(field)
    if isinstance(steps, dict):
        return {
            step_id: (params if isinstance(params, dict) else {})
            for step_id, params in steps.items()
            if isinstance(step_id, str) and step_id
        }
    return None


def _read_live_commit_and_push() -> tuple[bool | None, str]:
    """Read the plan-level ``commit_and_push`` from live marshal.json.

    Returns ``(state, unreadable_value)``. The documented default (``True``) applies
    only when the key is ABSENT; ``None`` means the value could not be read — the file
    is unreadable, a parent block is not an object, or the value is neither a bool nor
    a ``true``/``false`` string. A malformed value is a FAILED read, not the documented
    default: reading it as ``True`` let reconcile backfill push-only steps into a plan
    whose configuration nobody could read, which is the direction the local-only floor
    exists to block. ``unreadable_value`` names what failed — the ``repr`` of the value
    or a sentence describing the unreadable block — so the caller's refusal can say it.
    """
    marshal_path = get_marshal_path()
    if not marshal_path.exists():
        return None, 'marshal.json is absent'
    # `read_json(..., default={})` would turn a CORRUPT file into an empty dict, which
    # then reads as "key absent" -> True. A sentinel keeps a failed read a failed read.
    sentinel = object()
    try:
        data = read_json(marshal_path, default=sentinel)
    except (OSError, ValueError) as exc:
        return None, f'marshal.json could not be read: {exc}'
    if data is sentinel or not isinstance(data, dict):
        return None, 'marshal.json is not a JSON object'
    plan = data.get('plan')
    if 'plan' in data and not isinstance(plan, dict):
        # A present block of the wrong type is a FAILED read, not "key absent": the
        # value it would have carried is unreadable, so the caller applies the floor.
        return None, f'plan is not a JSON object: {plan!r}'
    phase = plan.get('phase-5-execute') if isinstance(plan, dict) else None
    if not isinstance(plan, dict):
        return True, ''
    if 'phase-5-execute' in plan and not isinstance(phase, dict):
        return None, f'phase-5-execute is not a JSON object: {phase!r}'
    if not isinstance(phase, dict):
        return True, ''
    if 'commit_and_push' not in phase:
        return True, ''
    value = phase['commit_and_push']
    if isinstance(value, bool):
        return value, ''
    if isinstance(value, str) and value.strip().lower() in ('true', 'false'):
        return value.strip().lower() == 'true', ''
    return None, repr(value)


def _read_marshal_phase_5_gates() -> tuple[list[str], list[str]]:
    """Read the phase-5 request/project gate declarations from marshal.json.

    The authoritative source is the enclosing ``plan.phase-5-execute`` object —
    the ``request_gates`` / ``project_gates`` siblings of ``verification_steps`` —
    NOT the id-keyed step map returned by :func:`_read_marshal_phase_step_map`
    (that map holds ``{step_id: params}`` entries, so a ``.get('request_gates')``
    on it always misses and compose stamps no gates).

    Returns the ``(request_gates, project_gates)`` string lists, filtered to
    ``str`` entries. Any missing file, malformed shape, or non-list declaration
    degrades to the empty list for that side, preserving the additive-only
    compose contract (absent inputs leave the verification list unchanged).
    """
    marshal_path = get_marshal_path()
    if not marshal_path.exists():
        return [], []
    try:
        data = read_json(marshal_path, default={})
    except (OSError, ValueError):
        return [], []
    if not isinstance(data, dict):
        return [], []
    plan = data.get('plan')
    if not isinstance(plan, dict):
        return [], []
    phase = plan.get('phase-5-execute')
    if not isinstance(phase, dict):
        return [], []
    request_raw = phase.get('request_gates', [])
    project_raw = phase.get('project_gates', [])
    request_gates = [s for s in request_raw if isinstance(s, str)] if isinstance(request_raw, list) else []
    project_gates = [s for s in project_raw if isinstance(s, str)] if isinstance(project_raw, list) else []
    return request_gates, project_gates


#: The plan-local per-step declaration channel. Mirrors the marshal.json
#: ``plan.phase-6-finalize.steps`` shape exactly — an id-keyed map of nested param
#: objects, same key forms (prefixes preserved, canonicalized on read) and the same
#: ``LANE_OVERRIDES`` enum — but lives beside marshal rather than inside it, so one
#: plan's answer never leaks into every later plan.
_PLAN_LOCAL_STEP_MAP_KEY = 'finalize_step_overrides'


def _read_plan_local_phase_6_step_map(plan_id: str) -> dict[str, dict]:
    """Read the plan-local phase-6 step map from ``status.metadata``.

    Reads ``status.metadata.finalize_step_overrides`` — the plan-scoped sibling of
    marshal.json's ``plan.phase-6-finalize.steps`` map, carrying the operator's
    per-step answer for THIS plan only. The degrade-to-default guard shape matches
    the sibling scalar read :func:`_manifest_lanes._read_execution_profile`: an
    absent or malformed ``status.json`` yields ``{}`` rather than raising, so
    compose never crashes on a plan that has no declaration.

    Validation is structural and non-fatal: a non-dict map, a non-string step key,
    a non-dict param object, and a ``lane`` value outside
    :data:`_manifest_lanes.LANE_OVERRIDES` are each ignored. An invalid ``lane``
    drops only that knob — the step's remaining params survive, since they are
    read by the peer :func:`_read_step_owned_knob`.

    Args:
        plan_id: Plan identifier whose plan-local declaration map to read.

    Returns:
        The id-keyed ``{step_id: param-object}`` map (prefixes preserved), or ``{}``
        when the plan declares none.
    """
    status_path = get_plan_dir(plan_id) / FILE_STATUS
    if not status_path.exists():
        return {}
    try:
        status = read_json(status_path, default={})
    except (OSError, ValueError):
        return {}
    if not isinstance(status, dict):
        return {}
    metadata = status.get('metadata')
    if not isinstance(metadata, dict):
        return {}
    raw = metadata.get(_PLAN_LOCAL_STEP_MAP_KEY)
    if not isinstance(raw, dict):
        return {}
    resolved: dict[str, dict] = {}
    for step_id, params in raw.items():
        if not isinstance(step_id, str) or not step_id:
            continue
        if not isinstance(params, dict):
            continue
        cleaned = {
            knob: value
            for knob, value in params.items()
            if knob != 'lane' or (isinstance(value, str) and value in LANE_OVERRIDES)
        }
        resolved[step_id] = cleaned
    return resolved


def _read_merged_phase_6_step_map(plan_id: str) -> dict[str, dict] | None:
    """Resolve the ONE merged phase-6 step map both per-step readers consume.

    The single home of the plan-local-over-marshal merge. Two independent readers
    resolve per-step declarations from ``phase-6-finalize.steps`` —
    :func:`_manifest_lanes._lane_override_for` (behind
    :func:`_has_declared_lane_override`, the scope gate's immunity predicate) and
    :func:`_read_step_owned_knob` (behind :func:`_read_finalize_gates`, each
    ceremony gate's run-at-all decision) — and both consume THIS map, so a
    plan-local declaration can never grant scope-gate immunity while leaving the
    ceremony gate deaf to it.

    Precedence is **plan-local ▸ marshal**, applied per step key and merged **per
    knob** (shallow), so a plan-local ``lane`` does not erase a marshal-side sibling
    param on the same step. Step keys are matched on their canonicalized form
    (:func:`canonicalize_step_key`), so a plan-local bare ``pre-push-quality-gate``
    overlays the marshal-side ``default:pre-push-quality-gate`` entry rather than
    creating a second, competing entry.

    Args:
        plan_id: Plan identifier whose plan-local declarations overlay marshal.

    Returns:
        The merged id-keyed ``{step_id: param-object}`` map, or ``None`` when
        neither channel carries one (the CSV-fallback compose path, where no
        declaration can exist).
    """
    marshal_map = _read_marshal_phase_step_map('phase-6-finalize')
    plan_local = _read_plan_local_phase_6_step_map(plan_id)
    if not plan_local:
        return marshal_map
    merged: dict[str, dict] = {key: dict(params) for key, params in (marshal_map or {}).items()}
    by_canonical = {canonicalize_step_key(key): key for key in merged}
    for step_id, params in plan_local.items():
        target = by_canonical.get(canonicalize_step_key(step_id))
        if target is None:
            merged[step_id] = dict(params)
            by_canonical[canonicalize_step_key(step_id)] = step_id
        else:
            merged[target].update(params)
    return merged


def _snapshot_step_params(
    final_step_ids: list[str],
    marshal_step_map: dict[str, dict] | None,
    effective_lanes: dict[str, str] | None = None,
) -> dict[str, dict | None]:
    """Snapshot the resolved per-step params for the FINAL selected steps.

    ``final_step_ids`` is the composer's final in-manifest step-id list (bare
    names — the ``default:`` prefix is stripped at the compose boundary).
    ``marshal_step_map`` is the marshal.json id-keyed map (full refs preserved),
    as returned by :func:`_read_marshal_phase_step_map`, or ``None`` when the
    marshal file is absent (CSV-fallback path).

    Returns a snapshot ``{step_id: params}`` keyed by the in-manifest (bare)
    step id, carrying each selected step's resolved param object copied from the
    marshal map. Only steps that survive into ``final_step_ids`` are snapshotted.
    An OWNERLESS step (no marshal-side entry, an empty param object, or when the
    marshal map is absent) snapshots as ``None`` (serialized as ``null``) — no
    noisy empty ``{}`` block is written to the manifest. The read boundary
    (:func:`_normalize_step_params_block`) coerces every ``null`` / ``{}`` /
    TOON-``''`` value back to an empty dict, so ownerless steps read back as
    ``{}``. The marshal keys are matched against the bare in-manifest ids via the
    same ``default:`` prefix-strip used at the compose boundary.

    ``effective_lanes`` is the optional ``{step_id: effective_lane}`` map the
    caller resolved for these same ids. It exists because a stored ``lane``
    value is a REQUEST, not an outcome: a weakening ``off`` on a ``core`` /
    ``derived-state`` floor element is neutralized by
    :func:`_manifest_lanes._effective_lane_tier`, so the step runs at its
    class-default tier while the stored value still reads ``off``. Snapshotting
    the request verbatim therefore produced a manifest that listed a step as
    running while recording its lane as ``off``. When a step's stored ``lane``
    differs from its effective lane, the snapshotted param object records
    ``lane`` = the EFFECTIVE value and ``lane_requested`` = the originally
    stored value; when the two agree — and whenever the caller supplies no
    effective lane for that step, or the step stores no ``lane`` at all — only
    ``lane`` is written and no ``lane_requested`` key is added, so an
    unremarkable step gains no noise.

    The argument is optional and defaults to ``None`` so the phase-5 call site,
    which resolves no lanes, keeps a byte-identical snapshot.
    """
    if not marshal_step_map:
        return dict.fromkeys(final_step_ids)
    # Index the marshal map by its prefix-stripped key so a bare in-manifest id
    # matches a ``default:``-prefixed marshal key.
    bare_to_params: dict[str, dict] = {canonicalize_step_key(key): params for key, params in marshal_step_map.items()}
    snapshot: dict[str, dict | None] = {}
    for step_id in final_step_ids:
        params = bare_to_params.get(step_id)
        # A param-owning step snapshots its nested object; an ownerless step (no
        # marshal entry or an empty param object) snapshots as ``None`` so the
        # manifest carries no empty ``{}``.
        if not params:
            snapshot[step_id] = None
            continue
        resolved = dict(params)
        effective = (effective_lanes or {}).get(step_id)
        stored = resolved.get('lane')
        if effective is not None and isinstance(stored, str) and stored != effective:
            resolved['lane'] = effective
            resolved['lane_requested'] = stored
        snapshot[step_id] = resolved
    return snapshot


#: The steps `commit_push_disabled` subtracts, and the single drop reason each
#: carries. ``push`` is the directly-disabled step; every other member is a
#: pre-push gate that is only meaningful when a downstream push exists.
_COMMIT_PUSH_DROP_REASON = 'commit_and_push is disabled — no downstream push exists'
_COMMIT_PUSH_DROP_STEPS = frozenset({'push', 'pre-push-quality-gate', 'functional-review', 'code-review'})


def _apply_commit_push_disabled(
    phase_6_candidates: list[str], commit_and_push: bool
) -> tuple[list[str], list[dict[str, str]]]:
    """Pre-filter: drop ``push`` and its push-only gates when pushing is disabled.

    Subtracts every member of :data:`_COMMIT_PUSH_DROP_STEPS` — ``push`` plus the
    pre-push gates (``pre-push-quality-gate``, ``functional-review``,
    ``code-review``) — when ``commit_and_push is False``: each gate goes
    because it is only meaningful when a downstream push exists.

    Reporting follows the shared ``{step, reason}`` subtraction-record convention
    (the shape :func:`_apply_security_class_inactive` established), so EVERY
    dropped step is named rather than only ``push``: the caller emits one
    ``[STATUS]`` decision-log line per record and surfaces the records in the
    compose result.

    Args:
        phase_6_candidates: The boundary-normalized phase-6 candidate list.
        commit_and_push: Whether the plan will commit and push.

    Returns:
        ``(kept, dropped)`` — the filtered candidate list, and one
        ``{'step': ..., 'reason': ...}`` record per dropped step.
    """
    if commit_and_push:
        return phase_6_candidates, []
    kept: list[str] = []
    dropped: list[dict[str, str]] = []
    for step in phase_6_candidates:
        if step in _COMMIT_PUSH_DROP_STEPS:
            dropped.append({'step': step, 'reason': _COMMIT_PUSH_DROP_REASON})
        else:
            kept.append(step)
    return kept, dropped


# Footprint roles that gate a whole-tree canonical-verify step. Each canonical
# whose derived matrix role appears here is footprint-gated: when the live
# footprint is non-empty AND carries no path of the gating role, the
# corresponding ``default:verify:{canonical}`` step is dropped from the
# composed phase-5 list. This is the generic, canonical-agnostic
# footprint pre-filter — it adds no per-canonical branch, only a role→suffix
# membership test. ``integration`` / ``e2e`` are the gateable roles because a
# project with no integration/e2e sources never needs those whole-tree gates;
# the core ``quality-gate`` / ``module-tests`` / ``coverage`` roles are NEVER
# footprint-gated (they always run when present).
_FOOTPRINT_GATED_CANONICAL_ROLES: dict[str, tuple[str, ...]] = {
    'integration': ('it.java', 'integrationtest', 'integration_test', 'test_integration', '_it.py'),
    'e2e': ('e2e', 'endtoend', 'end_to_end'),
}


def _footprint_has_role(footprint: list[str], suffix_markers: tuple[str, ...]) -> bool:
    """Return True when any footprint path's lowercased name contains a marker.

    The match is a generic substring test against the path's basename and the
    full path (lowercased), so it is build-system agnostic — it never imports a
    build extension or reads ``build.map``. A canonical whose gating role has at
    least one matching path is kept; one with zero matches is dropped only when
    the footprint is otherwise non-empty.
    """
    for path in footprint:
        low = path.lower()
        if any(marker in low for marker in suffix_markers):
            return True
    return False


# Code-touching change types that gate ``finalize-step-simplify`` activation.
# Branch-prefix reconciliation: ``fix`` → ``bug_fix``, ``chore`` → ``tech_debt``,
# ``feature`` → ``feature``. ``enhancement`` is code-touching by definition (it
# names a change to existing production behaviour) and is included; ``analysis``
# / ``verification`` are excluded — they produce no code to simplify or audit.
# See standards/decision-rules.md § Pre-Filter: simplify_inactive.
_SIMPLIFY_CHANGE_TYPES = frozenset({'feature', 'bug_fix', 'tech_debt', 'enhancement'})


def _apply_code_step_inactive(
    phase_6_candidates: list[str],
    step_name: str,
    change_type: str,
    affected_files_count: int,
) -> tuple[list[str], bool]:
    """Pre-filter: drop a code-gated phase-6 step when its activation gate fails.

    Gate for ``finalize-step-simplify``. The step activates when BOTH:

    1. ``change_type ∈ {feature, bug_fix, tech_debt, enhancement}`` — the four
       code-touching change types; and
    2. ``affected_files_count > 0``.

    When either condition fails, ``step_name`` is removed from
    ``phase_6_candidates``. The pre-filter is a no-op when ``step_name`` is
    already absent from the candidate set. Returns the filtered list plus a flag
    indicating whether the pre-filter fired (i.e., the step was active in the
    input but dropped after the check).
    """
    if step_name not in phase_6_candidates:
        return phase_6_candidates, False

    if change_type in _SIMPLIFY_CHANGE_TYPES and affected_files_count > 0:
        # Gate passes — keep the step.
        return phase_6_candidates, False

    return [s for s in phase_6_candidates if s != step_name], True


def _apply_simplify_inactive(
    phase_6_candidates: list[str],
    change_type: str,
    affected_files_count: int,
) -> tuple[list[str], bool]:
    """Pre-filter: drop ``finalize-step-simplify`` when its activation gate fails."""
    return _apply_code_step_inactive(phase_6_candidates, 'finalize-step-simplify', change_type, affected_files_count)


# The single drop reason a security-class step can carry. The gate has exactly one
# failing condition (no declared change surface AND no live change surface), so the
# reason string is a constant rather than a formatted per-case message.
_SECURITY_CLASS_DROP_REASON = 'no declared affected files and empty live footprint'


def _apply_security_class_inactive(
    phase_6_candidates: list[str],
    security_class_steps: frozenset[str] | set[str],
    affected_files_count: int,
    live_footprint_count: int | None,
) -> tuple[list[str], list[dict[str, str]]]:
    """Pre-filter: drop a security-class step only when there is no change surface at all.

    The gate is deliberately NOT the shared ``_apply_code_step_inactive`` change-shape
    gate. ``change_type`` — even reconciled to the plan's settled classification — is
    orthogonal to the security surface: a ``bug_fix`` or ``feature`` plan can equally
    touch security-sensitive code, so a security sweep must gate on the change SURFACE,
    not on the plan's change type. The change-type leg is therefore absent here entirely
    and the gate **fails toward inclusion**.

    What remains is the zero-surface leg, now evaluated against BOTH the declared and
    the live change surface: a security-class step is dropped only when
    ``affected_files_count == 0`` AND ``live_footprint_count == 0``. Either signal being
    non-empty keeps the step — there is something to audit.

    An UNRESOLVABLE live footprint (``live_footprint_count is None``) is **no
    evidence**, never "nothing there", so it keeps the step unconditionally — the
    same fail-toward-inclusion discipline the absent change-type leg follows. Only a
    resolvable, genuinely-empty footprint (``0``) can contribute to a drop.

    ``security_class_steps`` is the caller-derived population (steps whose frontmatter
    declares ``persona: persona-security-expert``), not a hardcoded step id, so a future
    second security-class finalize step inherits the protection by declaring the same
    persona.

    Args:
        phase_6_candidates: The boundary-normalized phase-6 candidate list.
        security_class_steps: The candidate ids that belong to the security class.
        affected_files_count: ``references.json::affected_files`` length (declared surface).
        live_footprint_count: Length of the live worktree footprint (live surface), or
            ``None`` when the footprint is unresolvable (no evidence — keeps the step).

    Returns:
        ``(kept, dropped)`` — the filtered candidate list, and one
        ``{'step': ..., 'reason': ...}`` record per dropped step so the caller can emit a
        per-drop decision-log line and surface the drop in the compose result.
    """
    if affected_files_count > 0 or live_footprint_count is None or live_footprint_count > 0:
        return phase_6_candidates, []

    kept: list[str] = []
    dropped: list[dict[str, str]] = []
    for step in phase_6_candidates:
        if step in security_class_steps:
            dropped.append({'step': step, 'reason': _SECURITY_CLASS_DROP_REASON})
        else:
            kept.append(step)
    return kept, dropped


# Scope-gated phase-6 subtraction sets. Each entry lists the step references the
# scope_gated_finalize pre-filter drops, expressed as match-sets that cover both
# the bare and prefixed forms a candidate list may carry. The candidate list is
# boundary-normalized by ``canonicalize_step_key`` before pre-filters run, so the
# optional ``default:`` prefix is already gone; ``project:`` and ``bundle:skill``
# prefixes are preserved verbatim, so the surgical set lists both forms. See
# standards/decision-rules.md § Pre-Filter: scope_gated_finalize.
#
# Membership in a set is NOT sufficient to drop: the implicit scope gate never
# overrides an explicitly declared per-element ``lane`` (see
# :func:`_has_declared_lane_override`). ``automatic-review`` needs no set-level
# carve-out for that reason — the general declared-lane immunity rule covers it,
# as it covers every other element the operator has spoken for.
_SCOPE_GATED_SURGICAL_DROP = frozenset(
    {
        'plan-retrospective',
        'plan-marshall:plan-retrospective',
        'functional-review',
        'code-review',
        'finalize-step-plugin-doctor',
        'project:finalize-step-plugin-doctor',
    }
)
_SCOPE_GATED_SINGLE_MODULE_DROP = frozenset(
    {
        'plan-retrospective',
        'plan-marshall:plan-retrospective',
    }
)


# Owning finalize step ids for the ceremony gates. Each ceremony gate is
# governed by its owning step's per-element ``lane`` override
# (``off``/``minimal``/``standard``) stored nested under the owning step's param object
# in marshal.json's ``phase-6-finalize.steps`` keyed map. There is no flat
# phase-level ``qgate`` sibling — every ceremony gate rides its owning step's
# ``lane``.
_QGATE_OWNER_STEP = 'default:pre-push-quality-gate'
_SIMPLIFY_OWNER_STEP = 'default:finalize-step-simplify'
_SECURITY_AUDIT_OWNER_STEP = 'default:finalize-step-security-audit'
_FUNCTIONAL_REVIEW_OWNER_STEP = 'default:functional-review'
_CODE_REVIEW_OWNER_STEP = 'default:code-review'


def _read_step_owned_knob(owner_step_id: str, knob: str, plan_id: str) -> object | None:
    """Read a step-owned knob from the merged phase-6 step map.

    The step-owned knobs (each ceremony gate's ``lane`` override, plus per-step
    params such as ``final_merge_without_asking``) live nested under their owning
    finalize step's param object. This reads ``steps[owner_step_id][knob]`` from
    :func:`_read_merged_phase_6_step_map` — the ONE merged plan-local-over-marshal
    source (step keys canonicalized, prefixes preserved) that the peer reader
    :func:`_manifest_lanes._lane_override_for` also consumes. Reading the merged
    map rather than marshal alone is what keeps this reader and the lane-override
    reader from disagreeing about the same ``steps[<step>].lane`` field: a
    plan-local declaration reaches BOTH.

    Returns ``None`` when neither channel carries a map, the owning step is absent
    from it, or the knob is absent from the step's param object. The caller
    supplies the canonical default for the ``None`` case.

    Args:
        owner_step_id: The full-prefixed finalize step id that owns the knob.
        knob: The param key to read from the owning step's nested param object.
        plan_id: Plan identifier whose plan-local declarations overlay marshal.

    Returns:
        The knob's value, or ``None`` when it cannot be resolved.
    """
    step_map = _read_merged_phase_6_step_map(plan_id)
    if not step_map:
        return None
    params = step_map.get(owner_step_id)
    if not isinstance(params, dict):
        params = next(
            (
                candidate
                for key, candidate in step_map.items()
                if isinstance(candidate, dict) and canonicalize_step_key(key) == canonicalize_step_key(owner_step_id)
            ),
            None,
        )
    if not isinstance(params, dict):
        return None
    return params.get(knob)


def _has_declared_lane_override(step_id: str, marshal_phase_6_map: dict[str, dict] | None) -> bool:
    """Return True when ``step_id`` carries an explicitly declared, non-``standard`` lane.

    The declared-lane predicate the implicit scope gate consults before dropping
    anything. A per-element ``lane`` override is the operator's DECLARATION about
    whether the element runs, and it is resolved from the MERGED
    plan-local-over-marshal step map (:func:`_read_merged_phase_6_step_map`) — not
    from marshal.json alone. An operator-named step whose answer was persisted to
    that plan's ``status.metadata.finalize_step_overrides`` is therefore immune to
    :func:`_apply_scope_gated_finalize` exactly as a marshal-declared ``lane``
    already is, and is reported in the same ``scope_gated_immune`` list.
    ``standard`` is the defer value that expresses no such declaration
    and leaves the implicit machinery its say. Every other valid override
    (``off`` / ``minimal`` / ``full`` / ``ask``) is a declaration, so the element
    belongs to the lane machinery and the scope gate must not silently pre-empt
    it — the lane-resolution pass (and, for an unresolved ``ask``, the
    ``unresolved_ask_provider_drop`` pre-filter) decides.

    ``ask`` counts as declared here only in the trivial sense that it is non-``standard``;
    it is seeded on the two infra elements alone (``automatic-review`` /
    ``sonar-roundtrip``), neither of which is a member of any scope-gate drop set,
    so the classification is not load-bearing for this pre-filter.

    Args:
        step_id: The boundary-normalized candidate step id.
        marshal_phase_6_map: The MERGED ``phase-6-finalize`` keyed step map
            (plan-local ▸ marshal, prefixes preserved), or ``None`` on the
            CSV-fallback compose path with no plan-local declaration either —
            where no declaration can exist, so nothing is immune.

    Returns:
        ``True`` when a valid non-``standard`` ``lane`` override is declared for the step.
    """
    override = _lane_override_for(step_id, marshal_phase_6_map)
    return override is not None and override != 'standard'


def _apply_scope_gated_finalize(
    phase_6_candidates: list[str],
    scope_estimate: str,
    marshal_phase_6_map: dict[str, dict] | None,
) -> tuple[list[str], list[str], list[str]]:
    """Pre-filter: drop heavyweight phase-6 review/audit steps by scope.

    Subtractions:

    - ``scope_estimate == 'surgical'`` → drop ``plan-marshall:plan-retrospective``,
      ``functional-review``, ``code-review`` and
      ``finalize-step-plugin-doctor`` (every bare and prefixed form — including
      the generic ``default:`` / meta-project ``project:`` variants).
    - ``scope_estimate == 'single_module'`` → drop only
      ``plan-marshall:plan-retrospective``.
    - Any other scope value → no implicit subtraction.

    **Declared-lane immunity.** A step that carries an explicitly declared,
    non-``standard`` per-element ``lane`` override — in EITHER declaration channel,
    plan-local ``status.metadata.finalize_step_overrides`` or project-wide
    marshal.json, merged by :func:`_read_merged_phase_6_step_map` — is NEVER dropped
    here, whatever the scope estimate says
    (:func:`_has_declared_lane_override`). This gate is
    IMPLICIT — it infers "you probably do not want this" from the scope estimate —
    while a ``lane`` override is the operator stating what they do want. An
    implicit inference must not silently override an explicit declaration. The
    rule matters because this pre-filter runs at the candidate-narrowing stage,
    BEFORE ceremony selection and BEFORE lane resolution: only the steps owning a
    ``_CEREMONY_FINALIZE_GATES`` gate can be re-added downstream, so for any other step
    a drop here makes its declared lane structurally unreachable rather than
    merely outvoted.

    Consistent with the composer's "rows and pre-filters only ever narrow the
    candidate list" architecture, this pre-filter runs before the six-row
    matrix. Returns ``(kept, dropped, immune)`` — the filtered candidate list, the
    step references that were dropped, and the scope-gated step references that
    were RETAINED by declared-lane immunity. Both reported lists preserve the
    candidate's verbatim form so the decision log names exactly what happened; the
    ``immune`` list keeps the retention visible rather than silent.
    """
    if scope_estimate == 'surgical':
        drop_set: frozenset[str] = _SCOPE_GATED_SURGICAL_DROP
    elif scope_estimate == 'single_module':
        drop_set = _SCOPE_GATED_SINGLE_MODULE_DROP
    else:
        drop_set = frozenset()

    if not drop_set:
        return phase_6_candidates, [], []

    kept: list[str] = []
    dropped: list[str] = []
    immune: list[str] = []
    for step in phase_6_candidates:
        if step not in drop_set:
            kept.append(step)
        elif _has_declared_lane_override(step, marshal_phase_6_map):
            immune.append(step)
            kept.append(step)
        else:
            dropped.append(step)
    return kept, dropped, immune


# Gate → (match-set, canonical insertion form). The match-set covers every
# prefixed/bare form a candidate list may carry; the insertion form is the
# canonical (bare) identifier `always` re-adds when the step is absent. The
# insertion form is BARE for every gate — matching the bare form the normal
# intake path emits (candidates are canonicalized at
# intake), so an ``always`` re-insertion never re-introduces a non-canonical
# ``default:``-prefixed id that the compose-time canonical-step-key gate rejects.
_CEREMONY_FINALIZE_STEP_MAP: dict[str, tuple[frozenset[str], str]] = {
    'functional_review': (
        frozenset(
            {
                'functional-review',
                'default:functional-review',
            }
        ),
        'functional-review',
    ),
    'code_review': (
        frozenset(
            {
                'code-review',
                'default:code-review',
            }
        ),
        'code-review',
    ),
    'qgate': (
        frozenset({'pre-push-quality-gate'}),
        'pre-push-quality-gate',
    ),
    'simplify': (
        frozenset({'finalize-step-simplify'}),
        'finalize-step-simplify',
    ),
    'security_audit': (
        frozenset({'finalize-step-security-audit'}),
        'finalize-step-security-audit',
    ),
}

# The finalize ceremony gates, in canonical order — derived from the step map above,
# so a gate added there is iterated without a second list to keep in step.
_CEREMONY_FINALIZE_GATES: tuple[str, ...] = tuple(_CEREMONY_FINALIZE_STEP_MAP)

# Canonical default for every finalize gate when marshal.json omits the block.
_CEREMONY_FINALIZE_DEFAULT = 'auto'

# Owning finalize step id for each ceremony gate's ``lane`` override. The gate's
# effective run-at-all decision is derived from its owning step's per-element
# ``lane`` value in ``phase-6-finalize.steps`` — there is no flat phase-level
# ``qgate`` sibling anymore.
_CEREMONY_GATE_OWNER_STEP: dict[str, str] = {
    'qgate': _QGATE_OWNER_STEP,
    'functional_review': _FUNCTIONAL_REVIEW_OWNER_STEP,
    'code_review': _CODE_REVIEW_OWNER_STEP,
    'simplify': _SIMPLIFY_OWNER_STEP,
    'security_audit': _SECURITY_AUDIT_OWNER_STEP,
}

# Per-element ``lane`` override → ceremony run-at-all decision. ``off`` forces the
# ceremony step out (``never``); ``minimal`` force-keeps it in (``always``);
# every other value (``standard`` / ``full`` / ``ask`` / absent / malformed) defers
# to the pre-filter machinery (``auto``).
_LANE_TO_CEREMONY_VALUE: dict[str, str] = {
    'off': 'never',
    'minimal': 'always',
}


def _read_finalize_gates(plan_id: str) -> dict[str, str]:
    """Resolve the finalize ceremony gate values from the ``lane`` channel.

    Each ceremony gate in :data:`_CEREMONY_FINALIZE_GATES` is governed by its
    owning finalize step's per-element
    ``lane`` override (``steps[<owner>].lane``), read via
    :func:`_read_step_owned_knob` from the merged plan-local-over-marshal step map.
    ``plan_id`` is forwarded so a plan-local declaration governs the ceremony gate
    exactly as a marshal-declared one does — the same widened source that grants
    scope-gate immunity. The owning steps are:

    - ``qgate`` → ``default:pre-push-quality-gate``
    - ``functional_review`` → ``default:functional-review`` — the review's own
      setting, so its lane decides this gate independently of the code review's
    - ``code_review`` → ``default:code-review`` — likewise the code review's own
      setting, independent of the functional review's
    - ``simplify`` → ``default:finalize-step-simplify``
    - ``security_audit`` → ``default:finalize-step-security-audit``

    The ``lane`` value maps to the run-at-all decision the ceremony transform
    consumes: ``off`` → ``never`` (force out), ``minimal`` → ``always`` (force
    in), and every other value (``standard`` / ``full`` / ``ask`` / absent) → ``auto``
    (defer to the pre-filter machinery).

    Args:
        plan_id: Plan identifier whose plan-local declarations overlay marshal.

    Returns:
        A ``{gate: value}`` dict for every finalize ceremony gate; values are one of
        ``always`` / ``never`` / ``auto``. The caller treats any value other than
        ``always`` / ``never`` as defer.
    """
    resolved: dict[str, str] = dict.fromkeys(_CEREMONY_FINALIZE_GATES, _CEREMONY_FINALIZE_DEFAULT)

    for gate in _CEREMONY_FINALIZE_GATES:
        owner_step = _CEREMONY_GATE_OWNER_STEP[gate]
        lane_value = _read_step_owned_knob(owner_step, 'lane', plan_id)
        if isinstance(lane_value, str) and lane_value in _LANE_TO_CEREMONY_VALUE:
            resolved[gate] = _LANE_TO_CEREMONY_VALUE[lane_value]

    return resolved


def _ceremony_finalize_insert_index(phase_6_steps: list[str]) -> int:
    """Resolve the insertion position for an ``always``-forced finalize step.

    A ceremony finalize step must run before the plan-mutating tail
    (``archive-plan`` / ``record-metrics`` / ``branch-cleanup`` /
    ``plan-marshall:plan-retrospective``) so the gate is honoured before the
    plan directory is moved or the branch cleaned up. Returns the index of the
    first plan-mutating step, or the end of the list when no anchor is present.
    """
    plan_mutating = {
        'archive-plan',
        'record-metrics',
        'branch-cleanup',
        'plan-marshall:plan-retrospective',
    }
    for index, step in enumerate(phase_6_steps):
        if step in plan_mutating:
            return index
    return len(phase_6_steps)


def _apply_ceremony_finalize_selection(
    phase_6_steps: list[str],
    gates: dict[str, str],
    *,
    commit_and_push: bool = True,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Force ceremony finalize gates in (``always``) / out (``never``) in-place.

    For each finalize ceremony gate in :data:`_CEREMONY_FINALIZE_GATES`:

    - ``never`` → drop every match-set form of the gate's step from
      ``phase_6_steps`` (a no-op when already absent).
    - ``always`` → ensure the gate's canonical step is present, inserting it
      before the plan-mutating tail when absent (a no-op when any match-set form
      is already present) — UNLESS the plan is local-only, see below.
    - any other value (``auto`` / malformed) → defer (no-op).

    **"No push" always wins.** When ``commit_and_push`` is ``False`` the transform
    never inserts a member of :data:`_COMMIT_PUSH_DROP_STEPS` — the steps the
    ``commit_push_disabled`` pre-filter already removed because no downstream push
    exists (``push``, ``pre-push-quality-gate``, ``functional-review``,
    ``code-review``). A gate forced ``always`` therefore cannot hand a local-only
    plan a step it cannot run. ``push`` owns no ceremony gate, so the guard binds
    exactly the three gated members of that set and changes nothing else: every
    other gate still force-inserts, and a plan whose ``commit_and_push`` is
    ``True`` is untouched. This transform runs AFTER the pre-filter, so without
    the guard an operator-set ``always`` would re-add what that pre-filter removed.

    ``automatic-review`` is NEVER touched — the gate map contains only the
    ceremony finalize steps, so the bot-review invariant is structurally
    preserved.

    Mutates ``phase_6_steps`` in place. Returns
    ``(forced_in, forced_out, refused)`` — two lists of ``{'gate': ..., 'step': ...}``
    dicts naming each gate that actually changed the list, plus one record per
    ``always`` the transform REFUSED (``gate``, ``step``, ``requested``, ``applied``,
    ``reason``) for per-change decision-log emission. A refusal is a gate the
    operator asked for and the transform did not apply, so it is reported rather
    than left as a silent difference between the configured gate and the manifest.
    """
    forced_in: list[dict[str, str]] = []
    forced_out: list[dict[str, str]] = []
    refused: list[dict[str, str]] = []

    for gate in _CEREMONY_FINALIZE_GATES:
        value = gates.get(gate, _CEREMONY_FINALIZE_DEFAULT)
        match_set, canonical = _CEREMONY_FINALIZE_STEP_MAP[gate]

        if value == 'never':
            present = [s for s in phase_6_steps if s in match_set]
            if present:
                phase_6_steps[:] = [s for s in phase_6_steps if s not in match_set]
                forced_out.append({'gate': gate, 'step': present[0]})
        elif value == 'always':
            if not commit_and_push and canonical in _COMMIT_PUSH_DROP_STEPS:
                # "No push" always wins: the commit_push_disabled pre-filter dropped
                # this push-only step, and a gate value may not put it back. Record
                # the refusal so the configured gate and the applied one do not
                # silently differ.
                refused.append(
                    {
                        'gate': gate,
                        'step': canonical,
                        'requested': 'always',
                        'applied': 'never',
                        'reason': _COMMIT_PUSH_DROP_REASON,
                    }
                )
                continue
            if not any(s in match_set for s in phase_6_steps):
                insert_index = _ceremony_finalize_insert_index(phase_6_steps)
                phase_6_steps.insert(insert_index, canonical)
                forced_in.append({'gate': gate, 'step': canonical})
        # else: defer (auto / malformed) — no-op.

    return forced_in, forced_out, refused


def _read_ci_provider() -> str | None:
    """Return the CI provider identifier (``github``, ``gitlab``) from marshal.json.

    The provider is resolved from the ``providers[]`` entry where
    ``category == 'ci'``, mapping skill name to a short identifier:

    * ``plan-marshall:workflow-integration-github`` -> ``github``
    * ``plan-marshall:workflow-integration-gitlab`` -> ``gitlab``

    Returns ``None`` when the marshal file is missing, no CI provider is
    declared, or the resolved value is neither ``github`` nor ``gitlab``.
    """
    marshal_path = get_marshal_path()
    if marshal_path is None or not marshal_path.is_file():
        return None
    try:
        data = read_json(marshal_path)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    providers = data.get('providers')
    if not isinstance(providers, list):
        return None
    for entry in providers:
        if not isinstance(entry, dict):
            continue
        if entry.get('category') != 'ci':
            continue
        skill_name = entry.get('skill_name', '')
        if not isinstance(skill_name, str):
            continue
        if skill_name == 'plan-marshall:workflow-integration-github':
            return 'github'
        if skill_name == 'plan-marshall:workflow-integration-gitlab':
            return 'gitlab'
    return None


def _read_sonar_provider() -> str | None:
    """Return the Sonar provider identifier (``sonar``) from marshal.json.

    Sibling of :func:`_read_ci_provider`. The provider is resolved from the
    ``providers[]`` entry whose ``skill_name`` is
    ``plan-marshall:workflow-integration-sonar``. Unlike the CI reader (which
    keys on ``category == 'ci'`` to disambiguate github/gitlab), a Sonar
    integration is identified solely by its skill, so this matches on
    ``skill_name`` directly and returns the single short identifier ``sonar``.

    Returns ``None`` when the marshal file is missing, no Sonar provider is
    declared, or the providers list is absent/malformed. The D6 compose-time
    ``_apply_unresolved_ask_provider_drop`` pre-filter consumes this — a
    non-``None`` result means "Sonar is configured", so an unresolved
    ``lane:ask`` ``sonar-roundtrip`` element is kept rather than dropped.
    """
    marshal_path = get_marshal_path()
    if marshal_path is None or not marshal_path.is_file():
        return None
    try:
        data = read_json(marshal_path)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    providers = data.get('providers')
    if not isinstance(providers, list):
        return None
    for entry in providers:
        if not isinstance(entry, dict):
            continue
        if entry.get('skill_name') == 'plan-marshall:workflow-integration-sonar':
            return 'sonar'
    return None


# The two infra-dependent adversarial finalize elements governed by a seeded
# ``lane: ask`` override. Each maps to the match-set of every prefixed/bare form
# a (boundary-normalized) candidate list may carry. The candidate list is
# ``default:``-stripped at the compose boundary, so ``default:sonar-roundtrip``
# reads back as bare ``sonar-roundtrip``; ``plan-marshall:automatic-review``
# keeps its bundle prefix. Both forms are listed so the match is robust.
_ASK_PROVIDER_INFRA_ELEMENTS: dict[str, frozenset[str]] = {
    'automatic-review': frozenset({'automatic-review', 'plan-marshall:automatic-review'}),
    'sonar-roundtrip': frozenset({'sonar-roundtrip', 'default:sonar-roundtrip'}),
}


def _apply_unresolved_ask_provider_drop(
    phase_6_candidates: list[str],
    marshal_phase_6_map: dict[str, dict] | None,
    ci_provider: str | None,
    sonar_provider: str | None,
) -> tuple[list[str], list[str]]:
    """Pre-filter (D6): drop an UNRESOLVED ``lane:ask`` infra element when its provider is absent.

    For each of the two infra-dependent adversarial elements
    (``automatic-review``, ``sonar-roundtrip``) present in the candidate list,
    resolve its EFFECTIVE lane tier from the marshal.json per-element ``lane``
    override via :func:`_effective_lane_tier`. The seed value for both elements
    is ``ask``, and a steward-persisted answer overwrites it to
    ``off``/``standard``/``full``; so an effective tier still equal to ``ask`` at
    compose is the UNRESOLVED case (the operator never answered). When the
    element is unresolved AND its corresponding provider is absent
    (``ci_provider is None`` for ``automatic-review``; ``sonar_provider is
    None`` for ``sonar-roundtrip``), the element is DROPPED.

    Never drops a RESOLVED ask (effective tier ``off``/``standard``/``full`` — the
    ``off`` case is already handled by the lane-resolution pass; a resolved
    ``standard``/``full`` keeps the element here). Never drops when the provider IS
    configured. Elements other than the two infra elements pass through
    untouched. Consistent with the composer's "rows and pre-filters only ever
    narrow" architecture, this only removes candidates — it never re-adds.

    Returns ``(kept, dropped)``; ``dropped`` preserves each candidate's verbatim
    form for per-drop decision-log emission.
    """
    provider_for: dict[str, str | None] = {
        'automatic-review': ci_provider,
        'sonar-roundtrip': sonar_provider,
    }
    kept: list[str] = []
    dropped: list[str] = []
    for step in phase_6_candidates:
        drop = False
        for element_key, match_set in _ASK_PROVIDER_INFRA_ELEMENTS.items():
            if step in match_set:
                # ``_lane_override_for`` normalizes the marshal map KEY (so a
                # promoted ``plan-marshall:automatic-review`` key strips to bare
                # ``automatic-review``) but compares it against the step_id
                # verbatim. This pre-filter runs at the candidate-narrowing
                # stage, where a promoted infra candidate is still carried in its
                # prefixed ``plan-marshall:automatic-review`` form, so the step
                # must be boundary-normalized to the same bare shape before the
                # lookup — otherwise the prefixed key strips to bare and never
                # matches the prefixed step_id (the drop silently never fires).
                override = _lane_override_for(canonicalize_step_key(step), marshal_phase_6_map)
                effective, _is_off = _effective_lane_tier({}, override)
                if effective == 'ask' and provider_for[element_key] is None:
                    drop = True
                break
        (dropped if drop else kept).append(step)
    return kept, dropped


# Build verb → phase-5 step ID mapping. This is the canonical FAST PATH only:
# for orchestrator-tier commands, verbs not in this map generalize to the bare
# ``verify:{verb}`` step ID at the composer's routing pass
# (``_route_task_verification_commands``), so most orchestrator-tier build
# commands are hoisted rather than left in a task's ``verification.commands``
# for a leaf to run inline. THREE kinds stay with the consumer instead:
# per-task-tier commands, unparseable (raw-shell / non-``plan-marshall:build-``)
# commands, and — the build-phase-canonical carve-out — a verb that is a KNOWN
# canonical build command with no phase-5 verify gate, whose ``verify:{verb}``
# generalization would not resolve. Routing that last kind would append an
# unresolvable step and fail the whole compose, so the routing pass keeps it with
# the task (see ``_route_task_verification_commands``).
#
# That carve-out's membership is the PREDICATE
# ``verb in ALL_CANONICAL_COMMANDS and not
# _check_step_resolvable(f'verify:{verb}', 'phase_5')['resolvable']``, evaluated
# per verb at compose time — never a list. The current membership is whatever
# executing that predicate over ``ALL_CANONICAL_COMMANDS`` at HEAD returns, and
# it moves whenever a canonical gains or loses a phase-5 verify gate.
# ``compile`` and ``test-compile`` are resolvable verify canonicals now, so they
# route through the fast path below like every other build.
#
# The step IDs are BARE (no ``default:`` prefix) per the boundary-
# normalization contract: the candidate lists are stripped to bare names at
# the compose boundary (``canonicalize_step_key``), and ``phase_5.verification
# _steps`` is built from those bare names. Each routed step ID is the bare
# canonical-verify form ``verify:{canonical}`` (the post-strip shape of
# ``default:verify:{canonical}``); both ``verify`` and ``module-tests`` route to
# ``verify:module-tests`` (the canonical-verify step whose derived role is
# ``module-tests``). Emitting a ``default:``-prefixed ID here would append a
# duplicate prefixed form alongside the bare form the matrix already produced,
# and the prefixed stray would then fail the prefix-strict validate gate.
# Keeping the routed step IDs bare matches the rest of the phase-5 list.
_VERB_TO_PHASE_5_STEP: dict[str, str] = {
    'quality-gate': 'verify:quality-gate',
    'verify': 'verify:module-tests',
    'module-tests': 'verify:module-tests',
    'coverage': 'verify:coverage',
    'compile': 'verify:compile',
    'test-compile': 'verify:test-compile',
}


def _parse_verification_command(cmd: str) -> tuple[str, str] | None:
    """Extract ``(verb, command_args)`` from a Bucket B build verification command.

    Accepts the canonical shape::

        python3 .plan/execute-script.py {build_notation} run --command-args "{args}"

    where ``{args}`` typically reads as ``"<verb> [module]"`` (e.g.
    ``"verify plan-marshall"``). Returns ``(verb, command_args)`` on a
    successful parse, ``None`` for any non-build invocation (raw shell,
    grep, Bucket A ``manage-*`` notations, malformed quoting, etc.). The
    verb is always the first whitespace-separated token of ``command_args``.

    The parse is intentionally permissive on the trailing module/profile
    arguments — it returns the verb and args for the composer's separate
    canonical-identity and profile resolution; the composer passes only the
    resolved ``--command {canonical|verb}`` and an optional ``--module``
    (the command's positional module or its ``-pl`` / ``--projects`` value)
    to ``architecture resolve``, never the args payload verbatim.
    """
    if not cmd:
        return None
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        return None
    # Locate the executor token (allow ``python3`` / ``python`` prefix variations).
    script_index: int | None = None
    for i, tok in enumerate(tokens):
        if tok.endswith('.plan/execute-script.py') or tok.endswith('execute-script.py'):
            script_index = i
            break
    if script_index is None:
        return None
    # Notation immediately follows the script path; the four Bucket B build
    # notations are the only ones that emit execution_tier fields on resolve.
    notation_index = script_index + 1
    if notation_index >= len(tokens):
        return None
    notation = tokens[notation_index]
    if not notation.startswith('plan-marshall:build-'):
        return None
    # Subcommand ``run``.
    sub_index = notation_index + 1
    if sub_index >= len(tokens) or tokens[sub_index] != 'run':
        return None
    # ``--command-args`` (accept ``--command-args VAL`` and ``--command-args=VAL``).
    command_args: str | None = None
    i = sub_index + 1
    while i < len(tokens):
        tok = tokens[i]
        if tok == '--command-args':
            if i + 1 < len(tokens):
                command_args = tokens[i + 1]
            break
        if tok.startswith('--command-args='):
            command_args = tok[len('--command-args=') :]
            break
        i += 1
    if command_args is None or not command_args.strip():
        return None
    verb = command_args.strip().split()[0]
    return verb, command_args


def _verb_to_phase_5_step(verb: str) -> str | None:
    """Return the phase-5 step ID for a build verb, or ``None`` when unmapped."""
    return _VERB_TO_PHASE_5_STEP.get(verb)


def _architecture_module_name(selector: str) -> str | None:
    """Map one Maven module selector to the architecture module name it names.

    ``-pl`` / ``--projects`` accepts a relative path (``parent/child-module``), a
    plain directory name (``core``) or a coordinate selector (``:artifactId`` /
    ``groupId:artifactId``). The architecture module name is the last path or
    coordinate segment; an empty selector names no module.
    """
    value = selector.strip()
    if not value:
        return None
    if ':' in value:
        value = value.rsplit(':', 1)[-1]
    if '/' in value:
        value = value.rstrip('/').rsplit('/', 1)[-1]
    return value.strip() or None


def _modules_from_command_args(command_args: str) -> tuple[str, ...] | None:
    """Return the architecture module names a build command's arguments select.

    Two shapes select modules: a plain positional token after the verb
    (``verify plan-marshall`` — pyproject's canonical shape), and Maven's
    ``-pl`` / ``--projects`` scope flag (``test -pl core -am``) in its
    space-separated or ``=`` spelling. A comma-separated selector names several
    modules, and each selector is normalized to its architecture module name
    (:func:`_architecture_module_name`) — a Maven path or coordinate is never
    passed verbatim as ``--module``, whose validator accepts a single bare name.
    An explicitly supplied selector that yields no module (``-pl ,,,`` or a
    selector like ``:``) returns ``None`` — fail closed, never read as the
    module-less root selection; ``()`` means no selector was supplied at all.
    """
    parts = command_args.strip().split()
    raw: list[str] = []
    selector_present = False
    # Prefer an explicit Maven ``-pl`` / ``--projects`` selection anywhere in the
    # payload: a multi-goal command such as ``clean install -pl a,b -am`` has
    # goal positionals before the flag, and those are not module names.
    index = 1
    while index < len(parts):
        name, separator, inline = parts[index].partition('=')
        if name in ('-pl', '--projects'):
            selector_present = True
            if separator:
                value = inline.strip()
            elif index + 1 < len(parts) and not parts[index + 1].startswith('-'):
                value = parts[index + 1].strip()
            else:
                value = ''
            if value:
                raw = [part.strip() for part in value.split(',') if part.strip()]
            break
        index += 1
    if not selector_present and len(parts) >= 2 and not parts[1].startswith('-'):
        selector_present = True
        raw = [parts[1]]
    if not selector_present:
        return ()
    if not raw:
        return None
    modules: list[str] = []
    for selector in raw:
        module = _architecture_module_name(selector)
        if not module:
            return None
        if module not in modules:
            modules.append(module)
    return tuple(modules) if modules else None


def _parse_canonical_flag(cmd: str) -> str | None:
    """Return the ``--canonical`` identity a resolved build command carries.

    Build commands emitted by ``build_canonical_commands`` end with
    ``--canonical {name}``; the flag names the canonical the argv belongs to
    because the arguments alone cannot identify it (a reactor-root
    ``module-tests`` run and the plain ``package`` canonical share argv).
    Returns ``None`` when the flag is absent, the command cannot be tokenized,
    or the flag carries no value.
    """
    if not cmd:
        return None
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        return None
    for index, token in enumerate(tokens):
        if token == '--canonical':
            if index + 1 >= len(tokens):
                return None
            value = tokens[index + 1].strip()
            return value or None
        if token.startswith('--canonical='):
            value = token.split('=', 1)[1].strip()
            return value or None
    return None


def _command_args_change_build(command_args: str) -> bool:
    """True when a command's args carry more than a plain verb + module.

    The verb-plus-single-module form (``verify plan-marshall``) is what the
    verb-only step covers. A build option (a profile, a ``-pl`` module
    restriction, any flag) or an extra positional changes what the command
    runs, so the verb-only step would not run the same build and the composer
    must classify the command's real identity instead.
    """
    parts = command_args.strip().split()
    if len(parts) <= 1:
        return False
    rest = parts[1:]
    return len(rest) > 1 or rest[0].startswith('-')


def _canonical_from_profile_args(command_args: str) -> str | None:
    """Derive the one canonical a command's active profile args select, or ``None``.

    Reads Maven-style ``-P<profile>`` / ``-P <profile>`` /
    ``--activate-profiles[=]<profile>`` tokens, skips deactivated profiles
    (``!name`` / ``-name``), and maps every active profile id through the shared
    build-vocabulary ``PROFILE_PATTERNS`` (case-insensitively). Returns the
    canonical only when every active profile maps to the SAME canonical — a
    multi-profile command whose profiles span distinct or unknown canonicals
    cannot be represented by one canonical step, so it returns ``None``.
    """
    from extension_base import PROFILE_PATTERNS

    parts = command_args.strip().split()
    if len(parts) <= 1:
        return None
    profile_ids: list[str] = []
    index = 1
    while index < len(parts):
        token = parts[index]
        if token in ('-P', '--activate-profiles'):
            if index + 1 < len(parts):
                profile_ids.extend(parts[index + 1].split(','))
                index += 2
                continue
        elif token.startswith('-P') and len(token) > 2:
            profile_ids.extend(token[2:].split(','))
        elif token.startswith('--activate-profiles='):
            profile_ids.extend(token.split('=', 1)[1].split(','))
        index += 1

    aliases = {alias.lower(): canonical for alias, canonical in PROFILE_PATTERNS.items()}
    mapped: list[str] = []
    for raw_profile in profile_ids:
        profile = raw_profile.strip()
        if not profile or profile.startswith(('!', '-')):
            continue
        canonical = PROFILE_PATTERNS.get(profile) or aliases.get(profile.lower())
        if canonical is None:
            return None
        mapped.append(canonical)
    if not mapped or len(set(mapped)) != 1:
        return None
    return mapped[0]
