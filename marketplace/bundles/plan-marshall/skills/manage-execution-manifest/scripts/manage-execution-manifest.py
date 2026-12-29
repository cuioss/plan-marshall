#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Manage the per-plan execution manifest (compose, read, validate).

The manifest is the single source of truth for which Phase 5 verification
steps and Phase 6 finalize steps fire for a given plan. Phases 5 and 6 read
the manifest and dispatch — they no longer carry per-doc skip logic.

Storage: TOON format at .plan/local/plans/{plan_id}/execution.toon
Output: TOON format for API responses

Usage:
    python3 manage-execution-manifest.py compose --plan-id EXAMPLE-PLAN \\
        --plan-change-type bug_fix --track simple --scope-estimate surgical
    python3 manage-execution-manifest.py read --plan-id EXAMPLE-PLAN
    python3 manage-execution-manifest.py validate --plan-id EXAMPLE-PLAN
"""

import argparse
import functools
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import _manifest_criteria

# Imported as a MODULE (not `from … import`) so the domain-seeded resolvability
# filter and the resolution gate's `_verify_canonicals_universe` both resolve
# `_domain_appended_canonicals` through the SAME module attribute at call time —
# a single test patch of `_manifest_validation._domain_appended_canonicals` keeps
# the filter's domain-seeded membership check and the resolution gate's universe
# in lock-step.
import _manifest_validation
from _decision_line_shapes import RECONCILE_CALLER, format_dropped_record
from _manifest_core import (
    _CANONICAL_TO_ROLE,
    _CANONICAL_VERIFY_PREFIX,
    _DOC_SUFFIXES,  # noqa: F401
    _INFRA_CONFIG_BASENAME_GLOBS,  # noqa: F401
    _INFRA_CONFIG_DIR_TREES,  # noqa: F401
    _INFRA_CONFIG_PARENT_DIR_SUFFIXES,  # noqa: F401
    _INFRA_CONFIG_PARENT_DIRS,  # noqa: F401
    _TEMPLATE_SUFFIX,  # noqa: F401
    CLASSIFICATION_BUCKETS,  # noqa: F401
    DEFAULT_ENVELOPE_COUNT,
    DEFAULT_PHASE_5_STEPS,
    DEFAULT_PHASE_6_STEPS,
    EXECUTION_LOG_KEY,
    MANIFEST_FILENAME,
    MANIFEST_VERSION,
    UNMEASURED_COLUMN_TOKEN,
    VALID_CHANGE_TYPES,
    VALID_RECORD_OUTCOMES,
    VALID_RECORD_PHASES,
    VALID_SCOPE_ESTIMATES,
    VALID_TRACKS,
    _denormalize_step_params_for_write,  # noqa: F401
    _is_documentation_path,
    _is_infrastructure_config_path,
    _is_template_path,
    _normalize_step_params_block,  # noqa: F401
    _role_of,
    _strip_template_suffix,
    compose_request_project_gates,
    get_manifest_path,  # noqa: F401
    read_manifest,
    write_manifest,
)
from _manifest_decide import (
    _decide,
    _read_raw_settled_change_type,
    _read_recipe_source,
    _read_settled_change_type,
    _read_task_queue_active,
    _split_csv,
)
from _manifest_lanes import (
    _CLASS_DEFAULT_TIER,
    _DEFAULT_COST_SIZE_TABLE,  # noqa: F401
    _IMMUNE_TO_OFF_CLASSES,  # noqa: F401
    _TIER_RANK,  # noqa: F401
    DEFAULT_EXECUTION_PROFILE,  # noqa: F401
    LANE_OVERRIDES,  # noqa: F401
    LANE_TIERS,
    _effective_lane_tier,
    _lane_keep_decision,
    _lane_override_for,
    _parse_cost_magnitude,
    _read_cost_size_token_table,
    _read_execution_profile,
    _read_frontmatter_lane,
    _read_frontmatter_scalar,
)
from _manifest_rules import (
    _CEREMONY_FINALIZE_DEFAULT,  # noqa: F401
    _CEREMONY_FINALIZE_GATES,  # noqa: F401
    _CEREMONY_FINALIZE_STEP_MAP,  # noqa: F401
    _CODE_REVIEW_OWNER_STEP,  # noqa: F401
    _FOOTPRINT_GATED_CANONICAL_ROLES,
    _FUNCTIONAL_REVIEW_OWNER_STEP,  # noqa: F401
    _SCOPE_GATED_SINGLE_MODULE_DROP,  # noqa: F401
    _SCOPE_GATED_SURGICAL_DROP,  # noqa: F401
    _SECURITY_AUDIT_OWNER_STEP,  # noqa: F401
    _SECURITY_CLASS_DROP_REASON,  # noqa: F401
    _SIMPLIFY_CHANGE_TYPES,  # noqa: F401
    _SIMPLIFY_OWNER_STEP,  # noqa: F401
    _VERB_TO_PHASE_5_STEP,  # noqa: F401
    _apply_ceremony_finalize_selection,
    _apply_code_step_inactive,  # noqa: F401
    _apply_commit_push_disabled,
    _apply_scope_gated_finalize,
    _apply_security_class_inactive,
    _apply_simplify_inactive,
    _apply_unresolved_ask_provider_drop,
    _canonical_from_profile_args,
    _ceremony_finalize_insert_index,  # noqa: F401
    _command_args_change_build,
    _footprint_has_role,
    _has_declared_lane_override,  # noqa: F401
    _modules_from_command_args,
    _parse_canonical_flag,
    _parse_verification_command,
    _read_ci_provider,
    _read_finalize_gates,
    _read_live_commit_and_push,
    _read_marshal_phase_5_gates,
    _read_marshal_phase_step_map,
    _read_merged_phase_6_step_map,
    _read_plan_local_phase_6_step_map,  # noqa: F401
    _read_sonar_provider,
    _read_step_owned_knob,  # noqa: F401
    _snapshot_step_params,
    _verb_to_phase_5_step,
)
from _manifest_validation import (
    _ORDER_NOT_APPLICABLE,  # noqa: F401
    _ORDER_NOT_DECLARED,  # noqa: F401
    _ORDER_RESOLVED,  # noqa: F401
    _ORDER_SOURCE_UNRESOLVABLE,  # noqa: F401
    _PHASE_6_SKILL_DIR,  # noqa: F401
    _PHASE_6_STANDARDS_DIR,  # noqa: F401
    _PHASE_6_WORKFLOW_DIR,  # noqa: F401
    _PHASE_TO_BODY_SECTION,  # noqa: F401
    _REPO_ROOT,
    _check_ascending_order,
    _check_step_loadable,
    _check_step_resolvable,
    _coerce_param_value,  # noqa: F401
    _is_external_step,
    _read_frontmatter_order,  # noqa: F401
    _render_standards_rel_path,  # noqa: F401
    _resolve_standards_path,
    _resolve_step_order,  # noqa: F401
    _resolve_step_order_verdict,  # noqa: F401
    _sort_steps_by_frontmatter_order,
    check_build_verdict_consistent,
    check_emitted_steps_ascending_order,
    check_emitted_steps_canonical,
    check_emitted_steps_resolvable,
    cmd_step_params_get,
    cmd_step_params_set,
    cmd_validate,
)
from _references_core import (
    compute_plan_branch_diff,
    resolve_base_ref,
)
from _step_key_canonical import canonicalize_step_key, is_valid_step_key
from constants import FILE_REFERENCES
from file_ops import (
    WorktreeResolutionError,
    get_executor_path,
    get_marshal_path,
    get_plan_dir,
    output_toon,
    output_toon_error,
    read_json,
    resolve_plan_context,
    safe_main,
)
from input_validation import (
    add_plan_id_arg,
    parse_args_with_toon_errors,
    require_valid_plan_id,
    validate_module_name,
)
from marketplace_paths import (
    resolve_project_skill_path,
)
from toon_parser import parse_toon

# =============================================================================
# Decision Engine (six-row matrix from standards/decision-rules.md)
# =============================================================================


def _classify_paths_via_extensions(
    paths: list[str],
    plan_id: str | None = None,
    extensions: list[Any] | None = None,
) -> tuple[str, list[str]]:
    """Classify a path list into a plan-wide change-footprint bucket.

    Five-stage classifier:

    1. **Generic documentation recognition (extension-agnostic).** Any path
       ending in a :data:`_DOC_SUFFIXES` suffix (``.md`` / ``.adoc`` /
       ``.asciidoc``) is tagged with the ``documentation`` footprint role
       directly, BEFORE and independent of the build-extension iteration.
       Documentation has no build-system owner — it is not a buildable unit and
       not a build_map route role — so doc recognition is a pure file-suffix fact
       owned here, not a build-extension claim. Documentation paths are removed
       from the set handed to the build extensions, so a build extension never
       claims (or contests) a doc path and a doc path is never tagged
       ``unknown``.

    2. **Build-extension recognition (production / test / config).** The
       remaining non-doc paths flow to every discovered build extension (Axis-B:
       ``build-pyproject`` / ``build-maven`` / ``build-gradle`` / ``build-npm``)
       via ``classify_paths()``. Multi-extension overlap is resolved by
       longest-glob-wins (highest ``classify_path_specificity`` wins; alphabetical
       domain-key tie-break).

    3. **Generic infrastructure-config recognition (extension-agnostic,
       FALLBACK).** Every path still unclaimed after stage 2 is tested against
       :func:`_is_infrastructure_config_path` and, on a match, tagged with the
       ``config`` footprint role. Like documentation, infrastructure config has
       no build-system owner and none is invented; unlike documentation, it is
       recognized by a location- and basename-anchored family rather than by
       suffix. This stage runs strictly AFTER the build extensions so it can
       never steal a claimed path — ``build-maven`` legitimately claims
       ``src/main/resources/application.yml`` as ``production``, and running the
       family rule pre-emptively would silently downgrade it to ``config``.
       Running only over the residual unclaimed set makes that stealing
       structurally impossible.

    3b. **Generic template recognition (extension-agnostic, FALLBACK).** Every
       path still unclaimed after stage 3 whose basename ends in
       :data:`_TEMPLATE_SUFFIX` has its RENDER TARGET
       (:func:`_strip_template_suffix`) tested against the two owner-less
       predicates above — :func:`_is_documentation_path`, then
       :func:`_is_infrastructure_config_path` — and the ORIGINAL path takes the
       matching role. The build extensions are NOT re-consulted for the render
       target. When neither predicate matches, the fail-closed terminal tags the
       original path ``production``, never ``documentation_only``. A template is
       a render source with no build owner of its own, so its role follows what
       it renders into.

    4. **Remaining unclaimed → ``unknown``.** A path that no build extension
       claimed and none of the generic rules recognized is tagged ``unknown`` and
       emits a ``[STATUS]`` decision-log warning. The stage-3 and stage-3b
       fallbacks narrow this population without eliminating the state.

    The per-path roles (the generic ``documentation`` / ``config`` /
    template-delegated tags plus the build extensions' production / test /
    config claims) are then collapsed into one of six plan-wide bucket values.

    File classification for production / test / config flows from the
    build-system-owned ``BuildExtensionBase`` subclasses, NOT the language domain
    extensions — the latter own Axis-A (skill-loading) only and expose no
    ``classify_paths``. Documentation and infrastructure-config recognition flow
    from neither: they are the generic owner-less rules above.

    Args:
        paths: Plan-wide union of every deliverable's ``affected_files``.
        plan_id: When supplied AND at least one path is unclaimed, the
            aggregator emits a ``[STATUS]`` warning naming each unclaimed
            path under this plan id. Omit during unit tests.
        extensions: Optional pre-resolved list of build-extension instances. When
            ``None`` the aggregator calls
            :func:`extension_discovery.discover_build_extensions` and uses
            every loaded build-extension module. The override is intended for the
            fake-extension test fixture in
            ``test/plan-marshall/manage-execution-manifest/_execution_manifest_fixtures.py``.

    Returns:
        A 2-tuple ``(bucket, unclaimed_paths)`` where ``bucket`` is one of
        the six plan-wide vocabulary values
        (``production_only`` / ``test_only`` / ``documentation_only`` /
        ``mixed_code`` / ``mixed_with_docs`` / ``unknown``) and
        ``unclaimed_paths`` is the list of paths no build extension claimed and
        no generic owner-less rule recognized (empty when bucket is
        anything other than ``unknown``). A template's stripped render target
        never appears here — only the original template path can.

    The aggregator returns ``documentation_only`` for an empty path list as
    the conservative default (no affected files means no holistic Python
    verification is needed).

    See ``manage-execution-manifest/standards/decision-rules.md`` §
    "Owner-less recognition (no build owner)", § "Overlap resolution policy" and
    § "Unclaimed paths" for the full contract documentation. See
    ``extension-api/standards/extension-contract.md`` § classify_paths()
    for the per-extension contract.
    """
    if not paths:
        return 'documentation_only', []

    # Stage 1 — generic, extension-agnostic documentation recognition. Any path
    # ending in a documentation suffix is the ``documentation`` footprint role,
    # owned by nobody (no build owner for docs). These paths are split out so the
    # build extensions never see them: a doc path is never claimed/contested by
    # an extension and never tagged ``unknown``.
    per_path_role: dict[str, str] = {}
    code_paths: list[str] = []
    for path in paths:
        if _is_documentation_path(path):
            per_path_role[path] = 'documentation'
        else:
            code_paths.append(path)

    # Resolve the active extension set. The lazy import avoids a circular
    # dependency on extension_discovery during module import; the test
    # fixture passes ``extensions`` explicitly so we never hit this branch
    # during unit tests.
    if extensions is None:
        try:
            from extension_discovery import discover_build_extensions
        except ImportError:
            extensions = []
        else:
            discovered = discover_build_extensions()
            extensions = [ext.get('module') for ext in discovered if ext.get('module') is not None]

    # Stage 2 — build-extension recognition over the non-doc paths only. Collect
    # per-extension claims. Each entry is (extension_instance, domain_key, role,
    # path).
    Claim = tuple[Any, str, str, str]
    raw_claims: list[Claim] = []
    for ext in extensions:
        try:
            claims = ext.classify_paths(list(code_paths))
            domain_key = _safe_domain_key(ext)
            for role, claimed_paths in claims.items():
                for path in claimed_paths:
                    raw_claims.append((ext, domain_key, role, path))
        except Exception:
            continue

    # Resolve overlaps per-path: highest specificity wins; alphabetical
    # tie-break on domain_key.
    claims_by_path: dict[str, list[Claim]] = {}
    for claim in raw_claims:
        claims_by_path.setdefault(claim[3], []).append(claim)
    for path, path_claims in claims_by_path.items():
        scored: list[tuple[int, str, str]] = []
        for ext, domain_key, role, _ in path_claims:
            try:
                specificity = int(ext.classify_path_specificity(path, role))
            except Exception:
                specificity = 0
            scored.append((specificity, domain_key, role))
        # Sort by (-specificity, domain_key) — higher specificity first,
        # alphabetical tie-break.
        scored.sort(key=lambda item: (-item[0], item[1]))
        per_path_role[path] = scored[0][2]

    # Stage 3 — generic, extension-agnostic infrastructure-config recognition,
    # run ONLY over the paths still unclaimed after the build extensions. The
    # fallback placement is load-bearing: ``build-maven`` legitimately claims
    # ``src/main/resources/application.yml`` as ``production``, so a pre-emptive
    # rule would strip that path from the extensions' view and silently downgrade
    # it. Running over the residual set makes stealing structurally impossible.
    for path in code_paths:
        if path not in per_path_role and _is_infrastructure_config_path(path):
            per_path_role[path] = 'config'

    # Stage 3b — generic, extension-agnostic template recognition, run ONLY over
    # the set still unclaimed after stage 3. A template's role follows from what
    # it RENDERS INTO, so the render target is tested against the two
    # already-declared, in-process owner-less predicates — and against nothing
    # else. The build extensions are deliberately NOT re-consulted for the render
    # target: a second aggregation pass over the stripped set would add tie-break
    # semantics and a hot-path cost for a branch that no render target in the tree
    # can currently reach. When neither predicate matches, the fail-closed
    # terminal tags the ORIGINAL path ``production`` — never
    # ``documentation_only`` — so an unrecognized render target keeps the plan on
    # the code path rather than silently excusing it from verification. The
    # stripped path is a classification key only: it is never reported in
    # ``unclaimed`` and never enters the change footprint.
    for path in code_paths:
        if path in per_path_role or not _is_template_path(path):
            continue
        render_target = _strip_template_suffix(path)
        if _is_documentation_path(render_target):
            per_path_role[path] = 'documentation'
        elif _is_infrastructure_config_path(render_target):
            per_path_role[path] = 'config'
        else:
            per_path_role[path] = 'production'

    # Stage 4 — identify the paths neither the build extensions nor any of the
    # generic rules recognized, and emit a warning when the caller passed plan_id.
    unclaimed = [p for p in code_paths if p not in per_path_role]
    if unclaimed:
        if plan_id:
            _emit_decision_log(
                plan_id,
                f'(plan-marshall:manage-execution-manifest:classify) '
                f'[STATUS] Unclaimed paths tagged unknown: {unclaimed}',
            )
        return 'unknown', unclaimed

    # Collapse per-path roles into the six-bucket plan-wide vocabulary.
    # config role does NOT influence the plan-wide bucket — config changes
    # ride with whatever production/test/docs surface they accompany.
    roles_present = {role for role in per_path_role.values() if role != 'config'}
    has_prod = 'production' in roles_present
    has_test = 'test' in roles_present
    has_docs = 'documentation' in roles_present

    if has_docs and (has_prod or has_test):
        return 'mixed_with_docs', []
    if has_prod and has_test:
        return 'mixed_code', []
    if has_prod:
        return 'production_only', []
    if has_test:
        return 'test_only', []
    if has_docs:
        return 'documentation_only', []
    # Only config claims (no production/test/docs) — treat as documentation_only
    # under the conservative default (config-only changes do not warrant
    # holistic Python verification).
    return 'documentation_only', []


def _safe_domain_key(ext: Any) -> str:
    """Return the extension's first domain key, or empty string on failure.

    Used as the alphabetical tie-breaker in overlap resolution. Failure to
    resolve the key produces an empty string so the tie-break degrades
    gracefully.
    """
    try:
        domains = ext.get_skill_domains()
        if domains:
            return str(domains[0].get('domain', {}).get('key', '') or '')
    except Exception:
        pass
    return ''


# =============================================================================
# Decision Logging
# =============================================================================


def _resolve_executor() -> Path | None:
    """Locate ``.plan/execute-script.py`` via the canonical cwd-relative resolver.

    Delegates to ``file_ops.get_executor_path`` (the ADR-002 uniform cwd rule:
    the executor lives under the ``.plan`` dir of whichever checkout the working
    directory is in) instead of walking up from ``__file__``. The composer is
    dispatched from the deployed-bundle cache, which lives OUTSIDE the project
    tree, so a ``__file__`` walk never found the
    executor — silently breaking the ``execution_tier`` routing that
    subprocesses ``architecture resolve`` through it. Returns ``None`` when the
    plan root is unresolvable or the executor file is absent (e.g. an exotic
    test fixture), which the caller treats as "non-build / unroutable".
    """
    try:
        executor = get_executor_path()
    except RuntimeError:
        return None
    return executor if executor.is_file() else None


def _emit_decision_log(plan_id: str, message: str) -> None:
    """Best-effort decision-log emission via a direct in-process write.

    Logging is non-load-bearing — manifest content is the contract — so any
    import or write error is swallowed silently.

    The entry is written through ``plan_logging.log_entry`` directly rather than
    shelling back out to ``.plan/execute-script.py``. The composer is dispatched
    from the deployed-bundle cache, which lives outside
    the project tree, so the former ``_resolve_executor`` walk up from
    ``__file__`` never resolved the executor and silently dropped every compose
    decision-log line — the ``unloggable`` regression the archived-plan audit
    surfaced. The direct write resolves the plan dir via the same
    ``file_ops.get_base_dir()`` the manifest write uses, so the line always
    lands in the plan's own ``logs/decision.log`` alongside ``execution.toon``.
    ``plan_logging`` is on ``PYTHONPATH`` (the executor injects every skill's
    scripts dir; the test conftest does the same).
    """
    try:
        from plan_logging import log_entry

        log_entry('decision', plan_id, 'INFO', message)
    except Exception:
        return


def _log_decision(plan_id: str, rule: str, body: dict[str, Any]) -> None:
    """Emit one ``decision.log`` entry for the rule that fired.

    The composer must produce one entry per applied rule per plan run, per the
    request example. We invoke ``manage-logging decision`` via the executor so
    the entry lands in the canonical decision log location.
    """
    phase_5 = body.get('phase_5', {})
    phase_6 = body.get('phase_6', {})
    p5_steps = phase_5.get('verification_steps', [])
    p6_steps = phase_6.get('steps', [])
    early = phase_5.get('early_terminate', False)
    message = (
        f'(plan-marshall:manage-execution-manifest:compose) Rule {rule} fired — '
        f'early_terminate={early}, phase_5.verification_steps={p5_steps}, '
        f'phase_6.steps={p6_steps}'
    )
    _emit_decision_log(plan_id, message)


def _log_dropped_records(
    plan_id: str, gate_name: str, dropped_records: list[dict[str, str]], *, target: str = ''
) -> None:
    """Emit one ``[STATUS]`` decision-log line per ``{step, reason}`` subtraction record.

    The single emission point for the shared ``{step, reason}`` subtraction-record
    convention — the shape ``_apply_security_class_inactive``, ``_decide``, and
    ``_apply_lane_resolution`` all report through. Every caller that drops
    candidates by that shape reports through here instead of re-deriving the same
    ``dropped {step}...: {reason}`` line at its own call site.

    The line itself is rendered by
    :func:`_decision_line_shapes.format_dropped_record`, which the retrospective's
    routing-decisions aspect also parses through. Writer and reader share one
    definition of the shape so a change to it cannot leave the reader silently
    matching a retired form — the drift that made every posture-cutoff drop read
    as a mis-prune.

    Args:
        plan_id: Plan identifier the log entry is written for.
        gate_name: The gate/rule name the ``[STATUS]`` line attributes the drop to.
        dropped_records: One ``{'step': ..., 'reason': ...}`` dict per removed step.
        target: An optional ``' from phase_6.steps'``-style suffix naming the list
            the record was removed from. Left empty when a rule (e.g. the decision
            matrix) can span both phase_5 and phase_6 and no single target name
            applies.
    """
    for record in dropped_records:
        _emit_decision_log(
            plan_id,
            format_dropped_record(gate_name, record['step'], record['reason'], target=target),
        )


def _log_commit_push_omitted(plan_id: str, step: str, reason: str) -> None:
    """Emit ONE decision-log entry per ``commit_push_disabled`` subtraction.

    Per-step rather than per-pre-filter: the gate drops ``push`` plus every
    push-only gate, and the former single aggregate line named only ``push`` — so
    the gates vanished unnamed. The caller loops the pre-filter's
    ``{step, reason}`` records through here; this in turn delegates to
    :func:`_log_dropped_records`, reusing the shared subtraction-record emission
    rather than composing the same message shape a second time.
    """
    _log_dropped_records(
        plan_id, 'commit_push_disabled', [{'step': step, 'reason': reason}], target=' from phase_6.steps'
    )


def _log_candidate_source(plan_id: str, phase_key: str, source: str) -> None:
    """Emit a decision-log entry naming which input source produced the candidate list.

    ``source`` is either ``'marshal.json'`` (preferred path — full prefixes
    preserved) or ``'csv_fallback'`` (no marshal.json available; the
    composer fell back to the ``--phase-{5,6}-steps`` CSV).
    """
    message = f'(plan-marshall:manage-execution-manifest:compose) {phase_key} candidate source: {source}'
    _emit_decision_log(plan_id, message)


def _log_pre_push_quality_gate_omitted(plan_id: str, reason: str) -> None:
    """Emit the subtraction record for the ``pre_push_quality_gate_inactive`` pre-filter.

    Fires only on the POSITIVE ``not_necessary`` verdict — the one answer that
    licenses dropping the gate. ``reason`` is the verdict's OWN ``reason`` text,
    threaded through from the ``build-decision`` consult. The emitter never
    composes a reason of its own — a hardcoded string can state a reason the
    verdict did not give.

    Renders through :func:`_decision_line_shapes.format_dropped_record` like every
    other subtraction record. It previously hand-wrote the identical shape as an
    f-string, so the retrospective reader matched it only by coincidence of
    copied text — the exact arrangement the shared module exists to end, surviving
    inside the change that introduced the module. This gate drops a single fixed
    step, so it does not route through :func:`_log_dropped_records`'s record-list
    loop; it shares the SHAPE, which is what has to have one home.
    """
    _emit_decision_log(
        plan_id,
        format_dropped_record(
            'pre_push_quality_gate_inactive',
            'pre-push-quality-gate',
            reason,
            target=' from phase_6.steps',
        ),
    )


def _log_pre_push_quality_gate_kept_unknown(plan_id: str, reason: str) -> None:
    """Emit the diagnosable-keep entry for an ``unknown`` build verdict.

    The counterpart of :func:`_log_pre_push_quality_gate_omitted`: an ``unknown``
    verdict is NO evidence either way, so the gate is kept and the keep is
    reported rather than passing silently. Without this line the operator sees no
    difference between "the verdict said build" and "the verdict could not be
    substantiated", which is the ADR-009 unknown-state visibility the three-value
    vocabulary exists to give.
    """
    message = (
        '(plan-marshall:manage-execution-manifest:compose) [STATUS] pre_push_quality_gate_inactive — '
        f'kept pre-push-quality-gate on an unknown build verdict: {reason}'
    )
    _emit_decision_log(plan_id, message)


def _log_prefilter_omitted(plan_id: str, step_name: str, change_type: str, affected_files_count: int) -> None:
    """Emit the decision-log entry for an ``*_inactive`` pre-filter (simplify or security_audit)."""
    message = (
        f'(plan-marshall:manage-execution-manifest:compose) {step_name} omitted — '
        f'change_type={change_type} affected_files_count={affected_files_count}'
    )
    _emit_decision_log(plan_id, message)


# =============================================================================
# Pre-Filter Helpers
# =============================================================================


def _read_marshal_phase_steps(phase_key: str) -> list[str] | None:
    """Read the ordered step-id list for ``phase_key`` from marshal.json.

    Reads the normalized step map (see :func:`_read_marshal_phase_step_map`,
    which reads the canonical keyed-map on-disk form) and returns
    ``list(map.keys())`` preserving insertion order (= execution order), or
    ``None`` when the map is absent / malformed.

    The composer prefers this source over the agent-supplied
    ``--phase-{5,6}-steps`` CSV because marshal.json is the authoritative
    project-level declaration: it preserves ``default:`` / ``project:`` /
    ``bundle:skill`` prefixes that agent-built CSVs have historically
    stripped, producing manifests with bare names the dispatcher then mis-
    routed as built-in steps.
    """
    step_map = _read_marshal_phase_step_map(phase_key)
    if step_map is None:
        return None
    return list(step_map.keys())


def _resolve_footprint(plan_id: str) -> list[str] | None:
    """Derive the live plan footprint for ``plan_id`` on demand.

    The composer-local symmetric peer of
    ``extension_base._resolve_plan_footprint``, and kept in lock-step with it: the
    two admit the same one worktree state and return the same two materially
    different results.

    - ``None`` — the footprint is **unresolvable** (the plan's worktree state is
      ``pending`` or ``disabled``, the plan-context resolver raises, the worktree
      is not a directory, or the diff walk raises). This is the normal condition
      during early compose at
      phase-4-plan, *before* phase-5-execute Step 2.5 materialises the worktree.
      Every consumer treats it as **no evidence** — never as "nothing there" — so
      an unresolvable footprint fails toward inclusion at each gate rather than
      subtracting a step.
    - ``[]`` — the worktree **is** resolvable and its diff is genuinely empty.

    Collapsing the two into one empty list is the defect this split fixes: the
    absence of evidence read as evidence of absence silently dropped gates the
    operator never opted out of.

    The worktree is resolved through the ONE plan-context resolver
    (``file_ops.resolve_plan_context``); the footprint is then derived live via
    ``compute_plan_branch_diff`` (``{base}...HEAD`` ∪ porcelain). ``has_worktree``
    is the gate rather than a truthiness test on the path: the resolver's
    ``worktree_path`` falls back to the main checkout for a plan that is not
    worktree-bound, so gating on the path would start deriving a main-checkout
    footprint instead of reporting the unresolvable state. That face now answers
    "is a worktree materialized", so a ``pending`` plan — one whose worktree
    phase-5-execute has not created yet — reaches this gate as unresolvable
    instead of claiming a worktree and then failing on the path lookup.
    """
    context = resolve_plan_context(plan_id, ensure=False)
    try:
        if not context.has_worktree:
            return None
        worktree = Path(context.worktree_path)
    except WorktreeResolutionError:
        return None
    if not worktree.is_dir():
        return None

    refs_path = get_plan_dir(plan_id) / FILE_REFERENCES
    refs = read_json(refs_path, default={})
    if not isinstance(refs, dict):
        refs = {}
    base_ref = resolve_base_ref(None, refs)
    try:
        footprint = compute_plan_branch_diff(worktree, base_ref)
    except subprocess.CalledProcessError:
        return None
    return sorted(footprint)


def _command_free_build_verdict(plan_id: str) -> dict | None:
    """Return the COMMAND-FREE build-necessity verdict, or ``None`` when unobtainable.

    Thin read of the sole build/no-build authority for the compose-time
    consistency assertion. The question is plan-wide, so no canonical command is
    passed and none may be invented.

    ``None`` (rather than a synthesized verdict) is returned when the authority
    cannot be reached: the assertion's job is to prove a CONTRADICTION, and an
    absent verdict is no evidence of one. Degrading to a fabricated verdict in
    either direction would either fail composes spuriously or assert consistency
    that was never checked.

    The verdict is forwarded VERBATIM across all three values of the vocabulary —
    ``build`` / ``not_necessary`` / ``unknown`` — and ``unknown`` is never
    collapsed into either of the others here. Only the positive ``not_necessary``
    answer can substantiate a contradiction, which is why
    :func:`_manifest_validation.check_build_verdict_consistent` gates on it
    explicitly: an ``unknown`` verdict flows through and asserts nothing.
    """
    try:
        from extension_base import should_execute_build

        verdict = should_execute_build(None, plan_id)
    except Exception:  # an unobtainable verdict proves no contradiction
        return None
    return verdict if isinstance(verdict, dict) else None


def _apply_pre_push_quality_gate_inactive(
    phase_6_candidates: list[str], plan_id: str
) -> tuple[list[str], str | None, str]:
    """Pre-filter: drop ``pre-push-quality-gate`` ONLY on a ``not_necessary`` verdict.

    Activation is a pure CONSUMPTION of the sole build/no-build authority
    (``extension_base.should_execute_build``); this pre-filter derives nothing of
    its own. The question it asks is plan-wide — "does anything in this footprint
    need a build?" — so it consults the authority COMMAND-FREE and MUST NOT pick
    a representative command; the verdict does not vary by command, and choosing
    one is the retired anti-pattern ADR-004's amendment names.

    The verdict vocabulary has three values and each routes differently:

    - ``not_necessary`` — a POSITIVE answer that nothing here needs building, so
      ``pre-push-quality-gate`` is dropped and the verdict's own ``reason`` is
      returned for the caller's decision-log entry.
    - ``unknown`` — the footprint is unresolvable, so there is NO evidence either
      way (the normal state at phase-4-plan compose, before phase-5-execute Step
      2.5 materialises the worktree). The gate is KEPT and the caller emits a
      ``[STATUS]`` line naming the verdict's reason. Failing toward inclusion is
      required by ADR-009 (an unsubstantiated verdict must not read as a positive
      one) and ADR-004 (the composer may not re-derive build necessity from any
      other signal, so it may not invent an empty-footprint rule of its own).
    - ``build`` — the gate is kept.

    The pre-filter is a no-op when ``pre-push-quality-gate`` is already absent
    (e.g. already filtered by ``_apply_commit_push_disabled``).

    Args:
        phase_6_candidates: The boundary-normalized phase-6 candidate list.
        plan_id: Plan identifier the verdict is computed for.

    Returns:
        ``(kept, decision, reason)`` — the filtered candidate list, the verdict's
        ``decision`` verbatim (or ``None`` when the pre-filter did not evaluate
        because the step was already absent), and the verdict's own ``reason``
        (empty string when it carried none) so the caller's log line states the
        reason the verdict actually gave rather than a hardcoded one.
    """
    if 'pre-push-quality-gate' not in phase_6_candidates:
        return phase_6_candidates, None, ''

    from extension_base import should_execute_build

    verdict = should_execute_build(None, plan_id)
    decision = verdict.get('decision')
    reason = verdict.get('reason', '')
    if decision == 'not_necessary':
        return (
            [s for s in phase_6_candidates if s != 'pre-push-quality-gate'],
            decision,
            reason,
        )

    # ``build`` (a real build is needed) and ``unknown`` (no evidence either way)
    # both KEEP the gate. Only the positive ``not_necessary`` answer drops it.
    return phase_6_candidates, decision, reason


def _apply_canonical_verify_inactive(
    phase_5_steps: list[str],
    plan_id: str,
    role_cache: dict[str, str | None],
    routed_steps: set[str] | frozenset[str] = frozenset(),
) -> tuple[list[str], list[str]]:
    """Generic footprint pre-filter for ``default:verify:{canonical}`` steps.

    Drops a composed phase-5 canonical-verify step when its derived role is a
    footprint-gated role (``integration`` / ``e2e``) AND the live, non-empty
    footprint carries no path of that role. The gate is canonical-agnostic: it
    is driven entirely by the ``_CANONICAL_TO_ROLE`` derivation and the
    ``_FOOTPRINT_GATED_CANONICAL_ROLES`` membership table, with no per-canonical
    branch in the code path.

    A routed e2e step (one appended by the ``execution_tier`` routing pass from
    a task's declared command, ``routed_steps``) is KEPT: the command has left
    the task, so dropping its step would lose the declared e2e build entirely.
    A routed non-e2e step is still pre-filtered by the same rule.

    Safety against no-evidence footprints: an UNRESOLVABLE footprint (``None`` —
    early compose at phase-4-plan, before the worktree is materialised) and a
    resolvable-but-EMPTY footprint both make the pre-filter a no-op, so every
    canonical survives. The gate only fires against a NON-empty footprint that
    genuinely lacks the gating role's paths — the one state that is real evidence
    the role has no paths. Non-canonical-verify step IDs (``project:`` /
    ``bundle:skill`` steps) are passed through untouched.

    Returns ``(kept_steps, dropped_steps)``.
    """
    footprint = _resolve_footprint(plan_id)
    if footprint is None or not footprint:
        return phase_5_steps, []

    routed_canonical = {canonicalize_step_key(step) for step in routed_steps if isinstance(step, str)}
    kept: list[str] = []
    dropped: list[str] = []
    for step in phase_5_steps:
        role = _role_of(step, role_cache)
        if role == 'e2e' and canonicalize_step_key(step) in routed_canonical:
            kept.append(step)
            continue
        gating_markers = _FOOTPRINT_GATED_CANONICAL_ROLES.get(role) if role else None
        if gating_markers is not None and not _footprint_has_role(footprint, gating_markers):
            dropped.append(step)
            continue
        kept.append(step)
    return kept, dropped


def _apply_domain_seeded_step_resolvability(
    phase_5_steps: list[str],
    plan_id: str,
) -> tuple[list[str], list[str]]:
    """Resolvability filter for domain-seeded canonical-verify steps.

    A *domain-seeded* verify-step is a ``default:verify:{canonical}`` (bare
    ``verify:{canonical}``) step whose canonical is a LEGITIMATE domain-appended
    canonical — one in :func:`_manifest_validation._domain_appended_canonicals`
    (``arch-gate`` when an active domain declares a ``provides_arch_gate()`` tool).
    The canonical example is ``default:verify:arch-gate`` — appended by
    ``skill-domains configure`` for any project whose configured domains declare a
    ``provides_arch_gate()`` tool (the availability axis), independent of whether
    the plan's own footprint wires any in-scope module that resolves the
    ``arch-gate`` command. Gating on the domain-appended set is what separates a
    legitimate-but-unrunnable domain canonical (soft-skip here) from a genuinely
    unknown/typo'd canonical (``verify:bogus``), which is NOT domain-appended, is
    left untouched, and is hard-failed by the downstream compose-time resolution
    gate (``check_emitted_steps_resolvable``) — the two behaviours must not be
    conflated. The domain-appended set also seeds
    :func:`_manifest_validation._verify_canonicals_universe`, so a KEPT (resolvable)
    domain-seeded step passes that same resolution gate.

    For each domain-seeded step, probe ``architecture resolve --command
    {canonical}`` (reusing :func:`_invoke_architecture_resolve`, the same seam
    :func:`_resolve_step_execution_tier` uses). When it resolves (a status-success
    TOON) the step is KEPT; when it is unresolvable for the whole project footprint
    (``None``) the step is DROPPED. The caller emits a diagnosable ``[STATUS]``
    decision-log warning naming each dropped step — the ADR-010
    status-bearing-gate visibility semantic (a diagnosable skip, never a silent
    drop and never a hard compose block).

    Built-in always-resolvable gates (``quality-gate`` / ``module-tests`` / …) are
    never probed and never dropped; non-canonical-verify step IDs (``project:`` /
    ``bundle:skill`` external steps) and unknown canonicals pass through untouched.
    The filter is generalized over the domain-seeded step CLASS — the ``arch-gate``
    literal is never special-cased; any future domain-appended ``verify:{canonical}``
    the domain-appended set recognizes is filtered the same way.

    Returns ``(kept_steps, dropped_steps)``.
    """
    domain_appended = _manifest_validation._domain_appended_canonicals()
    kept: list[str] = []
    dropped: list[str] = []
    for step in phase_5_steps:
        bare = canonicalize_step_key(step)
        if bare.startswith(_CANONICAL_VERIFY_PREFIX):
            canonical = bare[len(_CANONICAL_VERIFY_PREFIX) :]
            # Domain-seeded == a domain-appended canonical (never a core built-in
            # in _CANONICAL_TO_ROLE). An unknown canonical is not domain-appended
            # and is left for the resolution gate to hard-fail.
            if canonical in domain_appended and canonical not in _CANONICAL_TO_ROLE:
                if _invoke_architecture_resolve(['--command', canonical], plan_id) is None:
                    dropped.append(step)
                    continue
        kept.append(step)
    return kept, dropped


#: The terminal-emission step's canonical bare name. It exists only to write the
#: run's ``kind: landing`` message to the governing epic's inbox, so a
#: non-orchestrated plan (no epic inbox) has the step composed OUT at compose time
#: by :func:`_apply_terminal_emission_orchestration_gate`. Its ``default_on``
#: seeding is therefore a CANDIDATE the gate filters — an observable compose-time
#: decision, never a runtime no-op.
_TERMINAL_EMISSION_STEP = 'emit-landing'


def _read_plan_source_id(plan_id: str) -> str | None:
    """Read the plan's ``request.md`` ``source_id`` header value, or ``None``.

    Reads the SAME ``source_id`` pointer ``phase-1-init`` persisted and
    :func:`_orchestrator_inbox.classify_source_id` classifies — no second detector
    and no new persisted field. Returns ``None`` when the request is missing /
    unreadable, the field is absent, or it is a null sentinel (``''`` / ``none``),
    so every unreadable state is treated as "no orchestration pointer" rather than
    guessed at.
    """
    request_path = get_plan_dir(plan_id) / 'request.md'
    if not request_path.is_file():
        return None
    try:
        content = request_path.read_text(encoding='utf-8')
    except OSError:
        return None
    try:
        from _plan_parsing import parse_document_sections
    except ImportError:
        return None
    sections = parse_document_sections(content)
    raw = sections.get('source_id')
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    if not value or value.lower() == 'none':
        return None
    return value


def _apply_terminal_emission_orchestration_gate(
    phase_6_candidates: list[str], plan_id: str
) -> tuple[list[str], list[dict[str, str]]]:
    """Compose the terminal-emission step OUT of a NON-orchestrated plan.

    ``default:emit-landing`` writes the run's ``kind: landing`` message to the
    governing epic's inbox, and a non-orchestrated plan has no epic inbox. The step
    is therefore dropped at COMPOSE time — an OBSERVABLE compose-time decision (the
    caller emits a ``[STATUS]`` line naming the drop), never a silent runtime no-op
    that would leave a dead step in the manifest to write nowhere.

    Orchestration is classified through the single sanctioned detector
    (:func:`_orchestrator_inbox.classify_source_id`) over the ``source_id`` pointer
    ``phase-1-init`` already persisted. When the plan IS orchestrated (a recognised
    pointer) the step stays; on EVERY other verdict — no pointer, an unrecognised
    id, an unsafe slug, or an unreadable request — it is DROPPED, because none of
    those is a live epic inbox and failing toward inclusion would seed an emission
    that writes nowhere.

    The gate is a no-op when ``emit-landing`` is already absent from the candidate
    list. Returns ``(kept, dropped_records)`` — the filtered list, and the shared
    ``{step, reason}`` subtraction-record list (one record when the step was
    dropped, empty when it was kept or was already absent), so the drop is reported
    through the same convention every other narrowing site uses.
    """
    present = any(canonicalize_step_key(step) == _TERMINAL_EMISSION_STEP for step in phase_6_candidates)
    if not present:
        return phase_6_candidates, []

    source_id = _read_plan_source_id(plan_id)
    try:
        from _orchestrator_inbox import classify_source_id
    except ImportError:
        # The single detector is unavailable in this environment; fail toward the
        # non-orchestrated default and drop the step rather than seed an emission
        # that may write nowhere.
        kept = [s for s in phase_6_candidates if canonicalize_step_key(s) != _TERMINAL_EMISSION_STEP]
        return kept, [
            {
                'step': _TERMINAL_EMISSION_STEP,
                'reason': 'orchestration detector unavailable; dropping terminal emission '
                '(fails toward non-orchestrated)',
            }
        ]

    verdict = classify_source_id(source_id or '')
    if verdict.orchestrated:
        return phase_6_candidates, []

    kept = [s for s in phase_6_candidates if canonicalize_step_key(s) != _TERMINAL_EMISSION_STEP]
    return kept, [
        {
            'step': _TERMINAL_EMISSION_STEP,
            'reason': f'plan is not orchestrated (detection={verdict.detection}); no epic inbox to write a landing to',
        }
    ]


def _log_scope_gated_finalize_subtraction(plan_id: str, scope_estimate: str, dropped_step: str) -> None:
    """Emit one decision-log entry per scope_gated_finalize subtraction."""
    message = (
        '(plan-marshall:manage-execution-manifest:compose) scope_gated_finalize subtraction — '
        f'scope_estimate={scope_estimate}, dropped {dropped_step} from phase_6.steps'
    )
    _emit_decision_log(plan_id, message)


# =============================================================================
# plan.phase-6-finalize ceremony-gate selection (post-matrix transform)
# =============================================================================
#
# The finalize ceremony gates drive a post-matrix transform that forces each
# gate's finalize step in (`always`), out (`never`), or defers to the existing
# decision machinery (`auto`, the default no-op). Each gate's effective decision
# is derived from its owning step's per-element `lane` override
# (`steps[<owner>].lane` — `off`→`never`, `minimal`→`always`, `standard`/absent→`auto`),
# NOT from a flat run-at-all sibling. Each gate maps to exactly one finalize step:
#
#   functional_review → default:functional-review (did the plan deliver what it was asked)
#   code_review       → default:code-review (is the change well made)
#   qgate            → pre-push-quality-gate (the finalize blocking-findings re-capture)
#   simplify          → finalize-step-simplify (holistic post-implementation sweep)
#   security_audit    → finalize-step-security-audit (proactive security sweep)
#
# `simplify` and `security_audit` are symmetric peers of the other gates: `auto`
# defers to the matching `*_inactive` pre-filter that already decided the step at
# matrix time, `always` re-adds it even when that pre-filter dropped it, and
# `never` forces it out.
#
# The transform NEVER touches `automatic-review`: the ceremony gates' owning steps
# are the only finalize steps this transform may add or drop. The `lane` override is
# validated at set time by `manage-config`'s `validate_lane_override`, and
# `_read_finalize_gates` maps it to the ceremony decision; the composer
# defensively treats any non-`{always,never}` value (including `auto` and a
# malformed value) as defer.
#
# Step IDs are matched against both the bare form and every prefixed form a
# candidate list may carry. Candidate lists are `default:`-namespace-normalized
# at intake (`canonicalize_step_key`), but `project:` / `bundle:skill` prefixes
# are preserved verbatim, so the match-sets below list every form. The `always`
# re-insertion uses the canonical BARE form for every gate (including the two
# reviews), matching the bare id the normal intake path emits,
# so a force-add never re-introduces a non-canonical `default:`-prefixed id that
# the compose-time canonical-step-key gate would reject.


def _log_ceremony_finalize_selection(
    plan_id: str,
    gate: str,
    value: str,
    step: str,
) -> None:
    """Emit one decision-log entry per ceremony-finalize forced in/out change."""
    message = (
        '(plan-marshall:manage-execution-manifest:compose) ceremony_finalize selection — '
        f'finalize.{gate}={value}, {"added" if value == "always" else "dropped"} {step} '
        f'{"to" if value == "always" else "from"} phase_6.steps'
    )
    _emit_decision_log(plan_id, message)


# =============================================================================
# execution_tier Routing (per-task verification command classification)
# =============================================================================
#
# Each plan task carries a ``verification.commands`` list whose entries are
# already in resolved form — they are the exact strings dispatched at
# phase-5-execute time. The composer classifies each command via
# ``architecture resolve`` to obtain the four ``execution_tier`` fields
# emitted by that script:
#
# * ``execution_tier == 'orchestrator'`` — the command's adaptive bash
#   timeout has exceeded the host platform's foreground window (180s on the
#   Claude target — the ``foreground_window_seconds`` the
#   ``harness bash-timeout-ceiling`` seam states beside its 600s ceiling),
#   or the command is unmeasured / the window unestablished, so the
#   command MUST run from orchestrator tier rather than a sub-agent's Bash
#   call. The composer maps the command's canonical identity to the matching
#   phase-5 step ID — the ``--canonical`` flag whenever present, otherwise a
#   profile mapped via ``PROFILE_PATTERNS`` when the args change what it runs,
#   otherwise the verb (``quality-gate`` / ``verify`` / ``module-tests`` /
#   ``coverage`` / ``compile`` / ``test-compile``) — appends it (deduped) to
#   ``phase_5.verification_steps``, and removes the command from the task's
#   verification list. The task may end up with an empty
#   ``verification.commands`` list if every command routed to orchestrator —
#   that is the correct outcome.
# * ``execution_tier == 'per_task'`` — the command fits inside the foreground
#   window. The composer writes ``bash_timeout_seconds`` into the
#   verification entry alongside ``commands`` so the dispatched sub-agent
#   reads the numeric timeout directly. The command itself stays in the
#   task.
# * No ``execution_tier`` field in the resolve TOON — non-build executable
#   (raw shell, ``grep``, ``manage-*`` notation). Behave as today: leave
#   the command in the task, no ``bash_timeout_seconds`` annotation.
#
# Re-entrant by construction: every invocation re-derives the routing from
# the live ``architecture resolve`` output and rewrites both the manifest's
# ``phase_5.verification_steps`` (de-duped) and the task files (per-task
# ``bash_timeout_seconds`` re-written, orchestrator commands re-pruned).
# A previous compose that left a task with empty ``verification.commands``
# is re-noted but the empty state is the canonical "all orchestrator"
# signal.


@functools.cache
def _invoke_architecture_resolve_cached(
    argv_extra: tuple[str, ...],
    plan_id: str,
    top_level_plan_id: bool = False,
) -> dict[str, Any] | None:
    """Cached core of :func:`_invoke_architecture_resolve` — one subprocess per distinct key.

    Keyed by ``(argv_extra, plan_id, top_level_plan_id)`` where ``argv_extra`` is the
    hashable tuple form of the resolve argv tail. ``functools.cache`` requires
    hashable arguments, which is why the public wrapper passes a tuple rather than
    the caller's list. The cache is reset per compose by :func:`cmd_compose`
    (``.cache_clear()``), so it is effectively compose-scoped — a re-compose in the
    same process re-derives from the live architecture state rather than a stale
    prior-compose result. The cached dict is only ever read by callers (never
    mutated), so sharing one instance across cache hits is safe.
    """
    executor = _resolve_executor()
    if executor is None:
        return None
    argv: list[str] = [sys.executable, str(executor), 'plan-marshall:manage-architecture:architecture']
    if top_level_plan_id:
        # The TOP-LEVEL ``--plan-id`` written before the verb is what makes a
        # resolved build attributable to the plan; ``--audit-plan-id`` only
        # records the audit. A caller that persists the resolved executable onto
        # a task needs the former, so the command it stamps carries the plan's
        # build evidence.
        argv.extend(['--plan-id', plan_id])
    argv.extend(['resolve', *argv_extra, '--audit-plan-id', plan_id])
    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    try:
        parsed_toon = parse_toon(proc.stdout)
    except Exception:
        return None
    if not isinstance(parsed_toon, dict) or parsed_toon.get('status') != 'success':
        return None
    return parsed_toon


def _invoke_architecture_resolve(
    argv_extra: list[str], plan_id: str, top_level_plan_id: bool = False
) -> dict[str, Any] | None:
    """Subprocess ``architecture resolve`` and return the parsed status-success TOON dict.

    Shared by ``_resolve_command_tier`` (per-command, may add ``--module``),
    ``_resolve_step_execution_tier`` (whole-tree phase-5 steps, never adds
    ``--module``), and ``_apply_domain_seeded_step_resolvability`` (domain-seeded
    verify-step probe). Calls the executor with ``--audit-plan-id`` so resolve runs
    in the correct project_dir context. Returns ``None`` on any failure —
    unresolvable executor, subprocess error, non-zero exit, empty stdout,
    unparseable TOON, or a non-``success`` status; callers apply their own
    safe default on ``None``.

    ``top_level_plan_id`` additionally writes ``--plan-id`` BEFORE the verb, which
    is what makes a resolved build attributable to the plan rather than merely
    audited. It is opt-in: only a caller that PERSISTS the resolved executable
    (the per-task gate stamp) needs the attribution, and the probe callers must
    keep the project-directory routing they have always had.

    The composer subprocesses ``architecture resolve`` rather than
    importing its internals because the resolve flow is the canonical
    cross-bundle entry point per the "Build commands: resolve via
    architecture" hard rule, and the augmented TOON shape (the
    ``execution_tier`` / ``bash_timeout_seconds`` fields) is exactly the
    resolve script's contract — re-deriving them here would duplicate logic.

    Compose-scoped memoization: the actual subprocess lives in
    :func:`_invoke_architecture_resolve_cached`, keyed by ``(tuple(argv_extra),
    plan_id)``. A repeated identical resolve within one compose — e.g. the same
    ``default:verify:arch-gate`` canonical probed by
    :func:`_apply_domain_seeded_step_resolvability` and again by
    :func:`_resolve_step_execution_tier` when the step survives — reuses the first
    result instead of re-spawning the subprocess. This wrapper adapts the caller's
    list argument to the cache's hashable tuple key.
    """
    return _invoke_architecture_resolve_cached(tuple(argv_extra), plan_id, top_level_plan_id)


def _resolve_one_module_tier(verb: str, canonical: str, module: str | None, plan_id: str) -> dict[str, Any] | None:
    """Resolve one module's command tier through ``architecture resolve``."""
    argv_extra = ['--command', canonical]
    if module:
        argv_extra.extend(['--module', module])
    result = _invoke_architecture_resolve(argv_extra, plan_id)
    if isinstance(result, dict) and result.get('execution_tier') in ('per_task', 'orchestrator'):
        return result
    if canonical != verb:
        fallback_args = ['--command', verb]
        if module:
            fallback_args.extend(['--module', module])
        fallback = _invoke_architecture_resolve(fallback_args, plan_id)
        if fallback is not None:
            return fallback
    return result


