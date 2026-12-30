#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Factory for build-system-specific execute_direct and cmd_run functions.

Eliminates duplication between Maven and Gradle execute modules by extracting
the common pattern: detect_wrapper → scope_fn → build_command_fn → execute_direct_base.

Each build system provides a config dataclass; the factory returns ready-to-use
execute_direct() and cmd_run() functions.

Usage:
    from _build_execute_factory import ExecuteConfig, create_execute_handlers

    config = ExecuteConfig(
        tool_name='maven',
        unix_wrapper='mvnw',
        windows_wrapper='mvnw.cmd',
        system_fallback='mvn',
        capture_strategy=CaptureStrategy.TOOL_LOG_FLAG,
        scope_fn=_maven_scope_fn,
        build_command_fn=_maven_build_command_fn,
        default_timeout=300,
    )

    execute_direct, cmd_run = create_execute_handlers(config, parse_log)
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

import importlib.util  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from argparse import Namespace  # noqa: E402
from datetime import UTC, datetime  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

# The carry flag is DERIVED from the module that declares it on the child's parser,
# not spelled again here: a one-sided rename would make the routed child reject the
# flag it was handed, and the two spellings would agree only by luck.
from _build_cli import RESOLVED_PROJECT_DIR_FLAG as _RESOLVED_PROJECT_DIR_FLAG  # noqa: E402
from _build_directory_state import WAITS_FOR_DIRECTORY  # noqa: E402
from _build_execute import (  # noqa: E402
    MIN_TIMEOUT,
    BuildCommandFn,
    CaptureStrategy,
    ScopeFn,
    execute_direct_base,
    resolve_build_timeout,
)
from _build_execute import detect_wrapper as _detect_wrapper  # noqa: E402
from _build_queue_slot import (  # noqa: E402
    BuildQueueTimeout,
    BuildQueueUnavailable,
    DirectoryBusy,
    DirectoryLease,
    DirectoryLockUnavailable,
    build_queue_slot,
    directory_lock,
)
from _build_result import (  # noqa: E402
    ERROR_BUILD_FAILED,
    ERROR_BUILD_QUEUE_UNAVAILABLE,
    ERROR_DIRECTORY_LOCK_UNAVAILABLE,
    ERROR_QUEUE_SATURATED,
    ERROR_RUN_ALONE_WAIT_EXPIRED,
    DirectCommandResult,
    error_result,
    indeterminate_result,
    killed_result,
    running_result,
    success_result,
    timeout_result,
)
from _build_result import LAUNCH_FAULT_ERRORS as RESULT_LAUNCH_FAULT_ERRORS  # noqa: E402
from _build_result import STATUS_ERROR as RESULT_STATUS_ERROR  # noqa: E402
from _build_result import STATUS_KILLED as RESULT_STATUS_KILLED  # noqa: E402
from _build_result import STATUS_RUNNING as RESULT_STATUS_RUNNING  # noqa: E402
from _build_result import STATUS_SUCCESS as RESULT_STATUS_SUCCESS  # noqa: E402
from _build_server_protocol import (  # noqa: E402
    ERROR_SUBMIT_NOT_CONFIRMED,
    MARSHALLD_JOB_ENV,
    REFUSAL_FIELD,
    STATUS_SUCCESS,
    UNANSWERED_FIELD,
    EnvParseError,
    describe_command,
    job_view,
    parse_env_pairs,
    read_log_verdict,
)
from _build_server_protocol import LIVE_STATUSES as WIRE_LIVE_STATUSES  # noqa: E402
from _build_server_protocol import STATUS_FAILURE as WIRE_STATUS_FAILURE  # noqa: E402
from _build_server_protocol import STATUS_KILLED as WIRE_STATUS_KILLED  # noqa: E402
from _build_server_protocol import STATUS_TIMEOUT as WIRE_STATUS_TIMEOUT  # noqa: E402

# Two vocabularies meet in this module and their members happen to share
# spellings, so an unqualified `STATUS_KILLED` reads as correct while silently
# comparing a WIRE status against a _build_result constant. The aliases above
# make each comparison state which side it is on — the same "right only by
# accident of naming" hazard that made the explicit `killed` row necessary in
# `_build_server_protocol._RESULT_STATUS_TO_WIRE`.
from _build_shared import cmd_run_common  # noqa: E402
from file_ops import WORKTREE_STATE_MATERIALIZED, derive_worktree_state  # noqa: E402
from marketplace_bundles import resolve_sibling_skill_path  # noqa: E402
from marketplace_paths import NO_PLAN_SENTINEL, PLAN_DIR_NAME, home_root, names_real_plan  # noqa: E402
from plan_logging import log_entry  # noqa: E402
from toon_parser import serialize_toon  # noqa: E402

# Error type emitted when execution_mode=daemon is requested but the build cannot be
# routed to the marshalld daemon (a genuine unavailability, an unroutable tool, or an
# env / working-dir override the daemon cannot honour). In daemon mode this is a hard
# failure, NOT a silent in-process fallback. Never reachable from a daemon CHILD: the
# child's own routing returns ``in_daemon_job``, which the fail-loud guard exempts.
ERROR_DAEMON_REQUIRED = 'daemon_required'

# Error type emitted when a `--env` value cannot be read as NAME=VALUE pairs. The
# refusal happens before routing or execution, in every execution mode.
ERROR_INVALID_ENV = 'invalid_env'

# Error type emitted when a build's own directory stays held past its wait bound.
# The build never runs — the difference between waiting/refusing and running a
# second build over the first one's `target/`.
ERROR_DIRECTORY_BUSY = 'directory_busy'

ENV_NOT_APPLIED_HINT = (
    'Set these variables with --env; the build server does not pass them to the build, '
    'and a build carrying an --env pair runs in process.'
)
"""The text beside ``env_not_applied`` naming ``--env`` as the way to set them."""


def _env_not_applied_names(config: ExecuteConfig) -> list[str]:
    """Return the caller variables this tool steers by that the server did not apply.

    Only names are returned, never a value. A variable set to the empty string
    counts as not set. The list is sorted so two runs with the same environment
    state the same names in the same order.
    """
    names: set[str] = set()
    for name in config.env_not_applied_names:
        if os.environ.get(name):
            names.add(name)
    for name, value in os.environ.items():
        if value and any(name.startswith(prefix) for prefix in config.env_not_applied_prefixes):
            names.add(name)
    return sorted(names)


# ---------------------------------------------------------------------------
# marshalld build-execute routing seam
# ---------------------------------------------------------------------------
# A build is routed to the marshalld daemon when the project is registered AND
# the daemon answers a verified handshake ("ready"); otherwise it runs in-process
# under a machine-global build-queue slot (the fallback). The process that routes
# a build takes no slot entry: the daemon's SCHEDULER counts the job (and admits
# it only when its directory is free and one of its own slots is). The daemon
# CHILD re-runs the executor in-process and enters this same in-process leg, where
# it acquires a slot entry only when its argv carries a REAL `--plan-id`; a
# plan-less lane build takes the per-directory lock and no slot entry. The
# scheduler's count and the slot entries are two separate counts of one cap.

# tool_name -> the executor notation the daemon re-runs (command[2], verified
# against the project's notation_allowlist by the daemon's S1 check). An unknown
# tool has no notation and never routes (safe in-process fallback).
_TOOL_NOTATIONS = {
    'maven': 'plan-marshall:build-maven:maven',
    'gradle': 'plan-marshall:build-gradle:gradle',
    'npm': 'plan-marshall:build-npm:npm',
    'python': 'plan-marshall:build-pyproject:pyproject_build',
}


def build_parser():
    """Publish the ``run`` subcommand's parser as a seam for this module.

    ``cmd_run`` -- the handler :func:`create_execute_handlers` produces -- reads
    a namespace whose shape is declared by ``_build_cli.add_run_subparser``, not
    here. Publishing that same registration under the builder name a test harness
    resolves lets a caller obtain the namespace from the real parser, carrying
    ``--timeout``'s ``None`` sentinel and the ``--mode`` / ``--format`` /
    ``--execution-mode`` defaults, instead of hand-building one that carries only
    the attributes its author remembered.

    The registration is imported rather than restated so this seam cannot drift
    from the ``run`` surface production actually parses. Only ``run`` is
    registered: it is the one subcommand this module implements. The shared
    surface across every build subcommand is ``_build_cli.build_parser``.

    Returns:
        A parser whose sole subcommand is ``run``.
    """
    import argparse as _argparse

    from _build_cli import add_run_subparser

    parser = _argparse.ArgumentParser(description='Build execute (run) command surface', allow_abbrev=False)
    subparsers = parser.add_subparsers(dest='command', required=True)
    add_run_subparser(subparsers)
    return parser


def routable_notations() -> tuple[str, ...]:
    """Return the sorted executor notations the daemon may re-run.

    The single source of truth for the "which builds route" set: the sorted
    values of :data:`_TOOL_NOTATIONS`. Registration derives its default
    ``notation_allowlist`` from this accessor, so a newly-added build tool
    becomes routable AND default-allowlisted from one edit, with no drift —
    without importing the private ``_TOOL_NOTATIONS`` name across modules.

    Returns:
        The sorted notation tuple.
    """
    return tuple(sorted(_TOOL_NOTATIONS.values()))


# build_server.py (the build-server-client verbs) is NOT an executor-registered
# notation reachable from this build subprocess's PYTHONPATH, so it is reused as
# the single owner of the submit/wait/preflight contract via an in-process
# file-path import, mirroring _build_queue_slot._load_build_queue. Both sibling
# skills are reached through the shared flat-aware join, so a flat install finds
# ``skills/plan-marshall-build-server-client/…``. The sibling scripts dirs it
# imports transitively are ensured on sys.path before the exec.
_FACTORY_DIR = Path(__file__).resolve().parent
_BUILD_SERVER_CLIENT_PATH = resolve_sibling_skill_path(
    Path(__file__), 'plan-marshall', 'skills/build-server-client/scripts/build_server.py'
)
_BUILD_SERVER_DEP_DIRS: tuple[Path, ...] = (
    _BUILD_SERVER_CLIENT_PATH.parent,  # build_server itself
    _FACTORY_DIR,  # _build_server_protocol/_registry
    _FACTORY_DIR.parent,  # marketplace_paths, worktree_sha
    _FACTORY_DIR.parent / 'workflow',  # triage_helpers
    resolve_sibling_skill_path(Path(__file__), 'plan-marshall', 'skills/manage-change-ledger/scripts'),
)

# Lazily-imported build_server client module (file-path import; see below).
_build_server_mod: Any = None


