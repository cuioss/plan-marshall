#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
loop-back command handlers for manage-status.

Budgets finalize loop-back rounds PER REQUESTING SOURCE AND CAUSE. Every source
that can request a loop-back — a finalize step, or the dispatcher-owned unified
triage — spends rounds from its own count, so one source exhausting its rounds
cannot starve another of the rounds it never used.

A round also carries a CAUSE, and the cause selects the budget it is spent from:
``fix`` (the default) spends the source's own fix-and-recheck budget, while
``await`` spends the source's WAIT budget, stored under the same map at the
``{source}#await`` key. Waiting on an external quota therefore cannot consume the
rounds a source holds for fixing and re-checking what it fixed, and a wait budget
exhausts on its own count instead of borrowing the fix budget's headroom.

The store lives in ``status.metadata.loop_back_budgets``, keyed by budget key, beside
the ``phase_steps`` and ``merge_authorizations`` maps the same skill already
owns::

    loop_back_budgets[source] = {
        "spent": <int>,
        "granted": <int>,
        "grants": [{rounds, reason, granted_by, granted_at, spent_at_grant}, ...]
    }

``spent`` is how many rounds the budget key has been admitted for; ``granted`` is
how many rounds beyond the configured ceiling it has been given. A budget key with
no entry has spent nothing and been granted nothing. ``grants`` is present only once
a round has been granted, and holds one record per grant, oldest first.

``admit`` is the admission gate. It takes the plan, a source and the configured
ceiling, and admits the next round when ``spent + 1 <= ceiling + granted``. An
admission persists the increment in the same call, so the count cannot be lost
between the decision and the write. A refusal writes nothing.

``grant`` is the one way past a ceiling refusal. It adds rounds to a named
source's ``granted`` total and appends the record of who granted them, why, when,
and how many rounds the source had spent at that moment. A grant with a blank
reason or fewer than one round is refused and writes nothing, so every round
beyond the configured ceiling is traceable to a stated reason. Once the grant is
persisted, one decision-log line names the source, the rounds, the reason and who
granted them. A line that could not be written leaves the grant in place; the
return carries ``decision_logged`` either way, and ``decision_log_error`` when the
line did not land.

The retired scalar ``status.metadata.loop_back_iteration`` is never read. A status
document still carrying it is treated as carrying no budget at all: the scalar is
attributed to no source, and every source starts at zero.

``close`` is the other way forward from a ceiling refusal. Where ``grant`` buys
the source another round, ``close`` ends the loop: the operator closes a finalize
step on named residual findings, and the close is recorded as an override rather
than as a verdict the step reached. It touches no budget. In one call it records
the step ``done`` at the closing HEAD with the facts
``may_close=operator_override`` / ``acceptance=operator_override``, resolves
exactly the named findings as ``accepted`` with the operator's rationale,
resolves the step's own pending state findings by their rule key, and stamps a
re-fire waiver on each head-dependent step the operator names. Every input is
validated before the first write — a named finding that is not pending in the
``6-finalize`` Q-Gate store stops the call with nothing written.

``waive-refire`` records the operator's re-fire waiver and closes nothing. It
answers for steps that completed at an earlier HEAD, which ``close`` refuses to
close at a HEAD they were not validated at. It stamps the same waiver ``close``
stamps, resolves no finding, and leaves every other key of each step's record as
it was. It rests on the operator's recorded answer: the option stored on the
merge step's halt must be the one :func:`waive_refire_option` builds from the
call's own steps and head. The list is waived whole or not at all, the waiver
names the plan worktree's current HEAD and holds for that HEAD alone, and one
decision-log line records the decision.

The verdict travels in the TOON per the output contract — every verb exits 0 on
every verdict. A store this module cannot interpret is reported as an error
rather than read as an empty budget: reading it as empty would hand the source
rounds it may already have spent.
"""

import argparse
import re
from typing import Any

from _cmd_halt import (
    ANSWERED_BY_LEAF,
    ANSWERED_BY_UNKNOWN,
    UNKNOWN_SOURCE_WARNING,
    halt_answer_context,
    read_halt_record,
)
from _cmd_mark_step import (
    FIX_CAUSE,
    LOOP_BACK_CAUSES,
    REFIRE_WAIVER_KEY,
    cmd_mark_step_done,
    find_step_record,
    write_refire_waiver,
)
from _cmd_merge_authorization import normalize_option
from _criteria_snapshot import (
    OVERRIDE_HEADS_KEY,
    file_content_hash,
    record_accepted_removals,
    record_accepted_unrequested_changes,
)
from _git_helpers import git_head
from _locks_core import rmw_json
from _status_core import get_status_path, require_status, write_status
from _step_key_canonical import canonicalize_step_key
from file_ops import WorktreeResolutionError, now_utc_iso, resolve_plan_context
from plan_logging import log_decision

BUDGETS_KEY = 'loop_back_budgets'
SPENT_KEY = 'spent'
GRANTED_KEY = 'granted'
GRANTS_KEY = 'grants'

#: The suffix that turns a source name into its wait-budget key. The two budgets
#: live in the one ``loop_back_budgets`` map so a grant, a read and a migration
#: all address one store; the key is what keeps the counts apart.
WAIT_SOURCE_SUFFIX = '#await'


def effective_source(source: str, cause: str | None) -> str:
    """Return the budget key one loop-back round is admitted against.

    A ``fix`` round (the default, and the reading for an omitted cause) spends the
    source's own budget, so its key is the source unchanged — every pre-existing
    record and every caller that never learned about causes keeps working.

    An ``await`` round spends the source's WAIT budget, keyed ``{source}#await``.
    The suffix is a reserved part of a budget key: a source name is a step id or
    the triage's fixed name, and :func:`source_carries_delimiter` refuses one that
    already contains ``#`` — so ``("x#await", "fix")`` and ``("x", "await")`` can
    never address the same record.
    """
    if cause is None or cause == FIX_CAUSE:
        return source
    return f'{source}{WAIT_SOURCE_SUFFIX}'


def source_carries_delimiter(source: str) -> bool:
    """True when ``source`` already contains the reserved budget-key delimiter.

    The wait key is ``{source}#await``, so a source containing ``#`` could alias
    another source's wait budget: ``("x#await", fix)`` and ``("x", await)`` would
    both address ``x#await``, letting one source spend or extend the other's count.
    The delimiter is therefore reserved, and both handlers refuse a source that
    already carries it. No real source needs it: a source is a manifest step id
    (``bundle:skill`` / ``default:step``) or the triage's fixed name.
    """
    return '#' in source


#: The one step whose operator close is appended to ``OVERRIDE_HEADS_KEY``: a close
#: of any other step says nothing about the functional review. The key's name and
#: owning-verb contract live once in ``_criteria_snapshot`` (see
#: ``OVERRIDE_HEADS_KEY``); ``loop-back close`` is the writer and a generic
#: ``metadata --set`` / ``--append`` naming it is refused by the protected-key list.
FUNCTIONAL_REVIEW_STEP = 'functional-review'

#: The phase whose steps ``close`` closes and whose Q-Gate store it resolves in.
CLOSE_PHASE = '6-finalize'

#: The value ``close`` records for both the ``may_close`` and the ``acceptance``
#: fact. It is what tells an operator close apart from a close the step's own
#: verifier granted (``may_close=yes`` / ``acceptance=accepted``).
OPERATOR_OVERRIDE = 'operator_override'

#: A full object id — 40 hex characters, or 64 in a SHA-256 repository. An
#: abbreviation is refused: the closing HEAD is compared for equality against the
#: live HEAD by the re-fire waiver's reader, and an abbreviation never equals it.
_FULL_SHA_RE = re.compile(r'^(?:[0-9a-f]{40}|[0-9a-f]{64})$')

#: The step whose halt carries the waiver question: the merge step, whose gate
#: refuses the candidate and prints the question.
WAIVER_QUESTION_STEP = 'branch-cleanup'

#: A rationale that is nothing but a placeholder of a printed or documented call.
_PLACEHOLDER_RE = re.compile(r'^(?:\{[^{}]*\}|<[^<>]*>)$')


def state_rule_key(step: str) -> str:
    """Return the rule key a step files its own state findings under.

    A step's state findings describe the step's situation rather than a defect
    in a file, so they are filed under one fixed rule key and resolved by it.
    The key is derived from the step name, so ``close`` needs no per-step table
    to find them: the findings of ``code-review`` carry
    ``code-review-state``.
    """
    return f'{step}-state'


def _is_count(value: Any) -> bool:
    """True for a non-negative integer that is not a bool."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _error(plan_id: str, error: str, source: str, message: str) -> dict[str, Any]:
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': error,
        'source': source,
        'message': f'{message} Nothing was written.',
    }


