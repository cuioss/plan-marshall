#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Shared base module for CI provider scripts (GitHub, GitLab).

Provides unified CLI runner, auth checker, error output, parser builder,
command dispatch, polling framework, and CI check formatting.
Each provider imports from here and supplies provider-specific handler
functions and CLI details.

This module re-exports commonly used helpers from sibling skill scripts
(toon_parser, file_ops) so that CI provider scripts can import everything
they need from ``ci_base`` alone.
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from file_ops import (  # noqa: F401
    PlanNotFoundError,
    get_plan_dir,
    output_toon,
    require_plan_exists,
    resolve_plan_context,
    safe_main,
)
from input_validation import (
    add_plan_id_arg,
    parse_args_with_toon_errors,
)
from toon_parser import BlockScalar, parse_toon, serialize_toon  # noqa: F401

# Exit codes
EXIT_SUCCESS = 0

# ---------------------------------------------------------------------------
# Merge-queue eligibility vocabulary (shared across providers)
# ---------------------------------------------------------------------------
# The `repo merge-queue probe` verb returns exactly one of these discriminators
# so the marshall-steward provisioning step (D3) and the manage-config set-time
# validation (D4) can branch on a provider-independent value:
#
#   eligible_configured   — the platform merge queue is available AND already
#                           configured on the target branch/project (a re-run is
#                           a no-op).
#   eligible_unconfigured — available but NOT yet configured; `enable` will
#                           configure it.
#   ineligible            — the platform gates the feature off for this repo /
#                           project (e.g. GitLab merge trains require Premium /
#                           Ultimate, or a GitHub org policy disallows it).
#   unsupported           — the provider abstraction cannot probe/enable the
#                           feature at all (reserved; probe never silently
#                           degrades to this without an explicit reason).
MERGE_QUEUE_ELIGIBLE_CONFIGURED = 'eligible_configured'
MERGE_QUEUE_ELIGIBLE_UNCONFIGURED = 'eligible_unconfigured'
MERGE_QUEUE_INELIGIBLE = 'ineligible'
MERGE_QUEUE_UNSUPPORTED = 'unsupported'

# The two probe outcomes that permit enabling `use_merge_queue`. The set-time
# validation (D4) rejects the config set when the probe returns a value OUTSIDE
# this set.
MERGE_QUEUE_ELIGIBLE_STATES = frozenset({MERGE_QUEUE_ELIGIBLE_CONFIGURED, MERGE_QUEUE_ELIGIBLE_UNCONFIGURED})

# ---------------------------------------------------------------------------
# `pr view` failure-cause vocabulary (shared across providers)
# ---------------------------------------------------------------------------
# `view_pr_data` returns ONE error envelope for three materially different
# causes — an auth failure, a non-zero provider call, and an unparseable
# response — and its human `error` message is hard-coded to the no-PR wording on
# the middle arm. A consumer reading "not success" as "no PR exists" therefore
# treats an auth or transient failure as an absent PR, and `create-pr` acts on
# exactly that reading: a transient failure on a branch that ALREADY has an open
# PR opens a DUPLICATE.
#
# `error_cause` is the machine-readable discriminator. It is carried ADDITIVELY:
# the `error` message, the `status` value, and every exit code are unchanged, so
# no existing consumer's behaviour moves until it opts in by reading the field.
PR_VIEW_CAUSE_AUTH_FAILED = 'auth_failed'
PR_VIEW_CAUSE_NO_PR = 'no_pr_found'
PR_VIEW_CAUSE_PROVIDER_FAILED = 'provider_call_failed'
PR_VIEW_CAUSE_MALFORMED_RESPONSE = 'malformed_response'

PR_VIEW_CAUSES = frozenset(
    {
        PR_VIEW_CAUSE_AUTH_FAILED,
        PR_VIEW_CAUSE_NO_PR,
        PR_VIEW_CAUSE_PROVIDER_FAILED,
        PR_VIEW_CAUSE_MALFORMED_RESPONSE,
    }
)

#: The ONE cause on which a caller may conclude the PR genuinely does not exist
#: and act on that absence (create one). Every other cause leaves the question
#: UNANSWERED, which is not the same as answered "no".
PR_VIEW_CAUSE_SAFE_TO_CREATE = PR_VIEW_CAUSE_NO_PR

#: Provider stderr signatures that POSITIVELY identify "this branch has no
#: PR/MR" — `gh pr view` and `glab mr view` respectively. Substring-matched
#: case-insensitively because both CLIs interpolate the branch name into the
#: sentence.
_NO_PR_STDERR_SIGNATURES = (
    'no pull requests found',
    'no open pull requests found',
    'no merge requests found',
    'no open merge requests found',
)


def classify_pr_view_failure(stderr: str) -> str:
    """Classify a non-zero ``pr view`` exit as a genuine absence or a real failure.

    FAIL-CLOSED by construction: only a stderr that positively matches a
    provider's own "no pull/merge requests found" signature resolves to
    :data:`PR_VIEW_CAUSE_NO_PR`. Anything unrecognised — a network error, a
    permission error, a rate limit, an empty stderr — resolves to
    :data:`PR_VIEW_CAUSE_PROVIDER_FAILED`.

    The polarity is the whole point: concluding "no PR exists" from a failure
    nobody could read is what opens the duplicate. An unreadable failure must
    leave the question unanswered, never answer it in the direction that acts.
    """
    haystack = (stderr or '').lower()
    if any(signature in haystack for signature in _NO_PR_STDERR_SIGNATURES):
        return PR_VIEW_CAUSE_NO_PR
    return PR_VIEW_CAUSE_PROVIDER_FAILED


# ---------------------------------------------------------------------------
# Auto-merge routing note (advisory, shared across providers)
# ---------------------------------------------------------------------------
# `phase-6-finalize/standards/branch-cleanup.md` § "Merge routing
# (`use_merge_queue`)" declares a CLOSED dispatch set: the step reaches only
# `ci pr safe-merge` (use_merge_queue: false) and `ci pr merge-queue`
# (use_merge_queue: true). `ci pr merge` and `ci pr auto-merge` are unreachable
# from it.
#
# `pr auto-merge` is nonetheless the ONE sanctioned exception among the
# merge-shaped verbs, because it SELF-ROUTES: against a configured queue/train
# the platform enqueues rather than merging immediately, so it is never in the
# close-unmerged unsafe state and a blanket refusal would break the legitimate
# enqueue-via-auto-merge path. The handling is therefore probe-and-REPORT.
#
# This note is the report. It is ADVISORY and rides on a SUCCEEDING call: it
# records that a verb the documented routing does not dispatch was nonetheless
# dispatched against a queued target, so the divergence is observable in the
# response rather than only reconstructible from the routing table. It is
# single-sourced here because both providers publish the identical three fields
# — the route is a property of the documented routing table, not of a provider.
AUTO_MERGE_ROUTING_NOTE: dict[str, str] = {
    # The verb branch-cleanup.md's routing table dispatches for this key value.
    'documented_route': 'ci pr merge-queue',
    # The routing-table branch a configured queue/train corresponds to.
    'expected_branch': 'use_merge_queue: true',
    # The verb that actually reached the platform.
    'dispatched_verb': 'ci pr auto-merge',
}

# ---------------------------------------------------------------------------
# Body store (path-allocate pattern for PR/issue/comment bodies)
# ---------------------------------------------------------------------------

# Valid body "kinds" — each identifies a distinct consumer surface.
BODY_KIND_PR_CREATE = 'pr-create'
BODY_KIND_PR_EDIT = 'pr-edit'
BODY_KIND_PR_REPLY = 'pr-reply'
BODY_KIND_PR_THREAD_REPLY = 'pr-thread-reply'
BODY_KIND_ISSUE_CREATE = 'issue-create'
BODY_KIND_ISSUE_COMMENT = 'issue-comment'

VALID_BODY_KINDS = frozenset(
    {
        BODY_KIND_PR_CREATE,
        BODY_KIND_PR_EDIT,
        BODY_KIND_PR_REPLY,
        BODY_KIND_PR_THREAD_REPLY,
        BODY_KIND_ISSUE_CREATE,
        BODY_KIND_ISSUE_COMMENT,
    }
)

# The ONE command that allocates a scratch path for each body kind. A consumer
# that finds no prepared body names the command for ITS kind: "call the matching
# prepare-body subcommand" is unfollowable for a thread reply, which no
# prepare-body slot serves — `pr prepare-comment` carries the `--for` flag.
BODY_PREPARE_COMMANDS = {
    BODY_KIND_PR_CREATE: 'ci pr prepare-body --for create',
    BODY_KIND_PR_EDIT: 'ci pr prepare-body --for edit',
    BODY_KIND_PR_REPLY: 'ci pr prepare-comment --for reply',
    BODY_KIND_PR_THREAD_REPLY: 'ci pr prepare-comment --for thread-reply',
    BODY_KIND_ISSUE_CREATE: 'ci issue prepare-body',
    BODY_KIND_ISSUE_COMMENT: 'ci issue prepare-comment',
}

# Registration-time completeness: a body kind added to VALID_BODY_KINDS without a
# command here would leave that kind's refusal with no followable guidance — the
# defect this map exists to remove. The set is defined in THIS module, so the
# assertion is the derivation: one closed vocabulary, checked once at import.
assert set(BODY_PREPARE_COMMANDS) == VALID_BODY_KINDS, (
    'BODY_PREPARE_COMMANDS must cover exactly VALID_BODY_KINDS: '
    f'missing={sorted(VALID_BODY_KINDS - set(BODY_PREPARE_COMMANDS))} '
    f'extra={sorted(set(BODY_PREPARE_COMMANDS) - VALID_BODY_KINDS)}'
)

_BODY_SLOT_RE = re.compile(r'\A[a-z0-9][a-z0-9-]{0,127}\Z')

#: The plan-less sentinel and the slot every body verb defaults to. Two plan-less
#: callers share ONE store (a runbook lane, a ledger land, a steward landing), so
#: the default slot is a single file: a second caller writing it between the first
#: caller's `prepare-body` and its `create` makes the first consume the second's
#: body. That mechanism is what the per-caller slot removes; a pull request whose
#: body describes another plan is consistent with it.
_NO_PLAN_SENTINEL = 'NO_PLAN'
_DEFAULT_BODY_SLOT = 'default'


def _resolve_body_slot(slot: str | None) -> str:
    """Validate an optional slot identifier; default to 'default'.

    The length bound keeps a slot one path segment while letting a caller use its
    natural name as the slot: a runbook lane's own identifier is its plan id, and
    an artificial short name would be a second spelling of the same thing.
    """
    if slot is None or slot == '':
        return _DEFAULT_BODY_SLOT
    if not _BODY_SLOT_RE.fullmatch(slot):
        raise ValueError(f"Invalid slot '{slot}': must match [a-z0-9][a-z0-9-]{{0,127}}")
    return slot


def _refuse_shared_planless_slot(plan_id: str, slot: str | None) -> dict[str, Any] | None:
    """Return the refusal for the plan-less shared default slot, or ``None``.

    Under ``NO_PLAN`` the body store is one shared directory, so the default slot
    is one file every plan-less caller writes. Requiring a named slot is what makes
    two concurrent callers unable to cross-feed: each names its own, and a caller
    that forgets one is refused here rather than silently consuming or overwriting
    a sibling's body.
    """
    if plan_id != _NO_PLAN_SENTINEL:
        return None
    try:
        resolved = _resolve_body_slot(slot)
    except ValueError as exc:
        return {'status': 'error', 'error': 'invalid_slot', 'message': str(exc)}
    if resolved != _DEFAULT_BODY_SLOT:
        return None
    return {
        'status': 'error',
        'error': 'shared_body_slot_refused',
        'plan_id': plan_id,
        'message': (
            'the NO_PLAN body store is shared by every plan-less caller, so the default slot is refused: '
            'pass --slot {your-own-name} on this call and on every consuming call'
        ),
    }


def normalize_issue_ref(issue: str) -> str:
    """Normalize a GitHub/GitLab issue reference to its bare number/IID.

    Accepts either a bare number (returned unchanged) or a full issue URL
    (e.g. ``https://github.com/o/r/issues/42`` or
    ``https://gitlab.com/o/r/-/issues/42``) and extracts the trailing
    identifier. The ``--issue`` argument advertises "Issue number or URL", but
    ``glab issue note`` does not accept a full URL and the return-dict
    ``issue_number`` field must carry a normalized number per the
    ``issue-operations.md`` contract; normalizing here honors both. Preserves a
    silent-fail contract: an unparseable value is returned unchanged rather than
    raising.
    """
    ref = str(issue)
    if '/issues/' in ref:
        try:
            ref = ref.split('/issues/')[1].split('/')[0].split('?')[0].split('#')[0]
        except (IndexError, ValueError):
            return str(issue)
    return ref


