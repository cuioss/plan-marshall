#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""CLI scaffolding for build-* skills.

Provides argparse subparser helpers, registration utilities, and the common
main() entry point used by all build skill scripts (maven.py, gradle.py,
npm.py, pyproject_build.py).

Split from _build_shared.py to separate CLI wiring from command implementations.
"""

from __future__ import annotations

import os
from collections.abc import Callable

from _build_format import format_toon
from _build_parse import Issue
from _build_server_protocol import MARSHALLD_JOB_ENV, NO_PARALLEL_FLAG, positive_timeout_seconds
from _build_shared import ParserFn, cmd_discover_common, cmd_parse_common
from file_ops import safe_main  # noqa: F401  # canonical entry-point wrapper
from marketplace_paths import NO_PLAN_SENTINEL

RESOLVED_PROJECT_DIR_FLAG = '--resolved-project-dir'
"""The routed child's tree carry (see :func:`add_resolved_project_dir_arg`)."""


def add_project_dir_arg(parser) -> None:
    """Attach the routing pair (and the routed tree carry) to a subparser.

    Every build-class subcommand accepts ``--project-dir`` and ``--plan-id``
    so invocations from an isolated worktree (or any non-cwd directory)
    can pin subprocess cwd without relying on the caller's working
    directory. This helper is the SINGLE declaration site for the pair:
    the shared registrations below call it, and the four wrapper-local
    registrations that build their subparsers outside this module
    (``maven.py::_register_rewrite_log``, ``maven.py::_register_resolve_test_scope``,
    ``gradle.py::_register_find_project`` and
    ``pyproject_build.py::_register_resolve_test_scope``) import it
    rather than re-declaring the flags. The universality of that claim is
    asserted against the argparse-derived build-class roster rather than
    restated as prose, so a subcommand registered without the pair fails
    a test instead of silently falsifying this sentence.

    The pair is declared together with ``--resolved-project-dir``, the routed
    child's tree carry (:func:`add_resolved_project_dir_arg`). Declaring them at
    one site is what keeps "the pair" and "the carry that replaces one half of its
    resolution" from drifting apart.

    Scope of that guarantee: the roster's population is every subcommand
    of a wrapper routed through :func:`build_main`. A build-class script
    that declares its own ``ArgumentParser`` instead of routing through
    ``build_main`` (``build-npm/scripts/js_coverage.py``) is outside the
    roster even though the executor treats its notation as build-class,
    so it hand-declares the pair and is not covered by the roster test.

    The two flags implement the two-state contract documented
    in ``script_shared/scripts/resolve_project_dir.py``:

    * ``--plan-id X`` and ``--project-dir Y`` together — error
      ``mutually_exclusive_args``.
    * ``--plan-id X`` only — auto-resolve the worktree face through
      ``file_ops.resolve_plan_context``, which owns the single
      ``manage-status get-worktree-path`` invocation in the codebase.
    * ``--plan-id NO_PLAN`` — the plan-less sentinel. NOT a routing
      source: it resolves like the neither-flag branch and does not
      trigger the mutual-exclusion error, so ``--plan-id NO_PLAN
      --project-dir Y`` stays legal.
    * ``--project-dir Y`` only — explicit override (legacy / escape
      hatch).
    * Neither — the cwd-relative checkout root via
      ``file_ops.cwd_checkout_root`` (nearest ``.plan/local`` ancestor of
      cwd, per the uniform cwd rule / ADR-002). ``build_main`` then
      resolves the absent ``--plan-id`` to ``NO_PLAN`` so every handler
      sees a non-empty plan id.

    A ROUTED dispatch additionally carries ``--resolved-project-dir`` (see
    :func:`add_resolved_project_dir_arg`): the tree its routing process already
    resolved. It travels only when the child's own tree cannot resolve the plan —
    the child re-resolves the same record to the same tree otherwise. When that
    flag is present — and only inside a marshalld job child, which is its sole
    legitimate producer — ``build_main`` uses it and performs NO ``--plan-id``
    resolution, because the child's own tree is the one the plan directory may have
    already left. It replaces neither flag and stays mutually exclusive with
    ``--project-dir``.

    The ``--project-dir`` default stays ``'.'`` so the existing
    ``execute_direct(project_dir=args.project_dir, ...)`` call sites
    keep compiling. :func:`build_main` writes the resolved value into
    ``args.project_dir`` before any handler reads it, so subprocess
    execution sees the resolved tree and never the raw flag.
    """
    parser.add_argument(
        '--project-dir',
        dest='project_dir',
        default='.',
        help='Project root directory (default: current directory). Mutually exclusive with --plan-id.',
    )
    # The companion --plan-id flag is added by the shared helper so the
    # help text and default stay aligned with the canonical contract.
    from resolve_project_dir import add_plan_id_arg

    add_plan_id_arg(parser)
    add_resolved_project_dir_arg(parser)