def _load_entry(status: dict[str, Any], plan_id: str, source: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Return ``(entry, error)`` for one source's budget record.

    ``entry`` is a copy of the stored record (empty when the source has none), so
    a caller can modify it and store it back without disturbing keys it does not
    own. ``error`` is the ``invalid_budget_store`` payload when the store, the
    record, or one of its counts does not have the documented shape.
    """
    metadata = status.get('metadata') or {}
    budgets = metadata.get(BUDGETS_KEY)
    if budgets is None:
        return {}, None
    if not isinstance(budgets, dict):
        return {}, _error(
            plan_id, 'invalid_budget_store', source, f'status.metadata.{BUDGETS_KEY} is not a map keyed by source.'
        )

    stored = budgets.get(source)
    if stored is None:
        return {}, None
    record = f"status.metadata.{BUDGETS_KEY}['{source}']"
    if not isinstance(stored, dict):
        return {}, _error(plan_id, 'invalid_budget_store', source, f'{record} is not a budget record.')
    if not _is_count(stored.get(SPENT_KEY, 0)) or not _is_count(stored.get(GRANTED_KEY, 0)):
        return {}, _error(
            plan_id,
            'invalid_budget_store',
            source,
            f'{record} carries a {SPENT_KEY} or {GRANTED_KEY} value that is not a non-negative integer.',
        )
    if not isinstance(stored.get(GRANTS_KEY, []), list):
        return {}, _error(
            plan_id, 'invalid_budget_store', source, f'{record} carries a {GRANTS_KEY} value that is not a list.'
        )
    return dict(stored), None


def _store_entry(status: dict[str, Any], plan_id: str, source: str, entry: dict[str, Any]) -> None:
    metadata: dict[str, Any] = status.setdefault('metadata', {})
    budgets: dict[str, Any] = metadata.setdefault(BUDGETS_KEY, {})
    budgets[source] = entry
    write_status(plan_id, status)


def cmd_loop_back_admit(args: argparse.Namespace) -> dict | None:
    """Admit or refuse the next loop-back round for one requesting source and cause."""
    status = require_status(args)
    if status is None:
        return None

    source = args.source
    cause = getattr(args, 'cause', None) or FIX_CAUSE
    ceiling = args.ceiling
    if not source or not _is_count(ceiling):
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_argument',
            'message': '--source must be non-empty and --ceiling must be a non-negative integer',
        }
    if cause not in LOOP_BACK_CAUSES:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_cause',
            'source': source,
            'message': f'--cause must be one of {list(LOOP_BACK_CAUSES)}, got: {cause!r}. Nothing was written.',
        }
    if source_carries_delimiter(source):
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_source',
            'source': source,
            'message': (
                f'--source {source!r} carries the reserved {WAIT_SOURCE_SUFFIX!r} delimiter, so it could '
                "alias another source's wait budget. Pass the original requesting source and select the "
                'wait budget with --cause await. Nothing was written.'
            ),
        }

    budget_source = effective_source(source, cause)
    entry, error = _load_entry(status, args.plan_id, budget_source)
    if error is not None:
        return error

    granted = entry.get(GRANTED_KEY, 0)
    iteration = entry.get(SPENT_KEY, 0) + 1
    effective_ceiling = ceiling + granted
    admitted = iteration <= effective_ceiling

    if admitted:
        entry[SPENT_KEY] = iteration
        entry[GRANTED_KEY] = granted
        _store_entry(status, args.plan_id, budget_source, entry)

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'admitted': admitted,
        'source': budget_source,
        'cause': cause,
        'iteration': iteration,
        'effective_ceiling': effective_ceiling,
        'ceiling': ceiling,
        'granted': granted,
    }


def cmd_loop_back_grant(args: argparse.Namespace) -> dict | None:
    """Add rounds to one source's budget and record who granted them and why."""
    status = require_status(args)
    if status is None:
        return None

    source = args.source
    cause = getattr(args, 'cause', None) or FIX_CAUSE
    rounds = args.rounds
    reason = (args.reason or '').strip()
    granted_by = (args.granted_by or '').strip()
    if not source or not granted_by:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_argument',
            'message': '--source and --granted-by must be non-empty',
        }
    if cause not in LOOP_BACK_CAUSES:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_cause',
            'source': source,
            'message': f'--cause must be one of {list(LOOP_BACK_CAUSES)}, got: {cause!r}. Nothing was written.',
        }
    if source_carries_delimiter(source):
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'invalid_source',
            'source': source,
            'message': (
                f'--source {source!r} carries the reserved {WAIT_SOURCE_SUFFIX!r} delimiter, so it could '
                "alias another source's wait budget. Pass the original requesting source and select the "
                'wait budget with --cause await. Nothing was written.'
            ),
        }
    if not reason:
        return _error(
            args.plan_id,
            'blank_reason',
            source,
            '--reason must state why the rounds are granted; a blank reason is refused.',
        )
    if not _is_count(rounds) or rounds < 1:
        return _error(args.plan_id, 'invalid_rounds', source, '--rounds must be an integer of at least one.')

    budget_source = effective_source(source, cause)
    entry, error = _load_entry(status, args.plan_id, budget_source)
    if error is not None:
        return error

    spent = entry.get(SPENT_KEY, 0)
    granted = entry.get(GRANTED_KEY, 0) + rounds
    record: dict[str, Any] = {
        'rounds': rounds,
        'reason': reason,
        'granted_by': granted_by,
        'granted_at': now_utc_iso(),
        'spent_at_grant': spent,
    }
    grants = [*entry.get(GRANTS_KEY, []), record]
    entry[SPENT_KEY] = spent
    entry[GRANTED_KEY] = granted
    entry[GRANTS_KEY] = grants
    _store_entry(status, args.plan_id, budget_source, entry)

    # The grant is persisted above. The decision line is written after it and
    # cannot undo it: a line that did not land is reported, never raised.
    log_error = _log_grant_decision(args.plan_id, budget_source, rounds, reason, granted_by)

    result: dict[str, Any] = {
        'status': 'success',
        'plan_id': args.plan_id,
        'source': budget_source,
        'cause': cause,
        'rounds': rounds,
        'granted': granted,
        'spent': spent,
        'reason': reason,
        'granted_by': granted_by,
        'granted_at': record['granted_at'],
        'grant_count': len(grants),
        'decision_logged': log_error is None,
    }
    if log_error is not None:
        result['decision_log_error'] = log_error
    return result


