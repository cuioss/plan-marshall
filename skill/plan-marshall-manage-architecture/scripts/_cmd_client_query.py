#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Project / module query API and dependency-graph traversal.

Extracted verbatim from ``_cmd_client``; the facade re-exports every public
name here. Covers project/module info readers, the lazy per-module Maven
enrichment cache, command resolution, the internal-dependency graph, and the
BFS path / neighbor / impact traversals.

The per-process ``_ENRICH_CACHE`` lives here and is re-exported (by identity)
from ``_cmd_client`` so ``_cmd_client._ENRICH_CACHE.clear()`` mutates the same
object the enrichment helpers read.
"""

from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

from _architecture_core import (
    FRESHNESS_UNKNOWN,
    GENERATION_FIELD,
    DataNotFoundError,
    ModuleNotFoundInProjectError,
    crawl_all_modules,
    current_worktree_sha,
    derive_freshness,
    get_root_module,
    iter_modules,
    load_module_derived,
    load_module_enriched_or_empty,
    load_project_meta,
    merge_module_data,
)
from _cmd_client_build import build_notation_for_executable


def _load_module_or_raise(module_name: str, project_dir: str) -> dict[str, Any]:
    """Validate module presence in ``_project.json`` and return its derived dict.

    Distinct from a missing ``_project.json`` case (which raises
    ``DataNotFoundError`` upstream): if the module is not in the index, raise
    ``ModuleNotFoundInProjectError`` regardless of disk state.
    """
    available = iter_modules(project_dir)
    if module_name not in available:
        raise ModuleNotFoundInProjectError(f'Module not found: {module_name}', available)
    return load_module_derived(module_name, project_dir)


NEIGHBORS_DEPTH_CAP = 8


# =============================================================================
# Lazy Maven enrichment (subprocess-backed, per-module, cached)
# =============================================================================
#
# The cheap architecture crawl is subprocess-free: it parses each pom.xml with
# stdlib XML and does not run Maven, so the resolved dependency tree and the
# Maven-resolved/inherited profiles are NOT populated. Two consumers need those
# fields:
#
#   * ``resolve_command`` — when a profile-derived canonical (coverage /
#     integration-tests / e2e / benchmark / profile-overridable quality-gate)
#     is requested and absent from the cheap command map.
#   * the dependency-graph path (``_build_internal_deps_map`` /
#     ``get_module_graph``) — which reads each module's ``dependencies`` to
#     compute internal edges.
#
# Both route through ``enrich_maven_module`` (build-maven), which runs
# ``help:all-profiles dependency:tree`` for ONE module. The result is memoized
# per (project_dir, module_name) for the lifetime of one CLI invocation so a
# graph build enriches each module at most once.

# Per-process enrich memo. Key: (resolved project_dir, module_name). Value: the
# enrich dict (or None when the module could not be enriched). Mirrors the
# crawl memo in _architecture_core — one CLI call resolves each module once.
_ENRICH_CACHE: dict[tuple[str, str], dict[str, Any] | None] = {}


def _enrich_maven_module_cached(module_name: str, derived: dict[str, Any], project_dir: str) -> dict[str, Any] | None:
    """Run (and memoize) the one-module Maven enrich for ``module_name``.

    Resolves the module's directory from its ``paths.module`` and calls
    ``enrich_maven_module`` (build-maven). The import is deferred and guarded so
    manage-architecture still loads in isolation (without the build skills). A
    failed import or a failed Maven run memoizes ``None`` so the caller falls
    back to the cheap data without retrying.
    """
    cache_key = (str(Path(project_dir).resolve()), module_name)
    if cache_key in _ENRICH_CACHE:
        return _ENRICH_CACHE[cache_key]

    try:
        from _maven_cmd_discover import enrich_maven_module
    except ImportError:
        _ENRICH_CACHE[cache_key] = None
        return None

    module_rel = (derived.get('paths') or {}).get('module') or ''
    module_dir = Path(project_dir) if module_rel in ('', '.') else Path(project_dir) / module_rel

    try:
        enriched = enrich_maven_module(module_dir, project_dir)
    except Exception:
        enriched = None

    _ENRICH_CACHE[cache_key] = enriched
    return enriched


def _enrich_module_commands(module_name: str, derived: dict[str, Any], project_dir: str) -> dict[str, Any] | None:
    """Return ``derived``'s command map merged with profile-derived canonicals.

    Lazily enriches ``module_name`` (one Maven run, memoized) and rebuilds the
    profile-derived canonical commands (coverage / integration-tests / e2e /
    benchmark / profile-mapped quality-gate) from the Maven-resolved profiles,
    merging them onto the cheap command map. The rebuild receives the module's
    persisted ``metadata.reactor_test_artifacts`` fact, so the overlay keeps the
    ``package``-phase ``module-tests`` / ``test-compile`` of a module consuming a
    reactor sibling's test artifact. Returns ``None`` when enrichment is
    unavailable (caller keeps the cheap map).
    """
    enriched = _enrich_maven_module_cached(module_name, derived, project_dir)
    if enriched is None:
        return None
    profiles = enriched.get('profiles') or []
    if not profiles:
        return dict(derived.get('commands', {}))

    try:
        from _maven_cmd_discover import _build_commands
    except ImportError:
        return None

    relative_path = (derived.get('paths') or {}).get('module') or '.'
    metadata = derived.get('metadata') or {}
    packaging = metadata.get('packaging') or 'jar'
    stats = derived.get('stats') or {}
    rebuilt = _build_commands(
        module_name=module_name,
        packaging=packaging,
        has_sources=bool(stats.get('source_files', 0)),
        has_tests=bool(stats.get('test_files', 0)),
        profiles=profiles,
        relative_path=relative_path,
        consumes_reactor_test_artifact=bool(metadata.get('reactor_test_artifacts')),
    )
    # Overlay profile-derived canonicals onto the cheap map; keep the cheap map's
    # entries for everything the rebuilt map does not carry.
    merged = dict(derived.get('commands', {}))
    merged.update({k: v for k, v in rebuilt.items() if k != 'conflicts'})
    return merged


def _enriched_dependencies(module_name: str, derived: dict[str, Any], project_dir: str) -> list[str]:
    """Return a module's resolved dependency list, enriching lazily when empty.

    The cheap crawl leaves ``dependencies`` empty. The graph path needs the
    resolved tree to compute internal edges, so this enriches the module (once,
    memoized) and returns the enriched ``dependencies``. Falls back to whatever
    ``derived`` already carries when enrichment is unavailable.
    """
    existing = derived.get('dependencies') or []
    if existing:
        return existing
    enriched = _enrich_maven_module_cached(module_name, derived, project_dir)
    if enriched is None:
        return existing
    return enriched.get('dependencies') or []


# =============================================================================
# API Functions
# =============================================================================


def get_project_info(project_dir: str = '.') -> dict[str, Any]:
    """Get project summary with metadata and module overview.

    Each module row carries a ``description`` and a ``freshness`` verdict — the
    description a consumer uses to decide which concept documents to open, and
    the staleness verdict that says whether opening it is worth it.

    **The verdict is derived from the concept document's OWN ``generation``
    header, not from the root index's per-module header.** The two headers are
    written by different paths: only ``discover`` refreshes the
    ``_project.json`` index, while every enrich verb rewrites the document. They
    therefore separate on the first enrich after a discover, and the index-derived
    verdict would then describe a tree the document was never written against.
    The document is already loaded here to read ``purpose``, so reading its
    header costs no extra I/O.

    A module with **no document on disk** has no provenance to derive from, so
    its row is forced to :data:`FRESHNESS_UNKNOWN` with a blank ``description``
    rather than inheriting the index's — an index header outliving its document
    would otherwise report ``fresh`` for a concept body that does not exist.
    Neither field parses any concept body, so a consumer can still filter before
    loading.
    """
    meta = load_project_meta(project_dir)
    index = meta.get('modules') or {}
    tree_sha = current_worktree_sha(project_dir)

    module_names = iter_modules(project_dir)

    # Collect unique build systems and per-module rows.
    technologies: set[str] = set()
    module_overview: list[dict[str, Any]] = []

    for name in module_names:
        try:
            derived = load_module_derived(name, project_dir)
        except DataNotFoundError:
            derived = {}
        for bs in derived.get('build_systems', []):
            technologies.add(bs)

        enriched = load_module_enriched_or_empty(name, project_dir)
        paths = derived.get('paths', {})
        index_entry = index.get(name) or {}
        if enriched:
            description = index_entry.get('description', '')
            freshness = derive_freshness(enriched.get(GENERATION_FIELD), tree_sha)
        else:
            # No document on disk: nothing wrote a provenance header, so there is
            # no tree to compare against. Report the absence rather than letting a
            # surviving index entry describe a document that is not there.
            description = ''
            freshness = FRESHNESS_UNKNOWN
        module_overview.append(
            {
                'name': name,
                'path': paths.get('module', ''),
                'purpose': enriched.get('purpose', ''),
                'description': description,
                'freshness': freshness,
            }
        )

    return {
        'project': {'name': meta.get('name', ''), 'description': meta.get('description', '')},
        'technologies': sorted(technologies),
        'modules': module_overview,
    }


def get_modules_list(project_dir: str = '.') -> list[str]:
    """Get list of module names from ``_project.json``."""
    return iter_modules(project_dir)


def get_modules_with_command(command_name: str, project_dir: str = '.') -> list[str]:
    """Get list of module names that provide a specific command."""
    modules_with_command: list[str] = []

    for module_name in iter_modules(project_dir):
        try:
            derived = load_module_derived(module_name, project_dir)
        except DataNotFoundError:
            continue
        commands = derived.get('commands', {})
        if command_name in commands:
            modules_with_command.append(module_name)

    return modules_with_command


def get_modules_by_physical_path(physical_path: str, project_dir: str = '.') -> list[str]:
    """Get list of module names at a specific physical path.

    For virtual modules, multiple modules may share the same physical path.
    """
    modules_at_path: list[str] = []

    for module_name in iter_modules(project_dir):
        try:
            derived = load_module_derived(module_name, project_dir)
        except DataNotFoundError:
            continue

        # Check virtual_module.physical_path first.
        virtual = derived.get('virtual_module', {})
        mod_physical_path = virtual.get('physical_path') if virtual else None

        # Fall back to paths.module.
        if not mod_physical_path:
            paths = derived.get('paths', {})
            mod_physical_path = paths.get('module', '.')

        if mod_physical_path == physical_path:
            modules_at_path.append(module_name)

    return modules_at_path


def get_sibling_modules(module_name: str, project_dir: str = '.') -> list[str]:
    """Get sibling virtual modules for a given module."""
    derived = _load_module_or_raise(module_name, project_dir)
    virtual = derived.get('virtual_module', {})
    siblings: list[str] = virtual.get('sibling_modules', [])
    return siblings


def get_module_graph(
    project_dir: str = '.',
    full: bool = False,
    *,
    derived_by_name: dict[str, dict[str, Any]] | None = None,
    enriched_by_name: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Get complete internal module dependency graph with topological layers.

    Uses Kahn's algorithm to compute execution layers where layer 0 contains
    modules with no dependencies, and higher layers depend only on lower layers.

    Args:
        project_dir: Project directory path
        full: When False, aggregator (pom-packaging) modules are filtered out.
        derived_by_name: Optional pre-loaded ``module_name → derived.json`` map
            shared with other helpers in the same caller; avoids redundant I/O.
        enriched_by_name: Optional pre-loaded ``module_name → enriched.json`` map.
    """
    derived_by_name, enriched_by_name, module_names_all = _load_module_maps(
        project_dir, derived_by_name, enriched_by_name
    )

    # Derive every module's internal dependencies through the shared derivation
    # path (precedence branches, then the Axis-C resolver seam, then sibling
    # cross-linking), carrying per-edge provenance.
    internal_deps_map, producers_by_edge, resolver_reports = _build_deps_and_producers(
        project_dir, derived_by_name, enriched_by_name
    )

    # Filter out aggregator modules unless --full is specified.
    # Aggregators are pom-packaging modules (not jar, nar, war, etc.). However
    # enriched data can mark pom modules as is_leaf to override filtering.
    if full:
        module_names: list[str] = list(module_names_all)
        filtered_out: list[str] = []
    else:
        module_names = []
        filtered_out = []
        for name in module_names_all:
            data = derived_by_name.get(name, {})
            metadata = data.get('metadata', {})
            packaging = metadata.get('packaging', 'jar')
            enriched_mod = enriched_by_name.get(name, {})

            is_leaf = enriched_mod.get('is_leaf', False)
            purpose = enriched_mod.get('purpose', '')
            is_purpose_leaf = purpose in ['integration-tests', 'e2e', 'deployment', 'benchmark']

            if packaging != 'pom' or is_leaf or is_purpose_leaf:
                module_names.append(name)
            else:
                filtered_out.append(name)

    # Build adjacency list and in-degree count.
    # Edge direction: from dependency TO dependent (for topological sort).
    in_degree: dict[str, int] = dict.fromkeys(module_names, 0)
    dependents: dict[str, list[str]] = {name: [] for name in module_names}

    # Edge direction note: ``internal_deps_map[M]`` lists what M depends ON, while
    # the emitted edge runs from the dependency TO the dependent so Kahn's
    # algorithm can layer it. The provenance of the edge is keyed on the
    # (dependent, dependency) pair the derivation produced.
    edges: list[dict[str, Any]] = []
    for module_name in module_names:
        internal_deps = internal_deps_map.get(module_name, [])
        for dep in internal_deps:
            if dep in module_names:
                edges.append(
                    {
                        'from': dep,
                        'to': module_name,
                        'producers': producers_by_edge.get((module_name, dep), [_PRODUCER_DECLARED]),
                    }
                )
                in_degree[module_name] += 1
                dependents[dep].append(module_name)

    # Kahn's algorithm for topological sort with layer assignment.
    layers: list[dict[str, Any]] = []
    remaining = set(module_names)
    node_layers: dict[str, int] = {}

    current_layer = [name for name in module_names if in_degree[name] == 0]

    layer_num = 0
    while current_layer:
        layers.append({'layer': layer_num, 'modules': sorted(current_layer)})
        for name in current_layer:
            node_layers[name] = layer_num
            remaining.discard(name)

        next_layer = []
        for name in current_layer:
            for dependent in dependents[name]:
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0 and dependent in remaining:
                    next_layer.append(dependent)
                    remaining.discard(dependent)

        current_layer = next_layer
        layer_num += 1

    circular_deps: list[str] | None = list(remaining) if remaining else None

    nodes: list[dict[str, Any]] = []
    for name in module_names:
        enriched_module = enriched_by_name.get(name, {})
        nodes.append(
            {
                'name': name,
                'purpose': enriched_module.get('purpose', ''),
                'layer': node_layers.get(name, -1),
            }
        )

    roots = [name for name in module_names if not internal_deps_map.get(name, [])]
    leaves = [name for name in module_names if not dependents[name]]

    return {
        'graph': {'node_count': len(nodes), 'edge_count': len(edges)},
        'nodes': nodes,
        'edges': edges,
        'layers': layers,
        'roots': sorted(roots),
        'leaves': sorted(leaves),
        'circular_dependencies': circular_deps,
        'filtered_out': sorted(filtered_out) if filtered_out else None,
        # Provenance: ``resolver_count: 0`` with an empty graph means no resolver
        # ran, while ``resolver_count: N`` with an empty graph means N resolvers
        # ran and found nothing. The two states must stay distinguishable without
        # inspecting the edge list.
        'resolvers': resolver_reports,
        'resolver_count': count_dispatched(resolver_reports),
    }