def add_resolved_project_dir_arg(parser) -> None:
    """Attach ``--resolved-project-dir``, the routed child's tree carry.

    This is NOT a third routing source and it is not for human callers. A build
    routed to the daemon is re-run from the tree the routing process already
    resolved, and that tree can be one whose plan directory is gone: during the
    finalize move-back window the plan record has moved to main while the worktree
    directory still exists. The child would then re-resolve ``--plan-id`` from its
    own working directory and refuse a resolution that had already succeeded one
    process up — a ROUTING fault reported as a red build.

    So the routing process hands its resolved tree over here, beside ``--plan-id``
    rather than in place of it: the plan id must still reach the child's
    ``kind=build`` ledger row and its build-slot accounting, and ``--plan-id`` /
    ``--project-dir`` stay mutually exclusive. ``build_main`` consumes this flag
    BEFORE any resolution, so the strict ``get-worktree-path`` gate is untouched.

    Args:
        parser: The subparser to extend.
    """
    parser.add_argument(
        RESOLVED_PROJECT_DIR_FLAG,
        dest='resolved_project_dir',
        default=None,
        help=(
            'Internal: the working-tree root a routing process already resolved for this dispatch. '
            'Supplied by the build daemon routing seam; not a routing source, and it does not '
            'replace --plan-id.'
        ),
    )


def add_root_arg(parser) -> None:
    """Attach the ``--root`` flag with a ``None`` sentinel default.

    ``default=None`` is a load-bearing SENTINEL, not a missing default — the
    same pattern ``--timeout`` uses in ``add_run_subparser`` below. It is the
    only way :func:`resolve_root_arg` can tell an explicit ``--root .`` from an
    unsupplied flag, which is what lets a subcommand declaring BOTH ``--root``
    and the ``--project-dir`` / ``--plan-id`` routing pair give the explicit
    flag precedence rather than guessing.

    Args:
        parser: The subparser to extend.
    """
    parser.add_argument(
        '--root',
        default=None,
        help='Project root directory. When omitted, the root resolved from --plan-id / --project-dir is used.',
    )


def resolve_root_arg(args) -> str:
    """Return the effective project root for a subcommand declaring ``--root``.

    Precedence: an explicitly-supplied ``--root`` wins verbatim; otherwise the
    root ``build_main`` already resolved into ``args.project_dir`` from the
    ``--plan-id`` / ``--project-dir`` pair applies. That fallback is what makes
    ``discover --plan-id X`` enumerate modules in X's worktree instead of
    silently enumerating the caller's cwd.

    Args:
        args: The parsed namespace, carrying ``root`` and (after
            :func:`build_main` resolution) ``project_dir``.

    Returns:
        The project root path to hand to the subcommand's handler.
    """
    root: str | None = getattr(args, 'root', None)
    if root is not None:
        return root
    project_dir: str | None = getattr(args, 'project_dir', None)
    return project_dir or '.'


