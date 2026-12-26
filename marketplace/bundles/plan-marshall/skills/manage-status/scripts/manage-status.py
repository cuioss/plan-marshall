#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Manage status.json files with phase tracking, metadata, and lifecycle operations.

Handles plan status storage (JSON), phase operations, metadata management,
plan discovery, phase transitions, archiving, and routing.
Storage: JSON format (.plan/local/plans/{plan_id}/status.json)
Output: TOON format for API responses

Usage:
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status create --plan-id EXAMPLE-PLAN --title "Title" --phases 1-init,2-refine,3-outline
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read --plan-id EXAMPLE-PLAN
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status set-phase --plan-id EXAMPLE-PLAN --phase 2-refine
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-phase --plan-id EXAMPLE-PLAN --phase 1-init --status done
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status progress --plan-id EXAMPLE-PLAN
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata --plan-id EXAMPLE-PLAN --set --field change_type --value feature
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata --plan-id EXAMPLE-PLAN --get --field change_type
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata --plan-id EXAMPLE-PLAN --set --append --field session_ids --value SESSION-ID
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-context --plan-id EXAMPLE-PLAN
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status list
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status census
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status transition --plan-id EXAMPLE-PLAN --completed 1-init
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status archive --plan-id EXAMPLE-PLAN
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status route --phase 1-init
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status get-routing-context --plan-id EXAMPLE-PLAN
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done --plan-id EXAMPLE-PLAN --phase 5-execute --step discovery --outcome done
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status assert-step-recorded --plan-id EXAMPLE-PLAN --phase 6-finalize --step ci-verify --require-terminal
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization grant --plan-id EXAMPLE-PLAN --kind barrier-ask-override --head 76c7200b6 --gap-class review-barrier-gap --granted-over "2 unhandled, unproven_bots=coderabbit" --reason "operator accepted the gap" --operator-answer "Merge anyway (record reason)" --override-label "Merge anyway (record reason)"
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization check --plan-id EXAMPLE-PLAN --head 76c7200b6 --gap-class review-barrier-gap
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt record --plan-id EXAMPLE-PLAN --phase 6-finalize --step create-pr --outcome failed --reason "post-dispatch guard: no terminal record"
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt record --plan-id EXAMPLE-PLAN --phase 6-finalize --step automatic-review --outcome halted --escalate-ask --option "Wait another 600s" --option "Defer merge" --reason "escalate_ask{reason: re_review_timeout}"
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt answer --plan-id EXAMPLE-PLAN --phase 6-finalize --step automatic-review --selected "Wait another 600s"
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status halt read --plan-id EXAMPLE-PLAN --phase 6-finalize --step create-pr
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back admit --plan-id EXAMPLE-PLAN --source automatic-review --ceiling 3
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back grant --plan-id EXAMPLE-PLAN --source automatic-review --rounds 1 --reason "one more review round for the last fix"
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back close --plan-id EXAMPLE-PLAN --step code-review --head 76c7200b6f1d2c3a4b5e6f708192a3b4c5d6e7f8 --rationale "operator accepted the two residual findings" --accept a3f2c1 --accept b4e3d2 --waive-refire pre-push-quality-gate
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status loop-back waive-refire --plan-id EXAMPLE-PLAN --step code-review --step functional-review --head 76c7200b6f1d2c3a4b5e6f708192a3b4c5d6e7f8 --rationale "the last commit only rewords a comment"
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status sibling-collision-check --plan-id EXAMPLE-PLAN
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status create --store orchestrator --plan-id example-epic --title "Epic"
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status update-field --plan-id example-epic --field resume_anchor --value "next action"
"""

import argparse

from _cmd_aggregate_confidence import cmd_aggregate_confidence
from _cmd_assert_step_recorded import cmd_assert_step_recorded
from _cmd_change_type_heuristic import cmd_change_type_heuristic
from _cmd_classification_validate import cmd_classification_validate
from _cmd_halt import (
    HALT_OUTCOMES,
    cmd_halt_answer,
    cmd_halt_read,
    cmd_halt_record,
)
from _cmd_lifecycle import (
    cmd_archive,
    cmd_create,
    cmd_delete_plan,
    cmd_transition,
    verify_blocks_transition,
)
from _cmd_loop_back import (
    FIX_CAUSE,
    LOOP_BACK_CAUSES,
    cmd_loop_back_admit,
    cmd_loop_back_close,
    cmd_loop_back_grant,
    cmd_loop_back_waive_refire,
)
from _cmd_mark_step import VALID_LOOP_BACK_TARGETS, cmd_mark_step_done
from _cmd_merge_authorization import (
    cmd_merge_authorization_check,
    cmd_merge_authorization_grant,
)
from _cmd_planning_lane import (
    cmd_planning_lane_escalate,
    cmd_planning_lane_route,
    cmd_scope_estimate_heuristic,
)
from _cmd_routing import cmd_get_routing_context, cmd_route, cmd_self_test
from _cmd_sibling_collision import cmd_sibling_collision
from _status_core import (
    ORCHESTRATOR_STORE,
    TITLE_TOKEN_OWNER_CLI,
    TITLE_TOKEN_OWNERS,
    TITLE_TOKEN_STATES,
    cmd_orchestrator_create,
    cmd_orchestrator_metadata,
    cmd_orchestrator_read,
    cmd_orchestrator_update_field,
)
from _status_query import (
    cmd_census,
    cmd_get_context,
    cmd_get_worktree_path,
    cmd_list,
    cmd_list_orphans,
    cmd_metadata,
    cmd_progress,
    cmd_read,
    cmd_set_phase,
    cmd_title_token,
    cmd_update_phase,
)
from _step_completion_marker import COMPLETION_MARKER_TEMPLATE
from file_ops import output_toon, safe_main
from input_validation import (
    add_field_arg,
    add_phase_arg,
    add_plan_id_arg,
    parse_args_with_toon_errors,
)


def _loop_back_target_type(value: str) -> str:
    """Custom argparse type for --loop-back-target.

    Normalises the input (lowercases) and validates against VALID_LOOP_BACK_TARGETS.
    Raises argparse.ArgumentTypeError with the canonical error message format that
    matches the API-layer guard's `invalid_loop_back_target` error code.
    """
    normalised = value.lower()
    if normalised not in VALID_LOOP_BACK_TARGETS:
        raise argparse.ArgumentTypeError(
            f'--loop-back-target must be one of {list(VALID_LOOP_BACK_TARGETS)}, got: {value}'
        )
    return normalised


@safe_main
def main() -> int:
    parser = argparse.ArgumentParser(
        description='Manage status.json files with phase tracking and metadata', allow_abbrev=False
    )
    subparsers = parser.add_subparsers(dest='command', required=True)

    # create
    create_parser = subparsers.add_parser('create', help='Create status.json', allow_abbrev=False)
    add_plan_id_arg(create_parser)
    create_parser.add_argument('--title', required=True, help='Plan title')
    create_parser.add_argument(
        '--phases',
        default=None,
        help=(
            'Comma-separated phase names (e.g., 1-init,2-refine,3-outline,4-plan,5-execute,6-finalize). '
            'Required for the default plans store; ignored for --store orchestrator '
            '(the kind=orchestrator schema carries a single three-value phase field).'
        ),
    )
    create_parser.add_argument(
        '--store',
        choices=['plans', 'orchestrator'],
        default='plans',
        help=(
            'Target store. plans (default) creates the plan status.json under '
            '.plan/local/plans/{plan_id}/; orchestrator creates a kind=orchestrator '
            'ledger (header status.json + resume_anchor.md) under the git-tracked '
            '.plan/orchestrator/{plan_id}/ tree.'
        ),
    )
    create_parser.add_argument('--force', action='store_true', help='Overwrite existing status')
    create_parser.add_argument(
        '--use-worktree',
        action='store_true',
        help=(
            'Mark the plan as running in an isolated git worktree. When set, '
            'only status.metadata.use_worktree is persisted at create; the '
            'feature branch (feature/{plan_id}) and the resolved worktree_path '
            'are derived and back-filled at phase-5-execute Step 2.5.'
        ),
    )
    create_parser.set_defaults(func=cmd_create)

    # read (get is an accepted alias for the same operation)
    read_parser = subparsers.add_parser('read', aliases=['get'], help='Read plan status', allow_abbrev=False)
    add_plan_id_arg(read_parser)
    read_parser.add_argument(
        '--store',
        choices=['plans', 'orchestrator'],
        default='plans',
        help='Target store (plans default; orchestrator reads the kind=orchestrator status.json).',
    )
    read_parser.set_defaults(func=cmd_read)

    # set-phase
    set_phase_parser = subparsers.add_parser('set-phase', help='Set current phase', allow_abbrev=False)
    add_plan_id_arg(set_phase_parser)
    add_phase_arg(set_phase_parser)
    set_phase_parser.set_defaults(func=cmd_set_phase)

    # update-phase
    update_phase_parser = subparsers.add_parser('update-phase', help='Update phase status', allow_abbrev=False)
    add_plan_id_arg(update_phase_parser)
    add_phase_arg(update_phase_parser)
    update_phase_parser.add_argument(
        '--status', required=True, choices=['pending', 'in_progress', 'done'], help='Phase status'
    )
    update_phase_parser.set_defaults(func=cmd_update_phase)

    # progress
    progress_parser = subparsers.add_parser('progress', help='Calculate progress', allow_abbrev=False)
    add_plan_id_arg(progress_parser)
    progress_parser.set_defaults(func=cmd_progress)

    # metadata
    metadata_parser = subparsers.add_parser('metadata', help='Get or set metadata fields', allow_abbrev=False)
    add_plan_id_arg(metadata_parser)
    metadata_parser.add_argument('--get', action='store_true', help='Get metadata field')
    metadata_parser.add_argument('--set', action='store_true', help='Set metadata field')
    add_field_arg(metadata_parser)
    metadata_parser.add_argument('--value', help='Metadata field value (required for --set)')
    metadata_parser.add_argument(
        '--append',
        action='store_true',
        help=(
            'Modifier for --set: append --value to the field as a LIST instead of '
            'replacing it. Idempotent (a value already present is not re-appended). '
            'Errors without writing when the field already holds a non-list.'
        ),
    )
    metadata_parser.add_argument(
        '--store',
        choices=['plans', 'orchestrator'],
        default='plans',
        help='Target store (plans default; orchestrator targets the kind=orchestrator status.json).',
    )
    metadata_parser.set_defaults(func=cmd_metadata)

    # update-field — orchestrator-store top-level field setter
    update_field_parser = subparsers.add_parser(
        'update-field',
        help='Update one field of a kind=orchestrator epic ledger (orchestrator store only)',
        description=(
            'Set one field of an orchestrator-store epic ledger: the header fields '
            'phase (init|orchestrating|closed) and workstreams (JSON-array --value), '
            'or resume_anchor (verbatim string, written to resume_anchor.md). The '
            'plan queue is not a field — it is written one row at a time through '
            '`orchestrator queue`, and plans is refused with invalid_field. A ledger '
            'still in the monolithic layout is refused with legacy_layout. The plans '
            'store has no generic field setter — plan status mutations go through the '
            'dedicated verbs (set-phase, update-phase, metadata, transition).'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    add_plan_id_arg(update_field_parser)
    add_field_arg(update_field_parser)
    update_field_parser.add_argument(
        '--value', required=True, help='New field value (JSON array for workstreams; verbatim for resume_anchor)'
    )
    update_field_parser.add_argument(
        '--store',
        choices=['orchestrator'],
        default='orchestrator',
        help='Target store (orchestrator only).',
    )
    update_field_parser.set_defaults(func=cmd_orchestrator_update_field)

    # title-token (set | clear)
    title_token_parser = subparsers.add_parser(
        'title-token',
        help='Set or clear the owner-scoped title_token record in status.json (no rendering)',
        description=(
            'Write or remove the structured {owner, state, set_at} title_token '
            'record in status.title_token. A set from any owner replaces the '
            'record wholesale (last writer wins); a clear is owner-scoped and '
            'succeeds only for the recorded owner or a stale record. '
            'manage-status performs NO rendering — the composition (glyph '
            'vocabulary + {icon} {body} assembly) lives in '
            'manage-terminal-title. This verb only persists the record so the '
            'per-target renderer can read it.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    title_token_subparsers = title_token_parser.add_subparsers(dest='token_verb', required=True)

    title_token_set_parser = title_token_subparsers.add_parser(
        'set',
        help='Write the {owner, state, set_at} record into status.title_token',
        allow_abbrev=False,
    )
    add_plan_id_arg(title_token_set_parser)
    title_token_set_parser.add_argument(
        '--state',
        required=True,
        choices=sorted(TITLE_TOKEN_STATES),
        help='Title-token state to persist into status.title_token.',
    )
    title_token_set_parser.add_argument(
        '--owner',
        default=TITLE_TOKEN_OWNER_CLI,
        choices=sorted(TITLE_TOKEN_OWNERS),
        help='Writer that owns the token. Only this owner may later clear it.',
    )
    title_token_set_parser.set_defaults(func=cmd_title_token)

    title_token_clear_parser = title_token_subparsers.add_parser(
        'clear',
        help='Remove status.title_token when owned by --owner or stale (idempotent)',
        allow_abbrev=False,
    )
    add_plan_id_arg(title_token_clear_parser)
    title_token_clear_parser.add_argument(
        '--owner',
        default=TITLE_TOKEN_OWNER_CLI,
        choices=sorted(TITLE_TOKEN_OWNERS),
        help='Writer requesting the clear. A foreign-owned live token is not cleared.',
    )
    title_token_clear_parser.set_defaults(func=cmd_title_token)

    # get-context
    get_context_parser = subparsers.add_parser('get-context', help='Get combined status context', allow_abbrev=False)
    add_plan_id_arg(get_context_parser)
    get_context_parser.set_defaults(func=cmd_get_context)

    # get-worktree-path
    get_worktree_path_parser = subparsers.add_parser(
        'get-worktree-path',
        help='Resolve the persisted worktree path for a plan (returns empty when use_worktree==false)',
        allow_abbrev=False,
    )
    add_plan_id_arg(get_worktree_path_parser)
    get_worktree_path_parser.set_defaults(func=cmd_get_worktree_path)

    # list
    list_parser = subparsers.add_parser('list', help='Discover all plans', allow_abbrev=False)
    list_parser.add_argument('--filter', help='Filter by phases (comma-separated)')
    list_parser.set_defaults(func=cmd_list)

    # list-orphans
    list_orphans_parser = subparsers.add_parser(
        'list-orphans',
        help=(
            'Discover orphan plan directories — entries under .plan/local/plans/ with no readable '
            'status.json. Inverse of `list`; the archived-plans directory is excluded.'
        ),
        allow_abbrev=False,
    )
    list_orphans_parser.set_defaults(func=cmd_list_orphans)

    # census
    census_parser = subparsers.add_parser(
        'census',
        help='Per-cohort main-anchored plan census (read-only, store-wide — declares no --plan-id)',
        description=(
            'Count every plan store SEPARATELY from the main checkout, whatever the '
            "caller's cwd, and name any store that could not be read. Resolves each "
            'cohort — live (plans), worktree-resident (worktrees/{wt}/.plan/local/plans) '
            'and archived (archived-plans) — through the main-anchored resolver, so a '
            'phase-5+ caller pinned into a worktree gets the same answer a main-checkout '
            'caller does. Each cohort row carries its own coverage '
            '(complete | partial | unevaluated) and ONLY the counts that coverage '
            'justifies: an unevaluated cohort publishes NO population, open_phase_count '
            'or unreadable_count at all, because a zero from a store nobody looked at is '
            'indistinguishable from a verified empty one. Store-wide by construction, so '
            'it declares no --plan-id. Writes nothing.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    census_parser.set_defaults(func=cmd_census)

    # transition
    transition_parser = subparsers.add_parser('transition', help='Transition to next phase', allow_abbrev=False)
    add_plan_id_arg(transition_parser)
    transition_parser.add_argument('--completed', required=True, help='Completed phase')
    transition_parser.add_argument(
        '--allow-bare-transition',
        action='store_true',
        help=(
            'Record an explicit exemption for a legitimately artifact-free '
            '2-refine / 3-outline / 4-plan transition. Requires --bare-reason. '
            'Persisted to status.metadata.phase_exemptions and decision-logged.'
        ),
    )
    transition_parser.add_argument(
        '--bare-reason',
        default=None,
        help=('Human-readable reason for a bare-transition exemption (required with --allow-bare-transition).'),
    )
    transition_parser.set_defaults(func=cmd_transition)

    # archive
    archive_parser = subparsers.add_parser('archive', help='Archive completed plan', allow_abbrev=False)
    add_plan_id_arg(archive_parser)
    archive_parser.add_argument('--dry-run', action='store_true', help='Show what would be done')
    archive_parser.add_argument(
        '--reason',
        default=None,
        help=(
            'Optional structured reason string recorded alongside the archive '
            '(e.g., low_confidence, dangling_worktree, orphan_directory). '
            'Persisted to status.metadata.archived_reason before the plan '
            'directory is moved into the archive. An empty or whitespace-only '
            'reason is refused with error: invalid_archive_reason. The one '
            'completion-asserting reason, the literal normal_completion (compared '
            'stripped and case-insensitively), is gated exactly like an absent '
            'one: the archive is refused while 6-finalize is open with an '
            'actionable finding pending. No other reason is gated, whatever its '
            'wording: every other reason is exempt from that refusal but still reported: '
            'the result carries findings_gate: exempted_by_reason and '
            'pending_actionable_count, and one WARNING decision-log line is '
            'written. Referenced by plan-doctor Rule stuck-low-confidence-archive '
            'as the canonical remediation flag. When omitted, the archived '
            'status.json simply lacks the archived_reason field — no schema '
            'migration is required.'
        ),
    )
    archive_parser.set_defaults(func=cmd_archive)

    # route
    route_parser = subparsers.add_parser('route', help='Get skill for phase', allow_abbrev=False)
    add_phase_arg(route_parser)
    route_parser.set_defaults(func=cmd_route)

    # get-routing-context
    routing_context_parser = subparsers.add_parser(
        'get-routing-context',
        help='Get combined routing context (phase, skill, progress)',
        allow_abbrev=False,
    )
    add_plan_id_arg(routing_context_parser)
    routing_context_parser.set_defaults(func=cmd_get_routing_context)

    # delete-plan
    delete_plan_parser = subparsers.add_parser('delete-plan', help='Delete entire plan directory', allow_abbrev=False)
    add_plan_id_arg(delete_plan_parser)
    delete_plan_parser.add_argument(
        '--no-restore-lessons',
        dest='no_restore_lessons',
        action='store_true',
        help=(
            'Skip the default auto-restore of any lesson-{id}.md file inside the plan '
            'directory back to .plan/local/lessons-learned/ before deletion. Use only '
            'when the caller deliberately wants the moved lesson to be discarded.'
        ),
    )
    delete_plan_parser.set_defaults(func=cmd_delete_plan)

    # mark-step-done
    mark_step_parser = subparsers.add_parser(
        'mark-step-done',
        help='Mark a phase step outcome in status.metadata.phase_steps',
        allow_abbrev=False,
    )
    add_plan_id_arg(mark_step_parser)
    add_phase_arg(mark_step_parser)
    mark_step_parser.add_argument(
        '--step',
        required=True,
        help='Step identifier within the phase. For a 6-finalize step this must name a member of the composed manifest phase_6.steps roster (the CLOSED yield-name set) — any other name is refused with unknown_yield_name and nothing is written. Other phases carry no centrally composed roster and are recorded without a membership check.',
    )
    mark_step_parser.add_argument(
        '--outcome',
        required=True,
        choices=['done', 'skipped', 'loop_back', 'failed'],
        help=(
            'Step outcome. ``done`` and ``skipped`` are terminal markers (dispatcher will not re-fire). '
            '``loop_back`` records a loop-back iteration: dispatcher will re-fire the step on next phase entry '
            '(treat as no record - dispatch as fresh run). '
            '``failed`` records that the step aborted with an error (e.g., graceful timeout degradation); '
            'the dispatcher will retry the step on next phase entry.'
        ),
    )
    mark_step_parser.add_argument(
        '--force',
        action='store_true',
        help=(
            'Admit an outcome change the unforced transition table refuses. A retry or '
            're-fire needs no flag: failed to any outcome, loop_back to any outcome, '
            'done to failed and done to loop_back are recorded without it. The flag is '
            'still needed for two things: a transition outside that table (done to '
            'skipped, or skipped to any other outcome), and migrating a legacy '
            'bare-string entry to the dict shape. The table is '
            '_TRANSITIONS_LEGAL_WITHOUT_FORCE in _cmd_mark_step.py.'
        ),
    )
    mark_step_parser.add_argument(
        '--display-detail',
        default=None,
        help='One-line user-facing detail string describing the step outcome (required for phase-6-finalize steps). This is the progress channel: it must carry actual progress, so a bare control token (done, skipped, loop_back, or failed) is refused with display_detail_is_control_token and nothing is written. Control intent rides --outcome / --loop-back-target.',
    )
    mark_step_parser.add_argument(
        '--head-at-completion',
        default=None,
        help=(
            'Optional git SHA captured at step completion. Persisted alongside outcome and '
            'display_detail; consulted by resumable phase dispatchers (e.g., phase-6-finalize '
            'pre-push-quality-gate) to decide whether to skip or re-fire after the worktree HEAD '
            'has advanced.'
        ),
    )
    mark_step_parser.add_argument(
        '--loop-back-target',
        default=None,
        type=_loop_back_target_type,
        help=(
            'Loop-back target phase. REQUIRED when --outcome=loop_back, must be one of '
            '5-execute (full phase rollback for fix-task-required dispositions: FIX with '
            'fix_tasks_created > 0, overflow_deferred > 0) or 6-finalize (inline replay '
            'for inline-fixable dispositions: SUPPRESS, narrow-rationale ACCEPT, single-'
            'annotation FIX). Persisted in the step outcome record alongside display_detail '
            'and head_at_completion. The phase-6-finalize loop-back continuation hook reads '
            'this field to decide between full-phase rollback (re-dispatch phase-5-execute) '
            'and inline replay (re-fire the loop-back-marked step from the resumable '
            're-entry check). Forbidden when --outcome != loop_back.'
        ),
    )
    mark_step_parser.add_argument(
        '--loop-back-cause',
        dest='loop_back_cause',
        default=None,
        choices=LOOP_BACK_CAUSES,
        help=(
            'What the round is FOR: fix (the default when omitted) is an ordinary '
            "fix-and-recheck round and is spent from the source's own loop-back "
            'budget; await is a round that only waits on an external quota (a '
            'refused-awaitable bot return, or a rate-window loop-back) and is spent '
            "from the source's separate wait budget. Persisted beside "
            'loop_back_target; the phase-6-finalize loop-back continuation hook reads '
            'it to select the budget and its ceiling. Forbidden when '
            '--outcome != loop_back.'
        ),
    )
    mark_step_parser.add_argument(
        '--fact',
        action='append',
        default=None,
        metavar='KEY=VALUE',
        dest='fact',
        help=(
            'Record a structured per-step fact. Repeatable — each occurrence contributes one '
            'KEY=VALUE pair, and the accumulated pairs are persisted as a single facts dict on '
            'the step record. The keys a step may record are declared by its records_facts '
            'frontmatter obligation (see extension-api/standards/ext-point-finalize-step.md '
            'and the honest-subset reconciliation rule there): a call site records only the '
            'facts its path actually has. Optional — omitting --fact entirely writes the '
            'historical record shape with no facts key.'
        ),
    )
    mark_step_parser.add_argument(
        '--no-completion-log',
        action='store_true',
        help=(
            f'Suppress the fused "{COMPLETION_MARKER_TEMPLATE}" work-log line this call '
            'would otherwise emit for a phase-6-finalize step (see _cmd_mark_step.py). '
            'The shape is quoted from the shared marker constant the producer formats '
            'from, so this text cannot describe a line that is no longer emitted. Pass it '
            'ONLY on a call that RE-STAMPS an already-emitted step outcome — the '
            'phase-6-finalize item-5f head_at_completion re-stamp — so the completion line '
            'is emitted exactly once per step rather than once per mark-step-done call. A '
            'first terminal recording never passes it (the item-7a merge-anyway resolution '
            "is the escalate-ask step's first and only terminal write, so it MUST emit)."
        ),
    )
    mark_step_parser.add_argument(
        '--build-verdict-override',
        default=None,
        metavar='REASON',
        help=(
            'Explicit operator override of a refused build verdict. A completion claim (done or '
            'skipped) on a build-gated phase-6 step is refused unless the change-ledger build row '
            'for the current tree carries status: success (see _cmd_mark_step.py); an unreadable '
            'ledger, an absent row, an unreadable or hashless row, an other-tree row, an '
            'underivable build-evidence set and a non-success status are each refused with their '
            'own error code. This flag admits the write and records the override on the step entry '
            'as build_verdict_override {reason, refused, worktree_sha, build_status, '
            'operator_answer, answered_at}. It is recorded only when it actually waived a '
            'refusal — over a green verdict there is nothing to override and nothing is recorded. '
            'The reason is required and must be non-empty, AND the override is admitted only '
            "beside a RECORDED operator answer on this step's answered escalation: record it with "
            '`halt record --escalate-ask --option "Override the build verdict (record reason)"` and '
            '`halt answer --selected ...` first. A published label typed on the command line is not '
            'a selection, so a reason alone is refused.'
        ),
    )
    mark_step_parser.add_argument(
        '--operator-answer',
        default=None,
        metavar='ANSWER',
        help=(
            'OPTIONAL corroboration beside --build-verdict-override: the recorded selection the '
            "caller believes the operator made. It is not the provenance — the halt's recorded "
            'answer is. When supplied it must be paired with --override-label and both must name '
            'the recorded selection after whitespace/case normalization.'
        ),
    )
    mark_step_parser.add_argument(
        '--override-label',
        default=None,
        metavar='LABEL',
        help=(
            'OPTIONAL corroboration beside --build-verdict-override: the option label the operator '
            "was shown. Paired with --operator-answer; both must equal the halt's recorded "
            'selection after normalization.'
        ),
    )
    mark_step_parser.set_defaults(func=cmd_mark_step_done)

    # assert-step-recorded — read-only post-dispatch guard over phase_steps.
    assert_step_parser = subparsers.add_parser(
        'assert-step-recorded',
        help='Assert a phase step has a terminal record in status.metadata.phase_steps (read-only)',
        description=(
            'Read-only verdict over status.metadata.phase_steps[phase][step]: '
            'reports recorded=true iff a dict entry with a terminal outcome in '
            '{done, skipped, loop_back, failed} exists. The phase-6-finalize '
            'dispatcher calls this after every dispatched-step return to detect '
            'the silent gap where a step returns status: success but skips its '
            'mandated mark-step-done side-effect. With --require-terminal, a '
            'missing terminal record is escalated to status: error, '
            'error: step_record_missing so the dispatcher gets a branchable '
            'verdict, and the verdict carries reportable finding fields '
            '(finding_type missing-yield, finding_severity, finding_title, '
            'finding_detail) so the absent yield can be filed to the Q-Gate '
            'findings store. With --min-firing-count N, a matched record '
            'below firing N fails the same way, so a re-fired step that '
            'returned without marking cannot hide behind its prior firing '
            'record. Performs zero writes to status.json.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    add_plan_id_arg(assert_step_parser)
    add_phase_arg(assert_step_parser)
    assert_step_parser.add_argument('--step', required=True, help='Step identifier within the phase')
    assert_step_parser.add_argument(
        '--require-terminal',
        dest='require_terminal',
        action='store_true',
        help=(
            'Escalate a missing terminal record to status: error, '
            'error: step_record_missing instead of returning recorded: false.'
        ),
    )
    assert_step_parser.add_argument(
        '--min-firing-count',
        dest='min_firing_count',
        type=int,
        default=None,
        help=(
            'Guard against a stale prior-firing record: a matched terminal '
            'record counts as recorded only when its firing_count reaches '
            'this floor (records without the field count as firing 1). '
            'Below the floor the verdict is step_record_missing naming the '
            'expected vs observed firing. Omit for the legacy existence check.'
        ),
    )
    assert_step_parser.set_defaults(func=cmd_assert_step_recorded)

    # merge-authorization (grant | check)
    merge_authorization_parser = subparsers.add_parser(
        'merge-authorization',
        help='Grant or check a HEAD-bound merge authorization in status.metadata.merge_authorizations',
        description=(
            'Bind a merge-gate authorization to the HEAD it was granted against AND '
            'to the gap class it was granted over. '
            "'grant' persists merge_authorizations[kind] = {head, gap_class, "
            'granted_over, reason, granted_at}; a re-grant at a new HEAD overwrites '
            'the record, and that overwrite IS the sanctioned re-seek (there is no '
            "revoke verb). 'check' takes no --kind — the caller asks one question "
            "('is there an admissible authorization for the gap I am reporting'), so "
            'the verb returns every record with a HEAD verdict (valid when '
            'record.head equals --head, lapsed otherwise) AND an admissibility '
            'verdict (valid AND record.gap_class equals --gap-class), plus '
            'authorized_kinds, lapsed_kinds, admissible_kinds, inadmissible_kinds, '
            'any_authorized and any_admissible. HEAD-validity alone is not '
            'authorization: several kinds are granted at earlier sites at the SAME '
            'HEAD over a DIFFERENT gap, so admissibility narrows the routing while '
            'every record stays in the report. An empty store returns both '
            'aggregates false with empty lists — fail-closed; absent is never '
            'collapsed into valid, and a record with no gap_class matches no class.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    merge_authorization_subparsers = merge_authorization_parser.add_subparsers(
        dest='merge_authorization_verb', required=True
    )

    merge_authorization_grant_parser = merge_authorization_subparsers.add_parser(
        'grant',
        help='Persist a HEAD-bound authorization record (a re-grant overwrites)',
        allow_abbrev=False,
    )
    add_plan_id_arg(merge_authorization_grant_parser)
    merge_authorization_grant_parser.add_argument(
        '--kind',
        required=True,
        help=(
            'Authorization kind (e.g. barrier-ask-override, pre-merge-consent, '
            'red-ci-override, rereview-timeout-override). The membership is declared '
            'by the Merge-Authorization Roster in phase-6-finalize/standards/'
            'branch-cleanup.md, not by this parser.'
        ),
    )
    merge_authorization_grant_parser.add_argument(
        '--head', required=True, help='Git SHA the authorization is granted against.'
    )
    merge_authorization_grant_parser.add_argument(
        '--gap-class',
        dest='gap_class',
        required=True,
        help=(
            'The gap class this ruling authorizes past — the machine token naming '
            'WHICH gate the operator was answering (e.g. review-barrier-gap, '
            'merge-action, red-ci-gate, rereview-timeout). Each roster row declares '
            "the token its site must pass via its 'authorizes:' claim. Routing "
            'compares this token; --granted-over carries the same fact as prose for '
            'a human reader and is never compared.'
        ),
    )
    merge_authorization_grant_parser.add_argument(
        '--granted-over',
        dest='granted_over',
        required=True,
        help=(
            'What the authorization was granted over — the gap as the granting site '
            'saw it (e.g. the pending count and the unproven_bots list). Persisted '
            'verbatim so a later reader can re-evaluate the ruling against a later delta.'
        ),
    )
    merge_authorization_grant_parser.add_argument(
        '--reason', required=True, help="The operator's (or policy's) stated reason."
    )
    merge_authorization_grant_parser.add_argument(
        '--operator-answer',
        dest='operator_answer',
        default=None,
        help=(
            "The operator's answer VERBATIM, as the question offered it. Supplying it makes "
            'the grant refuse unless the answer is the override option, so free text is never '
            'minted into an authorization.'
        ),
    )
    merge_authorization_grant_parser.add_argument(
        '--override-label',
        dest='override_label',
        default=None,
        help=(
            'The override option label the operator was offered. Required whenever '
            '--operator-answer is supplied; compared after whitespace/case normalisation.'
        ),
    )
    merge_authorization_grant_parser.add_argument(
        '--covered-finding-ids',
        dest='covered_finding_ids',
        default=None,
        help=(
            'Comma-separated foreign finding ids this grant covers. A review-barrier gap '
            'grant must name every unanswered foreign finding it is meant to cover; the '
            'pre-merge barrier requires that coverage before admitting a merge.'
        ),
    )
    merge_authorization_grant_parser.set_defaults(func=cmd_merge_authorization_grant)

    merge_authorization_check_parser = merge_authorization_subparsers.add_parser(
        'check',
        help="Return each record's HEAD verdict and its admissibility for the caller's gap",
        allow_abbrev=False,
    )
    add_plan_id_arg(merge_authorization_check_parser)
    merge_authorization_check_parser.add_argument(
        '--head',
        required=True,
        help=(
            'The HEAD the caller is about to merge. Every record whose head differs '
            'is lapsed. There is deliberately no --kind filter: a per-kind check '
            'would let one valid authorization mask a lapsed sibling.'
        ),
    )
    merge_authorization_check_parser.add_argument(
        '--gap-class',
        dest='gap_class',
        required=True,
        help=(
            'The gap class the CALLER is reporting. A record is admissible only when '
            'it is valid at --head AND was granted over this same class. Required, '
            'so no caller can fall back to routing on HEAD-validity alone — several '
            'kinds are granted at earlier sites at the same HEAD over a different '
            'gap. Every record is still reported regardless of class; this narrows '
            'the routing, never the report.'
        ),
    )
    merge_authorization_check_parser.add_argument(
        '--require-covered-finding-ids',
        dest='require_covered_finding_ids',
        default=None,
        help=(
            'Comma-separated foreign finding ids the caller is reporting as unanswered. A '
            'record is admissible only when it covers EVERY one of them, so a grant made '
            'over some other set cannot admit a merge the operator never saw. Omitted or '
            'empty leaves the class-only reading.'
        ),
    )
    merge_authorization_check_parser.set_defaults(func=cmd_merge_authorization_check)

    # halt (record | answer | read) — the persisted stop state of a phase step.
    halt_parser = subparsers.add_parser(
        'halt',
        help="Record, answer or read a step's halt state in status.metadata.halts",
        description=(
            'The persisted HALT state of a phase step, beside phase_steps and '
            'deliberately not inside it: a halt is why a step stopped and what may '
            'follow, while phase_steps is the roster the phase_steps_complete '
            "handshake counts. 'record' is written by a dispatch guard or step gate "
            'when a step ends without a completion (outcome failed|halted); a new '
            'record replaces the previous one, so a re-halt is a fresh, unanswered '
            "stop. 'answer' records the option the operator selected on a halt that "
            'raised an escalate_ask, and refuses a halt that raised none — an answer '
            "to a question nobody asked would record consent nobody gave. 'read' "
            'reports one record or every record in the plan (read-only) and says, per '
            'record, whether its escalation is still unanswered. That unanswered '
            'state is also what mark-step-done refuses: a done or skipped resolution '
            'recorded over an unanswered escalate_ask returns escalation_unanswered '
            'and writes nothing. Every verb exits 0 on every verdict — the verdict '
            'travels in the TOON.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    halt_subparsers = halt_parser.add_subparsers(dest='halt_verb', required=True)

    halt_record_parser = halt_subparsers.add_parser(
        'record',
        help="Persist a step's halt (replaces any previous halt for that step)",
        allow_abbrev=False,
    )
    add_plan_id_arg(halt_record_parser)
    add_phase_arg(halt_record_parser)
    halt_record_parser.add_argument('--step', required=True, help='Step identifier within the phase')
    halt_record_parser.add_argument(
        '--outcome',
        required=True,
        choices=list(HALT_OUTCOMES),
        help=(
            'failed = the step ended without a completion and produced a phase-steps '
            'record; halted = the step stopped without recording any outcome (an '
            'escalate_ask return, a harness cancellation). Not the step-outcome '
            'vocabulary: halted is not a mark-step-done outcome.'
        ),
    )
    halt_record_parser.add_argument(
        '--reason',
        required=True,
        help='Why the step stopped. Required and non-empty: a halt nobody can explain is indistinguishable from a skip.',
    )
    halt_record_parser.add_argument(
        '--escalate-ask',
        dest='escalate_ask',
        action='store_true',
        help=(
            'The halt handed the decision to the operator. Until an operator answer is '
            'recorded with `halt answer`, every resolution recorded over this halt is '
            'refused and the step may only continue through an operator question. Requires '
            'at least one --option.'
        ),
    )
    halt_record_parser.add_argument(
        '--option',
        action='append',
        default=None,
        metavar='LABEL',
        help=(
            'Repeatable: one option the operator will be offered. Required with --escalate-ask '
            'and recorded on the halt, so `halt answer --selected` can match the operator\u2019s '
            'choice against the options that were actually shown.'
        ),
    )
    halt_record_parser.add_argument(
        '--replace-escalation',
        dest='replace_escalation',
        action='store_true',
        help=(
            'Replace an existing halt whose operator escalation is still unanswered. Refused '
            'without it (escalation_open), because replacing that record erases a decision the '
            'operator has not made yet.'
        ),
    )
    halt_record_parser.set_defaults(func=cmd_halt_record)

    halt_answer_parser = halt_subparsers.add_parser(
        'answer',
        help="Record the operator's selected option on an escalated halt",
        allow_abbrev=False,
    )
    add_plan_id_arg(halt_answer_parser)
    add_phase_arg(halt_answer_parser)
    halt_answer_parser.add_argument('--step', required=True, help='Step identifier within the phase')
    halt_answer_parser.add_argument(
        '--selected',
        required=True,
        help=(
            'The option label the operator selected, verbatim. Matched against the labels the '
            'halt recorded as offered; a label that was never offered (a paraphrase, a '
            'free-text "ok") is refused with selected_not_offered and nothing is written.'
        ),
    )
    halt_answer_parser.set_defaults(func=cmd_halt_answer)

    halt_read_parser = halt_subparsers.add_parser(
        'read',
        help='Report one halt record or every record in the plan (read-only)',
        allow_abbrev=False,
    )
    add_plan_id_arg(halt_read_parser)
    add_phase_arg(halt_read_parser, required=False)
    halt_read_parser.add_argument(
        '--step',
        default=None,
        help='Step identifier; supplied together with --phase, omitted for a full read.',
    )
    halt_read_parser.set_defaults(func=cmd_halt_read)

    # loop-back (admit | grant | close | waive-refire)
    loop_back_parser = subparsers.add_parser(
        'loop-back',
        help=(
            'Budget finalize loop-back rounds per requesting source and cause in '
            'status.metadata.loop_back_budgets, close a step on named findings, or '
            'waive the re-fire of completed steps'
        ),
        description=(
            'Budget finalize loop-back rounds PER REQUESTING SOURCE AND CAUSE, so one '
            'source cannot spend the rounds another never used, and waiting on an '
            'external quota cannot spend the rounds a source holds for fixing. The '
            'store is loop_back_budgets[budget_key] = {spent, granted}, where '
            'budget_key is the source for a fix round and {source}#await for a wait '
            'round; a budget key with no entry has spent and been granted nothing. '
            "'admit' is the admission gate: it "
            'admits the next round when spent + 1 <= ceiling + granted, persists '
            'the increment in the same call, and returns admitted, source, cause, '
            'iteration and effective_ceiling. A refusal returns admitted: false '
            'with the same fields and writes nothing. The retired scalar '
            'loop_back_iteration is never read: a status still carrying it is '
            "attributed to no source, and every source starts at zero. 'grant' is "
            'the one way past a refusal: it adds rounds to a named source budget '
            'and '
            'appends a grant record (rounds, reason, granted_by, granted_at, '
            'spent_at_grant) to that budget; a blank reason or fewer than one '
            "round is refused and writes nothing. 'close' is the other way forward: "
            'it ends the loop instead of extending it, recording a finalize step '
            'done on named residual findings as an operator override '
            "(may_close=operator_override), and touches no budget. 'waive-refire' "
            "records the operator's waiver on steps completed at an earlier HEAD, "
            'closing nothing and touching no budget. Every verb '
            'exits 0 on every verdict — the verdict travels in the TOON.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    loop_back_subparsers = loop_back_parser.add_subparsers(dest='loop_back_verb', required=True)

    loop_back_admit_parser = loop_back_subparsers.add_parser(
        'admit',
        help="Admit or refuse the next loop-back round against the source's own budget",
        allow_abbrev=False,
    )
    add_plan_id_arg(loop_back_admit_parser)
    loop_back_admit_parser.add_argument(
        '--source',
        required=True,
        help=(
            'The requesting source whose budget is spent — the finalize step_ref '
            'that recorded the loop_back outcome, or the fixed name the dispatcher '
            'passes for its own unified triage. Any non-empty token is accepted and '
            'none is checked against the step roster, so a mistyped source gets a '
            "budget of its own; the reserved '#' delimiter is refused, because it "
            'introduces the wait-budget key.'
        ),
    )
    loop_back_admit_parser.add_argument(
        '--ceiling',
        required=True,
        type=int,
        help=(
            'The configured number of loop-back rounds each requesting source may '
            'spend for this cause: plan.phase-6-finalize.max_iterations for a fix '
            'round, plan.phase-6-finalize.max_wait_iterations for a wait round. The '
            'effective ceiling is this value plus the rounds already granted to the '
            'source.'
        ),
    )
    loop_back_admit_parser.add_argument(
        '--cause',
        default=FIX_CAUSE,
        choices=LOOP_BACK_CAUSES,
        help=(
            'What the round is FOR, which selects the budget it is spent from: fix '
            "(default) is an ordinary fix-and-recheck round and spends the source's "
            'own count; await is a round that only waits on an external quota (a '
            'refused-awaitable return, or a rate-window loop-back) and spends the '
            "source's separate wait count, stored at '{source}#await'. An omitted "
            'cause reads as fix, so every caller that predates causes keeps its '
            'budget.'
        ),
    )
    loop_back_admit_parser.set_defaults(func=cmd_loop_back_admit)

    loop_back_grant_parser = loop_back_subparsers.add_parser(
        'grant',
        help="Add rounds to one source's budget and record who granted them and why",
        allow_abbrev=False,
    )
    add_plan_id_arg(loop_back_grant_parser)
    loop_back_grant_parser.add_argument(
        '--source',
        required=True,
        help=(
            'The source whose budget is extended — the ORIGINAL source a refused '
            'admit was called with (the step_ref or triage name), not the budget '
            "key its `source` field returned; that key already carries the '#await' "
            'suffix for a wait round. A grant to one source never admits another.'
        ),
    )
    loop_back_grant_parser.add_argument(
        '--rounds',
        type=int,
        default=1,
        help='How many rounds to add to the granted total of the source. At least one; defaults to one.',
    )
    loop_back_grant_parser.add_argument(
        '--reason',
        required=True,
        help=(
            'Why the rounds are granted. Persisted on the grant record; a blank '
            'reason is refused with blank_reason and nothing is written.'
        ),
    )
    loop_back_grant_parser.add_argument(
        '--granted-by',
        dest='granted_by',
        default='operator',
        help='Who granted the rounds. Persisted on the grant record; defaults to operator.',
    )
    loop_back_grant_parser.add_argument(
        '--cause',
        default=FIX_CAUSE,
        choices=LOOP_BACK_CAUSES,
        help=(
            "Which of the source's two budgets the grant extends: fix (default) is "
            "the fix-and-recheck count, await is the wait count at '{source}#await'. "
            'A grant must name the same cause the refused admit named, or it extends '
            'a budget that was not the one refused.'
        ),
    )
    loop_back_grant_parser.set_defaults(func=cmd_loop_back_grant)

    loop_back_close_parser = loop_back_subparsers.add_parser(
        'close',
        help='Close a finalize step on named residual findings, recorded as an operator override',
        description=(
            'Record a 6-finalize step done at --head as an operator override, on the '
            'findings the operator names. Everything is validated before the first '
            'write: a blank --rationale, a --head that is not a full SHA, an --accept '
            'hash id that is not a pending finding of the 6-finalize Q-Gate store, or '
            'a --waive-refire step with no done record refuses the call and writes '
            'nothing. Then, in order: the step is recorded done with the facts '
            'may_close=operator_override, acceptance=operator_override and '
            'work_performed=true; exactly the named findings are resolved accepted '
            "with the rationale; the step's own pending state findings (rule key "
            "'{step}-state') are resolved; and each --waive-refire step's done record "
            'gains a refire_waiver {head, basis} that holds for --head alone.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    add_plan_id_arg(loop_back_close_parser)
    loop_back_close_parser.add_argument(
        '--step',
        required=True,
        help='The 6-finalize step being closed — a member of the composed manifest phase_6.steps roster.',
    )
    loop_back_close_parser.add_argument(
        '--head',
        required=True,
        help=(
            'The closing HEAD as a full commit SHA, resolved with git rev-parse HEAD. '
            'An abbreviation is refused with invalid_head and nothing is written.'
        ),
    )
    loop_back_close_parser.add_argument(
        '--rationale',
        required=True,
        help=(
            "The operator's reason for closing on these findings. Persisted as the "
            'resolution detail of every accepted finding; a blank rationale is '
            'refused with blank_rationale and nothing is written.'
        ),
    )
    loop_back_close_parser.add_argument(
        '--accept',
        action='append',
        default=None,
        metavar='HASH_ID',
        help=(
            'Hash id of a pending 6-finalize Q-Gate finding the operator accepts. '
            'Repeatable; may be omitted. An id that is not pending refuses the whole '
            'call with finding_not_pending.'
        ),
    )
    loop_back_close_parser.add_argument(
        '--waive-refire',
        dest='waive_refire',
        action='append',
        default=None,
        metavar='STEP',
        help=(
            'A head-dependent step whose re-fire at --head is waived. Repeatable; may '
            'be omitted. The step must already hold a done record, which keeps its '
            'outcome and its own head_at_completion.'
        ),
    )
    loop_back_close_parser.set_defaults(func=cmd_loop_back_close)

    loop_back_waive_parser = loop_back_subparsers.add_parser(
        'waive-refire',
        help="Record the operator's re-fire waiver on completed 6-finalize steps, closing nothing",
        description=(
            'Stamp refire_waiver {head, basis} on the done record of each named '
            '6-finalize step, and change nothing else: no finding is resolved, no '
            'outcome changes and no head_at_completion moves. It requires the '
            "operator's answer recorded on the branch-cleanup halt (halt record "
            '--escalate-ask, then halt answer) for exactly these steps at exactly '
            'this head, and holds for --head alone. Everything is validated before '
            'the write, and the list is waived whole or not at all: a missing or '
            'non-matching answer, a blank or placeholder --rationale, a --head that '
            "is not the full SHA of the plan worktree's current HEAD, or a step with "
            'no done record refuses the call. Repeating a call writes nothing.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    add_plan_id_arg(loop_back_waive_parser)
    loop_back_waive_parser.add_argument(
        '--step',
        action='append',
        required=True,
        help='A 6-finalize step whose re-fire at --head is waived. Repeatable; each must hold a done record.',
    )
    loop_back_waive_parser.add_argument(
        '--head',
        required=True,
        help=(
            "The plan worktree's current HEAD as a full commit SHA. An abbreviation is "
            'refused with invalid_head, any other commit with head_not_current.'
        ),
    )
    loop_back_waive_parser.add_argument(
        '--rationale',
        required=True,
        help=(
            "The operator's reason the steps need not run again. Persisted in the "
            "waiver's basis; a blank rationale is refused with blank_rationale, an "
            'unreplaced placeholder with placeholder_rationale.'
        ),
    )
    loop_back_waive_parser.set_defaults(func=cmd_loop_back_waive_refire)

    # change-type-heuristic
    change_type_parser = subparsers.add_parser(
        'change-type-heuristic',
        help='Deterministic change-type classifier for phase-3-outline Step 4 (no LLM dispatch)',
        description=(
            "Classify a plan's clarified-request narrative against a fixed "
            'keyword table and return one of feature, bug_fix, tech_debt, '
            'enhancement, verification, analysis — or ambiguous=true when '
            'no keyword fires, when the top two scores tie, or when '
            'confidence falls below 0.7. Use --persist to write the result '
            'to status.metadata.change_type when the heuristic resolves '
            '(persistence is skipped in the ambiguous branch so the LLM '
            'detect-change-type workflow is the single writer there).'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    add_plan_id_arg(change_type_parser)
    change_type_parser.add_argument(
        '--persist',
        action='store_true',
        help='Persist the resolved change_type to status.metadata.change_type when not ambiguous.',
    )
    change_type_parser.set_defaults(func=cmd_change_type_heuristic)

    # scope-estimate-heuristic
    scope_estimate_parser = subparsers.add_parser(
        'scope-estimate-heuristic',
        help='Deterministic pre-route scope_estimate classifier for phase-1-init (no LLM, no architecture calls)',
        description=(
            'Classify a coarse scope_estimate '
            '(surgical | single_module | multi_module | none) from '
            'the WHOLE request.md body by counting distinct file-path references, '
            'with ZERO architecture queries. The scored text is heading-blind — the '
            "entire file minus its own '# Request' title line, with no section "
            "selected — so an ingested spec's own '##' headings cannot truncate it. "
            "'none' is the DECLARED UNKNOWN emitted when the body is unscoreable "
            '(request.md absent, unreadable, or empty); the companion scope_resolved '
            'boolean tells a classified band apart from that unknown, which biases '
            'the lane deep rather than guessing a narrow band. Run BEFORE the '
            'planning-lane route at phase-1-init so the router reads a real '
            'scope_estimate instead of None. Use --persist to write the result to '
            "references.json's scope_estimate field (the S2 signal source). The "
            'deep-lane refine Step 9 module-mapping derivation overwrites the coarse '
            'guess when the deep lane runs, so no accuracy is lost.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    add_plan_id_arg(scope_estimate_parser)
    scope_estimate_parser.add_argument(
        '--persist',
        action='store_true',
        help='Persist the resolved scope_estimate to references.json.scope_estimate.',
    )
    scope_estimate_parser.set_defaults(func=cmd_scope_estimate_heuristic)

    # aggregate-confidence — weighted-math aggregator for phase-2-refine Step 10.
    aggregate_confidence_parser = subparsers.add_parser(
        'aggregate-confidence',
        help='Weighted-math confidence aggregator for phase-2-refine Step 10 (no LLM dispatch)',
        description=(
            'Compute the overall confidence from per-dimension scores using the '
            'fixed weights from phase-2-refine SKILL.md Step 10: correctness 20%, '
            'completeness 20%, consistency 20%, non-duplication 10%, ambiguity 20%, '
            'module-mapping 10%. Scores are 0..100; missing dimensions default to 0 '
            'and are reported in missing_dimensions. Use --scores-file PATH (JSON '
            'object keyed by dimension) for batch input, or pass individual '
            '--<dimension> N flags; the two forms are mutually exclusive when '
            '--scores-file is supplied (CLI flags still override file values for '
            'any keys they specify). With --persist, the overall confidence is '
            'written to status.metadata.confidence.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    add_plan_id_arg(aggregate_confidence_parser)
    aggregate_confidence_parser.add_argument(
        '--scores-file',
        dest='scores_file',
        default=None,
        help='Path to a JSON object keyed by dimension name (kebab- or snake-case).',
    )
    for flag, dest in (
        ('--correctness', 'correctness'),
        ('--completeness', 'completeness'),
        ('--consistency', 'consistency'),
        ('--non-duplication', 'non_duplication'),
        ('--ambiguity', 'ambiguity'),
        ('--module-mapping', 'module_mapping'),
    ):
        aggregate_confidence_parser.add_argument(
            flag,
            dest=dest,
            type=float,
            default=None,
            help=f'Score 0..100 for the {dest.replace("_", " ")} dimension.',
        )
    aggregate_confidence_parser.add_argument(
        '--persist',
        action='store_true',
        help='Persist the overall confidence to status.metadata.confidence.',
    )
    aggregate_confidence_parser.set_defaults(func=cmd_aggregate_confidence)

    # planning-lane (route | escalate)
    planning_lane_parser = subparsers.add_parser(
        'planning-lane',
        help='Deterministic planning-lane router (route | escalate)',
        description=(
            'Resolve planning_lane in {light, deep} from cheap field reads + a '
            'request.md regex (zero codebase discovery, zero LLM cognition). '
            "'route' evaluates the DQ1 signal set (S1-S7): default is light; a "
            'deep-precondition signal forces deep, subject to two documented '
            'exceptions. (1) Narrow-and-concrete carve-out: when scope_estimate '
            '== surgical AND the request is concrete, S3 (change_type) and S4 '
            '(compatibility) are suppressed so neither forces deep alone; '
            'single_module is the catch-all middle band and does NOT earn the '
            'carve-out. (2) Corroboration bound: S7 (author risk prose) alone '
            'does not carry deep against a MEASURED single_module band '
            '(path_count_middle_band) — an unmeasured or absent band leaves the '
            'warning uncontradicted, so S7 keeps the lane, and the denied signal '
            'is reported under suppressed_signals. S1/S2/S5/S6 are unaffected by '
            'both. plan.phase-1-init.deep_lane (always|never|auto) short-circuits '
            "the signals. 'escalate' is the one-way light->deep ratchet — it sets "
            'planning_lane=deep + lane_escalated=true and refuses any downgrade to '
            'light. Both verbs emit one decision-log line. See the manage-status '
            'skill § planning-lane for the full signal table.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    planning_lane_subparsers = planning_lane_parser.add_subparsers(dest='planning_lane_verb', required=True)

    planning_lane_route_parser = planning_lane_subparsers.add_parser(
        'route',
        help='Resolve {light|deep} from the DQ1 signal set and persist it',
        allow_abbrev=False,
    )
    add_plan_id_arg(planning_lane_route_parser)
    planning_lane_route_parser.add_argument(
        '--lane-override',
        choices=['deep', 'light'],
        default=None,
        help='Seed the S6 explicit-override signal (CLI-init convenience)',
    )
    planning_lane_route_parser.add_argument(
        '--persist',
        action='store_true',
        help='Write the resolved lane into status.metadata.planning_lane',
    )
    planning_lane_route_parser.set_defaults(func=cmd_planning_lane_route)

    planning_lane_escalate_parser = planning_lane_subparsers.add_parser(
        'escalate',
        help='One-way light->deep ratchet (refuses downgrade)',
        allow_abbrev=False,
    )
    add_plan_id_arg(planning_lane_escalate_parser)
    planning_lane_escalate_parser.add_argument(
        '--trigger',
        choices=['explosion', 'premise', 'cross_cutting'],
        required=True,
        help='The DQ3 escalation trigger that fired',
    )
    planning_lane_escalate_parser.add_argument(
        '--persist',
        action='store_true',
        help='Write the escalation mutation into status.metadata',
    )
    planning_lane_escalate_parser.set_defaults(func=cmd_planning_lane_escalate)

    # classification-validate (deterministic, flag-not-block)
    classification_validate_parser = subparsers.add_parser(
        'classification-validate',
        help='Cross-check change_type/scope_estimate vs cheap request signals (flag-not-block)',
        description=(
            "Deterministic classification-validation gate. Cross-checks the plan's "
            'change_type and scope_estimate against cheap request signals and emits a '
            'phase-1-init Q-Gate finding (recorded against 2-refine) on a mismatch. '
            'Flags three classes — feature-as-bug_fix, non-empty-affected_files with '
            'a null scope_estimate, and scale-mismatch-light-routing (a surgical '
            'scope_estimate over a request body the scope sensor reads as '
            'multi_module) — and NEVER blocks routing. Also runs automatically '
            "as a pre-route pass inside 'planning-lane route'."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    add_plan_id_arg(classification_validate_parser)
    classification_validate_parser.set_defaults(func=cmd_classification_validate)

    # sibling-collision-check (deterministic, read-only init-time gate)
    sibling_collision_parser = subparsers.add_parser(
        'sibling-collision-check',
        help='Flag source-origin / file-overlap collisions against active sibling plans (read-only)',
        description=(
            'Init-time semantic sibling-dedup collision gate. Scans every active '
            '(non-archived) sibling plan and flags two collision classes against '
            'the plan under init: (1) source-origin match — the same audit / '
            'lesson / issue source_id backing more than one active plan (a '
            "same-source fan-out), read from each plan's request.md header; and "
            "(2) file-path overlap — concrete file paths named in this plan's "
            "request.md body intersecting a sibling's references.json "
            'affected_files. Deterministic and read-only — no LLM, no writes. '
            'Returns source_origin_matches[] and file_overlap_matches[] plus a '
            'collision_detected boolean; phase-1-init consumes the result and '
            'raises the user gate (proceed / rename / abort) before phase-2.'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    add_plan_id_arg(sibling_collision_parser)
    sibling_collision_parser.set_defaults(func=cmd_sibling_collision)

    # self-test
    self_test_parser = subparsers.add_parser('self-test', help='Verify manage-status health', allow_abbrev=False)
    self_test_parser.set_defaults(func=cmd_self_test)

    args = parse_args_with_toon_errors(parser)
    store = getattr(args, 'store', 'plans')
    if args.command == 'create' and store == 'plans' and not args.phases:
        output_toon(
            {
                'status': 'error',
                'error': 'wrong_parameters',
                'message': '--phases is required for the plans store',
            }
        )
        return 2
    if store == ORCHESTRATOR_STORE:
        # Orchestrator-store dispatch: the store-bearing verbs route to the lean
        # kind=orchestrator handlers; the plans-store handlers stay untouched.
        orchestrator_handlers = {
            'create': cmd_orchestrator_create,
            'read': cmd_orchestrator_read,
            'get': cmd_orchestrator_read,
            'metadata': cmd_orchestrator_metadata,
            'update-field': cmd_orchestrator_update_field,
        }
        result = orchestrator_handlers[args.command](args)
    else:
        result = args.func(args)
    if result is not None:
        output_toon(result)
    # Strict-drift exit-code contract for ``transition``: the inline guard
    # in ``cmd_transition`` returns the verify result dict unchanged when
    # the boundary is guarded and verify reports drift (or one of the
    # worktree/main-checkout boundary refusals). Mirror the
    # ``phase_handshake verify --strict`` CLI semantics so callers that
    # used to gate on the standalone verify's exit code keep working.
    # The refusal classification is shared with ``cmd_transition``'s
    # in-process guard via ``verify_blocks_transition`` so the two contracts
    # cannot drift apart.
    if args.command == 'transition' and isinstance(result, dict) and verify_blocks_transition(result):
        return 1
    return 0


if __name__ == '__main__':
    main()
