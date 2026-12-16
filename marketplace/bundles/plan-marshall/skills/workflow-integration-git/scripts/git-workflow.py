#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Git workflow operations - format commits, analyze diffs, manage worktrees.

Usage:
    git-workflow.py format-commit --type <type> --subject <subject> [options]
    git-workflow.py source-commit-gate (--plan-id <plan-id> | --project-dir <path>) [--phase <phase>] [--changed-paths <csv>]
    git-workflow.py commit (--plan-id <plan-id> | --project-dir <path>) (--message <msg> | --message-file <path>) [--step <step>] [--record-change] [--push]
    git-workflow.py analyze-diff (--plan-id <plan-id> | --project-dir <path>) [--cached]
    git-workflow.py detect-artifacts [--root <dir>]
    git-workflow.py force-push-with-lease (--plan-id <plan-id> | --project-dir <path> --branch <branch>)
    git-workflow.py switch-and-pull (--plan-id <plan-id> | --project-dir <path>) --base <branch>
    git-workflow.py prune-local-and-remote-ref (--plan-id <plan-id> | --project-dir <path> --head <branch>) [--mode local_and_remote|local_only]
    git-workflow.py branch-sync-state --plan-id <plan-id>
    git-workflow.py worktree-path --plan-id <plan-id>
    git-workflow.py worktree-create --plan-id <plan-id> (--branch <branch> | --detach) [--base <ref>]
    git-workflow.py worktree-executor-refresh --plan-id <plan-id>
    git-workflow.py worktree-remove --plan-id <plan-id> [--force]
    git-workflow.py worktree-list
    git-workflow.py worktree-rebase-to --plan-id <plan-id> --base <branch>
    git-workflow.py locate-plan-checkout --plan-id <plan-id>
    git-workflow.py --help

Subcommands:
    format-commit             Format commit message following conventional commits
    source-commit-gate        Refuse a finalize-phase source-tree commit without sanction
    commit                    Commit through the source-commit gate (the sanctioned commit path)
    analyze-diff              Capture and analyze the worktree diff to suggest a commit message
    detect-artifacts          Scan for committable artifacts (build outputs, temp files)
    force-push-with-lease     Force-push feature branch with lease guard (post-rebase)
    switch-and-pull           Checkout base branch and pull from origin (post-merge cleanup)
    prune-local-and-remote-ref Delete local feature branch and remote-tracking ref (post-merge)
    branch-sync-state         Report push parity of the plan's feature branch vs its origin
                              tracking ref (ahead | synced | remote_absent_landed |
                              remote_absent_unverified); read-only, no fetch
    worktree-path             Resolve the persisted worktree path for a plan
    worktree-create           Create a plan worktree (+ feature branch + .plan symlink,
                              and its own executor), or with --detach the branchless
                              base-sha evidence tree {plan}-base
    worktree-executor-refresh Regenerate the worktree's executor through the production
                              seam (after a plan changes the script set)
    worktree-remove           Remove a worktree (worktree first, then branch ref)
    worktree-list             Enumerate plans whose status.json declares a worktree
    worktree-rebase-to        Rebase the worktree's branch onto --base, dispatching
                              on the eight documented worktree states
    locate-plan-checkout      Report where a plan's directory currently lives
                              (current | worktree | not_found)

Examples:
    # Format a commit message
    git-workflow.py format-commit --type feat --scope auth --subject "add login flow"

    # Analyze a worktree diff for commit suggestions
    git-workflow.py analyze-diff --plan-id EXAMPLE-PLAN [--cached]
    git-workflow.py analyze-diff --project-dir /path/to/worktree [--cached]

    # Detect artifacts before committing
    git-workflow.py detect-artifacts --root /path/to/repo

    # New consolidated verbs (Phase C)
    git-workflow.py force-push-with-lease --plan-id EXAMPLE-PLAN
    git-workflow.py switch-and-pull --project-dir /path/to/main --base main
    git-workflow.py prune-local-and-remote-ref --project-dir /path/to/main --head feature/EXAMPLE-PLAN --mode local_and_remote

    # Worktree CRUD verbs
    git-workflow.py worktree-path --plan-id EXAMPLE-PLAN
    git-workflow.py worktree-create --plan-id EXAMPLE-PLAN --branch feature/EXAMPLE-PLAN
    git-workflow.py worktree-create --plan-id EXAMPLE-PLAN --detach --base origin/main
    git-workflow.py worktree-remove --plan-id EXAMPLE-PLAN
    git-workflow.py worktree-list
    git-workflow.py worktree-rebase-to --plan-id EXAMPLE-PLAN --base main