def add_run_subparser(
    subparsers,
    *,
    command_args_help: str = 'Complete command arguments',
    default_timeout: int = 300,
    extra_args_fn=None,
):
    """Add standard 'run' subparser with common arguments.

    All build skills share the same run subparser pattern:
    --command-args, --timeout, --mode, --format, --project-dir.

    Args:
        subparsers: argparse subparsers object.
        command_args_help: Help text for --command-args.
        default_timeout: The engine's fallback timeout in seconds, named in the
            ``--timeout`` help text. It is NOT the argparse default — that is a
            ``None`` sentinel so an explicit ``--timeout`` stays distinguishable
            from an unsupplied one.
        extra_args_fn: Optional callable(run_parser) to add tool-specific args
            (e.g., --working-dir for npm and Python).

    Returns:
        The created run subparser (for setting defaults like func=cmd_run).
    """
    run_parser = subparsers.add_parser(
        'run', help='Execute build and auto-parse on failure (primary API)', allow_abbrev=False
    )
    run_parser.add_argument(
        '--env',
        dest='env',
        action='append',
        default=None,
        metavar='NAME=VALUE',
        help='Environment variable for the build tool, in addition to the caller environment. '
        'Give NAME=VALUE, quote a value containing spaces inside the option '
        '("NAME=\'a value with spaces\'"), and repeat the flag to set more than one. '
        'An empty or whitespace-only occurrence holds no pair and counts as not given. '
        'A build carrying a pair is never routed to the build server: auto runs it in process '
        'with reason env_or_working_dir_set, daemon refuses it.',
    )
    run_parser.add_argument(
        '--command-args',
        dest='command_args',
        required=True,
        help=command_args_help,
    )
    # ``default=None`` is a load-bearing SENTINEL, not a missing default: it is
    # the only way ``cmd_run`` can tell an explicitly-supplied ``--timeout N``
    # from an unsupplied flag. An explicit value is a true override of the
    # persisted learned value; when the flag is absent the engine's
    # ``config.default_timeout`` supplies the fallback.
    run_parser.add_argument(
        '--timeout',
        type=positive_timeout_seconds,
        default=None,
        help='Build timeout in seconds — an explicit value overrides the learned value '
        '(no learned value can reduce it, though the engine floor still applies). '
        f'When omitted, the learned value is used, falling back to {default_timeout}. '
        'Must be positive: a non-positive value is clamped to the engine minimum and '
        'would silently replace a larger learned value, so it is rejected here.',
    )
    run_parser.add_argument(
        '--mode',
        choices=['actionable', 'structured', 'errors'],
        default='actionable',
        help='Output mode',
    )
    run_parser.add_argument(
        '--format',
        choices=['toon', 'json'],
        default='toon',
        help='Output format (default: toon)',
    )
    # Explicit build-execute routing mode. Declared
    # once here so all four build tools (maven, gradle, npm, pyproject) inherit
    # the flag from this single shared 'run' subparser:
    #   auto        — route to marshalld opportunistically; fall back in-process
    #                 on any unavailability (the default).
    #   in_process  — never attempt to route; always build in-process.
    #   daemon      — require the marshalld daemon; fail loud instead of falling
    #                 back when the daemon cannot run the build.
    run_parser.add_argument(
        '--execution-mode',
        dest='execution_mode',
        choices=['auto', 'in_process', 'daemon'],
        default='auto',
        help='Build-execute routing mode (default: auto)',
    )
    # The CANONICAL this invocation dispatches, when the caller took it from a
    # resolved canonical map. Declared on the shared run subparser so all four
    # build tools accept it, and threaded to the run-path guards as metadata:
    # the argument string cannot carry this fact, because a reactor-root
    # `module-tests` command and the plain `package` canonical are the SAME
    # arguments (`package`), so a guard that holds a test canonical to
    # "something executed" needs the identity the caller named. Unsupplied
    # means "no canonical claimed", which leaves every ad-hoc run unchanged.
    run_parser.add_argument(
        '--canonical',
        dest='canonical',
        default=None,
        help="Canonical this invocation dispatches (e.g. module-tests). It names the build's "
        'purpose — the arguments alone cannot — and the run-path truth guards read it. Omit for '
        'an ad-hoc invocation that dispatches no named canonical.',
    )
    # Per call only: no project setting and no learned value stands behind it, because
    # only the caller knows that this build needs the whole machine.
    run_parser.add_argument(
        NO_PARALLEL_FLAG,
        dest='no_parallel',
        action='store_true',
        help='Run this build ALONE on the machine: it starts once no other build runs, and no other '
        'build starts while it waits its turn or runs, over all repositories, build tools and both '
        'routes. Meant for a build that needs most of the memory, a native image above all.',
    )
    # ``add_project_dir_arg`` adds BOTH ``--project-dir`` and ``--plan-id``
    # so the run subparser inherits the canonical two-state routing
    # contract automatically. The same ``--plan-id`` value also drives
    # the producer-side auto-storage of parsed issues into the per-type
    # finding store via manage-findings (always-on when set; when unset,
    # parse and format only, with nothing stored). The flag is therefore declared
    # exactly once.
    add_project_dir_arg(run_parser)
    if extra_args_fn:
        extra_args_fn(run_parser)
    return run_parser