def _log_grant_decision(plan_id: str, source: str, rounds: int, reason: str, granted_by: str) -> str | None:
    """Write the decision-log line for one persisted grant.

    Returns ``None`` when the line was written, or the reason it was not. Never
    raises: the grant this line describes is already in the status document, so
    a failure here is a missing log line and nothing more.
    """
    message = (
        f'(plan-marshall:manage-status:loop-back-grant) Granted {rounds} loop-back round(s) '
        f'to {source}: {reason} (granted_by={granted_by})'
    )
    return _write_decision_line(plan_id, message)


def _write_decision_line(plan_id: str, message: str) -> str | None:
    """Write one decision-log line; return ``None``, or the reason it was not written."""
    try:
        logged = log_decision(plan_id, message, CLOSE_PHASE)
    except Exception as exc:  # a failed log write must not fail the persisted decision
        return f'{type(exc).__name__}: {exc}'
    if logged.get('status') != 'success':
        return str(logged.get('message') or logged.get('error') or 'decision log write failed')
    return None


def _close_error(plan_id: str, error: str, step: str, message: str, **extra: Any) -> dict[str, Any]:
    """Build a ``close`` refusal raised BEFORE the first write."""
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': error,
        'step': step,
        'message': f'{message} Nothing was written.',
        **extra,
    }


def _unique(values: list[str] | None) -> list[str]:
    """Return ``values`` with repeats dropped, first occurrence kept, order kept."""
    return list(dict.fromkeys(values or []))


class _NoOverrideHead(Exception):
    """Raised inside the override-head critical section so the document is not committed."""


def _record_override_head(plan_id: str, step: str, head: str) -> tuple[bool, str | None]:
    """Append ``head`` to the plan's override-closed heads.

    Returns ``(changed, error)``. ``(False, None)`` is the benign non-change: a
    step other than the functional review, or a head already on the list. A write
    that could not land returns ``(False, <reason>)`` so the close reports an
    incomplete close rather than a silent success — the workflow reads this list as
    its only source of override-closed heads, so a lost append is not a duplicate.

    Only a close of the FUNCTIONAL REVIEW step is recorded: the key answers "which
    heads did an operator ship with the review closed", and a close of any other
    step says nothing about the review. The list lives in the plan's status
    metadata because the close writes a fresh step record each time, so a head kept
    only there would be lost at the next override.

    The read, the append and the commit are one ``rmw_json`` critical section on the
    guard every ``status.json`` writer commits through, so a concurrent status write
    is either carried forward or waits. An unchanged list leaves the file untouched.
    ``require_status`` has already refused a missing or unreadable document before
    this runs, so ``rmw_json``'s read-as-empty interpretation never overwrites one.
    """

    def _apply(current: dict[str, Any]) -> dict[str, Any]:
        metadata = current.get('metadata')
        if not isinstance(metadata, dict):
            metadata = {}
            current['metadata'] = metadata
        heads = metadata.get(OVERRIDE_HEADS_KEY)
        values = list(heads) if isinstance(heads, list) else []
        if head in values:
            raise _NoOverrideHead
        values.append(head)
        metadata[OVERRIDE_HEADS_KEY] = values
        current['updated'] = now_utc_iso()
        return current

    if step != FUNCTIONAL_REVIEW_STEP:
        return False, None
    try:
        rmw_json(get_status_path(plan_id), _apply)
    except _NoOverrideHead:
        return False, None
    except OSError as exc:
        # rmw_json's guard timeout is a TimeoutError, an OSError subclass.
        return False, f'the override-closed head {head!r} was not recorded ({exc})'
    return True, None


#: The prefix the review's own grader gives a weakened-test finding's title
#: (``weakened_test at {path}``) when the workflow files it from the validator's row
#: (``--title '{kind} at {ref}'``). It is a FALLBACK only: a finding that carries
#: ``file_path`` is read from that first.
_WEAKENED_TITLE_PREFIX = 'weakened_test at '

#: The prefix the review's own grader gives an unrequested-change finding's title
#: (``unrequested_change at {path}``). A finding that carries ``file_path`` is read
#: from that first; the prefix also GATES the finding, so an unrelated accepted
#: finding that happens to name a file is not read as a scope acceptance.
_UNREQUESTED_TITLE_PREFIX = 'unrequested_change at '


def _unrequested_change_path(finding: dict[str, Any]) -> str:
    """The file an ``unrequested_change`` finding names, or ``''`` when it names none.

    ``file_path`` wins when a finding carries one — the findings store supports it
    for any producer — but the functional review files these findings as
    ``--title '{kind} at {ref}'`` with no ``file_path``, so the title suffix is the
    source for every finding this close actually sees. The title prefix also GATES
    the finding, so an unrelated finding that happens to name a file is not read as
    a scope acceptance.
    """
    title = str(finding.get('title') or '')
    if not title.startswith(_UNREQUESTED_TITLE_PREFIX):
        return ''
    return str(finding.get('file_path') or '').strip() or title[len(_UNREQUESTED_TITLE_PREFIX) :].strip()


