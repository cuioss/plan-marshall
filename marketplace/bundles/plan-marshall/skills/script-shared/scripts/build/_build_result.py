#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Result construction and log file management utilities.

Shared infrastructure for build command result handling across build systems.
Used by domain extensions (pm-dev-java, pm-dev-frontend) for consistent result formatting.

**Five statuses, and only one of them means the build failed.** ``error`` is a
build that RAN and reported a failure. The other three non-green values are not
that, and are not each other:

* ``timeout`` — a NON-FINISH: the build exceeded a bound this stack set.
* ``killed`` — a NON-FINISH: the build was stopped by a signal, not by that bound.
* ``indeterminate`` — the outcome could not be established at all.

Each has its own constructor here, and none is ever folded into ``error``. An
externally-killed build is not evidence that the build is broken, and presenting
it as one manufactures a failure the build never reported.

Usage:
    from build_result import (
        create_log_file, success_result, error_result, timeout_result,
        killed_result, indeterminate_result,
        DirectCommandResult,
        STATUS_SUCCESS, STATUS_ERROR, STATUS_TIMEOUT, STATUS_KILLED,
        STATUS_INDETERMINATE
    )

    # Create log file for build output, under the resolving plan's directory
    log_file = create_log_file("maven", "core-api", plan_id="my-plan")

    # Build success result
    result = success_result(
        duration_seconds=45,
        log_file=log_file,
        command="./mvnw clean verify"
    )

    # Type hint for {build_system}_execute.py implementations
    def execute_direct(...) -> DirectCommandResult:
        ...