def add_working_dir_arg(parser) -> None:
    """Attach the tool-local ``--working-dir`` flag used by npm and Python."""
    parser.add_argument('--working-dir', dest='working_dir', help='Working directory for command execution')


def run_flag_arities(*extra_args_fns: Callable) -> dict[str, int]:
    """Derive the ``run`` subparser's option-to-arity map from its declarations.

    Every registered option of the shared run subparser is read from a freshly
    built parser, plus any tool-local extra callback passed in, so a flag added
    to the shared surface is reflected without a second hand-maintained list.

    Args:
        *extra_args_fns: Tool-local extra-argument callbacks to include.

    Returns:
        A mapping from each option spelling (except ``-h`` / ``--help`` and the
        required ``--command-args``) to its value arity (0 for a switch, 1 for a
        one-value option).
    """
    import argparse as _argparse

    flags: dict[str, int] = {}
    for extra_args_fn in (None, *extra_args_fns):
        root = _argparse.ArgumentParser(allow_abbrev=False)
        run_parser = add_run_subparser(root.add_subparsers(dest='command'), extra_args_fn=extra_args_fn)
        for action in run_parser._actions:
            for option in action.option_strings:
                if option in {'--command-args', '-h', '--help'}:
                    continue
                flags[option] = 1 if action.nargs is None else action.nargs
    return flags


def add_coverage_subparser(subparsers, *, help_text: str = 'Parse coverage report', default_threshold: int = 80):
    """Add standard 'coverage-report' subparser with common arguments.

    Args:
        subparsers: argparse subparsers object.
        help_text: Help text for the subparser.
        default_threshold: Default coverage threshold percent.

    Returns:
        The created coverage-report subparser.
    """
    cov_parser = subparsers.add_parser('coverage-report', help=help_text, allow_abbrev=False)
    cov_parser.add_argument('--project-path', dest='project_path', help='Project or module directory path')
    cov_parser.add_argument('--report-path', dest='report_path', help='Override coverage report path')
    cov_parser.add_argument(
        '--threshold',
        type=int,
        default=default_threshold,
        help=f'Coverage threshold percent (default: {default_threshold})',
    )
    add_project_dir_arg(cov_parser)
    return cov_parser


def add_parse_subparser(
    subparsers,
    parse_fn,
    *,
    help_text: str = 'Parse build output and categorize issues',
    extra_modes: list[str] | None = None,
    extra_filters: dict[str, Callable[[Issue], bool]] | None = None,
    parser_needs_command: bool = False,
):
    """Add standard 'parse' subparser with common arguments.

    All build skills share the same parse subparser pattern:
    --log, --mode, --format. This helper creates the subparser, wires
    up the func default to call cmd_parse_common with the right args.

    Args:
        subparsers: argparse subparsers object.
        parse_fn: Tool-specific parse_log function.
        help_text: Help text for the subparser.
        extra_modes: Additional mode choices beyond default/errors/structured.
        extra_filters: Mode filters to pass to cmd_parse_common.
        parser_needs_command: If True, passes command to parser_fn.

    Returns:
        The created parse subparser.
    """
    modes = ['default', 'errors', 'structured']
    if extra_modes:
        modes.extend(extra_modes)

    parse_parser = subparsers.add_parser('parse', help=help_text, allow_abbrev=False)
    parse_parser.add_argument('--log', required=True, help='Path to build log file')
    parse_parser.add_argument('--mode', choices=modes, default='structured', help='Output mode')
    parse_parser.add_argument(
        '--format',
        choices=['toon', 'json'],
        default='toon',
        help='Output format (default: toon)',
    )
    add_project_dir_arg(parse_parser)

    def _cmd_parse(args):
        return cmd_parse_common(
            args,
            parse_fn,
            extra_filters=extra_filters,
            parser_needs_command=parser_needs_command,
        )

    parse_parser.set_defaults(func=_cmd_parse)
    return parse_parser


