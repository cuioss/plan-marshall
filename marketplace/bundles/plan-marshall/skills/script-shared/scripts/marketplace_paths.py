# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Shared marketplace path resolution.

Provides centralized path discovery for marketplace bundles and plugin cache.
Used by generate_executor.py, scan-marketplace-inventory.py, and other scripts
that need to locate marketplace infrastructure.

Resolution follows a SINGLE uniform cwd/worktree-relative rule (see ADR-002):
``set_base_dir()`` override (file_ops) → ``PLAN_BASE_DIR`` env override → walk
up from the current working directory to the nearest ancestor containing a
``.plan/local`` directory. There is no per-phase branch and no sideways
resolution indirection — phases 1-4 resolve to the main checkout because the
working directory IS main, and phase-5+ resolve to the pinned worktree because
the working directory is pinned there. The single deliberate exception mechanism
is ``resolve_main_anchored_path`` (below), which always resolves to the main
checkout for the bounded exception set — ``merge.lock``,
``run-configuration.json``, ``lessons-learned``, ``merge-queue.json``,
``harness/``, ``plans/NO_PLAN/build-results`` — every other resolution is
cwd-relative. One further class is neither: a verb HANDED the tree it must act
on resolves against THAT tree. ``--project-dir`` names it explicitly, and
``--plan-id`` names it by record — a ``materialized`` plan carries its
``worktree_path`` in the plan record, while a plan with no worktree falls back to
the caller's own checkout, where record and walk-up agree. That class is
target-anchored, not main-anchored — the ``git-workflow`` ``commit`` verb writes
its ``kind=change`` row to ``{target_tree}/.plan/work/change-ledger.jsonl``
through it, which is what lets a verb run from another checkout record into the
target's file — so it neither widens the set above nor adds a second
main-anchored resolver. With ``orchestrator.use_worktree`` on, the orchestrator store is
reached through the shared ledger worktree ``worktrees/_orchestrator``, whose
location is NAMED through that same resolver without joining the resident set —
the same standing as ``plans/{plan_id}``.

