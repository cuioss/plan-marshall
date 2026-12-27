#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Manage solution outline documents.

Solution outlines support ASCII diagrams with box-drawing characters.
Content is written externally via Write tool, then validated by this script.

Usage:
    # Get target path for direct file write
    python3 manage-solution-outline.py resolve-path --plan-id EXAMPLE-PLAN

    # Validate existing file on disk
    python3 manage-solution-outline.py write --plan-id EXAMPLE-PLAN [--force]
    python3 manage-solution-outline.py update --plan-id EXAMPLE-PLAN

    python3 manage-solution-outline.py validate --plan-id EXAMPLE-PLAN
    python3 manage-solution-outline.py list-deliverables --plan-id EXAMPLE-PLAN
    python3 manage-solution-outline.py read --plan-id EXAMPLE-PLAN [--raw | --section summary | --deliverable-number N]
    python3 manage-solution-outline.py get-deliverable --plan-id EXAMPLE-PLAN --deliverable-number N
    python3 manage-solution-outline.py exists --plan-id EXAMPLE-PLAN
    python3 manage-solution-outline.py snapshot-criteria --plan-id EXAMPLE-PLAN
    python3 manage-solution-outline.py criteria-authorize --plan-id EXAMPLE-PLAN \\
        --deliverable-number 2 --criterion "criterion text" --decision "operator: ..." \\
        [--decision-type {rewrite,retirement}]
    python3 manage-solution-outline.py criteria-refreeze-authorize --plan-id EXAMPLE-PLAN \\
        --decision "operator: approve the re-freeze"
    python3 manage-solution-outline.py get-module-context
