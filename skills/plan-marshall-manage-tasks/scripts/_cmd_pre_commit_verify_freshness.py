#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Pre-commit verify-freshness command handler for manage-tasks.py.

Closes the necessary-vs-sufficient gap between ``loop-exit-guard``
(queue-empty proof) and the pre-push state (worktree-actually-verified
proof). The command answers a single deterministic question:

    Does the unified change-ledger contain a ``kind=build`` entry with
    ``status == 'success'`` whose ``worktree_sha`` equals the CURRENT
    working-tree currency hash?

That question is only worth asking when a build was necessary in the first
place. Build necessity is NOT re-derived here: the gate consults the single
build/no-build authority (``extension_base.should_execute_build``, the
``manage-config build-decision`` verb) with NO canonical command — it asks the
plan-wide "does anything in this footprint need a build?" question and MUST NOT
pick a representative command. A ``not_necessary`` verdict returns ``exempt``
carrying the verdict's own ``reason`` verbatim, so the gate never invents a
reason vocabulary of its own; a ``build`` verdict falls through to the ledger
scan below unchanged. See ADR-004 § "Amendment: ``build-decision`` is the sole
build/no-build authority".

A ``kind=build`` entry is stamped by the executor dispatch boundary after every
build-EXECUTING invocation, carrying the truthful build ``status`` (``success``
/ ``error`` / ``timeout`` / ``killed`` / ``unknown``) and the working-tree
``worktree_sha`` captured at build time. ``unknown`` is the boundary's verdict
for an exit-0 dispatch whose payload carried no wrapper-claimable status; like
every other non-``success`` member of the vocabulary it never satisfies the
``status == 'success'`` match below, so an unreadable payload fails the gate
closed instead of minting a false-fresh row. The boundary predicate is a conjunction -- a notation
under a ``build-*`` skill AND the build-executing subcommand (``run``) -- so a
query verb under a build wrapper, and a bare ``--help`` dispatch carrying no
subcommand, stamp NO row. That narrowing is what this gate depends on: a query
exits 0 without building anything, so a row stamped for it would make the scan
below answer ``fresh`` for a working tree that was never built.
The gate recomputes the current working-tree sha and
looks for a matching successful build entry. Matching on ``status`` rather than
``exit_code`` is load-bearing: the build wrapper exits 0 on timeout (the
outcome is modeled in its stdout TOON, not the exit code), so an ``exit_code``
predicate would launder a build that never finished into a false ``fresh``.
A row lacking ``status`` never matches — the gate fails closed to ``stale``.
The scan stays **tier-agnostic and plan-agnostic**: it never filters on
``plan_id``, so an orchestrator-driven global-tier build recorded under the
``NO_PLAN`` sentinel satisfies the gate exactly as a plan-scoped build does. It
is **neither notation-blind nor scope-blind**, and those are the two deliberate
narrowings. Matching on ``kind``/``status``/``worktree_sha`` alone asserts that a
row EXISTS; it never asks whether the row is evidence of a build THIS project
performs, nor whether that build actually COVERED the change. Both gaps produced
real false-greens — a row naming a build the project has no module for, and a
single-directory 573-test run standing for a whole-tree change while two
whole-tree runs against the same sha had timed out and failed. Every row that
clears the primary predicate is therefore cross-checked on both dimensions:
against the build notations the project's architecture resolves to, and against
the canonical + scope the row itself records. See :mod:`_freshness_crosscheck`
for the two three-valued verdicts, the joint selection, the union rule that credits several rows at one
sha, the split fail-direction, and the recorded refusal of a doc-only carve-out. Both checks remain build-TOOL-agnostic: a
Maven/Gradle/npm build satisfies the gate whenever the architecture resolves that
notation and its recorded canonical and scope cover the change.

The matched evidence is NAMED in the decision record — the row's ``notation``,
its position in the ledger, its ``plan_id`` and its timestamp — so a reader can
see WHICH row satisfied the gate instead of taking the verdict on trust. That
alone converts a silent wrong-reason pass into a visible one, independently of
whether the cross-check could be performed.

**A matching hash is not the same claim as a matching TREE.** The row is hashed
against the tree the wrapped build ran in — from the `--project-dir` the wrapper
builds in, or else through the same shared plan-context resolver this gate
resolves — and it records
both the root it hashed and the tree hash it captured BEFORE the build ran. So the
gate matches on three facts, not one: the currency hash, the root the row was
hashed against, and the dispatch hash equalling the completion hash. A row hashed
against another root is a green for another tree (`worktree_root_mismatch`); a
row whose dispatch hash differs from its completion hash describes a build that
rewrote the tree while it ran, or that a concurrent edit slipped inside, so its
green is about the rewritten tree and not the one it started from
(`worktree_rewritten_by_build`). Both are refusals that NAME their cause and the
rows they rejected, never a ``stale`` with no explanation. The pair is read by
PRESENCE: a row carrying no such KEY records nothing about the tree — the legacy
shape — and is matched on its completion hash, while a row carrying the key with
a ``null`` records a capture that FAILED, and that never matches, because a
failed capture cannot be shown to describe this tree.

The primitive is the *working-tree* currency, NOT the committed ``HEAD``. This
is a pre-commit gate: at gate time the plan's edits are still uncommitted, so a
``git rev-parse HEAD`` primitive would match trivially regardless of any
uncommitted change between build and gate (a false-positive ``fresh``). The
working-tree sha folds in the staged + unstaged + untracked-not-ignored state,
so an uncommitted edit after a clean-tree build changes the sha and the gate
correctly reports ``stale``.

Outcomes:

- ``exempt`` (+ the verdict's ``reason``) — the build-decision verdict is
                     ``not_necessary``: no build was ever required for this
                     footprint, so no ``kind=build`` entry could legally exist
                     and none is demanded. The short-circuit fires BEFORE the
                     ledger scan and forwards the authority's own reason text.
                     ``exempt`` is a PASSING verdict — a consumer may proceed on
                     it — but it is a DISTINCT member, never ``fresh``, because
                     the two rest on structurally different bases: ``fresh``
                     asserts that a build observed this exact tree, while
                     ``exempt`` asserts only that no build was owed and nothing
                     was examined. A consumer therefore cannot admit an
                     unexamined tree by branching on ``fresh`` alone, and it
                     records WHICH basis it passed on. Per ADR-019 obligation 3
                     the evidence-absent state carries its own member and is
                     never promoted into the clean one; ADR-009 rejects the
                     alternative of keeping the shared token and reporting the
                     basis only as a side field, because the machine-readable
                     verdict every consumer branches on would be unchanged.
- ``fresh``        — one or more ``kind=build`` entries with ``status ==
                     'success'`` and a matching ``worktree_sha`` exist AND are
                     citable on BOTH cross-check dimensions: either one entry
                     covers this change alone, or several entries at the same
                     sha between them perform every analysis the change
                     requires, each at an adequate scope. Successful builds
                     covering this change have been observed against the
                     current on-disk state, so the gate is permitted to pass.
                     ``contributing_rows`` names every entry the verdict rests
                     on, and the scalar evidence fields name the first of them.
                     ``notation_cross_check`` records whether the evidence was
                     ``corroborated`` or merely ``unverified`` and
                     ``scope_cross_check`` whether it was ``covered`` or merely
                     ``undetermined`` — neither pair is ever folded, so a pass on
                     unaudited evidence is legible as such, and ``row_scopes``
                     names what each candidate row actually recorded.
- ``stale``        — the ledger has entries but none is citable: either none is a
                     successful build against the current working-tree sha, or
                     every such build names a notation this project's
                     architecture does not resolve, or the attributable rows and
                     the covering rows are disjoint. The gate MUST fail closed. The
                     verdict carries a ``reason`` naming WHY, because the routes
                     need different remedies and this gate must not assert a
                     cause it did not establish: ``worktree_mutated`` /
                     ``build_tree_unrecorded`` /
                     ``build_error`` / ``build_timeout`` / ``build_killed`` /
                     ``build_indeterminate`` (see ``_stale_reason`` below), the
                     tree-identity refusals ``worktree_root_mismatch`` /
                     ``worktree_rewritten_by_build`` /
                     ``worktree_root_unreadable`` /
                     ``worktree_dispatch_hash_unreadable`` (see
                     ``_refusal_route`` below), plus
                     ``notation_unrelated`` / ``notation_absent`` /
                     ``build_scope_narrow`` /
                      ``build_scope_unreadable_for_whole_tree_change`` /
                     ``no_row_both_attributable_and_adequate`` from the
                     cross-check. A cross-check refusal also carries
                     ``missing_analyses``: the required analyses no citable row
                     performed at an adequate scope, which is what to run. It is
                     empty on three routes — an underivable requirement, an
                     unimportable analysis vocabulary, and the
                     whole-tree-unreadable one, where the refusal rests on a scope
                     nobody could read rather than on an analysis nobody ran.
- ``undecidable``  — no positive freshness proof can be established. Two
                     sub-reasons: ``no_registry`` (the ledger file is absent or
                     empty) and ``head_unresolvable`` (the working-tree sha
                     cannot be computed — a non-git directory or a repo with no
                     commit). The gate MUST fail closed in both cases.

The full failure-mode contract — including the ``--force`` orchestrator
escape and the cross-references to phase-5-execute Step 12a and
phase-6-finalize ``push`` — is documented in
``marketplace/bundles/plan-marshall/skills/manage-tasks/SKILL.md`` §
"Pre-Commit Verify Freshness".
"""

from collections.abc import Callable
from pathlib import Path

from _freshness_crosscheck import (
    CORROBORATED,
    COVERED,
    REASON_REQUIRED_COVERAGE_UNKNOWN,
    RequiredCoverage,
    cross_check_candidates,
    freshness_inputs_for_composition,
    parse_row_scope,
    quality_gate_declaration_hint,
    row_scope_remedy_hint,
)
from _ledger_core import (
    KIND_BUILD,
    read_entries,
    resolve_ledger_path,
)
from file_ops import WorktreeResolutionError, resolve_plan_context
from worktree_sha import compute_worktree_sha

# Per observed build ``status``, the ``stale`` reason and the remedy sentence.
#
# The gate's PASS/FAIL behaviour does not consult this table at all — only
# ``status == 'success'`` ever permits the gate, and every entry below is a
# refusal. What the table decides is what the refusal SAYS, and that is not
# cosmetic: the caller acts on it. A build that timed out and a build the harness
# killed both need "the tree is fine, the build did not finish"; a build that
# genuinely failed needs "fix the code"; and a killed build must NOT be
# blind-retried, which is the opposite of what the historical single message
# prescribed for all four.
_STALE_BY_STATUS: dict[str, tuple[str, str]] = {
    'error': (
        'build_error',
        'The most recent build against this working-tree state FAILED. The tree '
        'was observed; the build reported errors. Fix the reported failures and '
        're-run the build.',
    ),
    'timeout': (
        'build_timeout',
        'The most recent build against this working-tree state TIMED OUT — it '
        'exceeded its own outer budget and was terminated by this stack. It is '
        'NOT a failing build and NOT evidence of a code defect: no verdict was '
        'ever reported. Re-run the build, and diagnose the budget if it recurs.',
    ),
    'killed': (
        'build_killed',
        'The most recent build against this working-tree state was EXTERNALLY '
        'KILLED — externally killed, not flaky, do not blind-retry. It is NOT a '
        'failing build and NOT a timeout: no budget fired and no verdict was '
        'reported. Establish why the build was killed before re-running it.',
    ),
    'unknown': (
        'build_indeterminate',
        'The most recent build against this working-tree state reported an '
        'INDETERMINATE outcome — the dispatch boundary could not read a verdict '
        'from it. It supports no conclusion in either direction and must not be '
        'read as a pass or as a failure. Re-run the build to obtain a readable '
        'verdict.',
    ),
}

_STALE_MUTATED = (
    'worktree_mutated',
    'No kind=build entry of ANY status was stamped against this working-tree '
    'state, so no build has observed it — the worktree has been mutated since '
    'the last observed build. Re-dispatch a build before retrying.',
)

_STALE_UNRECORDED = (
    'build_tree_unrecorded',
    'The NEWEST build-class dispatch recorded NO tree hash at all, so its row can '
    'never match any tree — and re-running the build reproduces the same '
    'unrecorded row. Either the tree it was building would not resolve (the '
    "plan's worktree metadata, or the resolver), or that tree's currency hash "
    'could not be computed (an unresolvable HEAD — a non-git directory, or a repo '
    'with no commit). Establish which of the two applies, then re-dispatch.',
)

# ---------------------------------------------------------------------------
# Tree identity — the row must describe THIS tree, not merely carry its hash
# ---------------------------------------------------------------------------
#
# A row's `worktree_sha` matches the gate's recomputed sha, which proves the
# CONTENT matched at hash time. It does not prove the build ran in this tree:
# two checkouts of the same content hash identically, and a row written against
# another root then reads as a green for the wrong tree. The recorder therefore
# names the root it hashed, and the two hashes it captured, and the gate
# compares that record with its own resolution here.

#: The `kind=build` field naming the root the row's hash was computed against.
_ROOT_FIELD = 'worktree_root'

#: The `kind=build` field naming the tree hash captured BEFORE the build ran.
_DISPATCH_SHA_FIELD = 'worktree_sha_at_dispatch'

# Row-verdict vocabulary for the two tree-identity dimensions. `unrecorded` is
# the LEGACY state — the KEY IS ABSENT, which is what every row written before
# the pair existed carries — and it matches, with no mismatch claim. `unreadable`
# is a key that IS PRESENT but is not a non-empty string, an explicit `null`
# included, and it never matches: a fact the writer tried and failed to establish
# cannot be shown to describe this tree, and a failed capture is precisely the
# case where a mid-build rewrite would be invisible.
_UNRECORDED = 'unrecorded'
_SAME = 'same'
_DIFFERENT = 'different'
_UNREADABLE = 'unreadable'

_STALE_ROOT_MISMATCH = (
    'worktree_root_mismatch',
    'The successful build row was hashed against a DIFFERENT tree root, so its '
    "green describes another tree. Re-dispatch the build against this plan's "
    'tree.',
)

_STALE_REWRITTEN_BY_BUILD = (
    'worktree_rewritten_by_build',
    'The build changed the tree it was building: the tree hash it recorded at '
    'dispatch differs from the one at completion, so its success describes the '
    'rewritten tree rather than the one it started from. Commit the rewrite and '
    're-run the build.',
)

_STALE_ROOT_UNREADABLE = (
    'worktree_root_unreadable',
    'A writer that could not capture the tree root records the field as null, while a writer '
    'that recorded NOTHING about the tree omits the key instead — that absence is the legacy '
    "shape this gate admits. Re-dispatch the build against this plan's tree; if a fresh row "
    'still records an unreadable root, the capture itself is failing, so fix the tree the build '
    "is dispatched against (the plan's worktree metadata, or the --project-dir it names).",
)

_STALE_DISPATCH_HASH_UNREADABLE = (
    'worktree_dispatch_hash_unreadable',
    'A successful build row for this working-tree state records a dispatch tree '
    'hash that cannot be read, so the row cannot be shown to describe a tree that '
    'was stable across the build. Re-dispatch the build.',
)

#: The tree-identity refusal routes, ONE ordered registry: each entry carries the
#: reason, its message and the verdict pair that selects it. Routing, precedence
#: and message lookup all read this tuple, so a route added here is wired
#: everywhere at once — and no route can name a message that no routing rule can
#: produce (which is what a separately-maintained message table allowed, and what
#: would have turned a missing entry into a StopIteration at the gate).
#: A root mismatch wins over a rewrite: the row is then about another tree
#: entirely, and naming the rewrite would describe a tree this gate never asked
#: about.
_REFUSAL_ROUTES: tuple[tuple[str, str, Callable[[str, str], bool]], ...] = (
    (_STALE_ROOT_MISMATCH[0], _STALE_ROOT_MISMATCH[1], lambda root, _h: root == _DIFFERENT),
    (_STALE_REWRITTEN_BY_BUILD[0], _STALE_REWRITTEN_BY_BUILD[1], lambda _r, hash_: hash_ == _DIFFERENT),
    (_STALE_ROOT_UNREADABLE[0], _STALE_ROOT_UNREADABLE[1], lambda root, _h: root == _UNREADABLE),
    (
        _STALE_DISPATCH_HASH_UNREADABLE[0],
        _STALE_DISPATCH_HASH_UNREADABLE[1],
        lambda _r, hash_: hash_ == _UNREADABLE,
    ),
)

_REFUSAL_PRECEDENCE: tuple[str, ...] = tuple(reason for reason, _message, _rule in _REFUSAL_ROUTES)

_REFUSAL_MESSAGES: dict[str, str] = {reason: message for reason, message, _rule in _REFUSAL_ROUTES}


def _same_path(recorded: str, gate_root: Path) -> bool | None:
    """Whether ``recorded`` names the same directory as ``gate_root``.

    Compared after ``resolve()`` on both sides, so a recorded relative path, a
    trailing separator or a symlinked spelling of one tree is not reported as a
    different tree. ``True``/``False`` answer the comparison; ``None`` means the
    string cannot even be treated as a path — ``Path.resolve()`` raises
    ``ValueError`` for an embedded NUL, which JSON can carry — and the caller
    reads that as an UNREADABLE root rather than as a different tree, because
    nothing was hashed against a string that is not a path.
    """
    try:
        return Path(recorded).resolve() == Path(gate_root).resolve()
    except (OSError, RuntimeError, ValueError):
        return None


def _row_tree_verdicts(entry: dict, gate_root: Path) -> tuple[str, str]:
    """Return ``(root_verdict, hash_verdict)`` for one candidate row.

    ``root_verdict`` compares the row's recorded root with the gate's own.
    ``hash_verdict`` compares the row's dispatch hash with its completion hash:
    a difference means the build changed the tree while it ran, so the green it
    reports is about the rewritten tree.

    Both are three-plus-one-valued: ``unrecorded`` (the KEY is absent — the
    legacy shape, matched on the completion hash), ``same``, ``different``,
    ``unreadable``.

    ⛔ **Presence of the key, not a null value, is the legacy test.** A writer
    that recorded NOTHING about the tree emits no key at all, which is the
    legacy shape and is matched on the completion hash as before. A writer that
    TRIED and could not establish the fact emits the key with ``null`` — the
    payload-less CLI writer and the routing seam omit the key instead, so a
    present ``null`` can only be a failed capture, the one case where a mid-build
    rewrite is invisible. Refusing it is the fail-closed answer: admitting it
    would let exactly that build pass as fresh.
    """
    if _ROOT_FIELD not in entry:
        root_verdict = _UNRECORDED
    else:
        recorded_root = entry.get(_ROOT_FIELD)
        if not isinstance(recorded_root, str) or not recorded_root.strip():
            root_verdict = _UNREADABLE
        else:
            same_root = _same_path(recorded_root, gate_root)
            if same_root is None:
                root_verdict = _UNREADABLE
            else:
                root_verdict = _SAME if same_root else _DIFFERENT

    if _DISPATCH_SHA_FIELD not in entry:
        hash_verdict = _UNRECORDED
    else:
        dispatch_sha = entry.get(_DISPATCH_SHA_FIELD)
        if not isinstance(dispatch_sha, str) or not dispatch_sha.strip():
            hash_verdict = _UNREADABLE
        else:
            hash_verdict = _SAME if dispatch_sha == entry.get('worktree_sha') else _DIFFERENT
    return root_verdict, hash_verdict


def _refusal_route(root_verdict: str, hash_verdict: str) -> str | None:
    """The route a candidate row is refused on, or ``None`` when it is citable.

    Reads :data:`_REFUSAL_ROUTES` in its declared order, so the route a row is
    refused on and the precedence between routes cannot drift apart.
    """
    for reason, _message, rule in _REFUSAL_ROUTES:
        if rule(root_verdict, hash_verdict):
            return reason
    return None


def _partition_candidates(
    candidates: list[tuple[int, dict]], gate_root: Path
) -> tuple[list[tuple[int, dict]], list[tuple[int, dict, str]]]:
    """Split the rows that matched the primary predicate by tree identity.

    Returns the citable rows and the refused ones, each refused row paired with
    the route it was refused on, so the verdict can name what it rejected
    instead of reporting an unexplained ``stale``.
    """
    admitted: list[tuple[int, dict]] = []
    refused: list[tuple[int, dict, str]] = []
    for index, entry in candidates:
        root_verdict, hash_verdict = _row_tree_verdicts(entry, gate_root)
        route = _refusal_route(root_verdict, hash_verdict)
        if route is None:
            admitted.append((index, entry))
        else:
            refused.append((index, entry, route))
    return admitted, refused


def _refused_rows_named(refused: list[tuple[int, dict, str]], route: str) -> str:
    """Name every row refused on ``route`` by its LEDGER POSITION and notation.

    The position is the row's index among the entries ``read_entries`` parsed —
    the same value ``refused_rows[].ledger_index`` publishes — so the operator
    reaches the row by counting the entries, not the file's physical lines (a
    blank or malformed line is skipped by the reader). A row with no usable
    notation is named as such rather than by an empty pair of quotes.
    """
    names = []
    for index, entry, row_route in refused:
        if row_route != route:
            continue
        notation = entry.get('notation')
        label = notation.strip() if isinstance(notation, str) and notation.strip() else 'no notation recorded'
        names.append(f'#{index} ({label})')
    return ', '.join(names)


def _refusal_reason(refused: list[tuple[int, dict, str]], gate_root: Path, plan_id: str) -> tuple[str, str]:
    """Return ``(reason, message)`` for a set of tree-identity refusals."""
    routes = {route for _index, _entry, route in refused}
    reason = next(route for route in _REFUSAL_PRECEDENCE if route in routes)
    message = _REFUSAL_MESSAGES[reason]
    if reason == _STALE_ROOT_MISMATCH[0]:
        roots = sorted({str(entry.get(_ROOT_FIELD)) for _index, entry, route in refused if route == reason})
        message = f'Recorded root(s): {"; ".join(roots)}. This gate hashes: {gate_root}. {message}'
    elif reason == _STALE_ROOT_UNREADABLE[0]:
        # The route is the one where "what wrote it" is answerable from the row
        # itself and the fix is mechanical, so the refusal names the plan, the
        # row and the field instead of leaving the operator to search the ledger.
        message = (
            f'Plan {plan_id}: build row(s) {_refused_rows_named(refused, reason)} record the field '
            f'{_ROOT_FIELD} as present but null, blank or otherwise not a non-empty path string, '
            f'so the row cannot be shown to describe this tree. {message}'
        )
    return reason, message


def _is_routing_seam_row(entry: dict) -> bool:
    """Whether ``entry`` is the routing seam's own auxiliary ``kind=build`` row.

    ``script-shared/scripts/build/_build_execute_factory.py`` appends one row per
    terminal gate route that carries ``worktree_sha=None`` DELIBERATELY — resolving
    the hash there would run git calls after the build, which the timeout suite's
    patched ``subprocess.run`` would read as the build's own call. Its ``outcome``
    names the route (``{'route': 'in_process'|'routed', ...}``), which no
    executor-stamped row carries, so the marker distinguishes "this writer never
    intended to hash" from "a writer that intended to hash could not".

    The distinction is load-bearing on the ``build_tree_unrecorded`` route: reading
    a deliberate omission as a failed capture would tell an operator to repair a
    resolution that is working.
    """
    outcome = entry.get('outcome')
    if not isinstance(outcome, dict):
        return False
    route = outcome.get('route')
    return isinstance(route, str) and bool(route.strip())


def _stale_reason(entries: list[dict], current_sha: str, plan_id: str) -> tuple[str, str, str | None]:
    """Derive the ``stale`` reason from what the ledger actually holds.

    One message for every route cannot be honest, because CAUSE and REMEDY differ
    per route and they differ independently. Only ``worktree_mutated`` involves a
    mutation at all, so any message asserting one states a cause the gate did not
    establish. And re-running the build is the right remedy for ``build_timeout``
    and ``build_indeterminate`` while being actively wrong for ``build_error``
    (fix the reported failures first) and for ``build_killed`` (the blind retry
    the no-blind-retry rule forbids). A ``killed`` row for the CURRENT sha is the
    sharpest case: the tree was not mutated, a build was observed and was killed,
    so a mutation message would name a cause that did not occur AND prescribe the
    one action that rule forbids.

    Discrimination is by presence, then by status:

    * No ``kind=build`` row at all for ``current_sha``, and THIS PLAN's newest
      ``kind=build`` row carries NO hash (``worktree_sha`` null or absent) →
      ``build_tree_unrecorded``: the writer never established the tree it built,
      so no re-run can match and the remedy is to fix the resolution. Naming a
      mutation there would prescribe exactly the retry that reproduces it. Two
      scopings are load-bearing: the row must be the NEWEST (the ledger is one
      shared, append-only file per repository, so an unscoped "any row is
      unrecorded" would latch one old row onto every later mutation verdict for
      ever), and it must carry THIS plan's ``plan_id`` (an unrecorded row carries
      no root to compare, so another plan's unrecorded build must not relabel this
      plan's changed tree as a resolution fault).
    * No ``kind=build`` row at all for ``current_sha`` → the tree really did move
      past every observed build (or was never built): ``worktree_mutated``.
    * A row exists for ``current_sha`` but none is ``success`` → the tree WAS
      observed; report the LAST such row's own status (:data:`_STALE_BY_STATUS`).
      A status outside the known vocabulary is reported as
      ``build_indeterminate`` rather than folded into a neighbour — an
      unresolvable case is its own answer.

    "Last" means **last in file order**, not latest by timestamp. The ledger is
    pure-append (``_ledger_core.append_entry`` writes one line per call and never
    rewrites), so file order IS write order and the two coincide. This is stated
    rather than assumed because the distinction would matter the moment the
    ledger stopped being append-only, and because ``timestamp_iso`` is present on
    every row and would look like the obvious key to sort on. Sorting on it would
    be strictly worse: it has one-second resolution, so two builds against the
    same tree within a second would order arbitrarily.

    Args:
        entries: All ledger entries, in file order.
        current_sha: The recomputed working-tree currency hash.
        plan_id: The plan the gate was invoked for. Used to ATTRIBUTE the newest
            ``kind=build`` row on the ``build_tree_unrecorded`` route: the ledger
            is shared by every plan in the repository, and an unrecorded row
            carries no root to compare, so another plan's unrecorded build must
            not relabel this plan's changed tree as a resolution fault.

    Returns:
        ``(reason, message, observed_status)``. ``observed_status`` is ``None``
        on THREE routes, and the caller omits the field for each: the
        ``worktree_mutated`` route, where no row was observed at all; the
        ``build_indeterminate`` sub-case where a row WAS observed but carried no
        readable ``status`` string; and the ``build_tree_unrecorded`` route where
        the newest row carries no readable ``status`` either. Reporting a status
        absent from a row would mean inventing one — the row's defining property
        is that it has none — so the field's absence is itself the honest answer,
        and ``reason`` still distinguishes the routes. The
        ``build_tree_unrecorded`` route can also publish a non-``None`` status:
        it is taken from the newest row even though that row is not about
        ``current_sha``, which is exactly what ``reason`` says.
    """
    matching = [
        entry for entry in entries if entry.get('kind') == KIND_BUILD and entry.get('worktree_sha') == current_sha
    ]
    if not matching:
        # A build row that carries NO hash cannot ever match a tree, and telling
        # its owner to "re-dispatch a build" reproduces the same unrecorded row.
        # That route gets its own reason and its own remedy: fix the resolution.
        #
        # Scoped to the LAST kind=build row, never to "any row in history": the
        # ledger is one shared, append-only, never-rewritten file per repository,
        # so an unscoped predicate would latch a single old unrecorded row onto
        # every later `worktree_mutated` verdict for that repo forever, and would
        # name a resolution fault where the current build recorded its tree
        # perfectly well.
        #
        # Attributed by PLAN, because an unrecorded row carries no root to
        # compare: the ledger is shared by every plan in the repository, so
        # another plan's unrecorded build must not relabel THIS plan's changed
        # tree as a resolution fault. A row that cannot be attributed falls back
        # to `worktree_mutated`, whose remedy is the one that can work here.
        build_rows = [entry for entry in entries if entry.get('kind') == KIND_BUILD]
        # The routing seam's aux rows are deliberately hash-less, so they are not
        # candidates for "a writer failed to record the tree" — the newest row this
        # route may read is the newest row that INTENDED to carry a hash.
        attributable = [entry for entry in build_rows if not _is_routing_seam_row(entry)]
        if attributable:
            newest = attributable[-1]
            if newest.get('worktree_sha') is None and newest.get('plan_id') == plan_id:
                observed_unrecorded = newest.get('status')
                return (
                    _STALE_UNRECORDED[0],
                    _STALE_UNRECORDED[1],
                    observed_unrecorded if isinstance(observed_unrecorded, str) else None,
                )
        reason, message = _STALE_MUTATED
        return reason, message, None

    observed = matching[-1].get('status')
    key = observed if isinstance(observed, str) else None
    reason, message = _STALE_BY_STATUS.get(key or '', _STALE_BY_STATUS['unknown'])
    return reason, message, key


def _evidence_fields(index: int, entry: dict) -> dict:
    """Name the evidence row so a reader can find it, not merely trust it.

    ``matched_entry_index`` is the row's position among the ledger's PARSED
    entries in file order — **not** its physical line number. ``read_entries``
    skips three kinds of line: blank ones, unparseable ones, and lines that are
    valid JSON but not objects. Any of the three shifts the two apart, so a
    divergence is NOT by itself evidence of corruption — a stray newline
    produces it too. The parsed index is nonetheless the one an auditor needs,
    because it addresses the row this gate actually read.

    Args:
        index: The row's index among the parsed ledger entries.
        entry: The ledger row itself.

    Returns:
        The evidence-identifying fields for the decision record.
    """
    return {
        'matched_entry_index': index,
        'matched_notation': entry.get('notation', ''),
        'matched_plan_id': entry.get('plan_id', ''),
        'timestamp_iso': entry.get('timestamp_iso', ''),
    }


#: Rendered in a ``contributing_rows`` entry for a value the row does not state.
#: A word rather than an empty cell, so an unread scope is never mistaken for a
#: whole-tree one and an uncredited row is never mistaken for one credited with
#: nothing.
_ROW_UNREADABLE = 'unreadable'
_ANALYSES_UNDETERMINED = 'undetermined'
_SCOPE_WHOLE_TREE = 'whole-tree'


def _contributing_row(index: int, entry: dict, analyses: list[str]) -> dict:
    """Render one row a ``fresh`` verdict rests on.

    Args:
        index: The row's index among the parsed ledger entries.
        entry: The ledger row itself.
        analyses: The required analyses the cross-check credited this row with.
            Empty when the coverage dimension could not judge.

    Returns:
        The row's identity (``ledger_index``, ``notation``, ``plan_id``,
        ``timestamp_iso``) and what it recorded (``canonical``, ``scope``,
        ``analyses``).
    """
    scope = parse_row_scope(entry)
    return {
        'ledger_index': index,
        'notation': entry.get('notation', ''),
        'plan_id': entry.get('plan_id', ''),
        'canonical': _ROW_UNREADABLE if scope is None else scope.canonical,
        'scope': (_ROW_UNREADABLE if scope is None else ' '.join(scope.scope_tokens) or _SCOPE_WHOLE_TREE),
        'analyses': ', '.join(analyses) or _ANALYSES_UNDETERMINED,
        'timestamp_iso': entry.get('timestamp_iso', ''),
    }


def _resolve_required_coverage(plan_id: str) -> tuple[RequiredCoverage | None, str | None]:
    """Derive what a build must have covered to be evidence for THIS change.

    Assembles the three inputs the pure derivation needs — the live plan
    footprint, the ``build.map`` globs and the registered-target set — through
    the SAME in-process seams ``build-pyproject``'s ``resolve-test-scope`` handler
    uses, so the coverage requirement this gate enforces and the scope a build is
    told to run against are computed from one derivation rather than two that can
    drift. The registered targets come from the shared helper
    ``_test_scope_targets.resolve_registered_targets``, the single derivation of
    that set; this module enumerates nothing itself. The bundle subset comes from
    its sibling ``resolve_bundle_modules``, and it decides which footprints a
    module-scoped row can cover at all: a footprint naming a test tree that is no
    bundle, or source reached through the declared source-to-test mapping, is
    reported by the resolver as ``divergence_possible``, so only a whole-tree row
    covers it. An unenumerable bundle subset reads as "no bundle module" and so
    requires the whole tree as well. Every import is deferred for
    the reason the rest of this module defers its cross-skill imports: no hard
    top-level dependency on another skill's scripts dir.

    The vocabulary load plus the pure derivation run through
    :func:`_freshness_crosscheck.freshness_inputs_for_composition` — the shared
    composition surface — so this gate and composition readers derive the
    requirement from one helper rather than each inlining the same two calls.
    The helper's plain-values ``required`` dict is reconstructed into a
    :class:`RequiredCoverage` here because the cross-check below consumes the
    frozen dataclass, not the serializable shape.

    ⛔ Narrow units are never an input here. ``resolve_test_scope`` is called
    WITHOUT its optional test-directory set, so the resolution carries two empty
    narrow lists, and only ``scoped_modules`` and ``divergence_possible`` are
    read from it. A narrow unit is an advisory first signal for a step; what a
    build must have covered is the change's module set, which a narrow unit does
    not contain.

    ⛔ Every inability returns ``(None, reason)``, never a permissive
    :class:`RequiredCoverage`. An unresolvable footprint rendered as an empty one
    would require nothing of any row and re-open the false-green this whole
    dimension exists to close; an empty MODULE set rendered as "no modules needed"
    would do the same for the scope half. ``None`` routes the coverage dimension
    to ``undetermined``, which passes with the inability recorded — the gate is
    not made stricter by an input nobody measured, and not made weaker either.

    Args:
        plan_id: The plan whose live footprint bounds the requirement.

    Returns:
        ``(required, reason)``. Exactly one side is informative.
    """
    try:
        from _test_scope_divergence import resolve_test_scope
        from _test_scope_targets import resolve_bundle_modules, resolve_registered_targets
        from extension_base import _read_build_map_globs, _resolve_plan_footprint
    except Exception:  # an import can fail as more than ImportError
        return None, REASON_REQUIRED_COVERAGE_UNKNOWN

    try:
        footprint = _resolve_plan_footprint(plan_id)
        globs = _read_build_map_globs(None)
        # Empty when the targets cannot be enumerated; read below as an
        # inability, never as "no target exists".
        registered = resolve_registered_targets(None)
        # Empty when no bundle can be enumerated. That needs no branch of its
        # own: the resolver then recommends no scoped target, which requires the
        # whole tree - the strict direction.
        bundles = resolve_bundle_modules(None)
    except (OSError, RuntimeError):
        # RuntimeError is NOT a redundant widening of OSError: it is the
        # documented raise of ``file_ops.get_base_dir``, which
        # ``_resolve_plan_footprint`` reaches through ``get_plan_dir`` ->
        # ``resolve_plan_context`` -> ``base_path`` whenever no plan root
        # resolves (no ``set_base_dir`` override, no ``PLAN_BASE_DIR``, no
        # ``.plan/local`` ancestor of cwd, and cwd outside any git repo).
        # ``RuntimeError`` is not an ``OSError`` subclass, so an OSError-only
        # guard let that inability escape as a traceback and BREAK this
        # function's ``(None, reason)`` contract — the very failure mode the
        # docstring above declares impossible. An unresolvable plan root is an
        # inability to MEASURE the requirement, which is exactly what
        # REASON_REQUIRED_COVERAGE_UNKNOWN names.
        #
        # The tuple is deliberately named rather than a bare ``except
        # Exception``: every callee above is a direct call with a known raise
        # contract, so the broad form belongs only at the IMPORT site above
        # (where a foreign module BODY executes and can raise anything).
        return None, REASON_REQUIRED_COVERAGE_UNKNOWN

    # An unresolvable footprint and an unenumerable module set are both
    # "the requirement could not be measured", NOT "nothing is required".
    if footprint is None or not registered:
        return None, REASON_REQUIRED_COVERAGE_UNKNOWN

    resolution = resolve_test_scope(footprint, globs, registered, bundle_modules=bundles)
    inputs = freshness_inputs_for_composition(
        footprint,
        tuple(resolution.scoped_modules),
        resolution.divergence_possible,
    )
    if inputs['required'] is None:
        return None, inputs['reason']
    req = inputs['required']
    return (
        RequiredCoverage(
            analyses=frozenset(req['analyses']),
            whole_tree=req['whole_tree'],
            modules=frozenset(req['modules']),
        ),
        None,
    )


def _verdict_for_candidates(
    candidates: list[tuple[int, dict]],
    *,
    plan_id: str,
    current_sha: str,
    worktree_root: Path,
    ledger_path: Path,
) -> dict:
    """Cross-check the matching build rows and render the decision record.

    ``candidates`` have already satisfied the primary predicate, so two questions
    remain, and they are answered independently and reported separately:
    whether any row is evidence of a build THIS project performs (attribution),
    and whether any row records a build that actually COVERED this change
    (coverage). Both verdicts come from :mod:`_freshness_crosscheck` and neither
    is collapsed into the other.

    The gate passes only on rows that are citable on BOTH — the cross-check's
    ``contributing`` positions, which are empty whenever either dimension refused
    or no admissible rows cover the change. That joint condition is the fix for
    the observed false-green: a single-directory 573-test row is perfectly
    attributable, so an attribution-only selection cited it as ``corroborated``
    evidence for a whole-tree change.

    * ``contributing`` is non-empty → ``fresh``, citing those rows and publishing
      both dimensions' verdicts. ``contributing_rows`` names every row the
      verdict rests on; the scalar evidence fields name the first of them. A
      dimension that could not judge is recorded as such
      (``notation_cross_check: unverified`` / ``scope_cross_check: undetermined``
      plus its reason), so a pass on unaudited evidence stays legible as one.
    * ``contributing`` is empty → ``stale``, carrying the cross-check's
      ``joint_reason`` as the gate's own ``reason`` and, beside ``row_scopes``,
      ``missing_analyses`` — the required analyses no citable row performed at an
      adequate scope. The message names them, because running the missing
      analysis is the remedy and the per-row tokens do not say which one it is.

    Args:
        candidates: ``(parsed_index, entry)`` pairs in ledger file order.
        plan_id: The plan the gate was invoked for.
        current_sha: The recomputed working-tree currency hash.
        worktree_root: The resolved worktree root, echoed into the record.
        ledger_path: The ledger the rows were read from, echoed into the record.

    Returns:
        The gate's ``fresh`` or ``stale`` verdict dict.
    """
    ledger_indices = [index for index, _ in candidates]
    required, coverage_reason = _resolve_required_coverage(plan_id)
    outcome = cross_check_candidates(
        [entry for _, entry in candidates],
        str(worktree_root),
        required,
        coverage_unavailable_reason=coverage_reason,
    )
    verdict = outcome['verdict']
    scope_verdict = outcome['scope_verdict']
    # ``contributing`` holds POSITIONS in the list handed to the cross-check, and
    # that list was built from ``candidates`` in order — so the same positions
    # index both, and each row's ledger index is recovered without either side
    # relying on the identity of the dicts that travelled across the boundary.
    contributing: list[int] = outcome['contributing']

    if not contributing:
        missing: list[str] = outcome['missing_analyses']
        named = ', '.join(missing)
        if missing:
            uncovered = f'No row that may be cited performed {named} at a scope adequate for this change. '
            remedy = (
                f'Run the missing analysis ({named}) at that scope against this tree; '
                f'repeating an analysis a row already covers adds nothing. '
            )
        else:
            uncovered = ''
            # A row written before ``command_args`` existed cannot place a flag
            # that follows the payload, and "re-run a build" would rewrite the
            # same shape. Name the remedy that actually makes the row readable;
            # only a row with no such hint falls back to the generic advice.
            # A Maven profile row that does not declare the quality gate is the
            # same loop: only the declaration makes the re-run readable.
            hints = [
                hint
                for _, entry in candidates
                for hint in (row_scope_remedy_hint(entry), quality_gate_declaration_hint(entry))
                if hint
            ]
            remedy = ''.join(dict.fromkeys(hints)) or 'Re-run a build whose canonical and scope cover this change. '
        return {
            'status': 'stale',
            'plan_id': plan_id,
            'reason': outcome['joint_reason'],
            'worktree_sha': current_sha,
            'notation_cross_check': verdict,
            'scope_cross_check': scope_verdict,
            'expected_notations': outcome['expected_notations'],
            'candidate_notations': outcome['candidate_notations'],
            'row_scopes': outcome['row_scopes'],
            'missing_analyses': missing,
            'worktree_root': str(worktree_root),
            'ledger_path': str(ledger_path),
            'message': (
                f'A kind=build entry with status=success matches the current '
                f'working-tree sha ({current_sha}), but none of them may be cited as '
                f'evidence for this change ({outcome["joint_reason"]}). Attribution: '
                f'the architecture resolves '
                f'{", ".join(outcome["expected_notations"]) or "no build notation"} and the '
                f'matching rows carry '
                f'{", ".join(outcome["candidate_notations"]) or "no notation at all"}. '
                f'Coverage: the matching rows recorded '
                f'{"; ".join(outcome["row_scopes"]) or "no readable build scope"}. '
                f'{uncovered}The gate MUST fail closed. {remedy}If the refusal is an '
                f'attribution one, establish where the unattributable row came from '
                f'before trusting the ledger again.'
            ),
        }

    first = contributing[0]
    contributing_rows = [
        _contributing_row(ledger_indices[position], candidates[position][1], analyses)
        for position, analyses in zip(contributing, outcome['contributing_analyses'], strict=True)
    ]
    result = {
        'status': 'fresh',
        'plan_id': plan_id,
        'worktree_sha': current_sha,
        **_evidence_fields(ledger_indices[first], candidates[first][1]),
        'contributing_rows': contributing_rows,
        'notation_cross_check': verdict,
        'scope_cross_check': scope_verdict,
        'expected_notations': outcome['expected_notations'],
        'row_scopes': outcome['row_scopes'],
        'worktree_root': str(worktree_root),
        'ledger_path': str(ledger_path),
    }
    if verdict != CORROBORATED:
        result['notation_cross_check_reason'] = outcome['reason']
    if scope_verdict != COVERED:
        result['scope_cross_check_reason'] = outcome['scope_reason']

    audited = verdict == CORROBORATED and scope_verdict == COVERED
    if audited and len(contributing_rows) > 1:
        cited = '; '.join(f'{row["canonical"]} {row["scope"]} ({row["analyses"]})' for row in contributing_rows)
        result['message'] = (
            f'{len(contributing_rows)} successful kind=build entries match the current '
            f"working-tree sha ({current_sha}); each notation is one this project's "
            f'architecture resolves, and between them they performed every analysis this '
            f'change requires, each at an adequate scope: {cited}. Gate permitted on '
            f'corroborated, coverage-adequate evidence.'
        )
    elif audited:
        result['message'] = (
            f'A successful kind=build entry matches the current working-tree sha '
            f"({current_sha}); its notation is one this project's architecture resolves, "
            f'and the canonical and scope it recorded cover this change. Gate permitted '
            f'on corroborated, coverage-adequate evidence.'
        )
    else:
        unaudited = ', '.join(
            part
            for part in (
                None if verdict == CORROBORATED else f'attribution ({outcome["reason"]})',
                None if scope_verdict == COVERED else f'coverage ({outcome["scope_reason"]})',
            )
            if part
        )
        result['message'] = (
            f'A successful kind=build entry matches the current working-tree sha '
            f'({current_sha}), so the gate is permitted — but it could NOT be checked on: '
            f'{unaudited}. The evidence is unaudited on those dimensions: it has not been '
            f'shown inadequate, and it has not been shown adequate either.'
        )
    return result


def _build_necessity_verdict(plan_id: str) -> dict:
    """Return the COMMAND-FREE build-necessity verdict for ``plan_id``.

    Delegates to the single authority with ``canonical_command=None``: this gate
    asks whether ANY build was needed for the plan's live footprint, which is a
    plan-wide question, so it passes no command and MUST NOT choose a
    representative one. The returned dict carries ``decision`` and — on
    ``not_necessary`` — the authority's own ``reason``, which the caller forwards
    verbatim rather than inventing an exemption vocabulary.

    The import is in-function so this command module keeps no hard top-level
    dependency on another skill's scripts dir (the same discipline the
    ``manage-config`` build-decision wrapper uses). A verdict that cannot be
    obtained degrades to ``build``, which routes the caller into the ledger scan
    — the fail-closed direction.
    """
    try:
        from extension_base import should_execute_build

        verdict = should_execute_build(None, plan_id)
    except Exception:  # an unobtainable verdict must fail closed
        return {'decision': 'build'}
    if not isinstance(verdict, dict):
        return {'decision': 'build'}
    return verdict


def cmd_pre_commit_verify_freshness(args) -> dict:
    """Handle ``pre-commit-verify-freshness`` subcommand.

    See module docstring for the contract; the algorithm is laid out in
    deliverable 4 of the plan ``solution_outline.md``.
    """
    plan_id: str = args.plan_id

    # Build-necessity short-circuit: when the single authority rules that this
    # footprint needs no build, no kind=build ledger entry could ever legally be
    # stamped for it, so demanding one is an impossible demand rather than a
    # gate. Exempt BEFORE the ledger scan and forward the verdict's own reason.
    verdict = _build_necessity_verdict(plan_id)
    if verdict.get('decision') == 'not_necessary':
        return {
            'status': 'exempt',
            'plan_id': plan_id,
            'reason': verdict.get('reason', ''),
            'message': (
                'build-decision ruled a build not_necessary for this footprint, so no '
                'kind=build entry can exist and none is required. Gate permitted WITHOUT '
                'a ledger scan: nothing was examined, so this is an exemption and not a '
                'verified pass. A consumer may proceed, and MUST record that it proceeded '
                'on the exemption rather than on observed build evidence.'
            ),
        }

    # ``ensure=False`` keeps this a routing lookup: a freshness check must not
    # materialize or existence-check the plan. A plan running against the main
    # checkout still needs a freshness gate, and the resolver supplies the
    # cwd-relative checkout root for that case; the ``Path.cwd()`` fallback keeps
    # a genuinely unresolvable worktree non-fatal, so the gate rules on the tree it
    # can see instead of crashing.
    try:
        worktree_root = Path(resolve_plan_context(plan_id, ensure=False).worktree_path)
    except WorktreeResolutionError:
        worktree_root = Path.cwd()
    current_sha = compute_worktree_sha(worktree_root)

    if current_sha is None:
        return {
            'status': 'undecidable',
            'plan_id': plan_id,
            'reason': 'head_unresolvable',
            'worktree_root': str(worktree_root),
            'message': (
                f'Working-tree currency hash is undefined for {worktree_root} '
                f'(HEAD unresolvable — non-git directory or a repo with no '
                f'commit). No positive freshness proof exists; gate MUST fail '
                f'closed.'
            ),
        }

    ledger_path = resolve_ledger_path()
    entries = read_entries(ledger_path)

    if not entries:
        return {
            'status': 'undecidable',
            'plan_id': plan_id,
            'reason': 'no_registry',
            'worktree_sha': current_sha,
            'worktree_root': str(worktree_root),
            'ledger_path': str(ledger_path),
            'message': (
                f'Change-ledger is absent or empty ({ledger_path}). No '
                f'kind=build entry exists to prove freshness; gate MUST fail '
                f'closed.'
            ),
        }

    # Collect EVERY successful build entry stamped against the current
    # working-tree sha, in file order. The primary predicate filters on kind,
    # status and worktree_sha — never plan_id — so it stays tier-agnostic.
    # Requiring status == 'success' (not exit_code == 0) is what closes the
    # first false-fresh hole: a timed-out build exits 0 but stamps
    # status: timeout, and a row lacking status never matches (fail-closed).
    #
    # Collecting the whole list rather than returning on the first hit is what
    # lets the notation cross-check below stay precise in the PASSING
    # direction: a project that legitimately builds with several notations can
    # carry an unrelated row ahead of a related one, and a first-match return
    # would refuse evidence that is two lines further down.
    candidates = [
        (index, entry)
        for index, entry in enumerate(entries)
        if entry.get('kind') == KIND_BUILD
        and entry.get('status') == 'success'
        and entry.get('worktree_sha') == current_sha
    ]

    # A matching hash proves the CONTENT matched. It does not prove the build ran
    # in THIS tree: the row records the root it hashed and the two hashes it
    # captured, and a row that names another root — or that reports different
    # hashes at dispatch and completion, i.e. a build that rewrote the tree while
    # running — is not evidence about this working tree. Refused rows are named in
    # the verdict rather than dropped, so a `stale` always shows the cause it was
    # taken on.
    admitted, refused = _partition_candidates(candidates, worktree_root)

    if admitted:
        return _verdict_for_candidates(
            admitted,
            plan_id=plan_id,
            current_sha=current_sha,
            worktree_root=worktree_root,
            ledger_path=ledger_path,
        )

    if refused:
        reason, refusal_message = _refusal_reason(refused, worktree_root, plan_id)
        return {
            'status': 'stale',
            'plan_id': plan_id,
            'reason': reason,
            'worktree_sha': current_sha,
            'worktree_root': str(worktree_root),
            'ledger_path': str(ledger_path),
            'message': (
                f'{len(refused)} kind=build row(s) carry the current working-tree sha but do '
                f'not describe this tree. Gate MUST fail closed. {refusal_message}'
            ),
            'refused_rows': [
                {
                    'ledger_index': index,
                    'notation': entry.get('notation', ''),
                    'plan_id': entry.get('plan_id', ''),
                    'worktree_root': entry.get(_ROOT_FIELD),
                    'reason': route,
                    'timestamp_iso': entry.get('timestamp_iso', ''),
                }
                for index, entry, route in refused
            ],
        }

    # The gate has refused. WHY it refused is derived from the ledger rather
    # than assumed, so the caller is not told a mutation happened when a build
    # was observed and killed.
    reason, remedy, observed_status = _stale_reason(entries, current_sha, plan_id)
    stale: dict = {
        'status': 'stale',
        'plan_id': plan_id,
        'reason': reason,
        'worktree_sha': current_sha,
        'worktree_root': str(worktree_root),
        'ledger_path': str(ledger_path),
        'message': (
            f'No successful kind=build entry matches the current working-tree '
            f'sha ({current_sha}). Gate MUST fail closed. {remedy}'
        ),
    }
    if observed_status is not None:
        stale['observed_status'] = observed_status
    return stale