def get_body_path(plan_id: str, kind: str, slot: str | None = None) -> Path:
    """Return the script-owned scratch path for a body of the given kind.

    The layout is `<plan>/work/ci-bodies/{kind}-{slot}.md`. The file is NOT
    created here — callers use `prepare_body` to allocate and pre-create the
    parent directory, then write content with their native Write/Edit tools.
    """
    if kind not in VALID_BODY_KINDS:
        raise ValueError(f"Invalid body kind '{kind}'. Valid kinds: {sorted(VALID_BODY_KINDS)}")
    resolved_slot = _resolve_body_slot(slot)
    return get_plan_dir(plan_id) / 'work' / 'ci-bodies' / f'{kind}-{resolved_slot}.md'


def prepare_body(plan_id: str, kind: str, slot: str | None = None) -> dict[str, Any]:
    """Allocate a scratch path for a body of the given kind.

    Creates the parent directory and returns a structured result the
    caller can emit verbatim from a prepare-body subcommand.
    """
    try:
        resolved_slot = _resolve_body_slot(slot)
    except ValueError as e:
        return {'status': 'error', 'error': 'invalid_slot', 'message': str(e)}

    refusal = _refuse_shared_planless_slot(plan_id, resolved_slot)
    if refusal is not None:
        return refusal

    # Guard at script side: refuse to materialise a body path under a plan
    # directory that doesn't exist (and was never initialised by phase-1).
    # Without this guard the `path.parent.mkdir(parents=True, ...)` below
    # silently creates an orphan plan tree just to hold a scratch body file.
    #
    # ``ensure=True`` is what makes the plan-less path work WITHOUT a second
    # guard: for a real plan id the resolver applies exactly the
    # ``require_plan_exists`` check this replaced (same ``PlanNotFoundError``),
    # while the ``NO_PLAN`` sentinel is materialized on demand — directory AND
    # ``status.json`` — so it satisfies that same check rather than needing a
    # carve-out around it. A sentinel special case here would be the second
    # plan-less convention this deliverable exists to remove.
    try:
        resolve_plan_context(plan_id, ensure=True)
    except PlanNotFoundError as exc:
        return {
            'status': 'error',
            'error': 'plan_not_found',
            'message': str(exc),
            'plan_id': plan_id,
            'plan_dir': str(exc.plan_dir),
        }

    path = get_body_path(plan_id, kind, resolved_slot)
    path.parent.mkdir(parents=True, exist_ok=True)

    return {
        'status': 'success',
        'plan_id': plan_id,
        'kind': kind,
        'slot': resolved_slot,
        'path': str(path),
        'exists': path.exists(),
        'note': 'Write the body content to this path, then call the matching consume subcommand (e.g. `pr create --plan-id ...`).',
    }


def read_and_consume_body(
    plan_id: str,
    kind: str,
    slot: str | None = None,
    *,
    required: bool = True,
) -> tuple[str | None, dict[str, Any] | None]:
    """Read a prepared body file for consumption.

    Returns ``(content, None)`` on success. On failure returns ``(None, error_dict)``.
    The scratch file is NOT deleted here — providers should call
    ``delete_consumed_body`` after the downstream CLI invocation succeeds
    (keeping the file around on failure so the caller can retry).

    Args:
        plan_id: Plan identifier (required).
        kind: One of the `BODY_KIND_*` constants.
        slot: Optional slot identifier (defaults to 'default').
        required: If True (default), a missing/empty file is an error. If
            False, returns ``('', None)`` so callers can treat the body as
            optional (e.g. pr edit where only the title changes).
    """
    if not plan_id:
        return None, {
            'status': 'error',
            'error': 'missing_plan_id',
            'message': '--plan-id is required to consume a prepared body.',
        }

    refusal = _refuse_shared_planless_slot(plan_id, slot)
    try:
        # The SLOT is validated here, before the kind, so an invalid slot answers
        # `invalid_slot` (the error the shared-slot check computed) rather than being
        # reported as `invalid_kind` by the path builder.
        resolved_slot = _resolve_body_slot(slot)
    except ValueError as exc:
        return None, {'status': 'error', 'error': 'invalid_slot', 'message': str(exc)}
    try:
        path = get_body_path(plan_id, kind, resolved_slot)
    except ValueError as e:
        return None, {'status': 'error', 'error': 'invalid_kind', 'message': str(e)}

    if refusal is not None:
        # A plan-less caller that consumes an OPTIONAL body and has none is not
        # reading a shared file at all (a title-only `pr edit`), so the refusal
        # applies only where a body would actually be read — including the case
        # where the shared default file exists and could be somebody else's.
        if required or path.exists():
            return None, refusal
        return '', None

    if not path.exists():
        if not required:
            return '', None
        # The recovery command must be COPY-PASTEABLE: both prepare verbs require
        # --plan-id, and a non-default slot without --slot would allocate a
        # different body. The quoted values are the ones this call resolved.
        command = BODY_PREPARE_COMMANDS.get(kind, 'the matching prepare verb')
        return None, {
            'status': 'error',
            'error': 'body_not_prepared',
            'kind': kind,
            'path': str(path),
            'message': (
                f'No prepared body for kind={kind} plan_id={plan_id}. '
                f'Allocate one with `{command} --plan-id {shlex.quote(plan_id)} '
                f'--slot {shlex.quote(_resolve_body_slot(slot))}` and write the body content to the '
                f'path it returns.'
            ),
        }

    content = path.read_text(encoding='utf-8')
    if not content.strip() and required:
        return None, {
            'status': 'error',
            'error': 'body_empty',
            'kind': kind,
            'path': str(path),
            'message': f'Prepared body file is empty: {path}',
        }
    return content, None


def delete_consumed_body(plan_id: str, kind: str, slot: str | None = None) -> None:
    """Delete a previously-consumed scratch body. Silent on failure."""
    try:
        path = get_body_path(plan_id, kind, slot)
        if path.exists():
            path.unlink()
    except (OSError, ValueError):
        pass


def add_body_consumer_args(subparser: argparse.ArgumentParser) -> None:
    """Register the `--plan-id` + `--slot` arguments required by every consumer.

    Used on subcommands that now consume a prepared scratch body instead of a
    raw CLI argument (`pr create`, `pr edit`, `pr reply`, `pr thread-reply`,
    `issue create`, `issue comment`).
    """
    subparser.add_argument(
        '--plan-id',
        required=True,
        help='Plan identifier bound to the prepared body file',
    )
    subparser.add_argument(
        '--slot',
        default=None,
        help='Optional body slot identifier matching the prior prepare-body call (default: "default")',
    )


# Leaf verbs that declare their own required `--plan-id` downstream of the
# router: every subcommand wired via `add_body_consumer_args` above
# (`create`, `edit`, `reply`, `thread-reply`, `comment`) plus the `prepare-*`
# allocators that declare `--plan-id` via `add_plan_id_arg`. The CI router
# (`ci.py`) reinjects a router-position `--plan-id` for exactly this set, so
# the set lives here beside the registration helper it mirrors and cannot
# drift from it.
BODY_CONSUMER_VERBS = frozenset(
    {'create', 'edit', 'reply', 'thread-reply', 'comment', 'prepare-body', 'prepare-comment'}
)


# Shared defaults for CI polling operations.
#
# `DEFAULT_CI_TIMEOUT` is resolved at module load via `_resolve_ci_timeout()`:
#   1. Read `plan.phase-6-finalize.checks_wait_timeout_seconds` from marshal.json
#      when the file is present and the key is set — the project-level override.
#      The timeout is a finalize wait-policy owned by phase-6-finalize.
#   2. Fall back to 600 seconds when marshal.json is absent OR the key is
#      unset. The 600s baseline replaces the prior hard-coded 300s default
#      after verify jobs were observed taking 318s+ on hot CI runners.
# The explicit `--timeout` CLI flag on each polling subparser ALWAYS wins —
# argparse-supplied values override the module-level default.
def _resolve_ci_timeout() -> int:
    """Resolve the default polling timeout from marshal.json with safe fallback.

    Returns:
        Integer seconds. 600 when marshal.json is absent OR the key is unset
        OR any read/parse error occurs (the resolver never raises — a missing
        or malformed config falls back to the conservative 600s baseline so
        the CLI remains usable outside a plan-marshall project).
    """
    try:
        # _config_core triggers get_base_dir() at import time, which raises
        # RuntimeError when no git root is resolvable from cwd. Catching
        # Exception broadly here is deliberate — the resolver MUST NOT raise
        # under any project state; falling back to 600s keeps the CLI usable.
        from _config_core import is_initialized, load_config
    except Exception:
        return 600
    try:
        if not is_initialized():
            return 600
        cfg = load_config()
        finalize_section = cfg.get('plan', {}).get('phase-6-finalize', {}) or {}
        value = finalize_section.get('checks_wait_timeout_seconds')
        if isinstance(value, int) and value > 0:
            return value
        return 600
    except Exception:
        return 600


DEFAULT_CI_TIMEOUT = _resolve_ci_timeout()  # seconds, see resolver above
DEFAULT_CI_INTERVAL = 30  # seconds
CI_LOG_TRUNCATE_LINES = 200

#: The two scopes of the ``checks logs`` verb. ``failed`` is the default and is
#: the failure-triage read; ``full`` reads a run's log regardless of conclusion.
CI_LOG_SCOPE_FAILED = 'failed'
CI_LOG_SCOPE_FULL = 'full'
CI_LOG_SCOPES: tuple[str, ...] = (CI_LOG_SCOPE_FAILED, CI_LOG_SCOPE_FULL)

#: run-configuration.json command key under which the adaptive CI-wait budget is
#: persisted. The ``checks wait --adaptive`` path seeds its ceiling from — and
#: records observed durations back into — this key via ``manage-run-config``'s
#: ``timeout get/set``, the SAME ratchet ``ci_complete_precondition`` drives.
CI_WAIT_TIMEOUT_KEY = 'ci:wait'


# ---------------------------------------------------------------------------
# Wait-mechanism observability (shared across every wait arm)
# ---------------------------------------------------------------------------

#: Closed vocabulary naming the mechanism a long-running wait actually ran on.
#: The CI arm selects between ``seed_only`` / ``watch_tail`` / ``poll_fallback``;
#: the build arm between ``daemon_longpoll`` (routed), ``in_process_fallback``
#: (ran in-process), and ``no_build`` (the ``execution_mode=daemon`` hard refusal
#: — routing was unavailable, so the build was refused and NOTHING ran, in-process
#: or otherwise). One shared vocabulary means a single ``mechanism=`` log query
#: covers both arms.
WAIT_MECHANISMS = frozenset(
    {
        'seed_only',
        'watch_tail',
        'poll_fallback',
        'daemon_longpoll',
        'in_process_fallback',
        'no_build',
    }
)

#: Closed vocabulary naming how the CALLER launched the wait. A script cannot
#: observe whether it was launched detached or inline, so the value is supplied
#: explicitly and recorded as ``undeclared`` when the caller did not declare it —
#: a caller that skips the declaration is itself visible in the log rather than
#: being laundered into a plausible-looking default.
WAIT_DISPATCH_MODES = frozenset({'detached', 'inline', 'undeclared'})

#: The mechanisms that are a degrade from their arm's primary realisation. A
#: record naming one of these is emitted at ``WARNING`` so a silent degrade is
#: greppable at a level distinct from a clean resolution.
_WAIT_FALLBACK_MECHANISMS = frozenset({'poll_fallback', 'in_process_fallback'})

_WAIT_CONTROL_CHAR_PATTERN = re.compile(r'[\x00-\x1f\x7f]')
"""C0 control characters (incl. ``\\n`` / ``\\r``) plus DEL, stripped from every
value interpolated into a ``[WAIT]`` message. The plan-scoped work log is a
line-oriented plain-text format parsed back by a per-line header regex, and
``wait_target`` derives from a caller-supplied PR/MR identifier, so an
unsanitized embedded newline could forge a fake header line (CWE-117)."""


def _sanitize_wait_value(value: Any) -> str:
    """Strip control characters so *value* is safe to interpolate into a message."""
    return _WAIT_CONTROL_CHAR_PATTERN.sub('', str(value))


def record_wait_mechanism(
    *,
    plan_id: str | None,
    consumer: str,
    wait_mechanism: str,
    dispatch: str,
    wait_target: str,
    outcome: str,
) -> None:
    """Write one ``[WAIT]`` work-log record naming the mechanism a wait ran on.

    Emits a single line of the form::

        [WAIT] consumer=ci-wait mechanism=watch_tail dispatch=undeclared target=pr#123 outcome=success

    through ``plan_logging.log_entry('work', plan_id, level, message)`` — the same
    captured work-log substrate ``manage-logging``'s work verb and the build
    server's ``_audit_log`` write through, so the record is never emitted only at
    an uncaptured Python log level. The level is ``WARNING`` when the mechanism is
    a fallback (see :data:`_WAIT_FALLBACK_MECHANISMS`) or the outcome is
    ``deadline_exceeded``, and ``INFO`` otherwise.

    Contract: **best-effort**. A falsy ``plan_id`` is a no-op (a plan-less CI call
    has no work log), an out-of-vocabulary ``wait_mechanism`` / ``dispatch`` is a
    no-op, and any ``plan_logging`` import or write failure is swallowed. Nothing
    inside this helper can abort or alter the wait it records.

    Args:
        plan_id: Plan whose work log receives the record; falsy is a no-op.
        consumer: The wait arm emitting the record (e.g. ``ci-wait``).
        wait_mechanism: A member of :data:`WAIT_MECHANISMS` — what the script
            actually did, always deterministically observable.
        dispatch: A member of :data:`WAIT_DISPATCH_MODES` — how the caller
            launched the wait, ``undeclared`` when the caller did not say.
        wait_target: The wait's subject (e.g. ``pr#123``).
        outcome: The wait's resolution (e.g. ``success`` / ``failure`` /
            ``deadline_exceeded``).
    """
    if not plan_id:
        return
    if wait_mechanism not in WAIT_MECHANISMS or dispatch not in WAIT_DISPATCH_MODES:
        return

    level = 'WARNING' if wait_mechanism in _WAIT_FALLBACK_MECHANISMS or outcome == 'deadline_exceeded' else 'INFO'
    message = (
        f'[WAIT] consumer={_sanitize_wait_value(consumer)} '
        f'mechanism={wait_mechanism} '
        f'dispatch={dispatch} '
        f'target={_sanitize_wait_value(wait_target)} '
        f'outcome={_sanitize_wait_value(outcome)}'
    )
    try:
        from plan_logging import log_entry

        log_entry('work', plan_id, level, message)
    except Exception:
        # Best-effort: a missing plan_logging module or a write failure must
        # never abort the wrapped wait. Mirrors the lazy-import degrade
        # convention already used for resolve_project_dir / manage_ci_artifacts.
        return


