#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""
Shared utilities for manage-tasks.py modular implementation.

Contains:
- JSON persistence utilities (storage format)
- TOON output formatting (LLM-optimized output)
- Task file operations
- Validation functions
"""

import json
import re
import subprocess
from pathlib import Path
from typing import Any, NamedTuple, NotRequired, TypedDict

from _task_artifacts import is_object_id
from constants import (
    DIR_TASKS,
    VALID_SOURCE_EXTENSIONS,
    VALID_STEP_INTENTS,
    VALID_TASK_ORIGINS,
)
from file_ops import (  # noqa: F401 - re-exported
    cwd_checkout_root,
    get_plan_dir,
    normalize_to_repo_relative,
    now_utc_iso,
)
from input_validation import require_valid_plan_id  # noqa: F401 - re-exported
from toon_parser import (
    ToonParseError,
    block_scalar_body_continues,
    block_scalar_header_indent,
    classify_simple_array_line,
    list_item_min_indent,
    parse_toon,
    value_needs_quoting,
)

# =============================================================================
# Type definitions
# =============================================================================


class VerificationDict(TypedDict, total=False):
    commands: list[str]
    criteria: str
    manual: bool


class StepDict(TypedDict):
    number: int
    target: str
    status: str
    intent: str
    intent_override: NotRequired[list[dict[str, str]]]


class TaskDict(TypedDict, total=False):
    number: int
    title: str
    status: str
    domain: str | None
    profile: str | None
    origin: str
    description: str
    steps: list[StepDict]
    deliverable: int
    depends_on: list[str]
    skills: list[str]
    verification: VerificationDict
    current_step: int
    task_start_sha: str
    changed_files: list[str]


# =============================================================================
# Constants
# =============================================================================

# Domains are arbitrary strings - defined in marshal.json, not hardcoded
# Profiles are arbitrary strings - defined in marshal.json per-domain, not hardcoded
VALID_ORIGINS = VALID_TASK_ORIGINS
VALID_FILE_EXTENSIONS = VALID_SOURCE_EXTENSIONS

#: Origins that may own a task with ``deliverable == 0`` (no owning
#: deliverable): holistic tasks, and the fix tasks triage allocates with
#: ``deliverable: 0`` and ``origin: fix``. Every other origin — including the
#: ``plan`` default an omitted origin resolves to — is refused with the
#: missing-deliverable error.
DELIVERABLE_ZERO_ORIGINS = frozenset({'holistic', 'fix'})


# =============================================================================
# Basic utilities
# =============================================================================


def slugify(title: str, max_length: int = 40) -> str:
    """Convert title to kebab-case slug."""
    slug = title.lower().replace(' ', '-')
    slug = re.sub(r'[^a-z0-9-]', '', slug)
    slug = re.sub(r'-+', '-', slug)
    slug = slug[:max_length]
    slug = slug.rstrip('-')
    return slug


# =============================================================================
# Validation functions
# =============================================================================


def validate_deliverable(deliverable_input) -> int:
    """Validate deliverable number. 0 for holistic or triage-fix tasks, >= 1 for deliverable-linked tasks."""
    if deliverable_input is None:
        raise ValueError('Deliverable is required')

    if isinstance(deliverable_input, int):
        if deliverable_input < 0:
            raise ValueError(f'Invalid deliverable number: {deliverable_input}. Must be non-negative integer.')
        return deliverable_input
    else:
        item_str = str(deliverable_input).strip()
        if item_str.isdigit():
            return int(item_str)
        else:
            raise ValueError(f'Invalid deliverable format: {item_str}. Expected non-negative integer.')


def validate_domain(domain: str) -> str:
    """Validate domain value (accepts any non-empty string).

    Domains are arbitrary keys in marshal.json. Validation happens
    at skill resolution time, not at task creation time.
    """
    if not domain or not domain.strip():
        raise ValueError('Domain cannot be empty')
    return domain.strip()


def validate_profile(profile: str) -> str:
    """Validate profile value (accepts any non-empty string).

    Profiles are arbitrary keys in marshal.json. Validation happens
    at skill resolution time, not at task creation time.
    """
    if not profile or not profile.strip():
        raise ValueError('Profile cannot be empty')
    return profile.strip()


def validate_origin(origin: str) -> str:
    """Validate origin value."""
    if origin not in VALID_ORIGINS:
        raise ValueError(f'Invalid origin: {origin}. Must be one of: {", ".join(VALID_ORIGINS)}')
    return origin


def validate_step_intent(intent: str | None) -> str:
    """Validate a required per-step intent value.

    intent is REQUIRED (no None default): an absent/empty value is a schema
    violation, as is a value outside the closed VALID_STEP_INTENTS vocabulary.
    Accepts ``None`` only to surface the canonical "intent is required" error
    (callers commonly pass ``dict.get('intent')`` / ``getattr(args, 'intent')``).
    Returns the normalized (stripped) value on success.
    """
    if intent is None or not str(intent).strip():
        raise ValueError('Step intent is required. Must be one of: ' + ', '.join(VALID_STEP_INTENTS))
    normalized = str(intent).strip()
    if normalized not in VALID_STEP_INTENTS:
        raise ValueError(f'Invalid step intent: {normalized}. Must be one of: ' + ', '.join(VALID_STEP_INTENTS))
    return normalized


def validate_skills(skills: list[str]) -> list[str]:
    """Validate skills list format (bundle:skill)."""
    if not skills:
        return []

    validated = []
    for skill in skills:
        skill = skill.strip()
        if not skill:
            continue
        if ':' not in skill:
            raise ValueError(f"Invalid skill format: {skill}. Must be in 'bundle:skill' format.")
        validated.append(skill)

    return validated


def validate_steps_are_file_paths(steps: list[str]) -> tuple[list[str], list[str]]:
    """Validate that steps are file paths, not descriptive text."""
    errors = []
    warnings = []

    for i, step in enumerate(steps, 1):
        step = step.strip()
        has_path_separator = '/' in step
        has_valid_extension = any(step.endswith(ext) for ext in VALID_FILE_EXTENSIONS)

        if not has_path_separator and not has_valid_extension:
            errors.append(
                f"Step {i}: '{step[:50]}...' is not a file path. "
                f'Steps MUST be file paths the deliverable declares (Affected files, Files expected to mutate, or Files to survey).'
            )
            continue

        descriptive_patterns = [
            'update ',
            'create ',
            'implement ',
            'add ',
            'fix ',
            'migrate ',
            'convert ',
            'modify ',
            'change ',
            'remove ',
            'delete ',
            ' to ',
            ' from ',
            ' with ',
            ' for ',
        ]
        step_lower = step.lower()
        for pattern in descriptive_patterns:
            if pattern in step_lower:
                warnings.append(f"Step {i}: '{step[:50]}' looks like descriptive text rather than a file path.")
                break

    return errors, warnings


def normalize_step_path(path: str) -> str:
    """Normalize absolute file paths to repo-relative paths.

    Delegates to file_ops.normalize_to_repo_relative().
    """
    return normalize_to_repo_relative(path)


# =============================================================================
# Dependency parsing
# =============================================================================


def parse_depends_on(depends_str: str) -> list[str]:
    """Parse depends_on field from TOON format."""
    if not depends_str or depends_str.strip().lower() == 'none':
        return []

    parts = [p.strip() for p in depends_str.split(',')]
    result = []
    for part in parts:
        if part.startswith('TASK-'):
            result.append(part)
        elif part.isdigit():
            result.append(f'TASK-{int(part)}')
    return result


def format_depends_on(deps: list[str]) -> str:
    """Format depends_on for file storage."""
    if not deps:
        return 'none'
    return ', '.join(deps)


# =============================================================================
# Task file operations
# =============================================================================


def get_tasks_dir(plan_id: str) -> Path:
    """Get the tasks directory for a plan."""
    return get_plan_dir(plan_id) / DIR_TASKS


def parse_task_file(content: str) -> dict[str, Any]:
    """Parse a task JSON file into a dictionary.

    Uses stdlib json for robust parsing.
    """
    task: dict[str, Any] = json.loads(content)

    # Ensure required fields have defaults
    if 'steps' not in task:
        task['steps'] = []
    if 'deliverable' not in task:
        task['deliverable'] = 0
    if 'depends_on' not in task:
        task['depends_on'] = []
    if 'skills' not in task:
        task['skills'] = []
    if 'verification' not in task:
        task['verification'] = {'commands': [], 'criteria': '', 'manual': False}
    if 'domain' not in task:
        task['domain'] = None
    if 'profile' not in task:
        task['profile'] = None
    if 'origin' not in task:
        task['origin'] = 'plan'

    return task


def format_task_file(task: dict) -> str:
    """Format a task dictionary as JSON file content.

    Uses stdlib json for robust serialization.
    """
    return json.dumps(task, indent=2, ensure_ascii=False)


def find_task_file(task_dir: Path, number: int) -> Path | None:
    """Find task file by number."""
    direct = task_dir / f'TASK-{number:03d}.json'
    return direct if direct.exists() else None


def get_next_number(task_dir: Path) -> int:
    """Get next available task number."""
    if not task_dir.exists():
        return 1

    max_num = 0
    for f in task_dir.glob('TASK-*.json'):
        try:
            num = int(f.name[5:8])
            max_num = max(max_num, num)
        except (ValueError, IndexError):
            pass

    return max_num + 1


def get_all_tasks(task_dir: Path) -> list:
    """Get all tasks sorted by number."""
    if not task_dir.exists():
        return []

    tasks = []
    for f in sorted(task_dir.glob('TASK-*.json')):
        content = f.read_text(encoding='utf-8')
        task = parse_task_file(content)
        tasks.append((f, task))

    return sorted(tasks, key=lambda x: x[1].get('number', 0))


def calculate_progress(task: dict) -> tuple[int, int]:
    """Calculate step completion progress."""
    steps = task.get('steps', [])
    completed = sum(1 for s in steps if s['status'] in ('done', 'skipped'))
    return completed, len(steps)


#: Step statuses in which a step still has work to do; every other status is finished.
_OPEN_STEP_STATUSES = ('pending', 'in_progress')

#: The call prefix every message uses that tells its reader which command to run.
MANAGE_TASKS_COMMAND = 'python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks'


def is_finished_step(step: dict) -> bool:
    """Report whether ``step`` has nothing left to do."""
    return step.get('status') not in _OPEN_STEP_STATUSES


def has_open_step(task: dict) -> bool:
    """Report whether ``task`` has a step left to run."""
    return any(not is_finished_step(step) for step in task.get('steps', []))


#: Error code of a call that would take an ``infeasible`` task back into work.
TASK_INFEASIBLE_IS_TERMINAL = 'task_infeasible_is_terminal'


def is_infeasible(task: dict) -> bool:
    """Report whether ``task`` was given up as not buildable, which is final."""
    return task.get('status') == 'infeasible'


def refuse_infeasible(plan_id: str, task_number: int) -> dict:
    """Build the refusal for a call that would take an infeasible task back; the caller writes nothing."""
    return output_error(
        f'TASK-{task_number} is infeasible, which is final, and nothing was written. '
        f'A replacement task carries work that can be built: `{MANAGE_TASKS_COMMAND} prepare-add '
        f'--plan-id {plan_id}`, then `commit-add`',
        TASK_INFEASIBLE_IS_TERMINAL,
    )


# =============================================================================
# Per-task changed_files persistence
# =============================================================================

#: The task-record field holding the measured changed-file list. Written at task
#: close by ``record_changed_files``. Present-and-empty means measured-no-change;
#: ABSENT means never recorded (a task closed before this field existed, or one
#: whose baseline could not be resolved). The list is the CUMULATIVE audit
#: footprint since the task's baseline — every uncommitted path in the worktree
#: at close, including edits an earlier same-deliverable task left uncommitted
#: ahead of the chain-tail commit — never a per-task attribution. A consumer
#: qualifying an artifact-emission population MUST read absence as
#: "unavailable", never as a measured zero — the same absent-is-not-zero rule
#: the token columns follow.
CHANGED_FILES_FIELD = 'changed_files'


def _changed_files_git(root: Path, *argv: str) -> str | None:
    """Run one git command under ``root`` and return stdout, or ``None``.

    Every failure mode — git absent, not a repository, an unknown base SHA — is
    a ``None``. The changed_files channel is an AUDIT measurement: it must never
    take the task-closing call down, and it must never record a list it could
    not derive.
    """
    try:
        completed = subprocess.run(
            ['git', '-C', str(root), *argv],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout


def changed_file_paths(task: dict[str, Any], root: Path | None = None) -> list[str] | None:
    """Derive the cumulative audit footprint since the task's baseline.

    The baseline is the task's ``task_start_sha`` (captured at the task's
    ``in_progress`` transition). The diff is base commit against the WORKING
    TREE — a task's edits are uncommitted until the chain-tail commit, so a
    base..HEAD comparison at task close sees nothing — plus the untracked-file
    walk, because a newly created file appears in NEITHER diff form until it is
    staged. A rename contributes its NEW path once (never a delete plus a
    write); a copy contributes its new path; a deletion contributes the deleted
    path.

    The result is CUMULATIVE, not per-task attribution: sibling tasks of the
    same deliverable leave their edits uncommitted until the shared chain-tail
    commit, so this diff also contains paths an earlier task changed. Callers
    must present it as the cumulative audit footprint, never as "the paths
    this task changed".

    Returns ``None`` when nothing can be measured: the task carries no baseline,
    or the baseline is not a well-formed git object id (a hand-edited or
    predating record). Absence is the honest state there, and the caller leaves
    the field absent rather than recording a fabricated empty list.
    """
    base = task.get('task_start_sha')
    if not isinstance(base, str) or not base.strip():
        return None
    # The baseline allowlist is the one predicate both ends of the field are
    # held to — imported from _task_artifacts rather than restated, so the two
    # readers cannot drift (a hand-edited record can carry a value the capture
    # would never write, and that value must not reach a git argument here).
    base_sha = base.strip()
    if not is_object_id(base_sha):
        return None
    root = root or Path(cwd_checkout_root())
    paths: set[str] = set()

    # `-M` makes rename detection explicit rather than dependent on the
    # caller's git configuration, so the R-branch below is reachable
    # deterministically.
    name_status = _changed_files_git(root, 'diff', '--name-status', '-M', base_sha)
    if name_status is None:
        return None
    for line in name_status.splitlines():
        fields = line.split('\t')
        if len(fields) < 2 or not fields[0]:
            continue
        code = fields[0]
        if code.startswith(('R', 'C')) and len(fields) >= 3:
            paths.add(fields[2])
        else:
            paths.add(fields[1])

    untracked = _changed_files_git(root, 'ls-files', '--others', '--exclude-standard')
    if untracked is None:
        return None
    for path in untracked.splitlines():
        if path.strip():
            paths.add(path.strip())

    return sorted(paths)


def record_changed_files(task: dict[str, Any]) -> list[str] | None:
    """Measure and persist the task's ``changed_files`` list, once.

    Idempotent by construction: a task that already carries the field keeps it,
    so a RETRY of the closing call cannot move the measurement forward past the
    edits a later task made — the same first-close-wins rule the
    ``task_start_sha`` capture follows. An empty list IS persisted:
    present-and-empty is the measured-no-change verdict, distinct from the
    absent field of a task that was never measured.

    Returns the list now on the task (existing or newly measured), or ``None``
    when nothing could be measured — in which case NOTHING is written.
    """
    existing = task.get(CHANGED_FILES_FIELD)
    if isinstance(existing, list):
        return [str(path) for path in existing]
    measured = changed_file_paths(task)
    if measured is None:
        return None
    task[CHANGED_FILES_FIELD] = measured
    return measured


# =============================================================================
# Stdin parsing
# =============================================================================


# A TOON step item carries its required intent as a trailing parenthesized
# suffix: ``path/to/file.ext (write-new)``. The path group is non-greedy up to
# the final ``(intent)`` marker; the intent group is validated separately
# against VALID_STEP_INTENTS by validate_step_intent.
_STEP_INTENT_SUFFIX_RE = re.compile(r'^(?P<target>.+?)\s*\((?P<intent>[a-z-]+)\)\s*$')

#: List fields a task definition may carry. ``serialize_toon`` emits these in
#: the canonical length-declared form (``skills[2]:``), but a hand-written
#: definition commonly uses the bare YAML-style block header (``skills:``),
#: which the canonical parser reads as a nested object rather than a list.
#: ``_normalize_list_headers`` rewrites the bare form so one parser reads both.
#: Only the HEADER patterns live here. Which rows belong to a header once it is
#: found is not restated in this module — ``classify_simple_array_line`` in
#: ``plan-marshall:ref-toon-format`` is the one authority, so the rows this
#: module sees and the rows ``parse_toon`` reads are the same rows by
#: construction rather than by two rules agreeing.
_BARE_LIST_HEADER_RE = re.compile(r'^(?P<indent> *)(?P<key>steps|skills|commands):[ \t]*$')
_DECLARED_LIST_HEADER_RE = re.compile(r'^(?P<indent> *)(?P<key>steps|skills|commands)\[\d+\]:[ \t]*$')

#: A TOON block scalar — a key whose whole value is the ``|`` marker, as in
#: ``description: |`` — opens a run of opaque PROSE that
#: ``toon_parser._parse_multiline_value`` consumes verbatim, never document
#: structure. A line inside such a body that happens to read ``steps:`` is a
#: sentence, so the list-header patterns above must not be tested against it.
#: WHICH lines open and close such a block is not decided here:
#: ``block_scalar_header_indent`` and ``block_scalar_body_continues`` in
#: ``plan-marshall:ref-toon-format`` are the one authority, and this module
#: consumes them. A local pattern would constrain the key more narrowly than the
#: canonical parser does — ``task.name: |`` is a block scalar to ``parse_toon``
#: and its prose would be scanned as structure here.

#: Top-level keys the task schema recognises. Anything else the canonical
#: parser returns is named on a validation failure rather than silently
#: discarded, so a mis-serialised field is attributable.
_KNOWN_TASK_KEYS = frozenset(
    {
        'title',
        'deliverable',
        'domain',
        'profile',
        'origin',
        'skills',
        'description',
        'steps',
        'depends_on',
        'verification',
    }
)


class _RawListItem(NamedTuple):
    """One raw list-item text plus the provenance of the header that opened it.

    The outer-quote guard cannot decide from an item's CONTENT alone whether its
    outer quote was the serializer's or a human's: an item the guard must accept
    (a real ``serialize_toon`` command, quoted because it embeds ``"``) and one it
    must reject are byte-for-byte the same SHAPE. The header form is the
    discriminator that content cannot supply, so it rides with each item.

    Provenance is per ITEM rather than per key because one document may open the
    same field name in both forms (a bare ``steps:`` block and a nested
    ``commands[1]:`` block), and collapsing them would let one header's form
    speak for the other's items.

    Attributes:
        text: The raw, still-quoted item text exactly as written.
        bare_header: True when the item was introduced by the bare YAML-style
            header ``key:``; False for the length-declared ``key[N]:`` form.
    """

    text: str
    bare_header: bool


def _copy_block_scalar_body(lines: list[str], start: int, header_indent: int, out: list[str]) -> int:
    """Copy a block scalar's body through untouched and report where it ends.

    The extent rule is not restated here: a body this function walks past must be
    the same body the canonical parser later reads, so both call sites consume
    ``toon_parser.block_scalar_body_continues``. Deriving the boundary a second
    way would let the two disagree about which lines are prose — which is the
    very thing the docstring used to promise while re-deriving it anyway.

    Args:
        lines: The document's lines.
        start: Index of the first line after the block-scalar header.
        header_indent: Leading-space count of the ``key: |`` header line.
        out: Output accumulator; body lines are appended verbatim.

    Returns:
        Index of the first line past the block body.
    """
    i = start
    while i < len(lines) and block_scalar_body_continues(lines[i], header_indent):
        out.append(lines[i])
        i += 1
    return i


def _normalize_list_headers(content: str) -> tuple[str, dict[str, list[_RawListItem]]]:
    """Rewrite bare list-block headers to the canonical length-declared form.

    ``serialize_toon`` emits a list field as ``key[N]:`` followed by ``  - item``
    rows, and ``toon_parser.parse_toon`` reads exactly that shape. A hand-written
    task definition may instead open the list with the bare YAML-style header
    ``key:``, which the canonical parser reads as a nested object and yields no
    items for. Rewriting the bare header to ``key[N]:`` lets the one canonical
    parser read both shapes, so this module keeps no list reader of its own.

    The scan carries block-scalar state, so it only ever tests lines the canonical
    parser reads as document STRUCTURE. A ``description: |`` block's body is
    free-form prose, and a documented task description may legitimately contain an
    indented ``steps:`` line with ``- `` rows beneath it. Without that state such a
    line matches the bare-header pattern: its prose rows would be harvested into
    ``raw_items`` and put before the outer-quote guard, and the header itself would
    be rewritten to ``steps[N]:`` inside the user's own text. Block bodies are
    therefore copied through verbatim by ``_copy_block_scalar_body``.

    Which rows belong to a header is likewise NOT decided here: the body walk
    calls the canonical parser's own ``classify_simple_array_line`` under the
    boundary ``list_item_min_indent`` reports. A second, stricter rule here —
    "strictly deeper than the header" — silently disabled the outer-quote guard
    for every row the canonical parser admits at the header's own indent: a
    column-0 row under a top-level ``steps[1]:``, or an indent-2 row under a
    nested ``commands[1]:``. Those rows parsed, so the item reached the task
    record, but were never collected, so the guard never saw them. Deriving one
    boundary two ways is precisely what makes such a row visible to one reader
    and invisible to the other.

    Args:
        content: The raw TOON task definition.

    Returns:
        A tuple of the normalized content and a mapping from list-field key to
        the ``_RawListItem`` records found beneath it — each the RAW, still-quoted
        item text paired with whether its header was written in the bare form.
        Those raw texts are what the outer-quote guards inspect: ``parse_toon``
        unquotes values, so the quoting a caller actually wrote is observable only
        before parsing. The header form travels with them because it is the only
        signal that distinguishes serializer-produced quoting from hand-added
        quoting once the two have identical content — this function is where that
        distinction is observable, so discarding it here would lose it for good.

        The mapping carries every list key the header patterns match, ``skills``
        included, while ``_build_task_record`` guards only ``steps`` and
        ``verification.commands``. That is deliberate, not a dropped consumer:
        the items are collected for the ``key[N]:`` length rewrite regardless,
        and the guard is inapplicable to ``skills`` for the reason given at the
        guard call site.
    """
    lines = content.split('\n')
    raw_items: dict[str, list[_RawListItem]] = {}
    out: list[str] = []
    i = 0

    while i < len(lines):
        line = lines[i]

        block_indent = block_scalar_header_indent(line)
        if block_indent is not None:
            out.append(line)
            i = _copy_block_scalar_body(lines, i + 1, block_indent, out)
            continue

        bare = _BARE_LIST_HEADER_RE.match(line)
        header = bare or _DECLARED_LIST_HEADER_RE.match(line)
        if not header:
            out.append(line)
            i += 1
            continue

        key = header.group('key')
        header_indent = len(header.group('indent'))
        is_bare = bare is not None

        # Walk the header's body under the canonical parser's own membership rule.
        min_item_indent = list_item_min_indent(header_indent)
        items: list[_RawListItem] = []
        j = i + 1
        while j < len(lines):
            classified = classify_simple_array_line(lines[j], min_item_indent)
            if classified.kind == 'end':
                break
            if classified.kind == 'item':
                items.append(_RawListItem(classified.value.strip(), is_bare))
            j += 1

        raw_items.setdefault(key, []).extend(items)
        out.append(f'{header.group("indent")}{key}[{len(items)}]:' if bare and items else line)
        out.extend(lines[i + 1 : j])
        i = j

    return '\n'.join(out), raw_items


def _reject_hand_quoted_items(raw_items: list[_RawListItem], field_label: str) -> None:
    """Raise when a list item carries an outer double-quote a human added.

    An outer-quoted item is accepted ONLY when ``serialize_toon`` could have
    produced it — which takes two agreeing signals, because content alone cannot
    decide it. The item this guard must accept (a real serialized command, quoted
    because it embeds ``"``) and the item it must reject are structurally
    identical: outer-quoted, colon-bearing, escaped inner quotes. So the guard
    reads both the item and its header:

    - **Header provenance.** ``serialize_toon`` never emits a bare ``key:`` list
      header; it always writes the length-declared ``key[N]:`` form. An outer
      quote under a bare header therefore cannot be the serializer's, whatever
      the value contains, and is rejected outright.
    - **Value provenance.** Under a length-declared header the serializer is
      OBLIGED to wrap any value ``value_needs_quoting`` reports on — a skill
      notation containing ``:``, a command containing an embedded ``"``. Such a
      quote round-trips correctly and is accepted. A quote on a value that needed
      none is the hand-written anti-pattern, and is rejected. Consulting the
      serializer's own exported predicate keeps both sides of that decision in
      one place instead of re-deriving the rule here.

    The guard runs ahead of ``_coerce_steps`` so an illegal outer quote is named
    as an outer-quote violation, not misreported downstream as a missing intent
    marker — a rejection naming the wrong cause sends a caller to fix something
    already correct.

    Args:
        raw_items: The raw, still-quoted items for one list field, each paired
            with its header's form.
        field_label: Field name used in the message (``steps`` /
            ``verification.commands``).

    Raises:
        ValueError: When an item is wrapped in outer double-quotes that
            ``serialize_toon`` would not have produced.
    """
    for raw, bare_header in raw_items:
        if len(raw) < 2 or not (raw.startswith('"') and raw.endswith('"')):
            continue
        if not bare_header and value_needs_quoting(raw[1:-1].replace('\\"', '"')):
            continue
        raise ValueError(
            f'Task contract violation - {field_label} items must not be '
            f'wrapped in outer double-quotes: {raw!r}. Write list items without '
            f'outer quotes (inner double-quotes are allowed). See plan-marshall:phase-4-plan SKILL.md.'
        )


def _coerce_steps(raw_steps: Any) -> list[dict[str, str]]:
    """Normalize the parsed ``steps`` value to ``[{target, intent}, ...]``.

    Accepts both shapes the canonical parser produces: the simple-list form
    (``steps[N]:`` with ``path (intent)`` rows), where the intent rides as a
    parenthesized suffix, and the uniform-array form
    (``steps[N]{target,intent}:``) that ``serialize_toon`` emits for a stored
    task record, where target and intent are already separate columns.

    A row whose target is empty is NAMED rather than dropped. Skipping it and
    letting the caller renumber the survivors loses a declared step with nothing
    said — a uniform-array row written ``,write-replace`` would leave a shorter
    task than the author wrote, and ``cmd_commit_add`` would persist the reduced
    record. That is the same silent-discard this module rejects for unrecognized
    top-level keys, so it takes the same treatment.

    Args:
        raw_steps: The ``steps`` value as returned by ``parse_toon``.

    Returns:
        The normalized step list; empty when the field carried no rows.

    Raises:
        ValueError: When a simple-list row omits its required ``(intent)``
            marker, an intent is outside the closed vocabulary, or a row
            declares no target.
    """
    if not isinstance(raw_steps, list):
        return []

    steps: list[dict[str, str]] = []
    for position, raw_step in enumerate(raw_steps, 1):
        if isinstance(raw_step, dict):
            target = str(raw_step.get('target') or '').strip()
            intent = validate_step_intent(raw_step.get('intent'))
        else:
            text = str(raw_step).strip()
            if text:
                match = _STEP_INTENT_SUFFIX_RE.match(text)
                if not match:
                    raise ValueError(
                        f"Task contract violation - step item '{text}' is missing its "
                        f'required intent marker. Each step MUST be written as '
                        f"'path (intent)' where intent is one of: "
                        + ', '.join(VALID_STEP_INTENTS)
                        + '. See plan-marshall:manage-tasks/standards/task-contract.md.'
                    )
                target = match.group('target').strip()
                intent = validate_step_intent(match.group('intent'))
            else:
                # An empty item carries neither target nor marker. Fall through to
                # the empty-target rejection below rather than reporting a missing
                # ``(intent)`` marker, which would name a cause that is not the
                # problem and send the author to fix something already correct.
                target = ''
                intent = ''
        normalized_target = normalize_step_path(target)
        if not normalized_target:
            raise ValueError(
                f'Task contract violation - steps row {position} declares no target: '
                f'{raw_step!r}. Each step MUST name the file it acts on; an empty '
                f'target cannot be dropped silently because the surviving rows are '
                f'renumbered and the shortened task is persisted. '
                f'See plan-marshall:manage-tasks/standards/task-contract.md.'
            )
        steps.append({'target': normalized_target, 'intent': intent})
    return steps


def _build_task_record(parsed: dict[str, Any], raw_items: dict[str, list[_RawListItem]]) -> dict[str, Any]:
    """Apply the task schema to a parsed TOON document.

    Structural parsing has already happened in the canonical parser; everything
    here is task-schema validation — the two outer-quote guards, the required
    fields, and the per-field validators.

    Args:
        parsed: The document as returned by ``parse_toon``.
        raw_items: Raw, still-quoted list items keyed by list field — each
            carrying its header's form — as collected by
            ``_normalize_list_headers``. The outer-quote guards run FIRST, ahead
            of ``_coerce_steps``, so an illegal quote is named as such rather
            than surfacing later as a missing intent marker.

    Returns:
        The normalized task record.

    Raises:
        ValueError: On any schema violation.
    """
    # ``skills`` is the third list field and is deliberately NOT guarded. The
    # guard's two conjuncts only discriminate where the value conjunct can come
    # out either way, and on ``skills`` it cannot: ``validate_skills`` requires a
    # ``:`` in every entry, and ``value_needs_quoting`` is True on ``:``, so every
    # legal skill is a value the serializer WOULD quote. The guard would collapse
    # to its header conjunct alone and reject ``skills:`` + ``- "bundle:skill"`` —
    # a hand-written form that quotes precisely because the notation carries a
    # colon, which is reasonable rather than an anti-pattern. On ``steps`` and
    # ``verification.commands`` the value conjunct does discriminate, so the guard
    # names an actual anti-pattern there.
    _reject_hand_quoted_items(raw_items.get('steps', []), 'steps')
    _reject_hand_quoted_items(raw_items.get('commands', []), 'verification.commands')

    title = str(parsed.get('title') or '').strip()
    domain_raw = str(parsed.get('domain') or '').strip()
    profile_raw = str(parsed.get('profile') or 'implementation').strip() or 'implementation'
    origin_raw = str(parsed.get('origin') or 'plan').strip() or 'plan'

    raw_verification = parsed.get('verification')
    if not isinstance(raw_verification, dict):
        raw_verification = {}
    manual_raw = raw_verification.get('manual', False)
    verification: dict[str, Any] = {
        'commands': [str(c) for c in (raw_verification.get('commands') or []) if str(c).strip()],
        'criteria': str(raw_verification.get('criteria') or ''),
        'manual': manual_raw is True or str(manual_raw).strip().lower() == 'true',
    }

    steps = _coerce_steps(parsed.get('steps'))

    depends_raw = parsed.get('depends_on') or ''
    depends_on = parse_depends_on(
        ', '.join(str(d) for d in depends_raw) if isinstance(depends_raw, list) else str(depends_raw)
    )

    # A ``skills`` value the canonical parser did NOT return as a list is named,
    # not replaced with ``[]``. Both non-list shapes are reachable and each loses
    # a DECLARED skill: a single-line ``skills: bundle:skill`` parses to a str
    # (the parser splits on the first colon, so the value is the rest of the
    # line), and a bare ``skills:`` block whose rows are not ``- `` items is left
    # un-rewritten by ``_normalize_list_headers`` and parses to a nested dict.
    # An absent field and an empty ``skills:`` header declare nothing, so those
    # two stay the legitimate empty list.
    raw_skills = parsed.get('skills')
    if raw_skills is None or (isinstance(raw_skills, str) and not raw_skills.strip()):
        skills: list[str] = []
    elif isinstance(raw_skills, list):
        skills = [str(s).strip() for s in raw_skills if str(s).strip()]
    else:
        raise ValueError(
            f'Task contract violation - skills must be a list, but the parser read '
            f'a {type(raw_skills).__name__}: {raw_skills!r}. Write skills as '
            f"'skills:' followed by indented '- bundle:skill' rows (or the "
            f"length-declared 'skills[N]:' form); a single-line value would be "
            f'dropped. See plan-marshall:manage-tasks/standards/task-contract.md.'
        )

    if not title:
        raise ValueError('Missing required field: title')

    deliverable_raw = parsed.get('deliverable', 0)
    if deliverable_raw is None or (isinstance(deliverable_raw, str) and not deliverable_raw.strip()):
        deliverable_raw = 0
    deliverable = validate_deliverable(deliverable_raw)
    if deliverable == 0 and origin_raw not in DELIVERABLE_ZERO_ORIGINS:
        raise ValueError(
            'Missing required field: deliverable — deliverable 0 is allowed only for '
            "'holistic' or 'fix' origins; every other origin must declare deliverable >= 1"
        )
    if not domain_raw:
        raise ValueError('Missing required field: domain')
    if not steps:
        raise ValueError('Missing required field: steps (at least one step required)')

    domain = validate_domain(domain_raw)
    profile = validate_profile(profile_raw)
    validated_skills = validate_skills(skills)
    if origin_raw:
        validate_origin(origin_raw)

    if profile != 'verification':
        step_errors, _ = validate_steps_are_file_paths([s['target'] for s in steps])
        if step_errors:
            raise ValueError(
                'Task contract violation - steps must be file paths:\n'
                + '\n'.join(step_errors)
                + '\n\nContract reference: plan-marshall:manage-tasks/standards/task-contract.md'
            )

    return {
        'title': title,
        'deliverable': deliverable,
        'domain': domain,
        'profile': profile,
        'skills': validated_skills,
        'origin': origin_raw,
        'description': str(parsed.get('description') or ''),
        'steps': steps,
        'depends_on': depends_on,
        'verification': verification,
    }


def parse_stdin_task(stdin_content: str) -> dict[str, Any]:
    """Parse a task definition from its TOON representation.

    Structural parsing is delegated wholly to the canonical
    ``plan-marshall:ref-toon-format`` parser, so every shape that parser reads is
    accepted: the length-declared list ``skills[2]:``, the uniform array
    ``steps[2]{target,intent}:`` that ``serialize_toon`` emits for a stored task
    record, and — after header normalization — the bare block ``steps:``. So
    ``parse_stdin_task(serialize_toon(task))`` reproduces ``steps``, ``skills``
    and ``verification.commands`` without loss, and this module keeps no TOON
    reader of its own.

    The round trip is stated over those three fields, not over the whole record,
    because ``serialize_toon`` has no block-scalar emitter: a multi-line
    ``description`` is written as a quoted value containing a raw newline, which
    re-parses truncated. The scope here matches ``manage-tasks`` SKILL.md and
    ``test_parse_stdin_task_round_trips_serialize_toon_output`` exactly.

    Task-schema validation stays here: the required ``(intent)`` marker, the
    step file-path contract, the required-field checks, and the two deliberate
    outer-double-quote guards.

    Args:
        stdin_content: The TOON task definition.

    Returns:
        The normalized task record.

    Raises:
        ValueError: On any schema violation. When the input also carried keys
            the schema does not recognize, the message names them, so a
            mis-serialized field is reported instead of silently discarded. A
            successful parse stays silent about them.
    """
    normalized, raw_items = _normalize_list_headers(stdin_content)

    try:
        parsed = parse_toon(normalized)
    except ToonParseError as e:
        raise ValueError(f'Malformed TOON task definition: {e}') from e

    try:
        return _build_task_record(parsed, raw_items)
    except ValueError as e:
        unrecognized = sorted(k for k in parsed if k not in _KNOWN_TASK_KEYS)
        if unrecognized:
            raise ValueError(f'{e} Unrecognized field(s) in input: {", ".join(unrecognized)}.') from e
        raise


def output_error(message: str, error_code: str = 'error') -> dict:
    """Build error result dict."""
    return {'status': 'error', 'error': error_code, 'message': message}


def get_deliverable_context(deliverable: int) -> dict:
    """Get deliverable details for including in task context."""
    return {
        'deliverable': deliverable,
        'deliverable_source': f'See solution_outline.md section: ### {deliverable}.',
    }
