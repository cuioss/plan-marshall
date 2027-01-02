#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Step-params and loadability/validation helpers for the execution manifest.

Extracted verbatim from ``manage-execution-manifest.py``: the plan-local
step-params get/set handlers, the phase-6 standards-path / frontmatter-order
resolvers, the ascending-order and loadability checks, and the schema-level
:func:`cmd_validate`. None of these functions log or call a test-patched name
(the seed-order path that reads marshal.json — ``cmd_validate_loadable`` — stays
in the entry). The entry re-exports every name the test suite references.
"""

import argparse
from functools import lru_cache
from pathlib import Path
from typing import Any

from _manifest_core import (
    _CANONICAL_TO_ROLE,
    _CANONICAL_VERIFY_PREFIX,
    MANIFEST_VERSION,
    PROMOTED_BUILTIN_STEP_IDS,
    VALID_RECORD_PHASES,
    _role_of,
    read_manifest,
    write_manifest,
)
from _manifest_decide import _split_csv
from _step_key_canonical import canonicalize_step_key
from file_ops import output_toon_error
from input_validation import require_valid_plan_id
from marketplace_bundles import resolve_bundles_root, resolve_sibling_skill_path
from marketplace_paths import _find_plan_root_from_cwd, resolve_project_skill_path

# =============================================================================
# Plan-local step-params get/set (manifest snapshot reads + per-plan overrides)
# =============================================================================

# Maps the ``--phase`` record vocabulary (``5-execute`` / ``6-finalize``) to the
# manifest body section key. step-params reuses VALID_RECORD_PHASES so the phase
# argument is identical to record-step's.
_PHASE_TO_BODY_SECTION = {'5-execute': 'phase_5', '6-finalize': 'phase_6'}


def _coerce_param_value(raw: str) -> Any:
    """Coerce a CLI string ``--value`` to bool / int / str for a step param.

    Mirrors the lightweight coercion manage-config's ``step set`` applies so a
    per-plan manifest override stores the same typed value the global keyed map
    would. ``true``/``false`` (case-insensitive) → bool; an integer literal →
    int; everything else stays a string.
    """
    lowered = raw.lower()
    if lowered == 'true':
        return True
    if lowered == 'false':
        return False
    try:
        return int(raw)
    except ValueError:
        return raw


def cmd_step_params_get(args: argparse.Namespace) -> dict[str, Any] | None:
    """Return a step's snapshotted param object from the manifest (plan-local read).

    Reads ``body[phase_section].step_params[step_id]`` from the persisted
    manifest — a literal file read of the compose-time snapshot, never a
    marshal.json read. An absent step id (or a manifest with no ``step_params``
    section) is an explicit error.

    The lookup is PREFIX-AGNOSTIC: the snapshot is keyed by the bare step id
    (``_snapshot_step_params`` strips the ``default:`` prefix at compose time),
    so the caller's ``--step-id`` is stripped here too before the dict lookup.
    Both ``default:branch-cleanup`` and ``branch-cleanup`` therefore resolve to
    the same bare-keyed entry, mirroring ``cmd_validate``'s membership test.
    """
    plan_id = require_valid_plan_id(args)

    if args.phase not in VALID_RECORD_PHASES:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_phase',
            'message': f'Invalid phase: {args.phase!r}. Must be one of {list(VALID_RECORD_PHASES)}',
        }

    manifest = read_manifest(plan_id)
    if manifest is None:
        output_toon_error(
            'file_not_found',
            f'execution.toon not found for plan {plan_id}',
            plan_id=plan_id,
        )
        return None

    bare_step_id = canonicalize_step_key(args.step_id)
    section = manifest.get(_PHASE_TO_BODY_SECTION[args.phase], {})
    step_params = section.get('step_params', {}) if isinstance(section, dict) else {}
    if not isinstance(step_params, dict) or bare_step_id not in step_params:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'step_not_found',
            'message': f"Step '{args.step_id}' has no snapshotted params in phase {args.phase}",
        }

    return {
        'status': 'success',
        'plan_id': plan_id,
        'phase': args.phase,
        'step_id': args.step_id,
        'params': step_params[bare_step_id],
    }


def cmd_step_params_set(args: argparse.Namespace) -> dict[str, Any] | None:
    """Write a per-plan param override into the manifest's step_params snapshot.

    Writes ``body[phase_section].step_params[step_id][param] = value`` into the
    persisted manifest (value-coerced) — a plan-local override that wins over the
    marshal.json compose-time default for subsequent ``step-params get`` reads.
    Operates on the manifest only, never on marshal.json. An absent step id is an
    explicit error (the override targets a snapshotted step, not a new one).

    The lookup/write is PREFIX-AGNOSTIC: the snapshot is keyed by the bare step
    id (``_snapshot_step_params`` strips the ``default:`` prefix at compose
    time), so the caller's ``--step-id`` is stripped here too before the dict
    lookup/write. Both ``default:branch-cleanup`` and ``branch-cleanup``
    therefore resolve to the same bare-keyed entry, mirroring ``cmd_validate``.
    """
    plan_id = require_valid_plan_id(args)

    if args.phase not in VALID_RECORD_PHASES:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_phase',
            'message': f'Invalid phase: {args.phase!r}. Must be one of {list(VALID_RECORD_PHASES)}',
        }

    manifest = read_manifest(plan_id)
    if manifest is None:
        output_toon_error(
            'file_not_found',
            f'execution.toon not found for plan {plan_id}',
            plan_id=plan_id,
        )
        return None

    bare_step_id = canonicalize_step_key(args.step_id)
    section = manifest.get(_PHASE_TO_BODY_SECTION[args.phase])
    if not isinstance(section, dict):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_manifest',
            'message': f'Manifest section {_PHASE_TO_BODY_SECTION[args.phase]!r} is missing or malformed',
        }
    step_params = section.get('step_params')
    if not isinstance(step_params, dict) or bare_step_id not in step_params:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'step_not_found',
            'message': f"Step '{args.step_id}' has no snapshotted params in phase {args.phase}",
        }

    params = dict(step_params[bare_step_id])
    params[args.param] = _coerce_param_value(args.value)
    step_params[bare_step_id] = params
    section['step_params'] = step_params
    write_manifest(plan_id, manifest)

    return {
        'status': 'success',
        'plan_id': plan_id,
        'phase': args.phase,
        'step_id': args.step_id,
        'params': params,
    }


# Paths to the phase-6-finalize standards + workflow directories, resolved
# relative to this script's location in the marketplace source tree. Built-in
# step docs may live under either directory: orchestrator-style steps that the
# dispatcher reads inline live under ``standards/``; ext-point implementor
# workflows (LLM-judgement workflows dispatched as a unit via
# ``execution-context``) live under ``workflow/``. The loadability check
# searches both, ``workflow/`` first.
_PHASE_6_SKILL_DIR = resolve_sibling_skill_path(Path(__file__), 'plan-marshall', 'skills/phase-6-finalize')
_PHASE_6_WORKFLOW_DIR = _PHASE_6_SKILL_DIR / 'workflow'
_PHASE_6_STANDARDS_DIR = _PHASE_6_SKILL_DIR / 'standards'

# The promoted built-in-equivalent ``automatic-review`` step was moved out of
# ``phase-6-finalize/workflow/automatic-review.md`` into its own top-level bundle
# skill. In the composed manifest it is the boundary-normalized bare
# ``automatic-review`` id, so the loadability / order resolvers below must point
# at the bundle SKILL.md rather than the deleted phase-6 body doc.
_AUTOMATIC_REVIEW_SKILL_MD = resolve_sibling_skill_path(
    Path(__file__), 'plan-marshall', 'skills/automatic-review/SKILL.md'
)

# Anchor used to render a BUILT-IN standards path as a bundle-relative string in
# the script output. ``resolve_bundles_root`` identity-walks to the root of the
# deployed tree this script lives in, and its grandparent is the anchor the
# documented contract names for the two NESTED shapes (the marketplace checkout
# and the versioned plugin cache), so rendered source-tree paths start with
# `marketplace/bundles/…`. This anchors on
# ``Path(__file__)`` on purpose: built-in step docs live in the SAME tree as this
# script (source or plugin cache), so rendering them relative to that tree's root
# is correct. It MUST NOT be used to locate PROJECT-LOCAL skills — those live in
# the working tree, not alongside this script; see
# ``_project_local_skills_root`` below.
#
# A FLAT deployment (OpenCode/Antigravity) resolves to the directory containing
# its ``skills/`` tree, whose grandparent is not a repository root at all; the
# derivation is deliberately NOT special-cased, because the two nested shapes owe
# their value. The anchor feeds two readers and neither is fatal on a flat tree:
# ``relative_to`` below falls back to the absolute string, and the two
# ``project:``-step probes in ``manage-execution-manifest.py`` merely MISS, which
# reads as "not lane-participating" / "not security-class" — the same
# fail-closed shape ``_project_local_skills_root`` documents for an out-of-tree
# run, not a new failure mode.
_BUNDLES_ROOT = resolve_bundles_root(Path(__file__))
_REPO_ROOT = _BUNDLES_ROOT.parent.parent


def _project_local_skills_root() -> Path:
    """Resolve the working-tree root that hosts project-local ``.claude/skills``.

    ``project:`` finalize/verify steps resolve to ``.claude/skills/{name}/SKILL.md``
    in the actual repository working tree — the main checkout in phases 1-4, a
    linked worktree in phase-5+ — NOT in the marketplace-source / plugin-cache tree
    that ``Path(__file__)`` points at. When the executor runs the deployed cache
    copy, ``_REPO_ROOT`` lands at ``~/.claude/plugins`` (two parents above the cache
    bundles root), which has no ``.claude/skills``, so a ``base=_REPO_ROOT`` probe
    reports every ``project:`` step falsely unresolvable. Anchor on the uniform
    cwd-relative resolver (ADR-002) instead: it walks up to the nearest
    ``.plan/local`` ancestor (the working-tree root in every production context),
    falling back to cwd when no such ancestor exists (e.g. an isolated unit test).
    """
    root = _find_plan_root_from_cwd()
    return root if root is not None else Path.cwd()


def _is_external_step(step_id: str) -> bool:
    """Return True when ``step_id`` is a project/skill (external) step.

    External steps carry a colon (``project:foo`` or ``bundle:skill``).
    Bare names and ``default:``-prefixed names are built-in.
    """
    if step_id.startswith('default:'):
        return False
    return ':' in step_id


def _resolve_standards_path(step_id: str) -> Path:
    """Resolve the doc file path for a built-in ``step_id``.

    Strips the optional ``default:`` prefix. Searches ``workflow/`` first,
    then falls back to ``standards/``. Returns the first matching path; if
    neither exists, returns the ``workflow/`` path (so the caller's missing-
    file error message reports the preferred location).
    """
    bare = canonicalize_step_key(step_id)
    # The promoted ``automatic-review`` step lives in its bundle SKILL.md, not a
    # phase-6 body doc (which was deleted at promotion).
    if bare == 'automatic-review':
        return _AUTOMATIC_REVIEW_SKILL_MD
    workflow_path = _PHASE_6_WORKFLOW_DIR / f'{bare}.md'
    if workflow_path.is_file():
        return workflow_path
    standards_path = _PHASE_6_STANDARDS_DIR / f'{bare}.md'
    if standards_path.is_file():
        return standards_path
    return workflow_path


def _render_standards_rel_path(absolute: Path) -> str:
    """Render ``absolute`` as a repo-root-relative POSIX string.

    Falls back to the absolute string when ``absolute`` is outside the repo.
    """
    try:
        return absolute.relative_to(_REPO_ROOT).as_posix()
    except ValueError:
        return str(absolute)


def _read_frontmatter_order(path: Path) -> int | None:
    """Read the integer ``order:`` frontmatter key from a markdown file.

    A minimal frontmatter parser — scans the first ``---``-fenced block for an
    ``order:`` key and returns its value coerced to ``int``. Returns ``None``
    when the file is missing, has no
    frontmatter block, lacks an ``order:`` key, or the value is not an
    integer. PyYAML is intentionally avoided to keep the dependency surface
    narrow; the frontmatter shape is constrained by plugin-doctor and the
    test suite.
    """
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding='utf-8')
    except OSError:
        return None
    if not text.startswith('---'):
        return None
    for line in text.splitlines()[1:]:
        if line.strip() == '---':
            break
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        if ':' not in stripped:
            continue
        key, _, value = stripped.partition(':')
        if key.strip() != 'order':
            continue
        candidate = value.strip().strip('"').strip("'")
        try:
            return int(candidate)
        except ValueError:
            return None
    return None


# Order-resolution verdicts. ``_resolve_step_order`` collapses all four into the
# single ``int | None`` its existing callers consume; ``_resolve_step_order_verdict``
# keeps them apart so a caller can tell an ORDERLESS step from an UNRESOLVABLE
# one. The distinction is load-bearing: ``_sort_steps_by_frontmatter_order`` pins
# every ``None``-resolving entry at its original index, so a step that SHOULD
# carry an order but whose source could not be read is pinned exactly like a step
# that legitimately has none — and the ascending-order walk then SKIPS it, so the
# resulting inversion is reported by nobody. Only ``NOT_APPLICABLE`` is a
# legitimate pin.
_ORDER_RESOLVED = 'resolved'
#: Source file resolved, but it declares no readable integer ``order:`` key.
_ORDER_NOT_DECLARED = 'not_declared'
#: A built-in / ``project:`` step whose source file does not exist.
_ORDER_SOURCE_UNRESOLVABLE = 'source_unresolvable'
#: A ``bundle:skill`` external step — orderless BY DESIGN (no project-local source).
_ORDER_NOT_APPLICABLE = 'not_applicable'


def _resolve_step_order_verdict(step_id: str) -> tuple[int | None, str]:
    """Resolve a step's frontmatter ``order`` and say WHY when it is absent.

    Resolution is broader than loadability: it covers ``project:`` steps too,
    because real ordering inversions can occur among project-local steps.

    - Built-in steps (bare or ``default:``-prefixed): resolve the standards /
      workflow doc via ``_resolve_standards_path``.
    - ``project:``-prefixed steps: resolve the project-local-skill
      ``{bare-name}/SKILL.md`` via the target's layout roots (relative to the
      working-tree root, ``_project_local_skills_root``).
    - Other external steps (``bundle:skill``): no project-local source file
      exists by design → :data:`_ORDER_NOT_APPLICABLE`.

    Returns ``(order, verdict)``. ``order`` is the integer on
    :data:`_ORDER_RESOLVED` and ``None`` on every other verdict. A source file
    that exists but yields no integer ``order:`` (absent key, no frontmatter, a
    non-integer value, or an unreadable file) is :data:`_ORDER_NOT_DECLARED`; a
    source file that does not exist at all is
    :data:`_ORDER_SOURCE_UNRESOLVABLE`.
    """
    if step_id.startswith('project:'):
        bare = step_id[len('project:') :]
        path = resolve_project_skill_path(f'{bare}/SKILL.md', base=_project_local_skills_root())
    elif _is_external_step(step_id):
        return None, _ORDER_NOT_APPLICABLE
    else:
        path = _resolve_standards_path(step_id)

    if not path.is_file():
        return None, _ORDER_SOURCE_UNRESOLVABLE
    order = _read_frontmatter_order(path)
    if order is None:
        return None, _ORDER_NOT_DECLARED
    return order, _ORDER_RESOLVED


def _resolve_step_order(step_id: str) -> int | None:
    """Resolve a step's frontmatter ``order`` integer from its source file.

    The order-only projection of :func:`_resolve_step_order_verdict`: returns the
    integer when it resolves and ``None`` for every non-resolving verdict. Steps
    that resolve to ``None`` are pinned at their original index by
    :func:`_sort_steps_by_frontmatter_order` and skipped by
    :func:`_check_ascending_order`. Callers that must distinguish an ORDERLESS
    step from an UNRESOLVABLE one — notably
    :func:`check_emitted_steps_ascending_order`, which fails the compose rather
    than tolerating a pin it cannot verify — call the verdict form directly.
    """
    return _resolve_step_order_verdict(step_id)[0]


def _sort_steps_by_frontmatter_order(steps: list[Any]) -> list[Any]:
    """Reorder ``steps`` into ascending frontmatter ``order`` at compose time.

    Every entry whose ``_resolve_step_order`` is not ``None`` is sorted into
    ascending resolved-order position; Python's stable sort preserves the
    relative order of entries sharing an equal ``order`` value (they were
    gathered in list-position order). Entries whose order resolves to ``None``
    — non-string entries and external ``bundle:skill`` steps with no resolvable
    source file — keep their exact original index, acting as fixed pins that the
    sortable entries flow around.

    This is the compose-time companion to :func:`_check_ascending_order`: the
    composer sorts so the barrier invariant holds, the validator asserts the
    sort held. Returns a new list; the input is not mutated.
    """
    sortable: list[tuple[int, Any]] = []
    pinned_positions: set[int] = set()
    for index, entry in enumerate(steps):
        order = _resolve_step_order(entry) if isinstance(entry, str) else None
        if order is None:
            pinned_positions.add(index)
        else:
            sortable.append((order, entry))
    # Stable sort by resolved order alone — equal orders keep their original
    # relative sequence because ``sortable`` was built in list-position order.
    sortable.sort(key=lambda pair: pair[0])
    sortable_iter = iter(sortable)
    result: list[Any] = []
    for index, entry in enumerate(steps):
        if index in pinned_positions:
            result.append(entry)
        else:
            result.append(next(sortable_iter)[1])
    return result


def _check_ascending_order(steps: list[Any]) -> str | None:
    """Assert ``steps`` resolve to non-decreasing frontmatter ``order`` values.

    Walks the step list in position order, resolving each step's ``order``
    via ``_resolve_step_order``. Steps whose ``order`` resolves to ``None``
    are skipped (they do not participate in the ascending assertion). An
    inversion is a step whose resolved ``order`` is strictly less than the
    maximum resolved ``order`` seen so far at an earlier list position.

    Returns an actionable diagnostic naming the inverted pair on the first
    inversion, or ``None`` when the resolvable subsequence is non-decreasing.
    The message phrasing matches the request: it names the later-positioned
    step (with the smaller order) and the earlier-positioned step (with the
    larger order) that it appears before.
    """
    max_order: int | None = None
    max_step: str | None = None
    for entry in steps:
        if not isinstance(entry, str):
            continue
        order = _resolve_step_order(entry)
        if order is None:
            continue
        if max_order is not None and order < max_order:
            return (
                f'step `{entry}` (order={order}) appears after '
                f'step `{max_step}` (order={max_order}) — phase_6.steps must be '
                f'in ascending frontmatter `order`'
            )
        if max_order is None or order > max_order:
            max_order = order
            max_step = entry
    return None


def _check_step_loadable(step_id: str) -> dict[str, Any]:
    """Single-step loadability check.

    Returns a dict with ``step_id``, ``standards_path``, ``loadable`` and an
    optional ``message`` (canonical actionable phrasing on failure).
    External steps are short-circuited to ``loadable: true`` with an empty
    standards_path because their loadability is owned by the host plugin
    cache, not the marketplace standards tree.
    """
    if _is_external_step(step_id):
        return {
            'step_id': step_id,
            'standards_path': '',
            'loadable': True,
        }
    bare = canonicalize_step_key(step_id)
    absolute_path = _resolve_standards_path(step_id)
    rel_path = _render_standards_rel_path(absolute_path)
    if absolute_path.is_file():
        return {
            'step_id': bare,
            'standards_path': rel_path,
            'loadable': True,
        }
    # Origin-neutral: this reason states WHY the step does not resolve, not WHERE
    # the step id came from — this function is handed a bare id and cannot tell a
    # marshal.json-authored one from a routed / composer-injected one. Provenance is
    # added on the compose path only, by ``check_emitted_steps_resolvable``, which
    # holds the marshal.json key map. Every other call path returns this message
    # verbatim, so those aborts name no origin — currently the ``validate-loadable``
    # handler that phase-6-finalize Step 1.5 aborts on, and ``cmd_reconcile``, which
    # surfaces it as ``error: unreconcilable_step``. The remediation hint below stays
    # — it is advice about the likely repair, not a claim about the origin.
    message = (
        f'step `{bare}` is missing standards file '
        f'`{rel_path}` — the plan likely deleted the file without sweeping `marshal.json`'
    )
    return {
        'step_id': bare,
        'standards_path': rel_path,
        'loadable': False,
        'message': message,
    }


# =============================================================================
# Compose-time step-resolution gate
# =============================================================================
#
# ``_check_step_loadable`` short-circuits every external (``project:`` /
# ``bundle:skill``) step to ``loadable: true`` — it only asserts built-in
# standards-file presence. That leaves a hole: a phase-5/6 step id that names a
# never-existed ``bundle:skill`` (or a renamed ``project:`` skill) composes
# silently and only fails much later at dispatch time. ``_check_step_resolvable``
# closes that hole by RESOLVING external steps against the same discovery
# registries the finalize/verify seed and discovery surfaces use, so the composer
# can fail loud at compose time.
#
# TWO verbs run it, and they must: ``cmd_compose`` over the FINAL emitted phase
# lists, and ``cmd_reconcile`` over the FROZEN ``phase_6.steps`` it re-partitions
# much later. Reconcile is the second consumer because it re-asks the same
# question compose asked — "does this step id resolve to something?" — against a
# tree the plan has since changed. Answering it there with the loadability check
# instead made reconcile's external half vacuous: every ``project:`` /
# ``bundle:skill`` step reported loadable and was retained, so a step whose
# implementor the plan had just renamed survived reconciliation untouched. One
# definition, both verbs.


def _phase_step_ext_point(phase: str) -> str:
    """Map a manifest phase key to its step ext-point value.

    ``phase_6`` → the finalize-step ext-point; anything else (``phase_5``) → the
    build-verify-step ext-point. Lazy-imported from ``_config_defaults`` to keep
    the module-import surface narrow and avoid an import cycle.
    """
    from _config_defaults import BUILD_VERIFY_STEP_EXT_POINT, FINALIZE_STEP_EXT_POINT

    return FINALIZE_STEP_EXT_POINT if phase == 'phase_6' else BUILD_VERIFY_STEP_EXT_POINT


def _discovered_implementor_names(phase: str) -> set[str]:
    """Return the discovered implementor step-id set for ``phase``'s step ext-point.

    Enumerates every implementor of the phase's step ext-point via the reusable
    ``extension_discovery.find_implementors`` query — the SOLE discovery path the
    finalize/verify seed and discovery surfaces already use — and returns each
    record's ``name`` in BOTH its declared and boundary-normalized
    (``canonicalize_step_key``) forms, so a promoted ``{bundle}:{skill}`` id and
    its bare alias both match. The :data:`PROMOTED_BUILTIN_STEP_IDS` map is folded
    in defensively (both key and value forms) so a promoted-step id resolves
    regardless of which form the emitted list carries.
    """
    from extension_discovery import find_implementors

    names: set[str] = set()
    for rec in find_implementors(_phase_step_ext_point(phase)):
        name = rec.get('name', '')
        if not name:
            continue
        names.add(name)
        names.add(canonicalize_step_key(name))
    for full, bare in PROMOTED_BUILTIN_STEP_IDS.items():
        names.add(full)
        names.add(bare)
    return names


@lru_cache(maxsize=1)
def _domain_appended_canonicals() -> set[str]:
    """Return the canonical command names domain hooks append to verification_steps.

    A *domain-appended* canonical is one that ``skill-domains configure`` seeds
    into ``phase-5-execute.verification_steps`` for a project whose configured
    domains contribute it via a domain hook — NOT one declared by an
    ``ext-point-build-verify-step`` implementor's ``canonicals`` list. Currently
    the only such hook is ``provides_arch_gate()``: any active domain whose
    extension returns a non-None arch-gate descriptor contributes the ``arch-gate``
    canonical. The set generalizes to future domain-owned-verb canonicals — this
    helper is the single place the composer learns which canonicals are legitimate
    *because a domain provides them*, as opposed to unknown/typo'd canonicals.

    Discovery is best-effort and fail-soft: any import or extension error yields
    the empty set (the common case — a project whose domains contribute no verb
    canonical, and the default in unit tests that do not stub a domain hook), so a
    discovery failure never turns a legitimate canonical into a hard compose
    error nor vice versa.
    """
    canonicals: set[str] = set()
    try:
        from extension_discovery import discover_all_extensions
    except Exception:
        return canonicals
    try:
        extensions = discover_all_extensions()
    except Exception:
        return canonicals
    for ext in extensions:
        module = ext.get('module') if isinstance(ext, dict) else None
        if module is None:
            continue
        hook = getattr(module, 'provides_arch_gate', None)
        if not callable(hook):
            continue
        try:
            if hook() is not None:
                # The provides_arch_gate hook's canonical command IS ``arch-gate``
                # (the command name that resolves via ``architecture resolve
                # --command arch-gate`` and backs ``default:verify:arch-gate``).
                canonicals.add('arch-gate')
        except Exception:
            continue
    return canonicals


def _verify_canonicals_universe() -> set[str]:
    """Return the canonical command names a ``verify:{canonical}`` step may name.

    The union of three sources:

    - the composer's authoritative ``_CANONICAL_TO_ROLE`` keys (the canonical→role
      table the composer already recognizes — ``quality-gate`` / ``verify`` /
      ``module-tests`` / ``coverage`` / ``compile`` / ``test-compile`` /
      ``integration-tests`` / ``e2e``);
    - every ``ext-point-build-verify-step`` implementor's declared ``canonicals``
      list (the built-in ``canonical_verify.md`` declares ``quality-gate`` /
      ``module-tests`` / ``coverage``);
    - the domain-appended canonicals (:func:`_domain_appended_canonicals` —
      ``arch-gate`` when an active domain declares a ``provides_arch_gate()`` tool).
      A domain-appended canonical is a LEGITIMATE verify canonical (a domain seeds
      it deliberately), so it belongs in the universe — its per-footprint
      runnability is a separate question the composer's domain-seeded resolvability
      filter answers, NOT a reason to reject it as an unknown canonical.

    A ``verify:{canonical}`` step resolves iff its trailing canonical segment is in
    this union. Seeding the universe from ``_CANONICAL_TO_ROLE`` keeps the gate
    robust even when discovery returns nothing (an exotic test/consumer layout
    without the phase-5 standards docs).
    """
    from _config_defaults import BUILD_VERIFY_STEP_EXT_POINT
    from extension_discovery import find_implementors

    universe: set[str] = set(_CANONICAL_TO_ROLE.keys())
    for rec in find_implementors(BUILD_VERIFY_STEP_EXT_POINT):
        # `canonicals` comes from a third-party extension record loaded at runtime.
        # `.get(..., [])` only falls back to `[]` when the key is ABSENT; an
        # explicit `None` (or any non-list) would raise a TypeError on iteration.
        # Guard the type before iterating, per this project's convention of keeping
        # defensive type guards when processing third-party extension data.
        canonicals = rec.get('canonicals')
        if isinstance(canonicals, list):
            for canonical in canonicals:
                if isinstance(canonical, str) and canonical:
                    universe.add(canonical)
    universe |= _domain_appended_canonicals()
    return universe


def _check_step_resolvable(step_id: str, phase: str) -> dict[str, Any]:
    """Single-step resolvability check for a composed phase-5/6 step id.

    Extends :func:`_check_step_loadable` by RESOLVING external steps rather than
    short-circuiting them to ``loadable: true``. Resolution is keyed on the step
    id shape and the ``phase`` (``phase_5`` / ``phase_6``):

    - **project:** step (either phase): resolves iff its project-local
      ``{bare}/SKILL.md`` exists under the working-tree root
      (``_project_local_skills_root``).
    - **phase_5 canonical-verify** step (bare ``{canonical}`` or
      ``verify:{canonical}``): resolves iff ``{canonical}`` is in the verify
      canonicals universe (:func:`_verify_canonicals_universe`).
    - **phase_5 external bundle:skill** verify step: resolves iff its (normalized)
      id is a discovered ``ext-point-build-verify-step`` implementor name.
    - **phase_6 external bundle:skill** step: resolves iff its (normalized) id is a
      discovered ``ext-point-finalize-step`` implementor name.
    - **phase_6 built-in** step (bare / ``default:``): keeps the existing
      standards/workflow file check (:func:`_check_step_loadable`).

    Returns a dict with ``step_id``, ``resolvable`` and — on failure — an
    actionable ``message``.
    """
    bare = canonicalize_step_key(step_id)

    # project: external step (either phase) — resolves via its project-local
    # SKILL.md. Checked first so a project verify step never falls into the
    # canonical-verify branch.
    if step_id.startswith('project:'):
        project_bare = step_id[len('project:') :]
        skill_path = resolve_project_skill_path(f'{project_bare}/SKILL.md', base=_project_local_skills_root())
        if skill_path.is_file():
            return {'step_id': step_id, 'resolvable': True}
        message = (
            f'step `{step_id}` resolves to no project-local '
            f'skill `{project_bare}/SKILL.md` — the plan likely renamed or removed the '
            f'skill without sweeping `marshal.json`'
        )
        return {'step_id': step_id, 'resolvable': False, 'message': message}

    if phase == 'phase_5':
        # An external bundle:skill verify step (a colon-bearing id that is NOT the
        # canonical-verify ``verify:{canonical}`` shape) resolves via the
        # build-verify-step discovery registry.
        if _is_external_step(step_id) and not bare.startswith(_CANONICAL_VERIFY_PREFIX):
            names = _discovered_implementor_names('phase_5')
            if step_id in names or bare in names:
                return {'step_id': step_id, 'resolvable': True}
            message = (
                f'step `{step_id}` is not a discovered '
                f'ext-point-build-verify-step implementor — the id resolves to no '
                f'built-in verify step, project-local skill, or bundle discovery-registry entry'
            )
            return {'step_id': step_id, 'resolvable': False, 'message': message}
        # Canonical-verify built-in step: accept both the bare ``{canonical}`` and
        # the ``verify:{canonical}`` forms.
        canonical = bare[len(_CANONICAL_VERIFY_PREFIX) :] if bare.startswith(_CANONICAL_VERIFY_PREFIX) else bare
        if canonical in _verify_canonicals_universe():
            return {'step_id': bare, 'resolvable': True}
        message = (
            f'step `{step_id}` names an unknown canonical `{canonical}` — no '
            f'ext-point-build-verify-step implementor (nor the composer canonical→role '
            f'table) declares it'
        )
        return {'step_id': bare, 'resolvable': False, 'message': message}

    # phase_6 external bundle:skill step — resolves via the finalize-step registry.
    if _is_external_step(step_id):
        names = _discovered_implementor_names('phase_6')
        if step_id in names or bare in names:
            return {'step_id': step_id, 'resolvable': True}
        message = (
            f'step `{step_id}` is not a discovered '
            f'ext-point-finalize-step implementor — the id resolves to no built-in '
            f'finalize step, project-local skill, or bundle discovery-registry entry'
        )
        return {'step_id': step_id, 'resolvable': False, 'message': message}

    # phase_6 built-in (bare / default:) — keep the existing standards/workflow
    # file check.
    loadable = _check_step_loadable(step_id)
    if loadable.get('loadable'):
        return {'step_id': bare, 'resolvable': True}
    return {
        'step_id': bare,
        'resolvable': False,
        'message': loadable.get('message', f'step `{bare}` is not resolvable'),
    }


def _build_step_marshal_key_map(marshal_map: dict[str, Any] | None) -> dict[str, str]:
    """Map each boundary-normalized step id to its ORIGINAL marshal.json key.

    ``marshal_map`` is the keyed step map read from marshal.json — its keys carry
    the author's original prefixes (``default:foo`` / ``project:foo`` /
    ``bundle:skill``). The composed manifest carries boundary-normalized ids, so a
    resolution failure on a normalized id is reported by the marshal.json key the
    author actually wrote.

    Two degradations, and the caller reads them differently. A step id MISSING from
    a map that WAS supplied is not authored in marshal.json at all — it was routed
    in by the execution_tier COMMAND routing pass (phase_5) or injected by the
    composer (phase_6) — and the caller names that origin. Returns ``{}`` when the
    map itself is absent (the CSV-fallback compose path), where no origin can be
    determined for any step and the caller degrades to reporting the emitted id.
    The empty map produced by the two cases is the same; what the caller may
    conclude from it is not, which is why it branches on ``marshal_map`` rather
    than on this result.
    """
    if not isinstance(marshal_map, dict):
        return {}
    result: dict[str, str] = {}
    for key in marshal_map:
        result.setdefault(canonicalize_step_key(key), key)
        result.setdefault(key, key)
    return result


def check_emitted_steps_resolvable(
    phase_5_steps: list[Any],
    phase_6_steps: list[Any],
    marshal_phase_5_map: dict[str, Any] | None,
    marshal_phase_6_map: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Resolve every FINAL emitted phase-5/6 step id; return the first failure or None.

    Iterates the FINAL emitted ``phase_5.verification_steps`` then
    ``phase_6.steps``, resolving each via :func:`_check_step_resolvable`. Returns
    ``None`` when every step resolves. On the first unresolvable step returns a
    dict carrying ``phase`` (``phase_5`` / ``phase_6``), the emitted ``step_id``,
    the original ``marshal_key``, and an actionable ``message``.

    **The message names the step's PROVENANCE**, because a step id in the emitted
    list has two possible origins and they send a reader to different files:

    - **marshal.json-authored** — the id appears in the phase's marshal.json step
      map (``key_map``). The message names the author's original key and points at
      marshal.json.
    - **routed / derived** — the id is in the emitted list but NOT in the map, so
      it was appended by the execution_tier COMMAND routing pass
      (``_route_task_verification_commands``) from a task's ``verification.commands``
      entry, i.e. a command ``architecture derive-verification`` emitted. The
      message says so and points at the emitting build verb — without this the
      failure reads as a marshal.json defect and the reader hunts a key that does
      not exist (the diagnosability gap that let one defect be filed five times).

    The CSV-fallback compose path (no marshal step map) cannot distinguish the two,
    so it reports the emitted id itself.
    """
    for phase, steps, marshal_map in (
        ('phase_5', phase_5_steps, marshal_phase_5_map),
        ('phase_6', phase_6_steps, marshal_phase_6_map),
    ):
        key_map = _build_step_marshal_key_map(marshal_map)
        for step in steps:
            if not isinstance(step, str):
                continue
            verdict = _check_step_resolvable(step, phase)
            if not verdict.get('resolvable'):
                base_reason = verdict.get('message', 'no resolvable source')
                origin_key = key_map.get(step)
                if origin_key is not None:
                    # marshal.json-authored step — name the author's original key.
                    return {
                        'phase': phase,
                        'step_id': step,
                        'marshal_key': origin_key,
                        'message': (f'{phase} step `{origin_key}` in marshal.json is unresolvable: {base_reason}'),
                    }
                if marshal_map is not None:
                    # A step present in the emitted list but absent from the
                    # marshal.json step map was not authored there. Only phase_5
                    # has a routing path that injects such a step: the
                    # execution_tier COMMAND routing pass appends it from a derived
                    # `verification.commands` entry (a command
                    # ``architecture derive-verification`` emitted), so name that
                    # origin and the emitting tool. phase_6 has no such path
                    # (finalize steps are authored or composer-injected built-ins),
                    # so it gets a neutral not-in-marshal.json note rather than a
                    # false derive-verification attribution.
                    if phase == 'phase_5':
                        origin_note = (
                            'This step was appended by execution_tier COMMAND routing '
                            'from a derived `verification.commands` entry (architecture '
                            'derive-verification) — it is NOT authored in marshal.json'
                        )
                    else:
                        origin_note = 'This step is not authored in marshal.json (composer-injected)'
                    return {
                        'phase': phase,
                        'step_id': step,
                        'marshal_key': step,
                        'message': f'{phase} step `{step}` is unresolvable: {base_reason}. {origin_note}',
                    }
                # CSV-fallback compose path: no marshal step map was read for this
                # phase, so the emitted id is the best identifier available AND the
                # authored-vs-routed question is unanswerable here — this branch
                # holds no key map to answer it from. It says exactly that rather
                # than naming marshal.json, which would send the reader hunting a
                # key in a section that may not exist. Stating the indeterminacy is
                # what keeps it from reading as "origin checked, nothing found".
                return {
                    'phase': phase,
                    'step_id': step,
                    'marshal_key': step,
                    'message': (
                        f'{phase} step `{step}` is unresolvable: {base_reason}. No step map '
                        "was read for this phase, so the step's origin (authored vs routed) "
                        'could not be determined'
                    ),
                }
    return None


