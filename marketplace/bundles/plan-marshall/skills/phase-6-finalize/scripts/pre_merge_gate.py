#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Pre-merge findings gate that owns the merge dispatch for ``default:branch-cleanup``.

This gate evaluates the blocking-findings invariant itself before it issues the merge
verb, and it is the only merge-shaped dispatch ``branch-cleanup`` issues: it evaluates
the invariant for phase ``6-finalize`` and issues the routed merge verb only when that
evaluation proved the store clean. A step body that skipped or misread an instruction
therefore cannot reach the merge through this step, and the later archive refusal
cannot strand a plan whose change is already on the base branch.

* **One verdict vocabulary.** The verdict comes from
  ``_handshake_commands.cmd_findings_check`` called in-process — the very handler
  behind ``phase_handshake findings-check`` — so this gate and that verb cannot
  disagree about what a pending actionable finding is, nor about the fail-closed
  ``query_failed`` reading of an unevaluable count. Like that verb, the gate
  writes no handshake row.
* **The CI merge verbs stay plan-agnostic.** ``ci pr safe-merge`` and
  ``ci pr merge-queue`` carry no plan state; ``--plan-id`` is consumed here, for
  the findings check alone, and is never forwarded to the CI router.

Return shape (CLI emits TOON; programmatic callers consume the dict directly):

* the gate refused — ``status: error`` carrying the findings verdict verbatim
  (``error: blocking_findings_present`` with ``blocking_count`` /
  ``blocking_types`` / ``per_type``, ``error: query_failed``, or any other
  refusal the verdict source returns) plus ``dispatched: false``. The merge
  runner was never invoked. The mutex proof's own refusal —
  ``error: merge_lock_not_held`` with the ``holder`` it read and the ``remedy`` —
  travels the same shape;
* the gate passed — the routed verb's payload verbatim plus
  ``findings_gate: clean`` and ``dispatched: true``. Branch on the verb's own
  ``status`` from here, exactly as on a direct verb call.

A malformed invocation (an unknown ``--route``, a ``safe-merge`` route without
``--strategy``, or a safe-merge-only flag on the ``merge-queue`` route) is refused
before the findings check runs, also with ``dispatched: false``. Every such
refusal carries ``refusal_category: invocation`` (:data:`REFUSAL_CATEGORY_FIELD` /
:data:`INVOCATION_REFUSAL`), whatever its ``error`` code, so a caller tells an
invocation refusal (the findings store was never read) from a store-verdict
refusal by that one field instead of by enumerating error codes. A store-verdict
refusal and a dispatched payload never carry the field.

**The same dispatch also proves REQUIRED-BOT PARTICIPATION.** A clean findings
store says nothing about whether a required reviewer ever saw the merge
candidate: a bot that never reviewed files no comment, so a pending-finding count
is structurally blind to it. The barrier in ``branch-cleanup.md`` asks the
:mod:`review_completeness` predicate that question, but the barrier is a step body
a run can skip. ``merge`` therefore asks it too, with the roster read from the
execution manifest's ``plan-marshall:automatic-review`` step params —
:func:`_check_participation` runs the provider producer and then the very
predicate the barrier runs, over the very roster it runs it with. A gap is refused
as :data:`MERGE_PARTICIPATION_UNPROVEN` unless a HEAD-bound authorization over
:data:`REVIEW_BARRIER_GAP_CLASS` covers it, in which case the merge proceeds and
the payload names the kind that was relied on, so the step record can say so.
**A state nobody could READ is never authorizable** — the refusal carries an
``authorizable`` discriminator, and only a KNOWN gap with named bots reaches the
grant lookup. An EMPTY roster is never read as a pass either: the verdict states
whether the roster was READ, and a roster nobody could read is a refusal rather
than a vacuous quorum.

**The same dispatch also proves THIS PLAN HOLDS THE MERGE MUTEX.** A clean store,
a gated head and a proven roster say nothing about whether the caller owns the
cross-plan serializer: the merge may only be issued by the plan holding
``merge_lock``. The gate reads the holder through that module's own read-only
holder query (:func:`_merge_lock_holder_read`) and refuses with
:data:`MERGE_LOCK_NOT_HELD` — naming the holder it read, the plan id it asked
about and the remedy — unless the recorded holder is this plan. A lock held by
another plan, an absent lock and an unreadable lock are three distinct refusals,
and the last two fail closed.

**The same dispatch also proves the FINALIZE STEP SEQUENCE below this step.**
``branch-cleanup`` is the merge gate, and nothing before this sweep asked whether
the steps the manifest orders BELOW it ever ran: the per-dispatch post-guard sees
only what this session dispatched, and the end-of-phase ``phase_steps_complete``
handshake fires at the phase transition — after the merge and the worktree
removal. ``merge`` enumerates ``phase_6.steps`` once, takes the entries before
``branch-cleanup``, and asks the existing ``assert-step-recorded
--require-terminal`` assertion about each (:func:`_step_sequence_refusal`). It runs
immediately after the mutex proof and before the store query, because it is a
local read whose remedy is local. Any step without a terminal record refuses with
:data:`MERGE_EARLIER_STEP_UNRECORDED`, listing the steps; a ``failed`` record
refuses too, because a red gate is not a completion. A step the manifest never
selected is absent from that array and so cannot block.

**The same dispatch also proves the PULL REQUEST IS AT THE CHECKED HEAD.** Every
check above reads the local head, and the provider merges the head of the pull
request. The participation read hands that head back
(``merge_candidate_sha``), and :func:`_pr_head_refusal` refuses with
:data:`MERGE_PR_HEAD_MISMATCH` when it is not the local head or when either
cannot be read — on both routes, before the participation refusal, and with no
authorization consulted.

Two further subcommands keep the merge path's WORDING in this script rather than
in an agent's hands:

* ``record-merge`` writes the ``branch-cleanup`` step record. A merge that
  proceeded past a reported gap renders :data:`GAP_RECORDED_TEMPLATE`; a clean
  merge renders the clause composition of :data:`CLEAN_MERGE_TEMPLATE`. Both are
  bounded by :data:`MERGE_DISPLAY_DETAIL_MAX_CHARS`.
* ``consequence-text`` renders the pre-enqueue option sentence from the
  ``final_merge_without_asking`` knob's value, so every merge-path question says
  truthfully whether a second question follows.

Exit code is ``0`` on every outcome above; the verdict travels in the TOON.

The script is registered through ``generate_executor.py`` and consumed via the
executor proxy::

    python3 .plan/execute-script.py plan-marshall:phase-6-finalize:pre_merge_gate \\
      merge --plan-id {plan_id} --pr-number {pr_number} --route {route} \\
      --project-dir {worktree_path} [--conflict-merge-route {safe-merge|merge-queue|stop}] \\
      [--strategy S] [--delete-branch] [--admin-merge-on-stuck-state]

The findings check and the merge runner are injectable seams so the go/no-go
logic is testable without a findings store, an executor, or a CI provider.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from _handshake_commands import cmd_findings_check
from conflict_gate import MERGE_ROUTE_MERGE_QUEUE, MERGE_ROUTE_SAFE_MERGE, MERGE_ROUTE_STOP
from file_ops import get_executor_path
from toon_parser import parse_toon, serialize_toon

#: The phase whose blocking-findings invariant gates the merge.
FINDINGS_PHASE = '6-finalize'

#: The closed set of merge verbs this gate may dispatch, as ``--route`` values.
#: ``ci pr merge`` and ``ci pr auto-merge`` are deliberately absent: they are not
#: reachable from ``branch-cleanup`` under any condition.
ROUTES: tuple[str, ...] = (MERGE_ROUTE_SAFE_MERGE, MERGE_ROUTE_MERGE_QUEUE)

#: The ``--strategy`` values ``ci pr safe-merge`` accepts.
STRATEGIES: tuple[str, ...] = ('squash', 'merge', 'rebase')

#: The payload field that marks a refusal by its category rather than its code.
REFUSAL_CATEGORY_FIELD = 'refusal_category'

#: The :data:`REFUSAL_CATEGORY_FIELD` value every invocation refusal carries — the
#: invocation was malformed and was refused before the findings store was read.
INVOCATION_REFUSAL = 'invocation'

_CI_NOTATION = 'plan-marshall:tools-integration-ci:ci'
_MANAGE_STATUS_NOTATION = 'plan-marshall:manage-status:manage-status'
_MANIFEST_NOTATION = 'plan-marshall:manage-execution-manifest:manage-execution-manifest'
_COMPLETENESS_NOTATION = 'plan-marshall:automatic-review:review_completeness'
_VERDICT_CURRENCY_NOTATION = 'plan-marshall:phase-6-finalize:verdict_currency'

#: The phase whose step records carry gate heads.
HEAD_BINDING_PHASE = '6-finalize'

#: Refusal code for a merge candidate a head-dependent gate record never saw.
MERGE_HEAD_NOT_GATED = 'merge_candidate_not_gated'

#: Refusal code for a pull request whose head is not the local head every other
#: check of the dispatch read, or whose head (or the local one) cannot be read.
#: The payload's ``reason`` names which of those it is.
MERGE_PR_HEAD_MISMATCH = 'merge_pr_head_mismatch'

#: Refusal code for a merge candidate whose REQUIRED-bot participation is not
#: proven. One code for every participation refusal — an unproven bot, a roster
#: nobody could read, an empty roster, a producer that answered nothing — because
#: the payload's ``reason`` names which one it was and its ``authorizable``
#: discriminator decides the disposition: a KNOWN gap with named bots is what a
#: HEAD-bound authorization can cover, while a state nobody could READ is not
#: authorizable at all.
MERGE_PARTICIPATION_UNPROVEN = 'merge_participation_unproven'

#: Refusal code for a merge this plan cannot prove it may issue: the cross-plan
#: merge mutex is held by ANOTHER plan, is absent, or cannot be read. One code for
#: all three because the disposition is the same — acquire, then merge only on
#: ``admission: admitted`` — and the payload's ``holder`` field names which of them
#: it was (``{plan_id}`` / ``none`` / ``unreadable``).
MERGE_LOCK_NOT_HELD = 'merge_lock_not_held'

#: Refusal code for a merge whose FINALIZE STEP SEQUENCE is incomplete: a manifest
#: step ordered before ``branch-cleanup`` carries no terminal step record, so the
#: step the plan's own manifest lists never ran (or ran red). Distinct from
#: :data:`MERGE_HEAD_NOT_GATED`, which asks whether the gates that DID run saw this
#: tree — this one asks whether they ran at all. The payload's ``steps`` field names
#: each offending step and why, and ``reason`` names the read fault when the
#: sequence could not be enumerated at all.
MERGE_EARLIER_STEP_UNRECORDED = 'merge_earlier_step_unrecorded'

#: The ``6-finalize`` step outcomes that ADMIT the merge — the spec's own
#: non-blocking set (``done`` / ``skipped`` / ``loop_back``, each carrying a
#: recorded reason). ``failed`` is deliberately ABSENT: a red gate is not a
#: completion, so it refuses the merge the same way a missing record does.
#:
#: ⚠ This is NOT a claim that the dispatcher treats all three as settled. It does
#: not: a ``loop_back`` record is RE-FIRED by the resumable re-entry check (it is
#: the one outcome that explicitly means "unfinished"). Admitting it here is the
#: spec's decision, and it leaves one residual hole in the defect class this gate
#: closes: a plan may merge while an earlier step sits in ``loop_back`` awaiting its
#: re-fire. The alternative — refusing every ``loop_back`` — would deadlock any
#: plan whose earlier step handed control back and was then superseded, so the
#: admission is the deliberate trade, not an oversight.
_ADMITTING_STEP_OUTCOMES: frozenset[str] = frozenset({'done', 'skipped', 'loop_back'})

#: The gap class the pre-merge review barrier reports, and the only class that
#: covers a participation gap. A recorded authorization over it admits the merge
#: and is thereafter named in the step record.
REVIEW_BARRIER_GAP_CLASS = 'review-barrier-gap'

#: The step whose param object carries the configured review-bot roster.
ROSTER_STEP_ID = 'plan-marshall:automatic-review'

#: The finalize step whose terminal record carries the merge wording.
MERGE_STEP_ID = 'branch-cleanup'

#: The declared ceiling on a ``--display-detail`` (``branch-cleanup.md``
#: § "Length discipline"). Both renderings below are checked against it here, so
#: an over-long rendering is refused at the write site rather than shipped.
MERGE_DISPLAY_DETAIL_MAX_CHARS = 80

#: The wording a merge that proceeded past a reported gap renders, as specified by
#: ``branch-cleanup.md`` Branch E. ``{kind}`` is the authorization kind actually
#: relied on.
GAP_RECORDED_TEMPLATE = 'merged under {kind}, gap recorded'

#: The wording a clean merge renders, as specified by ``branch-cleanup.md``
#: Branch A: a rebase clause, a merge clause, and the cleanup outcome.
CLEAN_MERGE_TEMPLATE = '{rebase_clause}, {merge_clause}, cleanup complete'

#: ``action`` -> rebase clause. ``None`` is the merge-queue path, which never
#: rebases, so its absence is the honest clause rather than a missing value.
REBASE_CLAUSES: dict[str | None, str] = {
    'rebased': 'rebased onto base',
    'noop': 'already current with base',
    None: 'rebase deferred to queue',
}

#: ``merge_mechanism`` -> merge clause. The queue clause deliberately does not say
#: "merged": the platform merged and this step corroborated the landing.
MERGE_CLAUSES: dict[str, str] = {
    'pr_safe_merge': 'merged directly',
    'merge_queue': 'queue-merged, corroborated',
}

#: The pre-enqueue sentence for ``final_merge_without_asking == true``: no further
#: question is asked about this answer. It deliberately does NOT claim the merge happens
#: the instant the option is chosen — other gates may still act on the tree (the review
#: barrier above all), so "no second question" is the fact this sentence owns.
MERGE_CONSEQUENCE_WITHOUT_ASKING = 'No second question follows: the merge is not confirmed again before it proceeds.'

#: The pre-enqueue sentence for ``final_merge_without_asking == false``: the
#: Pre-Merge Confirmation Gate asks again before anything merges.
MERGE_CONSEQUENCE_WITH_ASKING = 'A confirmation question follows: the PR is merged only after you confirm it.'

FindingsCheck = Callable[[str], dict[str, Any]]
MergeRunner = Callable[[list[str]], dict[str, Any]]


class StatusRead(NamedTuple):
    """A plan-status read: the payload, plus why it could not be read when it could not.

    ``payload`` is ``None`` for an unreadable or absent document. ``reason`` names
    the fault that produced that answer — an unimportable resolver, a raising read,
    or a document that is not a mapping — so a gate that admits on the unknown says
    WHICH unknown it admitted on rather than reporting an empty admission. A reader
    that has no fault to name (a test seam, the ordinary unreadable-plan case)
    leaves it ``None``.
    """

    payload: dict[str, Any] | None
    reason: str | None


StatusReader = Callable[[str], 'StatusRead | dict[str, Any] | None']
HeadReader = Callable[[str], str | None]
ParticipationCheck = Callable[[str, int, str], dict[str, Any]]
AuthorizationCheck = Callable[[str, str, list[str]], dict[str, Any]]
MarkDoneRunner = Callable[[list[str]], dict[str, Any]]
HeadDependenceReader = Callable[[str], tuple[bool, str | None]]
ClassifierRunner = Callable[[str, str, str], dict[str, Any]]
ManifestReader = Callable[[str], dict[str, Any]]
StepRecordCheck = Callable[[str], dict[str, Any]]
StepSequenceCheck = Callable[[str], 'dict[str, Any] | None']


# ---------------------------------------------------------------------------
# Seams (overridable in tests)
# ---------------------------------------------------------------------------