def add_check_warnings_subparser(
    subparsers,
    check_warnings_fn,
    *,
    help_text: str = 'Categorize build warnings',
    extra_args_fn=None,
):
    """Add standard 'check-warnings' subparser with common arguments.

    Args:
        subparsers: argparse subparsers object.
        check_warnings_fn: Handler function (from create_check_warnings_handler).
        help_text: Help text for the subparser.
        extra_args_fn: Optional callable(warn_parser) to add tool-specific args
            (e.g., npm's --warning-baseline). Only tools that pass this seam
            register the extra flag, so other build tools stay unaffected.

    Returns:
        The created check-warnings subparser.
    """
    warn_parser = subparsers.add_parser('check-warnings', help=help_text, allow_abbrev=False)
    warn_parser.add_argument('--warnings', help='JSON array of warning objects')
    warn_parser.add_argument(
        '--acceptable-warnings',
        dest='acceptable_warnings',
        help='JSON object with acceptable patterns',
    )
    add_project_dir_arg(warn_parser)
    if extra_args_fn:
        extra_args_fn(warn_parser)
    warn_parser.set_defaults(func=check_warnings_fn)
    return warn_parser


def add_discover_subparser(subparsers, discover_fn, *, help_text: str = 'Discover project modules'):
    """Add standard 'discover' subparser with common arguments.

    All build skills share the same discover subparser pattern:
    --root, --format, plus the canonical --project-dir / --plan-id routing
    pair. ``--root`` and the routing pair are reconciled by
    :func:`resolve_root_arg` before the handler runs: an explicit ``--root``
    wins, and otherwise the resolved routing root applies, so
    ``discover --plan-id X`` enumerates X's worktree rather than the caller's
    cwd.

    Args:
        subparsers: argparse subparsers object.
        discover_fn: Tool-specific discover_modules function.
            Must accept (project_root: str) and return list of module dicts.
        help_text: Help text for the subparser.

    Returns:
        The created discover subparser.
    """
    discover_parser = subparsers.add_parser('discover', help=help_text, allow_abbrev=False)
    add_root_arg(discover_parser)
    discover_parser.add_argument(
        '--format',
        choices=['toon', 'json'],
        default='toon',
        help='Output format (default: toon)',
    )
    add_project_dir_arg(discover_parser)

    def _cmd_discover(args):
        # ``build_main`` has already rewritten ``args.project_dir`` to the
        # resolved routing root; collapse the two sources to the single value
        # ``cmd_discover_common`` reads.
        args.root = resolve_root_arg(args)
        return cmd_discover_common(args, discover_fn)

    discover_parser.set_defaults(func=_cmd_discover)
    return discover_parser


def add_run_config_key_subparser(
    subparsers, config, *, help_text: str = 'Compute canonical run-config key for a given command args string'
):
    """Add a 'run-config-key' subparser that prints the canonical run-config key.

    Returns TOON with three fields:

    * ``build_tool`` — the build skill's ``tool_name`` (e.g. ``maven``,
      ``python``, ``gradle``, ``npm``).
    * ``key_suffix`` — output of ``config.command_key_fn(command_args)``
      (the part after the colon).
    * ``command_key`` — the full key ``{build_tool}:{key_suffix}`` produced
      by ``compute_command_key(config, command_args)``.

    The handler reuses the same ``compute_command_key`` helper that
    ``cmd_run`` uses at execute time, so there is exactly one source of
    truth for the canonical key. Consumers of ``architecture resolve``
    use this subcommand to look up the adaptive-timeout entry without
    re-implementing the key construction.

    Args:
        subparsers: argparse subparsers object.
        config: The build skill's ExecuteConfig instance.
        help_text: Help text for the subparser.

    Returns:
        The created run-config-key subparser.
    """
    from _build_execute_factory import compute_command_key as _compute_command_key

    key_parser = subparsers.add_parser('run-config-key', help=help_text, allow_abbrev=False)
    key_parser.add_argument(
        '--command-args',
        dest='command_args',
        required=True,
        help='Canonical command args string (e.g., "verify", "verify plan-marshall")',
    )
    key_parser.add_argument(
        '--format',
        choices=['toon', 'json'],
        default='toon',
        help='Output format (default: toon)',
    )
    # ``run-config-key`` is a pure key computation and reads no path, so the
    # resolved ``--project-dir`` is inert here. The pair is declared anyway so
    # the routing/ledger contract is uniform across the whole build-class
    # surface rather than two-tier — a reader never has to look up whether a
    # given build subcommand happens to accept --plan-id.
    add_project_dir_arg(key_parser)

    def _cmd_run_config_key(args) -> int:
        key_suffix = config.command_key_fn(args.command_args)
        command_key = _compute_command_key(config, args.command_args)
        result = {
            'status': 'success',
            'build_tool': config.tool_name,
            'key_suffix': key_suffix,
            'command_key': command_key,
        }
        output_format = getattr(args, 'format', 'toon')
        if output_format == 'json':
            import json as _json

            print(_json.dumps(result, indent=2))
        else:
            # Use the canonical generic TOON serializer rather than
            # ``format_toon``: the latter is build-result-specific and silently
            # drops keys outside its CORE_FIELDS/EXTRA_FIELDS allow-list (e.g.
            # ``build_tool``, ``key_suffix``, ``command_key``), which would
            # collapse our payload to just ``status: success``.
            from toon_parser import serialize_toon as _serialize_toon

            print(_serialize_toon(result))
        return 0

    key_parser.set_defaults(func=_cmd_run_config_key)
    return key_parser