def _load_build_server() -> Any:
    """Import the sibling ``build_server.py`` client by file path (cached).

    Mirrors ``_build_queue_slot._load_build_queue``: the client is reused as the
    single owner of the submit/wait/preflight contract via an in-process
    file-path import rather than a subprocess, with its transitive sibling
    ``scripts`` dirs ensured on ``sys.path`` first (a file-path import does not
    carry them).
    """
    global _build_server_mod
    if _build_server_mod is not None:
        return _build_server_mod
    for dep_dir in _BUILD_SERVER_DEP_DIRS:
        dep_str = str(dep_dir)
        if dep_dir.is_dir() and dep_str not in sys.path:
            sys.path.insert(0, dep_str)
    spec = importlib.util.spec_from_file_location('build_server', _BUILD_SERVER_CLIENT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load build_server from {_BUILD_SERVER_CLIENT_PATH}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _build_server_mod = module
    return module


def _resolve_notation(config: ExecuteConfig) -> str:
    """Resolve the executor notation the daemon re-runs for ``config``.

    An explicit ``config.notation`` wins; otherwise it is looked up by
    ``tool_name``. An empty result means "do not route" — the build runs
    in-process (the safe default for an unknown build tool).
    """
    return config.notation or _TOOL_NOTATIONS.get(config.tool_name, '')


# ---------------------------------------------------------------------------
# Consecutive-fallback escalation (D5)
# ---------------------------------------------------------------------------
# A one-off in-process fallback and a daemon that has been gone all run are
# indistinguishable when the N+1st fallback is logged exactly like the first. The
# streak tracker below counts CONSECUTIVE daemon-unreachable fallbacks per plan
# and, once the count crosses _FALLBACK_WARN_STREAK, emits ONE ERROR naming the
# transition (last-reachable → unreachable-since → N degraded) in place of the
# repeated WARNING. A routed build resets the plan's streak (daemon reachable
# again). Every step is best-effort and fail-open: no state I/O failure ever
# aborts a build.

_FALLBACK_STATE_FILENAME = 'fallback-streak.json'
"""Machine-global per-plan fallback-streak state, beside the daemon's own state."""

_FALLBACK_WARN_STREAK = 3
"""Consecutive daemon-unreachable fallbacks logged per-build as WARNING before one
ERROR transition replaces the repeats."""

# The daemon-unreachable degradation reasons that count toward the streak. A
# by-design in-process routing (``disabled`` / ``not_registered`` / ``no_notation``
# / ``in_daemon_job``) is NOT a degradation — it neither increments nor resets the
# streak. Neither is ``handover_void``: the session waited for an announced new server
# through a change of servers and built itself, so no server is known to be down.
# Mirrors build_server's REASON_* degraded set (the daemon was expected to serve but
# did not answer).
_DEGRADED_ROUTING_REASONS = frozenset(
    {'socket_absent', 'unreachable', 'impostor_socket', 'handshake_failed', 'version_mismatch'}
)


def _utc_now_iso() -> str:
    """Return the current UTC time as an ISO-8601 ``...Z`` string."""
    return datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


def _fallback_state_path() -> Path:
    """Return the machine-global fallback-streak state file path."""
    return home_root() / 'marshalld' / _FALLBACK_STATE_FILENAME


def _read_fallback_state() -> dict[str, Any]:
    """Read the per-plan fallback-streak state, or ``{}`` when absent/unreadable."""
    try:
        data = json.loads(_fallback_state_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_fallback_state(state: dict[str, Any]) -> None:
    """Persist the per-plan fallback-streak state (best-effort, fail-open).

    Writes ATOMICALLY (a per-pid temp file + ``os.replace``) so a concurrent
    reader on the build hot path never observes a torn/partial JSON document when
    several in-process builds fall back at once. The surrounding read-modify-write
    is unlocked and best-effort by design — a lost increment merely delays the
    escalation by one build — but a half-written file, which would read back as
    ``{}`` and silently reset the streak, is prevented outright.
    """
    path = _fallback_state_path()
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
        tmp.write_text(json.dumps(state), encoding='utf-8')
        os.replace(tmp, path)
    except OSError:
        pass


_ROUTING_AUDIT_FILENAME = 'routing-audit.jsonl'
"""Machine-global append-only record of every build-routing resolution.

The per-build ``[BUILD-SERVER] resolved build`` line reaches stderr always, and a
plan's work log when the build names a real plan. A PLAN-LESS build — the shape
every runbook-lane build takes — therefore has no durable record at all, and
"was the daemon used, or did this build run in-process?" can only be answered by
watching ``ps`` while it runs. This file closes that gap: one JSON object per
resolution, plan-less builds included, so the question is answerable after the
fact.
"""

_ROUTING_AUDIT_MAX_BYTES = 2 * 1024 * 1024
"""Size at which the audit file is rotated to a single ``.1`` companion.

One line per build is a few hundred bytes and the file is operator-read, never
parsed on a hot path, so one retained generation is enough history.
"""


def _routing_audit_path() -> Path:
    """Return the machine-global routing-audit path."""
    return home_root() / 'marshalld' / _ROUTING_AUDIT_FILENAME


def _append_routing_audit(record: dict[str, Any]) -> None:
    """Append one routing-resolution record, best-effort and fail-open.

    A single ``O_APPEND`` write of a sub-page line is atomic, so concurrent
    in-process builds never interleave a record. Any I/O failure is swallowed:
    the audit is a diagnostic, never a reason to abort a build.
    """
    try:
        path = _routing_audit_path()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            if path.stat().st_size >= _ROUTING_AUDIT_MAX_BYTES:
                os.replace(path, path.with_name(f'{path.name}.1'))
        except OSError:
            pass
        line = json.dumps(record, sort_keys=True, separators=(',', ':')) + '\n'
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, line.encode('utf-8'))
        finally:
            os.close(fd)
    except OSError:
        pass


def _update_fallback_streak(resolved: str, reason: str | None, plan_id: str | None) -> tuple[str | None, bool]:
    """Track the plan's consecutive daemon-unreachable fallbacks.

    Returns ``(escalation_message, suppress_repeat)``:

    * A **routed** build (or a clean resolution) resets the plan's streak — the
      daemon is reachable again — and records the reachable timestamp.
    * A **by-design in-process** build (``disabled`` / ``no_notation`` / …, any
      reason not in :data:`_DEGRADED_ROUTING_REASONS`) is neither a degradation
      nor a recovery: the streak is untouched and the per-build line emits as
      normal.
    * A **daemon-unreachable** fallback increments the streak. While the count is
      at or below :data:`_FALLBACK_WARN_STREAK` the per-build WARNING stands
      (``(None, False)``). The first fallback that crosses the threshold returns a
      one-time transition ``escalation_message`` AND ``suppress_repeat=True`` so
      the ERROR replaces that build's WARNING; every further consecutive fallback
      returns ``(None, True)`` — the repeat is suppressed, the single transition
      already stands for the ongoing outage.

    Best-effort and fail-open: any failure resolves to ``(None, False)`` so the
    build's normal logging is unchanged and the build never aborts on state I/O.

    Args:
        resolved: The routing outcome (``routed`` / ``in_process`` / ``fail-loud``).
        reason: The degradation reason, or ``None``.
        plan_id: Submitting plan id (the streak is per-plan; a plan-less build
            shares the ``NO_PLAN`` key).

    Returns:
        The ``(escalation_message, suppress_repeat)`` pair.
    """
    try:
        key = plan_id or NO_PLAN_SENTINEL
        now = _utc_now_iso()
        all_state = _read_fallback_state()
        state = dict(all_state.get(key) or {})

        if resolved == 'routed':
            all_state[key] = {'last_reachable': now}
            _write_fallback_state(all_state)
            return None, False

        if resolved != 'in_process' or reason not in _DEGRADED_ROUTING_REASONS:
            return None, False

        count = int(state.get('count', 0) or 0) + 1
        state['count'] = count
        state.setdefault('first_unreachable', now)

        if state.get('escalated'):
            # Outage already escalated once — keep counting, suppress the repeat.
            all_state[key] = state
            _write_fallback_state(all_state)
            return None, True

        if count > _FALLBACK_WARN_STREAK:
            state['escalated'] = True
            all_state[key] = state
            _write_fallback_state(all_state)
            message = (
                f'[BUILD-SERVER] marshalld unreachable: last reachable at '
                f'{state.get("last_reachable", "unknown")}, unreachable since '
                f'{state.get("first_unreachable", now)}, {count} builds degraded to in-process '
                f'(reason={reason}). Daemon scheduling is unavailable for this streak: '
                f'plan builds serialize through the machine-global fallback slot (single '
                f'lane), while plan-less builds bypass the slot and serialize only per '
                f'directory — concurrent suites of DIFFERENT directories still run '
                f'together and may exhaust memory (OOM) where the daemon would have '
                f'scheduled them. Further identical '
                f'fallbacks are suppressed until the daemon is reachable again.'
            )
            return message, True

        all_state[key] = state
        _write_fallback_state(all_state)
        return None, False
    except Exception:  # escalation is best-effort, never abort a build
        return None, False


def _record_resolution(
    requested: str,
    resolved: str,
    reason: str | None,
    notation: str,
    plan_id: str | None,
) -> None:
    """Record the requested-vs-resolved build-routing decision to both sinks.

    The routing resolution is the one diagnostic that distinguishes a routed
    build from an in-process one and names WHY an in-process build was chosen,
    so it MUST NOT be emitted through ``logging`` alone: this build subprocess
    configures no handler, so a ``logger.info`` call is discarded by Python's
    last-resort WARNING threshold and the line is lost. It is therefore emitted
    twice — unconditionally to stderr (``[EXEC]`` parity, and the only sink a
    plan-less build has), and to the plan's captured work log when ``plan_id``
    names a REAL plan (mirroring ``build_server._audit_log``, which likewise
    no-ops for a plan-less build).

    D5: consecutive daemon-unreachable fallbacks are folded by
    :func:`_update_fallback_streak` — once a plan's streak crosses
    :data:`_FALLBACK_WARN_STREAK`, one ERROR naming the reachable→unreachable
    transition replaces the identical work-log WARNING, and further repeats are
    suppressed until a routed build resets the streak. The stderr parity line is
    unaffected; only the persistent work-log record is de-duplicated.

    Args:
        requested: The caller's ``execution_mode`` (``auto`` / ``in_process`` /
            ``daemon``).
        resolved: The routing outcome — ``routed``, ``in_process``, or
            ``fail-loud``.
        reason: The degradation / refusal reason, or ``None`` when the
            resolution carries none.
        notation: The executor notation the daemon re-runs for this build.
        plan_id: Submitting plan id; anything :func:`names_real_plan` rejects is
            a plan-less build (the work-log emission is skipped, the stderr
            emission is not).
    """
    # The wait mechanism this build-arm record names, drawn from the same closed
    # vocabulary the CI arm uses so one ``mechanism=`` log query matches both
    # arms. It is a pure rendering of the already-decided ``resolved`` value:
    # ``routed`` ran on the daemon long-poll; ``in_process`` is the in-process
    # fallback realisation; ``fail-loud`` is the ``execution_mode=daemon`` hard
    # refusal where routing was unavailable and NO build ran at all (in-process
    # or otherwise), so it MUST NOT claim ``in_process_fallback`` — that would
    # log an in-process realisation that never happened.
    _RESOLVED_TO_MECHANISM = {
        'routed': 'daemon_longpoll',
        'in_process': 'in_process_fallback',
        'fail-loud': 'no_build',
    }
    # An unrecognized ``resolved`` value reports ``unknown`` — the same
    # fail-closed rule the serialization label below follows, so the two fields
    # of one record never disagree about a routing branch this map does not know.
    mechanism = _RESOLVED_TO_MECHANISM.get(resolved, 'unknown')
    # The serialization state names which SLOT scheduler serialized this build:
    # the daemon's cross-plan scheduling, the machine-global fallback slot,
    # or nothing (the fail-loud refusal ran no build). A down daemon is
    # greppable here from the first fallback — the degradation never reads
    # as a normally-scheduled build. Two fail-closed rules keep the label
    # honest: an unrecognized `resolved` value reports `unknown` (never a
    # guessed lane — a new routing branch must extend this map), and a
    # plan-less in-process build reports `directory-only`: it enters no slot
    # scheduler, and the per-directory build lock is the only serialisation it
    # has. The token never says "unserialized", because the build IS serialised
    # against other builds of its own directory.
    _RESOLVED_TO_SERIALIZATION = {
        'routed': 'daemon-scheduled',
        'in_process': 'fallback-slot',
        'fail-loud': 'no_build',
    }
    serialization = _RESOLVED_TO_SERIALIZATION.get(resolved, 'unknown')
    if resolved == 'in_process' and not names_real_plan(plan_id):
        serialization = 'directory-only'
    # The durable half of the record. The stderr line below is the only sink a
    # PLAN-LESS build has and an agent harness discards it, while the plan work
    # log is skipped for that same build by design — so without this append an
    # in-process build leaves no trace at all once it exits.
    _append_routing_audit(
        {
            'kind': 'routing',
            'ts': _utc_now_iso(),
            'requested': requested,
            'resolved': resolved,
            'reason': reason,
            'notation': notation,
            'plan_id': plan_id or NO_PLAN_SENTINEL,
            'mechanism': mechanism,
            'serialization': serialization,
        }
    )
    message = (
        f'[BUILD-SERVER] resolved build (requested={requested}, resolved={resolved}, '
        f'reason={reason}, notation={notation}, plan={plan_id}, mechanism={mechanism}, '
        f'serialization={serialization})'
    )
    # D5: fold a sustained run of daemon-unreachable fallbacks into ONE transition
    # ERROR instead of the N+1st identical WARNING (see _update_fallback_streak).
    escalation_message, suppress_repeat = _update_fallback_streak(resolved, reason, plan_id)
    # The per-build stderr line is [EXEC] parity and the only sink a plan-less
    # build has, so it is emitted unconditionally; the escalation governs the
    # PERSISTENT work-log WARNING, which is the record a "was the daemon up?" scan
    # reads and where the identical repeats accumulate.
    print(message, file=sys.stderr)
    if escalation_message is not None:
        print(escalation_message, file=sys.stderr)
    if names_real_plan(plan_id):
        if escalation_message is not None:
            # One-time transition ERROR replaces this build's work-log WARNING.
            log_entry('work', plan_id, 'ERROR', escalation_message)
        elif not suppress_repeat:
            # Every fallback and refusal logs at WARNING — matching the client's
            # existing level convention; a clean resolution stays INFO.
            level = 'WARNING' if resolved == 'fail-loud' or reason is not None else 'INFO'
            log_entry('work', plan_id, level, message)
        # else: an already-escalated ongoing outage — the identical work-log
        # WARNING is suppressed; the single transition ERROR stands for it.


def _append_gate_build_row(
    *,
    notation: str,
    plan_id: str | None,
    command_args: str,
    command_str: str,
    result: DirectCommandResult,
    route: str,
) -> None:
    """Append one ``kind=build`` ledger row for a terminal gate route.

    The shared routing seam runs each build on exactly one terminal route —
    ``in_process`` or ``routed`` — and each such run MUST leave a ``kind=build``
    row naming the route, the exit code, and the executed-test population, so a
    green gate never reads as ungated failures. The population is read from
    whichever layer measured it — ``routed_tests_run`` on the routed route,
    ``measured_tests_run`` (written back by ``cmd_run_common``) on the in-process
    one — and is omitted only when neither measured it. This append is UNCONDITIONAL on
    both terminal routes, and the executor dispatch boundary stamps its own
    sha-bearing row independently — so a build that crosses that boundary leaves
    TWO ``kind=build`` rows, and only a direct ``cmd_run`` call (including the
    red-first unit-test path) leaves this one alone. A consumer counting
    ``kind=build`` rows to audit gate coverage MUST deduplicate rather than
    assume one row per build.

    Terminal-only: a daemon-routed running hand-back (``status: running``) is
    not a verdict — the build is still working on the daemon — so the routed
    call site skips this append for it. A row for an unfinished build would
    carry ``ledger_status: unknown`` with exit 0, which an exit-code-only
    consumer reads as a completed gate.

    Best-effort and fail-open: any import, hash, or append failure is swallowed
    so a ledger outage never aborts a build. True daemon failure rows are NOT
    suppressed — every terminal route appends, whatever its status.

    The row carries ``worktree_sha=None`` deliberately: resolving the currency
    hash here would issue ``subprocess.run`` git calls AFTER the build, which
    hijacks the globally-patched ``subprocess.run`` mock the
    timeout-truthfulness suite asserts on (its ``call_args`` would read our git
    call, which carries no ``timeout`` kwarg). The executor dispatch boundary
    already stamps the sha-bearing row for real runs; this seam-level row proves
    route/exit-code/population for direct ``cmd_run`` calls.
    """
    try:
        from _ledger_core import append_entry, build_record

        raw_status = str((result or {}).get('status', ''))
        ledger_status = raw_status if raw_status in ('success', 'error', 'timeout', 'killed') else 'unknown'
        try:
            exit_code = int((result or {}).get('exit_code', 0) or 0)
        except (TypeError, ValueError):
            exit_code = 0
        log_file = str((result or {}).get('log_file', '') or '')
        # The executed-test population, from whichever layer measured it: the
        # daemon's inner wrapper on the routed route (``routed_tests_run``), or
        # this process's own renderer on the in-process route
        # (``measured_tests_run``, written back by ``cmd_run_common``). Absent
        # on both means unmeasured, and the row then carries no ``tests_run``.
        measured_tests = (result or {}).get('routed_tests_run')
        if measured_tests is None:
            measured_tests = (result or {}).get('measured_tests_run')
        outcome: dict[str, Any] = {'route': route}
        if measured_tests is not None:
            try:
                outcome['tests_run'] = int(measured_tests)
            except (TypeError, ValueError):
                pass
        record_args = f'{command_args} [route={route}]' if command_args else f'[route={route}]'
        record = build_record(
            notation=notation,
            plan_id=plan_id or NO_PLAN_SENTINEL,
            args=record_args,
            exit_code=exit_code,
            status=ledger_status,
            worktree_sha=None,
            log_file=log_file,
            command=command_str,
            duration_seconds=None,
            outcome=outcome,
        )
        append_entry(record)
    except Exception:
        pass


def _launch_fault_extra(fault: Any) -> dict[str, Any]:
    """Carry a launch fault's three identifying facts onto a routed result.

    The inner wrapper never launched the build, so there are no per-test rows and
    no bound to hand on — only WHY it could not start. Each fact is attached only
    when the log stated it, so an older wrapper that published none leaves the
    keys off rather than present-but-empty.

    Args:
        fault: The :class:`InnerFault` read back from the job log, or ``None``.

    Returns:
        The extras dict (possibly empty).
    """
    if fault is None:
        return {}
    extra: dict[str, Any] = {}
    for name in ('reason', 'wrapper', 'project_dir'):
        value = getattr(fault, name, None)
        if value:
            extra[name] = value
    return extra


def _routed_errors_extra(verdict: Any) -> dict[str, Any]:
    """Carry the INNER wrapper's own verdict facts onto a routed result.

    The routing counterpart of ``routed_tests_run``, and the same boundary defect
    one field over. The log a routed run hands back is the daemon job log — the
    wrapper's emitted TOON, not the raw test-runner output — so the outer
    renderer's re-parse of it finds no per-test rows and falls through to its
    synthetic ``build_failure`` row reading *"Build failed but no structured
    errors were parsed"*. The inner wrapper had already parsed them correctly;
    the routing layer's job is to hand them on, not to re-derive them.

    The child is also the single WRITER for a routed run, so the facts only it
    knows ride with the rows: ``findings_bound`` (what its auto-store did) and
    ``qgate_persist_failed`` / ``qgate_persist_failure`` (a producer mismatch its
    store could not record). Without them the parent reports a bounded, possibly
    lossy child run as a plain unbounded failure.

    An absent verdict or an empty table attaches NO key, so the renderer keeps its
    existing re-parse path unchanged for every build that carries nothing.

    Args:
        verdict: The :class:`LogVerdict` read back from the job log, or ``None``.

    Returns:
        The routed keys the verdict carries, or ``{}`` when it carries none.
    """
    if verdict is None:
        return {}
    extra: dict[str, Any] = {}
    if verdict.errors:
        extra['routed_errors'] = [dict(row) for row in verdict.errors]
    if verdict.findings_bound:
        extra['findings_bound'] = dict(verdict.findings_bound)
    if verdict.qgate_persist_failed:
        extra['qgate_persist_failed'] = True
        if verdict.qgate_persist_failure is not None:
            extra['qgate_persist_failure'] = dict(verdict.qgate_persist_failure)
    return extra


def _wire_applied_bound(waited: dict[str, Any]) -> tuple[int | None, str | None]:
    """Read the applied bound and its source off a client ``wait`` payload.

    The bound is what the daemon says the job was measured against; a daemon
    that predates the field sends none. Anything that is not a positive integer
    reads as "no bound stated", and a source is returned only beside a bound —
    a source with no number names nothing.

    Args:
        waited: The client ``wait`` status-TOON.

    Returns:
        ``(bound_seconds, source)``, each ``None`` when the payload does not
        state it.
    """
    bound = waited.get('timeout_used_seconds')
    # bool is an int subclass — `True` would otherwise read as a 1-second bound.
    if isinstance(bound, bool) or not isinstance(bound, int) or bound <= 0:
        return None, None
    source = waited.get('timeout_source')
    return bound, str(source) if source else None


def _applied_bound_extra(source: str | None, command_key: str | None) -> dict[str, Any]:
    """Build the ``timeout_source`` / ``command_key`` extras for a non-finish result.

    Each key is attached only when its value is known, so an unknown origin stays
    absent from the result rather than being rendered as a value.

    Args:
        source: Where the applied bound came from, or ``None``.
        command_key: The run-configuration key of the build, or ``None``.

    Returns:
        The extras dict (possibly empty).
    """
    extra: dict[str, Any] = {}
    if source:
        extra['timeout_source'] = source
    if command_key:
        extra['command_key'] = command_key
    return extra


def _daemon_result_to_direct(
    waited: dict[str, Any], command_str: str, command_key: str | None = None
) -> DirectCommandResult:
    """Map a client ``wait`` payload to a ``DirectCommandResult``, carrying the queue facts.

    The status mapping lives in :func:`_map_daemon_result`; this wrapper adds the two
    facts that hold for every terminal status: ``queued_seconds``, the wait this build
    paid for its directory/slot, and ``no_parallel``, whether the daemon ran it alone.
    They travel on the terminal result too, not only on the hand-back, so a build that
    waited and then failed still reports what the wait cost. They are carried at the
    boundary rather than added to each of that function's returns, so a new terminal
    leg cannot silently drop them.
    """
    result = _map_daemon_result(waited, command_str, command_key)
    result['no_parallel'] = job_view(waited)['no_parallel']
    queued_seconds = _coerce_queued_seconds(waited)
    if queued_seconds is not None:
        result['queued_seconds'] = queued_seconds
    return result


def _map_daemon_result(waited: dict[str, Any], command_str: str, command_key: str | None = None) -> DirectCommandResult:
    """Map a client ``wait`` status-TOON to a ``DirectCommandResult``.

    The daemon's terminal job statuses (``success|failure|timeout|killed``) are
    rendered into the shared build-result shape so the routed build flows through
    the SAME ``cmd_run_common`` rendering/parse path as an in-process build. The
    mapping is status-preserving in BOTH non-finish directions: ``timeout`` maps
    to a timeout result and ``killed`` maps to a ``killed`` result carrying the
    no-blind-retry message, so a harness reap on the daemon side is never
    mistaken for a flaky build — and never for a red one.

    The wire has four terminal rows and the wrapper's vocabulary has six, and the
    supervisor translates the wrapper's own ``timeout`` and ``killed`` onto the
    wire rows of the same names. The ``failure`` row is what the wire uses for the
    remaining non-green verdicts — ``error`` when the build ran and failed,
    ``indeterminate`` and the live ``running`` hand-back — so a ``failure`` job
    becomes an ``error`` only when the child's own log verdict says the build ran
    and failed; any other verdict the log states is re-rendered as itself. A
    terminal ``job_status`` outside the wire vocabulary passes through verbatim and
    is handled by this function's own final branch, not by ``failure``.

    The rendered first-class ``killed`` status is what survives the renderer: an
    ``error_result`` whose ``error`` field merely names the kill is rebuilt from that
    field alone by ``cmd_run_common``, so the marker never reaches a consumer and the
    daemon's correctly-classified kill arrives at every gate as a build failure.
    Mapping to a first-class status is what carries the daemon's verdict through the
    renderer intact.

    On a ``success`` job status the client independently CROSS-CHECKS the routed
    verdict: it re-reads the job log's own build TOON through the shared
    :func:`read_log_verdict` and FAILS CLOSED when that verdict disagrees
    (``status`` is not ``success``), rather than trusting the daemon's
    ``job_status`` blindly. This is the client-side defense-in-depth backstop for
    the window where a daemon could lag the server-side narrowing. A ``None``
    verdict (no parseable TOON — a non-wrapper command) keeps ``success``,
    mirroring the daemon's own None-keeps-verdict rule so both sides stay
    consistent.

    **The cross-check preserves WHICH non-green the log reported.** Returning a
    flat ``error`` there would defeat the whole mapping above it: the two
    conditions a stale daemon is most likely to mis-report are precisely the two
    NON-FINISHES, so a routed timeout or an inner kill would arrive at every gate
    as a red build — through the very code path that exists to catch a routed
    false signal.

    A terminal ``job_status`` this client does not recognise (a version-skewed
    daemon — the condition ``manage-build-server status`` reports as
    ``binary_diverges``) is ``indeterminate``, NOT ``error``. Claiming a build
    failure because the two sides disagree about vocabulary would assert a
    verdict nobody produced.

    **The bound on a ``timeout`` or ``killed`` result is the daemon's, never the
    elapsed time.** ``timeout_used_seconds`` and ``timeout_source`` are taken
    from the wait payload as the daemon stated them. A daemon that states no
    bound (a version-skewed one) yields a result carrying NEITHER field — the
    job's ``duration_seconds`` is a different measurement and is never
    substituted, because a job that ran 300 s under an 1800 s bound would then
    report a 300 s bound that never existed. ``command_key`` is the routing
    client's own, since the daemon has no notion of it.

    Args:
        waited: The client ``wait`` status-TOON.
        command_str: The command the daemon ran.
        command_key: The run-configuration key of the build, attached to a
            ``timeout`` or ``killed`` result when supplied.

    Returns:
        The routed child's verdict, under ONE rule: the result is the child's own
        verdict wherever the child stated one. A ``success`` stays ``success``; a
        ``timeout`` or ``killed`` stays a non-finish carrying the bound that fired;
        a PRE-TOOL fault is reported under its own name with its own exit code; a
        LAUNCH fault keeps its own class and reason with the code the producer
        observed (``-1`` only when no child ran); a child that
        ran and failed is ``error`` / ``build_failed`` with the rows it parsed; and
        an undetermined or unrecognised verdict is ``indeterminate`` carrying the
        producer's own message. ``build_failed`` is produced only for a build that
        actually ran and failed.
    """
    job_status = str(waited.get('job_status', ''))
    log_file = str(waited.get('log_file', '') or '')
    duration = int(waited.get('duration_seconds', 0) or 0)
    exit_code = int(waited.get('exit_code', 0) or 0)

    if job_status == 'success':
        verdict = read_log_verdict(log_file)
        if verdict is not None and verdict.status != STATUS_SUCCESS:
            return _result_for_log_verdict(
                verdict, duration=duration, log_file=log_file, command_str=command_str, command_key=command_key
            )
        # CARRY the inner wrapper's own executed-test count. The renderer would
        # otherwise re-parse THIS log — which holds the wrapper's emitted TOON,
        # not the raw test-runner output — find no summary, and publish a zero
        # over a run that executed thousands of tests. The count is attached
        # under a distinct key so the renderer can tell "the routed build
        # measured it" from "nothing measured it"; an absent verdict or an
        # absent key leaves it off entirely, which reads as UNKNOWN downstream.
        #
        # A boundary rule, not a field bug: a routed result carries what the routed
        # job measured, and the outer wrapper re-derives nothing it was handed. The
        # same rule is what keeps ``duration_seconds`` the value the routed job
        # reported rather than the outer wall clock.
        routed_extra: dict[str, Any] = {}
        if verdict is not None and verdict.tests_run is not None:
            routed_extra['routed_tests_run'] = verdict.tests_run
        return success_result(duration, log_file, command_str, **routed_extra)  # type: ignore[return-value]
    if job_status == WIRE_STATUS_TIMEOUT:
        bound, source = _wire_applied_bound(waited)
        return timeout_result(  # type: ignore[return-value]
            bound, duration, log_file, command_str, **_applied_bound_extra(source, command_key)
        )
    if job_status == WIRE_STATUS_KILLED:
        bound, source = _wire_applied_bound(waited)
        killed_extra = _applied_bound_extra(source, command_key)
        if bound is not None:
            killed_extra['timeout_used_seconds'] = bound
        result = killed_result(
            exit_code=exit_code or -1,
            duration_seconds=duration,
            log_file=log_file,
            command=command_str,
            **killed_extra,
        )
        # The daemon's own wording wins when it supplied one; killed_result's
        # KILLED_MESSAGE is the fallback, so the two legs never diverge.
        daemon_message = waited.get('message')
        if daemon_message:
            result['message'] = str(daemon_message)
        # Why the daemon ended the job, when it says so: a job that a stopping
        # server ended must not read like one that an unknown signal ended.
        for name in ('reason', REFUSAL_FIELD):
            stated = waited.get(name)
            if isinstance(stated, str) and stated:
                result[name] = stated
        return result  # type: ignore[return-value]
    if job_status == WIRE_STATUS_FAILURE:
        # A daemon that could not PREPARE or USE the job log reports its own launch
        # fault in the payload and leaves no log to read, so the log read below sees
        # nothing. Without this branch the class and its reason are lost and the job
        # reads as a red build the daemon never ran.
        daemon_fault = waited.get('error')
        if isinstance(daemon_fault, str) and daemon_fault in RESULT_LAUNCH_FAULT_ERRORS:
            daemon_extra = {name: waited[name] for name in ('reason', 'wrapper', 'project_dir') if waited.get(name)}
            # A post-run log fault carries the child's own exit code; only a PRE-SPAWN
            # fault has none. Overwriting an observed code with -1 made a completed
            # child look like a launch that never happened.
            observed = waited.get('exit_code')
            daemon_exit = observed if isinstance(observed, int) and not isinstance(observed, bool) else -1
            return error_result(  # type: ignore[return-value]
                daemon_fault,
                daemon_exit,
                duration,
                log_file,
                command_str,
                **daemon_extra,
            )
        # The routed-failure leg: the daemon's own exit-0-narrowing already
        # downgraded the wrapper's `error` verdict to `failure`, so the log is read
        # here to carry the per-test rows it recorded. Without them the renderer
        # re-parses this same TOON as if it were test-runner output and synthesises
        # one opaque row.
        verdict = read_log_verdict(log_file)
        if verdict is not None and verdict.fault is not None:
            # The inner wrapper never launched the build. Reporting that as a
            # generic ``build_failed`` hides a missing wrapper behind a build
            # failure; the fault class and its reason travel instead, with
            # exit -1 so the renderer's launch-fault leg (not its build-failure
            # leg) owns it.
            return error_result(  # type: ignore[return-value]
                verdict.fault.error,
                -1,
                duration,
                log_file,
                command_str,
                **_launch_fault_extra(verdict.fault),
            )
        if verdict is not None and verdict.child_fault is not None:
            return _child_fault_result(verdict.child_fault, exit_code, duration, log_file, command_str)
        # The wire reports ``indeterminate`` and the live hand-back as
        # ``failure``, so a child that reported either arrives here too. Re-render
        # the child's own verdict rather than collapsing it into a red build: only
        # ``error`` means the build ran and failed. This is what carries a
        # producer's named reason (and its ``message``) across the routed hop
        # instead of substituting a generic failure for it.
        if verdict is not None and verdict.status not in (RESULT_STATUS_SUCCESS, RESULT_STATUS_ERROR):
            return _result_for_log_verdict(
                verdict,
                duration=duration,
                log_file=log_file,
                command_str=command_str,
                command_key=command_key,
            )
        return error_result(  # type: ignore[return-value]
            ERROR_BUILD_FAILED,
            exit_code or 1,
            duration,
            log_file,
            command_str,
            **_routed_errors_extra(verdict),
        )
    return indeterminate_result(  # type: ignore[return-value]
        f'daemon reported terminal job_status {job_status!r}, which this client '
        f'does not recognise; the build outcome is undetermined. A version-skewed '
        f'daemon is the likely cause — check `manage-build-server status` for '
        f'binary_diverges.',
        duration,
        log_file,
        command_str,
        exit_code=exit_code or -1,
    )


def _child_fault_result(
    fault: Any, exit_code: int, duration: int, log_file: str, command_str: str
) -> DirectCommandResult:
    """Carry a PRE-TOOL fault the child reported as itself, with its own exit code.

    A build process that refuses before any build tool runs — the plan tree will
    not resolve, the two routing flags were both supplied, the executor rejected
    the dispatch, no build slot was admitted — is not a red build. The name, the
    reason, the message and the exit code are the whole result: there is no test
    row to collect and no bound to report, so the synthetic ``build_failure`` row
    is exactly the fabrication the renderer must not publish over it. The exit code
    is the CHILD's, so the routed path answers what a direct build already answers
    (``worktree_resolution_failed`` with 2).

    Each field is carried under the name the child emitted it under, and only when
    the child emitted it: a body that states ``message`` and no ``reason`` reaches
    the caller with ``message`` set and ``reason`` absent, exactly as it does on the
    direct path. Substituting one for the other would make the same fault arrive
    under different field names on the two routes.

    Args:
        fault: The :class:`ChildFault` read back from the job log.
        exit_code: The daemon's job exit code — the child's own.
        duration: Wall-clock duration reported by the daemon.
        log_file: The job log path.
        command_str: The command that was executed.

    Returns:
        The error result under the child's own name.
    """
    extra: dict[str, Any] = {}
    for name in ('reason', 'message'):
        value = getattr(fault, name, None)
        if value:
            extra[name] = value
    return error_result(  # type: ignore[return-value]
        fault.error,
        exit_code or 2,
        duration,
        log_file,
        command_str,
        **extra,
    )


def _result_for_log_verdict(
    verdict: Any, *, duration: int, log_file: str, command_str: str, command_key: str | None = None
) -> DirectCommandResult:
    """Render a disagreeing job-log verdict into its OWN result shape.

    The cross-check in :func:`_daemon_result_to_direct` fires when the daemon
    said ``success`` and the job log says otherwise. What the log says is one of
    the wrapper's three non-green values, and they are not interchangeable —
    ``timeout`` and ``killed`` are NON-FINISHES that reported no verdict, while
    ``error`` is a build that ran and failed OR a launch fault that never ran at
    all (the two are separated by the fault's own class and reason, see below).
    Mapping all three onto ``error_result`` would make the backstop itself the
    collapse.

    A status outside the wrapper's vocabulary is ``indeterminate``: the log said
    something this client cannot interpret, which supports no verdict at all.

    The bound on a ``timeout`` or ``killed`` result is the INNER wrapper's own —
    the one the log states — with its source and command key. A log that states
    no bound yields a result carrying neither ``timeout_used_seconds`` nor
    ``timeout_source``; ``duration`` is never substituted for the bound.

    Args:
        verdict: The :class:`LogVerdict` read back from the job log.
        duration: Wall-clock duration reported by the daemon.
        log_file: The job log path.
        command_str: The command that was executed.
        command_key: The routing client's run-configuration key, used when the
            log states none of its own.

    Returns:
        The matching ``DirectCommandResult``.
    """
    status = str(verdict.status)
    exit_code = verdict.exit_code
    bound = verdict.timeout_used_seconds
    bound_extra = _applied_bound_extra(
        verdict.timeout_source if bound is not None else None,
        verdict.command_key or command_key,
    )
    if status == 'timeout':
        return timeout_result(bound, duration, log_file, command_str, **bound_extra)  # type: ignore[return-value]
    if status == RESULT_STATUS_KILLED:
        if bound is not None:
            bound_extra['timeout_used_seconds'] = bound
        return killed_result(  # type: ignore[return-value]
            exit_code=exit_code if exit_code is not None else -1,
            duration_seconds=duration,
            log_file=log_file,
            command=command_str,
            **bound_extra,
        )
    if status == 'error':
        if getattr(verdict, 'fault', None) is not None:
            # A cross-checked verdict that is a LAUNCH FAULT keeps its own class
            # and reason: the build never ran, so a ``build_failed`` here would
            # assert a verdict the inner wrapper never reached.
            return error_result(  # type: ignore[return-value]
                verdict.fault.error,
                -1,
                duration,
                log_file,
                command_str,
                **_launch_fault_extra(verdict.fault),
            )
        if getattr(verdict, 'child_fault', None) is not None:
            # Same rule one layer out: a cross-checked PRE-TOOL fault is the
            # routing/dispatch layer refusing, not a build that ran.
            return _child_fault_result(
                verdict.child_fault,
                exit_code if exit_code is not None else 2,
                duration,
                log_file,
                command_str,
            )
        return error_result(  # type: ignore[return-value]
            ERROR_BUILD_FAILED,
            exit_code or 1,
            duration,
            log_file,
            command_str,
            **_routed_errors_extra(verdict),
        )
    return indeterminate_result(  # type: ignore[return-value]
        # The producer's own wording wins when it stated one — the same rule the
        # ``killed`` leg above applies. Its absence means the log stated no
        # reason, so this client's sentence is the only content the result can
        # honestly carry.
        #
        # Whitespace is collapsed before rendering: a log-sourced message can
        # carry decoded newlines (the TOON reader unquotes escapes), and the
        # result envelope's formatter does not re-escape them inside an ordinary
        # string value.
        ' '.join(str(verdict.message).split())
        if getattr(verdict, 'message', None)
        else (
            f'job log reported status {status!r}, which is outside the build-result '
            f'vocabulary; the build outcome is undetermined.'
        ),
        duration,
        log_file,
        command_str,
        exit_code=exit_code if exit_code is not None else -1,
    )


# Single running hand-back contract on every tier: the wrapper call
# for a daemon-routed build returns within _DAEMON_WAIT_BOUND_SECONDS with a
# terminal result or a live running hand-back carrying the daemon job_id, and
# the orchestrator re-attaches with a bounded wait on that id. Backgrounding
# (run_in_background) is named only for the non-daemon fallback, never for a
# daemon-routed build.
#
# The bound stays below the per-call Bash ceiling: preflight, submit and job
# start run inside the same tool call before the wait, so a bound equal to
# the ceiling would overrun it. A routed build outliving the bound hands back
# a live running status plus the job id, and the leaf carries that hand-back
# forward through pending_verify_steps rather than backgrounding it.
_DAEMON_WAIT_BOUND_SECONDS = 300
"""Foreground-safe bound for one daemon-routed wrapper call.

Mirrors the build-server-client wait default (300 s), kept below the per-call
Bash ceiling so the call's setup fits inside the same tool call: the daemon
holds each long-poll server-side, so one call returns within the bound while
a job that outlives it gets the running hand-back instead of blocking.
"""


def _running_hand_back(
    job_id: str, command_str: str, started_monotonic: float, reply: dict[str, Any]
) -> DirectCommandResult:
    """Build the running hand-back for a job that outlived the bound.

    Carries ``job_id`` plus ``job_status`` on both the JSON and TOON result paths
    (see ``_build_format.EXTRA_FIELDS``) so neither projection drops them.
    ``job_status`` is the daemon's own last-reported live status — ``queued`` for a
    job that had not started when the bound expired, ``running`` once it had — so a
    job that never began is not described as one that did. ``log_file`` is whatever
    the reply reported, else empty. The job's place in the queue
    (``_build_server_protocol.JOB_VIEW_FIELDS``) travels as the reply stated it. When the
    server did not answer the last wait, the reason (``UNANSWERED_FIELD``) and the message
    that says what to do travel too: the job then only looks queued.

    Args:
        job_id: The daemon-assigned job id to re-attach to.
        command_str: The command the daemon ran.
        started_monotonic: ``time.monotonic()`` at route entry, for duration.
        reply: The client's last reply about the job: the last wait, or the submit
            when the bound expired before any wait.

    Returns:
        The running hand-back result.
    """
    duration = int(time.monotonic() - started_monotonic)
    result = running_result(job_id, duration, str(reply.get('log_file', '') or ''), command_str)
    result.update(job_view(reply))
    queued_seconds = _coerce_queued_seconds(reply)
    if queued_seconds is not None:
        result['queued_seconds'] = queued_seconds
    # The top-level status stays `running` (it is the hand-back shape a caller
    # re-attaches from), while `job_status` reports what the daemon last said —
    # `queued` when the job had not started, `running` once it had. Reporting
    # `running` for a job that never began would overstate progress.
    observed_status = str(reply.get('job_status', '') or '')
    if observed_status in WIRE_LIVE_STATUSES:
        result['job_status'] = observed_status
    if reply.get(UNANSWERED_FIELD):
        result.update({name: str(reply[name]) for name in (UNANSWERED_FIELD, 'message') if reply.get(name)})
    return result  # type: ignore[return-value]


def _coerce_queued_seconds(waited: dict[str, Any]) -> int | None:
    """Read a wait payload's ``queued_seconds``, or ``None`` when it carries none.

    Absence is preserved: a daemon that predates the field must not have a
    fabricated zero substituted for how long the job waited.
    """
    raw = waited.get('queued_seconds')
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
        return None
    return raw


_PLAN_ID_FLAG = '--plan-id'
"""The plan-attribution flag a routed argv can carry (never a path the daemon re-resolves).

It names the plan for the ledger row and the build slot; the tree travels separately
as ``--resolved-project-dir`` so the child never has to re-resolve it. When the
carry is absent — a tree that still holds the plan record, and so resolves it
itself — the child re-resolves this value against its own tree.
"""

_PROJECT_DIR_FLAG = '--project-dir'
"""The one path-valued flag a CALLER can hand a routed argv whose value the daemon re-resolves.

``_absolutise_project_dir`` rewrites its value before submission. The other
path-shaped flags are checked, and none of them can arrive here relative:

* ``--plan-id`` is mutually exclusive with ``--project-dir`` and names a PLAN, not
  a path. In a ROUTED dispatch the child resolves it against the tree it starts in,
  exactly as any other invocation does; when that tree holds the plan record the two
  resolutions agree, and when it does not — the finalize move-back window — the tree
  the routing process resolved travels beside it as ``--resolved-project-dir`` (see
  :func:`_carry_resolved_tree`), already absolute.
* ``--working-dir`` and a pair-bearing ``--env`` make a build daemon-incompatible,
  so such a build never reaches this seam at all — under ``auto`` it falls back
  in-process before routing, and under ``daemon`` it fails loud (see ``cmd_run``).
* ``--root`` is declared only on the ``discover`` subcommand and on Gradle's
  ``find-project``, so it cannot appear in the routed ``run`` argv.
"""


def _carry_resolved_tree(argv: list[str], project_dir: str) -> list[str]:
    """Append the resolved tree to a routed child's argv when the child needs it.

    ``--plan-id`` is resolved by the ROUTING process against ITS tree and then
    re-resolved by the daemon child against the child's tree. Those are the same
    tree except in the finalize move-back window, where ``integrate_into_main``
    has moved the plan directory back to the main checkout and the worktree
    directory still exists: the routing process resolves (main holds the record,
    and it names the still-existing worktree) and the child refuses (its tree no
    longer holds the record). The carry is what removes the second resolution.

    The carry is therefore appended unless the child's own resolution lands on
    ``project_dir`` — the tree the routing process resolved. In the move-back window
    the plan record is absent from that tree and the carry is required. Elsewhere
    the record present there resolves back to the same tree, so appending the flag
    buys nothing — and costs the build outright when the child's executor was
    generated before the flag existed, because such an executor refuses an
    undeclared flag and there is no in-process fallback after a routed result. A
    record that names a DIFFERENT tree is not agreement, so the carry travels and
    the child builds where the routing process decided.

    Only an argv that names a REAL plan is considered at all: a ``--project-dir``
    dispatch already travels as an absolute value, and the ``NO_PLAN`` sentinel is
    not a routing source (its resolution is the submitted tree itself), so neither
    has a resolution to replace. Every existing token is left exactly as it was.

    Args:
        argv: The routed argv tail, already absolutised for ``--project-dir``.
        project_dir: The ABSOLUTE tree the routing process resolved.

    Returns:
        The argv, with the carry appended when the argv names a plan whose record
        is absent from the tree the child will start in.
    """
    carried_plan_id = _flag_value(argv, _PLAN_ID_FLAG)
    if not names_real_plan(carried_plan_id):
        return list(argv)
    assert carried_plan_id is not None  # for mypy; names_real_plan implies non-None
    if _child_resolves_plan_itself(carried_plan_id, project_dir):
        return list(argv)
    return [*argv, _RESOLVED_PROJECT_DIR_FLAG, project_dir]


def _child_resolves_plan_itself(plan_id: str, tree: str) -> bool:
    """Whether a child starting in ``tree`` resolves ``plan_id`` to ``tree`` itself.

    The child's ``--plan-id`` resolution is cwd-relative (ADR-002): it walks up from
    its working directory to the nearest ``.plan/local``, reads the plan record
    under it, and takes the persisted ``worktree_path`` when the record's
    ``worktree_state`` is ``materialized`` — otherwise its own checkout root. The
    carry exists to REPLACE that resolution, so it may be omitted only when the
    resolution it would produce is this same tree.

    A record that is present but names a DIFFERENT tree is the case that makes this
    a comparison rather than an existence check: omitting the carry there would let
    the child build that other tree while the caller attributes the result to this
    one. A tree without its own ``.plan/local``, and a record that cannot be read or
    parsed, are read as "does not resolve to this tree" — the fail-safe direction,
    because the carry is what makes the child build where the routing process
    decided. A readable record whose metadata states no worktree, or states one that
    is not ``materialized``, reads as ``disabled`` / ``pending``: the child resolves
    to its own checkout root, which is this tree, so the carry is omitted.

    Args:
        plan_id: The real plan id the routed argv names.
        tree: The absolute tree the child will start in, and the tree the routing
            process resolved.

    Returns:
        ``True`` only when the child's own resolution lands on ``tree``.
    """
    record = Path(tree) / PLAN_DIR_NAME / 'local' / 'plans' / plan_id / 'status.json'
    try:
        metadata = json.loads(record.read_text(encoding='utf-8')).get('metadata') or {}
        state, worktree_path = derive_worktree_state(metadata)
    except Exception:
        return False
    if state != WORKTREE_STATE_MATERIALIZED:
        # `pending` and `disabled` both resolve to the child's own checkout root.
        return True
    if not worktree_path:
        return False
    # ``realpath`` on both sides: the persisted path is not guaranteed to be
    # canonical, and the routing process's own tree already went through
    # ``resolve()``. Comparing raw spellings would treat two symlinked names of one
    # directory as different trees, append the carry, and hand a surface-predating
    # executor the flag it refuses — the failure this predicate exists to avoid.
    return os.path.realpath(str(worktree_path)) == os.path.realpath(tree)


def _flag_value(argv: list[str], flag: str) -> str | None:
    """Read one flag's value out of an argv, in both token forms; last occurrence wins.

    Args:
        argv: The argv tail to scan.
        flag: The flag spelling, without its value (``--plan-id``).

    Returns:
        The value, or ``None`` when the flag is absent or carries no value.
    """
    value: str | None = None
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == flag:
            if index + 1 < len(argv):
                value = argv[index + 1]
            index += 2
            continue
        if token.startswith(f'{flag}='):
            value = token.split('=', 1)[1]
        index += 1
    return value


def _absolutise_project_dir(argv: list[str], project_dir: str) -> list[str]:
    """Rewrite every ``--project-dir`` value in a routed argv onto ``project_dir``.

    The daemon re-runs the submitted command with its working directory set to
    the resolved project tree, so a RELATIVE ``--project-dir`` — the form the
    runbook lane hands every build, ``.plan/local/worktrees/{plan_id}`` — is
    resolved a SECOND time against that tree and names a directory that does not
    exist. The wrapper lookup then misses the project's own wrapper, falls
    through to a bare system command that is not installed, and a healthy project
    dies ``execution_failed`` inside the daemon.

    Both token forms (``--project-dir X`` and ``--project-dir=X``) are rewritten
    and no other token is touched. An argv with no ``--project-dir`` is returned
    unchanged: a build that names its plan gets the tree through
    :func:`_carry_resolved_tree` when its child cannot resolve the plan itself, and
    a plan-less child's default ``.`` is the submitted tree itself.

    Args:
        argv: The routing process's own argv tail (``sys.argv[1:]``).
        project_dir: The ABSOLUTE project directory the daemon will run in.

    Returns:
        The argv with every ``--project-dir`` value replaced.
    """
    normalised: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == _PROJECT_DIR_FLAG:
            normalised.append(token)
            if index + 1 < len(argv):
                normalised.append(project_dir)
                index += 2
                continue
            index += 1
            continue
        if token.startswith(f'{_PROJECT_DIR_FLAG}='):
            normalised.append(f'{_PROJECT_DIR_FLAG}={project_dir}')
        else:
            normalised.append(token)
        index += 1
    return normalised


def _route_to_daemon(
    config: ExecuteConfig,
    project_dir: str,
    plan_id: str | None,
    explicit_timeout: int | None = None,
    *,
    command_key: str | None = None,
) -> tuple[DirectCommandResult | None, str]:
    """Route a build to marshalld when registered AND ready; else signal fallback.

    Returns ``(result, '')`` when the daemon ran the build to a terminal status
    (the caller renders that result and takes NO fallback slot), and when the daemon may
    have the job although its answer never came (an ``indeterminate`` result). Returns
    ``(None, reason)`` when routing did not happen and the caller must build
    in-process, where ``reason`` names why: ``in_daemon_job`` (re-entrancy guard),
    ``no_notation`` (unroutable tool), or a preflight / submit / wait degradation
    reason (``disabled``, ``socket_absent``, ``not_registered``, …) that the
    caller records so the fallback is never silent.

    ``explicit_timeout`` is the caller's ``--timeout`` (``None`` when unsupplied).
    The job spec states the limit the build itself will run under: that flag, or
    the limit resolved here for ``command_key`` when the caller gave none. It
    travels on BOTH legs by construction: the daemon child re-runs this same argv
    (so the in-process resolution inside the child sees the flag, or resolves the
    same limit), and the spec field raises the daemon's OWN supervisory bound so
    that outer bound cannot fire before the child's.

    ``command_key`` is the routing client's own run-configuration key for this
    build. The daemon has no notion of it, so it is threaded here and attached to
    a ``timeout`` or ``killed`` result on the way back, where it names the entry
    a learned bound is stored under.
    """
    # Re-entrancy guard: a build already running INSIDE a marshalld job child
    # never routes back to the daemon (that would recurse without bound).
    if os.environ.get(MARSHALLD_JOB_ENV):
        return None, 'in_daemon_job'

    notation = _resolve_notation(config)
    if not notation:
        return None, 'no_notation'

    client = _load_build_server()
    exec_root = str(Path(project_dir).resolve())
    preflight = client.run_preflight(Namespace(project_path=exec_root))
    if preflight.get('preflight') != 'ready':
        # disabled (unregistered — no daemon probe) or down + reason → fallback.
        return None, str(preflight.get('reason') or preflight.get('preflight') or 'unavailable')

    # Reconstruct the executor-form command the daemon re-runs from THIS build
    # process's own argv tail — argv[0] is the build script path, argv[1:] is the
    # `run --command-args "<args>" [flags…]` the executor invoked us with.
    #
    # The tail's `--project-dir` value is REPLACED with the absolute tree: the
    # daemon sets the child's working directory to that tree, so a relative value
    # would be resolved again against it and name a directory that does not exist.
    #
    # A tail carrying `--plan-id` additionally gets `--resolved-project-dir`, the
    # tree resolved HERE — but only when the child's own tree cannot resolve that
    # plan itself, which is the finalize move-back case: that tree no longer holds
    # the plan directory (it moved back to main), so the child's own `--plan-id`
    # resolution — the strict `get-worktree-path` gate — would refuse a resolution
    # this process already completed. `--plan-id` stays in the argv rather than
    # being replaced: the child's `kind=build` ledger row and its build-slot
    # accounting both key off it, and `--plan-id` / `--project-dir` remain mutually
    # exclusive.
    child_argv = _carry_resolved_tree(_absolutise_project_dir(sys.argv[1:], exec_root), exec_root)
    command = [
        'python3',
        str(Path(exec_root) / '.plan' / 'execute-script.py'),
        notation,
        *child_argv,
    ]
    command_str = ' '.join(command)

    # Routing and ledger values DO carry the sentinel: a plan-less build is
    # submitted as ``NO_PLAN``, never as the empty string, so the daemon's
    # kind=job row matches the kind=build row's never-null contract.
    routing_plan_id = plan_id or NO_PLAN_SENTINEL
    # The limit the build itself will run under is stated on every submit, so the
    # server's limit lies above it also when the caller gave none.
    stated_timeout = explicit_timeout
    if stated_timeout is None and command_key:
        stated_timeout = _recorded_timeout(config, command_key, project_dir, None)
    submit = client.run_submit(
        Namespace(
            command=json.dumps(command),
            exec_path=exec_root,
            project_path=exec_root,
            plan_id=routing_plan_id,
            timeout=stated_timeout,
        )
    )
    if submit.get('error') == ERROR_SUBMIT_NOT_CONFIRMED:
        # A server may have the job and build it at any moment, so this process does not:
        # the outcome is unknown, which is neither a red build nor a reason to fall back.
        return indeterminate_result(  # type: ignore[return-value]
            f'{ERROR_SUBMIT_NOT_CONFIRMED}: {submit.get("message", "")}',
            duration_seconds=0,
            log_file='',
            command=command_str,
        ), ''
    if submit.get('status') != 'success':
        # refused (verifier) or degraded (unreachable) → in-process fallback.
        return None, str(submit.get('reason') or submit.get('status') or 'submit_failed')

    job_id = str(submit.get('job_id', ''))
    # Bounded long-poll: one wrapper call stays within _DAEMON_WAIT_BOUND_SECONDS
    # below the per-call ceiling. Each wait is server-side bounded; a live
    # `running` return re-issues wait only while time remains, then returns the
    # running hand-back with the job id for the orchestrator to re-attach to.
    # NEVER sleep or background the wait (run_in_background is only for the
    # non-daemon fallback): a reaped wait costs one re-poll, not the build.
    started = time.monotonic()
    waited = submit
    while True:
        remaining = _DAEMON_WAIT_BOUND_SECONDS - (time.monotonic() - started)
        if remaining <= 0:
            return _running_hand_back(job_id, command_str, started, waited), ''
        bound = int(remaining) if remaining < _DAEMON_WAIT_BOUND_SECONDS else _DAEMON_WAIT_BOUND_SECONDS
        waited = client.run_wait(Namespace(job_id=job_id, plan_id=routing_plan_id, bound=bound))
        if waited.get('status') == 'degraded':
            return None, str(waited.get('reason') or 'wait_degraded')
        # ``queued`` is NON-TERMINAL, exactly like ``running``: the job is
        # admitted-but-not-started, so the loop keeps waiting within its bound
        # instead of falling through to the unrecognised-terminal-status leg (an
        # ``indeterminate`` verdict for a build that has not begun).
        if str(waited.get('job_status', '')) in WIRE_LIVE_STATUSES:
            if (time.monotonic() - started) >= _DAEMON_WAIT_BOUND_SECONDS:
                return _running_hand_back(job_id, command_str, started, waited), ''
            continue
        return _daemon_result_to_direct(waited, command_str, command_key), ''


def _emit_error_envelope(output_format: str, output: dict) -> int:
    """Serialize and print a pre-built error envelope; always returns exit 1.

    Shared print/serialize tail for the build-execute error emitters below —
    the generic TOON/JSON serializer, not the build-result formatter (which
    filters to known build fields and would drop emitter-specific keys like
    ``max_retries`` or ``tool``; the launch-fault trio
    ``reason`` / ``wrapper`` / ``project_dir`` IS on the formatter's whitelist,
    because a build result carries it).
    """
    if output_format == 'json':
        print(json.dumps(output, indent=2))
    else:
        print(serialize_toon(output))
    return 1


def _emit_queue_timeout(tool_name: str, command_args: str, output_format: str, exc: BuildQueueTimeout) -> int:
    """Render a structured 'try again later' error when no slot was admitted.

    The build never ran — the queue stayed saturated past ``max_retries`` — so
    this returns an exit code of 1 (the build did not complete) and prints an
    error envelope the orchestrator can branch on without a log file.
    """
    output = {
        'status': 'error',
        'error': ERROR_QUEUE_SATURATED,
        'message': str(exc),
        'tool': tool_name,
        'command': command_args,
        'max_retries': exc.max_retries,
        'plan_id': exc.plan_id,
    }
    return _emit_error_envelope(output_format, output)


def _emit_directory_busy(tool_name: str, command_args: str, output_format: str, exc: DirectoryBusy) -> int:
    """Render the error of a build whose wait bound ended, naming the build in the way.

    The build did not run. Either another build of the same directory held it
    (``directory_busy``), or the run-alone rule of a ``--no-parallel`` build held it
    back (:data:`_build_result.ERROR_RUN_ALONE_WAIT_EXPIRED`). The facts of the other
    build (plan id, job, command, pid, seconds) are what make the refusal actionable —
    without them the operator sees only "busy" and has no way to find it.
    """
    output = {
        'status': 'error',
        'error': ERROR_DIRECTORY_BUSY if exc.reason == WAITS_FOR_DIRECTORY else ERROR_RUN_ALONE_WAIT_EXPIRED,
        'reason': exc.reason,
        'message': str(exc),
        'tool': tool_name,
        'command': command_args,
        'project_dir': exc.directory,
        'holder_plan_id': exc.holder_plan_id,
        'holder_job_id': exc.holder_job_id,
        'holder_command': exc.holder_command,
        'holder_pid': exc.holder_pid,
        'holder_held_seconds': exc.holder_seconds,
    }
    return _emit_error_envelope(output_format, output)


def _emit_directory_lock_unavailable(
    tool_name: str, command_args: str, output_format: str, exc: DirectoryLockUnavailable
) -> int:
    """Render a structured fault when the per-directory lock cannot be consulted.

    The build did not run and did not wait: the lock was asked and could not
    answer. That is a limiter failure, not a build verdict, so it is reported
    under its own name with the directory the acquire named — the operator's next
    step is the build queue, not a test result.
    """
    output = {
        'status': 'error',
        'error': ERROR_DIRECTORY_LOCK_UNAVAILABLE,
        'message': str(exc),
        'tool': tool_name,
        'command': command_args,
        'project_dir': exc.directory,
    }
    return _emit_error_envelope(output_format, output)


def _emit_build_queue_unavailable(
    tool_name: str, command_args: str, output_format: str, exc: BuildQueueUnavailable
) -> int:
    """Render a structured fault when the build queue cannot be consulted.

    The counterpart of :func:`_emit_queue_timeout` for an unreachable queue: no
    slot decision exists at all, so the build never started. Names the plan the
    acquire was for, so a caller can tell which attribution failed.
    """
    output = {
        'status': 'error',
        'error': ERROR_BUILD_QUEUE_UNAVAILABLE,
        'message': str(exc),
        'tool': tool_name,
        'command': command_args,
        'plan_id': exc.plan_id,
    }
    return _emit_error_envelope(output_format, output)


def _emit_invalid_env(tool_name: str, command_args: str, output_format: str, message: str, plan_id: str | None) -> int:
    """Refuse a call whose ``--env`` value cannot be read, before any build starts."""
    output = {
        'status': 'error',
        'error': ERROR_INVALID_ENV,
        'message': message,
        'tool': tool_name,
        'command': command_args,
        'plan_id': plan_id or NO_PLAN_SENTINEL,
    }
    return _emit_error_envelope(output_format, output)


def _emit_daemon_required(
    tool_name: str,
    command_args: str,
    output_format: str,
    reason: str,
    notation: str,
    plan_id: str | None,
) -> int:
    """Render a loud error envelope when ``execution_mode=daemon`` cannot route.

    In ``daemon`` mode the caller demands that the marshalld daemon run the
    build; a genuine unavailability (daemon down, unregistered, an unroutable
    tool, or a build carrying an env / working-dir override the daemon's clean
    baseline cannot honour) is a HARD failure, never a silent in-process
    fallback. The build was not run, so this returns exit 1 and prints an error
    envelope the orchestrator can branch on. Records the requested-vs-resolved
    audit line (resolved=fail-loud) before emitting.
    """
    _record_resolution('daemon', 'fail-loud', reason, notation, plan_id)
    output = {
        'status': 'error',
        'error': ERROR_DAEMON_REQUIRED,
        'message': (
            f'execution_mode=daemon requires the marshalld daemon to run this build, '
            f'but routing was unavailable (reason={reason}). The build was not run in-process.'
        ),
        'tool': tool_name,
        'command': command_args,
        'reason': reason,
        # The envelope reports the sentinel, not the empty string — the error
        # payload is a ledger/audit value on the same never-null contract.
        'plan_id': plan_id or NO_PLAN_SENTINEL,
    }
    return _emit_error_envelope(output_format, output)


def default_command_key_fn(command_args: str) -> str:
    """Scope-aware command key: full args normalized to underscores.

    Prevents run-config key collisions between full-scope and
    module-scoped invocations (e.g., 'module-tests' vs
    'module-tests plan-marshall'), so adaptive timeouts learn
    per-scope values.

    Works for Maven goals, npm scripts, and pyprojectx commands.
    Gradle should override to strip leading colons.
    """
    if command_args is not None:
        tokens = command_args.strip().split()
        if tokens:
            return '_'.join(tokens).replace('-', '_')
    return 'default'


def default_build_command_fn(wrapper: str, args: str, log_file: str) -> tuple[list[str], str]:
    """Default build command: [wrapper] + args.split().

    Suitable for tools that use STDOUT_REDIRECT capture (e.g., pyprojectx).
    Tools with special flags (Maven -l, Gradle --console=plain) should override.
    """
    cmd_parts = [wrapper] + args.split()
    command_str = ' '.join(cmd_parts)
    return cmd_parts, command_str


@dataclass(frozen=True)
class ExecuteConfig:
    """Configuration for a build system's execution layer."""

    tool_name: str
    """Build system name (e.g., 'maven', 'gradle'). Used for logging and command keys."""

    unix_wrapper: str
    """Unix wrapper filename (e.g., 'mvnw', 'gradlew'). Empty string if no wrapper (e.g., npm)."""

    windows_wrapper: str
    """Windows wrapper filename (e.g., 'mvnw.cmd', 'gradlew.bat'). Empty string if no wrapper."""

    system_fallback: str
    """System command when no wrapper exists (e.g., 'mvn', 'gradle', 'npm')."""

    capture_strategy: CaptureStrategy
    """How output is captured to log file."""

    build_command_fn: BuildCommandFn
    """Constructs the tool-specific command line: (wrapper, args, log_file) -> (cmd_parts, command_str)."""

    scope_fn: ScopeFn
    """Extracts scope from command args for log file scoping: (args) -> scope string."""

    command_key_fn: Callable[[str], str]
    """Extracts command key suffix from command args: (args) -> key string.
    E.g., for Maven: 'clean verify -pl core' -> 'clean' -> key='maven:clean'."""

    default_timeout: int = 300
    """Default timeout in seconds if no learned value exists."""

    min_timeout: int = MIN_TIMEOUT
    """Floor (seconds) applied to the learned/default timeout for this tool.

    Defaults to the tool-agnostic :data:`MIN_TIMEOUT`. A tool that runs its own
    inner timeout backstop MUST set a floor strictly greater than that backstop,
    so the outer timeout can never fire first and reduce a diagnosable inner
    timeout report to an opaque outer kill. Every floor is ALSO bounded above:
    ``floor + OUTER_TIMEOUT_BUFFER`` must stay at or below
    ``HARNESS_BASH_CEILING_SECONDS``, because the same arithmetic produces the
    ``bash_timeout_seconds`` stamp an agent is instructed to pass on its Bash
    call — a floor above that bound yields an un-passable instruction."""

    notation: str = ''
    """Executor notation the marshalld daemon re-runs for this build (D5 routing).

    When empty it is resolved by ``tool_name`` (:data:`_TOOL_NOTATIONS`); an
    unresolvable tool never routes and always builds in-process. Set explicitly
    to override the tool-name lookup (e.g. in tests, or for a custom build tool
    the daemon should serve)."""

    extra_result_fields: dict = field(default_factory=dict)
    """Static extra fields added to all results. For per-invocation dynamic fields, use extra_result_fn."""

    wrapper_resolve_fn: Callable[[str], str] | None = None
    """Custom wrapper resolution: (project_dir) -> wrapper path.
    If set, overrides the default detect_wrapper logic. Useful for tools
    like npm that don't have wrappers, or Python where FileNotFoundError
    needs early detection."""

    parser_needs_command: bool = False
    """If True, passes the command string as second arg to parser_fn."""

    supports_working_dir: bool = False
    """If True, execute_direct() accepts working_dir kwarg and cmd_run() reads args.working_dir."""

    env_not_applied_names: tuple[str, ...] = ()
    """Exact caller variable names that steer this build tool.

    When a build is given to the build server, those variables are not passed to
    the child. The routed result names the ones the caller set to a non-empty
    value in ``env_not_applied``. npm and Python steer no build by a variable.
    """

    env_not_applied_prefixes: tuple[str, ...] = ()
    """Name prefixes of caller variables that steer this build tool (``QUARKUS_``)."""

    extra_result_fn: Callable[[str, str], dict] | None = None
    """Dynamic extra result fields: (args, wrapper) -> dict of additional fields.
    Called per invocation, unlike extra_result_fields which is static.
    E.g., npm uses this to add command_type based on args."""


def compute_command_key(config: ExecuteConfig, command_args: str) -> str:
    """Compute the canonical run-config key for a build invocation.

    Returns ``f'{config.tool_name}:{config.command_key_fn(command_args)}'`` —
    the exact same key that ``cmd_run`` constructs at execute time (see
    ``create_execute_handlers.cmd_run`` below). Exposed as a pure helper so
    callers outside the execute path (e.g., the ``run-config-key`` CLI
    subcommand on each build skill, ``architecture resolve``'s adaptive
    timeout lookup) can derive the canonical key without re-implementing
    the construction and risking drift between learning and lookup.
    """
    key_suffix = config.command_key_fn(command_args)
    return f'{config.tool_name}:{key_suffix}'


def _recorded_timeout(
    config: ExecuteConfig, command_key: str, project_dir: str, explicit_timeout: int | None
) -> int | None:
    """Return the bound an in-process build will run under, for its lock record.

    The record only informs the view of the queue, so a bound that cannot be resolved
    is left out and the build itself reports the fault.
    """
    try:
        return resolve_build_timeout(
            command_key, config.default_timeout, project_dir, explicit_timeout, config.min_timeout
        )[0]
    except Exception:  # the view is a convenience, never a reason to stop a build
        return None


def create_execute_handlers(
    config: ExecuteConfig,
    parse_log_fn: Callable,
    wrap_execute_fn: Callable[[Callable[..., DirectCommandResult]], Callable[..., DirectCommandResult]] | None = None,
) -> tuple[Callable[..., DirectCommandResult], Callable]:
    """Create execute_direct() and cmd_run() functions from config.

    Args:
        config: Build system execution configuration.
        parse_log_fn: Parser function for build output logs.
        wrap_execute_fn: Optional decorator applied to the factory's inner
            ``execute_direct``. When supplied, the wrapped callable becomes BOTH
            the first returned handler and the one the routing ``cmd_run`` calls
            on its in-process leg — so a build system needing extra in-process
            behaviour (e.g. the pyproject one-shot ``.pyprojectx`` self-heal
            retry) keeps the single shared routing ``cmd_run`` instead of
            forking a local one. The wrapper only applies to the in-process leg:
            a routed build runs inside the daemon child, which re-enters this
            factory and applies the wrapper there. A wrapper MUST accept and
            forward the full inner signature — naming ``explicit_timeout``,
            ``plan_id`` AND ``canonical`` explicitly, and forwarding ALL THREE on
            EVERY inner call it makes (a retry leg included). Dropping
            ``explicit_timeout`` loses a caller's ``--timeout`` override; dropping
            ``plan_id`` sends the build's log to the wrong plan's
            ``build-results/``; dropping ``canonical`` silently disables the
            run-path guard that holds a test canonical to "something executed".
            A wrapper that
            forwards on its first call but not on a retry is wrong exactly when
            the build had already gone wrong, which is the hardest case to
            observe.

    Returns:
        Tuple of (execute_direct, cmd_run) functions, where ``execute_direct``
        is the ``wrap_execute_fn``-wrapped callable when one was supplied.
    """

    def _resolve_wrapper(project_dir: str = '.') -> str:
        # npm-style configs keep their custom resolve_fn (no wrapper concept,
        # returns 'npm' unconditionally).
        if config.wrapper_resolve_fn:
            return config.wrapper_resolve_fn(project_dir)
        # Prefer the project wrapper; fall back to the system binary when absent.
        wrapper = _detect_wrapper(
            project_dir,
            config.unix_wrapper,
            config.windows_wrapper,
            config.system_fallback,
        )
        return wrapper or config.system_fallback

    def execute_direct(
        args: str,
        command_key: str,
        default_timeout: int = config.default_timeout,
        project_dir: str = '.',
        env_vars: dict[str, str] | None = None,
        working_dir: str | None = None,
        explicit_timeout: int | None = None,
        *,
        plan_id: str,
        canonical: str | None = None,
    ) -> DirectCommandResult:
        """Execute one build invocation.

        ``canonical`` is the canonical the CALLER dispatched (``--canonical``),
        or ``None`` when none was claimed. It is metadata for the run-path
        guards — the build command never needs it — so it is deliberately NOT
        forwarded to ``execute_direct_base``; it exists on this signature so the
        ``wrap_execute_fn`` layer receives it on the in-process leg.
        """
        wrapper = _resolve_wrapper(project_dir)

        # Compute dynamic extra fields
        extras = dict(config.extra_result_fields) if config.extra_result_fields else {}
        if config.extra_result_fn:
            extras.update(config.extra_result_fn(args, wrapper))

        return execute_direct_base(
            args=args,
            command_key=command_key,
            default_timeout=default_timeout,
            project_dir=project_dir,
            tool_name=config.tool_name,
            build_command_fn=config.build_command_fn,
            wrapper=wrapper,
            plan_id=plan_id,
            capture_strategy=config.capture_strategy,
            scope_fn=config.scope_fn,
            env_vars=env_vars,
            working_dir=working_dir,
            extra_result_fields=extras or None,
            min_timeout=config.min_timeout,
            explicit_timeout=explicit_timeout,
        )

    # The callable the in-process leg of cmd_run invokes. Identical to
    # execute_direct unless the build system supplied a wrapper.
    in_process_execute = wrap_execute_fn(execute_direct) if wrap_execute_fn else execute_direct

    def cmd_run(args) -> int:
        project_dir = getattr(args, 'project_dir', '.')
        command_args = args.command_args
        command_key = compute_command_key(config, command_args)
        # The canonical the caller says it dispatched, if any. Read here and
        # forwarded to the in-process leg only: a ROUTED build's child re-runs
        # this same argv (``sys.argv[1:]``), so it parses the flag itself.
        canonical = getattr(args, 'canonical', None)
        # ``--timeout`` carries a ``None`` sentinel default (see
        # ``_build_cli.add_run_subparser``), so an explicitly-supplied bound stays
        # distinguishable from an unsupplied flag here. It is forwarded as a
        # DISTINCT override rather than collapsed into ``default_timeout``:
        # collapsing the two is what let ``timeout_get`` discard an explicit
        # ``--timeout`` whenever a learned value existed.
        explicit_timeout = getattr(args, 'timeout', None)

        plan_id = getattr(args, 'plan_id', None)

        # Every build tool shares --env. The value reader is the one the build-identity
        # reader uses too; an unreadable value refuses the call before routing or
        # execution, in every execution mode, and its message never echoes a value.
        env_vars = None
        raw_env = getattr(args, 'env', None)
        if raw_env is not None:
            raw_values = [raw_env] if isinstance(raw_env, str) else list(raw_env)
            nonblank = [value for value in raw_values if value.strip()]
            if nonblank:
                try:
                    env_vars = parse_env_pairs(nonblank)
                except EnvParseError as exc:
                    return _emit_invalid_env(
                        config.tool_name,
                        command_args,
                        getattr(args, 'format', 'toon'),
                        f'invalid --env: {exc}',
                        plan_id,
                    )
                if not env_vars:
                    # An empty or whitespace-only option holds no pair and counts as
                    # not given — what a caller gets from an unset shell variable.
                    env_vars = None

        # Optional working_dir support
        working_dir = getattr(args, 'working_dir', None) if config.supports_working_dir else None

        execution_mode = getattr(args, 'execution_mode', 'auto')
        notation = _resolve_notation(config)

        # A build carrying a client-forwarded env or a working-dir override can
        # NEVER be routed: the daemon's S2 clean-baseline env cannot honour it.
        daemon_incompatible = env_vars is not None or working_dir is not None

        # The routing seam, gated by the explicit ``execution_mode``:
        #   auto        — route to marshalld when registered AND the daemon
        #                 answers a verified handshake; otherwise fall back
        #                 in-process (recording the degradation reason).
        #   in_process  — never attempt to route; always build in-process (no
        #                 preflight / submit attempt).
        #   daemon      — require the daemon; a genuine unavailability is a hard
        #                 fail-loud (ERROR_DAEMON_REQUIRED, exit 1), never a
        #                 silent in-process fallback. The sole exception is
        #                 ``in_daemon_job`` — this process IS the daemon child
        #                 re-running the build and MUST proceed in-process.
        #
        # A routed build takes NO fallback slot: the machine-global slot for a
        # routed job is held by the daemon's scheduler (D1 admission), never by
        # this process, and a job admitted inside the daemon child acquires one
        # here only when it carries a REAL --plan-id — a plan-less lane build
        # takes the per-directory lock and no slot. Either way a build takes
        # exactly one slot path, never two. ``fallback_reason`` carries the
        # degradation reason (or None) into the single resolved=in_process audit
        # line.
        #
        # ``in_daemon_child`` marks the daemon-child re-entrancy path: this
        # process IS the daemon job re-running the build, and the routing PARENT
        # already recorded ``resolved=routed`` for the same logical client
        # request. Recording again here would put two contradictory
        # ``[BUILD-SERVER] resolved build`` lines in the same plan's work log for
        # ONE request, so the child suppresses its own audit line.
        fallback_reason: str | None = None
        in_daemon_child = False
        if execution_mode == 'daemon' and daemon_incompatible:
            # Requested daemon, but the build carries env / working-dir the
            # daemon cannot honour — fail loud instead of falling back.
            return _emit_daemon_required(
                config.tool_name,
                command_args,
                getattr(args, 'format', 'toon'),
                'env_or_working_dir_set',
                notation,
                plan_id,
            )
        if execution_mode == 'auto' and daemon_incompatible:
            # auto mode carrying env / working-dir the daemon cannot honour:
            # never attempt to route (the routing guard below is False), and
            # record the degradation reason so the in-process fallback is not
            # silent. The literal matches the daemon-required fail-loud path's
            # own reason for the identical condition.
            fallback_reason = 'env_or_working_dir_set'
        if execution_mode != 'in_process' and not daemon_incompatible:
            # ``explicit_timeout`` rides the routed leg exactly as it rides the
            # in-process one below. Omitting it here left the daemon bounding
            # every routed build by its own default, so an explicit --timeout
            # was silently discarded whenever the daemon happened to be up.
            routed, reason = _route_to_daemon(config, project_dir, plan_id, explicit_timeout, command_key=command_key)
            if routed is not None:
                _record_resolution(execution_mode, 'routed', None, notation, plan_id)
                env_not_applied = _env_not_applied_names(config)
                if env_not_applied:
                    routed['env_not_applied'] = env_not_applied
                    routed['env_not_applied_hint'] = ENV_NOT_APPLIED_HINT
                # A running hand-back is NOT a verdict — the build is still
                # working on the daemon — so it takes no ledger row. Only a
                # terminal routed result appends; otherwise the ledger would
                # carry an `unknown`-status row for a build that never finished,
                # and an exit-code-only consumer would read it as gated.
                if str((routed or {}).get('status', '')) != RESULT_STATUS_RUNNING:
                    _append_gate_build_row(
                        notation=notation,
                        plan_id=plan_id,
                        command_args=command_args,
                        command_str=str(routed.get('command', '')),
                        result=routed,
                        route='routed',
                    )
                return cmd_run_common(
                    result=routed,
                    parser_fn=parse_log_fn,
                    tool_name=config.tool_name,
                    output_format=getattr(args, 'format', 'toon'),
                    mode=getattr(args, 'mode', 'actionable'),
                    project_dir=project_dir,
                    parser_needs_command=config.parser_needs_command,
                    plan_id=plan_id,
                    # The routed leg carries the SAME canonical args as the
                    # in-process one. Passing it on only one leg would make a
                    # build's finding-clearing entitlement depend on whether the
                    # daemon happened to be up, which is not a property of what
                    # the build examined.
                    command_args=command_args,
                )
            # Routing did not happen; ``reason`` names why. In daemon mode a
            # genuine unavailability is fatal — the sole in-process exception is
            # ``in_daemon_job`` (this process IS the daemon child).
            if execution_mode == 'daemon' and reason != 'in_daemon_job':
                return _emit_daemon_required(
                    config.tool_name,
                    command_args,
                    getattr(args, 'format', 'toon'),
                    reason,
                    notation,
                    plan_id,
                )
            # auto (or the daemon child): record the degradation reason so the
            # in-process fallback is never silent (a bare re-entrancy /
            # unroutable-tool skip is not a degradation and is not recorded).
            if reason == 'in_daemon_job':
                in_daemon_child = True
            elif reason != 'no_notation':
                fallback_reason = reason

        # Resolved to an in-process build (explicit in_process, auto fallback,
        # or the daemon child). Record the requested-vs-resolved audit line —
        # except on the daemon-child re-entrancy path, whose routing parent
        # already owns the audit record for this logical request.
        if not in_daemon_child:
            _record_resolution(execution_mode, 'in_process', fallback_reason, notation, plan_id)

        # In-process leg — TWO limiters, in one fixed order:
        #
        #   1. the PER-DIRECTORY lock, taken for EVERY in-process build including
        #      the plan-less ones (a `--project-dir` lane build is `NO_PLAN`).
        #      The hazard is the shared `target/`, not the slot budget, so this
        #      lock is not conditional on a real plan id. The daemon child re-runs
        #      this same leg and therefore holds it too. The same acquire makes a
        #      `--no-parallel` build wait for the others and the others for it.
        #   2. the machine-global build-queue slot, taken only when `plan_id`
        #      names a REAL plan (`NO_PLAN` is a passthrough).
        #
        # Directory FIRST, slot SECOND, always: no build PROCESS waits on a
        # directory while holding a slot. The daemon/child pair has one bounded
        # exception (the daemon spends a slot at admission, its child takes the
        # directory a moment later), and it is broken by whichever budget expires
        # first rather than being absent — see `directory_lock` for the exact
        # statement. The slot is released by its context manager's finally; the
        # directory lease the same way.
        no_parallel = getattr(args, 'no_parallel', False) is True
        try:
            lease: DirectoryLease | None = None
            with directory_lock(
                project_dir,
                plan_id=plan_id,
                command=command_args,
                no_parallel=no_parallel,
                job_id=os.environ.get(MARSHALLD_JOB_ENV, ''),
                notation=notation,
                build_timeout_seconds=_recorded_timeout(config, command_key, project_dir, explicit_timeout),
                # What the durations of this build are kept under, read from the
                # arguments the way the build server reads them from a submitted command.
                variant=describe_command(['python3', '', notation or '', *sys.argv[1:]]).variant,
            ) as held_lease:
                lease = held_lease
                with build_queue_slot(plan_id, token=held_lease.ticket):
                    result = in_process_execute(
                        args=command_args,
                        command_key=command_key,
                        default_timeout=config.default_timeout,
                        project_dir=project_dir,
                        env_vars=env_vars,
                        working_dir=working_dir,
                        explicit_timeout=explicit_timeout,
                        # Build results carry the sentinel exactly as the routing
                        # and ledger values do (see _route_to_daemon): a plan-less
                        # build is attributed to NO_PLAN, never to the empty
                        # string, so its log always has an owning directory.
                        plan_id=plan_id or NO_PLAN_SENTINEL,
                        canonical=canonical,
                    )
        except DirectoryBusy as exc:
            return _emit_directory_busy(config.tool_name, command_args, getattr(args, 'format', 'toon'), exc)
        except DirectoryLockUnavailable as exc:
            return _emit_directory_lock_unavailable(
                config.tool_name, command_args, getattr(args, 'format', 'toon'), exc
            )
        except BuildQueueTimeout as exc:
            return _emit_queue_timeout(config.tool_name, command_args, getattr(args, 'format', 'toon'), exc)
        except BuildQueueUnavailable as exc:
            return _emit_build_queue_unavailable(config.tool_name, command_args, getattr(args, 'format', 'toon'), exc)

        # A build that waited for its directory SAYS SO. The lease is a float, so
        # a sub-second acquisition is not a wait: truncating first keeps
        # `queued_seconds: 0` meaning "this build waited no whole second" instead of
        # appearing on every in-process result.
        if isinstance(result, dict) and lease is not None:
            result['no_parallel'] = no_parallel
            waited = int(lease.waited_seconds)
            if waited > 0:
                result.setdefault('queued_seconds', waited)

        # The in-process row is appended AFTER the renderer ran, because the
        # renderer is what measures the executed-test population on this route
        # (it hands the count back on ``result``). ``finally`` keeps the append
        # unconditional: a renderer crash still leaves the route/exit-code row.
        try:
            return cmd_run_common(
                result=result,
                parser_fn=parse_log_fn,
                tool_name=config.tool_name,
                output_format=getattr(args, 'format', 'toon'),
                mode=getattr(args, 'mode', 'actionable'),
                project_dir=project_dir,
                parser_needs_command=config.parser_needs_command,
                plan_id=plan_id,
                command_args=command_args,
            )
        finally:
            _append_gate_build_row(
                notation=notation,
                plan_id=plan_id,
                command_args=command_args,
                command_str=str(result.get('command', '')),
                result=result,
                route='in_process',
            )

    # Preserve useful names for debugging
    in_process_execute.__qualname__ = f'{config.tool_name}_execute_direct'
    cmd_run.__qualname__ = f'{config.tool_name}_cmd_run'

    return in_process_execute, cmd_run