"""

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, cast

import resolve_project_dir as _routing
from _architecture_core import (
    DataNotFoundError,
    get_project_meta_path,
    iter_modules,
    load_module_derived,
    load_module_enriched_or_empty,
    load_project_meta,
    migrate_key_packages,
)
from _criteria_snapshot import (
    DECISION_REWRITE,
    DECISION_TYPES,
    authorize_change,
    authorize_refreeze,
    authorized_decision_records,
    criteria_state,
    write_snapshot,
)
from _findings_core import query_assessments
from _plan_parsing import (
    DECLARATION_FIELDS,
    ERROR_DOCUMENT_NOT_FOUND,
    ERROR_SECTION_NOT_FOUND,
    _slugify_section_name,
    declares_change,
    deliverable_write_set,
    extract_deliverables,
    is_foreign_path,
    normalize_declared_path,
    parse_document_sections,
    split_deliverable_blocks,
)
from _tasks_core import get_all_tasks, get_tasks_dir
from constants import VALID_STEP_INTENTS
from file_ops import atomic_write_file, base_path, cwd_checkout_root, output_toon, safe_main
from input_validation import (
    add_plan_id_arg,
    parse_args_with_toon_errors,
    require_valid_plan_id,
)
from toon_parser import ToonParseError, parse_toon, serialize_toon

SOLUTION_FILE = 'solution_outline.md'

#: Error code when the solution outline exists but cannot be decoded as UTF-8.
ERROR_DOCUMENT_UNREADABLE = 'document_unreadable'

# Solution-level metadata: scope_estimate enum (see standards/solution-outline-standard.md)
SCOPE_ESTIMATE_VALUES = ('none', 'surgical', 'single_module', 'multi_module', 'broad')

# Allowlist of solution-level fields readable via `get-field`.
SUPPORTED_FIELDS = ('scope_estimate',)


def extract_scope_estimate(solution_metadata: str) -> str | None:
    """Extract scope_estimate value from the Solution Metadata section body.

    Looks for a line matching ``- scope_estimate: VALUE`` (with optional leading
    whitespace and tolerant of `*` bullets). Returns the trimmed value, or
    ``None`` when the field is absent.
    """
    if not solution_metadata:
        return None
    for raw_line in solution_metadata.split('\n'):
        line = raw_line.strip()
        # Accept "- scope_estimate: X", "* scope_estimate: X", or "scope_estimate: X"
        if line.startswith('- '):
            line = line[2:].strip()
        elif line.startswith('* '):
            line = line[2:].strip()
        if line.startswith('scope_estimate:'):
            return line.split(':', 1)[1].strip()
    return None


def get_solution_path(plan_id: str) -> Path:
    """Get the solution outline file path."""
    return cast(Path, base_path('plans', plan_id, SOLUTION_FILE))


def _read_solution_or_not_found(plan_id: str) -> tuple[dict[str, Any] | None, str | None]:
    """Resolve the solution outline path, guarding the ``document_not_found`` case.

    Shared by ``cmd_read`` and ``cmd_get_deliverable``, which both perform the
    identical guard: resolve the path, return the ``document_not_found`` error
    dict (with the standard ``suggestions``) when the file is absent, otherwise
    read and return the file content.

    Returns ``(error_dict, None)`` when the file does not exist, or
    ``(None, content)`` when it does. Exactly one element is non-``None``.
    """
    file_path = get_solution_path(plan_id)
    if not file_path.exists():
        return {
            'status': 'error',
            'error': ERROR_DOCUMENT_NOT_FOUND,
            'plan_id': plan_id,
            'file': SOLUTION_FILE,
            'suggestions': [
                'Use resolve-path to get the target path, then Write tool to create the file',
                'Check plan_id spelling',
            ],
        }, None
    return None, file_path.read_text(encoding='utf-8')


def validate_solution_structure(content: str) -> tuple[list[str], list[str], dict[str, Any]]:
    """Validate solution outline document structure against deliverable contract.

    Returns (errors, warnings, info) where:
    - errors: Contract violations that must be fixed
    - warnings: Issues that should be addressed but don't block
    - info: Validation metadata
    """
    errors: list[str] = []
    warnings: list[str] = []
    info: dict[str, Any] = {'sections_found': [], 'deliverable_count': 0, 'deliverables': []}

    sections = parse_document_sections(content)

    # Required sections (Solution Metadata first to keep ordering stable)
    required_sections = ['solution_metadata', 'summary', 'overview', 'deliverables']
    for section in required_sections:
        if section in sections:
            info['sections_found'].append(section)
        else:
            errors.append(f'Missing required section: {section.replace("_", " ").title()}')

    # Optional sections
    optional_sections = ['approach', 'dependencies', 'risks_and_mitigations', 'risks']
    for section in optional_sections:
        if section in sections:
            info['sections_found'].append(section)

    # Extract compatibility from header metadata
    header = sections.get('_header', '')
    for line in header.split('\n'):
        if line.startswith('compatibility:'):
            info['compatibility'] = line.split(':', 1)[1].strip()
            break

    # Validate Solution Metadata block: scope_estimate is required and must be in enum.
    solution_metadata_body = sections.get('solution_metadata', '')
    if 'solution_metadata' in sections:
        scope_value = extract_scope_estimate(solution_metadata_body)
        if scope_value is None:
            errors.append('Missing scope_estimate in Solution Metadata')
        elif scope_value not in SCOPE_ESTIMATE_VALUES:
            errors.append(
                f"Invalid scope_estimate '{scope_value}' (must be one of: {', '.join(SCOPE_ESTIMATE_VALUES)})"
            )
        else:
            info['scope_estimate'] = scope_value

    # Validate deliverables section
    if 'deliverables' in sections:
        deliverables = extract_deliverables(sections['deliverables'])
        info['deliverable_count'] = len(deliverables)
        info['deliverables'] = [d['reference'] for d in deliverables]

        if not deliverables:
            errors.append('No numbered deliverables found (expected ### N. Title)')
        else:
            # Validate each deliverable against contract
            for d in deliverables:
                d_errors, d_warnings = validate_deliverable_contract(d)
                errors.extend(d_errors)
                warnings.extend(d_warnings)

    return errors, warnings, info


#: The bucket value asserting a deliverable changes no code.
_DOCUMENTATION_ONLY_BUCKET = 'documentation_only'


def _declared_bucket_vocabulary() -> tuple[str, ...] | None:
    """The file-type bucket vocabulary, READ from its one authority.

    Delegates to ``_manifest_core.CLASSIFICATION_BUCKETS`` — the same shared
    constants module this file already reaches into for
    ``_is_documentation_path`` — rather than restating the names here. The
    predecessor was a hand-copied mirror of the normative table in
    ``phase-3-outline/standards/outline-workflow-detail.md``, and a mirror of a
    set defined elsewhere warns on a VALID declaration the moment the classifier
    gains or renames a bucket. Its test read the same local copy, so neither side
    could see the drift.

    The parser upstream accepts any ``[a-z_]+``, so a misspelling reaches this
    layer looking like a bucket and — before the membership check — was read as
    one: the contradiction test compares against ``documentation_only`` by
    equality, so ``documentaton_only`` silently took the not-equal branch and the
    deliverable passed.

    Returns ``None`` when the authority cannot be imported, so the caller reports
    the value as UNCHECKED rather than treating an unavailable vocabulary as a
    passing membership test. The import is deferred and fail-open for the same
    reason :func:`_write_set_is_all_documentation`'s is: outline validation must
    not hard-fail because a sibling skill's module is off the current path.
    """
    try:
        from _manifest_core import CLASSIFICATION_BUCKETS
    except ImportError:
        return None
    return tuple(CLASSIFICATION_BUCKETS)


def _write_set_is_all_documentation(write_set: list[str]) -> bool | None:
    """Whether EVERY declared write is documentation by the owner-less rule.

    Delegates to ``_manifest_core._is_documentation_path`` — the aggregator's own
    extension-agnostic documentation predicate — rather than restating a suffix
    list here. A second copy of "what counts as documentation" is exactly the
    drift that lets the declared bucket and the derived one disagree while both
    look right.

    Returns ``None`` when the predicate cannot be imported, so the caller skips
    the check rather than guessing. The import is deferred and fail-open for the
    same reason ``_findings_core`` is elsewhere in this tree: outline validation
    must not hard-fail because a sibling skill's module is unavailable on the
    current path.
    """
    try:
        from _manifest_core import _is_documentation_path
    except ImportError:
        return None
    return all(_is_documentation_path(path) for path in write_set)


def _check_declared_bucket(num: int, deliverable: dict[str, Any], write_set: list[str]) -> tuple[list[str], list[str]]:
    """Check the recorded ``<!-- bucket: X -->`` against the declared write-set.

    Returns ``(errors, warnings)``. Only the one PROVABLE contradiction below is
    an error; everything else this function can observe about the bucket is a
    warning, because an error would reject outlines that are merely
    under-declared rather than wrong.

    The bucket is the audit trail for the deliverable's profile assignment, and
    it was authored by hand and read back by nobody — so a bucket that
    contradicted the very files it describes reached phase-4-plan unchallenged,
    and the profiles it licensed rode along with it.

    **Exactly one contradiction is adjudicated, and it is the only one this
    layer can PROVE.** When every declared write is documentation by suffix, the
    aggregator's bucket is necessarily ``documentation_only``: stage 1 of
    ``_classify_paths_via_extensions`` splits doc paths out *before* the build
    extensions run, so no extension sees them, no other role can be claimed, and
    the collapse has only ``documentation`` to work with. Any other declared
    bucket over that write-set is therefore false, and it is the shape a
    read-only reference produces — a consulted ``.py`` or test file in
    ``affected_files`` pulling a docs-only deliverable onto the code path.

    **The converse is NOT adjudicated, deliberately.** A write-set containing a
    non-doc path may still resolve to ``documentation_only``: infrastructure
    config collapses to it (the ``config`` role is excluded from the plan-wide
    collapse), a template whose render target is a doc or config takes that
    role, and a build extension may itself claim a path as ``config``. Deciding
    which of those applies needs ``BuildExtensionBase.classify_paths``, which
    this layer does not have. Erroring on the un-decidable case would reject an
    outline whose bucket is exactly what the classifier mandates — an
    infra-only deliverable resolves ``documentation_only``, and phase-3-outline's
    own standard says so — so the case is left to the aggregator rather than
    approximated. Approximating it is the second-weaker-classifier defect this
    check exists to catch, and building one here would be committing it.

    A deliverable with an empty write-set is skipped for the contradiction test
    — a verification-only deliverable declares no writes, so there is nothing
    for a bucket to contradict.

    **The states that used to return silently clean now say something.** Each
    was indistinguishable from "checked, and the bucket is fine":

    - **No bucket declared at all** over a non-empty write-set. The bucket is
      the audit trail for the profile assignment, so an absent one means the
      classifier was never applied — the exact condition this check exists to
      catch, and the one it was blind to. A WARNING, not an error: outlines
      predating the required-recording rule carry no bucket comment, and
      failing them would reject documents that are merely older than the rule.
    - **A declared value outside the bucket vocabulary.** The upstream parser
      accepts any ``[a-z_]+``, and the contradiction test below is an equality
      check, so a misspelling took the not-``documentation_only`` branch and
      passed. A warning rather than an error: the vocabulary is now READ from
      ``_manifest_core.CLASSIFICATION_BUCKETS`` (see
      :func:`_declared_bucket_vocabulary`) instead of mirrored here, so it tracks
      the classifier rather than gating it, but a value this validator rejects
      may still be one a consumer means to introduce.
    - **The bucket vocabulary could not be imported.** Reported as an UNCHECKED
      value with the authority named — an un-run membership test must not render
      identically to one that ran and accepted the bucket, which is the same
      absent-versus-measured distinction the predicate state below carries.
    - **The documentation predicate could not be imported.** The fail-open
      returns ``None``, and ``not None`` is truthy, so the un-run check took the
      same early return as a check that ran and found no contradiction. The
      warning names the unavailable predicate so an ImportError is legible as
      itself rather than as a clean result.
    """
    declared = deliverable.get('declared_bucket')
    warnings: list[str] = []
    normalized = declared.strip().lower() if declared else ''

    if normalized:
        vocabulary = _declared_bucket_vocabulary()
        if vocabulary is None:
            # An unavailable vocabulary is an UNCHECKED value, never a valid one.
            # Staying silent here would make an un-run membership test render
            # identically to one that ran and accepted the bucket.
            warnings.append(
                f'D{num}: declared bucket {declared!r} was NOT checked — the bucket '
                f'vocabulary (_manifest_core.CLASSIFICATION_BUCKETS) could not be '
                f'imported, so no membership test ran against it. This says nothing '
                f'about whether the value is a real bucket.'
            )
        elif normalized not in vocabulary:
            warnings.append(
                f'D{num}: declared bucket {declared!r} is not one of the documented '
                f'file-type buckets ({", ".join(vocabulary)}). The '
                f'bucket comment is parsed as free-form text, so an unrecognized '
                f'value is not compared against the write-set at all.'
            )
    elif write_set:
        warnings.append(
            f'D{num}: no file-type bucket declared, but the deliverable writes '
            f'{len(write_set)} file(s). Record the resolved bucket as '
            f'`**Profiles:** <!-- bucket: X -->` — without it there is no audit '
            f'trail that the file-type classifier was applied to this deliverable.'
        )

    # Everything below is the write-set contradiction test, which needs both a
    # declared bucket to test and a write-set to test it against.
    if not normalized or not write_set:
        return [], warnings
    if normalized == _DOCUMENTATION_ONLY_BUCKET:
        return [], warnings

    all_documentation = _write_set_is_all_documentation(write_set)
    if all_documentation is None:
        warnings.append(
            f'D{num}: bucket/write-set agreement was NOT checked — the '
            f'`_manifest_core._is_documentation_path` predicate could not be '
            f'imported, so the declared bucket {declared!r} stands unverified. '
            f'This is the fail-open path, not a clean result.'
        )
        return [], warnings
    if not all_documentation:
        return [], warnings
    return [
        f'D{num}: declared bucket {declared!r} contradicts the write-set, in which '
        f'every changed file is documentation: {write_set}. A file declared '
        f'(read) is consulted, not changed, and must not decide the bucket.'
    ], warnings


def validate_deliverable_contract(deliverable: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Validate a single deliverable against the deliverable contract.

    Contract requires:
    - Metadata block with required fields
    - Profiles block with valid profiles
    - A declared file-type bucket consistent with the declared write-set
    - A declared file surface: either **Affected files:** with explicit paths, or
      the survey-scope pair **Files to survey:** + **Files expected to mutate:**
    - Verification section
    - Success criteria
    - No unread bullet in the metadata, profiles or file lists
    """
    errors: list[str] = []
    warnings: list[str] = []
    num = deliverable['number']

    # Check 1: Metadata block exists
    metadata = deliverable.get('metadata', {})
    if not metadata:
        errors.append(f'D{num}: Missing **Metadata:** block')
    else:
        # Check 1a: All required metadata fields
        # module is required for skill resolution from architecture
        # Note: profile is now in separate **Profiles:** block, not in metadata
        required_fields = ['change_type', 'execution_mode', 'domain', 'module', 'depends']
        for field in required_fields:
            if field not in metadata:
                errors.append(f'D{num}: Missing metadata field: {field}')

        # Check 1b: Valid change_type (canonical vocabulary from change-types.md)
        valid_change_types = [
            'analysis',
            'feature',
            'enhancement',
            'bug_fix',
            'tech_debt',
            'verification',
        ]
        if metadata.get('change_type') and metadata['change_type'] not in valid_change_types:
            errors.append(
                f"D{num}: Invalid change_type '{metadata['change_type']}' (must be one of: {', '.join(valid_change_types)})"
            )

        # Check 1c: Valid execution_mode
        valid_modes = ['automated', 'manual', 'mixed']
        if metadata.get('execution_mode') and metadata['execution_mode'] not in valid_modes:
            errors.append(
                f"D{num}: Invalid execution_mode '{metadata['execution_mode']}' (must be one of: {', '.join(valid_modes)})"
            )

    # Check 2: Profiles block (separate from metadata)
    profiles = deliverable.get('profiles', [])
    valid_profiles = ['implementation', 'module_testing', 'integration_testing', 'verification']
    if not profiles:
        errors.append(f'D{num}: Missing **Profiles:** block')
    else:
        for profile in profiles:
            if profile not in valid_profiles:
                errors.append(f"D{num}: Invalid profile '{profile}' (must be one of: {', '.join(valid_profiles)})")

    # Check 2b: Warn when module_testing profile but no test files in the WRITE-SET.
    # The write-set, not the whole affected-files list: a deliverable that merely
    # READS a test file for reference has not thereby acquired a test surface, and
    # scanning the wholesale list let one such reference satisfy the profile.
    # No non-empty guard on the write-set: a module_testing deliverable whose
    # every entry is `(read)` has an EMPTY write-set and no written test file at
    # all, which is the sharpest instance of the case this check exists to
    # report. Guarding on non-emptiness silenced the check precisely there. A
    # verification-only deliverable is unaffected — it does not carry the
    # module_testing profile, so the profile test above already excludes it.
    write_set = deliverable_write_set(deliverable)
    if 'module_testing' in profiles:
        test_indicators = ('test/', 'Test.', '_test.', 'test_', '.test.', 'spec/', '/tests/')
        has_test_files = any(any(indicator in path for indicator in test_indicators) for path in write_set)
        if not has_test_files:
            warnings.append(
                f'D{num}: module_testing profile but no test files detected in the declared '
                f'write-set (expected paths containing: test/, Test., _test., test_, .test., spec/)'
            )

    # Check 2c: the declared file-type bucket must agree with the write-set —
    # and must be present and spelled like a bucket in the first place. Only the
    # provable contradiction is an error; the rest is reported as warnings.
    bucket_errors, bucket_warnings = _check_declared_bucket(num, deliverable, write_set)
    errors.extend(bucket_errors)
    warnings.extend(bucket_warnings)

    # Check 3: Affected files section
    #
    # A SURVEY-SCOPE deliverable declares `**Files to survey:**` +
    # `**Files expected to mutate:**` INSTEAD of a flat `**Affected files:**`
    # list (see phase-3-outline/standards/outline-workflow-detail.md § "Survey-
    # scope vs mutation-scope declaration"), so the section requirement is
    # satisfied by either form. Without this, an outline authored exactly as
    # that standard mandates failed validation with "Missing **Affected
    # files:** section" — the validator and the authoring standard disagreed
    # about what a declaration looks like.
    #
    # Only `affected_files` is walked by 3a/3b below, deliberately. The survey
    # pair's documented form carries no `(intent)` markers, and its candidate
    # pool MAY legitimately name a glob — both of which 3a/3b reject. The
    # closure reconciliation that DOES read the survey pair (a declared glob
    # against the enumerated file list) lives in the phase-4-plan mechanical
    # Q-Gate, where it can compare the declaration against the tree.
    #
    # Check 3c below is the one exception: it reads BOTH survey fields, but only
    # to compare them against each other for disjointness. It asserts nothing
    # about markers or globs, so the two reasons 3a/3b stay off this pair do not
    # apply to it.
    affected_files = deliverable.get('affected_files', [])
    survey_scope = deliverable.get('survey_scope', []) or []
    mutation_scope = deliverable.get('mutation_scope', []) or []
    declares_survey_pair = bool(survey_scope) and bool(mutation_scope)
    is_verification_only = 'verification' in profiles
    if not affected_files and not declares_survey_pair and not is_verification_only:
        errors.append(
            f'D{num}: Missing declared file surface — provide **Affected files:**, '
            f'or BOTH **Files to survey:** and **Files expected to mutate:** for a '
            f'survey-scope deliverable (one of the pair alone is not a complete '
            f'declaration)'
        )
    else:
        # Check 3a: No wildcards or vague references; Check 3b: required intent marker.
        for entry in affected_files:
            path = entry.get('path', '')
            intent = entry.get('intent')
            if '*' in path:
                errors.append(f'D{num}: Wildcard in affected files: {path}')
            if '...' in path:
                errors.append(f'D{num}: Ellipsis in affected files: {path}')
            if 'all ' in path.lower():
                errors.append(f'D{num}: Vague reference in affected files: {path}')
            # Check for reasonable path structure
            if not ('/' in path or path.endswith('.md') or path.endswith('.py')):
                warnings.append(f'D{num}: Unusual file path format: {path}')
            # Check 3b: every entry MUST carry a valid intent marker.
            if intent is None:
                errors.append(
                    f"D{num}: Affected file '{path}' missing intent marker (read|write-new|write-replace|delete)"
                )
            elif intent not in VALID_STEP_INTENTS:
                errors.append(
                    f"D{num}: Affected file '{path}' has invalid intent marker '{intent}' "
                    f'(must be one of: {", ".join(VALID_STEP_INTENTS)})'
                )

    # Check 3c: the survey pair must be DISJOINT — no path may be declared under
    # BOTH **Files to survey:** and **Files expected to mutate:**.
    #
    # `deliverable_write_set` states the disjointness as a property of the
    # standard and deduplicates defensively against it, but nothing ever checked
    # it, so a doubly-declared path was silently resolved in one direction: the
    # path lands in the write-set (mutation_scope is write-bearing) while the
    # survey declaration that called it read-only stands unchallenged in the
    # document. The deliverable then says two contradictory things about one
    # path — "I only examine this" and "I will change this" — and every consumer
    # believes whichever field it happens to read. That is a contract violation
    # the author must resolve, not a preference a derivation should settle.
    #
    # Compared on the NORMALIZED spelling so `./x/y.py` under one heading and
    # `x/y.py` under the other are caught as the one path they name.
    survey_paths = {
        normalize_declared_path(entry.get('path', ''))
        for entry in survey_scope
        if isinstance(entry, dict) and normalize_declared_path(entry.get('path', ''))
    }
    mutation_paths = {
        normalize_declared_path(entry.get('path', ''))
        for entry in mutation_scope
        if isinstance(entry, dict) and normalize_declared_path(entry.get('path', ''))
    }
    for path in sorted(survey_paths & mutation_paths):
        errors.append(
            f"D{num}: Path '{path}' is declared under BOTH **Files to survey:** and "
            f'**Files expected to mutate:** — the two fields must be disjoint. A survey '
            f'entry declares a file the deliverable only examines, a mutation entry '
            f'declares one it will change; declaring both makes the deliverable state '
            f'two contradictory intents for one path. Keep it in **Files expected to '
            f'mutate:** if it changes, otherwise in **Files to survey:**'
        )

    # Check 4: Verification section
    verification = deliverable.get('verification', {})
    if not verification:
        errors.append(f'D{num}: Missing **Verification:** section')
    else:
        if 'command' not in verification:
            warnings.append(f'D{num}: Verification missing Command')
        if 'criteria' not in verification:
            warnings.append(f'D{num}: Verification missing Criteria')

    # Check 5: Success criteria
    if not deliverable.get('has_success_criteria'):
        warnings.append(f'D{num}: Missing **Success Criteria:** section')

    # Check 6: every bullet of a structured list was read. A bullet the list's
    # rule cannot read is not part of the parsed record, so every check above
    # ran without it — the outline is refused rather than validated in part.
    for unread in deliverable.get('unparsed_bullets', []) or []:
        errors.append(
            f'D{num}: a bullet of the {unread.get("field", "")} list cannot be read and was '
            f'not taken into the deliverable: {unread.get("text", "")!r}'
        )

    return errors, warnings