def _recompute_test_integrity(plan_id: str, head_ref: str | None = None) -> dict[str, Any] | None:
    """The plan's test-integrity report at the validated head, or ``None``.

    ``head_ref`` pins the report to the head the finding was validated at, so the
    close records what the operator saw rather than whatever the working tree holds
    now. Imported lazily: the budget verbs in this module need no review surface,
    and a checkout without the finalize bundle must keep working. ``None`` is a
    failure to read, never an empty report — the caller reports it rather than
    recording an empty accepted set.
    """
    try:
        import _review_support_integrity as integrity
    except ImportError:
        return None
    try:
        report = integrity.compute_test_integrity(plan_id, head_ref=head_ref)
    except Exception:
        return None
    return report if isinstance(report, dict) else None


def _removed_identities_for_accept(
    plan_id: str, accept: set[str], findings: list[dict[str, Any]], head_ref: str | None = None
) -> tuple[list[dict[str, Any]], str | None]:
    """The removed identities the accepted ``weakened_test`` findings account for.

    An operator close accepts a finding, and the finding's own row names the test
    file. The identities are re-derived from the SAME test-integrity report the
    validator graded, so the accepted set is keyed by the identity plus the number
    of removed assertions rather than by a head.

    Returns the entries plus a WARNING string when the report cannot be read or an
    accepted path carries no identity. The warning is reported, never fatal: the
    Q-Gate resolution still records the operator's decision, and turning a
    successful close into an error would be a regression. An entry that cannot be
    recorded simply means the row is raised again at the next head, which the
    warning says.
    """
    paths: list[str] = []
    unidentified: list[str] = []
    for finding in findings:
        if not isinstance(finding, dict) or finding.get('hash_id') not in accept:
            continue
        # Only a weakened-test finding names a test removal. ``file_path`` is read
        # FIRST (the workflow files the finding with ``--file-path`` when it has
        # one), and the title prefix is the fallback the documented
        # ``--title '{kind} at {ref}'`` shape provides. The prefix also GATES the
        # finding: an unrelated accepted finding that happens to name a test file
        # must not be read as an acceptance of that file's removals.
        title = str(finding.get('title') or '')
        if not title.startswith(_WEAKENED_TITLE_PREFIX):
            continue
        explicit = str(finding.get('file_path') or '').strip()
        path = explicit or title[len(_WEAKENED_TITLE_PREFIX) :].strip()
        if path:
            paths.append(path)
        else:
            unidentified.append(str(finding.get('hash_id') or ''))
    if not paths:
        if unidentified:
            return [], (
                'these accepted findings name no test file, so no removal identity could be recorded: '
                + ', '.join(unidentified)
            )
        return [], None
    report = _recompute_test_integrity(plan_id, head_ref)
    if report is None or report.get('status') != 'success':
        return [], 'the test-integrity report could not be read at the validated head'
    rows_by_path: dict[str, list[dict[str, Any]]] = {}
    for row in report.get('findings') or []:
        if isinstance(row, dict) and row.get('path'):
            rows_by_path.setdefault(str(row['path']), []).append(row)
    entries: list[dict[str, Any]] = []
    unaccounted: list[str] = []
    for path in paths:
        rows = rows_by_path.get(path, [])
        if not rows:
            unaccounted.append(path)
            continue
        # Every row of a path is kept, not the last: a path that both loses
        # assertions and gains a skip marker records BOTH.
        recorded = False
        for row in rows:
            removed = [entry for entry in row.get('removed_tests') or [] if isinstance(entry, dict)]
            for entry in removed:
                entries.append(entry)
                recorded = True
            if removed:
                # A mixed row can also carry a residual no identity explains; record
                # it by path so a later growth is raised again.
                total = row.get('removed_assertions')
                known = sum(int(entry.get('assertions_removed') or 0) for entry in removed)
                if isinstance(total, int) and total > known:
                    entries.append(
                        {
                            'path': path,
                            'kind': 'assertion_removed',
                            'assertions_removed': total - known,
                            'acceptance_kind': 'mixed_residual',
                        }
                    )
                continue
            # An identity-less row accepts by its explicit path-level key, which names
            # the ROW KIND it covers so it cannot accept a different kind by count.
            if str(row.get('kind') or '') == 'test_filtered':
                filter_entry: dict[str, Any] = {
                    'path': path,
                    'kind': 'test_filtered',
                    'pairs': [
                        {'test': str(pair.get('test')), 'marker': str(pair.get('marker'))}
                        for pair in row.get('pairs') or []
                        if isinstance(pair, dict)
                        and isinstance(pair.get('test'), str)
                        and isinstance(pair.get('marker'), str)
                    ],
                    'markers': list(row.get('markers') or []),
                }
                if row.get('marked_tests'):
                    filter_entry['marked_tests'] = list(row.get('marked_tests') or [])
                entries.append(filter_entry)
            else:
                entries.append(
                    {
                        'path': path,
                        'kind': 'assertion_removed',
                        'assertions_removed': row.get('removed_assertions'),
                        'acceptance_kind': row.get('acceptance_kind') or 'file_total',
                    }
                )
            recorded = True
        if not recorded:
            unaccounted.append(path)
    if unaccounted:
        return entries, (
            'these accepted findings carry no test identity this run could record, so their removals will be '
            'raised again at the next head: ' + ', '.join(unaccounted)
        )
    return entries, None


def _accepted_scope_paths(accept: set[str], findings: list[dict[str, Any]]) -> list[str]:
    """The files the accepted ``unrequested_change`` findings name, deduplicated."""
    paths: list[str] = []
    for finding in findings:
        if not isinstance(finding, dict) or finding.get('hash_id') not in accept:
            continue
        path = _unrequested_change_path(finding)
        if path and path not in paths:
            paths.append(path)
    return paths


def _accepted_scope_refusal(
    plan_id: str, accept: set[str], findings: list[dict[str, Any]], head: str
) -> dict[str, Any] | None:
    """The named refusal when an accepted scope's live content is not the reviewed content.

    The acceptance is bound to the bytes the functional review graded. The live
    hash is taken from the evidence root's working tree, so that tree must be
    checked out AT the closing (review-validated) head: a commit made after the
    review would otherwise have its bytes accepted as the reviewed content. An
    unreadable checkout HEAD fails closed, and a named file with uncommitted
    changes is the reviewed bytes no longer, so both are refused rather than
    recording content nobody reviewed; a tree that cannot be inspected is refused
    the same way, never read as clean.
    """
    paths = _accepted_scope_paths(accept, findings)
    if not paths:
        return None
    try:
        import _review_support_integrity as integrity
    except ImportError:
        return {
            'code': 'accepted_scope_tree_unreadable',
            'message': 'The graded tree could not be inspected, so the accepted scope is not bound to reviewed content.',
        }
    try:
        root, _kind = integrity._evidence_root(plan_id)
    except Exception:
        root = None
    if root is None:
        return {
            'code': 'accepted_scope_tree_unreadable',
            'message': 'The graded tree could not be resolved, so the accepted scope is not bound to reviewed content.',
        }
    try:
        checkout_head = integrity._rev_parse(root, 'HEAD')
    except Exception:
        checkout_head = None
    if not isinstance(checkout_head, str) or not checkout_head.strip():
        return {
            'code': 'accepted_scope_head_unreadable',
            'message': 'The checkout HEAD could not be read, so the accepted scope is not bound to the reviewed head.',
        }
    if checkout_head.strip().lower() != head.strip().lower():
        return {
            'code': 'accepted_scope_head_mismatch',
            'message': (
                f'The checkout HEAD is {checkout_head}, not the closing head {head}; the accepted scope would be '
                'bound to content the review did not grade. Check out the reviewed head and close again.'
            ),
            'checkout_head': checkout_head,
            'closing_head': head,
        }
    try:
        dirty = integrity.dirty_paths(root, paths)
    except Exception:
        return {
            'code': 'accepted_scope_tree_unreadable',
            'message': 'The graded tree could not be inspected for uncommitted changes, so the accepted scope is '
            'not bound to reviewed content.',
        }
    if dirty:
        return {
            'code': 'accepted_scope_worktree_dirty',
            'message': 'These accepted files carry uncommitted changes, so their live bytes are not the content the '
            'review graded; commit or revert them and re-run the review first.',
            'dirty_paths': dirty,
        }
    return None