# =============================================================================
# skills_by_profile staleness guard (read-path, non-blocking WARNING)
# =============================================================================
#
# The enriched ``skills_by_profile`` map can drift out of sync with the live
# skill registry, or answer nothing for a profile without saying so. Three
# non-fatal signals are surfaced: a skill renamed or retired while a module's
# enriched.json still references the old ``bundle:skill`` notation; a module
# carrying no ``skills_by_profile`` at all; and a present-but-empty profile
# block that resolves no skills and is not declared minimal (an unresolved
# profile). None is fatal — task planning still runs — so the guard surfaces a
# non-blocking WARNING on the module read path rather than raising. Registry
# resolution is deferred and fail-safe: when the bundle root cannot be located
# (e.g. a unit test running outside a bundle tree) the stale-notation check is
# skipped, but the missing/empty and unresolved-profile checks still fire
# because they need no registry.


def _iter_skill_notations(skills_by_profile: dict[str, Any]) -> list[str]:
    """Collect every ``bundle:skill`` notation referenced by a skills_by_profile map."""
    notations: list[str] = []
    for profile_data in skills_by_profile.values():
        if not isinstance(profile_data, dict):
            continue
        for section in ('defaults', 'optionals'):
            for entry in profile_data.get(section, []):
                if isinstance(entry, dict):
                    skill = entry.get('skill', '')
                elif isinstance(entry, str):
                    skill = entry
                else:
                    skill = ''
                if skill:
                    notations.append(skill)
    return notations


