#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
mark-step-done command handler for manage-status.

Persists phase step completion state into status.metadata.phase_steps so that
phase skills can record which intra-phase steps have finished. Outcomes are
``done``, ``skipped``, ``failed``, or ``loop_back``. The ``failed`` value
records that the step aborted with an error (e.g., a graceful timeout
degradation in the phase-6-finalize dispatcher); the dispatcher will retry
the step on next phase entry rather than treating it as terminal. The
``loop_back`` value records that the step deliberately re-fired (loop-back
iteration recorded; dispatcher will re-fire on next phase-6-finalize entry) and signals
the dispatcher to treat the step as a fresh dispatch on the next phase entry
rather than skipping it. The operation is idempotent when outcome,
display_detail, and head_at_completion all match. A write that CHANGES a
recorded outcome is decided by one table,
:data:`_TRANSITIONS_LEGAL_WITHOUT_FORCE`, which holds the four transition
groups a retried or re-fired step takes on its ordinary path:

* ``failed`` to any outcome — the dispatcher retries a failed step, and the
  retry records whatever it produced.
* ``loop_back`` to any outcome — a looped-back step is re-fired, and the
  re-fire records whatever it produced.
* ``done`` to ``failed`` — a completed step that is re-fired and aborts.
* ``done`` to ``loop_back`` — a completed step that is re-fired and loops back.

A pair outside the table (``done`` to ``skipped``, ``skipped`` to anything
else) returns a ``conflict`` error and writes nothing unless ``--force`` is
supplied; ``--force`` admits every transition. The table governs outcome
changes alone — every well-formedness refusal below is evaluated before it and
is not overridable. An optional ``--display-detail`` one-line string is persisted
alongside the outcome so downstream renderers (e.g., phase-6-finalize
vertical-steps block) can surface user-facing step summaries. An optional
``--head-at-completion`` SHA is persisted alongside the outcome so resumable
phase dispatchers (e.g., phase-6-finalize Step 3 for ``pre-push-quality-gate``)
can detect when the worktree HEAD has advanced past the SHA at which the
previous run completed and re-fire the gate accordingly. On a ``done``
outcome a supplied SHA is resolved against the local object store
(``git rev-parse --verify {sha}^{commit}``) before anything is persisted, and
the PERSISTED value is the resolved full-hex commit ID — never the supplied
spelling — so symbolic anchors (HEAD, a branch, HEAD~1) cannot move under the
record: a SHA resolving to no commit is refused fail-closed with
``error: unknown_head_at_completion`` and writes NOTHING, so a fabricated
anchor can never enter a ``done`` record. The resolution binds ``done``
alone: on ``skipped`` outside the build-evidence set, and on ``failed`` /
``loop_back``, the record is not a verdict scoped against a tree, so its anchor is
persisted exactly as supplied, unresolved and unvalidated — refusing it would
break the loop-back path that records failures freely. (A ``skipped`` on a
build-gated step IS a completion claim for the build-verdict tie, but it carries
no anchor obligation of its own; the tie reads the tree hash directly.) Re-call
with same
outcome+display_detail but a
different head_at_completion is a "changed" overwrite without requiring
``--force``.