def _check_findings(plan_id: str) -> dict[str, Any]:
    """Evaluate the blocking-findings invariant for :data:`FINDINGS_PHASE`.

    Calls the ``phase_handshake findings-check`` handler in-process, so the
    verdict vocabulary is that verb's own.
    """
    return cmd_findings_check(argparse.Namespace(plan_id=plan_id, phase=FINDINGS_PHASE))


def _read_plan_status(plan_id: str) -> StatusRead:
    """Return the plan's status payload, plus the fault when it cannot be read.

    Reads through manage-status' own resolver — ``_status_core.resolve_plan_status``,
    the function behind ``manage-status read`` — and NOT through that verb's TOON
    rendering. TOON splits a line at its FIRST colon, so a namespaced step key
    (``project:finalize-step-plugin-doctor:``) arrives as ``{'project':
    'finalize-step-plugin-doctor: …'}``: the scalar is skipped and the record is
    never judged, and a declared head-dependent step is missed at merge. The
    resolver hands back the JSON document with every key intact, and the
    plan-context resolution (including the sibling-worktree read) is still that
    skill's own.

    A read that cannot run at all — an unimportable resolver, a raise, or a
    resolution that is not a mapping — answers ``payload: None`` WITH the fault
    named, so the merge evidence records which unknown it admitted on rather than
    reporting an empty admission.
    """
    try:
        from _status_core import resolve_plan_status
    except Exception as exc:  # an unimportable resolver is the declared unknown
        return StatusRead(None, f'the plan-status resolver is not importable ({exc})')
    try:
        resolution = resolve_plan_status(plan_id, any_checkout=True)
    except Exception as exc:  # any read/resolution failure is the declared unknown
        return StatusRead(None, f'the plan-status read raised ({exc})')
    status = resolution.status
    if not isinstance(status, dict):
        return StatusRead(None, 'the plan-status read returned no document')
    return StatusRead(status, None)


def _status_read(reader: StatusReader, plan_id: str) -> StatusRead:
    """Normalize a status-read seam's answer to a :class:`StatusRead`.

    The seam accepts the tuple for a caller that must report a fault, and a bare
    payload or ``None`` for every existing caller. A bare ``None`` carries no
    fault: it is the seam's own "nothing to say" answer, never a masked read error.
    """
    read = reader(plan_id)
    if isinstance(read, StatusRead):
        return read
    return StatusRead(read if isinstance(read, dict) else None, None)