def _profile_resolves_no_skills(profile_data: dict[str, Any]) -> bool:
    """Whether a profile block carries no ``defaults`` and no ``optionals`` entries."""
    for section in ('defaults', 'optionals'):
        entries = profile_data.get(section) or []
        if isinstance(entries, list) and entries:
            return False
    return True


def _profile_declares_minimal(profile_data: dict[str, Any]) -> bool:
    """Whether a profile block positively declares itself deliberately minimal.

    The declaration is the exact boolean ``True`` — cardinality is never inferred
    to mean "deliberate". Any other value (absent, ``False``, a truthy non-bool)
    leaves the empty profile in the undeclared-empty state that surfaces the
    named condition, keeping the marker fail-closed.
    """
    return profile_data.get('minimal') is True


def _unresolved_profile_message(module_name: str, profile_name: str) -> str:
    """The single wording for the unresolved-profile condition.

    Two shapes reach this condition — a dict block that resolves no skills and
    declares no ``minimal``, and an empty list-shaped block — and they are the
    same fact about the store, so they say the same thing to the reader.
    """
    return (
        f"module '{module_name}': profile '{profile_name}' resolves no skills and is "
        'not declared minimal — set "minimal": true to declare a deliberately-minimal '
        'profile, or enrich it'
    )


def _configured_expected_profiles(project_dir: str) -> set[str] | None:
    """The profile set a module is expected to answer for, read from configuration.

    Never a hard-coded list. The expectation comes from ``.plan/marshal.json``'s
    ``skill_domains.active_profiles`` — the same declaration the enrich path
    resolves active profiles from — so the read-side guard and the write side
    cannot disagree about which profiles this project actually runs.

    Returns ``None`` when configuration declares no set: an unreadable or absent
    ``marshal.json``, no ``active_profiles`` key, or a value that is not a list of
    profile names. ``None`` means "no expectation was declared", and the guard
    then reports no absent profile at all — a default list invented here would
    manufacture the very expectation the guard would go on to report against, and
    every module in a project that never declared one would be warned about
    profiles nobody asked for.
    """
    import json

    try:
        marshal_path = Path(project_dir) / '.plan' / 'marshal.json'
        if not marshal_path.exists():
            return None
        config = json.loads(marshal_path.read_text(encoding='utf-8'))
    except Exception:
        return None

    skill_domains = config.get('skill_domains')
    if not isinstance(skill_domains, dict):
        return None
    declared = skill_domains.get('active_profiles')
    if not isinstance(declared, list):
        return None
    names = {entry for entry in declared if isinstance(entry, str) and entry}
    return names or None


def detect_stale_skills_by_profile(
    module_name: str,
    skills_by_profile: dict[str, Any],
    is_live: Callable[[str], bool],
    expected_profiles: set[str] | None = None,
) -> list[str]:
    """Return non-blocking WARNING messages for a stale, missing, or unresolved skills_by_profile map.

    Three independent signals are surfaced:

    * The map is missing entirely or empty.
    * A profile block is present but **resolves no skills** (no defaults, no
      optionals) **and is not declared minimal** (`"minimal": true`). This is the
      unresolved-profile condition: an empty resolution that no one marked
      deliberate. A profile that DOES declare itself minimal is silent — the
      escape hatch that keeps "the inventory answered, and the answer is empty"
      distinct from "the inventory was never populated", without the distinction
      being inferred from cardinality. An EMPTY list-shaped block is always this
      condition: a list has nowhere to carry the declaration, so it cannot be
      deliberate.
    * The map references one or more skill notations that ``is_live`` reports as
      absent from the live registry (retired / renamed IDs).

    A fourth signal fires only when ``expected_profiles`` is supplied: a profile
    the project's configuration declares active that the map carries **no block
    for at all**. This is distinct from the unresolved-profile condition above —
    an unresolved profile answered "none", an absent one was never asked. The set
    is always caller-supplied and configuration-derived (see
    :func:`_configured_expected_profiles`); ``None`` means no expectation was
    declared, and the check is then silent rather than falling back to a
    hard-coded list of profile names.

    ``is_live`` is injected so the check is deterministic and unit-testable
    without a real bundle tree. Returns an empty list when the map is present,
    every present profile either resolves skills or declares itself minimal,
    every expected profile is present, and every notation resolves.
    """
    if not isinstance(skills_by_profile, dict):
        return [f"module '{module_name}': skills_by_profile is malformed (expected a dictionary)"]
    if not skills_by_profile:
        return [f"module '{module_name}': skills_by_profile is missing or empty"]

    messages: list[str] = []
    for profile_name in sorted(skills_by_profile):
        profile_data = skills_by_profile[profile_name]
        if isinstance(profile_data, list):
            # A list-shaped block has nowhere to put `"minimal": true`, so an EMPTY
            # one can never declare itself deliberate: it resolves no skills and
            # nothing says that was intended, which is the unresolved-profile
            # condition exactly. Passing it over as "the write path's problem" left
            # the read path silent about a profile that answered nothing — the very
            # absence this guard exists to report. A NON-empty list does resolve
            # skills, so it is not this condition; its shape stays the enrich
            # validator's surface.
            if not profile_data:
                messages.append(_unresolved_profile_message(module_name, profile_name))
            continue
        if not isinstance(profile_data, dict):
            continue  # structural defects are the enrich validator's surface
        if _profile_resolves_no_skills(profile_data) and not _profile_declares_minimal(profile_data):
            messages.append(_unresolved_profile_message(module_name, profile_name))

    for profile_name in sorted(expected_profiles or ()):
        if profile_name not in skills_by_profile:
            messages.append(
                f"module '{module_name}': profile '{profile_name}' is declared active by "
                'skill_domains.active_profiles but has no block in skills_by_profile — the '
                'profile was never asked, which is not the same as answering none; enrich it, '
                'or drop it from the declared active set'
            )

    stale = sorted({n for n in _iter_skill_notations(skills_by_profile) if not is_live(n)})
    if stale:
        messages.append(
            f"module '{module_name}': skills_by_profile references skill notations "
            f'absent from the live registry: {", ".join(stale)}'
        )
    return messages


def _skill_notation_is_live(notation: str, bundles_root: Path) -> bool:
    """Whether a ``bundle:skill`` notation resolves to a real SKILL.md under ``bundles_root``."""
    bundle, sep, skill = notation.partition(':')
    if not sep or not bundle or not skill:
        return False
    try:
        from marketplace_bundles import resolve_bundle_path

        return resolve_bundle_path(bundles_root, bundle, f'skills/{skill}/SKILL.md').exists()
    except Exception:
        return False