"""

from datetime import UTC, datetime
from typing import Literal, TypedDict

from file_ops import get_build_results_dir

# =============================================================================
# Type Definitions
# =============================================================================


class DirectCommandResult(TypedDict, total=False):
    """Standard return structure for {build_system}_execute.py implementations.

    This TypedDict defines the contract for the low-level command execution
    layer used by build system extensions (maven_execute.py, gradle_execute.py,
    npm_execute.py).

    Note: total=False because optional fields vary by build system. Required
    fields are enforced at runtime via validate_result() and REQUIRED_FIELDS,
    not via the type system. This avoids needing Python 3.11+ NotRequired.

    Required fields (always present):
        status: Execution outcome — one of ``success`` / ``error`` / ``timeout``
            / ``killed`` / ``indeterminate``. Only ``error`` means the build ran
            and failed. ``timeout`` and ``killed`` are NON-FINISHES (see
            :func:`timeout_result`, :func:`killed_result`) and
            ``indeterminate`` means the outcome could not be established at all
            (:func:`indeterminate_result`); none of the three may be folded into
            ``error`` or into each other.
        exit_code: Process exit code (-1 for timeout / execution failure /
            indeterminate; the negative ``-N`` signal code for ``killed``).
        duration_seconds: Actual execution time.
        log_file: Path to captured output (per R1 requirement).
        command: Full command that was executed.

    Optional fields (build-system specific):
        timeout_used_seconds: The bound that was APPLIED to the run — never the
            elapsed time. A producer that does not know the bound omits the
            field rather than substituting ``duration_seconds``.
        timeout_source: Which path produced ``timeout_used_seconds``. One of
            ``explicit`` (a caller-supplied bound), ``learned`` (the persisted
            value with its safety margin), ``default`` (the tool default, nothing
            persisted), ``floor`` (a minimum raised the value) or
            ``daemon_default`` (the build daemon's own default). Carried on
            ``timeout`` and ``killed`` results; omitted together with the bound
            when the bound is unknown.
        command_key: The key the learned bound is stored under, so a timeout can
            be traced to the ``run-configuration.json`` entry that produced it.
            Carried on ``timeout`` and ``killed`` results.
        wrapper: Maven/Gradle/Python wrapper path used.
        command_type: npm command type ("npm" or "npx").
        error: Error type identifier (on error / timeout / killed /
            indeterminate).
        message: Operator-facing detail. Carries the no-blind-retry sentence on
            ``killed``, and on ``indeterminate`` it is the ONLY actionable
            content the result has — it says why nothing could be concluded.
        reason: The reason a LAUNCH FAULT rendered (``wrapper not found: …``, or why
            no log file could be created), with ``wrapper`` and ``project_dir``
            beside it where the producer knows them. A wrapper-not-found fault
            carries all three, because the class alone cannot say whether a wrapper
            was missing, which one was looked for, or where. A log-file fault
            carries the reason only.
        routed_tests_run: Present ONLY on a daemon-routed green result, carrying
            the executed-test count the INNER build wrapper measured and
            published. It is an INPUT to the renderer, not part of the emitted
            payload: the renderer reads it in preference to its own re-parse,
            because the log a routed run hands back is the daemon job log (the
            wrapper's emitted TOON) rather than the raw test-runner output, so
            re-parsing yields no summary and the count would collapse to a false
            zero. Its ABSENCE means the count is unknown — never that it is zero.
        routed_errors: Present ONLY on a daemon-routed FAILING result, carrying
            the structured ``errors[]`` rows the INNER build wrapper parsed and
            published. Like ``routed_tests_run`` it is an INPUT to the renderer,
            not part of the emitted payload, and for the same reason: the
            renderer's re-parse of the daemon job log finds no per-test rows in
            what is a TOON document, so without this key it synthesises one
            opaque ``build_failure`` row and every per-test finding is lost. Its
            ABSENCE means the routed log carried no parseable table, and the
            renderer keeps its own parse.

    Example (success):
        {
            "status": "success",
            "exit_code": 0,
            "duration_seconds": 45,
            "log_file": ".plan/local/plans/my-plan/build-results/default/maven-2026-01-06.log",
            "command": "./mvnw clean verify",
            "wrapper": "./mvnw"
        }

    Example (error):
        {
            "status": "error",
            "exit_code": 1,
            "duration_seconds": 23,
            "log_file": ".plan/local/plans/my-plan/build-results/default/npm-2026-01-06.log",
            "command": "npm run test",
            "command_type": "npm",
            "error": "Build failed with exit code 1"
        }
    """

    # Required fields
    status: Literal['success', 'error', 'timeout', 'killed', 'indeterminate', 'running']
    exit_code: int
    duration_seconds: int
    log_file: str
    command: str
    # Optional fields
    timeout_used_seconds: int  # The APPLIED bound — never the elapsed time
    timeout_source: str  # Origin of that bound: explicit/learned/default/floor/daemon_default
    command_key: str  # Key the learned bound is stored under in run-configuration.json
    wrapper: str  # Maven/Gradle/Python: wrapper path used
    command_type: str  # npm: "npm" or "npx"
    error: str  # Error type id (on error/timeout/killed/indeterminate only)
    message: str  # Operator-facing detail (on killed and indeterminate)
    reason: str  # Launch fault: the reason the producer rendered (wrapper not found: …)
    project_dir: str  # Launch fault: the directory the wrapper was looked for in
    routed_tests_run: int  # Daemon-routed green build: the INNER wrapper's count
    routed_errors: list  # Daemon-routed failing build: the INNER wrapper's errors[]
    job_id: str  # Daemon-routed running hand-back: the daemon job to re-attach to
    job_status: str  # Daemon-routed running hand-back: the daemon's own live status ('running' or 'queued')
    queued_seconds: int  # How long the build waited for its directory/slot (routed or in-process)
    no_parallel: bool | str  # Whether the build ran alone; 'unknown' from a daemon that does not report it
    env_not_applied: list[str]  # Caller variables the server did not apply to a routed build (names only)
    env_not_applied_hint: str  # Operator-facing text naming --env beside env_not_applied
    # Written BACK by the renderer (cmd_run_common) once it has measured the
    # executed-test count, so the routing seam's ledger row can name the
    # population on the in-process route too. Absent means unmeasured, never zero.
    measured_tests_run: int


# =============================================================================
# Constants
# =============================================================================


TIMESTAMP_FORMAT = '%Y-%m-%d-%H%M%S'
"""Timestamp format for log file names."""

# Status values
STATUS_SUCCESS = 'success'
"""Build completed with exit code 0."""

STATUS_ERROR = 'error'
"""Build failed or execution error occurred."""

STATUS_TIMEOUT = 'timeout'
"""Build exceeded timeout limit."""

STATUS_KILLED = 'killed'
"""Build was stopped by a signal, not by its own outer budget.

Distinct from :data:`STATUS_ERROR` (the build ran to completion and reported a
failure) and from :data:`STATUS_TIMEOUT` (the build exceeded the outer budget
this stack applied, so the kill signal WAS ours). A ``killed`` build reported
nothing at all — its log is a truncation, not a verdict — so no consumer may
read it as a red build, and none may read it as a timeout either.
"""

STATUS_INDETERMINATE = 'indeterminate'
"""The outcome could not be determined — it is NOT any of the four above.
This is the value for a case no branch resolves: a producer reported something
this layer cannot interpret (e.g. a daemon speaking a terminal status a
version-skewed client does not know — the condition ``manage-build-server
status`` flags as ``binary_diverges``). Folding it into ``error`` would claim a
failure nobody observed; folding it into ``success`` would be a green nothing
substantiates. It is neither, and it must stay neither.

**Deliberately NOT wrapper-claimable at the ledger boundary.**
``_ledger_core.WRAPPER_CLAIMABLE_BUILD_STATUSES`` excludes it, so
``_derive_build_status`` falls through to its own derived-only ``unknown`` — the
ledger's name for the same condition. That is the intended route, not an
oversight: a wrapper may report that it could not determine the outcome, but the
boundary derives the verdict of record itself rather than accepting the claim.
Do NOT "fix" this by adding ``indeterminate`` to the claimable set.
"""

STATUS_RUNNING = 'running'
"""A daemon-routed build that outlived the wrapper's bounded wait.

Not a verdict — the build is still working on the daemon. The result carries
the daemon ``job_id`` so the orchestrator re-attaches with a bounded ``wait``;
it is never backgrounded and never folded into ``error``.
"""

# Error type identifiers
ERROR_BUILD_FAILED = 'build_failed'
"""Build process returned non-zero exit code."""

ERROR_TIMEOUT = 'timeout'
"""Build exceeded timeout limit."""

ERROR_KILLED = 'killed'
"""Build was stopped by a signal, not by its own outer budget."""

ERROR_INDETERMINATE = 'indeterminate'
"""The outcome could not be determined at all — see :data:`STATUS_INDETERMINATE`."""

KILLED_MESSAGE = 'externally killed — not flaky, do not blind-retry'
"""Operator-facing detail carried by every ``killed`` result built HERE.

⚠ The sentence is **duplicated, not shared**. Three other copies exist —
``manage-change-ledger.py`` (``_NO_BLIND_RETRY_MESSAGE``),
``build-server-client/scripts/build_server.py`` (``_KILLED_MESSAGE``), and a
fourth, differently-punctuated variant in the ``build_killed`` remedy text of
``manage-tasks``' freshness gate. They agree today only because each was written
to match; nothing enforces it, and a reader who assumes one definition will
change one copy and leave the others.

Consolidating them is a cross-skill refactor with its own import-graph
consequences, so it is recorded here rather than done silently. What must NOT
happen is this docstring claiming a single source of truth that does not exist:
the whole point of the surrounding work is that a claim is checked against the
thing it describes.
"""

ERROR_EXECUTION_FAILED = 'execution_failed'
"""Failed to execute build command (e.g., subprocess error)."""

ERROR_WRAPPER_NOT_FOUND = 'wrapper_not_found'
"""Build wrapper (mvnw, gradlew) not found."""

ERROR_LOG_FILE_FAILED = 'log_file_failed'
"""Failed to create log file for build output."""

ERROR_WORKTREE_RESOLUTION_FAILED = 'worktree_resolution_failed'
"""The build process could not resolve the plan's working tree before running.

Emitted by ``resolve_project_dir.emit_worktree_error`` and printed by ``build_main``
with exit 2. No build tool ran, so this is a ROUTING fault rather than a build
result — a routed dispatch must hand it to its caller under this name.
"""

ERROR_MUTUALLY_EXCLUSIVE_ARGS = 'mutually_exclusive_args'
"""The dispatch named both ``--plan-id`` and ``--project-dir``.

Emitted by ``resolve_project_dir.emit_mutually_exclusive_error`` with exit 2. Like
``worktree_resolution_failed`` it precedes any build tool.
"""

ERROR_INVALID_INVOCATION = 'invalid_invocation'
"""The executor refused the dispatch before spawning the script (exit 2).

Its ``reason`` carries the rejection class (``unknown_flag``,
``missing_required_flag``, an unregistered verb). A routed child reports that
refusal as itself instead of as a red build.

A surface that predates a flag the build CLI declares refuses that flag as
``unknown_flag`` even though the script file it describes is unchanged — the flag
lives in a module every build script imports. That refusal is structured (this
identifier), so it reaches the caller under its own name; the build does not run,
and regenerating that project's executor is what makes the flag dispatchable. A
surface old enough that validation is skipped entirely rejects the flag in the
script's own argparse instead, with no TOON body on stdout — an unclassified
residual that is not this identifier.
"""

LAUNCH_FAULT_ERRORS = frozenset({ERROR_EXECUTION_FAILED, ERROR_LOG_FILE_FAILED})
"""The error classes that mean the build never launched, so no verdict exists.

A consumer must report one of these as itself, with whatever reason the producer
rendered, rather than collapsing it into a build failure: the command never ran,
so there is no test result, no applied bound and no per-test row to read. The
reason is what separates a missing wrapper from a daemon fault.

``ERROR_WRAPPER_NOT_FOUND`` is deliberately NOT a member: no producer emits it
(the wrapper-not-found path reports ``execution_failed`` with the reason, the
wrapper and the directory), so including it would only invite a second,
divergent spelling of the same fault.
"""

ERROR_CARRIED_TREE_OUTSIDE_JOB = 'carried_tree_outside_daemon_job'
"""A routed tree carry arrived outside a marshalld job child (exit 2).

Emitted by ``resolve_project_dir.emit_carried_tree_outside_job_error`` from
``build_main``, before any resolution or build tool. It belongs to the same class as
the other pre-tool refusals: the dispatch was stopped, no build verdict exists.
"""

ERROR_QUEUE_SATURATED = 'queue_saturated'
"""No machine-global build slot was admitted, so the build never ran.

Emitted by ``_build_execute_factory._emit_queue_timeout``. A daemon child reaches it
too: the child runs its build in-process (the re-entrancy guard keeps it off the
daemon), acquires a slot like any other in-process build, and reports exhaustion
through this emitter. No tool ran, so it is a pre-tool fault and not a red build.
"""

ERROR_BUILD_QUEUE_UNAVAILABLE = 'build_queue_unavailable'
"""The machine-global build queue could not be consulted, so no slot was taken.

Emitted by ``_build_execute_factory._emit_build_queue_unavailable`` when the queue
itself answers ``status: error`` instead of an admission. The acquire is not
best-effort — a queue that cannot be read is a hard failure — but it is also not a
build: no tool ran, so the caller receives this name with the reason the acquire
reported, and never a ``build_failed`` beside a synthetic error row.
"""

ERROR_DIRECTORY_LOCK_UNAVAILABLE = 'directory_lock_unavailable'
"""The per-directory build lock could not be consulted, so the build did not start.

Emitted by ``_build_execute_factory._emit_directory_lock_unavailable``. Every
in-process build takes this lock — plan-less ones included — so a lock backend that
will not answer makes the build unrunnable before any tool is chosen. Same class as
:data:`ERROR_BUILD_QUEUE_UNAVAILABLE`: a limiter that refused to answer, not a
build that ran and failed.
"""

ERROR_RUN_ALONE_WAIT_EXPIRED = 'run_alone_wait_expired'
"""The run-alone rule held the build back until its wait bound ended, so it did not run.

Emitted by ``_build_execute_factory._emit_directory_busy`` for a build called with
``--no-parallel`` that other builds kept waiting, and for a build that waited for such
a one. It has its own name because no directory is busy: the message, the ``reason``
(``run_alone`` or ``no_parallel``) and the ``holder_*`` fields name the build it waited
for, which may work in another repository.
"""

PRE_TOOL_FAULT_ERRORS = frozenset(
    {
        ERROR_RUN_ALONE_WAIT_EXPIRED,
        ERROR_WORKTREE_RESOLUTION_FAILED,
        ERROR_MUTUALLY_EXCLUSIVE_ARGS,
        ERROR_INVALID_INVOCATION,
        ERROR_CARRIED_TREE_OUTSIDE_JOB,
        ERROR_QUEUE_SATURATED,
        ERROR_BUILD_QUEUE_UNAVAILABLE,
        ERROR_DIRECTORY_LOCK_UNAVAILABLE,
    }
)
"""The error classes a build process emits from its OWN pre-tool emitters.

Distinct from :data:`LAUNCH_FAULT_ERRORS`, which is the tool-LAUNCH layer (the
wrapper could not start the command): these are the ROUTING and DISPATCH layer,
where the process refused before any build tool was chosen. A routed dispatch that
carries one of these to its caller as a generic ``build_failed`` reports a routing
fault as a red build — the exact misattribution that hid a moved-back plan behind
a synthetic "no structured errors were parsed" row.

A member is reported as ITSELF, with its own reason and exit code, and never
through the build-failure path: ``build_failed`` keeps that path, because it means
the tool DID run and failed.
"""


# =============================================================================
# Required Result Fields
# =============================================================================

REQUIRED_FIELDS = {'status', 'exit_code', 'duration_seconds', 'log_file', 'command'}
"""Fields that must be present in every result dict."""


# =============================================================================
# Log File Management
# =============================================================================


def create_log_file(build_system: str, scope: str = 'default', *, plan_id: str) -> str | None:
    """Create a timestamped log file for build output.

    Creates the directory structure if needed and returns the absolute path
    to a new log file. The log lands in the build-results directory of the
    plan that caused the build, resolved by the single owner of that path,
    :func:`file_ops.get_build_results_dir`.

    Args:
        build_system: Build system name (maven, gradle, npm).
        scope: Module scope or "default" for root builds.
        plan_id: Plan identifier the build is attributed to, or the
            ``NO_PLAN`` sentinel for a genuinely plan-less build. Required
            keyword — a build result with no owning plan is not a valid
            state, so no call site may omit the attribution.

    Returns:
        Absolute path to log file, or None if creation failed.

    Pattern:
        {plan_dir}/build-results/{scope}/{build_system}-{timestamp}.log

    Example:
        >>> log_file = create_log_file("maven", "core-api", plan_id="my-plan")
        >>> log_file
        '/home/user/project/.plan/local/plans/my-plan/build-results/core-api/maven-2026-01-04-141523.log'
    """
    try:
        timestamp = datetime.now(UTC).strftime(TIMESTAMP_FORMAT)
        log_filename = f'{build_system}-{timestamp}.log'

        # Constrain the resolved log dir to the sanctioned base: reject a
        # scope that escapes the base via .. segments or an absolute path.
        unresolved_base = get_build_results_dir(plan_id)
        base = unresolved_base.resolve()
        candidate = (base / scope).resolve()
        if candidate != base and base not in candidate.parents:
            return None

        log_dir = unresolved_base / scope
        log_dir.mkdir(parents=True, exist_ok=True)

        log_path = log_dir / log_filename
        # Touch the file to ensure it exists
        log_path.touch()

        return str(log_path)
    except (OSError, PermissionError):
        return None


# =============================================================================
# Result Construction
# =============================================================================


def success_result(duration_seconds: int, log_file: str, command: str, **extra) -> dict:
    """Build success result dict.

    Args:
        duration_seconds: Actual execution time in seconds.
        log_file: Path to captured output file.
        command: Full command that was executed.
        **extra: Additional fields to include (e.g., wrapper, command_type).

    Returns:
        Result dict with status="success" and exit_code=0.

    Example:
        >>> result = success_result(45, "/path/to/log", "./mvnw clean verify")
        >>> result["status"]
        'success'
        >>> result["exit_code"]
        0
    """
    result = {
        'status': STATUS_SUCCESS,
        'exit_code': 0,
        'duration_seconds': duration_seconds,
        'log_file': log_file,
        'command': command,
    }
    result.update(extra)
    return result


def error_result(error: str, exit_code: int, duration_seconds: int, log_file: str, command: str, **extra) -> dict:
    """Build error result dict.

    Args:
        error: Error type identifier (e.g., ERROR_BUILD_FAILED).
        exit_code: Process exit code (non-zero, or -1 for execution failures).
        duration_seconds: Actual execution time in seconds.
        log_file: Path to captured output file.
        command: Full command that was executed.
        **extra: Additional fields to include (e.g., errors, warnings, tests).

    Returns:
        Result dict with status="error" and specified error details.

    Example:
        >>> result = error_result(
        ...     ERROR_BUILD_FAILED, 1, 23, "/path/to/log", "./mvnw clean verify"
        ... )
        >>> result["status"]
        'error'
        >>> result["error"]
        'build_failed'
    """
    result = {
        'status': STATUS_ERROR,
        'error': error,
        'exit_code': exit_code,
        'duration_seconds': duration_seconds,
        'log_file': log_file,
        'command': command,
    }
    result.update(extra)
    return result


def timeout_result(
    timeout_used_seconds: int | None, duration_seconds: int, log_file: str, command: str, **extra
) -> dict:
    """Build timeout result dict.

    ``timeout_used_seconds`` is the APPLIED BOUND and never the elapsed time.
    The two are different measurements — a job that ran 300 s under an 1800 s
    bound timed out against 1800, not 300 — so a caller that does not know the
    bound passes ``None`` and the key is OMITTED from the result; it must not
    pass ``duration_seconds`` here. Pass ``timeout_source`` and ``command_key``
    through ``**extra`` to name where the bound came from.

    Args:
        timeout_used_seconds: The bound that was applied (seconds), or ``None``
            when the producer does not know it — the result then carries no
            ``timeout_used_seconds`` key at all.
        duration_seconds: Actual execution time before timeout.
        log_file: Path to captured output file.
        command: Full command that was executed.
        **extra: Additional fields to include.

    Returns:
        Result dict with status="timeout", error="timeout", and exit_code=-1.

    Example:
        >>> result = timeout_result(300, 300, "/path/to/log", "./mvnw clean verify")
        >>> result["status"]
        'timeout'
        >>> result["exit_code"]
        -1
    """
    result: dict = {
        'status': STATUS_TIMEOUT,
        'error': ERROR_TIMEOUT,
        'exit_code': -1,
    }
    if timeout_used_seconds is not None:
        result['timeout_used_seconds'] = timeout_used_seconds
    result.update(
        {
            'duration_seconds': duration_seconds,
            'log_file': log_file,
            'command': command,
        }
    )
    result.update(extra)
    return result


def killed_result(exit_code: int, duration_seconds: int, log_file: str, command: str, **extra) -> dict:
    """Build an externally-killed result dict.

    A ``killed`` result records that the build was stopped by a signal. It is a
    NON-FINISH, and it is deliberately its own status rather than an ``error``
    or a ``timeout``:

    * NOT ``error`` — an ``error`` asserts the build ran and reported a
      failure. A killed build reported nothing; its log is truncated evidence,
      so presenting it as a failure manufactures one.
    * NOT ``timeout`` — a ``timeout`` asserts the build exceeded a budget THIS
      stack set and that this stack sent the kill. An external kill says
      nothing about the budget, so folding it into ``timeout`` would blame a
      bound that never fired.

    Args:
        exit_code: The observed exit code — the negative ``-N`` signal code
            when available; ``-1`` when the code could not be recovered.
        duration_seconds: Wall-clock time before the kill. This is a
            TRUNCATION, not a measurement of the command (see
            :mod:`_build_execute`, which therefore never feeds it to the
            adaptive-timeout learner).
        log_file: Path to the partial captured output.
        command: Full command that was executed.
        **extra: Additional fields to include. A ``timeout_used_seconds``
            passed here is the bound that was APPLIED to the run and never the
            elapsed time — the kill was not that bound firing, so the field
            records only what the run was being measured against. Pass
            ``timeout_source`` and ``command_key`` beside it.

    Returns:
        Result dict with status="killed", error="killed", and the shared
        no-blind-retry :data:`KILLED_MESSAGE`.

    Example:
        >>> result = killed_result(-9, 42, "/path/to/log", "./pw verify")
        >>> result["status"]
        'killed'
        >>> result["exit_code"]
        -9
    """
    result = {
        'status': STATUS_KILLED,
        'error': ERROR_KILLED,
        'message': KILLED_MESSAGE,
        'exit_code': exit_code,
        'duration_seconds': duration_seconds,
        'log_file': log_file,
        'command': command,
    }
    result.update(extra)
    return result


def indeterminate_result(
    reason: str, duration_seconds: int, log_file: str, command: str, exit_code: int = -1, **extra
) -> dict:
    """Build a result whose outcome could not be determined.

    The escape hatch that keeps an unresolvable case from being folded into its
    nearest neighbour. Use it where a branch genuinely cannot decide — never as a
    catch-all for a case that simply was not enumerated, because an
    ``indeterminate`` result blocks every gate that requires ``success`` and
    tells the operator only that nothing could be concluded.

    Args:
        reason: Why the outcome could not be determined, specific enough to act
            on (name the unrecognised value, not just its category).
        duration_seconds: Wall-clock time observed, if any.
        log_file: Path to whatever output exists.
        command: Full command that was executed.
        exit_code: Observed exit code; ``-1`` when none is meaningful.
        **extra: Additional fields to include.

    Returns:
        Result dict with status="indeterminate" and the reason as ``message``.

    Example:
        >>> result = indeterminate_result("daemon reported 'quiesced'", 3, "/l", "./pw verify")
        >>> result["status"]
        'indeterminate'
    """
    result = {
        'status': STATUS_INDETERMINATE,
        'error': ERROR_INDETERMINATE,
        'message': reason,
        'exit_code': exit_code,
        'duration_seconds': duration_seconds,
        'log_file': log_file,
        'command': command,
    }
    result.update(extra)
    return result


def running_result(job_id: str, duration_seconds: int, log_file: str, command: str, **extra) -> dict:
    """Build a daemon-routed running hand-back result dict.

    Returned when the routed job outlives the wrapper's bounded wait: the build
    is still working on the daemon, so the wrapper hands back ``job_id`` plus
    ``job_status: running`` instead of blocking past the per-call ceiling. The
    orchestrator re-attaches with a bounded ``wait`` on that id. Never
    backgrounded, never an error.

    Args:
        job_id: The daemon-assigned job id to re-attach to.
        duration_seconds: Wall-clock time observed before the hand-back.
        log_file: Path to whatever output exists (may be empty while running).
        command: Full command that was submitted.
        **extra: Additional fields to include.

    Returns:
        Result dict with status="running", job_id, and job_status="running".
    """
    result: dict = {
        'status': STATUS_RUNNING,
        'exit_code': 0,
        'duration_seconds': duration_seconds,
        'log_file': log_file,
        'command': command,
        'job_id': job_id,
        'job_status': STATUS_RUNNING,
    }
    result.update(extra)
    return result


def validate_result(result: dict) -> tuple[bool, list]:
    """Validate result dict has required fields.

    Checks that all required fields are present in the result dictionary.

    Args:
        result: Result dict to validate.

    Returns:
        Tuple of (is_valid, list_of_missing_fields).
        is_valid is True if all required fields are present.

    Example:
        >>> valid, missing = validate_result({"status": "success"})
        >>> valid
        False
        >>> missing
        ['command', 'duration_seconds', 'exit_code', 'log_file']
    """
    if not isinstance(result, dict):
        return False, sorted(REQUIRED_FIELDS)

    missing = sorted(field for field in REQUIRED_FIELDS if field not in result)
    return len(missing) == 0, missing


class TruthfulStatusError(AssertionError):
    """Raised when a result claims success while holding a non-zero exit code.

    Fail-closed invariant (ADR-009): a build result must never advertise
    ``status='success'`` while carrying a non-zero ``exit_code``. That
    combination is the exact "reports success while holding a non-zero return
    code" reintroduction the truthful-status guard exists to prevent.
    """


def assert_truthful_status(result: dict) -> None:
    """Assert a result never claims success over a non-zero exit code.

    Pure invariant check on a constructed result dict — it inspects, never
    mutates. Raises :class:`TruthfulStatusError` when ``result['status']`` is
    ``'success'`` while ``result['exit_code']`` is a non-zero integer, so any
    caller that assembles an untruthful success result fails loudly at the emit
    choke point rather than reporting green. A non-success result, a success
    result with ``exit_code == 0``, an absent ``exit_code`` key, or an explicit
    ``exit_code`` of ``None`` (an indeterminate value, treated safely) all pass
    silently. Mirrors the PLAN-13 #950 D4 fail-closed provisioning-write pattern.

    Args:
        result: The constructed result dict about to be emitted.

    Raises:
        TruthfulStatusError: When status is success but exit_code != 0.
    """
    exit_code = result.get('exit_code')
    if result.get('status') == STATUS_SUCCESS and exit_code is not None and exit_code != 0:
        raise TruthfulStatusError(
            f"truthful-status violation: result reports status='success' with "
            f'exit_code={result.get("exit_code")!r} (expected 0); '
            f'command={result.get("command")!r}'
        )
