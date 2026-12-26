# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Sync-defaults command handler for manage-config.

Handles: sync-defaults

Non-destructively merges any missing keys from ``get_default_config()`` into the
live ``.plan/marshal.json`` so existing projects (which never re-run ``init``)
pick up new default rows without losing user-set overrides.
"""

import copy

from _cmd_quality_phases import (
    _find_dead_step_ids,
    _resolve_finalize_step_lane,
)
from _config_core import (
    error_exit,
    is_initialized,
    load_config,
    save_config,
    success_exit,
)
from _config_defaults import (
    BOT_LISTS_PROVENANCE_ANSWERED,
    BOT_LISTS_PROVENANCE_KEY,
    BOT_LISTS_PROVENANCE_MIGRATED,
    DEAD_REMOVED_STEP_ORIGIN,
    DEAD_REMOVED_STEPS_KEY,
    OPERATOR_REMOVED_STEPS_KEY,
    OPERATOR_STEP_MAP_LOCATIONS,
    RETIRED_UNCONSUMED_KEYS,
    STANDARD_OPTIONAL_BOTS,
    STANDARD_REQUIRED_BOTS,
    VALID_LANE_OVERRIDE,
    get_default_config,
    stamp_provisioning_fields,
)
from _manifest_lanes import _IMMUNE_TO_OFF_CLASSES, LANE_TIERS, _effective_lane_tier

# Owning finalize step id (marshal.json keyed form, ``default:``-prefixed) for each
# ceremony gate's ``lane`` override. Imported from the manifest rules, which read
# the same owning-step lane overrides this migration writes, so the two cannot
# name different owners. A gate that never carried a legacy run_at_all value
# (``functional_review``, ``code_review``) is absent from
# :data:`_STEP_OWNED_CEREMONY_GATES`, so the migration never reads a legacy key for it.
from _manifest_rules import _CEREMONY_GATE_OWNER_STEP
from _manifest_validation import _is_external_step
from _step_key_canonical import canonicalize_step_key
from command_forms import STEWARD_COMMAND

# Retired step keys and their canonical replacements. Each entry maps a step id
# that a prior release emitted (and which live consumer configs may still carry)
# to the canonical id in use today. This table holds one-id-to-one-id renames:
# future one-to-one renames add rows here; one-id-to-several splits use the
# companion :data:`RETIRED_STEP_KEY_EXPANSIONS` table below. The first (and
# currently only) rename collapses both the built-in-prefixed and bare legacy
# forms of the review step to the promoted bundle:skill canonical.
# SHIM(A): retired step ids a prior release emitted (renamed to their canonical ids and dropped).
# shim-owner: manage-config
# shim-floor: the RETIRED_STEP_KEY_RENAMES table that collapses default:automated-review / automated-review onto the plan-marshall:automatic-review canonical step id
# shim-remove-when: no live marshal.json carries a retired step id (idempotent: a re-run reports no renames)
RETIRED_STEP_KEY_RENAMES: dict[str, str] = {
    'default:automated-review': 'plan-marshall:automatic-review',
    'automated-review': 'plan-marshall:automatic-review',
}

# Retired step keys that split into several canonical successors. Kept apart from
# :data:`RETIRED_STEP_KEY_RENAMES` so its one-id-to-one-id value type and callers
# stay unchanged: each entry expands in place into every canonical, carrying the
# retired entry's ``lane`` knob to each, and a canonical already present is kept
# without duplication.
# SHIM(A): retired pre-submission-self-review step ids (expanded onto both review steps and dropped).
# shim-owner: manage-config
# shim-floor: the split of the retired pre-submission-self-review step into default:functional-review and default:code-review, each taking the retired step's position and its lane knob
# shim-remove-when: no live marshal.json carries a pre-submission-self-review step id (idempotent: a re-run reports no renames)
RETIRED_STEP_KEY_EXPANSIONS: dict[str, tuple[str, ...]] = {
    'default:pre-submission-self-review': ('default:functional-review', 'default:code-review'),
    'pre-submission-self-review': ('default:functional-review', 'default:code-review'),
}

# The two keyed-map step containers a rename pass walks: (phase key, map key).
# Derived from the single source in :mod:`_config_defaults` — never restated
# as a literal here.
_STEP_MAP_LOCATIONS: tuple[tuple[str, str], ...] = OPERATOR_STEP_MAP_LOCATIONS


def _canonical_step_id(step_id: str) -> str:
    """Return the canonical id for ``step_id`` via the retired-key renames.

    Removal records are written by ``remove-step`` in whatever form the
    operator named, which may be a retired id the map migration has since
    canonicalized. Comparing canonical forms on both sides keeps a recorded
    removal matching the map it constrains.
    """
    return RETIRED_STEP_KEY_RENAMES.get(step_id, step_id)


def _canonical_step_ids(step_id: str) -> tuple[str, ...]:
    """Return every canonical id ``step_id`` migrates onto.

    An expansion entry maps one retired id onto several canonicals; a one-to-one
    rename entry (or an id that is not retired) yields a one-element tuple.
    """
    if step_id in RETIRED_STEP_KEY_EXPANSIONS:
        return RETIRED_STEP_KEY_EXPANSIONS[step_id]
    return (_canonical_step_id(step_id),)


def _is_operator_step_map(prefix: str, key: str) -> bool:
    """Return True when ``prefix.key`` is an operator-curated step map.

    Derived from :data:`_STEP_MAP_LOCATIONS` rendered as dotted paths
    (``plan.phase-5-execute.verification_steps`` and
    ``plan.phase-6-finalize.steps``) — never restated as literals. A present
    map at either location is atomic-once-present: the merge never adds a
    missing step id to it without an explicit operator answer — it holds the
    id for the ask-before-add gate instead (see :func:`_deep_merge_missing`).
    """
    return any(prefix == f'plan.{phase}' and key == map_key for phase, map_key in _STEP_MAP_LOCATIONS)


def _rename_in_map(steps_map: dict, prefix: str, renamed: list[str], removed: set[str] | None = None) -> dict:
    """Rebuild a keyed-map steps object with retired keys migrated to canonicals.

    Semantics (idempotent):
    - A retired key whose canonical is ABSENT from the map is renamed in place:
      the canonical takes the retired key's position and its knob block verbatim,
      so surrounding insertion order and the nested params are preserved.
    - An expanding retired key is replaced in place by each of its canonicals in
      the table's order, each carrying its own copy of the retired entry's
      ``lane`` knob (other retired params are not carried); a canonical already
      PRESENT anywhere in the map is kept and not duplicated.
    - A canonical the operator removed (``removed``) is not restored from a
      retired alias: the operator's removal wins and the skip is reported.
    - A retired key whose canonical is already PRESENT (anywhere in the original
      map, or already emitted by an earlier retired form) is dropped as a
      duplicate — the canonical's own knob block wins; no double step is produced.
    - A non-retired key is copied through unchanged.

    Each migrated retired key is reported as a human-readable dotted-path string in
    ``renamed``.
    """
    removed_set = removed or set()
    original_keys = set(steps_map)
    present_identities = {canonicalize_step_key(key) for key in original_keys}
    new_map: dict = {}
    for step_id, params in steps_map.items():
        expanded = RETIRED_STEP_KEY_EXPANSIONS.get(step_id)
        if expanded is not None:
            carried = {'lane': params['lane']} if isinstance(params, dict) and 'lane' in params else {}
            for target in expanded:
                identity = canonicalize_step_key(target)
                if identity in removed_set:
                    renamed.append(f'{prefix}.{step_id} (kept operator removal of {target})')
                    continue
                if identity in present_identities:
                    renamed.append(f'{prefix}.{step_id} (dropped duplicate of {target})')
                    continue
                new_map[target] = copy.deepcopy(carried)
                present_identities.add(identity)
                renamed.append(f'{prefix}.{step_id} -> {target}')
            continue
        canonical = RETIRED_STEP_KEY_RENAMES.get(step_id)
        if canonical is None:
            new_map[step_id] = params
            continue
        identity = canonicalize_step_key(canonical)
        if identity in removed_set:
            renamed.append(f'{prefix}.{step_id} (kept operator removal of {canonical})')
            continue
        if identity in present_identities:
            # canonical already present -> drop the retired duplicate
            renamed.append(f'{prefix}.{step_id} (dropped duplicate of {canonical})')
            continue
        # rename in place, preserving the knob block and position
        new_map[canonical] = params
        present_identities.add(identity)
        renamed.append(f'{prefix}.{step_id} -> {canonical}')
    return new_map


def _migrate_retired_step_keys(live: dict, renamed: list[str]) -> dict:
    """Migrate retired step keys to their canonicals across the keyed-map containers.

    Walks ``plan.phase-5-execute.verification_steps`` and
    ``plan.phase-6-finalize.steps``, applying :func:`_rename_in_map` to each. Runs
    BEFORE the deep-merge so the canonical is already present when the merge
    inspects the map — the merge then never re-adds a default canonical alongside a
    surviving retired key (which would produce a double review step). The phase's
    ``removed_steps`` list is canonicalized through the same rename and expansion
    tables (deduped, order-preserving) so a removal recorded under a retired id
    keeps constraining the map it was recorded against — even when the phase
    carries no ``steps`` map yet — and each rewrite is reported in ``renamed`` so
    a removal-only change still triggers the caller's save. Mutates ``live`` in
    place and returns it.
    """
    plan = live.get('plan')
    if not isinstance(plan, dict):
        return live
    for phase_key, map_key in _STEP_MAP_LOCATIONS:
        phase = plan.get(phase_key)
        if not isinstance(phase, dict):
            continue
        steps_map = phase.get(map_key)
        present_identities = {canonicalize_step_key(key) for key in steps_map} if isinstance(steps_map, dict) else set()
        raw_removed = phase.get(OPERATOR_REMOVED_STEPS_KEY)
        canonical_removed: list[str] = []
        removed_identities: set[str] = set()
        removal_reports: list[str] = []
        if isinstance(raw_removed, list):
            for entry in raw_removed:
                if not isinstance(entry, str) or not entry:
                    continue
                targets = list(_canonical_step_ids(entry))
                kept = (
                    [target for target in targets if canonicalize_step_key(target) not in present_identities]
                    if len(targets) > 1
                    else targets
                )
                if kept != [entry]:
                    if kept:
                        removal_reports.append(
                            f'plan.{phase_key}.{OPERATOR_REMOVED_STEPS_KEY}.{entry} -> {", ".join(kept)}'
                        )
                    else:
                        removal_reports.append(
                            f'plan.{phase_key}.{OPERATOR_REMOVED_STEPS_KEY}.{entry} '
                            '(dropped: successor already present)'
                        )
                for canonical in kept:
                    identity = canonicalize_step_key(canonical)
                    if identity not in removed_identities:
                        removed_identities.add(identity)
                        canonical_removed.append(canonical)
        if isinstance(steps_map, dict):
            prefix = f'plan.{phase_key}.{map_key}'
            phase[map_key] = _rename_in_map(steps_map, prefix, renamed, removed_identities)
        if isinstance(raw_removed, list) and canonical_removed != raw_removed:
            phase[OPERATOR_REMOVED_STEPS_KEY] = canonical_removed
            if removal_reports:
                renamed.extend(removal_reports)
            else:
                renamed.append(f'plan.{phase_key}.{OPERATOR_REMOVED_STEPS_KEY} (deduplicated)')
    return live


# Legacy run_at_all → lane migration (D7). Maps each of the three legacy finalize
# ceremony gates' retired run_at_all values onto the per-element ``lane`` override
# channel: ``never→off``, ``always→minimal``, and ``auto→`` omit (``standard`` is
# the lane default — an absent override resolves to ``standard``, so no key is
# written).
# The mapping table below covers only the two force values; ``auto`` (and any
# malformed value) falls through to "omit" while STILL removing the retired key so
# a re-run is a no-op.
# SHIM(A): retired run_at_all ceremony-gate values (mapped onto the per-element lane channel and dropped).
# shim-owner: manage-config
# shim-floor: the D7 run_at_all->lane migration that moved the legacy finalize ceremony gates onto the per-element `lane` override channel
# shim-remove-when: no live marshal.json carries a run_at_all/qgate ceremony-gate key
_RUN_AT_ALL_TO_LANE: dict[str, str] = {'never': 'off', 'always': 'minimal'}

# The two ceremony gates whose legacy run_at_all value lived as a step-owned
# param (keyed by the gate name) under the owning step's nested param object in
# ``plan.phase-6-finalize.steps[<owner>]``. ``qgate`` is the flat phase-level
# sibling handled separately.
_STEP_OWNED_CEREMONY_GATES: tuple[str, ...] = ('simplify', 'security_audit')


def _find_step_key(steps_map: dict, owner: str) -> str | None:
    """Return the actual key in ``steps_map`` matching ``owner``.

    Matches the ``default:``-prefixed owner id first, then the prefix-stripped
    bare form, so a legacy config that stored the owning step under either form is
    handled. Returns ``None`` when neither form is present.
    """
    if owner in steps_map:
        return owner
    bare = owner[len('default:') :] if owner.startswith('default:') else owner
    if bare in steps_map:
        return bare
    return None


def _set_step_lane(phase6: dict, owner: str, lane_value: str) -> None:
    """Write ``lane_value`` into the owning step's param object under ``steps``.

    Materializes the ``steps`` map and the owning step entry when absent (the
    ``qgate`` case — ``default:pre-push-quality-gate`` may not yet be present in a
    legacy config). Preserves any existing sibling params on the step.
    """
    steps_map = phase6.get('steps')
    if not isinstance(steps_map, dict):
        steps_map = {}
        phase6['steps'] = steps_map
    key = _find_step_key(steps_map, owner) or owner
    params = steps_map.get(key)
    if not isinstance(params, dict):
        params = {}
    params['lane'] = lane_value
    steps_map[key] = params


def _migrate_run_at_all_to_lane(live: dict, migrated: list[str]) -> dict:
    """Migrate the three legacy finalize ceremony gates off run_at_all onto the lane channel.

    Reads each gate's retired run_at_all value from its legacy location, maps it
    (:data:`_RUN_AT_ALL_TO_LANE`), writes the owning step's ``lane`` override
    — materializing ``default:pre-push-quality-gate`` for ``qgate`` only when
    no ``steps`` map exists yet to protect — and removes the legacy run_at_all
    key so the subsequent deep-merge back-fills the newly-materialized
    ``lane:off`` / ``lane:ask`` steps cleanly.

    D1 deferral: when ``phase-6-finalize.steps`` is already present as a dict
    but carries no entry for the ``qgate`` owner, the migration does NOT
    materialize the missing owner — a present map is never expanded, not even
    by legacy migration. The ``qgate`` value is retained untouched and the
    deferral is reported, so a later run can apply the lane after ``add-step``
    restores membership (surfaced to the operator via the ``held_for_ask`` /
    ``review-held-defaults`` path instead of silently restoring the step).

    Legacy locations:

    - ``qgate`` — flat ``plan.phase-6-finalize.qgate``.
    - ``simplify`` / ``security_audit`` — a step-owned param
      (keyed by the gate name) under the owning step's nested param object in
      ``plan.phase-6-finalize.steps[<owner>]``.

    The three planning gates (``deep_lane`` / ``escalation`` / ``revalidation``)
    need NO migration — only the enum they validate against was renamed (D2), so
    their field names and values are unchanged. Runs BEFORE the deep-merge and is
    idempotent: once the legacy keys are gone, a re-run reports no migration.
    Mutates ``live`` in place and returns it; each migration is recorded as a
    human-readable dotted-path string in ``migrated``.
    """
    plan = live.get('plan')
    if not isinstance(plan, dict):
        return live
    phase6 = plan.get('phase-6-finalize')
    if not isinstance(phase6, dict):
        return live

    # qgate — flat phase-level sibling.
    if 'qgate' in phase6:
        legacy = phase6['qgate']
        mapped = _RUN_AT_ALL_TO_LANE.get(legacy) if isinstance(legacy, str) else None
        owner = _CEREMONY_GATE_OWNER_STEP['qgate']
        steps_map = phase6.get('steps')
        owner_present = isinstance(steps_map, dict) and _find_step_key(steps_map, owner) is not None
        if mapped is not None and isinstance(steps_map, dict) and not owner_present:
            # D1 deferral: the steps map is present but carries no entry for
            # the owner — materializing it here would expand a curated map by
            # another route. Retain qgate untouched so a later run can migrate
            # it after add-step restores membership; report the deferral.
            # Falls through to the step-owned gates below (no early return).
            migrated.append(f'plan.phase-6-finalize.qgate={legacy} -> deferred until steps[{owner}] is accepted')
        else:
            del phase6['qgate']
            if mapped is not None:
                _set_step_lane(phase6, owner, mapped)
                migrated.append(f'plan.phase-6-finalize.qgate={legacy} -> steps[{owner}].lane={mapped}')
            else:
                migrated.append(f'plan.phase-6-finalize.qgate={legacy} -> (auto: omitted)')

    # simplify / security_audit — step-owned params.
    steps_map = phase6.get('steps')
    if isinstance(steps_map, dict):
        for gate in _STEP_OWNED_CEREMONY_GATES:
            owner = _CEREMONY_GATE_OWNER_STEP[gate]
            key = _find_step_key(steps_map, owner)
            if key is None:
                continue
            params = steps_map.get(key)
            if not isinstance(params, dict) or gate not in params:
                continue
            legacy = params.pop(gate)
            mapped = _RUN_AT_ALL_TO_LANE.get(legacy) if isinstance(legacy, str) else None
            if mapped is not None:
                params['lane'] = mapped
                migrated.append(f'plan.phase-6-finalize.steps[{key}].{gate}={legacy} -> .lane={mapped}')
            else:
                migrated.append(f'plan.phase-6-finalize.steps[{key}].{gate}={legacy} -> (auto: omitted)')
    return live


def _retire_unconsumed_keys(live: dict, retired: list[str]) -> dict:
    """Retire the pinned unconsumed keys from the live config.

    Walks :data:`RETIRED_UNCONSUMED_KEYS` (``<phase>.<key>`` dotted form, hosted
    in :mod:`_config_defaults`) and removes each listed key from its
    ``plan.<phase>`` block when present. Runs BEFORE the deep-merge so a
    retired knob is gone before the merge back-fills — the merge then never
    treats it as a user value to preserve. Idempotent: once the listed keys
    are gone, a re-run reports no retirements. Mutates ``live`` in place and
    returns it; each removal is recorded as a human-readable dotted-path
    string in ``retired``.
    """
    plan = live.get('plan')
    if not isinstance(plan, dict):
        return live
    for dotted in RETIRED_UNCONSUMED_KEYS:
        phase_key, _, key = dotted.partition('.')
        if not phase_key or not key:
            continue
        phase = plan.get(phase_key)
        if not isinstance(phase, dict):
            continue
        if key in phase:
            del phase[key]
            retired.append(f'plan.{dotted} (retired unconsumed key, removed)')
    return live


def _repair_step_lanes(live: dict, lane_reports: list[str]) -> dict:
    """Remove un-storable ``lane`` values from the operator step maps.

    Walks the keyed-map step containers in :data:`_STEP_MAP_LOCATIONS` and, for
    each step whose param object carries a ``lane`` key:

    - ``lane: auto`` is REMOVED — ``auto`` is a prompt posture (the
      ``lane_selection`` / gate-mode vocabulary), never a stored per-element
      override, so a persisted ``auto`` could never resolve and would linger as
      if it took effect.
    - a ``lane`` outside :data:`VALID_LANE_OVERRIDE` is REMOVED and reported —
      it is never carried through the reconcile; the subsequent materialization
      pass re-fills the lane-less step with its resolvable effective lane (or
      leaves an unresolvable step lane-less).

    Runs BEFORE the deep-merge so the merge never preserves a bad lane as a
    user value. Idempotent: once no step carries an un-storable lane, a re-run
    reports nothing. Mutates ``live`` in place and returns it; each repair is
    recorded as a human-readable dotted-path string in ``lane_reports``.
    """
    plan = live.get('plan')
    if not isinstance(plan, dict):
        return live
    for phase_key, map_key in _STEP_MAP_LOCATIONS:
        phase = plan.get(phase_key)
        if not isinstance(phase, dict):
            continue
        steps_map = phase.get(map_key)
        if not isinstance(steps_map, dict):
            continue
        prefix = f'plan.{phase_key}.{map_key}'
        for step_id, params in steps_map.items():
            if not isinstance(params, dict) or 'lane' not in params:
                continue
            lane = params['lane']
            if lane == 'auto':
                del params['lane']
                lane_reports.append(f'{prefix}.{step_id}.lane=auto (removed: auto is not a stored lane)')
            elif lane not in VALID_LANE_OVERRIDE:
                del params['lane']
                lane_reports.append(f'{prefix}.{step_id}.lane={lane} (reported: outside VALID_LANE_OVERRIDE, removed)')
    return live


def _record_added_paths(value: object, prefix: str, added: list[str]) -> None:
    """Record ``prefix`` and, when ``value`` is a dict, every descendant dotted path.

    Used when :func:`_deep_merge_missing` copies a whole subtree wholesale (the key
    was absent from ``live``): every key inside the copied subtree is itself newly
    added, so its dotted path must be recorded — not just the subtree root. Recording
    only the root is the ancestor-added-rows bug: when a live config's
    ``phase-6-finalize`` dict has no ``steps`` key at all, the deep-merge copies the
    entire ``steps`` map in one shot and would otherwise record only
    ``plan.phase-6-finalize.steps`` — never the per-step leaf paths
    ``plan.phase-6-finalize.steps.{step_id}``. Downstream,
    :func:`_materialize_finalize_lanes`'s ``dotted in added_set`` provenance check
    would then miss those freshly-copied rows and materialize them with their
    frontmatter-class effective lane instead of the required ``lane: off``. Recording
    every descendant path treats each wholesale-copied row as newly-added, so the
    provenance check classifies it correctly.
    """
    added.append(prefix)
    if isinstance(value, dict):
        for key, sub_value in value.items():
            _record_added_paths(sub_value, f'{prefix}.{key}', added)


def _deep_merge_missing(
    live: dict,
    defaults: dict,
    prefix: str,
    added: list[str],
    held_for_ask: list[str] | None = None,
    re_added: list[str] | None = None,
) -> dict:
    """Recursively add keys present in ``defaults`` but absent from ``live``.

    Semantics:
    - A key already present in ``live`` is preserved unchanged. "Present" means
      "key exists" — value comparison is NOT performed, so a user-set ``False``
      survives a default of ``False`` or ``True``.
    - When both sides hold a dict under the same key, the merge recurses so
      deeply-nested missing sub-keys are added.
    - Lists (and all non-dict values) are atomic: if the key is present in
      ``live``, the user's value is kept verbatim; if absent, the default is
      copied in.
    - When an absent key's default is a dict copied wholesale, every descendant
      dotted path is recorded in ``added`` (via :func:`_record_added_paths`), not
      just the subtree root — so downstream provenance checks recognize each
      wholesale-copied leaf row as newly-added.

    Operator step-map atomicity (D1): when ``prefix.key`` is an operator-curated
    step map (see :func:`_is_operator_step_map`) and the map is already present
    in ``live`` as a dict, missing step ids are NEVER auto-added. Each missing
    step id's dotted path is appended to ``held_for_ask`` (when supplied) for
    the ask-before-add gate instead — once per newly-discovered not-yet-selected
    step, never auto-added — except ids that cross an explicit operator removal
    (present in the phase's ``removed_steps`` list), which go to ``re_added``
    (D2) so a back-fill crossing an operator decision never reads as a routine
    addition. A step id already present keeps the standard recurse-into-dicts
    behaviour so missing per-step params of a KEPT step are still back-filled;
    only the map membership itself is atomic. When the whole map key is absent
    from ``live``, the default map is copied wholesale as before (a fresh
    project seeding, not an expansion of a curated map).

    Ownerless-step interaction: an ownerless ``steps`` / ``verification_steps``
    entry now defaults to ``None`` (no noisy empty ``{}``). Because ``None`` is a
    non-dict atomic value, a step id absent from ``live`` is back-filled with
    ``None`` (never ``{}``), and a step id already present — whether its on-disk
    value is the new ``None`` or a legacy ``{}`` — is preserved untouched. The
    merge therefore writes no ``{}`` for ownerless steps and is idempotent
    against both the new no-``{}`` shape and a pre-existing legacy ``{}`` shape;
    the read path coerces all of {absent, ``null``, ``{}``, TOON-``''``} to an
    empty dict, so the two on-disk shapes read identically.

    Args:
        live: The live config subtree (mutated in place).
        defaults: The default config subtree to merge from.
        prefix: Dotted path prefix for the current subtree (for reporting).
        added: Accumulator of dotted paths that were newly added.
        held_for_ask: Optional accumulator of dotted step paths held for the
            ask-before-add gate (missing step ids in a present operator map
            that were deliberately NOT auto-added). ``None`` disables holding
            (the ids are still skipped, just not reported).
        re_added: Optional accumulator of dotted step paths held because they
            cross an explicit operator removal (the step id is in the phase's
            ``removed_steps`` list). Each entry names the crossed decision so
            the report distinguishes "re-adding something removed" from a
            routine new-default addition. ``None`` folds these into
            ``held_for_ask`` instead of splitting them out.

    Returns:
        The mutated ``live`` subtree.
    """
    for key, default_value in defaults.items():
        path = f'{prefix}.{key}' if prefix else key
        if _is_operator_step_map(prefix, key) and key in live:
            live_map = live[key]
            if not isinstance(live_map, dict) or not isinstance(default_value, dict):
                # A present-but-malformed map is preserved untouched.
                continue
            # Atomic-once-present: never add a missing step id to a curated map.
            # Recurse only into step ids the operator kept, to back-fill missing
            # per-step params of a kept step; hold every absent id for ask.
            removed: list[str] = []
            if isinstance(live, dict):
                raw_removed = live.get(OPERATOR_REMOVED_STEPS_KEY, [])
                if isinstance(raw_removed, list):
                    removed = [
                        canonicalize_step_key(canonical)
                        for entry in raw_removed
                        if isinstance(entry, str)
                        for canonical in _canonical_step_ids(entry)
                    ]
            for step_id, step_default in default_value.items():
                dotted = f'{path}.{step_id}'
                if step_id not in live_map:
                    if canonicalize_step_key(step_id) in removed:
                        entry = f'{dotted} (crosses operator removal)'
                        if re_added is not None:
                            re_added.append(entry)
                        elif held_for_ask is not None:
                            held_for_ask.append(entry)
                    elif held_for_ask is not None:
                        held_for_ask.append(dotted)
                    continue
                live_params = live_map[step_id]
                if isinstance(live_params, dict) and isinstance(step_default, dict):
                    _deep_merge_missing(live_params, step_default, dotted, added, held_for_ask, re_added)
            continue
        if key not in live:
            live[key] = default_value
            _record_added_paths(default_value, path, added)
        elif isinstance(default_value, dict) and isinstance(live[key], dict):
            _deep_merge_missing(live[key], default_value, path, added, held_for_ask, re_added)
    return live


def _materialize_finalize_lanes(live: dict, materialized: list[str], added: list[str]) -> dict:
    """Fill an explicit ``lane`` on every lane-less ``plan.phase-6-finalize.steps`` entry.

    Runs AFTER :func:`_deep_merge_missing` (so it sees the back-filled default
    rows and consumes the populated ``added`` accumulator) and BEFORE the
    provisioning re-stamp. Walks the finalize keyed-map and, for each step whose
    param object carries no ``lane`` key, decides the fill value by PROVENANCE:

    - **Freshly deep-merged default row on a NON-immune class** — the step's
      dotted path ``plan.phase-6-finalize.steps.{step_id}`` is in ``added`` (a
      default row the user's config did not previously have) and its element
      class is not one the composer shields from a weakening ``off``: filled with
      ``lane: off`` (opt-in, per the "infra steps must be opt-in" principle).
    - **Freshly deep-merged default row on an IMMUNE class** — the same freshly
      added row, but its class is in
      :data:`_manifest_lanes._IMMUNE_TO_OFF_CLASSES`: filled with its
      class-effective lane instead. Writing ``off`` there would materialize a
      setting the composer is guaranteed to ignore — the opt-in principle cannot
      be served by a value that cannot opt anything out, and the row would read as
      a disabled step that in fact runs on every plan.
    - **Pre-existing step** (not in ``added``): filled with its **effective lane**
      — the frontmatter-class default the composer would apply with no override,
      resolved via :func:`_resolve_finalize_step_lane` +
      :func:`_effective_lane_tier` (declared ``tier`` ▸ class default: ``core`` /
      ``derived-state`` → ``minimal``, ``adversarial`` / ``prunable`` → ``standard``).
      This is a semantic no-op — it surfaces the implicit default as an explicit
      value, changing nothing operationally.
    - **Unresolvable pre-existing step** — the frontmatter lane cannot be resolved
      to a concrete lattice tier (no source doc / no ``lane:`` block / external
      ``bundle:skill`` step): left untouched and NOT reported. The composer keeps
      such elements by default; materializing a value it cannot resolve would not
      be a no-op.

    Idempotent: a step already carrying any explicit ``lane`` (``off`` / ``ask`` /
    a resolved tier) is left untouched, so a re-run materializes nothing. Scope is
    ``plan.phase-6-finalize.steps`` ONLY. Mutates ``live`` in place and returns it;
    each materialized step is recorded as an annotated dotted-path string in
    ``materialized``.
    """
    plan = live.get('plan')
    if not isinstance(plan, dict):
        return live
    phase6 = plan.get('phase-6-finalize')
    if not isinstance(phase6, dict):
        return live
    steps_map = phase6.get('steps')
    if not isinstance(steps_map, dict):
        return live

    added_set = set(added)
    for step_id, params in steps_map.items():
        if not isinstance(step_id, str) or not step_id:
            continue
        # Idempotent: an explicit lane (off / ask / a resolved tier) is left as-is.
        if isinstance(params, dict) and 'lane' in params:
            continue

        dotted = f'plan.phase-6-finalize.steps.{step_id}'
        lane_block = _resolve_finalize_step_lane(step_id)
        # A freshly-merged default row opts in with ``off`` — but only where an
        # ``off`` can actually take effect. On an immune floor class the composer
        # ignores it, so the row would advertise a disabled step that runs anyway;
        # such a row falls through to the effective-lane fill below instead. An
        # unresolvable class is not immune (the class is unknown, not shielded),
        # so it keeps the ``off`` opt-in exactly as before.
        if dotted in added_set and (lane_block or {}).get('class') not in _IMMUNE_TO_OFF_CLASSES:
            fill = 'off'
        else:
            if not lane_block:
                continue  # unresolvable frontmatter — leave lane-less, do not report
            effective, _is_off = _effective_lane_tier(lane_block, None)
            if effective not in LANE_TIERS:
                continue  # undeterminable tier — leave untouched (not a no-op otherwise)
            fill = effective

        if not isinstance(params, dict):
            params = {}
        params['lane'] = fill
        steps_map[step_id] = params
        materialized.append(f'{dotted} -> lane={fill}')
    return live


# The standard reviewer roster seeded by the Stage 2 bot-list preservation,
# single-sourced from :mod:`_config_defaults` (the canonical host). The
# private aliases preserve the module's established names for existing
# readers; the values themselves live in exactly one place.
_STANDARD_REQUIRED_BOTS = STANDARD_REQUIRED_BOTS
_STANDARD_OPTIONAL_BOTS = STANDARD_OPTIONAL_BOTS
_AUTOMATIC_REVIEW_STEP_ID = 'plan-marshall:automatic-review'
_BOT_LISTS_PROVENANCE_KEY = BOT_LISTS_PROVENANCE_KEY
_LEGACY_BOT_LIST_KEY = 'enabled_bots'


def _backfill_standard_roster(merged: dict, *, enabled: bool) -> bool:
    """Back-fill the standard roster into an absent automatic-review param block.

    The back-fill is OPT-IN (``enabled``): only the ``marshall-steward`` upgrade's
    Stage 2 passes the opt-in, because seeding a roster the operator never answered
    is an upgrade-time migration act, not something a plain ``sync-defaults`` — the
    wizard's silent materialize step, the re-run remediation pass — may do. When
    ``enabled`` is false the call is a no-op, so a never-answered
    ``required_bots`` / ``optional_bots`` is left exactly as it is.

    When enabled, the deep merge still never clobbers a present
    ``required_bots`` / ``optional_bots`` value: a present non-empty value, or any
    value with ``bot_lists_provenance: answered``, is an operator answer and is left
    untouched. Only a missing key, or an empty value without an answered
    provenance, is filled with the standard roster, and a fill records
    ``bot_lists_provenance: migrated`` so the seeded value stays distinguishable
    from a never-asked placeholder and from an operator answer. Held/re-added
    reporting covers the roster step id like any other step id through the standard
    deep-merge accumulators — this helper only fills params inside a kept step.
    A present retired ``enabled_bots`` key defers to the ``migrate-bot-lists``
    sub-step (Stage 2 runs sync-defaults before the migration): filling here
    would seed nonempty roster values the migration then reads as an operator
    answer, reporting ``operator_answer_kept`` instead of ``migrated``.
    Mutates ``merged`` in place. Returns True when either roster key was filled.
    """
    if not enabled:
        return False
    plan = merged.get('plan')
    if not isinstance(plan, dict):
        return False
    phase6 = plan.get('phase-6-finalize')
    if not isinstance(phase6, dict):
        return False
    steps_map = phase6.get('steps')
    if not isinstance(steps_map, dict):
        return False
    params = steps_map.get(_AUTOMATIC_REVIEW_STEP_ID)
    if not isinstance(params, dict):
        return False
    if params.get(_BOT_LISTS_PROVENANCE_KEY) == BOT_LISTS_PROVENANCE_ANSWERED:
        return False
    if _LEGACY_BOT_LIST_KEY in params:
        return False
    changed = False
    required = params.get('required_bots')
    if not isinstance(required, str) or not required.strip():
        params['required_bots'] = _STANDARD_REQUIRED_BOTS
        changed = True
    optional = params.get('optional_bots')
    if not isinstance(optional, str) or not optional.strip():
        params['optional_bots'] = _STANDARD_OPTIONAL_BOTS
        changed = True
    if changed:
        # Record the upgrade-seeded provenance so a seeded value is never read as
        # a never-asked placeholder (nor as an operator answer).
        params[_BOT_LISTS_PROVENANCE_KEY] = BOT_LISTS_PROVENANCE_MIGRATED
    return changed


def _read_dead_removed_steps(section: dict) -> dict:
    """Return the section's dead-removal record map, or ``{}`` when absent/malformed.

    Reads ``section[DEAD_REMOVED_STEPS_KEY]`` as a fresh dict when it is one,
    else an empty dict. Never raises — a malformed value degrades to "no
    records yet" rather than failing the verb.
    """
    raw = section.get(DEAD_REMOVED_STEPS_KEY)
    return dict(raw) if isinstance(raw, dict) else {}


def _remove_dead_step_ids(
    live: dict,
    dead_reports: list[str],
    kept_reports: list[str],
    sweep: dict[str, str],
) -> dict:
    """Remove genuinely-dead phase-6 step ids, failing closed on unresolved discovery.

    Runs the shared :func:`_cmd_quality_phases._find_dead_step_ids` resolver
    over ``plan.phase-6-finalize.steps`` so a dead id is caught during the
    reconcile, not at the next ``add-step`` ``missing_order`` failure. Each
    entry the resolver returns carries an ``outcome`` the removal branches on:

    - ``'unknown'`` — discovery did NOT resolve (a scan surface was unreadable),
      so an empty discovery result is no evidence of death. NOTHING is deleted
      for that id; the configured entry is left exactly as it is. The sweep
      descriptor is marked ``unknown`` with the first such entry's reason, so
      the caller reports an unresolved sweep explicitly instead of a clean
      empty ``dead_removed``.
    - ``'dead'`` on an EXTERNAL step (``project:`` / ``bundle:skill``) — the id
      is unresolvable by design (no project-local source doc declares the
      ext-point) and the lane materializer leaves such a step untouched, so it is
      KEPT and reported in ``kept_reports``, never deleted.
    - ``'dead'`` on a built-in step — genuinely dead: it is dropped from the map
      and recorded in the phase's dedicated ``dead_removed_steps`` map as
      ``{step_id: {'origin': 'dead_step', 'params': <the removed row's nested
      params>}}``. The record is deliberately NOT written to the operator
      ``removed_steps`` list: it must stay distinguishable from an operator
      removal, so a later back-fill crossing a dead-removed id reads as a
      routine hold rather than as crossing an operator decision. The id is
      reported in ``dead_reports``.

    Runs BEFORE the deep-merge so the merge never treats a dead id as a kept
    step to back-fill params into. Idempotent: once no dead id remains, a re-run
    reports nothing. Mutates ``live`` in place and returns it.

    Args:
        live: The live config. ``plan.phase-6-finalize.steps`` is swept in place.
        dead_reports: Accumulator of removed-dead-id report strings.
        kept_reports: Accumulator of kept-external-step report strings.
        sweep: Sweep outcome descriptor, filled in place: ``status`` becomes
            ``'unknown'`` (from the initial ``'resolved'``) with ``reason`` set
            to the first unresolved entry's reason as soon as one is seen.
    """
    plan = live.get('plan')
    if not isinstance(plan, dict):
        return live
    phase6 = plan.get('phase-6-finalize')
    if not isinstance(phase6, dict):
        return live
    steps_map = phase6.get('steps')
    if not isinstance(steps_map, dict):
        return live

    dead_records: dict[str, dict] = {}
    for entry in _find_dead_step_ids(list(steps_map.keys()), 'phase-6-finalize'):
        step_id = entry['step']
        # Fail-closed: an unresolved discovery deletes nothing — and the sweep
        # says so explicitly.
        if entry.get('outcome') == 'unknown':
            if sweep['status'] != 'unknown':
                sweep['status'] = 'unknown'
                sweep['reason'] = entry.get('reason', '')
            continue
        # Unresolvable-by-design external steps are reported, never deleted.
        if _is_external_step(step_id):
            kept_reports.append(
                f'plan.phase-6-finalize.steps.{step_id} '
                f'(kept: external step, no project-local source declares the ext-point — {entry["reason"]})'
            )
            continue
        params = steps_map.pop(step_id, None)
        dead_records[step_id] = {
            'origin': DEAD_REMOVED_STEP_ORIGIN,
            'params': params if isinstance(params, dict) else {},
        }
        dead_reports.append(
            f'plan.phase-6-finalize.steps.{step_id} (dead step id, no resolved order — removed: {entry["reason"]})'
        )

    if dead_records:
        phase6[DEAD_REMOVED_STEPS_KEY] = {**_read_dead_removed_steps(phase6), **dead_records}
    return live


def cmd_sync_defaults(args) -> dict:
    """Handle sync-defaults command.

    Reads the live marshal.json, migrates any retired step keys to their
    canonicals (see :data:`RETIRED_STEP_KEY_RENAMES` and
    :data:`RETIRED_STEP_KEY_EXPANSIONS`), deep-merges any missing keys
    from ``get_default_config()`` into it (preserving every existing value), writes
    the merged config back, and reports the added and renamed keys.

    The retired-key migration runs BEFORE the deep-merge: renaming a retired key to
    its canonical first means the deep-merge sees the canonical already present and
    does not re-add it, so no duplicate (double-review) step is produced. A
    one-to-one rename preserves the step's nested knob block byte-identically and
    its insertion order; an expansion carries the retired entry's ``lane`` knob to
    each canonical. Both are idempotent (a re-run reports no renames).

    A second migration pass (:func:`_migrate_run_at_all_to_lane`) runs alongside
    the retired-key migration (also BEFORE the deep-merge): it moves the three
    legacy finalize ceremony gates (``qgate`` / ``simplify`` /
    ``security_audit``) off their retired run_at_all locations onto the owning
    step's per-element ``lane`` override (``never→off`` / ``always→minimal`` /
    ``auto→`` omit) and removes the legacy key, so the deep-merge back-fills the
    newly-materialized ``lane:off`` / ``lane:ask`` finalize steps automatically.
    The three planning gates (``deep_lane`` / ``escalation`` / ``revalidation``)
    need no migration. This pass is idempotent too (a re-run reports no
    migration).

    A retired-key pass (:func:`_retire_unconsumed_keys`) runs alongside the
    migrations (also BEFORE the deep-merge): it removes each pinned
    :data:`RETIRED_UNCONSUMED_KEYS` knob from its ``plan.<phase>`` block and
    reports the removal, so a stale knob no reader consumes can never linger as
    if it took effect. A lane-repair pass (:func:`_repair_step_lanes`) runs on
    the same pre-merge footing: it removes a stored ``lane: auto`` (a prompt
    posture, never a stored override) and removes-and-reports a ``lane``
    outside :data:`VALID_LANE_OVERRIDE` (never carried — the materialization
    pass re-fills the lane-less step). Both passes are idempotent too.

    A materialization pass (:func:`_materialize_finalize_lanes`) runs AFTER the
    deep-merge and BEFORE the provisioning re-stamp: it fills an explicit ``lane``
    on every lane-less ``plan.phase-6-finalize.steps`` entry so the finalize
    step-set is fully explicit. A **pre-existing** lane-less step is filled with
    its frontmatter-class effective lane (a semantic no-op surfacing the composer's
    own default); only a **freshly deep-merged default** row (one in ``added``)
    whose element class is NOT immune to a weakening ``off`` is filled with
    ``lane: off`` (opt-in) — a freshly-merged row on an immune floor class takes
    the effective-lane fill too, since an ``off`` there could never opt anything
    out. It is idempotent (a step already carrying
    an explicit ``lane`` is untouched) and scoped to ``phase-6-finalize.steps``
    only.

    ``get_default_config()`` does NOT seed ``build.map`` — the
    build_map is materialized only by the wizard's explicit build-map seed
    step (Step 8b), never at init or by sync-defaults. The deep-merge therefore
    back-fills other missing default keys while leaving the user's seeded
    ``build.map`` untouched.

    Dead-step removal (:func:`_remove_dead_step_ids`) runs alongside the
    pre-merge passes: it prunes a genuinely dead ``plan.phase-6-finalize.steps``
    id (one discovery resolved and cannot order), records it — with its nested
    params and a ``dead_step`` origin — in the phase's dedicated
    ``dead_removed_steps`` map (NEVER the operator ``removed_steps`` list, so a
    later back-fill of the id reads as a routine hold rather than as crossing
    an operator decision), and reports it under ``dead_removed``. It FAILS
    CLOSED when discovery did not resolve (nothing is deleted; the report's
    ``dead_sweep`` says ``unknown`` with the reason instead of reading as a
    clean empty ``dead_removed: []``), and never deletes an external
    ``project:`` / ``bundle:skill`` step (reported under ``dead_kept``
    instead).

    Operator step-map atomicity (D1): a present
    ``plan.phase-5-execute.verification_steps`` / ``plan.phase-6-finalize.steps``
    map is never expanded with missing step ids — each missing id is held for
    the ask-before-add gate (``held_for_ask``) instead of auto-added, whether
    the gap comes from an explicit ``remove-step`` or from a curated map that
    simply never included the id. Only a wholly absent map is seeded wholesale.

    Report distinction (D2): a held id that crosses an explicit operator
    removal (the id is in the phase's ``removed_steps`` list) is reported in
    the distinct ``re_added`` bucket — each entry naming the crossed decision
    — never folded into ``added``. ``added[]`` carries genuine first-seen
    defaults only (wholesale seeds and non-step keys); ``held_for_ask[]``
    carries curated-but-never-removed gaps; ``re_added[]`` carries gaps that
    cross a removal. A back-fill that crosses an operator decision can therefore
    never read as a routine addition.
    """
    if not is_initialized():
        return error_exit(f'marshal.json not found. Run command {STEWARD_COMMAND} first')

    live = load_config()
    defaults = get_default_config()

    renamed: list[str] = []
    _migrate_retired_step_keys(live, renamed)

    migrated: list[str] = []
    _migrate_run_at_all_to_lane(live, migrated)

    retired: list[str] = []
    _retire_unconsumed_keys(live, retired)

    lane_reports: list[str] = []
    _repair_step_lanes(live, lane_reports)

    dead_reports: list[str] = []
    dead_kept: list[str] = []
    dead_sweep: dict[str, str] = {'status': 'resolved', 'reason': ''}
    _remove_dead_step_ids(live, dead_reports, dead_kept, dead_sweep)

    added: list[str] = []
    held_for_ask: list[str] = []
    re_added: list[str] = []
    merged = _deep_merge_missing(live, defaults, '', added, held_for_ask, re_added)

    # Preserve operator-set reviewer lists through the Stage 2 order: fill the
    # standard roster only where the automatic-review block carries no answer —
    # and only when the caller opted in (the marshall-steward upgrade's Stage 2).
    # A plain sync-defaults passes no opt-in and writes nothing here.
    roster_changed = _backfill_standard_roster(merged, enabled=getattr(args, 'backfill_bot_roster', False))

    # Materialize an explicit lane on every lane-less phase-6-finalize step. Runs
    # AFTER the deep-merge (consumes the populated ``added`` accumulator to
    # distinguish a freshly-merged default row from a pre-existing step) and
    # BEFORE the provisioning re-stamp.
    materialized: list[str] = []
    _materialize_finalize_lanes(merged, materialized, added)

    # Refresh the provisioning stamps (system.provisioned_version /
    # system.config_seed_fingerprint). The deep-merge only ADDS missing keys, so
    # an already-present stamp would go stale after a default-config change; this
    # reconcile path (invoked by marshall-steward) re-stamps both unconditionally
    # and persists when either the merge added keys or a stamp changed.
    existing_system = merged.get('system')
    before_stamps = (
        (existing_system.get('provisioned_version'), existing_system.get('config_seed_fingerprint'))
        if isinstance(existing_system, dict)
        else (None, None)
    )
    stamp_provisioning_fields(merged)
    after_system = merged['system']
    stamps_changed = before_stamps != (
        after_system['provisioned_version'],
        after_system['config_seed_fingerprint'],
    )

    if (
        added
        or stamps_changed
        or renamed
        or migrated
        or materialized
        or retired
        or lane_reports
        or dead_reports
        or roster_changed
    ):
        save_config(merged)

    return success_exit(
        {
            'added': sorted(added),
            'added_count': len(added),
            'held_for_ask': sorted(held_for_ask),
            'held_for_ask_count': len(held_for_ask),
            're_added': sorted(re_added),
            're_added_count': len(re_added),
            'renamed': sorted(renamed),
            'renamed_count': len(renamed),
            'migrated': sorted(migrated),
            'migrated_count': len(migrated),
            'materialized': sorted(materialized),
            'materialized_count': len(materialized),
            'retired': sorted(retired),
            'retired_count': len(retired),
            'lane_reports': sorted(lane_reports),
            'lane_reports_count': len(lane_reports),
            'dead_removed': sorted(dead_reports),
            'dead_removed_count': len(dead_reports),
            'dead_kept': sorted(dead_kept),
            'dead_kept_count': len(dead_kept),
            'dead_sweep': dead_sweep['status'],
            'dead_sweep_reason': dead_sweep['reason'],
        }
    )