# ---------------------------------------------------------------------------
# CLI execution
# ---------------------------------------------------------------------------

# Process-global default working directory for all CLI subprocess invocations.
# Set via set_default_cwd() from the top-level router when --project-dir is
# supplied. When None, subprocesses inherit the Python process cwd. This exists
# so every gh/glab call in every provider can be redirected at a worktree path
# without threading the value through every handler signature — callers that
# need a per-call override can still pass `cwd=` explicitly to run_cli.
_DEFAULT_CWD: str | None = None


def extract_project_dir(argv: list[str]) -> tuple[str | None, list[str]]:
    """Strip an optional top-level ``--project-dir PATH`` flag from *argv*.

    Returns ``(project_dir_or_none, remaining_argv)``. Supports both the
    ``--project-dir PATH`` and ``--project-dir=PATH`` forms. Only the first
    occurrence is consumed; a second occurrence is left untouched so the
    downstream provider parser can reject it as unknown.

    Shared helper used by ``ci.py`` and all provider front-ends
    (``github_pr.py``, ``github_ops.py``, ``gitlab_pr.py``, ``gitlab_ops.py``,
    ``sonar.py``, ``sonar_rest.py``). Pre-parsing avoids forcing every
    downstream ``argparse`` layer to know about the router flag.

    See :func:`extract_routing_args` for the canonical entry point that
    consumes both ``--project-dir`` and ``--plan-id`` together and
    enforces the two-state contract (mutually exclusive flags).
    """
    project_dir: str | None = None
    out: list[str] = []
    consumed = False
    i = 0
    import sys as _sys

    while i < len(argv):
        token = argv[i]
        if not consumed and token == '--project-dir':
            if i + 1 >= len(argv):
                print(
                    'Error: --project-dir requires a PATH argument',
                    file=_sys.stderr,
                )
                _sys.exit(2)
            project_dir = argv[i + 1]
            consumed = True
            i += 2
            continue
        if not consumed and token.startswith('--project-dir='):
            project_dir = token.split('=', 1)[1]
            if not project_dir:
                print(
                    'Error: --project-dir requires a non-empty PATH',
                    file=_sys.stderr,
                )
                _sys.exit(2)
            consumed = True
            i += 1
            continue
        out.append(token)
        i += 1
    return project_dir, out


# ---------------------------------------------------------------------------
# Subcommand token registry (registration-driven boundary set)
# ---------------------------------------------------------------------------
# The token set that _split_at_subcommand uses to locate the subcommand
# boundary in argv is built lazily from build_parser() and extended by
# provider scripts that expose top-level subcommand tokens not registered in
# build_parser (e.g. 'fetch-comments', 'fetch_findings', 'post_responses' from
# github_pr.py / gitlab_pr.py, and 'fetch_findings' / 'post_responses' from
# sonar.py). Callers must invoke register_subcommands() before calling
# extract_routing_args() for custom tokens to take effect.

_KNOWN_SUBCOMMANDS_CACHE: frozenset[str] | None = None


def get_known_subcommands() -> frozenset[str]:
    """Return the canonical set of known CI router subcommand tokens.

    Bootstraps lazily from ``build_parser()``'s top-level subparsers.choices
    on first call so the set is always derived from the registered argparse
    surface rather than a manually maintained literal.  Extra tokens added by
    provider scripts via :func:`register_subcommands` are merged in.

    Thread safety: not guaranteed — intended for single-threaded CLI use.
    """
    global _KNOWN_SUBCOMMANDS_CACHE
    if _KNOWN_SUBCOMMANDS_CACHE is None:
        # Bootstrap from the shared build_parser() defined later in this module.
        # No import cycle: build_parser is a plain function in the same module.
        parser, _, _, _, _ = build_parser('_subcommand_discovery')
        choices: set[str] = set()
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                choices.update(action.choices.keys())
                break
        _KNOWN_SUBCOMMANDS_CACHE = frozenset(choices)
    return _KNOWN_SUBCOMMANDS_CACHE


def register_subcommands(tokens: frozenset[str] | set[str]) -> None:
    """Extend the known subcommand registry with additional tokens.

    Called by provider scripts that expose top-level subcommand tokens not
    registered in ``build_parser`` (for example ``'fetch-comments'``,
    ``'fetch_findings'`` and ``'post_responses'`` from ``github_pr.py`` /
    ``gitlab_pr.py``, and ``'fetch_findings'`` / ``'post_responses'`` from
    ``sonar.py``).

    Safe to call multiple times; each call merges *tokens* into the existing
    registry.  Must be called **before** :func:`extract_routing_args` for the
    new tokens to influence subcommand-boundary detection.

    Example (at module level in a provider script)::

        from ci_base import register_subcommands
        register_subcommands({'fetch-comments', 'fetch_findings', 'post_responses'})
    """
    global _KNOWN_SUBCOMMANDS_CACHE
    current = get_known_subcommands()
    _KNOWN_SUBCOMMANDS_CACHE = current | frozenset(tokens)


def extract_routing_args(argv: list[str]) -> tuple[str | None, list[str]]:
    """Pre-parse ``--project-dir`` AND ``--plan-id`` and return the resolved cwd.

    Implements the two-state contract documented in
    ``script_shared/scripts/resolve_project_dir.py`` for the CI router
    and provider front-ends. Wraps :func:`extract_project_dir` and
    :func:`script_shared.resolve_project_dir.extract_plan_id` so that
    callers can swap a single ``extract_project_dir`` line for one
    ``extract_routing_args`` call and gain ``--plan-id`` support.

    Routing-vs-subcommand disambiguation: ``--plan-id`` at the **router
    level** (i.e., before the first token in the known subcommand registry;
    see :func:`get_known_subcommands`) is consumed for worktree resolution.
    ``--plan-id`` or ``--project-dir`` appearing AFTER a subcommand token is
    NOT consumed for routing — it passes through in ``remaining_argv`` so
    that body-consumer subcommands (e.g. ``pr prepare-body``, ``pr create``,
    ``issue create``) can declare and consume their own ``--plan-id``
    argument via their argparse subparser. The router returns
    ``resolved=None`` in this case (no router-level routing flag was found
    before the subcommand boundary).

    Returns:
        ``(resolved_project_dir, remaining_argv)``. ``resolved_project_dir``
        is ``None`` when neither flag was supplied (callers preserve the
        previous "inherit cwd" behaviour); otherwise it is an absolute
        path resolved through ``file_ops.resolve_plan_context`` — the single
        plan-context resolver, which owns the ``manage-status
        get-worktree-path`` channel — for ``--plan-id``, or returned verbatim
        for ``--project-dir``. The ``NO_PLAN`` sentinel is an accepted
        ``--plan-id`` value and resolves to the main checkout.

    Side effects:
        Prints a structured TOON error and exits with code 2 when both
        flags are supplied or when ``--plan-id`` resolution fails.
        Mirrors the historical behaviour of :func:`extract_project_dir`
        which also calls ``sys.exit(2)`` on malformed input.
    """
    project_dir, after_project = extract_project_dir(argv)

    # Slice the argv at the first known subcommand token. Only the prefix
    # is searched for ``--plan-id`` (router-level); the suffix (subcommand
    # and its arguments) is the post-subcommand portion. ``--project-dir``
    # is already stripped from any position by ``extract_project_dir``
    # above. Subcommand-level ``--plan-id`` (declared by body-consumer
    # subparsers such as ``pr prepare-body``) survives in ``post`` and is
    # consumed by the subcommand parser downstream — no guard is needed
    # at the routing layer.
    pre, post = _split_at_subcommand(after_project)

    # Lazy import — keeps the dependency optional so older test fixtures
    # that monkeypatch ci_base in isolation do not need to satisfy the
    # full PYTHONPATH for resolve_project_dir.
    try:
        from resolve_project_dir import (
            MutuallyExclusiveArgsError,
            WorktreeResolutionError,
            emit_mutually_exclusive_error,
            emit_worktree_error,
            extract_plan_id,
            resolve_project_dir,
        )
    except ImportError:
        # Fall back to the legacy single-flag behaviour when the helper
        # is not on the import path (e.g., minimal smoke tests). Callers
        # that opt into ``--plan-id`` must ship the helper alongside.
        return project_dir, after_project

    plan_id, pre_remaining = extract_plan_id(pre)
    remaining = pre_remaining + post

    if plan_id is None and project_dir is None:
        return None, remaining

    try:
        resolved = resolve_project_dir(plan_id, project_dir, default=None)
    except MutuallyExclusiveArgsError:
        # Local fallback for output_error — defer to print() so we don't
        # introduce a cycle with the format_toon helper that may live in
        # a sibling module.
        from toon_parser import serialize_toon

        print(serialize_toon(emit_mutually_exclusive_error(plan_id, project_dir)))
        sys.exit(2)
    except WorktreeResolutionError as exc:
        from toon_parser import serialize_toon

        assert plan_id is not None  # only reachable when plan_id was supplied
        print(serialize_toon(emit_worktree_error(plan_id, exc)))
        sys.exit(2)

    return resolved, remaining


def _split_at_subcommand(argv: list[str]) -> tuple[list[str], list[str]]:
    """Return ``(pre_subcommand, post_subcommand_inclusive)``.

    Walks ``argv`` until the first token in the known subcommand registry
    (see :func:`get_known_subcommands`) is encountered. Returns the prefix
    (router-level args) and the inclusive suffix (subcommand + its own args).
    When no subcommand is found, the entire argv is returned as the prefix
    and the suffix is empty — matching the historical "no subcommand" behaviour.
    """
    tokens = get_known_subcommands()
    for index, token in enumerate(argv):
        if token in tokens:
            return argv[:index], argv[index:]
    return list(argv), []


def resolve_ci_provider(project_dir: Path | str | None = None) -> str | None:
    """Return this project's configured CI provider key, or ``None``.

    THE resolution path, shared by the ``ci`` router and every consumer that must know
    which provider a project routes to before it reads anything. Walk up from
    ``project_dir`` to the directory holding ``.plan/marshal.json``, scan
    ``providers[]`` for the entry with ``category: ci``, and derive the key from its
    ``skill_name`` (``…:workflow-integration-{provider}``).

    ``None`` covers the three answers a caller must treat alike — no ``.plan``
    directory, no ``ci`` provider declared, and a file that cannot be read or parsed —
    because each leaves the provider unresolved, and an unresolved provider is a
    reason to stop rather than a default to assume.
    """
    current = Path(project_dir if project_dir is not None else '.').resolve()
    plan_dir: Path | None = None
    for parent in [current, *current.parents]:
        candidate = parent / '.plan'
        if candidate.is_dir() and (candidate / 'marshal.json').exists():
            plan_dir = candidate
            break
    if plan_dir is None:
        return None
    try:
        config = json.loads((plan_dir / 'marshal.json').read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        print(f'Warning: Failed to read marshal.json: {exc}', file=sys.stderr)
        return None
    for entry in config.get('providers', []):
        if not isinstance(entry, dict) or entry.get('category') != 'ci':
            continue
        name = str(entry.get('skill_name', '')).split(':')[-1]
        prefix = 'workflow-integration-'
        if name.startswith(prefix):
            return name[len(prefix) :]
    return None


def set_default_cwd(cwd: str | None) -> None:
    """Set the process-global default cwd used by run_cli.

    Passing ``None`` restores the default (inherit the current process cwd).
    Intended for the ci.py router to honour ``--project-dir`` without forcing
    every provider handler to plumb the value through its call chain.
    """
    global _DEFAULT_CWD
    _DEFAULT_CWD = cwd


def get_default_cwd() -> str | None:
    """Return the current process-global default cwd (None if unset)."""
    return _DEFAULT_CWD


def run_cli(
    cli_name: str,
    args: list[str],
    *,
    capture_json: bool = False,
    timeout: int = 60,
    not_found_msg: str = '',
    cwd: str | None = None,
) -> tuple[int, str, str]:
    """Run a CLI command and return (returncode, stdout, stderr).

    Args:
        cli_name: CLI executable name (e.g. 'gh', 'glab').
        args: Arguments to pass after the CLI name.
        capture_json: If True, append ``--json`` when not already present
                      (GitHub-specific convenience).
        timeout: Subprocess timeout in seconds.
        not_found_msg: Error message when the CLI binary is missing.
        cwd: Optional working directory for the subprocess. When None, falls
            back to the process-global default set via ``set_default_cwd()``.
            When that is also None, the subprocess inherits the current Python
            process cwd (standard subprocess behaviour).

    Returns:
        Tuple of (returncode, stdout, stderr).
    """
    cmd = [cli_name] + args
    if capture_json and '--json' not in args:
        cmd.append('--json')

    effective_cwd = cwd if cwd is not None else _DEFAULT_CWD

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=effective_cwd,
        )
        return result.returncode, result.stdout, result.stderr
    except FileNotFoundError:
        msg = not_found_msg or f'{cli_name} CLI not found'
        return 127, '', msg
    except subprocess.TimeoutExpired:
        return 124, '', 'Command timed out'
    except Exception as e:
        return 1, '', str(e)


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


