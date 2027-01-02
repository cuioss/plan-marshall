#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
halt state handlers for manage-status.

A **halt** is the record that a dispatch guard or a step gate ended a phase step
without a completion: the post-dispatch completion guard recording
``outcome: failed`` for a leaf that returned without a terminal record, a step's
own ``mark-step-done --outcome failed``, or an ``escalate_ask`` return that
hands the decision to the operator. The record lives in
``status.metadata.halts[phase][step]`` beside ``phase_steps`` — and beside it
deliberately, NOT inside it: a halt is the step's CONTROL state (why the step
stopped and what may follow), while ``phase_steps`` is the roster the
``phase_steps_complete`` handshake counts. Writing a halt into ``phase_steps``
would make a step look fired-terminally when it had only stopped.

The record shape is::

    halts[phase][step] = {
        "outcome":      "failed" | "halted",
        "reason":       "<why the step stopped>",
        "escalate_ask": true | false,
        "recorded_at":  "<iso-8601 UTC>",
        "options":      ["<option label>", ...],   # present only on an escalated halt
        "answer":       null | {
            "selected":      "<offered option label>",
            "answered_at":   "<iso>",
            "answered_by":   "main" | "leaf" | "unknown",
            # Written by ``mark-step-done``, not by ``halt answer``: the refusal an
            # override spent this answer on. A fresh answer clears it.
            "consumed":      null | {"refused": "<refusal code>", "worktree_sha": "<tree or null>"},
        },
    }

``outcome`` is the two-value halt vocabulary, distinct from
:data:`_cmd_mark_step.VALID_OUTCOMES` because ``halted`` is not a step outcome
this skill records — it names a stop that produced no phase-steps write at all
(an ``escalate_ask`` return, or a harness cancellation).

Every read and write canonicalizes the step key through the shared
``canonicalize_step_key`` resolver, the same one ``mark-step-done`` uses, so a halt
recorded under one spelling is found by the other and the escalation guard cannot
miss a record because the two sides disagreed about the key. A stored entry that
is not a mapping reads as :data:`MALFORMED` rather than as "no halt": the two are
different facts, and only the second may admit a resolution.

Three verbs, and three seams the rest of the tree consumes:

* ``record`` — the dispatch guard or step gate writes the halt. A new record
  REPLACES the previous one, except that a halt whose operator escalation is
  still unanswered is protected: replacing it would erase a decision the operator
  has not made yet, so it is refused with ``escalation_open`` unless the caller
  passes ``--replace-escalation``. An escalated halt MUST name the options the
  operator will be offered (``--option``); without them the answer verb could not
  tell the operator's choice from a sentence the caller wrote.
* ``answer`` — records the operator's selected option on an ``escalate_ask``
  halt, matched against the offered labels. This is the ONLY writer of ``answer``,
  and it refuses a halt that raised no escalation: an answer to a question nobody
  asked would read as consent for a decision the operator never saw.
* ``read`` — reports one halt record, or every record in the plan.
* :func:`record_halt` — the write seam ``mark-step-done`` uses to record the
  ``failed`` halt its own outcome IS, so the store is not blind on that path.
* :func:`unanswered_escalation` — the read seam ``mark-step-done`` and the
  phase-6-finalize continuation check consume. A halt whose ``escalate_ask`` is
  true and whose ``answer`` is null is an operator decision that has not been
  made yet; a malformed record is reported here too, so it refuses rather than
  admits.

**Why the store exists.** A strategist reading only prose could record
``failed``, log "halted", and then improvise a recovery the workflow does not
name — the observed failure this seam closes. Persisting the halt makes the
stop a fact, and :func:`unanswered_escalation` makes the escalation a gate:
``mark-step-done`` refuses a resolution recorded over an unanswered escalation
(``error: escalation_unanswered``), so no step can be marked complete on the
strength of a decision the operator never made.