def check_emitted_steps_canonical(
    phase_5_steps: list[Any],
    phase_6_steps: list[Any],
) -> dict[str, Any] | None:
    """Assert every FINAL emitted step id is in canonical form; return the first offender.

    Structural compose-time guard (sibling of :func:`check_emitted_steps_resolvable`
    and the ascending-order / frontmatter-order guards): an emitted phase-5/6 step
    id is canonical iff ``canonicalize_step_key(step_id) == step_id`` — i.e. it
    carries no leading ``default:`` prefix and no promoted-alias
    (:data:`PROMOTED_BUILTIN_STEP_IDS`) bundle spelling. Every id in the composed
    manifest is boundary-normalized at intake, so a non-canonical emitted id is a
    structural defect (a newly-introduced mis-keyed prefixed step that slipped past
    the intake normalization), which this gate catches loud rather than tolerating.

    Iterates ``phase_5.verification_steps`` then ``phase_6.steps`` in order and
    returns ``None`` when every step is canonical. On the first non-canonical step
    returns a dict carrying ``phase`` (``phase_5`` / ``phase_6``), the offending
    ``step_id``, its ``canonical`` form, and an actionable ``message``.
    """
    for phase, steps in (('phase_5', phase_5_steps), ('phase_6', phase_6_steps)):
        for step in steps:
            if not isinstance(step, str):
                continue
            canonical = canonicalize_step_key(step)
            if canonical != step:
                return {
                    'phase': phase,
                    'step_id': step,
                    'canonical': canonical,
                    'message': (
                        f'{phase} emitted step id `{step}` is not in canonical form '
                        f'(canonicalizes to `{canonical}`) — the id carries a '
                        '`default:` prefix or a promoted-alias bundle spelling that '
                        'the compose boundary normalization should have stripped'
                    ),
                }
    return None