"""

import fnmatch
import json
import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any

from _cmd_baseline_reconcile import cmd_baseline_reconcile
from _cmd_force_push import cmd_force_push
from _cmd_prune_ref import cmd_prune_ref
from _cmd_switch_and_pull import cmd_switch_and_pull
from _executor_slot import executor_landed, worktree_executor_path

# The shared NUL-delimited git observation. Imported rather than re-derived so
# the repository keeps ONE trackedness/ignore path predicate instead of a fourth
# private copy with a fourth path spelling — the same "one predicate, not two
# copies" rule that unified the .plan/ exemption guard sites. Its own docstring
# names the `path in tracked` comparison as the failure `-z` was adopted to end,
# which is precisely the comparison scan_artifacts performs below.
from _plan_state_exemption import _observe_z

# The step-key canonicalisation every write and read of a step record already
# routes through (``mark-step-done``, ``assert-step-recorded``, ``record-step``).
# The source-commit gate's ``--step`` membership test is one more read of that
# same key space, so it reuses this resolver rather than spelling a second
# normaliser that could drift from the writer's: a bundle-prefixed id and its
# bare manifest key are one sanction here exactly as they are one record there.
from _step_key_canonical import canonicalize_step_key

# The archived-plans directory name is shared state between the archiving verb
# (manage-status) and this guard, so it is imported from the one constants
# module both sides already read rather than re-spelled as a third literal.
from command_forms import STEWARD_COMMAND
from constants import DIR_ARCHIVED
from file_ops import (
    WorktreeResolutionError,
    get_executor_path,
    get_worktree_root,
    resolve_plan_context,
)

# ``_DEFAULT_TIMEOUT_SECONDS`` is imported alongside ``run_git`` rather than
# re-spelled here because :func:`_derive_removal_timeout` uses it as the FLOOR of
# the derived removal budget. A second literal 60 in this module would be a copy
# that silently disagrees with the helper's own default the moment either moves —
# the same "one predicate, not two copies" rule the ``_observe_z`` import above
# follows. It is private to ``git_provider`` in the sense of "not part of the
# provider-declaration surface", not in the sense of "off-limits to its own
# skill's sibling scripts".
from git_provider import _DEFAULT_TIMEOUT_SECONDS, run_git

# Two main-facing resolvers, imported side by side because they answer two
# DIFFERENT questions and must not be collapsed into one.
# ``resolve_main_anchored_path`` is the single sanctioned main-anchored resolver
# (ADR-002): it honours the PLAN_BASE_DIR / set_base_dir() override before
# falling back to git's common dir, so a path derived from it is the same path
# ``integrate_into_main`` writes when it moves a plan dir back. That is what
# :func:`_plan_dir_on_main_checkout` probes with.
# ``main_checkout_root`` is pure ``git rev-parse --git-common-dir``. It stays the
# resolver for the ``git -C`` target, which must name a real git checkout — an
# override directory is not one.
from marketplace_bundles import resolve_sibling_skill_path
from marketplace_paths import (
    ORCHESTRATOR_WORKTREE_KEY,
    _find_plan_root_from_cwd,
    main_checkout_root,
    resolve_main_anchored_path,
)
from toon_parser import parse_toon, parse_toon_table
from triage_helpers import (
    ErrorCode,
    create_workflow_cli,
    is_test_file,
    load_skill_config,
    make_error,
    safe_main,
)

# ============================================================================
# CONFIGURATION
# ============================================================================

#: A network push gets its own, larger bound: ``_DEFAULT_TIMEOUT_SECONDS`` is the floor
#: for short LOCAL git calls, and a push over a slow network (or one that runs pre-push
#: hooks) can exceed it. A timed-out push also leaves the remote's state unknown, which
#: a 60-second floor would report as an ordinary failure.
_PUSH_TIMEOUT_SECONDS = 300

_COMMIT_CONFIG = load_skill_config(__file__, 'git-commit-config.json')
VALID_TYPES: list[str] = _COMMIT_CONFIG['valid_types']
_IMPERATIVE_ALLOWLIST: set[str] = set(_COMMIT_CONFIG.get('imperative_allowlist', []))
_SUBJECT_MAX_LENGTH: int = _COMMIT_CONFIG.get('subject_max_length', 72)
_SUBJECT_WARN_LENGTH: int = _COMMIT_CONFIG.get('subject_warn_length', 50)
_MONOREPO_ROOTS: set[str] = set(
    _COMMIT_CONFIG.get(
        'monorepo_roots',
        [
            'packages',
            'modules',
            'apps',
            'libs',
            'services',
        ],
    )
)

_ARTIFACT_CONFIG = load_skill_config(__file__, 'artifact-patterns.json')


# ============================================================================
# VALIDATION
# ============================================================================


def validate_subject(subject: str) -> dict:
    """Validate commit subject."""
    warnings = []
    valid = True

    if not subject:
        return {'valid': False, 'warnings': ['Subject is required']}

    # Check length (thresholds from git-commit-config.json)
    if len(subject) > _SUBJECT_WARN_LENGTH:
        warnings.append(f'Subject exceeds {_SUBJECT_WARN_LENGTH} chars ({len(subject)} chars)')
    if len(subject) > _SUBJECT_MAX_LENGTH:
        valid = False
        warnings.append(f'Subject must not exceed {_SUBJECT_MAX_LENGTH} chars')

    # Check imperative mood (basic check with false-positive allow-list
    # loaded from git-commit-config.json)
    first_word = subject.split()[0].lower() if subject.split() else ''
    if first_word not in _IMPERATIVE_ALLOWLIST:
        if first_word.endswith('ed') and len(first_word) > 2:
            warnings.append("Subject should use imperative mood (e.g., 'add' not 'added')")
        elif first_word.endswith('ing') and len(first_word) > 3:
            warnings.append("Subject should use imperative mood (e.g., 'add' not 'adding')")

    # Check case
    if subject[0].isupper():
        warnings.append('Subject should start with lowercase')

    # Check period
    if subject.endswith('.'):
        warnings.append('Subject should not end with period')

    return {'valid': valid, 'warnings': warnings}


def validate_type(commit_type: str) -> dict:
    """Validate commit type."""
    if commit_type not in VALID_TYPES:
        return {'valid': False, 'warnings': [f"Invalid type '{commit_type}'. Valid types: {', '.join(VALID_TYPES)}"]}
    return {'valid': True, 'warnings': []}


# ============================================================================
# FORMATTING
# ============================================================================


def wrap_text(text: str, width: int) -> str:
    """Wrap text at specified width, preserving leading indentation."""
    lines = []
    for paragraph in text.split('\n'):
        if len(paragraph) <= width:
            lines.append(paragraph)
        else:
            stripped = paragraph.lstrip()
            indent = paragraph[: len(paragraph) - len(stripped)]
            effective_width = width - len(indent)
            if effective_width < 20:
                lines.append(paragraph)
                continue
            wrapped = textwrap.fill(
                stripped,
                width=effective_width,
                initial_indent='',
                subsequent_indent='',
                break_long_words=False,
                break_on_hyphens=False,
            )
            lines.extend(indent + line for line in wrapped.split('\n'))
    return '\n'.join(lines)


def format_message(
    commit_type: str,
    scope: str,
    subject: str,
    body: str | None = None,
    breaking: str | None = None,
    footer: str | None = None,
) -> str:
    """Format complete commit message."""
    # Validate scope doesn't contain parentheses (would break header format)
    if scope and ('(' in scope or ')' in scope):
        scope = scope.replace('(', '').replace(')', '')

    # Header
    breaking_indicator = '!' if breaking else ''
    if scope:
        header = f'{commit_type}({scope}){breaking_indicator}: {subject}'
    else:
        header = f'{commit_type}{breaking_indicator}: {subject}'

    # Build message parts
    parts = [header]

    if body:
        parts.append('')  # Blank line
        # Wrap body at 72 chars
        wrapped_body = wrap_text(body, 72)
        parts.append(wrapped_body)

    if breaking or footer:
        parts.append('')  # Blank line
        if breaking:
            parts.append(f'BREAKING CHANGE: {breaking}')
        if footer:
            parts.append(footer)

    # The co-author trailer is NOT appended here — the caller (workflow Step 5
    # or git commit command) adds it, resolved through
    # `manage-run-config commit-trailer get`, so the identity matches the
    # project's configuration and isn't duplicated.

    return '\n'.join(parts)


def ensure_project_trailer(message: str, trailer: str) -> str:
    """Append the project trailer to a plan commit message when it is missing.

    The chosen shape for the trailer guarantee (see the Commit Changes
    workflow): the plan commit path appends the trailer when the authored
    message lacks it, rather than refusing a trailerless commit at a pre-push
    gate. A missing trailer is an authoring omission the path repairs, not a
    verdict the gate blocks on. Matching is trailing-line based: a message
    whose last non-blank line is already the trailer is returned unchanged, so
    a second append never produces a doubled trailer.
    """
    lines = message.rstrip('\n').split('\n')
    while lines and not lines[-1].strip():
        lines.pop()
    if lines and lines[-1].strip() == trailer.strip():
        return message
    return message.rstrip('\n') + '\n\n' + trailer.strip() + '\n'


# ============================================================================
# FORMAT-COMMIT SUBCOMMAND
# ============================================================================


def validate_header_length(commit_type: str, scope: str | None, subject: str, breaking: str | None) -> dict:
    """Validate total header length (type + scope + subject)."""
    warnings = []
    breaking_indicator = '!' if breaking else ''
    if scope:
        header = f'{commit_type}({scope}){breaking_indicator}: {subject}'
    else:
        header = f'{commit_type}{breaking_indicator}: {subject}'
    if len(header) > 72:
        warnings.append(f'Header exceeds 72 chars ({len(header)} chars) — consider shorter scope or subject')
    return {'valid': len(header) <= 72, 'warnings': warnings}


def cmd_format_commit(args):
    """Handle format-commit subcommand."""
    # Validate inputs
    type_validation = validate_type(args.commit_type)
    subject_validation = validate_subject(args.subject)
    header_validation = validate_header_length(args.commit_type, args.scope, args.subject, args.breaking)

    all_warnings = type_validation['warnings'] + subject_validation['warnings'] + header_validation['warnings']
    is_valid = type_validation['valid'] and subject_validation['valid'] and header_validation['valid']

    # Format message
    formatted = format_message(args.commit_type, args.scope, args.subject, args.body, args.breaking, args.footer)

    result = {
        'type': args.commit_type,
        'scope': args.scope,
        'subject': args.subject,
        'body': args.body,
        'breaking': args.breaking,
        'footer': args.footer,
        'formatted_message': formatted,
        'validation': {'valid': is_valid, 'warnings': all_warnings},
        'status': 'success' if is_valid else 'error',
    }

    return result


# ============================================================================
# SOURCE-COMMIT GATE SUBCOMMAND
# ============================================================================

#: Phase the source-commit gate guards. Outside this phase every commit is
#: allowed — the gate is a finalize-only refusal, not a general commit policy.
_SOURCE_COMMIT_GATE_PHASE = '6-finalize'

#: The phase reported when a plan record EXISTS but its phase could not be read.
#: The commit gate fails CLOSED on it — a source commit from a plan worktree is
#: refused — while a worktree with no plan record at all (a runbook-lane
#: worktree) is not ``unknown`` and passes.
_UNKNOWN_PHASE = 'unknown'

#: Task origins that count as loop-back fix work. ``plan`` is the default for
#: deliverable work and never qualifies; every other value of the task-contract
#: origin set names triage-created fix work (see
#: ``manage-tasks/standards/task-contract.md`` § "Origin Field").
_SOURCE_COMMIT_GATE_FIX_ORIGINS = frozenset({'fix', 'sonar', 'pr', 'lint', 'security', 'documentation', 'holistic'})

#: Finding-text markers for the rubric §6 inline-correction allowance. A record
#: cites the allowance only when it names the rubric AND the inline-correction
#: phrasing — either half alone (a rubric citation for another section, or a
#: bare "6-finalize" phase mention with no inline-correction words) does not
#: qualify. Bare phase/section markers are deliberately not allowance markers:
#: they appear in unrelated records (loop-back targets, phase mentions) and
#: would sanction any commit a rubric citation shares the file with.
_SOURCE_COMMIT_GATE_RUBRIC_MARKERS = ('review-rubric', 'review_rubric')
_SOURCE_COMMIT_GATE_ALLOWANCE_MARKERS = (
    'inline-correction',
    'inline correction',
)

#: Statuses that count as an OPEN task. Terminal states (``done``,
#: ``infeasible``) and ``blocked`` never sanction a commit.
_SOURCE_COMMIT_GATE_OPEN_STATUSES = frozenset({'pending', 'in_progress'})


def _normalize_commit_path(path: str) -> str:
    """Normalize a commit path for plan-state comparison.

    Strips whitespace, drops a leading ``./`` (and any number of them), and
    converts OS-native separators to ``/`` so the first-segment comparison in
    :func:`is_plan_only_path` sees one spelling on every platform.
    """
    text = (path or '').strip().replace(os.sep, '/')
    while text.startswith('./'):
        text = text[2:]
    return text.lstrip('/')


def is_plan_only_path(path: str) -> bool:
    """Whether ``path`` lives inside the plan-state directory.

    Keyed on the first path segment, mirroring :func:`_is_plan_state` — a
    ``.plan`` prefix anywhere else (``src/.plan_notes.md``) is a source path.
    """
    normalized = _normalize_commit_path(path)
    return normalized.split('/', 1)[0] == _PLAN_DIR_NAME if normalized else False


def is_source_commit(changed_paths: list[str]) -> bool:
    """Whether the change touches the source tree.

    True when at least one changed path lives outside ``.plan/``. An empty
    change set is not a source commit — there is nothing to refuse.
    """
    return any(not is_plan_only_path(path) for path in (changed_paths or []))


def has_open_fix_task(tasks: list[dict]) -> bool:
    """Whether any task is an open loop-back fix task.

    A task qualifies only when its status is open (``pending``/``in_progress``)
    AND its origin names triage-created fix work. Plan-origin tasks never
    qualify however urgent they are — an unfinished deliverable is not a
    sanction to commit around it. A missing origin defaults to ``plan`` (the
    task-contract default), so it likewise never qualifies.
    """
    for task in tasks or []:
        if not isinstance(task, dict):
            continue
        if str(task.get('status') or '') not in _SOURCE_COMMIT_GATE_OPEN_STATUSES:
            continue
        if str(task.get('origin') or 'plan') in _SOURCE_COMMIT_GATE_FIX_ORIGINS:
            return True
    return False


def _finding_texts(finding: object) -> str:
    """Flatten a finding record to one searchable string."""
    if isinstance(finding, str):
        return finding
    if isinstance(finding, dict):
        parts = [finding.get(key) for key in ('title', 'detail', 'resolution_detail', 'message', 'rule')]
        return '\n'.join(str(part) for part in parts if part)
    return str(finding)


def has_section6_record(findings: list) -> bool:
    """Whether any finding record cites the rubric §6 inline-correction allowance.

    The record must name the review rubric AND an inline-correction marker in
    the same record (matched case-insensitively over the title, detail,
    resolution detail and message fields). Each list entry is one record —
    :func:`_source_gate_finding_texts` splits multi-record files before this
    check, so a rubric citation in one record and an allowance marker in
    another never combine into a sanction. The gate reads the record — it
    never writes one.
    """
    for finding in findings or []:
        text = _finding_texts(finding).lower()
        if any(marker in text for marker in _SOURCE_COMMIT_GATE_RUBRIC_MARKERS) and any(
            marker in text for marker in _SOURCE_COMMIT_GATE_ALLOWANCE_MARKERS
        ):
            return True
    return False


def _canonical_manifest_steps(manifest_steps: frozenset[str] | set[str] | None) -> list[str]:
    """The canonical form of every manifest step id, sorted for a stable payload.

    Both sides of the ``--step`` membership test pass through the marketplace's
    single :func:`canonicalize_step_key`, so a bundle-prefixed id
    (``plan-marshall:automatic-review``) and its bare manifest key
    (``automatic-review``) are one sanction. Sorted output is what lets the
    refusal's ``accepted_ids`` be compared and quoted without depending on set
    iteration order.
    """
    return sorted({canonicalize_step_key(step) for step in (manifest_steps or set()) if step})


def evaluate_source_commit_gate(
    phase: str | None,
    changed_paths: list[str] | None,
    tasks: list[dict] | None,
    findings: list | None,
    step: str | None = None,
    manifest_steps: frozenset[str] | set[str] | None = None,
) -> dict:
    """Evaluate the finalize-phase source-commit gate (pure predicate).

    Allow iff the commit is outside the guarded phase, touches only plan
    state, or carries a sanction signal — an open loop-back fix task, a
    review-rubric section-6 inline-correction record, or a step id belonging to
    the plan's COMPOSED phase-6 manifest. Otherwise refuse, naming the loop-back
    route AND the ids the step route would have accepted. Never touches the
    filesystem — the CLI wrapper resolves the inputs and calls this.

    ``phase`` is the plan's own ``current_phase``. ``None`` means no plan record
    was resolved for the worktree (a runbook-lane worktree has no plan status, so
    it passes); ``'unknown'`` means a plan record EXISTS but its phase could not
    be read, and the gate FAILS CLOSED — a source commit from a plan worktree is
    refused.

    ``step`` sanctions only when its CANONICAL id is present in
    ``manifest_steps``, the step-id set of the plan's composed phase-6 manifest.
    Both sides pass through the marketplace's one step-key resolver, so the
    resolver's own equivalences hold on either side: a ``default:`` prefix
    reconciles (``default:push`` matches ``push``), and a promoted built-in's
    ``bundle:skill`` id matches its bare key (``plan-marshall:automatic-review``
    matches ``automatic-review``). A genuinely opt-in ``bundle:skill`` step keeps
    its prefix verbatim, as it does everywhere else — so its prefixed and bare
    spellings are two different keys, exactly as
    :func:`canonicalize_step_key` defines them. An unknown step id — or a caller
    that resolved no manifest — sanctions nothing, and the refusal carries
    ``accepted_ids``, the canonical manifest steps, as structured data beside the
    three routes rather than only in prose.
    """
    paths = list(changed_paths or [])
    source_paths = [path for path in paths if not is_plan_only_path(path)]
    if phase not in (_SOURCE_COMMIT_GATE_PHASE, _UNKNOWN_PHASE):
        return {
            'status': 'success',
            'phase': phase,
            'allowed': True,
            'reason': 'not_finalize',
            'changed_paths': paths,
            'source_paths': source_paths,
            'message': f'Source-commit gate does not apply outside {_SOURCE_COMMIT_GATE_PHASE}',
        }
    if not source_paths:
        return {
            'status': 'success',
            'phase': phase,
            'allowed': True,
            'reason': 'plan_only',
            'changed_paths': paths,
            'source_paths': source_paths,
            'message': 'Plan-state-only commit — no source tree touched',
        }
    accepted_ids = _canonical_manifest_steps(manifest_steps)
    canonical_step = canonicalize_step_key(step) if step else None
    if canonical_step and canonical_step in accepted_ids:
        return {
            'status': 'success',
            'phase': phase,
            'allowed': True,
            'reason': 'settle_band_step',
            'step': canonical_step,
            'accepted_ids': accepted_ids,
            'changed_paths': paths,
            'source_paths': source_paths,
            'message': f'Source-tree commit sanctioned by the settled phase-6 manifest step {canonical_step}',
        }
    if has_open_fix_task(tasks or []):
        return {
            'status': 'success',
            'phase': phase,
            'allowed': True,
            'reason': 'open_fix_task',
            'changed_paths': paths,
            'source_paths': source_paths,
            'message': 'Source-tree commit sanctioned by an open loop-back fix task',
        }
    if has_section6_record(findings or []):
        return {
            'status': 'success',
            'phase': phase,
            'allowed': True,
            'reason': 'section6_record',
            'changed_paths': paths,
            'source_paths': source_paths,
            'message': 'Source-tree commit sanctioned by a review-rubric section-6 inline-correction record',
        }
    unknown_note = (
        'The plan phase could not be resolved (unknown), so the gate fails closed. ' if phase == _UNKNOWN_PHASE else ''
    )
    accepted_note = (
        'Accepted composed phase-6 manifest step ids: ' + ', '.join(accepted_ids) + '. '
        if accepted_ids
        else 'This plan resolved no composed phase-6 manifest step id, so the step route admits none. '
    )
    return {
        'status': 'success',
        'phase': phase,
        'allowed': False,
        'reason': 'no_sanction',
        'accepted_ids': accepted_ids,
        'changed_paths': paths,
        'source_paths': source_paths,
        'message': (
            unknown_note + accepted_note + 'Source-tree commit refused in 6-finalize: no step id from the '
            'composed phase-6 manifest, no open loop-back fix task and no review-rubric '
            'section-6 inline-correction record. Route the fix through a loop-back to '
            '5-execute (open a fix task), pass --step with a composed phase-6 manifest step '
            'id, or record the section-6 inline correction, then retry.'
        ),
    }


#: Path segment that marks a plan worktree: ``.../.plan/local/worktrees/{plan_id}``.
_WORKTREE_PATH_SEGMENT = ('.plan', 'local', 'worktrees')


def _plan_id_from_worktree_path(path: str | Path | None) -> str | None:
    """Return the plan id a worktree path names, or ``None``.

    A plan worktree path carries ``.../.plan/local/worktrees/{plan_id}``; the id
    is the segment right after the ``worktrees`` directory. When a path carries
    MORE than one such segment (a fixture nested inside a live worktree), the
    INNERMOST — the last one — names the plan. ``None`` for ``None`` or a path
    that does not name a plan worktree (so a runbook-lane worktree or a plain
    checkout resolves to no plan).
    """
    if not path:
        return None
    parts = Path(path).as_posix().split('/')
    found: str | None = None
    for index in range(len(parts) - 3):
        if tuple(parts[index : index + 3]) == _WORKTREE_PATH_SEGMENT and parts[index + 3]:
            found = parts[index + 3]
    return found


def _plan_worktree_root(path: Path | None) -> Path | None:
    """Return the worktree ROOT a path lies in, or ``None``.

    A path carrying ``.../.plan/local/worktrees/{plan_id}`` names a plan
    worktree; the root is the prefix through that plan-id segment, so a path in a
    SUBDIRECTORY of the worktree still yields the worktree root. When a path
    carries more than one such segment the INNERMOST (last) wins. ``None`` when
    the path names no plan worktree.
    """
    if path is None:
        return None
    parts = path.as_posix().split('/')
    found: str | None = None
    for index in range(len(parts) - 3):
        if tuple(parts[index : index + 3]) == _WORKTREE_PATH_SEGMENT and parts[index + 3]:
            found = '/'.join(parts[: index + 4])
    return Path(found) if found else None


def _plan_record_path(plan_id: str, worktree: Path | None) -> Path | None:
    """Return the plan's ``status.json``, or ``None``.

    Precedence, because the plan directory MOVES between main and its worktree
    (ADR-002): during phase 5+ ``prepare_execute`` moves it INTO the worktree, so
    the worktree-resident record is the LIVE one and is preferred (resolved from
    the worktree ROOT, so a path in a subdirectory still finds it); the
    main-anchored live record (via the single sanctioned resolver,
    ``resolve_main_anchored_path``) is next, and the archived record last. The
    plan is NAMED by ``plan_id`` at every step — never a glob for "the first plan
    found". ``None`` when no record exists (a runbook-lane worktree).
    """
    root = _plan_worktree_root(worktree)
    if root is not None:
        resident = root / _PLAN_DIR_NAME / 'local' / 'plans' / plan_id / 'status.json'
        if resident.is_file():
            return resident
    try:
        live = resolve_main_anchored_path(f'plans/{plan_id}/status.json')
        archived_root = resolve_main_anchored_path(DIR_ARCHIVED)
    except RuntimeError:
        return None
    if live.is_file():
        return live
    for candidate in sorted(archived_root.glob(f'{_ARCHIVE_DATE_GLOB}-{plan_id}')):
        status = candidate / 'status.json'
        if status.is_file():
            return status
    return None


def _source_gate_plan_dir(worktree: Path, plan_id: str | None) -> Path | None:
    """Resolve the plan directory holding this plan's tasks, findings and manifest.

    The plan id is ``--plan-id`` when given, else the one the worktree path
    names. The directory is resolved by :func:`_plan_record_path` (worktree-
    resident first, then main-anchored live, then archived) — the SAME plan whose
    phase is read — never a scan of a plans directory for "the first plan".
    ``None`` when no plan record exists: a runbook-lane worktree reads as no
    signal (an unreadable store never sanctions a source commit).
    """
    resolved_id = plan_id or _plan_id_from_worktree_path(worktree)
    if not resolved_id:
        return None
    status_path = _plan_record_path(resolved_id, worktree)
    return status_path.parent if status_path is not None else None


def _source_gate_tasks(plan_dir: Path | None) -> tuple[list[dict], int]:
    """Load task records for the gate; unreadable tasks read as no signal."""
    if plan_dir is None:
        return [], 0
    tasks_dir = plan_dir / 'tasks'
    if not tasks_dir.is_dir():
        return [], 0
    tasks: list[dict] = []
    try:
        files = sorted(tasks_dir.glob('TASK-*.json'))
    except OSError:
        return [], 0
    for path in files:
        try:
            tasks.append(json.loads(path.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            continue
    return tasks, len(tasks)


def _split_finding_records(content: str, suffix: str) -> list[str]:
    """Split one findings-file blob into per-record searchable texts.

    Each findings-store file holds one record per JSONL line (``*.jsonl``) or
    a single record / record list (``*.json``). Returning one text per record
    keeps :func:`has_section6_record`'s both-halves check inside a single
    record: markers from two different records in one file must never combine
    into a sanction. A line or file that is not valid JSON degrades to its raw
    text as its own single record — still one record, never a merged blob.
    """
    if suffix == '.jsonl':
        records: list[str] = []
        for line in content.splitlines():
            if not line.strip():
                continue
            try:
                parsed = json.loads(line)
            except ValueError:
                records.append(line)
            else:
                records.append(_finding_texts(parsed))
        return records
    try:
        parsed = json.loads(content)
    except ValueError:
        return [content]
    if isinstance(parsed, list):
        return [_finding_texts(item) for item in parsed]
    return [_finding_texts(parsed)]


def _source_gate_finding_texts(plan_dir: Path | None) -> tuple[list[str], int]:
    """Load finding-record texts for the gate; unreadable stores read as no signal.

    Returns one text per finding record (not one blob per file), so the
    section-6 both-halves check in :func:`has_section6_record` matches within
    a single record. Unreadable files are skipped — an unreadable store reads
    as no signal (fail closed), exactly as before.
    """
    if plan_dir is None:
        return [], 0
    findings_dir = plan_dir / 'artifacts' / 'findings'
    if not findings_dir.is_dir():
        return [], 0
    texts: list[str] = []
    try:
        files = sorted(findings_dir.rglob('*.jsonl')) + sorted(findings_dir.rglob('*.json'))
    except OSError:
        return [], 0
    for path in files:
        try:
            content = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        texts.extend(_split_finding_records(content, path.suffix.lower()))
    return texts, len(texts)


def _run_git_nul_verbatim(args: list[str], timeout: int | None = None) -> tuple[int, str, str]:
    """Run ``git <args>`` preserving NUL-separated path spellings verbatim.

    Mirrors :func:`git_provider.run_git` except stdout is NOT stripped:
    ``run_git`` applies ``stdout.strip()``, which removes a leading space
    from the first path and a trailing space from the last one — mutating
    space-padded filenames before the ``split('\\0')`` below. Stderr stays
    stripped (it carries only diagnostics). Decode matches
    ``script-shared._plan_state_exemption._observe_z`` (``surrogateescape``)
    so non-UTF-8 path bytes survive round-trip.
    """
    try:
        completed = subprocess.run(
            ['git', *args],
            capture_output=True,
            encoding='utf-8',
            errors='surrogateescape',
            timeout=_DEFAULT_TIMEOUT_SECONDS if timeout is None else timeout,
            check=False,
        )
    except FileNotFoundError:
        return 127, '', 'git executable not found on PATH'
    except subprocess.TimeoutExpired:
        return 124, '', f'git timed out after {_DEFAULT_TIMEOUT_SECONDS if timeout is None else timeout} seconds'
    return completed.returncode, completed.stdout, completed.stderr.strip()


def _source_gate_changed_paths(worktree: Path, explicit: str | None) -> tuple[list[str] | None, dict | None]:
    """Resolve the changed-path list from ``--changed-paths`` or from git.

    The git derivation unions tracked modifications (``diff --name-only
    -z HEAD``) with untracked-but-not-ignored files (``ls-files --others
    --exclude-standard -z``): an untracked source file is a source path the
    gate must see, never an invisible plan-only allow. NUL separation keeps
    quoted (``core.quotePath``) and space-padded paths verbatim — a per-line
    strip would mutate them and a quoted spelling would fail
    ``is_plan_only_path``. A failed listing fails closed — an unlistable
    tree never sanctions a source commit. ``diff HEAD`` on a commit-less repo
    still fails closed.
    """
    if explicit is not None:
        return [path for path in (part.strip() for part in explicit.split(',')) if path], None
    rc, out, err = _run_git_nul_verbatim(['-C', str(worktree), 'diff', '--name-only', '-z', 'HEAD'])
    if rc != 0:
        return None, make_error(
            f'git diff failed: {err or f"exit {rc}"}',
            code=ErrorCode.FETCH_FAILURE,
        )
    tracked = [part for part in out.split('\0') if part]
    rc, out, err = _run_git_nul_verbatim(['-C', str(worktree), 'ls-files', '--others', '--exclude-standard', '-z'])
    if rc != 0:
        return None, make_error(
            f'git ls-files failed: {err or f"exit {rc}"}',
            code=ErrorCode.FETCH_FAILURE,
        )
    untracked = [part for part in out.split('\0') if part]
    return tracked + [path for path in untracked if path not in tracked], None


def cmd_source_commit_gate(args):
    """Handle source-commit-gate subcommand.

    Refuses a source-tree commit in ``6-finalize`` when neither sanction
    route is present (open loop-back fix task, rubric §6 inline-correction
    record, or a composed phase-6 manifest step id) and allows it when one is.
    Outside ``6-finalize`` — or for a plan-state-only change — every commit is
    allowed. Reads both signals from the plan directory; writes nothing, not
    even a finding.

    An unresolvable signal reads as absent (fail closed): unreadable tasks or
    findings never sanction a source commit.
    """
    plan_id = getattr(args, 'plan_id', None)
    project_dir = getattr(args, 'project_dir', None)

    if project_dir is not None:
        worktree = Path(project_dir)
        if not worktree.is_dir():
            return make_error(
                f'Worktree path not found: {project_dir}',
                code=ErrorCode.NOT_FOUND,
            )
    else:
        worktree, err = _resolve_analyze_diff_path(args)
        if err is not None and getattr(args, 'changed_paths', None) is None:
            return err
        if worktree is None:
            return make_error(
                'one of --plan-id or --project-dir is required',
                code=ErrorCode.INVALID_INPUT,
            )

    phase = getattr(args, 'phase', None) or _plan_phase(worktree, plan_id)

    changed, git_err = _source_gate_changed_paths(worktree, getattr(args, 'changed_paths', None))
    if git_err is not None:
        return git_err
    assert changed is not None  # narrowing

    plan_dir = _source_gate_plan_dir(worktree, plan_id)
    tasks, tasks_scanned = _source_gate_tasks(plan_dir)
    finding_texts, findings_scanned = _source_gate_finding_texts(plan_dir)

    # The diagnostic names the ids the step route would accept, so it resolves the
    # same composed manifest the commit verb does. The verb passes no step itself —
    # it diagnoses the change, it does not claim one — so the refusal stays a
    # refusal while reporting the real accepted set.
    manifest_steps = _plan_phase_6_steps(plan_dir)
    verdict = evaluate_source_commit_gate(phase, changed, tasks, finding_texts, manifest_steps=manifest_steps)
    verdict['plan_id'] = plan_id
    verdict['tasks_scanned'] = tasks_scanned
    verdict['findings_scanned'] = findings_scanned
    verdict['signals_resolved'] = plan_dir is not None
    return verdict


def _staged_changed_paths(worktree: Path) -> tuple[list[str] | None, dict | None]:
    """Resolve the STAGED path list from the git index.

    The commit gate judges the commit that is about to be made, so it reads the
    INDEX (``git diff --cached``), never the dirty tree. NUL separation keeps
    quoted and space-padded paths verbatim, exactly as the diagnostic verb's
    derivation does. A failed listing fails closed — an unlistable index never
    sanctions a source commit.
    """
    rc, out, err = _run_git_nul_verbatim(['-C', str(worktree), 'diff', '--cached', '--name-only', '-z'])
    if rc != 0:
        return None, make_error(
            f'git diff --cached failed: {err or f"exit {rc}"}',
            code=ErrorCode.FETCH_FAILURE,
        )
    return [part for part in out.split('\0') if part], None


def _plan_phase(worktree: Path, plan_id: str | None) -> str | None:
    """Resolve the plan phase for the commit gate.

    The plan id is ``--plan-id`` when given, else the one the worktree path
    names. The phase is read from the plan's own ``status.json`` field
    ``current_phase``, resolved by :func:`_plan_record_path` (the worktree-
    resident record first — the live one during phase 5+ — then the
    main-anchored live record, then the archived record); never a scan for "the
    first plan found". Returns:

    * the real phase string when the record resolves and carries ``current_phase``;
    * ``'unknown'`` when a plan record EXISTS but its phase cannot be read — the
      gate then fails closed;
    * ``None`` when the worktree names no plan, or names one with no record — a
      runbook-lane worktree, whose commits pass.
    """
    resolved_id = plan_id or _plan_id_from_worktree_path(worktree)
    if not resolved_id:
        return None
    status_path = _plan_record_path(resolved_id, worktree)
    if status_path is None:
        return None
    try:
        data = json.loads(status_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return _UNKNOWN_PHASE
    phase = data.get('current_phase') if isinstance(data, dict) else None
    if isinstance(phase, str) and phase:
        return phase
    return _UNKNOWN_PHASE


def _plan_phase_6_steps(plan_dir: Path | None) -> frozenset[str]:
    """The plan's composed phase-6 manifest step ids, or an empty set.

    Reads ``execution.toon`` in the plan directory (TOON ``phase_6.steps``) — the
    ONE composed manifest the phase-6 dispatcher writes. An absent or unreadable
    manifest yields an empty set, so ``--step`` sanctions nothing: fail closed,
    never "any non-empty string".
    """
    if plan_dir is None:
        return frozenset()
    manifest = plan_dir / 'execution.toon'
    try:
        text = manifest.read_text(encoding='utf-8')
    except OSError:
        return frozenset()
    try:
        data = parse_toon(text)
    except Exception:
        return frozenset()
    if not isinstance(data, dict):
        return frozenset()
    phase_6 = data.get('phase_6')
    if not isinstance(phase_6, dict):
        return frozenset()
    steps = phase_6.get('steps')
    if not isinstance(steps, list):
        return frozenset()
    return frozenset(str(step) for step in steps if isinstance(step, str) and step)


def cmd_push(args):
    """Push the current branch through the pre-push gate-head barrier.

    The finalize push step needs a push with NO commit when the settled tree is
    already clean (the commit was made by the settle step that preceded it). A bare
    ``git push`` there bypassed the gate-head barrier entirely — the gate validated
    one tree and that push could ship another. This verb is the gated form: it reads
    the HEAD being pushed, consults the plan's ``pre-push-quality-gate`` record and
    refuses a mismatch before any ref moves. A plan with no record (an early phase,
    a plan that never ran finalize) is not blocked: nothing was validated, so there
    is nothing to compare.
    """
    worktree, err = _resolve_analyze_diff_path(args)
    if err is not None:
        return err
    assert worktree is not None  # narrowing

    plan_id = getattr(args, 'plan_id', None) or _plan_id_from_worktree_path(worktree)
    rc, head, head_err = _run_git_nul_verbatim(['-C', str(worktree), 'rev-parse', 'HEAD'])
    current_head = head.strip() if rc == 0 else ''
    if not current_head:
        # An unreadable HEAD cannot be compared against the gate record, and a push
        # that skips the comparison is exactly what this verb exists to prevent.
        return make_error(f'git rev-parse HEAD failed: {head_err or f"exit {rc}"}', code=ErrorCode.FETCH_FAILURE)

    from _push_gate import armed_merge_refusal, head_gate_refusal

    gate_refusal = head_gate_refusal(plan_id or '', current_head)
    if gate_refusal is not None:
        gate_refusal.update({'operation': 'push', 'worktree': str(worktree)})
        return gate_refusal

    # Push the SHA just validated, to an explicit refspec: a HEAD that advances between
    # the gate read and the push cannot ship an unvalidated commit, and no
    # ``remote.origin.push`` configuration can redirect the push to another branch.
    branch_rc, branch_out, _branch_err = _run_git_nul_verbatim(
        ['-C', str(worktree), 'symbolic-ref', '--short', '--quiet', 'HEAD']
    )
    branch = branch_out.strip() if branch_rc == 0 else ''
    if not branch:
        return make_error(
            'cannot push a detached HEAD: the validated commit has no branch to ship to',
            code=ErrorCode.INVALID_INPUT,
        )
    # An armed auto-merge / merge-queue entry is bound to the HEAD it was armed for,
    # so a push of a new HEAD is refused while it holds (see `_push_gate`).
    arm_refusal = armed_merge_refusal(branch, str(worktree))
    if arm_refusal is not None:
        arm_refusal.update({'operation': 'push', 'worktree': str(worktree), 'head': current_head})
        return arm_refusal
    rc, _out, push_err = _run_git_nul_verbatim(
        ['-C', str(worktree), 'push', 'origin', f'{current_head}:refs/heads/{branch}'],
        timeout=_PUSH_TIMEOUT_SECONDS,
    )
    if rc != 0:
        return make_error(f'git push failed: {push_err or f"exit {rc}"}', code=ErrorCode.FETCH_FAILURE)
    return {
        'status': 'success',
        'operation': 'push',
        'plan_id': plan_id,
        'worktree': str(worktree),
        'head': current_head,
        'pushed': True,
    }


#: The ``deliverable_id`` a ``6-finalize`` commit that names no step carries.
#: A fixed prefix rather than a serial, a message-derived value or the plan id:
#: a reader that maps a ``kind=change`` id onto an outline deliverable keys on
#: TRAILING DIGITS (``_review_support_validate.deliverable_number``), and this
#: prefix ends in none, so a finalize commit is never read as deliverable work.
_FINALIZE_COMMIT_DELIVERABLE_ID = 'finalize-commit'

#: The ``deliverable_id`` a phase-5 hand-back commit carries — the orchestrator's
#: own commit made outside Step 10a (a quality-gate rewrite, a style fix, a
#: Javadoc fix after the envelope), recorded through ``--record-change``. It
#: shares the no-trailing-digit property for the same reason, and being ONE
#: constant it gives a commit that spans two deliverables' files a single id with
#: no attribution decision to make.
_HAND_BACK_COMMIT_DELIVERABLE_ID = 'handback-commit'


def _commit_changed_paths(worktree: Path, commit_sha: str) -> list[str] | None:
    """The git-sourced path list of one commit, or ``None`` when git cannot list it.

    ``changed_paths`` is the one field the ledger contract forbids a caller to
    compute: it MUST come from git against the just-produced commit. ``--root``
    makes a repository's first commit enumerate like any other, and NUL
    separation keeps quoted and space-padded paths verbatim.

    A MERGE commit has no single changed-path set: ``diff-tree`` against it lists
    nothing, so a row built from it would record an empty ``changed_paths`` and
    still satisfy the SHA-based boundary check. The merge case therefore
    enumerates the FIRST-PARENT diff — the work this commit brought onto the
    branch — which is the one comparison a merge does have.

    That first-parent diff runs with ``--no-renames``: ``git diff`` follows the
    user's rename detection by default, so a file the merge RENAMED would be
    reported at its destination only, and the row would lose the path the merge
    removed. Every path the comparison changed is what the row records, so
    rename detection is turned off here and the paired delete/add both appear.
    ``diff.renames`` is a caller's configuration, and a ledger row must not
    depend on it.
    """
    parents_rc, parents_out, _err = _run_git_nul_verbatim(
        ['-C', str(worktree), 'rev-list', '--parents', '-n', '1', commit_sha]
    )
    if parents_rc != 0:
        return None
    if len(parents_out.split()) > 2:
        rc, out, _err = _run_git_nul_verbatim(
            ['-C', str(worktree), 'diff', '--no-renames', '--name-only', '-r', '-z', f'{commit_sha}^1', commit_sha]
        )
    else:
        rc, out, _err = _run_git_nul_verbatim(
            ['-C', str(worktree), 'diff-tree', '--no-commit-id', '--name-only', '-r', '--root', '-z', commit_sha]
        )
    if rc != 0:
        return None
    return [part for part in out.split('\0') if part]


def _record_commit_change(worktree: Path, commit_sha: str, step: str | None, *, finalize_phase: bool) -> dict[str, Any]:
    """Append the ``kind=change`` ledger row a commit owes.

    The ``5-execute`` boundary refuses unless EVERY branch commit carries a row,
    so each commit owner writes its own: phase 5's Step 10a chain-tail appends a
    deliverable commit's row itself, the boundary settlement does the same per
    attributed group, and this verb records the two commits no settlement owns —
    a ``6-finalize`` commit (dispatcher item 5f(b), the unified-triage inline fix
    at 7c(4a), the architecture refresh) and a phase-5 hand-back commit the
    orchestrator marks with ``--record-change`` (a quality-gate rewrite, a style
    fix, a Javadoc fix after the envelope). The verb is the ONE path those two
    go through, and the only place holding the new SHA, the changed paths and the
    plan's phase together.

    The explicit phase test plus the caller's marker are what keep every row
    single: a ``6-finalize`` commit is recorded unconditionally, while a phase-5
    commit is recorded ONLY when the caller marks it as outside Step 10a — an
    unmarked phase-5 commit is a deliverable commit, whose Step 10a append is its
    one row. So no commit ever gets two.

    ``deliverable_id`` is the composed manifest step id when the caller names one
    (item 5f(b) relays its ``{step_id}``, normalised to the canonical manifest key
    the gate sanctioned on); otherwise
    :data:`_FINALIZE_COMMIT_DELIVERABLE_ID` in ``6-finalize`` and
    :data:`_HAND_BACK_COMMIT_DELIVERABLE_ID`` outside it — neither is mistakable
    for an outline deliverable, and neither needs an attribution decision when
    the commit spans several deliverables' files.

    A failure here does NOT fail the commit — the commit already exists and
    rolling it back is not this verb's business. The row is reported missing
    instead, as ``ledger_recorded: false`` beside the ``ledger_error`` that says
    why, and the CALLER is the party that reads it.

    The ``5-execute`` boundary's ``bookkeeping_gap`` refusal is NOT that reader
    for a ``6-finalize`` commit: the boundary runs at the ``5-execute``
    completion, and such a commit is made AFTER it, so nothing there can see the
    missing row. The boundary does still surface a row the branch owes — a
    phase-5 hand-back commit made before that completion, or any commit (a
    finalize one included) once a loop-back re-enters ``5-execute`` and the
    boundary runs again over the whole branch. So a ``6-finalize`` commit's
    failed row is the caller's to notice and repair, and the
    ``workflow-integration-git`` skill's Commit Changes flow states that
    obligation.

    The row is written to the TARGET tree's own ledger — ``{worktree}/.plan/
    work/change-ledger.jsonl``, the file the ``5-execute`` boundary reads for
    this checkout — never to the caller's cwd-resolved one: when the verb runs
    from another checkout (``--project-dir`` naming a worktree), the default
    resolver would record the commit in the caller's ledger while the guard
    reads the target's, and the guard would then report a recorded commit as
    unrecorded.
    """
    changed_paths = _commit_changed_paths(worktree, commit_sha)
    if changed_paths is None:
        return {'recorded': False, 'error': 'changed_paths_unreadable'}
    if step:
        deliverable_id = step
    elif finalize_phase:
        deliverable_id = _FINALIZE_COMMIT_DELIVERABLE_ID
    else:
        deliverable_id = _HAND_BACK_COMMIT_DELIVERABLE_ID
    try:
        from _ledger_core import append_entry, change_record
        from worktree_sha import compute_worktree_sha
    except ImportError as exc:  # pragma: no cover — the executor maps both modules
        return {'recorded': False, 'deliverable_id': deliverable_id, 'error': f'ledger_unavailable: {exc}'}
    try:
        append_entry(
            change_record(
                deliverable_id=deliverable_id,
                worktree_sha=compute_worktree_sha(worktree),
                commit_sha=commit_sha,
                changed_paths=changed_paths,
            ),
            worktree / '.plan' / 'work' / 'change-ledger.jsonl',
        )
    except OSError as exc:
        return {'recorded': False, 'deliverable_id': deliverable_id, 'error': f'ledger_write_failed: {exc}'}
    return {'recorded': True, 'deliverable_id': deliverable_id}


def _with_ledger_outcome(result: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    """Attach the ledger outcome to a result returned AFTER recording was attempted.

    The commit exists from this point on, so every return — including the
    post-commit push refusals — must carry what happened to its row: the caller
    is the reader D4 makes responsible for a missing one, and a return that
    answered only with the push refusal would hide the very outcome that caller
    has to act on. An empty ``ledger`` (no row was attempted, so no outcome
    exists) leaves the result untouched, which is the pre-existing shape for an
    unmarked phase-5 commit.
    """
    if not ledger:
        return result
    result['ledger_recorded'] = bool(ledger.get('recorded'))
    if 'deliverable_id' in ledger:
        result['ledger_deliverable_id'] = ledger['deliverable_id']
    if 'error' in ledger:
        result['ledger_error'] = ledger['error']
    return result


def cmd_commit(args):
    """Handle the commit subcommand — the single gate-bearing commit path.

    Judges the STAGED commit (``git diff --cached``), not the dirty tree, and
    refuses a ``6-finalize`` source-tree commit without a sanction by returning
    an ERROR result that exits NON-ZERO — never ``status: success, allowed:
    false``. This verb IS the sanctioned path: a raw ``git commit`` in
    ``6-finalize`` is refused by the guard rule on both harnesses.

    Sanctions are the documented ones: an open loop-back fix task, a
    review-rubric section-6 inline-correction record, or a ``--step`` naming a
    step id of the plan's COMPOSED phase-6 manifest. A ``.plan/``-only commit
    always passes. The phase comes from the plan's own ``current_phase`` — never
    a caller-settable ``--phase``. On allow it performs the
    commit (``-F`` message file or ``-m`` message) and, with ``--push``, pushes.

    A committed ``6-finalize`` commit also leaves its own ``kind=change`` ledger
    row through :func:`_record_commit_change`, so the ``5-execute`` boundary
    admits the branch whichever phase made each commit. A commit the
    orchestrator makes during phase 5 outside Step 10a — a quality-gate rewrite,
    a style fix, a Javadoc fix after the envelope — carries the same row when the
    caller marks it with ``--record-change``; an unmarked phase-5 commit records
    nothing, because it is a deliverable commit whose Step 10a append is its one
    row. The result reports the outcome as ``ledger_recorded`` (with
    ``ledger_deliverable_id`` and, when it failed, ``ledger_error``); the commit
    itself stands either way.
    """
    worktree, err = _resolve_analyze_diff_path(args)
    if err is not None:
        return err
    assert worktree is not None  # narrowing

    plan_id = getattr(args, 'plan_id', None)
    phase = _plan_phase(worktree, plan_id)
    staged, git_err = _staged_changed_paths(worktree)
    if git_err is not None:
        return git_err
    assert staged is not None

    plan_dir = _source_gate_plan_dir(worktree, plan_id)
    tasks, tasks_scanned = _source_gate_tasks(plan_dir)
    finding_texts, findings_scanned = _source_gate_finding_texts(plan_dir)

    step = getattr(args, 'step', None)
    manifest_steps = _plan_phase_6_steps(plan_dir)
    verdict = evaluate_source_commit_gate(phase, staged, tasks, finding_texts, step=step, manifest_steps=manifest_steps)
    if verdict.get('allowed') is not True:
        refusal = make_error(verdict['message'], code=ErrorCode.INVALID_INPUT)
        refusal.update(
            {
                'refused': True,
                'reason': verdict.get('reason'),
                'accepted_ids': verdict.get('accepted_ids', []),
                'phase': phase,
                'step': step,
                'changed_paths': staged,
                'source_paths': verdict.get('source_paths'),
                'plan_id': plan_id,
                'tasks_scanned': tasks_scanned,
                'findings_scanned': findings_scanned,
            }
        )
        return refusal

    message_file = getattr(args, 'message_file', None)
    message = getattr(args, 'message', None)
    if message_file is not None:
        commit_args = ['-C', str(worktree), 'commit', '-F', str(message_file)]
    elif message is not None:
        commit_args = ['-C', str(worktree), 'commit', '-m', str(message)]
    else:
        return make_error('one of --message or --message-file is required', code=ErrorCode.INVALID_INPUT)

    rc, _out, err = _run_git_nul_verbatim(commit_args)
    if rc != 0:
        return make_error(f'git commit failed: {err or f"exit {rc}"}', code=ErrorCode.FETCH_FAILURE)

    rc, head, _err = _run_git_nul_verbatim(['-C', str(worktree), 'rev-parse', 'HEAD'])
    commit_hash = head.strip() if rc == 0 else None

    # A commit outside Step 10a owes its own ledger row: a finalize commit always,
    # a phase-5 hand-back commit when the caller marks it. Recorded BEFORE the
    # push, because the commit exists whether or not the push is admitted by the
    # head gate, and a commit with no row is exactly what the 5-execute boundary
    # refuses. An unmarked phase-5 commit records nothing — it is a deliverable
    # commit, and Step 10a's append is its one row (see `_record_commit_change`),
    # so no commit is ever recorded twice.
    record_change = bool(getattr(args, 'record_change', False))
    # The gate reports the CANONICAL step key it sanctioned on, so the row and the
    # result name the manifest's own spelling whatever the caller passed. A verdict
    # that carries no step (plan-only, outside the guarded phase) still records the
    # caller's owning id — canonicalised too, so one owner never records under two
    # spellings — and a caller that passed none keeps it step-less.
    sanctioned_step = verdict.get('step') or (canonicalize_step_key(step) if step is not None else None)
    ledger: dict[str, Any] = {}
    if commit_hash and (phase == _SOURCE_COMMIT_GATE_PHASE or record_change):
        ledger = _record_commit_change(
            worktree, commit_hash, sanctioned_step, finalize_phase=phase == _SOURCE_COMMIT_GATE_PHASE
        )

    pushed = False
    if getattr(args, 'push', False):
        if not commit_hash:
            return _with_ledger_outcome(
                make_error(
                    'cannot push: the new commit SHA could not be read',
                    code=ErrorCode.FETCH_FAILURE,
                ),
                ledger,
            )
        # The push ships exactly the HEAD this commit created. When the plan's
        # pre-push gate recorded a DIFFERENT head, that gate never saw this tree —
        # refuse before the ref moves (see `_push_gate`).
        if commit_hash:
            from _push_gate import armed_merge_refusal, head_gate_refusal

            gate_refusal = head_gate_refusal(plan_id or _plan_id_from_worktree_path(worktree) or '', commit_hash)
            if gate_refusal is not None:
                gate_refusal['commit_hash'] = commit_hash
                return _with_ledger_outcome(gate_refusal, ledger)
        branch_rc, branch_out, _branch_err = _run_git_nul_verbatim(
            ['-C', str(worktree), 'symbolic-ref', '--short', '--quiet', 'HEAD']
        )
        branch = branch_out.strip() if branch_rc == 0 else ''
        if not branch:
            return _with_ledger_outcome(
                make_error(
                    'cannot push a detached HEAD: the committed change has no branch to ship to',
                    code=ErrorCode.INVALID_INPUT,
                ),
                ledger,
            )
        arm_refusal = armed_merge_refusal(branch, str(worktree))
        if arm_refusal is not None:
            arm_refusal['commit_hash'] = commit_hash
            return _with_ledger_outcome(arm_refusal, ledger)
        rc, _out, push_err = _run_git_nul_verbatim(
            ['-C', str(worktree), 'push', 'origin', f'{commit_hash}:refs/heads/{branch}'],
            timeout=_PUSH_TIMEOUT_SECONDS,
        )
        if rc != 0:
            return _with_ledger_outcome(
                make_error(f'git push failed: {push_err or f"exit {rc}"}', code=ErrorCode.FETCH_FAILURE),
                ledger,
            )
        pushed = True

    result: dict[str, Any] = {
        'status': 'success',
        'allowed': True,
        'reason': verdict.get('reason'),
        'phase': phase,
        'step': sanctioned_step,
        'commit_hash': commit_hash,
        'files_changed': len(staged),
        'pushed': pushed,
    }
    if phase == _SOURCE_COMMIT_GATE_PHASE or record_change:
        result['ledger_recorded'] = bool(ledger.get('recorded'))
        if 'deliverable_id' in ledger:
            result['ledger_deliverable_id'] = ledger['deliverable_id']
        if 'error' in ledger:
            result['ledger_error'] = ledger['error']
    return result


def analyze_diff(diff_content: str) -> dict:
    """Analyze diff content to suggest commit parameters."""
    detected_changes: list[str] = []
    suggestions: dict[str, Any] = {
        'type': 'chore',
        'scope': None,
        'detected_changes': detected_changes,
    }

    # Detect file types changed
    files_changed = re.findall(r'^diff --git a/(.+?) b/', diff_content, re.MULTILINE)

    if not files_changed:
        return suggestions

    # Analyze file paths — support Maven, Python, JS, and generic layouts
    src_files = [
        f
        for f in files_changed
        if '/src/' in f or f.startswith('src/') or f.endswith(('.py', '.js', '.ts', '.jsx', '.tsx'))
    ]
    test_files = [f for f in files_changed if is_test_file(f)]
    doc_files = [f for f in files_changed if f.endswith(('.md', '.adoc', '.txt', '.rst'))]
    ci_files = [
        f
        for f in files_changed
        if f.startswith('.github/')
        or f.startswith('.gitlab-ci')
        or f.startswith('.circleci/')
        or f in ('Jenkinsfile', '.travis.yml', 'azure-pipelines.yml')
        or '/ci/' in f
    ]

    # Detect scope from common path — try multiple project layouts
    if src_files:
        paths = [f.split('/') for f in src_files]
        scope_found = False
        # Monorepo prefixes loaded from git-commit-config.json
        for path in paths:
            if scope_found:
                break
            # Monorepo: packages/<name>/src/... or modules/<name>/...
            if len(path) > 1 and path[0] in _MONOREPO_ROOTS:
                suggestions['scope'] = path[1]
                scope_found = True
            # Maven/Gradle: src/main/java/<package>/...
            elif 'main' in path:
                idx = path.index('main')
                if idx + 2 < len(path):
                    suggestions['scope'] = path[idx + 2]
                    scope_found = True
            # Python: <package>/*.py or src/<package>/*.py
            # Only check the last component (file name) to avoid matching
            # directory names like something.py/
            elif path[-1].endswith('.py'):
                # Use first directory component (or second if src/)
                start = 1 if path[0] == 'src' else 0
                if start < len(path) - 1:
                    suggestions['scope'] = path[start]
                    scope_found = True
            # JS/TS: src/<component>/*.{js,ts,jsx,tsx}
            elif path[0] == 'src' and len(path) > 2:
                suggestions['scope'] = path[1]
                scope_found = True
            # Generic: use top-level directory
            elif len(path) > 1:
                suggestions['scope'] = path[0]
                scope_found = True

    # Detect type — count content lines only (exclude diff headers like +++ and ---)
    additions = len(re.findall(r'^\+[^+]', diff_content, re.MULTILINE))
    deletions = len(re.findall(r'^-[^-]', diff_content, re.MULTILINE))

    # Bug fix indicators — check diff metadata, comments, and added/removed lines.
    # Use word boundaries to avoid matching identifiers like errorHandler, fixedWidth.
    bug_pattern = r'\b(fix(?:es|ed)?|bug|bugfix)\b'
    # Primary: diff metadata lines (high confidence)
    diff_headers = '\n'.join(
        line for line in diff_content.split('\n') if line.startswith(('@@', '---', '+++', 'diff '))
    )
    # Secondary: comment lines in added/removed code (medium confidence)
    comment_lines = '\n'.join(
        line
        for line in diff_content.split('\n')
        if (line.startswith('+') or line.startswith('-'))
        and ('// ' in line or '# ' in line or '/* ' in line or '* ' in line)
    )
    if re.search(bug_pattern, diff_headers, re.IGNORECASE) or re.search(bug_pattern, comment_lines, re.IGNORECASE):
        suggestions['type'] = 'fix'
        detected_changes.append('Bug fix patterns detected in diff context')

    # Performance improvement indicators — check comments for perf keywords
    elif (
        re.search(
            r'\b(perf(?:ormance)?|optimi[zs]e|benchmark|latency|throughput|cache|memoize)\b',
            comment_lines,
            re.IGNORECASE,
        )
        and src_files
    ):
        suggestions['type'] = 'perf'
        detected_changes.append('Performance improvement patterns detected in diff context')

    # CI configuration changes
    elif ci_files and not src_files:
        suggestions['type'] = 'ci'
        detected_changes.append('CI configuration files modified')

    # Feature indicators
    elif additions > deletions * 2 and src_files:
        suggestions['type'] = 'feat'
        detected_changes.append('Significant new code added')

    # Test changes
    elif test_files and not src_files:
        suggestions['type'] = 'test'
        detected_changes.append('Test files modified')

    # Documentation
    elif doc_files and not src_files:
        suggestions['type'] = 'docs'
        detected_changes.append('Documentation modified')

    # Refactoring — when additions and deletions are roughly balanced (within 30%
    # of the smaller count), the change is likely restructuring existing code rather
    # than adding or removing functionality. The 0.3 threshold was chosen empirically:
    # pure renames have 0% delta, real refactors rarely exceed 30%, while features
    # typically add 2x+ more lines than they remove.
    elif abs(additions - deletions) < min(additions, deletions) * 0.3:
        suggestions['type'] = 'refactor'
        detected_changes.append('Similar additions/deletions suggests refactoring')

    # Fallback scope: if no scope found from src_files, use top-level directory
    # of first changed file (when it has a directory component)
    if suggestions['scope'] is None and files_changed:
        parts = files_changed[0].split('/')
        if len(parts) > 1:
            suggestions['scope'] = parts[0]

    suggestions['files_changed'] = files_changed[:10]  # Limit to 10

    return suggestions


def _resolve_analyze_diff_path(args) -> tuple[Path | None, dict | None]:
    """Resolve the working tree path for analyze-diff.

    Accepts ``--plan-id`` (primary) or ``--project-dir`` (escape hatch).
    Returns ``(path, None)`` on success or ``(None, error_dict)`` on failure.

    Note: The argument resolution pattern is intentionally repeated across the
    ``_resolve_analyze_diff_path``, ``_resolve_branch_and_path``,
    ``_resolve_project_dir_and_head``, and ``_resolve_project_dir`` helpers in
    this file. Each function is specific to its command's return shape and error
    envelope, so they cannot be collapsed without coupling unrelated subcommands.
    The worktree resolution UNDER them is shared — every one delegates to
    ``file_ops.resolve_plan_context`` — so only the envelope shaping is repeated.
    """
    plan_id: str | None = getattr(args, 'plan_id', None)
    project_dir: str | None = getattr(args, 'project_dir', None)

    if plan_id is not None:
        # ``worktree_path`` already yields the cwd-relative checkout root for a
        # non-worktree plan, so the old explicit non-worktree fallback branch is
        # subsumed by the resolver rather than re-implemented here.
        try:
            path = Path(resolve_plan_context(plan_id, ensure=False).worktree_path)
        except WorktreeResolutionError as exc:
            return None, make_error(str(exc), code=ErrorCode.NOT_FOUND)

        if not path.is_dir():
            return None, make_error(
                f'Worktree path not found: {path}',
                code=ErrorCode.NOT_FOUND,
            )
        return path, None

    elif project_dir is not None:
        # Resolve to an absolute path so a relative ``--project-dir .`` names the
        # real checkout, and a path in a SUBDIRECTORY resolves consistently.
        path = Path(project_dir).resolve()
        if not path.is_dir():
            return None, make_error(
                f'Worktree path not found: {project_dir}',
                code=ErrorCode.NOT_FOUND,
            )
        return path, None

    else:
        return None, make_error(
            'one of --plan-id or --project-dir is required',
            code=ErrorCode.INVALID_INPUT,
        )


def cmd_analyze_diff(args):
    """Handle analyze-diff subcommand.

    Captures the worktree diff in-process via ``git -C {path} diff
    [--cached]`` and feeds the captured stdout to ``analyze_diff()``. The
    caller no longer needs to materialize a temp file.

    Accepts ``--plan-id`` (primary) or ``--project-dir`` (escape hatch).
    The deprecated ``--worktree-path`` flag has been removed.
    """
    worktree_path, err = _resolve_analyze_diff_path(args)
    if err is not None:
        return err

    assert worktree_path is not None  # narrowing

    cmd = ['git', '-C', str(worktree_path), 'diff']
    if args.cached:
        cmd.append('--cached')

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
    except subprocess.CalledProcessError as exc:
        return make_error(
            f'git diff failed (exit {exc.returncode}): {exc.stderr.strip()}',
            code=ErrorCode.FETCH_FAILURE,
        )
    except subprocess.TimeoutExpired:
        return make_error('git diff timed out after 30 seconds', code=ErrorCode.FETCH_FAILURE)
    except FileNotFoundError:
        return make_error('git executable not found on PATH', code=ErrorCode.FETCH_FAILURE)

    suggestions = analyze_diff(result.stdout)

    return {'mode': 'analysis', 'suggestions': suggestions, 'status': 'success'}


# ============================================================================
# DETECT-ARTIFACTS SUBCOMMAND
# ============================================================================

# Artifact patterns loaded from standards/artifact-patterns.json
SAFE_ARTIFACT_PATTERNS: list[str] = _ARTIFACT_CONFIG.get('safe_patterns', [])
UNCERTAIN_ARTIFACT_PATTERNS: list[str] = _ARTIFACT_CONFIG.get('uncertain_patterns', [])


def get_gitignored_files(root: Path) -> set[str] | None:
    """Return the relative paths gitignored under ``root``, or ``None``.

    ``None`` means the ignore set could NOT be determined — ``root`` is not
    inside a git repo, git is unavailable, or the query failed or timed out. It
    is deliberately distinct from an empty set: empty asserts "nothing here is
    ignored", whereas ``None`` asserts nothing at all. Collapsing the two lets
    an unreadable ignore set be reported as a tree with no ignored files, which
    is how a running plan's own live ``.plan/local`` state reached the
    auto-deletable bucket.

    ``--directory`` is load-bearing twice over. It collapses a fully-ignored
    directory to a single trailing-slash entry, which is the form
    :func:`_split_ignored` partitions on and :func:`_is_ignored` prefix-matches
    — without it that arm receives no input and can never fire for any path. It
    also keeps the query small enough to finish: measured on this repository the
    flagged query returns 207 entries against 213256 unflagged, and the
    unflagged form routinely exceeded the observation's timeout.

    ``-z`` is load-bearing for the same reason it is in
    :func:`get_tracked_files`: with ``core.quotePath`` at its default, git
    QUOTES any pathname carrying non-ASCII bytes or a newline, and the quoted
    spelling never equals the ``rel`` :func:`scan_artifacts` computes — so the
    exclusion silently misses exactly those paths.
    """
    return _observe_z(root, ['ls-files', '--others', '--ignored', '--exclude-standard', '--directory', '-z'])


def get_tracked_files(root: Path) -> set[str] | None:
    """Return the paths tracked by git relative to ``root``, or ``None``.

    ``git ls-files --cached -z`` runs against ``root`` so results are relative
    to it — matching the ``rel`` computation in :func:`scan_artifacts` even when
    ``root`` is a subdirectory of a repo. Tracked files must never be classified
    as ``safe`` artifacts: a filename matching a safe glob may be a committed
    fixture the developer intends to keep.

    ``None`` means trackedness could NOT be determined, and is deliberately
    distinct from an empty set. Empty asserts "nothing here is tracked", which
    would let every match be promoted to ``safe``; ``None`` asserts nothing, and
    :func:`scan_artifacts` fails closed on it. Returning ``set()`` for an
    unreadable oracle is the fail-OPEN direction on a delete-these-files
    surface.

    ``-z`` is what makes the returned spelling comparable to ``rel`` at all.
    Under the newline form, ``core.quotePath`` (default true) quotes any
    pathname with non-ASCII bytes or a newline, and a per-line ``.strip()``
    additionally destroys leading and trailing spaces — so the ``rel in
    tracked`` demotion missed for precisely those names and offered a tracked,
    committed fixture for deletion.
    """
    return _observe_z(root, ['ls-files', '--cached', '-z'])


def _compile_patterns(patterns: list[str]) -> list[re.Pattern]:
    """Compile glob-style patterns into regex for single-pass matching.

    Uses ``fnmatch.translate()`` for simple glob patterns and placeholder-based
    conversion for ``**`` recursive directory patterns (which fnmatch does not
    support).
    """
    compiled = []
    for pattern in patterns:
        if '**' in pattern:
            # fnmatch doesn't support **; convert manually using placeholders
            # to prevent double-replacement (e.g., * inside (.*/)?).
            regex = pattern.replace('.', r'\.')
            regex = regex.replace('**/', '\x00DIR\x00')
            regex = regex.replace('**', '\x00STAR\x00')
            regex = regex.replace('*', '[^/]*')
            regex = regex.replace('\x00DIR\x00', '(.*/)?')
            regex = regex.replace('\x00STAR\x00', '.*')
            compiled.append(re.compile(f'^{regex}$'))
        else:
            compiled.append(re.compile(fnmatch.translate(pattern)))
    return compiled


_SAFE_REGEXES = _compile_patterns(SAFE_ARTIFACT_PATTERNS)
_UNCERTAIN_REGEXES = _compile_patterns(UNCERTAIN_ARTIFACT_PATTERNS)


# Directories to skip entirely during traversal — large and never useful to scan.
# Only directories that are NEVER artifact-matched themselves. Directories
# like __pycache__, .eggs, .next must NOT be skipped since they match
# safe/uncertain artifact patterns.
_SKIP_DIRS = set(_ARTIFACT_CONFIG.get('skip_dirs', ['.git', 'node_modules']))


#: Name of the plan-state directory. Defined HERE, above :func:`scan_artifacts`,
#: because that scan's unconditional plan-state exclusion is its first reader;
#: the worktree subcommands further down are later readers of the same constant.
_PLAN_DIR_NAME = os.environ.get('PLAN_DIR_NAME', '.plan')


def _is_nested_git_boundary(dir_path: str) -> bool:
    """Whether ``dir_path`` is a nested git repository, worktree, or submodule.

    A directory that itself contains a ``.git`` entry — a directory for an
    embedded repo/submodule, a file for a linked worktree — is a separate
    checkout. ``git ls-files`` never descends across such a boundary, so
    ``scan_artifacts`` must not either: those files are not committable to the
    scanned repository, and a running plan's live worktree — its in-flight
    ``logs/work.log`` and build caches — lives at exactly such a boundary.
    """
    return os.path.exists(os.path.join(dir_path, '.git'))


def _split_ignored(ignored: set[str]) -> tuple[set[str], tuple[str, ...]]:
    """Partition a git-reported ignore set into file entries and dir prefixes.

    ``git ls-files --others --ignored --exclude-standard`` enumerates ignored
    *files* individually, but collapses a fully-ignored directory — notably a
    nested repo/worktree boundary — to a single trailing-slash entry rather
    than listing its contents. Splitting the set lets the caller exclude every
    path *beneath* such a directory; a plain membership test matches only the
    directory entry itself and misses all of its descendants.
    """
    files = {p for p in ignored if not p.endswith('/')}
    dirs = tuple(p for p in ignored if p.endswith('/'))
    return files, dirs


def _is_ignored(rel_posix: str, ignored_files: set[str], ignored_dirs: tuple[str, ...]) -> bool:
    """Whether ``rel_posix`` is a gitignored file or lives under a gitignored dir.

    ``rel_posix`` is a ``/``-separated path relative to the scan root, matching
    the spelling ``git ls-files`` emits. Membership covers an individually
    listed ignored file; the prefix test covers every path beneath a collapsed
    ignored directory entry (see :func:`_split_ignored`).
    """
    return rel_posix in ignored_files or rel_posix.startswith(ignored_dirs)


def _is_plan_state(rel_posix: str) -> bool:
    """Whether ``rel_posix`` lives inside the scan ROOT's own plan-state directory.

    Keyed on the first path segment, so it holds for the scan root itself — the
    case :func:`_is_nested_git_boundary` cannot cover, since that prunes only
    checkouts nested *below* the root. From phase-5 onward a plan's cwd is
    pinned to its own worktree and ``cmd_detect_artifacts`` defaults ``--root``
    to ``Path.cwd()``, so the run's live audit trail sits directly under the
    scan root.

    The test is deliberately independent of every ignore mechanism: it must hold
    under ``--no-gitignore``, under a ``.gitignore`` carrying no ``.plan`` rule,
    and under a :func:`get_gitignored_files` that returns ``None`` or an
    empty-but-successful set. Each of those defeats an ignore-based exclusion,
    which is why the guarantee cannot be attributed to ``.gitignore``.
    """
    return rel_posix.split('/', 1)[0] == _PLAN_DIR_NAME


def scan_artifacts(root: Path, respect_gitignore: bool = True) -> dict:
    """Scan directory for committable artifacts.

    Returns dict with 'safe' (auto-deletable) and 'uncertain' (needs confirmation) lists.
    Files already covered by .gitignore are excluded by default since they
    cannot be accidentally committed. Exclusion honours git's full ignore set,
    including a fully-ignored directory that ``git ls-files`` reports as a
    single collapsed entry (every path beneath it is excluded, not just the
    directory itself).

    A nested git repository or worktree (submodule, linked worktree) below the
    scan root is never traversed: its contents are a separate checkout and are
    not committable to the scanned repository.

    A path whose first segment is the plan-state directory is excluded
    UNCONDITIONALLY (:func:`_is_plan_state`) — before, and independent of, the
    ignore oracle. That exclusion is what keeps a plan's finalize from offering
    the run's own live artifacts (its in-flight ``logs/work.log`` and build
    caches) for deletion when the plan's own worktree IS the scan root, which is
    the normal phase-5-onward state. It is stated as unconditional because each
    of ``--no-gitignore``, a ``.gitignore`` carrying no ``.plan`` rule, and an
    empty-but-successful ignore set defeats an ignore-based exclusion. A plan
    worktree nested *beneath* the scan root is covered by the never-traversed
    rule above instead.

    Uses a single directory traversal with compiled regex patterns instead
    of multiple Path.glob() calls, improving performance on large repos.
    Skips known large directories (node_modules, .git, etc.) early to avoid
    unnecessary traversal.

    Tracked files are never reported as ``safe`` — even when a filename
    matches a safe glob, a tracked entry may be an intentional fixture
    (e.g., a committed ``*.log`` used by a test). Matching tracked files
    are routed to ``uncertain`` so the caller can confirm before any
    deletion.

    When the ignore set cannot be READ at all (:func:`get_gitignored_files`
    returns ``None``), the scan does not fall back to "nothing is ignored" —
    that reading is what let a running plan's own live ``.plan/local`` state be
    offered for deletion. Instead ``safe`` is left empty, every match is routed
    to ``uncertain``, and ``gitignore_resolved: False`` is published so the
    caller can tell a scan that found nothing to clean from one that could not
    determine what was safe to clean.
    """
    gitignore_resolved = True
    if respect_gitignore:
        reported = get_gitignored_files(root)
        if reported is None:
            # The ignore set is UNKNOWN, not empty. Proceeding as though nothing
            # were ignored would offer the entire ignored tree — a running
            # plan's own live state included — in the auto-deletable bucket, so
            # the scan degrades to reporting every match as 'uncertain' and
            # publishes the degradation rather than hiding it behind a
            # confident-looking empty exclusion set.
            gitignore_resolved = False
            reported = set()
    else:
        reported = set()
    ignored_files, ignored_dirs = _split_ignored(reported)

    # The tracked oracle fails closed on the same terms as the ignore oracle
    # above: both feed the one promotion decision below, so an unknown answer
    # from either must not promote anything to 'safe'. An empty tracked set
    # would assert every match untracked and auto-deletable.
    tracked = get_tracked_files(root)
    tracked_resolved = tracked is not None
    if tracked is None:
        tracked = set()

    safe: list[str] = []
    uncertain: list[str] = []

    root_str = str(root)
    for dirpath_str, dirnames, filenames in os.walk(root_str):
        # Prune directories we never need to descend into
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        # Never descend into a nested git repository/worktree/submodule — its
        # contents belong to a separate checkout and a running plan's live
        # worktree lives at such a boundary (see _is_nested_git_boundary).
        dirnames[:] = [d for d in dirnames if not _is_nested_git_boundary(os.path.join(dirpath_str, d))]

        for filename in filenames:
            # Normalised ONCE, here, so every consumer below sees the same
            # spelling. os.path.relpath returns OS-native separators while the
            # oracles return the '/'-spelled paths git emits; normalising per
            # consumer instead let the ignore check speak '/' while the pattern
            # match and the `rel in tracked` demotion still spoke '\', so on a
            # '\'-separator platform a nested tracked artifact missed the
            # demotion and reached the auto-deletable bucket.
            rel = os.path.relpath(os.path.join(dirpath_str, filename), root_str).replace(os.sep, '/')
            # The scan root's OWN plan state is dropped first and
            # unconditionally, so no ignore-mechanism outcome can admit it.
            if _is_plan_state(rel):
                continue
            if _is_ignored(rel, ignored_files, ignored_dirs):
                continue

            # Check safe patterns first, but demote tracked files to
            # 'uncertain' so committed fixtures are never auto-deleted.
            if any(rx.match(rel) for rx in _SAFE_REGEXES):
                if rel in tracked or not gitignore_resolved or not tracked_resolved:
                    uncertain.append(rel)
                else:
                    safe.append(rel)
            elif any(rx.match(rel) for rx in _UNCERTAIN_REGEXES):
                uncertain.append(rel)

    return {
        'safe': sorted(safe),
        'uncertain': sorted(uncertain),
        'total': len(safe) + len(uncertain),
        # Whether each oracle this scan applied is trustworthy. Either being
        # False means 'safe' is empty by construction and every match was
        # routed to 'uncertain' — the caller must not read that empty 'safe'
        # as "nothing to clean". They are published separately because they
        # fail for different reasons and a caller may want to say which.
        'gitignore_resolved': gitignore_resolved,
        'tracked_resolved': tracked_resolved,
    }


def cmd_detect_artifacts(args):
    """Handle detect-artifacts subcommand.

    An indeterminate ignore set under default flags is an ERROR, not a result.
    The output contract tells every caller to branch on ``status``, so returning
    ``status: 'success'`` carrying ``gitignore_resolved: False`` made a scan
    whose ignore oracle could not be read at all indistinguishable from one that
    genuinely resolved a clean tree. The gate is on the ignore oracle ONLY —
    ``tracked_resolved`` keeps its existing degradation, in which ``safe`` is
    empty by construction and every match is routed to ``uncertain``.

    ``--no-gitignore`` is the supported way to scan a tree with no readable
    ignore set, and it is safe because the plan-state exclusion
    (:func:`_is_plan_state`) does not depend on the ignore mechanism.
    """
    root = Path(args.root) if args.root else Path.cwd()

    if not root.is_dir():
        return make_error(f'Directory not found: {root}', code=ErrorCode.NOT_FOUND)

    respect_gitignore = not args.no_gitignore
    result = scan_artifacts(root, respect_gitignore=respect_gitignore)
    if respect_gitignore and not result['gitignore_resolved']:
        return make_error(
            'Ignore set could not be determined for the scan root; refusing to '
            'report artifacts. Pass --no-gitignore to scan a tree with no '
            'readable ignore set.',
            code=ErrorCode.FETCH_FAILURE,
            root=str(root),
        )
    result['root'] = str(root)
    result['status'] = 'success'
    return result


# ============================================================================
# WORKTREE SUBCOMMANDS
# ============================================================================
#
# Two-state contract per §9 of the solution outline:
#   • ``--plan-id X`` is REQUIRED — every worktree subcommand operates on
#     a worktree, so a plan id is non-negotiable.
#   • Path resolution for ``worktree-path``/``worktree-remove``/``worktree-list``
#     goes through ``file_ops.resolve_plan_context``, the single plan-context
#     resolver, which owns the ``manage-status get-worktree-path`` channel.
#   • ``worktree-create`` computes the path from
#     ``get_worktree_root() / plan_id`` (the only verb that materializes a
#     new worktree on disk), runs ``git worktree add``, then writes
#     ``metadata.worktree_path`` / ``worktree_branch`` / ``use_worktree``
#     via ``manage-status metadata --set`` so subsequent verbs can
#     resolve the path through the canonical channel.

_BOOTSTRAP_TIMEOUT_SECONDS = 120


def _executor_path() -> Path | None:
    """Locate the ``.plan/execute-script.py`` executor via the uniform cwd rule.

    Resolves the executor cwd-relatively (ADR-002, via
    ``file_ops.get_executor_path()``) — worktree-resident during phase-5+, main
    during the finalize regenerate-on-main path. Returns ``None`` when the plan
    root cannot be resolved (no ``.plan/local`` ancestor of cwd) or the executor
    file is absent (fresh repo, before ``/marshall-steward`` regeneration).
    """
    try:
        candidate = get_executor_path()
    except RuntimeError:
        return None
    return candidate if candidate.exists() else None


# ---------------------------------------------------------------------------
# Post-rebase executor refresh
# ---------------------------------------------------------------------------
#
# The per-tree executor is DERIVED state: it embeds a notation→path map
# generated from the bundle tree as it stood when the worktree was materialised
# (``prepare_execute._generate_worktree_executor``). A rebase replays the branch
# onto a newly-fetched ``origin/{base}``, and when those upstream commits added,
# removed, or renamed a bundle script the embedded map stops describing the
# tree — every later dispatch in that worktree then resolves against a stale map
# and a notation introduced upstream cannot resolve at all.
#
# The refresh lives here rather than in any caller because EVERY finalize rebase
# routes through ``worktree-rebase-to`` — this verb is the single seam, and it
# already knows whether the rebase actually replayed anything. Callers today
# include ``finalize-step-sync-baseline`` (``order: 1``), ``automatic-review``
# (``order: 30``, refusal-recovery path) and ``branch-cleanup`` (``order: 70``);
# that roster is illustrative, not a closed set, and the placement is chosen so a
# NEW caller inherits the refresh without having to know it exists.

_GENERATE_EXECUTOR_PATH = resolve_sibling_skill_path(
    Path(__file__), 'plan-marshall', 'skills/tools-script-executor/scripts/generate_executor.py'
)

_EXECUTOR_REFRESH_TIMEOUT_SECONDS = 120

#: The refresh verdict for a rebase that replayed nothing. Shared by both
#: no-op paths (``state == 'clean'``, and a rebase whose pre/post SHAs match)
#: so the two report identically: no replay means no upstream file entered the
#: tree, so the embedded notation map cannot have drifted and the probe is
#: skipped rather than paid for on every finalize entry.
_EXECUTOR_REFRESH_NOT_REPLAYED: dict[str, Any] = {
    'executor_drift': 'ok',
    'executor_regenerated': False,
    'executor_detail': 'no commits replayed; executor cannot have drifted',
}


def _run_generate_executor(worktree_path: Path, verb: str, *extra: str) -> tuple[int, str, str]:
    """Invoke ``generate_executor.py {verb}`` against ``worktree_path``.

    The subprocess seam for the post-rebase refresh — isolated as its own
    function so the decision logic above it is testable without a vendored
    bundle tree. ``cwd`` is pinned to the worktree because the generator
    resolves its OUTPUT location by walking up from cwd; without the pin a
    refresh would write main's executor instead (the same trap
    ``prepare_execute`` documents). ``--marketplace-root`` pins bundle
    DISCOVERY only.

    Returns ``(returncode, stdout, stderr)``; never raises.
    """
    try:
        result = subprocess.run(
            [
                'python3',
                str(_GENERATE_EXECUTOR_PATH),
                verb,
                '--marketplace-root',
                str(worktree_path),
                *extra,
            ],
            cwd=str(worktree_path),
            capture_output=True,
            text=True,
            timeout=_EXECUTOR_REFRESH_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        return 127, '', 'python3 executable not found on PATH'
    except subprocess.TimeoutExpired:
        return 124, '', f'generate_executor {verb} timed out'
    return result.returncode, result.stdout, result.stderr


def _refresh_worktree_executor(worktree_path: Path) -> dict[str, Any]:
    """Regenerate the worktree executor when the rebase changed the script set.

    Probes ``generate_executor drift`` — which compares the executor's EMBEDDED
    mappings against the live bundle state, so it answers "did the script set
    change?" precisely rather than by guessing from changed paths — and
    regenerates only on a positive ``drift`` verdict.

    **An indeterminate verdict regenerates nothing.** A tree with no vendored
    ``marketplace/bundles`` (every consumer project of plan-marshall) cannot
    produce a meaningful drift answer, and generating there can exit 0 having
    written nothing — replacing a working executor with an empty one. That
    outcome is strictly worse than the stale map this refresh guards against:
    a stale map fails one dispatch loudly and is repairable via
    ``/marshall-steward``, while an empty executor breaks every dispatch. So
    ``unknown`` is REPORTED on the payload and acted on by nobody.

    **Non-fatal by contract.** The rebase has already succeeded and moved HEAD
    by the time this runs; converting a refresh failure into a rebase failure
    would make callers abort a rebase that worked. Every failure mode is
    reported in the return value and none is raised.

    Returns ``{executor_drift, executor_regenerated, executor_detail}`` where
    ``executor_drift`` is ``'ok'`` / ``'drift'`` / ``'unknown'``.
    """
    if not _GENERATE_EXECUTOR_PATH.exists():
        return {
            'executor_drift': 'unknown',
            'executor_regenerated': False,
            'executor_detail': f'generator not found at {_GENERATE_EXECUTOR_PATH}',
        }

    rc, stdout, stderr = _run_generate_executor(worktree_path, 'drift')
    drift_status = ''
    if rc == 0:
        try:
            drift_status = str(parse_toon(stdout).get('drift_status') or '')
        except (ValueError, AttributeError):
            drift_status = ''
    if drift_status not in ('ok', 'drift'):
        return {
            'executor_drift': 'unknown',
            'executor_regenerated': False,
            'executor_detail': (
                f'drift probe returned no usable verdict (rc={rc}): {(stderr or stdout).strip()[:200] or "no output"}'
            ),
        }
    if drift_status == 'ok':
        return {
            'executor_drift': 'ok',
            'executor_regenerated': False,
            'executor_detail': 'script set unchanged by the rebase; executor left as-is',
        }

    gen_rc, gen_out, gen_err = _run_generate_executor(worktree_path, 'generate')
    if gen_rc != 0:
        return {
            'executor_drift': 'drift',
            'executor_regenerated': False,
            'executor_detail': (
                f'script set drifted but regeneration failed (rc={gen_rc}): '
                f'{(gen_err or gen_out).strip()[:200] or "no output"} — '
                f'run {STEWARD_COMMAND} to repair the executor'
            ),
        }
    # The verdict is derived from ON-DISK reality, never from generation intent.
    # ``prepare_execute._generate_worktree_executor`` states the same rule for
    # the same generator: a run that exits 0 having written nothing (anchoring
    # landed nowhere) is NOT a success, and reporting it as one would claim a
    # refreshed executor that does not exist.
    landed = executor_landed(worktree_executor_path(worktree_path))
    if not landed:
        return {
            'executor_drift': 'drift',
            'executor_regenerated': False,
            'executor_detail': (
                'script set drifted and regeneration exited 0, but no executor '
                f'landed at {worktree_executor_path(worktree_path)} — '
                f'run {STEWARD_COMMAND} to repair the executor'
            ),
        }
    return {
        'executor_drift': 'drift',
        'executor_regenerated': True,
        'executor_detail': 'script set changed by the rebase; worktree executor regenerated',
    }


def _manage_status_call(
    subcommand: str,
    *extra_args: str,
    timeout: int = 30,
) -> tuple[int, str, str]:
    """Invoke ``plan-marshall:manage-status:manage-status`` via the executor.

    Returns ``(returncode, stdout, stderr)`` (raw, not stripped). When the
    executor cannot be located, returns ``(127, '', '<reason>')`` so the
    caller can surface a clean TOON error rather than crashing.
    """
    executor = _executor_path()
    if executor is None:
        return 127, '', 'plan-marshall executor not available (.plan/execute-script.py missing)'
    try:
        result = subprocess.run(
            [
                'python3',
                str(executor),
                'plan-marshall:manage-status:manage-status',
                subcommand,
                *extra_args,
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return 127, '', 'python3 executable not found on PATH'
    except subprocess.TimeoutExpired:
        return 124, '', f'manage-status {subcommand} timed out after {timeout} seconds'
    return result.returncode, result.stdout, result.stderr


def _read_metadata_field(plan_id: str, field: str) -> str:
    """Best-effort read of ``status.metadata.<field>`` via manage-status.

    Returns the string value when the field is present, or ``''`` when
    the call fails, the field is absent, or parsing the TOON output
    raises. Used by branch-name lookups during ``worktree-remove`` and
    ``worktree-list`` where missing metadata is a soft signal, not a
    hard error.
    """
    rc, stdout, _stderr = _manage_status_call('metadata', '--plan-id', plan_id, '--get', '--field', field)
    if rc != 0:
        return ''
    try:
        parsed = parse_toon(stdout)
    except Exception:  # defensive against TOON drift
        return ''
    if parsed.get('status') != 'success':
        return ''
    value = parsed.get('value')
    return str(value) if value is not None else ''


def _resolve_worktree_path_for_plan(plan_id: str) -> tuple[Path | None, dict | None]:
    """Resolve the DEDICATED worktree path for ``plan_id``.

    Returns ``(path, None)`` on success, ``(None, error_dict)`` on
    failure. The error dict is a fully-formed TOON-shaped payload ready
    to return from a subcommand handler.

    Delegates to the single plan-context resolver. Unlike the generic worktree
    face, this helper REFUSES a plan that has no dedicated worktree — its
    callers (``worktree-path``, ``branch-sync-state``) are worktree verbs, and
    silently answering with the main checkout would be a fabrication. The
    ``has_worktree`` face is what makes that refusal expressible without
    re-reading ``status.metadata``.
    """
    try:
        context = resolve_plan_context(plan_id, ensure=False)
        has_worktree = context.has_worktree
    except WorktreeResolutionError as exc:
        return None, {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'plan_resolution_failed',
            'message': str(exc),
        }

    if not has_worktree:
        return None, {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'plan_resolution_failed',
            'message': (
                'No worktree configured for this plan — status.metadata.use_worktree is false or worktree_path is unset'
            ),
        }

    # Still reachable despite the has_worktree check above: that check caches
    # the (worktree_state, worktree_path) query, so no SECOND query happens
    # here — but PlanContext._resolve_worktree_face raises on its own for a
    # self-contradictory payload, one published as worktree_state=materialized
    # with an EMPTY path. The message must therefore be the exception's own
    # text: "No worktree configured" is provably false at this point
    # (has_worktree just returned true, so the state IS materialized), and
    # would send the caller looking for the wrong defect.
    try:
        return Path(context.worktree_path), None
    except WorktreeResolutionError as exc:
        return None, {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'plan_resolution_failed',
            'message': str(exc),
        }


def _produce_worktree_executor(
    worktree_path: Path, plan_id: str, *, allow_copy: bool = True, detached: bool = False
) -> dict[str, Any]:
    """Produce the worktree executor through ``prepare_execute``'s shared seam.

    Imported at call time rather than at module scope. ``prepare_execute`` can be
    the process entrypoint and then loads THIS module by path
    (``_load_git_workflow``) to reuse ``cmd_worktree_create``; a module-scope
    import would therefore pull a second ``prepare_execute`` instance in while the
    first is still executing. Deferring keeps this module's body free of that
    reentrancy. The call-time import can still land on a second instance when the
    caller IS ``prepare_execute`` — inert, because the seam keeps no module state.

    ``allow_copy`` is forwarded unchanged: creation may fall back to main's
    executor, a refresh may not (it would restore the very staleness it is asked
    to remove).

    ``detached`` is forwarded too: the base-sha evidence tree may generate once
    more against the installed plugin cache after marketplace-anchored generation
    lands nothing, so a consumer repository's base run gets a runnable executor
    without inheriting main's paths. Every other caller keeps the historical
    order.

    Returns ``{executor_in_worktree, executor_produced, executor_detail,
    executor_source?, executor_reason?}`` exactly as the seam reports it; the
    caller decides which fields belong in its own payload.
    """
    from prepare_execute import produce_worktree_executor

    return produce_worktree_executor(worktree_path, plan_id, allow_copy=allow_copy, detached=detached)


def cmd_worktree_executor_refresh(args):
    """Regenerate this plan's worktree executor through the production seam.

    A plan may add, remove or rename a script verb in its own branch. The
    executor embeds a notation map generated from the bundle tree as it stood
    when the worktree was materialised, so a notation the branch introduces
    cannot resolve until that map is rebuilt. The rebuild must not be a direct
    interpreter call to ``generate_executor.py``: the guard refuses that shape,
    and no caller should spell the generator by path. This verb is the
    sanctioned route — it resolves the worktree through the canonical
    plan-context channel and re-runs the SAME seam ``worktree-create`` and the
    phase-5 move-in use, so one mechanism produces the artifact.

    Reports ``executor_regenerated`` from the confirmed on-disk outcome (a newly
    written slot, or a byte-identical slot the generator declared unchanged — never
    from an exit code or generation intent alone) and ``executor_detail``, forwarding
    the seam's optional ``executor_source`` / ``executor_reason`` when present. **The
    copy-from-main fallback is
    disabled here**: it would restore main's older surface over the branch's, which
    is the staleness this verb is called to remove, and a caller told
    "regenerated" would run the new verb against a map that does not know it.
    Non-fatal by contract: the verdict rides the payload instead of an error
    status, so a caller that only checks the exit code is told the truth by the
    boolean rather than by a success that means "the verb ran".

    A worktree that cannot be resolved through the plan-context channel falls
    back to the structural probe ``get_worktree_root() / {plan_id}``. That
    fallback is what makes the verb usable from a runbook-lane worktree at all:
    the lane never runs the phases that write ``status.metadata.worktree_path``,
    so the canonical read answers with nothing for a lane id while its worktree
    demonstrably exists on disk. Without it the lane's blocker-on-false rule would
    turn a resolvable worktree into a stopped run.
    """
    plan_id = args.plan_id
    worktree, error = _resolve_worktree_path_for_plan(plan_id)
    if error is not None:
        worktree = _structural_worktree_probe(plan_id)
        if worktree is None:
            return error
    verdict = _produce_worktree_executor(worktree, plan_id, allow_copy=False)
    executor_path = worktree_executor_path(worktree)
    payload = {
        'status': 'success',
        'plan_id': plan_id,
        'worktree': str(worktree),
        'executor_path': str(executor_path),
        'executor_in_worktree': verdict['executor_in_worktree'],
        'executor_regenerated': verdict['executor_produced'],
        'executor_detail': verdict['executor_detail'],
    }
    for optional_field in ('executor_source', 'executor_reason'):
        if optional_field in verdict:
            payload[optional_field] = verdict[optional_field]
    return payload


def _detect_pw_wrapper(worktree: Path) -> Path | None:
    """Locate a pyprojectx wrapper in the worktree, preferring Unix `pw`."""
    for name in ('pw', 'pw.bat', 'pwx'):
        candidate = worktree / name
        if candidate.exists():
            return candidate
    return None


def _bootstrap_pyprojectx(worktree: Path) -> tuple[str, str]:
    """Best-effort pre-bootstrap of pyprojectx in a freshly-created worktree.

    Runs ``./pw --version`` so pyprojectx populates ``.pyprojectx`` while ``uv``
    is still on PATH. Returns ``(status, detail)`` where status is
    ``ok``, ``skipped``, or ``warning``. The caller treats this strictly as
    advisory — failures never fail ``cmd_worktree_create``.
    """
    wrapper = _detect_pw_wrapper(worktree)
    if wrapper is None:
        return 'skipped', 'no pw wrapper found in worktree'
    try:
        result = subprocess.run(
            [str(wrapper), '--version'],
            cwd=str(worktree),
            capture_output=True,
            text=True,
            timeout=_BOOTSTRAP_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 'warning', f'bootstrap invocation failed: {exc}'
    if result.returncode != 0:
        stderr_tail = (result.stderr or '').strip().splitlines()[-1:]
        detail = stderr_tail[0] if stderr_tail else f'exit {result.returncode}'
        return 'warning', detail
    return 'ok', ''


def _ensure_worktree_plan_local_real(worktree: Path) -> tuple[bool, str]:
    """Materialize ``worktree/.plan/local`` as a fully REAL directory — NO symlinks.

    Under the move-based model (ADR-002) the worktree owns a fully real
    ``.plan/local``; nothing under it is a symlink. The genuinely-shared
    cross-session corpora (``merge.lock``, ``run-configuration.json``,
    ``lessons-learned``) are reached by the main-anchored resolver
    :func:`marketplace_paths.resolve_main_anchored_path`, NOT by filesystem
    symlinks. The executor and the plan directory are MOVED in by
    ``prepare_execute`` (the ``wt_executor`` / plan-dir slots), so neither is
    symlinked here — a symlink placeholder would only be one the move-in must
    then replace.

    This function therefore creates ``worktree/.plan/local`` as a real directory
    and creates NOTHING else: in particular it does NOT create
    ``.plan/local/plans`` (the move-in lands that real directory). The blanket
    ``.plan/local`` symlink and the ``execute-script.py`` symlink that earlier
    revisions created here are gone.

    Returns ``(success, error_message)`` — ``error_message`` is non-empty on a
    genuine mkdir / OS failure, and on a ``.plan`` that is a symlink or whose
    ``local`` entry resolves outside the worktree: either would let this "real
    directory" guarantee hand back a boundary in another checkout.
    """
    plan_dir = worktree / _PLAN_DIR_NAME
    if plan_dir.is_symlink():
        return False, (
            f'refusing to materialize {plan_dir}: it is a symlink, so the boundary it names can live outside {worktree}'
        )
    plan_local = plan_dir / 'local'
    # A pre-existing symlink (a worktree created by an older symlinking revision,
    # or manual intervention) would let mkdir(exist_ok=True) succeed while leaving
    # the symlink in place — violating the fully-REAL guarantee. Unlink it first;
    # unlink(missing_ok=True) avoids a TOCTOU check-then-act race.
    if plan_local.is_symlink():
        try:
            plan_local.unlink(missing_ok=True)
        except OSError as exc:
            return False, f'failed to remove existing {_PLAN_DIR_NAME}/local symlink: {exc}'
    try:
        plan_local.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return False, f'failed to create real {_PLAN_DIR_NAME}/local directory: {exc}'
    if plan_local.is_symlink() or not plan_local.resolve().is_relative_to(worktree.resolve()):
        return False, f'{plan_local} resolves to {plan_local.resolve()}, outside {worktree}'
    return True, ''


def cmd_worktree_path(args):
    """Resolve the persisted worktree path for a plan.

    Two-state contract: ``--plan-id`` is required; resolution goes
    through ``file_ops.resolve_plan_context``.
    """
    path, error = _resolve_worktree_path_for_plan(args.plan_id)
    if error is not None:
        return error

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'worktree_path': str(path),
        'exists': path.is_dir(),
    }


def _ref_resolves(worktree, ref: str) -> bool:
    """True when ``ref`` resolves to a commit in ``worktree`` (read-only, no fetch)."""
    rc, stdout, _ = run_git(['-C', str(worktree), 'rev-parse', '--verify', '--quiet', ref])
    return rc == 0 and bool(stdout.strip())


def _resolve_sync_base_branch(plan_id: str, worktree) -> str | None:
    """Resolve the base branch used to disambiguate a missing tracking ref.

    Read-only, no fetch: only a LOCAL ``origin/{base}`` ref is consulted.
    Preference order, taking the first whose ``origin/{base}`` resolves locally:
    the plan's configured ``references.base_branch``, then ``main``, then
    ``master``. Returns ``None`` when none resolves — the caller then cannot
    verify containment and DECLINES rather than guessing a verdict.
    """
    try:
        from _references_core import read_references

        refs = read_references(plan_id)
        candidate = refs.get('base_branch') if isinstance(refs, dict) else None
        if isinstance(candidate, str) and candidate.strip():
            base = candidate.strip()
            if _ref_resolves(worktree, f'origin/{base}'):
                return base
    except (ImportError, FileNotFoundError, OSError, ValueError):
        pass

    for fallback in ('main', 'master'):
        if _ref_resolves(worktree, f'origin/{fallback}'):
            return fallback
    return None


def _head_contained_in_base(worktree, head_sha: str, base_branch: str) -> bool:
    """True when ``head_sha`` is an ancestor of ``origin/{base_branch}``.

    An ancestor relationship means the branch's commits are already contained
    in the base — the branch's work LANDED (fast-forward or merge-commit merge).
    Squash merges rewrite history and are NOT ancestors, so a False result does
    not prove the work never landed; it proves only that containment could not
    be established, which is why the caller declines rather than asserting
    "never pushed" on a False.
    """
    rc, _, _ = run_git(['-C', str(worktree), 'merge-base', '--is-ancestor', head_sha, f'origin/{base_branch}'])
    return rc == 0


#: The ONLY ``state`` value the push barrier re-fires on. Every other resolvable
#: state skips, and the asymmetry is deliberate: re-firing is a PUSH, so an
#: over-broad re-fire resurrects a landed branch, while an over-broad skip leaves
#: a genuinely-unpushed branch for the operator to notice. Fail toward the
#: non-destructive verdict.
_BARRIER_REFIRE_STATE = 'ahead'


def push_barrier_action(state: str) -> str:
    """Map a ``branch-sync-state`` verdict to the push barrier's re-entry action.

    The push step is a parity-driven barrier, not a done-record-driven one: at
    re-entry the dispatcher asks this verb what the remote comparison implies
    rather than trusting a recorded ``done``. This function IS that mapping —
    the dispatcher branches on the returned ``barrier_action``, so the decision
    lives in code with a test over it instead of in prose a consumer re-derives.

    - ``ahead`` → ``re-fire``. The tracking ref exists and HEAD is past it, so
      local commits are genuinely not on origin and the ``done`` record is stale.
    - ``synced`` → ``skip``. Local HEAD is already on origin.
    - ``remote_absent_landed`` → ``skip``. The work is contained in the base
      branch; re-pushing would RESURRECT a landed branch.
    - ``remote_absent_unverified`` → ``skip``. The tracking ref is absent and its
      cause is ambiguous (never-pushed and squash-merged-and-deleted are
      indistinguishable from local state alone), so the barrier DECLINES rather
      than routing an under-determined verdict to a destructive re-push.

    An unrecognised state also maps to ``skip``, for the same fail-toward-safety
    reason: a verdict this mapping does not understand is not evidence that a
    push is safe.

    Args:
        state: The ``state`` field of a successful ``branch-sync-state`` payload.

    Returns:
        ``'re-fire'`` or ``'skip'``.
    """
    return 're-fire' if state == _BARRIER_REFIRE_STATE else 'skip'


def cmd_branch_sync_state(args):
    """Report the push-parity state of the plan's feature branch vs origin.

    Pure read-only comparison — no fetch, no working-tree mutation. The
    branch is resolved from ``status.metadata.worktree_branch`` and the
    working tree via the canonical worktree-resolution channel
    (:func:`_resolve_worktree_path_for_plan`). ``git rev-parse HEAD`` is
    compared against ``git rev-parse origin/{branch}``:

    - the SHAs match → ``state: synced``;
    - the SHAs differ → ``state: ahead`` (local commits not on origin);
    - the origin tracking ref is absent → the verdict is DISAMBIGUATED rather
      than collapsed into a single "never pushed" answer, because an absent
      tracking ref has two causes needing OPPOSITE remedies: a never-pushed
      branch should be (re-)pushed, but a pushed-merged-and-deleted branch
      must NOT be re-pushed (that resurrects a landed branch). So:

      - ``state: remote_absent_landed`` — HEAD is an ancestor of
        ``origin/{base_branch}``, proving the work already landed; do NOT
        re-push.
      - ``state: remote_absent_unverified`` — containment could not be proven
        (no resolvable base ref, or HEAD is not an ancestor, which a squash
        merge also produces). Never-pushed and squash-merged-and-deleted are
        indistinguishable from local state alone, so the verb DECLINES to
        assert "safe to re-push" and surfaces the ambiguity instead.

    ``remote_sha`` is present only when the tracking ref resolves.

    Every successful payload also carries ``barrier_action`` —
    :func:`push_barrier_action` applied to the returned ``state`` — so the push
    barrier's consumer branches on a field this verb computes rather than
    re-deriving the state→action mapping in prose. The error payloads carry no
    ``barrier_action``: an unresolvable state is not a verdict to map, and the
    consumer's own ``status: error`` branch (fail toward pushing) governs it.

    Post-removal fallback: when the dedicated worktree no longer resolves
    (branch-cleanup removed it via move-back then remove-worktree then
    delete-branch), the probe falls back to the main checkout
    (``main_checkout_root()``) for the ``origin/{branch}`` and
    ``origin/{base}`` containment reads, so the verb still returns
    ``remote_absent_landed``/``remote_absent_unverified`` with the correct
    ``barrier_action`` (``skip``, never re-fire for a merged-and-deleted
    branch) instead of ``plan_resolution_failed``.
    """
    plan_id = args.plan_id
    worktree, error = _resolve_worktree_path_for_plan(plan_id)
    probe_source = 'worktree'
    if error is None and worktree is not None and not worktree.is_dir():
        error = {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'plan_resolution_failed',
            'message': f'worktree path {worktree} is not a directory — falling back to main checkout',
        }
        worktree = None
    if error is not None:
        try:
            fallback = main_checkout_root()
        except RuntimeError:
            return error
        if not fallback.is_dir():
            return error
        worktree = fallback
        probe_source = 'main_checkout_fallback'

    branch = _read_metadata_field(plan_id, 'worktree_branch')
    if not branch:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'worktree_not_materialized',
            'message': 'worktree_branch absent from status.metadata',
        }

    rc, head_sha, stderr = run_git(['-C', str(worktree), 'rev-parse', 'HEAD'])
    if rc != 0:
        return {
            'status': 'error',
            'plan_id': plan_id,
            'error': 'head_unresolvable',
            'message': stderr or 'git rev-parse HEAD failed',
        }

    if probe_source == 'main_checkout_fallback':
        rc_feat, feat_out, _feat_err = run_git(['-C', str(worktree), 'rev-parse', '--verify', f'refs/heads/{branch}'])
        feat_sha = feat_out.strip() if rc_feat == 0 else ''
        if not feat_sha:
            base_branch_unverified = _resolve_sync_base_branch(plan_id, worktree)
            return {
                'status': 'success',
                'plan_id': plan_id,
                'branch': branch,
                'state': 'remote_absent_unverified',
                'barrier_action': push_barrier_action('remote_absent_unverified'),
                'head_sha': head_sha,
                'base_branch': base_branch_unverified,
                'probe_source': probe_source,
            }
        head_sha = feat_sha

    rc, remote_sha, _stderr = run_git(['-C', str(worktree), 'rev-parse', '--verify', '--quiet', f'origin/{branch}'])
    if rc == 0:
        state = 'synced' if head_sha == remote_sha else 'ahead'
        return {
            'status': 'success',
            'plan_id': plan_id,
            'branch': branch,
            'state': state,
            'barrier_action': push_barrier_action(state),
            'head_sha': head_sha,
            'remote_sha': remote_sha,
            'probe_source': probe_source,
        }

    # origin/{branch} does not resolve — the ambiguous case. Disambiguate via
    # containment in the base branch (read-only, local refs only) so the
    # consumer never routes a merged-and-deleted branch to a re-push.
    base_branch = _resolve_sync_base_branch(plan_id, worktree)
    if base_branch is not None and _head_contained_in_base(worktree, head_sha, base_branch):
        return {
            'status': 'success',
            'plan_id': plan_id,
            'branch': branch,
            'state': 'remote_absent_landed',
            'barrier_action': push_barrier_action('remote_absent_landed'),
            'head_sha': head_sha,
            'base_branch': base_branch,
            'probe_source': probe_source,
        }

    return {
        'status': 'success',
        'plan_id': plan_id,
        'branch': branch,
        'state': 'remote_absent_unverified',
        'barrier_action': push_barrier_action('remote_absent_unverified'),
        'head_sha': head_sha,
        'base_branch': base_branch,
        'probe_source': probe_source,
    }


def cmd_worktree_create(args):
    """Create a worktree for ``--plan-id``: a plan worktree, or the detached base tree.

    With ``--branch`` it creates that branch and runs the full plan path below.
    With ``--detach`` it creates the branchless base-sha evidence tree instead
    (``get_worktree_root() / f'{plan_id}-base'``, no plan-status bookkeeping).

    Path is computed from ``get_worktree_root() / plan_id`` — the only
    verb that materializes a new worktree on disk. After ``git worktree
    add`` succeeds, project state is bookkept by writing
    ``metadata.use_worktree``/``worktree_path``/``worktree_branch`` via
    ``manage-status metadata --set`` so subsequent verbs can resolve the
    path through the canonical channel.

    The worktree gets its OWN executor here, not only at the phase-5 move-in:
    the runbook lane builds inside this worktree, and a daemon-routed build
    re-runs the WORKTREE's ``.plan/execute-script.py``, so an absent slot forces
    every lane build in-process (and leaves the lane unable to run a verb its
    own branch adds). Production goes through the same seam the move-in uses,
    with the verdict taken from the file on disk and reported as
    ``executor_in_worktree``. Non-fatal: a worktree that cannot get an executor
    is still a usable worktree, and the lane records ``absent`` plus its reason.

    **Produced for EVERY plan, not behind a lane-only flag** — the decision the
    plan left to this verb. The executor is per-tree derived state that every
    worktree consumer needs (a routed build, a verb the branch adds), generation
    is idempotent and non-fatal, and a flag would add a second path a future
    caller can forget — which is precisely the defect this verb now closes. The
    phase-5 move-in still generates its own copy, so the lifecycle's outcome is
    unchanged either way.

    The reserved shared orchestrator ledger key
    (:data:`marketplace_paths.ORCHESTRATOR_WORKTREE_KEY`) is refused BEFORE any
    path resolution, filesystem touch, or git call: that tree is a non-plan
    worktree no ``worktree-*`` verb may materialize, so a ``--plan-id`` naming it
    returns ``reserved_worktree_name`` instead of running ``git worktree add``.

    **``--detach`` creates the base-sha evidence tree, not a plan worktree.** A
    Done-when that must fail at a base commit needs a run at that commit. The
    detached mode materializes ``{plan_id}-base`` at ``--base`` (``HEAD`` when it
    is omitted) with NO branch, and writes NO plan-status bookkeeping: this tree
    is not the plan's worktree, so recording ``worktree_path`` for it would point
    every later verb at the probe. It still gets the real ``.plan/local``
    boundary and the executor seam, because both are what keep the base tree's
    own test bootstrap from resolving its writes into another checkout. When
    marketplace-anchored generation lands nothing, the seam generates once more
    against the INSTALLED plugin cache (cwd still pinned to the base tree), so a
    consumer repository with no vendored ``marketplace/bundles`` still gets a
    runnable executor; the payload names which source produced it as
    ``executor_source``. The payload reports ``detached: true`` and names the ref
    it was created from; a
    ``--branch`` given beside ``--detach`` is refused, and a missing ``--branch``
    without it is refused before any git call.
    """
    detach = bool(getattr(args, 'detach', False))
    branch = getattr(args, 'branch', None)

    if args.plan_id == ORCHESTRATOR_WORKTREE_KEY:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'reserved_worktree_name',
            'message': (
                f"'{ORCHESTRATOR_WORKTREE_KEY}' is the reserved shared orchestrator "
                'ledger worktree key, not a plan id — worktree-create does not '
                'materialize it'
            ),
        }

    try:
        target = get_worktree_root() / (f'{args.plan_id}-base' if detach else args.plan_id)
    except RuntimeError as exc:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'plan_resolution_failed',
            'message': str(exc),
        }

    # Branch validation runs AFTER the reserved-key refusal, so a reserved id is
    # refused for what it is rather than for the flag it happens to omit.
    if detach and branch:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'detach_takes_no_branch',
            'message': '--detach creates a branchless base-sha worktree; --branch cannot be combined with it',
        }
    if not detach and not branch:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'branch_required',
            'message': '--branch is required unless --detach is given',
        }

    if target.exists():
        # Resume path. It heals a MISSING slot — a worktree created before this
        # verb produced executors carries none, and reporting that state without
        # filling it would leave every later run on the degraded routing path —
        # and touches nothing when one is already there: producing over a good
        # slot would re-run the generator on every plain resume, and a transient
        # failure would fall back to main's older executor and replace a surface
        # the refresh verb had rebuilt. ``_already_moved_in_response`` guards the
        # same decision the same way.
        #
        # A detach target that already exists is a base tree a previous run left
        # behind (the ``cleanup_owed`` state): heal the ``.plan/local`` boundary
        # its own test bootstrap relies on, and keep saying which tree this is.
        head_sha: str | None = None
        if detach:
            # Read the tree's IDENTITY before touching it. A conflicting target —
            # a branch worktree, or an ordinary directory that merely sits inside
            # this repository (``git -C`` searches parent directories) — must be
            # refused UNCHANGED, so no repair may run ahead of these checks.
            rc, top, top_err = run_git(['-C', str(target), 'rev-parse', '--show-toplevel'])
            if rc != 0:
                return {
                    'status': 'error',
                    'plan_id': args.plan_id,
                    'error': 'worktree_state_unreadable',
                    'message': f'Cannot read the worktree root of the existing tree at {target}: {top_err.strip()}',
                    'worktree_path': str(target),
                    'detached': True,
                }
            if Path(top.strip()).resolve() != target.resolve():
                return {
                    'status': 'error',
                    'plan_id': args.plan_id,
                    'error': 'worktree_target_conflict',
                    'message': (
                        f'{target} is not a worktree root (git resolves it to {top.strip()}), so it is not '
                        f'the detached base-sha tree --detach names'
                    ),
                    'worktree_path': str(target),
                }
            rc, head_ref, head_err = run_git(['-C', str(target), 'rev-parse', '--abbrev-ref', 'HEAD'])
            if rc != 0:
                return {
                    'status': 'error',
                    'plan_id': args.plan_id,
                    'error': 'worktree_state_unreadable',
                    'message': f'Cannot read the HEAD of the existing tree at {target}: {head_err.strip()}',
                    'worktree_path': str(target),
                    'detached': True,
                }
            head_ref = head_ref.strip()
            if head_ref != 'HEAD':
                return {
                    'status': 'error',
                    'plan_id': args.plan_id,
                    'error': 'worktree_target_conflict',
                    'message': (
                        f'{target} is a worktree on branch {head_ref}, not the detached base-sha tree '
                        f'--detach names; remove it or use another plan id'
                    ),
                    'worktree_path': str(target),
                }
            rc, sha_out, _ = run_git(['-C', str(target), 'rev-parse', 'HEAD'])
            head_sha = sha_out.strip() if rc == 0 else None
            # Only NOW heal the boundary: the tree is the detached base tree.
            ok, link_err = _ensure_worktree_plan_local_real(target)
            if not ok:
                return {
                    'status': 'error',
                    'plan_id': args.plan_id,
                    'error': 'plan_local_failed',
                    'message': f'Base worktree exists but {_PLAN_DIR_NAME}/local materialization failed: {link_err}',
                    'worktree_path': str(target),
                    'detached': True,
                }
            # Provenance: regenerate through the seam with the copy fallback
            # DISABLED, so the executor's embedded paths never name main's
            # checkout (this tree's own bundles, or the installed plugin cache,
            # depending on which generation lands). ``detached`` lets a consumer
            # repository's base tree take the plugin-cache generation after
            # marketplace anchoring lands nothing.
            executor_verdict = _produce_worktree_executor(target, args.plan_id, allow_copy=False, detached=True)
        elif executor_landed(worktree_executor_path(target)):
            executor_verdict: dict[str, Any] = {'executor_in_worktree': 'present'}
        else:
            executor_verdict = _produce_worktree_executor(target, args.plan_id)
        payload_exists: dict[str, Any] = {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'worktree_exists',
            'message': f'Worktree already exists: {target}',
            'worktree_path': str(target),
            **{
                key: executor_verdict[key]
                for key in ('executor_in_worktree', 'executor_produced', 'executor_source', 'executor_reason')
                if key in executor_verdict
            },
        }
        if detach:
            payload_exists['detached'] = True
            payload_exists['base_ref'] = args.base or 'HEAD'
            # The tree's ACTUAL head, not the requested ref: the caller compares
            # the two before citing a run as evidence for that base sha.
            payload_exists['head_sha'] = head_sha or ''
        return payload_exists
    target.parent.mkdir(parents=True, exist_ok=True)

    main_root = _find_plan_root_from_cwd()
    if main_root is None:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'plan_resolution_failed',
            'message': 'cannot resolve main git checkout root for git worktree add',
        }

    git_args = ['-C', str(main_root), 'worktree', 'add']
    if detach:
        git_args += ['--detach', str(target), args.base or 'HEAD']
    elif args.base:
        git_args += ['-b', branch, str(target), args.base]
    else:
        git_args += ['-b', branch, str(target)]
    rc, _stdout, stderr = run_git(git_args)
    if rc != 0:
        failure: dict[str, Any] = {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'worktree_add_failed',
            'message': f'git worktree add failed: {stderr}',
        }
        if branch:
            failure['branch'] = branch
        return failure

    ok, link_err = _ensure_worktree_plan_local_real(target)
    if not ok:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'plan_local_failed',
            'message': f'Worktree created but real .plan/local materialization failed: {link_err}',
            'worktree_path': str(target),
        }

    bootstrap_status, bootstrap_detail = _bootstrap_pyprojectx(target)

    # The executor slot is filled HERE so the worktree can run scripts the moment
    # it exists. Same seam as the phase-5 move-in (which keeps producing its own
    # copy exactly as before), same on-disk verdict, non-fatal by contract.
    # A detached base tree forbids the copy: see the resume branch above.
    executor_verdict = _produce_worktree_executor(target, args.plan_id, allow_copy=not detach, detached=detach)

    if detach:
        # A base-sha evidence tree is NOT the plan's worktree: it has no branch
        # and no plan-status record, so a later verb still resolves the plan's
        # real worktree. Only the two facts the caller needs travel.
        payload_detached: dict[str, Any] = {
            'status': 'success',
            'plan_id': args.plan_id,
            'detached': True,
            'worktree_path': str(target),
            'base_ref': args.base or 'HEAD',
            'bootstrap': bootstrap_status,
            'executor_in_worktree': executor_verdict['executor_in_worktree'],
        }
        if 'executor_source' in executor_verdict:
            payload_detached['executor_source'] = executor_verdict['executor_source']
        if 'executor_produced' in executor_verdict:
            # The failure signal for a REUSED base tree: a pre-existing slot that
            # neither attempt reproduced is present but unverified, and the lane
            # must be able to tell that from a freshly produced one.
            payload_detached['executor_produced'] = executor_verdict['executor_produced']
        if 'executor_reason' in executor_verdict:
            payload_detached['executor_reason'] = executor_verdict['executor_reason']
        if bootstrap_status == 'warning':
            payload_detached['bootstrap_warning'] = bootstrap_detail
        return payload_detached

    # Project-state bookkeeping: persist the resolved path/branch via
    # manage-status so subsequent verbs can resolve through the canonical
    # channel. The ``use_worktree`` field is a string here (manage-status
    # metadata --set stores values as strings); ``cmd_get_worktree_path``
    # treats the literal ``true`` as truthy so the round-trip is intact.
    bookkeeping_warnings: list[str] = []
    for field, value in (
        ('use_worktree', 'true'),
        ('worktree_path', str(target)),
        ('worktree_branch', branch),
    ):
        rc, _out, err = _manage_status_call(
            'metadata',
            '--plan-id',
            args.plan_id,
            '--set',
            '--field',
            field,
            '--value',
            value,
        )
        if rc != 0:
            bookkeeping_warnings.append(
                f'manage-status metadata --set --field {field}: {err.strip() or "non-zero exit"}'
            )

    payload: dict[str, Any] = {
        'status': 'success',
        'plan_id': args.plan_id,
        'worktree_path': str(target),
        'branch': branch,
        'plan_symlink': str(target / _PLAN_DIR_NAME),
        'bootstrap': bootstrap_status,
        'executor_in_worktree': executor_verdict['executor_in_worktree'],
    }
    if 'executor_source' in executor_verdict:
        payload['executor_source'] = executor_verdict['executor_source']
    if 'executor_reason' in executor_verdict:
        payload['executor_reason'] = executor_verdict['executor_reason']
    if bootstrap_status == 'warning':
        payload['bootstrap_warning'] = bootstrap_detail
    if bookkeeping_warnings:
        # Surface bookkeeping problems without failing the command — the
        # worktree itself is on disk; status metadata can be fixed later.
        payload['bookkeeping_warnings'] = bookkeeping_warnings
    return payload


#: Glob shape of the date prefix ``manage-status archive`` puts on an archived
#: plan directory. DERIVED from the archiving code, not from prose:
#: ``manage-status/_cmd_lifecycle.cmd_archive`` builds the destination name as
#: ``f'{now_utc_iso()[:10]}-{plan_id}'`` under ``get_archive_dir()`` — i.e.
#: ``{base}/archived-plans/YYYY-MM-DD-{plan_id}``. Because the name is
#: date-PREFIXED, a literal ``archived-plans / plan_id`` join can never find it;
#: the probe has to scan the directory. The glob is anchored to the exact
#: ten-character date shape rather than a loose ``*-{plan_id}`` so an unrelated
#: sibling whose name merely ENDS in the plan id cannot satisfy the guard.
_ARCHIVE_DATE_GLOB = '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'


def _main_anchored_plan_records(plan_id: str) -> list[Path]:
    """Every existing main-anchored ``status.json`` that holds ``plan_id``'s record.

    ONE resolution rule, shared by every consumer in this module that needs
    MAIN's copy of a plan's record — the move-back guard below and the branch
    lookup in :func:`cmd_worktree_remove` — so the archived path is spelled once
    here rather than once per caller. Candidates are returned in precedence
    order, live before archived, and only when they exist on disk.

    Both shapes are subpaths handed to
    :func:`marketplace_paths.resolve_main_anchored_path`, the ONE sanctioned
    main-anchored resolver (ADR-002), which is the SAME call the plan dir's
    producer writes through: ``integrate_into_main.run_integrate_into_main``
    computes its move-back DESTINATION as
    ``resolve_main_anchored_path(f'plans/{plan_id}')``. Producer and consumers
    thus derive main's plan slot by one mechanism and cannot disagree about
    where it is.

    ⛔ That agreement is load-bearing, not tidiness. The resolver's FIRST
    precedence branch honours the ``PLAN_BASE_DIR`` / ``file_ops.set_base_dir()``
    override, whereas ``main_checkout_root()`` is pure ``git rev-parse
    --git-common-dir`` and never consults it. Under any active override the two
    name different trees: the move-back writes ``{override}/plans/{plan_id}``
    while a git-derived probe reads ``{git-common-parent}/.plan/local/plans/...``,
    finds nothing, and refuses ``plan_dir_not_moved_back`` — a refusal that is
    deliberately NOT ``--force``-overridable, so the removal would be blocked
    permanently with no escape. ``main_checkout_root()`` remains correct for
    :func:`cmd_worktree_remove`'s ``git -C`` target, which must name a real git
    checkout; the two needs take two resolvers.

    **Two main-anchored shapes count**, because the question every consumer here
    asks — "has this plan's record left the tree that is about to be
    destroyed?" — is answered by a record finalize has already ARCHIVED exactly
    as well as by a live one. Both are spelled as subpaths handed to the
    resolver (``{main}/.plan/local/…`` in production, ``{override}/…`` when an
    override is installed):

    - ``plans/{plan_id}/status.json`` — the live record ``integrate_into_main``
      moves back.
    - ``archived-plans/{YYYY-MM-DD}-{plan_id}/status.json`` — the archived record
      ``manage-status archive`` writes. The date-prefixed shape is derived from
      ``_cmd_lifecycle.cmd_archive``'s own destination construction (see
      :data:`_ARCHIVE_DATE_GLOB`), NOT from the archive-plan prose, which spells
      the destination inconsistently across its call sites. Because the name
      carries that prefix the archive half is a directory SCAN, not a literal
      join. Its producer is ``_status_core.get_archive_dir`` —
      ``base_path(DIR_ARCHIVED)``, which honours the same override — so the
      archive scan is resolved by the same rule as the live probe rather than by
      a second one.

    ⛔ An EMPTY list means "no record was established", and that deliberately
    collapses two distinct states: no such record exists, and the main anchor
    could not be resolved at all (``resolve_main_anchored_path`` raises
    ``RuntimeError`` when no override is installed AND no git repo resolves).
    The collapse is sound ONLY because both consumers in this module treat the
    two identically and safely — the move-back guard REFUSES, and the branch
    lookup REPORTS rather than skipping in silence. A consumer that must tell
    "absent" from "could not look" apart cannot use this helper and has to
    resolve the anchor itself. Absence within a resolved anchor is likewise
    closed: ``Path.glob`` over a missing ``archived-plans/`` directory yields
    nothing rather than raising.
    """
    try:
        live_status = resolve_main_anchored_path(f'plans/{plan_id}/status.json')
        archived_root = resolve_main_anchored_path(DIR_ARCHIVED)
    except RuntimeError:
        return []
    records = [live_status] if live_status.is_file() else []
    records.extend(
        candidate / 'status.json'
        for candidate in sorted(archived_root.glob(f'{_ARCHIVE_DATE_GLOB}-{plan_id}'))
        if (candidate / 'status.json').is_file()
    )
    return records


def _plan_dir_on_main_checkout(plan_id: str) -> bool:
    """Return True when the plan's authoritative state lives on the MAIN checkout.

    The move-back guard in :func:`cmd_worktree_remove` asks a question the
    cwd-relative walk-up cannot answer: has the plan directory landed back on
    **main**? A cwd-derived probe resolves through whichever checkout the caller
    happens to stand in, so a caller cwd-pinned inside the worktree it is about
    to destroy finds the plan dir *in that worktree* and reads it as "moved
    back" — the guard then authorises the removal of the sole authoritative
    plan-state copy.

    The probe is therefore :func:`_main_anchored_plan_records`, which resolves
    main-anchored and accepts the archived shape alongside the live one.
    Accepting the archived shape is what keeps the structural-probe fallback in
    :func:`cmd_worktree_remove` from being vacuous: the plan whose worktree the
    probe exists to reach is precisely the archived one, so a ``plans/``-only
    predicate would refuse every worktree the fallback made reachable. It does
    NOT widen what the guard permits for a LIVE plan — a plan whose directory is
    still resident in its worktree matches neither shape and is still refused.

    Fails **closed**: an unresolvable main anchor establishes no record and so
    answers ``False``, which is never evidence that the move-back happened.
    """
    return bool(_main_anchored_plan_records(plan_id))


def _worktree_branch_on_main_checkout(plan_id: str) -> str:
    """Read ``metadata.worktree_branch`` out of MAIN's copy of the plan's record.

    The canonical channel (:func:`_read_metadata_field` → ``manage-status
    metadata``) resolves through ``get_plan_dir`` →
    ``{base}/plans/{plan_id}/status.json``, which has NO archived fallback. An
    archived plan holds no record there — that is the very condition
    :func:`_structural_worktree_probe` exists to work around — so for one the
    canonical channel returns ``''`` BY CONSTRUCTION, on every archived-plan
    removal rather than by accident. Without this fallback the branch delete in
    :func:`cmd_worktree_remove` was skipped for all of them while the payload
    reported a clean removal and named no branch.

    Resolved through :func:`_main_anchored_plan_records`, so the branch lookup
    accepts exactly the shapes the move-back guard accepts, by the same resolver
    and the same rule — one archive spelling in this module, not two.

    Returns ``''`` when no record is established, none parses as a JSON object,
    or none carries a non-empty string at ``metadata.worktree_branch``. Each of
    those is "the name could not be resolved", and the caller REPORTS that as a
    ``branch_warning`` instead of skipping the delete in silence.
    """
    for record in _main_anchored_plan_records(plan_id):
        try:
            parsed = json.loads(record.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not isinstance(parsed, dict):
            continue
        metadata = parsed.get('metadata')
        if not isinstance(metadata, dict):
            continue
        branch = metadata.get('worktree_branch')
        if isinstance(branch, str) and branch:
            return branch
    return ''


def _structural_worktree_probe(plan_id: str) -> Path | None:
    """Probe the canonical worktree slot for ``plan_id`` without manage-status.

    The canonical layout ``worktree-create`` materializes is
    ``get_worktree_root() / {plan_id}``, so the slot is derivable from the plan
    id alone — no read of any plan record. That is what makes this probe the
    resolution of last resort for a plan whose ``status.json`` manage-status can
    no longer find: the archived-plan case, where finalize has moved the record
    out of ``.plan/local/plans/`` and the metadata channel has nothing to read.

    Returns the candidate path only when the directory exists AND carries the
    ``.git`` worktree link ``git worktree add`` plants in it. The link is what
    separates a live worktree slot from a bare directory that merely occupies
    the name. It is deliberately a filesystem test and runs NO git subprocess,
    so a probe MISS costs nothing and leaves ``cmd_worktree_remove``'s standing
    "no git call runs after a resolution failure" contract intact — on EVERY
    miss, not merely on the ones a fixture happens to arrange.

    The link's presence is not proof of *registration*: a pruned worktree keeps
    its ``.git`` file after git has forgotten it. That residual case is safe
    because git itself is the final authority — ``git worktree remove`` refuses
    an unregistered path and the verb surfaces ``worktree_remove_failed``. The
    probe never widens what gets destroyed, only what gets *reached*.
    """
    try:
        candidate = get_worktree_root() / plan_id
    except RuntimeError:
        # Outside a git repo there is no worktree root to probe.
        return None
    if not candidate.is_dir():
        return None
    if not (candidate / '.git').exists():
        return None
    return candidate


#: Location of the pytest scratch tree inside a worktree, relative to the
#: worktree root. Spelled from ``build.py``'s OWN construction —
#: ``PYTEST_BASETEMP_ROOT = Path('.plan/temp/pytest-basetemp')``, whose leading
#: segment is the same ``.plan`` this module already names as
#: :data:`_PLAN_DIR_NAME` — rather than from prose about where scratch lives, so
#: the directory this clears and the directory the build fills cannot drift into
#: being two different directories.
_SCRATCH_PARTS = ('temp', 'pytest-basetemp')

#: Ceiling on the measuring walk. The tree being measured is unbounded, and a
#: measurement that is itself unbounded would just relocate the problem the
#: budget exists to solve. Reaching the cap is REPORTED
#: (:data:`_BASIS_CAPPED`) rather than rendered as an exact total.
_MEASURE_ENTRY_CAP = 2_000_000

#: Entries per second the removal is assumed to sustain. Deliberately pessimistic
#: against a warm local filesystem: ``git worktree remove`` unlinks every entry
#: and then rewrites git's worktree bookkeeping, and a cold cache or a network
#: filesystem is far slower than the several-thousand-per-second an APFS/ext4
#: page-cache-warm delete reaches. Under-estimating the rate LENGTHENS the
#: budget, which is the safe direction — the failure this derivation exists to
#: prevent is a budget that expires on a healthy removal.
_REMOVAL_ENTRIES_PER_SECOND = 2_000

#: Upper bound on the derived budget. Past this a removal is not slow, it is
#: wedged, and the distinct :data:`worktree_remove_timed_out` verdict serves an
#: operator better than a longer wait. It also bounds every basis that yields a
#: lower bound rather than a total (see :func:`_derive_removal_timeout`).
_REMOVAL_TIMEOUT_CEILING_SECONDS = 1800

#: The walk read every directory it descended into and did not reach the cap, so
#: the entry count is an exact total. This is the ONLY basis on which the budget
#: is scaled from the count.
_BASIS_MEASURED = 'measured_tree'
#: The walk stopped at :data:`_MEASURE_ENTRY_CAP`; the count is a lower bound.
_BASIS_CAPPED = 'measurement_capped'
#: At least one directory could not be read; the count is a lower bound.
_BASIS_INCOMPLETE = 'measurement_incomplete'
#: Nothing was counted at all — the root itself could not be scanned.
_BASIS_FAILED = 'measurement_failed'


def _count_tree_entries(root: Path) -> tuple[int | None, str]:
    """Count filesystem entries under ``root`` and name the basis of the count.

    Returns ``(entries, basis)``. The basis is what makes the number readable:
    :data:`_BASIS_MEASURED` is an exact total, :data:`_BASIS_CAPPED` and
    :data:`_BASIS_INCOMPLETE` are lower bounds, and on :data:`_BASIS_FAILED`
    ``entries`` is ``None``.

    ⛔ ``None`` rather than ``0`` on the failed basis, and that is the contract.
    A zero published by a walk that never ran is indistinguishable from a walk
    that ran and found an empty tree — and the two demand opposite budgets (the
    floor for a genuinely empty tree, the ceiling for an unmeasurable one). A
    caller that reads the count without the basis therefore finds no number to
    misread, which is the same discipline ``scope_creep_check`` applies by
    omitting ``residual_count`` from its ``could_not_look`` shape.

    "Failed" is distinguished from "incomplete" by whether the walk yielded
    ANYTHING: :func:`os.walk` yields exactly one tuple for a readable empty
    directory, so yielding nothing means the root itself could not be scanned,
    while an error raised part-way through leaves a partial count worth
    reporting. Errors are collected through ``onerror`` rather than allowed to
    propagate, because ``os.walk`` swallows them by default and a bare
    ``except OSError`` around it would be a guard that can never fire.

    The walk is cheap relative to the removal it budgets: only directory-entry
    names are consumed (``scandir`` supplies the directory/file split without a
    per-entry ``stat``), and no entry is opened. ``followlinks=False`` is stated
    rather than left to the default so the walk provably cannot leave the tree
    through a symlink and count some other tree's entries into this budget.
    """
    entries = 0
    yielded = False
    unreadable = False

    def _note_unreadable(_exc: OSError) -> None:
        nonlocal unreadable
        unreadable = True

    for _dirpath, dirnames, filenames in os.walk(root, onerror=_note_unreadable, followlinks=False):
        yielded = True
        entries += len(dirnames) + len(filenames)
        if entries >= _MEASURE_ENTRY_CAP:
            return _MEASURE_ENTRY_CAP, _BASIS_CAPPED
    if not yielded:
        return None, _BASIS_FAILED
    if unreadable:
        return entries, _BASIS_INCOMPLETE
    return entries, _BASIS_MEASURED


def _derive_removal_timeout(entries: int | None, basis: str) -> int:
    """Derive the ``git worktree remove`` budget in seconds from the measurement.

    An exact count scales linearly at :data:`_REMOVAL_ENTRIES_PER_SECOND`,
    bounded below by ``git_provider._DEFAULT_TIMEOUT_SECONDS`` (a small tree
    still gets the ordinary short-git-call budget, so this derivation never
    SHORTENS what the removal had before) and above by
    :data:`_REMOVAL_TIMEOUT_CEILING_SECONDS`.

    Every other basis takes the ceiling. Capped, incomplete and failed all mean
    the same thing for budgeting purposes: the real size is unknown and is at
    least the number in hand, so scaling that number would produce exactly the
    too-short budget this derivation exists to prevent. ``entries is None``
    occurs only on :data:`_BASIS_FAILED`; it is tested first so the arithmetic
    below is unambiguously over an ``int`` rather than resting on that coupling.

    This is deliberately NOT a raised fixed constant. A fixed budget is wrong
    for the same reason at every size — it encodes an assumption about the tree
    that nothing checked — and raising it only moves the size at which it is
    wrong again.
    """
    if entries is None or basis != _BASIS_MEASURED:
        return _REMOVAL_TIMEOUT_CEILING_SECONDS
    scaled = -(-entries // _REMOVAL_ENTRIES_PER_SECOND)  # ceiling division
    return max(_DEFAULT_TIMEOUT_SECONDS, min(scaled, _REMOVAL_TIMEOUT_CEILING_SECONDS))


def _clear_regenerable_scratch(target: Path, resolved_target: Path) -> tuple[bool, int | None, str]:
    """Delete the worktree's regenerable pytest scratch before the tree is measured.

    Returns ``(cleared, entries_removed, note)``. ``entries_removed`` is ``None``
    when the scratch was removed but its size was never established exactly (the
    measuring walk capped out, hit an unreadable directory, or could not run) and
    when a removal failed part-way — in both cases a number would be a guess. The
    ``note`` names why nothing was cleared, and is empty on success.

    Clearing before measuring is the point: the scratch is the largest thing in a
    worktree that has run the suite, it is regenerated by the next build
    (``build.py::_prepare_session_basetemp`` recreates the root it prunes), and
    removing it costs the caller nothing it will miss. Budgeting the git call
    against the tree AFTER it is gone is what keeps the budget honest about the
    work git actually has to do.

    Three refusals, all fail-safe — a refusal leaves the scratch in place, so it
    is simply counted into the measurement and the budget grows to cover it:

    - the path is a SYMLINK. It is never followed, because following it would
      delete whatever it points at rather than scratch inside this worktree.
    - the path resolves OUTSIDE ``resolved_target``. Under ADR-002 a worktree's
      ``.plan`` tree is fully real (see
      :func:`_ensure_worktree_plan_local_real`), but a worktree materialized by
      an older symlinking revision, or one edited by hand, can still have a
      symlinked ancestor — and the resolved path is then some other checkout's
      scratch. The containment test is the same ``is_relative_to`` shape the cwd
      guard uses, applied to the same resolved-absolute-paths discipline.
    - the path is absent or is not a directory. Nothing to clear.

    ``shutil.rmtree`` is called WITHOUT ``ignore_errors`` on purpose: a partial
    removal must be reportable, and swallowing the error would let the caller
    publish ``scratch_cleared: true`` over a scratch that is still there.
    """
    scratch = target.joinpath(_PLAN_DIR_NAME, *_SCRATCH_PARTS)
    if scratch.is_symlink():
        return False, 0, f'scratch path is a symlink and was not followed: {scratch}'
    if not scratch.is_dir():
        return False, 0, 'no scratch directory present'
    try:
        resolved_scratch = scratch.resolve()
    except OSError as exc:
        return False, 0, f'scratch path could not be resolved: {exc}'
    if not resolved_scratch.is_relative_to(resolved_target):
        return False, 0, f'scratch resolves outside the removal target: {resolved_scratch}'

    counted, basis = _count_tree_entries(scratch)
    try:
        shutil.rmtree(scratch)
    except OSError as exc:
        return False, None, f'scratch removal failed part-way: {exc}'
    return True, (counted if basis == _BASIS_MEASURED else None), ''


def cmd_worktree_remove(args):
    """Remove a worktree (worktree first, then branch ref).

    Order matters: ``git worktree remove`` refuses to drop a branch ref
    that is still checked out. We remove the worktree first, then delete
    the branch ref so the cleanup is symmetric with ``cmd_worktree_create``.

    The worktree path resolves by two paths, tried in order, exactly as
    :func:`cmd_locate_plan_checkout` layers them: first the canonical
    manage-status channel (:func:`_resolve_worktree_path_for_plan`), then the
    structural :func:`_structural_worktree_probe` when that channel refuses.
    The fallback lives HERE, at the call site, and NOT inside the shared
    resolver — the resolver's other consumers are worktree verbs whose refusal
    semantics must not change. The success payload names which path was taken
    (``resolution: metadata | structural_probe``) so an operator can tell a
    routine removal from an archived-plan recovery.

    The BRANCH NAME layers the same way, and for the same reason: the canonical
    ``manage-status`` read (:func:`_read_metadata_field`) first, then
    :func:`_worktree_branch_on_main_checkout` against main's own copy of the
    record. manage-status resolves ``{base}/plans/{plan_id}`` with no archived
    fallback, so on the ``structural_probe`` route the canonical read yields
    nothing for EVERY archived plan. Whichever channel answers, branch cleanup
    this verb did NOT do is always reported — a failed delete and an
    unresolvable name both surface as ``branch_warning`` — so no success payload
    leaves a stranded branch unmentioned.

    Reserved-key refusal (script-enforced, ahead of both preconditions below):
    the reserved shared orchestrator ledger key
    (:data:`marketplace_paths.ORCHESTRATOR_WORKTREE_KEY`) is refused with
    ``error: reserved_worktree_name`` BEFORE any path resolution, structural
    probe, filesystem touch, or git call. That tree is a non-plan worktree no
    ``worktree-*`` verb may remove, and without this refusal the structural
    probe would resolve it — its slot sits under the same worktree root as every
    plan worktree. The refusal is NOT overridable by ``--force``.

    Precondition (script-enforced): the plan's authoritative state MUST already
    live on the MAIN checkout before the worktree may be removed — either as
    the live directory ``integrate_into_main`` landed back there, or as the
    archived record ``manage-status archive`` wrote (see
    :func:`_plan_dir_on_main_checkout` for both shapes and why the archived one
    counts). Otherwise the removal would destroy the sole authoritative
    plan-state copy still resident in the worktree.
    Neither the probe nor the ``git`` target is decided by the caller's cwd, but
    they resolve through two DIFFERENT main-facing resolvers because they need
    two different things. The probe asks
    :func:`marketplace_paths.resolve_main_anchored_path` for the plan slot — the
    same call ``integrate_into_main`` uses to write it, and the one that honours
    the ``PLAN_BASE_DIR`` / ``set_base_dir()`` override. The ``git -C`` target
    below stays on :func:`marketplace_paths.main_checkout_root` (git's common
    dir, which points at main even from a linked worktree), because that
    argument must be a real git checkout and an override directory is not.
    The refusal (``error: plan_dir_not_moved_back``) is
    NOT overridable by ``--force``: that flag keeps its dirty-tree meaning
    only. An abandonment flow moves or deletes the plan dir first, then
    removes the worktree.

    Second precondition (script-enforced, independent of the first): the
    current working directory MUST NOT be the worktree being removed nor any
    directory beneath it (``error: cwd_inside_removal_target``). It is a plain
    containment test between two resolved absolute paths, so it holds whatever
    the move-back probe concluded — the two failure modes do not share a single
    predicate. It is likewise NOT overridable by ``--force``; the remedy is to
    change directory out of the worktree and re-run.

    **The removal is budgeted against the observed tree, not against a
    constant.** Once BOTH refusals have passed — so nothing below is a side
    effect of a call that then refuses — the regenerable pytest scratch is
    deleted (:func:`_clear_regenerable_scratch`), what remains is measured
    (:func:`_count_tree_entries`), and the git call's timeout is derived from
    that measurement (:func:`_derive_removal_timeout`). Both the success and the
    timeout payload carry ``scratch_cleared``, ``scratch_entries_removed``,
    ``measured_entries``, ``timeout_seconds`` and ``budget_basis``, so the budget
    a run chose and the evidence behind it are readable after the fact rather
    than reconstructed. An expired budget returns ``worktree_remove_timed_out``,
    deliberately distinct from ``worktree_remove_failed``: the documented remedy
    for the latter is a manual ``--force`` for a dirty worktree, which is the
    wrong — and the most destructive available — response to a removal that is
    merely slow.
    """
    if args.plan_id == ORCHESTRATOR_WORKTREE_KEY:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'reserved_worktree_name',
            'message': (
                f"'{ORCHESTRATOR_WORKTREE_KEY}' is the reserved shared orchestrator "
                'ledger worktree key, not a plan id — worktree-remove never removes '
                'it, with or without --force'
            ),
        }

    target, error = _resolve_worktree_path_for_plan(args.plan_id)
    resolution = 'metadata'
    if error is not None:
        # The metadata channel reads the plan's status.json; an archived plan no
        # longer has one where manage-status looks, so the channel refuses and
        # the worktree becomes unreachable — the very tree the operator needs to
        # clean up. Fall back to the structural probe. Reachability is all this
        # restores: both refusals below still run on this path, in the same
        # order, against the same evidence.
        probed = _structural_worktree_probe(args.plan_id)
        if probed is None:
            # The probe missed too — nothing corroborates a worktree for this
            # plan, so the resolver's own diagnosis stands. Propagate it
            # verbatim rather than replacing it with a worse-informed one.
            return error
        target = probed
        resolution = 'structural_probe'

    try:
        main_root = main_checkout_root()
    except RuntimeError:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'plan_resolution_failed',
            'message': 'cannot resolve main git checkout root for git worktree remove',
        }

    if not target.exists():
        return {
            'status': 'success',
            'plan_id': args.plan_id,
            'worktree_path': str(target),
            'action': 'noop',
            'resolution': resolution,
            'message': 'Worktree does not exist',
        }

    # Script-enforced move-back precondition: refuse while the plan dir has
    # not landed back on the MAIN checkout. Probed through
    # ``resolve_main_anchored_path`` rather than the cwd walk-up so a caller
    # standing inside the worktree cannot satisfy the guard with the very copy
    # the removal is about to destroy — and through THAT resolver rather than
    # ``main_checkout_root()`` so the probe lands on the same path the move-back
    # writes under an active PLAN_BASE_DIR / set_base_dir() override.
    # Deliberately NOT overridable by --force
    # (dirty-tree meaning only) — destroying the sole authoritative plan-state
    # copy has no legitimate fast path.
    if not _plan_dir_on_main_checkout(args.plan_id):
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'plan_dir_not_moved_back',
            'worktree_path': str(target),
            'message': (
                'Plan directory has not been moved back to the main checkout — '
                'run integrate_into_main before worktree-remove. The refusal is '
                'not overridable by --force.'
            ),
        }

    # Independent cwd-containment refusal. A caller standing inside the tree it
    # is about to destroy would lose its own working directory to the removal,
    # and every cwd-relative resolution it performs afterwards would resolve
    # through a directory that no longer exists. This is a direct containment
    # test between two resolved absolute paths — deliberately NOT carried by the
    # move-back predicate above, so the two failure modes rest on two separate
    # defences rather than both riding on one probe. ``is_relative_to`` is true
    # for the target itself as well as for any descendant, which is exactly the
    # condition being refused. Like ``plan_dir_not_moved_back`` this is NOT
    # overridable by --force; the remedy is to leave the directory, not to
    # insist harder.
    resolved_target = target.resolve()
    cwd = Path.cwd().resolve()
    if cwd.is_relative_to(resolved_target):
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'cwd_inside_removal_target',
            'worktree_path': str(target),
            'cwd': str(cwd),
            'message': (
                'Current working directory is inside the worktree being removed — '
                'change directory out of the worktree, then re-run worktree-remove. '
                'The refusal is not overridable by --force.'
            ),
        }

    # Budget the removal against the tree that will actually be walked, rather
    # than against a fixed constant. Both refusals above have already passed, so
    # this is the first point at which the removal is going to happen — clearing
    # scratch is a side effect and must never precede a refusal.
    scratch_cleared, scratch_entries_removed, scratch_note = _clear_regenerable_scratch(target, resolved_target)
    measured_entries, budget_basis = _count_tree_entries(target)
    timeout_seconds = _derive_removal_timeout(measured_entries, budget_basis)
    budget: dict[str, Any] = {
        'scratch_cleared': scratch_cleared,
        'scratch_entries_removed': scratch_entries_removed,
        'measured_entries': measured_entries,
        'timeout_seconds': timeout_seconds,
        'budget_basis': budget_basis,
    }
    if scratch_note:
        budget['scratch_note'] = scratch_note

    # Step 1: remove the worktree itself.
    git_args = ['-C', str(main_root), 'worktree', 'remove', str(target)]
    if args.force:
        git_args.append('--force')
    rc, _out, err = run_git(git_args, timeout=timeout_seconds)
    if rc == 124:
        # ``run_git``'s timeout sentinel — the budget expired, so git never
        # rendered a verdict on the worktree. This is deliberately NOT
        # ``worktree_remove_failed``: the one remedy that code carries is a
        # deliberate --force for a dirty worktree, which is the most destructive
        # available response to a removal that is merely slow on a large but
        # perfectly clean tree. A distinct code keeps that remedy off this path.
        measurement = (
            f'{measured_entries} entries ({budget_basis})'
            if measured_entries is not None
            else f'an unmeasurable tree ({budget_basis})'
        )
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'worktree_remove_timed_out',
            'message': (
                f'git worktree remove exceeded its derived {timeout_seconds}s budget for '
                f'{measurement}. The removal is slow, not refused — git reported no verdict '
                'on the worktree, which is still on disk.'
            ),
            'worktree_path': str(target),
            'hint': (
                'Do NOT pass --force: it addresses a dirty worktree, which is a different '
                'failure, and adds nothing to a command that never finished. Re-run '
                'worktree-remove — the regenerable scratch has already been cleared, so a '
                'retry walks a smaller tree — or delete the directory out-of-band and run '
                'git worktree prune.'
            ),
            **budget,
        }
    if rc != 0:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'worktree_remove_failed',
            'message': f'git worktree remove failed: {err}',
            'worktree_path': str(target),
            'hint': (
                "Read message first — it carries git's own stderr, and this code is "
                'the catch-all for any non-timeout failure rather than a dirtiness '
                'verdict. --force addresses a dirty worktree and nothing else: on that '
                'cause salvage the uncommitted work, then force deliberately. On any '
                'other cause forcing is not the remedy.'
            ),
        }

    # Step 2: delete the branch ref. The NAME resolves by two channels tried in
    # order, mirroring the worktree-path layering above: the canonical
    # manage-status read, then MAIN's own copy of the plan record when that
    # channel yields nothing. The fallback is not belt-and-braces —
    # manage-status resolves ``{base}/plans/{plan_id}`` with no archived
    # fallback, so on the ``structural_probe`` route it yields '' for EVERY
    # archived plan, which is exactly the route that fallback exists to serve.
    #
    # ⛔ An unresolved name is REPORTED, never silently skipped. A success
    # payload naming no branch at all is indistinguishable from one that had no
    # branch to delete, so a silent skip strands a local branch behind a clean
    # removal report. A delete that FAILED and a name that could not be RESOLVED
    # are both branch cleanup this verb did not do, so both surface the same way
    # — as ``branch_warning``, not as a command failure: the worktree is gone
    # either way and branch cleanup stays recoverable.
    branch_warning: str | None = None
    branch_name = _read_metadata_field(args.plan_id, 'worktree_branch') or (
        _worktree_branch_on_main_checkout(args.plan_id)
    )
    if branch_name:
        rc, _out, err = run_git(['-C', str(main_root), 'branch', '-D', branch_name])
        if rc != 0:
            branch_warning = f'branch ref {branch_name} not deleted: {err}'
    else:
        branch_warning = (
            'branch ref not deleted: no worktree_branch could be resolved for '
            f'{args.plan_id}, from status metadata or from the main-anchored plan '
            'record (live or archived), so no branch name was known to delete. The '
            'worktree is gone; a local feature branch may still exist — identify it '
            'with git branch --list and delete it manually.'
        )

    payload: dict[str, Any] = {
        'status': 'success',
        'plan_id': args.plan_id,
        'worktree_path': str(target),
        'action': 'removed',
        'resolution': resolution,
        **budget,
    }
    if branch_name:
        payload['branch'] = branch_name
    if branch_warning:
        payload['branch_warning'] = branch_warning
    return payload


def _detect_worktree_state(
    worktree: Path,
    base: str,
    main_root: Path,
) -> tuple[str, dict[str, Any]]:
    """Inspect the worktree and return ``(state, evidence)``.

    State is one of the eight documented worktree-state labels:

    - ``missing-target`` — the worktree directory does not exist on disk.
    - ``missing-base``  — the ``base`` ref cannot be resolved in the
      shared object database.
    - ``detached``      — HEAD is detached (no current branch).
    - ``dirty``         — the worktree has uncommitted changes
      (staged, unstaged, or untracked).
    - ``ahead``         — the branch has commits the base does not
      contain (and the base has none the branch lacks).
    - ``behind``        — the base has commits the branch does not
      contain (and the branch has none the base lacks).
    - ``clean``         — the branch and base point at the same commit
      (or a divergence with both ahead/behind counts zero).
    - The eighth label, ``conflict``, is determined by the rebase
      attempt itself, not this function.

    ``evidence`` carries supplementary fields the dispatcher echoes back
    in the TOON output (e.g., ``head_branch``, ``ahead``, ``behind``).
    """
    if not worktree.is_dir():
        return 'missing-target', {'worktree_path': str(worktree)}

    rc, _out, err = run_git(['-C', str(main_root), 'rev-parse', '--verify', f'{base}^{{commit}}'])
    if rc != 0:
        return 'missing-base', {'base': base, 'message': err.strip() or 'base ref not found'}

    rc, head_branch_out, _err = run_git(['-C', str(worktree), 'symbolic-ref', '--quiet', '--short', 'HEAD'])
    if rc != 0:
        return 'detached', {'message': 'HEAD is detached; rebase requires a checked-out branch'}
    head_branch = head_branch_out.strip()

    rc, status_out, _err = run_git(['-C', str(worktree), 'status', '--porcelain'])
    if rc == 0 and status_out.strip():
        return 'dirty', {
            'head_branch': head_branch,
            'message': 'worktree has uncommitted changes; stash, commit, or discard first',
        }

    # Compute ahead/behind counts relative to the resolved base commit.
    rc, counts_out, _err = run_git(['-C', str(worktree), 'rev-list', '--left-right', '--count', f'{base}...HEAD'])
    ahead = behind = 0
    if rc == 0 and counts_out.strip():
        parts = counts_out.split()
        if len(parts) >= 2:
            try:
                behind = int(parts[0])
                ahead = int(parts[1])
            except ValueError:
                behind = ahead = 0

    evidence: dict[str, Any] = {
        'head_branch': head_branch,
        'ahead': ahead,
        'behind': behind,
    }

    if ahead > 0 and behind == 0:
        return 'ahead', evidence
    if behind > 0 and ahead == 0:
        return 'behind', evidence
    if ahead == 0 and behind == 0:
        return 'clean', evidence
    # Diverged — both ahead and behind. Treat as ``ahead`` for dispatch
    # since the rebase needs to relocate the local commits onto base.
    return 'ahead', evidence


def cmd_worktree_rebase_to(args):
    """Rebase the worktree's branch onto ``origin/{base}`` (the fetched remote tip).

    Fetches ``origin/{base}`` first so the rebase and the ahead/behind
    computation target the CURRENT remote tip — not the stale local ``{base}``
    ref the orchestrator never advances. A single invocation therefore always
    lands the branch up-to-date with the remote base (the defect this fixes:
    rebasing onto the local ``{base}`` left the branch behind ``origin/{base}``
    and failed branch protection's "up to date with base" check). When the
    worktree has no ``origin`` remote (local-only fixtures / detached setups) the
    fetch is a soft signal and the command falls back to the local ``{base}`` ref.

    Detects the current state per :func:`_detect_worktree_state`, dispatches the
    rebase accordingly, and returns a TOON payload with ``status`` (``success``,
    ``error``, ``conflict``) and ``state`` (one of the eight documented labels).
    The reported ``base`` field stays the logical base the caller asked for;
    ``rebase_ref`` carries the actual ref rebased onto so the behaviour is
    observable. On conflict, the rebase is left in progress with conflict markers
    so the caller can inspect or abort. All git invocations use
    ``git -C {worktree_path}``; no working directory is implicitly assumed.

    ``action`` discriminator on a successful rebase: HEAD is read immediately
    before and after the rebase, and the two SHAs decide the verdict —
    ``pre_sha != post_sha`` means the rebase replayed commits and yields
    ``action: 'rebased'``; ``pre_sha == post_sha`` means the branch already
    contained the rebase ref and the rebase replayed nothing, yielding
    ``action: 'noop'``. Both SHAs are reported on the payload so the verdict is
    substantiated by evidence rather than asserted. The ``clean``-state early
    return above emits ``action: 'noop'`` without running a rebase at all.
    """
    target, error = _resolve_worktree_path_for_plan(args.plan_id)
    if error is not None:
        return error

    main_root = _find_plan_root_from_cwd()
    if main_root is None:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': 'plan_resolution_failed',
            'state': 'missing-target',
            'message': 'cannot resolve main git checkout root for rebase',
        }

    # Early-return when the worktree directory is absent: the subsequent
    # ``git -C {target}`` calls would otherwise spawn subprocesses that fail and
    # print to stderr before ``_detect_worktree_state`` reports the same verdict.
    if not target.is_dir():
        return {
            'plan_id': args.plan_id,
            'worktree_path': str(target),
            'base': args.base,
            'rebase_ref': args.base,
            'state': 'missing-target',
            'status': 'error',
            'error': 'missing_target',
            'message': f'worktree path does not exist: {target}',
        }

    # Fetch the remote base so ``origin/{base}`` reflects the current remote tip,
    # then resolve the actual rebase target. When the worktree has no ``origin``
    # remote (local-only fixtures), the fetch fails softly and we fall back to the
    # local ``{base}`` ref so existing no-remote flows still resolve.
    run_git(['-C', str(target), 'fetch', 'origin', args.base])
    rc_remote, _remote_out, _remote_err = run_git(
        ['-C', str(target), 'rev-parse', '--verify', f'origin/{args.base}^{{commit}}']
    )
    rebase_base = f'origin/{args.base}' if rc_remote == 0 else args.base

    state, evidence = _detect_worktree_state(target, rebase_base, main_root)

    base_payload: dict[str, Any] = {
        'plan_id': args.plan_id,
        'worktree_path': str(target),
        'base': args.base,
        'rebase_ref': rebase_base,
        'state': state,
    }
    base_payload.update(evidence)

    # Reject states that require user action without touching git.
    if state == 'missing-target':
        return {
            **base_payload,
            'status': 'error',
            'error': 'missing_target',
            'message': f'worktree path does not exist: {target}',
        }
    if state == 'missing-base':
        return {
            **base_payload,
            'status': 'error',
            'error': 'missing_base',
            'message': f'base ref not found: {rebase_base}',
        }
    if state == 'detached':
        return {
            **base_payload,
            'status': 'error',
            'error': 'detached_head',
            'message': 'HEAD is detached; rebase requires a checked-out branch',
        }
    if state == 'dirty':
        return {
            **base_payload,
            'status': 'error',
            'error': 'dirty_worktree',
            'message': ('worktree has uncommitted changes; stash, commit, or discard before rebasing'),
        }

    # ``clean`` — already up-to-date relative to base. No-op rebase.
    if state == 'clean':
        return {
            **base_payload,
            'status': 'success',
            'action': 'noop',
            **_EXECUTOR_REFRESH_NOT_REPLAYED,
            'message': 'branch is already at base; no rebase needed',
        }

    # A branch that already CONTAINS ``rebase_base`` (the base tip is an ancestor
    # of HEAD, i.e. ``behind == 0``) is up to date and is never rebased. Running
    # ``git rebase`` over it is not a no-op when the branch carries merge commits
    # from the base (an execute-time ``merge origin/main``): the rebase drops the
    # merges, linearizes the branch, and replays commits whose content is already
    # upstream — manufacturing conflicts on work that landed on the base. The
    # ancestry check is authoritative; the ``behind`` count is not consulted for it.
    _rc_pre, pre_sha, _pre_err = run_git(['-C', str(target), 'rev-parse', 'HEAD'])
    rc_anc, _anc_out, _anc_err = run_git(['-C', str(target), 'merge-base', '--is-ancestor', rebase_base, 'HEAD'])
    if rc_anc == 0:
        return {
            **base_payload,
            'status': 'success',
            'action': 'noop',
            'pre_sha': pre_sha,
            'post_sha': pre_sha,
            **_EXECUTOR_REFRESH_NOT_REPLAYED,
            'message': f'branch already contains {rebase_base}; no rebase needed',
        }

    # ``ahead`` (diverged) and ``behind`` attempt a rebase. The detected state
    # is preserved in the response so callers can distinguish. Rebase onto the
    # resolved ``rebase_base`` (``origin/{base}`` when present, else local
    # ``{base}``) so a single invocation lands the branch on the remote tip.
    # ``pre_sha`` / ``post_sha`` substantiate whether history actually changed.
    rc, _stdout, stderr = run_git(['-C', str(target), 'rebase', rebase_base])
    if rc == 0:
        _rc_post, post_sha, _post_err = run_git(['-C', str(target), 'rev-parse', 'HEAD'])
        replayed = pre_sha != post_sha
        # Only a rebase that actually replayed commits can have brought upstream
        # script changes into the tree, so a ``noop`` skips the probe entirely
        # rather than paying for it on every finalize entry.
        executor_refresh = _refresh_worktree_executor(target) if replayed else _EXECUTOR_REFRESH_NOT_REPLAYED
        return {
            **base_payload,
            'status': 'success',
            'action': 'rebased' if replayed else 'noop',
            'pre_sha': pre_sha,
            'post_sha': post_sha,
            **executor_refresh,
            'message': (
                f'rebased {evidence.get("head_branch", "HEAD")} onto {rebase_base}'
                if replayed
                else (f'branch already contained {rebase_base}; the rebase replayed no commits and HEAD is unchanged')
            ),
        }

    # Non-zero exit means rebase produced conflicts (or another git
    # error). Inspect for an in-progress rebase to surface the conflict
    # state cleanly. Conflict markers are intentionally left in place
    # so the caller can resolve manually.
    #
    # The state directories live in the WORKTREE's git dir. In a linked
    # worktree (``git worktree add`` — the layout every plan worktree uses)
    # ``target/.git`` is a pointer FILE, so probing through it never matches and
    # a real conflict would be reported as ``rebase_failed`` with the rebase
    # still in progress. Resolve the git dir instead of assuming a directory.
    rc_gd, git_dir_out, _gd_err = run_git(['-C', str(target), 'rev-parse', '--absolute-git-dir'])
    resolved_git_dir = git_dir_out.strip()
    git_dir = Path(resolved_git_dir) if rc_gd == 0 and resolved_git_dir else target / '.git'
    rebase_state_dir = git_dir / 'rebase-merge'
    rebase_apply_dir = git_dir / 'rebase-apply'
    in_progress = rebase_state_dir.exists() or rebase_apply_dir.exists()

    if in_progress:
        # Enumerate conflicting paths via ``git diff --name-only --diff-filter=U``.
        rc_d, conflicts_out, _err = run_git(['-C', str(target), 'diff', '--name-only', '--diff-filter=U'])
        conflicts = [line for line in conflicts_out.splitlines() if line.strip()] if rc_d == 0 else []
        return {
            **base_payload,
            'status': 'conflict',
            'state': 'conflict',
            'error': 'rebase_conflict',
            'conflicts': conflicts,
            'message': (
                f'rebase produced conflicts ({len(conflicts)} file(s)); '
                'resolve and run `git rebase --continue` or `git rebase --abort`'
            ),
        }

    # Rebase failed for another reason (e.g., invalid args). Surface git's stderr.
    return {
        **base_payload,
        'status': 'error',
        'error': 'rebase_failed',
        'message': f'git rebase failed: {stderr.strip() or "non-zero exit"}',
    }


def cmd_worktree_list(_args):
    """Enumerate plans whose status.json declares a worktree.

    Reads from ``manage-status list`` and filters on
    ``metadata.use_worktree == true`` by resolving each plan through
    ``file_ops.resolve_plan_context``. Plans without a configured worktree
    are silently skipped.

    Propagates the ``scope`` field (``main`` / ``worktree_local`` / ``unknown``)
    from the underlying ``manage-status list`` census onto its own output: this
    verb inherits the enumeration's cwd-scoped blindness, so a ``worktree_local``
    listing is BLIND to sibling worktrees and an absent plan under it is
    ``unknown``, NOT authoritative absence (the sibling-worktree shape). A consumer MUST NOT
    read an empty ``worktree_local`` listing as proof that no other worktree exists.
    See ``manage-locks/standards/cwd-keyed-store-resolution-audit.md``.
    """
    rc, stdout, stderr = _manage_status_call('list')
    if rc != 0:
        return {
            'status': 'error',
            'error': 'plan_resolution_failed',
            'message': (stderr or stdout).strip() or 'manage-status list failed',
        }

    rows = parse_toon_table(stdout, 'plans')
    plan_ids = [str(row.get('id')) for row in rows if row.get('id')]

    # Propagate the census scope from the underlying list output — single-sourced in
    # manage-status cmd_list (_resolution_scope), never re-derived here. A malformed
    # or scope-less output fails closed to 'unknown' rather than a false 'main'.
    try:
        parsed = parse_toon(stdout)
        # `or 'unknown'` normalizes an explicit None value (key present but null)
        # to the fail-closed scope, not just an absent key.
        scope = (parsed.get('scope') or 'unknown') if isinstance(parsed, dict) else 'unknown'
    except Exception:  # a parse failure degrades to the fail-closed scope
        scope = 'unknown'

    worktrees: list[dict[str, str]] = []
    for plan_id in plan_ids:
        path, error = _resolve_worktree_path_for_plan(plan_id)
        if error is not None or path is None:
            continue
        worktrees.append(
            {
                'plan_id': plan_id,
                'path': str(path),
                'branch': _read_metadata_field(plan_id, 'worktree_branch'),
            }
        )

    try:
        worktrees_root = str(get_worktree_root())
    except RuntimeError:
        worktrees_root = ''

    return {
        'status': 'success',
        'worktrees_root': worktrees_root,
        'scope': scope,
        'count': len(worktrees),
        'worktrees': worktrees,
    }


def _plan_dir_on_current_checkout(plan_id: str) -> bool:
    """Return True when the plan directory lives on the CURRENT checkout.

    Reuses the uniform cwd walk-up (:func:`_find_plan_root_from_cwd`) to find
    the enclosing checkout root, then probes
    ``{root}/.plan/local/plans/{plan_id}/status.json`` on disk. This is the
    same single cwd-relative rule the rest of the codebase uses (ADR-002), so
    an already-cwd-pinned worktree resolves to its own plan dir (``current``)
    and a main-checkout plan resolves to main's plan dir (``current``).
    """
    root = _find_plan_root_from_cwd()
    if root is None:
        return False
    return (root / _PLAN_DIR_NAME / 'local' / 'plans' / plan_id / 'status.json').is_file()


def cmd_locate_plan_checkout(args):
    """Report where a plan's directory currently lives.

    Resolves one of three states without raw ``git worktree list --porcelain``
    re-parsing — reusing :func:`_plan_dir_on_current_checkout` (the uniform cwd
    walk-up) and :func:`_resolve_worktree_path_for_plan` (the canonical
    manage-status channel):

    - ``current`` — the plan directory exists on the current checkout's
      ``.plan/local/plans/{plan_id}/status.json`` (covers both main-checkout
      plans and the already-cwd-pinned-in-worktree case; idempotent).
    - ``worktree`` — the plan dir lives in its worktree but NOT on the current
      checkout. Resolved by two paths, tried in order: (1) the canonical
      manage-status channel (:func:`_resolve_worktree_path_for_plan`), which
      still succeeds for a not-yet-moved plan whose ``status.json`` is on main;
      (2) a structural ``get_worktree_root() / {plan_id}`` filesystem probe that
      handles the moved-in-from-main case — a phase-5+ plan whose dir was MOVED
      into its worktree (ADR-002) is invisible to the manage-status channel
      (its ``status.json`` is no longer on main), so the verb probes the
      canonical worktree location directly and confirms ``status.json`` on disk.
    - ``not_found`` — neither location holds the plan dir.

    Returns TOON ``{status: success, plan_id, location, worktree_path?}`` where
    ``worktree_path`` is present only for ``location == worktree``.
    """
    plan_id = args.plan_id

    # State (a): plan dir on the current checkout (main or already-pinned
    # worktree). This is checked first so an already-cwd-pinned worktree
    # returns ``current`` (idempotent — no double-cd at the entry preflight).
    if _plan_dir_on_current_checkout(plan_id):
        return {
            'status': 'success',
            'plan_id': plan_id,
            'location': 'current',
        }

    # State (b): a registered worktree holds the plan dir, but the current
    # checkout does not. Two resolution paths are tried in order.
    #
    # Primary: the canonical manage-status channel. This still succeeds for a
    # not-yet-moved plan whose status.json is on main (the channel reads
    # metadata.worktree_path from main's status.json).
    worktree_path, error = _resolve_worktree_path_for_plan(plan_id)
    if error is not None:
        # Propagate critical infrastructure failures (executor missing, timeout,
        # parse error) instead of silently masking them as "not_found". Expected
        # non-worktree or missing-plan errors contain well-known substrings and
        # are treated as "not_found" so the caller can proceed normally.
        #
        # The no-worktree half of that classification is STRUCTURAL, not textual:
        # ``_resolve_worktree_path_for_plan`` emits the verbatim "No worktree
        # configured" message off the resolver's ``has_worktree`` face. Only the
        # missing-plan half is textual, and it matches manage-status's own
        # wording ("status.json not found") as relayed by the resolver — the same
        # dependency this check always had, one indirection deeper. The sibling
        # ``integrate_into_main._resolve_worktree_path_for_plan`` mirrors it.
        msg = error.get('message', '').lower()
        _expected_substrings = ('no worktree configured', 'not found', 'does not exist')
        if not any(s in msg for s in _expected_substrings):
            return error
    if worktree_path is not None:
        status_json = worktree_path / _PLAN_DIR_NAME / 'local' / 'plans' / plan_id / 'status.json'
        if status_json.is_file():
            return {
                'status': 'success',
                'plan_id': plan_id,
                'location': 'worktree',
                'worktree_path': str(worktree_path),
            }

    # Fallback (structural probe): the manage-status channel could not resolve
    # the worktree path (expected/masked error or None) — the canonical
    # moved-in-from-main case, where the plan's status.json was MOVED off main
    # into its worktree at phase-5 entry (ADR-002), so manage-status (reading
    # main's status.json) no longer finds it. Probe the canonical worktree
    # location directly — the exact ``get_worktree_root() / {plan_id}`` layout
    # ``worktree-create`` materializes — and confirm status.json on disk.
    try:
        candidate = get_worktree_root() / plan_id
    except RuntimeError:
        # Outside a git repo: no worktree root to probe. Fall through to State (c).
        candidate = None
    if candidate is not None:
        status_json = candidate / _PLAN_DIR_NAME / 'local' / 'plans' / plan_id / 'status.json'
        if status_json.is_file():
            return {
                'status': 'success',
                'plan_id': plan_id,
                'location': 'worktree',
                'worktree_path': str(candidate),
            }

    # State (c): neither location holds the plan dir.
    return {
        'status': 'success',
        'plan_id': plan_id,
        'location': 'not_found',
    }


# ============================================================================
# MAIN
# ============================================================================


def main():
    """Main entry point."""
    parser = create_workflow_cli(
        description='Git workflow operations',
        epilog="""
Examples:
  git-workflow.py format-commit --type feat --scope auth --subject "add login"
  git-workflow.py source-commit-gate --plan-id EXAMPLE-PLAN [--phase 6-finalize] [--changed-paths src/a.py,.plan/x]
  git-workflow.py commit --plan-id EXAMPLE-PLAN --message-file /p/.plan/temp/msg.txt [--step finalize-step-simplify] [--record-change] [--push]
  git-workflow.py analyze-diff --plan-id EXAMPLE-PLAN [--cached]
  git-workflow.py analyze-diff --project-dir /path/to/worktree [--cached]
  git-workflow.py detect-artifacts --root /path/to/repo
  git-workflow.py force-push-with-lease --plan-id EXAMPLE-PLAN
  git-workflow.py switch-and-pull --project-dir /path/to/main --base main
  git-workflow.py prune-local-and-remote-ref --project-dir /path/to/main --head feature/EXAMPLE-PLAN
  git-workflow.py worktree-path --plan-id EXAMPLE-PLAN
  git-workflow.py worktree-create --plan-id EXAMPLE-PLAN --branch feature/EXAMPLE-PLAN
  git-workflow.py worktree-remove --plan-id EXAMPLE-PLAN [--force]
  git-workflow.py worktree-list
  git-workflow.py worktree-rebase-to --plan-id EXAMPLE-PLAN --base main
  git-workflow.py locate-plan-checkout --plan-id EXAMPLE-PLAN
""",
        subcommands=[
            {
                'name': 'format-commit',
                'help': 'Format commit message following conventional commits',
                'handler': cmd_format_commit,
                'args': [
                    {
                        'flags': ['--type'],
                        'dest': 'commit_type',
                        'required': True,
                        'choices': VALID_TYPES,
                        'help': 'Commit type',
                    },
                    {'flags': ['--scope'], 'help': 'Commit scope'},
                    {'flags': ['--subject'], 'required': True, 'help': 'Commit subject'},
                    {'flags': ['--body'], 'help': 'Commit body'},
                    {'flags': ['--breaking'], 'help': 'Breaking change description'},
                    {'flags': ['--footer'], 'help': 'Additional footer'},
                ],
            },
            {
                'name': 'source-commit-gate',
                'help': 'Refuse a finalize-phase source-tree commit without sanction',
                'handler': cmd_source_commit_gate,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'help': 'Plan identifier — resolves working tree path and reads task/finding signals',
                    },
                    {
                        'flags': ['--project-dir'],
                        'dest': 'project_dir',
                        'help': 'Explicit working tree path (escape hatch when plan-id is unavailable)',
                    },
                    {
                        'flags': ['--phase'],
                        'help': (
                            "Phase override (default: the plan's current_phase; "
                            'no plan record means the gate does not apply)'
                        ),
                    },
                    {
                        'flags': ['--changed-paths'],
                        'dest': 'changed_paths',
                        'help': 'Comma-separated changed paths (default: derived from git diff --name-only HEAD)',
                    },
                ],
            },
            {
                'name': 'push',
                'help': 'Push the current branch through the pre-push gate-head barrier',
                'handler': cmd_push,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'help': (
                            'Plan identifier — resolves the working tree and the gate-head record '
                            '(derived from the working tree when omitted)'
                        ),
                    },
                    {
                        'flags': ['--project-dir'],
                        'dest': 'project_dir',
                        'help': 'Explicit working tree path (escape hatch when plan-id is unavailable)',
                    },
                ],
            },
            {
                'name': 'commit',
                'help': 'Commit through the source-commit gate (the sanctioned commit path)',
                'handler': cmd_commit,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'help': 'Plan identifier — resolves the working tree and reads task/finding signals',
                    },
                    {
                        'flags': ['--project-dir'],
                        'dest': 'project_dir',
                        'help': 'Explicit working tree path (escape hatch when plan-id is unavailable)',
                    },
                    {'flags': ['--message'], 'help': 'Commit message (one-line; prefer --message-file)'},
                    {
                        'flags': ['--message-file'],
                        'dest': 'message_file',
                        'help': 'Path to a file holding the commit message (use -F)',
                    },
                    {
                        'flags': ['--step'],
                        'help': (
                            'Finalize step id producing this commit — sanctions a source commit only '
                            "when the id is in the plan's composed phase-6 manifest"
                        ),
                    },
                    {
                        'flags': ['--record-change'],
                        'dest': 'record_change',
                        'action': 'store_true',
                        'help': (
                            "Record this commit's own kind=change ledger row — for a commit "
                            'that is not a deliverable settlement (a phase-5 quality-gate '
                            'rewrite, style fix or Javadoc fix). It lands under the constant '
                            'deliverable_id handback-commit, so a commit spanning two '
                            "deliverables' files needs no attribution decision; in "
                            '6-finalize the row is recorded without this flag.'
                        ),
                    },
                    {
                        'flags': ['--push'],
                        'action': 'store_true',
                        'help': 'Push the feature branch after a successful commit',
                    },
                ],
            },
            {
                'name': 'analyze-diff',
                'help': 'Capture and analyze the worktree diff to suggest a commit message',
                'handler': cmd_analyze_diff,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'help': 'Plan identifier — resolves working tree path via manage-status',
                    },
                    {
                        'flags': ['--project-dir'],
                        'dest': 'project_dir',
                        'help': 'Explicit working tree path (escape hatch when plan-id is unavailable)',
                    },
                    {
                        'flags': ['--cached'],
                        'action': 'store_true',
                        'help': 'Use staged diff (git diff --cached) instead of unstaged',
                    },
                ],
            },
            {
                'name': 'detect-artifacts',
                'help': 'Scan for committable artifacts',
                'handler': cmd_detect_artifacts,
                'args': [
                    {'flags': ['--root'], 'help': 'Root directory to scan (default: cwd)'},
                    {
                        'flags': ['--no-gitignore'],
                        'action': 'store_true',
                        'help': (
                            'Include gitignored files in results, and scan a tree whose '
                            'ignore set cannot be read (under default flags that is an '
                            'error, not a result). The nested git repository/worktree '
                            'skip is unconditional and unaffected by this flag.'
                        ),
                    },
                ],
            },
            {
                'name': 'force-push-with-lease',
                'help': 'Force-push feature branch to origin with --force-with-lease guard',
                'handler': cmd_force_push,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'help': (
                            'Plan identifier — resolves worktree path and branch name '
                            'via manage-status (mutually exclusive with --project-dir)'
                        ),
                    },
                    {
                        'flags': ['--project-dir'],
                        'dest': 'project_dir',
                        'help': (
                            'Explicit worktree path (escape hatch; '
                            'mutually exclusive with --plan-id; requires --branch)'
                        ),
                    },
                    {
                        'flags': ['--branch'],
                        'help': (
                            'Branch name to push (only with --project-dir; '
                            'resolved from plan metadata when --plan-id is used)'
                        ),
                    },
                ],
            },
            {
                'name': 'switch-and-pull',
                'help': 'Checkout base branch on main checkout and pull from origin',
                'handler': cmd_switch_and_pull,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'help': (
                            'Plan identifier — resolves main checkout root via manage-status '
                            '(mutually exclusive with --project-dir)'
                        ),
                    },
                    {
                        'flags': ['--project-dir'],
                        'dest': 'project_dir',
                        'help': ('Explicit main checkout path (escape hatch; mutually exclusive with --plan-id)'),
                    },
                    {
                        'flags': ['--base'],
                        'required': True,
                        'help': 'Base branch to check out and pull (e.g. main)',
                    },
                ],
            },
            {
                'name': 'prune-local-and-remote-ref',
                'help': 'Delete local feature branch and remote-tracking ref after merge',
                'handler': cmd_prune_ref,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'help': (
                            'Plan identifier — resolves main checkout root and head branch '
                            'via manage-status (mutually exclusive with --project-dir)'
                        ),
                    },
                    {
                        'flags': ['--project-dir'],
                        'dest': 'project_dir',
                        'help': (
                            'Explicit main checkout path (escape hatch; '
                            'mutually exclusive with --plan-id; requires --head)'
                        ),
                    },
                    {
                        'flags': ['--head'],
                        'help': (
                            'Feature branch name to delete (only with --project-dir; '
                            'resolved from plan metadata when --plan-id is used)'
                        ),
                    },
                    {
                        'flags': ['--mode'],
                        'choices': ['local_and_remote', 'local_only'],
                        'default': 'local_and_remote',
                        'help': (
                            'Deletion scope: local_and_remote (default) deletes both the '
                            'local branch and remote-tracking ref; local_only skips the '
                            'remote-tracking ref deletion (used in local-only plans)'
                        ),
                    },
                ],
            },
            {
                'name': 'branch-sync-state',
                'help': (
                    "Report push parity of the plan's feature branch vs its origin "
                    'tracking ref (ahead | synced | remote_absent_landed | '
                    'remote_absent_unverified); read-only, no fetch'
                ),
                'handler': cmd_branch_sync_state,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': (
                            'Plan identifier (mandatory — resolves the branch from '
                            'status.metadata.worktree_branch and the tree via the '
                            'canonical worktree-resolution channel)'
                        ),
                    },
                ],
            },
            {
                'name': 'worktree-path',
                'help': 'Resolve the persisted worktree path for a plan',
                'handler': cmd_worktree_path,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Plan identifier (mandatory — worktree subcommands operate on a worktree)',
                    },
                ],
            },
            {
                'name': 'worktree-create',
                'help': 'Create a plan worktree (+ feature branch + .plan symlink), or a detached base-sha tree with --detach',
                'handler': cmd_worktree_create,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Plan identifier (mandatory)',
                    },
                    {
                        'flags': ['--branch'],
                        'help': 'Feature branch name to create (omit with --detach)',
                    },
                    {
                        'flags': ['--detach'],
                        'dest': 'detach',
                        'action': 'store_true',
                        'help': (
                            'Create a detached, branchless base-sha worktree named {plan-id}-base '
                            '(the base-sha evidence tree); no branch and no plan-status bookkeeping'
                        ),
                    },
                    {
                        'flags': ['--base'],
                        'help': 'Base ref for the new branch, or the commit a --detach tree is checked out at (default: current HEAD)',
                    },
                ],
            },
            {
                'name': 'worktree-executor-refresh',
                'help': "Regenerate this plan's worktree executor (after the plan changes the script set)",
                'handler': cmd_worktree_executor_refresh,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Plan identifier (mandatory — the worktree is resolved from it)',
                    },
                ],
            },
            {
                'name': 'worktree-remove',
                'help': 'Remove a worktree (worktree first, then branch ref)',
                'handler': cmd_worktree_remove,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Plan identifier (mandatory)',
                    },
                    {
                        'flags': ['--force'],
                        'action': 'store_true',
                        'help': 'Force removal (use only if worktree is clean)',
                    },
                ],
            },
            {
                'name': 'worktree-list',
                'help': 'Enumerate plans whose status.json declares a worktree',
                'handler': cmd_worktree_list,
                'args': [],
            },
            {
                'name': 'locate-plan-checkout',
                'help': "Report where a plan's directory currently lives (current | worktree | not_found)",
                'handler': cmd_locate_plan_checkout,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Plan identifier (mandatory — resolves the plan checkout location)',
                    },
                ],
            },
            {
                'name': 'worktree-rebase-to',
                'help': "Rebase the worktree's branch onto --base, dispatching on the eight documented worktree states",
                'handler': cmd_worktree_rebase_to,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Plan identifier (mandatory — resolves the worktree path via manage-status)',
                    },
                    {
                        'flags': ['--base'],
                        'required': True,
                        'help': 'Base ref to rebase onto (e.g., main, origin/main)',
                    },
                ],
            },
            {
                'name': 'baseline-reconcile',
                'help': (
                    'Mechanical baseline reconciliation for phase-2-refine Step 3d '
                    '(fetch + diff + merge-tree conflict detection; no LLM dispatch)'
                ),
                'handler': cmd_baseline_reconcile,
                'args': [
                    {
                        'flags': ['--plan-id'],
                        'dest': 'plan_id',
                        'required': True,
                        'help': 'Plan identifier (mandatory — resolves worktree path and base branch)',
                    },
                    {
                        'flags': ['--base-branch'],
                        'dest': 'base_branch',
                        'help': (
                            'Optional override for the upstream base branch. '
                            'Default reads from plan config phase-2-refine.base_branch, '
                            'falling back to main.'
                        ),
                    },
                    {
                        'flags': ['--project-dir'],
                        'dest': 'worktree_path',
                        'help': (
                            'Optional override for the worktree path. Default reads '
                            'metadata.worktree_path from status.json. '
                            '(Replaces the deprecated --worktree-path flag.)'
                        ),
                    },
                    {
                        'flags': ['--skip-fetch'],
                        'dest': 'skip_fetch',
                        'action': 'store_true',
                        'help': (
                            'Skip the git fetch origin {base_branch} round-trip. '
                            'Use in tests with seeded local refs; the environment '
                            'variable PLAN_MARSHALL_SKIP_FETCH=1 has the same effect.'
                        ),
                    },
                    {
                        'flags': ['--no-emit'],
                        'dest': 'no_emit',
                        'action': 'store_true',
                        'help': (
                            'Run the checks and return the result TOON without writing any Q-Gate findings (dry-run).'
                        ),
                    },
                ],
            },
        ],
    )
    args = parser.parse_args()
    from triage_helpers import print_toon as _output_toon

    result = args.func(args)
    code = _output_toon(result)
    # A refusal is an ERROR EXIT, never a success payload carrying allowed:false.
    # The commit verb marks its refusal with `refused: True`; every other verb
    # keeps print_toon's exit code.
    if isinstance(result, dict) and result.get('refused'):
        return 1
    return code


if __name__ == '__main__':
    safe_main(main)()