def _accepted_scope_entries_for_accept(
    plan_id: str, accept: set[str], findings: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], str | None]:
    """The accepted-scope entries the accepted ``unrequested_change`` findings account for.

    An operator close accepts a finding, and the finding's own row names the file
    no deliverable declared. Each entry names that path plus a content hash of the
    file in the plan's graded tree, so the acceptance applies only to the content
    it was recorded at — a later edit raises the file again instead of riding on a
    path-only acceptance.

    Returns the entries plus a WARNING string when the tree cannot be resolved or a
    named file's hash cannot be computed. The warning is reported, never fatal: the
    Q-Gate resolution still records the operator's decision, and an entry that
    cannot be recorded simply makes that file a candidate again at the next head.
    """
    paths = _accepted_scope_paths(accept, findings)
    if not paths:
        return [], None
    try:
        import _review_support_integrity as integrity
    except ImportError:
        return [], 'the graded tree could not be resolved, so no accepted scope was recorded'
    try:
        root, _kind = integrity._evidence_root(plan_id)
    except Exception:
        root = None
    if root is None:
        return [], 'the graded tree could not be resolved, so no accepted scope was recorded'
    entries: list[dict[str, Any]] = []
    unaccounted: list[str] = []
    for path in paths:
        digest = file_content_hash(root, path)
        if digest is None:
            unaccounted.append(path)
            continue
        entries.append({'path': path, 'content_hash': digest})
    if unaccounted:
        return entries, (
            'these accepted findings name a file whose content hash could not be computed, so no accepted '
            'scope was recorded for it and it will be raised again at the next head: ' + ', '.join(unaccounted)
        )
    return entries, None


def _load_findings_core() -> Any:
    """Return the findings storage module, or ``None`` when it cannot be imported.

    Imported lazily, as the manifest reader is in ``_cmd_mark_step``: the two
    budget verbs in this module need no findings store, and must keep working in
    an environment where it is not importable.
    """
    try:
        import _findings_core
    except ImportError:
        return None
    return _findings_core


def _holds_done_record(status: dict[str, Any], step: str) -> bool:
    """True when ``step`` already holds a ``done`` record in the close phase."""
    record = find_step_record(status, CLOSE_PHASE, step)
    return isinstance(record, dict) and record.get('outcome') == 'done'


def _validated_head(status: dict[str, Any], step: str) -> str | None:
    """The head the step's last record was completed at, or ``None``.

    A close records the removals from the head the finding was VALIDATED at — the
    previous record of the same step — never from a later head that happens to be
    checked out now.
    """
    record = find_step_record(status, CLOSE_PHASE, step)
    head = record.get('head_at_completion') if isinstance(record, dict) else None
    return str(head) if head else None


class _NoWaiverStamped(Exception):
    """Raised inside the waiver critical section so the document is not committed."""


def _stamp_refire_waivers(
    plan_id: str, waived: list[str], closing_head: str, basis: str
) -> tuple[list[str], list[str]]:
    """Stamp the re-fire waivers onto the current status document in one locked update.

    The read, the stamps and the commit are one ``rmw_json`` critical section on
    the guard ``write_status`` commits through, so the waivers land on the
    document as it is at that moment and a change another writer committed
    beforehand is kept.

    The document is committed only when at least one waiver was stamped.
    ``rmw_json`` commits whatever its callback returns, so the callback raises
    to leave the file untouched when every waiver was refused. A status document
    that is missing or unreadable is read as empty, which refuses every waiver
    and therefore writes nothing.

    A guard that cannot be taken within its budget also writes nothing: every
    requested waiver is then returned as a refusal naming the timeout.

    Returns ``(waived_steps, waiver_refusals)``.
    """
    waived_steps: list[str] = []
    waiver_refusals: list[str] = []

    def _apply(current: dict[str, Any]) -> dict[str, Any]:
        for name in waived:
            refusal = write_refire_waiver(current, CLOSE_PHASE, name, closing_head, basis)
            if refusal is None:
                waived_steps.append(name)
            else:
                waiver_refusals.append(refusal)
        if not waived_steps:
            raise _NoWaiverStamped
        current['updated'] = now_utc_iso()
        return current

    try:
        rmw_json(get_status_path(plan_id), _apply)
    except _NoWaiverStamped:
        pass
    except TimeoutError as exc:
        # Nothing was committed, so no waiver landed whatever the callback collected.
        return [], [
            f'step {name!r} in phase {CLOSE_PHASE!r} was not waived: the status guard timed out ({exc})'
            for name in waived
        ]
    return waived_steps, waiver_refusals


def _record_operator_waivers(plan_id: str, waived: list[str], head: str, basis: str) -> tuple[bool, list[str]]:
    """Stamp every named waiver, or none, in one locked update.

    The steps are judged again on the document as it is under the guard, so a
    step re-fired since the caller read the status refuses the whole list. A list
    whose every record already carries this waiver leaves the file untouched.

    Returns ``(changed, refusals)``. Refusals mean nothing was written, a guard
    that timed out included.
    """
    changed = False
    refusals: list[str] = []

    def _apply(current: dict[str, Any]) -> dict[str, Any]:
        nonlocal changed
        waiver = {'head': head, 'basis': basis}
        for name in waived:
            record = find_step_record(current, CLOSE_PHASE, name)
            held = record.get(REFIRE_WAIVER_KEY) if isinstance(record, dict) else None
            refusal = write_refire_waiver(current, CLOSE_PHASE, name, head, basis)
            if refusal is not None:
                refusals.append(refusal)
            elif held != waiver:
                changed = True
        if refusals or not changed:
            raise _NoWaiverStamped
        current['updated'] = now_utc_iso()
        return current

    try:
        rmw_json(get_status_path(plan_id), _apply)
    except _NoWaiverStamped:
        return False, refusals
    except OSError as exc:
        # rmw_json's guard timeout is a TimeoutError, an OSError subclass.
        return False, [f'step {name!r} in phase {CLOSE_PHASE!r} was not waived ({exc})' for name in waived]
    return changed, refusals