def check_emitted_steps_ascending_order(phase_6_steps: list[Any]) -> dict[str, Any] | None:
    """Assert the FINAL composed ``phase_6.steps`` is in ascending frontmatter order.

    Post-compose ASSERTION and sibling of :func:`check_emitted_steps_canonical`
    (pure, no logging, returns the first offender or ``None``). It runs over the
    list that will actually be persisted, immediately after
    :func:`_sort_steps_by_frontmatter_order` — the composer sorts so the barrier
    invariant holds, this asserts the sort held.

    Two offence kinds, both fail-closed per ADR-009 / ADR-010:

    - ``order_inversion`` — a step whose resolved ``order`` is strictly less than
      the maximum resolved ``order`` seen at an earlier list position. A
      source-mutating step landing after the merge gate is the harm this catches.
    - ``unresolvable_order`` — a built-in or ``project:`` step whose ``order``
      does not resolve (:data:`_ORDER_NOT_DECLARED` /
      :data:`_ORDER_SOURCE_UNRESOLVABLE`). This arm is why the assertion is not a
      re-run of :func:`_check_ascending_order`, which SKIPS such a step: the sort
      pins an unresolvable entry at its original index, so skipping it in the walk
      is precisely how an inversion passes green. An entry the gate cannot verify
      is an offence, not a pass.

    A ``bundle:skill`` external step (:data:`_ORDER_NOT_APPLICABLE`) has no
    project-local source by design; it is orderless legitimately, so it is pinned
    by the sort and skipped here without complaint. Non-string entries are left to
    the schema checks.

    Args:
        phase_6_steps: FINAL composed ``phase_6.steps``.

    Returns:
        ``None`` when the list is verifiably ascending, else a dict carrying
        ``step_id``, ``reason`` (``order_inversion`` / ``unresolvable_order``) and
        an actionable ``message``. The inversion message names BOTH steps of the
        inverted pair.
    """
    max_order: int | None = None
    max_step: str | None = None
    for entry in phase_6_steps:
        if not isinstance(entry, str):
            continue
        order, verdict = _resolve_step_order_verdict(entry)
        if verdict == _ORDER_NOT_APPLICABLE:
            continue
        if order is None:
            detail = (
                'its source file could not be resolved'
                if verdict == _ORDER_SOURCE_UNRESOLVABLE
                else 'its source file declares no integer `order:` key'
            )
            return {
                'step_id': entry,
                'reason': 'unresolvable_order',
                'message': (
                    f'phase_6 step `{entry}` has no resolvable frontmatter `order` — '
                    f'{detail}. The compose-time sort pins such a step at its original '
                    'list position instead of ordering it, and the ascending walk cannot '
                    'verify that position, so the step could silently land after a '
                    'later-ordered step (a source-mutating step after the merge gate). '
                    'Declare an integer `order:` in the step source, or remove the step '
                    'from `marshal.json`'
                ),
            }
        if max_order is not None and order < max_order:
            return {
                'step_id': entry,
                'reason': 'order_inversion',
                'message': (
                    f'phase_6 step `{entry}` (order={order}) appears after step '
                    f'`{max_step}` (order={max_order}) — the composed phase_6.steps '
                    'must be in ascending frontmatter `order`'
                ),
            }
        if max_order is None or order > max_order:
            max_order = order
            max_step = entry
    return None