def register_standard_subparsers(
    *,
    run_handler: Callable | None = None,
    run_args_help: str = 'Complete command arguments',
    run_extra_args_fn: Callable | None = None,
    parse_handler: ParserFn | None = None,
    parse_help: str = 'Parse build output and categorize issues',
    parse_extra_modes: list[str] | None = None,
    parse_extra_filters: dict[str, Callable[[Issue], bool]] | None = None,
    parse_needs_command: bool = False,
    discover_handler: Callable | None = None,
    discover_help: str = 'Discover project modules',
    coverage_handler: Callable | None = None,
    coverage_help: str = 'Parse coverage report',
    check_warnings_handler: Callable | None = None,
    check_warnings_extra_args_fn: Callable | None = None,
    run_config_key_config=None,
    extra_register_fns: list[Callable] | None = None,
) -> list[Callable]:
    """Build a list of subparser registration functions from declarative config.

    Reduces boilerplate in build skill main scripts by replacing individual
    _register_* wrapper functions with a single declarative call.

    Args:
        run_handler: Handler for 'run' subcommand (cmd_run function).
        run_args_help: Help text for --command-args.
        run_extra_args_fn: Extra args callback for run subparser (e.g., npm's --working-dir).
        parse_handler: Log parser function for 'parse' subcommand.
        parse_help: Help text for parse subparser.
        parse_extra_modes: Additional parse mode choices.
        parse_extra_filters: Extra mode filters for parse.
        parse_needs_command: If True, passes command to parser.
        discover_handler: Discovery function for 'discover' subcommand.
        discover_help: Help text for discover subparser.
        coverage_handler: Handler for 'coverage-report' subcommand.
        coverage_help: Help text for coverage subparser.
        check_warnings_handler: Handler for 'check-warnings' subcommand.
        check_warnings_extra_args_fn: Extra args callback for the check-warnings
            subparser (e.g., npm's --warning-baseline). Tools that omit it keep
            the standard check-warnings surface unchanged.
        run_config_key_config: When non-None, an ExecuteConfig instance that
            registers the 'run-config-key' subcommand exposing the canonical
            run-config key construction. The same config object that
            cmd_run uses MUST be passed so the exposed key matches the
            persisted key exactly (round-trip property).
        extra_register_fns: Additional registration functions for tool-specific subcommands.

    Returns:
        List of registration functions suitable for build_main().
    """
    fns: list[Callable] = []

    if run_handler is not None:

        def _reg_run(subparsers, _h=run_handler, _help=run_args_help, _extra=run_extra_args_fn):
            p = add_run_subparser(subparsers, command_args_help=_help, extra_args_fn=_extra)
            p.set_defaults(func=_h)

        fns.append(_reg_run)

    if parse_handler is not None:

        def _reg_parse(
            subparsers,
            _h=parse_handler,
            _ht=parse_help,
            _em=parse_extra_modes,
            _ef=parse_extra_filters,
            _nc=parse_needs_command,
        ):
            add_parse_subparser(
                subparsers, _h, help_text=_ht, extra_modes=_em, extra_filters=_ef, parser_needs_command=_nc
            )

        fns.append(_reg_parse)

    if extra_register_fns:
        fns.extend(extra_register_fns)

    if coverage_handler is not None:

        def _reg_cov(subparsers, _h=coverage_handler, _ht=coverage_help):
            p = add_coverage_subparser(subparsers, help_text=_ht)
            p.set_defaults(func=_h)

        fns.append(_reg_cov)

    if check_warnings_handler is not None:

        def _reg_warn(subparsers, _h=check_warnings_handler, _extra=check_warnings_extra_args_fn):
            add_check_warnings_subparser(subparsers, _h, extra_args_fn=_extra)

        fns.append(_reg_warn)

    if discover_handler is not None:

        def _reg_disc(subparsers, _h=discover_handler, _ht=discover_help):
            add_discover_subparser(subparsers, _h, help_text=_ht)

        fns.append(_reg_disc)

    if run_config_key_config is not None:

        def _reg_rck(subparsers, _cfg=run_config_key_config):
            add_run_config_key_subparser(subparsers, _cfg)

        fns.append(_reg_rck)

    return fns