def _worktree_head(plan_id: str) -> str | None:
    """Return the full HEAD SHA of the plan's working tree, or ``None`` when it cannot be read.

    A plan with a worktree is read at that worktree wherever the caller runs from,
    and a worktree that cannot be resolved is ``None``, never another checkout's
    HEAD. A plan with no worktree is read at the checkout the call runs in.
    """
    try:
        return git_head(resolve_plan_context(plan_id, ensure=False).worktree_path)
    except (WorktreeResolutionError, OSError, RuntimeError):
        return None


def _waive_error(plan_id: str, error: str, steps: list[str], message: str, **extra: Any) -> dict[str, Any]:
    """Build a ``waive-refire`` refusal; every one of them leaves the status document untouched."""
    return {
        'status': 'error',
        'plan_id': plan_id,
        'error': error,
        'steps': steps,
        'waived_steps': [],
        'message': f'{message} Nothing was written.',
        **extra,
    }


def waive_refire_option(steps: list[str], head: str) -> str:
    """Return the option an operator selects to waive the re-run of ``steps`` at ``head``.

    The merge gate offers this text and ``waive-refire`` compares the recorded
    answer with it, so an answer holds for exactly the steps and the head it
    names. The steps are canonical, sorted and named once each: two lists that
    differ only in order or spelling are the same question.
    """
    return f'Waive the re-run of {", ".join(sorted({canonicalize_step_key(step) for step in steps}))} at {head}'


def _waiver_answer(
    status: dict[str, Any], plan_id: str, steps: list[str], head: str
) -> tuple[dict[str, Any] | None, str | None]:
    """Judge the recorded operator answer for ``steps`` at ``head``.

    Returns ``(refusal, None)`` when the merge step's halt holds no operator
    answer for exactly this waiver, or ``(None, warning)`` when it does;
    ``warning`` is ``None`` unless the answer's source is ``unknown``.
    """
    where = f'The halt of step {WAIVER_QUESTION_STEP!r} in phase {CLOSE_PHASE!r}'
    expected = waive_refire_option(steps, head)
    record = read_halt_record(status, CLOSE_PHASE, WAIVER_QUESTION_STEP)
    if record is not None and record.get('malformed'):
        return _waive_error(
            plan_id,
            'halt_unreadable',
            steps,
            f'{where} cannot be read, so no operator answer is shown. Repair status.metadata.halts, then '
            'record the question and its answer again.',
        ), None
    context = halt_answer_context(status, CLOSE_PHASE, WAIVER_QUESTION_STEP)
    if record is None or context is None:
        return _waive_error(
            plan_id,
            'waiver_answer_required',
            steps,
            f'{where} holds no operator answer. Record the question with halt record --escalate-ask --option, ask '
            'the operator, and record the selected option with halt answer --selected.',
            expected_option=expected,
        ), None
    if context['state'] == ANSWERED_BY_LEAF:
        return _waive_error(
            plan_id,
            'halt_answer_leaf_sourced',
            steps,
            f"{where} holds a leaf-sourced answer (answered_by=leaf), which is not an operator's selection.",
        ), None
    if context['state'] == 'unreadable':
        return _waive_error(
            plan_id,
            'halt_answer_context_unreadable',
            steps,
            f'{where} holds an answer whose source cannot be read (answered_by={context["answered_by"]!r}).',
        ), None
    selected = str(record['answer'].get('selected') or '')
    if normalize_option(selected) != normalize_option(expected):
        return _waive_error(
            plan_id,
            'waiver_answer_mismatch',
            steps,
            f'The recorded operator answer ({selected!r}) is not the option for these steps at this head '
            f'({expected!r}). An answer holds for exactly the steps and the head it names.',
            recorded_answer=selected,
            expected_option=expected,
        ), None
    return None, UNKNOWN_SOURCE_WARNING if context['state'] == ANSWERED_BY_UNKNOWN else None


def cmd_loop_back_waive_refire(args: argparse.Namespace) -> dict[str, Any] | None:
    """Record the operator's re-fire waiver on completed steps, closing nothing."""
    status = require_status(args)
    if status is None:
        return None

    plan_id = args.plan_id
    steps = _unique([canonicalize_step_key(name) for name in args.step])
    rationale = (args.rationale or '').strip()
    head = (args.head or '').strip()

    if not all(steps):
        return _waive_error(plan_id, 'invalid_argument', steps, '--step must be non-empty.')
    if not rationale:
        return _waive_error(
            plan_id,
            'blank_rationale',
            steps,
            '--rationale must state why the steps need not run again; a blank rationale is refused.',
        )
    if _PLACEHOLDER_RE.match(rationale):
        return _waive_error(
            plan_id,
            'placeholder_rationale',
            steps,
            f"--rationale {rationale!r} is an unreplaced placeholder. Pass the operator's reason in its place.",
        )
    if not _FULL_SHA_RE.match(head):
        return _waive_error(
            plan_id,
            'invalid_head',
            steps,
            f'--head {head!r} is not a full commit SHA. Resolve it with git rev-parse HEAD; an abbreviation is refused.',
        )
    not_waivable = [name for name in steps if not _holds_done_record(status, name)]
    if not_waivable:
        return _waive_error(
            plan_id,
            'step_not_waivable',
            steps,
            f'Each --step must already hold a done record; these do not: {", ".join(not_waivable)}. '
            'Re-run them instead.',
            not_waivable=not_waivable,
        )
    # A waiver is honoured only at the head it names, so one naming any other
    # commit would be recorded as a decision and never read as one.
    current_head = _worktree_head(plan_id)
    if current_head is None:
        return _waive_error(
            plan_id,
            'worktree_head_unreadable',
            steps,
            "The HEAD of the plan's working tree could not be read, so --head is not shown to be current.",
        )
    if head != current_head:
        return _waive_error(
            plan_id,
            'head_not_current',
            steps,
            f"--head {head} is not the HEAD of the plan's working tree ({current_head}).",
            current_head=current_head,
        )
    answer_refusal, answer_warning = _waiver_answer(status, plan_id, steps, head)
    if answer_refusal is not None:
        return answer_refusal

    basis = f'operator waiver: {rationale}'
    changed, refusals = _record_operator_waivers(plan_id, steps, head, basis)
    if refusals:
        return _waive_error(
            plan_id,
            'waiver_not_recorded',
            steps,
            'The waiver could not be recorded; see waiver_refusals.',
            waiver_refusals=refusals,
        )
    result: dict[str, Any] = {
        'status': 'success',
        'plan_id': plan_id,
        'waived_steps': steps,
        'head': head,
        'basis': basis,
        'changed': changed,
    }
    if answer_warning is not None:
        result['warning'] = answer_warning
    if changed:
        # The waiver is persisted above; a line that did not land is reported, never raised.
        log_error = _write_decision_line(
            plan_id,
            f'(plan-marshall:manage-status:loop-back-waive-refire) Operator waived the re-fire of '
            f'{", ".join(steps)} at {head}: {rationale}',
        )
        result['decision_logged'] = log_error is None
        if log_error is not None:
            result['decision_log_error'] = log_error
    return result