# Matrix roles whose steps actually run a build and therefore stamp a
# ``kind=build`` change-ledger entry. ``quality-gate`` is deliberately EXCLUDED:
# structural lint runs no build and stamps no ledger entry, so composing it
# alongside a ``not_necessary`` verdict is not a contradiction. Composing any of
# the roles below IS: the verdict says nothing here can be built, while the step
# demands build evidence that can never exist.
_BUILD_EVIDENCE_ROLES = frozenset({'module-tests', 'coverage', 'integration', 'e2e', 'compile', 'test-compile'})

# Phase-6 steps that gate on ``kind=build`` evidence. ``pre-push-quality-gate``
# is the one such gate today; it is already dropped by its own pre-filter on a
# ``not_necessary`` verdict, so its presence here after the fact means the
# pre-filter and this assertion disagree — exactly the drift worth failing on.
_BUILD_EVIDENCE_PHASE_6_STEPS = frozenset({'pre-push-quality-gate'})


def check_build_verdict_consistent(
    phase_5_steps: list[Any],
    phase_6_steps: list[Any],
    footprint: list[Any],
    verdict: dict[str, Any] | None,
    routed_steps: set[str] | frozenset[str] = frozenset(),
) -> dict[str, Any] | None:
    """Assert the composed manifest does not contradict the build/no-build verdict.

    Post-matrix ASSERTION, not a pre-filter: it narrows nothing and selects
    nothing — it rejects a manifest that is internally inconsistent. Sibling of
    :func:`check_emitted_steps_canonical` in shape (pure function, no logging,
    returns the first offender or ``None``).

    The contradiction it rejects: the sole build/no-build authority has ruled a
    build ``not_necessary`` for this footprint, yet the composed manifest still
    carries a step that can only pass by producing build evidence. Such a step
    cannot succeed — nothing it could build exists — so it is a guaranteed
    false-red, and its presence means some consumer decided build necessity from
    a signal other than the authority.

    **Non-empty-footprint precondition (load-bearing — the empty-footprint
    trap).** At early compose no footprint is observable at all: ``phase-4-plan``
    composes before ``phase-5-execute`` Step 2.5 materializes the worktree, so
    nothing has been changed yet and the resolver reports the footprint
    UNRESOLVABLE. The caller passes that state through as an empty list. Without
    the explicit guard clause below, an assertion fed a verdict derived from a
    footprint it cannot observe would fire on essentially every plan at its first
    compose — a gate that is not merely vacuous but inverted into a permanent
    false alarm. The guard restricts the assertion to composes that can actually
    observe a real footprint; an empty footprint yields ``None`` (no finding)
    unconditionally.

    **Only ``not_necessary`` substantiates a contradiction.** Precondition 2 below
    requires the verdict's ``decision`` to be exactly ``not_necessary`` — the
    positive "nothing here can be built" claim. An ``unknown`` verdict (what an
    unresolvable footprint now produces) asserts nothing: it reports that the
    authority could not substantiate an answer, so it can never evidence a
    contradiction. The two preconditions are independent and both fail open.

    Args:
        phase_5_steps: FINAL composed ``phase_5.verification_steps``.
        phase_6_steps: FINAL composed ``phase_6.steps``.
        footprint: the live plan footprint the verdict was computed over. An
            empty list disables the assertion (see the precondition above).
        verdict: the command-free ``should_execute_build`` result, or ``None``
            when no verdict could be obtained (also disables the assertion —
            an unobtainable verdict is not evidence of a contradiction).
        routed_steps: step IDs appended by the ``execution_tier`` routing pass
            from a task's declared command. A routed step is declared by its
            task, not inferred from the footprint, so it is exempt from the
            contradiction assertion even under a ``not_necessary`` verdict.

    Returns:
        ``None`` when consistent, otherwise a dict carrying ``phase``,
        ``step_id``, the verdict ``reason``, and an actionable ``message``.
    """
    # Precondition 1 — the empty-footprint trap. See the docstring: at early
    # compose no footprint is observable at all (the resolver reports it
    # unresolvable and the caller passes that through as an empty list), so an
    # unguarded assertion would fire on every plan's first compose.
    if not footprint:
        return None

    # Precondition 2 — only the POSITIVE ``not_necessary`` answer substantiates a
    # contradiction. An absent or malformed verdict asserts nothing, and neither
    # does ``unknown`` (what an unresolvable footprint produces): it reports that
    # the authority could not substantiate an answer, not that a build is
    # unnecessary. Both preconditions are independent and both fail open.
    if not isinstance(verdict, dict) or verdict.get('decision') != 'not_necessary':
        return None

    reason = verdict.get('reason', '')
    role_cache: dict[str, str | None] = {}
    routed = {canonicalize_step_key(step) for step in routed_steps if isinstance(step, str)}

    for step in phase_5_steps:
        if not isinstance(step, str):
            continue
        if canonicalize_step_key(step) in routed:
            continue
        if _role_of(step, role_cache) in _BUILD_EVIDENCE_ROLES:
            return {
                'phase': 'phase_5',
                'step_id': step,
                'reason': reason,
                'message': (
                    f'phase_5 composes build step `{step}` while build-decision ruled a '
                    f'build not_necessary for this footprint ({reason}). The step can only '
                    'pass by producing build evidence the verdict says cannot exist, so it '
                    'is a guaranteed false-red — build necessity was decided from a signal '
                    'other than the build-decision authority'
                ),
            }

    for step in phase_6_steps:
        if not isinstance(step, str):
            continue
        if canonicalize_step_key(step) in _BUILD_EVIDENCE_PHASE_6_STEPS:
            return {
                'phase': 'phase_6',
                'step_id': step,
                'reason': reason,
                'message': (
                    f'phase_6 composes build-evidence gate `{step}` while build-decision '
                    f'ruled a build not_necessary for this footprint ({reason}). The gate '
                    'demands a kind=build ledger entry that can never be stamped — its own '
                    'pre-filter should already have dropped it, so this is pre-filter drift'
                ),
            }

    return None