def check_auth_cli(
    cli_name: str,
    login_message: str,
    run_fn: Any,
) -> tuple[bool, str]:
    """Check whether *cli_name* is authenticated.

    Args:
        cli_name: Not used directly -- kept for symmetry with previous API.
        login_message: User-facing message on auth failure.
        run_fn: The provider's ``run_<cli>`` wrapper so the auth check goes
                through the same code path as all other calls.

    Returns:
        ``(True, '')`` on success, ``(False, login_message)`` on failure.
    """
    returncode, _, _ = run_fn(['auth', 'status'])
    if returncode != 0:
        return False, login_message
    return True, ''


# ---------------------------------------------------------------------------
# Error output (unified TOON via serialize_toon)
# ---------------------------------------------------------------------------


def make_error(operation: str, error: str, context: str = '') -> dict:
    """Build an error dict for CI operations.

    Returns a dict with status='error' that the caller can return directly.
    The dispatch/main layer handles serialization and output.
    """
    data: dict[str, str] = {'status': 'error', 'operation': operation, 'error': error}
    if context:
        data['context'] = context
    return data


# Keep output_error as a backwards-compatible alias used by ci.py router
def output_error(operation: str, error: str, context: str = '') -> int:
    """Output error in TOON format to stdout and return EXIT_SUCCESS.

    Legacy wrapper -- new code should use make_error() and return the dict.
    Three-tier model: Exit 0 for expected errors (status:error in TOON output).
    """
    data = make_error(operation, error, context)
    print(serialize_toon(data))
    return EXIT_SUCCESS


# ---------------------------------------------------------------------------
# PR landing-state — the deterministic done-ness discriminator for a branch
# ---------------------------------------------------------------------------
#
# A foreign task's change lands in a DIFFERENT repository, so its done-ness
# cannot be read from the host plan's own PR — nothing carries that commit into
# review or merge. `landing-state` measures done-ness at the PR rather than the
# commit by correlating three deterministic observations about ONE branch:
# whether a PR for it is merged, whether a PR for it is open, and whether its
# commit is on a remote at all. The pure correlation lives here, isolated from
# any provider call, so it is unit-testable without a live gh/glab and so both
# providers' `pr landing-state` handlers feed it the SAME two inputs.

#: The closed set of landing states, in refuse-most-first precedence order.
#: Exposed as data so a consumer (the pre-archive gate) and the tests assert the
#: verb's population against its OWN declared set rather than a hand-copied list.
LANDING_STATES: tuple[str, ...] = ('merged', 'pr_open', 'pushed_no_pr', 'unpushed')


def derive_landing_state(pr_states: list[str], pushed: bool) -> str:
    """Correlate a branch's PR states and push state into ONE landing state.

    Args:
        pr_states: The provider's own state spelling for every PR whose head is
            the branch (e.g. ``'OPEN'`` / ``'CLOSED'`` / ``'MERGED'``), in any
            order. Empty when no PR references the branch.
        pushed: True when the branch's commit is present on a remote — a remote
            branch contains it, or an upstream tracking ref carries it.

    Returns:
        One member of :data:`LANDING_STATES`:

        - ``'merged'`` — a PR for the branch is merged; the change landed.
        - ``'pr_open'`` — a PR for the branch is open; the change is in review.
        - ``'pushed_no_pr'`` — the branch is on a remote but no open/merged PR
          carries it. A closed-unmerged PR collapses here too: the change sits on
          a remote branch with nothing carrying it to merge — the exact stranded
          state the pre-archive gate refuses.
        - ``'unpushed'`` — the branch's commit is on no remote.

    PR state is authoritative over push state, so the merged/open checks precede
    the push check: a merged PR reports ``'merged'`` even when ``pushed`` is False,
    because a squash-merged branch's tip never becomes a remote ancestor — reading
    push state first would misreport a landed change as ``'unpushed'``. This
    function sees only its two arguments; whether a merged change is still
    readable after its head branch was deleted depends on the CALLER resolving the
    branch's tip. The handler reaches ``'merged'`` after branch deletion only when
    that resolution finds the branch (locally, on ``origin``, or at the remote) or
    when no branch exists anywhere and the PR listing carries a merged PR.
    """
    normalized = {str(state).strip().upper() for state in pr_states if str(state).strip()}
    if 'MERGED' in normalized:
        return 'merged'
    if 'OPEN' in normalized:
        return 'pr_open'
    return 'pushed_no_pr' if pushed else 'unpushed'


# ---------------------------------------------------------------------------
# Org-wide and foreign-repository READ verbs (shared vocabulary)
# ---------------------------------------------------------------------------
#
# Four read-only verbs reach beyond the checkout the router is bound to:
# `org list-repos`, `org search-code`, `repo file read`, and `repo label list`.
# Three of them answer a population question — `org list-repos` (every
# repository), `org search-code` (the files GitHub's token-based code search
# matches for X) and `repo label list` (every label) — so each of those three
# carries its own completeness evidence rather than a bare list. `repo file read`
# answers a single-file question with a found / not_found / error state. The
# vocabulary below is provider-neutral so
# a consumer branches on one set of values whichever provider is configured.

#: `status` member a population verb returns when it read a listing that is
#: demonstrably NOT the whole population — a page bound was reached, the
#: provider flagged its own result as incomplete, or the rows read disagree with
#: the provider's reported total. It is deliberately NOT `success`: a caller that
#: branches on `status` alone must never mistake a partial listing for a whole
#: one. The rows that were read are still returned, beside `complete: false` and
#: an `incomplete_reason` drawn from :data:`INCOMPLETE_REASONS`.
STATUS_INCOMPLETE = 'incomplete'

#: Closed set of reasons a population verb reports `complete: false`.
INCOMPLETE_REASONS: tuple[str, ...] = (
    'page_bound_reached',
    'count_mismatch',
    'provider_incomplete_results',
    'result_cap_reached',
)

#: The two answers `repo file read` gives to "what is at this path?". A path
#: that holds no file is `not_found` — a successful, distinct answer — and is
#: never reported as an empty file (`found` with empty content) or as a read
#: error (`status: error`).
FILE_READ_FOUND = 'found'
FILE_READ_NOT_FOUND = 'not_found'
FILE_READ_STATES: tuple[str, ...] = (FILE_READ_FOUND, FILE_READ_NOT_FOUND)

#: The `error` token a provider returns for a verb it does not implement. The
#: verb's parser lives in the shared :func:`build_parser`, so the token resolves
#: on every provider; a provider that has no implementation registers a handler
#: returning this token rather than succeeding silently or surfacing an
#: "unknown subcommand" parser error that misattributes the gap.
ERROR_NOT_SUPPORTED = 'not_supported'


def make_not_supported(operation: str, provider: str, detail: str) -> dict:
    """Build the structured refusal a provider returns for a verb it does not implement.

    Args:
        operation: Operation name for the TOON envelope (e.g. ``'org_list_repos'``).
        provider: The configured provider refusing the verb (e.g. ``'gitlab'``).
        detail: Why the verb is not implemented for this provider.

    Returns:
        ``status: error`` with ``error: not_supported`` — never a success envelope,
        so a caller cannot read an unimplemented verb as an empty answer.
    """
    return {
        'status': 'error',
        'operation': operation,
        'error': ERROR_NOT_SUPPORTED,
        'provider': provider,
        'message': detail,
    }


# ---------------------------------------------------------------------------
# Argument parser builder
# ---------------------------------------------------------------------------


# The executor notation the CI surface is reached through, and the router flags
# ``ci.py`` consumes with ``extract_routing_args`` BEFORE the provider parser is
# built. Both are handed to ``parse_args_with_toon_errors`` by
# :func:`parse_ci_args`: without the flag names the misplaced-router-flag note
# could never fire on this surface (the provider's root parser declares
# neither), and without the notation its worked example would be built from
# ``parser.prog`` — a bare script filename the script-execution convention
# forbids.
CI_NOTATION = 'plan-marshall:tools-integration-ci:ci'
try:
    from resolve_project_dir import ROUTER_FLAGS as CI_ROUTER_FLAGS
except ImportError:
    # Same lazy-import fallback the routing path uses: minimal smoke fixtures
    # monkeypatch ci_base without the full PYTHONPATH. The literal is the
    # fallback only — `resolve_project_dir.ROUTER_FLAGS` is the definition, and
    # the lock-step test pins the two together.
    CI_ROUTER_FLAGS = ('--plan-id', '--project-dir')


def parse_ci_args(parser: argparse.ArgumentParser) -> argparse.Namespace:
    """Parse a CI provider's argv, with the router flags known to the error path.

    Every provider front-end parses through here rather than calling
    ``parse_args_with_toon_errors`` directly, so a misplaced router flag gets the
    placement note on every provider rather than on whichever one remembered to
    ask for it.

    ⛔ **Reach, stated exactly, because it is narrower than the flag list looks.**
    The note is an ERROR-PATH augmentation: it fires only when argparse rejects
    the token. That makes it live for ``--plan-id`` — :func:`extract_routing_args`
    consumes that flag only BEFORE the first subcommand token, so a post-verb one
    survives into ``remaining_argv`` and is rejected. It is INERT for
    ``--project-dir`` at these entrypoints: :func:`extract_project_dir` consumes
    that flag from ANY position, so a post-verb one never reaches the parser,
    the parse succeeds, and there is no rejection to annotate.

    Both flags stay in :data:`CI_ROUTER_FLAGS` because the note is also reached
    through paths that do not pre-route. Making the ``--project-dir`` half live
    at the provider entrypoints requires position-aware consumption, matching
    ``--plan-id`` — a routing behaviour change with a pinned test
    (``test_ci.py::…second_occurrence…`` and the mid-verb case), out of scope for
    the change that introduced this note and raised separately.
    """
    args: argparse.Namespace = parse_args_with_toon_errors(
        parser, notation=CI_NOTATION, extra_router_flags=CI_ROUTER_FLAGS
    )
    return args