def _deliverable_block_text(number: int, title: str, content: str) -> bytes:
    """Return the canonical bytes a deliverable hash covers.

    The canonical form is the deliverable heading line ``### {number}. {title}``
    followed by the block body (everything up to the next deliverable heading),
    normalized to a single trailing newline. Both parts come from
    :func:`_plan_parsing.split_deliverable_blocks`, so the hashed population is
    the parser's own block split rather than a second heading scan.
    """
    canonical = f'### {number}. {title}\n{content.strip()}\n'
    return canonical.encode('utf-8')


# =============================================================================
# deliverable-hashes — phase-keyed artifact (work/deliverable-hashes.toon)
# =============================================================================

#: Plan-scoped artifact persisting the phase-keyed hash rows and the
#: validator-input snapshot entries, relative to the plan directory.
HASH_ARTIFACT_FILE = 'work/deliverable-hashes.toon'

#: Reserved ``deliverable`` key prefix for a phase's whole-outline aggregate row.
WHOLE_OUTLINE_KEY_PREFIX = '__whole_outline__:'

#: Shape of a trusted stored fingerprint: a full lowercase SHA-256 hex digest.
#:
#: The artifact reader does not validate row shape, so a row can be present with
#: a missing, empty, or non-digest ``hash``. Such a row is a malformed record and
#: must not satisfy the aggregate-row presence test: that test marks this phase's
#: completed FULL pass for the per-deliverable skip, so trusting a hashless row
#: would let a skip fire on a record that holds no fingerprint — the fail-open
#: direction the skip predicate exists to prevent.
_SHA256_HEX_PATTERN = re.compile(r'[0-9a-f]{64}')


def _plan_dir(plan_id: str) -> Path:
    """Get the plan directory that holds both the outline and the hash artifact."""
    return cast(Path, base_path('plans', plan_id))