Every verb exits 0 on every verdict — the verdict travels in the TOON per this
skill's output contract. A non-zero exit is reserved for a genuine crash.
"""

import argparse
import re
from typing import Any

from _status_core import require_status, write_status
from _step_key_canonical import canonicalize_step_key
from file_ops import now_utc_iso

#: The metadata key holding the halt store, beside ``phase_steps``.
HALTS_KEY = 'halts'

#: The two halt outcomes. Deliberately NOT ``_cmd_mark_step.VALID_OUTCOMES``:
#: ``halted`` names a stop that produced no phase-steps record, so importing the
#: step-outcome vocabulary here would admit values this store cannot mean.
HALT_OUTCOMES: tuple[str, ...] = ('failed', 'halted')

#: The step outcome that is an operator RESOLUTION — a claim the step is
#: finished. ``failed`` and ``loop_back`` are progress, not resolution, so they
#: never consult an open escalation.
RESOLUTION_OUTCOMES: tuple[str, ...] = ('done', 'skipped')

#: The marker a stored-but-unreadable halt entry carries. It is deliberately a
#: VALUE rather than ``None``: a store nobody can read must not read as "no halt",
#: which is the difference between a failed read and a clean bill of health.
MALFORMED: dict[str, Any] = {'malformed': True}

#: The answer's ``answered_by`` dispatch-context vocabulary. ``main`` is a
#: main-context answer, ``leaf`` a dispatched-leaf answer, and ``unknown`` the
#: honest value when the platform-runtime seam cannot place the caller.
ANSWERED_BY_MAIN = 'main'
ANSWERED_BY_LEAF = 'leaf'
ANSWERED_BY_UNKNOWN = 'unknown'
ANSWERED_BY_VALUES: tuple[str, ...] = (ANSWERED_BY_MAIN, ANSWERED_BY_LEAF, ANSWERED_BY_UNKNOWN)

#: What every gate that rests on a recorded answer reports when it admits an
#: ``unknown`` source.
UNKNOWN_SOURCE_WARNING = (
    'the recorded halt answer has answered_by=unknown: the platform-runtime seam '
    'cannot distinguish a leaf from the main context, so this gate cannot enforce '
    'that the answer came from the operator'
)


def dispatch_context_from_seam() -> str:
    """Return the dispatch context the platform-runtime seam declares.

    The seam exposes no operation or runtime signal that distinguishes a
    dispatched leaf from the main context for a script call: ``runtime-info``
    reports harness/model/effort, not dispatch context, and the seam's only
    sub-agent identity reader (``pretooluse_gate.sub_agent_identity``) reads a
    Claude PreToolUse hook payload an ordinary script invocation never carries.
    ``unknown`` is therefore the declared source of the value — never a guess of
    ``main`` — and the halt gate reports that it cannot enforce it. A seam that
    later answers replaces this one reader.
    """
    return ANSWERED_BY_UNKNOWN


def halt_answer_context(status: dict[str, Any], phase: str, step: str) -> dict[str, Any] | None:
    """Classify the recorded answer's dispatch context for the halt gate.

    Returns ``None`` when there is no recorded answer to an escalation (no halt,
    an escalation that was never raised, an unanswered escalation, or an
    unreadable record — each owned by its own gate). Otherwise returns
    ``{'answered_by': value, 'state': main|leaf|unknown|unreadable}``. An answer
    recorded before the field existed reads as ``unknown``, never as ``main``; a
    present value that is not one of :data:`ANSWERED_BY_VALUES` is
    ``unreadable``.
    """
    record = read_halt_record(status, phase, step)
    if not isinstance(record, dict) or record.get('malformed') or not record.get('escalate_ask'):
        return None
    answer = record.get('answer')
    if not isinstance(answer, dict):
        return None
    if 'answered_by' not in answer:
        return {'answered_by': ANSWERED_BY_UNKNOWN, 'state': 'unknown', 'legacy': True}
    raw = answer.get('answered_by')
    if isinstance(raw, str):
        token = raw.strip().lower()
        if token in ANSWERED_BY_VALUES:
            return {'answered_by': token, 'state': token}
    return {'answered_by': raw, 'state': 'unreadable'}


def _phase_entry(status: dict[str, Any], phase: str, *, create: bool) -> dict[str, Any]:
    """Return ``metadata.halts[phase]``, creating it only when asked."""
    metadata = status.get('metadata')
    if not isinstance(metadata, dict):
        if not create:
            return {}
        metadata = {}
        status['metadata'] = metadata
    halts = metadata.get(HALTS_KEY)
    if not isinstance(halts, dict):
        if not create:
            return {}
        halts = {}
        metadata[HALTS_KEY] = halts
    entry = halts.get(phase)
    if not isinstance(entry, dict):
        if not create:
            return {}
        entry = {}
        halts[phase] = entry
    return entry


def read_halt_record(status: dict[str, Any], phase: str, step: str) -> dict[str, Any] | None:
    """Return the halt record for ``(phase, step)``, or ``None`` when absent.

    The step is canonicalized on read exactly as ``mark-step-done`` canonicalizes
    it on write, so a halt recorded under ``default:create-pr`` is found by a
    caller asking for ``create-pr`` — and, more importantly, the escalation guard
    cannot miss an escalation because the two sides spelled the key differently.

    A container or record that is PRESENT but not a mapping returns
    :data:`MALFORMED` rather than ``None``, at every level: ``metadata.halts``,
    ``halts[phase]`` and the step entry itself. "The record is there and cannot be
    read" is a different fact from "no halt was ever recorded", and collapsing the
    first into the second would let a corrupted store admit a resolution — at
    whichever level the corruption sits.
    """
    if not isinstance(status, dict):
        return None
    metadata = status.get('metadata')
    if isinstance(metadata, dict) and HALTS_KEY in metadata:
        store = metadata.get(HALTS_KEY)
        if not isinstance(store, dict):
            return dict(MALFORMED)
        if phase in store and not isinstance(store.get(phase), dict):
            return dict(MALFORMED)
    phase_entry = _phase_entry(status, phase, create=False)
    key = canonicalize_step_key(step) if step else step
    if key not in phase_entry and step in phase_entry:
        key = step
    if key not in phase_entry:
        return None
    record = phase_entry[key]
    return record if isinstance(record, dict) else dict(MALFORMED)


def unanswered_escalation(status: dict[str, Any], phase: str, step: str) -> dict[str, Any] | None:
    """Return the halt record when it escalated and no operator answer is logged.

    This is the read seam every resolution path consumes. ``None`` means either
    there is no halt, the halt raised no escalation, or the escalation has been
    answered — all three are states in which a resolution may be recorded. A
    record that cannot be READ (:data:`MALFORMED`) is returned as an escalation
    the caller must refuse on: a store nobody can parse must not admit a
    resolution, and reporting it as "no halt" would do exactly that.
    """
    record = read_halt_record(status, phase, step)
    if record is None:
        return None
    if record.get('malformed'):
        return record
    if not record.get('escalate_ask'):
        return None
    if isinstance(record.get('answer'), dict):
        return None
    return record


def record_halt(
    status: dict[str, Any],
    phase: str,
    step: str,
    *,
    outcome: str,
    reason: str,
    escalate_ask: bool = False,
    options: list[str] | None = None,
) -> dict[str, Any]:
    """Write one halt into ``status`` in place; the caller persists it.

    Split from :func:`cmd_halt_record` so the OTHER writer of a halt — the
    ``mark-step-done --outcome failed`` path, whose outcome the roster calls a
    halt — records it through the same shape instead of leaving the store blind on
    that path. The step is canonicalized exactly as the read seam canonicalizes
    it, so the two sides of the lookup cannot disagree about the key.
    """
    phase_entry = _phase_entry(status, phase, create=True)
    key = canonicalize_step_key(step) if step else step
    previous = phase_entry.get(key) if isinstance(phase_entry.get(key), dict) else None
    record: dict[str, Any] = {
        'outcome': outcome,
        'reason': reason,
        'escalate_ask': escalate_ask,
        'recorded_at': now_utc_iso(),
        'answer': None,
    }
    if options:
        record['options'] = list(options)
    phase_entry[key] = record
    return {'record': record, 'previous': previous, 'key': key}


def _invalid(plan_id: str, message: str) -> dict[str, Any]:
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': 'invalid_argument',
        'message': message,
    }


_WHITESPACE_RE = re.compile(r'\s+')


def _normalize(text: str) -> str:
    """Normalize an answer or option label for matching: case-folded, space-collapsed.

    Labels reach the caller through a prompt UI, so an answer may differ in case
    or in the exact run of spaces. Nothing else is normalized: a paraphrase is
    NOT the option, and matching one would record a decision in the caller's words.
    """
    return _WHITESPACE_RE.sub(' ', text).strip().casefold()


def cmd_halt_record(args: argparse.Namespace) -> dict[str, Any] | None:
    """Persist a halt for one phase step, replacing any previous halt."""
    status = require_status(args)
    if status is None:
        return None

    phase = args.phase
    step = args.step
    outcome = args.outcome
    reason = (args.reason or '').strip()
    escalate = bool(getattr(args, 'escalate_ask', False))
    options = [str(option).strip() for option in (getattr(args, 'option', None) or []) if str(option).strip()]
    if not phase or not step:
        return _invalid(args.plan_id, '--phase and --step are required and must be non-empty')
    if outcome not in HALT_OUTCOMES:
        return _invalid(args.plan_id, f'--outcome must be one of {list(HALT_OUTCOMES)}, got: {outcome!r}')
    if not reason:
        return _invalid(
            args.plan_id,
            '--reason is required and must be non-empty: a halt nobody can explain is '
            'indistinguishable from an ordinary skip',
        )
    if escalate and not options:
        return _invalid(
            args.plan_id,
            '--escalate-ask requires at least one --option naming an option the operator will be '
            'offered. Without the offered labels, `halt answer --selected` could not tell the '
            "operator's choice from a sentence the caller wrote.",
        )
    if not escalate and options:
        return _invalid(
            args.plan_id,
            '--option is meaningful only beside --escalate-ask: a halt that asks nothing offers no '
            'options, and recording them would describe a question nobody was asked.',
        )

    existing = read_halt_record(status, phase, step)
    if (
        existing is not None
        and not existing.get('malformed')
        and existing.get('escalate_ask')
        and not isinstance(existing.get('answer'), dict)
        and not bool(getattr(args, 'replace_escalation', False))
    ):
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'escalation_open',
            'phase': phase,
            'step': step,
            'halt_outcome': existing.get('outcome'),
            'message': (
                f'Step {step!r} in phase {phase!r} already carries an unanswered operator '
                'escalation, and replacing it would erase the decision the operator has not made '
                'yet. Leave it standing and stop, or — on the operator\u2019s instruction — pass '
                '--replace-escalation with the reason that makes the replacement legitimate.'
            ),
        }

    written = record_halt(
        status,
        phase,
        step,
        outcome=outcome,
        reason=reason,
        escalate_ask=escalate,
        options=options,
    )
    record = written['record']
    previous = written['previous']
    write_status(args.plan_id, status)

    result: dict[str, Any] = {
        'status': 'success',
        'plan_id': args.plan_id,
        'phase': phase,
        'step': written['key'],
        'halted': True,
        'outcome': outcome,
        'reason': reason,
        'escalate_ask': record['escalate_ask'],
        'options': record.get('options', []),
        'recorded_at': record['recorded_at'],
    }
    if previous is not None:
        result['previous_outcome'] = previous.get('outcome')
    return result


def cmd_halt_answer(args: argparse.Namespace) -> dict[str, Any] | None:
    """Record the operator's selected option on an escalated halt."""
    status = require_status(args)
    if status is None:
        return None

    phase = args.phase
    step = args.step
    selected = (args.selected or '').strip()
    if not phase or not step:
        return _invalid(args.plan_id, '--phase and --step are required and must be non-empty')
    if not selected:
        return _invalid(
            args.plan_id,
            '--selected is required and must be non-empty: the answer is the option the '
            'operator chose, and an empty one records no decision',
        )

    record = read_halt_record(status, phase, step)
    if record is None:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'no_halt_record',
            'phase': phase,
            'step': step,
            'message': (
                f'No halt is recorded for step {step!r} in phase {phase!r}, so there is no '
                'escalation to answer. Record the halt first (`halt record --escalate-ask`).'
            ),
        }
    if record.get('malformed'):
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'halt_unreadable',
            'phase': phase,
            'step': step,
            'message': (
                f'The recorded halt for step {step!r} in phase {phase!r} cannot be read, so no '
                'answer can be attached to it. Repair `status.metadata.halts` and re-record the '
                'halt; nothing was written.'
            ),
        }
    if not record.get('escalate_ask'):
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'no_escalation',
            'phase': phase,
            'step': step,
            'halt_outcome': record.get('outcome'),
            'message': (
                f'The recorded halt for step {step!r} in phase {phase!r} raised no operator '
                'escalation. An answer here would record consent for a question nobody '
                'asked, so nothing was written.'
            ),
        }

    # The answer must be an option the halt RECORDED as offered. A free-text
    # answer is not a selection: accepting one would let the caller write the
    # operator's decision in its own words and then act on that wording. A record
    # that claims an escalation but offers no labels is unusable for the same
    # reason, so it refuses rather than accepting anything.
    offered = [str(option) for option in (record.get('options') or [])]
    if not offered:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'options_missing',
            'phase': phase,
            'step': step,
            'message': (
                f'The recorded halt for step {step!r} in phase {phase!r} claims an operator '
                'escalation but records no offered options, so no answer can be matched against '
                'it. Re-record the halt with its --option labels; nothing was written.'
            ),
        }
    normalized = {_normalize(option): option for option in offered}
    match = normalized.get(_normalize(selected))
    if match is None:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'selected_not_offered',
            'phase': phase,
            'step': step,
            'offered_options': offered,
            'message': (
                f'--selected {selected!r} is not one of the options this halt offers '
                f'({offered}). The answer is the label the operator chose, not a paraphrase '
                'of it; nothing was written.'
            ),
        }
    selected = match

    answered_by = dispatch_context_from_seam()
    record['answer'] = {
        'selected': selected,
        'answered_at': now_utc_iso(),
        'answered_by': answered_by,
    }
    write_status(args.plan_id, status)
    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'phase': phase,
        'step': step,
        'halted': True,
        'escalate_ask': True,
        'selected': selected,
        'answered_at': record['answer']['answered_at'],
        'answered_by': answered_by,
    }