def build_parser(
    description: str,
) -> tuple[
    argparse.ArgumentParser,
    argparse._SubParsersAction,
    argparse._SubParsersAction,
    argparse._SubParsersAction,
    argparse._SubParsersAction,
]:
    """Build the 4-tier argparse tree shared by all CI providers.

    Returns:
        ``(parser, pr_subparsers, checks_subparsers, issue_subparsers, branch_subparsers)``
        so that providers can customise individual sub-parsers if needed.
    """
    parser = argparse.ArgumentParser(description=description, allow_abbrev=False)
    subparsers = parser.add_subparsers(dest='command', required=True)

    # -- pr -----------------------------------------------------------
    pr_parser = subparsers.add_parser('pr', help='Pull request operations', allow_abbrev=False)
    pr_sub = pr_parser.add_subparsers(dest='pr_command', required=True)

    # pr view — implicit current cwd HEAD by default; --pr-number or --head names an
    # explicit PR. Unlike the merge-shaped verbs, BOTH selectors are optional here:
    # supplying neither keeps the historical current-cwd-HEAD lookup.
    #
    # --pr-number is the selector a LANDING POLL must key on. Under a required
    # platform merge queue the platform auto-deletes the head branch as the queue
    # merges, so a --head-keyed poll stops resolving at exactly the moment the
    # terminal state it exists to observe becomes observable. The PR number is
    # stable across that branch deletion.
    #
    # PROVIDER-NEUTRAL RETURNED-FIELD CONTRACT. Every provider's `pr view` handler
    # returns the same keys: pr_number, pr_url, state, title, head_branch,
    # base_branch, is_draft, mergeable, merge_state, review_decision, and
    # merge_commit_sha.
    #
    # `merge_commit_sha` is the commit the PR/MR landed as, and it is declared HERE —
    # not per provider — because a consumer resolving a landing from it must be able
    # to rely on it existing on whichever provider is configured. Its ABSENT form is
    # the explicit null (Python `None`, TOON `null`), never an empty string: `''` is a
    # value that survives a truthiness test the way a real SHA does not, and it reads
    # in a serialized payload as a resolved-but-blank commit. Each provider maps its
    # own source onto the field — GitHub from `mergeCommit.oid`, GitLab from
    # `squash_commit_sha` or `merge_commit_sha`, whichever its merge method populated.
    #
    # A read FAILURE is not an absent SHA. The verb returns `status: error` when the
    # provider could not be read at all, so a consumer can distinguish "this PR has
    # not landed" from "we could not ask" — collapsing the two would make a provider
    # outage indistinguishable from an open PR.
    pr_view = pr_sub.add_parser(
        'view',
        help='View a PR by number, by branch, or for the current branch',
        allow_abbrev=False,
    )
    pr_view.add_argument(
        '--pr-number',
        type=int,
        help='PR number — the selector that survives head-branch deletion, so a landing poll '
        'against a merge-queued PR MUST use this rather than --head',
    )
    add_head_arg(pr_view)

    # pr list
    pr_list = pr_sub.add_parser('list', help='List pull requests', allow_abbrev=False)
    pr_list.add_argument('--head', help='Filter by head/source branch name')
    pr_list.add_argument(
        '--state',
        default='open',
        choices=['open', 'closed', 'all'],
        help='Filter by state (default: open)',
    )

    # pr reply — body supplied via prepare-body path-allocate pattern
    pr_reply = pr_sub.add_parser('reply', help='Reply to a PR with a comment', allow_abbrev=False)
    pr_reply.add_argument('--pr-number', required=True, type=int, help='PR number')
    add_body_consumer_args(pr_reply)

    # pr resolve-thread
    pr_resolve = pr_sub.add_parser('resolve-thread', help='Resolve a review thread', allow_abbrev=False)
    pr_resolve.add_argument('--thread-id', required=True, help='Review thread ID')

    # pr thread-reply — body supplied via prepare-body path-allocate pattern
    pr_treply = pr_sub.add_parser('thread-reply', help='Reply to a review thread', allow_abbrev=False)
    pr_treply.add_argument('--pr-number', required=True, type=int, help='PR number')
    pr_treply.add_argument('--thread-id', required=True, help='Thread/comment ID to reply to')
    add_body_consumer_args(pr_treply)

    # pr reviews
    pr_reviews = pr_sub.add_parser('reviews', help='Get PR reviews', allow_abbrev=False)
    pr_reviews.add_argument('--pr-number', required=True, type=int, help='PR number')

    # pr comments
    pr_comments = pr_sub.add_parser('comments', help='Get PR inline code comments', allow_abbrev=False)
    pr_comments.add_argument('--pr-number', required=True, type=int, help='PR number')
    pr_comments.add_argument('--unresolved-only', action='store_true', help='Only show unresolved comments')

    # pr wait-for-comments — poll until new bot comments arrive or timeout
    pr_wait_comments = pr_sub.add_parser(
        'wait-for-comments',
        help='Wait for new review comments to be posted (replaces blocking shell sleep)',
        allow_abbrev=False,
    )
    pr_wait_comments.add_argument('--pr-number', required=True, type=int, help='PR number')
    pr_wait_comments.add_argument(
        '--timeout',
        type=int,
        default=DEFAULT_CI_TIMEOUT,
        help=f'Max wait time in seconds (default: {DEFAULT_CI_TIMEOUT})',
    )
    pr_wait_comments.add_argument(
        '--interval',
        type=int,
        default=DEFAULT_CI_INTERVAL,
        help=f'Poll interval in seconds (default: {DEFAULT_CI_INTERVAL})',
    )

    # pr merge — accepts either --pr-number or --head (validated by handler)
    pr_merge = pr_sub.add_parser('merge', help='Merge a pull request', allow_abbrev=False)
    pr_merge.add_argument('--pr-number', type=int, help='PR number')
    add_head_arg(pr_merge)
    pr_merge.add_argument(
        '--strategy',
        default='merge',
        choices=['merge', 'squash', 'rebase'],
        help='Merge strategy (default: merge)',
    )
    pr_merge.add_argument('--delete-branch', action='store_true', help='Delete branch after merge')

    # pr auto-merge — accepts either --pr-number or --head (validated by handler)
    pr_auto = pr_sub.add_parser('auto-merge', help='Enable auto-merge on a PR', allow_abbrev=False)
    pr_auto.add_argument('--pr-number', type=int, help='PR number')
    add_head_arg(pr_auto)
    pr_auto.add_argument(
        '--strategy',
        default='merge',
        choices=['merge', 'squash', 'rebase'],
        help='Merge strategy (default: merge)',
    )

    # pr safe-merge — poll readiness, then merge; GitHub-only admin fallback on stuck state.
    # Accepts either --pr-number or --head (validated by handler). Registered once here and
    # consumed by both providers, mirroring how merge/auto-merge are shared.
    pr_safe = pr_sub.add_parser(
        'safe-merge',
        help='Poll PR readiness then merge, with a GitHub-only admin fallback on a stuck blocked state',
        allow_abbrev=False,
    )
    pr_safe.add_argument('--pr-number', type=int, help='PR number')
    add_head_arg(pr_safe)
    pr_safe.add_argument(
        '--strategy',
        default='merge',
        choices=['merge', 'squash', 'rebase'],
        help='Merge strategy (default: merge)',
    )
    pr_safe.add_argument('--delete-branch', action='store_true', help='Delete branch after merge')
    pr_safe.add_argument(
        '--admin-merge-on-stuck-state',
        dest='admin_merge_on_stuck_state',
        action='store_true',
        help='GitHub-only: when the PR stays mergeable_state=blocked past the poll timeout and every '
        'active ruleset requirement is provably met, fall back to "gh pr merge --admin"',
    )
    pr_safe.add_argument(
        '--poll-timeout',
        dest='poll_timeout',
        type=int,
        default=DEFAULT_CI_TIMEOUT,
        help=f'Max readiness-poll wait time in seconds (default: {DEFAULT_CI_TIMEOUT})',
    )
    pr_safe.add_argument(
        '--poll-interval',
        dest='poll_interval',
        type=int,
        default=DEFAULT_CI_INTERVAL,
        help=f'Readiness-poll interval in seconds (default: {DEFAULT_CI_INTERVAL})',
    )

    # pr merge-queue — enqueue the PR into the platform merge queue (GitHub merge
    # queue / GitLab merge train) so the platform re-tests-and-merges against the
    # latest base, serializing a truly-external commit the session-scoped mutex
    # cannot. Accepts either --pr-number or --head (validated by handler). No
    # --strategy or --delete-branch: the merge queue's own branch-protection
    # configuration dictates the merge method, GitHub rejects --delete-branch when
    # a merge queue is enabled, and the platform auto-deletes the head branch
    # after the queue merge. Registered once here and consumed by both providers.
    pr_merge_queue = pr_sub.add_parser(
        'merge-queue',
        help='Enqueue the PR into the platform merge queue (GitHub merge queue / GitLab merge train)',
        allow_abbrev=False,
    )
    pr_merge_queue.add_argument('--pr-number', type=int, help='PR number')
    add_head_arg(pr_merge_queue)

    # pr update-branch — accepts either --pr-number or --head (validated by handler)
    pr_update_branch = pr_sub.add_parser(
        'update-branch', help='Update PR branch with base branch changes', allow_abbrev=False
    )
    pr_update_branch.add_argument('--pr-number', type=int, help='PR number')
    add_head_arg(pr_update_branch)

    # pr close
    pr_close = pr_sub.add_parser('close', help='Close a pull request', allow_abbrev=False)
    pr_close.add_argument('--pr-number', required=True, type=int, help='PR number')

    # pr ready
    pr_ready = pr_sub.add_parser('ready', help='Mark draft PR as ready for review', allow_abbrev=False)
    pr_ready.add_argument('--pr-number', required=True, type=int, help='PR number')

    # pr submit-review (GitHub safety net for recovering draft reviews)
    pr_submit = pr_sub.add_parser('submit-review', help='Submit a pending review', allow_abbrev=False)
    pr_submit.add_argument('--review-id', required=True, help='Pending PullRequestReview node id (PRR_*)')
    pr_submit.add_argument(
        '--event',
        default='COMMENT',
        choices=['COMMENT', 'APPROVE', 'REQUEST_CHANGES'],
        help='Review event (default: COMMENT)',
    )

    # pr edit — body optionally supplied via prepare-body path-allocate pattern
    pr_edit = pr_sub.add_parser('edit', help='Edit PR title and/or body', allow_abbrev=False)
    pr_edit.add_argument('--pr-number', required=True, type=int, help='PR number')
    pr_edit.add_argument('--title', help='New PR title')
    add_body_consumer_args(pr_edit)

    # -- checks -------------------------------------------------------
    checks_parser = subparsers.add_parser('checks', help='CI check operations', allow_abbrev=False)
    checks_sub = checks_parser.add_subparsers(dest='checks_command', required=True)

    # checks status — accepts either --pr-number or --head (validated by handler)
    ci_status = checks_sub.add_parser('status', help='Check CI status', allow_abbrev=False)
    ci_status.add_argument('--pr-number', type=int, help='PR number')
    add_head_arg(ci_status)
    add_error_style_arg(ci_status)

    # checks wait
    ci_wait = checks_sub.add_parser('wait', help='Wait for CI to complete', allow_abbrev=False)
    ci_wait.add_argument('--pr-number', required=True, type=int, help='PR number')
    add_error_style_arg(ci_wait)
    ci_wait.add_argument(
        '--timeout',
        type=int,
        default=None,
        help=f'Max wait time in seconds. When omitted, defaults to {DEFAULT_CI_TIMEOUT}; '
        f'with --adaptive it is seeded from the persisted {CI_WAIT_TIMEOUT_KEY!r} budget instead.',
    )
    ci_wait.add_argument('--interval', type=int, default=30, help='Poll interval in seconds (default: 30)')
    ci_wait.add_argument(
        '--adaptive',
        action='store_true',
        help='Seed --timeout from the persisted ci:wait budget (only when --timeout is omitted) and '
        'record the observed wait duration back into that budget so it converges on real CI '
        'durations. Opt-in: ci_complete_precondition manages its own read+record around a '
        'non-adaptive wait and MUST NOT pass --adaptive (double-record guard).',
    )
    ci_wait.add_argument(
        '--dispatch',
        choices=['detached', 'inline'],
        default='undeclared',
        help='How the caller launched this wait — the one field the script cannot self-observe. '
        'Recorded on the [WAIT] mechanism-selection record; defaults to "undeclared" so a caller '
        'that skips the declaration is visible in the log rather than laundered into a default.',
    )

    # checks rerun
    ci_rerun = checks_sub.add_parser('rerun', help='Rerun a workflow/pipeline', allow_abbrev=False)
    ci_rerun.add_argument('--run-id', required=True, help='Run/pipeline ID')

    # checks logs — one verb, two scopes. `--scope failed` (the default) is the
    # failure-triage read every pre-existing caller relies on; `--scope full` reads
    # the log of a run regardless of its conclusion, which on GitHub is the only way
    # to read a SUCCESSFUL run. The reduction `failed` applies is provider-specific
    # (GitHub: the failed steps; GitLab: the head of the job trace). `--plan-id` stays
    # router-level: no verb-scoped `--plan-id` is declared here.
    ci_logs = checks_sub.add_parser(
        'logs',
        help="Get run/job logs: the provider's reduced view (--scope failed, the default) "
        'or the whole log regardless of conclusion (--scope full)',
        allow_abbrev=False,
    )
    ci_logs.add_argument('--run-id', required=True, help='Run/job ID')
    ci_logs.add_argument(
        '--scope',
        choices=CI_LOG_SCOPES,
        default=CI_LOG_SCOPE_FAILED,
        help='Which log to read. "failed" (default) returns the provider\'s reduced view (GitHub: the '
        'failed steps; GitLab: the head of the job trace); "full" returns the whole log regardless '
        'of its conclusion, so a successful run is readable.',
    )
    ci_logs.add_argument(
        '--match',
        default=None,
        metavar='TEXT',
        help='Return only the log lines containing this literal, case-sensitive substring, and '
        'report their number as match_count. A fetched log with no matching line is a success '
        'with match_count 0; a log that could not be fetched is an error.',
    )
    ci_logs.add_argument(
        '--job',
        default=None,
        metavar='NAME',
        help='Read one job of the run, selected by its displayed name (e.g. "review / review" for a '
        'nested reusable-workflow job). GitHub only: on GitLab --run-id already addresses one job.',
    )

    # checks wait-for-status-flip — poll until PR CI status flips from pending or timeout
    ci_wait_status_flip = checks_sub.add_parser(
        'wait-for-status-flip',
        help='Wait for PR CI status to flip from pending (replaces blocking shell sleep)',
        allow_abbrev=False,
    )
    ci_wait_status_flip.add_argument('--pr-number', required=True, type=int, help='PR number')
    ci_wait_status_flip.add_argument(
        '--timeout',
        type=int,
        default=DEFAULT_CI_TIMEOUT,
        help=f'Max wait time in seconds (default: {DEFAULT_CI_TIMEOUT})',
    )
    ci_wait_status_flip.add_argument(
        '--interval',
        type=int,
        default=DEFAULT_CI_INTERVAL,
        help=f'Poll interval in seconds (default: {DEFAULT_CI_INTERVAL})',
    )
    ci_wait_status_flip.add_argument(
        '--expected',
        choices=['success', 'failure', 'any'],
        default='any',
        help='Wait until status flips to this value; default any non-pending flip',
    )

    # checks pull-request-runs — the PR-wide "was anything ever triggered?" read.
    # Kebab-case here to match its sibling verbs (wait-for-status-flip); the
    # github_pr front-end exposes the same observable under the snake_case
    # pull_request_runs, matching ITS sibling verbs (fetch_findings /
    # post_responses / bot_completion). Both entry points call one shared handler.
    ci_pull_request_runs = checks_sub.add_parser(
        'pull-request-runs',
        help=(
            'Report whether any pull_request-event workflow run exists for the PR '
            '(the not_triggered observable: nothing ever ran on account of this PR, '
            'so no review bot could have published)'
        ),
        allow_abbrev=False,
    )
    ci_pull_request_runs.add_argument('--pr-number', required=True, type=int, help='PR number')

    # -- issue --------------------------------------------------------
    issue_parser = subparsers.add_parser('issue', help='Issue operations', allow_abbrev=False)
    issue_sub = issue_parser.add_subparsers(dest='issue_command', required=True)

    # issue create — body supplied via prepare-body path-allocate pattern
    issue_create = issue_sub.add_parser('create', help='Create an issue', allow_abbrev=False)
    issue_create.add_argument('--title', required=True, help='Issue title')
    issue_create.add_argument('--labels', help='Comma-separated labels')
    add_body_consumer_args(issue_create)

    # issue prepare-body — allocate scratch path for the description
    issue_prepare = issue_sub.add_parser(
        'prepare-body',
        help='Allocate a scratch path for the issue description (path-allocate pattern)',
        allow_abbrev=False,
    )
    add_plan_id_arg(issue_prepare)
    issue_prepare.add_argument('--slot', default=None, help='Optional slot identifier (default: "default")')

    # issue comment — body supplied via prepare-comment path-allocate pattern
    issue_comment = issue_sub.add_parser(
        'comment',
        help='Post a comment on an existing issue',
        allow_abbrev=False,
    )
    issue_comment.add_argument('--issue', required=True, help='Issue number or URL')
    add_body_consumer_args(issue_comment)

    # issue prepare-comment — allocate scratch path for the comment body
    issue_prepare_comment = issue_sub.add_parser(
        'prepare-comment',
        help='Allocate a scratch path for an issue comment (path-allocate pattern)',
        allow_abbrev=False,
    )
    add_plan_id_arg(issue_prepare_comment)
    issue_prepare_comment.add_argument('--slot', default=None, help='Optional slot identifier (default: "default")')

    # pr prepare-body — allocate scratch path for PR create description
    pr_prepare_body = pr_sub.add_parser(
        'prepare-body',
        help='Allocate a scratch path for a PR body (create/edit) (path-allocate pattern)',
        allow_abbrev=False,
    )
    add_plan_id_arg(pr_prepare_body)
    pr_prepare_body.add_argument(
        '--for',
        dest='prepare_for',
        choices=['create', 'edit'],
        default='create',
        help='Which consumer this body is prepared for (default: create)',
    )
    pr_prepare_body.add_argument('--slot', default=None, help='Optional slot identifier (default: "default")')

    # pr prepare-comment — allocate scratch path for reply / thread-reply bodies
    pr_prepare_comment = pr_sub.add_parser(
        'prepare-comment',
        help='Allocate a scratch path for a PR comment (reply / thread-reply) (path-allocate pattern)',
        allow_abbrev=False,
    )
    add_plan_id_arg(pr_prepare_comment)
    pr_prepare_comment.add_argument(
        '--for',
        dest='prepare_for',
        choices=['reply', 'thread-reply'],
        default='reply',
        help='Which consumer this body is prepared for (default: reply)',
    )
    pr_prepare_comment.add_argument('--slot', default=None, help='Optional slot identifier (default: "default")')

    # issue view
    issue_view = issue_sub.add_parser('view', help='View issue details', allow_abbrev=False)
    issue_view.add_argument('--issue', required=True, help='Issue number or URL')

    # issue close
    issue_close = issue_sub.add_parser('close', help='Close an issue', allow_abbrev=False)
    issue_close.add_argument('--issue', required=True, help='Issue number or URL')

    # issue wait-for-close — poll until the issue transitions to closed or timeout
    issue_wait_close = issue_sub.add_parser(
        'wait-for-close',
        help='Wait for issue to close (replaces blocking shell sleep)',
        allow_abbrev=False,
    )
    issue_wait_close.add_argument('--issue-number', required=True, type=int, help='Issue number')
    issue_wait_close.add_argument(
        '--timeout',
        type=int,
        default=DEFAULT_CI_TIMEOUT,
        help=f'Max wait time in seconds (default: {DEFAULT_CI_TIMEOUT})',
    )
    issue_wait_close.add_argument(
        '--interval',
        type=int,
        default=DEFAULT_CI_INTERVAL,
        help=f'Poll interval in seconds (default: {DEFAULT_CI_INTERVAL})',
    )

    # issue wait-for-label — poll until a label appears/disappears on the issue or timeout
    issue_wait_label = issue_sub.add_parser(
        'wait-for-label',
        help='Wait for a label to be added or removed on an issue (replaces blocking shell sleep)',
        allow_abbrev=False,
    )
    issue_wait_label.add_argument('--issue-number', required=True, type=int, help='Issue number')
    issue_wait_label.add_argument('--label', required=True, help='Label name to watch')
    issue_wait_label.add_argument(
        '--mode',
        choices=['present', 'absent'],
        default='present',
        help='Wait for label to be present (default) or absent',
    )
    issue_wait_label.add_argument(
        '--timeout',
        type=int,
        default=DEFAULT_CI_TIMEOUT,
        help=f'Max wait time in seconds (default: {DEFAULT_CI_TIMEOUT})',
    )
    issue_wait_label.add_argument(
        '--interval',
        type=int,
        default=DEFAULT_CI_INTERVAL,
        help=f'Poll interval in seconds (default: {DEFAULT_CI_INTERVAL})',
    )

    # -- branch -------------------------------------------------------
    branch_parser = subparsers.add_parser('branch', help='Branch operations', allow_abbrev=False)
    branch_sub = branch_parser.add_subparsers(dest='branch_command', required=True)

    # branch delete — remote branch deletion via REST API.
    # The --remote-only flag is required and explicit: it signals that the caller has
    # already handled any local cleanup and the operation targets only the remote ref.
    # No local-branch mode is provided; local branches are managed via `git -C {path} branch`.
    branch_delete = branch_sub.add_parser(
        'delete',
        help='Delete a remote branch via REST API',
        allow_abbrev=False,
    )
    branch_delete.add_argument(
        '--remote-only',
        action='store_true',
        required=True,
        help='Required flag: confirms the operation targets only the remote branch',
    )
    branch_delete.add_argument(
        '--branch',
        required=True,
        help='Branch name to delete from the remote',
    )

    # -- repo ---------------------------------------------------------
    # Repository-level (not PR-level) operations. Carries three sub-nouns:
    # `merge-queue` (sub-verbs `probe` / `enable`), `label` (sub-verbs `ensure` /
    # `list`) and `file` (sub-verb `read`), each giving a 3-level shape —
    # `repo merge-queue probe` / `repo label ensure` / `repo file read`.
    # dispatch() keys the repo branch on the three-level path, reading the third
    # element from the matching sub-noun dest (args.merge_queue_command,
    # args.label_command or args.file_command).
    repo_parser = subparsers.add_parser(
        'repo',
        help='Repository-level operations (merge-queue probe/enable, label ensure/list, file read)',
        allow_abbrev=False,
    )
    repo_sub = repo_parser.add_subparsers(dest='repo_command', required=True)

    merge_queue_parser = repo_sub.add_parser(
        'merge-queue',
        help='Platform merge-queue (GitHub merge queue / GitLab merge train) probe and enable',
        allow_abbrev=False,
    )
    mq_sub = merge_queue_parser.add_subparsers(dest='merge_queue_command', required=True)

    # repo merge-queue probe — no required args; returns the shared eligibility
    # discriminator for the current repository/project.
    mq_sub.add_parser(
        'probe',
        help='Probe platform merge-queue eligibility and configuration state',
        allow_abbrev=False,
    )

    # repo merge-queue enable — configure the platform merge queue. Idempotent:
    # an already-configured project is left unchanged.
    mq_sub.add_parser(
        'enable',
        help='Enable/configure the platform merge queue (idempotent)',
        allow_abbrev=False,
    )

    # repo label — repository label operations. Currently a single `ensure`
    # sub-verb that creates the label if missing (idempotent — an existing label
    # is a no-op success), giving the 3-level `repo label ensure` shape.
    # dispatch() keys the repo branch on the three-level path
    # (repo, label, args.label_command), mirroring `repo merge-queue`.
    label_parser = repo_sub.add_parser(
        'label',
        help='Repository label operations (ensure a label exists)',
        allow_abbrev=False,
    )
    label_sub = label_parser.add_subparsers(dest='label_command', required=True)

    label_ensure = label_sub.add_parser(
        'ensure',
        help='Ensure a repository label exists (create-if-missing; idempotent)',
        allow_abbrev=False,
    )
    label_ensure.add_argument('--label', required=True, help='Label name to ensure exists')
    label_ensure.add_argument(
        '--color',
        help='Label color as a 6-hex-digit RGB string (no leading #); provider default when omitted',
    )
    label_ensure.add_argument('--description', help='Label description text')

    # repo label list — read-only: every label of a repository, all pages, with
    # the provider's total beside the rows so a partial listing is visible.
    label_list = label_sub.add_parser(
        'list',
        help='List every label of a repository (all pages; reports completeness)',
        allow_abbrev=False,
    )
    label_list.add_argument(
        '--repo',
        help='Repository as OWNER/NAME (default: the repository of the routed working tree)',
    )

    # repo file — read a file from any repository the provider credentials can
    # see, at its default branch or at an explicit ref.
    file_parser = repo_sub.add_parser(
        'file',
        help='Repository file operations (read a file at the default branch or a ref)',
        allow_abbrev=False,
    )
    file_sub = file_parser.add_subparsers(dest='file_command', required=True)
    file_read = file_sub.add_parser(
        'read',
        help='Read one file; a missing path is the distinct state not_found, never an empty file or an error',
        allow_abbrev=False,
    )
    file_read.add_argument('--repo', required=True, help='Repository as OWNER/NAME')
    file_read.add_argument('--path', required=True, help='Repository-relative file path')
    file_read.add_argument(
        '--ref',
        help='Branch, tag or commit SHA to read at (default: the repository default branch)',
    )

    # -- org ----------------------------------------------------------
    # Organization-wide READ operations. Both verbs answer a population
    # question, so both report completeness evidence beside their rows (see
    # STATUS_INCOMPLETE / INCOMPLETE_REASONS). dispatch() keys the org branch on
    # the two-level path (org, args.org_command).
    org_parser = subparsers.add_parser(
        'org',
        help='Organization-wide read operations (list repositories, search code)',
        allow_abbrev=False,
    )
    org_sub = org_parser.add_subparsers(dest='org_command', required=True)

    org_list_repos = org_sub.add_parser(
        'list-repos',
        help='List every repository of an organization (all pages, archived flag included; reports completeness)',
        allow_abbrev=False,
    )
    org_list_repos.add_argument('--org', required=True, help='Organization (or user) login')

    org_search_code = org_sub.add_parser(
        'search-code',
        help="Search an organization's code for a literal string (reports the provider's completeness signal)",
        allow_abbrev=False,
    )
    org_search_code.add_argument('--org', required=True, help='Organization login')
    org_search_code.add_argument(
        '--query',
        required=True,
        help='Literal string to search for (sent as one quoted phrase; GitHub matches whole tokens, not substrings; must not contain a double quote)',
    )

    return parser, pr_sub, checks_sub, issue_sub, branch_sub