def _tier_timeout(result: dict[str, Any]) -> int:
    """The result's integer timeout bound, or -1 when it carries none."""
    value = result.get('bash_timeout_seconds')
    return value if isinstance(value, int) else -1


def _combine_module_tier_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Combine per-module tier resolutions into the aggregate command's decision.

    A multi-module command runs every selected module in one invocation, and no
    per-module measurement covers the combined run's duration: the aggregate is
    therefore classified ``orchestrator`` until a measurement of the combined
    command exists, carrying the largest module timeout when one was reported. A
    single selected module keeps its own resolved result (the caller does not
    reach this helper for one module).
    """
    combined = dict(results[0])
    combined['execution_tier'] = 'orchestrator'
    timeouts = [timeout for result in results if (timeout := _tier_timeout(result)) >= 0]
    if timeouts:
        combined['bash_timeout_seconds'] = max(timeouts)
    if any('exceeds_bash_ceiling' in result for result in results):
        combined['exceeds_bash_ceiling'] = any(result.get('exceeds_bash_ceiling') is True for result in results)
    return combined


def _resolve_command_tier(cmd: str, plan_id: str) -> dict[str, Any] | None:
    """Resolve a verification command's canonical identity via ``architecture resolve``.

    The canonical identity is the command's ``--canonical`` flag when it carries
    one (a resolved build command names the canonical its argv belongs to),
    otherwise a canonical derived from a ``-P`` profile when the command's args
    change the build, otherwise the parsed verb. Module selectors are read by
    :func:`_modules_from_command_args` — a plain positional token or Maven's
    ``-pl`` / ``--projects`` list, normalized to architecture module names. Each
    selected module is resolved individually; a selected module that cannot be
    resolved fails closed (``None``), while a multi-module command is classified
    orchestrator (no per-module measurement covers the combined run; see
    :func:`_combine_module_tier_results`). When the canonical-specific resolve
    yields no execution tier (for example a project without that profile), the
    verb resolves as a fallback so the classifier still sees the command's tier.

    Returns the resolve dict, or ``None`` on any failure — the composer
    treats ``None`` as "non-build / unresolvable" and leaves the command
    unrouted. See :func:`_invoke_architecture_resolve` for the shared
    subprocess/parse contract.
    """
    parsed = _parse_verification_command(cmd)
    if parsed is None:
        return None
    verb, command_args = parsed
    modules = _modules_from_command_args(command_args)
    if modules is None:
        return None
    for module in modules:
        try:
            validate_module_name(module)
        except ValueError:
            return None
    canonical = _parse_canonical_flag(cmd)
    if canonical is None and _command_args_change_build(command_args):
        canonical = _canonical_from_profile_args(command_args)
    canonical = canonical or verb
    if not modules:
        return _resolve_one_module_tier(verb, canonical, None, plan_id)
    if len(modules) == 1:
        return _resolve_one_module_tier(verb, canonical, modules[0], plan_id)
    results: list[dict[str, Any]] = []
    for module in modules:
        result = _resolve_one_module_tier(verb, canonical, module, plan_id)
        if not isinstance(result, dict):
            return None
        results.append(result)
    return _combine_module_tier_results(results)


# =============================================================================
# Deliverable chain-tail rung deferral (one module build per deliverable)
# =============================================================================
#
# The operator ruling: when a deliverable's per-task ``module-tests`` rung
# always exceeds the per-task limit, the deliverable builds ONCE, at its chain
# tail. The decision is recorded on the task ladder, which every leaf already
# reads:
#
# * ``verification.owed_rung: chain_tail`` — this task carries the deliverable's
#   owed rung; it hands the build back and closes ``--verification-owed``.
# * ``verification.owed_rung: deferred`` — an earlier task of the same
#   deliverable; it closes per-task and hands nothing back.
# * absent — today's behaviour, unchanged: every task carries its own rung.
#
# The deferral applies ONLY to a rung whose ``architecture resolve`` reported
# ``exceeds_bash_ceiling: true`` — a MEASURED duration over the ceiling. An
# unmeasured command also fails closed to ``orchestrator``, but nothing has been
# measured, so no deferral decision is recorded and the live re-resolve still
# routes.
OWED_RUNG_CHAIN_TAIL = 'chain_tail'
OWED_RUNG_DEFERRED = 'deferred'
_MODULE_TESTS_STEP = 'verify:module-tests'


def _canonical_resolves_for_project(canonical: str, plan_id: str) -> bool:
    """Return True when ``architecture resolve --command {canonical}`` resolves.

    The leaf's canonical-verify step resolves the canonical through this same
    seam and records an unresolved canonical as ``skipped``. Substituting a
    canonical step the project does not resolve would skip a verification the
    original command performed, so the routing pass keeps the command instead.
    """
    result = _invoke_architecture_resolve(['--command', canonical], plan_id)
    if not isinstance(result, dict) or result.get('status') != 'success':
        return False
    executable = result.get('executable')
    return isinstance(executable, str) and bool(executable.strip())


def _module_tests_step_for(command: str, plan_id: str) -> tuple[str | None, dict[str, Any] | None]:
    """Resolve *command* and return its phase-5 step id when it is the module-tests rung.

    Returns ``(step_id, resolve_toon)``. ``step_id`` is ``None`` when the
    command is not a resolvable build command, or is any verb other than
    ``module-tests`` — the per-task TEST rung the deferral applies to. The
    whole-bundle ``verify`` verb maps to the same phase-5 step
    (``verify:module-tests``) but is a different rung, so it is deliberately
    excluded: the operator ruling is about the per-task module-tests build, and
    widening it to ``verify`` would keep a command whose routing contract is
    unchanged.
    """
    parsed = _parse_verification_command(command)
    if parsed is None:
        return None, None
    verb, _ = parsed
    if verb != 'module-tests':
        return None, None
    return _verb_to_phase_5_step(verb), _resolve_command_tier(command, plan_id)


def _chain_order(numbers: list[int], depends_on: dict[int, list[int]]) -> list[int]:
    """Order one deliverable's task numbers by their ``depends_on`` chain.

    A stable topological order restricted to *numbers*, where a dependency that
    leaves the set is followed THROUGH: task 1 depending on outside task 2, which
    in turn depends on group task 3, must place 3 before 1. Reading only the
    dependencies inside the set would call 1 ready immediately and put the tail
    ahead of the task it depends on. Ties break on the task number so the result
    is deterministic. A cycle cannot swallow a task — any remainder is appended
    in number order — because a planning defect must not silently drop a rung.
    """
    group = set(numbers)
    predecessors: dict[int, set[int]] = {}
    for number in numbers:
        reached: set[int] = set()
        stack = list(depends_on.get(number, []))
        visited: set[int] = set()
        while stack:
            dependency = stack.pop()
            if dependency in visited:
                continue
            visited.add(dependency)
            if dependency in group:
                reached.add(dependency)
                continue
            # Outside the group: keep walking so a group member behind it is
            # still ordered before this task.
            stack.extend(depends_on.get(dependency, []))
        predecessors[number] = reached

    remaining = sorted(numbers)
    emitted: list[int] = []
    while remaining:
        ready = [n for n in remaining if all(dep not in remaining for dep in predecessors[n])]
        if not ready:
            emitted.extend(remaining)
            break
        emitted.append(ready[0])
        remaining.remove(ready[0])
    return emitted


def _plan_module_tests_chain_tail_deferral(
    plan_id: str,
) -> tuple[dict[int, str], list[dict[str, Any]], set[tuple[int, str]]]:
    """Decide which task of each (deliverable, rung command) group carries the owed rung.

    The operator ruling this implements: **one full module build per
    deliverable.** When a deliverable's per-task ``module-tests`` rung resolves
    ``orchestrator`` from a MEASURED learned duration that exceeds the Bash
    ceiling, every task deferring on its own would pay the same build once per
    task. So the rung is placed on the LAST task of that (deliverable, command)
    group's chain and the earlier tasks close without the owed hold.

    The discriminator is ``exceeds_bash_ceiling`` on the resolve TOON, NOT the
    tier alone: ``orchestrator`` is also what an UNMEASURED command resolves to
    (fail-closed), and an unmeasured command keeps today's behaviour — no
    deferral decision is recorded for it, because a duration nobody has measured
    cannot say the build will always exceed the limit. The stamp is advisory:
    the leaf still re-resolves live, so a run that later measures below the
    limit is not forced to defer.

    Returns ``(decisions, summary, decided_pairs)`` where ``decisions``
    maps task number to ``chain_tail`` or ``deferred``, ``summary`` is the
    manifest record list (one entry per deliverable the decision touched), and
    ``decided_pairs`` names the ``(deliverable, rung command)`` pairs a live
    decision still covers — a stamp whose own pair is absent from it has no
    current evidence and is stale. Keying staleness on the PAIR, not the
    deliverable alone, is what keeps a two-module deliverable's modules
    independent: re-measuring one module below the limit clears that module's
    stamps and leaves the other module's untouched.
    """
    tasks_dir = get_plan_dir(plan_id) / 'tasks'
    if not tasks_dir.is_dir():
        return {}, [], set()

    candidates: dict[int, tuple[int, str]] = {}  # task number -> (deliverable, rung command)
    depends_on: dict[int, list[int]] = {}
    for task_path in sorted(tasks_dir.glob('TASK-*.json')):
        try:
            task = read_json(task_path, default=None)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(task, dict):
            continue
        number = task.get('number')
        if not isinstance(number, int):
            continue
        deps: list[int] = []
        for dep in task.get('depends_on') or []:
            if isinstance(dep, int):
                deps.append(dep)
                continue
            digits = ''.join(ch for ch in str(dep) if ch.isdigit())
            if digits:
                deps.append(int(digits))
        depends_on[number] = deps
        verification = task.get('verification')
        if not isinstance(verification, dict):
            continue
        deliverable = task.get('deliverable', 0)
        deliverable = deliverable if isinstance(deliverable, int) else 0
        commands = verification.get('commands')
        if not isinstance(commands, list):
            continue
        # The previous compose's decision is re-measured from the rung command it
        # recorded: a deferred task's command was dropped by today's routing, so
        # without it a re-compose would lose the rung and clear the decision.
        recorded_command = verification.get('owed_rung_command')
        if isinstance(recorded_command, str):
            step_id, toon = _module_tests_step_for(recorded_command, plan_id)
            if step_id == _MODULE_TESTS_STEP and isinstance(toon, dict):
                if toon.get('execution_tier') == 'orchestrator' and toon.get('exceeds_bash_ceiling') is True:
                    candidates[number] = (deliverable, recorded_command)
                    continue
        for command in commands:
            if not isinstance(command, str):
                continue
            step_id, toon = _module_tests_step_for(command, plan_id)
            if step_id != _MODULE_TESTS_STEP or not isinstance(toon, dict):
                continue
            if toon.get('execution_tier') != 'orchestrator' or toon.get('exceeds_bash_ceiling') is not True:
                continue
            candidates[number] = (deliverable, command)
            break

    if not candidates:
        return {}, [], set()

    # Group by (deliverable, rung command), not by deliverable alone: a
    # deliverable that spans two modules carries two distinct module-tests rungs,
    # and collapsing them would defer one module's build behind the other's tail.
    by_group: dict[tuple[int, str], list[int]] = {}
    for number, (deliverable, command) in candidates.items():
        by_group.setdefault((deliverable, command), []).append(number)

    decisions: dict[int, str] = {}
    summary: list[dict[str, Any]] = []
    for deliverable, command in sorted(by_group):
        ordered = _chain_order(sorted(by_group[(deliverable, command)]), depends_on)
        tail = ordered[-1]
        for number in ordered:
            decisions[number] = OWED_RUNG_CHAIN_TAIL if number == tail else OWED_RUNG_DEFERRED
        summary.append(
            {
                'deliverable': deliverable,
                'rung': command,
                'chain_tail_task': tail,
                'deferred_task_count': len(ordered) - 1,
                'cause': 'measured_module_tests_above_ceiling',
            }
        )
    return decisions, summary, set(by_group)


def _route_task_verification_commands(
    plan_id: str, body: dict[str, Any], routed_steps: set[str] | None = None
) -> tuple[int, list[tuple[Path, str]]]:
    """Walk plan tasks; route verification commands by ``execution_tier``.

    For each ``TASK-*.json`` under ``{plan_dir}/tasks/``:

    - Skip the task when it has no ``verification.commands`` list.
    - Classify each command via ``_resolve_command_tier``.
    - ``orchestrator`` → resolve the command's canonical identity: the
      ``--canonical`` flag when present, otherwise a profile mapped through
      ``PROFILE_PATTERNS`` only when every active profile maps to one canonical
      and the args change what it runs (a profile or module restriction),
      otherwise the verb. A derived canonical that differs from the verb-only
      step composes a matching ``verify:{canonical}`` step once when resolvable
      and it resolves for the project; otherwise the verb maps to its phase-5
      step ID (canonical map first; unmapped verbs generalize to the bare
      ``verify:{verb}`` step, logged per routed verb). Append (de-duped) to
      ``body['phase_5']['verification_steps']`` and drop the command from the
      task's ``verification.commands`` while recording it in
      ``verification.routed_commands`` so a later compose re-derives the step
      from live resolution — no leaf ever runs an orchestrator-tier command
      inline. ``compile`` and ``test-compile`` are resolvable verify canonicals
      and route like every other build. A recorded command whose tier drops to
      per_task or fails to resolve is restored to ``verification.commands``.
      Three kinds of command stay with the task: the defensive raw-shell /
      non-``plan-marshall:build-`` case (verb unparseable); a changed-args
      command with no single derivable canonical, an unresolvable derived step
      or one that does not resolve for the project, or a canonical that maps
      only to the verb-only step the restriction would lose; and a verb that is
      a KNOWN canonical build command with no phase-5 verify gate (one whose
      ``verify:{verb}`` generalization does not resolve). Routing the carve-out
      would append an unresolvable step and fail the whole compose
      (``unresolvable_step``); keeping these with the task is the per_task
      fallback the leaf re-resolves live.
    - ``per_task`` → set ``verification.bash_timeout_seconds`` on the task
      (overwriting any prior value so re-compose is deterministic). When
      multiple ``per_task`` commands share a task, the maximum
      ``bash_timeout_seconds`` wins — the dispatched sub-agent honours the
      most-demanding command.
    - No tier (non-build / unresolvable) → leave the command in place, no
      annotation.

    The function mutates ``body`` in place but STAGES (does not persist) each
    task's JSON rewrite. Returns ``(mutated_tasks, pending_writes)`` where
    ``mutated_tasks`` is the count of tasks whose verification dict changed
    (for downstream logging) and ``pending_writes`` is the list of
    ``(task_path, serialized_json)`` rewrites the caller commits via
    ``_persist_task_rewrites`` only AFTER the compose-time resolution gate
    passes. Deferring the persistence closes a data-loss bug: an unresolvable
    routed ``verify:{verb}`` step fails compose after the task files would
    otherwise already have been rewritten, silently dropping the original
    verification command from disk.

    ``routed_steps``, when supplied, collects every step ID appended from a
    declared task command so the later footprint pre-filter can keep a routed
    e2e step the task asked for after the command has left the task.
    """
    # The canonical build-command vocabulary registry — the single source of
    # truth the build-phase-canonical carve-out below derives from.
    from extension_base import ALL_CANONICAL_COMMANDS

    tasks_dir = get_plan_dir(plan_id) / 'tasks'
    if not tasks_dir.is_dir():
        return 0, []

    phase_5 = body.setdefault('phase_5', {})
    verification_steps = phase_5.setdefault('verification_steps', [])
    if not isinstance(verification_steps, list):
        verification_steps = list(verification_steps)
        phase_5['verification_steps'] = verification_steps
    # De-dup helper: track membership for O(1) lookup while preserving order.
    seen_steps: set[str] = set(verification_steps)

    # The chain-tail deferral decision, computed BEFORE the walk so the pass can
    # keep each group's rung on that group's last task and drop it from the
    # earlier ones. An empty map means no (deliverable, command) group has a
    # measured over-ceiling module-tests rung — today's behaviour, untouched.
    rung_decisions, rung_summary, decided_pairs = _plan_module_tests_chain_tail_deferral(plan_id)
    if rung_summary:
        phase_5['owed_rung_deferral'] = rung_summary
    else:
        phase_5.pop('owed_rung_deferral', None)

    mutated_tasks = 0
    pending_writes: list[tuple[Path, str]] = []
    for task_path in sorted(tasks_dir.glob('TASK-*.json')):
        try:
            task = read_json(task_path, default=None)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(task, dict):
            continue
        verification = task.get('verification')
        if not isinstance(verification, dict):
            continue
        commands = verification.get('commands')
        if not isinstance(commands, list):
            continue
        raw_routed = verification.get('routed_commands')
        recorded_routed = [cmd for cmd in raw_routed if isinstance(cmd, str)] if isinstance(raw_routed, list) else []
        task_number = task.get('number')
        rung = rung_decisions.get(task_number) if isinstance(task_number, int) else None
        deliverable = task.get('deliverable', 0)
        deliverable = deliverable if isinstance(deliverable, int) else 0
        recorded_command = verification.get('owed_rung_command')
        # A stamp the live decision no longer covers is stale — the duration was
        # re-measured, or that group's chain tail no longer qualifies. The
        # check is per (deliverable, command), never per deliverable: a two-module
        # deliverable whose module B is re-measured below the limit must clear
        # module B's stamps while module A's stay. It also covers a task whose
        # rung command was dropped by an earlier compose (no command left to
        # re-measure): its recorded command is what the pair is formed from.
        stale_rung = (
            verification.get('owed_rung') is not None
            and rung is None
            and (deliverable, recorded_command) not in decided_pairs
        )
        if stale_rung:
            verification.pop('owed_rung', None)
            verification.pop('owed_rung_command', None)
        # A task that joined the group later can move the previous chain tail to
        # `deferred`. Such a task has no command left to re-measure, so its old
        # `chain_tail` stamp must be rewritten HERE — otherwise the group would
        # carry two chain tails and hand the same build back twice.
        restamped = False
        if rung is not None and verification.get('owed_rung') not in (None, rung):
            verification['owed_rung'] = rung
            restamped = True
        if not commands and not recorded_routed and not stale_rung and not restamped:
            continue

        kept_commands: list[Any] = []
        routed_kept: list[str] = []
        per_task_timeout: int | None = None
        changed = stale_rung or restamped
        # One rung command is recorded per task in one pass; see the stamp site.
        recorded_this_pass = False
        # The decision pass prefers the command the previous compose recorded
        # (see the recorded-command re-measure above). When that command still
        # qualifies, the routing pass must keep it: recording a DIFFERENT (even
        # qualifying) command here would diverge from the decision on the next
        # compose, because the decision would then re-measure this one instead.
        if rung is not None and isinstance(recorded_command, str):
            recorded_step, recorded_toon = _module_tests_step_for(recorded_command, plan_id)
            if (
                recorded_step == _MODULE_TESTS_STEP
                and isinstance(recorded_toon, dict)
                and recorded_toon.get('execution_tier') == 'orchestrator'
                and recorded_toon.get('exceeds_bash_ceiling') is True
            ):
                recorded_this_pass = True
        route_items: list[Any] = list(commands)
        seen_recorded = {raw for raw in commands if isinstance(raw, str)}
        for recorded in recorded_routed:
            if recorded not in seen_recorded:
                route_items.append(recorded)
                seen_recorded.add(recorded)
        for raw in route_items:
            if not isinstance(raw, str):
                kept_commands.append(raw)
                continue
            resolve_toon = _resolve_command_tier(raw, plan_id)
            tier = resolve_toon.get('execution_tier') if isinstance(resolve_toon, dict) else None
            # The DECISION this pass records rests on a command whose tier is
            # orchestrator AND whose duration was MEASURED above the ceiling. A
            # command that is merely orchestrator-tier (an unmeasured one fails
            # closed to that tier) did not decide anything, so recording it would
            # hand a later compose a command it re-measures as non-qualifying —
            # the deferral would vanish on the second compose.
            qualifies = (
                tier == 'orchestrator'
                and isinstance(resolve_toon, dict)
                and resolve_toon.get('exceeds_bash_ceiling') is True
            )
            if tier == 'orchestrator':
                parsed = _parse_verification_command(raw)
                if parsed is None:
                    # Defensive: classifier said orchestrator but we cannot
                    # extract the verb. Leave the command in place so the
                    # mapping mismatch is observable in the next compose.
                    kept_commands.append(raw)
                    continue
                verb, command_args = parsed
                default_step_id = _verb_to_phase_5_step(verb)
                step_id = default_step_id
                if rung == OWED_RUNG_CHAIN_TAIL and verb == 'module-tests':
                    # The deliverable's rung is RECORDED here, not retained as a
                    # task command: the orchestrator-tier command keeps today's
                    # routing (dropped from the task, the step appended below), and
                    # the chain-tail task is the one the leaf lets hand the build
                    # back. Retaining the command would schedule the same module
                    # build twice — once through the task's hand-back and once
                    # through the end-of-phase step. The recorded command is what
                    # a later compose re-measures, since the command itself is
                    # gone by then.
                    #
                    # The FIRST QUALIFYING module-tests command seen in this pass
                    # wins. A task can carry two modules' rungs (a deliverable
                    # spanning two modules); a later qualifying command must not
                    # overwrite the one the decision was taken on, and a merely
                    # orchestrator-tier (unmeasured) command ahead of it did not
                    # decide anything and must not be recorded at all — the field
                    # is one command, the task is one tail, and a re-compose
                    # re-measures exactly this command.
                    verification['owed_rung'] = OWED_RUNG_CHAIN_TAIL
                    if qualifies and not recorded_this_pass:
                        verification['owed_rung_command'] = raw
                        recorded_this_pass = True
                elif rung == OWED_RUNG_DEFERRED and verb == 'module-tests':
                    verification['owed_rung'] = OWED_RUNG_DEFERRED
                    if qualifies and not recorded_this_pass:
                        verification['owed_rung_command'] = raw
                        recorded_this_pass = True
                args_change_build = _command_args_change_build(command_args)
                canonical_candidate = _parse_canonical_flag(raw)
                if canonical_candidate is None and args_change_build:
                    canonical_candidate = _canonical_from_profile_args(command_args)
                if canonical_candidate is not None:
                    derived_step = _verb_to_phase_5_step(canonical_candidate) or f'verify:{canonical_candidate}'
                    verb_only_step = default_step_id or f'verify:{verb}'
                    if derived_step != verb_only_step:
                        if _check_step_resolvable(derived_step, 'phase_5').get(
                            'resolvable'
                        ) and _canonical_resolves_for_project(canonical_candidate, plan_id):
                            step_id = derived_step
                            _emit_decision_log(
                                plan_id,
                                '(plan-marshall:manage-execution-manifest:compose) '
                                'execution_tier routing — orchestrator-tier command '
                                f'canonical {canonical_candidate!r} differs from the '
                                f'verb-only step {verb_only_step!r}; routed to '
                                f'phase-5 step {step_id!r}',
                            )
                        else:
                            _emit_decision_log(
                                plan_id,
                                '(plan-marshall:manage-execution-manifest:compose) '
                                'execution_tier routing — orchestrator-tier command '
                                f'canonical {canonical_candidate!r} has no resolvable '
                                f'phase-5 step {derived_step!r} or does not resolve '
                                'for the project; kept with the task',
                            )
                            kept_commands.append(raw)
                            continue
                    elif args_change_build:
                        _emit_decision_log(
                            plan_id,
                            '(plan-marshall:manage-execution-manifest:compose) '
                            'execution_tier routing — orchestrator-tier command '
                            f'verb {verb!r} carries args that change the build but '
                            f'canonical {canonical_candidate!r} maps only to the '
                            f'verb-only step {verb_only_step!r}; kept with the task',
                        )
                        kept_commands.append(raw)
                        continue
                elif args_change_build:
                    _emit_decision_log(
                        plan_id,
                        '(plan-marshall:manage-execution-manifest:compose) '
                        'execution_tier routing — orchestrator-tier command '
                        f'verb {verb!r} carries args that change the build but no '
                        'canonical could be derived; kept with the task',
                    )
                    kept_commands.append(raw)
                    continue
                if step_id is None:
                    candidate = f'verify:{verb}'
                    # A KNOWN canonical build command with no phase-5 verify
                    # gate would have an unresolvable ``verify:{verb}``
                    # generalization. Routing it would append an unresolvable
                    # step and fail the WHOLE compose (``unresolvable_step``),
                    # so keep such a command with the task (the per_task
                    # fallback the leaf re-resolves live) rather than routing it
                    # to a nonexistent gate. Restricted to KNOWN canonical
                    # commands so a genuinely custom / typo'd verb still routes
                    # and fails loud, as before. ``compile`` and
                    # ``test-compile`` resolve now and route normally.
                    if verb in ALL_CANONICAL_COMMANDS and not _check_step_resolvable(candidate, 'phase_5').get(
                        'resolvable'
                    ):
                        _emit_decision_log(
                            plan_id,
                            '(plan-marshall:manage-execution-manifest:compose) '
                            'execution_tier routing — orchestrator-tier build verb '
                            f'{verb!r} (from a derived verification command) is a '
                            'canonical build command with no phase-5 verify gate; '
                            'kept with the task rather than routed to the '
                            f'unresolvable step {candidate!r}',
                        )
                        kept_commands.append(raw)
                        continue
                    # Non-canonical verb (e.g. a custom build target) on an
                    # orchestrator-tier command: route to the generalized bare
                    # ``verify:{verb}`` step ID (boundary-normalization
                    # contract — bare, no ``default:`` prefix) so no leaf ever
                    # runs an orchestrator-tier command inline. Name the routed
                    # verb in the decision log — the canonical map did not
                    # cover it, and a silent route would be unobservable.
                    step_id = candidate
                    _emit_decision_log(
                        plan_id,
                        '(plan-marshall:manage-execution-manifest:compose) '
                        'execution_tier routing — routed non-canonical '
                        f'orchestrator-tier verb {verb!r} to phase-5 step '
                        f'{step_id!r}',
                    )
                if step_id not in seen_steps:
                    verification_steps.append(step_id)
                    seen_steps.add(step_id)
                if routed_steps is not None:
                    routed_steps.add(step_id)
                routed_kept.append(raw)
                continue
            if tier == 'per_task':
                bash_timeout = resolve_toon.get('bash_timeout_seconds') if isinstance(resolve_toon, dict) else None
                if isinstance(bash_timeout, int):
                    if per_task_timeout is None or bash_timeout > per_task_timeout:
                        per_task_timeout = bash_timeout
                kept_commands.append(raw)
                continue
            # No tier or unresolvable → leave the command in place.
            kept_commands.append(raw)

        if kept_commands != commands:
            verification['commands'] = kept_commands
            changed = True
        existing_routed = verification.get('routed_commands')
        if routed_kept:
            if existing_routed != routed_kept:
                verification['routed_commands'] = routed_kept
                changed = True
        elif 'routed_commands' in verification:
            del verification['routed_commands']
            changed = True
        # Always write the timeout when at least one per_task command was
        # classified — repeat composes converge on the same value.
        existing_timeout = verification.get('bash_timeout_seconds')
        if per_task_timeout is not None:
            if existing_timeout != per_task_timeout:
                verification['bash_timeout_seconds'] = per_task_timeout
                changed = True
        else:
            # No per_task commands survived: strip any stale annotation so
            # re-composes after a tier shift do not leave the field behind.
            if 'bash_timeout_seconds' in verification:
                del verification['bash_timeout_seconds']
                changed = True

        if changed:
            task['verification'] = verification
            # STAGE the rewrite — do NOT persist it here. Committing the task
            # rewrite mid-routing is a data-loss bug: the later compose-time
            # resolution gate (``check_emitted_steps_resolvable``) can still fail
            # the whole compose with ``unresolvable_step`` when a routed
            # ``verify:{verb}`` canonical is not in ``_verify_canonicals_universe()``.
            # On that failure path ``write_manifest`` is never reached, but a
            # command already dropped from disk is gone. The caller persists these
            # staged writes only AFTER the resolution gate passes.
            pending_writes.append((task_path, json.dumps(task, indent=2) + '\n'))
            mutated_tasks += 1

    return mutated_tasks, pending_writes


def _persist_task_rewrites(pending_writes: list[tuple[Path, str]]) -> None:
    """Commit the staged task-file rewrites accumulated by the compose passes.

    Called by ``cmd_compose`` only AFTER the compose-time step-resolution gate
    (``check_emitted_steps_resolvable``) passes, so a compose that fails
    ``unresolvable_step`` never mutates task files on disk — the original
    verification commands survive for the retry. Two producers stage here: the
    ``execution_tier`` command routing pass and the per-task gate append.
    """
    for task_path, payload in pending_writes:
        task_path.write_text(payload, encoding='utf-8')


def _log_execution_tier_routing(plan_id: str, mutated_tasks: int, phase_5_steps: list[str]) -> None:
    """Emit one decision-log entry summarising the execution_tier routing pass.

    Logged regardless of whether any task was mutated so the routing is
    observable from ``decision.log`` for every compose call. The entry
    names both the count of touched tasks and the final phase-5 step list
    so retrospective audits can correlate manifest content with task-file
    mutations.
    """
    message = (
        '(plan-marshall:manage-execution-manifest:compose) execution_tier routing — '
        f'mutated_tasks={mutated_tasks}, phase_5.verification_steps={phase_5_steps}'
    )
    _emit_decision_log(plan_id, message)


# =============================================================================
# Per-task gate stamping (the gate reaches the task, not only the phase)
# =============================================================================
#
# The six-row matrix and the request/project gate composition settle the phase-5
# step list, and ``_route_task_verification_commands`` routes COMMANDS the other
# way — from a task up to a step. Neither puts a gate INTO a task, so a gate
# stamped ``per_task`` had no leaf that ran it: the tier says the step executes
# inline with the work, and the task's own ``verification.commands`` is what the
# dispatched sub-agent reads. This pass closes that gap for the gate canonicals.
#
# It is scoped to the quality gate on purpose. ``module-tests`` / ``compile`` /
# ``verify`` reach a task through ``architecture derive-verification`` already,
# so appending them here would run the same build twice; the quality gate is the
# whole-tree check that carries no per-task derivation of its own.

#: Gate canonicals whose resolved command belongs in a task's
#: ``verification.commands`` when the composer stamps them ``per_task``.
_PER_TASK_GATE_CANONICALS = frozenset({'quality-gate'})


def _per_task_gate_commands(plan_id: str, tier_records: list[dict[str, str]]) -> tuple[list[str], bool]:
    """Resolved executables of the composed gates stamped ``per_task``, plus an unresolved flag.

    Reads the stamp the composer just recorded and resolves each gate canonical
    through ``architecture resolve`` — the seam phase 4 stamps derived task
    commands with — so the appended string is the architecture's own executable
    rather than a guess, and passes the top-level ``--plan-id`` because the string
    is persisted onto the task. An ``orchestrator``-tier gate is skipped: no leaf
    runs it inline. A gate that resolves to no executable contributes nothing and
    is named in a ``[STATUS]`` line, because a diagnosable skip is not a silent one
    (the ADR-010 status-bearing-gate semantic every sibling pre-filter follows);
    the phase-level step is already stamped either way.

    The second return value says an APPLICABLE gate failed to resolve. That is not
    the same fact as "no gate is stamped any more": an unresolvable lookup leaves
    the caller's recorded commands in place, because a transient resolve failure
    must not withdraw a command the current stamp still covers.
    """
    gate_commands: list[str] = []
    unresolved = False
    for record in tier_records:
        if record.get('tier') != 'per_task':
            continue
        bare = canonicalize_step_key(record['step_id'])
        if not bare.startswith(_CANONICAL_VERIFY_PREFIX):
            continue
        canonical = bare[len(_CANONICAL_VERIFY_PREFIX) :]
        if canonical not in _PER_TASK_GATE_CANONICALS:
            continue
        resolved = _invoke_architecture_resolve(['--command', canonical], plan_id, top_level_plan_id=True)
        executable = resolved.get('executable') if isinstance(resolved, dict) else None
        if isinstance(resolved, dict) and resolved.get('execution_tier') == 'orchestrator':
            # The stamp is a snapshot; THIS lookup is the fresher verdict, and a
            # gate the live resolve places at orchestrator tier is not run inline
            # by any leaf, so it is not appended. The phase-level step stays.
            continue
        if not (isinstance(executable, str) and executable):
            unresolved = True
            _emit_decision_log(
                plan_id,
                '(plan-marshall:manage-execution-manifest:compose) [STATUS] per_task_gate_unresolvable — '
                f'{canonical!r} is stamped per_task but no executable resolved; the phase-level step is '
                'kept, no task command was appended, and a previously appended command is preserved',
            )
            continue
        if executable not in gate_commands:
            gate_commands.append(executable)
    return gate_commands, unresolved


def _append_per_task_gate_commands(
    plan_id: str,
    tier_records: list[dict[str, str]],
    pending_writes: list[tuple[Path, str]],
) -> tuple[int, int]:
    """Give each verification-bearing task the commands of its per_task gates.

    A task is applicable when it carries a ``verification`` dict with a
    ``commands`` list — the same block the leaf reads. The gate command is
    appended after the commands the task already carried, de-duplicated, and the
    append is RECORDED on the task (``verification.per_task_gate_commands``) so a
    later compose can withdraw a command this pass added once its step is no
    longer stamped ``per_task``: without the record a tier flip would leave a
    gate command on the task forever, and the stamp's own volatility makes that
    flip ordinary. Only a command this pass recorded is ever withdrawn, so a
    command the deriver or the plan authored is not claimed and not removed.

    The rewrite is STAGED into *pending_writes* rather than persisted: an
    already-staged payload for the same task is read back and updated in place,
    so this pass cannot drop the execution_tier routing pass's change to that
    task, and a compose that fails a later gate never leaves a task file
    mutated.

    A gate whose executable did not resolve this time does not withdraw anything:
    the stamp still covers it, and a transient resolve failure is not a tier
    change. Only a stamp that no longer covers a recorded command withdraws it.

    Returns the number of task lists the pass appended to and the number it
    withdrew from — two counts because a withdrawal-only compose is not an
    append, and one count would report the inverse of what happened.
    """
    gate_commands, unresolved = _per_task_gate_commands(plan_id, tier_records)
    tasks_dir = get_plan_dir(plan_id) / 'tasks'
    if not tasks_dir.is_dir():
        return 0, 0
    staged_index = {path: index for index, (path, _payload) in enumerate(pending_writes)}
    appended_tasks = 0
    withdrawn_tasks = 0
    for task_path in sorted(tasks_dir.glob('TASK-*.json')):
        try:
            staged = staged_index.get(task_path)
            task = json.loads(pending_writes[staged][1]) if staged is not None else read_json(task_path, default=None)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(task, dict):
            continue
        verification = task.get('verification')
        if not isinstance(verification, dict):
            continue
        commands = verification.get('commands')
        if not isinstance(commands, list):
            continue
        recorded = verification.get('per_task_gate_commands')
        recorded_commands = (
            [entry for entry in recorded if isinstance(entry, str)] if isinstance(recorded, list) else []
        )
        withdrawal = [command for command in recorded_commands if command not in gate_commands]
        if unresolved:
            # The gate is still stamped, but its executable did not resolve this
            # time. A transient lookup failure must not withdraw a command the
            # current stamp still covers, so only appends happen.
            withdrawal = []
        missing = [command for command in gate_commands if command not in commands]
        if not withdrawal and not missing:
            continue
        kept = [command for command in commands if command not in withdrawal]
        verification['commands'] = [*kept, *missing]
        # The record owns only what THIS pass added plus what an earlier pass
        # added and this one still covers — never a command that was already in
        # the list, so a plan-authored literal is neither claimed nor withdrawn.
        owned = [*[command for command in recorded_commands if command not in withdrawal], *missing]
        if owned:
            verification['per_task_gate_commands'] = owned
        else:
            verification.pop('per_task_gate_commands', None)
        task['verification'] = verification
        payload = json.dumps(task, indent=2) + '\n'
        if staged is not None:
            pending_writes[staged] = (task_path, payload)
        else:
            pending_writes.append((task_path, payload))
        if missing:
            appended_tasks += 1
        if withdrawal:
            withdrawn_tasks += 1
    return appended_tasks, withdrawn_tasks


# =============================================================================
# Per-step execution_tier stamping (compose-time ADVISORY snapshot)
# =============================================================================
#
# The command-level ``_route_task_verification_commands`` pass above routes each
# TASK's verification COMMANDS by tier. The stamping pass below is the peer for
# the whole-tree phase-5 verification STEPS: it records every entry of the FINAL
# ``phase_5.verification_steps`` list with the ``execution_tier``
# (``per_task`` | ``orchestrator``) that ``architecture resolve`` reports AT
# COMPOSE TIME.
#
# The stamp is ADVISORY, not authoritative. The tier is derived from
# ``bash_timeout_seconds``, which ``_cmd_client_build._lookup_bash_timeout``
# computes from ``timeout_get(command_key, ...)`` — the ADAPTIVE learned build
# duration persisted in run-config. That quantity moves every time the command
# runs, so a step whose learned duration sits near the foreground window (the
# seam's ``foreground_window_seconds`` beside its ceiling, resolved per active
# target) can and
# does cross the window between compose and execute: the same compose, over the
# same plan, with no code change, has stamped ``verify:coverage=per_task`` and
# then ``verify:coverage=orchestrator`` after a single intervening build. A
# compose-time snapshot of a moving quantity cannot be a durable routing fact.
#
# The ROUTING AUTHORITY is therefore the LIVE ``architecture resolve`` the leaf
# performs when it runs the step — see
# ``phase-5-execute/standards/canonical_verify.md`` § Workflow steps 1-2. The
# leaf honours the tier that resolve returns AT EXECUTE TIME and never routes a
# build on the stamp alone. Beyond the record list itself, the stamp's one
# durable write is the converging per-task gate append below; otherwise its job
# is planning and observability — it tells the orchestrator how many
# orchestrator-tier steps to expect and records what the tier looked like when
# the plan was composed.
#
# See ``ref-workflow-architecture/standards/agents.md`` § "Leaf cannot reap a
# backgrounded build" and ``standards/decision-rules.md`` § "execution_tier
# Stamping".


def _resolve_step_execution_tier(canonical: str, plan_id: str) -> str:
    """Resolve a phase-5 canonical-verify step's compose-time ``execution_tier``.

    Subprocesses the whole-tree ``architecture resolve --command {canonical}``
    (no ``--module`` — phase-5 verification steps are whole-tree gates; see
    :func:`_invoke_architecture_resolve` for the shared subprocess/parse
    contract) and reads the ``execution_tier`` field the resolve TOON emits.
    Returns ``'orchestrator'`` or ``'per_task'``. Any failure — unresolvable
    executor, non-zero exit, unparseable TOON, non-success status, or an
    absent/unknown tier — defaults to ``'per_task'`` so the composer never
    emits an unresolved tier into the advisory record list.

    ``per_task`` is the PERMISSIVE default, NOT a safe floor: it is the value
    that would put a long build inline, where the host platform auto-backgrounds
    it past the foreground window (180s on the Claude target — the
    ``foreground_window_seconds`` the ``harness bash-timeout-ceiling`` seam
    states beside its ceiling, resolved per active target) and a
    leaf cannot reap it. It is acceptable here
    only because the stamp is advisory — the leaf re-resolves the tier live when
    it runs the step and routes on THAT verdict, so a wrong compose-time default
    cannot send a long build inline on its own.
    """
    parsed_toon = _invoke_architecture_resolve(['--command', canonical], plan_id)
    if parsed_toon is None:
        return 'per_task'
    tier = parsed_toon.get('execution_tier')
    return tier if tier in ('per_task', 'orchestrator') else 'per_task'


def _stamp_phase_5_step_execution_tier(plan_id: str, verification_steps: list[str]) -> list[dict[str, str]]:
    """Record the ADVISORY per-step ``execution_tier`` list for the final phase-5 verification steps.

    Returns a uniform-array record list — one ``{'step_id': <in-manifest step id>,
    'tier': <execution_tier>}`` object per selected phase-5 verification step, in
    list order. Each tier is the value ``architecture resolve`` reported AT
    COMPOSE TIME; because that value is derived from the adaptive learned build
    duration, it is a snapshot, not a durable fact, and the leaf re-resolves it
    live at execute time (see the module comment above and
    ``phase-5-execute/standards/canonical_verify.md`` § Workflow).
    The record-list form (rather than a keyed map) is dictated by the
    TOON storage format: a phase-5 step id (``verify:quality-gate``) contains a
    colon, and a colon-bearing TOON object KEY does not round-trip through
    ``parse_toon`` (it mis-splits on the first colon), whereas a QUOTED string
    VALUE inside a uniform array round-trips exactly. A built-in canonical-verify
    step (``verify:{canonical}``) resolves its tier via
    :func:`_resolve_step_execution_tier`; every other step id (an external
    ``project:`` / ``bundle:skill`` step, or a ``verify:{canonical}`` whose
    canonical is unresolvable) defaults to ``'per_task'``. The list is total over
    ``verification_steps`` — every selected phase-5 verification step carries a
    resolved tier and the composer never emits an unresolved tier.
    """
    records: list[dict[str, str]] = []
    for step in verification_steps:
        bare = canonicalize_step_key(step)
        if bare.startswith(_CANONICAL_VERIFY_PREFIX):
            canonical = bare[len(_CANONICAL_VERIFY_PREFIX) :]
            tier = _resolve_step_execution_tier(canonical, plan_id)
        else:
            tier = 'per_task'
        records.append({'step_id': step, 'tier': tier})
    return records


def _log_step_execution_tier_stamping(plan_id: str, records: list[dict[str, str]]) -> None:
    """Emit one decision-log entry summarising the per-step execution_tier stamping.

    Names each step id and the tier resolved at compose time so a retrospective
    can read the snapshot from ``decision.log`` without re-parsing the manifest.
    The line labels the record ``advisory`` because the stamped tier is derived
    from the adaptive learned build duration and the leaf routes on its own live
    re-resolve — a retrospective that finds the manifest disagreeing with an
    execute-time tier is reading expected behaviour, not a defect.
    """
    rendered = ', '.join(f'{r["step_id"]}={r["tier"]}' for r in records)
    message = (
        '(plan-marshall:manage-execution-manifest:compose) step_execution_tier stamping '
        '(advisory snapshot — leaf re-resolves live at execute time) — '
        f'{rendered}'
    )
    _emit_decision_log(plan_id, message)


# =============================================================================
# Command Handlers
# =============================================================================


# =============================================================================
# Execution-profile lane resolution
# =============================================================================
#
# Every lane-participating phase-6 element self-declares a ``lane:`` frontmatter
# block (``class`` / ``tier`` / ``prunable_when`` / ``cost_size``). The operator
# postures ``minimal`` / ``standard`` / ``full`` are cutoffs over those
# self-classifying elements on the lattice ``minimal ⊏ standard ⊏ full``. The closed
# enums, the class→default-tier table, and the resolution rules are owned by
# ``extension-api/standards/ext-point-lane-element.md`` — this composer is the
# single resolver that reads each element's block and applies the posture cutoff.


def _resolve_element_lane(step_id: str) -> dict[str, str] | None:
    """Resolve a phase-6 element's ``lane:`` block from its source doc.

    Built-in steps (bare or ``default:``-prefixed) resolve via the standards /
    workflow doc; ``project:`` steps resolve via the project-local
    ``{bare}/SKILL.md``. Other ``bundle:skill`` external steps have no
    project-local source and return ``None`` (not lane-participating here).
    """
    if step_id.startswith('project:'):
        bare = step_id[len('project:') :]
        skill_path = resolve_project_skill_path(f'{bare}/SKILL.md', base=_REPO_ROOT)
        return _read_frontmatter_lane(skill_path)
    if _is_external_step(step_id):
        return None
    return _read_frontmatter_lane(_resolve_standards_path(step_id))


#: The frontmatter ``persona`` value that puts a finalize step in the protected
#: security class. Derived from existing metadata rather than a step-id literal:
#: ``finalize-step-security-audit.md`` already declares it and its structural peer
#: ``finalize-step-simplify.md`` declares no ``persona`` at all, so the tag is an
#: existing discriminator. A future second security-class finalize step inherits the
#: protection by declaring the same persona — no list to update.
_SECURITY_CLASS_PERSONA = 'persona-security-expert'


def _is_security_class_step(step_id: str) -> bool:
    """Return True when ``step_id``'s source doc declares the security-class persona.

    Resolves the step's source the same way :func:`_resolve_element_lane` does
    (``project:`` steps via the project-local ``{bare}/SKILL.md``, built-ins via the
    standards / workflow doc, external ``bundle:skill`` steps unresolvable) and reads
    the top-level ``persona`` frontmatter scalar. An external step, a missing source,
    or an absent / different ``persona`` all read as NOT security-class.
    """
    if step_id.startswith('project:'):
        bare = step_id[len('project:') :]
        skill_path = resolve_project_skill_path(f'{bare}/SKILL.md', base=_REPO_ROOT)
        return _read_frontmatter_scalar(skill_path, 'persona') == _SECURITY_CLASS_PERSONA
    if _is_external_step(step_id):
        return False
    return _read_frontmatter_scalar(_resolve_standards_path(step_id), 'persona') == _SECURITY_CLASS_PERSONA


def _registered_step_identities(step_id: str) -> tuple[str, ...]:
    """The identity tokens a criterion may use to name ``step_id``.

    A step's registered identity is its canonical step id, the skill-name segment
    of that id (``plan-retrospective`` for ``plan-marshall:plan-retrospective``,
    which is how the registered id itself spells it), and the ``name`` scalar its
    source doc declares (``default:finalize-step-simplify`` for the built-in
    simplify step). Nothing else is an identity: a free-text variant of the step's
    description would let a criterion keep a step it never named, and a substring
    test would let ``x-finalize-step-simplify`` name ``finalize-step-simplify``.
    The source is resolved the same way :func:`_resolve_element_lane` resolves it,
    so identity and lane come from ONE document. A ``bundle:skill`` step has no
    project-local source, so its ``name`` leg drops out — an answered absence, the
    same one :func:`_resolve_element_lane` reports for it.
    """
    identities = [step_id]
    if step_id.startswith('project:'):
        bare = step_id[len('project:') :]
        path: Path | None = resolve_project_skill_path(f'{bare}/SKILL.md', base=_REPO_ROOT)
    elif _is_external_step(step_id):
        path = None
    else:
        path = _resolve_standards_path(step_id)
    if _is_external_step(step_id):
        # The registered id's own skill-name segment is part of its identity: a
        # criterion that writes ``plan-retrospective`` names a step whose
        # registered id is ``plan-marshall:plan-retrospective``.
        identities.append(step_id.rsplit(':', 1)[-1])
    if path is not None:
        declared = _read_frontmatter_scalar(path, 'name')
        if declared:
            identities.append(declared)
            identities.append(canonicalize_step_key(declared))
    unique: list[str] = []
    seen: set[str] = set()
    for identity in identities:
        lowered = identity.lower()
        if identity and lowered not in seen:
            seen.add(lowered)
            unique.append(identity)
    return tuple(unique)


def _criteria_named_steps(phase_6_steps: list[str], criteria: list[str]) -> dict[str, str]:
    """Map each step a criterion names to the first criterion that names it.

    Every step is matched by its REGISTERED identity alone (see
    :func:`_registered_step_identities`); a step no criterion names is absent from
    the mapping and stays subject to the posture cutoff. The criterion string is
    the value the compose result records when the step is kept, so the operator
    reads WHY it survived the cutoff rather than only that it did.
    """
    identities = {step: _registered_step_identities(step) for step in phase_6_steps}
    named: dict[str, str] = {}
    for criterion in criteria:
        for step, step_identities in identities.items():
            if step in named:
                continue
            if _manifest_criteria.criterion_naming_step(criterion, step_identities) is not None:
                named[step] = criterion
    return named


def _resolve_effective_lane(step_id: str, marshal_phase_6_map: dict[str, dict] | None) -> str | None:
    """Resolve the lane an element ACTUALLY runs at, for a step that survived selection.

    The stored ``lane`` is a REQUEST; this is the outcome. Composed from the same
    three primitives the lane pass uses — :func:`_resolve_element_lane` for the
    element's declared block, :func:`_lane_override_for` for the stored override,
    and :func:`_effective_lane_tier` for the precedence rule — evaluated PER STEP.

    It is deliberately NOT read off :func:`_apply_lane_resolution`: that pass
    early-returns ``(all, [], [])`` under the ``full`` posture, so a full-posture
    plan would carry exactly the bare ``lane: off`` this resolver exists to
    remove.

    Two fall-throughs cover the ``effective is None`` states, and both rest on the
    same fact: this is only ever called for a step that IS in the final list, so
    whatever the override asked for, it did not remove the element.

    - ``is_off`` with a resolvable class — the ``off`` did not drop the element
      (the ``full`` posture keeps everything), so the tier it runs at is the
      resolution with the override neutralized: declared ``tier`` ▸ class default.
    - no resolvable class at all — :func:`_apply_lane_resolution` keeps such an
      element unconditionally under EVERY posture, which is operationally what
      ``minimal`` means, so ``minimal`` is reported rather than the request.

    Returns the effective lane, or ``None`` when the element is not lane-participating
    and carries no ``off`` request — nothing about its stored value is then
    contradicted, so the caller leaves it untouched.
    """
    lane = _resolve_element_lane(step_id) or {}
    override = _lane_override_for(step_id, marshal_phase_6_map)
    effective, is_off = _effective_lane_tier(lane, override)
    if effective is not None:
        return effective
    if not is_off:
        return None
    neutralized, _ = _effective_lane_tier(lane, None)
    return neutralized if neutralized is not None else 'minimal'


def _apply_lane_resolution(
    phase_6_steps: list[str],
    posture: str,
    marshal_phase_6_map: dict[str, dict] | None,
    criterion_kept: dict[str, str] | None = None,
    criteria_state: str = _manifest_criteria.CRITERIA_NOT_APPLIED,
) -> tuple[list[str], list[dict[str, str]], list[tuple[str, str]]]:
    """Resolve the phase-6 step list under ``posture`` — returns (kept, dropped, warnings).

    ``full`` is a no-op (keep everything). For ``minimal`` / ``standard`` each
    lane-participating element is kept iff ``effective_tier ⊑ posture``; an
    element with no ``lane:`` block is not lane-participating and is always kept.
    The q-gate is never a phase-6 finalize step, so it is never reached here.
    ``automatic-review`` participates in this pass like any other lane element —
    its keep/drop is governed purely by its configured ``lane`` and lane tier,
    with no separate downstream force-add guard.

    ``dropped`` carries one ``{step, reason}`` record per removed element — the
    shared subtraction-record shape, replacing the former bare id list that the
    caller reported as a single aggregate line. Each reason names the element's
    effective tier and the posture cutoff that removed it, so the drop is
    diagnosable per step.

    **Required-step immunity.** The posture cutoff is a broad-brush projection, so
    it must not remove a step the plan's own success criteria or Done-when text
    requires. ``criterion_kept`` maps each step a criterion names to that
    criterion's text (built by :func:`_criteria_named_steps`); a step it names is
    KEPT, and the neutralisation is reported on the same ``warnings`` channel — in
    the same "neutralised, kept at the class-default tier" vocabulary — as the
    mandatory-finalize-floor immunity. It is that mechanism applied inside the ONE
    resolver: the criterion is an additional cause this pass honours, not a second
    resolution pass. An explicit ``off`` override is the operator's own per-element
    opt-out, never a posture cutoff, so this immunity does not overturn it.

    **Unreadable criteria fail closed.** ``criteria_state`` is the reader's answer
    (:func:`_manifest_criteria.plan_criteria`). When it is ``absent`` or
    ``unreadable`` the composer cannot show a step to be unnamed, so every step the
    posture would drop is kept and warned about rather than treated as "the criteria
    name nothing". ``not_applied`` (the default) means the caller supplied no
    criteria basis: the pass is then the pure configuration projection and neither
    keeps nor fails closed on criteria. That default is deliberately NOT
    ``readable``: the state is named rather than assumed, so a caller cannot
    silently inherit the fail-open projection as if it had read the criteria.
    """
    if posture == 'full':
        return list(phase_6_steps), [], []
    named = criterion_kept or {}
    kept: list[str] = []
    dropped: list[dict[str, str]] = []
    warnings: list[tuple[str, str]] = []
    for step in phase_6_steps:
        lane = _resolve_element_lane(step)
        if not lane or 'class' not in lane:
            kept.append(step)
            continue
        override = _lane_override_for(step, marshal_phase_6_map)
        keep, warning = _lane_keep_decision(lane, override, posture)
        if warning is not None:
            warnings.append((step, warning))
        if keep:
            kept.append(step)
            continue
        effective, is_off = _effective_lane_tier(lane, override)
        immunity = _required_step_immunity(step, posture, lane, effective, is_off, named, criteria_state)
        if immunity is not None:
            warnings.append((step, immunity))
            kept.append(step)
            continue
        reason = (
            f"explicit 'off' override opts this {lane.get('class')} element out"
            if is_off
            else f'effective tier {effective} exceeds the {posture} posture cutoff'
        )
        dropped.append({'step': step, 'reason': reason})
    return kept, dropped, warnings


#: The stable opening of the required-step immunity warning. Every such message
#: carries it, so a consumer that must tell the CUTOFF immunity from a DECLARATION
#: neutralisation (``lanes preview``'s ``lane_report[].reason``/``binds``) can do so
#: deterministically without parsing the rest of the sentence.
_REQUIRED_STEP_IMMUNITY_MARKER = 'required-step immunity'


def _required_step_immunity(
    step: str,
    posture: str,
    lane: dict[str, str],
    effective: str | None,
    is_off: bool,
    criterion_kept: dict[str, str],
    criteria_state: str,
) -> str | None:
    """The ``lane_warnings`` entry that keeps a required step, or ``None``.

    ``None`` means the drop stands: an explicit ``off`` opt-out (the operator's own
    decision, not the posture cutoff), a readable criteria set that does not name the
    step, or a caller that supplied no criteria basis at all
    (``not_applied``). Otherwise the message names the cutoff, the effective tier,
    the class-default tier the step is kept at, and the criterion — or the unreadable
    criteria state that forced the fail-closed keep — so the neutralised drop is
    never silent.
    """
    if is_off:
        return None
    if criteria_state == _manifest_criteria.CRITERIA_NOT_APPLIED:
        return None
    cls = lane.get('class', '')
    class_tier = _CLASS_DEFAULT_TIER.get(cls, '')
    if criteria_state == _manifest_criteria.CRITERIA_READABLE:
        criterion = criterion_kept.get(step)
        if criterion is None:
            return None
        because = f'the plan criteria name it: {criterion}'
    else:
        because = (
            f'the plan criteria could not be read ({criteria_state}), so a required step cannot be '
            'ruled out (fail closed)'
        )
    return (
        f'{_REQUIRED_STEP_IMMUNITY_MARKER} — the {posture} posture cutoff would drop this {cls} element '
        f'(effective tier {effective}) — kept because {because}; its class-default tier is {class_tier!r}'
    )


def _ceremony_prefilter_warnings(
    fired_steps: tuple[tuple[str, bool], ...],
    final_phase_6_steps: list[str],
    posture: str,
    marshal_phase_6_map: dict[str, dict] | None,
) -> list[tuple[str, str]]:
    """Warnings for ceremony pre-filter drops the operator's posture/lane would have kept.

    Second producer on the ``lane_warnings`` channel (peer of
    :func:`_apply_lane_resolution`, same ``(step, warning)`` tuple shape): when
    the ``simplify_inactive`` or ``security_class_inactive`` ceremony pre-filter
    fired for a step (its activation gate failed — the change_type +
    affected_files_count gate for simplify, the zero-change-surface gate for a
    security-class step) AND the operator's selected posture/lane would have included the
    step AND the ceremony ``always`` gate did not force it back into the final
    step list, the drop would otherwise be silent from the operator's
    perspective — the lane said "keep", yet the step vanished. One entry per
    such drop names the ceremony pre-filter — not the lane — as the remover,
    and names WHICH gate fired: the two pre-filters do not share a condition, so
    the message is selected per step (``zero-change-surface gate`` for a
    security-class step, ``change_type/affected_files gate`` for simplify)
    rather than being one fixed string covering both.

    Read-only with respect to the lane machinery: no keep/drop decision is
    changed here; the same resolvers (:func:`_resolve_element_lane`,
    :func:`_lane_override_for`, :func:`_lane_keep_decision`) are consulted
    purely to answer "would the lane have kept it?". An explicit ``off``
    override means the operator opted the step out (ceremony ``never``), so no
    warning is emitted for it.
    """
    warnings: list[tuple[str, str]] = []
    for step, fired in fired_steps:
        if not fired or step in final_phase_6_steps:
            continue
        override = _lane_override_for(step, marshal_phase_6_map)
        if override == 'off':
            # Operator explicitly opted the step out — not operator-selected.
            continue
        if posture != 'full':
            lane = _resolve_element_lane(step)
            if lane and 'class' in lane:
                keep, _ = _lane_keep_decision(lane, override, posture)
                if not keep:
                    # The lane itself would have dropped the step under this
                    # posture — the ceremony pre-filter changed nothing.
                    continue
        # Name the gate that actually fired. The two ceremony pre-filters do NOT
        # share a condition: security_class_inactive has no change_type leg (it
        # gates purely on the change surface), so attributing a change_type gate
        # to a security-class drop would misreport the reason the step vanished.
        # Membership is read through the same persona predicate the gate itself
        # uses — never a hardcoded step id.
        gate = 'zero-change-surface gate' if _is_security_class_step(step) else 'change_type/affected_files gate'
        warnings.append(
            (
                step,
                f'ceremony pre-filter ({gate}) removed this operator-selected step — the lane did not drop it',
            )
        )
    return warnings


def _unmet_criterion_warnings(
    plan_id: str,
    configured_steps: list[str],
    composed_steps: list[str],
    marshal_phase_6_map: dict[str, dict] | None,
) -> list[tuple[str, str]]:
    """Warnings for plan criteria that an explicit ``off`` leaves unmet.

    Third producer on the ``lane_warnings`` channel. It looks at the finished list, not at
    the pass that removed the step: a ceremony gate turns ``off`` into ``never`` before the
    lane resolution runs, and does so under ``full`` too. It is no part of
    :func:`_apply_lane_resolution`, because ``lanes preview`` reads that pass's warnings as
    neutralised declarations, and this ``off`` is in force.

    Criteria that are ``absent`` name nothing yet (the init compose). Criteria that are
    ``unreadable`` may name the step, so each step that is off says it was not checked.
    """
    composed = set(composed_steps)
    off_steps = [
        step
        for step in dict.fromkeys(configured_steps)
        if step not in composed and _lane_override_for(step, marshal_phase_6_map) == 'off'
    ]
    if not off_steps:
        return []
    criteria, state = _manifest_criteria.plan_criteria(plan_id)
    opening = "unmet criterion — the step is declared 'off' and is not in the composed list"
    if state == _manifest_criteria.CRITERIA_UNREADABLE:
        return [
            (step, f'{opening}; whether a plan criterion names it could not be checked ({state})') for step in off_steps
        ]
    named = _criteria_named_steps(off_steps, criteria)
    return [
        (step, f'{opening}, although the plan criteria name it: {named[step]}') for step in off_steps if step in named
    ]


def _sum_lane_cost(steps: list[str], table: dict[str, str]) -> int:
    """Sum each element's ``cost_size`` through the token table (§4.6 cost preview)."""
    total = 0
    for step in steps:
        lane = _resolve_element_lane(step)
        if not lane:
            continue
        size = lane.get('cost_size')
        if size in table:
            total += _parse_cost_magnitude(str(table[size]))
    return total