def _emit_skills_by_profile_staleness_warning(
    module_name: str, merged: dict[str, Any], project_dir: str = '.'
) -> list[str]:
    """Emit a non-blocking WARNING when ``merged``'s skills_by_profile is stale, missing, or unresolved.

    "Unresolved" is a present-but-empty profile block that resolves no skills and
    is not declared minimal; an ABSENT profile — one configuration declares active
    and the map has no block for — is a separate condition. See
    :func:`detect_stale_skills_by_profile` for all four.

    ``project_dir`` is what the configuration-derived expected-profile set is read
    from; it is never a hard-coded list.

    Returns the messages it emitted, so the caller can carry them onto the read
    response as well. A log line reaches whoever is reading the log; the consumer
    that asked the question reads the payload, and a warning only the log carries
    is one the asker never sees.

    An unresolvable registry root NARROWS the guard, it does not silence it. Only
    the stale-notation check consults the registry, so an unresolvable root leaves
    ``bundles_root`` unset and ``is_live`` answers ``True`` for every notation —
    suppressing that one message and nothing else. The missing/empty,
    unresolved-profile and absent-profile conditions need no registry data and
    still reach the sink. Returning early instead would let a registry failure
    blank every condition that never depended on it.
    """
    skills_by_profile = merged.get('skills_by_profile', {})

    bundles_root: Path | None = None
    if skills_by_profile:
        try:
            from marketplace_bundles import resolve_bundles_root

            bundles_root = resolve_bundles_root(Path(__file__))
        except Exception:
            # Fail-safe: leave the root unset so only the registry-dependent
            # stale-notation check is skipped.
            bundles_root = None

    def is_live(notation: str) -> bool:
        # No registry to consult — either the root was unresolvable, or the map is
        # empty and warns without a lookup. Either way every notation counts as
        # live, which drops the stale-notation message and leaves the others.
        if bundles_root is None:
            return True
        return _skill_notation_is_live(notation, bundles_root)

    messages = detect_stale_skills_by_profile(
        module_name, skills_by_profile, is_live, _configured_expected_profiles(project_dir)
    )
    for message in messages:
        try:
            from plan_logging import log_entry

            log_entry('script', None, 'WARNING', f'[STALENESS] {message}')
        except Exception:
            pass
    return messages


def _apply_repository_skill_exclusions(module: dict[str, Any], project_dir: str = '.') -> dict[str, Any]:
    """Drop repository-excluded skills from a module's persisted skills_by_profile.

    The architecture store is a cache: a module enriched before an exclusion was
    configured still carries the skill, and the enrichment merge is add-only.
    Applying the veto at read time is what makes the exclusion bind the task a
    later phase reads, not only a fresh enrichment.

    The persisted map carries no domain attribution, so this seam applies the
    repository-level union (see ``extension_base.all_excluded_skills``). An
    unreadable exclusion configuration is an ERROR the caller sees: serving the
    unfiltered map is the fail-open this seam exists to close.
    """
    skills_by_profile = module.get('skills_by_profile')
    # Read the configuration BEFORE deciding there is nothing to filter: a
    # repository whose prohibition cannot be read must not report a clean
    # module, and "no map" is not evidence that the read succeeded.
    from extension_base import all_excluded_skills, filter_skill_map

    exclusions = all_excluded_skills(project_dir)
    if not isinstance(skills_by_profile, dict) or not skills_by_profile:
        return module
    if not exclusions:
        return module
    return {**module, 'skills_by_profile': filter_skill_map(skills_by_profile, exclusions)}


def get_module_info(module_name: str | None = None, full: bool = False, project_dir: str = '.') -> dict[str, Any]:
    """Get module information merged from derived + enriched data."""
    if not module_name:
        module_name = get_root_module(project_dir)
        if not module_name:
            raise ModuleNotFoundInProjectError('No modules found', [])

    # Validate the resolved name appears in the index.
    available = iter_modules(project_dir)
    if module_name not in available:
        raise ModuleNotFoundInProjectError(f'Module not found: {module_name}', available)

    merged = merge_module_data(module_name, project_dir)
    # The repository veto outranks a stale stored map: apply it before the
    # staleness guard so an exclusion-emptied profile reads as declared-minimal
    # rather than as an unresolved one.
    merged = _apply_repository_skill_exclusions(merged, project_dir)

    # Read-path staleness guard: non-blocking WARNING when skills_by_profile is
    # stale (retired notations), missing entirely, carries an unresolved
    # (present-but-empty, undeclared) profile, or has no block for a profile
    # configuration declares active. Never raises.
    staleness_warnings = _emit_skills_by_profile_staleness_warning(module_name, merged, project_dir)

    if not full:
        reasoning_fields = [
            'responsibility_reasoning',
            'purpose_reasoning',
            'key_dependencies_reasoning',
            'skills_by_profile_reasoning',
        ]
        for field in reasoning_fields:
            merged.pop(field, None)

        merged.pop('packages', None)
        merged.pop('dependencies', None)

    # Presence-gated: the key appears only when the guard actually had something
    # to say. An always-present `warnings: []` would make "the guard found
    # nothing" and "the guard was never consulted" the same payload, and a
    # consumer reading the empty list would take it as a clean bill of health it
    # was never given.
    if staleness_warnings:
        merged['warnings'] = staleness_warnings

    return merged


def get_module_commands(module_name: str | None = None, project_dir: str = '.') -> dict[str, Any]:
    """Get available commands for a module."""
    if not module_name:
        module_name = get_root_module(project_dir)
        if not module_name:
            raise ModuleNotFoundInProjectError('No modules found', [])

    derived = _load_module_or_raise(module_name, project_dir)
    commands = derived.get('commands', {})

    command_list: list[dict[str, str]] = []
    for cmd_name, cmd_data in commands.items():
        description = ''
        if isinstance(cmd_data, dict):
            description = cmd_data.get('description', '')
        command_list.append({'name': cmd_name, 'description': description})

    return {'module': module_name, 'commands': command_list}


# Profile-derived canonical commands that the cheap (subprocess-free) Maven
# crawl cannot fully populate: their presence/value depends on Maven profile
# resolution. When one of these is requested and the module's cheap command map
# lacks it (or carries only the plain ``verify`` base for ``quality-gate``,
# which a profile MIGHT override), ``resolve_command`` lazily enriches that one
# module via ``enrich_maven_module`` and re-resolves. The plain build verbs
# (compile/verify/test/package/clean/install) NEVER trigger enrichment.
_PROFILE_CANONICALS: frozenset[str] = frozenset({'coverage', 'integration-tests', 'e2e', 'benchmark'})


def _command_executable(commands: dict[str, Any], command_name: str) -> str:
    """Return the executable string for ``command_name`` in a command map.

    Trusts the entry to be a ``str`` or a mapping and **raises** on anything
    else — ``.get`` on a list or a number is an ``AttributeError``. ⛔ Nothing
    validates that shape: the crawl's disk fallback (``_read_disk_derived``)
    reads each ``derived.json`` verbatim with no per-entry check, so a malformed
    persisted command map reaches here intact. That is deliberate on the RESOLVE
    path, where a caller has asked for one specific command and an empty string
    would be a silently useless answer — the exception surfaces as a resolve
    error instead of an executable nobody can run.

    ⚠ It is the wrong contract for a SWEEP, which visits every entry of every
    module and must not lose the whole project's answer to one bad row; that
    caller wants :func:`_defensive_command_executable`.

    """
    cmd_data = commands[command_name]
    return cmd_data if isinstance(cmd_data, str) else cmd_data.get('executable', '')


def _defensive_command_executable(entry: Any) -> str:
    """Return ``entry``'s executable string, or ``''`` for any other shape.

    The total counterpart to :func:`_command_executable`, for a caller that
    sweeps every module's whole command map rather than resolving one validated
    command. The distinction is not stylistic: ``_command_executable`` calls
    ``.get`` on anything that is not a ``str``, so a single entry that is a list,
    a number, or ``None`` raises ``AttributeError`` out of the enclosing sweep and
    takes every OTHER module's notations down with it. A sweep whose caller treats
    an exception as "the architecture could not be resolved" would then report
    that for the whole project on the strength of one malformed entry.

    Args:
        entry: One value from a module's ``commands`` map, of unverified shape.

    Returns:
        The executable string, or ``''`` when ``entry`` carries none.
    """
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        executable = entry.get('executable', '')
        return executable if isinstance(executable, str) else ''
    return ''


def _resolved_command_dict(
    commands: dict[str, Any], command_name: str, module_name: str, resolution_level: str
) -> dict[str, Any]:
    """Build ``resolve_command``'s return dict from a resolved command entry.

    Surfaces the authored ``mutating`` signal additively: dict-form entries
    carrying ``mutating: true`` (stamped by build-maven's ``_build_commands``
    from the authored ``build.maven.profiles.mutating`` list) ride the field
    into the return dict; string entries and unmarked dict entries carry no
    ``mutating`` key.
    """
    result: dict[str, Any] = {
        'module': module_name,
        'command': command_name,
        'executable': _command_executable(commands, command_name),
        'resolution_level': resolution_level,
    }
    cmd_data = commands[command_name]
    if isinstance(cmd_data, dict) and cmd_data.get('mutating'):
        result['mutating'] = True
    return result