The SHA is also the DELTA ANCHOR a later review round scopes its delta against
(the diff from the prior round's HEAD), so on a ``done`` outcome its absence is
refused rather than tolerated: when the step's authoritative doc declares
``head_dependent: true`` and no ``--head-at-completion`` was supplied, the
handler returns ``error: missing_head_at_completion`` and writes NOTHING. The
declaration is read through the registry's own discovery path, so no second
frontmatter parser exists to drift from it. When that derivation cannot run at
all, the record IS written and carries a ``warning`` field naming the
unresolved derivation — an unresolvable derivation must not manufacture an
unsubstantiated refusal, but must not pass silently either. The obligation is
declared in ``extension-api/standards/ext-point-finalize-step.md``.

A ``done`` on a finalize review step (``functional-review``, ``code-review``)
additionally rests on the review's own recorded round: it is refused, writing
nothing, unless the recorded round of that kind may close and graded the very
head the call claims. The check, its refusal codes and the one route exempt from
it live in :mod:`_review_round_tie`. ``--force`` does not waive it.

The ``--loop-back-target`` flag classifies loop-back outcomes
into the two granularity tiers — ``5-execute`` for fix-task-required
dispositions (full phase rollback) and ``6-finalize`` for inline-fixable
dispositions (replay the same finalize step from the resumable re-entry
check). The flag is REQUIRED on every ``loop_back`` outcome and FORBIDDEN
on every other outcome; the validation has no backwards-compat fallback
(breaking-change contract per the finalize-loopback plan, Deliverable 3).

The ``--loop-back-cause`` flag rides beside the target and classifies WHAT the
round is for: ``fix`` (the default, and the reading of an omitted flag) is an
ordinary fix-and-recheck round, ``await`` is a round that only waits on an
external quota. The dispatcher spends the round from the budget the cause names,
so the flag is what keeps a wait from consuming the rounds a source holds for
reviewing its own fixes. It is validated against the closed cause set, forbidden
on every outcome other than ``loop_back``, and persisted on the same record.

The ``--step`` name a yield records under is validated against the phase's
CLOSED yield-name roster (see :func:`_derive_phase_roster`): a ``6-finalize``
yield must name a member of the composed manifest's frozen ``phase_6.steps``
list, so a typo'd or invented step name is refused with
``error: unknown_yield_name`` and writes NOTHING — a yield that names nothing
real can never enter the record. Phases without a centrally composed step
list are recorded without a membership check, stated rather than hidden.

A completion claim — ``done`` or ``skipped`` — on a phase-6 step in the
build-evidence set is REFUSED unless the change-ledger's last ``kind=build`` row
for the current tree, the gate arm AND whole-tree scope carries ``status:
success`` (see :func:`_build_verdict_at_head`); an underivable build-evidence set
refuses the same way, so no path records a completion nobody could check.
``--build-verdict-override`` is the operator's recorded way past that refusal, and
it is admitted only beside a RECORDED operator answer — the option ``halt answer``
stored on this step's answered escalation — never a pair of command-line strings.
The tie binds the FIRST completion claim and is re-tested on a re-stamp: a record
that already holds ``done`` re-anchors only when this plan's build history was
green at its newest point — its newest whole-tree gate row green, with every own
observation (EVERY own row) that is not superseded by a later same-identity row —
a same-arm whole-tree success for an unreadable row — carrying a readable
``success`` (see the exemption paragraph below).

A ``done`` or ``skipped`` RESOLUTION is additionally refused with
``error: escalation_unanswered`` when the step carries a halt that raised an
operator escalation and no operator answer is logged against it (see
``_cmd_halt``); a halt whose stored record cannot be read refuses the same
resolution with ``error: halt_unreadable``. The escalation is the step's own
statement that its next move is the operator's to choose, so a completion
recorded over an unanswered one asserts a decision nobody made — the failure
mode where a halted step was "halted" in the log and then completed anyway.
``failed`` and ``loop_back`` stay writable: they record further trouble, not a
completion claim. There is no ``--force`` override, because ``--force`` governs
outcome conflicts, not authority to resolve an operator's decision.

A ``failed`` outcome also WRITES a halt (see :func:`_stamp_failed_halt`), because
the finalize roster counts exactly this outcome as a halt and the continuation
check would otherwise read ``no_halt_record`` for a step that demonstrably
stopped. It never overwrites an existing halt: an unanswered escalation must
survive a later failure rather than being replaced by a retryable one.

``display_detail`` is the progress channel and ``outcome`` /
``loop_back_target`` are the control channel: control rides closed
vocabularies, progress rides free text, and the two must not trade places.
A ``display_detail`` that IS a bare control token (``done``, ``skipped``,
``loop_back``, or ``failed``, case-insensitively) carries no progress at
all — control intent masquerading as the narrative — and is refused with
``error: display_detail_is_control_token`` before anything is persisted.

The repeatable ``--fact KEY=VALUE`` flag records structured per-step facts.
The accumulated pairs are parsed into a ``dict[str, str]`` and persisted under
an optional ``facts`` key, following the same omit-when-absent convention as
``head_at_completion`` / ``loop_back_target``: a caller that supplies no
``--fact`` writes the byte-identical historical record shape. The keys a step
may record are declared by its ``records_facts`` frontmatter obligation (see
``extension-api/standards/ext-point-finalize-step.md``); this handler does not
validate keys against that declaration — it only parses, rejecting a malformed
token (no ``=``, or an empty key) with ``error: invalid_fact`` naming the
offending token. ``facts`` participates in the idempotency comparison and in
the ``previous_*`` echo fields, so a re-call that changes only the facts is
reported as ``changed: true`` rather than silently swallowed.

Every write that CHANGES the entry also folds the superseded firing into two
additive sibling keys — ``firing_count`` and the append-only ``prior_firings``
trail — so a step fired ``loop_back`` → ``loop_back`` → ``done`` retains all
three firings instead of only the last. ``outcome`` continues to mean the
LATEST firing, the entry stays a dict, and the keys follow the same
omit-when-absent convention as ``head_at_completion`` / ``loop_back_target``:
they appear only from the second firing onward, so a step fired once writes the
byte-identical historical record. An unchanged re-call still reports
``changed: false`` and appends nothing. See ``_extend_firing_history``.

A ``done`` or ``skipped`` resolution on a build-gated phase-6 step is tied to the
change-ledger's build verdict for the CURRENT tree. When the step is a member of
the phase-6 build-evidence set (the set :mod:`_manifest_validation` already
declares, never a second copy here) and the outcome is in ``done``/``skipped``,
the handler reads the ledger's ``kind=build`` rows through the STRICT reader
:func:`_ledger_core.read_entries_strict` — not the tolerant one, whose prefix
would retire a later red row — and applies ONE rule to the rows stamped against
the plan worktree's current currency hash
(``worktree_sha.compute_worktree_sha``): a READABLE row is superseded only by a
LATER row of the SAME arm, scope and goal set, an UNREADABLE row (one whose command
arguments the shared scope reader cannot parse into an arm/scope identity) only by a
later READABLE whole-tree success of the SAME ARM, and every row not superseded must
carry a readable ``success``. Every
row at the tree is inspected, so a scoped red is not hidden
behind a newer narrower green (see :func:`_unsuperseded_failure`). The row is selected
by the tree it observed, the arm it ran, the scope it claimed and the goals it ran,
never by the plan that ran the
build — one shared ledger, and a build row is evidence about a tree; a green
narrower arm (``module-tests``) at the same tree is not a green gate, a gate
scoped to one module is not a green whole tree, and ``clean compile`` is not
``clean test``. The one exception is the
honest-degradation shape ``pre-push-quality-gate`` documents: a project whose
whole-tree arm cannot run records only per-bundle rows, so when the ledger holds
NO whole-tree gate row at all those scoped rows are its gate evidence — read per
scope, so one bundle's green never admits another bundle's red.
Every
unknown is refused fail-closed with its own error
code, so an unknown verdict is never read as a pass: an unreadable ledger
(``build_ledger_unreadable``), no row at all (``build_verdict_absent``), no gate
arm among the rows (``build_verdict_no_gate_arm``), an unresolvable current tree
(``build_worktree_sha_unresolvable``), rows that observed this tree but no
whole-tree gate row among them (``build_verdict_no_whole_tree_gate_row``), no
gate row that counts as gate evidence for this tree and none of this plan's own
(``build_verdict_no_own_gate_row``), no whole-tree gate row for this tree (``build_verdict_other_head``), this plan's newest gate evidence row
with no tree hash (``build_verdict_newest_row_unhashed``), a row of this tree not
superseded by a later row of the same identity with no readable status
(``build_verdict_unreadable``), a row of this tree
whose command arguments name no readable arm and no readable success (the same code),
and a non-success
status (``build_verdict_not_success``). ``--build-verdict-override REASON`` is the
explicit operator override: it admits the write and is recorded on the step entry
as the sibling key ``build_verdict_override`` (the refusal it waived, the tree it
was waived for, the status it overrode, and the ``operator_answer`` /
``answered_at`` the halt's recorded answer carries). The reason alone is refused
(``build_verdict_override_provenance_required``) — free text is never a selection
— and the answer must be the option ``halt answer`` stored on this step's
answered escalation. A recorded answer is SPENT by the first override it admits:
the answer then carries the refusal code and the tree it waived, and a later
override on the same answer for a different refusal is refused
(``build_verdict_override_answer_consumed``), so one operator decision cannot
authorise a second, later build. A MISSING tree is never the same tree: an
unresolved tree on either side is no match, so one answer never admits
completions at any later tree while the tree stays unresolvable; the identical
replay is still admitted, so the idempotent re-call survives. The tie binds every completion
claim, including a re-fire: a re-fired step that ran a build leaves an observable
row and is judged by it. One narrow exemption covers the item-5f
``head_at_completion`` re-anchor — the dispatcher committed that step's own
auto-fixes, so the anchor moved to a commit no build could have observed — and it
is scoped to this plan's own build history: an already-``done`` record is admitted
over a ``build_verdict_other_head`` only when this plan's newest gate evidence row
carries ``status: success`` and every own observation the tie reads — EVERY own
row, including one before the newest gate evidence row — not superseded by a later
own row of the same arm, scope and goal set is green, and such an observation refuses
with ``build_verdict_restamp_not_success`` / ``build_verdict_restamp_unreadable``. The
exemption is never "the record already says done", and another plan's row never
stands in for this plan's gate.

One further sibling key is written by a different verb. ``refire_waiver``
(``{head, basis}``) is stamped onto an existing ``done`` record by
``loop-back close`` through :func:`write_refire_waiver`; it records that the
operator waived the step's re-fire at one HEAD and leaves the record's outcome,
anchor and firing history untouched. ``mark-step-done`` never writes it, and the
entry it builds for a new firing carries none.
"""

import argparse
import subprocess
from pathlib import Path
from typing import Any

from _cmd_halt import (
    ANSWERED_BY_LEAF,
    RESOLUTION_OUTCOMES,
    halt_answer_context,
    read_halt_record,
    record_halt,
    unanswered_escalation,
)

# The operator-answer comparison is the merge-authorization grant's own, imported
# rather than re-implemented: one normalization rule means a label/answer pair that
# proves a selection there proves the same selection here.
from _cmd_merge_authorization import normalize_option
from _freshness_crosscheck import _SCOPE_FLAGS, _SCOPE_NEUTRAL_FLAGS, _row_payload_tokens, parse_row_scope
from _ledger_core import KIND_BUILD, LedgerReadError, read_entries_strict
from _review_round_tie import is_operator_close, review_round_refusal
from _status_core import require_status, write_status
from _step_completion_marker import format_completion_marker
from _step_key_canonical import canonicalize_step_key
from file_ops import WorktreeResolutionError, resolve_plan_context
from plan_logging import log_entry
from worktree_sha import compute_worktree_sha

VALID_OUTCOMES = ('done', 'skipped', 'loop_back', 'failed')
VALID_LOOP_BACK_TARGETS = ('5-execute', '6-finalize')

#: What a ``loop_back`` round is FOR, which is what selects the budget the
#: round is spent from. ``fix`` is an ordinary fix-and-recheck round: a fix
#: commit advanced HEAD and the step must re-check what it changed. ``await`` is
#: a round that only waits on an external quota — a refused-awaitable bot return,
#: or a rate-window loop-back — and produces no fix of its own.
#:
#: The distinction exists because a wait that spends the fix budget leaves the
#: source with no rounds in which to review the fixes its last round raised: the
#: run halts one round short. A wait is bounded, but by its own count.
FIX_CAUSE = 'fix'
WAIT_CAUSE = 'await'
LOOP_BACK_CAUSES = (FIX_CAUSE, WAIT_CAUSE)

#: Control tokens that must never stand alone as the progress narrative. A
#: ``display_detail`` equal to one of these (case-insensitively, after
#: stripping) restates the outcome instead of documenting progress, so the
#: yield's progress channel carries nothing. Derived from
#: :data:`VALID_OUTCOMES` so the two vocabularies cannot drift apart.
_CONTROL_TOKENS = frozenset(VALID_OUTCOMES)

#: The ``(recorded outcome, requested outcome)`` pairs a write may take without
#: ``--force``. This table is the ONLY site that decides an outcome conflict:
#: a pair inside it is recorded, a pair outside it returns ``error: conflict``
#: and writes nothing. It holds the transitions a retried or re-fired step takes
#: on its ordinary path — ``failed`` to any outcome, ``loop_back`` to any
#: outcome, ``done`` to ``failed``, and ``done`` to ``loop_back``. The two "any
#: outcome" groups are derived from :data:`VALID_OUTCOMES` so a new outcome
#: cannot be left out of them. Same-outcome pairs never reach the lookup (a
#: re-call that keeps the outcome is a re-stamp, not a transition), so their
#: presence here carries no meaning.
_TRANSITIONS_LEGAL_WITHOUT_FORCE = frozenset(
    {('failed', requested) for requested in VALID_OUTCOMES}
    | {('loop_back', requested) for requested in VALID_OUTCOMES}
    | {('done', 'failed'), ('done', 'loop_back')}
)

#: The phase whose dispatcher consumes the ``[STEP] … Completed step:`` marker and
#: whose Step-3 loop the fused completion emission below serves. Scoping the
#: emission to this phase keeps the marker's population — and the dispatch audit's
#: completion_count — byte-identical for every other phase, which never used it.
_COMPLETION_MARKER_PHASE = '6-finalize'

#: The ext-point whose implementors declare the ``head_dependent`` fact.
_FINALIZE_STEP_EXT_POINT = 'plan-marshall:extension-api/standards/ext-point-finalize-step'

#: The frontmatter key that IS the head-dependence declaration.
_HEAD_DEPENDENT_KEY = 'head_dependent'

#: The sibling key on a step record that carries an operator's re-fire waiver,
#: ``{head, basis}``. See :func:`write_refire_waiver`.
REFIRE_WAIVER_KEY = 'refire_waiver'

#: The phase whose build-gated steps tie a completion claim to the ledger's
#: build verdict for the current tree.
_BUILD_GATE_PHASE = '6-finalize'

#: The outcomes that CLAIM the build-gated tree passed its gate. ``skipped`` is a
#: completion claim too: the push freshness gate admits a record whatever its
#: outcome and never reads a build verdict (``_push_gate.head_gate_refusal`` passes
#: on an absent or matching head alone), so a ``skipped`` written over a red build
#: would clear the gate exactly as a ``done`` would. ``loop_back`` and ``failed``
#: record further trouble, not a completion, and stay ungated.
_BUILD_GATED_OUTCOMES = ('done', 'skipped')

#: The sibling key that records an operator's override of a refused build
#: verdict, ``{reason, refused, worktree_sha, build_status, operator_answer,
#: answered_at}``. Written only when ``--build-verdict-override`` actually waived
#: a refusal; a build-gated step recorded without one carries no such key.
BUILD_VERDICT_OVERRIDE_KEY = 'build_verdict_override'

#: The build arms a build-gated step's verdict may be read from, keyed by the arm
#: the row's recorded ``--command-args`` declares. The step's own gate is the
#: quality gate; ``verify`` is the whole-tree gate that chains it, so a green
#: whole-tree run is a superset observation of the same gate. A narrower arm —
#: ``module-tests``, ``coverage``, ``test-compile`` — is deliberately absent: a
#: green narrower run cannot stand in for a red gate, which is the false green a
#: tree-hash-only match admitted.
#:
#: The ARM is only half of a row's identity. The SCOPE is the other half: a gate
#: row carries the module tokens its invocation named, and the same arm run over
#: one bundle proves nothing about a red whole-tree run at the same tree
#: (:func:`_build_row_covers_whole_tree`).
BUILD_GATE_ARMS: frozenset[str] = frozenset({'quality-gate', 'verify'})

#: The ONLY option labels a ``--build-verdict-override`` may be admitted from. The
#: override exists only for an option the operator was SHOWN and RECORDED as
#: selected, so the halt's recorded answer must be one of these after
#: normalization — the same closed-population rule
#: ``_cmd_merge_authorization.BARRIER_OVERRIDE_LABELS`` applies to the barrier's
#: labels.
BUILD_OVERRIDE_LABELS: tuple[str, ...] = ('Override the build verdict (record reason)',)


def _finalize_step_population() -> tuple[list[dict[str, Any]] | None, str | None]:
    """Discover the finalize-step implementor population ONCE, or name why it could not.

    The population read is a filesystem scan over every bundle, plugin-cache root
    and project-local skill root. A caller judging several steps — the merge gate
    judges one per stale record it holds — reads it here once rather than paying
    the scan per step.

    Returns:
        ``(records, None)`` when the discovery ran and found at least one
        implementor, or ``(None, reason)`` when the machinery could not run at
        all: an unimportable ``extension_discovery``, a raising
        ``find_implementors``, or an empty population. An empty population is a
        failure rather than an answer because no step could then be derived at
        all, and reporting every one of them as "undeclared" would be a
        manufactured declaration.
    """
    try:
        from extension_discovery import find_implementors
    except ImportError as exc:
        return None, f'extension_discovery is not importable ({exc})'

    try:
        records = find_implementors(_FINALIZE_STEP_EXT_POINT)
    except Exception as exc:  # any discovery failure is diagnosable, not fatal
        return None, f'find_implementors({_FINALIZE_STEP_EXT_POINT!r}) failed ({exc})'

    if not records:
        return None, (
            f'find_implementors({_FINALIZE_STEP_EXT_POINT!r}) discovered no finalize-step '
            'implementors, so head-dependence could not be derived for any step'
        )
    return records, None


def _derive_head_dependence_from(step: str, records: list[dict[str, Any]]) -> tuple[bool, bool, str | None]:
    """Return ``(found, is_head_dependent, unresolved_reason)`` for ``step`` in ``records``.

    The distinguishing reading :func:`_derive_head_dependence` cannot give its
    callers: ``found`` separates "this step declares no head-dependence" from
    "this step is not in the population at all", which are different facts with
    opposite consequences at a gate that must refuse an unexamined tree.

    A matched implementor whose own document cannot be read is ``found`` with a
    reason — never "undeclared" — because an unreadable declaration is an absent
    derivation, not a declaration of absence.

    Args:
        step: The canonicalized step key to match.
        records: A population from :func:`_finalize_step_population`.

    Returns:
        ``(False, False, None)`` when no record matches; ``(True, declared,
        None)`` when the matched document was read; ``(True, False, reason)`` when
        the matched document could not be read.
    """
    import extension_discovery

    for record in records:
        if canonicalize_step_key(str(record.get('name', ''))) != step:
            continue
        doc_path = Path(str(record.get('path', '')))
        # The reader imports its parsing primitives at call time and runs the
        # parser over the document, so an import or parser fault can escape the
        # read guard inside it. An unreadable declaration is a failed derivation
        # here too — never a traceback in ``mark-step-done``.
        try:
            fields, unreadable_reason = extension_discovery.read_frontmatter_fields_checked(
                doc_path, (_HEAD_DEPENDENT_KEY,)
            )
        except Exception as exc:
            return True, False, f'{doc_path} could not be inspected ({exc})'
        if unreadable_reason is not None:
            return True, False, unreadable_reason
        return True, bool(fields.get(_HEAD_DEPENDENT_KEY, False)), None

    return False, False, None


def _derive_head_dependence_fact(step: str) -> tuple[bool, bool, str | None]:
    """Discover the population and derive ``step``'s declaration as a three-way fact.

    The single-step entry point over :func:`_finalize_step_population` and
    :func:`_derive_head_dependence_from`. A caller judging several steps reads the
    population itself and calls the second function, so the scan runs once.
    """
    records, population_reason = _finalize_step_population()
    if records is None:
        return False, False, population_reason or 'the finalize-step population could not be discovered'
    return _derive_head_dependence_from(step, records)


def _derive_head_dependence(step: str) -> tuple[bool, str | None]:
    """Derive whether ``step`` declares ``head_dependent: true`` in its own doc.

    Reuses the registry's OWN discovery path — ``find_implementors`` for the
    population and ``extension_discovery.read_frontmatter_fields_checked`` for the
    fact — so no second frontmatter parser exists to drift from the one the
    dispatcher and the derivation guard already read. Both sides of the comparison
    are run through :func:`canonicalize_step_key`, because discovery names a
    built-in step ``default:{name}`` while the caller writes the bare canonical key.

    Returns ``(is_head_dependent, unresolved_reason)``:

    * ``(True, None)`` / ``(False, None)`` — the derivation RESOLVED. A step that
      is simply absent from the finalize-step population resolves to ``False``
      rather than "unresolved": ``mark-step-done`` records steps for every phase,
      so a phase-5 step legitimately matches no finalize-step implementor and must
      not raise a warning on every call. A caller that must distinguish this
      answer from "the step was not found" asks
      :func:`_derive_head_dependence_fact`.
    * ``(False, reason)`` — the derivation could not be performed: the machinery
      did not run (import failure, discovery error, or an empty implementor
      population), or the matched step's own document could not be read. The
      caller writes the record and carries the reason as a ``warning``, following
      this project's diagnosable-WARNING idiom: an unresolvable derivation must
      not manufacture an unsubstantiated refusal, but it must not pass silently
      either.
    """
    _found, declared, derivation_reason = _derive_head_dependence_fact(step)
    if derivation_reason is not None:
        return False, derivation_reason
    return declared, None


def _derive_phase_roster(phase: str, plan_id: str) -> tuple[set[str] | None, str | None]:
    """Derive the CLOSED yield-name roster for ``phase``, or decline to.

    Only ``6-finalize`` carries a centrally composed step list — the frozen
    ``phase_6.steps`` of the plan's execution manifest — so only that phase
    yields a roster to check membership against. Every other phase returns
    ``(None, None)``: no roster exists (phase-5 yields are task-level records
    in the manage-tasks store; phases 1-4 run inline), so nothing is checked
    and — mirroring :func:`_derive_head_dependence` — nothing warns either.

    Returns ``(members, None)`` when the roster resolved: ``members`` is the
    canonicalized step-name set. Returns ``(None, reason)`` when a roster is
    owed but underivable (manifest reader unimportable, manifest missing or
    unreadable, ``phase_6.steps`` absent or empty): the caller writes the
    record and carries the reason as a ``warning``, following this project's
    diagnosable-WARNING idiom — an unresolvable derivation must not
    manufacture an unsubstantiated refusal, but must not pass silently either.
    """
    if phase != '6-finalize':
        return None, None
    try:
        from _manifest_core import read_manifest
    except ImportError as exc:
        return None, f'manifest reader is not importable ({exc})'
    try:
        manifest = read_manifest(plan_id)
    except Exception as exc:  # any read/parse failure is diagnosable, not fatal
        return None, f'read_manifest({plan_id!r}) failed ({exc})'
    if not isinstance(manifest, dict):
        return None, f'no execution manifest for plan {plan_id!r}, so the 6-finalize step roster could not be derived'
    phase_6 = manifest.get('phase_6')
    steps = phase_6.get('steps') if isinstance(phase_6, dict) else None
    if not isinstance(steps, list) or not steps:
        return None, (
            f'manifest phase_6.steps is absent or empty for plan {plan_id!r}, '
            'so the 6-finalize step roster could not be derived'
        )
    return {canonicalize_step_key(str(name)) for name in steps}, None


def _build_gated_step_set() -> tuple[frozenset[str] | None, str | None]:
    """Return the phase-6 build-gated step set, or why it could not be derived.

    The set is REUSED, not restated: :data:`_BUILD_EVIDENCE_PHASE_6_STEPS` in
    ``_manifest_validation`` is the one declaration of which phase-6 steps can
    only pass by producing ``kind=build`` evidence, and a second copy here would
    drift from it. The import is lazy for the same reason the manifest reader's
    is — a sibling skill that is not importable must surface as a diagnosable
    warning rather than break every ``mark-step-done`` call in the marketplace.

    Returns:
        ``(members, None)`` when the set resolved, or ``(None, reason)`` when
        the declaration could not be imported. ``None`` is a failed derivation,
        never an empty set — and the caller FAILS CLOSED on it, unlike the roster
        and head-dependence derivations: their absence only withholds an extra
        check, while this one's absence would let every build-gated step be
        recorded ``done`` unexamined.
    """
    try:
        from _manifest_validation import _BUILD_EVIDENCE_PHASE_6_STEPS
    except Exception as exc:  # any import failure is diagnosable, not fatal
        return None, f'the phase-6 build-evidence step set could not be read ({exc})'
    return frozenset(_BUILD_EVIDENCE_PHASE_6_STEPS), None


def _build_current_tree_sha(plan_id: str) -> str | None:
    """Return the plan worktree's current currency hash, or ``None``.

    The tree is the plan context's worktree face, hashed with the ONE shared
    primitive (:func:`worktree_sha.compute_worktree_sha`) the ledger's
    ``kind=build`` writer stamps rows with — a second hash implementation would
    silently break every match, which is why the primitive is imported rather
    than re-derived.

    There is NO fallback to the inherited cwd: a build gate that cannot name the
    plan's own tree must not accept another checkout's evidence, and a caller
    running ``mark-step-done`` from the main checkout while the plan lives in a
    worktree is exactly that mistake. An unresolvable face is therefore ``None``,
    which the caller refuses as a failed read. (A plan whose resolver answers
    "pending"/"disabled" still returns the main checkout, which IS that plan's
    working tree; only a raised resolution failure reaches this refusal.)
    """
    try:
        worktree_root = Path(resolve_plan_context(plan_id, ensure=False).worktree_path)
    except (WorktreeResolutionError, OSError, RuntimeError):
        return None
    return compute_worktree_sha(worktree_root)


def _row_with_routing_payload(entry: dict[str, Any]) -> dict[str, Any]:
    """Adapt a terminal-route ``kind=build`` row to the shared scope reader's shape.

    ``_append_gate_build_row`` records ``args = '{command_args} [route={route}]'``
    with no ``command_args`` field, so the shared reader sees no payload marker.
    Stripping the trailing route tag yields the payload the reader parses, which
    keeps the arm and scope (including a scoped failure) readable; the row is
    returned unchanged when the field is present or the shape does not match.
    """
    if isinstance(entry.get('command_args'), str):
        return entry
    args = entry.get('args')
    if not isinstance(args, str):
        return entry
    tokens = args.split()
    if tokens and tokens[-1].startswith('[route=') and tokens[-1].endswith(']'):
        payload = tokens[:-1]
        if payload:
            adapted = dict(entry)
            adapted['command_args'] = ' '.join(payload)
            return adapted
    return entry


def _build_row_arm(entry: dict[str, Any]) -> str | None:
    """Return the build arm a ``kind=build`` row ran, or ``None`` when unreadable.

    The arm is the canonical the row recorded (``quality-gate``, ``module-tests``,
    ``verify``, …), read through the shared scope reader so the one field that says
    what a build row's positionals ARE decides it — never a second parser that could
    drift from the freshness gate's. ``None`` is UNREADABLE and never matches a gate
    arm: a row whose arm cannot be read cannot show that the build gate ran, and
    reading it as some arm would manufacture the verdict this tie exists to refuse.
    """
    scope = parse_row_scope(_row_with_routing_payload(entry))
    return None if scope is None else scope.canonical


_MAVEN_BUILD_NOTATION = 'plan-marshall:build-maven:maven'


def _maven_value_taking_options() -> frozenset[str]:
    """The Maven executor's own value-taking-option grammar, or an empty set if unavailable."""
    try:
        from _maven_execute import _VALUE_TAKING_OPTIONS
    except Exception:
        return frozenset()
    return frozenset(_VALUE_TAKING_OPTIONS)


def _is_joined_scope_flag(token: str) -> bool:
    """True for a joined spelling of a known scope-bearing flag (e.g. ``-plmodule``)."""
    names = tuple(_SCOPE_FLAGS)
    return any(token.startswith(name) and len(token) > len(name) for name in names)


def _build_row_arm_signature(
    entry: dict[str, Any],
) -> tuple[str, str, tuple[str, ...], tuple[str, ...]] | None:
    """Best-effort whole-arm signature for a row whose full scope could not be read.

    :func:`parse_row_scope` returns ``None`` for a row carrying an unknown flag
    (``verify -Ppre-commit``, from the ``plan-marshall:build-maven`` issuer), losing
    the arm it ran too. This helper reads the payload tokens after recognized
    scope flags and their value tokens (plus the Maven executor's own
    value-taking-option grammar): the first positional names the arm, the
    remaining positionals are the tool's goals (kept in order, so ``clean test``
    and ``clean compile`` stay different arms), the Maven profile (``-P``),
    define (``-D``) and option/value pairs are part of the arm too, and the
    build notation prefixes the signature so a Maven row can never match a
    Gradle row carrying the same tokens. An unknown flag before the arm returns
    ``None`` rather than guessing whether the next token is a flag value; unknown
    flags after the arm are skipped for the arm signature.
    """
    tokens = _row_payload_tokens(_row_with_routing_payload(entry))
    if tokens is None:
        return None
    raw_notation = entry.get('notation')
    notation: str = raw_notation if isinstance(raw_notation, str) else ''
    maven_options = _maven_value_taking_options() if notation == _MAVEN_BUILD_NOTATION else frozenset()
    arm: str | None = None
    goals: list[str] = []
    extras: list[str] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in _SCOPE_NEUTRAL_FLAGS:
            index += 1
            continue
        if token.startswith('-'):
            name, separator, inline = token.partition('=')
            arity = _SCOPE_FLAGS.get(name)
            if arity is not None:
                index += 1 if separator else 1 + arity
                continue
            if _is_joined_scope_flag(token):
                index += 1
                continue
            if name in ('-P', '--activate-profiles', '-D'):
                if separator:
                    extras.append(f'{name}={inline}')
                    index += 1
                elif index + 1 < len(tokens):
                    extras.append(f'{name}={tokens[index + 1]}')
                    index += 2
                else:
                    extras.append(token)
                    index += 1
                continue
            if token.startswith(('-P', '-D')):
                extras.append(token)
                index += 1
                continue
            if name in maven_options:
                if separator:
                    extras.append(f'{name}={inline}')
                    index += 1
                elif index + 1 < len(tokens):
                    extras.append(f'{name}={tokens[index + 1]}')
                    index += 2
                else:
                    extras.append(token)
                    index += 1
                continue
            attached_maven = next(
                (
                    option
                    for option in maven_options
                    if len(option) == 2 and token.startswith(option) and len(token) > 2
                ),
                None,
            )
            if attached_maven is not None:
                extras.append(token)
                index += 1
                continue
            if arm is None:
                # An unrecognized flag before the arm could consume the next
                # token as its value, so the arm is unknown rather than guessed.
                return None
            # Unknown flag after the arm: skip it and keep looking for profile
            # and define tokens.
            index += 1
            continue
        if token:
            if arm is None:
                arm = token
            else:
                goals.append(token)
        index += 1
    if arm is None:
        return None
    return notation, arm, tuple(goals), tuple(extras)


def _build_row_arm_token(
    entry: dict[str, Any],
) -> tuple[str, str, tuple[str, ...], tuple[str, ...]] | None:
    """Backward-compatible name for :func:`_build_row_arm_signature`."""
    return _build_row_arm_signature(entry)


def _build_row_arm_whole_tree_claim(entry: dict[str, Any]) -> bool:
    """Whether an unreadable row's token-level arm claims the WHOLE TREE.

    A readable row answers through :func:`_build_row_covers_whole_tree`; this
    fallback is for the same arm shape when a profile or define flag keeps the
    strict reader from parsing it. Any scope flag, joined scope flag, other
    Maven value-taking option or unrecognized flag means the run may be narrowed
    — fail closed and return ``False``.
    """
    scope = parse_row_scope(_row_with_routing_payload(entry))
    if scope is not None:
        return not scope.scope_tokens
    tokens = _row_payload_tokens(_row_with_routing_payload(entry))
    if tokens is None:
        return False
    is_maven = entry.get('notation') == _MAVEN_BUILD_NOTATION
    index = 0
    arm_seen = False
    while index < len(tokens):
        token = tokens[index]
        if token in _SCOPE_NEUTRAL_FLAGS:
            index += 1
            continue
        if token.startswith('-'):
            name, separator, _inline = token.partition('=')
            arity = _SCOPE_FLAGS.get(name)
            if arity is not None:
                return False
            if _is_joined_scope_flag(token):
                return False
            if is_maven and name in ('-P', '--activate-profiles', '-D'):
                index += 1 if separator or index + 1 >= len(tokens) else 2
                continue
            if is_maven and token.startswith(('-P', '-D')):
                index += 1
                continue
            # Any other option or unrecognized flag may narrow the run: fail closed.
            return False
        if token and not arm_seen:
            arm_seen = True
        index += 1
    return arm_seen


def _build_row_covers_whole_tree(entry: dict[str, Any]) -> bool:
    """Whether a ``kind=build`` row's recorded scope is the WHOLE tree.

    The scope is the same reader's second field: :attr:`RowScope.scope_tokens`
    holds the module tokens the invocation named, and an empty tuple is the
    whole-tree claim. This is what keeps a scoped green from speaking for an
    unscoped red — ``pre-push-quality-gate`` runs ``quality-gate`` once per
    affected bundle before its whole-tree arm, so a green ``quality-gate
    {bundle}`` row and a red whole-tree ``quality-gate`` row can sit at the same
    tree, and only the second is the gate's verdict for a completion claim.

    ``False`` for a row nobody can read: an unreadable row asserts no blast
    radius at all, and reading it as the widest possible one is exactly the
    false green this check exists to remove.

    The caller does not treat a scoped row as worthless, only as narrower than the
    whole tree: it reads scoped rows as the gate's evidence solely where the ledger
    holds no whole-tree gate row at all, which is the shape a project whose
    whole-tree arm cannot run leaves behind.
    """
    scope = parse_row_scope(_row_with_routing_payload(entry))
    return scope is not None and not scope.scope_tokens


def _build_row_identity(entry: dict[str, Any]) -> tuple[str, tuple[str, ...], tuple[str, ...]] | None:
    """The ``(arm, scope_tokens, goal_tokens)`` a ``kind=build`` row records, or ``None``.

    The identity is what supersession matches on. The arm is the canonical command the
    row ran; the scope tokens are the module tokens it named (an empty tuple is the
    whole tree), normalized to a sorted SET so ``-pl a,b`` and ``-pl b,a`` are one
    scope; and the goal tokens are the tool-native goals a goal-positional build ran, so
    ``clean test`` and ``clean compile`` — both canonical ``clean`` — are distinct rows
    instead of one silently superseding the other. A row whose command arguments the
    shared scope reader cannot parse has no identity at all — it asserts neither an
    arm nor a blast radius.
    """
    scope = parse_row_scope(_row_with_routing_payload(entry))
    if scope is None:
        return None
    return (scope.canonical, tuple(sorted(set(scope.scope_tokens))), scope.goal_tokens)


def _build_row_status(entry: dict[str, Any]) -> str | None:
    """The row's status when it is a readable non-empty string, else ``None``."""
    status = entry.get('status')
    return status if isinstance(status, str) and status else None


def _build_row_is_success(entry: dict[str, Any]) -> bool:
    """Whether a row carries a readable ``success``.

    The ARM is deliberately not part of this: an unreadable arm beside a readable
    ``success`` vouches for its own row — the build passed whichever arm it was — so a
    row whose canonical merely spells itself in a form the scope reader rejects is not
    dropped as if it had never run.
    """
    return _build_row_status(entry) == 'success'


def _unsuperseded_indexes(rows: list[dict[str, Any]]) -> list[int]:
    """Indexes of rows no LATER row supersedes.

    A readable row is superseded only by a later row of the SAME arm, scope and
    goal set: a green ``module-tests`` never supersedes a red scoped gate, a
    scoped green never supersedes a whole-tree red, and ``clean test`` never
    supersedes ``clean compile``. An unreadable row — one whose command arguments
    name no readable arm or scope — has no identity to match, so only a later
    READABLE-in-status success that is a WHOLE-TREE observation OF THE SAME WHOLE
    ARM supersedes it: a narrower row, another arm's success or an unknown-arm
    row never clears it. The arm is read best-effort from the payload's arm,
    profile and define tokens (:func:`_build_row_arm_signature`), and a row whose
    arm is unknown is cleared by nothing. An unreadable row therefore stays
    visible instead of silently vanishing, and the tree is recovered by a
    same-arm whole-tree run or the operator override.
    """
    indexes: list[int] = []
    for index, row in enumerate(rows):
        identity = _build_row_identity(row)
        later = rows[index + 1 :]
        if identity is None:
            arm = _build_row_arm_signature(row)
            superseded = arm is not None and any(
                _build_row_is_success(other)
                and _build_row_arm_whole_tree_claim(other)
                and _build_row_arm_signature(other) == arm
                for other in later
            )
        else:
            superseded = any(_build_row_identity(other) == identity for other in later)
        if not superseded:
            indexes.append(index)
    return indexes


def _unsuperseded_failure(rows: list[dict[str, Any]]) -> tuple[dict[str, Any], bool] | None:
    """The newest row a build-verdict reader cannot vouch for, or ``None``.

    ONE rule serves the ordinary reader and the honest-degradation reader: every row
    not superseded by a later row of the same arm, scope and goal set must carry a
    readable ``success`` (see :func:`_unsuperseded_indexes`). The NEWEST such failure is
    returned with whether it is unreadable (its identity or status cannot be read)
    rather than merely red, so the caller can name it in its own code.

    The degraded shape changes WHICH rows are the gate's evidence, never this rule: a
    row whose scope cannot be read is judged exactly as the ordinary reader judges it,
    so both readers decide the same row set the same way.
    """
    failure = None
    for index in _unsuperseded_indexes(rows):
        row = rows[index]
        if _build_row_is_success(row):
            continue
        failure = row
    if failure is None:
        return None
    return failure, _build_row_identity(failure) is None or _build_row_status(failure) is None


def _build_verdict_at_head(plan_id: str, step: str) -> dict[str, Any]:
    """Judge the ledger's build verdict for the plan's current tree.

    Reads the change-ledger's ``kind=build`` rows through the STRICT reader —
    ``read_entries_strict``, not the tolerant one — so a failed read is never
    mistaken for the whole ledger: a failure after a green row would otherwise
    retire a later red one, and a prefix would be read as complete. An absent
    ledger is still an answer (no rows); an unreadable one is its own refusal.

    The row is selected by the TREE it observed, the ARM it ran, the SCOPE it claimed
    and the GOAL SET it ran, never by the plan that ran the build: the ledger is one
    shared file per repository and a build row is evidence about a tree, which is why
    the freshness gate's own predicate is tree-scoped too. ``plan_id`` names the plan
    only to resolve the worktree that is hashed; a row written under another plan
    for this same tree is still an observation of this tree. The arm is part of the
    identity because a green narrower arm (``module-tests``) at the same tree is not
    a green gate, the scope is part of it because the same arm run over one module is
    not a green whole tree, and the goal set is part of it because ``clean test`` and
    ``clean compile`` are different observations however alike their canonical looks.

    Every outcome that is not an observed ``success`` for this tree is a
    refusal, each with its own code and an actionable message:

    * ``build_ledger_unreadable`` — the ledger could not be read whole.
    * ``build_verdict_absent`` — the ledger holds no ``kind=build`` row at all.
    * ``build_verdict_no_gate_arm`` — build rows exist, but none records a gate
      arm, so no row can be read as the gate's verdict.
    * ``build_worktree_sha_unresolvable`` — the current tree hash could not be
      computed, so no row can be matched to it.
    * ``build_verdict_no_whole_tree_gate_row`` — build rows observed this tree, but
      none is a WHOLE-TREE gate row: a narrower arm (or a module-scoped gate run)
      is the only observation here, and a scoped observation cannot speak for the
      gate. Reached only when the ledger holds a whole-tree gate row somewhere, so
      the honest-degradation shape is not mistaken for it.
    * ``build_verdict_no_own_gate_row`` — no gate row counts as gate evidence for this
      tree and THIS plan has recorded none that does, so neither a completion nor a
      re-anchor has an own observation to rest on.
    * ``build_verdict_other_head`` — the ledger holds gate rows, but none for
      this tree. The verdict carries the observation a re-stamp has to consult
      before admitting the anchor move: the newest own row among those the tie reads
      that is not a readable ``success``, otherwise its newest gate evidence row —
      with that row's ``recorded_worktree_sha``, ``build_status`` and ``log_file``.
    * ``build_verdict_newest_row_unhashed`` — no row matches this tree AND this
      plan's newest gate evidence row carries no tree hash, so which tree it
      observed is unknown and an earlier green row may not stand in for it.
    * ``build_verdict_unreadable`` — an observation of this tree not superseded by a
      later row of the same arm, scope and goal set carries no readable ``status``, or
      records command arguments whose arm or scope cannot be read AND carries no
      readable ``success`` (the unreadable arm may conceal a failed build; a readable
      success rules that out). The degraded shape applies the same rule, so an
      unreadable row is cleared only by a later readable whole-tree success of the
      same arm.
    * ``build_verdict_not_success`` — an observation of this tree not superseded by a
      later row of the same arm, scope and goal set carries a readable status that is
      not ``success`` (a red, timed-out, killed or undetermined build). A same-scope
      rerun's newer green supersedes the older red; a green of a different arm, scope
      or goal set does not.

    The caller adds the refusals of its own around this function: an underivable
    build-gated step set (``build_gate_set_unreadable``), a blank
    ``--build-verdict-override`` (``invalid_build_verdict_override``), an override
    with no recorded operator answer
    (``build_verdict_override_provenance_required``, and
    ``operator_answer_not_the_override_option`` when the recorded selection is not
    the override option), and the re-stamp refusals
    (``build_verdict_restamp_not_success`` /
    ``build_verdict_restamp_unreadable``).

    Returns:
        A flat verdict dict: ``ok`` plus ``code``/``message`` on a refusal, and
        the facts the caller may quote — ``worktree_sha``, ``recorded_worktree_sha``,
        ``build_status`` and ``log_file`` — each ``None`` where the read
        established nothing.
    """
    default: dict[str, Any] = {
        'ok': False,
        'code': 'build_verdict_absent',
        'message': '',
        'worktree_sha': None,
        'recorded_worktree_sha': None,
        'build_status': None,
        'log_file': None,
    }
    # The current tree is read FIRST, so every refusal a caller may waive carries the
    # tree it observed. The provenance binding (see :func:`_override_provenance`) keys
    # the operator's answer on exactly that value: a refusal that reported ``None`` for
    # a resolvable tree would let one answer be spent twice, once per tree.
    current_sha = _build_current_tree_sha(plan_id)
    try:
        entries = read_entries_strict()
    except LedgerReadError as exc:
        return {
            **default,
            'code': 'build_ledger_unreadable',
            'worktree_sha': current_sha,
            'message': (
                f'Step {step!r} is build-gated and the change-ledger could not be read whole '
                f'({exc}), so its last matching build row is unknown and no verdict can be '
                'taken from it. Nothing was written. Repair the ledger, or pass '
                "--build-verdict-override with the operator's stated reason."
            ),
        }
    rows = [entry for entry in entries if isinstance(entry, dict) and entry.get('kind') == KIND_BUILD]
    if not rows:
        return {
            **default,
            'code': 'build_verdict_absent',
            'worktree_sha': current_sha,
            'message': (
                f'Step {step!r} is build-gated and the change-ledger records no kind=build row, '
                'so the build verdict for the tree being marked done is unknown. Nothing '
                "was written. Run the step's build gate and record its row, or pass "
                "--build-verdict-override with the operator's stated reason."
            ),
        }

    # The verdict is the GATE arm's verdict AT WHOLE-TREE SCOPE. A tree-hash-only
    # match admitted a green narrower arm (``module-tests``) over a red gate row at
    # the same tree, so the arm is part of the row's identity. The scope is the other
    # half of it: ``quality-gate {bundle}`` and ``quality-gate`` are the same arm at
    # different blast radii, so a scoped green row cannot speak for an unscoped red
    # one at the same tree.
    gate_rows = [row for row in rows if _build_row_arm(row) in BUILD_GATE_ARMS]
    if not gate_rows:
        return {
            **default,
            'code': 'build_verdict_no_gate_arm',
            'worktree_sha': current_sha,
            'message': (
                f'Step {step!r} is build-gated and the change-ledger records no kind=build row '
                f'for a gate arm ({", ".join(sorted(BUILD_GATE_ARMS))}), so no row can be read '
                "as the build gate's verdict. Nothing was written. Run the build gate and "
                "record its row, or pass --build-verdict-override with the operator's stated "
                'reason.'
            ),
        }

    if current_sha is None:
        return {
            **default,
            'code': 'build_worktree_sha_unresolvable',
            'message': (
                f'Step {step!r} is build-gated and the current worktree currency hash could not '
                'be computed, so no recorded build row can be matched to the tree being marked '
                'done. Nothing was written. Resolve the worktree HEAD and re-record, or pass '
                "--build-verdict-override with the operator's stated reason."
            ),
        }

    # WHICH gate rows can speak for the tree. A whole-tree gate row is the gate's own
    # verdict; a module-scoped one speaks for its own scope only. The one exception is
    # the honest-degradation shape `pre-push-quality-gate` documents: a project whose
    # whole-tree arm cannot run completes the step on its per-bundle rows, so when the
    # ledger holds NO whole-tree gate row at all those scoped rows are the only gate
    # evidence there is, and they are read. The exception is keyed on the whole ledger,
    # not on this plan: one whole-tree gate row anywhere proves the arm can run, and
    # from then on a scoped green never stands in for it.
    whole_tree_gate_rows = [row for row in gate_rows if _build_row_covers_whole_tree(row)]

    def _is_gate_evidence(row: dict[str, Any]) -> bool:
        """Whether ``row`` may be read as the gate's verdict for the tree.

        A whole-tree gate row always may. A module-scoped one may only where no
        whole-tree gate row exists anywhere in the ledger — the honest-degradation
        shape a project whose whole-tree arm cannot run leaves behind.
        """
        if _build_row_arm(row) not in BUILD_GATE_ARMS:
            return False
        return not whole_tree_gate_rows or _build_row_covers_whole_tree(row)

    matching = [row for row in rows if _is_gate_evidence(row) and row.get('worktree_sha') == current_sha]
    if not matching and whole_tree_gate_rows:
        # THIS plan observed this tree, but not with a whole-tree gate. That is not the
        # item-5f shape (a tree no build observed) and it is not a gated tree either: a
        # narrower arm's row says nothing about the gate, so the completion has no
        # whole-tree verdict to rest on. Another plan's rows are not consulted here —
        # exactly as they are not consulted by the re-anchor below.
        observed_here = [
            row for row in rows if row.get('plan_id') == plan_id and row.get('worktree_sha') == current_sha
        ]
        if observed_here:
            observation = observed_here[-1]
            observation_status = observation.get('status')
            observation_log = observation.get('log_file')
            return {
                **default,
                'code': 'build_verdict_no_whole_tree_gate_row',
                'worktree_sha': current_sha,
                'recorded_worktree_sha': current_sha,
                'build_status': observation_status if isinstance(observation_status, str) else None,
                'log_file': observation_log if isinstance(observation_log, str) else None,
                'message': (
                    f'Step {step!r} is build-gated and the kind=build rows for the current tree '
                    f'{current_sha!r} record no whole-tree gate run — a narrower arm observed this '
                    'tree, and a scoped observation cannot speak for the gate. Nothing was written. '
                    'Run the whole-tree gate and record its row, or pass --build-verdict-override '
                    "with the operator's stated reason."
                ),
            }
    if not matching:
        # The re-anchor consults THIS plan's own rows only. The ledger is one shared
        # file per repository, so another plan's newest row says nothing about whether
        # THIS plan's build history was green — and a routing-seam aux row (hashless,
        # plan-less) is not an observation of any plan at all. Two facts decide it:
        #
        #   1. this plan's newest own WHOLE-TREE GATE row is green — the gate's own last
        #      verdict over the whole tree, since a module-scoped gate row is a scoped
        #      green and cannot stand in for it; and
        #   2. nothing this plan observed — EVERY own row, including one before
        #      the newest gate evidence row — is red or unreadable:
        #      ``module-tests``, ``test-compile`` and ``coverage`` rows are observations
        #      too, and a newer red narrower row of the same plan refuses the anchor move
        #      exactly as it refuses a first completion. Reading only the gate arms let a
        #      plan re-anchor out of a tree whose newest observation was red.
        own_positions = [index for index, row in enumerate(rows) if row.get('plan_id') == plan_id]
        gate_positions = [index for index in own_positions if _is_gate_evidence(rows[index])]
        if not gate_positions:
            return {
                **default,
                'code': 'build_verdict_no_own_gate_row',
                'worktree_sha': current_sha,
                'message': (
                    f'Step {step!r} is build-gated, the current tree {current_sha!r} has no gate '
                    'row of its own, and this plan has recorded no gate row that counts as gate '
                    'evidence here, so the anchor move has no green observation of its own gate '
                    'to rest on. '
                    'Nothing was written. Run the gate and record its row, or pass '
                    "--build-verdict-override with the operator's stated reason and the "
                    'recorded operator answer it requires.'
                ),
            }
        # File order is write order, so the LAST own gate evidence row is the gate's
        # newest own verdict. It is taken as-is rather than skipping rows without a tree
        # hash: an earlier green row may not stand in for a newer row whose tree is
        # unknown.
        gate_index = gate_positions[-1]
        newest = rows[gate_index]
        newest_sha = newest.get('worktree_sha')
        newest_sha = newest_sha if isinstance(newest_sha, str) and newest_sha else None
        newest_status = newest.get('status')
        newest_status = newest_status if isinstance(newest_status, str) and newest_status else None
        newest_log = newest.get('log_file')
        newest_log = newest_log if isinstance(newest_log, str) and newest_log else None
        if newest_sha is None:
            return {
                **default,
                'code': 'build_verdict_newest_row_unhashed',
                'worktree_sha': current_sha,
                'recorded_worktree_sha': None,
                'build_status': newest_status,
                'log_file': newest_log,
                'message': (
                    f"Step {step!r} is build-gated and this plan's newest gate evidence row "
                    f'carries no tree hash, so which tree it observed is unknown — an earlier '
                    f'row cannot stand in for it. Nothing was written. Re-record the gate against '
                    f'the current tree {current_sha!r}, or pass --build-verdict-override with the '
                    "operator's stated reason and the recorded operator answer it requires."
                ),
            }
        # A later own observation governs when it is not a readable green: the anchor
        # move rests on this plan's build history being green, not on one green row
        # early in it. The predicate is the one the first-completion reader applies —
        # every own row not superseded by a later row of the same arm, scope and goal
        # set (or, for an unreadable row, by a same-arm whole-tree success) must
        # carry a readable ``success``. The READ SET is EVERY own row: a red or
        # unreadable own observation before the newest gate row is still this plan's
        # history, exactly as first completion refuses it. The NEWEST unsuperseded
        # failure governs, so the message names the latest divergence rather than the
        # earliest one.
        read_rows = [rows[index] for index in own_positions]
        failure = _unsuperseded_failure(read_rows)
        offending = failure[0] if failure is not None else None
        governing = offending if offending is not None else newest
        governing_sha = governing.get('worktree_sha')
        governing_sha = governing_sha if isinstance(governing_sha, str) and governing_sha else None
        governing_status = governing.get('status')
        governing_status = governing_status if isinstance(governing_status, str) and governing_status else None
        governing_log = governing.get('log_file')
        governing_log = governing_log if isinstance(governing_log, str) else None
        # A row whose arm and scope cannot be read is unknown, not green: an unreadable
        # ``success`` vouches for itself, but an unreadable failure cannot name the arm it
        # ran and is exactly the state the first-completion reader also refuses. The flag
        # keeps that distinction, since the status alone cannot carry it.
        governing_arm_unreadable = offending is not None and _build_row_identity(offending) is None
        observation_label = (
            'the newest own build observation that is not green'
            if offending is not None
            else 'the newest gate evidence row'
        )
        return {
            **default,
            'code': 'build_verdict_other_head',
            'worktree_sha': current_sha,
            'recorded_worktree_sha': governing_sha,
            'build_status': governing_status,
            'log_file': governing_log,
            'observation_arm_unreadable': governing_arm_unreadable,
            'message': (
                f'Step {step!r} is build-gated and {observation_label} was stamped against '
                f'{governing_sha!r}, not the current tree {current_sha!r} — the recorded build '
                'never observed the code being marked done'
                + (f' (build log: {governing_log})' if governing_log else '')
                + '. Nothing was written. Build the current tree and record its row, or pass '
                "--build-verdict-override with the operator's stated reason and the recorded "
                'operator answer it requires.'
            ),
        }

    # ONE rule decides which rows count, at first completion and at the re-stamp (see
    # :func:`_unsuperseded_failure`): a row is superseded only by a LATER row of the
    # same arm, scope and goal set, an unreadable row only by a later readable
    # whole-tree success of the same arm, and every row not superseded must carry a readable
    # ``success``. Every row at the tree is inspected, so a scoped red is not hidden
    # behind a newer narrower green. The degraded shape, whose gate evidence IS the
    # scoped rows, applies the same rule rather than a stricter one.
    tree_rows = [row for row in rows if row.get('worktree_sha') == current_sha]
    failure = _unsuperseded_failure(tree_rows)
    if failure is not None:
        failed_row, unreadable = failure
        failed_status = _build_row_status(failed_row)
        failed_log = failed_row.get('log_file')
        failed_log = failed_log if isinstance(failed_log, str) else None
        if unreadable:
            return {
                **default,
                'code': 'build_verdict_unreadable',
                'worktree_sha': current_sha,
                'recorded_worktree_sha': current_sha,
                'build_status': failed_status,
                'log_file': failed_log,
                'message': (
                    f'Step {step!r} is build-gated and a kind=build observation of the current '
                    f'tree {current_sha!r} cannot be read as a readable success — its command '
                    'arguments name no readable arm or scope, or its status is not readable — so '
                    'it may conceal a failed build and no green row can stand in for it. Nothing '
                    'was written. Re-record the build with a readable canonical, or pass '
                    "--build-verdict-override with the operator's stated reason."
                ),
            }
        return {
            **default,
            'code': 'build_verdict_not_success',
            'worktree_sha': current_sha,
            'recorded_worktree_sha': current_sha,
            'build_status': failed_status,
            'log_file': failed_log,
            'message': (
                f'Step {step!r} is build-gated and a kind=build observation of the current tree '
                f'{current_sha!r} carries status {failed_status!r}, not success, so an earlier '
                'green row cannot stand in for it'
                + (f' (build log: {failed_log})' if failed_log else '')
                + '. Nothing was written. Fix the build and re-run it, or pass '
                "--build-verdict-override with the operator's stated reason."
            ),
        }
    gate_row = matching[-1]
    gate_status = _build_row_status(gate_row)
    gate_log = gate_row.get('log_file')
    return {
        **default,
        'ok': True,
        'code': None,
        'message': None,
        'worktree_sha': current_sha,
        'recorded_worktree_sha': current_sha,
        'build_status': gate_status,
        'log_file': gate_log if isinstance(gate_log, str) else None,
    }


def _recorded_override(
    reason: Any,
    refused: str,
    worktree_sha: str | None,
    build_status: str | None,
    recorded_answer: dict[str, Any] | None,
) -> dict[str, Any]:
    """The sibling record an admitted override persists on the step entry.

    ``operator_answer`` / ``answered_at`` are copied from the halt's RECORDED
    answer beside the reason, so the waiver states WHICH option the operator
    selected and when — not only what the caller typed. The record is the witness:
    a caller that prints the published label with no recorded answer mints nothing.
    """
    return {
        'reason': str(reason).strip(),
        'refused': refused,
        'worktree_sha': worktree_sha,
        'build_status': build_status,
        'operator_answer': (recorded_answer or {}).get('selected'),
        'answered_at': (recorded_answer or {}).get('answered_at'),
    }


def _completion_is_unchanged(
    existing: Any,
    outcome: str,
    display_detail: str | None,
    head_at_completion: str | None,
    loop_back_target: str | None,
    loop_back_cause: str | None,
    facts: dict[str, str] | None,
) -> bool:
    """Whether the call would write the step entry already on record, override aside.

    This is the idempotency comparison's NON-override half, computed BEFORE the
    consumption check so an unresolved-tree replay can require it. A stored
    ``loop_back`` entry written before the cause existed reads as :data:`FIX_CAUSE`,
    the same normalization the idempotent branch applies.
    """
    if not isinstance(existing, dict):
        return False
    existing_cause = existing.get('loop_back_cause')
    if existing.get('outcome') == 'loop_back' and existing_cause is None:
        existing_cause = FIX_CAUSE
    return (
        existing.get('outcome') == outcome
        and existing.get('display_detail') == display_detail
        and existing.get('head_at_completion') == head_at_completion
        and existing.get('loop_back_target') == loop_back_target
        and existing_cause == loop_back_cause
        and existing.get('facts') == facts
    )


def _halt_consumption(status: dict[str, Any], phase: str, step: str) -> Any:
    """The halt answer's ``consumed`` marking for ``(phase, step)``, or ``None``.

    Read-only. Used to tell whether an admitted override newly stamped the answer, which
    must be persisted even when the step entry itself is unchanged.
    """
    record = read_halt_record(status, phase, step)
    answer = record.get('answer') if isinstance(record, dict) else None
    return answer.get('consumed') if isinstance(answer, dict) else None


def _override_provenance(
    plan_id: str,
    phase: str,
    step: str,
    status: dict[str, Any],
    refused: str,
    worktree_sha: str | None,
    operator_answer: Any,
    override_label: Any,
    *,
    reason: Any = None,
    build_status: str | None = None,
    prior_override: Any = None,
    entry_unchanged: bool = False,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Judge an override's RECORDED operator answer; ``(None, answer)`` admits it.

    The provenance is the halt's own answered escalation, not a pair of
    command-line strings: ``halt record --escalate-ask --option {label}`` followed
    by ``halt answer --selected {label}`` is the one writer of ``answer``, and only
    the option it stored is a selection. The caller may still supply
    ``--operator-answer`` / ``--override-label`` as corroboration; when it does,
    both must be present and name the recorded selection, so a stale pair cannot
    ride a newer answer.

    **The answer is BOUND to the refusal it answered, by CONSUMPTION.** An answer
    exists because an operator was asked about ONE refusal — one code, at one tree —
    and nothing clears an answered halt: not a later ``failed`` outcome (that writer
    never overwrites an existing record), and not the passage of time. Unbound, an
    answer given for a red build at tree X admits the override again at a later red
    tree Y, which is a decision the operator never made. So the first override an
    answer admits records ``{refused, worktree_sha}`` on the answer, and any later
    attempt on that same answer naming a different pair is refused
    (``build_verdict_override_answer_consumed``).

    A MISSING tree is never the same tree: a refusal that recorded no tree cannot
    prove a later call observes the tree the operator was shown, so ``None == None``
    does not match and a later override on that answer is refused. The one exception
    is an IDENTICAL REPLAY — the call would write the override already on the record,
    reason and build status included — which is admitted so an idempotent re-call
    still reports ``changed: false`` instead of turning into a refusal. Repeating an
    admission at the SAME resolved tree is likewise admitted, and a marking a call
    newly stamps IS persisted. A fresh decision — ``halt answer`` again, or a
    re-recorded halt — carries no consumption, so the operator's new answer works.

    A halt the store cannot read refuses (:data:`_cmd_halt.MALFORMED`), never
    reads as "no escalation": a store nobody can parse must not admit an override.
    An absent halt, a halt that raised no escalation, or one whose escalation is
    still unanswered is ``build_verdict_override_provenance_required``; a recorded
    selection outside :data:`BUILD_OVERRIDE_LABELS` is
    ``operator_answer_not_the_override_option``.

    Args:
        refused: The refusal code this override waives; part of the consumed pair.
        worktree_sha: The tree the refusal was observed at — the same value the caller
            stamps on the entry, so the halt record and the step record agree. ``None``
            only when the plan's own tree could not be resolved.
        reason: The override's stated reason, used to recognise an identical replay.
        build_status: The refused row's status, likewise part of an identical replay.
        prior_override: The override already stored on the step entry, or ``None``;
            an identical replay of it is admitted without a consumption refusal.
        entry_unchanged: Whether the call would write the step entry already on record
            apart from the override. The unresolved-tree replay exception requires it:
            the same override values at a different anchor is a NEW completion, not an
            idempotent re-call, so the spent answer cannot admit it.

    Returns:
        ``(refusal, None)`` when the recorded answer does not hold, or
        ``(None, answer)`` with the halt's recorded answer dict (``selected``,
        ``answered_at``, ``answered_by``) when it does; ``_recorded_override``
        persists ``operator_answer`` and ``answered_at`` from it.
    """
    record = read_halt_record(status, phase, step)
    if record is not None and record.get('malformed'):
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'halt_unreadable',
            'phase': phase,
            'step': step,
            'message': (
                f'The recorded halt for step {step!r} in phase {phase!r} cannot be read, so no '
                'recorded operator answer can be verified for --build-verdict-override. Repair '
                '`status.metadata.halts`, re-record the escalation and its answer, then retry. '
                'Nothing was written.'
            ),
        }, None
    answer = record.get('answer') if isinstance(record, dict) else None
    recorded = answer if isinstance(answer, dict) else {}
    selected = recorded.get('selected')
    if not isinstance(selected, str) or not selected.strip():
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'build_verdict_override_provenance_required',
            'phase': phase,
            'step': step,
            'message': (
                "--build-verdict-override requires a RECORDED operator answer on this step's "
                'halt: the option the operator selected must be stored by `halt answer`, not '
                'typed into this call. Record the escalation with `halt record --escalate-ask '
                f'--option "{BUILD_OVERRIDE_LABELS[0]}"`, answer it with `halt answer --selected`, '
                'then retry the override. Free text and a label alone are never a selection, so '
                'nothing was written.'
            ),
        }, None
    allowed = {normalize_option(option) for option in BUILD_OVERRIDE_LABELS}
    if normalize_option(selected) not in allowed:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'operator_answer_not_the_override_option',
            'phase': phase,
            'step': step,
            'recorded_answer': selected,
            'accepted_options': list(BUILD_OVERRIDE_LABELS),
            'message': (
                f'The recorded operator answer ({selected!r}) is not one of the override options '
                f'the build gate offers ({", ".join(BUILD_OVERRIDE_LABELS)}). An override exists '
                'only for an option the operator was shown and selected; nothing was written.'
            ),
        }, None
    if operator_answer is not None or override_label is not None:
        if not operator_answer or not override_label:
            return {
                'status': 'error',
                'plan_id': plan_id,
                'error': 'operator_answer_incomplete',
                'phase': phase,
                'step': step,
                'message': (
                    '--operator-answer and --override-label are both required when either is '
                    'supplied: an answer with no option to compare it against proves nothing. '
                    'Nothing was written.'
                ),
            }, None
        normalized_recorded = normalize_option(selected)
        if (
            normalize_option(str(operator_answer)) != normalized_recorded
            or normalize_option(str(override_label)) != normalized_recorded
        ):
            return {
                'status': 'error',
                'plan_id': plan_id,
                'error': 'operator_answer_not_the_override_option',
                'phase': phase,
                'step': step,
                'recorded_answer': selected,
                'operator_answer': operator_answer,
                'override_label': override_label,
                'accepted_options': list(BUILD_OVERRIDE_LABELS),
                'message': (
                    f'The supplied answer/label pair ({operator_answer!r} / {override_label!r}) '
                    f'does not name the recorded operator answer ({selected!r}). The record is '
                    'the witness, so a stale or invented pair mints nothing. Nothing was written.'
                ),
            }, None
    consumed = recorded.get('consumed')
    if isinstance(consumed, dict):
        same_refusal = consumed.get('refused') == refused
        consumed_tree = consumed.get('worktree_sha')
        # A missing tree on EITHER side is never a match: an unresolved tree cannot
        # prove the later call observes what the operator's answer answered for.
        same_tree = isinstance(consumed_tree, str) and isinstance(worktree_sha, str) and consumed_tree == worktree_sha
        if not (same_refusal and same_tree):
            # An IDENTICAL replay is the one admission the idempotent re-call contract
            # keeps: the call would write the very override AND the very completion
            # already on the record. The completion half is load-bearing for an
            # unresolved tree, where the override identity alone cannot tell one tree
            # from another — a changed anchor is a new completion, not a replay.
            replay = _recorded_override(reason, refused, worktree_sha, build_status, recorded)
            if not (isinstance(prior_override, dict) and prior_override == replay and entry_unchanged):
                return {
                    'status': 'error',
                    'plan_id': plan_id,
                    'error': 'build_verdict_override_answer_consumed',
                    'phase': phase,
                    'step': step,
                    'recorded_answer': selected,
                    'answered_at': recorded.get('answered_at'),
                    'consumed_for': {
                        'refused': consumed.get('refused'),
                        'worktree_sha': consumed.get('worktree_sha'),
                    },
                    'message': (
                        f'The recorded operator answer ({selected!r}) has already been spent on a '
                        f'different refusal ({consumed.get("refused")!r} at tree '
                        f'{consumed.get("worktree_sha")!r}), so it does not carry over to '
                        f'{refused!r} at tree {worktree_sha!r}. An answer is given for ONE refusal: '
                        'ask the operator again — re-record the escalation with `halt record '
                        '--escalate-ask`, answer it with `halt answer --selected`, then retry the '
                        'override. Nothing was written.'
                    ),
                }, None
    recorded['consumed'] = {'refused': refused, 'worktree_sha': worktree_sha if worktree_sha else None}
    return None, recorded


def _restamp_anchor_refusal(
    plan_id: str,
    phase: str,
    step: str,
    requested_outcome: str,
    build_verdict: dict[str, Any],
) -> dict[str, Any] | None:
    """Judge the item-5f re-anchor's newest-own-observation condition; ``None`` admits it.

    The exemption admits an anchor move over a tree no build observed only when this
    plan's build history was green at its newest point: its newest gate evidence row is
    green AND every own observation the tie reads — EVERY own row — not superseded by
    a later own row of the same arm, scope and goal set (a same-arm whole-tree success
    for an unreadable row) is green. A red, status-less or unreadable observation
    that no later same-identity row superseded refuses with a re-stamp code of its
    own, so "an older row was green" can never stand in for an observation of the
    tree being staked; another plan's row is not consulted at all, and a narrower
    arm's green cannot speak for the gate.
    """
    newest_status = build_verdict.get('build_status')
    arm_unreadable = bool(build_verdict.get('observation_arm_unreadable'))
    if newest_status == 'success' and not arm_unreadable:
        return None
    code = (
        'build_verdict_restamp_unreadable'
        if arm_unreadable or not newest_status
        else 'build_verdict_restamp_not_success'
    )
    recorded_sha = build_verdict.get('recorded_worktree_sha')
    log_file = build_verdict.get('log_file')
    if arm_unreadable:
        detail = 'its command arguments name no readable arm'
    else:
        detail = f'status {newest_status!r}' if newest_status else 'no readable status'
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': code,
        'phase': phase,
        'step': step,
        'requested_outcome': requested_outcome,
        'worktree_sha': build_verdict.get('worktree_sha'),
        'recorded_worktree_sha': recorded_sha,
        'build_status': newest_status,
        'log_file': log_file,
        'message': (
            f"Step {step!r} is build-gated and already holds a 'done' record, but this plan's "
            f'newest non-green own build observation (stamped against {recorded_sha!r}, {detail}) '
            'describes a build that did not pass'
            + (f' (build log: {log_file})' if log_file else '')
            + '. The re-stamp anchor move is admitted only over a green newest own observation '
            'of a whole tree; nothing was written. Re-run the gate and record its row, or pass '
            "--build-verdict-override with the operator's stated reason and the recorded "
            'operator answer it requires.'
        ),
    }


def _resolve_head_to_commit(sha: str) -> str | None:
    """Resolve ``sha`` to its full-hex commit object ID, or ``None`` when unresolvable.

    Runs ``git rev-parse --verify {sha}^{commit}`` in the inherited cwd — the
    tree the step ran in (the pinned worktree in phase-5+, the main checkout
    otherwise) — so the anchor is validated against the object store the
    completion claims to describe, and the PERSISTED value is the resolved
    full-hex object ID rather than the supplied spelling: ``HEAD``, a branch
    name, or ``HEAD~1`` all persist as the commit they named, so a later
    round scoping its delta against the record compares commits, never moving
    references. The ``^{commit}`` peel requires the revision to resolve to a
    commit object: a blob/tree SHA, an ambiguous abbreviation, or a wholly
    fabricated string all fail. Any git failure (not a repo, object store
    unreadable) reads as unresolvable — an anchor nobody can locate in
    history must not be persisted, whatever the reason it cannot be found.

    Injection guard: a revision starting with ``-`` is refused without ever
    reaching git, so a crafted value can never be parsed as an option flag.
    Every other value travels as a single argv element (no shell), and git
    errors on anything it cannot parse — which reads as unresolvable here.
    """
    if sha.startswith('-'):
        return None
    try:
        proc = subprocess.run(
            ['git', 'rev-parse', '--verify', f'{sha}^{{commit}}'],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() or None


def _parse_facts(raw: list[str] | None) -> tuple[dict[str, str] | None, str | None]:
    """Parse repeated ``KEY=VALUE`` tokens into a dict.

    Returns ``(facts, None)`` on success — ``facts`` is ``None`` when the caller
    supplied no ``--fact`` at all, so the persisted record keeps its historical
    shape. Returns ``(None, offending_token)`` when a token is malformed: it
    carries no ``=`` separator, or its key is empty. The value half MAY contain
    ``=`` (split is on the FIRST separator only) and MAY be empty — only the key
    is constrained. A later token for the same key overwrites the earlier one.
    """
    if not raw:
        return None, None
    facts: dict[str, str] = {}
    for token in raw:
        key, sep, value = token.partition('=')
        if not sep or not key:
            return None, token
        facts[key] = value
    return facts, None


def _with_warning(result: dict[str, Any], warning: str | None) -> dict[str, Any]:
    """Attach a diagnosable ``warning`` to a success record, when one was raised.

    Omitted entirely when no warning applies, so the ordinary record keeps its
    historical shape — the same omit-when-absent convention ``head_at_completion``
    and ``loop_back_target`` follow.
    """
    if warning:
        result['warning'] = warning
    return result


def _emit_completion_marker(plan_id: str, phase: str, step: str, outcome: str, suppress: bool) -> None:
    """Emit the ``[STEP] … Completed step:`` work-log line from the handshake write.

    Recording a finalize step's terminal outcome and emitting its completion line are
    ONE action: this ``mark-step-done`` write emits the line, so no separate,
    hand-written ``manage-logging work "[STEP] …"`` step is needed in the
    phase-6-finalize dispatcher prose. A separate instruction is skippable, and
    nothing reads the log back to confirm it, so the invariant and the log line could
    drift — and only ever toward silence. Fusing the emission to the write makes them
    one action: the line rides every terminal recording, so the two records cannot
    diverge.

    Scoped to the finalize phase — the only phase whose dispatcher emits, and whose
    dispatch audit consumes, this marker — so the emission surface (and that
    audit's completion_count) is unchanged for every other phase: a phase-5
    ``mark-step-done`` writes no such line, exactly as before.

    ``suppress`` (``--no-completion-log``) is passed ONLY by a call that RE-STAMPS
    an already-emitted step outcome — the item-5f ``head_at_completion`` re-stamp —
    so the line is emitted exactly once per step rather than once per
    ``mark-step-done`` call. A FIRST terminal recording never passes it: the item-7a
    merge-anyway resolution is the escalate-ask step's first and only terminal
    write, so it MUST emit and does NOT carry the flag. Best-effort:
    :func:`plan_logging.log_entry` swallows every error, so
    a logging failure never turns a successful record into a failed one.

    ``outcome`` is the terminal outcome this write is recording — already
    validated against :data:`VALID_OUTCOMES` by the caller. The line carries it
    because the writer already holds it: a completion marker that named only the
    step said a step *finished* without saying how it finished, so a reader
    counting completions could not tell a ``done`` from a ``failed`` or a
    ``loop_back`` without re-reading ``status.metadata.phase_steps``. The shape
    comes from the shared :data:`COMPLETION_MARKER_TEMPLATE` rather than a local
    f-string, so the ``--no-completion-log`` help string — which interpolates
    that same constant — cannot describe a line this function does not emit.
    The retrospective's read pattern is a SEPARATE literal
    (:data:`COMPLETION_MARKER_RE`) and is not equal to the template by design;
    what keeps it reading what this emits is the round-trip test in
    ``test/plan-marshall/manage-status/test_step_completion_marker.py``, which
    fails if a widening here leaves the consumer matching a retired shape.
    """
    if suppress or phase != _COMPLETION_MARKER_PHASE:
        return
    log_entry(
        'work',
        plan_id,
        'INFO',
        format_completion_marker(phase=phase, step=step, outcome=outcome),
    )


def _stamp_failed_halt(
    status: dict[str, Any],
    phase: str,
    step: str,
    outcome: str,
    display_detail: str | None,
) -> None:
    """Record the halt a ``failed`` outcome IS, without ever clobbering another halt.

    The roster in ``phase-6-finalize/SKILL.md`` calls a step's
    ``mark-step-done --outcome failed`` a halt, so this writer must put the stop
    into the store — otherwise a step failed by the item-5 precondition or the
    timeout wrapper leaves ``phase_steps.failed`` and no halt, and the continuation
    check reads ``no_halt_record`` for a step that demonstrably stopped.

    It NEVER overwrites an existing record: an unanswered escalation is the
    operator's decision to make, and a later ``failed`` write must not quietly
    replace it with a non-escalating halt that would then admit a retry.
    """
    if outcome != 'failed':
        return
    if read_halt_record(status, phase, step) is not None:
        return
    record_halt(
        status,
        phase,
        step,
        outcome='failed',
        reason=(display_detail or '').strip() or 'mark-step-done recorded failed without a display detail',
    )


def cmd_mark_step_done(args: argparse.Namespace) -> dict | None:
    """Mark a phase step with an outcome inside status.metadata.phase_steps."""
    status = require_status(args)
    if status is None:
        return None

    outcome = args.outcome
    if outcome not in VALID_OUTCOMES:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_outcome',
            'message': f'Outcome must be one of {list(VALID_OUTCOMES)}, got: {outcome}',
        }

    phase = args.phase
    # Canonicalize the step key at the mark-step-done boundary via the shared
    # resolver so the recorded key always equals the bare manifest key the
    # dispatcher reads back — no more step_record_mismatched_key orphans.
    step = canonicalize_step_key(args.step) if args.step else args.step
    if not phase or not step:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_argument',
            'message': '--phase and --step are required and must be non-empty',
        }

    # CLOSED yield-name check: a yield must name a member of its phase's
    # composed step roster. A 6-finalize yield that names no manifest step —
    # a typo, a paraphrase, an invented name — is refused before anything is
    # persisted: a yield that names nothing real can never enter the record.
    # There is no --force override for this branch: --force governs outcome
    # conflicts, not the record's own well-formedness.
    roster, roster_warning = _derive_phase_roster(phase, args.plan_id)
    if roster is not None and step not in roster:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'unknown_yield_name',
            'phase': phase,
            'step': step,
            'message': (
                f'Step {step!r} is not a member of the {phase!r} composed step '
                'roster. Nothing was written. Record the yield under its '
                'manifest step name — the CLOSED yield-name set for '
                '6-finalize is the manifest phase_6.steps list.'
            ),
        }

    display_detail = getattr(args, 'display_detail', None)
    head_at_completion = getattr(args, 'head_at_completion', None)
    loop_back_target = getattr(args, 'loop_back_target', None)
    loop_back_cause = getattr(args, 'loop_back_cause', None)

    # 6-finalize yields MUST carry a progress narrative: an omitted, empty,
    # or whitespace-only display_detail passes persistence today and leaves
    # the record with no account of what the step did — an undocumented
    # yield the new phase-6 contract forbids from entering the record.
    # Refused before anything is persisted, for phase 6-finalize only;
    # every other phase retains optional details. There is no --force
    # override: --force governs outcome conflicts, not well-formedness.
    if phase == '6-finalize' and (display_detail is None or not display_detail.strip()):
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'display_detail_required',
            'phase': phase,
            'step': step,
            'message': (
                '--display-detail is required for phase 6-finalize: an omitted, '
                'empty, or whitespace-only detail was supplied and nothing was '
                'written. Describe what the step did in one ASCII line — the '
                'progress narrative is mandatory on every 6-finalize yield.'
            ),
        }

    facts, bad_fact_token = _parse_facts(getattr(args, 'fact', None))
    if bad_fact_token is not None:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_fact',
            'phase': phase,
            'step': step,
            'offending_token': bad_fact_token,
            'message': (f'--fact expects KEY=VALUE with a non-empty KEY, got: {bad_fact_token!r}'),
        }

    # Progress/control split: display_detail is the progress channel and must
    # carry actual progress — a bare control token restates the outcome
    # instead of documenting it, so the narrative channel is empty while
    # control sits in both. Refused before anything is persisted; there is no
    # --force override, exactly as for the yield-name check above.
    if isinstance(display_detail, str) and display_detail.strip().lower() in _CONTROL_TOKENS:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'display_detail_is_control_token',
            'phase': phase,
            'step': step,
            'message': (
                f'--display-detail {display_detail!r} is a bare control token, '
                'not a progress narrative. Nothing was written. Describe what '
                'the step did — control intent rides --outcome / '
                '--loop-back-target, progress rides --display-detail.'
            ),
        }

    # An escalate_ask hands the decision to the operator: the step stopped precisely
    # because its next move is not the leaf's to choose. Recording a RESOLUTION over
    # an unanswered escalation therefore asserts a decision nobody made — the observed
    # failure where a halt was followed by an improvised recovery and a green
    # completion. The halt store is read here, and `done` / `skipped` are refused
    # until `halt answer` records the option the operator selected. `failed` and
    # `loop_back` stay writable: they are progress, not a completion claim, and a
    # step that fails again while an escalation is open must still be able to say so.
    # No --force override: --force governs outcome conflicts, not authority to resolve.
    answer_context_warning: str | None = None
    if outcome in RESOLUTION_OUTCOMES:
        escalation = unanswered_escalation(status, phase, step)
        if escalation is not None and escalation.get('malformed'):
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'halt_unreadable',
                'phase': phase,
                'step': step,
                'requested_outcome': outcome,
                'message': (
                    f'The halt recorded for step {step!r} in phase {phase!r} cannot be read, so '
                    f'the {outcome!r} resolution was refused and nothing was written. Repair '
                    '`status.metadata.halts` and re-record the halt — an unreadable store must '
                    'not admit a completion.'
                ),
            }
        if escalation is not None:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'escalation_unanswered',
                'phase': phase,
                'step': step,
                'requested_outcome': outcome,
                'halt_outcome': escalation.get('outcome'),
                'halt_reason': escalation.get('reason'),
                'message': (
                    f'Step {step!r} in phase {phase!r} halted with an operator escalation '
                    f'({escalation.get("outcome")!r}: {escalation.get("reason")!r}) and no '
                    f'operator answer is recorded, so the {outcome!r} resolution was refused '
                    'and nothing was written. Ask the operator, record the selected option '
                    'with `manage-status halt answer --phase '
                    f'{phase} --step {step} --selected "<option>"`, then record the outcome.'
                ),
            }
        # The recorded answer's dispatch source: a leaf-sourced answer is refused
        # and an unreadable context fails closed. ``unknown`` (the value the seam
        # declares today, and how an older answer without the field reads — never
        # ``main``) is admitted WITH a report that the gate cannot enforce that an
        # operator rather than a leaf gave it.
        answer_context = halt_answer_context(status, phase, step)
        if answer_context is not None:
            if answer_context['state'] == ANSWERED_BY_LEAF:
                return {
                    'status': 'error',
                    'plan_id': args.plan_id,
                    'error': 'halt_answer_leaf_sourced',
                    'phase': phase,
                    'step': step,
                    'requested_outcome': outcome,
                    'answered_by': answer_context['answered_by'],
                    'message': (
                        f'Step {step!r} in phase {phase!r} halted with an escalation whose recorded '
                        "answer is leaf-sourced (answered_by=leaf), so it is not an operator's "
                        f'selection and the {outcome!r} resolution was refused; nothing was written. '
                        'Ask the operator and record their selection with `manage-status halt answer`.'
                    ),
                }
            if answer_context['state'] == 'unreadable':
                return {
                    'status': 'error',
                    'plan_id': args.plan_id,
                    'error': 'halt_answer_context_unreadable',
                    'phase': phase,
                    'step': step,
                    'requested_outcome': outcome,
                    'answered_by': answer_context['answered_by'],
                    'message': (
                        f'Step {step!r} in phase {phase!r} halted with an escalation whose recorded '
                        'answer carries an unreadable dispatch context, so the '
                        f'{outcome!r} resolution was refused; nothing was written. Repair the '
                        "halt answer's `answered_by` field and retry."
                    ),
                }
            if answer_context['state'] == 'unknown':
                answer_context_warning = (
                    'the recorded halt answer has answered_by=unknown: the platform-runtime seam '
                    'cannot distinguish a leaf from the main context, so this gate cannot enforce '
                    'that the answer came from the operator'
                )

    # Loop-back target validation: required for loop_back outcomes, forbidden otherwise.
    # This is a breaking-change validation per Deliverable 3 of the finalize-loopback
    # plan — no backwards-compat fallback. Loop-back-emitting steps MUST classify
    # the disposition as inline-fixable (target=6-finalize) or fix-task-required
    # (target=5-execute) before persisting the outcome.
    if outcome == 'loop_back':
        if loop_back_target is None:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'missing_loop_back_target',
                'phase': phase,
                'step': step,
                'message': (
                    '--loop-back-target is required when --outcome=loop_back. '
                    f'Must be one of {list(VALID_LOOP_BACK_TARGETS)}. See the '
                    'phase-6-finalize "Loop-back Target Contract" subsection for '
                    'the granularity invariant.'
                ),
            }
        if loop_back_target not in VALID_LOOP_BACK_TARGETS:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'invalid_loop_back_target',
                'phase': phase,
                'step': step,
                'message': (
                    f'--loop-back-target must be one of {list(VALID_LOOP_BACK_TARGETS)}, got: {loop_back_target}'
                ),
            }
        # The CAUSE decides which budget the dispatcher spends the round from, so
        # it is validated and normalized before anything is persisted: an omitted
        # cause is the ordinary fix-and-recheck round, and a value outside the
        # closed set would leave the dispatcher unable to name a budget at all.
        if loop_back_cause is None:
            loop_back_cause = FIX_CAUSE
        if loop_back_cause not in LOOP_BACK_CAUSES:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'invalid_loop_back_cause',
                'phase': phase,
                'step': step,
                'message': (
                    f'--loop-back-cause must be one of {list(LOOP_BACK_CAUSES)}, got: {loop_back_cause!r}. '
                    'Nothing was written.'
                ),
            }
    elif loop_back_target is not None:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'unexpected_loop_back_target',
            'phase': phase,
            'step': step,
            'message': (
                f'--loop-back-target is only valid when --outcome=loop_back '
                f'(got --outcome={outcome}, --loop-back-target={loop_back_target})'
            ),
        }
    elif loop_back_cause is not None:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'unexpected_loop_back_cause',
            'phase': phase,
            'step': step,
            'message': (
                f'--loop-back-cause is only valid when --outcome=loop_back '
                f'(got --outcome={outcome}, --loop-back-cause={loop_back_cause})'
            ),
        }

    # Head-anchor validation: a head-dependent step's terminal ``done`` record is
    # what the NEXT round scopes its delta against (its delta anchor), and
    # what the dispatcher's re-entry check compares the live HEAD to. A ``done``
    # with no SHA therefore records a verdict nobody can locate in history — it
    # reads as green for a diff it may never have examined. The absence is refused
    # rather than tolerated; the obligation is declared in
    # ``extension-api/standards/ext-point-finalize-step.md``.
    head_derivation_warning: str | None = None
    if outcome == 'done':
        is_head_dependent, head_derivation_warning = _derive_head_dependence(step)
        if is_head_dependent and not head_at_completion:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'missing_head_at_completion',
                'phase': phase,
                'step': step,
                'message': (
                    f'Step {step!r} declares head_dependent: true, so --head-at-completion '
                    'is required when --outcome=done. Nothing was written. Resolve the '
                    'worktree HEAD immediately before this call and pass it as '
                    '--head-at-completion {sha}. See the ext-point-finalize-step.md '
                    '"head_dependent" field contract for the fail-closed obligation.'
                ),
            }
        if head_at_completion:
            resolved_head = _resolve_head_to_commit(head_at_completion)
            if resolved_head is None:
                return {
                    'status': 'error',
                    'plan_id': args.plan_id,
                    'error': 'unknown_head_at_completion',
                    'phase': phase,
                    'step': step,
                    'message': (
                        f'--head-at-completion {head_at_completion!r} resolves to no commit '
                        'in the local object store. Nothing was written. Resolve the '
                        'worktree HEAD immediately before this call and pass the real SHA — '
                        'a fabricated anchor records a verdict nobody can locate in history.'
                    ),
                }
            # Persist the canonical object ID, not the supplied spelling: a
            # symbolic anchor (HEAD, a branch, HEAD~1) would otherwise move
            # under the record and break every later delta the record scopes.
            head_at_completion = resolved_head
        # A finalize review step is done only at a head its own closing round graded.
        # Checked here, before anything is written, so a first completion, a re-stamp
        # and a forced write all rest on the same recorded round.
        if not is_operator_close(args, facts):
            round_refusal = review_round_refusal(status, args.plan_id, phase, step, head_at_completion)
            if round_refusal is not None:
                return round_refusal

    # Build-verdict tie: a completion claim (``done`` or ``skipped``) on a
    # build-gated phase-6 step says the tree passed its build gate, so it is refused
    # unless every change-ledger build row for the CURRENT tree that no later row of
    # the same arm, scope and goal set supersedes — an unreadable row only by a later
    # readable whole-tree success of the same arm — carries a readable ``success`` and
    # the tree has gate evidence. The set is the manifest validation's own declaration, reused
    # rather than restated. Every unknown — an unreadable ledger, no row, an
    # unreadable row, a row for another tree, a row whose tree is unrecorded, a
    # non-success status, and an UNDERIVABLE gated set (which would let no step be
    # shown to be outside the gate) — is a refusal with its own code, never a pass.
    # ``skipped`` is held to the same tie: the push freshness gate admits a record
    # whatever its outcome and never reads a build verdict, so a skip written over a
    # red build would clear the gate exactly as a ``done`` would.
    #
    # ``--build-verdict-override`` is the operator's explicit override: it admits
    # the write and is recorded on the entry, so a waived refusal is visible on the
    # record that claims completion. It is admitted only beside a RECORDED operator
    # answer — the option ``halt answer`` stored on this step's answered escalation,
    # which is the one writer of ``answer`` — where a command-line pair is read only
    # as corroboration. A leaf's free text can never mint an override, and the answer
    # is spent by the first refusal it waives, so it cannot authorise a later one.
    #
    # ONE narrow exemption, and it is scoped to the fact that distinguishes it: a
    # re-stamp whose current tree has NO gate evidence row at all
    # (``build_verdict_other_head``) is the item-5f re-anchor — the step completed at
    # a tree the gate vetted, the dispatcher's instrumentation then committed that
    # step's own auto-fixes, and no build ran against the commit it made, so no row
    # can exist for it. The exemption is admitted only when this plan's build history
    # was green at its newest point: its newest GATE EVIDENCE row is green and every
    # own observation NOT superseded must be green — a readable one by a later own row
    # of the same arm, scope and goal set, an unreadable one only by a later readable
    # whole-tree success of the same arm (the supersession rule the first-completion
    # path applies). A
    # red, status-less or hashless unsuperseded row refuses with its own code, because
    # neither another plan's row nor "an older green row" is an observation of the tree
    # being staked, and a newer red narrower arm of this plan describes its build
    # history just as surely as a red gate row does. The exemption is therefore "no
    # gate row observed this tree AND this plan's unsuperseded observations were
    # green", never "the record already says done": a record that says done is not
    # itself evidence that the tree's build ran green.
    build_verdict_override: dict[str, Any] | None = None
    # Set when an admitted override newly stamped the halt answer's ``consumed``
    # marking. That marking must reach disk even on the unchanged-entry path below,
    # which otherwise returns without writing: a marker left in memory would leave the
    # answer reusable for a second, different refusal.
    consumption_marked = False
    if phase == _BUILD_GATE_PHASE and outcome in _BUILD_GATED_OUTCOMES:
        existing_phase_steps = ((status.get('metadata') or {}).get('phase_steps') or {}).get(phase)
        existing_record, _existing_key = (
            _locate_entry(existing_phase_steps, step) if isinstance(existing_phase_steps, dict) else (None, None)
        )
        is_restamp = isinstance(existing_record, dict) and existing_record.get('outcome') == 'done'
        # The override already on the record, if any: an EXACT replay of it is the one
        # admission the consumption binding keeps, so the idempotent re-call survives.
        prior_override = existing_record.get(BUILD_VERDICT_OVERRIDE_KEY) if isinstance(existing_record, dict) else None
        # The non-override half of the idempotency comparison, computed BEFORE the
        # consumption check so an unresolved-tree replay can require it: a changed
        # anchor or narrative is a new completion, not an idempotent re-call.
        entry_unchanged = _completion_is_unchanged(
            existing_record, outcome, display_detail, head_at_completion, loop_back_target, loop_back_cause, facts
        )
        anchor_move_admitted = False
        gated_steps, gate_set_warning = _build_gated_step_set()
        override_reason = getattr(args, 'build_verdict_override', None)
        override_answer = getattr(args, 'operator_answer', None)
        override_label = getattr(args, 'override_label', None)
        if override_reason is not None and not str(override_reason).strip():
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'invalid_build_verdict_override',
                'phase': phase,
                'step': step,
                'message': (
                    '--build-verdict-override requires a non-empty reason: an override is the '
                    "operator's stated decision to complete a build-gated step over the recorded "
                    'build verdict, and an empty reason records no decision. Nothing was written.'
                ),
            }
        if gated_steps is None:
            # Fail CLOSED, unlike the roster and head-dependence derivations: their
            # absence only withholds an extra check, while this one's absence
            # DISABLES the check the standing constraint says no path may skip.
            if override_reason is None:
                return {
                    'status': 'error',
                    'plan_id': args.plan_id,
                    'error': 'build_gate_set_unreadable',
                    'phase': phase,
                    'step': step,
                    'requested_outcome': outcome,
                    'message': (
                        f'{gate_set_warning}. Nothing was written: without the phase-6 '
                        'build-evidence step set no step can be shown to be outside the build '
                        'gate, so a completion claim would assert a verdict nobody could '
                        'check. Repair the manage-execution-manifest install, or pass '
                        "--build-verdict-override with the operator's stated reason and the "
                        'recorded operator answer it requires.'
                    ),
                }
            gate_set_tree = _build_current_tree_sha(args.plan_id)
            consumption_before = _halt_consumption(status, phase, step)
            provenance_refusal, recorded_answer = _override_provenance(
                args.plan_id,
                phase,
                step,
                status,
                'build_gate_set_unreadable',
                gate_set_tree,
                override_answer,
                override_label,
                reason=override_reason,
                build_status=None,
                prior_override=prior_override,
                entry_unchanged=entry_unchanged,
            )
            if provenance_refusal is not None:
                return provenance_refusal
            consumption_marked = _halt_consumption(status, phase, step) != consumption_before
            build_verdict_override = _recorded_override(
                override_reason, 'build_gate_set_unreadable', gate_set_tree, None, recorded_answer
            )
        elif step in gated_steps:
            build_verdict = _build_verdict_at_head(args.plan_id, step)
            if not build_verdict['ok']:
                if is_restamp and override_reason is None and build_verdict['code'] == 'build_verdict_other_head':
                    restamp_refusal = _restamp_anchor_refusal(args.plan_id, phase, step, outcome, build_verdict)
                    if restamp_refusal is not None:
                        return restamp_refusal
                    anchor_move_admitted = True
                elif override_reason is None:
                    return {
                        'status': 'error',
                        'plan_id': args.plan_id,
                        'error': build_verdict['code'],
                        'phase': phase,
                        'step': step,
                        'requested_outcome': outcome,
                        'worktree_sha': build_verdict['worktree_sha'],
                        'recorded_worktree_sha': build_verdict['recorded_worktree_sha'],
                        'build_status': build_verdict['build_status'],
                        'log_file': build_verdict['log_file'],
                        'message': build_verdict['message'],
                    }
                else:
                    # The provenance is read only where the override actually waives
                    # a refusal: over a green verdict there is nothing to waive, and a
                    # leftover override argument must not manufacture a refusal of a
                    # completion the build itself admits.
                    consumption_before = _halt_consumption(status, phase, step)
                    provenance_refusal, recorded_answer = _override_provenance(
                        args.plan_id,
                        phase,
                        step,
                        status,
                        build_verdict['code'],
                        build_verdict['worktree_sha'],
                        override_answer,
                        override_label,
                        reason=override_reason,
                        build_status=build_verdict['build_status'],
                        prior_override=prior_override,
                        entry_unchanged=entry_unchanged,
                    )
                    if provenance_refusal is not None:
                        return provenance_refusal
                    consumption_marked = _halt_consumption(status, phase, step) != consumption_before
                    build_verdict_override = _recorded_override(
                        override_reason,
                        build_verdict['code'],
                        build_verdict['worktree_sha'],
                        build_verdict['build_status'],
                        recorded_answer,
                    )
        # A waiver the record already carries survives an anchor move that records
        # none of its own: the re-stamp admits no new decision, so it must not
        # silently drop the operator's.
        if build_verdict_override is None and anchor_move_admitted and isinstance(existing_record, dict):
            prior_override = existing_record.get(BUILD_VERDICT_OVERRIDE_KEY)
            if isinstance(prior_override, dict):
                build_verdict_override = prior_override

    # Merge the derivation warnings: the yield-name roster check above may
    # have declined (unresolvable roster for a 6-finalize step) and the
    # head-dependence check may have declined too. Every warning rides the
    # success record; neither blocks the write. The build-gated step set is NOT
    # in this join: its underivable state refused above, because there the
    # absence would disable a check rather than withhold an extra one.
    combined_warning = (
        '; '.join(warning for warning in (roster_warning, head_derivation_warning, answer_context_warning) if warning)
        or None
    )

    metadata: dict[str, Any] = status.setdefault('metadata', {})
    phase_steps: dict[str, Any] = metadata.setdefault('phase_steps', {})
    phase_entry: dict[str, Any] = phase_steps.setdefault(phase, {})

    # Tracking ``existing_key`` lets the conflict check fire against the true
    # existing outcome AND lets the write below pop a stale legacy key so a
    # duplicate legacy-vs-canonical pair never survives a re-run.
    existing, existing_key = _locate_entry(phase_entry, step)

    # SHIM(B): status.metadata.phase_steps entries stored as bare strings before step storage became {"outcome": ...} dicts.
    # shim-owner: manage-status
    # shim-floor: the mark-step-done change that switched phase_steps step storage from bare strings to {"outcome": ..., "display_detail": ...} dicts
    # shim-remove-when: no in-flight plan's status.json can still carry a bare-string phase_steps entry
    if isinstance(existing, str) and not args.force:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'legacy_string_entry',
            'phase': phase,
            'step': step,
            'existing_outcome': existing,
            'requested_outcome': outcome,
            'message': (
                f'Step {step!r} in phase {phase!r} has legacy bare-string storage '
                f'({existing!r}); re-run with --force to migrate the entry to the '
                'dict shape {"outcome": ..., "display_detail": ...}.'
            ),
        }

    new_entry = _build_entry(
        outcome, display_detail, head_at_completion, loop_back_target, facts, build_verdict_override, loop_back_cause
    )
    # The recorded override is echoed on every success payload that carries the
    # entry — and only when one was recorded, so a build-gated step completed on
    # a green row (or a step outside the set) keeps its historical payload shape.
    override_echo: dict[str, Any] = (
        {BUILD_VERDICT_OVERRIDE_KEY: build_verdict_override} if build_verdict_override is not None else {}
    )
    previous_override_echo: dict[str, Any] = {}
    if isinstance(existing, dict) and BUILD_VERDICT_OVERRIDE_KEY in existing:
        previous_override_echo = {f'previous_{BUILD_VERDICT_OVERRIDE_KEY}': existing.get(BUILD_VERDICT_OVERRIDE_KEY)}

    if isinstance(existing, dict):
        existing_outcome = existing.get('outcome')
        existing_detail = existing.get('display_detail')
        existing_head = existing.get('head_at_completion')
        existing_loop_back_target = existing.get('loop_back_target')
        existing_loop_back_cause = existing.get('loop_back_cause')
        # A record written before the cause existed carries none, and the request
        # normalizes an omitted cause to `fix`. Read the stored absence AS `fix` on
        # a loop_back row, or an unchanged re-call would look like a change: it
        # would append a firing, bump `firing_count` and emit a second completion
        # marker for a record nothing about which moved. An explicit stored `await`
        # still differs from `fix`, so a real change is still detected.
        if existing_outcome == 'loop_back' and existing_loop_back_cause is None:
            existing_loop_back_cause = FIX_CAUSE
        existing_facts = existing.get('facts')
        existing_build_verdict_override = existing.get(BUILD_VERDICT_OVERRIDE_KEY)
        # ONE comparison function decides the unchanged-entry path and the
        # unresolved-tree replay exception (see :func:`_completion_is_unchanged`), so a
        # field added to it takes effect in both places at once instead of one copy
        # drifting from the other. The override is compared beside it because the
        # override is not part of the step entry's completion identity.
        completion_unchanged = _completion_is_unchanged(
            existing, outcome, display_detail, head_at_completion, loop_back_target, loop_back_cause, facts
        )
        entry_matches = completion_unchanged and existing_build_verdict_override == build_verdict_override
        if entry_matches:
            # The entry did not move, but the answer's consumption marking may have been
            # stamped by this very call (a record written before the marking existed, or
            # one restored by another writer). Persist it: a marker left in memory would
            # let the same answer authorize a second, different refusal. The reported
            # result still says `changed: false`, because the STEP ENTRY is unchanged.
            if consumption_marked:
                write_status(args.plan_id, status)
            return _with_warning(
                {
                    'status': 'success',
                    'plan_id': args.plan_id,
                    'phase': phase,
                    'step': step,
                    'outcome': outcome,
                    'display_detail': display_detail,
                    'head_at_completion': head_at_completion,
                    'loop_back_target': loop_back_target,
                    'loop_back_cause': loop_back_cause,
                    'facts': facts,
                    **override_echo,
                    'changed': False,
                },
                combined_warning,
            )
        if existing_outcome == outcome and not entry_matches:
            if existing_key is not None and existing_key != step:
                phase_entry.pop(existing_key, None)
            # This IS a re-fire (same outcome, changed detail/head/target/cause/facts),
            # so the superseded firing joins the trail. The idempotent branch
            # ABOVE returned without reaching here, which is what keeps an
            # unchanged re-call from appending a duplicate firing.
            _extend_firing_history(existing, new_entry)
            phase_entry[step] = new_entry
            _stamp_failed_halt(status, phase, step, outcome, display_detail)
            write_status(args.plan_id, status)
            _emit_completion_marker(args.plan_id, phase, step, outcome, getattr(args, 'no_completion_log', False))
            return _with_warning(
                {
                    'status': 'success',
                    'plan_id': args.plan_id,
                    'phase': phase,
                    'step': step,
                    'outcome': outcome,
                    'display_detail': display_detail,
                    'head_at_completion': head_at_completion,
                    'loop_back_target': loop_back_target,
                    'loop_back_cause': loop_back_cause,
                    'facts': facts,
                    **override_echo,
                    'changed': True,
                    'previous_outcome': existing_outcome,
                    'previous_display_detail': existing_detail,
                    'previous_head_at_completion': existing_head,
                    'previous_loop_back_target': existing_loop_back_target,
                    'previous_loop_back_cause': existing_loop_back_cause,
                    'previous_facts': existing_facts,
                    **previous_override_echo,
                },
                combined_warning,
            )
        if (existing_outcome, outcome) not in _TRANSITIONS_LEGAL_WITHOUT_FORCE and not args.force:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'conflict',
                'phase': phase,
                'step': step,
                'existing_outcome': existing_outcome,
                'requested_outcome': outcome,
                'message': (
                    f'Step {step!r} in phase {phase!r} already marked as '
                    f'{existing_outcome!r}; use --force to overwrite with {outcome!r}'
                ),
            }

    previous_outcome = None
    previous_detail = None
    previous_head = None
    previous_loop_back_target = None
    previous_loop_back_cause = None
    previous_facts = None
    if isinstance(existing, dict):
        previous_outcome = existing.get('outcome')
        previous_detail = existing.get('display_detail')
        previous_head = existing.get('head_at_completion')
        previous_loop_back_target = existing.get('loop_back_target')
        previous_loop_back_cause = existing.get('loop_back_cause')
        previous_facts = existing.get('facts')

    if existing_key is not None and existing_key != step:
        phase_entry.pop(existing_key, None)
    # The outcome-changing write. It is reached by a transition the
    # _TRANSITIONS_LEGAL_WITHOUT_FORCE table admits (failed -> any, loop_back ->
    # any, done -> failed, done -> loop_back) or by a --force overwrite of a pair
    # outside it; either way the superseded firing joins the trail. A first
    # firing reaches here with `existing` absent, so nothing is added to the
    # trail and the record keeps its historical shape.
    _extend_firing_history(existing, new_entry)
    phase_entry[step] = new_entry
    _stamp_failed_halt(status, phase, step, outcome, display_detail)
    write_status(args.plan_id, status)
    _emit_completion_marker(args.plan_id, phase, step, outcome, getattr(args, 'no_completion_log', False))

    return _with_warning(
        {
            'status': 'success',
            'plan_id': args.plan_id,
            'phase': phase,
            'step': step,
            'outcome': outcome,
            'display_detail': display_detail,
            'head_at_completion': head_at_completion,
            'loop_back_target': loop_back_target,
            'loop_back_cause': loop_back_cause,
            'facts': facts,
            **override_echo,
            'changed': True,
            'previous_outcome': previous_outcome,
            'previous_display_detail': previous_detail,
            'previous_head_at_completion': previous_head,
            'previous_loop_back_target': previous_loop_back_target,
            'previous_loop_back_cause': previous_loop_back_cause,
            'previous_facts': previous_facts,
            **previous_override_echo,
        },
        combined_warning,
    )


def _locate_entry(phase_entry: dict[str, Any], step: str) -> tuple[Any, str | None]:
    """Return ``(entry, stored_key)`` for the canonical ``step`` in one phase's map.

    Prefers an exact match under the canonical key. When it misses, falls back to
    a canonicalized-match scan so a stale legacy (pre-migration) key such as
    ``default:push`` is still located when the caller names the canonical
    ``push``. ``(None, None)`` means the phase holds no record for the step.
    """
    entry = phase_entry.get(step)
    if entry is not None:
        return entry, step
    # The exact lookup missed, so the record may still sit under the key shape a
    # pre-migration run stored: the ``default:``-prefixed step key. The scan
    # reconciles that stored key with the bare canonical query, and returns the
    # key it was actually found under so the caller can pop it on rewrite.
    # SHIM(B): a pre-migration default:-prefixed phase_steps key (canonical form is the bare step key).
    # shim-owner: manage-status
    # shim-floor: the step-key canonicalization change (canonicalize_step_key) that made the bare step key canonical, superseding the default:-prefixed form
    # shim-remove-when: no status.json can still carry a default:-prefixed phase_steps key
    for stored_key, stored_entry in phase_entry.items():
        if canonicalize_step_key(stored_key) == step:
            return stored_entry, stored_key
    return None, None


def find_step_record(status: dict[str, Any], phase: str, step: str) -> Any:
    """Return the stored record for ``step`` in ``phase``, or ``None`` when absent.

    Read-only. ``step`` is canonicalized here, so a caller may pass either the
    bare manifest key or its ``default:``-prefixed form.
    """
    metadata = status.get('metadata')
    phase_steps = metadata.get('phase_steps') if isinstance(metadata, dict) else None
    phase_entry = phase_steps.get(phase) if isinstance(phase_steps, dict) else None
    if not isinstance(phase_entry, dict):
        return None
    entry, _stored_key = _locate_entry(phase_entry, canonicalize_step_key(step))
    return entry


def write_refire_waiver(status: dict[str, Any], phase: str, step: str, head: str, basis: str) -> str | None:
    """Stamp a ``refire_waiver`` onto ``step``'s existing ``done`` record.

    A head-dependent step whose ``done`` record sits at an older HEAD is re-fired
    when HEAD advances. The waiver is the operator's recorded decision that the
    step is NOT re-fired at one specific HEAD: ``head`` is the HEAD the waiver
    holds for, ``basis`` is why. A reader honours it only while the live HEAD
    equals ``head``; at any other HEAD it is void.

    The waiver is a SIBLING key. The record's ``outcome``, ``head_at_completion``
    and firing history are left exactly as they were — the step stays ``done`` at
    the anchor it actually completed at, and the waiver says only that its
    staleness at ``head`` was accepted. It is never written as a new outcome.

    Mutates ``status`` in place and does not persist it; the caller writes the
    document once it has stamped every waiver it owes. Returns ``None`` on
    success, or the refusal reason when ``step`` holds no ``done`` record — there
    is no re-fire to waive for a step that has not completed, and a waiver
    written there would be read as one.

    A later ``mark-step-done`` builds its entry fresh through
    :func:`_build_entry`, which carries no waiver, so a waiver never survives a
    real re-fire of the step.
    """
    record = find_step_record(status, phase, step)
    if not isinstance(record, dict) or record.get('outcome') != 'done':
        found = record.get('outcome') if isinstance(record, dict) else None
        return (
            f'step {step!r} in phase {phase!r} has no done record to waive a re-fire of (recorded outcome: {found!r})'
        )
    record[REFIRE_WAIVER_KEY] = {'head': head, 'basis': basis}
    return None


def _build_entry(
    outcome: str,
    display_detail: str | None,
    head_at_completion: str | None,
    loop_back_target: str | None,
    facts: dict[str, str] | None,
    build_verdict_override: dict[str, Any] | None = None,
    loop_back_cause: str | None = None,
) -> dict[str, Any]:
    """Build the phase_entry[step] dict, omitting optional keys when None.

    The entry is built from these arguments alone. A ``refire_waiver`` on
    the record this entry replaces is deliberately not carried over: a waiver
    answers for one recorded completion, and a new firing is a new completion.

    Legacy compatibility: callers that omit ``--head-at-completion`` produce
    the historical two-key shape ``{"outcome": ..., "display_detail": ...}``.
    Only when a SHA is supplied does the third key appear in the persisted
    record. Same shape applies to ``loop_back_target`` — it appears only on
    ``loop_back`` outcome rows (the validation above guarantees it is always
    present when the outcome is ``loop_back`` and never present otherwise) —
    and to ``loop_back_cause``, which rides beside the target on the same rows
    and is likewise normalized before it gets here. ``facts`` appears only when
    the caller supplied at least one ``--fact KEY=VALUE``, and
    ``build_verdict_override`` appears only when an operator's override waived a
    refused build verdict.
    """
    entry: dict[str, Any] = {'outcome': outcome, 'display_detail': display_detail}
    if head_at_completion is not None:
        entry['head_at_completion'] = head_at_completion
    if loop_back_target is not None:
        entry['loop_back_target'] = loop_back_target
        entry['loop_back_cause'] = loop_back_cause or FIX_CAUSE
    if facts:
        entry['facts'] = facts
    if build_verdict_override is not None:
        entry[BUILD_VERDICT_OVERRIDE_KEY] = build_verdict_override
    return entry


def _extend_firing_history(existing: Any, new_entry: dict[str, Any]) -> None:
    """Fold the SUPERSEDED firing into the new entry's append-only trail.

    A finalize step can fire more than once — the ordinary shape is a step that
    emits ``loop_back``, is re-fired, and eventually returns ``done``. The write
    is ``phase_entry[step] = new_entry``, so without this the earlier firings
    were echoed to the caller in the ``previous_*`` return fields and then lost:
    a reader of ``status.metadata.phase_steps`` could not tell a step that
    succeeded first time from one that looped back twice before succeeding.

    Two ADDITIVE sibling keys carry the history, and the shape constraints are
    load-bearing:

    * ``firing_count`` — how many times the step has now fired.
    * ``prior_firings`` — the superseded firings in order, oldest first, each a
      dict carrying its ``outcome`` plus its ``loop_back_target`` when one was
      set. Append-only: an existing trail is never rewritten, only extended.

    ``outcome`` continues to mean the LATEST firing and keeps its position and
    meaning, the entry stays a dict, and nothing is nested under a history key.
    That is what leaves ``_invariants.py::_capture_phase_steps_complete``
    unperturbed — it rejects a bare-string entry, requires
    ``raw.get('outcome') == 'done'``, and hashes only the sorted required step
    NAMES, never the entry contents.

    Both keys follow the module's existing omit-when-absent convention: a FIRST
    firing has no superseded firing to record, so ``existing`` is absent and this
    writes nothing — the persisted record is byte-identical to the historical
    shape. The keys appear only from the second firing onward.

    A legacy bare-string ``existing`` (reachable only under ``--force``, since
    the unforced path returns ``legacy_string_entry`` and writes nothing) IS a
    readable firing: the rejection payload reports that very string back to the
    caller as ``existing_outcome``. The forced migration therefore folds it in as
    the first superseded firing rather than dropping it — without that, a
    migrated record would be indistinguishable from a genuine first firing. A
    folded ``loop_back`` string carries ``fix`` as its cause (a legacy cause is
    read that way everywhere else); every other outcome stays cause-free.
    """
    if isinstance(existing, str):
        superseded_string: dict[str, Any] = {'outcome': existing}
        # A bare string carries no cause, but a legacy `loop_back` still HAS one —
        # read it as `fix`, the same normalization the dict path and the
        # idempotence comparison apply. Other outcomes have no cause at all, so the
        # key stays absent for them rather than claiming one.
        if existing == 'loop_back':
            superseded_string['loop_back_cause'] = FIX_CAUSE
        new_entry['prior_firings'] = [superseded_string]
        new_entry['firing_count'] = 2
        return
    if not isinstance(existing, dict):
        return
    superseded: dict[str, Any] = {'outcome': existing.get('outcome')}
    prior_target = existing.get('loop_back_target')
    if prior_target is not None:
        superseded['loop_back_target'] = prior_target
        # The cause is part of WHAT that firing was, so it rides the trail with the
        # target. A record written before the field existed carries none; read that
        # absence as `fix`, the same normalization the idempotence comparison applies,
        # or the trail would say a legacy firing had no cause at all.
        prior_cause = existing.get('loop_back_cause')
        superseded['loop_back_cause'] = prior_cause if prior_cause is not None else FIX_CAUSE
    trail = [*(existing.get('prior_firings') or []), superseded]
    new_entry['prior_firings'] = trail
    new_entry['firing_count'] = len(trail) + 1