def cmd_validate(args: argparse.Namespace) -> dict[str, Any] | None:
    """Validate manifest schema and (optionally) step IDs against candidate sets."""
    plan_id = require_valid_plan_id(args)

    manifest = read_manifest(plan_id)
    if manifest is None:
        output_toon_error(
            'file_not_found',
            f'execution.toon not found for plan {plan_id}',
            plan_id=plan_id,
        )
        return None

    errors: list[str] = []

    # Schema checks.
    if manifest.get('manifest_version') != MANIFEST_VERSION:
        errors.append(
            f'manifest_version mismatch: expected {MANIFEST_VERSION}, got {manifest.get("manifest_version")!r}'
        )
    if manifest.get('plan_id') != plan_id:
        errors.append(f'plan_id mismatch: expected {plan_id!r}, got {manifest.get("plan_id")!r}')

    phase_5 = manifest.get('phase_5')
    phase_6 = manifest.get('phase_6')
    if not isinstance(phase_5, dict):
        errors.append('phase_5 section missing or not a mapping')
        phase_5 = {}
    if not isinstance(phase_6, dict):
        errors.append('phase_6 section missing or not a mapping')
        phase_6 = {}

    if 'early_terminate' not in phase_5 or not isinstance(phase_5.get('early_terminate'), bool):
        errors.append('phase_5.early_terminate missing or not a bool')
    p5_steps = phase_5.get('verification_steps', [])
    if not isinstance(p5_steps, list):
        errors.append('phase_5.verification_steps must be a list')
        p5_steps = []
    p6_steps = phase_6.get('steps', [])
    if not isinstance(p6_steps, list):
        errors.append('phase_6.steps must be a list')
        p6_steps = []

    # Step-ID checks (only when caller passes candidate sets).
    #
    # The comparison is PREFIX-AGNOSTIC: the composer normalizes manifest step
    # IDs to bare names at the compose boundary (``canonicalize_step_key``),
    # while the caller's ``--phase-{5,6}-steps`` CSV may still carry the
    # optional ``default:`` prefix (e.g. ``default:verify:module-tests``). Stripping
    # the prefix from BOTH the allowed set and the manifest step IDs before the
    # set-membership test lets a bare manifest ID validate against a
    # ``default:``-prefixed allowed-list (and vice versa). ``project:`` /
    # ``bundle:skill`` prefixes are preserved verbatim by
    # ``canonicalize_step_key`` so external steps still compare exactly.
    p5_unknown: list[str] = []
    p6_unknown: list[str] = []
    if args.phase_5_steps is not None:
        allowed_5 = {canonicalize_step_key(s) for s in _split_csv(args.phase_5_steps, ())}
        p5_unknown = [s for s in p5_steps if not isinstance(s, str) or canonicalize_step_key(s) not in allowed_5]
        if p5_unknown:
            errors.append(f'phase_5.verification_steps contains unknown IDs: {p5_unknown}')
    if args.phase_6_steps is not None:
        allowed_6 = {canonicalize_step_key(s) for s in _split_csv(args.phase_6_steps, ())}
        p6_unknown = [s for s in p6_steps if not isinstance(s, str) or canonicalize_step_key(s) not in allowed_6]
        if p6_unknown:
            errors.append(f'phase_6.steps contains unknown IDs: {p6_unknown}')

    if errors:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'invalid_manifest',
            'message': '; '.join(errors),
            'phase_5_unknown_steps_count': len(p5_unknown),
            'phase_5_unknown_steps': p5_unknown,
            'phase_6_unknown_steps_count': len(p6_unknown),
            'phase_6_unknown_steps': p6_unknown,
        }

    return {
        'status': 'success',
        'plan_id': plan_id,
        'valid': True,
        'phase_5_unknown_steps_count': 0,
        'phase_6_unknown_steps_count': 0,
    }