#: Phase-6 steps whose membership `cmd_compose` decides from PLAN inputs the
#: preview does not have (``change_type`` / ``scope_estimate`` / ``track`` /
#: ``affected_files_count`` / ``commit_and_push`` / the live footprint / the
#: six-row matrix / ceremony selection). The preview cannot reach the composer's
#: verdict for these, so it names them rather than implying certainty it lacks —
#: the "refuse diagnosably when it cannot agree" half of the preview/compose
#: agreement contract. Every OTHER emitted step's membership is settled by
#: marshal configuration alone, which the preview applies in full, so preview and
#: compose agree on it. Bare (boundary-normalized) ids, matching the candidate
#: list the preview builds. See standards/decision-rules.md § Preview/compose
#: agreement contract.
_PLAN_INPUT_DEPENDENT_PHASE_6_STEPS = frozenset(
    {
        'push',
        'pre-push-quality-gate',
        'functional-review',
        'code-review',
        'finalize-step-simplify',
        'finalize-step-security-audit',
        'plan-retrospective',
        'plan-marshall:plan-retrospective',
        'finalize-step-plugin-doctor',
        'project:finalize-step-plugin-doctor',
    }
)


def cmd_lanes_preview(args: argparse.Namespace) -> dict[str, Any] | None:
    """Resolve all three posture step sets + cost sums in ONE TOON.

    Preview/compose agreement contract: the preview renders the SAME membership
    and the SAME order ``compose`` reaches for every step whose fate marshal
    configuration alone decides, and NAMES the steps whose fate it cannot know.
    Concretely it applies, in composer order, the marshal-config-only
    ``unresolved_ask_provider_drop`` pre-filter, the posture lane cutoff, and the
    composer's frontmatter-order sort — the last one because the composer sorts
    the final list, so an unsorted preview would report a different ORDER for an
    identical membership.

    **The required-step immunity.** A plan-scoped preview applies the same
    criteria-driven keep a compose applies, whenever the criteria are readable.
    ``criteria_state`` reports the read: ``readable`` means each lane already
    includes every step the plan's criteria name; ``absent`` / ``unreadable`` mean
    the preview shows the configuration projection only, and compose will fail
    CLOSED there and keep MORE than the preview shows — so a previewed drop is an
    upper bound, never a promise; ``not_applied`` means no plan id was supplied
    and no criteria were consulted.

    It cannot apply the pre-filters, the six-row matrix, or ceremony selection:
    those read plan inputs (``change_type`` / ``scope_estimate`` / ``track`` /
    ``affected_files_count`` / ``commit_and_push`` / the live footprint) that do
    not exist at preview time. Rather than silently rendering a membership the
    composer may not reach, the preview returns
    ``plan_input_dependent_steps[]`` — the emitted steps still subject to such a
    decision. An empty list means preview and compose agree on membership
    outright.

    The cost sum for each posture is ``Σ(resolved element cost_size → table)``.

    **The declared-vs-effective report.** ``lane_report[]`` answers the question
    an operator cannot otherwise ask without running a plan: *is the lane I
    stored actually in force?* One row per lane-participating candidate carries
    the ``declared`` value (``-`` when none is stored), the ``effective`` value,
    whether the declaration ``binds``, the verbatim neutralization ``reason``
    when it does not, and ``kept_by_criteria`` — whether the required-step
    immunity actually kept the step against a cutoff drop (not merely whether a
    criterion mentions it). The last column is separate from ``binds``/``reason``
    because the required-step immunity neutralises the CUTOFF, not the stored
    declaration: a criterion-named step keeps whatever its declaration says, so
    its ``reason`` stays empty and its ``binds`` still describes the declaration.
    The effective value is resolved PER STEP rather than read
    off a posture pass, because the ``full`` posture short-circuits that pass
    without resolving anything — sourcing it there would report every
    full-posture element as unexamined.

    **``--plan-id`` is OPTIONAL and selects the channel coverage.** Supplied, the
    step map is the merged plan-local-over-marshal source, so both declaration
    channels are reported; omitted, only the project-wide marshal.json channel is
    read. ``channels_covered`` states which, so a report over one channel is
    never mistaken for a report over both.
    """
    raw_plan_id = getattr(args, 'plan_id', None)
    plan_id = require_valid_plan_id(args) if raw_plan_id is not None else None

    marshal_phase_6 = _read_marshal_phase_steps('phase-6-finalize')
    if marshal_phase_6 is not None:
        candidates = list(marshal_phase_6)
    else:
        candidates = _split_csv(getattr(args, 'phase_6_steps', None), DEFAULT_PHASE_6_STEPS)
    candidates = [canonicalize_step_key(s) for s in candidates]
    # With a plan id the merged plan-local-over-marshal map is the declaration
    # source — the same one every compose-side per-element reader consults — so a
    # plan-scoped answer is visible here too. Without one there is no plan-local
    # map to merge, and the project-wide channel stands alone.
    if plan_id is not None:
        marshal_phase_6_map = _read_merged_phase_6_step_map(plan_id)
        channels_covered = ['project', 'plan_local']
    else:
        marshal_phase_6_map = _read_marshal_phase_step_map('phase-6-finalize')
        channels_covered = ['project']
    table = _read_cost_size_token_table()

    # The required-step immunity a compose would apply. Only a plan-scoped preview
    # can read the criteria, and only a READABLE set changes the projection. When
    # the read is absent/unreadable the preview keeps showing the configuration
    # projection compose refines, and `criteria_state` says so: compose fails
    # CLOSED there and keeps MORE than this preview shows, so the preview's drops
    # are an upper bound rather than a promise.
    criteria_state = _manifest_criteria.CRITERIA_NOT_APPLIED
    criteria_named: dict[str, str] = {}
    if plan_id is not None:
        criteria_lines, criteria_state = _manifest_criteria.plan_criteria(plan_id)
        if criteria_state == _manifest_criteria.CRITERIA_READABLE:
            criteria_named = _criteria_named_steps(candidates, criteria_lines)
    projection_state = (
        _manifest_criteria.CRITERIA_READABLE
        if criteria_state == _manifest_criteria.CRITERIA_READABLE
        else _manifest_criteria.CRITERIA_NOT_APPLIED
    )

    # Composer pre-filter 6 — decided by marshal config plus provider presence
    # alone, so the preview reaches the composer's verdict exactly.
    candidates, _ask_dropped = _apply_unresolved_ask_provider_drop(
        candidates, marshal_phase_6_map, _read_ci_provider(), _read_sonar_provider()
    )

    lanes: dict[str, Any] = {}
    plan_input_dependent: set[str] = set()
    # The lane pass's SECOND and THIRD return values are consumed rather than
    # discarded: the warnings are the verbatim neutralization reasons the report
    # quotes, and the per-posture drops are surfaced beside each posture's kept
    # set so a step missing from a lane is diagnosable from this one payload.
    neutralization_reason: dict[str, str] = {}
    kept_by_criteria: set[str] = set()
    for posture in LANE_TIERS:
        kept, dropped, warnings = _apply_lane_resolution(
            candidates,
            posture,
            marshal_phase_6_map,
            criterion_kept=criteria_named,
            criteria_state=projection_state,
        )
        for warned_step, warning in warnings:
            # Two kinds of note arrive here and they are different facts. A
            # criterion note says the immunity KEPT a step the cutoff would have
            # dropped; a floor note says a stored declaration was neutralised.
            # Feeding the first into the reason mapping would report a row with no
            # declaration as "neutralised" and flip a binding declaration to
            # non-binding, so it is collected into its own column instead.
            if warning.startswith(_REQUIRED_STEP_IMMUNITY_MARKER):
                kept_by_criteria.add(warned_step)
                continue
            neutralization_reason.setdefault(warned_step, warning)
        # Same ordering authority the composer applies to its final list.
        kept = _sort_steps_by_frontmatter_order(kept)
        plan_input_dependent.update(s for s in kept if s in _PLAN_INPUT_DEPENDENT_PHASE_6_STEPS)
        lanes[posture] = {
            'phase_6_steps': kept,
            'phase_6_steps_count': len(kept),
            'cost_sum_tokens': _sum_lane_cost(kept, table),
            'dropped': dropped,
        }

    lane_report: list[dict[str, Any]] = []
    for step in candidates:
        lane = _resolve_element_lane(step)
        if not lane or 'class' not in lane:
            # Not lane-participating: the resolver reaches no class for it, so
            # there is no effective lane to compare a declaration against.
            continue
        override = _lane_override_for(step, marshal_phase_6_map)
        effective, is_off = _effective_lane_tier(lane, override)
        reason = neutralization_reason.get(step, '')
        lane_report.append(
            {
                'step': step,
                'declared': override if override is not None else '-',
                'effective': 'off' if is_off else (effective or '-'),
                # A declaration binds when one was made AND nothing neutralized it.
                'binds': override is not None and not reason,
                # The immunity actually KEPT this step against a posture cutoff
                # that would have dropped it — not merely "a criterion mentions the
                # step". A criterion-named step no posture drops, and a
                # criterion-named step under an explicit `off` opt-out, both read
                # false here, because in both the rule changed nothing.
                'kept_by_criteria': step in kept_by_criteria,
                'reason': reason,
            }
        )

    result: dict[str, Any] = {
        'status': 'success',
        'lanes': lanes,
        'lane_report': lane_report,
        'lane_report_count': len(lane_report),
        'channels_covered': channels_covered,
        'criteria_state': criteria_state,
        'plan_input_dependent_steps': sorted(plan_input_dependent),
    }
    if plan_id is not None:
        result['plan_id'] = plan_id
    return result