def _without_canonical_suffix(executable: str) -> str:
    """Return ``executable`` without a trailing ``--canonical {name}`` suffix.

    The builder appends that suffix to every stored command string (its
    identity, which the ``--command-args`` cannot express), so two commands
    with identical arguments still differ as strings. Comparing the
    suffix-less forms compares the arguments themselves. A string with no
    trailing suffix — a raw shape such as ``mvn verify -pl core`` — is
    returned unchanged apart from trailing whitespace.
    """
    stripped = executable.rstrip()
    head, separator, tail = stripped.rpartition(' --canonical ')
    if separator and tail and ' ' not in tail and '\t' not in tail:
        return head
    return stripped


def _needs_profile_enrichment(command_name: str, commands: dict[str, Any]) -> bool:
    """Whether requesting ``command_name`` warrants a lazy profile enrich.

    True when the requested command is a profile-derived canonical that is
    absent from the cheap command map, OR is ``quality-gate`` whose cheap value
    is still the plain ``verify`` base (a profile might override it). The plain
    build verbs never warrant enrichment.
    """
    if command_name in _PROFILE_CANONICALS:
        return command_name not in commands
    if command_name == 'quality-gate':
        if 'quality-gate' not in commands:
            return False
        executable = _command_executable(commands, 'quality-gate')
        verify_exec = _command_executable(commands, 'verify') if 'verify' in commands else None
        # Cheap quality-gate == verify base means no in-pom profile has been
        # mapped onto it yet; an enrich might surface a profile-bearing one.
        # The builder compares the pre-suffix forms (`cmd_map`'s
        # `quality-gate` against `verify{pl_arg}`) before
        # `build_canonical_commands` appends each canonical's own
        # `--canonical {name}` suffix, so the stored strings are compared
        # here with that suffix removed — otherwise the two are never equal
        # and the enrichment this check exists to request never runs.
        return verify_exec is not None and _without_canonical_suffix(executable) == _without_canonical_suffix(
            verify_exec
        )
    return False


def resolve_command(command_name: str, module_name: str | None = None, project_dir: str = '.') -> dict[str, Any]:
    """Resolve command to executable form with cascading fallback.

    Resolution order:
    1. Try command at specified module (lazily enriching that one module first
       when the command is a profile-derived canonical absent from the cheap map)
    2. If not found AND module is not the root module -> try at root module
    3. If still not found -> raise ValueError

    The ``default`` module alias resolves to the real root module. ``get_root_module``
    is consulted exactly once and reused for both the default resolution and the
    root cascade.
    """
    root_module_name = get_root_module(project_dir)

    # ``default`` is an alias for the real root module.
    if module_name == 'default':
        module_name = root_module_name

    if not module_name:
        module_name = root_module_name
        if not module_name:
            raise ModuleNotFoundInProjectError('No modules found', [])

    derived = _load_module_or_raise(module_name, project_dir)
    commands = derived.get('commands', {})

    # A module that declares NO canonical at all is one the root's reactor does not
    # build (the Maven discoverer drops every ``-pl`` form for such a module, since
    # Maven refuses ``-pl`` for a project outside the reactor). Cascading to the
    # root there would answer with the root's whole-reactor run, which by
    # definition does not build this module — a coverage claim nobody measured.
    # Checked BEFORE enrichment: a profile-derived canonical merged below would not
    # have come from the discovery refusal.
    if not commands and module_name != root_module_name:
        raise ValueError(
            f'Command not found: {command_name} — module {module_name!r} declares no canonicals '
            'and is not built by the root reactor, so the root form does not cover it'
        )

    # Lazy profile enrichment: a profile-derived canonical (coverage,
    # integration-tests, e2e, benchmark, or a profile-overridable quality-gate)
    # may be missing from the cheap crawl. Enrich this ONE module and merge the
    # profile-derived commands before lookup. Plain build verbs skip this.
    if _needs_profile_enrichment(command_name, commands):
        enriched_commands = _enrich_module_commands(module_name, derived, project_dir)
        if enriched_commands is not None:
            commands = enriched_commands

    if command_name in commands:
        return _resolved_command_dict(commands, command_name, module_name, 'module')

    # Cascade: try root module if current module is not already root.
    if root_module_name and module_name != root_module_name:
        try:
            root_derived = load_module_derived(root_module_name, project_dir)
        except DataNotFoundError:
            root_derived = {}
        root_commands = root_derived.get('commands', {})
        if _needs_profile_enrichment(command_name, root_commands):
            enriched_root = _enrich_module_commands(root_module_name, root_derived, project_dir)
            if enriched_root is not None:
                root_commands = enriched_root
        if command_name in root_commands:
            return _resolved_command_dict(root_commands, command_name, root_module_name, 'root')

    raise ValueError(f'Command not found: {command_name}')


def resolve_project_build_notations(project_dir: str = '.') -> frozenset[str]:
    """Return every build notation this project's architecture resolves to.

    The set-valued form of :func:`resolve_command`: instead of resolving ONE
    canonical command to its executable, it walks every module's whole command
    map and keeps the executor notation each build executable dispatches. The
    result answers "which build systems does this project actually build with,
    according to the architecture" — the question a consumer needs when it holds
    a build notation from some other source and must decide whether that
    notation could have come from THIS project.

    Deliberately **project-wide, not plan-scoped**. A narrower per-plan set
    would refuse legitimate evidence: an orchestrator-tier build runs at the
    root module with no plan at all, and a polyglot project legitimately builds
    several modules with different tools. The set is the union over every module
    the crawl reports, so every notation the project can legitimately dispatch
    is in it. What it excludes is a notation no module resolves to — which is
    exactly the unrelated-evidence case.

    **Cost.** This runs the same live crawl ``architecture resolve`` runs
    (memoized per process, but the first call pays for it). That crawl is the
    CHEAP one: it parses each module's build file with stdlib XML and walks the
    worktree filesystem to build the per-module file inventories, and the
    filesystem walk is the dominant cost. It does **not** run the per-module
    Maven enrich (``help:all-profiles dependency:tree``) — that path is reached
    only by :func:`resolve_command` for a profile-derived canonical and by the
    dependency-graph path, and a command-map sweep triggers neither.

    This sweep also does **not** shell out to ``git``. The working-tree currency
    hash is produced by ``current_worktree_sha``, which only the freshness
    surfaces call (:func:`get_project_info` and ``build_generation``); the crawl
    itself never reaches it, and neither does the command-map walk below. Naming
    that subprocess here would attribute to this function a cost it does not
    cause.

    Call it once per process and reuse the result; do not call it per candidate.

    Args:
        project_dir: Project root to crawl. Defaults to the current directory.

    Returns:
        The frozenset of resolved build notations. **Empty means the question
        could not be answered** — an un-crawled project, a project with no
        modules, or modules whose commands resolve to no build executable — and
        is NOT evidence that the project builds with nothing. A caller that
        treats the empty set as a refutation converts "I do not know" into "I
        know it is wrong"; branch on emptiness explicitly.
    """
    notations: set[str] = set()
    for module_data in crawl_all_modules(project_dir).values():
        if not isinstance(module_data, dict):
            continue
        commands = module_data.get('commands', {})
        if not isinstance(commands, dict):
            continue
        for entry in commands.values():
            executable = _defensive_command_executable(entry)
            if not executable:
                continue
            notation = build_notation_for_executable(executable)
            if notation is not None:
                notations.add(notation)
    return frozenset(notations)


# =============================================================================
# Graph Traversal Helpers
# =============================================================================


def _apply_sibling_cross_links(
    deps_map: dict[str, list[str]],
    derived_by_name: dict[str, Any],
) -> None:
    """Add symmetric virtual-sibling edges to ``deps_map`` in-place.

    Every maven↔npm virtual-sibling pair must be cross-linked in both
    directions.  ``_split_to_virtual_modules`` records ``sibling_modules``
    symmetrically on both pair members, so iterating every module and adding
    its declared siblings yields symmetric edges for all pairs — including
    modules whose ``internal_dependencies`` came from the LLM-curated
    ``enriched.json`` branch.

    Args:
        deps_map: Mutable mapping of module name → sorted dependency list.
            Modified in-place; absent module entries are treated as empty.
        derived_by_name: Mapping of module name → derived module data dict.
            Used to validate that a sibling name actually exists as a module.
    """
    for mod_name, mod_data in derived_by_name.items():
        siblings = mod_data.get('virtual_module', {}).get('sibling_modules', [])
        if not siblings:
            continue
        augmented = set(deps_map.get(mod_name, []))
        for sibling in siblings:
            if sibling in derived_by_name and sibling != mod_name:
                augmented.add(sibling)
        deps_map[mod_name] = sorted(augmented)