def _snapshot_hash(payload: Any) -> str:
    """Hash a snapshot payload canonically: sorted keys, non-ASCII kept literal.

    Sorting makes the digest independent of dict construction order, so the same
    store contents always hash identically across processes.
    """
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def _assessment_snapshot_hash(plan_id: str) -> str | None:
    """Fingerprint the unfiltered assessment store, or ``None`` when unreadable.

    ``None`` is the fail-closed signal: on ``--write`` the phase's snapshot
    entry is omitted, and on ``--check`` the phase reads as changed — an input
    that could not be compared must never read as an input proved identical.
    """
    try:
        result = query_assessments(plan_id)
    except (OSError, ValueError):
        return None
    if result.get('status') != 'success':
        return None
    return _snapshot_hash(result.get('assessments', []))


def _taskplan_snapshot_hash(plan_id: str) -> str | None:
    """Fingerprint the current task plan, or ``None`` when unreadable.

    The hashed population is the parsed task records in ascending task-number
    order — exactly the set the validators read through ``manage-tasks`` — so a
    task added, removed, or edited between passes changes the digest.
    """
    try:
        tasks = [task for _, task in get_all_tasks(get_tasks_dir(plan_id))]
    except (OSError, ValueError):
        return None
    return _snapshot_hash(tasks)


def _stored_snapshot_hash(artifact: dict[str, Any] | None, key: str, phase: str) -> str | None:
    """Return the stored snapshot hash for ``phase`` under ``key``, if any."""
    if artifact is None:
        return None
    for entry in artifact.get(key, []):
        if isinstance(entry, dict) and entry.get('phase') == phase:
            value = entry.get('hash')
            if value is not None:
                return str(value)
    return None