def cmd_compose(args: argparse.Namespace) -> dict[str, Any] | None:
    """Compose and write the execution manifest."""
    plan_id = require_valid_plan_id(args)

    # Bound the architecture-resolve memo to a single compose: a re-compose in the
    # same process (and each unit test) re-derives from the live architecture state
    # rather than a stale prior-compose result.
    _invoke_architecture_resolve_cached.cache_clear()
    # Same single-compose bound for the domain-appended-canonicals memo: it is an
    # @lru_cache(maxsize=1) over discover_all_extensions(), so a re-compose in a
    # long-lived process (the marshalld build daemon) whose active domains/extensions
    # changed between composes would otherwise keep a stale domain-seeded canonical
    # set and mis-filter D5 domain-seeded verify steps.
    _manifest_validation._domain_appended_canonicals.cache_clear()

    if args.change_type not in VALID_CHANGE_TYPES:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_change_type',
            'message': f'Invalid change_type: {args.change_type!r}. Must be one of {list(VALID_CHANGE_TYPES)}',
        }
    if args.scope_estimate not in VALID_SCOPE_ESTIMATES:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_scope_estimate',
            'message': f'Invalid scope_estimate: {args.scope_estimate!r}. Must be one of {list(VALID_SCOPE_ESTIMATES)}',
        }
    if args.track not in VALID_TRACKS:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_track',
            'message': f'Invalid track: {args.track!r}. Must be one of {list(VALID_TRACKS)}',
        }

    # ── change_type scope reconciliation (PLAN scope vs DELIVERABLE scope) ──────
    # ``--plan-change-type`` (dest ``change_type``) is the caller-supplied change
    # type. phase-4-plan historically sourced it FIRST-DELIVERABLE-WINS, so a
    # deliverable's local kind — the DELIVERABLE scope — was passed as the plan's
    # change type and silently narrowed verification for the WHOLE plan. The plan's
    # own settled classification lives at ``status.metadata.change_type`` — the PLAN
    # scope, written at high confidence by ``manage-status:change-type-heuristic`` and
    # read back by planning-lane routing and the classification gate. The composer
    # makes PLAN-wide decisions, so the settled classification is authoritative here:
    # when it exists it MUST agree with the supplied value, otherwise compose REFUSES
    # — naming BOTH values and BOTH scopes — rather than silently accepting a
    # narrowing. When NO settled classification exists the supplied value stands alone,
    # so an unclassified plan still composes. See standards/decision-rules.md
    # § "change_type scope reconciliation".
    supplied_change_type = args.change_type
    settled_change_type = _read_settled_change_type(plan_id)
    if settled_change_type is None:
        # A settled value that is PRESENT but non-canonical reads as ``None`` above —
        # it is unusable, not a conflicting scope, so it must not reach the refusal
        # below (no supplied value can equal it, so every re-run would refuse and the
        # plan could never compose). The fall-through is to the supplied value on the
        # existing no-settled path; naming the discarded value here is what keeps that
        # fall-through auditable, since the return alone cannot distinguish "absent"
        # from "unusable".
        discarded_settled_change_type = _read_raw_settled_change_type(plan_id)
        if discarded_settled_change_type is not None:
            _emit_decision_log(
                plan_id,
                '(plan-marshall:manage-execution-manifest:compose) change_type reconciliation — '
                f'discarded unusable settled status.metadata.change_type='
                f'{discarded_settled_change_type!r} (not one of {list(VALID_CHANGE_TYPES)}); '
                f'composing on the supplied --plan-change-type={supplied_change_type!r}',
            )
    elif settled_change_type != supplied_change_type:
        # The refusal is a reconciliation OUTCOME and belongs in the decision log
        # beside the accepting one. Without this line the refusal returned an error
        # to its caller and left no trace in the plan's own record, so a compose that
        # never wrote a manifest was indistinguishable from one that was never
        # attempted. The shared ``change_type reconciliation — `` prefix is what puts
        # it in front of the retrospective's compose-tag filter, so both outcomes of
        # the same decision are read back by one consumer.
        _emit_decision_log(
            plan_id,
            '(plan-marshall:manage-execution-manifest:compose) change_type reconciliation — '
            f'REFUSED: settled status.metadata.change_type={settled_change_type!r} '
            f'(the PLAN scope) contradicts the supplied '
            f'--plan-change-type={supplied_change_type!r} (a DELIVERABLE-scoped value); '
            'returning change_type_scope_conflict and writing no manifest',
        )
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'change_type_scope_conflict',
            'message': (
                f"change_type scope conflict: the plan's settled classification "
                f'(status.metadata.change_type — the PLAN scope) is {settled_change_type!r}, '
                f'but compose was supplied --plan-change-type {supplied_change_type!r} '
                f'(a DELIVERABLE-scoped value). The settled plan classification is '
                f"authoritative — a deliverable's local change type must not narrow "
                f'verification for the whole plan. Re-run compose with '
                f'--plan-change-type {settled_change_type} (or correct '
                f'status.metadata.change_type if the settled classification is itself wrong).'
            ),
            'settled_change_type': settled_change_type,
            'supplied_change_type': supplied_change_type,
        }
    # The narrowing decision's INPUT, recorded so it can be audited afterward: when a
    # settled classification exists the PLAN scope drives every change-type-gated
    # decision below; otherwise the caller-supplied value (the DELIVERABLE-scoped
    # fallback) does. This closes the gap where a run's own logs disagreed about which
    # change type narrowed the plan and nothing noticed.
    effective_change_type = settled_change_type if settled_change_type is not None else supplied_change_type
    change_type_scope = 'settled' if settled_change_type is not None else 'supplied'
    _emit_decision_log(
        plan_id,
        '(plan-marshall:manage-execution-manifest:compose) change_type reconciliation — '
        f'used {effective_change_type!r} from the {change_type_scope} scope '
        f'(supplied --plan-change-type={supplied_change_type!r}, '
        f'settled status.metadata.change_type={settled_change_type!r})',
    )

    raw_commit_and_push = getattr(args, 'commit_and_push', None)
    if raw_commit_and_push is None:
        commit_and_push = True
    elif isinstance(raw_commit_and_push, bool):
        commit_and_push = raw_commit_and_push
    elif str(raw_commit_and_push).lower() in ('true', 'false'):
        commit_and_push = str(raw_commit_and_push).lower() == 'true'
    else:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_commit_and_push',
            'message': f'Invalid commit_and_push: {raw_commit_and_push!r}. Must be one of [true, false]',
        }

    # Source of truth for the candidate step lists: marshal.json
    # ``plan.phase-{5,6}-{execute,finalize}.steps``. The agent-supplied
    # ``--phase-{5,6}-steps`` CSV is a fallback for callers without a
    # marshal.json (notably tests). marshal.json is preferred because the
    # agent has historically built CSVs that strip ``project:`` and
    # ``bundle:skill`` prefixes, producing manifests with bare names that
    # the phase-6-finalize dispatcher then mis-routes as built-in steps.
    # See lesson reference in ``_read_marshal_phase_steps``.
    marshal_phase_5 = _read_marshal_phase_steps('phase-5-execute')
    marshal_phase_6 = _read_marshal_phase_steps('phase-6-finalize')
    # Keyed-map reads carrying the per-step params — used at compose end to
    # snapshot each selected step's resolved params into the manifest body.
    marshal_phase_5_map = _read_marshal_phase_step_map('phase-5-execute')
    # The phase-6 per-step map is the MERGED plan-local-over-marshal source (D2/R2):
    # every per-step reader in this compose — the scope gate's declared-lane
    # immunity predicate, the ceremony gates' run-at-all knob, and the lane
    # resolution pass — consults this one map, so an operator's plan-scoped answer
    # cannot reach one reader and be invisible to another.
    marshal_phase_6_map = _read_merged_phase_6_step_map(plan_id)
    phase_5_source = 'marshal.json' if marshal_phase_5 is not None else 'csv_fallback'
    phase_6_source = 'marshal.json' if marshal_phase_6 is not None else 'csv_fallback'
    if marshal_phase_5 is not None:
        phase_5_candidates = list(marshal_phase_5)
    else:
        phase_5_candidates = _split_csv(args.phase_5_steps, DEFAULT_PHASE_5_STEPS)
    if marshal_phase_6 is not None:
        phase_6_candidates = list(marshal_phase_6)
    else:
        phase_6_candidates = _split_csv(args.phase_6_steps, DEFAULT_PHASE_6_STEPS)

    # Boundary normalization: callers (notably marshal.json) may pass step IDs
    # with the optional ``default:`` prefix; the six-row matrix, the pre-filter
    # helpers, and the bundle-self-modification matcher all compare against bare
    # names. Normalize once at the boundary so
    # every downstream site can use plain `s in {...}` / `s == 'foo'` checks
    # without per-site `canonicalize_step_key` calls. Normalizing at the
    # boundary covers every comparison site, not just the cascade-rule sites.
    # External step prefixes (``project:``, ``bundle:skill``) are preserved
    # verbatim so the dispatcher can route them as PROJECT / SKILL steps.
    phase_5_candidates = [canonicalize_step_key(s) for s in phase_5_candidates]
    phase_6_candidates = [canonicalize_step_key(s) for s in phase_6_candidates]

    # Snapshot the phase-6 candidate set BEFORE any pre-filter or matrix row
    # subtracts from it. ``reconcile`` diffs live config against THIS list, not
    # against the emitted step list, so it can tell a candidate that is new
    # since compose (owed a backfill) from one the matrix considered and
    # deliberately dropped (must stay dropped). Without the snapshot those two
    # are indistinguishable and any backfill would resurrect matrix-dropped
    # steps. Captured here — the boundary-normalized list — so it is keyed the
    # same way as the emitted steps it will later be diffed against.
    phase_6_candidate_snapshot = list(phase_6_candidates)

    # Pre-filters run before the six-row matrix. They are orthogonal to the
    # row matrix's change-type / scope / recipe inputs and operate on the
    # candidate list. The order is fixed and documented in
    # standards/decision-rules.md:
    #   1. commit_push_disabled — drop push (and pre-push-quality-gate,
    #      functional-review and code-review) when no push will occur.
    #   2. pre_push_quality_gate_inactive — drop pre-push-quality-gate ONLY on a
    #      positive ``not_necessary`` build verdict. An ``unknown`` verdict (the
    #      footprint is unresolvable) KEEPS the gate and emits a [STATUS] line.
    #   4. simplify_inactive — drop finalize-step-simplify when
    #      change_type ∉ {feature, bug_fix, tech_debt, enhancement}
    #      OR affected_files_count == 0.
    #   4b. security_class_inactive — drop a security-class step (frontmatter
    #      persona: persona-security-expert) only when affected_files_count == 0
    #      AND the live footprint is empty. No change_type leg — fails toward
    #      inclusion. Shares no helper with simplify_inactive.
    #   5. scope_gated_finalize — drop heavyweight phase-6 review/audit steps by
    #      scope_estimate; a step carrying an explicitly declared, non-standard
    #      per-element `lane` override is immune (declared-lane immunity).
    # Every subtraction a pre-filter makes is REPORTED: each returns either a
    # ``{step, reason}`` record list (one record per dropped step) or, for a
    # single-step gate, the verdict plus its own reason. The caller emits one
    # [STATUS] decision-log line per dropped step — never one aggregate line for a
    # multi-step drop — in addition to the row log line emitted by _log_decision
    # below.
    phase_6_candidates, commit_push_dropped = _apply_commit_push_disabled(phase_6_candidates, commit_and_push)
    (
        phase_6_candidates,
        pre_push_quality_gate_decision,
        pre_push_quality_gate_reason,
    ) = _apply_pre_push_quality_gate_inactive(phase_6_candidates, plan_id)
    pre_push_quality_gate_omitted = pre_push_quality_gate_decision == 'not_necessary'

    affected_files_count = max(0, int(args.affected_files_count or 0))
    # Recipe / lesson provenance: an explicit --recipe-key wins; otherwise read
    # status.metadata.plan_source directly so lesson/recipe-derived plans fire
    # Row 2 even when the phase-4-plan agent omitted the flag. See
    # _read_recipe_source and standards/decision-rules.md § Row 2.
    recipe_key = args.recipe_key or _read_recipe_source(plan_id)
    task_queue_active = _read_task_queue_active(plan_id)

    # Pre-filter 4 (simplify_inactive) consults change_type + affected_files_count,
    # both resolved above; it runs after the three candidate-narrowing pre-filters
    # and before the six-row matrix per standards/decision-rules.md.
    phase_6_candidates, simplify_omitted = _apply_simplify_inactive(
        phase_6_candidates, effective_change_type, affected_files_count
    )

    # Pre-filter 4b (security_class_inactive) is NOT the symmetric peer of
    # simplify_inactive. It shares no helper and no gate: the change-type leg is
    # absent entirely, because ``change_type`` — even reconciled to the plan's settled
    # classification (see the change_type scope reconciliation above) — is orthogonal
    # to the security surface. A ``bug_fix`` or ``feature`` plan can equally touch
    # security-sensitive code, so a security sweep must gate on the change SURFACE, not
    # on the plan's change type. The gate therefore FAILS TOWARD INCLUSION and keeps
    # only the zero-surface leg — evaluated against the declared AND the live change
    # surface. The protected population is derived from each candidate's frontmatter
    # ``persona: persona-security-expert``, never from a step-id literal. See
    # standards/decision-rules.md § Pre-Filter: security_class_inactive.
    #
    # The live footprint is derived ONCE here and reused by the build-verdict
    # consistency assertion near the end of this compose. Deriving it runs the
    # subprocess-backed ``compute_plan_branch_diff`` git walk, and nothing between
    # the two use sites mutates the working tree (the staged task rewrites are
    # persisted under ``.plan/`` after both), so a second resolve paid the
    # subprocess cost for an identical answer.
    # ``None`` means UNRESOLVABLE (no evidence), which every consumer below must
    # distinguish from a resolvable-but-empty ``[]``: the security-class gate is
    # handed ``None`` so it fails toward inclusion, and the build-verdict assertion
    # is handed ``[]`` so its non-empty-footprint precondition disables it.
    live_footprint = _resolve_footprint(plan_id)
    live_footprint_paths = [] if live_footprint is None else live_footprint
    security_class_steps = frozenset(s for s in phase_6_candidates if _is_security_class_step(s))
    phase_6_candidates, security_class_omitted = _apply_security_class_inactive(
        phase_6_candidates,
        security_class_steps,
        affected_files_count,
        None if live_footprint is None else len(live_footprint),
    )

    # Pre-filter 5 (scope_gated_finalize) drops heavyweight phase-6 review/audit
    # steps by scope: surgical drops every review/audit step of the surgical drop
    # set, single_module drops only plan-retrospective. It runs after the other pre-filters and
    # before the six-row matrix, so it only ever narrows the candidate list.
    #
    # Declared-lane immunity: a step carrying an explicitly declared, non-standard
    # per-element `lane` override is never dropped here. This gate is IMPLICIT
    # (it infers intent from the scope estimate) and it runs BEFORE ceremony
    # selection and lane resolution, where only the ceremony gates' owning steps can
    # be re-added — so for any other step a drop here makes the operator's declared
    # lane structurally unreachable rather than merely outvoted. The marshal
    # phase-6 map is passed in as the declaration source. See
    # standards/decision-rules.md § Pre-Filter: scope_gated_finalize.
    phase_6_candidates, scope_gated_dropped, scope_gated_immune = _apply_scope_gated_finalize(
        phase_6_candidates, args.scope_estimate, marshal_phase_6_map
    )

    # Pre-filter 6 (unresolved_ask_provider_drop, D6): drop an UNRESOLVED
    # lane:ask infra element (automatic-review / sonar-roundtrip) when its
    # provider is genuinely absent. Both infra elements seed lane:ask; a
    # steward-persisted answer overwrites the override to off/standard/full, so an
    # effective tier still equal to ``ask`` at compose means the operator never
    # answered. When the corresponding provider is also absent
    # (_read_ci_provider() is None for automatic-review; _read_sonar_provider()
    # is None for sonar-roundtrip) the element is dropped. A RESOLVED ask
    # (off/standard/full) and a provider-configured ask both survive; the
    # off-override-on-floor-step immunity semantic — a weakening off on a
    # core / derived-state floor element is ignored, not dropped (owned by the
    # later lane-resolution pass) — is untouched. Runs at the candidate-narrowing
    # stage so it only ever narrows the candidate list. See
    # standards/decision-rules.md § Pre-Filter: unresolved_ask_provider_drop.
    ci_provider = _read_ci_provider()
    sonar_provider = _read_sonar_provider()
    phase_6_candidates, unresolved_ask_dropped = _apply_unresolved_ask_provider_drop(
        phase_6_candidates, marshal_phase_6_map, ci_provider, sonar_provider
    )

    # Pre-filter 7 (terminal_emission_orchestration_gate, plan 302 D2): compose the
    # terminal emission step OUT of a non-orchestrated plan. ``default:emit-landing``
    # writes the run's ``kind: landing`` message to the governing epic's inbox, and a
    # non-orchestrated plan has no epic inbox — so the step is dropped HERE, at
    # compose time, as an OBSERVABLE decision (the [STATUS] line below names it),
    # never a runtime no-op that leaves a dead step in the manifest to write nowhere.
    # Orchestration is classified through the single sanctioned detector
    # (_orchestrator_inbox.classify_source_id) over the source_id pointer
    # phase-1-init persisted — no second detector, no new persisted field. Runs at
    # the candidate-narrowing stage so it only ever narrows the candidate list.
    (
        phase_6_candidates,
        terminal_emission_dropped,
    ) = _apply_terminal_emission_orchestration_gate(phase_6_candidates, plan_id)
    if terminal_emission_dropped:
        _log_dropped_records(
            plan_id,
            'terminal_emission_orchestration_gate',
            terminal_emission_dropped,
            target=' from phase_6.steps',
        )

    # The third return value is the firing row's ``{step, reason}`` subtraction
    # records — one per candidate the row removed. Five of the six matrix rows
    # narrow the candidate lists, and every one of them used to do it silently;
    # the caller emits one [STATUS] line per record below and surfaces the list in
    # the compose result. The matrix DECISIONS are unchanged — only observability.
    body, rule, decide_dropped = _decide(
        change_type=effective_change_type,
        track=args.track,
        scope_estimate=args.scope_estimate,
        recipe_key=recipe_key,
        affected_files_count=affected_files_count,
        phase_5_candidates=phase_5_candidates,
        phase_6_candidates=phase_6_candidates,
        task_queue_active=task_queue_active,
    )

    # Persist the phase-5 envelope count into the phase_5 block. This is the
    # orchestrator's read-side signal for how many phase-5 execution-context
    # envelopes to plan for. The value is an optional compose input
    # (``--envelope-count``); when absent it defaults to ``DEFAULT_ENVELOPE_COUNT``
    # (``1``), reproducing the single-envelope behaviour, so existing callers
    # that omit the flag are unaffected and a manifest read back without the key
    # is interpreted by every reader as this same default. A non-positive value
    # is clamped to the default — the orchestrator must always dispatch at least
    # one envelope. The field is written across every decision-matrix rule
    # (including ``early_terminate``) so the phase_5 block always carries it.
    raw_envelope_count = getattr(args, 'envelope_count', None)
    if raw_envelope_count is None:
        envelope_count = DEFAULT_ENVELOPE_COUNT
    else:
        envelope_count = max(1, int(raw_envelope_count))
    body['phase_5']['envelope_count'] = envelope_count

    # execution_tier routing runs AFTER the six-row matrix and BEFORE
    # lane resolution. It walks plan tasks, classifies each
    # ``verification.commands`` entry via ``architecture resolve``, and
    # branches on ``execution_tier``:
    #
    # * ``orchestrator`` → append the mapped phase-5 step ID to
    #   ``body['phase_5']['verification_steps']`` (de-duped) and drop the
    #   command from the task's verification list.
    # * ``per_task`` → write ``bash_timeout_seconds`` into the task's
    #   verification dict alongside ``commands``.
    #
    # Non-build / unresolvable commands pass through unchanged. The pass is
    # idempotent across re-composes — every call rewrites both the manifest
    # and the touched task files from the live ``architecture resolve``
    # output. The adaptive-timeout infrastructure design carries the
    # recurrence signature and orchestrator-tier rationale.
    routed_step_ids: set[str] = set()
    mutated_tasks, pending_task_rewrites = _route_task_verification_commands(plan_id, body, routed_step_ids)
    _log_execution_tier_routing(plan_id, mutated_tasks, list(body['phase_5'].get('verification_steps', [])))

    # Generic footprint pre-filter for canonical-verify steps. Runs AFTER the
    # six-row matrix and execution_tier routing have produced the final
    # phase-5 verification list, so it sees every canonical-verify step that
    # will be persisted (including any appended by orchestrator-tier routing).
    # It drops a ``default:verify:{canonical}`` step whose derived role is a
    # footprint-gated whole-tree role (integration / e2e) when the live,
    # non-empty footprint carries no path of that role — canonical-agnostic,
    # driven entirely by ``_CANONICAL_TO_ROLE`` + the membership table. A no-op
    # when the footprint is empty (early compose) or no canonical-verify step is
    # footprint-gated. See standards/decision-rules.md § Generic footprint
    # pre-filter and phase-5-execute/standards/canonical_verify.md.
    canonical_verify_role_cache: dict[str, str | None] = {}
    body['phase_5']['verification_steps'], canonical_verify_dropped = _apply_canonical_verify_inactive(
        list(body['phase_5'].get('verification_steps', [])),
        plan_id,
        canonical_verify_role_cache,
        routed_step_ids,
    )
    if canonical_verify_dropped:
        _emit_decision_log(
            plan_id,
            '(plan-marshall:manage-execution-manifest:compose) canonical_verify_inactive — '
            f'dropped {canonical_verify_dropped} from phase_5.verification_steps (no matching footprint role)',
        )

    # Domain-seeded verify-step resolvability filter. Runs AFTER the canonical-verify
    # footprint pre-filter, and BEFORE per-step tier stamping, over
    # the FINAL phase-5 verification list. A domain-seeded canonical-verify step (a
    # verify:{canonical} whose canonical is NOT a core built-in in _CANONICAL_TO_ROLE —
    # e.g. default:verify:arch-gate, appended by skill-domains configure on the
    # availability axis when a configured domain declares a provides_arch_gate() tool)
    # is DROPPED with a diagnosable [STATUS] warning when architecture resolve --command
    # {canonical} is unresolvable for the whole project footprint (the domain is active
    # but no in-scope module wires the command). This is the ADR-010 status-bearing-gate
    # visibility semantic — a diagnosable skip, never a silent drop and never a hard
    # compose block. Built-in always-resolvable gates (quality-gate / module-tests) are
    # never probed and never dropped; the filter is generalized over the domain-seeded
    # step class, not special-cased to the arch-gate id. The paired seed helper in
    # manage-config (_configured_domains_provide_arch_gate) is left intact — it correctly
    # records the availability-axis signal; the per-footprint resolvability is knowable
    # only here at compose.
    body['phase_5']['verification_steps'], domain_seeded_dropped = _apply_domain_seeded_step_resolvability(
        list(body['phase_5'].get('verification_steps', [])),
        plan_id,
    )
    if domain_seeded_dropped:
        _emit_decision_log(
            plan_id,
            '(plan-marshall:manage-execution-manifest:compose) [STATUS] domain_seeded_step_unresolvable — '
            f'dropped {domain_seeded_dropped} from phase_5.verification_steps '
            '(domain active but no in-scope module wires the command)',
        )

    # Request/project gate composition (D7 pushed-head gates). Runs AFTER the
    # domain-seeded resolvability filter and BEFORE per-step tier stamping, so
    # composed gates carry a resolved tier like every other persisted step.
    # Request gates name checks the request mandates; project gates name checks
    # the project mandates. Both compose into the same bare ``verify:{canonical}``
    # stamp shape D4 defines — boundary-normalized and de-duped via
    # ``compose_request_project_gates`` — rather than a parallel surface, and
    # phase 5 enforces the stamped list verbatim. Absent both inputs the list is
    # unchanged; the composition is additive-only and never drops a step.
    request_gates, project_gates = _read_marshal_phase_5_gates()
    if isinstance(request_gates, list) and isinstance(project_gates, list):
        composed_gates = compose_request_project_gates(
            [s for s in request_gates if isinstance(s, str)],
            [s for s in project_gates if isinstance(s, str)],
            list(body['phase_5'].get('verification_steps', [])),
        )
        if len(composed_gates) != len(body['phase_5'].get('verification_steps', [])):
            _emit_decision_log(
                plan_id,
                '(plan-marshall:manage-execution-manifest:compose) [STATUS] request_project_gate_composition — '
                f'composed request/project gates into phase_5.verification_steps: {composed_gates}',
            )
        # Reconcile required gates with the early-termination decision. An
        # early-terminated phase 5 persists an empty verification list and
        # short-circuits execution, so a composed required gate would appear in
        # the manifest without running. A non-empty composed list lifts the
        # short-circuit so phase 5 enforces the stamped gates verbatim.
        if body['phase_5'].get('early_terminate') is True and composed_gates:
            body['phase_5']['early_terminate'] = False
            _emit_decision_log(
                plan_id,
                '(plan-marshall:manage-execution-manifest:compose) early_terminate_lifted_for_required_gates — '
                f'composed request/project gates {composed_gates} require phase 5 execution; '
                'early_terminate set to False',
            )
        body['phase_5']['verification_steps'] = composed_gates

    # Persist which final verification steps were appended by the execution_tier
    # routing pass from a task-declared command. The phase-5 whole-tree footprint
    # gate consults this marker (canonical_verify.md § Footprint gate): a routed
    # step is governed by its task declaration and runs even when the live
    # footprint verdict is not_necessary, while footprint-inferred steps stay
    # skippable.
    routed_canonical_steps = {canonicalize_step_key(step) for step in routed_step_ids if isinstance(step, str)}
    body['phase_5']['routed_verification_steps'] = [
        step
        for step in body['phase_5'].get('verification_steps', [])
        if isinstance(step, str) and canonicalize_step_key(step) in routed_canonical_steps
    ]

    # Per-step execution_tier stamping. Runs AFTER the final phase-5 verification
    # list is settled (six-row matrix, execution_tier COMMAND routing, and the
    # canonical-verify footprint pre-filter) so every step
    # that will be persisted carries a resolved tier. Each selected phase-5
    # verification step is resolved to a deterministic ``execution_tier``
    # (``per_task`` | ``orchestrator``) via ``architecture resolve`` and recorded
    # in ``phase_5.step_execution_tier`` (a uniform-array record list keyed by
    # step id — see _stamp_phase_5_step_execution_tier for why a record list
    # rather than a TOON map). The record is ADVISORY for ROUTING: the tier
    # derives from the adaptive learned build duration, so it drifts between
    # compose and execute, and phase-5-execute re-resolves it live before running
    # each step. Its one durable consumer is the per-task gate append below,
    # which is additive and re-derived on every compose — it records the commands
    # it added, so a later compose whose stamp flipped withdraws them again and
    # the task file converges on the fresh stamp rather than accumulating. The
    # leaf-no-background-build invariant is unchanged (only ``per_task`` steps run
    # inline; every ``orchestrator``-tier step yields to the orchestrator's
    # await-long-running seam) — it is the LIVE tier that enforces it. The list is
    # total — every step carries a resolved tier, defaulting absent/unresolved
    # entries to ``per_task``. See standards/decision-rules.md § "execution_tier
    # Stamping".
    step_execution_tier = _stamp_phase_5_step_execution_tier(
        plan_id, list(body['phase_5'].get('verification_steps', []))
    )
    body['phase_5']['step_execution_tier'] = step_execution_tier
    _log_step_execution_tier_stamping(plan_id, step_execution_tier)

    # Per-task gate stamping. Runs AFTER the tier stamp (it reads the stamp) and
    # stages its task rewrites onto the same pending list the routing pass uses,
    # so the resolution gate below still guards every task-file write.
    appended_gate_tasks, withdrawn_gate_tasks = _append_per_task_gate_commands(
        plan_id, step_execution_tier, pending_task_rewrites
    )
    if appended_gate_tasks or withdrawn_gate_tasks:
        _emit_decision_log(
            plan_id,
            '(plan-marshall:manage-execution-manifest:compose) [STATUS] per_task_gate_appended — '
            f'appended the resolved gate command to {appended_gate_tasks} task verification list(s), '
            f'withdrew it from {withdrawn_gate_tasks} list(s) the current stamp no longer covers',
        )

    # plan.phase-6-finalize ceremony-gate selection runs AFTER the six-row
    # matrix (and execution_tier routing). It forces each finalize ceremony
    # gate's step in (`always`) or out (`never`) on the matrix-produced
    # `phase_6.steps`, deferring to the existing machinery on `auto` (the
    # default). `always` is the only path that can re-add a step the
    # scope_gated_finalize pre-filter dropped — which is the point: the
    # operator-set `always` overrides the implicit scope gate — but it never
    # re-adds a push-only step on a local-only plan: `commit_and_push` is
    # forwarded so "no push" wins over any gate value (the commit_push_disabled
    # pre-filter ran first and its drop stands). The transform never
    # touches `automatic-review`, leaving the bot-review invariant intact. Each
    # gate's decision is derived from its owning step's per-element `lane` override
    # (`steps[<owner>].lane` — `off`→`never`, `minimal`→`always`, `standard`/absent→
    # `auto`), not a flat phase-level sibling. `plan_id` is forwarded so the gates
    # resolve that override from the SAME merged plan-local-over-marshal map the
    # scope gate's immunity predicate reads — the symmetric-pair obligation: a
    # plan-local declaration must not reach one reader and be invisible to the
    # other. See standards/decision-rules.md § plan.phase-6-finalize Selection.
    ceremony_finalize_gates = _read_finalize_gates(plan_id)
    ceremony_forced_in, ceremony_forced_out, ceremony_refused = _apply_ceremony_finalize_selection(
        body['phase_6']['steps'], ceremony_finalize_gates, commit_and_push=commit_and_push
    )

    # Execution-profile lane resolution runs AFTER the change-type / scope
    # pre-filters and ceremony selection. The posture is read from
    # status.metadata.execution_profile (absent → full → no pruning, preserving
    # the pre-lane composition path). Each element's ``lane:`` block (class / tier
    # / cost_size — owned by extension-api/standards/ext-point-lane-element.md)
    # plus its per-element marshal.json ``lane`` override resolves keep/drop under
    # the posture cutoff: ``minimal`` keeps only the tier-minimal floor, ``standard``
    # additionally keeps tier-standard elements and drops tier-full ones, ``full``
    # keeps everything. A weakening ``off`` override of a derived-state / core
    # floor element is IMMUNE — the ``off`` is ignored, the element is KEPT at its
    # class-default tier, and an informational warning records the neutralized
    # override (the mandatory finalize floor cannot be weakened). An ``off`` on an
    # ``adversarial`` / ``prunable`` element is a real opt-out that drops it
    # cleanly. ``automatic-review`` is governed
    # purely by its configured ``lane`` (seeded ``ask`` → resolved by
    # marshall-steward) and its lane tier — there is no separate force-add guard.
    # The q-gate is never a phase-6 finalize step, so it is never lane-pruned here.
    execution_profile = _read_execution_profile(plan_id)
    # Required-step immunity: the posture cutoff is a projection, so a step the
    # plan's own criteria / Done-when text requires is immune to it — the step is
    # kept and the neutralisation rides the same ``lane_warnings`` channel, in the
    # same neutralisation vocabulary, as the floor immunity: one resolver honouring
    # an additional cause, not a second resolution pass. The criteria text is
    # reached through the frozen snapshot the outline phase writes at approval;
    # when it cannot be read at all the pass fails CLOSED (keep the steps the
    # cutoff would drop, and warn), because "unreadable" is not "names nothing". An
    # explicit per-element ``off`` is the operator's own decision and is never
    # overturned by this immunity. The pass drops nothing under ``full``, so it
    # consults no criteria there and the state says exactly that.
    criteria_named: dict[str, str] = {}
    if execution_profile == 'full':
        criteria_state = _manifest_criteria.CRITERIA_NOT_APPLIED
    else:
        criteria_lines, criteria_state = _manifest_criteria.plan_criteria(plan_id)
        if criteria_state == _manifest_criteria.CRITERIA_READABLE:
            criteria_named = _criteria_named_steps(body['phase_6']['steps'], criteria_lines)
    lane_kept, lane_dropped, lane_warnings = _apply_lane_resolution(
        body['phase_6']['steps'],
        execution_profile,
        marshal_phase_6_map,
        criterion_kept=criteria_named,
        criteria_state=criteria_state,
    )
    body['phase_6']['steps'] = lane_kept

    # Ceremony pre-filter warnings ride the same lane_warnings channel as lane
    # resolution (second producer, same (step, warning) shape). When the
    # simplify / security-class ceremony pre-filter fired but the operator's
    # selected posture/lane would have included the step — and the ceremony
    # `always` gate did not force it back in — the entry names the ceremony
    # pre-filter (not the lane) as the remover, so the drop is never silent.
    lane_warnings.extend(
        _ceremony_prefilter_warnings(
            (
                ('finalize-step-simplify', simplify_omitted),
                *((record['step'], True) for record in security_class_omitted),
            ),
            body['phase_6']['steps'],
            execution_profile,
            marshal_phase_6_map,
        )
    )

    # No later pass adds or removes a step, so the list is final here in membership.
    lane_warnings.extend(
        _unmet_criterion_warnings(plan_id, phase_6_candidate_snapshot, body['phase_6']['steps'], marshal_phase_6_map)
    )

    # Enforce ascending frontmatter-order emission on the FINAL phase_6.steps.
    # cmd_compose never re-sorted the marshal.json ``phase_6.steps`` map by
    # frontmatter order, so ``manage-config sync-defaults`` back-filling a
    # missing default-on step by APPENDING it landed the new step after
    # ``archive-plan`` (the terminus) regardless of its own order (the observed
    # instance was ``finalize-step-preference-emitter``, which carried order 61 AT
    # THE TIME OF THE INCIDENT; its standards doc declares order 992 today).
    # Sorting here makes
    # ``archive-plan`` sort last among order-resolvable steps automatically —
    # every other finalize step's order is below ``archive-plan``'s terminus
    # order 1100 (nearest tail below the reserved terminal-emission band 1000-1099:
    # finalize-step-print-phase-breakdown 999). Steps whose order resolves
    # to ``None`` (external ``bundle:skill`` steps) keep their original index.
    # This sort is the sole ordering authority — ``automatic-review`` (order 30)
    # is placed deterministically before the plan-mutating tail by its
    # frontmatter order, so no separate placement validator is needed. Rebind
    # ``final_phase_6_steps``.
    final_phase_6_steps = body['phase_6']['steps']
    body['phase_6']['steps'] = _sort_steps_by_frontmatter_order(final_phase_6_steps)
    final_phase_6_steps = body['phase_6']['steps']

    # Compose-time step-resolution gate (fail-loud): every FINAL emitted phase-5/6
    # step id MUST resolve to a real built-in doc, project-local skill, or bundle
    # discovery-registry entry. An unresolvable id — a built-in doc deleted
    # without sweeping marshal.json, a renamed/removed project skill, or a
    # never-existed bundle:skill key — fails the compose loud, naming the phase and
    # the step's PROVENANCE. The naming is not universal, because an emitted id has
    # more than one possible origin and each sends the reader to a different file:
    #   - authored — the id is in the phase's marshal_phase_{5,6}_map, so the
    #     message names the author's ORIGINAL marshal.json key (mapped back from
    #     the boundary-normalized emitted id).
    #   - routed (phase_5 only) — the id is absent from that map, so it was
    #     appended by the execution_tier COMMAND routing pass from a derived
    #     `verification.commands` entry; the message names `architecture
    #     derive-verification` as the emitter and says the step is NOT authored in
    #     marshal.json.
    #   - composer-injected (phase_6) — absent from the map with no routing path to
    #     attribute it to, so the message carries a neutral not-authored note
    #     rather than a false derive-verification claim.
    #   - CSV-fallback — no marshal step map was read at all, so no origin can be
    #     determined and the message reports the emitted id.
    # The gate runs
    # here, on the FINAL step lists AFTER the sort + placement validator, so only
    # steps that will actually be persisted are checked. See
    # _manifest_validation.check_emitted_steps_resolvable and SKILL.md §
    # "Compose-time step-resolution gate".
    resolution_error = check_emitted_steps_resolvable(
        list(body['phase_5'].get('verification_steps', [])),
        list(body['phase_6'].get('steps', [])),
        marshal_phase_5_map,
        marshal_phase_6_map,
    )
    if resolution_error is not None:
        _emit_decision_log(
            plan_id,
            f'(plan-marshall:manage-execution-manifest:compose) unresolvable_step — {resolution_error["message"]}',
        )
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'unresolvable_step',
            'message': resolution_error['message'],
            'phase': resolution_error['phase'],
            'step_id': resolution_error['step_id'],
            'marshal_key': resolution_error['marshal_key'],
        }

    # Canonical-step-key structural gate (fail-loud): a sibling of the resolution
    # gate above, run on the SAME FINAL emitted step lists. Every emitted phase-5/6
    # step id MUST be in canonical form (``canonicalize_step_key(step_id) ==
    # step_id`` — no leading ``default:`` prefix, no promoted-alias bundle
    # spelling). A non-canonical emitted id is a structural defect (a mis-keyed
    # prefixed step that slipped past the intake boundary normalization); the gate
    # fails the compose loud, naming the offending id and phase, and — like the
    # resolution gate — never writes a partial manifest (returns before the
    # step-params snapshot and ``write_manifest``). See
    # _manifest_validation.check_emitted_steps_canonical and SKILL.md §
    # "Compose-time step-resolution gate".
    canonical_error = check_emitted_steps_canonical(
        list(body['phase_5'].get('verification_steps', [])),
        list(body['phase_6'].get('steps', [])),
    )
    if canonical_error is not None:
        _emit_decision_log(
            plan_id,
            f'(plan-marshall:manage-execution-manifest:compose) non_canonical_step — {canonical_error["message"]}',
        )
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'non_canonical_step',
            'message': canonical_error['message'],
            'phase': canonical_error['phase'],
            'step_id': canonical_error['step_id'],
            'canonical': canonical_error['canonical'],
        }

    # Post-compose ascending-order gate (fail-loud): the sort above is the sole
    # ordering authority, and this asserts the sort actually held over the FINAL
    # `phase_6.steps`. It is NOT a re-run of the seed-path `_check_ascending_order`:
    # that walk SKIPS any step whose order does not resolve, which is exactly how
    # an inversion passed green — the sort PINS an order-unresolvable entry at its
    # original index and the walk then declines to check the position it was pinned
    # at. This gate treats an entry it cannot verify as an offence, so an
    # unresolvable-order built-in can no longer ride through as a vacuous green.
    #
    # Placed AFTER the resolution and canonical gates on purpose: a step whose
    # SOURCE FILE is missing is a resolution defect, and `unresolvable_step` names
    # it far more usefully than an ordering error would. What survives to here is
    # the case those gates cannot see — a step whose source resolves but declares
    # no readable integer `order:`, the reachable trigger recorded in the plan
    # artifact `work/defect-b-gate-reproduction.md`. Like its siblings it returns
    # before the step-params snapshot and `write_manifest`, so a failing compose
    # never writes a partial manifest. See
    # _manifest_validation.check_emitted_steps_ascending_order.
    ascending_error = check_emitted_steps_ascending_order(list(body['phase_6'].get('steps', [])))
    if ascending_error is not None:
        _emit_decision_log(
            plan_id,
            f'(plan-marshall:manage-execution-manifest:compose) phase_6_order_violation — {ascending_error["message"]}',
        )
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'phase_6_order_violation',
            'message': ascending_error['message'],
            'phase': 'phase_6',
            'step_id': ascending_error['step_id'],
            'reason': ascending_error['reason'],
        }

    # Build-verdict consistency assertion (fail-loud): the third sibling of the
    # two structural gates above, run on the SAME FINAL emitted step lists. It
    # rejects a manifest that CONTRADICTS the sole build/no-build authority —
    # a composed step that can only pass by producing build evidence while
    # build-decision has ruled a build not_necessary for this footprint. Unlike
    # the pre-filters, this narrows nothing; it is an assertion that some
    # consumer decided build necessity from a signal other than the authority.
    #
    # The assertion is deliberately fed the live footprint so it can enforce its
    # non-empty-footprint precondition (see check_build_verdict_consistent's
    # docstring — the empty-footprint trap). It consumes the ``live_footprint``
    # derived once for the security_class_inactive pre-filter above rather than
    # re-running the subprocess-backed derivation for the same answer, passing the
    # ``[]``-normalized ``live_footprint_paths``: an UNRESOLVABLE footprint (early
    # compose, before the worktree is materialised) must disable the assertion by
    # the same precondition, and it now also yields an ``unknown`` verdict, which
    # the assertion declines to act on because only the positive ``not_necessary``
    # answer can substantiate a contradiction.
    verdict_error = check_build_verdict_consistent(
        list(body['phase_5'].get('verification_steps', [])),
        list(body['phase_6'].get('steps', [])),
        live_footprint_paths,
        _command_free_build_verdict(plan_id),
        routed_steps=routed_step_ids,
    )
    if verdict_error is not None:
        _emit_decision_log(
            plan_id,
            '(plan-marshall:manage-execution-manifest:compose) build_verdict_contradiction — '
            f'{verdict_error["message"]}',
        )
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'build_verdict_contradiction',
            'message': verdict_error['message'],
            'phase': verdict_error['phase'],
            'step_id': verdict_error['step_id'],
            'reason': verdict_error['reason'],
        }

    # Resolution gate passed — NOW commit the staged task-file rewrites from the
    # execution_tier routing pass and the per-task gate append. Persisting here
    # (rather than inside either walk) guarantees that a compose which fails
    # ``unresolvable_step`` above never dropped a task's original verification
    # command from disk.
    _persist_task_rewrites(pending_task_rewrites)

    # Snapshot the resolved per-step params for the FINAL selected steps into the
    # manifest body (write-time snapshot — the same model that governs the step
    # list). Phase-5/6 runtime consumers read params from this plan-local snapshot
    # via the ``step-params get`` verb rather than re-reading marshal.json. Only
    # the steps that survived selection are snapshotted; the in-manifest step ids
    # are bare, matched against the (possibly ``default:``-prefixed) marshal keys.
    body['phase_5']['step_params'] = _snapshot_step_params(
        list(body['phase_5'].get('verification_steps', [])), marshal_phase_5_map
    )
    # The effective lane per FINAL phase-6 step, resolved per step rather than read
    # off the lane pass — see _resolve_effective_lane for why the ``full``-posture
    # early return makes that pass unusable as the source. A step whose stored lane
    # differs from its effective lane snapshots the EFFECTIVE value under ``lane``
    # and preserves the request under ``lane_requested``, so the manifest can never
    # list a step as running while recording its lane as ``off``.
    phase_6_effective_lanes = {
        step: effective
        for step in body['phase_6'].get('steps', [])
        if (effective := _resolve_effective_lane(step, marshal_phase_6_map)) is not None
    }
    body['phase_6']['step_params'] = _snapshot_step_params(
        list(body['phase_6'].get('steps', [])), marshal_phase_6_map, phase_6_effective_lanes
    )
    # The pre-subtraction candidate set (captured above), persisted so a later
    # ``reconcile`` can diff live config against what this compose actually
    # chose FROM. See the capture site for why the emitted list cannot serve.
    body['phase_6']['candidate_steps'] = phase_6_candidate_snapshot

    manifest = {
        'manifest_version': MANIFEST_VERSION,
        'plan_id': plan_id,
        **body,
    }
    write_manifest(plan_id, manifest)
    _log_candidate_source(plan_id, 'phase-5-execute', phase_5_source)
    _log_candidate_source(plan_id, 'phase-6-finalize', phase_6_source)
    for omitted in commit_push_dropped:
        _log_commit_push_omitted(plan_id, omitted['step'], omitted['reason'])
    if pre_push_quality_gate_omitted:
        _log_pre_push_quality_gate_omitted(plan_id, pre_push_quality_gate_reason)
    elif pre_push_quality_gate_decision == 'unknown':
        _log_pre_push_quality_gate_kept_unknown(plan_id, pre_push_quality_gate_reason)
    if simplify_omitted:
        _log_prefilter_omitted(plan_id, 'finalize-step-simplify', effective_change_type, affected_files_count)
    _log_dropped_records(plan_id, 'security_class_inactive', security_class_omitted, target=' from phase_6.steps')
    for dropped_step in scope_gated_dropped:
        _log_scope_gated_finalize_subtraction(plan_id, args.scope_estimate, dropped_step)
    for immune_step in scope_gated_immune:
        _emit_decision_log(
            plan_id,
            '(plan-marshall:manage-execution-manifest:compose) scope_gated_finalize immunity — '
            f'kept {immune_step} despite scope_estimate={args.scope_estimate}: the step declares an '
            'explicit non-standard lane override, which the implicit scope gate must not silently '
            'override',
        )
    for dropped_step in unresolved_ask_dropped:
        _emit_decision_log(
            plan_id,
            '(plan-marshall:manage-execution-manifest:compose) unresolved_ask_provider_drop — '
            f'dropped {dropped_step} from phase_6.steps (unresolved lane:ask, provider absent)',
        )
    for change in ceremony_forced_in:
        _log_ceremony_finalize_selection(plan_id, change['gate'], 'always', change['step'])
    for change in ceremony_forced_out:
        _log_ceremony_finalize_selection(plan_id, change['gate'], 'never', change['step'])
    for change in ceremony_refused:
        _emit_decision_log(
            plan_id,
            '(plan-marshall:manage-execution-manifest:compose) ceremony_finalize refused — '
            f'finalize.{change["gate"]}={change["requested"]}, applied {change["applied"]} for '
            f'{change["step"]}: {change["reason"]}',
        )
    _log_dropped_records(plan_id, 'decision_matrix', decide_dropped)
    # One line per dropped element, replacing the single aggregate line that named
    # the whole list at once — an aggregate is not a per-drop record, so no
    # individual drop carried its own reason. The former `execution_profile !=
    # 'full'` guard is dropped as redundant rather than as a fix: `full` is a
    # no-op posture that produces no drops at all, so the guard could only ever
    # suppress an empty list. Removing it keeps the emission driven by the records
    # themselves rather than by a second, independently-maintained predicate.
    _log_dropped_records(
        plan_id,
        'lane_resolution',
        lane_dropped,
        target=f' from phase_6.steps (execution_profile={execution_profile})',
    )
    for warned_step, warning in lane_warnings:
        _emit_decision_log(
            plan_id,
            f'(plan-marshall:manage-execution-manifest:compose) lane_resolution warning — {warned_step}: {warning}',
        )
    _log_decision(plan_id, rule, body)

    return {
        'status': 'success',
        'plan_id': plan_id,
        'file': MANIFEST_FILENAME,
        'created': True,
        'manifest_version': MANIFEST_VERSION,
        # change_type scope record (D3): which scope drove the change-type-gated
        # narrowing — 'settled' (the authoritative PLAN classification from
        # status.metadata.change_type) or 'supplied' (the caller-supplied
        # DELIVERABLE-scoped value, used only when no settled classification exists).
        'change_type_scope': change_type_scope,
        'effective_change_type': effective_change_type,
        'settled_change_type': settled_change_type,
        'supplied_change_type': supplied_change_type,
        'phase_5': {
            'early_terminate': body['phase_5']['early_terminate'],
            'verification_steps_count': len(body['phase_5']['verification_steps']),
            'envelope_count': body['phase_5']['envelope_count'],
            'step_execution_tier': body['phase_5']['step_execution_tier'],
            'owed_rung_deferral': body['phase_5'].get('owed_rung_deferral', []),
        },
        'phase_6': {
            'steps_count': len(body['phase_6']['steps']),
        },
        'rule_fired': rule,
        'commit_and_push': commit_and_push,
        'commit_push_dropped': commit_push_dropped,
        'pre_push_quality_gate_omitted': pre_push_quality_gate_omitted,
        'build_verdict_decision': pre_push_quality_gate_decision,
        'decision_matrix_dropped': decide_dropped,
        'simplify_omitted': simplify_omitted,
        'security_class_omitted': security_class_omitted,
        'scope_gated_finalize_dropped': scope_gated_dropped,
        'scope_gated_finalize_immune': scope_gated_immune,
        'unresolved_ask_provider_dropped': unresolved_ask_dropped,
        'terminal_emission_dropped': [record['step'] for record in terminal_emission_dropped],
        'ceremony_finalize_gates': ceremony_finalize_gates,
        'ceremony_finalize_forced_in': [c['step'] for c in ceremony_forced_in],
        'ceremony_finalize_forced_out': [c['step'] for c in ceremony_forced_out],
        'ceremony_finalize_refusals': ceremony_refused,
        'execution_profile': execution_profile,
        # How the plan's criteria / Done-when text was read for the required-step
        # immunity: ``readable`` (a step can be shown to be unnamed), ``absent``
        # (no criteria text froze) or ``unreadable`` (an artifact that does not
        # parse or whose freeze refuses it). The last two fail closed, so this
        # field is what tells a reader whether an unpruned list means "nothing
        # required was dropped" or "the criteria could not be read".
        # ``not_applied`` means the lane pass consulted no criteria (``full``).
        'criteria_state': criteria_state,
        'lane_dropped': lane_dropped,
        'lane_warnings': [{'step': s, 'warning': w} for s, w in lane_warnings],
    }