# =============================================================================
# The derivation-resolver seam (Axis-C)
# =============================================================================
#
# Module-edge derivation is NOT core logic: there is no domain-neutral way to
# derive it (a Maven reactor derives edges from coordinates, a documentation tree
# from cross-document references, a Python package from imports). Core owns the
# merge, the provenance, and the traversal; each domain owns its own derivation
# behind the ``DerivationResolverBase`` extension point. See
# extension-api/standards/ext-point-derivation-resolver.md.

# Reserved producer ids for the two edge sources that are NOT resolver-derived.
# Every edge in every graph-family response carries a non-empty ``producers[]``,
# so neither source may go unstamped (the anti-vacuity provenance property).
_PRODUCER_DECLARED = 'declared'
_PRODUCER_SIBLING_CROSS_LINK = 'sibling-cross-link'

#: Prefix marking a note the DECLARED-WINS precedence branch appended, mirroring
#: the merge's own ``merge: `` prefix so a report reader can tell a core-side
#: discard from a resolver-side suppression.
_DECLARED_NOTE_PREFIX = 'declared: '


def _declared_dependencies(
    mod_name: str,
    mod_data: dict[str, Any],
    enriched_by_name: dict[str, dict[str, Any]],
) -> list[str] | None:
    """Return ``mod_name``'s DECLARED internal-dependency list, or ``None``.

    The single place that decides declaration precedence, shared by
    :func:`_derive_edges` (which uses a ``None`` result to gate lazy Maven
    enrichment) and :func:`_build_deps_and_producers` (which uses it to gate
    the resolved-edge branch) — the two sites disagreeing was the defect this
    helper closes.

    A declaration is a NON-EMPTY list, at BOTH sources. ``architecture init``
    seeds ``"internal_dependencies": []`` into every module's ``enriched.json``,
    so an empty container is indistinguishable from unset and cannot carry an
    assertion: it declares nothing and must not suppress derived edges. An
    explicit "this module has no internal dependencies" override, should one ever
    be needed, must arrive as a stated sentinel rather than by re-overloading the
    empty list.

    Precedence: ``enriched.json``'s LLM-curated ``internal_dependencies`` overlay
    wins over the crawl-time ``derived.json`` declaration. Returns the declared
    list sorted+deduped, or ``None`` when neither source carries a non-empty
    declaration.
    """
    enriched_declared = enriched_by_name.get(mod_name, {}).get('internal_dependencies')
    if enriched_declared:
        return sorted(set(enriched_declared))
    derived_declared = mod_data.get('internal_dependencies')
    if derived_declared:
        return sorted(set(derived_declared))
    return None


#: The third ``status`` value a resolver report can carry, beside ``ok`` and
#: ``error``: the resolver was discovered and reported, but the machine-local
#: ``derivation_resolvers`` binding kept it from running.
#:
#: Carried as a ``status`` VALUE rather than a separate ``dispatched`` boolean
#: because the report list is serialized as a uniform TOON array. A key present
#: on only some records is materialized as an empty cell on the others, so a
#: boolean would render a resolver that DID run as ``dispatched: ""`` beside a
#: sibling row reading ``false`` — which reads as "not dispatched", the exact
#: inversion this whole mechanism exists to prevent. It would also float the
#: column's position, since the TOON header takes first-occurrence key order
#: over an id-sorted list. Every report already carries ``status``, so encoding
#: the state there keeps the wire uniform and unambiguous.
STATUS_NOT_DISPATCHED = 'not_dispatched'


def count_dispatched(resolver_reports: list[dict[str, Any]]) -> int:
    """Count the resolvers that actually RAN, from their reports.

    ``resolver_count`` is the anti-vacuity discriminator every graph-family
    response carries: ``0`` means no resolver ran (an absence of capability),
    ``N`` means N ran and found what they found. That meaning only holds if the
    count excludes resolvers the machine-local configuration switched off — they
    appear in ``resolvers[]`` so the suppression is visible, but they did not
    run, and counting them would report an edge-derivation capability the
    envelope does not have.

    Only :data:`STATUS_NOT_DISPATCHED` excludes a report. Every other status —
    including ``error`` — counts, because an errored resolver DID run; it ran
    and failed, which is a different fact from never having been called.
    """
    return sum(1 for report in resolver_reports if report.get('status') != STATUS_NOT_DISPATCHED)


#: Note prefix marking a resolver the machine-local configuration switched off,
#: distinguishing an operator decision from a merge-side drop (``merge: ``) and
#: from a note the resolver itself returned.
_DISABLED_NOTE_PREFIX = 'configuration: '