def cmd_halt_read(args: argparse.Namespace) -> dict[str, Any] | None:
    """Report one halt record, or every halt record in the plan (read-only)."""
    status = require_status(args)
    if status is None:
        return None

    phase = getattr(args, 'phase', None)
    step = getattr(args, 'step', None)
    if bool(phase) != bool(step):
        return _invalid(args.plan_id, '--phase and --step must be supplied together, or neither for a full read')

    metadata = status.get('metadata') if isinstance(status.get('metadata'), dict) else {}
    halts = metadata.get(HALTS_KEY) if isinstance(metadata, dict) else None
    store_unreadable = bool(isinstance(metadata, dict) and HALTS_KEY in metadata and not isinstance(halts, dict))
    store: dict[str, Any] = halts if isinstance(halts, dict) else {}

    if phase and step:
        record = read_halt_record(status, phase, step)
        return {
            'status': 'success',
            'plan_id': args.plan_id,
            'phase': phase,
            'step': canonicalize_step_key(step),
            'recorded': record is not None,
            'unreadable': bool(record is not None and record.get('malformed')),
            'record': record,
            'escalation_unanswered': unanswered_escalation(status, phase, step) is not None,
        }

    rows: list[dict[str, Any]] = []
    unreadable_phases: list[str] = []
    for stored_phase in sorted(store):
        phase_entry = store[stored_phase]
        if not isinstance(phase_entry, dict):
            # A phase entry that is not a mapping is REPORTED, never skipped: a
            # reader that dropped it would answer `count: 0` for a store that is
            # demonstrably corrupt, which is the one state an operator needs told.
            unreadable_phases.append(stored_phase)
            continue
        for stored_step in sorted(phase_entry):
            record = phase_entry[stored_step]
            rows.append(
                {
                    'phase': stored_phase,
                    'step': stored_step,
                    'outcome': record.get('outcome') if isinstance(record, dict) else None,
                    'escalate_ask': bool(record.get('escalate_ask')) if isinstance(record, dict) else False,
                    'escalation_unanswered': unanswered_escalation(status, stored_phase, stored_step) is not None,
                    'recorded_at': record.get('recorded_at') if isinstance(record, dict) else None,
                }
            )
    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'count': len(rows),
        'records': rows,
        'unreadable_phases': unreadable_phases,
        'store_unreadable': store_unreadable,
    }