def cmd_read(args: argparse.Namespace) -> dict[str, Any] | None:
    """Read and return the manifest as TOON-friendly dict."""
    plan_id = require_valid_plan_id(args)

    manifest = read_manifest(plan_id)
    if manifest is None:
        output_toon_error(
            'file_not_found',
            f'execution.toon not found for plan {plan_id}',
            plan_id=plan_id,
        )
        return None

    return {
        'status': 'success',
        'plan_id': plan_id,
        **manifest,
    }


def _log_record_step(plan_id: str, entry: dict[str, Any]) -> None:
    """Emit one decision-log line per recorded execution-log row.

    Written in-process via ``_emit_decision_log`` (the same helper the
    composer uses), so the line lands in the plan's own ``logs/decision.log``
    alongside ``execution.toon``. The line names the step, phase, outcome,
    and the token-attribution triple so a retrospective can correlate
    per-step execution metadata with the manifest without re-parsing the
    ``execution_log`` section.
    """
    message = (
        '(plan-marshall:manage-execution-manifest:record-step) '
        f'Recorded {entry["step_id"]} phase={entry["phase"]} outcome={entry["outcome"]} — '
        f'total_tokens={entry["total_tokens"]}, tool_uses={entry["tool_uses"]}, '
        f'duration_ms={entry["duration_ms"]}'
    )
    _emit_decision_log(plan_id, message)