def add_pr_create_args(
    pr_subparsers: argparse._SubParsersAction,
) -> None:
    """Add 'pr create' sub-parser.

    The PR body comes from ONE source: the plan-bound body store. Callers first
    run ``pr prepare-body --plan-id {id}`` to allocate a scratch path, write the
    body content to that path with their native Write/Edit tools, then invoke
    ``pr create --plan-id {id}``. No multi-line body content crosses the shell
    boundary.

    A genuinely plan-less caller — the steward landing cycle, an ad-hoc
    invocation outside any plan — passes ``--plan-id NO_PLAN``: the sentinel
    resolves to the shared plan-less directory, so the SAME body store serves
    it. That is why the second plan-less convention (``--body-file``) is gone:
    it existed only because a plan-less caller had no plan directory to
    allocate a body in, and the sentinel removes that gap. ``pr create`` now
    registers its body arguments exactly like the five verbs already using
    :func:`add_body_consumer_args`.
    """
    pr_create = pr_subparsers.add_parser('create', help='Create a pull request', allow_abbrev=False)
    pr_create.add_argument('--title', required=True, help='PR title')
    add_body_consumer_args(pr_create)
    pr_create.add_argument('--base', help='Base/target branch (default: repo default)')
    pr_create.add_argument('--draft', action='store_true', help='Create as draft PR')
    pr_create.add_argument(
        '--head',
        help='Source branch (default: current cwd HEAD). Required when invoking from a different '
        'checkout than the worktree containing the source branch — e.g., when phase-6-finalize runs '
        'from the main checkout against a worktree-isolated plan branch.',
    )
    pr_create.add_argument(
        '--label',
        action='append',
        dest='label',
        metavar='LABEL',
        help='Label to apply to the created PR (repeatable). Passed through verbatim to '
        '`gh pr create --label`. The create-pr finalize step applies `--label skip-bot-review` '
        'when required_bots and optional_bots are BOTH empty AND the operator actually answered '
        '(bot_lists_provenance is answered or migrated) — a never_asked posture is never treated '
        'as a request to skip review.',
    )