def cmd_loop_back_close(args: argparse.Namespace) -> dict | None:
    """Close a finalize step on named residual findings, recorded as an operator override."""
    status = require_status(args)
    if status is None:
        return None

    plan_id = args.plan_id
    step = canonicalize_step_key(args.step) if args.step else ''
    rationale = (args.rationale or '').strip()
    head = (args.head or '').strip()
    accept = _unique(args.accept)
    waived = _unique([canonicalize_step_key(name) for name in (args.waive_refire or [])])

    if not step:
        return _close_error(plan_id, 'invalid_argument', step, '--step must be non-empty.')
    if not rationale:
        return _close_error(
            plan_id,
            'blank_rationale',
            step,
            '--rationale must state why the step is closed on these findings; a blank rationale is refused.',
        )
    if not _FULL_SHA_RE.match(head):
        return _close_error(
            plan_id,
            'invalid_head',
            step,
            f'--head {head!r} is not a full commit SHA. Resolve it with git rev-parse HEAD; an abbreviation is refused.',
        )

    # A close records the review as done at ``head``; a later head is a tree the
    # review never examined, so a removal made there would ship unseen while the
    # record claims the step validated THIS head. Compare the closing head with the
    # head the step's last record was validated at and refuse a mismatch: the
    # operator must re-run the review at the closing head first. When the prior
    # record carries no head (a Branch C loop-back whose rev-parse failed), there is
    # no validated head to compare against; an accepted test removal is refused
    # below, because reading it from the closing head would use a head no review
    # validated. A close with no accepted removal still records done at ``head``.
    validated_head = _validated_head(status, step)
    if validated_head is not None and validated_head.strip().lower() != head.strip().lower():
        return _close_error(
            plan_id,
            'close_head_not_validated',
            step,
            f'--head {head} differs from the head this step was validated at ({validated_head}). '
            'Re-run the review at the closing head, then close on its findings.',
            validated_head=validated_head,
            closing_head=head,
        )

    # A waiver answers for a completion that already happened, so each waived
    # step must already hold a done record. The step being closed is recorded
    # done at --head by this very call, so it has no re-fire to waive.
    not_waivable = [name for name in waived if name == step or not _holds_done_record(status, name)]
    if not_waivable:
        return _close_error(
            plan_id,
            'step_not_waivable',
            step,
            'Each --waive-refire step must be another step that already holds a done record; '
            f'these do not: {", ".join(not_waivable)}.',
            not_waivable=not_waivable,
        )

    findings_core = _load_findings_core()
    if findings_core is None:
        return _close_error(plan_id, 'findings_store_unavailable', step, 'The findings store module is not importable.')
    pending = findings_core.query_qgate_findings(plan_id, CLOSE_PHASE, resolution='pending')
    if pending.get('status') != 'success':
        return _close_error(
            plan_id,
            'findings_store_unreadable',
            step,
            f'The {CLOSE_PHASE} Q-Gate store could not be read: {pending.get("message", "")}',
            store_error=pending.get('error'),
        )
    pending_ids = {finding.get('hash_id') for finding in pending['findings']}
    not_pending = [hash_id for hash_id in accept if hash_id not in pending_ids]
    if not_pending:
        return _close_error(
            plan_id,
            'finding_not_pending',
            step,
            f'Each --accept hash id must name a pending finding of the {CLOSE_PHASE} Q-Gate store; '
            f'these do not: {", ".join(not_pending)}.',
            not_pending=not_pending,
        )

    # An accepted test removal is keyed by the identity the finding removed, read
    # from the head the FINDING was validated at — the FUNCTIONAL REVIEW's record,
    # not the record of whichever step is being closed. Closing another step (say
    # `pre-push-quality-gate`) that does carry a head must not launder a
    # `weakened_test` finding the review filed: its removal would be recomputed at a
    # head the review never validated. With no review record at all — a Branch C
    # loop-back whose rev-parse never landed — there is no validated head either.
    # Refuse the accept rather than re-derive it at the closing head; the operator
    # re-runs the review at that head first. A close that accepts no weakened-test
    # finding is unaffected.
    accepted_weakened = [
        str(finding.get('hash_id') or '')
        for finding in pending['findings']
        if finding.get('hash_id') in accept and str(finding.get('title') or '').startswith(_WEAKENED_TITLE_PREFIX)
    ]
    accepted_scope_candidates = [
        str(finding.get('hash_id') or '')
        for finding in pending['findings']
        if finding.get('hash_id') in accept and _unrequested_change_path(finding)
    ]
    review_validated_head = _validated_head(status, FUNCTIONAL_REVIEW_STEP)
    if accepted_weakened and review_validated_head is None:
        return _close_error(
            plan_id,
            'accepted_removal_head_unvalidated',
            step,
            'The functional review carries no validated head, so an accepted test removal would be read '
            'from a head no review validated; re-run the review at the closing head first.',
            unvalidated_accept=accepted_weakened,
        )
    # An accepted SCOPE is bound to the content the review graded. With no
    # review-validated head there is no such content: hashing the closing tree
    # would accept whatever it holds now, a file changed since the reviewed round
    # included. Refuse rather than accept content nobody reviewed.
    if accepted_scope_candidates and review_validated_head is None:
        return _close_error(
            plan_id,
            'accepted_scope_head_unvalidated',
            step,
            'The functional review carries no validated head, so an accepted scope would be bound to '
            'content no review validated; re-run the review at the closing head first.',
            unvalidated_accept=accepted_scope_candidates,
        )
    # The acceptance is bound to the content the REVIEW graded. Closing another
    # step at a later head leaves the worktree at content the review never saw, so
    # it is refused rather than bound to that content.
    if (
        accepted_scope_candidates
        and review_validated_head is not None
        and review_validated_head.strip().lower() != head.strip().lower()
    ):
        return _close_error(
            plan_id,
            'accepted_scope_head_not_reviewed',
            step,
            f'The functional review was validated at {review_validated_head}, not at {head}; an accepted scope '
            'is bound to the content that review graded. Re-run the review at the closing head first.',
            review_validated_head=review_validated_head,
            closing_head=head,
        )
    scope_refusal = _accepted_scope_refusal(plan_id, set(accept), list(pending['findings']), head)
    if scope_refusal is not None:
        error_code = str(scope_refusal['code'])
        message = str(scope_refusal['message'])
        details = {key: value for key, value in scope_refusal.items() if key not in ('code', 'message')}
        return _close_error(plan_id, error_code, step, message, **details)

    marked = cmd_mark_step_done(
        argparse.Namespace(
            plan_id=plan_id,
            phase=CLOSE_PHASE,
            step=step,
            outcome='done',
            display_detail=f'operator close: {len(accept)} finding(s) accepted',
            head_at_completion=head,
            loop_back_target=None,
            fact=[
                f'may_close={OPERATOR_OVERRIDE}',
                f'acceptance={OPERATOR_OVERRIDE}',
                'work_performed=true',
            ],
            force=False,
            no_completion_log=False,
        )
    )
    if marked is None:
        return None
    if marked.get('status') != 'success':
        return _close_error(
            plan_id,
            'step_not_recorded',
            step,
            f'The step could not be recorded done: {marked.get("message", "")}',
            mark_error=marked.get('error'),
        )
    closing_head = str(marked.get('head_at_completion') or head)

    # The close is the owning writer of the plan's override-closed heads. Recorded
    # before the finding resolutions below so an incomplete close still leaves the
    # fact that the operator shipped this head with the review closed.
    override_head_recorded, override_head_error = _record_override_head(plan_id, step, closing_head)

    # The close is also the owning writer of an accepted removal: accepting a
    # ``weakened_test`` finding records the identities the finding removed, keyed by
    # the D1 identity plus the removed count — not the closing head — so the same
    # removal is not asked about again at a later head. They are read from the head
    # the finding was VALIDATED at (the FUNCTIONAL REVIEW's previous record), never
    # from a later head: a close whose head differs from the validated head was
    # already refused above, and an accepted removal with NO review-validated head is
    # refused above, so a removal made at a later head is never accepted unseen. The close
    # itself records done at the closing head, and the named finding is resolved, so
    # the operator who closed on it is not left with an unacceptable row.
    accepted_removal_entries, accepted_removals_warning = _removed_identities_for_accept(
        plan_id, set(accept), list(pending['findings']), head_ref=review_validated_head or validated_head or head
    )
    accepted_removals_recorded = True
    accepted_removals_error: str | None = None
    if accepted_removal_entries:
        accepted_removals_recorded = record_accepted_removals(plan_id, accepted_removal_entries)
        if not accepted_removals_recorded:
            accepted_removals_error = 'the accepted removal identities could not be recorded in the plan status record'

    # The close is the owning writer of the accepted SCOPE too: accepting an
    # ``unrequested_change`` finding records that file's path plus a content hash
    # of the file at acceptance, so the same unchanged file is not raised as
    # blocking again at a later head. The two sets share the store and the guard
    # and never share an entry.
    accepted_scope_entries, accepted_scope_warning = _accepted_scope_entries_for_accept(
        plan_id, set(accept), list(pending['findings'])
    )
    accepted_scope_recorded = True
    accepted_scope_error: str | None = None
    if accepted_scope_entries:
        written = record_accepted_unrequested_changes(plan_id, accepted_scope_entries)
        # A PARTIAL record is reported as false while the entries that did land are
        # kept: the field answers "is every named file accepted", not "did any".
        accepted_scope_recorded = written and not accepted_scope_warning
        if not written:
            accepted_scope_error = 'the accepted scope could not be recorded in the plan status record'
    elif accepted_scope_warning:
        # The findings named files, yet none could be recorded: the field must not
        # claim a set landed that never did (the warning names why).
        accepted_scope_recorded = False

    # From here on the step IS recorded done, so a failure below is reported as
    # an incomplete close naming what did and did not land — never as a refusal.
    accepted: list[str] = []
    not_accepted: list[str] = []
    for hash_id in accept:
        resolved = findings_core.resolve_qgate_finding(plan_id, CLOSE_PHASE, hash_id, 'accepted', detail=rationale)
        (accepted if resolved.get('status') == 'success' else not_accepted).append(hash_id)

    rule = state_rule_key(step)
    state = findings_core.resolve_qgate_findings_by_rule(
        plan_id,
        CLOSE_PHASE,
        rule,
        'accepted',
        f'operator close of {step} at {closing_head}: {rationale}',
    )
    state_resolved = state.get('status') == 'success'

    # The mark above committed its own copy of the document, so the waivers are
    # stamped onto the document as it is now, not onto the snapshot taken at entry.
    waived_steps: list[str] = []
    waiver_refusals: list[str] = []
    if waived:
        waived_steps, waiver_refusals = _stamp_refire_waivers(
            plan_id, waived, closing_head, f'operator close of {step}: {rationale}'
        )

    result: dict[str, Any] = {
        'status': 'success',
        'plan_id': plan_id,
        'step': step,
        'outcome': 'done',
        'head': closing_head,
        'may_close': OPERATOR_OVERRIDE,
        'acceptance': OPERATOR_OVERRIDE,
        'rationale': rationale,
        'accepted_count': len(accepted),
        'accepted': accepted,
        'accepted_removals': [
            str(entry.get('identity') or entry.get('path') or '') for entry in accepted_removal_entries
        ],
        'accepted_removals_recorded': accepted_removals_recorded,
        'accepted_scope': accepted_scope_entries,
        'accepted_scope_recorded': accepted_scope_recorded,
        'state_rule': rule,
        'state_findings_resolved': len(state.get('resolved', [])) if state_resolved else 0,
        'waived_steps': waived_steps,
        'override_head_recorded': override_head_recorded,
    }
    if override_head_error:
        result['override_head_error'] = override_head_error
    if accepted_removals_warning:
        result['accepted_removals_warning'] = accepted_removals_warning
    if accepted_removals_error:
        result['accepted_removals_error'] = accepted_removals_error
    if accepted_scope_warning:
        result['accepted_scope_warning'] = accepted_scope_warning
    if accepted_scope_error:
        result['accepted_scope_error'] = accepted_scope_error
    if (
        not_accepted
        or not state_resolved
        or waiver_refusals
        or override_head_error
        or accepted_removals_error
        or accepted_scope_error
    ):
        result['status'] = 'error'
        result['error'] = 'close_incomplete'
        result['not_accepted'] = not_accepted
        result['state_error'] = None if state_resolved else state.get('message', '')
        result['waiver_refusals'] = waiver_refusals
        result['message'] = (
            f'Step {step!r} was recorded done at {closing_head}, but the close did not complete: '
            'see not_accepted, state_error, waiver_refusals, override_head_error, '
            'accepted_removals_error and accepted_scope_error for what did not land.'
        )
    completion_warning = marked.get('warning')
    if isinstance(completion_warning, str) and completion_warning:
        result['warning'] = completion_warning
    return result