def _record_step_column(value: int | None) -> int | str:
    """Return a measured non-negative int, or the unmeasured token when OMITTED.

    The discriminator is ``value is None`` — the flag's ABSENCE — and never
    falsiness. The predecessor wrote ``max(0, int(value or 0))``, and the
    ``or 0`` is exactly what erased the distinction: an explicitly-passed ``0``
    is a MEASURED zero (a skipped step really did consume nothing, and a caller
    that forwarded a zero-token ``<usage>`` really did measure it) and must stay
    byte-distinct from a column nobody measured.

    Args:
        value: The parsed flag value — ``None`` when the caller omitted the flag.

    Returns:
        ``max(0, int(value))`` for a supplied value, or
        :data:`UNMEASURED_COLUMN_TOKEN` when the flag was omitted.
    """
    if value is None:
        return UNMEASURED_COLUMN_TOKEN
    return max(0, int(value))


def cmd_record_step(args: argparse.Namespace) -> dict[str, Any] | None:
    """Append a per-step execution-log row to the manifest.

    Records per-step execution outcome plus token attribution into the
    manifest's ``execution_log[]`` section (created on first record). Each
    invocation appends exactly one row — re-invocation appends another row
    deterministically (the section is an ordered append log, not a keyed
    map), so repeated dispatch of the same step records every attempt. The
    manifest is written atomically and one decision-log line is emitted per
    record.

    The token-attribution fields (``total_tokens`` / ``tool_uses`` /
    ``duration_ms``) are OPTIONAL and three-state. An explicitly-passed value —
    including ``0`` — is a measured value and is stored as a non-negative int.
    An OMITTED flag is stored as :data:`UNMEASURED_COLUMN_TOKEN`, because the
    caller measured nothing and a fabricated ``0`` would be byte-identical to a
    step that genuinely consumed nothing. See :func:`_record_step_column` and
    ``standards/manifest-schema.md`` § "``execution_log[]`` — the per-step
    execution log".
    """
    plan_id = require_valid_plan_id(args)

    if args.phase not in VALID_RECORD_PHASES:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_phase',
            'message': f'Invalid phase: {args.phase!r}. Must be one of {list(VALID_RECORD_PHASES)}',
        }
    if args.outcome not in VALID_RECORD_OUTCOMES:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_outcome',
            'message': f'Invalid outcome: {args.outcome!r}. Must be one of {list(VALID_RECORD_OUTCOMES)}',
        }

    # Reject a malformed join key before anything is persisted. The execution-log
    # key must reconcile with the positional-CSV dispatch-boundary row, which
    # refuses commas and line separators — so this writer refuses the identical
    # key space through the shared _step_key_canonical.is_valid_step_key
    # predicate (canonicalization neither introduces nor removes such
    # characters, so validating the raw id guards the stored key too).
    if not is_valid_step_key(args.step_id):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_step_id',
            'message': (
                'Invalid step_id: the execution-log join key must not contain a comma '
                'or any line separator — it must reconcile with the positional-CSV '
                'dispatch-boundary row, which refuses such keys.'
            ),
        }

    manifest = read_manifest(plan_id)
    if manifest is None:
        output_toon_error(
            'file_not_found',
            f'execution.toon not found for plan {plan_id}',
            plan_id=plan_id,
        )
        return None

    # Canonicalize the step id via the shared resolver before appending the
    # execution_log[] row so execution-log keys reconcile with the manifest's
    # phase_steps keys (a bare↔``default:`` / promoted-alias variant records
    # under the same canonical key the phase step list carries).
    entry = {
        'step_id': canonicalize_step_key(args.step_id),
        'phase': args.phase,
        'outcome': args.outcome,
        'total_tokens': _record_step_column(args.total_tokens),
        'tool_uses': _record_step_column(args.tool_uses),
        'duration_ms': _record_step_column(args.duration_ms),
        'timestamp': datetime.now(UTC).isoformat(),
    }

    execution_log = manifest.get(EXECUTION_LOG_KEY)
    if not isinstance(execution_log, list):
        execution_log = []
    execution_log.append(entry)
    manifest[EXECUTION_LOG_KEY] = execution_log
    write_manifest(plan_id, manifest)

    _log_record_step(plan_id, entry)

    return {
        'status': 'success',
        'plan_id': plan_id,
        'file': MANIFEST_FILENAME,
        'recorded': True,
        'step_id': entry['step_id'],
        'phase': entry['phase'],
        'outcome': entry['outcome'],
        'total_tokens': entry['total_tokens'],
        'tool_uses': entry['tool_uses'],
        'duration_ms': entry['duration_ms'],
        'timestamp': entry['timestamp'],
        'execution_log_count': len(execution_log),
    }