Distinct from the per-repo main-anchored exception above is the machine-global
home-root tier: ``home_root()`` returns a single ``~/.plan-marshall`` directory
(overridable via ``PLAN_MARSHALL_HOME``) shared across every checkout on the
machine. Where ``resolve_main_anchored_path`` anchors per-repo shared state to
one repository's main checkout, ``home_root()`` anchors machine-wide state
(build-queue.json, credentials/) to the host — it is not repo-scoped and does
not depend on git resolution.
"""

import os
import subprocess
from pathlib import Path
from typing import Any, TypeGuard

# The target/context resolver. This module DELEGATES to it rather than
# re-deriving the cascade: ``resolve_target`` is the single implementation of
# "which target is active, and which tier said so", and keeping a second copy
# of the walk here is what let the two readers disagree in the first place. The
# import direction is one-way — ``target_context`` imports nothing from this
# module — so there is no cycle, and its deferred ``platform_runtime`` import
# stays deferred for the same bootstrap-path reason documented there.
#
# ``PLAN_DIR_NAME`` is defined in ``target_context`` (it composes the
# ``marshal.json`` locate walk) and re-exported here, because a dozen readers
# import it from this module. One definition, two documented import surfaces.
from target_context import (
    MARKETPLACE_ROOT_ENV,
    PLAN_DIR_NAME,
    SOURCE_FALLBACK,
    default_target,
    resolve_target,
)
from target_context import (
    detect_target_from_env as _resolve_detect_target_from_env,
)


def resolve_home() -> Path:
    """Resolve the user home directory, with a fallback for restricted envs.

    ``Path.home()`` raises ``RuntimeError`` when it cannot determine the home
    directory — minimal containers and CI runners without ``HOME`` set are the
    common triggers. Several module-level constants in this area (and in the
    provider scripts that import them) call the home resolver at *import* time,
    so an unguarded ``Path.home()`` failure crashes the whole import chain
    before any script logic runs. Fall back to ``$HOME`` (when set) or
    ``/nonexistent`` so import always succeeds. A shared directory such as
    ``/tmp`` is not an option: another user could plant the credentials and
    caches that are read from below it. Every module-level home resolution in
    this area routes through this single helper rather than calling
    ``Path.home()`` directly.
    """
    try:
        return Path.home()
    except RuntimeError:
        return Path(os.environ.get('HOME') or '/nonexistent')


# Central configuration: ``PLAN_DIR_NAME`` is imported from ``target_context``
# above, which is its single definition.

# Trailing segment of the worktree container, ``<base>/worktrees``. The SINGLE
# definition, imported by every builder that composes that path rather than
# re-spelled at each one.
#
# The builders anchor on DIFFERENT bases by design — ``file_ops.get_worktree_root``
# on the cwd-relative ``get_base_dir()`` (ADR-002), the ``census`` verb on the
# main-anchored root — so they cannot be collapsed into one function. The SEGMENT
# is the only thing they genuinely share, and duplicating a scalar across two
# anchors is what makes a re-spelling silently divergent: the census would then
# scan a path nothing writes to and publish ``coverage: complete`` with
# ``population: 0``, a false zero indistinguishable from a machine holding no
# worktree-resident plan. Naming it once means a change to the spelling moves both
# builders or neither.
WORKTREES_DIRNAME = 'worktrees'

# Reserved key of the shared orchestrator ledger worktree, ``<main>/.plan/local/
# worktrees/_orchestrator`` — the SINGLE definition. It names a NON-plan tree that
# lives under the same worktree container as the plan worktrees, and ``PLAN_ID_RE``
# (``^[a-z][a-z0-9-]*$``) cannot produce it because of the leading underscore, so
# no plan id can ever collide with it. The underscore is the collision guarantee,
# not the skip mechanism: every enumeration of the container's children skips the
# tree through :func:`is_orchestrator_worktree_dir`, never through plan-id
# validation happening to reject the name.
ORCHESTRATOR_WORKTREE_KEY = '_orchestrator'


def is_orchestrator_worktree_dir(path: str | Path) -> bool:
    """Return whether ``path`` names the reserved shared orchestrator ledger worktree.

    The single predicate every worktree-root enumeration calls to skip the
    reserved tree, instead of re-spelling the ``_orchestrator`` literal. The test
    is name equality of the final path component against
    ``ORCHESTRATOR_WORKTREE_KEY``; the path is not required to exist.
    """
    return Path(path).name == ORCHESTRATOR_WORKTREE_KEY


# The plan-less sentinel — the single canonical definition. Its literal
# uppercase spelling is deliberate: it is visually unmistakable against real
# kebab-case plan ids, and it CANNOT be produced by ``PLAN_ID_RE``, so no real
# plan can ever collide with it.
#
# It lives HERE, in the pure-stdlib script-shared foundation, rather than in
# ``input_validation`` — because ``file_ops`` needs it and ``file_ops`` must
# import cleanly on the BOOTSTRAP path, where only ``script-shared``,
# ``ref-toon-format`` and ``tools-file-ops`` are on ``sys.path`` and
# ``tools-input-validation`` is NOT. ``input_validation`` re-exports it (the
# validator carve-out is still that module's contract), so the constant has one
# definition and two documented import surfaces.
NO_PLAN_SENTINEL = 'NO_PLAN'


def names_real_plan(plan_id: str | None) -> TypeGuard[str]:
    """Return whether ``plan_id`` names an actual plan (not absent, not the sentinel).

    The single predicate every "does this build belong to a plan?" guard reads.
    It exists because ``NO_PLAN_SENTINEL`` is TRUTHY: once the build CLI resolves
    an absent ``--plan-id`` to the sentinel, a bare ``if plan_id`` guard goes
    vacuous and starts treating a plan-less build as plan-bound — enrolling it in
    the shared build queue, writing into a ``NO_PLAN`` work log, or resolving a
    footprint for a plan that does not exist. Naming the check once keeps that
    reasoning in one place instead of at every guard site.

    The sentinel remains a routing / ledger VALUE — ``plan_id or
    NO_PLAN_SENTINEL`` is still the correct idiom where a row or a wire field
    must never be null. This predicate is its complement: the guard for the code
    paths that need a real plan DIRECTORY or store.

    Declared as a ``TypeGuard[str]`` so the positive branch also narrows away
    the ``None``, which is what the inline expression it replaced did for free.
    """
    return bool(plan_id) and plan_id != NO_PLAN_SENTINEL


MARKETPLACE_BUNDLES_PATH = 'marketplace/bundles'
# ``CLAUDE_DIR`` is retained ONLY as the global/project ``.claude`` settings
# anchor (Gap 1 territory) and to compose the Claude-default fallback roots
# below. It is no longer a project-local-SKILL or deployed-bundle discovery
# anchor — project-local-skill root resolution routes through
# ``get_project_skill_roots()`` and deployed-bundle discovery routes through
# ``get_bundle_cache_roots()``, both backed by the platform-runtime layout op.
CLAUDE_DIR = '.claude'
# ``PLUGIN_CACHE_SUBPATH`` is no longer a standalone Claude-only discovery
# anchor: live deployed-bundle discovery flows through the layout op
# (``get_bundle_cache_roots()``). It survives ONLY to compose the Claude-default
# fallback root used when no runtime is resolvable.
PLUGIN_CACHE_SUBPATH = 'plugins/cache/plan-marshall'


# Fallback ``runtime.target`` identifier used when no target can be resolved
# (no env signal, no readable ``runtime.target``). The fallback and its
# ``'claude'`` bootstrap sentinel now live in ``target_context``, the single
# resolver this module delegates to — ``_default_runtime_target`` below is the
# delegating entry point rather than a second place the default is chosen.
def _default_runtime_target() -> str:
    """Return the registry's default runtime target identifier.

    Thin delegation to :func:`target_context.default_target`, kept under this
    name because callers and tests bind to it. See that function for why the
    value is derived from ``platform_runtime._DEFAULT_TARGET`` rather than
    repeated here.
    """
    return default_target()


# Fallback project-local-skill root used when the platform-runtime layout op
# cannot be reached (no marshal.json, no marketplace tree, import failure).
# This is the Claude default — every supported environment that lacks a
# resolvable runtime is a Claude checkout.
_DEFAULT_SKILL_ROOTS = ('.claude/skills',)

# Per-process memoisation cache for the resolved project-local-skill roots.
# The active target is fixed by marshal.json for the lifetime of a process, so
# the layout op is invoked at most once — the documented mitigation for the
# subprocess/import hop on hot config/manifest paths.
_SKILL_ROOTS_CACHE: tuple[str, ...] | None = None

# Fallback deployed-bundle cache root used when the platform-runtime layout op
# cannot be reached. This is the Claude default — every supported environment
# that lacks a resolvable runtime is a Claude checkout.
_DEFAULT_BUNDLE_CACHE_ROOTS = (str(resolve_home() / CLAUDE_DIR / PLUGIN_CACHE_SUBPATH),)

# Per-process memoisation cache for the resolved deployed-bundle cache roots.
_BUNDLE_CACHE_ROOTS_CACHE: tuple[str, ...] | None = None


# =============================================================================
# Project-local-skill root resolution (routes through platform-runtime)
# =============================================================================
# The single home for "where do project-local skills live per target" is the
# platform-runtime ``layout skill-roots`` operation. Consumers that scan for
# ``project:`` skills (finalize-steps, recipes, verify-steps, domain-attachable
# skills) MUST route through ``get_project_skill_roots()`` rather than
# hardcoding ``.claude/skills`` — that literal is now a Claude-only anchor owned
# by ``claude_runtime.py``.


def detect_target_from_env() -> str | None:
    """Detect the runtime target from platform-injected environment variables.

    Public shared entry point for the platform-env target contract, delegating
    to :func:`target_context.detect_target_from_env` so the env tier has one
    implementation. Antigravity injects ``ANTIGRAVITY_AGENT=1`` into every
    subprocess; OpenCode injects ``OPENCODE=1`` (its only ambient signal); Claude
    Code injects ``CLAUDE_CODE_SESSION_ID``. These ambient signals resolve the
    target before any config or filesystem probe, eliminating the
    chicken-and-egg problem on first run.

    Returns:
        Target string (``'antigravity'``, ``'opencode'`` or ``'claude'``),
        or ``None`` when no platform env signal is present.
    """
    return _resolve_detect_target_from_env()


def _detect_target_from_env() -> str | None:
    """Detect the runtime target from platform-injected environment variables.

    Backward-compatible thin wrapper over :func:`detect_target_from_env`.
    Retained because existing callers and tests bind to the private name; new
    code MUST import the public entry point instead. It is a wrapper over the
    public entry point, NOT a duplicate of the env tier: the tier itself lives
    in ``target_context`` and both names here reach it.
    """
    return detect_target_from_env()


def _read_runtime_target() -> str:
    """Return the active runtime target, resolved by the shared resolver.

    Thin delegation to :func:`target_context.resolve_target`, which owns the
    whole cascade:

    1. **Env signal** — ``ANTIGRAVITY_AGENT`` → ``'antigravity'``,
       ``OPENCODE`` → ``'opencode'``,
       ``CLAUDE_CODE_SESSION_ID`` → ``'claude'``.
    2. **Config** — ``runtime.target`` from the nearest ``.plan/marshal.json``.
    3. **Default** — :func:`default_target` (``'claude'``).

    What changed is not the cascade but the FAILURE HANDLING. The single
    ``except (OSError, ValueError): return _default_runtime_target()`` this
    function used to carry answered a parse failure with the very same default
    its no-``runtime.target`` and no-``marshal.json`` paths returned, so an
    unreadable ``marshal.json`` and an absent one were indistinguishable. The
    resolver reports which of the four fall-through conditions applied, so a
    caller that needs to tell "there is no config" from "the config could not
    be read" reads :func:`target_context.resolve_target` directly instead of
    this answer-only projection of it.
    """
    return resolve_target()['target']


def _find_skills_root() -> Path | None:
    """Locate the deployed ``skills/`` root by walking ancestors of this file.

    Delegates to the shared walk (``marketplace_bundles.resolve_skills_root``),
    which recognises BOTH deployed shapes: a nested tree, where an ancestor named
    ``skills`` sits beside a bundle manifest, and the FLAT tree OpenCode and
    Antigravity deploy, where every skill is ``{root}/skills/{bundle}-{skill}``
    and no bundle marker exists at all. Before this delegation the flat probe
    answered ``None`` for a complete OpenCode install, so every layout op fell
    back to the Claude default root and the caller's answer was about the wrong
    harness.

    Returns ``None`` rather than raising: every caller here has a documented
    default to fall back to.
    """
    from marketplace_bundles import resolve_skills_root

    try:
        return resolve_skills_root(Path(__file__))
    except RuntimeError:
        return None


def _ensure_layout_libs() -> None:
    """Put the layout op's own libraries on ``sys.path`` through the shared bootstrap.

    The library resolution — nested ``skills/{lib}/scripts`` and flat
    ``skills/{bundle}-{lib}/scripts`` — belongs to ``skill_bootstrap``; re-spelling
    it here is how this module stayed nested-only while the deployed tree was flat.
    """
    from skill_bootstrap import bootstrap_skill_libraries

    bootstrap_skill_libraries(Path(__file__), ('ref-toon-format', 'platform-runtime'))


def _invoke_layout_op(target: str, method_name: str = 'layout_skill_roots') -> tuple[str, ...] | None:
    """Call a platform-runtime layout op for ``target`` and parse its ``roots``.

    Imports the platform-runtime scripts in-process (no executor dependency),
    instantiates the target's ``Runtime`` subclass **through the router's own
    registration block** so this module never names a runtime class or
    enumerates targets, calls the op named by ``method_name``
    (``layout_skill_roots`` or ``layout_bundle_cache_root``), and parses the
    ``roots`` list out of the op's TOON. Returns ``None`` on any resolution
    failure so the caller can fall back to the module's default roots.
    """
    try:
        _ensure_layout_libs()
        from platform_runtime import _make_runtime
        from toon_parser import parse_toon

        # An unregistered target resolves to the default target's runtime. This
        # is deliberately NOT what the router does — the router rejects an
        # unregistered target with ``unknown_target`` and stops — because a
        # layout lookup has no error channel: its callers get a root list or this
        # module's own default, nothing else. Resolving the default runtime here
        # yields the same roots that default carries (pinned by the lockstep
        # test), so the two paths agree on the ANSWER while differing in how they
        # reach it. The router reads ``_DEFAULT_TARGET`` in its OWN fallback
        # situations — an omitted ``--target``, and a marshal.json that is absent
        # or carries no ``runtime.target`` — none of which is this one.
        runtime: Any = _make_runtime(target) or _make_runtime(_default_runtime_target())
        parsed = parse_toon(getattr(runtime, method_name)())
    except Exception:
        return None

    roots = parsed.get('roots') if isinstance(parsed, dict) else None
    if isinstance(roots, list) and roots:
        return tuple(str(r) for r in roots)
    return None


def _invoke_settings_op(scope: str, target: str | None = None) -> Path | None:
    """Resolve the settings BASE directory for ``scope`` via the runtime's op.

    Calls the active target's ``permission_settings_path(scope)`` — the
    platform-runtime permission-settings op — and returns the parent of the
    resolved settings FILE: the settings-base directory the ``global`` and
    ``project`` scopes of :func:`get_base_path` name. On Claude that is
    ``~/.claude`` and ``./.claude`` respectively; a target without permission
    settings files (OpenCode) declines with ``RuntimeError``, which lands here
    as ``None``. Returns ``None`` on any resolution failure so the caller can
    fall back to the Claude-default anchor — the same defensive posture as
    :func:`_invoke_layout_op`. Imports the runtime scripts in-process (no
    executor dependency).

    Args:
        scope: ``'global'`` or ``'project'``.
        target: An explicitly resolved target, consulted instead of the ambient
            cascade. ``None`` keeps the ambient resolution, which is what every
            pre-existing caller means.
    """
    try:
        _ensure_layout_libs()
        from platform_runtime import _make_runtime

        # The same shared-resolution rule as _invoke_layout_op: an unregistered
        # target resolves the default runtime, and the default carries the same
        # settings base the router's own fallback would.
        runtime: Any = _make_runtime(target if target is not None else _read_runtime_target()) or _make_runtime(
            _default_runtime_target()
        )
        resolved = runtime.permission_settings_path(scope)
    except Exception:
        return None
    return Path(resolved).parent


def get_project_skill_roots() -> tuple[str, ...]:
    """Return the project-local-skill discovery root(s) for the active target.

    Routes through the platform-runtime ``layout skill-roots`` op, memoised per
    process. On Claude this is ``('.claude/skills',)``; on OpenCode it is the
    multi-root list mirroring the executor's discovery order. Falls back to the
    Claude default when no runtime is resolvable (no marshal.json, no
    marketplace tree, or an import failure) so build/test environments without a
    configured runtime keep working.

    The returned roots are typically relative project-local paths (or
    ``~``-anchored user-global paths on OpenCode), but a target with a
    configuration-directory override derives a root beneath it and returns that,
    so a caller must assume neither form. Callers resolve each against the relevant
    base directory and probe in list order (first match wins).
    """
    global _SKILL_ROOTS_CACHE
    if _SKILL_ROOTS_CACHE is not None:
        return _SKILL_ROOTS_CACHE

    roots = _invoke_layout_op(_read_runtime_target())
    _SKILL_ROOTS_CACHE = roots if roots is not None else _DEFAULT_SKILL_ROOTS
    return _SKILL_ROOTS_CACHE


def get_bundle_cache_roots() -> tuple[str, ...]:
    """Return the deployed-bundle (plugin-cache) discovery root(s) for the target.

    Routes through the platform-runtime ``layout bundle-cache-root`` op,
    memoised per process. On Claude this is the single
    ``~/.claude/plugins/cache/plan-marshall`` cache root; on OpenCode it is the
    config-directory skill root the target DEPLOYS to
    (``~/.config/opencode/skills``, or the ``$OPENCODE_CONFIG_DIR`` /
    ``$XDG_CONFIG_HOME`` override) — discovery-only skill roots are not deploy
    roots and are not returned. Falls back to the Claude default when no runtime
    is resolvable.

    Callers probe the returned roots in list order (first existing match wins),
    expanding ``~`` in each. They are normally absolute, but a target with a
    configuration-directory override derives a root beneath it and returns that,
    so a caller must not assume absoluteness.
    """
    global _BUNDLE_CACHE_ROOTS_CACHE
    if _BUNDLE_CACHE_ROOTS_CACHE is not None:
        return _BUNDLE_CACHE_ROOTS_CACHE

    roots = _invoke_layout_op(_read_runtime_target(), 'layout_bundle_cache_root')
    _BUNDLE_CACHE_ROOTS_CACHE = roots if roots is not None else _DEFAULT_BUNDLE_CACHE_ROOTS
    return _BUNDLE_CACHE_ROOTS_CACHE


def _bundle_cache_roots_for(target: str) -> tuple[str, ...]:
    """Return the deployed-bundle cache roots for an EXPLICITLY named ``target``.

    The unmemoised, target-addressed counterpart of
    :func:`get_bundle_cache_roots`. A caller that has already resolved its
    target (an executor verb going through ``target_context.resolve_context``)
    must resolve the cache for THAT target, not for whatever the ambient
    cascade happens to say on this machine — otherwise ``--target opencode``
    would still consult the Claude cache. The memoised no-arg form stays the
    entry point for callers that have no target in hand, so the process-wide
    cache is untouched for the many readers that never resolve one.
    """
    roots = _invoke_layout_op(target, 'layout_bundle_cache_root')
    return roots if roots is not None else _DEFAULT_BUNDLE_CACHE_ROOTS


def _first_existing_bundle_cache_root(target: str | None = None) -> Path | None:
    """Return the first deployed-bundle cache root that exists on disk, else None.

    Args:
        target: An explicitly resolved target whose cache roots are consulted
            instead of the memoised ambient ones. ``None`` keeps the ambient
            resolution every pre-existing caller relies on.
    """
    roots = _bundle_cache_roots_for(target) if target is not None else get_bundle_cache_roots()
    for root in roots:
        candidate = Path(root).expanduser()
        if candidate.is_dir():
            return candidate
    return None


def agent_instructions_filename() -> str:
    """Return the agent-instructions filename for the active target.

    The project agent-instructions file is a per-target runtime fact: Claude
    Code reads ``CLAUDE.md``, OpenCode reads ``AGENTS.md``, Antigravity reads
    ``AGENTS.md`` — the same mapping the runtime classes' doc-residency
    classification carries. Resolved per process like the layout ops; falls
    back to the Claude default when no runtime target resolves. Single source
    for the filename, consumed by ``determine_mode``'s rule-file lists and
    the steward's architecture-setup wizard.
    """
    return 'AGENTS.md' if _read_runtime_target() in ('opencode', 'antigravity') else 'CLAUDE.md'


#: The lines by which ``CLAUDE.md`` imports ``AGENTS.md`` (Claude Code's ``@path`` import).
_AGENTS_IMPORT_LINES = ('@AGENTS.md', '@./AGENTS.md')


def expand_agents_import(text: str, instructions_path: Path) -> str:
    """Return *text* with its ``@AGENTS.md`` import line replaced by that file's content.

    Claude Code expands the import when it loads ``CLAUDE.md``. Every other reader
    of the file sees the bare line, so a reader that judges what ``CLAUDE.md`` says
    expands it here. Only a line holding the import alone, outside a code fence, is
    expanded. With no ``AGENTS.md`` beside *instructions_path* the text is returned
    unchanged.

    Raises:
        OSError, UnicodeDecodeError: ``AGENTS.md`` exists but cannot be read.
    """
    imported = instructions_path.with_name('AGENTS.md')
    if instructions_path.name == imported.name or not imported.is_file():
        return text
    lines = text.splitlines(keepends=True)
    fenced = False
    for index, line in enumerate(lines):
        if line.strip().startswith(('```', '~~~')):
            fenced = not fenced
        elif not fenced and line.rstrip() in _AGENTS_IMPORT_LINES:
            content = imported.read_text(encoding='utf-8')
            lines[index] = content if content.endswith('\n') else f'{content}\n'
    return ''.join(lines)


def _resolve_skill_root(root: str, base: Path) -> Path:
    """Resolve a single layout-op root string against ``base``.

    ``~``-anchored roots (OpenCode user-global) and absolute roots resolve
    independently of ``base``; relative roots resolve under ``base``.
    """
    expanded = Path(root).expanduser()
    if expanded.is_absolute():
        return expanded
    return base / root


def resolve_project_skill_path(rel_subpath: str, base: Path | None = None) -> Path:
    """Resolve a project-local-skill subpath against the active target's roots.

    Probes each project-local-skill root in priority order (first existing
    match wins) for ``{root}/{rel_subpath}`` under ``base`` (defaulting to the
    current working directory). Returns the first path that exists on disk, or
    — when none exists — the path under the FIRST (highest-priority) root, so
    the caller gets a deterministic non-existent path to report.

    Args:
        rel_subpath: Subpath beneath a skill root, e.g.
            ``"sync-harnesses/SKILL.md"``.
        base: Project root to resolve relative roots against; defaults to cwd.

    Returns:
        The resolved path (first existing match, else the highest-priority
        candidate).
    """
    anchor = base if base is not None else Path.cwd()
    roots = get_project_skill_roots()
    first_candidate: Path | None = None
    for root in roots:
        candidate = _resolve_skill_root(root, anchor) / rel_subpath
        if first_candidate is None:
            first_candidate = candidate
        if candidate.exists():
            return candidate
    # No root matched; return the highest-priority candidate for reporting.
    assert first_candidate is not None  # get_project_skill_roots is never empty
    return first_candidate


def iter_project_skill_dirs(base: Path | None = None) -> list[Path]:
    """Return every project-local-skill directory across the active target's roots.

    Iterates each project-local-skill root (in priority order) and collects the
    immediate child directories of each root that exists. A skill name present
    under more than one root is yielded once per root in which it appears, in
    root priority order, so a higher-priority root's copy is encountered first.

    Args:
        base: Project root to resolve relative roots against; defaults to cwd.

    Returns:
        A list of skill directory ``Path`` objects (may be empty when no root
        exists on disk).
    """
    anchor = base if base is not None else Path.cwd()
    dirs: list[Path] = []
    for root in get_project_skill_roots():
        root_dir = _resolve_skill_root(root, anchor)
        if not root_dir.is_dir():
            continue
        for child in sorted(root_dir.iterdir()):
            if child.is_dir():
                dirs.append(child)
    return dirs


# =============================================================================
# Uniform cwd-relative plan-root resolver
# =============================================================================
# This primitive lives here (in script-shared, the foundation bundle) and is
# imported by tools-file-ops/file_ops.py. Do NOT duplicate it — the lesson
# from PR #160 review was to consolidate, not maintain parallel copies.


def _find_plan_root_from_cwd() -> Path | None:
    """Walk up from the current working directory to the nearest ancestor
    containing a ``.plan/local`` directory and return that ancestor.

    This is the single uniform cwd-relative discovery step (ADR-002). It finds
    the FIRST ancestor whose ``<ancestor>/.plan/local`` directory exists, so a
    working directory inside a materialized-but-not-yet-populated worktree (no
    ``.plan/local`` yet) falls back to the nearest enclosing ancestor that does
    have one — during the move-in window that is still the main checkout. There
    is no sideways resolution; every path is found by walking up from cwd.

    Returns:
        The ancestor directory containing ``.plan/local``, or ``None`` when no
        ancestor of the current working directory contains one.
    """
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / PLAN_DIR_NAME / 'local').is_dir():
            return candidate
    return None


# =============================================================================
# Main-anchored resolution — THE single sanctioned exception (ADR-002)
# =============================================================================
# Every OTHER resolver in the codebase is uniform cwd-relative
# (``_find_plan_root_from_cwd`` above, ``file_ops.get_base_dir``), with one
# further class that is neither: a verb HANDED the tree it must act on resolves
# against that tree (``--project-dir`` explicitly, or a ``materialized`` plan's
# recorded ``worktree_path``) — target-anchored, not main-anchored, and not a
# walk-up. The function below is the ONE deliberate MAIN-ANCHORED exception: it
# resolves to the MAIN checkout's ``.plan/local`` regardless of caller cwd. The
# resolution logic was lifted verbatim from ``merge_lock.py``'s private
# ``_resolve_main_lock_path`` / ``_main_checkout_root`` so all cross-session
# shared state shares one mechanism instead of proliferating ad-hoc
# git-common-dir copies.


def _override_is_set() -> bool:
    """Return True when file_ops has a ``set_base_dir()`` override installed.

    The ``import file_ops`` is deferred (in-function) on purpose:
    ``marketplace_paths`` is imported BY ``file_ops``, so a module-top import
    here would create a circular import.
    """
    import file_ops

    return getattr(file_ops, '_BASE_DIR_OVERRIDE', None) is not None


def base_dir_override_active() -> bool:
    """Return whether a base-dir override is installed by env var or by test hook.

    The single named predicate for "the caller has redirected plan-marshall's
    runtime-state root", covering both spellings: the ``PLAN_BASE_DIR``
    environment variable and ``file_ops.set_base_dir()``. A main-anchored
    resolver checks the override branch first — the override directory stands in
    for the main checkout's ``.plan/local`` — so this exists to be *called*
    rather than re-spelled as a disjunction at each site. It is currently read by
    :func:`resolve_main_anchored_path`, :func:`main_anchored_store_owns_bundle`,
    ``_lessons_io.resolve_lesson_store`` and ``_invariants._main_repo_root``;
    that list is what it covers today, not a claim that no other spelling of the
    condition can exist.

    Returns:
        ``True`` when ``PLAN_BASE_DIR`` is set to a non-empty value or a
        ``set_base_dir()`` override is installed; ``False`` otherwise.
    """
    return bool(os.environ.get('PLAN_BASE_DIR')) or _override_is_set()


def _main_checkout_root() -> Path:
    """Return the MAIN checkout root via ``git rev-parse --git-common-dir``.

    The common dir is main's ``.git`` directory even when invoked from a linked
    worktree (a worktree's ``.git`` is a file, but the common dir always points
    at main); its parent is the main checkout root.

    Raises:
        RuntimeError: when git cannot resolve the common dir (not a repo).
    """
    try:
        result = subprocess.run(
            ['git', 'rev-parse', '--git-common-dir'],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f'cannot resolve main checkout via git common dir: {exc}') from exc
    # ``--path-format=absolute`` (Git >= 2.31) is intentionally NOT passed so the
    # resolver works on older Git (e.g. 2.25 on Ubuntu 20.04 LTS). Without it,
    # ``--git-common-dir`` returns an absolute path from a linked worktree but a
    # cwd-relative ``.git`` from the main checkout — resolve() only when the path
    # is not already absolute to avoid a redundant syscall.
    common_dir = Path(result.stdout.strip())
    if not common_dir.is_absolute():
        common_dir = common_dir.resolve()
    # The common dir is <main-root>/.git; its parent is the main checkout root.
    return common_dir.parent


def main_checkout_root() -> Path:
    """Return the MAIN checkout root — public thin wrapper over ``_main_checkout_root``.

    Exposes the git-common-dir main-checkout resolution as a public symbol so
    callers that need to stamp a holder's originating project (e.g. build-queue
    holders under the machine-global ``home_root()`` tier) can name the main
    checkout without reaching a private symbol.

    Raises:
        RuntimeError: when git cannot resolve the common dir (not a repo).
    """
    return _main_checkout_root()


# =============================================================================
# Machine-global home-root tier
# =============================================================================
# Distinct from the per-repo main-anchored exception above: ``home_root()`` is a
# single host-wide directory shared across every checkout on the machine, the
# home for non-entry-shaped machine-wide state (build-queue.json, credentials/).
# It is NOT repo-scoped and does not depend on git resolution.


def home_root() -> Path:
    """Return the machine-global plan-marshall home root.

    Resolves to ``$PLAN_MARSHALL_HOME`` when set, otherwise ``~/.plan-marshall``.
    This is the single host-wide anchor for machine-global state shared across
    every checkout on the machine — distinct from ``resolve_main_anchored_path``,
    which anchors per-repo shared state to one repository's main checkout.
    """
    return Path(os.environ.get('PLAN_MARSHALL_HOME') or (resolve_home() / '.plan-marshall'))


def ensure_home_root() -> Path:
    """Create the machine-global home root with ``0o700`` permissions.

    ``Path.mkdir(mode=...)`` applies the mode only to the leaf directory it
    creates — a home root materialized as a *parent* (``parents=True`` on a
    child path) or via a mode-less ``mkdir`` gets umask-default permissions,
    leaving machine-global state world-listable. Every first-touch creator of
    ``home_root()`` routes through this helper instead: it creates the root
    with ``0o700`` and repairs the mode when the directory already exists with
    a wider one. ``home_root()`` itself stays a pure resolver.
    """
    root = home_root()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (root.stat().st_mode & 0o777) != 0o700:
        os.chmod(root, 0o700)
    return root


def resolve_main_anchored_path(subpath: str | Path) -> Path:
    """Resolve ``subpath`` under the MAIN checkout's ``.plan/local``, cwd-independent.

    This is THE single sanctioned main-anchored exception resolver (ADR-002).
    It is the ONLY mechanism that resolves to the main checkout regardless of
    cwd; every other resolution is uniform cwd-relative, save the target-anchored
    class (a verb HANDED the tree it must act on — ``--project-dir``, or a
    ``materialized`` plan's recorded ``worktree_path``) which resolves against
    that tree rather than against either anchor. New
    cross-session shared state MUST route through this function rather than
    re-implementing git-common-dir resolution. The bounded set of main-RESIDENT
    corpora is exactly: ``merge.lock``, ``run-configuration.json``,
    ``lessons-learned``, ``merge-queue.json``, ``harness/``,
    ``plans/NO_PLAN/build-results``
    (the plan-less build's results, which belong to no worktree — see
    ``file_ops.get_build_results_dir``). (Machine-global state such as
    ``build-queue.json`` and ``credentials/`` is NOT in this set — it anchors to
    the host-wide ``home_root()`` tier, not a repository's main checkout.) The
    orchestrator store is NOT in this set either: with ``orchestrator.use_worktree``
    off it resolves on the git-tracked, cwd-relative config tier via
    ``file_ops.get_tracked_config_dir``.

    Beyond those residents, this function is also how main's slot is NAMED for
    state that does not live there: ``plans/{plan_id}``, the plan directory that
    MOVES between main and its worktree (ADR-002). It is not a sixth resident
    corpus — but the question "where is main's slot for this plan?" is
    main-anchored, and both sides of it route here rather than carrying private
    git-common-dir copies. ``integrate_into_main.py`` resolves that subpath as
    the move-back DESTINATION it writes, and ``git-workflow.py``'s
    ``worktree-remove`` move-back guard resolves the same subpath (plus a scan of
    ``archived-plans/``) to confirm the write happened before destroying the
    worktree. One writer and one reader of one path, derived by one call. With
    ``orchestrator.use_worktree`` on, the shared ledger worktree's location
    ``worktrees/_orchestrator`` is named here the same way (by
    ``orchestrator_worktree.orchestrator_worktree_path``) — still a name, not a
    resident corpus.

    Resolution precedence:

      1. Test override — when ``PLAN_BASE_DIR`` is set or ``file_ops`` carries a
         ``set_base_dir()`` override, that directory IS the main-checkout
         ``.plan/local`` stand-in, so the result is ``<base>/subpath``. This
         preserves every existing ``PLAN_BASE_DIR``-based test in every consumer.
      2. Production — ``git rev-parse --git-common-dir`` resolves main's ``.git``
         even from a linked worktree; its parent is the main checkout root, so
         the result is ``<main-root>/.plan/local/subpath``.

    Args:
        subpath: Path under the main checkout's ``.plan/local`` to resolve.
            An empty string resolves to the ``.plan/local`` base itself.

    Returns:
        The absolute path to ``subpath`` anchored under the main checkout's
        ``.plan/local``.

    Raises:
        RuntimeError: in the production branch when git cannot resolve the
            common dir (not a repo and no override set).
    """
    # 1. Honour the test override exactly as file_ops.get_base_dir does. Under
    #    an override or PLAN_BASE_DIR, that directory stands in for the
    #    main-checkout .plan/local, so the subpath lives directly under it. The
    #    file_ops import is deferred — see _override_is_set's docstring.
    if base_dir_override_active():
        import file_ops

        return file_ops.get_base_dir() / subpath

    # 2. Production: resolve the MAIN checkout via the git common dir, which
    #    points at main's .git even from a linked worktree.
    main_root = _main_checkout_root()
    return main_root / PLAN_DIR_NAME / 'local' / subpath


def main_anchored_store_owns_bundle(bundle: str) -> bool:
    """Return whether the main-anchored store repo owns ``bundle``'s source tree.

    Repo ownership is the filesystem existence of
    ``{main_checkout_root}/marketplace/bundles/{bundle}`` — the store repo owns a
    bundle exactly when it carries that bundle's source directory. This is the
    ownership predicate the manage-lessons cross-repo wrong-store guard consults
    before allocating a lesson into the (ADR-002 main-anchored) lessons store.

    A test override short-circuits to ``True`` (guard-satisfied): when
    ``PLAN_BASE_DIR`` is set or ``file_ops`` carries a ``set_base_dir()``
    override, the override directory stands in for the main-checkout
    ``.plan/local`` and is not a real marketplace tree, so every override-based
    test keeps passing without tripping the guard.

    Args:
        bundle: Bundle name parsed from a ``bundle:skill[:script]`` component
            notation (e.g. ``plan-marshall``).

    Returns:
        ``True`` when an override is active OR the resolved main checkout owns the
        bundle's source directory; ``False`` otherwise.

    Raises:
        RuntimeError: in the production branch when git cannot resolve the main
            checkout (not a repo and no override set).
    """
    # Reject invalid bundle names before any path construction. An empty string
    # would resolve to the bundles directory itself (which exists, incorrectly
    # returning True), and pathlib silently discards the left-hand operand when
    # the right-hand side is an absolute path or contains a separator — either of
    # which could bypass the ownership guard. The current-/parent-directory
    # references '.' and '..' also resolve to existing directories (the bundles
    # dir itself and marketplace/ respectively), so they must be rejected too. A
    # valid bundle is a single simple directory name with no path separators and
    # no traversal segment.
    if not bundle or bundle in ('.', '..') or '/' in bundle or '\\' in bundle:
        return False

    if base_dir_override_active():
        return True

    main_root = _main_checkout_root()
    return (main_root / MARKETPLACE_BUNDLES_PATH / bundle).is_dir()


def get_temp_dir(subdir: str) -> Path:
    """Get temp directory under the cwd-relative ``.plan/temp/{subdir}``.

    temp/ stays alongside the runtime state resolved by the uniform cwd rule so
    each worktree keeps its own isolated temp and the existing
    ``Edit(.plan/**)`` permission keeps covering it.

    Resolution precedence: ``PLAN_BASE_DIR`` override (tests) → cwd walk-up to
    the nearest ``.plan/local`` ancestor → relative ``.plan/temp`` fallback.
    """
    env_dir = os.environ.get('PLAN_BASE_DIR')
    if env_dir:
        return Path(env_dir) / 'temp' / subdir
    root = _find_plan_root_from_cwd()
    if root is not None:
        return root / PLAN_DIR_NAME / 'temp' / subdir
    return Path(PLAN_DIR_NAME) / 'temp' / subdir


def safe_relative_path(path: Path) -> str:
    """Return path relative to cwd if possible, otherwise absolute path."""
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def find_marketplace_path(marketplace_root: Path | None = None) -> Path | None:
    """Find ``marketplace/bundles`` directory using a three-step resolution order.

    Resolution order (highest priority first):

    1. Explicit ``marketplace_root`` parameter — used as the anchor when caller
       provides an absolute path. The function returns
       ``marketplace_root / 'marketplace/bundles'`` if that directory exists.
    2. ``PM_MARKETPLACE_ROOT`` environment variable — same anchor semantics as
       the explicit parameter, but sourced from the environment.
    3. cwd walk-up — probes ``Path.cwd()`` and each ancestor for the standard
       ``marketplace/bundles`` layout. Under the uniform cwd rule (ADR-002) the
       working directory IS main (phases 1-4) or the pinned worktree (phase-5+),
       so the source tree is found by walking up from cwd; there is no
       sideways resolution indirection.

    Args:
        marketplace_root: Optional explicit override. When provided, takes
            precedence over the env var and cwd discovery. Must point at a
            directory that contains ``marketplace/bundles``.

    Returns:
        Path to ``marketplace/bundles`` if any branch resolves, otherwise None.
    """
    # Branch 1: explicit override
    if marketplace_root is not None:
        candidate = Path(marketplace_root) / MARKETPLACE_BUNDLES_PATH
        if candidate.is_dir():
            return candidate
        return None

    # Branch 2: environment variable
    env_root = os.environ.get('PM_MARKETPLACE_ROOT')
    if env_root:
        candidate = Path(env_root) / MARKETPLACE_BUNDLES_PATH
        if candidate.is_dir():
            return candidate
        return None

    # Branch 3: cwd walk-up resolution
    # The source marketplace/bundles tree lives at whichever checkout the
    # working directory is in — main (phases 1-4) or the pinned worktree
    # (phase-5+). Walk up from cwd to the nearest ancestor that contains
    # marketplace/bundles (ADR-002 uniform cwd rule).
    cwd = Path.cwd().resolve()
    for candidate_root in (cwd, *cwd.parents):
        candidate = candidate_root / MARKETPLACE_BUNDLES_PATH
        if candidate.is_dir():
            return candidate

    return None


def get_plugin_cache_path(target: str | None = None) -> Path | None:
    """Get the deployed-bundle cache path if it exists.

    Routes through the platform-runtime ``layout bundle-cache-root`` op
    (memoised for the ambient target) and returns the first cache root that
    exists on disk, or ``None`` when none is materialized.

    Args:
        target: An explicitly resolved target whose cache root is consulted
            instead of the memoised ambient one. ``None`` keeps the ambient
            resolution, which is what every pre-existing caller means.
    """
    return _first_existing_bundle_cache_root(target)


def _env_anchor_is_last_resort(target: str | None) -> bool:
    """Return whether the ambient ``PM_MARKETPLACE_ROOT`` anchor may outrank target resolution.

    ``PM_MARKETPLACE_ROOT`` is a LAST-RESORT override, not a co-equal input.
    It promotes itself above the deployed-bundle cache for the marketplace-aware
    scopes only when NOTHING else has declared the context:

    * an explicit ``--target`` was supplied (``target is not None``), or
    * a target was resolved from the env tier or from ``runtime.target`` in
      ``marshal.json``.

    Only when neither holds — an unmanaged checkout with no env signal and no
    declared ``runtime.target`` — is the ambient anchor the last remaining
    signal, and it keeps the anchor-promoting behaviour it has always had.

    This rule governs only whether the env var outranks the deployed-bundle
    cache in a :func:`get_base_path` call that passes no ``marketplace_root``.
    It does not stop :func:`find_marketplace_path` from consulting the env var
    ahead of the cwd walk-up when marketplace discovery runs.

    Args:
        target: The target the caller resolved, or ``None`` when it resolved
            none explicitly.

    Returns:
        ``True`` when the env anchor is the last remaining signal.
    """
    if not os.environ.get(MARKETPLACE_ROOT_ENV):
        return False
    if target is not None:
        return False
    return resolve_target()['target_source'] == SOURCE_FALLBACK


def get_base_path(scope: str = 'auto', marketplace_root: Path | None = None, target: str | None = None) -> Path:
    """Determine base path based on scope.

    Args:
        scope: Discovery scope. Valid values:
            - 'auto': tries marketplace first, then plugin-cache (default)
            - 'marketplace': force marketplace context
            - 'plugin-cache': force plugin cache context
            - 'cache-first': tries plugin-cache first, then marketplace (executor default)
            - 'global': the settings base for the user-global scope, resolved
              through the runtime's permission-settings op (``~/.claude`` on
              Claude; the Claude-default anchor when no runtime resolves)
            - 'project': the settings base for the project-local scope, resolved
              through the runtime's permission-settings op (``./.claude`` on
              Claude; the Claude-default anchor when no runtime resolves)
        marketplace_root: Optional explicit override forwarded to
            :func:`find_marketplace_path`. Honored for the marketplace-aware
            scopes (``auto``, ``marketplace``, ``cache-first``); ignored for
            ``plugin-cache``, ``global``, and ``project`` scopes whose targets
            are not anchored on the marketplace root. See
            :func:`find_marketplace_path` for the full three-step resolution
            order (explicit param → ``PM_MARKETPLACE_ROOT`` env var →
            cwd walk-up).
        target: The runtime target this call operates under, for the scopes
            whose resolution is target-dependent (``cache-first`` and
            ``plugin-cache`` cache legs, ``global``, ``project``). A caller that
            has already resolved its target — an executor verb going through
            :func:`target_context.resolve_context` — passes it here so those legs
            resolve for THAT target instead of the ambient cascade's answer.
            ``None`` keeps the ambient resolution every pre-existing caller
            means. Passing a target is also what demotes the
            ``PM_MARKETPLACE_ROOT`` anchor to a last-resort override — an
            already-resolved target is a declared context, so a configured
            machine no longer lets the env var pin the marketplace scope ahead
            of the cache; see :func:`_env_anchor_is_last_resort`.

    Returns:
        Path to the bundles directory (or .claude for global/project scope)

    Raises:
        FileNotFoundError: If requested context is not available
        ValueError: If scope is invalid
    """
    # An explicit anchor must outrank the plugin cache for ``cache-first`` (and
    # ``auto``) scopes. Without this, callers that pass
    # ``marketplace_root=<worktree>`` (e.g. generate_executor.py running inside
    # an isolated worktree) would silently regenerate the executor against the
    # cached main checkout because cache-first short-circuits on the first cache
    # hit. The explicit parameter is the anchor; the ``PM_MARKETPLACE_ROOT``
    # environment variable is the last-resort fallback and only counts as an
    # explicit anchor while nothing else has declared the context.
    explicit_anchor = marketplace_root is not None or _env_anchor_is_last_resort(target)

    if scope == 'auto':
        if explicit_anchor:
            # An explicit anchor short-circuits on the marketplace and raises
            # without cache fallback, preserving the explicit-anchor contract.
            marketplace = find_marketplace_path(marketplace_root=marketplace_root)
            if marketplace:
                return marketplace
            raise FileNotFoundError(
                f'Explicit marketplace anchor did not resolve to {MARKETPLACE_BUNDLES_PATH}. '
                f'Set --marketplace-root or PM_MARKETPLACE_ROOT to a directory containing '
                f'{MARKETPLACE_BUNDLES_PATH}.'
            )
        marketplace = find_marketplace_path(marketplace_root=marketplace_root)
        if marketplace:
            return marketplace
        cache = get_plugin_cache_path(target)
        if cache:
            return cache
        raise FileNotFoundError(
            f'Neither {MARKETPLACE_BUNDLES_PATH} nor a deployed-bundle cache '
            f'({", ".join(_bundle_cache_roots_for(target) if target else get_bundle_cache_roots())}) found. '
            f'Run from marketplace repo root or ensure the plugin is installed.'
        )

    if scope == 'cache-first':
        if explicit_anchor:
            # Skip the cache and resolve from the explicit anchor first.
            marketplace = find_marketplace_path(marketplace_root=marketplace_root)
            if marketplace:
                return marketplace
            raise FileNotFoundError(
                f'Explicit marketplace anchor did not resolve to {MARKETPLACE_BUNDLES_PATH}. '
                f'Set --marketplace-root or PM_MARKETPLACE_ROOT to a directory containing '
                f'{MARKETPLACE_BUNDLES_PATH}.'
            )
        cache = get_plugin_cache_path(target)
        if cache:
            return cache
        marketplace = find_marketplace_path(marketplace_root=marketplace_root)
        if marketplace:
            return marketplace
        raise FileNotFoundError(
            f'Neither a deployed-bundle cache '
            f'({", ".join(_bundle_cache_roots_for(target) if target else get_bundle_cache_roots())}) '
            f'nor {MARKETPLACE_BUNDLES_PATH} found. '
            f'Ensure plugin is installed or run from marketplace repo.'
        )

    if scope == 'marketplace':
        marketplace = find_marketplace_path(marketplace_root=marketplace_root)
        if marketplace:
            return marketplace
        raise FileNotFoundError(f'{MARKETPLACE_BUNDLES_PATH} directory not found')

    if scope == 'plugin-cache':
        cache = get_plugin_cache_path(target)
        if cache:
            return cache
        raise FileNotFoundError(
            f'Deployed-bundle cache not found: '
            f'{", ".join(_bundle_cache_roots_for(target) if target else get_bundle_cache_roots())}'
        )

    if scope == 'global':
        base = _invoke_settings_op('global', target)
        if base is not None:
            return base
        return Path.home() / CLAUDE_DIR

    if scope == 'project':
        base = _invoke_settings_op('project', target)
        if base is not None:
            return base
        return Path.cwd() / CLAUDE_DIR

    raise ValueError(f'Invalid scope: {scope}')