def add_head_arg(subparser: argparse.ArgumentParser) -> None:
    """Register an optional ``--head BRANCH`` argument on a PR/CI subparser.

    Registered on exactly seven subparsers, and **every one of them also declares
    ``--pr-number``** — which is what makes this flag's own help text ("in place of
    --pr-number") true wherever argparse renders it. The seven split into two
    validation contracts, both enforced by the provider handler, not by argparse.
    The help text states both contracts and states that NEITHER selector is
    required on ``pr view``; it must never claim ``--head`` is "required" in some
    situation, because a caller in any situation may supply ``--pr-number``
    instead:

    - ``pr view`` — both selectors optional; supplying neither views the PR for the
      current cwd HEAD, and supplying both is a structured error.
    - ``pr merge``, ``pr auto-merge``, ``pr safe-merge``, ``pr merge-queue``,
      ``pr update-branch``, ``checks status`` — **exactly one** is required.

    Provider handlers MUST treat ``--head`` as a branch-as-identifier substitute
    (``gh`` / ``glab`` accept a number or a branch in the same positional slot) and
    validate whichever of the two contracts above their verb declares.

    ``--head`` is NOT a substitute for ``--pr-number`` in a landing poll: a platform
    merge queue auto-deletes the head branch when it merges, so a ``--head``-keyed
    lookup stops resolving precisely when the merge lands. Poll on ``--pr-number``.

    The flag is purely additive — operations behave as before when ``--head`` is omitted.
    Its purpose is to make branch-aware operations usable from a cwd whose HEAD is not
    the branch the caller wants to operate on (the worktree-isolation use case).
    """
    subparser.add_argument(
        '--head',
        help='Source branch, used as the PR identifier in place of --pr-number. Neither selector is '
        'required on `pr view` (supplying neither reads the PR for the current cwd HEAD); on the six '
        'merge/update/checks subcommands exactly one of the two is required. Reach for --head only '
        'when the cwd HEAD is not the target branch AND no PR number is at hand — prefer --pr-number '
        'whenever one is, and use it always for a landing poll, because a platform merge queue '
        'deletes the head branch as it merges.',
    )


def add_error_style_arg(subparser: argparse.ArgumentParser) -> None:
    """Register the ``--error-style`` selector on a checks subparser.

    Governs the failure-log filter heuristic applied by
    :func:`enrich_failing_checks_with_logs` when ``checks wait`` / ``checks
    status`` detect a failure: ``maven`` / ``gradle`` / ``npm`` route through
    the per-system build parsers, ``generic`` (the default) applies the
    context-window heuristic.
    """
    subparser.add_argument(
        '--error-style',
        dest='error_style',
        default='generic',
        choices=('maven', 'gradle', 'npm', 'generic'),
        help='Failure-log filter heuristic (default: generic)',
    )


def add_pr_resolve_thread_pr_number(
    pr_subparsers: argparse._SubParsersAction,
) -> None:
    """Add --pr-number to the resolve-thread sub-parser (GitLab requires it, GitHub accepts it for uniformity)."""
    # The resolve-thread parser was already created by build_parser.
    # We need to add --pr-number to it. Access it via choices.
    resolve_parser = pr_subparsers.choices.get('resolve-thread')
    if resolve_parser:
        resolve_parser.add_argument('--pr-number', required=True, type=int, help='PR number')


# ---------------------------------------------------------------------------
# Generic handler factories for simple operations
# ---------------------------------------------------------------------------


def make_simple_handler(
    operation: str,
    build_args_fn: Any,
    run_fn: Any,
    auth_fn: Any,
    *,
    result_extras: Any = None,
) -> Any:
    """Create a handler for simple CLI operations that follow the auth-build-run-output pattern.

    Args:
        operation: Operation name for TOON output (e.g. 'pr_close').
        build_args_fn: Callable(args) -> list[str] that builds CLI arguments.
        run_fn: The provider's run_<cli> wrapper.
        auth_fn: Callable() -> (bool, str) to check authentication.
        result_extras: Optional callable(args) -> dict of extra fields for output.

    Returns:
        A handler function suitable for the dispatch table.
    """

    def handler(args: argparse.Namespace) -> dict:
        is_auth, err = auth_fn()
        if not is_auth:
            return make_error(operation, err)

        cli_args = build_args_fn(args)
        returncode, stdout, stderr = run_fn(cli_args)
        if returncode != 0:
            return make_error(operation, 'Operation failed', stderr.strip())

        result = {'status': 'success', 'operation': operation}
        if result_extras:
            result.update(result_extras(args))

        return result

    return handler


def make_pr_number_handler(
    operation: str,
    cli_args_fn: Any,
    run_fn: Any,
    auth_fn: Any,
) -> Any:
    """Shortcut for handlers that only need --pr-number and produce a simple success output."""
    return make_simple_handler(
        operation,
        cli_args_fn,
        run_fn,
        auth_fn,
        result_extras=lambda args: {'pr_number': args.pr_number},
    )


# ---------------------------------------------------------------------------
# CI check formatting (shared between GitHub and GitLab)
# ---------------------------------------------------------------------------

MAX_ELAPSED_SECONDS = 24 * 3600


def _is_zero_time(iso: str | None) -> bool:
    """Return True when ``iso`` is a Go zero-value timestamp or otherwise unusable.

    The provider CLIs (``gh``, ``glab``) emit Go's zero-value time
    ``0001-01-01T00:00:00Z`` for never-started checks. Treating that string as
    a real timestamp produces ~63.9 billion-second elapsed values. A timestamp
    is considered "zero" when it is:

    - falsy (``None`` or empty string)
    - prefixed with ``0001-01-01`` (Go zero-value sentinel)
    - parses to a ``datetime`` with year ≤ 1971 (pre-Unix-epoch sentinels)

    Strings that fail to parse are treated as zero-time to be safe.
    """
    if not iso:
        return True
    if iso.startswith('0001-01-01'):
        return True
    try:
        dt = datetime.fromisoformat(iso)
    except (ValueError, TypeError):
        return True
    return dt.year <= 1971


def compute_elapsed(started_at: str | None, completed_at: str | None, now: datetime) -> int | None:
    """Compute elapsed seconds from ISO timestamps.

    Returns ``None`` when:

    - ``started_at`` is a Go zero-value or otherwise unusable timestamp
      (see :func:`_is_zero_time`)
    - parsing fails for any provided timestamp
    - the computed elapsed value is negative (clamped to ``None`` rather than
      leaking a small negative integer when ``completed_at < started_at`` due
      to a sub-second precision artifact)

    Returns a non-negative ``int`` on success.
    """
    if _is_zero_time(started_at):
        return None
    try:
        start_dt = datetime.fromisoformat(started_at)  # type: ignore[arg-type]
        if completed_at and not _is_zero_time(completed_at):
            end_dt = datetime.fromisoformat(completed_at)
            elapsed = int((end_dt - start_dt).total_seconds())
        else:
            elapsed = int((now - start_dt).total_seconds())
    except (ValueError, TypeError):
        return None
    if elapsed < 0:
        return None
    return elapsed


def compute_total_elapsed(started_at_values: list[str | None], now: datetime) -> int:
    """Compute total elapsed from earliest non-zero-time start to now.

    Skips entries for which :func:`_is_zero_time` returns ``True`` so that
    Go zero-value sentinels (e.g. ``0001-01-01T00:00:00Z`` from never-started
    checks) do not poison the aggregate. Returns ``0`` when no usable
    timestamp is present, and likewise ``0`` when the final subtraction itself
    fails — most notably when ``now`` and the parsed ``earliest`` disagree on
    timezone awareness, which makes ``now - earliest`` raise ``TypeError``
    ("can't subtract offset-naive and offset-aware datetimes"). The provider
    timestamps are caller-supplied, so that mismatch is reachable in normal
    operation; guarding the subtraction mirrors the shape
    :func:`compute_elapsed` already uses for the same arithmetic.
    """
    earliest = None
    for val in started_at_values:
        if _is_zero_time(val):
            continue
        try:
            dt = datetime.fromisoformat(val)  # type: ignore[arg-type]
            if earliest is None or dt < earliest:
                earliest = dt
        except (ValueError, TypeError):
            continue
    if not earliest:
        return 0
    try:
        return int((now - earliest).total_seconds())
    except (ValueError, TypeError):
        return 0


def determine_overall_ci_status(
    checks: list[dict], pass_key: str, fail_key: str, pending_key: str, skip_key: str
) -> str:
    """Determine overall CI status from a list of check dicts.

    Args:
        checks: Raw check/job dicts from the provider.
        pass_key: Value indicating a passed check (e.g. 'pass' for GitHub, 'success' for GitLab).
        fail_key: Value indicating a failed check.
        pending_key: Value indicating a pending check.
        skip_key: Value indicating a skipped check.

    Returns:
        One of: 'success', 'failure', 'pending', 'none'.
    """
    if not checks:
        return 'none'

    statuses = [c.get('_resolved_status', '') for c in checks]
    if all(s in (pass_key, skip_key) for s in statuses):
        return 'success'
    if any(s == fail_key for s in statuses):
        return 'failure'
    return 'pending'


# ---------------------------------------------------------------------------
# Polling framework (shared between ci wait and await_until patterns)
# ---------------------------------------------------------------------------


def poll_until(
    check_fn: Any,
    is_complete_fn: Any,
    *,
    timeout: int = DEFAULT_CI_TIMEOUT,
    interval: int = DEFAULT_CI_INTERVAL,
) -> dict:
    """Generic polling loop that calls check_fn until is_complete_fn returns True.

    Args:
        check_fn: Callable() -> (ok: bool, data: dict). Called each poll iteration.
                  If ok is False, the error is propagated immediately.
        is_complete_fn: Callable(data: dict) -> bool. Returns True when polling should stop.
        timeout: Max wait time in seconds.
        interval: Sleep duration between polls in seconds.

    Returns:
        Dict with keys: 'timed_out' (bool), 'duration_sec' (int), 'polls' (int),
        'last_data' (dict from last successful check_fn call).
    """
    start_time = time.time()
    polls = 0
    last_data: dict = {}

    while True:
        polls += 1
        elapsed = time.time() - start_time

        if elapsed >= timeout:
            return {
                'timed_out': True,
                'duration_sec': int(elapsed),
                'polls': polls,
                'last_data': last_data,
            }

        ok, data = check_fn()
        if not ok:
            return {
                'timed_out': False,
                'duration_sec': int(time.time() - start_time),
                'polls': polls,
                'last_data': data,
                'error': data.get('error', 'Check failed'),
            }

        last_data = data
        if is_complete_fn(data):
            return {
                'timed_out': False,
                'duration_sec': int(time.time() - start_time),
                'polls': polls,
                'last_data': data,
            }

        # Clip the sleep to the remaining budget: an unclipped interval lets a
        # timed-out wait return up to one interval past its bound, which a
        # result-bearing caller sized to a foreground window plus margin
        # cannot absorb. The loop head re-checks the elapsed bound and
        # returns timed_out before any further poll.
        remaining = timeout - (time.time() - start_time)
        time.sleep(max(0.0, min(interval, remaining)))


# ---------------------------------------------------------------------------
# CI log truncation (shared between GitHub and GitLab)
# ---------------------------------------------------------------------------


def truncate_log_content(stdout: str, max_lines: int = CI_LOG_TRUNCATE_LINES) -> tuple[str, int]:
    """Truncate log output and escape for TOON.

    Returns (escaped_content, line_count).
    """
    lines = stdout.splitlines()
    truncated = lines[:max_lines]
    return render_log_lines(truncated), len(truncated)


def render_log_lines(lines: list[str]) -> str:
    """Join log lines into the single-line, newline-escaped ``content`` field."""
    return '\\n'.join(lines)


def select_matching_log_lines(lines: list[str], match: str | None) -> tuple[list[str], int | None]:
    """Apply the ``checks logs --match`` literal to a fetched log.

    Args:
        lines: The lines of the log the chosen ``--scope`` fetched, unreduced.
        match: The literal, case-sensitive substring, or ``None`` when ``--match``
            was not supplied.

    Returns:
        ``(lines, None)`` unchanged when no match was requested — ``None`` rather
        than ``0`` so an unrequested match never reads as a measured zero.
        Otherwise ``(matching_lines, match_count)``; a log with no matching line
        yields ``([], 0)``, which is a measurement and not a failure.
    """
    if match is None:
        return lines, None
    kept = [line for line in lines if match in line]
    return kept, len(kept)