# =============================================================================
# Re-fire Report (refire-report)
# =============================================================================

#: The ``record-step`` outcome that means the step's body actually ran. A
#: ``skipped`` row is a re-entry that DID NOT pay for the step, so it is counted
#: separately and never folded into the firing count.
_REFIRE_EXECUTED_OUTCOME = 'executed'


#: The three states an ``execution_log[]`` metric cell can be read in. A
#: measured cell contributes to the sum; the other two contribute nothing and are
#: COUNTED instead, so the report says how much of its own population it could
#: actually measure rather than publishing a sum whose coverage is unstated.
_METRIC_MEASURED = 'measured'
_METRIC_UNMEASURED = 'unmeasured'
_METRIC_UNRECOGNISED = 'unrecognised'


def _refire_metric(value: Any) -> tuple[int, str]:
    """Read one execution-log metric cell into ``(contribution, state)``.

    ``summarize_refires`` tolerates a non-dict row and a row with no ``step_id``
    by skipping it, and says so. The metric reads MUST follow the same discipline:
    ``execution_log[]`` is append-only history parsed back from TOON, so a legacy
    or hand-edited row can carry a non-numeric value, and letting that raise would
    deny the whole report over one bad row — turning a diagnosable gap into a
    total outage of the instrument.

    Three states, never two:

    * a value that parses as an int is MEASURED and contributes it (clamped at
      ``0``) — the int-parsing floor that keeps every historical all-numeric row
      reading exactly as before;
    * :data:`UNMEASURED_COLUMN_TOKEN`, or a missing column (``None``), is
      UNMEASURED — the writer recorded no measurement, so there is nothing to add;
    * anything else is UNRECOGNISED and is reported as such rather than coerced.

    ⛔ The two non-measured states contribute ``0`` to the SUM but are never
    folded into it as a measured zero: coercing them is exactly what makes a
    fabricated total look measured. The caller counts them per step and in the
    totals so the coverage of the sum is legible beside it.
    """
    if value is None or value == UNMEASURED_COLUMN_TOKEN:
        return 0, _METRIC_UNMEASURED
    # ⛔ `bool` subclasses `int`, so `int(True)` is `1` and a boolean cell would
    # fall through the parse below as MEASURED contributing 1 — a fabricated
    # measurement, which is the exact defect the three-state read exists to
    # prevent. TOON parses a bare `true` to a Python bool, so this is reachable
    # from a legacy or hand-edited row. A boolean in a token column is a
    # malformed cell, not a count. The sibling reader
    # (`_ledger_reconciliation.read_token_column`) guards it the same way.
    if isinstance(value, bool):
        return 0, _METRIC_UNRECOGNISED
    try:
        return max(0, int(value)), _METRIC_MEASURED
    except (TypeError, ValueError):
        return 0, _METRIC_UNRECOGNISED


