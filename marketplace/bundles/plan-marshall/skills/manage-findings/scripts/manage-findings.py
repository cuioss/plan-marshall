#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
CLI for unified finding, Q-Gate, and assessment storage.

Usage:
    python3 manage-findings.py add --plan-id <plan_id> --type <type> --title <title> --detail <detail> [options]
    python3 manage-findings.py list --plan-id <plan_id> [--any-checkout] [options]
    python3 manage-findings.py get --plan-id <plan_id> --hash-id <hash_id> [--any-checkout]
    python3 manage-findings.py resolve --plan-id <plan_id> --hash-id <hash_id> --resolution <resolution> [options]
    python3 manage-findings.py bulk-resolve --plan-id <plan_id> --producer <producer> --category <category> --resolution <resolution> [options]
    python3 manage-findings.py stamp-fix-commit --plan-id <plan_id> --commit-sha <sha> (--task-number <n> | --hash-id <hash_id>)
    python3 manage-findings.py stamp-pr --plan-id <plan_id> --hash-id <hash_id> --pr-number <n>
    python3 manage-findings.py promote --plan-id <plan_id> --hash-id <hash_id> --promoted-to <promoted_to>
    python3 manage-findings.py ingest --plan-id <plan_id>

    python3 manage-findings.py qgate add --plan-id <plan_id> --phase <phase> --source <source> --type <type> --title <title> --detail <detail> [options]
    python3 manage-findings.py qgate list --plan-id <plan_id> --phase <phase> [--any-checkout] [options]
    python3 manage-findings.py qgate resolve --plan-id <plan_id> --hash-id <hash_id> --resolution <resolution> --phase <phase> [options]
    python3 manage-findings.py qgate resolve-evidenced --plan-id <plan_id> --phase <phase> [--changed-path PATH ...] [--evidence-sha SHA]
    python3 manage-findings.py qgate resolve-by-rule --plan-id <plan_id> --phase <phase> --rule <rule> --resolution <resolution> --detail <detail>
    python3 manage-findings.py qgate clear --plan-id <plan_id> --phase <phase>

    python3 manage-findings.py assessment add --plan-id <plan_id> --file-path <path> --certainty <certainty> --confidence <confidence> [options]
    python3 manage-findings.py assessment list --plan-id <plan_id> [--any-checkout] [options]
    python3 manage-findings.py assessment get --plan-id <plan_id> --hash-id <hash_id> [--any-checkout]
    python3 manage-findings.py assessment clear --plan-id <plan_id> [--agent AGENT]

``--any-checkout`` is READ-ONLY and is declared on exactly five verbs — ``list``,
``get``, ``qgate list``, ``assessment list`` and ``assessment get`` — the same
set shown above, and that list is its whole presence set. EVERY verb not named
there is without it, ``add`` and every other write verb included, so a caller in
one checkout can never obtain WRITE authority over a plan whose directory
currently lives in another. A write verb handed the flag is rejected by argparse
(exit code 2), not silently ignored. The guarantee is stated as the complement of
the five rather than as a second roster of the writes: a roster has to be
re-derived from the argparse surface on every verb added, and that is what drifts.

⛔ The five-verb list above is PROSE, and prose cannot enforce a set. The
enforcing guard is
``test/plan-marshall/manage-findings/test_manage_findings_cli.py`` §
"``--any-checkout`` write-authority contract", which walks the parser tree
``main()`` actually builds, collects every verb whose options include the flag,
and asserts set EQUALITY against the five — so a future verb that picks the flag
up fails there, and a read verb that loses it fails there too. Treat this
paragraph as a description of that assertion, never as its source of truth: the
argparse surface is the authority, and the derivation reads it directly.