def validate_log_match(match: str | None) -> str | None:
    """Return an error message for an unusable ``--match`` value, else ``None``.

    The empty string is a substring of every line, so it would report the whole
    log as matched and its line count as ``match_count`` — a number that says
    nothing about the log's content.
    """
    if match == '':
        return '--match requires a non-empty literal'
    return None


# ---------------------------------------------------------------------------
# Failure-path log download + filter + store (shared between GitHub/GitLab)
# ---------------------------------------------------------------------------


def _load_persist():
    """Lazily load ``manage-ci-artifacts.persist`` from the sibling skill.

    The persistence layer lives in the ``manage-ci-artifacts`` skill with a
    hyphenated filename, so it is loaded via ``importlib`` rather than a plain
    import. Returns the ``persist`` callable, or ``None`` when the module
    cannot be located/loaded (callers degrade gracefully rather than raise).
    """
    import importlib.util

    # Local import: the join is needed only when persistence is actually
    # consulted, and this module is loaded early by the CI entry points.
    from marketplace_bundles import resolve_sibling_skill_path

    try:
        module_path = resolve_sibling_skill_path(
            Path(__file__), 'plan-marshall', 'skills/manage-ci-artifacts/scripts/manage-ci-artifacts.py'
        )
    except RuntimeError:
        # The sibling lookup walks to the skills root, which raises on a tree that
        # carries neither deployed shape. That is the same "cannot be located" state
        # this function already degrades to ``None`` for, and its callers run before
        # their own per-entry guards.
        return None
    try:
        spec = importlib.util.spec_from_file_location('manage_ci_artifacts', module_path)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception:
        return None
    return getattr(module, 'persist', None)


def enrich_failing_checks_with_logs(
    *,
    failing_checks: list[dict],
    provider: str,
    raw_log_fetcher: Any,
    plan_id: str | None,
    error_style: str = 'generic',
) -> list[dict]:
    """Enrich each failing-check entry with its downloaded raw + filtered logs.

    Iterates ``failing_checks`` and, for every entry, derives a collision-free
    file slug from ``job_name`` (falling back to ``name``), downloads that
    check's raw log via ``raw_log_fetcher``, persists the raw log plus a
    filtered error-extraction variant under
    ``artifacts/ci-runs/{run_id}/{slug}.log`` and ``{slug}.filtered.log``
    through the ``manage-ci-artifacts`` storage layout, and appends the
    ``.plan``-relative ``log_file`` / ``filtered_log_file`` paths back onto the
    entry. Two failing checks sharing one ``run_id`` get distinctly-slugged
    files and never collide.

    Args:
        failing_checks: The provider's ``failing_checks[]`` entries (each
            carrying at least ``name``/``job_name``/``run_id``). Mutated in
            place AND returned for convenience.
        provider: ``github`` or ``gitlab`` — recorded in the manifest.
        raw_log_fetcher: Callable ``(run_id: str, job_id: str) -> str | None``
            returning the raw failing-job log for a run, or ``None``/raising on
            failure. ``job_id`` is the entry's nested job id (non-empty for
            reusable-workflow callers) so the fetcher can target the called job;
            GitLab-style fetchers accept and ignore it.
        plan_id: Plan identifier locating the artifact tree. When ``None`` the
            hook is a no-op enrichment (every entry keeps empty path fields).
        error_style: One of ``maven|gradle|npm|generic`` (default ``generic``)
            governing the filter heuristic.

    Returns:
        The same list, with ``log_file`` / ``filtered_log_file`` set on each
        entry (empty strings on any entry whose ``run_id`` is missing or whose
        download/persist failed — per-entry graceful degradation, never raises).
        When either pointer stays empty, ``log_unavailable_reason`` names why —
        an empty pointer alone cannot tell a reader whether the log is missing
        by design, was never requested, or failed to download.
    """
    persist = _load_persist() if plan_id else None
    filter_log, _slugify = _load_log_filter()

    for entry in failing_checks:
        entry.setdefault('log_file', '')
        entry.setdefault('filtered_log_file', '')
        entry.setdefault('error_style', error_style)
        # A re-enrichment must not carry a stale reason from an earlier attempt,
        # nor a pointer from an earlier run: reset both before re-deriving them.
        entry.pop('log_unavailable_reason', None)
        entry['log_file'] = ''
        entry['filtered_log_file'] = ''

        run_id = entry.get('run_id') or ''
        if not plan_id:
            entry['log_unavailable_reason'] = 'no_plan_id'
            continue
        if not run_id:
            entry['log_unavailable_reason'] = 'no_run_id'
            continue
        if persist is None or filter_log is None or _slugify is None:
            entry['log_unavailable_reason'] = 'persist_unavailable'
            continue

        try:
            slug = _slugify(entry.get('job_name') or entry.get('name') or '')
            raw_log = raw_log_fetcher(run_id, entry.get('job_id') or '')
            if raw_log is None:
                entry['log_unavailable_reason'] = 'log_fetch_failed'
                continue
            filtered = filter_log(raw_log, error_style)
            job = {
                'name': entry.get('name', ''),
                'workflow_name': entry.get('workflow_name') or '',
                'job_name': entry.get('job_name') or '',
                'conclusion': entry.get('conclusion') or '',
                'started_at': entry.get('started_at') or '',
                'completed_at': entry.get('completed_at') or '',
                'run_url': entry.get('run_url') or '',
                'slug': slug,
                'raw_content': raw_log,
                'filtered_content': filtered,
            }
            result = persist(
                plan_id=plan_id,
                run_id=run_id,
                head_sha=entry.get('head_sha', '') or '',
                pr_number=entry.get('pr_number', '') or '',
                provider=provider,
                jobs=[job],
            )
            if result.get('status') != 'success':
                entry['log_unavailable_reason'] = 'persist_failed'
                continue
            entry['log_file'] = _select_slug_path(result.get('log_paths'), slug, '.log')
            entry['filtered_log_file'] = _select_slug_path(result.get('filtered_log_paths'), slug, '.filtered.log')
            if not entry['log_file'] or not entry['filtered_log_file']:
                entry['log_unavailable_reason'] = 'log_path_missing'
        except Exception:
            # Per-entry graceful degradation: a single failure must never
            # abort enrichment of the remaining entries or raise.
            entry['log_unavailable_reason'] = 'enrich_failed'
            continue

    return failing_checks


def _select_slug_path(paths: Any, slug: str, suffix: str) -> str:
    """Pick the path matching ``{slug}{suffix}`` from a persist result list."""
    if not paths:
        return ''
    target = f'{slug}{suffix}'
    for path in paths:
        if str(path).endswith(target):
            return str(path)
    return ''


def _load_log_filter():
    """Lazily import ``filter_log`` and ``slugify_check_name`` from this skill.

    Both live in the sibling ``_ci_log_filter`` module in this skill's scripts
    directory. Returns ``(filter_log, slugify_check_name)`` or ``(None, None)``
    when the module is unavailable (callers degrade gracefully).
    """
    try:
        from _ci_log_filter import (
            filter_log,
            slugify_check_name,
        )
    except ImportError:
        return None, None
    return filter_log, slugify_check_name


# ---------------------------------------------------------------------------
# Command dispatch
# ---------------------------------------------------------------------------

# Handler map type: maps a command-path tuple -> handler function. Most keys are
# 2-tuples ``(command, subcommand)`` (including ``(org, sub_verb)``); the
# ``repo merge-queue``, ``repo label`` and ``repo file`` verbs use a 3-tuple key
# (``(repo, merge-queue, sub_verb)`` / ``(repo, label, sub_verb)`` /
# ``(repo, file, sub_verb)``), so the arity is variadic.
HandlerMap = dict[tuple[str | None, ...], Any]


def _adaptive_wait_timeout_get(default_seconds: int) -> int:
    """Read the persisted ``ci:wait`` budget as the adaptive ``checks wait`` seed.

    Reuses ``manage-run-config``'s ``timeout_get`` — the same ratchet
    ``ci_complete_precondition`` drives — via a lazy sibling import so a missing
    run-config module never breaks ``ci_base`` import. Any failure degrades to
    ``default_seconds``: seeding from run-configuration.json is an optimisation,
    never a hard dependency.
    """
    try:
        import run_config  # lazy sibling import (mirrors _load_persist)

        return int(run_config.timeout_get(CI_WAIT_TIMEOUT_KEY, default_seconds))
    except Exception:
        return default_seconds


def _adaptive_wait_timeout_set(duration_seconds: int) -> None:
    """Record an observed ``checks wait`` duration into the ``ci:wait`` budget.

    Best-effort telemetry via ``manage-run-config``'s adaptive ``timeout_set``
    (favours the higher value, so a short success never craters the ceiling and
    a timeout ratchets it up). Failures are swallowed — recording is never a hard
    dependency of the wait.
    """
    try:
        import run_config  # lazy sibling import

        run_config.timeout_set(CI_WAIT_TIMEOUT_KEY, duration_seconds)
    except Exception:
        return


def _run_checks_wait(args: argparse.Namespace, handler: Any) -> dict:
    """Run the ``checks wait`` handler, applying the opt-in adaptive budget.

    Resolution of ``args.timeout`` (a ``None`` sentinel means the operator did
    NOT pass an explicit ``--timeout``):

    * ``--adaptive`` set  → seed the omitted ceiling from the persisted
      ``ci:wait`` budget (falling back to :data:`DEFAULT_CI_TIMEOUT`), run the
      handler, then record the observed ``duration_sec`` back into the budget so
      it converges on real CI durations.
    * ``--adaptive`` unset → an omitted ceiling falls back to the fixed
      :data:`DEFAULT_CI_TIMEOUT`; NO record is made (the double-record guard —
      ``ci_complete_precondition`` drives its own read+record around this
      non-adaptive path).

    An explicit ``--timeout`` always wins over the seed; recording still fires
    on the adaptive path so an explicit-ceiling adaptive wait still teaches the
    budget.
    """
    adaptive = bool(getattr(args, 'adaptive', False))
    if args.timeout is None:
        args.timeout = _adaptive_wait_timeout_get(DEFAULT_CI_TIMEOUT) if adaptive else DEFAULT_CI_TIMEOUT

    result: dict = handler(args)

    if adaptive:
        observed = result.get('duration_sec')
        observed_int: int | None = None
        if observed is not None:
            try:
                observed_int = int(observed)
            except (TypeError, ValueError):
                observed_int = None
        if observed_int is not None and observed_int > 0:
            _adaptive_wait_timeout_set(observed_int)

    return result


def dispatch(args: argparse.Namespace, handlers: HandlerMap, parser: argparse.ArgumentParser) -> dict:
    """Route parsed args to the correct handler function.

    Args:
        args: Parsed argparse namespace.
        handlers: Dict mapping ``(command, subcommand)`` to handler callables.
        parser: Top-level parser (used for fallback help output).

    Returns:
        Result dict from the matched handler, or error dict if no match found.
    """
    command = args.command

    # The third key element may be None on the `repo` branch: a getattr-defensive
    # read of an absent sub-verb dest, or the unrecognised-sub-noun fall-through.
    key: tuple[str | None, ...]
    if command == 'pr':
        key = ('pr', args.pr_command)
    elif command == 'checks':
        key = ('checks', args.checks_command)
    elif command == 'issue':
        key = ('issue', args.issue_command)
    elif command == 'branch':
        key = ('branch', args.branch_command)
    elif command == 'org':
        key = ('org', args.org_command)
    elif command == 'repo':
        # Three-level path under the `repo` noun. Each sub-noun carries its own
        # sub-verb dest, so the key's third element is read from the matching
        # attribute: `repo merge-queue {probe|enable}` uses args.merge_queue_command;
        # `repo label {ensure|list}` uses args.label_command; `repo file {read}`
        # uses args.file_command.
        if args.repo_command == 'label':
            key = ('repo', 'label', getattr(args, 'label_command', None))
        elif args.repo_command == 'merge-queue':
            key = ('repo', 'merge-queue', getattr(args, 'merge_queue_command', None))
        elif args.repo_command == 'file':
            key = ('repo', 'file', getattr(args, 'file_command', None))
        else:
            # Unrecognised repo sub-noun: resolve the third key element to None so
            # the handler lookup misses cleanly and falls through to the
            # "Unknown subcommand" error, rather than raising AttributeError on an
            # absent sub-verb dest.
            key = ('repo', args.repo_command, None)
    else:
        parser.print_help()
        return make_error('dispatch', 'Unknown command')

    handler = handlers.get(key)
    if handler:
        # The checks-wait verb carries the opt-in adaptive ci:wait budget
        # (seed on an omitted --timeout, record on completion). All other
        # verbs run their handler directly.
        if key == ('checks', 'wait'):
            return _run_checks_wait(args, handler)
        result: dict = handler(args)
        return result

    parser.print_help()
    return make_error('dispatch', f'Unknown subcommand for {command}')