def summarize_refires(
    execution_log: list[dict[str, Any]],
    phase: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Derive the per-step firing / re-fire breakdown from ``execution_log[]``.

    Pure over the rows so the derivation is testable without plan state.

    ``execution_log[]`` is an ordered append log with one row per ``record-step``
    invocation, so a step that fired seven times carries seven rows. The re-fire
    count is therefore ``max(0, firings - 1)`` per step: the first ``executed``
    row is the firing the pipeline owes, and every later one is an EXTRA firing.

    ``refires`` counts extra firings, NOT re-stales, and this function does not
    separate the causes. At least four produce a second ``executed`` row: the
    dispatcher's HEAD-advance re-entry check re-firing a re-staled verdict, a
    ``loop_back`` record re-firing the step on the next entry, a retry after a
    ``failed`` record, and the ``push`` barrier's parity-driven re-fire plus its
    explicit post-PR re-invocation. Attributing the whole count to one cause is
    the confident-but-untrue framing this verb exists to replace.

    ``skipped`` rows are reported alongside but never counted as firings — a
    skip is precisely the outcome a preserved verdict produces, so folding it in
    would make the instrument unable to measure the thing it exists to measure.

    **The three non-completion outcomes are counted APART.** ``loop_backs`` is a
    productive non-completion (the step filed findings and handed control back),
    ``failures`` is a step that ran cleanly and self-assessed not-clean, and
    ``errors`` is a dispatch that raised. Summing them into one column is what
    made a thorough gate read as a defective one: the more rounds a review
    filed findings for, the worse any ``error``-counting analysis graded its
    plan. Each has its own column so a reader never has to infer which happened.

    **Each metric sum carries its own coverage.** The three token-attribution
    columns are three-state (see :func:`_refire_metric`), so every step entry and
    the totals publish ``unmeasured_columns`` and ``unrecognised_columns`` beside
    the sums. A sum over rows whose columns were never measured is a FLOOR, and
    the counts are what say so — without them an all-unmeasured population and a
    genuinely-zero one are the same number.

    Args:
        execution_log: The manifest's ``execution_log[]`` rows.
        phase: When given, restrict the derivation to rows of that phase.

    Returns:
        A ``(steps, totals)`` tuple. ``steps`` is sorted by descending re-fire
        count then by ``step_id``, so the worst offender reads first.
    """
    per_step: dict[str, dict[str, Any]] = {}
    for row in execution_log:
        if not isinstance(row, dict):
            continue
        if phase is not None and str(row.get('phase', '')) != phase:
            continue
        step_id = str(row.get('step_id', ''))
        if not step_id:
            continue
        entry = per_step.setdefault(
            step_id,
            {
                'step_id': step_id,
                'firings': 0,
                'refires': 0,
                'skipped': 0,
                'loop_backs': 0,
                'failures': 0,
                'errors': 0,
                'total_tokens': 0,
                'tool_uses': 0,
                'duration_ms': 0,
                'unmeasured_columns': 0,
                'unrecognised_columns': 0,
            },
        )
        outcome = str(row.get('outcome', ''))
        if outcome == _REFIRE_EXECUTED_OUTCOME:
            entry['firings'] += 1
        elif outcome == 'skipped':
            entry['skipped'] += 1
        elif outcome == 'loop_back':
            # A PRODUCTIVE non-completion, counted in its own column. Folding it
            # into `errors` is what made a thorough gate's plan look defective —
            # the more rounds a review filed findings for, the worse the
            # archive graded it.
            entry['loop_backs'] += 1
        elif outcome == 'failed':
            entry['failures'] += 1
        elif outcome == 'error':
            entry['errors'] += 1
        for column in ('total_tokens', 'tool_uses', 'duration_ms'):
            contribution, state = _refire_metric(row.get(column))
            entry[column] += contribution
            if state == _METRIC_UNMEASURED:
                entry['unmeasured_columns'] += 1
            elif state == _METRIC_UNRECOGNISED:
                entry['unrecognised_columns'] += 1

    for entry in per_step.values():
        entry['refires'] = max(0, entry['firings'] - 1)

    steps = sorted(per_step.values(), key=lambda e: (-e['refires'], e['step_id']))
    totals = {
        'steps': len(steps),
        'firings': sum(e['firings'] for e in steps),
        'refires': sum(e['refires'] for e in steps),
        'skipped': sum(e['skipped'] for e in steps),
        'loop_backs': sum(e['loop_backs'] for e in steps),
        'failures': sum(e['failures'] for e in steps),
        'errors': sum(e['errors'] for e in steps),
        'total_tokens': sum(e['total_tokens'] for e in steps),
        'tool_uses': sum(e['tool_uses'] for e in steps),
        'duration_ms': sum(e['duration_ms'] for e in steps),
        'unmeasured_columns': sum(e['unmeasured_columns'] for e in steps),
        'unrecognised_columns': sum(e['unrecognised_columns'] for e in steps),
    }
    return steps, totals


def cmd_refire_report(args: argparse.Namespace) -> dict[str, Any] | None:
    """Report per-step firing / re-fire counts from the manifest execution log.

    Consumes the EXISTING ``execution_log[]`` emitter rather than adding a
    parallel one: ``record-step`` already appends one row per firing (dispatched
    AND inline), so the count this verb reports is derived from instrumentation
    that is already in place. No new emission is introduced here.

    **The token column carries a KNOWN downward bias, and the payload says so.**
    ``record-step`` receives the ``<usage>`` triple only for steps dispatched as
    Task agents; an inline step's caller omits the flags, and that omission is
    now recorded as the unmeasured token rather than as a fabricated zero. So
    ``total_tokens`` is a FLOOR over the inline steps' real cost, and
    ``token_population`` names exactly which rows the figure was summed over.
    Reporting the number without that boundary would be the confident-but-untrue
    signal this verb exists to replace.

    ``totals.unmeasured_columns`` / ``totals.unrecognised_columns`` size that
    boundary rather than merely asserting it: they count the cells the sum could
    NOT read, so a reader can tell a measured zero from a population nobody
    measured.
    """
    plan_id = require_valid_plan_id(args)

    phase = getattr(args, 'phase', None)
    if phase is not None and phase not in VALID_RECORD_PHASES:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_phase',
            'message': f'Invalid phase: {phase!r}. Must be one of {list(VALID_RECORD_PHASES)}',
        }

    manifest = read_manifest(plan_id)
    if manifest is None:
        output_toon_error(
            'file_not_found',
            f'execution.toon not found for plan {plan_id}',
            plan_id=plan_id,
        )
        return None

    execution_log = manifest.get(EXECUTION_LOG_KEY)
    if not isinstance(execution_log, list):
        execution_log = []

    steps, totals = summarize_refires(execution_log, phase)

    return {
        'status': 'success',
        'plan_id': plan_id,
        'phase': phase or 'all',
        'execution_log_rows': len(execution_log),
        'steps': steps,
        'totals': totals,
        'token_population': (
            'record-step rows only; dispatched steps carry their <usage> triple and inline '
            'steps omit the flags (recorded as the unmeasured token, never a fabricated '
            'zero), so total_tokens is a FLOOR over inline-step cost — see '
            'totals.unmeasured_columns / totals.unrecognised_columns for its size'
        ),
    }


# =============================================================================
# Frozen-vs-live reconciliation (reconcile)
# =============================================================================


def _live_phase_6_candidates() -> list[str] | None:
    """Return the LIVE phase-6 candidate set, boundary-normalized.

    Reads ``plan.phase-6-finalize.steps`` from marshal.json through the same
    accessor ``compose`` seeds from, then applies the identical
    ``canonicalize_step_key`` boundary normalization, so the returned ids are
    keyed exactly like the manifest's own step ids and the two sets can be
    compared directly. Returns ``None`` when marshal.json is missing or the map
    is malformed — the caller MUST treat that as "no evidence", never as an
    empty candidate set.
    """
    raw = _read_marshal_phase_steps('phase-6-finalize')
    if raw is None:
        return None
    return [canonicalize_step_key(step) for step in raw]


def cmd_reconcile(args: argparse.Namespace) -> dict[str, Any] | None:
    """Reconcile the frozen phase-6 manifest against live configuration.

    The manifest is a write-time snapshot (see SKILL.md § "Manifest-on-Write
    Semantics"): ``compose`` freezes ``phase_6.steps`` at outline time and
    ``phase-6-finalize`` consumes it verbatim much later. A SELF-MODIFYING plan
    invalidates its own frozen view in between — it deletes a finalize step's
    standards doc and sweeps ``marshal.json``, and its own manifest still names
    the step.

    The pre-existing guard for that state was ``validate-loadable``, which
    hard-aborts finalize on ANY unloadable step. That direction is wrong for
    precisely the population that produces the divergence: it blocks a
    self-modifying plan from finalizing its own legitimate work. This verb
    splits the case ``validate-loadable`` conflated, and the split IS the
    settled fail-direction:

    - **stale** — unresolvable AND absent from the live candidate set. Live
      config agrees the step is gone, so the frozen view is merely behind:
      DROP it and carry on.
    - **broken** — unresolvable BUT still in the live candidate set. This is the
      original motivating failure (the doc was deleted without sweeping
      ``marshal.json``), so it still fails loud with the canonical actionable
      message. Reconciling it away would silently drop work the project still
      schedules.

    **The partition is keyed on RESOLVABILITY, not loadability.**
    :func:`_check_step_loadable` short-circuits every external
    (``project:`` / ``bundle:skill``) step to ``loadable: true`` — it asserts
    built-in standards-file presence and nothing else. Partitioning on it made
    the external half of this verb vacuous: a ``project:`` skill the plan
    renamed, or a ``bundle:skill`` id naming no discovered implementor, reported
    loadable and was RETAINED, so reconcile passed through exactly the frozen-view
    divergence it exists to catch and finalize failed later at dispatch instead.
    :func:`_manifest_validation._check_step_resolvable` is the gate ``compose``
    already runs over its emitted lists; using it here makes the two surfaces
    apply ONE definition of "this step id resolves to something", so a manifest
    that composes clean cannot reconcile dirty on a different rule.

    **Backfill is narrow by construction.** Only a live candidate absent from
    the candidate set THIS manifest was composed from is owed — such a step
    never faced the decision matrix. A candidate the matrix saw and dropped
    must stay dropped, which is why ``compose`` snapshots
    ``phase_6.candidate_steps``. A manifest frozen before that field existed
    cannot support the diff, so backfill is reported ``backfill_determinable:
    false`` rather than guessed; guessing would resurrect every matrix-dropped
    step. The DROP direction needs no snapshot and still runs.

    **Fail closed on unreadable live config.** When the live candidate set
    cannot be read at all, "config dropped it" is indistinguishable from
    "config still wants it", so every unresolvable step is classified ``broken``
    — today's hard fail — rather than reconciled away on absent evidence.

    ``--apply`` writes the reconciled list (re-sorted through the shared
    frontmatter-order choke point) and prunes the params snapshot of dropped
    steps; without it the verb is a pure report.
    """
    plan_id = require_valid_plan_id(args)

    manifest = read_manifest(plan_id)
    if manifest is None:
        output_toon_error(
            'file_not_found',
            f'execution.toon not found for plan {plan_id}',
            plan_id=plan_id,
        )
        return None

    phase_6 = manifest.get('phase_6')
    if not isinstance(phase_6, dict):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_manifest',
            'message': 'phase_6 section missing or not a mapping',
        }
    frozen = phase_6.get('steps')
    if not isinstance(frozen, list):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_manifest',
            'message': 'phase_6.steps must be a list',
        }
    # A non-string entry is REJECTED, naming its index — never filtered out. The
    # comprehension this replaces dropped such an entry silently, and under
    # ``--apply`` the write-back of ``retained + backfill`` then removed it from
    # the manifest for good: a malformed entry was ERASED by a verb whose whole
    # contract is to report what it changed, and the decision log recorded no
    # subtraction because the step never reached the stale bucket. Naming the
    # index is what makes the report actionable — the entry has no step id to
    # quote, so its position is the only handle a reader can repair it by.
    for index, step in enumerate(frozen):
        if not isinstance(step, str):
            return {
                'status': 'error',
                'plan_id': plan_id,
                'error': 'invalid_manifest',
                'message': (
                    f'phase_6.steps[{index}] is {type(step).__name__}, not a string ({step!r}). '
                    'Every step id must be a string; repair or remove the entry at that index '
                    'before reconciling.'
                ),
                'offending_index': index,
            }
    frozen_steps = list(frozen)

    live_candidates = _live_phase_6_candidates()
    candidate_source = 'marshal.json' if live_candidates is not None else 'unavailable'
    live_set = set(live_candidates or ())

    composed_candidates = phase_6.get('candidate_steps')
    backfill_determinable = isinstance(composed_candidates, list) and live_candidates is not None

    # Partition the frozen list. A step that resolves is retained untouched; an
    # unresolvable one is stale or broken by whether live config still wants it.
    # ``_check_step_resolvable`` — not ``_check_step_loadable`` — so the external
    # (``project:`` / ``bundle:skill``) half of the partition is real rather than
    # short-circuited to "loadable"; see this verb's docstring.
    stale: list[str] = []
    broken: list[dict[str, str]] = []
    retained: list[str] = []
    for step in frozen_steps:
        verdict = _check_step_resolvable(step, 'phase_6')
        if verdict['resolvable']:
            retained.append(step)
        elif live_candidates is not None and canonicalize_step_key(step) not in live_set:
            # Compare canonically — ``live_set`` is boundary-normalized, and a
            # hand-edited manifest may legitimately carry a ``default:``-prefixed
            # id (SKILL.md sanctions direct edits). Comparing raw would read a
            # prefixed id as absent from live config and drop a step live config
            # still lists. The ORIGINAL id is what goes into the bucket, so a
            # retained step is written back exactly as it was stored.
            stale.append(step)
        else:
            broken.append({'step': step, 'message': verdict.get('message', '')})

    # A broken step is the original fail-loud case — return before any write.
    if broken:
        first = broken[0]
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'unreconcilable_step',
            'message': first['message'],
            'broken': [record['step'] for record in broken],
            'stale': stale,
            'candidate_source': candidate_source,
        }

    backfill: list[str] = []
    backfill_refused: list[str] = []
    # The local-only floor applies here exactly as it does at compose time: a push-only
    # step that entered live config AFTER this manifest was composed is still a push-only
    # step, and ``commit_push_disabled`` says its drop is final. A value that could not be
    # read is NOT the documented default — the conservative floor applies and the refusal
    # names the failed read, so a local-only plan is never handed a push-only step by an
    # unreadable configuration.
    live_commit_and_push, unreadable_value = _read_live_commit_and_push()
    refusal_reason = ''
    if live_commit_and_push is False:
        refusal_reason = 'commit_and_push is disabled — no downstream push exists'
    elif live_commit_and_push is None:
        # ``unreadable_value`` is either a value's repr or a sentence describing an
        # unreadable block, so it is appended verbatim rather than wrapped as a value.
        detail = f' ({unreadable_value})' if unreadable_value else ''
        refusal_reason = (
            f'commit_and_push could not be read from live configuration{detail}, so the push-only floor applies'
        )
    # Branch on the narrowing predicate itself rather than on the boolean above:
    # both inputs must be present for the diff to mean anything, and expressing
    # that directly is what makes the two reads below type-safe.
    if isinstance(composed_candidates, list) and live_candidates is not None:
        composed_set = {canonicalize_step_key(step) for step in composed_candidates if isinstance(step, str)}
        # Canonical for the same reason the stale test above is: a prefixed
        # frozen id must not read as "absent from the manifest" and get
        # backfilled as a duplicate of a step already there.
        frozen_set = {canonicalize_step_key(step) for step in frozen_steps}
        # Resolvability again, for the same reason the partition above uses it: a
        # loadability test would backfill an external candidate that resolves to
        # nothing, ADDING a step finalize is guaranteed to fail on.
        eligible = [
            step
            for step in live_candidates
            if step not in composed_set
            and step not in frozen_set
            and _check_step_resolvable(step, 'phase_6')['resolvable']
        ]
        # The refusal list names candidates this run WOULD have backfilled: a
        # push-only step the matrix already considered, or one the frozen manifest
        # already carries, is not a refused backfill and must not be reported as one.
        if live_commit_and_push is not True:
            backfill, commit_push_dropped = _apply_commit_push_disabled(eligible, False)
            backfill_refused = [record['step'] for record in commit_push_dropped]
        else:
            backfill = eligible

    reconciled = bool(stale or backfill)

    if args.apply and reconciled:
        merged = _sort_steps_by_frontmatter_order(retained + backfill)
        phase_6['steps'] = merged
        params = phase_6.get('step_params')
        if isinstance(params, dict):
            marshal_map = _read_merged_phase_6_step_map(plan_id)
            new_ids = [step for step in merged if step not in params]
            # Resolve effective lanes for the backfilled ids exactly as cmd_compose
            # does (see its comment above phase_6_effective_lanes) — otherwise a
            # backfilled step whose stored lane is a weakening ``off`` on a floor
            # element lands in phase_6.steps with that bare ``off`` copied verbatim
            # into step_params, violating manifest-schema.md's step_params invariant.
            new_effective_lanes = {
                step: effective
                for step in new_ids
                if (effective := _resolve_effective_lane(step, marshal_map)) is not None
            }
            phase_6['step_params'] = {
                **{step: params.get(step) for step in merged if step in params},
                **_snapshot_step_params(new_ids, marshal_map, new_effective_lanes),
            }
        write_manifest(plan_id, manifest)

        # Emission is INSIDE the apply guard, deliberately. A decision-log line
        # is an audit record of a subtraction or addition that HAPPENED; emitting
        # one from a dry run would both mutate a file the verb promises not to
        # touch and assert a change that was never made — a false audit trail is
        # worse than none.
        # Rendered by the SHARED subtraction-record formatter, not by a private
        # f-string. The hand-rolled shape this replaces carried no `[STATUS]` tag
        # and wrapped the step id in backticks, and the reader
        # (`_decision_line_shapes.dropped_record_pattern`) anchors on that tag and
        # captures a whitespace-bounded id — two independent mismatches, either of
        # which alone left every reconcile-dropped step resolving NO removal cause
        # in the retrospective's routing-decisions aspect and falling through to
        # predicate re-evaluation as a false mis-prune.
        for step in stale:
            _emit_decision_log(
                plan_id,
                format_dropped_record(
                    'frozen_manifest_stale',
                    step,
                    'its standards doc is absent AND live marshal.json no longer lists it, '
                    'so the frozen manifest is behind a change this plan already made',
                    target=' from phase_6.steps',
                    caller=RECONCILE_CALLER,
                ),
            )
        # An ADDITION, so it renders its own shape: the shared formatter is a
        # subtraction record, and rendering a backfill through it would publish a
        # step this verb ADDED as one it dropped — a cause the routing-decisions
        # reader would resolve in the wrong direction. Only the backticks are
        # dropped here, for the same id-decoration reason as above.
        for step in backfill:
            _emit_decision_log(
                plan_id,
                f'{RECONCILE_CALLER} frozen_manifest_backfill — '
                f'added {step} to phase_6.steps: it entered live marshal.json after this '
                'manifest was composed, so the decision matrix never considered it',
            )

    # A refusal is audit-worthy on its OWN: the run can refuse every candidate and
    # change nothing, so this loop cannot sit behind `reconciled` — but it stays
    # under `args.apply`, because a dry run writes no audit record.
    if args.apply:
        for step in backfill_refused:
            _emit_decision_log(
                plan_id,
                f'{RECONCILE_CALLER} commit_push_disabled — refused to backfill {step}: {refusal_reason}',
            )

    return {
        'status': 'success',
        'plan_id': plan_id,
        'file': MANIFEST_FILENAME,
        'reconciled': reconciled,
        'applied': bool(args.apply and reconciled),
        'stale': stale,
        'broken': [],
        'backfill': backfill,
        'backfill_refused': backfill_refused,
        'backfill_refused_reason': refusal_reason,
        'commit_and_push': live_commit_and_push,
        'backfill_determinable': backfill_determinable,
        'candidate_source': candidate_source,
        'steps_count': len(phase_6.get('steps', [])),
    }


# =============================================================================
# Loadability Check (validate-loadable)
# =============================================================================


def cmd_validate_loadable(args: argparse.Namespace) -> dict[str, Any] | None:
    """Verify standards-file loadability for `phase_6.steps` entries.

    Three modes (mutually exclusive):

    - ``--step-id ID``: validate one step. Returns the per-step dict directly.
    - ``--all``: walk every entry in ``manifest.phase_6.steps`` and return a
      ``results[]`` table plus ``unloadable_count``. Loadability of the
      standards file is the only hard error on this path — the composed
      ``phase_6.steps`` array is authoritative for execution order (the D4
      array-authority contract), so a disagreement between the array order
      and a step's frontmatter ``order:`` is NOT a failure here.
    - ``--check-seed``: read ``plan.phase-6-finalize.steps`` directly from
      ``marshal.json`` (independent of the composed ``execution.toon``) and run
      the ascending-order guard against the seed. Catches a seed-order
      inversion before manifest composition.

    Seed/array authority split: the ascending-order guard fires only on the
    pre-composition SEED (``--check-seed``); once the manifest is composed,
    the runtime array — not the frontmatter ``order:`` — is authoritative, so
    ``--all`` does not re-assert ascending order against frontmatter.

    Built-in steps resolve to ``phase-6-finalize/standards/{name}.md`` in the
    marketplace source tree (the cache layout is a deployment concern;
    resolving against the source tree keeps tests and production on the same
    code path). External steps short-circuit to ``loadable: true``.
    """
    plan_id = require_valid_plan_id(args)

    step_id = getattr(args, 'step_id', None)
    use_all = bool(getattr(args, 'all', False))
    check_seed = bool(getattr(args, 'check_seed', False))

    selected = [bool(step_id is not None), use_all, check_seed]
    if sum(selected) != 1:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_arguments',
            'message': ('validate-loadable requires exactly one of --step-id, --all, or --check-seed'),
        }

    if check_seed:
        seed_steps = _read_marshal_phase_steps('phase-6-finalize')
        if seed_steps is None:
            return {
                'status': 'error',
                'plan_id': plan_id,
                'error': 'seed_unreadable',
                'message': (f'could not read plan.phase-6-finalize.steps from marshal.json ({get_marshal_path()})'),
            }
        order_message = _check_ascending_order(seed_steps)
        if order_message is not None:
            return {
                'status': 'error',
                'plan_id': plan_id,
                'error': 'seed_order_inversion',
                'message': order_message,
                'step_count': len(seed_steps),
            }
        return {
            'status': 'success',
            'plan_id': plan_id,
            'step_count': len(seed_steps),
        }

    if step_id is not None:
        result = _check_step_loadable(step_id)
        return {
            'status': 'success',
            'plan_id': plan_id,
            **result,
        }

    # --all path: read manifest, walk phase_6.steps.
    manifest = read_manifest(plan_id)
    if manifest is None:
        output_toon_error(
            'file_not_found',
            f'execution.toon not found for plan {plan_id}',
            plan_id=plan_id,
        )
        return None

    phase_6 = manifest.get('phase_6')
    if not isinstance(phase_6, dict):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_manifest',
            'message': 'phase_6 section missing or not a mapping',
        }
    steps = phase_6.get('steps', [])
    if not isinstance(steps, list):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_manifest',
            'message': 'phase_6.steps must be a list',
        }

    results: list[dict[str, Any]] = []
    for entry in steps:
        if isinstance(entry, str):
            results.append(_check_step_loadable(entry))
            continue
        # Non-string manifest entries are corruption — surface them as
        # unloadable so the caller sees them in `results[]` and the
        # `unloadable_count` totals the defect, instead of silently
        # dropping the entry from validation.
        offending_type = type(entry).__name__
        results.append(
            {
                'step_id': str(entry),
                'standards_path': '',
                'loadable': False,
                'message': (
                    f'manifest step entry has non-string type `{offending_type}` '
                    f'(value: {entry!r}) — manifest is corrupt; only str step IDs are valid'
                ),
            }
        )
    unloadable_count = sum(1 for r in results if not r['loadable'])

    # Per the D4 array-authority contract, the composed ``phase_6.steps`` array
    # is authoritative for execution order. The ascending-order guard against
    # frontmatter ``order:`` belongs to the pre-composition SEED check only
    # (``--check-seed``); re-asserting it here would let an in-plan change to a
    # step's ``order:`` frontmatter retroactively invalidate an already-composed
    # manifest the array says is still correct. Loadability of the standards
    # file is therefore the only hard error on the ``--all`` path.
    return {
        'status': 'success',
        'plan_id': plan_id,
        'unloadable_count': unloadable_count,
        'results': results,
    }


# =============================================================================
# CLI
# =============================================================================


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Manage the per-plan execution manifest', allow_abbrev=False)
    subparsers = parser.add_subparsers(dest='command', required=True)

    compose_parser = subparsers.add_parser('compose', help='Compose and write execution.toon', allow_abbrev=False)
    add_plan_id_arg(compose_parser)
    # ``--plan-change-type`` (dest kept as ``change_type`` for the in-process
    # Namespace callers) is the PLAN-scoped change type the composer reconciles
    # against the plan's settled classification (status.metadata.change_type). The
    # flag was renamed from ``--change-type`` so a caller cannot pass a DELIVERABLE's
    # local kind believing it is the plan's classification — the two scopes are named
    # apart. cmd_compose refuses a supplied value that contradicts the settled one.
    compose_parser.add_argument(
        '--plan-change-type',
        dest='change_type',
        required=True,
        help=(
            "The plan's change type (one of VALID_CHANGE_TYPES). Reconciled against the "
            'settled status.metadata.change_type; a contradicting value is refused.'
        ),
    )
    compose_parser.add_argument('--track', required=True, help='Outline track: simple|complex')
    compose_parser.add_argument(
        '--scope-estimate', required=True, help='scope_estimate (none|surgical|single_module|multi_module|broad)'
    )
    compose_parser.add_argument('--recipe-key', default=None, help='Recipe key (e.g. lesson_cleanup) when applicable')
    compose_parser.add_argument(
        '--affected-files-count', type=int, default=0, help='Count of affected files from the outline'
    )
    compose_parser.add_argument('--phase-5-steps', default=None, help='Comma-separated candidate Phase 5 step IDs')
    compose_parser.add_argument('--phase-6-steps', default=None, help='Comma-separated candidate Phase 6 step IDs')
    compose_parser.add_argument(
        '--envelope-count',
        type=int,
        default=None,
        help='Number of phase-5 execution-context envelopes the orchestrator should plan for. '
        'Optional; defaults to 1 (single budget-bounded envelope) when omitted. A non-positive '
        'value is clamped to 1. Persisted into the manifest phase_5 block as envelope_count.',
    )
    compose_parser.add_argument(
        '--commit-and-push',
        default=None,
        help='Resolved commit_and_push from phase-5-execute config (true|false). '
        'When omitted defaults to true. When false, push (and pre-push-quality-gate, '
        'functional-review and code-review) is omitted from phase_6.steps.',
    )

    read_parser = subparsers.add_parser('read', help='Read execution.toon as TOON', allow_abbrev=False)
    add_plan_id_arg(read_parser)

    # lanes preview — resolve all three posture step sets + cost sums in one TOON.
    lanes_parser = subparsers.add_parser(
        'lanes',
        help='Execution-profile lane resolver (preview)',
        allow_abbrev=False,
    )
    lanes_sub = lanes_parser.add_subparsers(dest='lanes_verb', required=True, help='lanes operation')
    lanes_preview = lanes_sub.add_parser(
        'preview',
        help='Resolve minimal/standard/full phase-6 step sets + cost sums in one TOON',
        allow_abbrev=False,
    )
    # --plan-id is OPTIONAL here, unlike every other verb on this parser: the
    # preview is a READ of configuration at rest and answers usefully with no
    # plan at all. Supplied, it widens the declaration source to the merged
    # plan-local-over-marshal map; omitted, the project-wide channel stands
    # alone and `channels_covered` says so.
    lanes_preview.add_argument(
        '--plan-id',
        default=None,
        help='Plan identifier (OPTIONAL). Supplied, the report covers both declaration '
        'channels (plan-local over marshal); omitted, only the project-wide marshal.json '
        'channel is read and channels_covered reports that.',
    )
    lanes_preview.add_argument(
        '--phase-6-steps',
        default=None,
        help='Comma-separated candidate Phase 6 step IDs (fallback when marshal.json carries none)',
    )

    record_step_parser = subparsers.add_parser(
        'record-step',
        help='Append a per-step execution-log row (outcome + token attribution) to execution.toon',
        allow_abbrev=False,
    )
    add_plan_id_arg(record_step_parser)
    record_step_parser.add_argument('--step-id', required=True, help='Step identifier being recorded')
    # ⛔ Both help strings DERIVE their member list from the constant they name.
    # Hand-copying it beside the constant's own name is the closure-claim
    # staleness shape: the text tells the reader the list is the complete legal
    # set, so a member added to the constant leaves the CLI actively pointing at
    # a wrong vocabulary rather than merely an incomplete one — and a caller
    # obeying "quote flag values verbatim from the docs" is led to the stale copy.
    record_step_parser.add_argument(
        '--phase',
        required=True,
        help='Phase the step ran in (one of VALID_RECORD_PHASES: ' + '|'.join(VALID_RECORD_PHASES) + ')',
    )
    record_step_parser.add_argument(
        '--outcome',
        required=True,
        help='Execution outcome (one of VALID_RECORD_OUTCOMES: ' + '|'.join(VALID_RECORD_OUTCOMES) + ')',
    )
    # The three optional token-attribution flags default to ``None``, NOT ``0``.
    # The default is the whole discriminator: with ``default=0`` an omitted flag
    # reaches the handler byte-identical to an explicitly-passed ``0``, so no
    # amount of care in the handler can tell a measured zero from an unmeasured
    # column. Omission writes UNMEASURED_COLUMN_TOKEN; an explicit ``0`` writes a
    # measured ``0``.
    record_step_parser.add_argument(
        '--total-tokens',
        type=int,
        default=None,
        help='Total tokens attributed to the step. OMIT when nothing was measured — '
        'an omitted flag records the unmeasured token, an explicit 0 records a measured zero.',
    )
    record_step_parser.add_argument(
        '--tool-uses',
        type=int,
        default=None,
        help='Tool-use count attributed to the step. OMIT when nothing was measured — '
        'an omitted flag records the unmeasured token, an explicit 0 records a measured zero.',
    )
    record_step_parser.add_argument(
        '--duration-ms',
        type=int,
        default=None,
        help='Wall-clock duration in milliseconds. OMIT when nothing was measured — '
        'an omitted flag records the unmeasured token, an explicit 0 records a measured zero.',
    )

    refire_report_parser = subparsers.add_parser(
        'refire-report',
        help='Report per-step firing / re-fire counts derived from execution_log[]',
        allow_abbrev=False,
    )
    add_plan_id_arg(refire_report_parser)
    refire_report_parser.add_argument(
        '--phase',
        default=None,
        help='Restrict to one phase (one of VALID_RECORD_PHASES: 5-execute|6-finalize). Omit for all.',
    )

    validate_parser = subparsers.add_parser('validate', help='Validate execution.toon', allow_abbrev=False)
    add_plan_id_arg(validate_parser)
    validate_parser.add_argument('--phase-5-steps', default=None, help='Comma-separated allowed Phase 5 step IDs')
    validate_parser.add_argument('--phase-6-steps', default=None, help='Comma-separated allowed Phase 6 step IDs')

    reconcile_parser = subparsers.add_parser(
        'reconcile',
        help='Reconcile the frozen phase_6.steps against live marshal.json configuration',
        allow_abbrev=False,
    )
    add_plan_id_arg(reconcile_parser)
    reconcile_parser.add_argument(
        '--apply',
        action='store_true',
        help=(
            'Write the reconciled step list back to execution.toon. Without it the verb only reports the divergence.'
        ),
    )

    validate_loadable_parser = subparsers.add_parser(
        'validate-loadable',
        help='Verify standards-file presence for phase_6.steps entries',
        allow_abbrev=False,
    )
    add_plan_id_arg(validate_loadable_parser)
    validate_loadable_group = validate_loadable_parser.add_mutually_exclusive_group(required=True)
    validate_loadable_group.add_argument(
        '--step-id',
        default=None,
        help='Validate a single step (bare name or default:-prefixed)',
    )
    validate_loadable_group.add_argument(
        '--all',
        action='store_true',
        help='Validate every entry in manifest.phase_6.steps',
    )
    validate_loadable_group.add_argument(
        '--check-seed',
        action='store_true',
        help=(
            'Read plan.phase-6-finalize.steps directly from marshal.json and '
            'assert ascending frontmatter order (detects seed-order inversion '
            'before manifest composition)'
        ),
    )

    # step-params get / step-params set — plan-local reads/overrides of the
    # compose-time snapshot under body[phase].step_params.
    step_params_parser = subparsers.add_parser(
        'step-params',
        help="Get/set a step's snapshotted params from the plan-local manifest",
        allow_abbrev=False,
    )
    step_params_sub = step_params_parser.add_subparsers(
        dest='step_params_verb', required=True, help='step-params operation'
    )

    sp_get = step_params_sub.add_parser(
        'get', help="Get a step's snapshotted param object from the manifest", allow_abbrev=False
    )
    add_plan_id_arg(sp_get)
    sp_get.add_argument('--phase', required=True, help='Phase: 5-execute or 6-finalize')
    sp_get.add_argument('--step-id', required=True, help='Step id (e.g., default:sonar-roundtrip)')

    sp_set = step_params_sub.add_parser(
        'set', help='Write a per-plan param override into the manifest snapshot', allow_abbrev=False
    )
    add_plan_id_arg(sp_set)
    sp_set.add_argument('--phase', required=True, help='Phase: 5-execute or 6-finalize')
    sp_set.add_argument('--step-id', required=True, help='Step id (e.g., default:branch-cleanup)')
    sp_set.add_argument('--param', required=True, help='Param key (e.g., pr_merge_strategy)')
    sp_set.add_argument('--value', required=True, help='Param value (coerced bool/int/str)')

    return parser


@safe_main
def main() -> int:
    parser = _build_parser()
    args = parse_args_with_toon_errors(parser)

    handlers = {
        'compose': cmd_compose,
        'read': cmd_read,
        'record-step': cmd_record_step,
        'refire-report': cmd_refire_report,
        'reconcile': cmd_reconcile,
        'validate': cmd_validate,
        'validate-loadable': cmd_validate_loadable,
    }
    if args.command == 'step-params':
        step_params_handlers = {
            'get': cmd_step_params_get,
            'set': cmd_step_params_set,
        }
        result = step_params_handlers[args.step_params_verb](args)
    elif args.command == 'lanes':
        lanes_handlers = {
            'preview': cmd_lanes_preview,
        }
        result = lanes_handlers[args.lanes_verb](args)
    else:
        handler = handlers[args.command]
        result = handler(args)
    if result is not None:
        output_toon(result)
    return 0


if __name__ == '__main__':
    main()