def build_cli_parser(description: str, subparser_fns: list[Callable]):
    """Construct a build wrapper's parser from its subparser registrations.

    The single construction site for every build-class parser: :func:`build_main`
    parses with the result, and :func:`build_parser` calls it to publish the
    shared surface. Extracted so the published parser and the one production
    parses with are the same construction rather than two that can drift.

    Args:
        description: Parser description (e.g., 'Maven build operations').
        subparser_fns: List of callables that each add one subparser.

    Returns:
        The wrapper's ``ArgumentParser``, with every subcommand registered.
    """
    import argparse as _argparse

    parser = _argparse.ArgumentParser(
        description=description,
        formatter_class=_argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest='command', required=True)

    for register_fn in subparser_fns:
        register_fn(subparsers)

    return parser


def build_parser():
    """Publish the SHARED build-class subcommand surface as a parser seam.

    The zero-argument builder a test harness resolves to produce a namespace
    from the real parser rather than by hand. It carries the subcommands every
    build wrapper inherits from this module -- ``run``, ``parse``,
    ``coverage-report``, ``check-warnings`` and ``discover`` -- with the flags,
    defaults and choices declared by the ``add_*_subparser`` helpers above, so a
    ``run`` namespace built through it carries ``--timeout``'s ``None`` sentinel,
    ``--mode``'s ``actionable``, ``--format``'s ``toon``, ``--execution-mode``'s
    ``auto`` and the ``--project-dir`` / ``--plan-id`` pair without the caller
    having to remember any of them.

    ⛔ ``run-config-key`` is the one subcommand this module registers that the seam
    does NOT carry, and the omission is forced rather than chosen:
    :func:`add_run_config_key_subparser` takes an ``ExecuteConfig`` instance, and the
    contract is that it must be *the same object* ``cmd_run`` uses so the exposed key
    matches the persisted one. A zero-argument builder has no such object and
    inventing one would publish a key that round-trips against nothing. All four
    wrappers do register it, so a namespace for it comes from the wrapper's own
    script.

    Two further bounds on what this seam can serve, both load-bearing:

    * The surface is the SHARED one. A wrapper's tool-specific flags are
      contributed at its own registration site through ``extra_args_fn`` (npm's
      ``--working-dir``, for example) and are therefore absent here; a namespace
      that needs one comes from that wrapper's own script instead.
    * No handler is bound. This builds the argument surface, not a dispatch
      table, so ``args.func`` is whatever registration leaves behind rather than
      a production handler -- absent for ``run`` and ``coverage-report``, whose
      helpers leave ``func`` to their caller, and a registration-time closure or
      ``None`` for the three that call ``set_defaults`` themselves. A caller
      that dispatches on ``args.func`` wants its wrapper's own parser, not this.

    Returns:
        A parser carrying the shared build-class subcommands.
    """
    return build_cli_parser(
        'Shared build-class command surface',
        [
            lambda subparsers: add_run_subparser(subparsers),
            lambda subparsers: add_parse_subparser(subparsers, None),
            lambda subparsers: add_coverage_subparser(subparsers),
            lambda subparsers: add_check_warnings_subparser(subparsers, None),
            lambda subparsers: add_discover_subparser(subparsers, None),
        ],
    )