All commands output TOON format.
"""

import argparse

from _findings_core import (
    BOT_KINDS,
    CERTAINTY_VALUES,
    DEFAULT_RAW_INPUT_MAX_BYTES,
    FINDING_TYPES,
    PR_COMMENT_KINDS,
    QGATE_PHASES,
    QGATE_SOURCES,
    RESOLUTIONS,
    SEVERITIES,
    add_assessment,
    add_finding,
    add_qgate_finding,
    bulk_resolve_findings,
    clear_assessments,
    clear_qgate_findings,
    get_assessment,
    get_finding,
    promote_finding,
    query_assessments,
    query_findings,
    query_findings_unified,
    query_qgate_findings,
    resolve_finding,
    resolve_qgate_finding,
    resolve_qgate_findings_by_evidence,
    resolve_qgate_findings_by_rule,
    stamp_finding_pr_number,
    stamp_fix_commit,
)
from _findings_ingest import ingest_findings
from file_ops import output_toon, safe_main
from input_validation import (
    add_component_arg,
    add_hash_id_arg,
    add_module_arg,
    add_phase_arg,
    add_plan_id_arg,
    add_task_number_arg,
    parse_args_with_toon_errors,
)


class _RawInputError(dict):
    """Marker subclass distinguishing a parse-error sentinel from a parsed mapping.

    ``_parse_raw_input`` returns a plain ``dict`` for a successfully-parsed
    ``{field: value}`` mapping and a ``_RawInputError`` for a malformed pair.
    Call sites test ``isinstance(raw_input, _RawInputError)`` rather than the
    ambiguous ``raw_input.get('status') == 'error'`` shape, so a legitimate
    ``--raw-input status=error`` pair (which parses to a plain dict) is never
    mistaken for the error sentinel and silently discarded.
    """


def _parse_raw_input(
    pairs: list[str] | dict[str, object] | None,
) -> dict[str, str] | _RawInputError | None:
    """Parse repeatable ``--raw-input FIELD=VALUE`` pairs into a mapping.

    Accepts either the argparse ``action='append'`` list of ``FIELD=VALUE``
    strings (the CLI path) or an already-parsed ``{field: value}`` mapping (a
    programmatic caller that hands ``cmd_add`` / ``cmd_qgate_add`` a namespace
    whose ``raw_input`` is the resolved dict). A mapping is passed through with
    its values coerced to ``str`` so the downstream quarantine byte-cap always
    operates on text.

    Returns the mapping on success, ``None`` when nothing was supplied, or a
    ``_RawInputError`` (a ``dict`` subclass carrying the canonical
    ``{'status': 'error', ...}`` payload) when a string pair is malformed
    (missing ``=`` or an empty field name) so the CLI surfaces a structured error.
    """
    if not pairs:
        return None
    if isinstance(pairs, dict):
        return {str(field): str(value) for field, value in pairs.items()}
    result: dict[str, str] = {}
    for pair in pairs:
        if '=' not in pair:
            return _RawInputError({'status': 'error', 'message': f'Invalid --raw-input (expected FIELD=VALUE): {pair}'})
        field, value = pair.split('=', 1)
        if not field:
            return _RawInputError({'status': 'error', 'message': f'Invalid --raw-input (empty field name): {pair}'})
        result[field] = value
    return result


def cmd_add(args: argparse.Namespace) -> dict:
    """Handle: add"""
    raw_input = _parse_raw_input(getattr(args, 'raw_input', None))
    if isinstance(raw_input, _RawInputError):
        return raw_input
    return add_finding(
        plan_id=args.plan_id,
        finding_type=args.type,
        title=args.title,
        detail=args.detail,
        file_path=args.file_path,
        line=args.line,
        component=args.component,
        module=args.module,
        rule=args.rule,
        severity=args.severity,
        author=args.author,
        kind=args.kind,
        reviewed_commit_sha=args.reviewed_commit_sha,
        bot_kind=args.bot_kind,
        raw_input=raw_input,
        raw_input_max_bytes=getattr(args, 'raw_input_max_bytes', DEFAULT_RAW_INPUT_MAX_BYTES),
    )


def _add_any_checkout_arg(parser: argparse.ArgumentParser) -> None:
    """Declare the READ-ONLY ``--any-checkout`` opt-in on a read verb's parser.

    Declared on exactly the five read verbs and on no write verb, so the
    presence set is enforced by argparse itself: a write verb handed the flag
    exits 2. Keeping the declaration in one named helper is what makes that set
    inspectable — and what makes copying the flag onto a write verb a visible,
    reviewable act rather than an incidental keyword.
    """
    parser.add_argument(
        '--any-checkout',
        action='store_true',
        dest='any_checkout',
        help=(
            'Read the plan findings from whichever checkout currently holds the plan '
            'directory (read-only; resolved via git-workflow locate-plan-checkout)'
        ),
    )


def _any_checkout(args: argparse.Namespace) -> bool:
    """Read the read-only ``--any-checkout`` opt-in off a parsed namespace.

    Defaults to ``False`` for a programmatic caller that builds its own
    namespace, so a caller that never heard of the flag keeps the
    current-checkout-only behaviour.
    """
    return bool(getattr(args, 'any_checkout', False))


def cmd_query(args: argparse.Namespace) -> dict:
    """Handle: query"""
    promoted = None
    if args.promoted is not None:
        promoted = args.promoted.lower() in ('true', '1', 'yes')

    query_fn = query_findings_unified if getattr(args, 'include_qgate', False) else query_findings
    return query_fn(
        plan_id=args.plan_id,
        finding_type=args.type,
        resolution=args.resolution,
        promoted=promoted,
        file_pattern=args.file_pattern,
        author=args.author,
        kind=args.kind,
        bot_kind=args.bot_kind,
        component=getattr(args, 'component', None),
        preference_admissible=bool(getattr(args, 'preference_admissible', False)),
        any_checkout=_any_checkout(args),
    )


def cmd_get(args: argparse.Namespace) -> dict:
    """Handle: get"""
    return get_finding(args.plan_id, args.hash_id, any_checkout=_any_checkout(args))


def cmd_resolve(args: argparse.Namespace) -> dict:
    """Handle: resolve"""
    return resolve_finding(
        plan_id=args.plan_id,
        hash_id=args.hash_id,
        resolution=args.resolution,
        detail=args.detail,
        fix_task_number=getattr(args, 'task_number', None),
    )


def cmd_bulk_resolve(args: argparse.Namespace) -> dict:
    """Handle: bulk-resolve"""
    return bulk_resolve_findings(
        plan_id=args.plan_id,
        producer=getattr(args, 'producer', None),
        category=getattr(args, 'category', None),
        to_resolution=args.resolution,
        detail=args.detail,
        finding_type=getattr(args, 'type', None),
    )


def cmd_stamp_fix_commit(args: argparse.Namespace) -> dict:
    """Handle: stamp-fix-commit"""
    return stamp_fix_commit(
        plan_id=args.plan_id,
        commit_sha=args.commit_sha,
        fix_task_number=args.task_number,
        hash_id=args.hash_id,
    )


def cmd_stamp_pr(args: argparse.Namespace) -> dict:
    """Handle: stamp-pr"""
    return stamp_finding_pr_number(
        plan_id=args.plan_id,
        hash_id=args.hash_id,
        pr_number=args.pr_number,
    )


def cmd_promote(args: argparse.Namespace) -> dict:
    """Handle: promote"""
    return promote_finding(
        plan_id=args.plan_id,
        hash_id=args.hash_id,
        promoted_to=args.promoted_to,
    )


def cmd_ingest(args: argparse.Namespace) -> dict:
    """Handle: ingest"""
    return ingest_findings(plan_id=args.plan_id)


def cmd_qgate_add(args: argparse.Namespace) -> dict:
    """Handle: qgate add"""
    raw_input = _parse_raw_input(getattr(args, 'raw_input', None))
    if isinstance(raw_input, _RawInputError):
        return raw_input
    return add_qgate_finding(
        plan_id=args.plan_id,
        phase=args.phase,
        source=args.source,
        finding_type=args.type,
        title=args.title,
        detail=args.detail,
        file_path=args.file_path,
        component=args.component,
        severity=args.severity,
        iteration=args.iteration,
        rule=args.rule,
        raw_input=raw_input,
        raw_input_max_bytes=getattr(args, 'raw_input_max_bytes', DEFAULT_RAW_INPUT_MAX_BYTES),
        reopen=getattr(args, 'reopen', False),
    )


def cmd_qgate_query(args: argparse.Namespace) -> dict:
    """Handle: qgate query"""
    return query_qgate_findings(
        plan_id=args.plan_id,
        phase=args.phase,
        resolution=args.resolution,
        source=args.source,
        iteration=args.iteration,
        any_checkout=_any_checkout(args),
    )


def cmd_qgate_resolve(args: argparse.Namespace) -> dict:
    """Handle: qgate resolve"""
    return resolve_qgate_finding(
        plan_id=args.plan_id,
        phase=args.phase,
        hash_id=args.hash_id,
        resolution=args.resolution,
        detail=args.detail,
        task_number=getattr(args, 'task_number', None),
    )


def cmd_qgate_resolve_evidenced(args: argparse.Namespace) -> dict:
    """Handle: qgate resolve-evidenced"""
    return resolve_qgate_findings_by_evidence(
        plan_id=args.plan_id,
        phase=args.phase,
        changed_paths=args.changed_path or [],
        evidence_sha=args.evidence_sha,
    )


def cmd_qgate_resolve_by_rule(args: argparse.Namespace) -> dict:
    """Handle: qgate resolve-by-rule"""
    return resolve_qgate_findings_by_rule(
        plan_id=args.plan_id,
        phase=args.phase,
        rule=args.rule,
        resolution=args.resolution,
        detail=args.detail,
    )


def cmd_qgate_clear(args: argparse.Namespace) -> dict:
    """Handle: qgate clear"""
    return clear_qgate_findings(
        plan_id=args.plan_id,
        phase=args.phase,
    )


def cmd_assessment_add(args: argparse.Namespace) -> dict:
    """Handle: assessment add"""
    return add_assessment(
        plan_id=args.plan_id,
        file_path=args.file_path,
        certainty=args.certainty,
        confidence=args.confidence,
        agent=args.agent,
        detail=args.detail,
        evidence=args.evidence,
    )


def cmd_assessment_query(args: argparse.Namespace) -> dict:
    """Handle: assessment query"""
    return query_assessments(
        plan_id=args.plan_id,
        certainty=args.certainty,
        min_confidence=args.min_confidence,
        max_confidence=args.max_confidence,
        file_pattern=args.file_pattern,
        any_checkout=_any_checkout(args),
    )


def cmd_assessment_get(args: argparse.Namespace) -> dict:
    """Handle: assessment get"""
    return get_assessment(args.plan_id, args.hash_id, any_checkout=_any_checkout(args))


def cmd_assessment_clear(args: argparse.Namespace) -> dict:
    """Handle: assessment clear"""
    return clear_assessments(
        plan_id=args.plan_id,
        agent=args.agent,
    )


@safe_main
def main() -> int:
    parser = argparse.ArgumentParser(
        description='Unified finding and Q-Gate storage',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest='command', required=True)

    # --- Plan-scoped finding commands ---

    # add
    add_parser = subparsers.add_parser('add', help='Add a finding', allow_abbrev=False)
    add_plan_id_arg(add_parser)
    add_parser.add_argument('--type', required=True, choices=FINDING_TYPES, dest='type', help='Finding type')
    add_parser.add_argument('--title', required=True, dest='title', help='Short title')
    add_parser.add_argument('--detail', required=True, help='Detailed description')
    add_parser.add_argument('--file-path', help='File path (for code-related)')
    add_parser.add_argument('--line', type=int, help='Line number')
    add_component_arg(add_parser, required=False)
    add_module_arg(add_parser, required=False)
    add_parser.add_argument('--rule', help='Rule ID (for lint/sonar)')
    add_parser.add_argument('--severity', choices=SEVERITIES, help='Severity level')
    add_parser.add_argument('--author', help='Comment-author login (for pr-comment findings)')
    add_parser.add_argument('--kind', choices=PR_COMMENT_KINDS, help='pr-comment structure discriminator')
    add_parser.add_argument(
        '--reviewed-commit-sha', dest='reviewed_commit_sha', help='PR HEAD SHA reviewed (for pr-comment findings)'
    )
    add_parser.add_argument(
        '--bot-kind', dest='bot_kind', choices=BOT_KINDS, help='Reviewer-bot identity derived from author'
    )
    add_parser.add_argument(
        '--raw-input',
        action='append',
        dest='raw_input',
        metavar='FIELD=VALUE',
        help='Untrusted free-text to quarantine under raw_input.{field} (repeatable)',
    )
    add_parser.add_argument(
        '--raw-input-max-bytes',
        type=int,
        default=DEFAULT_RAW_INPUT_MAX_BYTES,
        dest='raw_input_max_bytes',
        help='Per-field byte cap for quarantined raw_input values (default 64 KiB)',
    )
    add_parser.set_defaults(func=cmd_add)

    # query
    query_parser = subparsers.add_parser('list', help='List findings', allow_abbrev=False)
    add_plan_id_arg(query_parser)
    query_parser.add_argument('--type', help='Filter by type (comma-separated)')
    query_parser.add_argument('--resolution', choices=RESOLUTIONS, help='Filter by resolution')
    query_parser.add_argument('--promoted', help='Filter by promoted (true/false)')
    query_parser.add_argument('--file-pattern', help='Glob pattern for file_path')
    add_component_arg(query_parser, required=False)
    query_parser.add_argument('--author', help='Filter by comment-author login')
    query_parser.add_argument('--kind', choices=PR_COMMENT_KINDS, help='Filter by pr-comment kind')
    query_parser.add_argument('--bot-kind', dest='bot_kind', choices=BOT_KINDS, help='Filter by reviewer-bot identity')
    query_parser.add_argument(
        '--preference-admissible',
        action='store_true',
        dest='preference_admissible',
        help=(
            'Return only findings admissible as preference evidence: a pr-comment '
            'is kept only when attributed to a recognized reviewer bot. The result '
            'carries preference_admissibility_basis (recognized | presence_only) '
            'naming which check actually ran'
        ),
    )
    query_parser.add_argument(
        '--include-qgate',
        action='store_true',
        dest='include_qgate',
        help='Merge pending per-phase Q-Gate findings into the result set',
    )
    _add_any_checkout_arg(query_parser)
    query_parser.set_defaults(func=cmd_query)

    # get
    get_parser = subparsers.add_parser('get', help='Get single finding', allow_abbrev=False)
    add_plan_id_arg(get_parser)
    add_hash_id_arg(get_parser)
    _add_any_checkout_arg(get_parser)
    get_parser.set_defaults(func=cmd_get)

    # resolve
    resolve_parser = subparsers.add_parser('resolve', help='Resolve a finding', allow_abbrev=False)
    add_plan_id_arg(resolve_parser)
    add_hash_id_arg(resolve_parser)
    resolve_parser.add_argument(
        '--resolution', required=True, choices=RESOLUTIONS, dest='resolution', help='Resolution status'
    )
    resolve_parser.add_argument('--detail', help='Resolution detail')
    # The fix task that owns the fix. Accepted with ``--resolution fixed`` only; a
    # fixed finding resolved without it is an inline fix, which has no task.
    add_task_number_arg(resolve_parser, required=False)
    resolve_parser.set_defaults(func=cmd_resolve)

    # bulk-resolve — the producer-and-category bulk counterpart of ``resolve``.
    # ``--producer`` selects the finding's ``module`` field and ``--category`` its
    # ``rule`` field (for a build finding, the tool that filed it and the parser
    # category it filed it under). Both are optional at parse time so an empty
    # selector reaches the writer's own ``empty_selector`` refusal as a TOON error
    # rather than an argparse usage line: the refusal is the verb's contract, not
    # a usage detail.
    bulk_parser = subparsers.add_parser(
        'bulk-resolve',
        help='Resolve every pending finding of one producer and one category in a single call',
        allow_abbrev=False,
    )
    add_plan_id_arg(bulk_parser)
    bulk_parser.add_argument(
        '--producer',
        dest='producer',
        help="Producer that filed the finding (the finding's module field; e.g. the build tool name)",
    )
    bulk_parser.add_argument(
        '--category',
        dest='category',
        help="Category the producer filed the finding under (the finding's rule field; e.g. the parser category)",
    )
    bulk_parser.add_argument(
        '--type', choices=FINDING_TYPES, dest='type', help='Narrow the selection to one finding type'
    )
    bulk_parser.add_argument(
        '--resolution', required=True, choices=RESOLUTIONS, dest='resolution', help='Resolution status to write'
    )
    bulk_parser.add_argument('--detail', help='Resolution detail recorded on each resolved finding')
    bulk_parser.set_defaults(func=cmd_bulk_resolve)

    # stamp-fix-commit — record the commit a fix landed in on the fixed findings it
    # belongs to. Exactly one selector is required: a fix task selects every fixed
    # finding it owns, a hash id selects one finding (the form an inline fix uses,
    # since it has no task). Both are declared optional and the writer refuses
    # none-or-both with ``error: fix_stamp_selector_required``: an argparse
    # mutually-exclusive group would report the clash as ``argument --hash-id: …``,
    # which the TOON error translation reads as an invalid hash id.
    stamp_parser = subparsers.add_parser(
        'stamp-fix-commit',
        help='Stamp the commit that carries the fix onto fixed findings (by fix task, or by finding)',
        allow_abbrev=False,
    )
    add_plan_id_arg(stamp_parser)
    stamp_parser.add_argument(
        '--commit-sha', required=True, dest='commit_sha', help='Commit that carries the fix (7 to 40 hex characters)'
    )
    add_task_number_arg(stamp_parser, required=False)
    add_hash_id_arg(stamp_parser, required=False)
    stamp_parser.set_defaults(func=cmd_stamp_fix_commit)

    # stamp-pr — place an unplaced ``pr-comment`` finding: write the pull request it
    # was filed for as the first ``detail`` line (the producer's own shape). This is
    # the mutation of PROVENANCE only; a resolution changes a finding's disposition
    # and leaves its origin untouched.
    stamp_pr_parser = subparsers.add_parser(
        'stamp-pr',
        help='Stamp the pull request a stored pr-comment finding belongs to',
        allow_abbrev=False,
    )
    add_plan_id_arg(stamp_pr_parser)
    add_hash_id_arg(stamp_pr_parser)
    stamp_pr_parser.add_argument(
        '--pr-number',
        required=True,
        type=int,
        dest='pr_number',
        help="Pull request number to stamp as the finding detail's first line",
    )
    stamp_pr_parser.set_defaults(func=cmd_stamp_pr)

    # promote
    promote_parser = subparsers.add_parser('promote', help='Promote a finding', allow_abbrev=False)
    add_plan_id_arg(promote_parser)
    add_hash_id_arg(promote_parser)
    promote_parser.add_argument('--promoted-to', required=True, dest='promoted_to', help='Target ID or "architecture"')
    promote_parser.set_defaults(func=cmd_promote)

    # ingest — one batched validate_struct pass over quarantined raw_input free-text
    ingest_parser = subparsers.add_parser(
        'ingest',
        help='Batch-validate quarantined raw_input.{field} values and promote them to top-level',
        allow_abbrev=False,
    )
    add_plan_id_arg(ingest_parser)
    ingest_parser.set_defaults(func=cmd_ingest)

    # --- Q-Gate commands ---
    qgate_parser = subparsers.add_parser('qgate', help='Manage per-phase Q-Gate findings', allow_abbrev=False)
    qgate_sub = qgate_parser.add_subparsers(dest='action', required=True)

    # qgate add
    q_add_parser = qgate_sub.add_parser('add', help='Add a Q-Gate finding', allow_abbrev=False)
    add_plan_id_arg(q_add_parser)
    add_phase_arg(q_add_parser, choices=QGATE_PHASES)
    q_add_parser.add_argument('--source', required=True, choices=QGATE_SOURCES, help='Finding source')
    q_add_parser.add_argument('--type', required=True, choices=FINDING_TYPES, help='Finding type')
    q_add_parser.add_argument('--title', required=True, help='Short title')
    q_add_parser.add_argument('--detail', required=True, help='Detailed description')
    q_add_parser.add_argument('--file-path', help='File path (optional)')
    add_component_arg(q_add_parser, required=False)
    q_add_parser.add_argument('--severity', choices=SEVERITIES, help='Severity level')
    q_add_parser.add_argument('--iteration', type=int, help='Phase iteration number')
    q_add_parser.add_argument('--rule', help='Rule ID (folded into the content-discriminator dedup key)')
    q_add_parser.add_argument(
        '--reopen',
        action='store_true',
        dest='reopen',
        help=(
            'Opt-in to reopen a matched record whose resolution is fixed: the prior '
            'resolution, detail and timestamp move into history and the record returns '
            'to pending. Without the opt-in a fixed match is kept. An identical re-file '
            'of a taken_into_account record a loop-back round resolved by its rule key '
            '(resolution_source: rule) reopens on observation alone, with or without '
            'this flag; a taken_into_account record an operator Hold wrote is kept, and '
            'the result names why as not_reopened'
        ),
    )
    q_add_parser.add_argument(
        '--raw-input',
        action='append',
        dest='raw_input',
        metavar='FIELD=VALUE',
        help='Untrusted free-text to quarantine under raw_input.{field} (repeatable)',
    )
    q_add_parser.add_argument(
        '--raw-input-max-bytes',
        type=int,
        default=DEFAULT_RAW_INPUT_MAX_BYTES,
        dest='raw_input_max_bytes',
        help='Per-field byte cap for quarantined raw_input values (default 64 KiB)',
    )
    q_add_parser.set_defaults(func=cmd_qgate_add)

    # qgate query
    q_query_parser = qgate_sub.add_parser('list', help='List Q-Gate findings', allow_abbrev=False)
    add_plan_id_arg(q_query_parser)
    add_phase_arg(q_query_parser, choices=QGATE_PHASES)
    q_query_parser.add_argument('--resolution', choices=RESOLUTIONS, help='Filter by resolution')
    q_query_parser.add_argument('--source', choices=QGATE_SOURCES, help='Filter by source')
    q_query_parser.add_argument('--iteration', type=int, help='Filter by iteration')
    _add_any_checkout_arg(q_query_parser)
    q_query_parser.set_defaults(func=cmd_qgate_query)

    # qgate resolve
    q_resolve_parser = qgate_sub.add_parser('resolve', help='Resolve a Q-Gate finding', allow_abbrev=False)
    add_plan_id_arg(q_resolve_parser)
    add_hash_id_arg(q_resolve_parser)
    q_resolve_parser.add_argument(
        '--resolution', required=True, choices=RESOLUTIONS, dest='resolution', help='Resolution status'
    )
    add_phase_arg(q_resolve_parser, choices=QGATE_PHASES)
    q_resolve_parser.add_argument('--detail', help='Resolution detail')
    add_task_number_arg(q_resolve_parser, required=False)
    q_resolve_parser.set_defaults(func=cmd_qgate_resolve)

    # qgate resolve-evidenced
    q_resolve_ev_parser = qgate_sub.add_parser(
        'resolve-evidenced',
        help='Resolve pending Q-Gate findings whose file a landed fix touched (evidence-gated)',
        allow_abbrev=False,
    )
    add_plan_id_arg(q_resolve_ev_parser)
    add_phase_arg(q_resolve_ev_parser, choices=QGATE_PHASES)
    q_resolve_ev_parser.add_argument(
        '--changed-path',
        action='append',
        dest='changed_path',
        metavar='PATH',
        help='A file path a landed fix touched (repeatable) — the evidence gating resolution',
    )
    q_resolve_ev_parser.add_argument(
        '--evidence-sha',
        dest='evidence_sha',
        help='Commit SHA evidencing the landed fix (recorded in the resolution detail)',
    )
    q_resolve_ev_parser.set_defaults(func=cmd_qgate_resolve_evidenced)

    # qgate resolve-by-rule
    q_resolve_rule_parser = qgate_sub.add_parser(
        'resolve-by-rule',
        help='Resolve every pending Q-Gate finding of a phase that carries a given rule key',
        allow_abbrev=False,
    )
    add_plan_id_arg(q_resolve_rule_parser)
    add_phase_arg(q_resolve_rule_parser, choices=QGATE_PHASES)
    q_resolve_rule_parser.add_argument(
        '--rule', required=True, help='Rule key to match exactly; findings with another rule, or none, are untouched'
    )
    q_resolve_rule_parser.add_argument(
        '--resolution', required=True, choices=RESOLUTIONS, dest='resolution', help='Resolution status'
    )
    q_resolve_rule_parser.add_argument('--detail', required=True, help='Resolution detail recorded on each match')
    q_resolve_rule_parser.set_defaults(func=cmd_qgate_resolve_by_rule)

    # qgate clear
    q_clear_parser = qgate_sub.add_parser('clear', help='Clear Q-Gate findings for a phase', allow_abbrev=False)
    add_plan_id_arg(q_clear_parser)
    add_phase_arg(q_clear_parser, choices=QGATE_PHASES)
    q_clear_parser.set_defaults(func=cmd_qgate_clear)

    # --- Assessment commands ---
    assessment_parser = subparsers.add_parser('assessment', help='Manage component assessments', allow_abbrev=False)
    assessment_sub = assessment_parser.add_subparsers(dest='action', required=True)

    # assessment add
    a_add_parser = assessment_sub.add_parser('add', help='Add an assessment', allow_abbrev=False)
    add_plan_id_arg(a_add_parser)
    a_add_parser.add_argument('--file-path', required=True, dest='file_path', help='Path to assessed component')
    a_add_parser.add_argument('--certainty', required=True, choices=CERTAINTY_VALUES, help='Certainty value')
    a_add_parser.add_argument('--confidence', required=True, type=int, help='Confidence 0-100')
    a_add_parser.add_argument('--agent', help='Analysis agent name')
    a_add_parser.add_argument('--detail', help='Reasoning for assessment')
    a_add_parser.add_argument('--evidence', help='Supporting evidence')
    a_add_parser.set_defaults(func=cmd_assessment_add)

    # assessment list
    a_query_parser = assessment_sub.add_parser('list', help='List assessments', allow_abbrev=False)
    add_plan_id_arg(a_query_parser)
    a_query_parser.add_argument('--certainty', choices=CERTAINTY_VALUES, help='Filter by certainty')
    a_query_parser.add_argument('--min-confidence', type=int, help='Minimum confidence')
    a_query_parser.add_argument('--max-confidence', type=int, help='Maximum confidence')
    a_query_parser.add_argument('--file-pattern', help='Glob pattern for file_path')
    _add_any_checkout_arg(a_query_parser)
    a_query_parser.set_defaults(func=cmd_assessment_query)

    # assessment get
    a_get_parser = assessment_sub.add_parser('get', help='Get single assessment', allow_abbrev=False)
    add_plan_id_arg(a_get_parser)
    add_hash_id_arg(a_get_parser)
    _add_any_checkout_arg(a_get_parser)
    a_get_parser.set_defaults(func=cmd_assessment_get)

    # assessment clear
    a_clear_parser = assessment_sub.add_parser('clear', help='Clear assessments', allow_abbrev=False)
    add_plan_id_arg(a_clear_parser)
    a_clear_parser.add_argument('--agent', help='Only clear assessments from this agent')
    a_clear_parser.set_defaults(func=cmd_assessment_clear)

    args = parse_args_with_toon_errors(parser)

    if hasattr(args, 'func'):
        result = args.func(args)
        output_toon(result)
        return 0

    parser.print_help()
    return 1


if __name__ == '__main__':
    main()