def _read_hash_artifact(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Read the hash artifact as ``(artifact, error)``; absent reads ``(None, None)``.

    Absence is a first pass, not a failure. An unreadable or unparseable
    artifact is one: reading it as absent would silently discard every recorded
    pass, and overwriting it would destroy rows nothing can reconstruct.
    """
    if not path.exists():
        return None, None
    try:
        content = path.read_text(encoding='utf-8')
    except (OSError, ValueError) as exc:
        return None, f'{path} could not be read: {exc}'
    try:
        return parse_toon(content), None
    except ToonParseError as exc:
        return None, f'{path} is not parseable TOON: {exc}'


def _artifact_error(plan_id: str, detail: str) -> dict[str, Any]:
    """Build the refusal payload for an unreadable hash artifact."""
    return {
        'status': 'error',
        'error': 'artifact_unreadable',
        'plan_id': plan_id,
        'file': HASH_ARTIFACT_FILE,
        'message': f'{detail}; refusing to treat the stored rows as absent or to overwrite them',
    }


def _fingerprint_outline(plan_id: str) -> dict[str, Any]:
    """Compute the current per-deliverable and whole-outline hashes.

    Returns either the ``status: error`` payload for an absent or undecodable
    outline, or a success payload carrying ``hashes``, ``whole_outline_hash``
    and ``deliverable_count``. Shared by all modes of
    :func:`cmd_deliverable_hashes`, so one call reads the outline once and the
    default, ``--write`` and ``--check`` outputs can never disagree about what
    was fingerprinted.
    """
    file_path = get_solution_path(plan_id)
    if not file_path.exists():
        return {
            'status': 'error',
            'error': ERROR_DOCUMENT_NOT_FOUND,
            'plan_id': plan_id,
            'file': SOLUTION_FILE,
        }

    raw = file_path.read_bytes()
    try:
        content = raw.decode('utf-8')
    except UnicodeDecodeError:
        return {
            'status': 'error',
            'error': ERROR_DOCUMENT_UNREADABLE,
            'plan_id': plan_id,
            'file': SOLUTION_FILE,
        }
    sections = parse_document_sections(content)
    deliverables_section = sections.get('deliverables', '')

    blocks = split_deliverable_blocks(deliverables_section)
    # Count cross-check through the second extractor: both enumerate the same
    # heading population by construction (shared DELIVERABLE_HEADING_PATTERN).
    deliverables = extract_deliverables(deliverables_section)

    hashes: list[dict[str, str]] = []
    for block in blocks:
        digest = hashlib.sha256(
            _deliverable_block_text(block['number'], block['title'], str(block.get('content') or ''))
        ).hexdigest()
        hashes.append({'deliverable': str(block['number']), 'hash': digest})

    return {
        'status': 'success',
        'hashes': hashes,
        'whole_outline_hash': hashlib.sha256(raw).hexdigest(),
        'deliverable_count': len(deliverables),
    }


def _write_hash_artifact(plan_id: str, phase: str, fingerprints: dict[str, Any], *, partial: bool) -> dict[str, Any]:
    """Merge the current fingerprints into the phase-keyed artifact.

    The merge replaces the current phase's rows and snapshot entries and
    preserves every other phase's. A full pass records the
    ``__whole_outline__:{phase}`` aggregate row; a ``partial`` pass records no
    aggregate — and drops one a previous full pass recorded — so a later check
    can never treat a partial pass as this phase's completed full pass.
    """
    artifact_path = _plan_dir(plan_id) / HASH_ARTIFACT_FILE
    artifact, error = _read_hash_artifact(artifact_path)
    if error:
        return _artifact_error(plan_id, error)
    stored = artifact or {}

    phase_prefix = f'{phase}:'
    aggregate_key = f'{WHOLE_OUTLINE_KEY_PREFIX}{phase}'

    rows: list[dict[str, str]] = [
        row
        for row in stored.get('hashes', [])
        if isinstance(row, dict)
        and not str(row.get('deliverable', '')).startswith(phase_prefix)
        and row.get('deliverable') != aggregate_key
    ]
    rows.extend({'deliverable': f'{phase}:{row["deliverable"]}', 'hash': row['hash']} for row in fingerprints['hashes'])
    aggregate_written = False
    if not partial:
        rows.append({'deliverable': aggregate_key, 'hash': fingerprints['whole_outline_hash']})
        aggregate_written = True

    snapshots: dict[str, list[dict[str, str]]] = {}
    for key, current in (
        ('assessment_snapshots', _assessment_snapshot_hash(plan_id)),
        ('taskplan_snapshots', _taskplan_snapshot_hash(plan_id)),
    ):
        entries = [entry for entry in stored.get(key, []) if isinstance(entry, dict) and entry.get('phase') != phase]
        if current is not None:
            entries.append({'phase': phase, 'hash': current})
        snapshots[key] = entries

    merged: dict[str, Any] = {
        'hashes': rows,
        'assessment_snapshots': snapshots['assessment_snapshots'],
        'taskplan_snapshots': snapshots['taskplan_snapshots'],
    }
    atomic_write_file(artifact_path, serialize_toon(merged))
    return {
        'status': 'success',
        'plan_id': plan_id,
        'phase': phase,
        'file': HASH_ARTIFACT_FILE,
        'deliverable_count': fingerprints['deliverable_count'],
        'aggregate_written': aggregate_written,
    }


def _check_hash_artifact(plan_id: str, phase: str, fingerprints: dict[str, Any]) -> dict[str, Any]:
    """Read the artifact back into per-row and whole-outline skip/run decisions.

    A per-deliverable ``skip`` requires all three of: the stored ``{phase}:{N}``
    hash equals the current one, the phase's aggregate row exists AND carries a
    valid digest (this phase completed a full pass at some point — a partial pass
    records none, and a malformed hashless row is no record at all), and the
    validator inputs are unchanged. The whole-outline ``skip`` additionally
    requires the stored aggregate hash to be equal. Anything else reads as
    ``run``: the fail-open direction belongs to validation, which merely
    re-runs, never to a skip.
    """
    artifact_path = _plan_dir(plan_id) / HASH_ARTIFACT_FILE
    artifact, error = _read_hash_artifact(artifact_path)
    if error:
        return _artifact_error(plan_id, error)

    stored: dict[str, str] = {}
    if artifact is not None:
        for row in artifact.get('hashes', []):
            if isinstance(row, dict):
                stored[str(row.get('deliverable', ''))] = str(row.get('hash', ''))

    aggregate_key = f'{WHOLE_OUTLINE_KEY_PREFIX}{phase}'
    aggregate_stored = stored.get(aggregate_key)
    aggregate_present = aggregate_stored is not None and _SHA256_HEX_PATTERN.fullmatch(aggregate_stored) is not None

    current_assessment = _assessment_snapshot_hash(plan_id)
    current_taskplan = _taskplan_snapshot_hash(plan_id)
    validator_inputs_unchanged = (
        current_assessment is not None
        and current_assessment == _stored_snapshot_hash(artifact, 'assessment_snapshots', phase)
        and current_taskplan is not None
        and current_taskplan == _stored_snapshot_hash(artifact, 'taskplan_snapshots', phase)
    )

    skip_note = f'not run (cached from phase {phase})'
    deliverables: list[dict[str, str]] = []
    for entry in fingerprints['hashes']:
        number = entry['deliverable']
        skip = stored.get(f'{phase}:{number}') == entry['hash'] and aggregate_present and validator_inputs_unchanged
        deliverables.append(
            {'deliverable': number, 'decision': 'skip' if skip else 'run', 'note': skip_note if skip else ''}
        )

    whole_skip = (
        aggregate_present and aggregate_stored == fingerprints['whole_outline_hash'] and validator_inputs_unchanged
    )
    return {
        'status': 'success',
        'plan_id': plan_id,
        'phase': phase,
        'artifact': 'present' if artifact is not None else 'absent',
        'deliverables': deliverables,
        'whole_outline_decision': 'skip' if whole_skip else 'run',
        'whole_outline_note': skip_note if whole_skip else '',
        'validator_inputs_unchanged': validator_inputs_unchanged,
    }


def cmd_deliverable_hashes(args: argparse.Namespace) -> dict[str, Any]:
    """Emit deterministic content hashes for the outline's deliverables.

    Reuses :mod:`_plan_parsing` as the read-only shared helper: the deliverable
    population comes from ``extract_deliverables`` (counts) and the hashed bytes
    come from ``split_deliverable_blocks`` (per-block canonical text). No
    heading regex lives here.

    Default mode is the original read-only output: per-deliverable SHA-256 hex
    digests plus the whole-outline SHA-256 over the full document bytes, with the
    ``phase`` echo as provenance. ``--write`` merges the current fingerprints
    into the plan-scoped ``work/deliverable-hashes.toon`` artifact — replacing
    this phase's rows and snapshot entries, preserving every other phase's — and
    ``--check`` reads that artifact back into per-deliverable and whole-outline
    ``skip``/``run`` decisions for the caller's phase-keyed skip rule. An
    outline that exists but cannot be decoded as UTF-8 returns ``status: error``
    with ``ERROR_DOCUMENT_UNREADABLE`` — a decode failure is a could-not-evaluate
    outcome, never an exception past the caller.
    """
    require_valid_plan_id(args)

    phase = getattr(args, 'phase', '3-outline')
    if getattr(args, 'partial', False) and not getattr(args, 'write', False):
        return {
            'status': 'error',
            'error': 'invalid_arguments',
            'plan_id': args.plan_id,
            'message': '--partial requires --write: only a write records a partial pass',
        }

    fingerprints = _fingerprint_outline(args.plan_id)
    if fingerprints['status'] == 'error':
        return fingerprints

    if getattr(args, 'write', False):
        return _write_hash_artifact(args.plan_id, phase, fingerprints, partial=bool(getattr(args, 'partial', False)))
    if getattr(args, 'check', False):
        return _check_hash_artifact(args.plan_id, phase, fingerprints)

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'phase': phase,
        'deliverable_count': fingerprints['deliverable_count'],
        'hashes': fingerprints['hashes'],
        'whole_outline_hash': fingerprints['whole_outline_hash'],
    }


# =============================================================================
# Commands
# =============================================================================


def cmd_validate(args: argparse.Namespace) -> dict[str, Any]:
    """Validate solution outline structure against deliverable contract."""
    require_valid_plan_id(args)

    file_path = get_solution_path(args.plan_id)

    if not file_path.exists():
        return {
            'status': 'error',
            'error': ERROR_DOCUMENT_NOT_FOUND,
            'plan_id': args.plan_id,
            'file': SOLUTION_FILE,
            'suggestions': [
                'Use resolve-path to get the target path, then Write tool to create the file',
                'Check plan_id spelling',
            ],
        }

    content = file_path.read_text(encoding='utf-8')
    errors, warnings, info = validate_solution_structure(content)

    if errors:
        return {
            'status': 'error',
            'error': 'validation_failed',
            'plan_id': args.plan_id,
            'issues': errors,
            'warnings': warnings,
            'deliverable_count': info['deliverable_count'],
        }

    validation = {
        'sections_found': ','.join(info['sections_found']),
        'deliverable_count': info['deliverable_count'],
        'deliverables': info['deliverables'],
    }

    if 'compatibility' in info:
        validation['compatibility'] = info['compatibility']
    if 'scope_estimate' in info:
        validation['scope_estimate'] = info['scope_estimate']

    result: dict[str, Any] = {
        'status': 'success',
        'plan_id': args.plan_id,
        'file': SOLUTION_FILE,
        'validation': validation,
    }

    if warnings:
        result['warnings'] = warnings

    return result


def cmd_list_deliverables(args: argparse.Namespace) -> dict[str, Any]:
    """List deliverables from solution outline."""
    require_valid_plan_id(args)

    file_path = get_solution_path(args.plan_id)

    if not file_path.exists():
        return {'status': 'error', 'error': ERROR_DOCUMENT_NOT_FOUND, 'plan_id': args.plan_id, 'file': SOLUTION_FILE}

    content = file_path.read_text(encoding='utf-8')
    sections = parse_document_sections(content)

    if 'deliverables' not in sections:
        return {
            'status': 'error',
            'plan_id': args.plan_id,
            'error': ERROR_SECTION_NOT_FOUND,
            'message': 'Deliverables section not found',
        }

    deliverables = extract_deliverables(sections['deliverables'])
    _annotate_foreign(deliverables)

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'deliverable_count': len(deliverables),
        'deliverables': deliverables,
    }


def _annotate_foreign(deliverables: list[dict[str, Any]]) -> None:
    """Stamp a ``foreign`` flag onto every deliverable and each of its declared
    file entries, in place.

    Two flags with two different meanings:

    - **Per entry** — every entry of the deliverable's declared surface
      (``affected_files``, plus the ``mutation_scope`` / ``survey_scope`` pair a
      survey-scope deliverable declares instead) gains ``foreign: true/false``
      derived purely lexically from :func:`is_foreign_path` against the project
      root (the git toplevel), whatever its intent. This flag keeps the raw
      host-vs-foreign split over paths, so a coverage ratio can separate the two
      populations instead of silently pooling them.
    - **Per deliverable** — the roll-up ``foreign: true`` means *this deliverable
      declares a foreign change*: at least one entry is lexically foreign AND
      passes :func:`declares_change`. A deliverable that only consults a foreign
      file (``read`` intent, or a marker-less ``Files to survey`` bullet, which
      parses as ``read``) names a foreign path but declares no foreign change, so
      it rolls up ``false`` while that entry's own flag stays ``true``. The
      phase-6 pre-archive landing gate applies the same predicate to the same
      per-entry flags, so the column and the gate agree on what a foreign change
      is.

    The project root is resolved once via :func:`cwd_checkout_root`. When the
    root cannot be resolved (not in a git checkout), every path is classified
    host (``foreign: false``) — the fail-open direction here is deliberate: the
    column is an *advisory* population marker, and the blocking decision lives in
    the landing gate, which resolves the root explicitly.
    """
    try:
        project_root = cwd_checkout_root()
    except Exception:
        project_root = None

    for deliverable in deliverables:
        declares_foreign_change = False
        # Every declaration field the parser emits, not `affected_files` alone. A
        # survey-scope deliverable declares `Files to survey:` +
        # `Files expected to mutate:` instead of the flat field, so scanning one
        # field would leave its whole surface unstamped — and the phase-6 landing
        # gate reads exactly these per-entry flags, so an unstamped foreign path
        # is one the gate cannot see.
        for field in DECLARATION_FIELDS:
            for entry in deliverable.get(field, []) or []:
                if not isinstance(entry, dict):
                    continue
                is_foreign = project_root is not None and is_foreign_path(entry.get('path', ''), project_root)
                entry['foreign'] = is_foreign
                declares_foreign_change = declares_foreign_change or (is_foreign and declares_change(entry))
        deliverable['foreign'] = declares_foreign_change


def _lookup_deliverable(plan_id: str, content: str, deliverable_number: int) -> dict[str, Any]:
    """Look up a single deliverable by number within solution outline content.

    Shared by ``cmd_read`` (``--deliverable-number`` branch) and
    ``cmd_get_deliverable``. Parses the document sections, guards the missing
    Deliverables section, iterates the extracted deliverables, and returns the
    matched deliverable dict on success. The error and success shapes mirror the
    ``read --deliverable-number`` contract exactly:

    - ``section_not_found`` when the Deliverables section is absent
    - ``deliverable_not_found`` (with ``available`` numbers) when no deliverable
      matches ``deliverable_number``
    - ``success`` (with the ``deliverable`` payload) on match
    """
    sections = parse_document_sections(content)
    if 'deliverables' not in sections:
        return {
            'status': 'error',
            'error': ERROR_SECTION_NOT_FOUND,
            'plan_id': plan_id,
            'message': 'Deliverables section not found',
        }

    deliverables = extract_deliverables(sections['deliverables'])

    for d in deliverables:
        if d['number'] == deliverable_number:
            return {
                'status': 'success',
                'plan_id': plan_id,
                'deliverable': d,
            }

    return {
        'status': 'error',
        'error': 'deliverable_not_found',
        'plan_id': plan_id,
        'number': deliverable_number,
        'available': [d['number'] for d in deliverables],
    }


def cmd_read(args: argparse.Namespace) -> dict[str, Any]:
    """Read solution outline."""
    require_valid_plan_id(args)

    error, content = _read_solution_or_not_found(args.plan_id)
    if error is not None:
        return error
    content = cast(str, content)

    # Handle --deliverable-number: read specific deliverable
    deliverable_number = getattr(args, 'deliverable_number', None)
    if deliverable_number is not None:
        return _lookup_deliverable(args.plan_id, content, deliverable_number)

    # Handle --section: read specific top-level ## section
    requested_section = getattr(args, 'section', None)
    if requested_section is not None:
        normalized = _slugify_section_name(requested_section)
        sections = parse_document_sections(content)
        if normalized not in sections:
            return {
                'status': 'error',
                'error': ERROR_SECTION_NOT_FOUND,
                'plan_id': args.plan_id,
                'requested_section': requested_section,
                'message': f"Section '{requested_section}' not found in {SOLUTION_FILE}",
            }
        body = sections[normalized]
        if getattr(args, 'raw', False):
            print(body)
            return {
                'status': 'success',
                'plan_id': args.plan_id,
                'file': SOLUTION_FILE,
                'section': normalized,
                'requested_section': requested_section,
                'raw': True,
            }
        return {
            'status': 'success',
            'plan_id': args.plan_id,
            'file': SOLUTION_FILE,
            'section': normalized,
            'requested_section': requested_section,
            'content': body,
        }

    if getattr(args, 'raw', False):
        print(content)
        return {'status': 'success', 'plan_id': args.plan_id, 'file': SOLUTION_FILE, 'raw': True}
    else:
        sections = parse_document_sections(content)
        result: dict[str, Any] = {
            'status': 'success',
            'plan_id': args.plan_id,
            'file': SOLUTION_FILE,
            'content': sections,
        }
        scope_value = extract_scope_estimate(sections.get('solution_metadata', ''))
        if scope_value is not None:
            result['scope_estimate'] = scope_value
        return result


def cmd_get_deliverable(args: argparse.Namespace) -> dict[str, Any]:
    """Read a single deliverable by number from the solution outline.

    Mirrors ``read --deliverable-number`` exactly: performs the same
    ``document_not_found`` guard ``cmd_read`` uses (via the shared
    ``_read_solution_or_not_found`` helper — identical error dict and
    suggestions), reads the content, then funnels through the shared
    ``_lookup_deliverable`` helper for the ``section_not_found`` /
    ``deliverable_not_found`` / success shapes.
    """
    require_valid_plan_id(args)

    error, content = _read_solution_or_not_found(args.plan_id)
    if error is not None:
        return error

    return _lookup_deliverable(args.plan_id, cast(str, content), args.deliverable_number)


def cmd_get_field(args: argparse.Namespace) -> dict[str, Any]:
    """Read a single solution-level metadata field.

    Currently supports: scope_estimate. Returns ``unknown_field`` for unsupported
    field names; ``field_not_found`` when the persisted document does not carry
    the requested field; ``document_not_found`` when the file is absent.
    """
    require_valid_plan_id(args)

    field_name = getattr(args, 'field', None)
    if field_name not in SUPPORTED_FIELDS:
        return {
            'status': 'error',
            'error': 'unknown_field',
            'plan_id': args.plan_id,
            'field': field_name,
            'supported': list(SUPPORTED_FIELDS),
        }

    file_path = get_solution_path(args.plan_id)
    if not file_path.exists():
        return {
            'status': 'error',
            'error': ERROR_DOCUMENT_NOT_FOUND,
            'plan_id': args.plan_id,
            'file': SOLUTION_FILE,
            'field': field_name,
        }

    content = file_path.read_text(encoding='utf-8')
    sections = parse_document_sections(content)

    # Currently only scope_estimate is supported (lives in Solution Metadata).
    if field_name == 'scope_estimate':
        value = extract_scope_estimate(sections.get('solution_metadata', ''))
        if value is None:
            return {
                'status': 'error',
                'error': 'field_not_found',
                'plan_id': args.plan_id,
                'file': SOLUTION_FILE,
                'field': field_name,
            }
        return {
            'status': 'success',
            'plan_id': args.plan_id,
            'file': SOLUTION_FILE,
            'field': field_name,
            'value': value,
        }

    # Unreachable: SUPPORTED_FIELDS gates the field name above.
    return {
        'status': 'error',
        'error': 'unknown_field',
        'plan_id': args.plan_id,
        'field': field_name,
    }


def cmd_exists(args: argparse.Namespace) -> dict[str, Any]:
    """Check if solution outline exists."""
    require_valid_plan_id(args)

    file_path = get_solution_path(args.plan_id)
    exists = file_path.exists()

    return {'status': 'success', 'plan_id': args.plan_id, 'file': SOLUTION_FILE, 'exists': exists}


def cmd_snapshot_criteria(args: argparse.Namespace) -> dict[str, Any]:
    """Freeze the outline's success criteria as the plan's criteria snapshot.

    Run at outline approval. The frozen record is what the functional review
    grades against and what the finalize completion gate reads for open
    Done-when criteria, so a criterion narrowed, reworded or dropped after
    approval is a difference from this record rather than a silent rewrite of
    the criteria the plan is judged by.
    """
    require_valid_plan_id(args)

    return write_snapshot(args.plan_id)


def cmd_criteria_authorize(args: argparse.Namespace) -> dict[str, Any]:
    """Log an operator decision on one frozen criterion.

    A frozen criterion that the current outline no longer carries verbatim is a
    blocking finding at the functional review, and only this verb's record clears
    it. It records the decision against the snapshot and then
    writes the decision-log line. A log that cannot be written withdraws the
    authorization, and the error names what became of it: ``rolled_back`` (the
    edit is gone and the record matches the file), ``tamper_flagged`` (the edit is
    gone but the record could not be withdrawn, so the snapshot reads ``tampered``
    until the operator repairs it) or ``inconsistent`` (the undo itself could not be
    completed). A withdrawal that itself fails is reported in the error message
    rather than claimed.

    ``--decision-type`` records WHAT the operator decided: ``rewrite`` (the default)
    approves changing the criterion's text, and ``retirement`` is the operator's
    decision to retire the deliverable that carries it — the only decision a
    ``retired`` functional-review verdict closes on.

    ``--check`` records the optional check the reversal check reads, as a JSON
    object carrying ``kind``, ``path`` and (for a line kind) ``value``. A
    malformed check is refused as ``check_invalid`` at authorize time and
    nothing is written.
    """
    require_valid_plan_id(args)

    check: dict[str, Any] | None = None
    raw_check = getattr(args, 'check', None)
    if raw_check is not None:
        try:
            parsed = json.loads(raw_check)
        except ValueError as exc:
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'check_invalid',
                'message': f'--check must be a JSON object: {exc}; nothing was written',
            }
        if not isinstance(parsed, dict):
            return {
                'status': 'error',
                'plan_id': args.plan_id,
                'error': 'check_invalid',
                'message': '--check must be a JSON object; nothing was written',
            }
        check = parsed

    return authorize_change(
        args.plan_id,
        args.deliverable_number,
        args.criterion,
        args.decision,
        phase=getattr(args, 'phase', '3-outline'),
        decision_type=getattr(args, 'decision_type', DECISION_REWRITE),
        check=check,
    )


def cmd_criteria_state(args: argparse.Namespace) -> dict[str, Any]:
    """Report the criteria snapshot's state and the digest comparison on its bytes."""
    require_valid_plan_id(args)

    return criteria_state(args.plan_id)


def cmd_criteria_decisions(args: argparse.Namespace) -> dict[str, Any]:
    """Assemble the reversal-check decisions document from the criteria snapshot."""
    require_valid_plan_id(args)

    return authorized_decision_records(args.plan_id)


def cmd_criteria_refreeze_authorize(args: argparse.Namespace) -> dict[str, Any]:
    """Log an operator decision authorizing a re-freeze of the criteria snapshot.

    A snapshot that already exists cannot be replaced by ``snapshot-criteria``
    without this decision; a phase rollback alone is not permission. The decision
    is logged through the same path ``criteria-authorize`` uses and recorded in the
    plan's status record, and the authorization is consumed by the one re-freeze it
    permits.
    """
    require_valid_plan_id(args)

    return authorize_refreeze(
        args.plan_id,
        args.decision,
        phase=getattr(args, 'phase', '3-outline'),
    )


def _validate_file_on_disk(plan_id: str, file_path: Path) -> tuple[int, dict[str, Any]]:
    """Validate solution outline file already on disk.

    Returns (exit_code, result_dict). exit_code 0 means success.
    Does NOT print - caller is responsible for output.
    """
    if not file_path.exists():
        return 1, {
            'status': 'error',
            'error': ERROR_DOCUMENT_NOT_FOUND,
            'plan_id': plan_id,
            'file': SOLUTION_FILE,
            'suggestions': [
                'Use resolve-path to get the target path, then Write tool to create the file',
                'Check plan_id spelling',
            ],
        }

    content = file_path.read_text(encoding='utf-8')

    if not content.strip():
        return 1, {
            'status': 'error',
            'error': 'empty_content',
            'plan_id': plan_id,
            'message': 'Content cannot be empty',
        }

    errors, warnings, info = validate_solution_structure(content)

    if errors:
        return 1, {
            'status': 'error',
            'error': 'validation_failed',
            'plan_id': plan_id,
            'issues': errors,
            'warnings': warnings,
            'deliverable_count': info['deliverable_count'],
        }

    validation = {
        'deliverable_count': info['deliverable_count'],
        'sections_found': ','.join(info['sections_found']),
    }

    if 'compatibility' in info:
        validation['compatibility'] = info['compatibility']
    if 'scope_estimate' in info:
        validation['scope_estimate'] = info['scope_estimate']

    result: dict[str, Any] = {
        'status': 'success',
        'plan_id': plan_id,
        'file': SOLUTION_FILE,
        'validation': validation,
    }

    if warnings:
        result['warnings'] = warnings

    return 0, result


def cmd_resolve_path(args: argparse.Namespace) -> dict[str, Any]:
    """Return the target file path for the solution outline.

    Used by LLM to get the path for direct file write via Write tool.
    """
    require_valid_plan_id(args)

    file_path = get_solution_path(args.plan_id)

    return {
        'status': 'success',
        'plan_id': args.plan_id,
        'path': str(file_path),
        'exists': file_path.exists(),
    }


def cmd_write(args: argparse.Namespace) -> dict[str, Any]:
    """Validate solution outline already written to disk.

    File must be written externally (via Write tool) before calling this command.
    Validates against the deliverable contract. Use --force to allow overwriting
    an existing file (checked before external write via resolve-path exists field).
    """
    require_valid_plan_id(args)

    file_path = get_solution_path(args.plan_id)

    _exit_code, result = _validate_file_on_disk(args.plan_id, file_path)
    if result.get('status') == 'success':
        result['action'] = 'created'
    return result


def cmd_update(args: argparse.Namespace) -> dict[str, Any]:
    """Validate an updated solution outline already written to disk.

    File must already exist and be updated externally (via Write tool).
    Validates against the deliverable contract.
    """
    require_valid_plan_id(args)

    file_path = get_solution_path(args.plan_id)

    if not file_path.exists():
        return {
            'status': 'error',
            'error': ERROR_DOCUMENT_NOT_FOUND,
            'plan_id': args.plan_id,
            'file': SOLUTION_FILE,
            'message': 'Cannot update: solution outline does not exist. Use write to create it.',
        }

    _exit_code, result = _validate_file_on_disk(args.plan_id, file_path)
    if result.get('status') == 'success':
        result['action'] = 'updated'
    return result


def _read_module_context(project_dir: str) -> dict[str, Any]:
    """Read the per-module project-architecture layout under ``project_dir``.

    Reads the top-level ``_project.json`` plus the per-module
    ``{derived,enriched}.json`` files and returns module information to help
    with file placement decisions during solution outline creation.

    The ``not_found`` status keys off ``_project.json`` existence — that file
    is the single source of truth for "which modules exist", matching the
    contract codified in ``_architecture_core``.
    """
    meta_path = get_project_meta_path(project_dir)

    if not meta_path.exists():
        return {
            'status': 'not_found',
            'file': str(meta_path.parent),
            'message': 'Project architecture not discovered. Run architecture discovery first.',
            'suggestion': 'Run: python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture discover',
        }

    try:
        load_project_meta(project_dir)
        module_names = iter_modules(project_dir)
    except DataNotFoundError as e:
        # Should not happen given the existence check above, but the helper
        # raises this exception type; surface it as the not_found branch.
        return {
            'status': 'not_found',
            'file': str(meta_path.parent),
            'message': str(e),
            'suggestion': 'Run: python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture discover',
        }
    except Exception as e:
        return {'status': 'error', 'error': 'parse_error', 'file': str(meta_path.parent), 'message': str(e)}

    modules_list: list[dict[str, Any]] = []
    context: dict[str, Any] = {'status': 'success', 'module_count': len(module_names), 'modules': modules_list}

    # The map returned here is the same map the architecture path serves, so the
    # repository's exclusion veto binds it too: placement decisions must not see
    # a skill the repository forbids. An unreadable configuration is an error,
    # never an unfiltered context.
    try:
        from extension_base import all_excluded_skills, filter_skill_map

        exclusions = all_excluded_skills(project_dir)
    except Exception as e:
        return {
            'status': 'error',
            'error': 'skill_exclusions_unreadable',
            'file': str(meta_path.parent),
            'message': str(e),
        }

    for name in module_names:
        try:
            derived = load_module_derived(name, project_dir)
        except DataNotFoundError:
            # ``_project.json`` lists the module but its ``derived.json`` is
            # missing — treat as an empty derived shape so callers still see
            # a stable per-module entry.
            derived = {}
        except Exception as e:
            return {'status': 'error', 'error': 'parse_error', 'file': str(meta_path.parent), 'message': str(e)}

        try:
            enriched = load_module_enriched_or_empty(name, project_dir)
        except Exception as e:
            return {'status': 'error', 'error': 'parse_error', 'file': str(meta_path.parent), 'message': str(e)}

        paths = derived.get('paths', {})
        module_info = {
            'name': name,
            'path': paths.get('module', '.'),
            'purpose': enriched.get('purpose', 'unknown'),
            'responsibility': enriched.get('responsibility', ''),
        }
        if enriched.get('key_packages'):
            # Report package keys as repo-relative PATHS (path is identity). A
            # document may still carry legacy dotted identifiers, and the derived
            # ``packages`` map already loaded above is the dotted→path bridge, so
            # the migration is applied on read here. A key the bridge does not
            # cover comes back unchanged and is reported as-is — the placement
            # context is more useful with the keys it has than with none.
            #
            # The migration is applied to a local copy rather than by routing
            # through ``merge_module_data``: that helper raises
            # ``DataNotFoundError`` when ``derived.json`` is absent, which would
            # forfeit the missing-derived tolerance established above (``derived``
            # falls back to ``{}``) and turn a degraded-but-readable module into a
            # hard failure of the whole context read.
            migrated, _unresolved = migrate_key_packages(
                enriched['key_packages'], derived.get('packages') or {}, project_dir
            )
            module_info['key_packages'] = list(migrated.keys())
        if enriched.get('tips'):
            module_info['tips'] = enriched['tips']
        if enriched.get('insights'):
            module_info['insights'] = enriched['insights']
        if enriched.get('best_practices'):
            module_info['best_practices'] = enriched['best_practices']
        if enriched.get('skills_by_profile'):
            served = enriched['skills_by_profile']
            if exclusions:
                served = filter_skill_map(served, exclusions)
            module_info['skills_by_profile'] = served
        modules_list.append(module_info)

    return context


def _stamp_read_provenance(args: argparse.Namespace, payload: dict[str, Any]) -> dict[str, Any]:
    """Name the checkout the architecture context was actually read from.

    ``get-module-context`` degrades to the cwd-relative checkout root when the
    plan declares ``use_worktree=true`` but its worktree is not materialized
    yet (see the ``WorktreeResolutionError`` branch in :func:`main`). That
    degradation must never be silent, so every payload stamped by this helper
    carries:

    * ``project_dir`` — the directory the context was actually read from.
    * ``worktree_fallback`` — ``True`` only when the read degraded to the
      checkout root because the plan's worktree could not be resolved.
    * ``worktree_fallback_reason`` — present only when ``worktree_fallback``
      is ``True``, naming the resolution failure verbatim.

    A caller can therefore tell "read from the plan's worktree" from "read
    from the checkout root because no worktree exists yet" without inferring
    it from the path.
    """
    reason = getattr(args, 'worktree_fallback_reason', None)
    stamped: dict[str, Any] = {
        'status': payload['status'],
        'project_dir': str(getattr(args, 'project_dir', '.')),
        'worktree_fallback': reason is not None,
    }
    if reason is not None:
        stamped['worktree_fallback_reason'] = reason
    for key, value in payload.items():
        if key != 'status':
            stamped[key] = value
    return stamped


def cmd_get_module_context(args: argparse.Namespace) -> dict[str, Any]:
    """Get project architecture context for placement decisions.

    Thin wrapper over :func:`_read_module_context` that stamps the read
    provenance (:func:`_stamp_read_provenance`) onto the payload, so the
    reported context always names the checkout it came from.
    """
    payload = _read_module_context(getattr(args, 'project_dir', '.'))
    return _stamp_read_provenance(args, payload)


# =============================================================================
# Main
# =============================================================================


@safe_main
def main() -> int:
    parser = argparse.ArgumentParser(description='Manage solution outline documents', allow_abbrev=False)
    subparsers = parser.add_subparsers(dest='command', required=True, help='Command')

    # validate
    validate_parser = subparsers.add_parser('validate', help='Validate solution structure', allow_abbrev=False)
    add_plan_id_arg(validate_parser)
    validate_parser.set_defaults(func=cmd_validate)

    # list-deliverables
    list_parser = subparsers.add_parser('list-deliverables', help='Extract deliverables', allow_abbrev=False)
    add_plan_id_arg(list_parser)
    list_parser.set_defaults(func=cmd_list_deliverables)

    # read
    read_parser = subparsers.add_parser('read', help='Read solution outline', allow_abbrev=False)
    add_plan_id_arg(read_parser)
    read_parser.add_argument('--raw', action='store_true', help='Output raw content')
    read_selector_group = read_parser.add_mutually_exclusive_group()
    read_selector_group.add_argument('--deliverable-number', type=int, help='Read specific deliverable by number')
    read_selector_group.add_argument(
        '--section',
        type=str,
        help='Read a specific top-level ## section by name (case-insensitive, e.g. summary, overview)',
    )
    read_parser.set_defaults(func=cmd_read)

    # get-deliverable
    get_deliverable_parser = subparsers.add_parser(
        'get-deliverable', help='Read a single deliverable by number', allow_abbrev=False
    )
    add_plan_id_arg(get_deliverable_parser)
    get_deliverable_parser.add_argument(
        '--deliverable-number',
        type=int,
        required=True,
        help='Deliverable number to read',
    )
    get_deliverable_parser.set_defaults(func=cmd_get_deliverable)

    # exists
    exists_parser = subparsers.add_parser('exists', help='Check if solution exists', allow_abbrev=False)
    add_plan_id_arg(exists_parser)
    exists_parser.set_defaults(func=cmd_exists)

    # get-field
    get_field_parser = subparsers.add_parser(
        'get-field',
        help='Read a single solution-level metadata field (e.g., scope_estimate)',
        allow_abbrev=False,
    )
    add_plan_id_arg(get_field_parser)
    get_field_parser.add_argument(
        '--field',
        type=str,
        required=True,
        help=f'Field name (supported: {", ".join(SUPPORTED_FIELDS)})',
    )
    get_field_parser.set_defaults(func=cmd_get_field)

    # resolve-path
    resolve_parser = subparsers.add_parser(
        'resolve-path', help='Get target file path for direct Write', allow_abbrev=False
    )
    add_plan_id_arg(resolve_parser)
    resolve_parser.set_defaults(func=cmd_resolve_path)

    # write
    write_parser = subparsers.add_parser(
        'write', help='Validate solution outline on disk (written via Write tool)', allow_abbrev=False
    )
    add_plan_id_arg(write_parser)
    write_parser.add_argument('--force', action='store_true', help='(legacy, ignored)')
    write_parser.set_defaults(func=cmd_write)

    # update
    update_parser = subparsers.add_parser(
        'update',
        help='Validate updated solution outline on disk (written via Write tool)',
        allow_abbrev=False,
    )
    add_plan_id_arg(update_parser)
    update_parser.set_defaults(func=cmd_update)

    # get-module-context
    context_parser = subparsers.add_parser(
        'get-module-context', help='Get project structure context for placement', allow_abbrev=False
    )
    context_parser.add_argument(
        '--project-dir',
        default='.',
        help=(
            'Project directory containing .plan/project-architecture/ '
            '(default: current directory). Mutually exclusive with --plan-id.'
        ),
    )
    _routing.add_plan_id_arg(context_parser)
    context_parser.set_defaults(func=cmd_get_module_context)

    # snapshot-criteria
    snapshot_parser = subparsers.add_parser(
        'snapshot-criteria',
        help='Freeze the outline success criteria as the plan criteria snapshot (outline approval)',
        allow_abbrev=False,
    )
    add_plan_id_arg(snapshot_parser)
    snapshot_parser.set_defaults(func=cmd_snapshot_criteria)

    # criteria-authorize
    authorize_parser = subparsers.add_parser(
        'criteria-authorize',
        help='Log an operator decision on a frozen criterion (rewrite or retirement)',
        allow_abbrev=False,
    )
    add_plan_id_arg(authorize_parser)
    authorize_parser.add_argument(
        '--deliverable-number',
        type=int,
        required=True,
        dest='deliverable_number',
        help='Deliverable whose frozen criterion the decision is recorded against',
    )
    authorize_parser.add_argument(
        '--criterion',
        required=True,
        help='The frozen criterion text the decision is recorded against',
    )
    authorize_parser.add_argument(
        '--decision',
        required=True,
        help='The operator decision',
    )
    authorize_parser.add_argument(
        '--decision-type',
        choices=DECISION_TYPES,
        default=DECISION_REWRITE,
        dest='decision_type',
        help=(
            'What the operator decided: rewrite (default) approves changing the criterion text; '
            'retirement is the decision to retire the deliverable that carries it, the only '
            'decision a retired verdict closes on'
        ),
    )
    authorize_parser.add_argument(
        '--phase',
        default='3-outline',
        help='Phase the decision-log entry is recorded under (default: 3-outline)',
    )
    authorize_parser.add_argument(
        '--check',
        default=None,
        help=(
            'Optional recorded check as a JSON object carrying kind, path and value, '
            'the same shape the reversal check reads'
        ),
    )
    authorize_parser.set_defaults(func=cmd_criteria_authorize)

    # criteria-state
    state_parser = subparsers.add_parser(
        'criteria-state',
        help='Report the criteria snapshot state and its digest comparison',
        allow_abbrev=False,
    )
    add_plan_id_arg(state_parser)
    state_parser.set_defaults(func=cmd_criteria_state)

    # criteria-decisions
    decisions_parser = subparsers.add_parser(
        'criteria-decisions',
        help='Assemble the reversal-check decisions document from the criteria snapshot',
        allow_abbrev=False,
    )
    add_plan_id_arg(decisions_parser)
    decisions_parser.set_defaults(func=cmd_criteria_decisions)

    # criteria-refreeze-authorize
    refreeze_parser = subparsers.add_parser(
        'criteria-refreeze-authorize',
        help='Log an operator decision authorizing a re-freeze of the criteria snapshot',
        allow_abbrev=False,
    )
    add_plan_id_arg(refreeze_parser)
    refreeze_parser.add_argument(
        '--decision',
        required=True,
        help='The operator decision that authorizes re-freezing the snapshot',
    )
    refreeze_parser.add_argument(
        '--phase',
        default='3-outline',
        help='Phase the decision-log entry is recorded under (default: 3-outline)',
    )
    refreeze_parser.set_defaults(func=cmd_criteria_refreeze_authorize)

    # deliverable-hashes
    hashes_parser = subparsers.add_parser(
        'deliverable-hashes',
        help='Emit deterministic per-deliverable content hashes',
        allow_abbrev=False,
    )
    add_plan_id_arg(hashes_parser)
    hashes_parser.add_argument(
        '--phase',
        type=str,
        default='3-outline',
        help='Phase key this pass is recorded under, and whose stored rows --check reads (default: 3-outline)',
    )
    hashes_mode = hashes_parser.add_mutually_exclusive_group()
    hashes_mode.add_argument(
        '--write',
        action='store_true',
        help='Merge the current hashes and snapshot fingerprints into work/deliverable-hashes.toon',
    )
    hashes_mode.add_argument(
        '--check',
        action='store_true',
        help='Return per-deliverable and whole-outline skip/run decisions from the stored artifact',
    )
    hashes_parser.add_argument(
        '--partial',
        action='store_true',
        help='With --write: record the pass without the aggregate row (the full-pass gate was not met)',
    )
    hashes_parser.set_defaults(func=cmd_deliverable_hashes)

    args = parse_args_with_toon_errors(parser)

    if not args.command:
        parser.print_help()
        return 1

    # Apply two-state routing only when the active subcommand declares
    # --project-dir (i.e., get-module-context). Other subcommands keep
    # their original argument shape unchanged.
    if hasattr(args, 'project_dir'):
        try:
            args.project_dir = _routing.resolve_project_dir(
                getattr(args, 'plan_id', None), args.project_dir, default='.'
            )
        except _routing.MutuallyExclusiveArgsError:
            output_toon(_routing.emit_mutually_exclusive_error(getattr(args, 'plan_id', None), args.project_dir))
            return 2
        except _routing.WorktreeResolutionError as exc:
            # This degrade no longer covers the pre-materialization window, and
            # must not be read as though it does. A plan with
            # ``use_worktree=true`` whose worktree phase-5-execute has not
            # created yet (ADR-002) is the ``pending`` state, and the shared
            # resolver now branches on the producer's ``worktree_state``
            # discriminator and returns the main checkout for it — so this verb
            # never sees an exception for the ordinary phase-3-outline window it
            # was written to survive.
            #
            # What remains here is the genuine-failure path: the executor cannot
            # be located, ``manage-status`` fails, or the payload carries no
            # recognised state. This verb is a read-only architecture reader, so
            # it degrades to the cwd-relative checkout root and records why
            # rather than failing outright; the shared resolver keeps its fatal
            # contract for every write-side caller.
            args.project_dir = cwd_checkout_root()
            args.worktree_fallback_reason = str(exc)

    result = args.func(args)
    output_toon(result)
    return 0


if __name__ == '__main__':
    main()