def _partition_configured_resolvers(
    resolvers: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split discovered resolvers into those to dispatch and reports for the rest.

    The machine-local ``derivation_resolvers`` binding decides which discovered
    resolvers run in this checkout — resolver availability and cost depend on
    locally-installed tooling, so the same project can legitimately have a
    different active set on two machines. Absent configuration means ACTIVE, so
    an unconfigured project dispatches every discovered resolver.

    **A disabled resolver is REPORTED, never silently dropped.** It comes back as
    a ``status: not_dispatched``, ``edge_count: 0`` report carrying a ``configuration:`` note,
    because the seam's anti-vacuity property is exactly that a zero-edge answer
    explains itself: dropping the record instead would make "switched off by the
    operator" indistinguishable from "never registered", which is the vacuity
    this extension point exists to eliminate (see the contract's § "Suppression
    must be reported, never silent").

    A run-config store that cannot be read at all leaves EVERY resolver
    dispatched. Failing open is deliberate: the alternative — an unreadable store
    blanking the graph — is the zero-edge defect arriving as a configuration
    failure instead of a derivation one.

    Args:
        resolvers: Discovered ``{origin, id, module}`` records, sorted by id.

    Returns:
        An ``(enabled, disabled_reports)`` tuple preserving the input order.
    """
    try:
        from run_config import is_derivation_resolver_enabled, read_derivation_resolvers_section

        # ONE snapshot for the whole dispatch, not one store read per resolver.
        section = read_derivation_resolvers_section()
    except Exception:
        return resolvers, []

    enabled: list[dict[str, Any]] = []
    disabled_reports: list[dict[str, Any]] = []
    for record in resolvers:
        resolver_id = record.get('id', '')
        try:
            active = is_derivation_resolver_enabled(resolver_id, section)
        except Exception:
            active = True
        if active:
            enabled.append(record)
            continue
        disabled_reports.append(
            {
                'id': resolver_id,
                'edge_count': 0,
                # Discovered and reported, but never called. ``resolver_count``
                # counts dispatched resolvers only, so a fully disabled envelope
                # reads as "no resolver ran" — which is the truth, and what keeps
                # ``capabilities`` from promising an edge-derivation capability
                # the envelope does not have.
                'status': STATUS_NOT_DISPATCHED,
                'notes': [
                    f'{_DISABLED_NOTE_PREFIX}resolver disabled by the machine-local '
                    f'derivation_resolvers binding — it was discovered but not dispatched'
                ],
            }
        )
    return enabled, disabled_reports


def _derive_edges(
    derived_by_name: dict[str, dict[str, Any]],
    enriched_by_name: dict[str, dict[str, Any]],
    project_dir: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Derive module edges through the registered derivation resolvers.

    The single delegation point to the Axis-C seam: discovers every registered
    ``DerivationResolverBase`` implementor and merges their edge sets with
    provenance. This replaces the two hand-rolled coordinate joins that
    previously lived inline in :func:`get_module_graph` and
    :func:`_build_internal_deps_map` — the Maven join is now the Maven resolver.

    A resolver is a pure function of its arguments (no subprocess, no filesystem
    access), so the resolved dependency list is materialized HERE, before
    dispatch. Enrichment is paid ONLY for a module whose resolver edges can
    actually be consumed downstream: :func:`_build_deps_and_producers` discards
    a module's resolver-derived edges entirely once that module has a NON-EMPTY
    declared ``internal_dependencies`` (curated or crawl-time) — such a
    declaration wins — so materializing that module's dependency list via
    :func:`_enriched_dependencies` would spend a ``mvn dependency:tree`` run on
    output nothing reads. :func:`_declared_dependencies` is consulted first
    (shared with the consuming precedence check below), and only a module for
    which it returns ``None`` pays the lazy-enrichment cost; a declared
    module's dependency list is taken as-is from the cheap crawl (``derived``'s
    ``dependencies``, typically empty and unused as a resolver INPUT). Because
    the SAME helper gates both sites, the skip population and the discard
    population cannot drift: a module is enriched exactly when its derived edges
    are consumed. Treating an empty declaration as no declaration therefore
    widens both together — the extra enrichment produces edges that are now
    read, not compute-then-discard waste. A
    skipped module still resolves correctly as an edge TARGET for every other
    module, since coordinates (``group_id``/``artifact_id``) live in
    ``metadata``, not ``dependencies`` — the Maven resolver's coordinate map is
    built from every module's ``metadata`` regardless of which modules'
    ``dependencies`` were enriched.

    The extension-api import is deferred and guarded, matching the
    ``_maven_cmd_discover`` idiom in :func:`_enrich_maven_module_cached`:
    manage-architecture still loads in isolation, and an unavailable extension-api
    resolves to zero resolvers rather than an error.

    Returns:
        A ``(edges, resolver_reports)`` tuple. ``edges`` is a list of
        ``{'from', 'to', 'producers'}`` dicts where ``from`` depends on ``to``.
        ``resolver_reports`` is one ``{'id', 'edge_count', 'status', 'notes'}``
        record per DISCOVERED resolver — an EMPTY list means no resolver was
        registered, which is what makes a zero-edge answer non-vacuous. A record
        carrying ``status: not_dispatched`` was discovered and reported but not
        run (the machine-local binding switched it off), so it is excluded from
        ``resolver_count`` — see :func:`count_dispatched`.
    """
    try:
        from _derivation_merge import merge_resolver_edges
        from extension_discovery import discover_derivation_resolvers

        # The CALL belongs inside the guard, not just the imports:
        # discover_derivation_resolvers() performs its OWN deferred
        # ``from extension_base import DerivationResolverBase``, so an unavailable
        # script-shared path raises here rather than at the import lines above.
        # Outside the guard that would turn every graph-family verb into
        # status: error, contradicting the zero-resolver fallback documented above.
        resolvers = discover_derivation_resolvers()
    except ImportError:
        return [], []

    if not resolvers:
        return [], []

    resolvers, disabled_reports = _partition_configured_resolvers(resolvers)
    if not resolvers:
        return [], disabled_reports

    # Materialize the resolved dependency list so resolvers stay pure. Skip the
    # Maven enrich for a module carrying a non-empty declaration — its resolver
    # edges would be discarded by _build_deps_and_producers anyway.
    resolver_input: dict[str, dict[str, Any]] = {}
    for mod_name, mod_data in derived_by_name.items():
        module_view = dict(mod_data)
        if _declared_dependencies(mod_name, mod_data, enriched_by_name) is not None:
            module_view['dependencies'] = mod_data.get('dependencies') or []
        else:
            module_view['dependencies'] = _enriched_dependencies(mod_name, mod_data, project_dir)
        resolver_input[mod_name] = module_view

    edges, reports = merge_resolver_edges(resolvers, resolver_input, enriched_by_name)
    # Sorted by id so a disabled resolver lands where it would have run: the
    # report list stays byte-stable regardless of which resolvers are switched off.
    return edges, sorted(reports + disabled_reports, key=lambda report: report['id'])


def _declared_suppression_notes(
    mod_name: str,
    resolved_targets: list[str],
    resolved_producers: dict[tuple[str, str], list[str]],
) -> dict[str, str]:
    """Return one ``resolver_id → note`` entry per resolver a declaration discarded.

    A non-empty declaration replaces ``mod_name``'s resolver-derived edge set
    outright, so every resolver that contributed one of ``resolved_targets``
    loses that contribution. Each such resolver gets a note naming the module and
    the targets it derived, so the overwrite reaches the report instead of
    vanishing behind a confident ``status: ok`` / ``edge_count: N``.
    """
    targets_by_resolver: dict[str, list[str]] = {}
    for target in resolved_targets:
        for producer in resolved_producers.get((mod_name, target), []):
            targets_by_resolver.setdefault(producer, []).append(target)
    return {
        producer: (
            f'{_DECLARED_NOTE_PREFIX}discarded {len(targets)} derived edge(s) for module '
            f'{mod_name} — its non-empty declared internal_dependencies takes precedence: '
            f'{", ".join(sorted(targets))}'
        )
        for producer, targets in targets_by_resolver.items()
    }


def _build_deps_and_producers(
    project_dir: str,
    derived_by_name: dict[str, dict[str, Any]],
    enriched_by_name: dict[str, dict[str, Any]],
) -> tuple[dict[str, list[str]], dict[tuple[str, str], list[str]], list[dict[str, Any]]]:
    """Resolve every module's internal dependencies, with per-edge provenance.

    The SINGLE derivation path shared by :func:`get_module_graph` and
    :func:`_build_internal_deps_map` — the two call sites that each carried their
    own copy of the coordinate join before the resolver seam landed.

    Resolution order per module (the precedence branches are retained AHEAD of
    the resolver call — a curated or discovered NON-EMPTY declaration wins over a
    derived one; see :func:`_declared_dependencies` for why an empty one declares
    nothing):

    1. ``enriched.{X}.internal_dependencies`` (LLM-curated) → stamped
       ``declared``.
    2. ``derived.{X}.internal_dependencies`` (from discover) → stamped
       ``declared``.
    3. The resolver seam's derived edges → stamped with the contributing
       resolver ids.

    A declaration that wins DISCARDS that module's resolver-derived edges, so
    each contributing resolver's report gains a ``declared: ``-prefixed
    suppression note — the ADR-014 obligation that no discard is silent, and the
    same obligation the merge already honours with its ``merge: ``-prefixed notes.

    Symmetric virtual-sibling cross-linking then runs as post-resolution
    augmentation, and any edge it adds that no earlier source produced is stamped
    ``sibling-cross-link``. Every edge therefore carries a non-empty
    ``producers[]``.

    Returns:
        A ``(deps_map, producers_by_edge, resolver_reports)`` tuple. ``deps_map``
        maps each module to its sorted internal-dependency list.
        ``producers_by_edge`` maps each ``(module, dependency)`` pair to its
        sorted producer-id list. ``resolver_reports`` is the per-resolver report
        list from the merge.
    """
    edges, resolver_reports = _derive_edges(derived_by_name, enriched_by_name, project_dir)

    resolved_deps: dict[str, set[str]] = {}
    resolved_producers: dict[tuple[str, str], list[str]] = {}
    for edge in edges:
        pair = (edge['from'], edge['to'])
        resolved_deps.setdefault(edge['from'], set()).add(edge['to'])
        resolved_producers[pair] = list(edge.get('producers', []))

    deps_map: dict[str, list[str]] = {}
    producers_by_edge: dict[tuple[str, str], list[str]] = {}
    suppression_notes: dict[str, list[str]] = {}

    for mod_name, mod_data in derived_by_name.items():
        declared_deps = _declared_dependencies(mod_name, mod_data, enriched_by_name)
        declared = declared_deps is not None
        resolved_targets = sorted(resolved_deps.get(mod_name, set()))
        deps = declared_deps if declared_deps is not None else resolved_targets

        if declared and resolved_targets:
            notes = _declared_suppression_notes(mod_name, resolved_targets, resolved_producers)
            for producer, note in notes.items():
                suppression_notes.setdefault(producer, []).append(note)

        deps_map[mod_name] = deps
        for dep in deps:
            pair = (mod_name, dep)
            if declared:
                producers_by_edge[pair] = [_PRODUCER_DECLARED]
            else:
                producers_by_edge[pair] = resolved_producers.get(pair, [_PRODUCER_DECLARED])

    # Carry every declared-wins discard onto the report of the resolver that lost
    # the edges, so a declaration can never blank a resolver's contribution
    # silently.
    for report in resolver_reports:
        discarded = suppression_notes.get(report['id'])
        if discarded:
            report['notes'] = [*report['notes'], *discarded]

    # Post-resolution augmentation: symmetric virtual-sibling cross-linking.
    # See _apply_sibling_cross_links for the full rationale.
    _apply_sibling_cross_links(deps_map, derived_by_name)

    # Stamp whatever the augmentation added — an unstamped edge would be
    # producer-less, which the provenance contract forbids.
    for mod_name, deps in deps_map.items():
        for dep in deps:
            producers_by_edge.setdefault((mod_name, dep), [_PRODUCER_SIBLING_CROSS_LINK])

    return deps_map, producers_by_edge, resolver_reports


def _load_module_maps(
    project_dir: str,
    derived_by_name: dict[str, dict[str, Any]] | None,
    enriched_by_name: dict[str, dict[str, Any]] | None,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], list[str]]:
    """Resolve the derived/enriched module maps, loading only what is missing.

    Shared by :func:`get_module_graph` and :func:`_build_internal_deps_map`, both
    of which accept optional pre-loaded maps from a caller that already paid the
    I/O. When ``derived_by_name`` is supplied its key order is preserved as the
    module-name order.
    """
    if derived_by_name is None:
        module_names = iter_modules(project_dir)
        derived_by_name = {}
        for name in module_names:
            try:
                derived_by_name[name] = load_module_derived(name, project_dir)
            except DataNotFoundError:
                derived_by_name[name] = {}
    else:
        module_names = list(derived_by_name.keys())

    if enriched_by_name is None:
        enriched_by_name = {name: load_module_enriched_or_empty(name, project_dir) for name in module_names}

    return derived_by_name, enriched_by_name, module_names


def _build_internal_deps_map(
    project_dir: str = '.',
    *,
    derived_by_name: dict[str, dict[str, Any]] | None = None,
    enriched_by_name: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, list[str]], list[str], list[dict[str, Any]]]:
    """Build internal_dependencies mapping for all modules.

    Resolution order per module mirrors get_module_graph and is owned by
    :func:`_build_deps_and_producers` — the shared derivation path. The
    coordinate join that once lived inline here is now the Maven derivation
    resolver behind the Axis-C seam.

    Args:
        project_dir: Project directory path
        derived_by_name: Optional pre-loaded ``module_name → derived.json`` map.
            When supplied, the helper skips its per-module ``load_module_derived``
            calls and reuses the caller's already-loaded data. Module-name set
            is taken from this dict's keys (preserves caller's ordering).
        enriched_by_name: Optional pre-loaded ``module_name → enriched.json``
            map. When supplied, the helper skips its per-module
            ``load_module_enriched_or_empty`` calls.

    Returns:
        Tuple of (deps_map, module_names, resolver_reports). ``deps_map`` maps
        each module name to its list of internal dependency module names, sorted
        to guarantee deterministic traversal order. ``resolver_reports`` is the
        per-resolver report list every graph-family caller surfaces so a
        zero-edge answer is never vacuous — an EMPTY list means no resolver ran.
    """
    derived_by_name, enriched_by_name, module_names = _load_module_maps(project_dir, derived_by_name, enriched_by_name)
    deps_map, _producers, resolver_reports = _build_deps_and_producers(project_dir, derived_by_name, enriched_by_name)
    return deps_map, module_names, resolver_reports