def build_main(
    description: str,
    subparser_fns: list[Callable],
) -> int:
    """Common main() entry point for all build skills.

    Creates the argparse parser, adds all subparsers via the provided
    registration functions, parses args, and dispatches to the handler.

    Each subparser_fn receives (subparsers) and registers one subcommand.

    Args:
        description: Parser description (e.g., 'Maven build operations').
        subparser_fns: List of callables that each add one subparser.

    Returns:
        Exit code from the dispatched handler.
    """
    parser = build_cli_parser(description, subparser_fns)

    args = parser.parse_args()

    # Two-state ``--plan-id`` / ``--project-dir`` resolution. Bucket B
    # build scripts uniformly opt in via ``add_project_dir_arg`` so the
    # routing happens here, before any handler reads ``args.project_dir``.
    # Subcommands that do not declare the pair (e.g., ``parse``) simply
    # lack ``args.plan_id`` and ``args.project_dir`` — the helper is a
    # no-op for those namespaces.
    #
    # A ROUTED child declares a THIRD flag, ``--resolved-project-dir``: the tree
    # its routing process already resolved. It short-circuits the resolution
    # below, because re-resolving ``--plan-id`` from the child's own working
    # directory is exactly what fails in the finalize move-back window — there the
    # plan record is on main while the child stands in the still-existing
    # worktree. The plan id itself is untouched: it still reaches the handler, the
    # executor's ledger row and the build-slot accounting.
    #
    # ⛔ The carry is honoured ONLY inside a marshalld job child. The routing seam
    # is its sole producer, and the daemon stamps every child with
    # ``MARSHALLD_JOB_ENV``. Honouring it anywhere else would let a hand-written
    # ``--plan-id X --resolved-project-dir ANY_TREE`` run a build in an arbitrary
    # tree while attributing the ledger row and any stored findings to X — the
    # plan-existence gate that makes ``--plan-id`` trustworthy, gone.
    from resolve_project_dir import (
        MutuallyExclusiveArgsError,
        WorktreeResolutionError,
        emit_carried_tree_outside_job_error,
        emit_mutually_exclusive_error,
        emit_worktree_error,
        resolve_carried_project_dir,
        resolve_project_dir,
    )

    plan_id = getattr(args, 'plan_id', None)
    project_dir = getattr(args, 'project_dir', None)
    carried_project_dir = getattr(args, 'resolved_project_dir', None)
    if hasattr(args, 'project_dir'):
        try:
            if carried_project_dir is not None:
                if not os.environ.get(MARSHALLD_JOB_ENV):
                    print(format_toon(emit_carried_tree_outside_job_error(carried_project_dir, plan_id)))
                    return 2
                args.project_dir = resolve_carried_project_dir(carried_project_dir, project_dir, default='.')
            else:
                args.project_dir = resolve_project_dir(plan_id, project_dir, default='.')
        except MutuallyExclusiveArgsError as exc:
            # The carry's own conflict names a different pair, so its reason wins.
            carry_message = str(exc) if carried_project_dir is not None else None
            print(
                format_toon(
                    emit_mutually_exclusive_error(plan_id, project_dir, message=carry_message),
                )
            )
            return 2
        except WorktreeResolutionError as exc:
            assert plan_id is not None  # only reachable when plan_id was supplied
            print(format_toon(emit_worktree_error(plan_id, exc)))
            return 2

    # Every build-class handler downstream sees a RESOLVED plan id: an absent
    # ``--plan-id`` becomes the ``NO_PLAN`` sentinel, so a build is always
    # attributable (the executor's kind=build ledger row can never carry null).
    # Deliberately AFTER the resolution above: the sentinel is not a routing
    # source, so the mutual-exclusion and worktree-resolution error paths keep
    # observing the caller's actual flags. The sentinel is truthy, so every
    # downstream "is this build plan-bound?" guard reads
    # ``marketplace_paths.names_real_plan`` rather than plain falsiness.
    if hasattr(args, 'plan_id'):
        args.plan_id = args.plan_id or NO_PLAN_SENTINEL

    result: int = args.func(args)
    return result