def _resolve_local_head(project_dir: str) -> str | None:
    """Return the local HEAD of ``project_dir``, or ``None`` when git cannot answer.

    The local HEAD IS the merge candidate on the immediate-merge route; the queue
    route merges the platform's merge commit, whose content is this tree. An
    unreadable HEAD is answered ``None`` and never as a mismatch.
    """
    try:
        completed = subprocess.run(
            ['git', '-C', project_dir, 'rev-parse', 'HEAD'],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    out = (completed.stdout or '').strip()
    return out.splitlines()[0].strip() if completed.returncode == 0 and out else None


def _is_full_sha(value: Any) -> bool:
    """Return True only for a full lowercase hex commit id (40 or 64 chars).

    The predicate is ``_cmd_loop_back._FULL_SHA_RE`` — the very regex
    ``loop-back close`` uses to accept a waiver head — so the writer's notion of a
    well-formed waiver and the reader's cannot drift apart.

    An abbreviated SHA is not a tree identity a reader can compare, so a shorter
    value is malformed here, not a lenient match.
    """
    if not isinstance(value, str):
        return False
    try:
        from _cmd_loop_back import _FULL_SHA_RE
    except Exception:  # a broken import makes the waiver VOID, never a crash
        return False

    return _FULL_SHA_RE.match(value) is not None


def _valid_waiver_head(record: dict[str, Any]) -> str | None:
    """Return the full SHA a well-formed ``refire_waiver`` names, or ``None``.

    ``None`` is VOID, never "no waiver needed": an absent key, a value that is not
    a dict, a missing/non-string ``head`` and an abbreviated SHA are all void, and
    the caller then judges the record exactly as if no waiver existed.
    """
    waiver = _refire_waiver(record)
    if waiver is None:
        return None
    head = waiver.get('head')
    return head if _is_full_sha(head) else None


def _refire_waiver(record: dict[str, Any]) -> dict[str, Any] | None:
    """Return ``record``'s re-fire waiver, reading the key from its owner.

    The key literal belongs to :mod:`_cmd_mark_step` (the module that defines it and
    the sibling ``write_refire_waiver``); importing it there rather than spelling it
    again is what keeps the writer and this reader naming one key. A broken import
    makes the waiver VOID, which is the fail-closed answer.
    """
    try:
        from _cmd_mark_step import REFIRE_WAIVER_KEY
    except Exception:
        return None

    waiver = record.get(REFIRE_WAIVER_KEY)
    return waiver if isinstance(waiver, dict) else None


#: The fallback reason for a stale record whose step the discovery does not return.
#: Distinct from an underivable declaration and from "declares no head-dependence":
#: the first two take the fail-closed field-presence fallback, the third is listed
#: as never consulted.
POPULATION_ABSENT_REASON = 'step not found in the discovered population'


def _head_dependence(step: str) -> tuple[bool, str | None]:
    """Read a step's declared ``head_dependent`` fact through manage-status' path.

    Deliberately delegates to ``_cmd_mark_step``'s discovery rather than parsing
    ``standards/``/``workflow/`` frontmatter here: the declaration is one fact with
    one reader, and a second parser would eventually disagree with the one
    ``mark-step-done`` enforces.

    Returns ``(is_head_dependent, unresolved_reason)``, where a non-``None`` reason
    is the gate's fail-closed field-presence fallback. ``mark-step-done`` resolves a
    step that is absent from the finalize-step population to "not head-dependent"
    — correct for a phase-5 step, which legitimately matches no finalize-step
    implementor — so this reader asks the same discovery the distinguishing
    question: an absent step yields :data:`POPULATION_ABSENT_REASON`, and an
    unreadable declared document yields the read fault. Neither is "undeclared".

    The step key is canonicalized first. The discovery compares
    ``canonicalize_step_key(discovered_name)`` against its argument, and a legacy
    ``default:``-prefixed record key would otherwise resolve to "not found" — which
    would file the record as never-consulted instead of judging it.
    """
    return _head_dependence_probe()(step)


def _finalize_step_population() -> tuple[list[dict[str, Any]] | None, str | None]:
    """Discover the finalize-step implementor population once, through its owner.

    The scan lives in ``_cmd_mark_step`` beside the derivation it feeds, so the gate
    and ``mark-step-done`` cannot disagree about the population. This name is the
    gate's own seam onto it: the population is read once per merge (see
    :func:`_head_dependence_probe`) rather than once per stale record, so a caller
    that needs to observe that count has one place to look.
    """
    import _cmd_mark_step

    return _cmd_mark_step._finalize_step_population()


def _head_dependence_probe() -> HeadDependenceReader:
    """Build the default declaration reader, discovering the population ONCE.

    The population scan walks every bundle, plugin-cache root and project-local
    skill root, and the merge gate runs while the cross-plan merge mutex is held.
    Deriving it per stale record would multiply that cost by the record count, so
    the scan runs here and the returned closure answers every step from it.

    A failure to discover at all — an unimportable module, a raising scan, an empty
    population — becomes a constant answer carrying that reason, so every stale
    record takes the fail-closed fallback and the payload names one cause rather
    than repeating a per-step derivation that never ran.
    """
    try:
        import _cmd_mark_step
        from _step_key_canonical import canonicalize_step_key

        records, population_reason = _finalize_step_population()
    except Exception as exc:  # any derivation fault is the declared fallback, never a crash
        raised = f'the head-dependence derivation raised ({exc})'
        return lambda _step: (False, raised)

    if records is None:
        failure = population_reason or 'the finalize-step population could not be discovered'
        return lambda _step: (False, failure)

    def _read(step: str) -> tuple[bool, str | None]:
        try:
            found, declared, derivation_reason = _cmd_mark_step._derive_head_dependence_from(
                canonicalize_step_key(step), records
            )
        except Exception as exc:  # any derivation fault is the declared fallback, never a crash
            return False, f'the head-dependence derivation raised ({exc})'
        if derivation_reason is not None:
            return False, derivation_reason
        if not found:
            return False, POPULATION_ABSENT_REASON
        return declared, None

    return _read


def _classify_verdict_currency(step: str, project_dir: str, recorded_sha: str, head: str) -> dict[str, Any]:
    """Ask ``verdict_currency classify`` whether a stale record still stands.

    The candidate HEAD is passed as ``--live-head`` because the gate already
    resolved it once: a second resolution inside the verb could read a tree the
    gate is not merging.
    """
    return _run_verb(
        _VERDICT_CURRENCY_NOTATION,
        [
            'classify',
            '--step',
            step,
            '--worktree-path',
            project_dir,
            '--head-at-completion',
            recorded_sha,
            '--live-head',
            head,
        ],
        silent_error='verdict_currency_unreadable',
        unparseable_error='verdict_currency_unreadable',
    )


def _waiver_remedy(plan_id: str, steps: list[str], head: str) -> str:
    """Name the calls that record the operator's waiver for ``steps`` at ``head``.

    Three calls, in order: record the question with its one option, record the
    operator's selection, stamp the waiver. The option's text and the step whose
    halt carries it come from the verb that checks the answer, so the two cannot
    disagree about what the operator was asked.

    Empty when ``steps`` is: only a completed step can be waived, and naming any
    other would refuse the whole call. Empty too when that verb cannot be
    imported, which leaves the re-run as the remedy. ``{rationale}`` is the one
    value left open, because the reason is the operator's to give. Every quoted
    value sits in single quotes: the TOON this message travels in escapes a
    double quote, and the printed calls must run as printed.
    """
    if not steps:
        return ''
    try:
        from _cmd_loop_back import WAIVER_QUESTION_STEP, waive_refire_option
    except Exception:  # a verb that cannot be imported cannot record a waiver either
        return ''
    option = waive_refire_option(steps, head)
    named = ' '.join(f'--step {step}' for step in steps)
    call = f'python3 .plan/execute-script.py {_MANAGE_STATUS_NOTATION}'
    halt = f'--plan-id {plan_id} --phase {HEAD_BINDING_PHASE} --step {WAIVER_QUESTION_STEP}'
    return (
        ' Or the operator decides that the completed steps need not run again. Record the question with '
        f"`{call} halt record {halt} --outcome halted --reason '{MERGE_HEAD_NOT_GATED}' --escalate-ask "
        f"--option '{option}'`, then ask the operator, offering that option. Only when the operator selects it, "
        f"record the answer with `{call} halt answer {halt} --selected '{option}'` and the waiver with "
        f"`{call} loop-back waive-refire --plan-id {plan_id} {named} --head {head} --rationale '{{rationale}}'`, "
        'which holds at that head alone, then re-run this merge.'
    )


def _head_binding_refusal(
    plan_id: str,
    project_dir: str,
    *,
    status_reader: StatusReader | None = None,
    head_reader: HeadReader | None = None,
    head_dependence_reader: HeadDependenceReader | None = None,
    classifier: ClassifierRunner | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Refuse a merge candidate that any head-dependent gate record did not see.

    MEMBERSHIP IS THE DECLARED FACT, exactly as in the dispatcher's re-entry
    table: a step is head-dependent when its own authoritative doc declares
    ``head_dependent: true``. The declaration is read through
    ``mark-step-done``'s discovery path, so the gate and the dispatcher cannot
    disagree about which steps are head-dependent. A step that declares none but
    carries a SHA on its record is never refused — the dispatcher never re-fires
    it, so "re-run those steps" could never clear it — and its stamp is listed in
    ``unconsulted_stamps`` instead. Where the declaration cannot be derived the
    gate falls back to field presence (fail-closed) and names the fallback in
    ``head_dependence_fallback``; an underivable declaration never widens what is
    admitted.

    A stale declared record is admitted in exactly the two ways the dispatcher
    SKIPs it: a ``refire_waiver`` whose ``head`` is the candidate's own (full-SHA
    equality, the dispatcher's waiver row) and, with no waiver for this HEAD, a
    ``verdict_currency classify`` answer of ``preserved``. Every other stale
    declared record is refused, so the offending set is the steps the dispatcher
    would re-fire, LESS the two it re-fires on a different condition:

    * a declared record with ``outcome == done`` and no ``head_at_completion`` —
      the dispatcher re-fires it (nothing anchors the verdict), while the gate has
      no SHA to compare and so records nothing at all;
    * a declared record with a ``failed`` or ``loop_back`` outcome whose
      ``head_at_completion`` equals the candidate — the dispatcher retries those
      regardless of HEAD, while the gate sees a consulted head and admits it.

    Both are cases where the gate is the weaker of the two, and naming them keeps
    the remedy text honest: "re-run those steps" clears the refusal, but it is not
    the set the dispatcher would re-run.

    Three unknown answers pass rather than refuse, and none is a claim that the
    binding is sound: an unreadable plan status (its fault is named in
    ``status_read_fault``), an unreadable local HEAD, and a record set that carries
    no head at all.

    Returns ``(refusal, evidence)``. ``refusal`` is ``None`` when the candidate is
    admitted; ``evidence`` always carries ``waived_steps``,
    ``unconsulted_stamps`` and ``head_dependence_fallback`` so the dispatched
    payload can name what passed on a waiver, what was never consulted, and which
    declarations could not be derived.
    """
    head = (head_reader or _resolve_local_head)(project_dir)
    status_read = _status_read(status_reader or _read_plan_status, plan_id)
    status = status_read.payload
    waived: list[dict[str, str]] = []
    unconsulted: list[dict[str, str]] = []
    fallbacks: list[dict[str, str]] = []
    evidence: dict[str, Any] = {
        'waived_steps': waived,
        'unconsulted_stamps': unconsulted,
        'head_dependence_fallback': fallbacks,
    }
    if status_read.reason is not None:
        # The gate admits on an unknown here; naming the fault is what keeps that
        # admission legible as one rather than reporting an empty success.
        evidence['status_read_fault'] = status_read.reason
    if not head or not isinstance(status, dict):
        return None, evidence
    metadata = status.get('metadata')
    steps = metadata.get('phase_steps') if isinstance(metadata, dict) else None
    phase_steps = steps.get(HEAD_BINDING_PHASE) if isinstance(steps, dict) else None
    if not isinstance(phase_steps, dict):
        return None, evidence
    # Built LAZILY: the population scan walks every bundle and skill root, and a
    # merge whose records all sit at the candidate needs no declaration at all.
    # Paying the scan up front made every ordinary merge pay for a check that
    # never ran.
    derive = head_dependence_reader
    classify = classifier or (
        lambda step, directory, recorded: _classify_verdict_currency(step, directory, recorded, head)
    )
    offending: list[dict[str, str]] = []
    waivable: list[str] = []
    for step_id in sorted(phase_steps):
        record = phase_steps[step_id]
        if not isinstance(record, dict):
            continue
        recorded = record.get('head_at_completion')
        if not recorded:
            continue
        recorded_sha = str(recorded).strip()
        if recorded_sha == head:
            # Cleared against the candidate: it was consulted and needs no
            # declaration, waiver or classifier.
            continue
        if derive is None:
            derive = _head_dependence_probe()
        declared, derivation_reason = derive(step_id)
        if derivation_reason is not None:
            fallbacks.append({'step': step_id, 'reason': derivation_reason})
            declared = True
        if not declared:
            unconsulted.append({'step': step_id, 'recorded_head': recorded_sha})
            continue
        if record.get('outcome') == 'done':
            waiver_head = _valid_waiver_head(record)
            if waiver_head == head:
                waiver = _refire_waiver(record) or {}
                waived.append(
                    {
                        'step': step_id,
                        'waiver_head': waiver_head,
                        'basis': str(waiver.get('basis') or ''),
                    }
                )
                continue
            verdict = classify(step_id, project_dir, recorded_sha)
            if verdict.get('status') == 'success' and verdict.get('verdict') == 'preserved':
                continue
            waivable.append(step_id)
        offending.append({'step': step_id, 'recorded_head': recorded_sha, 'head': head})
    if not offending:
        return None, evidence
    # A waiver is offered only when it lets the merge through: it covers completed
    # steps alone, so beside one step that can only be re-run it would be recorded
    # and the merge refused again. That step is named instead.
    needing_run = [item['step'] for item in offending if item['step'] not in waivable]
    if needing_run:
        remedy = (
            f' These steps need a run and cannot be waived: {", ".join(needing_run)}; no waiver is '
            'offered, because waiving the others would not let this merge through.'
        )
    else:
        remedy = _waiver_remedy(plan_id, waivable, head)
    payload: dict[str, Any] = {
        'status': 'error',
        'error': MERGE_HEAD_NOT_GATED,
        'plan_id': plan_id,
        'phase': HEAD_BINDING_PHASE,
        'head': head,
        'steps': offending,
        'steps_needing_run': needing_run,
        'dispatched': False,
        'message': (
            'The merge candidate is not the HEAD the head-dependent gates validated '
            f'({", ".join(item["step"] for item in offending)}). Re-run those steps on '
            f'the current tree.{remedy} A merge authorization does '
            'NOT cover this gap: it authorizes a review or CI gap, never a tree the gates '
            'never examined.'
        ),
    }
    if unconsulted:
        payload['unconsulted_stamps'] = unconsulted
    if fallbacks:
        payload['head_dependence_fallback'] = fallbacks
    return payload, evidence


#: The bound on every NON-merge verb this module runs. Generous for a provider fetch and
#: a store query, and deliberately finite: the participation chain runs while the
#: cross-plan merge mutex is held, so a network read that never returns would pin the
#: critical section indefinitely. The merge verb itself stays UNBOUNDED — it bounds its
#: own readiness poll (``--poll-timeout``) and a local timeout there would cut a
#: legitimate wait short.
_VERB_TIMEOUT_SECONDS = 300


def _run_verb(
    notation: str,
    argv: list[str],
    *,
    silent_error: str,
    unparseable_error: str,
    timeout: float | None = _VERB_TIMEOUT_SECONDS,
    require_zero_exit: bool = False,
) -> dict[str, Any]:
    """Run one executor-mapped verb and return its parsed TOON.

    The single executor seam every cross-skill call in this module goes through, so
    the findings store, the roster, the provider producer, the participation
    predicate, the authorization check and the step-record write all reach their
    verb by the same route — never by a direct script path.

    Three failures are reported as error payloads under the caller's own code rather
    than as a verdict from the verb: output that was not produced, output that is not
    TOON, and a call that could not run at all (an unresolvable executor, a failed
    spawn, or a timeout). A silent provider is not a passing provider, and a traceback
    reaching the caller instead of a payload would leave it with no ``dispatched``
    field to branch on.

    ``require_zero_exit`` adds a FOURTH, opt-in failure: a non-zero exit whose stdout
    happens to parse. Only the ROSTER read sets it, because a roster is the one input
    whose misread changes a required-reviewer quorum; the other verbs keep their
    existing contract, where a payload-bearing non-zero exit is the caller's to
    interpret.
    """
    try:
        executor = get_executor_path()
        completed = subprocess.run(
            [sys.executable, str(executor), notation, *argv],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return {
            'status': 'error',
            'error': silent_error,
            'message': f'{notation} could not run: {exc}',
        }
    stdout = completed.stdout or ''
    if require_zero_exit and completed.returncode != 0:
        return {
            'status': 'error',
            'error': silent_error,
            'message': (
                f'{notation} {" ".join(argv)} exited with code {completed.returncode}: '
                f'{completed.stderr.strip() or "no stderr"}'
            ),
        }
    if not stdout.strip():
        return {
            'status': 'error',
            'error': silent_error,
            'message': (
                f'{notation} {" ".join(argv)} produced no output (exit_code={completed.returncode}): '
                f'{completed.stderr.strip() or "no stderr"}'
            ),
        }
    try:
        return parse_toon(stdout)
    except Exception as exc:  # pragma: no cover — defensive only
        return {
            'status': 'error',
            'error': unparseable_error,
            'message': f'{notation} {" ".join(argv)} output not parseable as TOON: {exc}',
        }


def _run_ci(ci_args: list[str]) -> dict[str, Any]:
    """Run ``ci`` with ``ci_args`` through the executor and return its parsed TOON.

    UNBOUNDED on purpose: ``pr safe-merge`` bounds its own readiness poll
    (``--poll-timeout``), and ``pr merge-queue`` returns once the enqueue is issued, so a
    local timeout here could cut a legitimate wait short. A verb that produced no output
    is reported as an error payload rather than as a merge outcome.
    """
    return _run_verb(
        _CI_NOTATION,
        ci_args,
        silent_error='merge_verb_no_output',
        unparseable_error='merge_verb_unparseable',
        timeout=None,
    )


# ---------------------------------------------------------------------------
# The finalize-step sequence below branch-cleanup
# ---------------------------------------------------------------------------

#: The bound on ONE local verb the step-sequence sweep runs (the manifest read and
#: one ``assert-step-recorded`` per preceding step). Deliberately far below
#: :data:`_VERB_TIMEOUT_SECONDS`: these are local store reads, not provider calls.
_STEP_SEQUENCE_VERB_TIMEOUT_SECONDS = 60

#: The ONE total budget the whole sweep may spend reading, whatever the roster
#: length. The per-verb bound alone is a multiplier: the sweep issues one verb per
#: preceding step while the cross-plan merge mutex is held, so a wedged executor
#: pinned the critical section for 60 s times the step count (780 s for a full
#: 13-step roster). This budget is the ceiling on that whole walk — each verb
#: receives the LESSER of :data:`_STEP_SEQUENCE_VERB_TIMEOUT_SECONDS` and the
#: budget still remaining, and a spent budget ends the sweep instead of extending
#: the hold. It is independent of the roster, so the roster length can no longer
#: multiply the critical section.
_STEP_SEQUENCE_TOTAL_BUDGET_SECONDS = 180


def _read_manifest(plan_id: str, *, timeout: float | None = _STEP_SEQUENCE_VERB_TIMEOUT_SECONDS) -> dict[str, Any]:
    """Read the plan's execution manifest through the executor-mapped verb.

    ``manage-execution-manifest read`` is the manifest's own reader — the same
    document ``compose`` writes and the dispatcher iterates — so the sweep cannot
    disagree with the pipeline about which steps the plan runs, or in what order.

    ``timeout`` is the budget the sweep has left, already capped at the per-verb
    bound: the caller passes the lesser of the two so this read cannot outlive the
    sweep's total budget.
    """
    return _run_verb(
        _MANIFEST_NOTATION,
        ['read', '--plan-id', plan_id],
        silent_error='manifest_unreadable',
        unparseable_error='manifest_unparseable',
        timeout=timeout,
    )


def _assert_terminal_step(
    plan_id: str,
    step: str,
    *,
    timeout: float | None = _STEP_SEQUENCE_VERB_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Ask the existing step-record assertion about one step.

    ``assert-step-recorded --require-terminal`` IS the dispatcher's own
    post-dispatch guard, run read-only: the sweep reuses its vocabulary
    (``step_record_missing`` / ``step_record_mismatched_key``) rather than
    re-deriving what a terminal record is, so a record the dispatcher would accept
    and one the merge gate would accept cannot drift apart. The verb canonicalizes
    the queried key itself, so a ``default:``-prefixed manifest entry reconciles with
    the bare key the record was written under.

    ``timeout`` is the lesser of the per-verb bound and the budget still remaining,
    so one wedged assertion cannot spend the whole sweep's budget.
    """
    return _run_verb(
        _MANAGE_STATUS_NOTATION,
        [
            'assert-step-recorded',
            '--plan-id',
            plan_id,
            '--phase',
            FINDINGS_PHASE,
            '--step',
            step,
            '--require-terminal',
        ],
        silent_error='step_record_unreadable',
        unparseable_error='step_record_unreadable',
        timeout=timeout,
    )


def _earlier_manifest_steps(steps: list[str]) -> tuple[list[str] | None, str | None]:
    """Return ``(prefix, fault)`` for the manifest steps ordered before ``branch-cleanup``.

    The manifest's ``phase_6.steps`` array IS the runtime order — the composer
    sorts it by each step doc's ``order:`` frontmatter and the dispatcher iterates it
    as written — so "ordered before ``branch-cleanup``" is the prefix of that array,
    never a comparison this module performs itself.

    **Identity comes from ONE place.** ``canonicalize_step_key`` is what maps
    ``default:branch-cleanup`` and bare ``branch-cleanup`` to one identity while
    preserving a ``project:``/``bundle:`` prefix verbatim — the same canonicalizer the
    step-record store's write and read sides use. Restating those spellings as
    literals here would let the gate and the store disagree the moment an alias maps
    some new spelling to this step, so an unimportable canonicalizer is a FAULT
    returned to the caller (a read fault, refused), never a literal-match fallback.

    ``prefix`` is ``None`` when the array carries no ``branch-cleanup`` entry at all;
    that too is a malformed read, not an empty sequence (this gate is only reachable
    FROM the step).
    """
    try:
        from _step_key_canonical import canonicalize_step_key
    except Exception as exc:  # an unreadable resolver is the declared fault, never a fallback
        return None, f'the step-key canonicalizer is not importable ({exc})'
    for index, entry in enumerate(steps):
        if canonicalize_step_key(entry) == MERGE_STEP_ID:
            return steps[:index], None
    return None, None


#: The two step-gap codes the ASSERTION itself answers with (the other two are
#: classified here), DERIVED from that verb's own module rather than restated: a
#: code it adds or renames must reach this classifier, or the gate would file a
#: nameable gap as an unreadable state and select the stop remedy for it.
#: ``None`` means the owner could not be imported — then every assertion error is
#: treated as a read fault, the fail-closed direction.
def _assertion_step_gap_codes() -> tuple[str, ...] | None:
    try:
        from _cmd_assert_step_recorded import ASSERTION_STEP_GAP_CODES

        return tuple(ASSERTION_STEP_GAP_CODES)
    except Exception:
        return None


#: The ``steps[]`` reasons THIS gate classifies itself, as step gaps rather than read
#: faults. Combined with :func:`_assertion_step_gap_codes` to form the full set.
_LOCAL_STEP_GAP_REASONS: tuple[str, ...] = ('step_record_failed', 'step_record_unconfirmed')


def _step_gap_reasons() -> frozenset[str]:
    """The closed set of ``steps[]`` reasons a re-entry can actually clear.

    Every other reason is a READ FAULT. Today that set is the assertion's own gap
    codes plus the two this gate adds; both halves are derived, so a rename in either
    place moves this set with it.
    """
    return frozenset(set(_assertion_step_gap_codes() or ()) | set(_LOCAL_STEP_GAP_REASONS))


def _step_admission(verdict: dict[str, Any]) -> tuple[bool, str, Any, str]:
    """Decide one step's admission from its ``assert-step-recorded`` verdict.

    Returns ``(admitted, reason, outcome, detail)``. ``reason`` is drawn from the
    CLOSED vocabulary the doc publishes, never forwarded verbatim: the assertion's
    two step-gap codes keep their names, and every other error — an unresolvable plan
    (``file_not_found``), a malformed call, a silent or unparseable verb, a timeout
    — is folded into ``step_record_unreadable``. That split is what lets the
    disposition loop back on a nameable gap and STOP on a read it cannot repair.

    ``detail`` carries the read fault's OWN diagnostic (the verb's error code and
    message) for the unreadable case, so the stop payload names what went wrong
    instead of restating that no record was found — the assertion's message is the
    only place a ``file_not_found`` or a timeout is distinguishable. It is empty for
    every other reason.

    Two terminal states do not admit either, and both are classified here rather
    than by the assertion:

    * a terminal ``failed`` record — the assertion reports it as recorded, but a red
      gate is not a completion;
    * a payload that reports neither a terminal outcome nor a named refusal — an
      unconfirmed step state is never an admission.
    """
    if verdict.get('status') != 'success':
        error = str(verdict.get('error') or '')
        if error in (_assertion_step_gap_codes() or ()):
            return False, error, None, ''
        message = str(verdict.get('message') or verdict.get('detail') or '').strip()
        detail = (
            f'{error}: {message}' if error and message else (error or message or 'the assertion answered no payload')
        )
        return False, 'step_record_unreadable', None, detail
    outcome = verdict.get('outcome')
    if verdict.get('recorded') is not True or outcome is None:
        return False, 'step_record_unconfirmed', outcome, ''
    if outcome == 'failed':
        return False, 'step_record_failed', outcome, ''
    if outcome in _ADMITTING_STEP_OUTCOMES:
        return True, '', outcome, ''
    return False, 'step_record_unconfirmed', outcome, ''


def _sequence_refusal_payload(
    plan_id: str,
    reason: str,
    detail: str,
    steps: list[dict[str, Any]],
    *,
    unread_steps: list[str] | None = None,
) -> dict[str, Any]:
    """Render the refusal for an unproven finalize-step sequence.

    ``remedy`` is the DISCRIMINATOR the disposition branches on, so the step body
    never has to re-derive it from prose or from ``steps`` emptiness alone:

    * ``dispatcher`` — at least one row names a STEP GAP (:func:`_step_gap_reasons`),
      so a finalize re-entry can run that step. The offending steps are still in the
      manifest, and the resumable re-entry check runs exactly them, in the order the
      manifest declares.
    * ``stop`` — no row names a step gap (the sequence could not be enumerated, or
      every row is a read fault), so no re-entry can clear it.

    ``unread_steps`` is the sweep's own budget refusal: the walk stopped before it
    read every step. Those steps are unread, not unrecorded, so the field selects
    ``stop`` whatever the rows say, and the message names them — never the rows that
    WERE read, which may include a real gap.

    A merge authorization covers neither half, for the same reason it does not cover
    :data:`MERGE_HEAD_NOT_GATED`: it authorizes a review or CI gap somebody can name,
    never a step nobody ran and never a state nobody could read.
    """
    named = ', '.join(str(row['step']) for row in steps)
    stop_on_budget = bool(unread_steps)
    remedy = (
        'stop'
        if stop_on_budget
        else ('dispatcher' if any(str(row.get('reason')) in _step_gap_reasons() for row in steps) else 'stop')
    )
    if stop_on_budget:
        unread_named = ', '.join(str(step) for step in unread_steps or ())
        message = (
            f'The step-sequence sweep below {MERGE_STEP_ID} spent its '
            f'{_STEP_SEQUENCE_TOTAL_BUDGET_SECONDS} s read budget before it read every step (not read: '
            f'{unread_named}): {detail}. Refusing to merge: the budget is what keeps a wedged read from '
            'pinning the cross-plan merge mutex for the length of the roster, so the sweep stops here '
            'rather than extending the hold; the read must be made to fit the budget before this merge '
            'can proceed.'
        )
    elif remedy == 'dispatcher':
        message = (
            f'The finalize manifest orders {len(steps)} step(s) before {MERGE_STEP_ID} that did not '
            f'complete ({named}); the payload names the reason for each. Refusing to merge: return '
            'control to the finalize dispatcher, which re-runs exactly those steps, in the order the '
            'manifest declares.'
        )
    elif steps:
        # The message is selected on the SAME discriminator as ``remedy``: a message
        # that told the caller to re-enter would be the very instruction this branch
        # forbids, and the stop path surfaces the payload verbatim. ``detail`` names
        # the READ fault here (the assertion's own error and message), never a
        # record state the failed read could not establish.
        message = (
            f'{len(steps)} finalize step(s) below {MERGE_STEP_ID} could not be READ ({named}): {detail}. '
            'Refusing to merge: a re-entry re-asks the identical unreadable state, so the read fault '
            'must be fixed before this merge can proceed.'
        )
    else:
        message = (
            f'The finalize step sequence below {MERGE_STEP_ID} could not be verified ({detail}). '
            'Refusing to merge: an unreadable sequence is never an empty one.'
        )
    return {
        'status': 'error',
        'error': MERGE_EARLIER_STEP_UNRECORDED,
        'plan_id': plan_id,
        'phase': FINDINGS_PHASE,
        'reason': reason,
        'detail': detail,
        'remedy': remedy,
        'steps': steps,
        'dispatched': False,
        'message': message,
    }


def _step_sequence_refusal(
    plan_id: str,
    *,
    manifest_reader: ManifestReader | None = None,
    step_record_check: StepRecordCheck | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any] | None:
    """Refuse the merge while a step the manifest orders before this one never ran.

    ``branch-cleanup`` is the merge gate, and until this sweep nothing asked whether
    the steps the manifest puts BELOW it actually ran: the per-dispatch post-guard
    sees only steps the dispatcher dispatched in this session, and the end-of-phase
    ``phase_steps_complete`` handshake fires at the phase transition — after the
    merge and the worktree removal. A step skipped late (``adr-propose`` at order 62
    after a hand-driven final round) therefore surfaced only at the tail.

    The sweep enumerates ``phase_6.steps`` ONCE, takes the entries ordered before
    ``branch-cleanup``, and asks the existing step-record assertion about each. A
    step the manifest never selected — ``adr-propose`` excluded by
    ``default_on: false``, or any step dropped by lane resolution — is absent from
    that array, so there is no record to demand; applicability is the manifest's own
    answer rather than a second rule here.

    A ``done`` / ``skipped`` / ``loop_back`` record does not block. For phase
    ``6-finalize`` "with a reason" needs no separate read: ``mark-step-done``
    refuses a record without a ``display_detail``, and a ``loop_back`` without a
    ``loop_back_target``, so a record that exists at all carries its reason.

    **The walk is bounded by ONE budget, not by the roster.** Each verb receives the
    lesser of :data:`_STEP_SEQUENCE_VERB_TIMEOUT_SECONDS` and the
    :data:`_STEP_SEQUENCE_TOTAL_BUDGET_SECONDS` still remaining, and a spent budget
    ends the sweep: the steps it did not reach are listed as
    ``step_record_unreadable`` rows and the refusal is forced to ``remedy: stop``,
    because an unread step is never an unrecorded one and a re-entry would re-ask
    the same wedged read. ``clock`` is the seam that makes the budget measurable
    without spending it.

    Returns ``None`` when the sequence is proven, and the refusal payload otherwise.
    Four states are deliberately NOT read as "nothing to check": an unreadable
    manifest (``manifest_unreadable``), a manifest whose array is not a list of step
    ids (``manifest_steps_unreadable``), a manifest carrying no ``branch-cleanup``
    entry (``branch_cleanup_absent_from_manifest``), and an unimportable step-key
    canonicalizer (``step_identity_unreadable``).
    """
    deadline = clock() + _STEP_SEQUENCE_TOTAL_BUDGET_SECONDS

    def _remaining() -> float:
        return deadline - clock()

    def _bounded(per_verb: float) -> float:
        """The lesser of the per-verb bound and the budget still remaining."""
        return max(0.0, min(per_verb, _remaining()))

    manifest = (
        manifest_reader(plan_id)
        if manifest_reader is not None
        else _read_manifest(plan_id, timeout=_bounded(_STEP_SEQUENCE_VERB_TIMEOUT_SECONDS))
    )
    if not isinstance(manifest, dict) or manifest.get('status') != 'success':
        detail = (
            str(manifest.get('message') or manifest.get('error') or 'the manifest read failed')
            if isinstance(manifest, dict)
            else 'the manifest read answered no payload'
        )
        return _sequence_refusal_payload(plan_id, 'manifest_unreadable', detail, [])
    phase_6 = manifest.get('phase_6')
    raw_steps = phase_6.get('steps') if isinstance(phase_6, dict) else None
    if not isinstance(raw_steps, list):
        return _sequence_refusal_payload(
            plan_id,
            'manifest_steps_unreadable',
            'the manifest carries no phase_6.steps array',
            [],
        )
    if not all(isinstance(entry, str) for entry in raw_steps):
        # A NON-STRING entry is corrupt too, and `str()` would launder it into a
        # plausible-looking id ("None", "123") that the prefix could then walk past.
        return _sequence_refusal_payload(
            plan_id,
            'manifest_steps_unreadable',
            f'phase_6.steps carries a non-string entry ({raw_steps!r})',
            [],
        )
    steps = list(raw_steps)
    if not all(entry.strip() for entry in steps):
        # A blank entry is a CORRUPT array, not an entry to drop: dropping it would
        # silently narrow the prefix and admit the merge over a manifest nobody can
        # read. "Not a list of step ids" is the documented read fault.
        return _sequence_refusal_payload(
            plan_id,
            'manifest_steps_unreadable',
            f'phase_6.steps carries an entry that is not a step id ({raw_steps!r})',
            [],
        )
    earlier, fault = _earlier_manifest_steps(steps)
    if fault is not None:
        return _sequence_refusal_payload(plan_id, 'step_identity_unreadable', fault, [])
    if earlier is None:
        return _sequence_refusal_payload(
            plan_id,
            'branch_cleanup_absent_from_manifest',
            f'phase_6.steps carries no {MERGE_STEP_ID} entry',
            [],
        )

    blocked: list[dict[str, Any]] = []
    unread: list[str] = []
    for index, step in enumerate(earlier):
        remaining = _remaining()
        if remaining <= 0:
            # The budget is spent: stop READING rather than extend the hold. Every
            # step from here on is unread, and an unread step is never admitted.
            unread = earlier[index:]
            break
        verdict = (
            _assert_terminal_step(plan_id, step, timeout=min(_STEP_SEQUENCE_VERB_TIMEOUT_SECONDS, remaining))
            if step_record_check is None
            else step_record_check(step)
        )
        admitted, reason, outcome, row_detail = _step_admission(verdict)
        if admitted:
            continue
        row: dict[str, Any] = {'step': step, 'reason': reason, 'outcome': outcome}
        if row_detail:
            row['detail'] = row_detail
        blocked.append(row)
    if unread:
        blocked.extend(
            {
                'step': step,
                'reason': 'step_record_unreadable',
                'outcome': None,
                'detail': (
                    f'the {_STEP_SEQUENCE_TOTAL_BUDGET_SECONDS} s sweep budget was spent before this step was read'
                ),
            }
            for step in unread
        )
        return _sequence_refusal_payload(
            plan_id,
            'earlier_steps_unrecorded',
            (
                f'the {_STEP_SEQUENCE_TOTAL_BUDGET_SECONDS} s sweep budget was spent after '
                f'{len(earlier) - len(unread)} of {len(earlier)} step(s)'
            ),
            blocked,
            unread_steps=unread,
        )
    if not blocked:
        return None
    read_faults = [row for row in blocked if str(row['reason']) not in _step_gap_reasons()]
    if read_faults and len(read_faults) == len(blocked):
        # Every offending row is a read fault: the detail must name the READ, because
        # "no terminal record" is a claim a failed read never established.
        detail = '; '.join(f'{row["step"]}: {row.get("detail") or "unreadable"}' for row in read_faults)
    else:
        detail = f'{len(blocked)} step(s) below {MERGE_STEP_ID} did not complete'
    return _sequence_refusal_payload(plan_id, 'earlier_steps_unrecorded', detail, blocked)


#: The ``marshal.json`` ``providers[]`` entry category this module resolves the
#: provider from — the same slot ``tools-integration-ci``'s router reads.
_PROVIDER_CATEGORY = 'ci'
_PROVIDER_SKILL_PREFIX = 'workflow-integration-'


def _find_marshal_path(start: Path | None = None) -> Path | None:
    """Walk up from ``start`` (default: the current directory) to ``marshal.json``.

    Mirrors the CI router's own resolution — including its ROOT, which every caller
    here passes as the tree the merge is being dispatched for, so a dispatch whose
    cwd is elsewhere still resolves the project's own provider rather than another
    checkout's. A project configured for GitLab resolves GitLab.
    """
    current = start or Path.cwd()
    for parent in [current, *current.parents]:
        candidate = parent / '.plan' / 'marshal.json'
        if candidate.is_file():
            return candidate
    return None


def _provider_pr_notation(project_dir: str | None = None) -> str | None:
    """Return the configured CI provider's PR-producer notation, or ``None``.

    The provider key is DERIVED from the ``category: ci`` entry's ``skill_name``
    (the same derivation the CI router applies), so a project on another provider
    reaches its own producer instead of this one's. ``None`` means the provider
    could not be resolved at all — a refusal reason, never a default.
    """
    start = Path(project_dir) if project_dir else None
    marshal_path = _find_marshal_path(start)
    if marshal_path is None:
        return None
    try:
        config = json.loads(marshal_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    providers = config.get('providers') if isinstance(config, dict) else None
    for entry in providers or []:
        if not isinstance(entry, dict) or entry.get('category') != _PROVIDER_CATEGORY:
            continue
        skill_name = str(entry.get('skill_name') or '')
        name = skill_name.split(':')[-1]
        if not name.startswith(_PROVIDER_SKILL_PREFIX):
            continue
        provider = name[len(_PROVIDER_SKILL_PREFIX) :]
        if provider:
            return f'plan-marshall:{_PROVIDER_SKILL_PREFIX}{provider}:{provider}_pr'
    return None


def _pairs(records: Any, value_key: str) -> list[str]:
    """Render ``[{bot_kind, <value_key>}, …]`` records as ``bot:value`` pairs.

    The producer emits participation as records; :mod:`review_completeness` consumes
    them as ``bot_kind:value`` pair tokens. This is the one conversion site, so the
    two shapes cannot drift apart silently on one flag while agreeing on another.
    """
    rendered: list[str] = []
    for record in records or []:
        if not isinstance(record, dict):
            continue
        bot = str(record.get('bot_kind') or '').strip()
        value = str(record.get(value_key) or '').strip()
        if bot and value:
            rendered.append(f'{bot}:{value}')
    return rendered


def _bot_kinds(records: Any) -> list[str]:
    """Render a bot-record list (or a bare token list) as bot kinds."""
    kinds: list[str] = []
    for record in records or []:
        if isinstance(record, dict):
            bot = str(record.get('bot_kind') or '').strip()
        else:
            bot = str(record).strip()
        if bot:
            kinds.append(bot)
    return kinds


def _roster_runner(plan_id: str) -> dict[str, Any]:
    """The step-params read the shared roster contract is computed from.

    Kept as the module's own ``_run_verb`` seam (rather than the shared reader's
    subprocess fallback) so a caller that stubs this module's executor seam stubs the
    roster read too — one seam, and the shared reader owns the parsing and the
    unreadable/empty distinction.

    ⛔ The failure DIAGNOSTIC is renamed to ``detail`` here: ``_run_verb`` reports its
    own failures with a ``message``, while ``read_roster`` reads ``detail``, so passing
    the payload through unchanged would drop the exit code and stderr from the
    operator's refusal and leave "roster unreadable" with no cause named.
    """
    result = _run_verb(
        _MANIFEST_NOTATION,
        [
            'step-params',
            'get',
            '--plan-id',
            plan_id,
            '--phase',
            HEAD_BINDING_PHASE,
            '--step-id',
            ROSTER_STEP_ID,
        ],
        silent_error='roster_unreadable',
        unparseable_error='roster_unreadable',
        require_zero_exit=True,
    )
    if result.get('status') != 'success':
        return {
            'status': 'error',
            'error': result.get('error') or 'roster_unreadable',
            'detail': result.get('message') or result.get('detail') or '',
        }
    return result


def _read_roster(plan_id: str) -> dict[str, Any]:
    """Read the configured review-bot roster, through the ONE fail-closed reader.

    ``review_completeness.read_roster`` owns the read (and the unreadable-vs-empty
    distinction); this function only adapts its record to the shape the participation
    chain consumes. Two readers of the same step params would be two sources of truth
    for one contract, and they would eventually disagree about what an empty roster
    means — the exact conflation the distinction exists to remove.

    ``{'read': True, 'required_bots': [...], 'optional_bots': [...]}`` when the
    snapshot was read, ``{'read': False, 'reason': …}`` otherwise. ``read`` says
    whether the CONFIGURATION could be observed at all, which is a different question
    from what it says: a read roster configuring no REQUIRED bot is answered
    ``read: True`` with an empty list, and :func:`_check_participation` decides what to
    do with that (it refuses it — nobody decided the empty quorum).
    """
    import review_completeness

    record = review_completeness.read_roster(plan_id, runner=_roster_runner)
    if record.get('status') != 'success':
        return {
            'read': False,
            'reason': record.get('reason')
            or f'the configured review-bot roster could not be read from the {ROSTER_STEP_ID} step params',
        }
    return {
        'read': True,
        'required_bots': record.get('required_bots') or [],
        'optional_bots': record.get('optional_bots') or [],
    }


def _check_participation(plan_id: str, pr_number: int, project_dir: str) -> dict[str, Any]:
    """Ask the barrier's own participation predicate about the merge candidate.

    The chain is the barrier's, run in-process instead of by a step body: read the
    configured roster, re-run the provider producer against the current head, then
    feed the producer's observations to ``review_completeness check`` under that
    roster. Both sites therefore apply one predicate over one roster, so they cannot
    disagree about what participation MEANS; two overlays differ deliberately and are
    named in ``branch-cleanup.md`` — the dispatch passes ``--triage-ran``, and it
    supplies no ``not_triggered`` / ``declined`` overlay because those are read from
    verbs it does not call. Every failure in the chain is an error verdict carrying a
    ``reason``, never a pass and never a ``0``:

    * an unreadable roster, and a roster that was read but configures no REQUIRED
      bot — an empty roster is a decision nobody made, and reading it as a vacuous
      quorum is exactly the silent pass this gate exists to remove;
    * an unresolved provider, and a producer that failed or that could not resolve
      the merge candidate (``merge_candidate_sha_resolved`` is not ``true``) — the
      question was not answered;
    * a producer return carrying no participation arm at all, which is the provider
      capability gap rather than a clean run;
    * a predicate that did not answer.

    ``--triage-ran`` is passed unconditionally: this runs at the merge dispatch, by
    which point triage has run, so a still-pending required finding is a real
    incompleteness rather than the awaiting-triage state of the FIND-only step.
    """
    roster = _read_roster(plan_id)
    if not roster['read']:
        return {'status': 'error', 'error': 'roster_unreadable', 'roster_read': False, 'reason': roster['reason']}
    required = roster['required_bots']
    optional = roster['optional_bots']
    if not required:
        return {
            'status': 'error',
            'error': 'roster_empty',
            'roster_read': True,
            'required_bots': required,
            'optional_bots': optional,
            'reason': (
                f'the {ROSTER_STEP_ID} roster was read and configures no REQUIRED reviewer, so '
                'there is no participation quorum to prove — an empty roster is not a pass'
            ),
        }

    notation = _provider_pr_notation(project_dir)
    if notation is None:
        return {
            'status': 'error',
            'error': 'provider_unresolved',
            'roster_read': True,
            'required_bots': required,
            'optional_bots': optional,
            'reason': 'no CI provider could be resolved from marshal.json providers[], so the review-bot participation could not be read',
        }

    fetched = _run_verb(
        notation,
        [
            # The routing flags precede the verb: the executor's router resolves the
            # plan's worktree from a PRE-verb ``--plan-id``, which is what makes the
            # producer read the tree being merged rather than whatever checkout the
            # dispatch process happens to sit in. The post-verb copy is the producer's
            # own argument.
            '--plan-id',
            plan_id,
            'fetch_findings',
            '--pr-number',
            str(pr_number),
            '--plan-id',
            plan_id,
            *(['--required-bots', ','.join(required)] if required else []),
            *(['--optional-bots', ','.join(optional)] if optional else []),
        ],
        silent_error='participation_unreadable',
        unparseable_error='participation_unreadable',
    )
    if fetched.get('status') != 'success':
        return {
            'status': 'error',
            'error': 'participation_unreadable',
            'roster_read': True,
            'required_bots': required,
            'optional_bots': optional,
            'reason': (
                f'the provider producer did not answer ({fetched.get("error") or "unknown"}); '
                'an unread participation state is not a pass'
            ),
        }
    if 'participated_bots' not in fetched:
        return {
            'status': 'error',
            'error': 'participation_arm_unavailable',
            'roster_read': True,
            'required_bots': required,
            'optional_bots': optional,
            'reason': (
                'the provider producer returned no participation arm, so no required bot could be '
                'proven a participant on this head'
            ),
        }
    if fetched.get('fetch_complete') is not True:
        # A CAPPED connection makes the producer's observation sets partial: a required bot
        # whose review sat in the truncated page appears in NO participation list, so the
        # predicate would classify it ``absent`` and this gate would read that as a KNOWN,
        # authorizable gap. An incomplete fetch is not an observation, so it is UNKNOWN —
        # the same class as a silent producer, never a gap somebody can rule past.
        return {
            'status': 'error',
            'error': 'participation_unreadable',
            'roster_read': True,
            'required_bots': required,
            'optional_bots': optional,
            'reason': (
                'the provider producer returned an INCOMPLETE fetch (fetch_complete is not true), so its '
                'participation sets are partial and an omitted bot would read as absent'
            ),
        }
    if fetched.get('merge_candidate_sha_resolved') is not True:
        return {
            'status': 'error',
            'error': 'participation_unreadable',
            'roster_read': True,
            # Read and found unreadable: ``merge`` refuses this with the head
            # refusal's own reason rather than as a participation gap.
            'merge_candidate_sha': '',
            'required_bots': required,
            'optional_bots': optional,
            'reason': (
                'the provider producer could not resolve the merge candidate, so its participation '
                'observations are about no tree'
            ),
        }

    argv = [
        'check',
        '--plan-id',
        plan_id,
        # Scope the stored-findings read to the PR being merged: the plan's store spans
        # every PR it has worked, so an earlier PR's review would otherwise join this one.
        '--pr-number',
        str(pr_number),
        '--required-bots',
        ','.join(required),
    ]
    if optional:
        argv += ['--optional-bots', ','.join(optional)]
    participated = _pairs(fetched.get('participated_bots'), 'evidence_kind')
    if participated:
        argv += ['--participated-bots', ','.join(participated)]
    stale = _pairs(fetched.get('stale_participation_bots'), 'evidence_kind')
    if stale:
        argv += ['--stale-participation-bots', ','.join(stale)]
    # The done rule's input: a bot is complete on a stale report only when the producer
    # also reports a FINISHED review for it. Omitted when absent, which withholds the
    # benefit — the fail-closed direction.
    finished = _bot_kinds(fetched.get('finished_review_bots'))
    if finished:
        argv += ['--finished-review-bots', ','.join(finished)]
    refused = _bot_kinds(fetched.get('refused_bots'))
    if refused:
        argv += ['--refused-bots', ','.join(refused)]
    unrecognised = _bot_kinds(fetched.get('unrecognised_refusal'))
    if unrecognised:
        argv += ['--unrecognised-refusal-bots', ','.join(unrecognised)]
    causes = _pairs(fetched.get('refused_causes'), 'cause')
    if causes:
        argv += ['--refused-causes', ','.join(causes)]
    caps = _pairs(fetched.get('refused_size_caps'), 'cap')
    if caps:
        argv += ['--refusal-size-caps', ','.join(caps)]
    argv.append('--triage-ran')

    checked = _run_verb(
        _COMPLETENESS_NOTATION,
        argv,
        silent_error='predicate_unreadable',
        unparseable_error='predicate_unreadable',
    )
    if checked.get('status') != 'success':
        return {
            'status': 'error',
            'error': 'predicate_unreadable',
            'roster_read': True,
            'required_bots': required,
            'optional_bots': optional,
            'reason': (
                f'the participation predicate did not answer ({checked.get("error") or "unknown"}); '
                'an unknown verdict is never a pass'
            ),
        }
    # The scope the predicate read under, and the rows it could not place. A PENDING
    # legacy (pre-stamp) row on a store that spans several PRs is EXCLUDED from the
    # read, so it never reaches the pending-finding input — which makes it a silent
    # hole in a gate that decides a merge. It is named and refused rather than
    # forwarded as a clean verdict: assigning such a row to this PR would be the
    # silent join the scoping exists to prevent, and ignoring it would hide a
    # pending finding. A legacy row already resolved or rejected is excluded too,
    # but is not named: it cannot hide a pending finding, so it decides nothing.
    unscoped_ids = list(checked.get('unscoped_stored_finding_ids') or [])
    foreign_stored = int(checked.get('foreign_stored_findings') or 0)
    # A disabled answer that never reached a provider is UNHANDLED, wherever it was
    # filed. A close-and-reopen re-binds the run's PR number, so the replaced PR's
    # findings become foreign in one step; the ordinary respond pass then skips them by
    # design. Counting them and carrying on is exactly how the merge record used to read
    # as handled over a lost answer — so the rows are named here and the predicate has
    # already turned them into a refusal.
    foreign_unanswered_all = list(checked.get('foreign_unanswered_finding_rows') or [])
    # One list derives both the count and the ids, so a malformed row can never make the
    # two disagree — and the reason composer reads the same population.
    foreign_unanswered = [row for row in foreign_unanswered_all if row.get('hash_id')]
    foreign_unanswered_ids = [str(row['hash_id']) for row in foreign_unanswered]
    if unscoped_ids:
        return {
            'status': 'error',
            'error': 'participation_scope_ambiguous',
            'roster_read': True,
            'required_bots': required,
            'optional_bots': optional,
            'store_scope': checked.get('store_scope'),
            'unscoped_stored_findings': len(unscoped_ids),
            'unscoped_stored_finding_ids': unscoped_ids,
            'foreign_stored_findings': foreign_stored,
            # The co-occurring cause travels too: a refusal that named only the first
            # fault would make the operator fix it and discover the second on the next
            # attempt, with nothing on record to say it was already seen.
            'foreign_stored_finding_ids': [
                str(hash_id) for hash_id in (checked.get('foreign_stored_finding_ids') or []) if hash_id
            ],
            'foreign_unanswered_findings': len(foreign_unanswered_ids),
            'foreign_unanswered_finding_ids': foreign_unanswered_ids,
            'foreign_unanswered_finding_rows': foreign_unanswered,
            'reason': (
                f'{len(unscoped_ids)} stored finding(s) could not be placed at any one PR '
                f'({", ".join(unscoped_ids)}); the store spans more than one PR and these rows '
                'predate the PR stamp, so neither joining them to this PR nor ignoring them is '
                'an answer the gate may choose'
            ),
        }
    return {
        'status': 'success',
        'participation_complete': checked.get('participation_complete') is True,
        'roster_read': True,
        # The head of the pull request the producer read its observations against.
        # ``merge`` compares it with the local head (:func:`_pr_head_refusal`).
        'merge_candidate_sha': fetched.get('merge_candidate_sha'),
        'required_bots': required,
        'optional_bots': optional,
        'unproven_bots': list(checked.get('unproven_bots') or []),
        'bot_states': list(checked.get('bot_states') or []),
        # The pending cause is forwarded because ``_incomplete_reason`` composes it: a
        # verdict can be false on a still-pending REQUIRED finding after triage, and
        # without this field the reason would report only the other causes.
        'pending_bots': list(checked.get('pending_bots') or []),
        'proves': checked.get('proves'),
        'store_scope': checked.get('store_scope'),
        # A DISCLOSURE, not a gate: an earlier pull request's pending finding cannot
        # decide this merge, but a reader of the verdict should see that the plan's
        # store carries rows filed for other PRs.
        'foreign_stored_findings': foreign_stored,
        'foreign_stored_finding_ids': [
            str(hash_id) for hash_id in (checked.get('foreign_stored_finding_ids') or []) if hash_id
        ],
        # The subset that DOES decide: a decided answer nobody received. It is named with
        # the PR it must be answered on, so the refusal says where to send it rather than
        # only that something is wrong.
        'foreign_unanswered_findings': len(foreign_unanswered_ids),
        'foreign_unanswered_finding_ids': foreign_unanswered_ids,
        'foreign_unanswered_finding_rows': foreign_unanswered,
        # The predicate can answer ``participation_complete: false`` with every bot a
        # proofed participant — that is a required finding still ``pending`` once triage
        # has run (see ``review_completeness``). Name it here, so a refusal built from
        # this verdict never reports "no reason" beside an empty ``unproven_bots``.
        'reason': _incomplete_reason({**checked, 'required_bots': required}),
    }


def _incomplete_reason(checked: dict[str, Any]) -> str | None:
    """Describe EVERY cause of an incomplete participation verdict, or ``None`` when proven.

    The verdict can hold more than one cause at once — an unproven required bot, a
    required finding still pending after triage, and a decided answer that never reached
    the pull request it was filed for. A reason that names one of them reports the others
    as absent, which is how a refusal sends its reader to a remedy that cannot clear it:
    the causes are composed here rather than chosen between.
    """
    if checked.get('participation_complete') is True:
        return None
    rows = [row for row in (checked.get('foreign_unanswered_finding_rows') or []) if row.get('hash_id')]
    # ``unproven_bots`` spans required ∪ optional; only a REQUIRED bot withheld a review
    # the barrier gates on, so an optional stale bot must never be reported as a cause.
    required = {str(bot) for bot in (checked.get('required_bots') or [])}
    unproven = [str(bot) for bot in (checked.get('unproven_bots') or []) if str(bot) in required]
    # ``pending_bots`` has the same span and the same rule.
    pending = [str(bot) for bot in (checked.get('pending_bots') or []) if str(bot) in required]
    parts: list[str] = []
    if unproven:
        parts.append(
            'leaves '
            + ('one required reviewer' if len(unproven) == 1 else f'{len(unproven)} required reviewers')
            + ' unproven'
        )
    if pending:
        parts.append(
            'reports '
            + ('one required finding' if len(pending) == 1 else f'{len(pending)} required findings')
            + f' still pending after triage ({", ".join(pending)})'
        )
    if rows:
        parts.append(
            'reports '
            + ('one finding' if len(rows) == 1 else f'{len(rows)} findings')
            + ' filed for another pull request whose decided answer never reached it ('
            + ', '.join(f'{row["hash_id"]} on PR {row.get("pr_number")}' for row in rows)
            + '), which needs the respond pass run against that PR'
        )
    if not parts:
        return (
            'the predicate reports an incomplete required review with no unproven reviewer: a '
            'required finding is still pending after triage'
        )
    return 'the predicate ' + '; and it '.join(parts)


def _read_merge_authorization(plan_id: str, head: str, required_finding_ids: list[str] | None = None) -> dict[str, Any]:
    """Read the HEAD-bound authorizations admissible at ``head`` for the barrier gap.

    ``required_finding_ids`` is the unanswered foreign finding set the caller is
    reporting. The grant names the ids it covers, and a record is admissible only
    when it covers EVERY required id — a grant made over some other gap's ids
    cannot admit a merge over a set the operator never saw.
    """
    argv = [
        'merge-authorization',
        'check',
        '--plan-id',
        plan_id,
        '--head',
        head,
        '--gap-class',
        REVIEW_BARRIER_GAP_CLASS,
    ]
    if required_finding_ids:
        argv.extend(['--require-covered-finding-ids', ','.join(required_finding_ids)])
    return _run_verb(
        _MANAGE_STATUS_NOTATION,
        argv,
        silent_error='authorization_unreadable',
        unparseable_error='authorization_unreadable',
    )


def _participation_verdict(
    plan_id: str,
    pr_number: int,
    project_dir: str,
    *,
    head: str | None,
    participation_check: ParticipationCheck | None = None,
    authorization_check: AuthorizationCheck | None = None,
) -> dict[str, Any]:
    """Decide whether the merge may proceed past the participation gate.

    Returns ``{'allowed': bool, …}``. ``allowed`` is true in exactly two cases, and
    the two are recorded differently because they are different facts:

    * the predicate proved participation — ``authorization_kind`` is ``None``;
    * the predicate REPORTED A GAP and a HEAD-bound authorization over
      :data:`REVIEW_BARRIER_GAP_CLASS` is admissible at ``head`` — then
      ``authorization_kind`` names the kind relied on, which is what the step record
      renders.

    The second case is reachable only from a KNOWN gap with bot states. An UNKNOWN —
    an unreadable roster, an empty roster, an unresolved provider, a producer that did
    not answer or could not resolve the candidate, a predicate that did not answer — is
    ``authorizable: False`` and is refused with no grant consulted at all. That
    asymmetry is the spec's standing constraint and the doc's own rule: an authorization
    covers a review gap somebody can name, never a state nobody could read. Reading the
    two alike is exactly the fail-open this gate exists to remove — a single grant
    recorded earlier for another purpose would otherwise admit a merge with zero
    participation proof.

    The operator's standing ruling — a quota-limited required bot whose qualifying
    review of this head is on record — needs no grant and lands in the FIRST case:
    ``review_completeness`` classifies current-head participation ABOVE an observed
    refusal, so such a bot resolves ``participated`` / ``participated_but_empty``,
    while a bot that never reviewed anything resolves ``absent`` and a bot whose
    review predates this head resolves ``participated_stale``. Both of the latter
    are members of the predicate's unproven set and are refused here.

    A bot declaring ``review_complete_after_handling`` also lands in the FIRST case
    on a review of an EARLIER head: the predicate reads its stale participation as
    a qualifying review on record and classifies it ``participated`` /
    ``participated_but_empty``, because one handled review is the review. No
    ``review-barrier-gap`` authorization is involved and none is weakened — the
    predicate still refuses on a pending finding, an unreadable state and an
    unresolved merge candidate. ``review-gate`` is a separate condition and is
    never overridden here.
    """
    verdict = (participation_check or _check_participation)(plan_id, pr_number, project_dir)
    # The head of the pull request as the participation read reported it. An absent
    # field is a read that never reached the producer; a present one that names no
    # commit is a producer that could not read the head.
    reported = verdict.get('merge_candidate_sha')
    pr_head_read = reported is not None
    pr_head = reported.strip() if isinstance(reported, str) and reported.strip() else None
    if pr_head_read and pr_head != head:
        # The pull request is not provably at the commit every local check read.
        # No grant is consulted: an authorization covers a review gap at the checked
        # head, never a commit nothing was checked against.
        return {'allowed': False, 'pr_head': pr_head, 'pr_head_read': True}
    if verdict.get('status') == 'success' and verdict.get('participation_complete') is True:
        return {
            'allowed': True,
            'pr_head': pr_head,
            'pr_head_read': pr_head_read,
            'roster_read': True,
            'participation_complete': True,
            'unproven_bots': [],
            'bot_states': list(verdict.get('bot_states') or []),
            'pending_bots': list(verdict.get('pending_bots') or []),
            'required_bots': list(verdict.get('required_bots') or []),
            'foreign_stored_findings': int(verdict.get('foreign_stored_findings') or 0),
            'foreign_stored_finding_ids': list(verdict.get('foreign_stored_finding_ids') or []),
            'foreign_unanswered_finding_ids': list(verdict.get('foreign_unanswered_finding_ids') or []),
            'foreign_unanswered_finding_rows': list(verdict.get('foreign_unanswered_finding_rows') or []),
            'authorization_kind': None,
            'authorizable': False,
            'authorization_uncovered_finding_ids': [],
            'code': None,
            'detail': None,
            'authorization': None,
        }

    # The refusal's machine code and its human detail are kept apart on purpose: the
    # code names WHICH participation question went unanswered, the detail says what was
    # seen, and a caller can route on the first without parsing the second.
    known_gap = verdict.get('status') == 'success'
    code = 'participation_unproven' if known_gap else str(verdict.get('error') or 'participation_unreadable')
    detail = verdict.get('reason')

    authorization: dict[str, Any] | None = None
    authorization_kind: str | None = None
    if known_gap and head:
        required_finding_ids = list(verdict.get('foreign_unanswered_finding_ids') or [])
        authorization = (authorization_check or _read_merge_authorization)(plan_id, head, required_finding_ids)
        kinds = [str(kind) for kind in (authorization.get('admissible_kinds') or [])]
        if authorization.get('status') == 'success' and authorization.get('any_admissible') is True and kinds:
            authorization_kind = kinds[0]
    covered_finding_ids: list[str] = []
    if authorization_kind is not None:
        for record in (authorization or {}).get('records') or []:
            if isinstance(record, dict) and record.get('kind') == authorization_kind:
                covered_finding_ids = [str(finding_id) for finding_id in (record.get('covered_finding_ids') or [])]
                break

    return {
        'allowed': authorization_kind is not None,
        'pr_head': pr_head,
        'pr_head_read': pr_head_read,
        'roster_read': bool(verdict.get('roster_read')),
        'participation_complete': False,
        'unproven_bots': list(verdict.get('unproven_bots') or []),
        'bot_states': list(verdict.get('bot_states') or []),
        'pending_bots': list(verdict.get('pending_bots') or []),
        'required_bots': list(verdict.get('required_bots') or []),
        'foreign_stored_findings': int(verdict.get('foreign_stored_findings') or 0),
        'foreign_stored_finding_ids': list(verdict.get('foreign_stored_finding_ids') or []),
        'foreign_unanswered_finding_ids': list(verdict.get('foreign_unanswered_finding_ids') or []),
        'foreign_unanswered_finding_rows': list(verdict.get('foreign_unanswered_finding_rows') or []),
        'authorization_kind': authorization_kind,
        'authorizable': known_gap,
        'authorization_covered_finding_ids': covered_finding_ids,
        'authorization_uncovered_finding_ids': list((authorization or {}).get('uncovered_finding_ids') or []),
        'code': code,
        'detail': detail,
        'authorization': authorization,
    }


def _local_head_contains(project_dir: str, commit: str, head: str) -> bool:
    """Whether ``commit`` is an ancestor of ``head`` in ``project_dir``.

    ``False`` for every answer git does not give as a plain yes: a commit the
    checkout does not hold, a failed call, a missing directory.
    """
    try:
        completed = subprocess.run(
            ['git', '-C', project_dir, 'merge-base', '--is-ancestor', commit, head],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return completed.returncode == 0


def _pr_head_refusal(
    plan_id: str,
    pr_number: int,
    route: str,
    project_dir: str,
    head: str | None,
    participation: dict[str, Any],
) -> dict[str, Any] | None:
    """Refuse a pull request whose head is not the local head, or ``None``.

    Every other check of the dispatch reads the local head, while the provider
    merges the head of the pull request. The two are the same commit only when
    the last local commit was pushed and nobody pushed after it, so the gate
    compares them and refuses with :data:`MERGE_PR_HEAD_MISMATCH` otherwise. The
    payload's ``reason`` names which case it is, and its ``message`` names both
    commits and the way on:

    * ``local_commit_not_pushed`` — the pull request head is an ancestor of the
      local head;
    * ``pr_head_not_local`` — the pull request carries a commit the local head
      does not contain;
    * ``pr_head_unreadable`` — the provider read returned no commit;
    * ``local_head_unreadable`` — git named no local head to compare with.

    A participation verdict that never reached the provider read and already
    refuses the merge keeps its own refusal, which names what could not be read.
    """
    pr_head = participation.get('pr_head')
    if not participation.get('pr_head_read') and not participation['allowed']:
        return None
    if pr_head and head and pr_head == head:
        return None
    local_text = head or 'unreadable'
    pr_text = pr_head or 'unreadable'
    if not pr_head:
        reason = 'pr_head_unreadable'
        way_on = (
            'The provider read returned no head commit for the pull request, so nothing shows that it '
            'is the commit that was checked. Call the merge again once the provider answers.'
        )
    elif not head:
        reason = 'local_head_unreadable'
        way_on = (
            f'git named no HEAD for {project_dir}, so the pull request head has nothing to be compared '
            'with. Call the merge again from the checkout the finalize steps ran in.'
        )
    elif _local_head_contains(project_dir, pr_head, head):
        reason = 'local_commit_not_pushed'
        way_on = (
            'The local head holds commits the pull request does not. Push the branch, wait for its '
            'checks on the pushed commit, then call the merge again.'
        )
    else:
        reason = 'pr_head_not_local'
        way_on = (
            'The pull request holds a commit the local head does not contain. Pull the branch into '
            'this checkout, run the finalize steps again on the pulled commit, then call the merge again.'
        )
    return {
        'status': 'error',
        'error': MERGE_PR_HEAD_MISMATCH,
        'plan_id': plan_id,
        'phase': FINDINGS_PHASE,
        'pr_number': pr_number,
        'route': route,
        'reason': reason,
        'local_head': head,
        'pr_head': pr_head,
        'dispatched': False,
        'message': (
            f'The head of pull request {pr_number} ({pr_text}) is not the local head the merge checks '
            f'read ({local_text}), so nothing was dispatched. {way_on} A merge authorization does NOT '
            'cover this: it authorizes a review gap at the checked commit, never another commit.'
        ),
    }


def _participation_refusal(plan_id: str, head: str | None, verdict: dict[str, Any]) -> dict[str, Any]:
    """Render the refusal for a participation gap that no authorization covers.

    The payload states whether the ROSTER WAS READ separately from whether the bots
    participated, so "nobody could read the roster" and "the roster was read and
    these bots did not review" are distinguishable by a caller and by an operator. It
    also states ``authorizable``: a KNOWN gap with named bots is where a HEAD-bound
    authorization can apply, and an UNKNOWN is not — the remedy for that one is to make
    the participation state readable, never to rule past it.

    ONE unreadable-gate cause is neither of those and carries its own remedy: a store
    whose rows belong to no known PR (``code: participation_scope_ambiguous``). The
    roster, provider and predicate all answered, so pointing the operator at making the
    gate readable would name work already done; the fault is in the STORE. The remedy is
    to PLACE those rows — stamp the pull request into the row's ``detail`` with the
    ``stamp-pr`` verb, or remove the row. Resolving a PENDING row also settles it out of
    this refusal, because only a pending legacy row is reported; stamping is what keeps a
    finding that must remain pending placeable.

    A gap that IS authorizable advertises the labels the remedy accepts, in
    ``override_options``. They are :data:`BARRIER_OVERRIDE_LABELS` itself — the one
    constant ``merge-authorization grant`` validates against — never a copy, so the
    operator prompt built from this payload cannot drift from the check that will
    judge the answer. The import is deferred to the authorizable branch (and guarded)
    so a fault in that module can neither fail the module load nor break a refusal
    that never uses the labels.
    """
    # ``unproven_bots`` spans required ∪ optional. Only a REQUIRED bot withholds a review
    # the barrier gates on, so the remedy decisions and the message name the required
    # subset — the full list stays in the payload for visibility.
    required_set = {str(bot) for bot in (verdict.get('required_bots') or [])}
    unproven = [str(bot) for bot in verdict['unproven_bots'] if str(bot) in required_set]
    detail = verdict.get('detail') or 'no reason was reported'
    authorizable = bool(verdict.get('authorizable'))
    if verdict.get('code') == 'participation_scope_ambiguous':
        # A readable gate that still cannot answer: the store holds rows belonging to no
        # known PR, so the generic "make it readable" remedy names work already done.
        remedy = (
            'No merge authorization covers this: the findings store spans more than one PR and '
            'carries pending rows with no PR stamp, so a pending finding may exist here that the '
            'gate could neither place nor ignore. Stamp each such row with the pull request it '
            'belongs to — `python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings '
            'stamp-pr --plan-id {plan_id} --hash-id {hash_id} --pr-number {N}` — or remove it. '
            'Resolving the row also settles it out of this refusal (only PENDING rows are '
            'reported), but it leaves the finding unplaced for this PR; stamp it when the finding '
            'must stay pending. '
            + (
                'This verdict ALSO carries decided answers filed for another pull request that '
                'reached nobody; answer them with the respond pass scoped to that PR once the '
                'unplaced rows are stamped.'
                if verdict.get('foreign_unanswered_finding_ids')
                else ''
            )
        )
    elif verdict.get('foreign_unanswered_finding_ids'):
        # The dispositions are decided and the rows belong to a pull request this run no
        # longer responds to. A trigger, a wait and a re-fire are all no-ops for them, so
        # the foreign cause's remedy is named even when a reviewer is ALSO unproven — a
        # remedy that covered only one cause would leave the other to be discovered on the
        # next attempt.
        remedy = (
            'The decided answers filed for another pull request reach nobody until they are sent: '
            'answer them on the PRs they were filed against — '
            '`python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_pr '
            'post_responses --pr-number {replaced_pr_number} --plan-id {plan_id}` — or record a '
            f'HEAD-bound merge authorization over {REVIEW_BARRIER_GAP_CLASS} naming those ids.'
            + (
                ' A required reviewer is also never demoted, so its silence additionally needs a'
                ' qualifying review or the same authorization.'
                if unproven
                else ''
            )
        )
    elif authorizable:
        remedy = (
            f'A required reviewer is never demoted, and the only ruling that covers its silence is a '
            f'recorded HEAD-bound merge authorization over {REVIEW_BARRIER_GAP_CLASS}.'
        )
    else:
        remedy = (
            'No merge authorization covers this: a participation state nobody could read is not a '
            'review gap, so the gate must be made readable (roster, provider, producer, or predicate) '
            'before this merge can proceed.'
        )
    payload: dict[str, Any] = {
        'status': 'error',
        'error': MERGE_PARTICIPATION_UNPROVEN,
        'plan_id': plan_id,
        'phase': FINDINGS_PHASE,
        'head': head,
        'reason': verdict['code'],
        'authorizable': authorizable,
        'roster_read': verdict['roster_read'],
        'required_bots': verdict['required_bots'],
        'unproven_bots': list(verdict['unproven_bots']),
        'required_unproven_bots': unproven,
        'bot_states': verdict['bot_states'],
        'pending_bots': list(verdict.get('pending_bots') or []),
        'foreign_stored_findings': int(verdict.get('foreign_stored_findings') or 0),
        'foreign_unanswered_finding_ids': list(verdict.get('foreign_unanswered_finding_ids') or []),
        'foreign_unanswered_finding_rows': list(verdict.get('foreign_unanswered_finding_rows') or []),
        'authorization_uncovered_finding_ids': list(verdict.get('authorization_uncovered_finding_ids') or []),
        'dispatched': False,
        'message': (
            'The pre-merge participation gate is not proven on the merge candidate'
            + (f' ({", ".join(unproven)})' if unproven else '')
            + f'. {detail}. Refusing to merge; {remedy}'
        ),
    }
    authorization = verdict.get('authorization')
    if authorizable:
        # The operator prompt's option labels ARE this tuple: ``merge-authorization
        # grant`` accepts exactly these, so publishing them here is what lets a prompt
        # be built from the gate's own verdict instead of from prose that can drift.
        # Guarded: a fault in the label source must not break a refusal that is still
        # correct without them — but it must be NAMED, because a prompt built without
        # the labels is a different (and silently degraded) refusal.
        try:
            from _cmd_merge_authorization import BARRIER_OVERRIDE_LABELS
        except Exception as exc:
            payload['override_options_unavailable'] = f'the override-label source could not be imported ({exc})'
        else:
            payload['override_options'] = list(BARRIER_OVERRIDE_LABELS)
    if isinstance(authorization, dict):
        payload['authorization'] = {
            'gap_class': REVIEW_BARRIER_GAP_CLASS,
            'any_authorized': authorization.get('any_authorized'),
            'any_admissible': authorization.get('any_admissible'),
            'authorized_kinds': list(authorization.get('authorized_kinds') or []),
            'inadmissible_kinds': list(authorization.get('inadmissible_kinds') or []),
            'lapsed_kinds': list(authorization.get('lapsed_kinds') or []),
        }
    elif head is None:
        payload['authorization'] = {
            'gap_class': REVIEW_BARRIER_GAP_CLASS,
            'checked': False,
            'reason': 'the merge candidate HEAD could not be resolved, so no HEAD-bound authorization could be read',
        }
    return payload


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------


def build_merge_args(
    route: str,
    *,
    project_dir: str,
    pr_number: int,
    strategy: str | None = None,
    delete_branch: bool = False,
    admin_merge_on_stuck_state: bool = False,
) -> list[str]:
    """Return the ``ci`` argument vector for ``route``.

    ``--project-dir`` is the router-level flag and precedes the ``pr`` verb.
    The safe-merge pass-through flags are forwarded on the ``safe-merge`` route
    only; the ``merge-queue`` enqueue takes the PR number alone.
    """
    args = ['--project-dir', project_dir, 'pr', route, '--pr-number', str(pr_number)]
    if route == 'safe-merge':
        args += ['--strategy', str(strategy)]
        if delete_branch:
            args.append('--delete-branch')
        if admin_merge_on_stuck_state:
            args.append('--admin-merge-on-stuck-state')
    return args


def merge_step_detail(kind: str | None) -> str:
    """Render the ``branch-cleanup`` step detail for the merge that landed.

    ``branch-cleanup.md`` Branch E specifies the gap-bearing form and Branch A the
    clean one; this function is what makes each happen, so the wording is not
    retyped by an agent on the way past. ``kind`` is the authorization kind actually
    relied on — ``None`` renders the clean form, and a set value always renders the
    gap-bearing form, so the two cannot be produced for one call. WHICH one a run asks
    for is decided by the merge result (``merge_authorization_kind``); this function
    renders the answer, it does not choose it.
    """
    if kind is None:
        return ''
    token = str(kind).strip()
    if not token:
        raise ValueError('an authorization kind, when supplied, must be a non-empty token')
    if not all(' ' <= character <= '~' for character in token):
        raise ValueError(
            f'the authorization kind {token!r} is not printable ASCII, so the fixed-width record cannot hold it'
        )
    return GAP_RECORDED_TEMPLATE.format(kind=token)


def clean_merge_step_detail(action: str | None, merge_mechanism: str) -> str:
    """Render the clean-merge step detail from the facts the run actually recorded.

    Both axes are rendered as CLAUSES rather than interpolated raw: a raw
    ``merged via {merge_mechanism}`` reads as "this step merged it via the queue" and
    so claims for the queue path a merge this step never performed. An absent
    ``action`` is the merge-queue path, which never rebases — its clause says so
    rather than fabricating a rebase.
    """
    if action not in REBASE_CLAUSES:
        raise ValueError(f'--action must be one of rebased/noop or absent, got {action!r}')
    clause = MERGE_CLAUSES.get(str(merge_mechanism))
    if clause is None:
        raise ValueError(f'--merge-mechanism must be one of {sorted(MERGE_CLAUSES)}, got {merge_mechanism!r}')
    return CLEAN_MERGE_TEMPLATE.format(rebase_clause=REBASE_CLAUSES[action], merge_clause=clause)


def merge_consequence_text(final_merge_without_asking: bool) -> str:
    """Render the pre-enqueue sentence for the ``final_merge_without_asking`` value.

    The knob decides whether the question being asked is followed by ANOTHER one, so
    the option text has to say which it is. Generating it here — rather than
    authoring one sentence per call site — is what stops a site from rendering the
    text the other value would contradict.
    """
    return MERGE_CONSEQUENCE_WITHOUT_ASKING if final_merge_without_asking else MERGE_CONSEQUENCE_WITH_ASKING


def _checked_detail(detail: str) -> str:
    """Return ``detail`` or refuse it as over the declared ceiling.

    Measured on the RENDERED string, never on a template: the bound in
    ``branch-cleanup.md`` § "Length discipline" is a property of what is written to
    the step record.
    """
    if not detail:
        raise ValueError('the rendered step detail is empty')
    if len(detail) > MERGE_DISPLAY_DETAIL_MAX_CHARS:
        raise ValueError(
            f'the rendered step detail is {len(detail)} characters, over the '
            f'{MERGE_DISPLAY_DETAIL_MAX_CHARS}-character bound: {detail!r}'
        )
    return detail


#: The facts a ``branch-cleanup`` landed-merge record MUST carry. The verb refuses a
#: record missing any of them: a landed merge that does not say how it landed, that it
#: merged, and whether cleanup is owed is exactly the prose-only record the structured
#: facts replaced.
_REQUIRED_MERGE_FACTS: tuple[str, ...] = ('merge_mechanism', 'merge_state', 'cleanup_owed', 'work_performed')


def build_record_merge_args(
    *,
    plan_id: str,
    display_detail: str,
    facts: list[str],
    head_at_completion: str | None = None,
) -> list[str]:
    """Return the ``manage-status mark-step-done`` argument vector for Branch A/E.

    The FACT set is the caller's — this verb records the honest subset the branch
    observed, and does not invent one — while the DISPLAY DETAIL is derived here from
    those same facts. That split is the whole point of Branch A/E: the rendering is a
    function of what was recorded, so it cannot assert a rebase or a merge the record
    does not support.
    """
    args = [
        'mark-step-done',
        '--plan-id',
        plan_id,
        '--phase',
        HEAD_BINDING_PHASE,
        '--step',
        MERGE_STEP_ID,
        '--outcome',
        'done',
    ]
    for fact in facts:
        args += ['--fact', fact]
    args += ['--display-detail', display_detail]
    if head_at_completion:
        args += ['--head-at-completion', head_at_completion]
    return args


def _mark_step_done(argv: list[str]) -> dict[str, Any]:
    """Write the step record through the executor — the production mark-done seam."""
    return _run_verb(
        _MANAGE_STATUS_NOTATION,
        argv,
        silent_error='step_record_not_written',
        unparseable_error='step_record_not_written',
    )


#: The finalize step whose record ``record-merge`` writes, and therefore whose
#: ``records_facts`` declaration its ``--fact`` keys must satisfy.
_MERGE_RECORD_STEP = f'default:{MERGE_STEP_ID}'

_RECORDS_FACTS_KEY = 'records_facts'


def _declared_fact_keys(step: str = _MERGE_RECORD_STEP) -> tuple[set[str] | None, str | None]:
    """Return the fact keys ``step`` declares in its ``records_facts`` frontmatter.

    Reads the SAME population and frontmatter reader the head-dependence
    derivation uses, so there is no second parser to drift from the dispatcher's.

    Args:
        step: The step key whose declaration is wanted.

    Returns:
        ``(keys, None)`` on a successful read, or ``(None, reason)`` when the
        declaration could not be read.
    """
    try:
        import extension_discovery
        from _step_key_canonical import canonicalize_step_key
    except Exception as exc:  # an unimportable reader is a failed read, never a crash
        return None, f'the finalize-step population is not importable ({exc})'
    try:
        records, population_reason = _finalize_step_population()
    except Exception as exc:  # the population read itself can raise through its own imports
        return None, f'the finalize-step population could not be discovered ({exc})'
    if records is None:
        return None, population_reason or 'the finalize-step population could not be discovered'
    wanted = canonicalize_step_key(step)
    for record in records:
        if canonicalize_step_key(str(record.get('name', ''))) != wanted:
            continue
        doc_path = Path(str(record.get('path', '')))
        try:
            fields, unreadable = extension_discovery.read_frontmatter_fields_checked(doc_path, (_RECORDS_FACTS_KEY,))
        except Exception as exc:  # an unreadable declaration is a failed read, not a crash
            return None, f'{doc_path} could not be inspected ({exc})'
        if unreadable is not None:
            return None, unreadable
        declared = fields.get(_RECORDS_FACTS_KEY) or []
        if not isinstance(declared, (list, tuple)):
            return None, f'{doc_path} declares records_facts as {type(declared).__name__}, not a list'
        return {str(key) for key in declared}, None
    return None, f'{step} is not in the finalize-step population'


def _fact_map(facts: list[str], *, declared_keys: set[str] | None = None) -> dict[str, str]:
    """Parse ``KEY=VALUE`` fact tokens into a map, refusing a malformed or undeclared one.

    ``declared_keys`` is the step's own ``records_facts`` declaration. A key
    outside it is refused rather than written: the record would carry a fact no
    reader of that step knows, which is indistinguishable from a typo.
    """
    parsed: dict[str, str] = {}
    for fact in facts:
        key, separator, value = str(fact).partition('=')
        if not separator or not key.strip():
            raise ValueError(f'--fact expects KEY=VALUE, got {fact!r}')
        name = key.strip()
        if declared_keys is not None and name not in declared_keys:
            raise ValueError(
                f'--fact {name}=... is not a key {_MERGE_RECORD_STEP} declares in records_facts '
                f'({", ".join(sorted(declared_keys))})'
            )
        parsed[name] = value.strip()
    return parsed


def record_merge(
    plan_id: str,
    *,
    facts: list[str],
    grant_kind: str | None = None,
    head_at_completion: str | None = None,
    mark_done_runner: MarkDoneRunner | None = None,
) -> dict[str, Any]:
    """Write the ``branch-cleanup`` step record, wording included.

    A merge that proceeded past a reported gap MUST say so: Branch E replaces
    Branch A on exactly those paths, because Branch A's rendering describes an
    ordinary rebase-and-merge and reads like a passed gate. This function is the
    mechanism behind that rule — the doc keeps the specification, the script
    produces the string from the facts it was handed.

    Refusals are invocation-shaped (``refusal_category: invocation``): a malformed fact,
    a record missing ``merge_mechanism`` / ``merge_state`` / ``cleanup_owed`` /
    ``work_performed``, a ``merge_state`` other than ``merged``, an unknown mechanism or
    action (so no clause exists), an action contradicting its route — a queue record
    carrying one, or a direct record omitting the rebase facts every direct route
    observes — and an over-long rendering. Every rule binds BOTH renderings, so a
    granted record cannot smuggle in a fact the clean one would reject. Nothing is
    written in any of them.
    """

    def _refuse(error: str, message: str) -> dict[str, Any]:
        return {
            'status': 'error',
            'error': error,
            REFUSAL_CATEGORY_FIELD: INVOCATION_REFUSAL,
            'plan_id': plan_id,
            'step': MERGE_STEP_ID,
            'message': message,
        }

    declared_keys, declaration_reason = _declared_fact_keys()
    if declared_keys is None:
        return _refuse(
            'facts_declaration_unreadable',
            f'the fact declaration could not be read, so no fact can be checked against it: {declaration_reason}',
        )
    try:
        recorded = _fact_map(facts, declared_keys=declared_keys)
    except ValueError as exc:
        return _refuse('facts_malformed', str(exc))

    missing = [key for key in _REQUIRED_MERGE_FACTS if key not in recorded]
    if missing:
        return _refuse(
            'facts_incomplete',
            f'a landed-merge record must carry {", ".join(_REQUIRED_MERGE_FACTS)}; missing {", ".join(missing)}',
        )
    if recorded['merge_state'] != 'merged':
        return _refuse(
            'merge_state_not_landed',
            f'this verb records a LANDED merge, so merge_state must be merged; got {recorded["merge_state"]!r}',
        )
    # The VALUES, not only the keys: this verb records a landed merge whose cleanup is
    # complete, so a payload asserting otherwise would write a record that contradicts
    # itself (and whose clean wording claims a cleanup the facts deny). The doc fixes both
    # values at this site; enforcing them here is what makes that a mechanism.
    if recorded['cleanup_owed'] != 'false':
        return _refuse(
            'cleanup_owed_not_cleared',
            f'a landed-merge record for this step has its cleanup complete, so cleanup_owed must be '
            f'false; got {recorded["cleanup_owed"]!r}',
        )
    if recorded['work_performed'] != 'true':
        return _refuse(
            'work_performed_not_recorded',
            f'a landed-merge record did perform its work, so work_performed must be true; '
            f'got {recorded["work_performed"]!r}',
        )

    merge_mechanism = recorded['merge_mechanism']
    action = recorded.get('action')
    # Route/action coherence is checked for BOTH renderings: the facts a branch asks to
    # be recorded must be able to be true whichever wording it selects, so Branch E is
    # not exempt from them.
    if action is not None and merge_mechanism == 'merge_queue':
        return _refuse(
            'action_on_queue_route',
            'the merge-queue route never rebases, so an action fact would record a rebase this '
            'path cannot have performed',
        )
    if action is None and merge_mechanism == 'pr_safe_merge':
        # The mirror case, and the one that would render a FALSE clause: a direct merge
        # always reaches the rebase (the ``use_merge_queue == false`` path), so an absent
        # action would claim "rebase deferred to queue" on a path that never enqueued.
        # Refuse rather than narrate a rebase that did not happen.
        return _refuse(
            'action_required_on_direct_route',
            'a direct merge reached the rebase, so its record must carry the action and '
            'upstream_commit_count facts it observed',
        )
    if action is not None and 'upstream_commit_count' not in recorded:
        return _refuse(
            'upstream_count_required_with_action',
            'a recorded rebase action must carry the upstream_commit_count read from the same payload',
        )
    if action is None and 'upstream_commit_count' in recorded:
        # The mirror of the rule above: a count names a rebase, and a record with no
        # action performed none — the merge-queue route in particular never rebases.
        return _refuse(
            'upstream_count_without_action',
            'upstream_commit_count names a rebase this record did not perform; record it only '
            'alongside the action fact',
        )

    try:
        # The vocabulary is validated for BOTH renderings: an unknown mechanism or action
        # names no clause, so a granted record carrying one would be written unexamined.
        clean_detail = clean_merge_step_detail(action, merge_mechanism)
        display_detail = _checked_detail(merge_step_detail(grant_kind) if grant_kind is not None else clean_detail)
    except ValueError as exc:
        return _refuse('display_detail_invalid', str(exc))

    args = build_record_merge_args(
        plan_id=plan_id,
        display_detail=display_detail,
        facts=list(facts),
        head_at_completion=head_at_completion,
    )
    payload = (mark_done_runner or _mark_step_done)(args)
    return {**payload, 'display_detail': display_detail, 'merge_authorization_kind': grant_kind}


def _invocation_refusal(
    plan_id: str,
    route: str,
    *,
    strategy: str | None,
    delete_branch: bool,
    admin_merge_on_stuck_state: bool,
    conflict_merge_route: str | None = None,
) -> dict[str, Any] | None:
    """Refuse an invocation whose flags do not fit its route, before any check runs.

    Every refusal is built by one constructor that stamps
    ``refusal_category: invocation``, so any refusal code this function gains
    carries the category without its consumers having to name the new code.
    """

    def _refuse(error: str, message: str) -> dict[str, Any]:
        return {
            'status': 'error',
            'error': error,
            REFUSAL_CATEGORY_FIELD: INVOCATION_REFUSAL,
            'plan_id': plan_id,
            'route': route,
            'dispatched': False,
            'message': message,
        }

    if route not in ROUTES:
        return _refuse('unknown_route', f'--route must be one of {list(ROUTES)}, got {route!r}')
    if conflict_merge_route is not None:
        if conflict_merge_route not in (*ROUTES, MERGE_ROUTE_STOP):
            return _refuse(
                'unknown_conflict_merge_route',
                f'--conflict-merge-route must be one of {[*ROUTES, MERGE_ROUTE_STOP]}, got {conflict_merge_route!r}',
            )
        if conflict_merge_route == MERGE_ROUTE_STOP or conflict_merge_route != route:
            return _refuse(
                'route_contradicts_conflict_gate',
                (
                    f'--route {route!r} contradicts the conflict gate outcome '
                    f'{conflict_merge_route!r}; the conflict gate forbids that route and nothing was dispatched'
                ),
            )
    if route == 'safe-merge' and not strategy:
        return _refuse(
            'strategy_required',
            'the safe-merge route requires --strategy; nothing was checked and nothing was merged',
        )
    if route == 'merge-queue' and (strategy or delete_branch or admin_merge_on_stuck_state):
        return _refuse(
            'flag_not_applicable_to_route',
            '--strategy, --delete-branch and --admin-merge-on-stuck-state apply to the safe-merge '
            'route only; the merge-queue enqueue takes the PR number alone and the platform owns '
            'the merge method and the head-branch deletion. Nothing was checked and nothing was merged',
        )
    return None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def _findings_refusal(plan_id: str, findings_check: FindingsCheck | None) -> dict[str, Any] | None:
    """Return the refusal for a store that is not proven clean, or ``None``.

    One evaluator for both readings the dispatch performs — before the participation
    chain and again after it — so the two can never grade the same store differently.
    """
    verdict = (findings_check or _check_findings)(plan_id)
    if verdict.get('status') != 'success':
        # blocking_findings_present, query_failed, or any other refusal the
        # verdict source returns: the payload travels verbatim, nothing merges.
        # The invocation category is never forwarded — the store WAS read here.
        store_refusal = {k: v for k, v in verdict.items() if k != REFUSAL_CATEGORY_FIELD}
        return {**store_refusal, 'dispatched': False}
    if verdict.get('blocking_count') != 0:
        # A success envelope that does not carry a measured zero is not a clean
        # store. Fail closed rather than read an absent count as zero.
        return {
            'status': 'error',
            'error': 'findings_verdict_unrecognised',
            'plan_id': plan_id,
            'phase': FINDINGS_PHASE,
            'blocking_count': verdict.get('blocking_count'),
            'dispatched': False,
            'message': (
                'findings-check returned status: success without blocking_count: 0, so the store '
                'was not proven clean; refusing to merge'
            ),
        }
    return None


def _merge_lock_holder_read() -> dict[str, Any]:
    """Ask the lock module's own reader who holds the cross-plan merge mutex.

    ``merge_lock`` lives in another skill's script directory, so the import is
    LAZY and guarded: an executor that cannot load it proves nothing about who
    holds the lock, and a read that raises proves nothing either. Both answer
    ``unreadable``, which the gate refuses on — never a pass, and never a crash on
    the merge path.
    """
    try:
        import merge_lock
    except Exception as exc:  # any import failure is an unreadable lock, not a free one
        return {'state': 'unreadable', 'holder': None, 'error': f'merge_lock module unreadable: {exc}'}
    try:
        return dict(merge_lock.read_lock_holder())
    except Exception as exc:  # any read fault is an unreadable lock, not a held one
        return {'state': 'unreadable', 'holder': None, 'error': f'merge-lock holder read failed: {exc}'}


def _merge_lock_refusal(plan_id: str) -> dict[str, Any] | None:
    """Refuse a merge this plan cannot prove it may issue, or ``None``.

    The merge dispatch is the one site that advances a tree to the base branch, and
    the cross-plan merge mutex exists to serialize exactly that. Until this check
    ran, the only reader of the mutex's admission result was prose in
    ``branch-cleanup.md``, so a run that chained the enqueue after an
    ``admission: blocked`` answer merged anyway.

    The holder is read through ``merge_lock``'s own reader — the gate never
    re-derives the lock file's shape. A lock held by another plan, an absent lock
    and an unreadable lock are three distinct refusals under one code, told apart
    by the ``holder`` field (``{plan_id}`` / ``none`` / ``unreadable``), and the
    last two fail closed.
    """
    read = _merge_lock_holder_read()
    state = read.get('state')
    if state == 'held' and read.get('holder') == plan_id:
        return None
    if state == 'held':
        holder = str(read.get('holder') or 'unreadable')
        detail = f'the cross-plan merge mutex is held by {holder}'
    elif state == 'absent':
        holder = 'none'
        detail = 'no merge-lock file exists'
    else:
        holder = 'unreadable'
        detail = f'the merge-lock file could not be read ({read.get("error") or "unknown read fault"})'
    return {
        'status': 'error',
        'error': MERGE_LOCK_NOT_HELD,
        'plan_id': plan_id,
        'holder': holder,
        'dispatched': False,
        'remedy': 'merge_lock acquire, then read admission',
        'message': (
            f'{detail}, so this plan does not provably hold it and nothing was dispatched. '
            f'Run `merge_lock acquire --plan-id {plan_id}` and merge only on '
            '`admission: admitted`.'
        ),
    }


def merge(
    plan_id: str,
    *,
    route: str,
    pr_number: int,
    project_dir: str,
    strategy: str | None = None,
    delete_branch: bool = False,
    admin_merge_on_stuck_state: bool = False,
    conflict_merge_route: str | None = None,
    findings_check: FindingsCheck | None = None,
    merge_runner: MergeRunner | None = None,
    status_reader: StatusReader | None = None,
    head_reader: HeadReader | None = None,
    participation_check: ParticipationCheck | None = None,
    authorization_check: AuthorizationCheck | None = None,
    head_dependence_reader: HeadDependenceReader | None = None,
    classifier: ClassifierRunner | None = None,
    step_sequence_check: StepSequenceCheck | None = None,
) -> dict[str, Any]:
    """Issue the routed merge verb only when every pre-merge invariant is proven.

    Seven invariants, in this order: the invocation fits its route, this plan
    provably holds the cross-plan merge mutex, the finalize step sequence below this
    step is complete, the blocking-findings store is clean (on both readings), the
    merge candidate is the HEAD the head-dependent gates validated, the head of the
    pull request is that same local HEAD (:func:`_pr_head_refusal`), and every
    required reviewer's participation is proven — that last invariant also refuses while a
    decided answer filed for another pull request has never reached it (see
    :func:`_participation_verdict`). The mutex proof runs before every
    other read, so a caller that does not hold the mutex is named without paying for
    a store query or a provider fetch; the step-sequence sweep follows it because it
    is a local read with a local remedy.

    Args:
        plan_id: Plan whose ``6-finalize`` findings store is evaluated. Not
            forwarded to the CI router.
        route: ``safe-merge`` or ``merge-queue`` (see :data:`ROUTES`).
        pr_number: PR to merge or enqueue.
        project_dir: Working tree the ``ci`` router binds to.
        strategy: ``safe-merge`` strategy; required on that route only.
        delete_branch: ``safe-merge`` pass-through.
        admin_merge_on_stuck_state: ``safe-merge`` pass-through.
        findings_check: Optional seam in place of :func:`_check_findings`.
            Signature: ``(plan_id) -> dict``.
        merge_runner: Optional seam in place of :func:`_run_ci`. Signature:
            ``(ci_args) -> dict``.
        participation_check: Optional seam in place of :func:`_check_participation`.
            Signature: ``(plan_id, pr_number) -> dict``.
        authorization_check: Optional seam in place of
            :func:`_read_merge_authorization`. Signature:
            ``(plan_id, head) -> dict``.
        head_dependence_reader: Optional seam in place of
            :func:`_head_dependence`. Signature:
            ``(step) -> (is_head_dependent, unresolved_reason)``.
        classifier: Optional seam in place of
            :func:`_classify_verdict_currency`. Signature:
            ``(step, project_dir, recorded_sha) -> dict``.
        step_sequence_check: Optional seam in place of
            :func:`_step_sequence_refusal`. Signature:
            ``(plan_id) -> dict | None`` (``None`` admits the sequence).

    Returns:
        The refusal payload plus ``dispatched: false``, or the routed verb's
        payload plus ``findings_gate: clean``, ``participation_gate`` (``complete``
        or ``authorized``) and ``dispatched: true``. An admitted head binding also
        names what it did not validate: ``waived_steps`` (honoured at this
        candidate), ``unconsulted_stamps`` (undeclared records, never refused) and
        ``head_dependence_fallback`` (declarations that could not be derived).
    """
    refusal = _invocation_refusal(
        plan_id,
        route,
        strategy=strategy,
        delete_branch=delete_branch,
        admin_merge_on_stuck_state=admin_merge_on_stuck_state,
        conflict_merge_route=conflict_merge_route,
    )
    if refusal is not None:
        return refusal

    # The mutex proof: the dispatch is legal only for the plan that owns the
    # serializer. Asked first, before the store query and long before the
    # participation fetch, so a caller that does not hold the mutex is named
    # without paying for a provider read.
    refusal_from_lock = _merge_lock_refusal(plan_id)
    if refusal_from_lock is not None:
        return refusal_from_lock

    # The finalize-step sequence: a manifest step ordered BEFORE this one that never
    # ran is not a gap any later gate can see. The per-dispatch post-guard watched
    # only the steps this session dispatched, and the end-of-phase
    # ``phase_steps_complete`` handshake fires at the phase transition — after the
    # merge and the worktree removal. Asked here, before the store query and the
    # provider fetch, because it is a local read whose refusal names the remedy
    # (return control to the dispatcher) without paying for either.
    refusal_from_sequence = (step_sequence_check or _step_sequence_refusal)(plan_id)
    if refusal_from_sequence is not None:
        return refusal_from_sequence

    refusal_from_store = _findings_refusal(plan_id, findings_check)
    if refusal_from_store is not None:
        return refusal_from_store

    # Head binding: the merge candidate must be the tree the head-dependent gates
    # validated. Runs before the participation gate because it is the cheaper verdict,
    # so a tree the gates never saw is named without paying for a provider read.
    #
    # The HEAD is resolved ONCE here and handed to the head-binding check through a
    # constant reader, because the participation gate below needs the same SHA for
    # its HEAD-bound authorization lookup: two independent resolutions could read two
    # different trees on a branch that moves between them, and an authorization
    # checked against a different tree than the one bound is exactly the unbound
    # consent the HEAD binding exists to remove.
    head = (head_reader or _resolve_local_head)(project_dir)
    head_refusal, head_evidence = _head_binding_refusal(
        plan_id,
        project_dir,
        status_reader=status_reader,
        head_reader=lambda _project_dir: head,
        head_dependence_reader=head_dependence_reader,
        classifier=classifier,
    )
    if head_refusal is not None:
        return head_refusal

    # Participation: a clean store says nothing about whether a required reviewer
    # ever saw this tree. The barrier asks that question too, but a run that skips
    # the barrier step skips it — so the merge dispatch asks it itself.
    participation = _participation_verdict(
        plan_id,
        pr_number,
        project_dir,
        head=head,
        participation_check=participation_check,
        authorization_check=authorization_check,
    )
    # The pull request must be at the head every check above read. Asked before the
    # participation refusal, so a pull request that moved is named as that and not as
    # the review gap its stale reviews would otherwise look like.
    refusal_from_pr_head = _pr_head_refusal(plan_id, pr_number, route, project_dir, head, participation)
    if refusal_from_pr_head is not None:
        return refusal_from_pr_head
    if not participation['allowed']:
        return _participation_refusal(plan_id, head, participation)

    # ⚠ The participation chain RUNS THE PROVIDER PRODUCER, and that producer files
    # ``pr-comment`` findings for comments it has not seen before. A comment that
    # landed between the store gate above and this read is therefore now IN the store,
    # and the gate that ran first never saw it. Re-read the store here, so the merge
    # dispatch remains the latest point a pending finding can stop the merge: without
    # this second read the producer would quietly widen the window the gate exists to
    # close. The read is a local store query, not a second provider call.
    refusal_after_participation = _findings_refusal(plan_id, findings_check)
    if refusal_after_participation is not None:
        return refusal_after_participation

    ci_args = build_merge_args(
        route,
        project_dir=project_dir,
        pr_number=pr_number,
        strategy=strategy,
        delete_branch=delete_branch,
        admin_merge_on_stuck_state=admin_merge_on_stuck_state,
    )
    payload = (merge_runner or _run_ci)(ci_args)
    result: dict[str, Any] = {
        **payload,
        'findings_gate': 'clean',
        'participation_gate': 'complete' if participation['authorization_kind'] is None else 'authorized',
        'dispatched': True,
    }
    if participation['authorization_kind'] is not None:
        result['merge_authorization_kind'] = participation['authorization_kind']
        result['merge_authorization_gap'] = REVIEW_BARRIER_GAP_CLASS
        result['merge_authorization_covered_finding_ids'] = list(
            participation.get('authorization_covered_finding_ids') or []
        )
        result['unproven_bots'] = participation['unproven_bots']
    # The provenance disclosure travels with a CLEAN participation verdict too, so a
    # reader of the merge record sees that the plan's store also holds findings filed
    # for earlier pull requests. It is a disclosure, never a gate input.
    if participation.get('foreign_stored_findings'):
        result['foreign_stored_findings'] = participation['foreign_stored_findings']
        result['foreign_stored_finding_ids'] = participation['foreign_stored_finding_ids']
    # An unanswered foreign finding is what the authorization covered, so the record
    # names the rows rather than leaving the gap to the reader's memory of the prompt.
    if participation.get('foreign_unanswered_finding_ids'):
        result['foreign_unanswered_finding_ids'] = participation['foreign_unanswered_finding_ids']
    # The head binding ADMITTED this candidate; name what it did not validate, so
    # a waived step is distinguishable from a validated one at the record site.
    if head_evidence['waived_steps']:
        result['waived_steps'] = head_evidence['waived_steps']
    if head_evidence['unconsulted_stamps']:
        result['unconsulted_stamps'] = head_evidence['unconsulted_stamps']
    if head_evidence['head_dependence_fallback']:
        result['head_dependence_fallback'] = head_evidence['head_dependence_fallback']
    if head_evidence.get('status_read_fault'):
        result['status_read_fault'] = head_evidence['status_read_fault']
    return result


# ---------------------------------------------------------------------------
# CLI surface
# ---------------------------------------------------------------------------


def cmd_merge(args: argparse.Namespace) -> int:
    """CLI wrapper around :func:`merge` — emits TOON and exits 0 on every outcome."""
    result = merge(
        args.plan_id,
        route=args.route,
        pr_number=args.pr_number,
        project_dir=args.project_dir,
        strategy=args.strategy,
        delete_branch=args.delete_branch,
        admin_merge_on_stuck_state=args.admin_merge_on_stuck_state,
        conflict_merge_route=args.conflict_merge_route,
    )
    print(serialize_toon(result))
    return 0


def cmd_record_merge(args: argparse.Namespace) -> int:
    """CLI wrapper around :func:`record_merge` — emits TOON and exits 0 on every outcome."""
    result = record_merge(
        args.plan_id,
        facts=list(args.facts or []),
        grant_kind=args.grant_kind,
        head_at_completion=args.head_at_completion,
    )
    print(serialize_toon(result))
    return 0


def cmd_consequence_text(args: argparse.Namespace) -> int:
    """CLI wrapper around :func:`merge_consequence_text` — emits the sentence as TOON."""
    final_merge_without_asking = args.final_merge_without_asking == 'true'
    print(
        serialize_toon(
            {
                'status': 'success',
                'final_merge_without_asking': final_merge_without_asking,
                'text': merge_consequence_text(final_merge_without_asking),
            }
        )
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse parser with the merge-dispatch subcommands."""
    parser = argparse.ArgumentParser(
        description=(
            'Evaluate the blocking-findings, merge-mutex ownership, finalize-step-sequence, '
            'head-binding, pull-request-head and required-bot participation invariants and, only when '
            'every one is proven, issue the routed merge verb (ci pr safe-merge or ci pr merge-queue). Also '
            'renders and writes the merge path wording the pre-merge questions and the '
            'step record carry.'
        ),
        allow_abbrev=False,
    )
    sub = parser.add_subparsers(dest='command_name', required=True)
    merge_parser = sub.add_parser(
        'merge',
        help=(
            'Gate the merge dispatch on a held mutex, a complete step sequence, a clean store, '
            'a gated head, a pull request at that head and proven participation'
        ),
        allow_abbrev=False,
    )
    merge_parser.add_argument('--plan-id', required=True, dest='plan_id', help='Plan identifier')
    merge_parser.add_argument('--pr-number', required=True, type=int, dest='pr_number', help='PR number')
    merge_parser.add_argument(
        '--route',
        required=True,
        choices=ROUTES,
        help='Merge verb to dispatch on a clean store: safe-merge (immediate) or merge-queue (enqueue)',
    )
    merge_parser.add_argument(
        '--conflict-merge-route',
        default=None,
        dest='conflict_merge_route',
        help=(
            'The conflict gate merge_route outcome (safe-merge, merge-queue or stop); when supplied, '
            '--route must equal it and a stop outcome refuses the dispatch'
        ),
    )
    merge_parser.add_argument(
        '--project-dir',
        required=True,
        dest='project_dir',
        help='Working tree the ci router binds to (forwarded as the router-level --project-dir)',
    )
    merge_parser.add_argument(
        '--strategy',
        choices=STRATEGIES,
        default=None,
        help='safe-merge route only (required there): merge strategy forwarded to ci pr safe-merge',
    )
    merge_parser.add_argument(
        '--delete-branch',
        action='store_true',
        dest='delete_branch',
        help='safe-merge route only: forwarded to ci pr safe-merge',
    )
    merge_parser.add_argument(
        '--admin-merge-on-stuck-state',
        action='store_true',
        dest='admin_merge_on_stuck_state',
        help='safe-merge route only: forwarded to ci pr safe-merge',
    )
    merge_parser.set_defaults(func=cmd_merge)

    record_parser = sub.add_parser(
        'record-merge',
        help='Write the branch-cleanup step record, naming an authorization when one was relied on',
        allow_abbrev=False,
    )
    record_parser.add_argument('--plan-id', required=True, dest='plan_id', help='Plan identifier')
    record_parser.add_argument(
        '--fact',
        action='append',
        default=None,
        dest='facts',
        metavar='KEY=VALUE',
        help='A structured step fact to record, repeatable; the mandatory set is '
        'merge_mechanism / merge_state / cleanup_owed / work_performed',
    )
    record_parser.add_argument(
        '--grant-kind',
        default=None,
        dest='grant_kind',
        help='The merge authorization kind actually relied on; renders the gap-bearing detail',
    )
    record_parser.add_argument(
        '--head-at-completion',
        default=None,
        dest='head_at_completion',
        help='Forwarded to mark-step-done; omitted when this step is not head-dependent',
    )
    record_parser.set_defaults(func=cmd_record_merge)

    consequence_parser = sub.add_parser(
        'consequence-text',
        help='Render the pre-enqueue option sentence from the final_merge_without_asking knob',
        allow_abbrev=False,
    )
    consequence_parser.add_argument(
        '--final-merge-without-asking',
        required=True,
        choices=['true', 'false'],
        dest='final_merge_without_asking',
        help='The resolved final_merge_without_asking value the sentence must describe',
    )
    consequence_parser.set_defaults(func=cmd_consequence_text)
    return parser


def main() -> int:
    """Parse args and dispatch to the selected subcommand handler."""
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == '__main__':
    sys.exit(main())


__all__ = [
    'CLEAN_MERGE_TEMPLATE',
    'FINDINGS_PHASE',
    'GAP_RECORDED_TEMPLATE',
    'INVOCATION_REFUSAL',
    'MERGE_CONSEQUENCE_WITHOUT_ASKING',
    'MERGE_CONSEQUENCE_WITH_ASKING',
    'MERGE_DISPLAY_DETAIL_MAX_CHARS',
    'MERGE_EARLIER_STEP_UNRECORDED',
    'MERGE_PARTICIPATION_UNPROVEN',
    'REFUSAL_CATEGORY_FIELD',
    'REVIEW_BARRIER_GAP_CLASS',
    'ROUTES',
    'STRATEGIES',
    'build_merge_args',
    'build_record_merge_args',
    'clean_merge_step_detail',
    'merge',
    'merge_consequence_text',
    'merge_step_detail',
    'record_merge',
]