def get_module_path(source: str, target: str, project_dir: str = '.') -> tuple[list[str] | None, list[dict[str, Any]]]:
    """BFS shortest path from source to target over internal_dependencies edges.

    Edge semantics: a directed edge exists from M to N iff N appears in M's
    internal_dependencies. The path therefore walks the "depends on" relation:
    each successor in the returned list is a direct dependency of its predecessor.

    Args:
        source: Starting module name
        target: Destination module name
        project_dir: Project directory path

    Returns:
        A ``(path, resolver_reports)`` tuple. ``path`` is the shortest path
        [source, ..., target] as a list of module names, or None when target is
        unreachable from source; when source == target it is [source].
        ``resolver_reports`` is the per-resolver provenance list the caller
        surfaces so an unreachable answer is never vacuous — an EMPTY list means
        no resolver ran, so there were no edges to walk in the first place.

    Raises:
        ModuleNotFoundInProjectError: If source or target is not a known module
    """
    deps_map, module_names, resolver_reports = _build_internal_deps_map(project_dir)

    if source not in deps_map:
        raise ModuleNotFoundInProjectError(f'Module not found: {source}', module_names)
    if target not in deps_map:
        raise ModuleNotFoundInProjectError(f'Module not found: {target}', module_names)

    if source == target:
        return [source], resolver_reports

    visited: set[str] = {source}
    queue: deque[tuple[str, list[str]]] = deque([(source, [source])])
    while queue:
        current, path = queue.popleft()
        for neighbor in deps_map.get(current, []):
            if neighbor == target:
                return [*path, neighbor], resolver_reports
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, [*path, neighbor]))
    return None, resolver_reports


def get_module_neighbors(
    module_name: str, depth: int, project_dir: str = '.'
) -> tuple[list[str], list[dict[str, Any]]]:
    """N-hop neighborhood of a module over internal_dependencies edges.

    Args:
        module_name: Starting module
        depth: Hop count. 0 returns just the module itself; values above
            NEIGHBORS_DEPTH_CAP are clamped to the cap.
        project_dir: Project directory path

    Returns:
        A ``(neighbors, resolver_reports)`` tuple. ``neighbors`` is the sorted
        list of module names reachable within `depth` hops, including the
        starting module, excluding modules that are not part of the project.
        ``resolver_reports`` is the per-resolver provenance list the caller
        surfaces so a lone-module answer is never vacuous — an EMPTY list means
        no resolver ran.

    Raises:
        ValueError: If depth is negative
        ModuleNotFoundInProjectError: If module_name is not a known module
    """
    if depth < 0:
        raise ValueError(f'depth must be >= 0, got {depth}')
    if depth > NEIGHBORS_DEPTH_CAP:
        depth = NEIGHBORS_DEPTH_CAP

    deps_map, module_names, resolver_reports = _build_internal_deps_map(project_dir)

    if module_name not in deps_map:
        raise ModuleNotFoundInProjectError(f'Module not found: {module_name}', module_names)

    visited: set[str] = {module_name}
    frontier: set[str] = {module_name}
    for _ in range(depth):
        next_frontier: set[str] = set()
        for node in frontier:
            for neighbor in deps_map.get(node, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    next_frontier.add(neighbor)
        if not next_frontier:
            break
        frontier = next_frontier
    return sorted(visited), resolver_reports


def get_module_impact(module_name: str, project_dir: str = '.') -> tuple[list[str], list[dict[str, Any]]]:
    """Transitive reverse-dependency closure of a module.

    Returns every module Y such that `module_name` is in the transitive closure
    of Y's internal_dependencies. The starting module itself is excluded from
    the result.

    Args:
        module_name: Module name whose impact set should be computed
        project_dir: Project directory path

    Returns:
        An ``(impact, resolver_reports)`` tuple. ``impact`` is the sorted list of
        module names that transitively depend on module_name.
        ``resolver_reports`` is the per-resolver provenance list the caller
        surfaces so an empty impact set is never vacuous — an EMPTY list means no
        resolver ran, so nothing could have depended on the module.

    Raises:
        ModuleNotFoundInProjectError: If module_name is not a known module
    """
    deps_map, module_names, resolver_reports = _build_internal_deps_map(project_dir)

    if module_name not in deps_map:
        raise ModuleNotFoundInProjectError(f'Module not found: {module_name}', module_names)

    rev: dict[str, list[str]] = {name: [] for name in module_names}
    for mod, deps in deps_map.items():
        for dep in deps:
            if dep in rev:
                rev[dep].append(mod)

    impact: set[str] = set()
    queue: deque[str] = deque(rev.get(module_name, []))
    while queue:
        current = queue.popleft()
        if current == module_name or current in impact:
            continue
        impact.add(current)
        queue.extend(rev.get(current, []))
    return sorted(impact), resolver_reports
